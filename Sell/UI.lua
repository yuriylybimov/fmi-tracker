-- FMI Tracker: Sell from Watch, the screen: the "FMI" tab at the auction house (LibAHTab, so the bags stay untainted).
-- A TSM-style post list in the auction house's own look (Blizzard templates only; colours only on text). It only shows
-- ns.Queue and forwards clicks and keys to it: prices, warnings, deposits, durations and states all come from
-- Sell/Queue.lua and Sell/Price.lua. Every visible text is in ns.L (Locale.lua).
--   top:   [Scan] (or "Scan 4 / 12" while scanning), one sentence about the app's data when needed, [Save (N)] at the
--          right (hidden when nothing is unsaved and the app's prices are fresh)
--   list:  one row per entry: icon, name (quality colour), xqty, price ("~price" from the app before the scan),
--          % of the usual, "!" (a tooltip with every warning), what you get or the row's state, [Post] [Skip];
--          a click on the price or the quantity edits it in place (Enter or leaving the box applies, Esc cancels);
--          posted and skipped rows are dimmed; the mouse wheel scrolls
--   the key's row (the first open row, top-down: what the Post / Skip keys act on) is always marked; the row under
--          the mouse has a lighter highlight that goes when the mouse leaves
--   lots:  the auction's lots of the last clicked row (a click on the row itself, outside its buttons; a thin outline
--          shows which), else of the key's row: Price, Available, % usual, yours; a click on a level sets that row's
--          price beside it
--   one sentence instead of the list when there is nothing to do (no app data, empty Watch, none in the bags, the
--   auction house not answering); one summary line under the list when every row is done
-- The tab does not scan by itself: the Scan button starts the queue. Post on a row: Open(i) and Post in the same click.
-- Key bindings (Bindings.xml): FMITracker.sellPost() / sellSkip() act on the first open row, top-down; the Post key
-- never posts on a blocking warning.
local _, ns = ...
local L, Q, S = ns.L, ns.Queue, ns.Sell
local coins = ns.coins

local TAB_ID = "FMITrackerSell"
local ROWS, ROW_H = 9, 24
local LOTS = 6
local SKIPPABLE = { ready = true, confirm = true, gone = true, error = true, refreshing = true }
local SCANNABLE = { idle = true, done = true, closed = true, stuck = true }   -- a scan never drops a running queue
local ROW_STATE = { gone = true, error = true, confirm = true, refreshing = true }   -- the card's states a row shows
local ui                                  -- the widgets, made once when the auction house first opens
local offset, lastCur = 0, nil            -- the list's scroll position, and the entry the list last followed
local hovered                             -- the entry whose row the mouse is on (its light highlight)
local picked                              -- the entry whose row was last clicked (its lots are shown)
local waiting = false                     -- a key was pressed while the game's confirmation dialog is pending
local edit                                -- the edit in place: {entry, kind = "price" | "qty", snap} or nil
local cancelling = false                  -- the boxes lose focus because the edit is dropped: nothing is applied
local drawing = false                     -- a redraw is running (ClearFocus inside it asks for another)
local PRICE_BOXES, ALL_BOXES = { "gold", "silver", "copper" }, { "qty", "gold", "silver", "copper" }

BINDING_HEADER_FMITRACKER = L.bindHeader
BINDING_NAME_FMITRACKER_POST = L.bindPost
BINDING_NAME_FMITRACKER_SKIP = L.bindSkip

local function count(t)
  local n = 0
  if type(t) == "table" then for _ in pairs(t) do n = n + 1 end end
  return n
end

local function indexOf(list, v)
  for i, x in ipairs(list) do if x == v then return i end end
  return nil
end

