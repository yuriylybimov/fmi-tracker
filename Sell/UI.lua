-- FMI Tracker: the FMI tab at the auction house (LibAHTab, so the bags stay untainted), built from the UI kit
-- (UI/Kit.lua, docs/ui-kit.md): every element is the kit's, nothing is styled here. It only shows ns.Queue and forwards
-- clicks and keys to it: prices, warnings, deposits, durations and states come from Sell/Queue.lua and Sell/Price.lua.
-- Every visible text is in ns.L (Locale.lua). Owner-approved layout v4 (22 Nov 2026):
--   left:    the side list: SELL FROM All bags, the app's lists (Watch); OTHER Vendor pays more (its tooltip says
--            why), Hidden, Posted today, each with its count. A click shows that source or group (Queue.SetView).
--   top:     the item card of the current row: icon, name, status word (its tooltip: a sentence, the app data notes),
--            Price (+ % of usual; grey until the live search), Quantity, Duration, Deposit, Vendor, Disenchant, You get;
--            Edit opens the fields (gold / silver / copper, quantity + Max) beside Duration (the edition's three, a
--            click sets it) and Deposit; Deposit and You get follow the typing (Queue.Preview): Enter applies both
--            fields, Esc restores the card, its duration too (Queue.Snapshot / Restore). The fields always show what
--            Post sends: filled when Edit opens, dropped when the card changes or is not ready, and Post / Skip /
--            another click apply them first.
--   below:   To sell (N) | Lots. To sell: Item, Qty, Price, % usual (hidden when no row has a usual price), You get,
--            Info (why the price, only when it deserves attention; hidden when no row has any); done rows under
--            "Done"; a click opens the row on the card, a right-click never sells it (in Hidden: sells it again).
--            Lots: the current item's live lots; a click on a level sets its price beside that level.
--   bottom:  the action bar (K.ActionBar, K.PlaceBar): "Posted X / N", Skip, Post ("Post anyway" on a blocking
--            warning; disabled with the reason when the card is not ready). Save (N) at the top right, only while
--            something is unsaved or the app's prices are stale.
--   empty:   instead of the card and the table: nothing sellable in the bags; a list with none of its items in the bags
--            (and where they are); an empty group. The auction house not answering (Queue "stuck") keeps the side list
--            and the table: the card area says it, Post and Skip say why they wait, and the card is searched again
--            when the game is ready. A search with no answer while the game is ready is that row's error only.
-- The tab does not scan: opening it starts the queue (Queue.Start), which searches the current item only.
-- Key bindings (Bindings.xml): FMITracker.sellPost() / sellSkip() are the two buttons; the Post key never posts on a
-- blocking warning (Queue.Post(true)).
local _, ns = ...
local L, Q, S, K = ns.L, ns.Queue, ns.Sell, ns.Kit

local TAB_ID = "FMITrackerSell"
local SIDE_W, LABEL_W, CARD_H = 176, 64, 128      -- the side list fits its longest name ("Vendor pays more")
local ui                                  -- the screen, once it is completely built (K.BuildOnce)
local editing                             -- {entry, snap} while the card's fields are open
local shown                               -- the entry the card showed last (it says "Posted" when nothing is left)
local tab = "queue"                       -- the switch: "queue" (To sell) | "lots"
local drawing = false                     -- a redraw is running

BINDING_HEADER_FMITRACKER = L.bindHeader
BINDING_NAME_FMITRACKER_POST = L.bindPost
BINDING_NAME_FMITRACKER_SKIP = L.bindSkip

local coins = ns.coins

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

local function blocking(ws)
  for _, w in ipairs(ws or {}) do if S.Blocking(w.code) then return true end end
  return false
end

local function pctOf(price, usual)
  if not (price and usual and usual > 0) then return nil end
  return math.floor(price * 100 / usual + 0.5)
end
local function pctText(v) return L.pct:format(v) end

