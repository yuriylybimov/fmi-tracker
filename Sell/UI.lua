-- FMI Tracker: Sell from Watch, the screen: the "FMI" tab at the auction house (LibAHTab, so the bags stay untainted).
-- It only shows ns.Queue and forwards clicks and keys to it: prices, warnings, deposits, durations and states all come
-- from Sell/Queue.lua and Sell/Price.lua. Every visible text is in ns.L (Locale.lua).
--   top:    "Sell from Watch"   "Bags: N of M Watch items"   [Scan] (or "Scan 4 / 12" while scanning)
--   list:   one row per entry: name, xqty, price, mark (ok / ! / posted / skipped / gone); a click opens its card;
--           the mouse wheel scrolls when there are more entries than rows
--   card:   name, the app's data in one line, up to 5 price levels, Post [qty] at [g][s][c] for [2 h][8 h][24 h],
--           deposit and what you get, one warning sentence (the others behind "i"), a state note, [Post] [Skip]
--   one sentence instead when there is nothing to do (no app data, empty Watch, none in the bags, the AH not answering)
-- The tab does not scan by itself: the Scan button starts the queue. Key bindings (Bindings.xml): FMITracker.sellPost()
-- posts like a click but never on a blocking warning; FMITracker.sellSkip().
local _, ns = ...
local L, Q, S = ns.L, ns.Queue, ns.Sell
local coins = ns.coins

local TAB_ID = "FMITrackerSell"
local ROWS, ROW_H = 8, 18
local SKIPPABLE = { ready = true, confirm = true, gone = true, error = true, refreshing = true }
local SCANNABLE = { idle = true, done = true, closed = true, stuck = true }   -- a scan never drops a running queue
local GREY = "|cff9d9d9d"
local ui                                  -- the widgets, made once when the auction house first opens
local offset, lastCur = 0, nil            -- the list's scroll position, and the entry the list last followed
local shownEntry, shownState              -- the card the boxes were last filled from, and its state then
local drawing = false                     -- a redraw is running (ClearFocus inside it asks for another)
local BOXES = { "qty", "gold", "silver", "copper" }

BINDING_HEADER_FMITRACKER = L.bindHeader
BINDING_NAME_FMITRACKER_POST = L.bindPost
BINDING_NAME_FMITRACKER_SKIP = L.bindSkip

local function count(t)
  local n = 0
  if type(t) == "table" then for _ in pairs(t) do n = n + 1 end end
  return n
end

local function distinctItems(entries)
  local seen, n = {}, 0
  for _, e in ipairs(entries) do
    if not seen[e.itemId] then seen[e.itemId], n = true, n + 1 end
  end
  return n
end

local function indexOf(list, v)
  for i, x in ipairs(list) do if x == v then return i end end
  return nil
end

-- One warning as a sentence, with the numbers Price.lua put in it.
local function warnText(w, c)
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

-- Yellow when the card has a warning, else the button's own colour.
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

local function markOf(e, c, state)
  local r = e.result
  if r then return r.state == "posted" and L.markPosted or L.markSkipped end
  if c and e == c.entry then
    if state == "gone" then return L.markGone end
    if state == "error" then return L.markFail end
    if #(c.warnings or {}) > 0 then return L.markWarn end
    if state == "ready" then return L.markOk end
    return ""
  end
  if e.err then return L.markFail end
  local sm = e.summary
  if sm and sm.warn then return L.markWarn end
  if sm and sm.price then return L.markOk end
  return ""
end