-- One warning as a sentence, with the numbers Price.lua put in it.
local function warnText(w)
  local t, code = L.warn[w.code], w.code
  if not t then return "" end
  if code == "vendor" then return t:format(coins(w.vendorTotal or 0), coins(w.net or 0)) end
  if code == "below_min" then return t:format(coins(w.floor)) end
  if code == "cheap" then return t:format(w.pct or 0, coins(w.usual)) end
  if code == "bait" then return t:format(coins(w.price), coins(w.next)) end
  if code == "slow" then return t:format(math.ceil(w.hours or 0), w.max or 0) end
  if code == "high" then return t:format(("%.1f"):format((w.pct or 0) / 100), coins(w.usual)) end
  if code == "own" then return t:format(w.units or 0, coins(w.price)) end
  if code == "stale" then return t:format(math.floor((w.age or 0) / 3600)) end
  return t
end

-- Yellow when the row has a warning, else the button's own colour.
local function tint(btn, warn)
  local r, g, b = 1, 1, 1
  if warn then r, g, b = 1, 0.82, 0 end
  for _, k in ipairs({ "Left", "Middle", "Right" }) do
    local t = btn[k]
    if type(t) == "table" and t.SetVertexColor then t:SetVertexColor(r, g, b) end
  end
  local n = btn:GetNormalTexture()
  if n then n:SetVertexColor(r, g, b) end
end

local function pctOf(price, usual)
  if not (price and usual and usual > 0) then return "" end
  return L.pct:format(math.floor(price * 100 / usual + 0.5))
end

local function iconOf(id)
  local fn = (C_Item and C_Item.GetItemIconByID) or GetItemIcon
  local ok, icon = false, nil
  if fn then ok, icon = pcall(fn, id) end
  return ok and icon or "Interface\\Icons\\INV_Misc_QuestionMark"
end

local function qualityColour(e)
  local q
  if C_Item and C_Item.GetItemQualityByID then
    local ok, v = pcall(C_Item.GetItemQualityByID, e.link or e.itemId)
    if ok then q = v end
  end
  local c = q and ITEM_QUALITY_COLORS and ITEM_QUALITY_COLORS[q]
  if c then return c.r, c.g, c.b end
  return 1, 1, 1
end

local function blocking(ws)
  for _, w in ipairs(ws or {}) do if S.Blocking(w.code) then return true end end
  return false
end

-- ---------------------------------------------------------------- the edit in place

local function boxesOf(kind) return kind == "qty" and { "qty" } or PRICE_BOXES end

local function editFocus()
  if not edit then return false end
  for _, k in ipairs(boxesOf(edit.kind)) do if ui.edit[k]:HasFocus() then return true end end
  return false
end

-- Drop the edit: what was typed and not applied is thrown away, the boxes go.
local function dropEdit()
  cancelling = true
  for _, k in ipairs(ALL_BOXES) do
    local b = ui.edit[k]
    if b:HasFocus() then b:ClearFocus() end
    b:Hide()
  end
  for _, k in ipairs({ "goldicon", "silvericon", "coppericon" }) do ui.edit[k]:Hide() end
  cancelling = false
  edit = nil
end

-- what the three money boxes say, in copper; all empty: no price
local function readPrice()
  local E = ui.edit
  local g, s = E.gold:GetText() or "", E.silver:GetText() or ""
  local c = E.copper:IsShown() and (E.copper:GetText() or "") or ""
  if g == "" and s == "" and c == "" then return nil end
  return (tonumber(g) or 0) * 10000 + (tonumber(s) or 0) * 100 + (tonumber(c) or 0)
end

local function applyEdit()
  local c = Q.Current()
  if not (edit and c and c.entry == edit.entry) then return end      -- only ever on the card it was opened for
  if edit.kind == "qty" then Q.Set("qty", ui.edit.qty:GetText()) else Q.Set("price", readPrice()) end
end

-- The boxes show the card's numbers: what Post sends.
local function fillEdit(c)
  local E = ui.edit
  if edit.kind == "qty" then
    E.qty:SetText(tostring(c.qty or ""))
    return
  end
  local p = c.price
  if p then
    local g, s = math.floor(p / 10000), math.floor(p / 100) % 100
    E.gold:SetText(g > 0 and tostring(g) or "")
    E.silver:SetText((g > 0 or s > 0) and tostring(s) or "")
    E.copper:SetText(tostring(p % 100))
  else
    E.gold:SetText(""); E.silver:SetText(""); E.copper:SetText("")
  end