-- Why the row has its price, in plain words, only when it deserves attention (a mark on nearly every row says
-- nothing): the plain proposals, matching the lowest other lot (commodities) or one minimum step under it (items: 1c,
-- Retail 1s), have no text (nil); "Undercutting" only when the price is more than that step under the lowest.
local function infoOf(e, isCur, st)
  local r, s = e.result, e.summary or {}
  if r then return r.state == "posted" and L.info.posted or L.info.skipped end
  if isCur and st == "gone" then return L.info.gone end
  if e.err then return e.err == "noanswer" and L.info.noAnswer or L.info.noPrices end
  if not s.price then return L.info.setPrice end
  local codes = {}
  for _, w in ipairs(s.warnings or {}) do codes[w.code] = w end
  if codes.vendor then return L.info.vendor end
  if (codes.below_min or codes.cheap) and s.usual and s.usual > 0 then
    return L.info.below:format(math.floor((1 - s.price / s.usual) * 100 + 0.5))
  end
  local step = Q.Edition() == "retail" and 100 or 1
  if s.low and s.price < s.low - step and s.reason ~= "own" then return L.info.undercut end   -- own: ours is lowest
  if s.edited then return L.info.manual end
  if codes.bait or s.reason == "bait" then return L.info.bait end
  if s.reason == "own" then return L.info.own end
  if codes.own then return L.info.ownListed end
  if codes.slow then return L.info.slow end
  if s.reason == "similar" then return L.info.similar:format(s.similar or 0) end
  if s.reason == "usual" then return s.from and L.info.usual or L.info.appUsual end
  if codes.stale then return L.info.stale end
  return nil
end

-- the row's name (a variant's own; the game's while it loads), quality and icon
local function nameOf(e)
  local name, q, icon = K.ItemInfo(e.itemId)
  if e.name and e.name ~= "" then name = e.name end
  return name, e.quality or q, icon
end

-- The notes on the app's data, for the status word's tooltip.
local function notes()
  local d = ns.appData()
  if next(d) == nil then return L.notes.noData end
  local v = tonumber(d.v)
  local e = Q.Entries()[1]
  if e and e.app and e.app.otherHouse then return L.notes.otherHouse end
  if not v or v < 2 then return L.notes.oldFormat end
  return nil
end

-- ---------------------------------------------------------------- the card's fields

local function editWidgets()
  return { ui.price, ui.qty, ui.priceLabel, ui.qtyLabel, ui.durLabel, ui.dur, ui.depLabel, ui.dep }
end

local function showFields(on)
  for _, w in ipairs(editWidgets()) do w:SetShown(on) end
end

-- While typing: the duration, Deposit and You get the typed numbers would give (Queue.Preview); nothing is applied.
local function preview()
  if not editing then return end
  local p = Q.Preview(ui.price:GetValue(), ui.qty:GetValue())
  if not p then return end
  ui.dur:Select(p.duration)
  ui.dep:SetValue(p.deposit)
  ui.card:SetYouGet(p.net)
end

local function closeEdit()
  if not editing then return end
  editing = nil
  for _, b in pairs(ui.price.boxes) do if b:HasFocus() then b:ClearFocus() end end
  if ui.qty.box:HasFocus() then ui.qty.box:ClearFocus() end
  showFields(false)
end

local redraw

-- Enter in either field, Max, or Edit again: both fields go to the card it was opened for.
local function applyEdit()
  local c = Q.Current()
  local was = editing
  if not (was and c and c.entry == was.entry and Q.State() == "ready") then
    closeEdit()
    return redraw()
  end
  local p, n = ui.price:GetValue(), ui.qty:GetValue()
  closeEdit()
  if n and n ~= c.qty then Q.Set("qty", n) end
  if p ~= c.price then Q.Set("price", p) end
  redraw()
end

-- Esc in either field: the card as it was when Edit opened.
local function cancelEdit()
  local snap = editing and editing.snap
  closeEdit()
  if not (snap and Q.Restore(snap)) then redraw() end
end

-- Post, Skip, a row, a level or a source first ends any typing: what was typed is applied, so the fields showed what
-- gets posted.
local function endTyping() if editing then applyEdit() end end

-- A duration in the Edit form: the card takes it at once (Queue.Set); what is typed stays in the fields, Esc undoes
-- all of it.
local function durationClick(h)
  if not editing then return end
  if not Q.Set("duration", h) then redraw() end
end

local function editClick()
  if editing then return applyEdit() end
  local c = Q.Current()
  if not c or Q.State() ~= "ready" then return end
  editing = { entry = c.entry, snap = Q.Snapshot() }
  ui.price:SetValue(c.price)
  ui.qty:SetMax(c.entry.qty)
  ui.qty:SetValue(c.qty)
  redraw()
  ui.price:Focus()
end

-- ---------------------------------------------------------------- drawing

