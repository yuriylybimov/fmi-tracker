-- FMI Tracker: the FMI tab's queue: every item in the character's bags the auction house takes, one card at a time,
-- Post or Skip. Lists (the app's, else its Watch) filter the rows; there is no scan of its own.
-- ns.Queue.Build() -> entries {key, itemKey, itemId, name, qty, locations = {ItemLocation, ...}, commodity, variant,
--   variantName|nil, link, quality, app, est, estFrom, similar, summary}: every bag item that is not bound, not grey and
--   whose commodity status the game knows; a commodity is one entry for all its stacks, any other item (and a variant)
--   one entry per bag slot; ordered by what it brings (the row's "you get") from the most, never re-sorted while the
--   tab is open. key: the never-sell key (itemId, or "v<itemId>:<suffix>:<itemLevel>" for a variant).
-- Prices before the live search (entry.est, a book of one level, estFrom): the addon's own full scan when it is newer
--   than the app's data, at most 6 h old and read at this auction house (its side; on Retail its realm) ("scan": its
--   real price, else the app's market price ("app"), else its lowest; a plain item the scan did not see has no
--   competition; gear in the bags by its variant name, else the lowest of its other suffixes: "similar", N lots), else
--   the app's market price, else its lowest ("app"), else none. Only the current entry is searched live (ns.Book),
--   when it becomes current and again before Post when its book is older than 60 s; a search still waiting for an
--   entry the player left is dropped, one already sent is waited for when the entry is opened again (never sent twice).
-- Start() (the tab opens): builds the rows, the first open row of the view becomes the card and is searched.
-- States: "idle" (no Start yet), "checking" (the card's live search runs), "ready" (the card can be posted), "error"
--   (its search failed: skip it), "gone" (the items left the bags: skip it), "confirm" (the game asked the player to
--   confirm the post in its own dialog: the card waits for AUCTION_HOUSE_AUCTION_CREATED, or a Skip), "done" (no open
--   row in the view), "closed" (the auction house closed: a new Start is needed), "stuck" (a search got no answer
--   while IsThrottledMessageSystemReady() was false: the auction house stopped answering, so every search is
--   cancelled and none is sent; the rows and the card stay with their scan / app prices; Post, Skip, Open and Set are
--   refused). Stuck ends when the game is ready again: AUCTION_HOUSE_THROTTLED_SYSTEM_READY while the auction house is
--   open, or a Start that sees it ready; then the card is searched again. A search with no answer while the game is
--   ready is that row's error only (err "noanswer": skip it, or open it again later).
-- The view (SetView(id), View()): "bags" (all bags) or "list:<id>" (To sell: not hidden, not under Vendor pays more),
--   "vendor" (Vendor pays more: the vendor pays more than the auction house nets), "hidden" (never sell), "posted"
--   (posted today, from the log; nothing to post there). Rows() -> the view's entries (and the card's), Counts(),
--   Lists(), GroupOf(entry), Never(i, on), Where(listId), PostedToday(). Next() -> the first open row of the view.
-- Current() -> card (Price.lua's card plus entry, proposal, warnings, state, durationIndex, net, otherHouse, err,
--   checked: its prices are live, from).
-- entry.summary = {price, qty, net, usual, warnings, reason, checked, from, similar, edited, low (the lowest other
--   lot in its book)}: what its row shows.
-- After a post or a skip the first open row of the view becomes the card; none left: "done".
-- The duration is the shortest that sells, unless /fmit duration set a fixed one this edition has (DB.opt.duration).
-- Set("price" | "qty" | "duration", value), Post(fromKey), Skip(), Open(i), Summary(), Entries(), IndexOf(entry),
-- Edition(), Snapshot() / Restore(snap) (the card's Esc undoes an edit, its duration too), Preview(price, qty) (what
-- typed numbers would give, the card unchanged), onChange(fn).
-- Post is the only place that posts (PostCommodity / PostItem need a hardware event: the screen calls it from a click
-- or a key binding). Nothing is logged here: Post.lua records what the game confirms.
local _, ns = ...
local Q = {}
ns.Queue = Q
local S = ns.Sell

local FRESH = 60                       -- seconds a book stays good when its card opens or posts
local SCAN_AGE = 6 * 3600              -- a full scan older than this prices no row
local entries, idx, state, gen = {}, 0, "idle", 0
local card, faction
local wasStuck = false                 -- a search timed out with the game not ready (until it is ready again)
local waiting                          -- {e, req}: the live search of the card's entry, until it answers
local pending = {}                     -- [entry] = {e, req}: every search asked and not answered yet (one per entry)
local active = false                   -- the auction house is open (Start ran, no AUCTION_HOUSE_CLOSED since)
local view = "bags"
local lists                            -- Lists(), kept until the next Start
local listeners = {}
local GROUPS = { vendor = true, hidden = true, posted = true }

local function num(x) if type(x) == "number" then return x end return nil end
local function edition() return (WOW_PROJECT_ID == 18) and "forever" or "retail" end

-- The auctioneer's side: Alliance, Horde, or Neutral for the goblin auction houses.
local function houseFaction()
  local f = UnitFactionGroup and UnitFactionGroup("npc")
  if f == "Alliance" or f == "Horde" then return f end
  return "Neutral"
end

local function notify()
  for _, fn in ipairs(listeners) do ns.safe(fn, state) end
end

local function setState(s)
  state = s
  if card then card.state = s end
  notify()
end

-- What the app knows of an entry for the auction house that is open: {usual, perDay, market, low, units, otherHouse}.
local function appFor(entry, fac)
  local d = ns.appData()
  local v = num(d.v) or 1
  if v >= 2 and d.faction ~= fac then return { otherHouse = true } end
  if entry.variant then                -- a variant is priced by its full name only, never like the plain item
    local row = type(d.vn) == "table" and entry.variantName and d.vn[entry.variantName]
    if type(row) ~= "table" then return {} end
    return { usual = v >= 2 and num(row[4]) or nil, market = num(row[1]), low = num(row[2]), units = num(row[3]) }
  end
  local row = type(d.items) == "table" and d.items[entry.itemId]
  if type(row) ~= "table" then return {} end
  return { usual = v >= 2 and num(row[7]) or nil, perDay = num(row[5]), market = num(row[1]), low = num(row[2]),
           units = num(row[3]) }
end

local function vendorOf(itemId)
  local DB = ns.DB()
  local e = DB and type(DB.sell) == "table" and DB.sell[itemId]
  local v = type(e) == "table" and num(e[1])
  if v and v > 0 then return v end
  return nil
end

-- true: a commodity, false: an item, nil: cannot be sold here (bound, or the auction house does not know it).
local function sellable(loc, info)
  local bound = info.isBound
  if C_Item and C_Item.IsBound then
    local ok, b = pcall(C_Item.IsBound, loc)
    if ok then bound = b end
  end
  if bound then return nil end
  local ok, st = pcall(C_AuctionHouse.GetItemCommodityStatus, loc)
  local E = Enum.ItemCommodityStatus
  if not ok or st == nil or st == E.Unknown then return nil end
  return st == E.Commodity
end

-- A variant's full name ("Blade of the Bear"): GetItemInfo(link), else the name in the link itself.
local function itemNameOf(id, link, variant)
  local fromLink = link and link:match("|h%[(.-)%]|h")
  if variant then
    local fn = (C_Item and C_Item.GetItemInfo) or GetItemInfo
    local ok, name = false, nil
    if fn then ok, name = pcall(fn, link) end
    if ok and type(name) == "string" and name ~= "" then return name end
    return fromLink
  end
  local name = ns.itemName(id)
  if name == "" then name = fromLink or "" end
  return name
end

-- fn(itemId, location, info, commodity, variant) for every item in the bags the auction house takes: not bound, not
-- grey (poor quality: the vendor's), its commodity status known.
local function eachSellable(fn)
  ns.Holdings.bagSlots(function(bag, slot, info)
    if info.quality == 0 then return end
    local loc = ItemLocation:CreateFromBagAndSlot(bag, slot)
    local commodity = sellable(loc, info)
    if commodity == nil then return end
    fn(info.itemID, loc, info, commodity, ns.isVariant(info.hyperlink))
  end)
end

local function keyOf(loc, id)
  local AH = C_AuctionHouse
  local ok, key = pcall(AH.GetItemKeyFromItem, loc)
  if ok and type(key) == "table" then return key end
  return AH.MakeItemKey(id)
end

local function neverKey(e)
  if not e.variant then return e.itemId end
  local k = e.itemKey or {}
  return ("v%d:%d:%d"):format(e.itemId, k.itemSuffix or 0, k.itemLevel or 0)
end

-- The realm in a character key: Retail "Name-Realm"; nil on Forever ("Name Surname" carries none).
local function realmOf(key)
  if WOW_PROJECT_ID == 18 or type(key) ~= "string" then return nil end
  return key:match("%-(.+)$")
end

-- The full scan's time when it may price the rows: read at this auction house (FMITrackerDB is account-wide: a scan
-- of the Horde house, or on Retail of another realm, says nothing of this one; a scan with no house recorded is not
-- used), newer than the app's data and at most SCAN_AGE old.
local function scanFresh()
  local at = ns.Scan.at()
  if not at or ns.now() - at > SCAN_AGE then return nil end
  local DB = ns.DB()
  local sc = DB and type(DB.scan) == "table" and DB.scan
  local house = sc and sc.faction
  if house ~= nil and house ~= "Alliance" and house ~= "Horde" then house = "Neutral" end
  if house == nil or house ~= faction then return nil end
  if WOW_PROJECT_ID ~= 18 and realmOf(sc.char) ~= realmOf(ns.char()) then return nil end
  local d = ns.appData()
  if num(d.at) and d.at >= at then return nil end
  return at
end

-- The row's price before its live search: a book of one level (or none: no competition), where it came from, and for
-- "similar" the number of lots of the item's other suffixes it was taken from. Its price is the scan's real price, else
-- the app's market price, the lowest only when neither is known (8d: a bait lowest decided the vendor group).
local function estimate(e)
  local at = scanFresh()
  local function book(levels) return { commodity = e.commodity, at = at or 0, estimate = true, levels = levels } end
  if at then
    if ns.Scan.isGear(e.itemId) then
      local g = ns.Scan.gear(e.itemId)
      local mine = g and g[e.name]
      if mine then return book({ { price = mine[1], units = mine[2] } }), "scan" end
      local low, n = nil, 0
      for _, v in pairs(g or {}) do
        if not low or v[1] < low then low = v[1] end
        n = n + (v[3] or 1)
      end
      if low then return book({ { price = low, units = 1 } }), "similar", n end
      if ns.Scan.gearLooked(e.itemId) then return book({}), "scan" end
    elseif not e.variant then
      local sc = ns.Scan.item(e.itemId)
      if sc then
        -- the real price (a few bait lots cannot fake it), else the app's market price, the lowest only without both:
        -- a bait lowest must not move the row under Vendor pays more before its live search
        local real, market = num(sc[4]), (e.app or {}).market
        if real and real > 0 then return book({ { price = real, units = sc[2] } }), "scan" end
        if market and market > 0 then return book({ { price = market, units = sc[2] } }), "app" end
        return book({ { price = sc[1], units = sc[2] } }), "scan"
      end
      return book({}), "scan"                          -- the scan saw no lot of it
    end
  end
  local app = e.app or {}
  local p = app.market or app.low                      -- the market price first: the lowest may be bait
  if p and p > 0 then return book({ { price = p, units = app.units or 1 } }), "app" end
  return nil, nil
end

local function indexOf(list, v)
  for i, x in ipairs(list) do if x == v then return i end end
  return nil
end

local function depositOf(c)
  local AH, e = C_AuctionHouse, c.entry
  local ok, d
  if e.commodity then
    ok, d = pcall(AH.CalculateCommodityDeposit, e.itemId, c.durationIndex, c.qty)
  else
    ok, d = pcall(AH.CalculateItemDeposit, e.locations[1], c.durationIndex, c.qty)
  end
  if ok then return num(d) end
  return nil
end

-- The duration /fmit duration fixed, when this edition has it; else nil (the shortest that sells).
local function fixedDuration(ed)
  local DB = ns.DB()
  local h = DB and type(DB.opt) == "table" and num(DB.opt.duration)
  if h and indexOf(S.Durations(ed), h) then return h end
  return nil
end

-- Duration (unless the player chose one), deposit, what we get and the warnings, from price and quantity.
local function figures(c)
  if not c.durationSet then
    c.duration = fixedDuration(c.edition) or S.Duration(S.HoursToSell(c.book, c.price, c.qty, c.perDay), c.edition)
  end
  c.durationIndex = indexOf(S.Durations(c.edition), c.duration)
  c.deposit = depositOf(c)
  c.net = c.price and S.Net(c.price, c.qty, c.cut, c.deposit) or nil
  c.warnings = S.Warnings(c)
end

-- the lowest lot of another seller in a book (nil: none)
local function lowestOther(book)
  for _, lv in ipairs(book and book.levels or {}) do
    if not lv.own then return lv.price end
  end
  return nil
end

local function recompute(c)
  figures(c)
  local e = c.entry
  -- what the entry's row shows: the price, what it brings and why
  e.summary = { price = c.price, qty = c.qty, net = c.net, usual = c.usual, warnings = c.warnings,
                reason = c.proposal and c.proposal.reason, checked = c.checked, from = c.from, similar = e.similar,
                low = lowestOther(c.book),
                edited = e.edits ~= nil and e.edits.price ~= nil }
end

local function makeCard(e)
  local app, d = e.app or appFor(e, faction), ns.appData()
  local live = e.book ~= nil
  local c = {
    entry = e, book = e.book or e.est, checked = live, from = live and "live" or e.estFrom, err = e.err,
    edition = edition(), qty = e.qty, cut = S.Cut(faction), usual = app.usual,
    perDay = (not e.variant) and app.perDay or nil, otherHouse = app.otherHouse, vendor = vendorOf(e.itemId),
    state = state,
  }
  if num(d.at) then c.dataAge = ns.now() - d.at end
  for _, lv in ipairs(c.book and c.book.levels or {}) do
    if lv.own then
      c.ownUnits = (c.ownUnits or 0) + (lv.units or 0)
      c.ownPrice = c.ownPrice or lv.price
    end
  end
  local ctx = { usual = c.usual, edition = c.edition }
  c.proposal = S.Propose(c.book, ctx)
  -- gear priced from its other suffixes: so it stays when the live search finds none of its own and the app has no
  -- usual price for it
  if e.estFrom == "similar" and e.est and (not live or c.proposal.reason == "none") then
    c.proposal = S.Propose(e.est, ctx)
    c.proposal.reason = "similar"
  end
  c.price = c.proposal.price
  -- what the player typed on this entry stays when its book is asked again
  local ed = e.edits
  if ed then
    if ed.price then c.price = ed.price[1] end
    if ed.qty then c.qty = math.max(1, math.min(e.qty, ed.qty)) end
    if ed.duration then c.duration, c.durationSet = ed.duration, true end
  end
  recompute(c)
  return c
end

-- ---------------------------------------------------------------- lists, groups, the view

local function listSet(items)
  local set = {}
  if type(items) ~= "table" then return set end
  for k, v in pairs(items) do
    if type(v) == "number" then set[v] = true elseif v and type(k) == "number" then set[k] = true end
  end
  return set
end

-- The app's lists (Data.lua format 2: lists = {[id] = {name, items}}), Watch first; else its Watch as the one list.
-- {id = "list:<id>", name, set = {[itemId] = true}}
function Q.Lists()
  if lists then return lists end
  local d, out = ns.appData(), {}
  if type(d.lists) == "table" and next(d.lists) ~= nil then
    for id, l in pairs(d.lists) do
      if type(l) == "table" then
        out[#out + 1] = { id = "list:" .. tostring(id), key = tostring(id), name = tostring(l.name or id),
                          set = listSet(l.items) }
      end
    end
    table.sort(out, function(a, b)
      if (a.key == "watch") ~= (b.key == "watch") then return a.key == "watch" end
      return a.name:lower() < b.name:lower()
    end)
  elseif type(d.watch) == "table" then
    out[1] = { id = "list:watch", key = "watch", name = ns.L.side.watch, set = listSet(d.watch) }
  end
  lists = out
  return out
end

local function listOf(id)
  for _, l in ipairs(Q.Lists()) do if l.id == id then return l end end
  return nil
end

local function hidden(e)
  local DB = ns.DB()
  return DB ~= nil and type(DB.never) == "table" and DB.never[e.key] == true
end

local function vendorBetter(e)
  for _, w in ipairs(e.summary and e.summary.warnings or {}) do
    if w.code == "vendor" then return true end
  end
  return false
end

-- "hidden" (never sell), "vendor" (the vendor pays more than the auction house nets) or nil (to sell)
function Q.GroupOf(e)
  if hidden(e) then return "hidden" end
  if vendorBetter(e) then return "vendor" end
  return nil
end

local function inView(e)
  local g = Q.GroupOf(e)
  if view == "vendor" or view == "hidden" then return g == view end
  if view == "posted" or g ~= nil then return false end
  if view == "bags" then return true end
  local l = listOf(view)
  return l ~= nil and l.set[e.itemId] == true
end

-- The first entry without a result in the view, top-down; nil when there is none (always in Hidden and Posted today).
function Q.Next()
  if view == "hidden" or view == "posted" then return nil end
  for i, e in ipairs(entries) do
    if not e.result and inView(e) then return i end
  end
  return nil
end

-- The view's entries in the queue's order (done ones too), and the card's entry wherever it belongs now.
function Q.Rows()
  local out, cur = {}, card and card.entry
  for _, e in ipairs(entries) do
    if e == cur or inView(e) then out[#out + 1] = e end
  end
  return out
end

-- ---------------------------------------------------------------- the live search

local onBook                           -- set below (open and onBook call each other)

-- The entry's live search; a search already asked for it (sent, or still waiting its turn) is waited for, never asked
-- again (8d: a row opened again while its search was in flight sent a second one).
local function request(e)
  local had = pending[e]
  if had then
    waiting = had
    return
  end
  local my, w = gen, { e = e }
  waiting, pending[e] = w, w
  w.req = ns.Book.Request(e.itemKey, function(book, err)
    if waiting == w then waiting = nil end
    if pending[e] == w then pending[e] = nil end
    onBook(my, e, book, err)
  end, e.commodity)
end

-- a search still waiting for an entry that is no longer the card is dropped (one already sent runs to its end and
-- stays pending: opening that entry again waits for it)
local function forget(e)
  if waiting and waiting.e ~= e then
    if waiting.req and ns.Book.Forget(waiting.req) and pending[waiting.e] == waiting then pending[waiting.e] = nil end
    waiting = nil
  end
end

local function stale(e) return e.book and ns.now() - (e.book.at or 0) > FRESH end

local function check(e)
  card = makeCard(e)
  setState("checking")
  if not (waiting and waiting.e == e) then request(e) end
end

-- The entry i becomes the card; past the last one the view is done.
local function open(i)
  idx = i
  local e = entries[i]
  forget(e)
  if not e then
    card = nil
    return setState("done")
  end
  if e.book and not stale(e) then
    card = makeCard(e)
    return setState("ready")
  end
  check(e)
end

local function close()
  active = false
  if state == "idle" or state == "closed" then return end
  gen = gen + 1                        -- callbacks of this queue are ignored from now on
  card, waiting, pending = nil, nil, {}
  setState(wasStuck and "stuck" or "closed")
  ns.Book.Cancel("closed")
end

-- A search the server did not answer while IsThrottledMessageSystemReady() stays false: the auction house stopped
-- answering (measured in the game, 22 Nov). Every search is cancelled and nothing more is sent; the rows and the card
-- stay (with their scan / app prices) until the game is ready again (AUCTION_HOUSE_THROTTLED_SYSTEM_READY, or a Start
-- that sees it ready): then the card is searched again.
local function stuck()
  gen = gen + 1                        -- the cancelled requests below are ignored
  wasStuck = true
  waiting, pending = nil, {}
  setState("stuck")
  ns.Book.Cancel("stuck")
end

-- While stuck the card moves without a search (a view, a hidden row): entry i, or nothing past the last one.
local function park(i)
  idx = i
  local e = entries[i]
  card = e and makeCard(e) or nil
  notify()
end

local function systemReady()
  local AH = C_AuctionHouse
  return AH ~= nil and AH.IsThrottledMessageSystemReady ~= nil and AH.IsThrottledMessageSystemReady() == true
end

-- The game is ready again: leave stuck and search the current card (no relog needed).
local function unstick()
  if state ~= "stuck" or not active or not systemReady() then return end
  wasStuck = false
  local e = card and card.entry
  if e and not e.result and not hidden(e) and indexOf(entries, e) then
    idx = indexOf(entries, e)
    return check(e)
  end
  open(Q.Next() or (#entries + 1))
end

onBook = function(my, e, book, err)
  if my ~= gen then return end
  if err == "closed" then return close() end
  if err == "timeout" then return stuck() end                -- "noanswer" (the game ready): this row's error only
  e.book, e.err = book, (not book) and (err or "unavailable") or nil
  local c = makeCard(e)                -- the entry's row is live now, the card too when it is this one
  if state == "checking" and entries[idx] == e then
    card = c
    return setState(book and "ready" or "error")
  end
  notify()
end

-- The tab opens: the rows (priced from the full scan or the app), the first open row of the view becomes the card.
function Q.Start()
  lists = nil
  active = true
  if view ~= "bags" and not GROUPS[view] and not listOf(view) then view = "bags" end
  if wasStuck then
    if not systemReady() then
      entries, idx, card = Q.Build(), 0, nil           -- the rows and the card, priced from the scan / the app
      state = "stuck"
      return park(Q.Next() or (#entries + 1))
    end
    wasStuck = false
  end
  local searching = waiting ~= nil
  gen = gen + 1
  waiting, pending = nil, {}
  if searching then ns.Book.Cancel("restart") end
  entries, idx, card = Q.Build(), 0, nil
  open(Q.Next() or (#entries + 1))
end

function Q.Build()
  faction = houseFaction()
  local out, byId = {}, {}
  eachSellable(function(id, loc, info, commodity, variant)
    local n = info.stackCount or 1
    local grouped = commodity and not variant
    local e = grouped and byId[id]
    if e then
      e.qty = e.qty + n
      e.locations[#e.locations + 1] = loc
      return
    end
    local name = itemNameOf(id, info.hyperlink, variant)
    e = { itemKey = keyOf(loc, id), itemId = id, name = name or "", qty = n, locations = { loc }, commodity = commodity,
          variant = variant, variantName = variant and name or nil, link = info.hyperlink, quality = info.quality,
          order = #out + 1 }
    out[#out + 1] = e
    if grouped then byId[id] = e end
  end)
  for _, e in ipairs(out) do
    e.key = neverKey(e)
    e.app = appFor(e, faction)
    e.est, e.estFrom, e.similar = estimate(e)
    makeCard(e)                                        -- its row: price, you get, warnings before the live search
  end
  table.sort(out, function(a, b)
    local x, y = a.summary.net, b.summary.net
    if x ~= y then
      if x == nil then return false end
      if y == nil then return true end
      return x > y
    end
    return a.order < b.order
  end)
  return out
end

function Q.Current() return card end
function Q.Edition() return edition() end
function Q.Entries() return entries end
function Q.IndexOf(e) return indexOf(entries, e) end
function Q.State() return state end
function Q.View() return view end
function Q.onChange(fn) listeners[#listeners + 1] = fn end

-- Another view (a side list id): the card moves to the view's first open row when its own entry is not in it.
function Q.SetView(id)
  if id ~= "bags" and not GROUPS[id] and not listOf(id) then id = "bags" end
  view = id
  if card and inView(card.entry) then return notify() end
  if state == "stuck" then return park(Q.Next() or (#entries + 1)) end
  local busy = state == "idle" or state == "closed" or state == "confirm"
  if busy then return notify() end
  open(Q.Next() or (#entries + 1))
end

function Q.Set(field, value)
  if state ~= "ready" or not card then return false end
  local e = card.entry
  e.edits = e.edits or {}
  if field == "price" then
    card.price = num(value)
    e.edits.price = { card.price }                 -- boxed: a cleared price (nil) is an edit too
  elseif field == "qty" then
    local n = tonumber(value)
    if not n then return false end
    card.qty = math.max(1, math.min(e.qty, math.floor(n)))
    e.edits.qty = card.qty
  elseif field == "duration" then
    local h = tonumber(value)
    if not h then return false end
    card.duration, card.durationSet = S.Duration(h, card.edition), true
    e.edits.duration = card.duration
  else
    return false
  end
  recompute(card)
  notify()
  return true
end

-- What the card would be with a typed price and quantity, the card itself unchanged (the Edit form's live You get and
-- Deposit): {price, qty (never past the bags), duration, deposit, net, warnings}; nil without a ready card.
function Q.Preview(price, qty)
  if state ~= "ready" or not card then return nil end
  local c = {}
  for k, v in pairs(card) do c[k] = v end
  c.price = num(price)
  local n = tonumber(qty)
  if n then c.qty = math.max(1, math.min(card.entry.qty, math.floor(n))) end
  figures(c)
  return { price = c.price, qty = c.qty, duration = c.duration, deposit = c.deposit, net = c.net,
           warnings = c.warnings }
end

-- What the card is now (price, quantity, duration and the entry's edits), for Restore.
function Q.Snapshot()
  if not card then return nil end
  local e, copy = card.entry, nil
  if e.edits then
    copy = {}
    for k, v in pairs(e.edits) do copy[k] = v end
  end
  return { entry = e, price = card.price, qty = card.qty, duration = card.duration, durationSet = card.durationSet,
           edits = copy }
end

-- Back to a snapshot of the same card while it is ready; false otherwise.
function Q.Restore(snap)
  if type(snap) ~= "table" or state ~= "ready" or not card or card.entry ~= snap.entry then return false end
  card.price, card.qty = snap.price, snap.qty
  card.duration, card.durationSet = snap.duration, snap.durationSet
  snap.entry.edits = snap.edits
  recompute(card)
  notify()
  return true
end

-- The location to post from when the bags still hold what the card posts, else nil. A commodity is looked up again
-- (stacks may have moved); an item must still be the same thing in its slot.
local function stillInBags(c)
  local e = c.entry
  if e.commodity and not e.variant then
    local total, first = 0, nil
    eachSellable(function(id, loc, info, commodity, variant)
      if id == e.itemId and commodity and not variant then
        total = total + (info.stackCount or 1)
        first = first or loc
      end
    end)
    if total >= c.qty then return first end
    return nil
  end
  local loc = e.locations[1]
  local bag, slot = loc:GetBagAndSlot()
  local info = C_Container.GetContainerItemInfo(bag, slot)
  if info and info.itemID == e.itemId and info.hyperlink == e.link and (info.stackCount or 1) >= c.qty then return loc end
  return nil
end

local function advance() open(Q.Next() or (#entries + 1)) end

local function recordPosted(c)
  c.entry.result = { state = "posted", price = c.price, qty = c.qty, deposit = c.deposit, net = c.net,
                     duration = c.duration }
  advance()
end

-- The game wants the player to confirm (price far from the usual one, etc.): Blizzard's sell frames keep the pending
-- post for their own dialog, as Auctionator does. Each frame and method is checked: another client may lack them.
local function cachePending(c, loc, durationIndex)
  local F = AuctionHouseFrame
  local frame = F and (c.entry.commodity and F.CommoditiesSellFrame or F.ItemSellFrame)
  if not (frame and frame.CachePendingPost) then return end
  if c.entry.commodity then
    pcall(frame.CachePendingPost, frame, loc, durationIndex, c.qty, c.price)
  else
    pcall(frame.CachePendingPost, frame, loc, durationIndex, c.qty, nil, c.price)
  end
end

-- One post with the card's numbers, then the next entry. fromKey: the key binding, which never posts on a blocking
-- warning (only a click on "Post anyway" does). Returns true when the game's Post call was made, else false and why
-- ("price", "blocking", "duration", "refresh": the book was older than 60 s and is asked again, "gone", "error", or
-- the state). When the game asks for a confirmation the card waits in "confirm" until AUCTION_HOUSE_AUCTION_CREATED.
function Q.Post(fromKey)
  if state ~= "ready" or not card then return false, state end
  local c = card
  if not S.ValidPrice(c.price, c.edition) then return false, "price" end
  if fromKey then
    for _, w in ipairs(c.warnings or {}) do
      if S.Blocking(w.code) then return false, "blocking" end
    end
  end
  local durationIndex = indexOf(S.Durations(c.edition), c.duration)
  if not durationIndex then return false, "duration" end
  if stale(c.entry) then
    check(c.entry)
    return false, "refresh"
  end
  local loc = stillInBags(c)
  if not loc then
    setState("gone")
    return false, "gone"
  end
  local AH, ok, res = C_AuctionHouse, nil, nil
  if c.entry.commodity then
    ok, res = pcall(AH.PostCommodity, loc, durationIndex, c.qty, c.price)
  else
    ok, res = pcall(AH.PostItem, loc, durationIndex, c.qty, nil, c.price)        -- buyout per unit, as Auctionator
  end
  if not ok then
    c.err = tostring(res)
    notify()
    return false, "error"
  end
  if res == true then                                -- needsConfirmation
    cachePending(c, loc, durationIndex)
    setState("confirm")
    return true
  end
  recordPosted(c)
  return true
end

-- The screen opens entry i (a click on its row): while the tab is open; never while a post waits for the game's dialog
-- ("confirm": Skip is the way out), nor for an entry already posted or one that is never sold.
function Q.Open(i)
  local e = entries[i]
  if not e or state == "idle" or state == "closed" or state == "confirm" or state == "stuck" then return false end
  if (e.result and e.result.state == "posted") or hidden(e) then return false end
  if card and card.entry == e then return true end
  open(i)
  return true
end

function Q.Skip()
  if not card or state == "stuck" then return false end
  entries[idx].result = { state = "skipped" }
  advance()
  return true
end

-- Never sell entry i (on) or sell it again (off): FMITrackerDB.never[key]. The card moves on when it was this one.
function Q.Never(i, on)
  local e, DB = entries[i], ns.DB()
  if not (e and DB) then return false end
  if on and state == "confirm" and card and card.entry == e then return false end   -- the game's dialog waits on it
  DB.never = DB.never or {}
  DB.never[e.key] = on and true or nil
  if on and card and card.entry == e then
    if state == "stuck" then park(Q.Next() or (#entries + 1)) else advance() end
  else
    notify()
  end
  return true
end

-- Where the items of a list are when they are not in the bags: this character's bank and mail, the warband bank, the
-- other characters (bags, bank, mail), from what FMI Tracker last saw. {bank, mail, account, chars = {{name, n}, ...}}
function Q.Where(id)
  local l, DB = listOf(id), ns.DB()
  local out = { bank = 0, mail = 0, account = 0, chars = {} }
  if not (l and DB) then return out end
  local function sum(t)
    local n = 0
    if type(t) ~= "table" then return 0 end
    for k, v in pairs(t) do
      local itemId = type(k) == "number" and k or tonumber(tostring(k):match("^v(%d+)$"))
      if itemId and l.set[itemId] and type(v) == "number" then n = n + v end
    end
    return n
  end
  local me = ns.char()
  local mine = type(DB.chars) == "table" and DB.chars[me]
  if mine then out.bank, out.mail = sum(mine.bank), sum(mine.mail) end
  out.account = sum(DB.account)
  for name, ch in pairs(DB.chars or {}) do
    if name ~= me and type(ch) == "table" then
      local n = sum(ch.bags) + sum(ch.bank) + sum(ch.mail)
      if n > 0 then out.chars[#out.chars + 1] = { name = name, n = n } end
    end
  end
  table.sort(out.chars, function(a, b)
    if a.n ~= b.n then return a.n > b.n end
    return a.name < b.name
  end)
  return out
end

local function dayStart(t)
  local fn = date or (os and os.date)
  local ok, d = false, nil
  if fn then ok, d = pcall(fn, "*t", t) end
  if ok and type(d) == "table" and d.hour then return t - (d.hour * 3600 + (d.min or 0) * 60 + (d.sec or 0)) end
  return t - t % 86400
end

-- This character's posts since midnight, from the `ap` lines of the log (Post.lua), newest first:
-- {at, itemId, name, qty, price (per unit), deposit, hours}
function Q.PostedToday()
  local DB, out = ns.DB(), {}
  if not (DB and type(DB.log) == "table") then return out end
  local from, me = dayStart(ns.now()), ns.char()
  for i = #DB.log, 1, -1 do
    local line = DB.log[i]
    local ts = type(line) == "string" and tonumber(line:match("^(%d+)|"))
    if ts and ts < from then break end
    if ts then
      local f = {}
      for part in (line .. "|"):gmatch("([^|]*)|") do f[#f + 1] = part end
      if f[2] == "ap" and f[9] == me then
        out[#out + 1] = { at = ts, itemId = tonumber(f[3]), name = f[4], qty = tonumber(f[5]), price = tonumber(f[6]),
                          deposit = tonumber(f[7]), hours = tonumber(f[8]) }
      end
    end
  end
  return out
end

-- The side list's numbers: open rows per source ("bags", "list:<id>"), open rows the vendor pays more for, every hidden
-- row, today's posts.
function Q.Counts()
  local n = { bags = 0, vendor = 0, hidden = 0, posted = #Q.PostedToday() }
  local all = Q.Lists()
  for _, l in ipairs(all) do n[l.id] = 0 end
  for _, e in ipairs(entries) do
    local g = Q.GroupOf(e)
    if g == "hidden" then n.hidden = n.hidden + 1
    elseif not e.result then
      if g then n[g] = n[g] + 1
      else
        n.bags = n.bags + 1
        for _, l in ipairs(all) do if l.set[e.itemId] then n[l.id] = n[l.id] + 1 end end
      end
    end
  end
  return n
end

function Q.Summary()
  local s = { posted = 0, gold = 0, deposit = 0, skipped = 0 }
  for _, e in ipairs(entries) do
    local r = e.result
    if r and r.state == "posted" then
      s.posted = s.posted + 1
      s.gold = s.gold + (r.net or 0)
      s.deposit = s.deposit + (r.deposit or 0)
    elseif r and r.state == "skipped" then
      s.skipped = s.skipped + 1
    end
  end
  return s
end

ns.On("AUCTION_HOUSE_CLOSED", function() ns.safe(close) end)
ns.On("AUCTION_HOUSE_THROTTLED_SYSTEM_READY", function() ns.safe(unstick) end)
-- the player confirmed a post that waited in "confirm" (any other auction created leaves the queue alone)
ns.On("AUCTION_HOUSE_AUCTION_CREATED", function()
  ns.safe(function() if state == "confirm" and card then recordPosted(card) end end)
end)