end

-- Put the boxes over the row being edited (its price or quantity is hidden under them).
local function placeEdit(row, c)
  local E = ui.edit
  if edit.kind == "qty" then
    E.qty:ClearAllPoints()
    E.qty:SetPoint("RIGHT", row.qtyBtn, "RIGHT", 0, 0)
    E.qty:Show()
    return
  end
  local retail = c.edition == "retail"               -- whole silver only: no copper box
  E.gold:ClearAllPoints()
  E.gold:SetPoint("LEFT", row.priceBtn, "LEFT", 6, 0)
  for _, k in ipairs({ "gold", "goldicon", "silver", "silvericon" }) do E[k]:Show() end
  E.copper:SetShown(not retail)
  E.coppericon:SetShown(not retail)
end

-- A click on Post, Skip, a lot or another row first ends any typing: what was typed is applied, so the boxes showed
-- what gets posted.
local function endTyping()
  if not edit then return end
  for _, k in ipairs(ALL_BOXES) do
    if ui.edit[k]:HasFocus() then ui.edit[k]:ClearFocus() end      -- applies (OnEditFocusLost)
  end
  dropEdit()
end

-- ---------------------------------------------------------------- drawing

-- The entry whose lots are shown: the clicked row while it is open, else the key's row.
local function selected(entries, target)
  if picked and not picked.result and indexOf(entries, picked) then return picked end
  return target
end