local function drawRows(entries, c, state)
  local cur = c and indexOf(entries, c.entry)
  if cur and cur ~= lastCur then                    -- a new card: keep its row in sight
    if cur <= offset then offset = cur - 1 elseif cur > offset + ROWS then offset = cur - ROWS end
  end
  lastCur = cur
  offset = math.max(0, math.min(offset, #entries - ROWS))
  for i = 1, ROWS do
    local row, e = ui.rows[i], entries[offset + i]
    row:SetShown(e ~= nil)
    if e then
      local isCur = c ~= nil and e == c.entry
      local price
      if e.result then price = e.result.price
      elseif isCur then price = c.price
      else price = e.summary and e.summary.price end
      row.index = offset + i
      row.name:SetText(e.name)
      row.qty:SetText(L.qty:format(e.qty))
      row.price:SetText(price and coins(price) or "")
      row.mark:SetText(markOf(e, c, state))
      row.sel:SetShown(isCur)
    end
  end
  ui.position:SetText(cur and L.position:format(cur, #entries) or "")
end

local function anyFocus()
  return ui.gold:HasFocus() or ui.silver:HasFocus() or ui.copper:HasFocus()
end

local function drawCard(c, state)
  ui.name:SetText(c.entry.name)
  local parts = {}
  if c.otherHouse then parts[#parts + 1] = L.otherHouse end
  if c.usual then parts[#parts + 1] = L.usual:format(coins(c.usual)) end
  if c.vendor then parts[#parts + 1] = L.vendor:format(coins(c.vendor)) end
  local hours = S.HoursToSell(c.book, c.price, c.qty, c.perDay)
  if hours then parts[#parts + 1] = L.sells:format(math.ceil(hours)) end
  local v = tonumber(ns.appData().v)
  if not v or v < 2 then parts[#parts + 1] = GREY .. L.oldFormat .. "|r" end     -- the app writes no usual price yet
  ui.data:SetText(table.concat(parts, L.sep))

  local levels = c.book and c.book.levels or {}
  if #levels == 0 then
    ui.levels:SetText(c.book and L.noLots or "")
  else
    local t = {}
    for i = 1, math.min(5, #levels) do
      local lv = levels[i]
      t[i] = L.level:format(coins(lv.price), lv.units) .. (lv.own and (" " .. L.you) or "")
    end
    ui.levels:SetText(L.auctionNow .. "  " .. table.concat(t, "   "))
  end

  -- The boxes always show what Post sends: on another card, outside "ready" and on the way back to it, what was typed
  -- is dropped and the card's numbers are shown again; the player types only while the card is ready.
  local ready = state == "ready"
  local reset = c.entry ~= shownEntry or not ready or shownState ~= "ready"
  shownEntry, shownState = c.entry, state
  for _, k in ipairs(BOXES) do
    local b = ui[k]
    if reset and b:HasFocus() then b:ClearFocus() end
    b:SetEnabled(ready)
  end
  local retail = c.edition == "retail"               -- whole silver only: no copper box
  ui.copper:SetShown(not retail)
  ui.coppericon:SetShown(not retail)
  ui.forHours:ClearAllPoints()
  ui.forHours:SetPoint("LEFT", retail and ui.silvericon or ui.coppericon, "RIGHT", 10, 0)
  if reset or not ui.qty:HasFocus() then ui.qty:SetText(tostring(c.qty or "")) end
  if reset or not anyFocus() then
    local p = c.price
    if p then
      local g, s = math.floor(p / 10000), math.floor(p / 100) % 100
      ui.gold:SetText(g > 0 and tostring(g) or "")
      ui.silver:SetText((g > 0 or s > 0) and tostring(s) or "")
      ui.copper:SetText(tostring(p % 100))
    else
      ui.gold:SetText(""); ui.silver:SetText(""); ui.copper:SetText("")
    end
  end
  local durs = S.Durations(c.edition)
  for i, b in ipairs(ui.dur) do
    local h = durs[i]
    b:SetShown(h ~= nil)
    if h then
      b.hours = h
      b:SetText(L.hours:format(h))
      if h == c.duration then b:LockHighlight() else b:UnlockHighlight() end
    end
  end
  local money = {}
  if c.deposit then money[#money + 1] = L.deposit:format(coins(c.deposit)) end
  if c.net then
    money[#money + 1] = c.net >= 0 and L.youGet:format(coins(c.net)) or L.youLose:format(coins(-c.net))
  end
  ui.deposit:SetText(table.concat(money, L.sep))

  local ws = c.warnings or {}
  ui.warn:SetShown(#ws > 0)
  if ws[1] then ui.warn:SetText(warnText(ws[1], c)) end
  ui.info:SetShown(#ws > 1)

  local note = ""
  if state == "refreshing" then note = L.refreshing
  elseif state == "confirm" then note = L.confirm
  elseif state == "gone" then note = L.gone
  elseif state == "error" then note = L.failed
  elseif not c.price and c.proposal and c.proposal.reason == "none" then note = L.noPrice end
  ui.note:SetText(note)
  ui.note:SetShown(note ~= "")

  local blocking = false
  for _, w in ipairs(ws) do if S.Blocking(w.code) then blocking = true end end
  ui.post:SetText(blocking and L.postAnyway or L.post)
  ui.post:SetEnabled(state == "ready" and S.ValidPrice(c.price, c.edition))
  tint(ui.post, #ws > 0)
  ui.skip:SetEnabled(SKIPPABLE[state] == true)
end

local function draw()
  local state, progress = Q.State()
  local d, c = ns.appData(), Q.Current()
  local entries = (state == "idle" or state == "closed") and Q.Build() or Q.Entries()
  local noApp = next(d) == nil or count(d.watch) == 0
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

  ui.bags:SetShown(not noApp)
  if not noApp then ui.bags:SetText(L.bags:format(distinctItems(entries), count(d.watch))) end
  ui.scan:SetShown(not noApp)
  if state == "scanning" then
    ui.scan:SetText(L.scanning:format(progress.done, progress.total))
  else
    ui.scan:SetText(L.scan)
  end
  ui.scan:SetEnabled(SCANNABLE[state] == true)

  local showList = not noApp and state ~= "stuck" and #entries > 0
  ui.list:SetShown(showList)
  if showList then drawRows(entries, c, state) end
  ui.message:ClearAllPoints()
  ui.message:SetPoint("TOPLEFT", showList and ui.list or ui.frame, showList and "BOTTOMLEFT" or "TOPLEFT", 8,
                      showList and -12 or -48)
  ui.message:SetShown(msg ~= nil)
  if msg then ui.message:SetText(msg) end

  ui.card:SetShown(c ~= nil and not noApp)
  if c and not noApp then drawCard(c, state) else shownEntry, shownState = nil, nil end
end

local function redraw()
  if drawing or not (ui and ui.frame:IsVisible()) then return end
  drawing = true
  local ok, err = pcall(draw)
  drawing = false
  if not ok then error(err, 0) end
end

-- a click on Post or Skip first ends any typing, so the card's own numbers are what gets posted
local function endTyping()
  for _, k in ipairs(BOXES) do
    if ui[k]:HasFocus() then ui[k]:ClearFocus() end
  end
end

-- what the three money boxes say, in copper; all empty: no price
local function readPrice()
  local g, s = ui.gold:GetText() or "", ui.silver:GetText() or ""
  local c = ui.copper:IsShown() and (ui.copper:GetText() or "") or ""
  if g == "" and s == "" and c == "" then return nil end
  return (tonumber(g) or 0) * 10000 + (tonumber(s) or 0) * 100 + (tonumber(c) or 0)
end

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

local function box(parent, w, letters, onChange)
  local e = CreateFrame("EditBox", nil, parent, "InputBoxTemplate")
  e:SetSize(w, 20)
  e:SetAutoFocus(false)
  e:SetNumeric(true)
  e:SetMaxLetters(letters)
  e:SetScript("OnTextChanged", function(self, userInput) if userInput then ns.safe(onChange, self) end end)
  e:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
  e:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
  e:HookScript("OnEditFocusLost", function() ns.safe(redraw) end)
  return e
end

local function coinIcon(parent, file, after)
  local t = parent:CreateTexture(nil, "ARTWORK")
  t:SetTexture(file)
  t:SetSize(13, 13)
  t:SetPoint("LEFT", after, "RIGHT", 2, 0)
  return t
end

local function rule(parent, y)                 -- a thin line across the parent
  local t = parent:CreateTexture(nil, "ARTWORK")
  t:SetColorTexture(1, 1, 1, 0.15)
  t:SetHeight(1)
  t:SetPoint("TOPLEFT", 0, y)
  t:SetPoint("TOPRIGHT", 0, y)
  return t
end

local function build(frame)
  local u = { frame = frame, rows = {}, dur = {} }
  u.title = text(frame, "GameFontNormalLarge")
  u.title:SetPoint("TOPLEFT", 6, -6)
  u.title:SetText(L.title)
  u.scan = button(frame, 120)
  u.scan:SetPoint("TOPRIGHT", -6, -2)
  u.scan:SetText(L.scan)
  u.scan:SetScript("OnClick", function()
    if SCANNABLE[(Q.State())] then ns.safe(Q.Start) end
  end)
  u.bags = text(frame, "GameFontHighlight", "RIGHT")
  u.bags:SetPoint("RIGHT", u.scan, "LEFT", -12, 0)
  u.message = text(frame, "GameFontHighlight")
  u.message:SetWidth(700)

  local list = CreateFrame("Frame", nil, frame)
  u.list = list
  list:SetPoint("TOPLEFT", 0, -30)
  list:SetPoint("TOPRIGHT", 0, -30)
  list:SetHeight(ROWS * ROW_H)
  list:EnableMouseWheel(true)
  list:SetScript("OnMouseWheel", function(_, delta)
    offset = offset - delta
    ns.safe(redraw)
  end)
  rule(frame, -28)
  for i = 1, ROWS do
    local r = CreateFrame("Button", nil, list)
    r:SetHeight(ROW_H)
    r:SetPoint("TOPLEFT", 0, -(i - 1) * ROW_H)
    r:SetPoint("TOPRIGHT", 0, -(i - 1) * ROW_H)
    r:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
    r.sel = r:CreateTexture(nil, "BACKGROUND")
    r.sel:SetAllPoints()
    r.sel:SetColorTexture(1, 0.82, 0, 0.12)
    r.name = text(r)
    r.name:SetPoint("LEFT", 8, 0)
    r.name:SetWidth(300)
    r.qty = text(r, "GameFontHighlight", "RIGHT")
    r.qty:SetPoint("LEFT", 310, 0)
    r.qty:SetWidth(60)
    r.price = text(r, "GameFontHighlight", "RIGHT")
    r.price:SetPoint("LEFT", 380, 0)
    r.price:SetWidth(140)
    r.mark = text(r, "GameFontNormal")
    r.mark:SetPoint("LEFT", 536, 0)
    r.mark:SetWidth(90)
    r:SetScript("OnClick", function(self) if self.index then ns.safe(Q.Open, self.index) end end)
    u.rows[i] = r
  end
  u.position = text(list, "GameFontDisableSmall", "RIGHT")
  u.position:SetPoint("TOPRIGHT", -8, -3)

  local card = CreateFrame("Frame", nil, frame)
  u.card = card
  card:SetPoint("TOPLEFT", list, "BOTTOMLEFT", 0, -10)
  card:SetPoint("BOTTOMRIGHT", 0, 0)
  rule(card, 0)
  u.name = text(card, "GameFontNormal")
  u.name:SetPoint("TOPLEFT", 8, -8)
  u.data = text(card, "GameFontHighlightSmall", "RIGHT")
  u.data:SetPoint("TOPRIGHT", -8, -10)
  u.levels = text(card)
  u.levels:SetPoint("TOPLEFT", 8, -30)
  u.levels:SetWidth(740)

  local postQty = text(card)
  postQty:SetPoint("TOPLEFT", 8, -62)
  postQty:SetText(L.postQty)
  u.qty = box(card, 50, 6, function(self) Q.Set("qty", self:GetText()) end)
  u.qty:SetPoint("LEFT", postQty, "RIGHT", 10, 0)
  local at = text(card)
  at:SetPoint("LEFT", u.qty, "RIGHT", 8, 0)
  at:SetText(L.at)
  local function onPrice() Q.Set("price", readPrice()) end
  u.gold = box(card, 56, 7, onPrice)
  u.gold:SetPoint("LEFT", at, "RIGHT", 10, 0)
  local gi = coinIcon(card, "Interface\\MoneyFrame\\UI-GoldIcon", u.gold)
  u.silver = box(card, 26, 2, onPrice)
  u.silver:SetPoint("LEFT", gi, "RIGHT", 8, 0)
  local si = coinIcon(card, "Interface\\MoneyFrame\\UI-SilverIcon", u.silver)
  u.silvericon = si
  u.copper = box(card, 26, 2, onPrice)
  u.copper:SetPoint("LEFT", si, "RIGHT", 8, 0)
  local ci = coinIcon(card, "Interface\\MoneyFrame\\UI-CopperIcon", u.copper)
  u.coppericon = ci
  local forHours = text(card)
  u.forHours = forHours
  forHours:SetPoint("LEFT", ci, "RIGHT", 10, 0)
  forHours:SetText(L.forHours)
  local prev = forHours
  for i = 1, 3 do
    local b = button(card, 52)
    b:SetPoint("LEFT", prev, "RIGHT", i == 1 and 8 or 2, 0)
    b:SetScript("OnClick", function(self) if self.hours then ns.safe(Q.Set, "duration", self.hours) end end)
    u.dur[i], prev = b, b
  end
  u.deposit = text(card, "GameFontHighlightSmall")
  u.deposit:SetPoint("LEFT", prev, "RIGHT", 12, 0)

  u.info = CreateFrame("Button", nil, card)
  u.info:SetSize(16, 16)
  u.info:SetPoint("TOPLEFT", 8, -94)
  u.info:SetNormalTexture("Interface\\common\\help-i")
  u.info:SetScript("OnEnter", function(self)
    ns.safe(function()
      local c = Q.Current()
      if not (c and GameTooltip) then return end
      GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
      GameTooltip:ClearLines()
      for i = 2, #(c.warnings or {}) do GameTooltip:AddLine(warnText(c.warnings[i], c), 1, 0.82, 0, true) end
      GameTooltip:Show()
    end)
  end)
  u.info:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
  u.warn = text(card, "GameFontNormal")
  u.warn:SetPoint("TOPLEFT", 28, -96)
  u.warn:SetWidth(720)
  u.note = text(card)
  u.note:SetPoint("TOPLEFT", 8, -120)
  u.note:SetWidth(740)

  u.skip = button(card, 90, 24)
  u.skip:SetPoint("BOTTOMRIGHT", -8, 8)
  u.skip:SetText(L.skip)
  u.skip:SetScript("OnClick", function() ns.safe(endTyping); ns.safe(Q.Skip) end)
  u.post = button(card, 120, 24)
  u.post:SetPoint("RIGHT", u.skip, "LEFT", -8, 0)
  u.post:SetText(L.post)
  u.post:SetScript("OnClick", function() ns.safe(endTyping); ns.safe(Q.Post, false) end)       -- a click may post on any warning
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
  lib:CreateTab(TAB_ID, frame, L.tab)
end

ns.On("PLAYER_INTERACTION_MANAGER_FRAME_SHOW", function(kind)
  local E = Enum and Enum.PlayerInteractionType
  if E and kind == E.Auctioneer then ns.safe(createTab) end
end)
ns.On("AUCTION_HOUSE_SHOW", function() ns.safe(createTab) end)
ns.On("BAG_UPDATE_DELAYED", function() ns.safe(redraw) end)
Q.onChange(function() redraw() end)                        -- Queue calls its listeners through ns.safe

-- key bindings: only while the tab is open
function FMITracker.sellPost() if ui and ui.frame:IsVisible() then ns.safe(Q.Post, true) end end
function FMITracker.sellSkip() if ui and ui.frame:IsVisible() then ns.safe(Q.Skip) end end
FMITracker.sellUI = function() return ui end