local function drawSide()
  local n = Q.Counts()
  local items = { { section = L.side.sellFrom }, { id = "bags", name = L.side.bags, count = n.bags } }
  for _, l in ipairs(Q.Lists()) do items[#items + 1] = { id = l.id, name = l.name, count = n[l.id] or 0 } end
  items[#items + 1] = { section = L.side.other }
  for _, g in ipairs({ "vendor", "hidden", "posted" }) do
    items[#items + 1] = { id = g, name = L.side[g], count = n[g] or 0, tip = L.sideTip[g] }
  end
  ui.side:SetItems(items)
  ui.side:Select(Q.View())
end

local function cardFields(c, e)
  local d = ns.appData()
  local de = type(d.de) == "table" and type(d.de[e.itemId]) == "table" and tonumber(d.de[e.itemId][1]) or nil
  local p = pctOf(c.price, c.usual)
  local out = {
    { label = L.card.price, value = c.price, money = true, muted = not c.checked or c.proposal.reason == "similar",
      note = p and pctText(p) or nil },
    { label = L.card.qty, value = c.qty },
    { label = L.card.duration, value = c.duration and L.hours:format(c.duration) or nil },
    { label = L.card.deposit, value = c.deposit, money = true },
  }
  if c.vendor then out[#out + 1] = { label = L.card.vendor, value = c.vendor, money = true } end
  if de and de > 0 then out[#out + 1] = { label = L.card.de, value = de, money = true } end
  return out
end

local STATUS = { ready = { "ready", "on" }, checking = { "checking", "on" }, confirm = { "waiting", "off" },
                 gone = { "gone", "off" }, error = { "error", "off" } }

local function drawCard(st)
  local c, card = Q.Current(), ui.card
  if editing and not (c and c.entry == editing.entry and st == "ready") then closeEdit() end
  local note = notes()
  if not c then
    local last = shown and shown.result and shown.result.state == "posted" and Q.IndexOf(shown) and shown or nil
    if last then
      local r = last.result
      card:SetItem(last.itemId, last.name ~= "" and last.name or nil)
      card:SetStatus(L.status.posted, "off", L.tips.posted)
      card:SetFields({ { label = L.card.price, value = r.price, money = true }, { label = L.card.qty, value = r.qty },
                       { label = L.card.duration, value = r.duration and L.hours:format(r.duration) or nil },
                       { label = L.card.deposit, value = r.deposit, money = true } })
      card:SetYouGet(r.net)
    else
      card:SetItem(nil)
      card:SetStatus(L.status.idle, "off", L.tips.idle)
      card:SetFields({})
      card:SetYouGet(nil)
    end
    card.edit:SetDisabled(L.why.edit)
    return
  end
  local e = c.entry
  shown = e
  card:SetItem(e.itemId, e.name ~= "" and e.name or nil)
  local word = STATUS[st] or { "idle", "off" }
  if st == "error" and c.err == "noanswer" then word = { "noAnswer", "off" } end
  local tip = L.tips[word[1]]
  if not c.checked then tip = tip .. " " .. L.tips.estimate end
  if note then tip = tip .. " " .. note end
  card:SetStatus(L.status[word[1]], word[2], tip)
  card:SetFields(editing and {} or cardFields(c, e))
  card:SetYouGet(c.net)
  card.edit:SetDisabled(st ~= "ready" and L.why.edit or nil)
  showFields(editing ~= nil)
  preview()
end

local function queueRows(st)
  local c = Q.Current()
  local cur = c and c.entry
  local out, anyUsual, anyInfo = {}, false, false
  if Q.View() == "posted" then
    for _, p in ipairs(Q.PostedToday()) do
      local name, q, icon = K.ItemInfo(p.itemId)
      out[#out + 1] = { name = (p.name and p.name ~= "") and p.name or name, quality = q, icon = icon, qty = p.qty,
                        price = p.price, info = L.info.posted, state = "done" }
    end
    return out, false, #out > 0
  end
  for _, e in ipairs(Q.Rows()) do
    local s, r = e.summary or {}, e.result
    local name, q, icon = nameOf(e)
    local row = { entry = e, name = name, quality = q, icon = icon, qty = s.qty or e.qty, price = s.price, net = s.net,
                  info = infoOf(e, e == cur, st) }
    if r then
      row.qty, row.price, row.net, row.state = r.qty or row.qty, r.price, r.net, "done"
    else
      if e == cur then row.state = "current" end
      -- grey until its live search, and a price taken from the item's other suffixes always
      if not s.checked or s.reason == "similar" then row.muted = { price = true, net = true } end
    end
    row.pct = pctOf(row.price, s.usual)
    if s.usual then anyUsual = true end
    if row.info then anyInfo = true end
    out[#out + 1] = row
  end
  return out, anyUsual, anyInfo
end

local function lotRows(c)
  local out = {}
  local book = c and c.checked and c.book
  for k, lv in ipairs(book and book.levels or {}) do
    out[k] = { level = lv, price = lv.price, avail = lv.units, pct = pctOf(lv.price, c.usual),
               own = lv.own and L.yours or nil }
  end
  return out
end

local columnShown = {}                    -- [table] = {[key] = shown}: a column is laid out again only when it changes
local function showColumn(t, key, on)
  local seen = columnShown[t] or {}
  columnShown[t] = seen
  if seen[key] == on then return end
  seen[key] = on
  t:ShowColumn(key, on)
end

local function drawTables(st)
  local rows, anyUsual, anyInfo = queueRows(st)
  local open = 0
  for _, r in ipairs(rows) do if r.state ~= "done" then open = open + 1 end end
  ui.switch.words[1].label:SetText(L.toSell:format(open))
  ui.switch:Select(tab)
  ui.queue:SetShown(tab == "queue")
  ui.lots:SetShown(tab == "lots")
  showColumn(ui.queue, "pct", anyUsual)
  showColumn(ui.queue, "info", anyInfo)                    -- no row with INFO text: the others get the width
  ui.queue:SetRows(rows)
  local c = Q.Current()
  showColumn(ui.lots, "pct", c ~= nil and c.usual ~= nil)
  ui.lots:SetRows(lotRows(c))
end

local function drawBar(st)
  local c = Q.Current()
  local reason
  if st == "stuck" then reason = L.why.stuck
  elseif not c then reason = L.why.none
  elseif st == "checking" then reason = L.why.checking
  elseif st == "confirm" then reason = L.why.confirm
  elseif st == "error" then reason = c.err == "noanswer" and L.why.noAnswer or L.why.error
  elseif st == "gone" then reason = L.why.gone
  elseif st ~= "ready" then reason = L.why.none
  elseif not S.ValidPrice(c.price, c.edition) then reason = L.why.price end
  ui.post:SetLabel((c and blocking(c.warnings)) and L.postAnyway or L.post)
  ui.post:SetDisabled(reason)
  ui.skip:SetDisabled((st == "stuck" and L.why.stuck) or (not c and L.why.skip) or nil)
  local total, posted = 0, 0
  if Q.View() ~= "posted" then
    for _, e in ipairs(Q.Rows()) do
      total = total + 1
      if e.result and e.result.state == "posted" then posted = posted + 1 end
    end
  end
  ui.bar.progress:Set(posted, total, L.progress:format(posted, total))
end

local function whereText(w)
  local E, parts = L.empty, {}
  if w.bank > 0 then parts[#parts + 1] = E.bank:format(w.bank) end
  if w.mail > 0 then parts[#parts + 1] = E.mail:format(w.mail) end
  if w.account > 0 then parts[#parts + 1] = E.account:format(w.account) end
  for _, ch in ipairs(w.chars) do parts[#parts + 1] = E.char:format(ch.name, ch.n) end
  if #parts == 0 then return E.nowhere end
  return E.where:format(table.concat(parts, ", "))
end

-- Which empty state the view needs, if any: its title, sentence, button (or nil), status word and tone. Stuck with rows
-- to show is not one: the rows stay and the card area says it (ui.stuck).
local function emptyCase(st)
  local E, v = L.empty, Q.View()
  if v == "posted" then
    if #Q.PostedToday() == 0 then return E.postedTitle, E.postedText, E.showAll, "idle", "off" end
    return nil
  end
  if #Q.Rows() > 0 then return nil end
  if st == "stuck" then return E.stuckTitle, E.stuckText, nil, "stuck", "warn" end
  if #Q.Entries() == 0 then return E.noneTitle, E.noneText, nil, "idle", "off" end
  if v == "vendor" then return E.vendorTitle, E.vendorText, E.showAll, "idle", "off" end
  if v == "hidden" then return E.hiddenTitle, E.hiddenText, E.showAll, "idle", "off" end
  for _, l in ipairs(Q.Lists()) do
    if l.id == v then return E.listTitle:format(l.name), whereText(Q.Where(v)), E.showAll, "idle", "off" end
  end
  return E.restTitle, E.restText, nil, "idle", "off"          -- every row is hidden or under Vendor pays more
end

local function draw()
  local st = Q.State()
  drawSide()
  drawBar(st)
  local title, text, button, word, tone = emptyCase(st)
  local empty = title ~= nil
  local stuckCard = st == "stuck" and not empty          -- the rows stay; the card area says the game is not answering
  ui.empty:SetShown(empty)
  ui.stuck:SetShown(stuckCard)
  ui.card:SetShown(not empty and not stuckCard)
  ui.list:SetShown(not empty)
  if empty then
    closeEdit()
    local E = ui.empty
    E.title:SetText(title)
    E.text:SetText(text)
    E.status:Set(L.status[word], tone, L.tips[word])
    E.button:SetShown(button ~= nil)
    if button then E.button:SetLabel(button) end
  else
    if stuckCard then closeEdit() else drawCard(st) end
    drawTables(st)
  end
  local n, stale = ns.unsaved(), ns.Save.stale()
  ui.save:SetShown(n > 0 or stale)
  ui.save:SetLabel(n > 0 and L.saveN:format(n) or L.loadPrices)
end

redraw = function()
  if drawing or not (ui and ui.frame:IsVisible()) then return end
  drawing = true
  local ok, err = pcall(draw)
  drawing = false
  if not ok then error(err, 0) end
end

-- ---------------------------------------------------------------- what clicks and keys do

local function postClick()
  local c = Q.Current()
  if not c then return end
  local wasBlock = blocking(c.warnings)
  endTyping()
  c = Q.Current()
  if not c or Q.State() ~= "ready" then return redraw() end
  -- what was just typed made it a blocking warning: the button says "Post anyway" now, the next click posts
  if blocking(c.warnings) and not wasBlock then return redraw() end
  Q.Post(false)                                       -- a click may post on any warning
end

local function skipClick()
  endTyping()
  Q.Skip()
end

local function rowClick(row, _, button)
  local e = row.entry
  if not e then return end
  endTyping()
  local i = Q.IndexOf(e)
  if not i then return end
  if button == "RightButton" then return Q.Never(i, Q.GroupOf(e) ~= "hidden") end
  Q.Open(i)
end

local function rowEnter(row, widget)
  local e, lines = row.entry, {}
  if e then
    if not e.result then
      for _, w in ipairs(e.summary and e.summary.warnings or {}) do lines[#lines + 1] = warnText(w) end
      lines[#lines + 1] = L.rowTip.open
    end
    lines[#lines + 1] = Q.GroupOf(e) == "hidden" and L.rowTip.again or L.rowTip.never
  end
  K.Tip(widget, row.name ~= "" and row.name or row.info, lines)
end

local function lotClick(row)
  if not row.level then return end
  endTyping()
  local c = Q.Current()
  if not (c and c.checked and Q.State() == "ready") then return end
  for _, lv in ipairs(c.book.levels or {}) do
    if lv == row.level then return Q.Set("price", S.Beside(c.book, lv, c.edition)) end
  end
end

local function onShow()
  local st = Q.State()
  if st == "idle" or st == "closed" or st == "stuck" then Q.Start() else redraw() end
end

-- ---------------------------------------------------------------- building

local function build(track)
  local f = track(CreateFrame("Frame", nil, AuctionHouseFrame))
  f:SetAllPoints(AuctionHouseFrame)
  local u = { frame = f }
  -- the action bar across the bottom: progress, Skip, Post (the layout every screen uses)
  u.bar = K.ActionBar(f, { { kind = "secondary", label = L.skip, width = 92, onClick = function() ns.safe(skipClick) end },
                           { kind = "primary", label = L.post, width = 112, onClick = function() ns.safe(postClick) end } })
  -- inside the auction house the bar starts right of Blizzard's gold display (bottom left; Retail and Forever)
  local money = rawget(AuctionHouseFrame, "MoneyFrameBorder")
  K.PlaceBar(f, u.bar, type(money) == "table" and money or nil)
  u.skip, u.post = u.bar.buttons[1], u.bar.buttons[2]
  -- left: the side list, the full height
  u.sideInset = K.Inset(f)
  u.sideInset:SetPoint("TOPLEFT", K.PAD, -K.TOP)
  u.sideInset:SetPoint("BOTTOMLEFT", K.PAD, K.BOTTOM)
  u.sideInset:SetWidth(SIDE_W)
  u.side = K.SideList(u.sideInset)
  u.side:SetPoint("TOPLEFT", K.PAD, -K.PAD)
  u.side:SetPoint("BOTTOMRIGHT", -K.PAD, K.PAD)
  u.side.onSelect = function(id) ns.safe(function() endTyping(); Q.SetView(id) end) end
  -- right: the card on top, To sell | Lots below; the empty state over both
  local x = K.PAD + SIDE_W + K.PAD
  u.card = K.ItemCard(f)
  u.card:SetPoint("TOPLEFT", x, -K.STRIP)
  u.card:SetPoint("TOPRIGHT", -K.PAD, -K.STRIP)
  u.card.edit:SetScript("OnClick", function() ns.safe(editClick) end)
  u.priceLabel = K.Text(u.card, "hint", L.card.price)
  u.priceLabel:SetPoint("TOPLEFT", K.PAD, -52)
  u.priceLabel:SetWidth(LABEL_W)
  local typed = { onApply = function() applyEdit() end, onCancel = function() cancelEdit() end,
                  onChange = function() preview() end }
  u.price = K.MoneyField(u.card, typed)
  u.price:SetPoint("TOPLEFT", K.PAD + LABEL_W + K.PAD, -48)
  u.qtyLabel = K.Text(u.card, "hint", L.card.qty)
  u.qtyLabel:SetPoint("TOPLEFT", K.PAD, -80)
  u.qtyLabel:SetWidth(LABEL_W)
  u.qty = K.QtyField(u.card, typed)
  u.qty:SetPoint("TOPLEFT", K.PAD + LABEL_W + K.PAD, -76)
  -- the second label column of the Edit form: Duration (the edition's durations) beside Price, Deposit beside Quantity
  local x2 = K.PAD + LABEL_W + K.PAD + 172 + K.MARGIN
  u.durLabel = K.Text(u.card, "hint", L.card.duration)
  u.durLabel:SetPoint("TOPLEFT", x2, -52)
  u.durLabel:SetWidth(LABEL_W)
  local durations = {}
  for _, h in ipairs(S.Durations(Q.Edition())) do durations[#durations + 1] = { id = h, label = L.hours:format(h) } end
  u.dur = K.Switch(u.card, durations)
  u.dur:SetPoint("TOPLEFT", x2 + LABEL_W + K.PAD, -52)
  u.dur.onSelect = function(h) ns.safe(durationClick, h) end
  u.depLabel = K.Text(u.card, "hint", L.card.deposit)
  u.depLabel:SetPoint("TOPLEFT", x2, -80)
  u.depLabel:SetWidth(LABEL_W)
  u.dep = K.Money(u.card, { justify = "LEFT" })
  u.dep:SetPoint("TOPLEFT", x2 + LABEL_W + K.PAD, -80)
  u.list = K.Inset(f)
  u.list:SetPoint("TOPLEFT", x, -(K.STRIP + CARD_H + K.PAD))
  u.list:SetPoint("BOTTOMRIGHT", -K.PAD, K.BOTTOM)
  u.switch = K.Switch(u.list, { { id = "queue", label = L.toSell:format(888) }, { id = "lots", label = L.lots } })
  u.switch:SetPoint("TOPLEFT", K.PAD, -K.PAD)
  u.switch.onSelect = function(id)
    tab = id
    ns.safe(redraw)
  end
  u.queue = K.Table(u.list, {
    { key = "name", title = L.col.item, icon = true, flex = true, width = 120 },
    { key = "qty", title = L.col.qty, align = "RIGHT", width = 32 },
    { key = "price", title = L.col.price, align = "RIGHT", money = true },
    { key = "pct", title = L.col.pct, align = "RIGHT", format = pctText },
    { key = "net", title = L.col.get, align = "RIGHT", money = true },          -- what you get: plain, unsigned
    { key = "info", title = L.col.info, width = 64 },
  }, 10, { doneLabel = L.done })
  u.queue:SetPoint("TOPLEFT", K.PAD, -32)
  u.queue:SetPoint("BOTTOMRIGHT", -K.PAD, K.PAD)
  u.queue.onRowClick = function(row, i, button) ns.safe(rowClick, row, i, button) end
  u.queue.onRowEnter = function(row, widget) ns.safe(rowEnter, row, widget) end
  u.lots = K.Table(u.list, {
    { key = "price", title = L.col.price, align = "RIGHT", money = true },
    { key = "avail", title = L.col.avail, align = "RIGHT" },
    { key = "pct", title = L.col.pct, align = "RIGHT", format = pctText },
    { key = "own", title = L.col.own, flex = true, width = 64 },
  }, 10)
  u.lots:SetPoint("TOPLEFT", K.PAD, -32)
  u.lots:SetPoint("BOTTOMRIGHT", -K.PAD, K.PAD)
  u.lots.onRowClick = function(row) ns.safe(lotClick, row) end
  u.lots:Hide()
  u.empty = K.EmptyState(f, L.status.idle, "", "", L.empty.showAll, function()
    endTyping()
    Q.SetView("bags")
  end)
  u.empty:SetPoint("TOPLEFT", x, -K.STRIP)
  u.empty:SetPoint("BOTTOMRIGHT", -K.PAD, K.BOTTOM)
  u.empty:Hide()
  -- the auction house not answering: in the card's place, the table stays below it
  u.stuck = K.EmptyState(f, L.status.stuck, L.empty.stuckTitle, L.empty.stuckText, L.empty.showAll, nil)
  u.stuck:SetPoint("TOPLEFT", x, -K.STRIP)
  u.stuck:SetPoint("TOPRIGHT", -K.PAD, -K.STRIP)
  u.stuck:SetHeight(CARD_H)
  u.stuck.status:Set(L.status.stuck, "warn", L.tips.stuck)
  u.stuck.button:Hide()
  u.stuck:Hide()
  -- Save (N): small, at the top right beside the title (only while something is unsaved or the app data is stale)
  u.save = K.Button(f, "secondary", L.saveN:format(0), function() ns.Save.now() end)
  u.save:SetPoint("TOPRIGHT", -32, -4)
  u.save:Hide()
  for _, w in ipairs({ u.price, u.qty, u.priceLabel, u.qtyLabel, u.durLabel, u.dur, u.depLabel, u.dep }) do
    w:Hide()                                                                          -- shown by Edit only
  end
  return u
end
local built = K.BuildOnce(build)

-- The tab is made once, the first time the auction house opens (its frame is loaded on demand).
local function createTab()
  if ui or not AuctionHouseFrame then return end
  local lib = LibStub and LibStub("LibAHTab-1-0", true)
  if not lib or lib:DoesIDExist(TAB_ID) then return end
  local u = built()
  if not u then return end                             -- the build said why; the next visit tries again
  ui = u
  u.frame:HookScript("OnShow", function() ns.safe(onShow) end)       -- hooks: K.PlaceBar measures on show too
  u.frame:HookScript("OnHide", function() ns.safe(closeEdit) end)
  lib:CreateTab(TAB_ID, u.frame, L.tab)
end

ns.On("PLAYER_INTERACTION_MANAGER_FRAME_SHOW", function(kind)
  local E = Enum and Enum.PlayerInteractionType
  if E and kind == E.Auctioneer then ns.safe(createTab) end
end)
ns.On("AUCTION_HOUSE_SHOW", function() ns.safe(createTab) end)
ns.On("BAG_UPDATE_DELAYED", function() ns.safe(redraw) end)
-- names and icons arriving: one redraw a moment later, however many come (thousands while the full scan loads them)
local soon = false
ns.On("GET_ITEM_INFO_RECEIVED", function()
  if soon or not (ui and ui.frame:IsVisible()) then return end
  soon = true
  C_Timer.After(0.2, function()
    soon = false
    ns.safe(redraw)
  end)
end)
Q.onChange(function() redraw() end)                        -- Queue calls its listeners through ns.safe
ns.Save.onChange(redraw)                                   -- one more unsaved entry: "Save (N)"

-- key bindings: only while the tab is open; they are the action bar's buttons (a disabled one does nothing)
local function visible() return ui ~= nil and ui.frame:IsVisible() end
function FMITracker.sellPost()
  if not visible() then return end
  ns.safe(function()
    if not ui.post:IsEnabled() then return end
    endTyping()
    Q.Post(true)                                      -- never on a blocking warning
  end)
end
function FMITracker.sellSkip()
  if not visible() then return end
  ns.safe(function()
    if ui.skip:IsEnabled() then skipClick() end
  end)
end
FMITracker.sellUI = function() return ui end