local function drawRow(row, e, c, state, scanned, target, sel)
  local isCur = c ~= nil and e == c.entry
  local r, sm = e.result, e.summary
  row.icon:SetTexture(iconOf(e.itemId))
  row.name:SetText(e.name)
  row.name:SetTextColor(qualityColour(e))
  row:SetAlpha(r and 0.5 or 1)
  row.sel:SetShown(e == target)                       -- the key's row
  row.hov:SetShown(e == hovered and not r)            -- the mouse's row
  row.pick:SetShown(e == sel and e == picked)         -- whose lots are shown, when it is not the key's row by default

  local qty, price, live = e.qty, nil, false
  if r and r.state == "posted" then qty, price, live = r.qty or qty, r.price, true
  elseif r then price = nil
  elseif sm then qty, price, live = sm.qty or qty, sm.price, true end
  row.qty:SetText(L.qty:format(qty))
  local usual = (sm and sm.usual) or (e.app and e.app.usual)
  if live then
    row.price:SetText(price and coins(price) or ((not r) and L.setPrice or ""))
  else
    local app = e.app and not e.app.otherHouse and (e.app.usual or e.app.market)
    row.price:SetText((not r and app) and L.approx:format(coins(app)) or "")
  end
  row.pct:SetText(live and pctOf(price, usual) or "")
  local ws = (not r) and sm and sm.warnings or {}
  row.warnings = ws
  row.warn:SetShown(#ws > 0)

  local word
  if r then word = L.state[r.state]
  elseif isCur and ROW_STATE[state] then word = L.state[state]
  elseif e.err then word = L.state.error end
  if word then row.get:SetText(word)
  elseif live and sm and sm.net then
    row.get:SetText(sm.net >= 0 and L.youGet:format(coins(sm.net)) or L.youLose:format(coins(-sm.net)))
  else row.get:SetText("") end

  -- Post and Skip: on every open row; usable once the scan is over, never past the game's own dialog
  row.post:SetShown(not r)
  row.skip:SetShown(not r)
  if not r then
    local touch = scanned and c ~= nil and (isCur or state ~= "confirm")
    local valid = S.ValidPrice(isCur and c.price or (sm and sm.price), isCur and c.edition or Q.Edition())
    row.shownPrice, row.shownBlock = isCur and c.price or (sm and sm.price), blocking(ws)   -- what the click means
    row.post:SetText(row.shownBlock and L.postAnyway or L.post)
    tint(row.post, #ws > 0)
    row.post:SetEnabled(touch and valid and e.book ~= nil and ((not isCur) or state == "ready"))
    row.skip:SetEnabled(touch and ((not isCur) or SKIPPABLE[state] == true))
  end

  local editing = edit ~= nil and edit.entry == e
  row.price:SetShown(not (editing and edit.kind == "price"))
  row.pct:SetShown(not (editing and edit.kind == "price"))
  row.qty:SetShown(not (editing and edit.kind == "qty"))
  if editing then
    placeEdit(row, c)
    if not editFocus() then fillEdit(c) end
  end
end

local function drawLots(e)
  local lots = ui.lots
  local book = e and e.book
  lots:SetShown(book ~= nil)
  if not book then return end
  local levels = book.levels or {}
  local usual = (e.summary and e.summary.usual) or (e.app and e.app.usual)
  lots.entry = e
  lots.empty:SetShown(#levels == 0)
  lots.empty:SetText(L.noLots)
  for k, r in ipairs(lots.rows) do
    local lv = levels[k]
    r:SetShown(lv ~= nil)
    if lv then
      r.level = k
      r.price:SetText(coins(lv.price))
      r.avail:SetText(tostring(lv.units or 0))
      r.pct:SetText(pctOf(lv.price, usual))
      r.own:SetText(lv.own and L.yours or "")
    end
  end
end

local function drawRows(entries, c, state, scanned)
  local cur = c and indexOf(entries, c.entry)
  if cur and cur ~= lastCur then                    -- a new card: keep its row in sight
    if cur <= offset then offset = cur - 1 elseif cur > offset + ROWS then offset = cur - ROWS end
  end
  lastCur = cur
  offset = math.max(0, math.min(offset, #entries - ROWS))
  local n = scanned and Q.Next()
  local target = n and entries[n] or nil
  local sel = scanned and selected(entries, target) or nil
  local seen = false
  for i = 1, ROWS do
    local row, e = ui.rows[i], entries[offset + i]
    row:SetShown(e ~= nil)
    row.entry = e
    if e then
      if edit and edit.entry == e then seen = true end
      drawRow(row, e, c, state, scanned, target, sel)
    end
  end
  if edit and not seen then dropEdit() end
  drawLots(sel)
end

local function draw()
  local state, progress = Q.State()
  local d, c = ns.appData(), Q.Current()
  local fresh = state == "idle" or state == "closed"
  local entries = fresh and Q.Build() or Q.Entries()
  local scanned = not fresh and state ~= "scanning" and state ~= "stuck"
  local noApp = next(d) == nil or count(d.watch) == 0
  -- the edit stays only on the card it was opened for, while that card is ready
  if edit and not (c and c.entry == edit.entry and state == "ready") then dropEdit() end

  local msg
  if next(d) == nil then msg = L.noData
  elseif count(d.watch) == 0 then msg = L.watchEmpty
  elseif state == "stuck" then msg = L.stuck
  elseif #entries == 0 then msg = L.noneInBags
  elseif state == "done" then
    local s = Q.Summary()
    local got = s.gold >= 0 and L.youGet:format(coins(s.gold)) or L.youLose:format(coins(-s.gold))
    msg = L.summary:format(s.posted, got, coins(s.deposit), s.skipped)
  end

  ui.scan:SetShown(not noApp)
  if state == "scanning" then
    ui.scan:SetText(L.scanning:format(progress.done, progress.total))
  else
    ui.scan:SetText(L.scan)
  end
  ui.scan:SetEnabled(SCANNABLE[state] == true)

  local n, stale = ns.unsaved(), ns.Save.stale()
  ui.save:SetShown(n > 0 or stale)
  ui.save:SetText(n > 0 and L.saveN:format(n) or L.loadPrices)

  if state ~= "confirm" then waiting = false end
  local note
  local v = tonumber(d.v)
  if waiting then note = L.waitConfirm
  elseif not noApp then
    if entries[1] and entries[1].app and entries[1].app.otherHouse then note = L.otherHouse
    elseif not v or v < 2 then note = L.oldFormat end             -- the app writes no usual price yet
  end
  ui.note:SetShown(note ~= nil)
  if note then ui.note:SetText(note) end

  local showList = not noApp and state ~= "stuck" and #entries > 0
  ui.list:SetShown(showList)
  if showList then drawRows(entries, c, state, scanned)
  else
    ui.lots:Hide()
    if edit then dropEdit() end
  end
  ui.message:ClearAllPoints()
  if showList then
    ui.message:SetPoint("TOPLEFT", ui.list, "BOTTOMLEFT", 8, -10)
  else
    ui.message:SetPoint("TOPLEFT", ui.frame, "TOPLEFT", 8, -48)
  end
  ui.message:SetShown(msg ~= nil)
  if msg then ui.message:SetText(msg) end
end

local function redraw()
  if drawing or not (ui and ui.frame:IsVisible()) then return end
  drawing = true
  local ok, err = pcall(draw)
  drawing = false
  if not ok then error(err, 0) end
end

-- ---------------------------------------------------------------- what clicks and keys do

-- Make entry i the card (it may already be): false when the queue refuses (the game's dialog is pending, the scan
-- is not over, the entry is already posted).
local function focus(i)
  local c = Q.Current()
  if not c then return false end
  if c.entry == Q.Entries()[i] then return true end
  return Q.Open(i)
end

local function rowIndex(row) return row.entry and indexOf(Q.Entries(), row.entry) end

-- Post and Skip on a row, in the click itself (the game's Post needs the click)
-- A row that was not the card is made the card first; when its fresh numbers are not what the row showed (another
-- price, or "Post" became "Post anyway"), nothing is posted: the row shows them and the next click posts.
local function rowPost(row)
  endTyping()
  local i = rowIndex(row)
  if not i then return end
  local c = Q.Current()
  local was = c and c.entry == row.entry
  local price, block = row.shownPrice, row.shownBlock
  if not focus(i) then return end
  c = Q.Current()
  if not was and (Q.State()) == "ready" and (c.price ~= price or blocking(c.warnings) ~= block) then
    redraw()
    return
  end
  Q.Post(false)                                       -- a click may post on any warning
end

local function rowSkip(row)
  endTyping()
  local i = rowIndex(row)
  if i and focus(i) then Q.Skip() end
end

local function beginEdit(row, kind)
  endTyping()
  local i = rowIndex(row)
  if not (i and focus(i)) or (Q.State()) ~= "ready" then return end
  edit = { entry = Q.Current().entry, kind = kind, snap = Q.Snapshot() }
  redraw()
  local first = kind == "qty" and ui.edit.qty or ui.edit.gold
  first:SetFocus()
  first:HighlightText()
end

local function lotClick(r)
  endTyping()
  local e = ui.lots.entry
  local i = e and indexOf(Q.Entries(), e)
  if not (i and r.level and focus(i)) then return end
  local c = Q.Current()
  local lv = c and c.book and c.book.levels and c.book.levels[r.level]
  if lv and (Q.State()) == "ready" then Q.Set("price", S.Beside(c.book, lv, c.edition)) end
end

-- ---------------------------------------------------------------- building

local function text(parent, font, justify)
  local fs = parent:CreateFontString(nil, "OVERLAY", font or "GameFontHighlight")
  fs:SetJustifyH(justify or "LEFT")
  return fs
end

local function button(parent, w, h)
  local b = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
  b:SetSize(w, h or 22)
  return b
end

local function box(parent, w, letters)
  local e = CreateFrame("EditBox", nil, parent, "InputBoxTemplate")
  e:SetSize(w, 20)
  e:SetAutoFocus(false)
  e:SetNumeric(true)
  e:SetMaxLetters(letters)
  e:Hide()
  e:SetScript("OnEnterPressed", function()
    ns.safe(function() applyEdit(); dropEdit(); redraw() end)
  end)
  -- Esc undoes the whole edit, also what moving between the boxes already applied
  e:SetScript("OnEscapePressed", function()
    ns.safe(function()
      local snap = edit and edit.snap
      dropEdit()
      if not (snap and Q.Restore(snap)) then redraw() end
    end)
  end)
  e:SetScript("OnEditFocusLost", function()
    if cancelling then return end
    ns.safe(applyEdit)
    -- the edit closes once no box of it has the focus (moving from gold to silver keeps it open)
    local function close() if edit and not editFocus() then dropEdit(); redraw() end end
    if C_Timer and C_Timer.After then C_Timer.After(0, function() ns.safe(close) end) else ns.safe(close) end
  end)
  return e
end

local function coinIcon(parent, file, after)
  local t = parent:CreateTexture(nil, "ARTWORK")
  t:SetTexture(file)
  t:SetSize(13, 13)
  t:SetPoint("LEFT", after, "RIGHT", 2, 0)
  t:Hide()
  return t
end

-- the light highlight of the row under the mouse (the lots do not follow it)
local function hover(row)
  if row.entry and hovered ~= row.entry then
    hovered = row.entry
    ns.safe(redraw)
  end
end

local function pick(row)
  if row.entry and not row.entry.result and picked ~= row.entry then
    picked = row.entry
    ns.safe(redraw)
  end
end

local function unhover(row)
  if hovered and hovered == row.entry then
    hovered = nil
    ns.safe(redraw)
  end
end

local function buildRow(list, i)
  local r = CreateFrame("Frame", nil, list)
  r:SetHeight(ROW_H)
  r:SetPoint("TOPLEFT", 4, -4 - (i - 1) * ROW_H)
  r:SetPoint("TOPRIGHT", -4, -4 - (i - 1) * ROW_H)
  r:EnableMouse(true)
  r:SetScript("OnEnter", hover)
  r:SetScript("OnLeave", unhover)
  r:SetScript("OnMouseDown", pick)                     -- the row itself (its buttons take their own clicks)
  r.sel = r:CreateTexture(nil, "BACKGROUND")           -- the key's row
  r.sel:SetAllPoints()
  r.sel:SetTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight")
  r.sel:SetBlendMode("ADD")
  r.sel:SetAlpha(0.5)
  r.hov = r:CreateTexture(nil, "BACKGROUND")           -- the mouse's row, lighter
  r.hov:SetAllPoints()
  r.hov:SetTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight")
  r.hov:SetBlendMode("ADD")
  r.hov:SetAlpha(0.2)
  r.pick = CreateFrame("Frame", nil, r)                -- a thin outline: whose lots are shown
  r.pick:SetAllPoints()
  for _, side in ipairs({ { "TOPLEFT", "TOPRIGHT", nil, 1 }, { "BOTTOMLEFT", "BOTTOMRIGHT", nil, 1 },
                          { "TOPLEFT", "BOTTOMLEFT", 1, nil }, { "TOPRIGHT", "BOTTOMRIGHT", 1, nil } }) do
    local t = r.pick:CreateTexture(nil, "OVERLAY")
    t:SetTexture("Interface\\Buttons\\ButtonHilight-Square")
    t:SetBlendMode("ADD")
    t:SetPoint(side[1])
    t:SetPoint(side[2])
    if side[3] then t:SetWidth(side[3]) else t:SetHeight(side[4]) end
  end
  r.pick:Hide()
  r.icon = r:CreateTexture(nil, "ARTWORK")
  r.icon:SetSize(20, 20)
  r.icon:SetPoint("LEFT", 4, 0)
  r.name = text(r)
  r.name:SetPoint("LEFT", 30, 0)
  r.name:SetWidth(206)
  r.name:SetWordWrap(false)

  local function clickable(x, w, kind)              -- the quantity and the price: a click edits them in place
    local b = CreateFrame("Button", nil, r)
    b:SetSize(w, ROW_H - 4)
    b:SetPoint("LEFT", x, 0)
    b:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
    b:SetScript("OnClick", function() ns.safe(beginEdit, r, kind) end)
    b:SetScript("OnEnter", function() hover(r) end)
    b:SetScript("OnLeave", function() unhover(r) end)
    local fs = text(b, "GameFontHighlight", "RIGHT")
    fs:SetPoint("RIGHT", -2, 0)
    return b, fs
  end
  r.qtyBtn, r.qty = clickable(240, 48, "qty")
  r.priceBtn, r.price = clickable(292, 116, "price")
  r.pct = text(r, "GameFontHighlightSmall", "RIGHT")
  r.pct:SetPoint("LEFT", 410, 0)
  r.pct:SetWidth(42)

  r.warn = CreateFrame("Button", nil, r)
  r.warn:SetSize(16, 16)
  r.warn:SetPoint("LEFT", 456, 0)
  r.warn:SetNormalTexture("Interface\\DialogFrame\\UI-Dialog-Icon-AlertNew")
  r.warn:SetScript("OnEnter", function(self)
    hover(r)
    ns.safe(function()
      if not GameTooltip then return end
      GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
      GameTooltip:ClearLines()
      for _, w in ipairs(r.warnings or {}) do GameTooltip:AddLine(warnText(w), 1, 0.82, 0, true) end
      GameTooltip:Show()
    end)
  end)
  r.warn:SetScript("OnLeave", function()
    if GameTooltip then GameTooltip:Hide() end
    unhover(r)
  end)
  r.get = text(r, "GameFontHighlightSmall")
  r.get:SetPoint("LEFT", 476, 0)
  r.get:SetWidth(124)
  r.get:SetWordWrap(false)

  r.skip = button(r, 58, 22)
  r.skip:SetPoint("RIGHT", -2, 0)
  r.skip:SetText(L.skip)
  r.skip:SetScript("OnClick", function() ns.safe(rowSkip, r) end)
  r.skip:HookScript("OnEnter", function() hover(r) end)
  r.skip:HookScript("OnLeave", function() unhover(r) end)
  r.post = button(r, 88, 22)
  r.post:SetPoint("RIGHT", r.skip, "LEFT", -4, 0)
  r.post:SetText(L.post)
  r.post:SetScript("OnClick", function() ns.safe(rowPost, r) end)
  r.post:HookScript("OnEnter", function() hover(r) end)
  r.post:HookScript("OnLeave", function() unhover(r) end)
  return r
end

local function buildLots(frame, list)
  local lots = CreateFrame("Frame", nil, frame, "InsetFrameTemplate")
  lots:SetPoint("TOPLEFT", list, "BOTTOMLEFT", 0, -6)
  lots:SetSize(330, 22 + LOTS * 18)
  lots.rows = {}
  local cols = { { "price", 8, 110, "RIGHT" }, { "avail", 124, 80, "RIGHT" }, { "pct", 210, 60, "RIGHT" },
                 { "own", 278, 46, "LEFT" } }
  local heads = { price = L.colPrice, avail = L.colAvail, pct = L.colPct, own = "" }
  for _, col in ipairs(cols) do
    local h = text(lots, "GameFontNormalSmall", col[4])
    h:SetPoint("TOPLEFT", col[2], -6)
    h:SetWidth(col[3])
    h:SetText(heads[col[1]])
  end
  for k = 1, LOTS do
    local r = CreateFrame("Button", nil, lots)
    r:SetHeight(18)
    r:SetPoint("TOPLEFT", 4, -4 - k * 18)
    r:SetPoint("TOPRIGHT", -4, -4 - k * 18)
    r:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
    r:SetScript("OnClick", function(self) ns.safe(lotClick, self) end)
    for _, col in ipairs(cols) do
      local fs = text(r, "GameFontHighlightSmall", col[4])
      fs:SetPoint("LEFT", col[2] - 4, 0)
      fs:SetWidth(col[3])
      r[col[1]] = fs
    end
    lots.rows[k] = r
  end
  lots.empty = text(lots, "GameFontDisableSmall")
  lots.empty:SetPoint("TOPLEFT", 8, -26)
  lots:Hide()
  return lots
end

local function buildEdit(list)
  local E = {}
  E.qty = box(list, 44, 6)
  E.gold = box(list, 52, 7)
  E.goldicon = coinIcon(list, "Interface\\MoneyFrame\\UI-GoldIcon", E.gold)
  E.silver = box(list, 26, 2)
  E.silver:SetPoint("LEFT", E.goldicon, "RIGHT", 6, 0)
  E.silvericon = coinIcon(list, "Interface\\MoneyFrame\\UI-SilverIcon", E.silver)
  E.copper = box(list, 26, 2)
  E.copper:SetPoint("LEFT", E.silvericon, "RIGHT", 6, 0)
  E.coppericon = coinIcon(list, "Interface\\MoneyFrame\\UI-CopperIcon", E.copper)
  return E
end

local function build(frame)
  local u = { frame = frame, rows = {} }
  u.scan = button(frame, 160, 26)
  u.scan:SetPoint("TOPLEFT", 4, -4)
  u.scan:SetText(L.scan)
  u.scan:SetScript("OnClick", function()
    if SCANNABLE[(Q.State())] then ns.safe(function() endTyping(); Q.Start() end) end
  end)
  u.note = text(frame, "GameFontHighlightSmall")
  u.note:SetPoint("LEFT", u.scan, "RIGHT", 12, 0)
  u.note:SetWidth(440)
  u.save = button(frame, 110, 22)
  u.save:SetPoint("TOPRIGHT", -4, -6)
  u.save:SetScript("OnClick", function() ns.Save.now() end)
  u.message = text(frame, "GameFontHighlight")
  u.message:SetWidth(740)

  local list = CreateFrame("Frame", nil, frame, "InsetFrameTemplate")
  u.list = list
  list:SetPoint("TOPLEFT", 0, -36)
  list:SetPoint("TOPRIGHT", 0, -36)
  list:SetHeight(ROWS * ROW_H + 8)
  list:EnableMouseWheel(true)
  list:SetScript("OnMouseWheel", function(_, delta)
    offset = offset - delta
    ns.safe(redraw)
  end)
  for i = 1, ROWS do u.rows[i] = buildRow(list, i) end
  u.edit = buildEdit(list)
  u.lots = buildLots(frame, list)
  return u
end

-- The tab is made once, the first time the auction house opens (its frame is loaded on demand).
local function createTab()
  if ui or not AuctionHouseFrame then return end
  local lib = LibStub and LibStub("LibAHTab-1-0", true)
  if not lib or lib:DoesIDExist(TAB_ID) then return end
  local frame = CreateFrame("Frame", nil, AuctionHouseFrame)
  frame:SetPoint("TOPLEFT", AuctionHouseFrame, "TOPLEFT", 10, -28)
  frame:SetPoint("BOTTOMRIGHT", AuctionHouseFrame, "BOTTOMRIGHT", -10, 28)
  ui = build(frame)
  frame:SetScript("OnShow", function() ns.safe(redraw) end)
  frame:SetScript("OnHide", function() ns.safe(dropEdit) end)
  lib:CreateTab(TAB_ID, frame, L.tab)
end

ns.On("PLAYER_INTERACTION_MANAGER_FRAME_SHOW", function(kind)
  local E = Enum and Enum.PlayerInteractionType
  if E and kind == E.Auctioneer then ns.safe(createTab) end
end)
ns.On("AUCTION_HOUSE_SHOW", function() ns.safe(createTab) end)
ns.On("BAG_UPDATE_DELAYED", function() ns.safe(redraw) end)
Q.onChange(function() redraw() end)                        -- Queue calls its listeners through ns.safe
ns.Save.onChange(redraw)                                   -- one more unsaved entry: "Save (N)"

-- key bindings: only while the tab is open; the first open row, top-down (the marked one). While the game's dialog
-- waits, a key that cannot act says so (Skip on the row that waits still skips it).
local function keyRow(fn, isPost)
  if not (ui and ui.frame:IsVisible()) then return end
  ns.safe(function()
    endTyping()
    local i = Q.Next()
    if not i then return end
    local ok = focus(i)
    if (Q.State()) == "confirm" and (isPost or not ok) then
      waiting = true
      redraw()
      return
    end
    if ok then fn() end
  end)
end
function FMITracker.sellPost() keyRow(function() Q.Post(true) end, true) end
function FMITracker.sellSkip() keyRow(Q.Skip, false) end
FMITracker.sellUI = function() return ui end
