-- FMI Tracker: Sell from Watch, the queue: Watch items in the character's bags, one card at a time, Post or Skip.
-- ns.Queue.Build() -> entries {itemKey, itemId, name, qty, locations = {ItemLocation, ...}, commodity, variantName|nil}:
--   a commodity is one entry for all its stacks; any other item (and a variant) is one entry per bag slot; ordered by
--   what it brings (quantity x usual, else market price) from the most, and never re-sorted after the scan.
-- ns.Queue.Start(): builds the queue and asks ns.Book for every entry in order; State() -> state, {done, total}.
-- States: "idle" (no Start yet), "scanning", "ready" (the card can be posted), "refreshing" (the card's book is older
--   than 60 s and is asked again), "error" (its book failed: skip it), "gone" (the items left the bags: skip it),
--   "confirm" (the game asked the player to confirm the post in its own dialog: the card waits for
--   AUCTION_HOUSE_AUCTION_CREATED, or a Skip), "done" (after the last entry), "closed" (the auction house closed: a new
--   Start is needed), "stuck" (a search timed out: the game's auction house stops answering until a relog, so every other
--   search is cancelled; Post, Skip and Open are refused). Stuck lasts the session: closing the auction house keeps it,
--   and a new Start sends nothing while IsThrottledMessageSystemReady() is false (a ready system clears it).
-- Current() -> card (Price.lua's card plus entry, proposal, warnings, state, durationIndex, net, otherHouse, err).
-- entry.app = {usual, market, perDay, otherHouse} from the app (Build), for the row before the scan.
-- entry.summary = {price, qty, net, usual, warnings}: kept for every entry whose book came, for its row.
-- After a post or a skip the first entry without a result (Next(), top-down) becomes the card; none left: "done".
-- The duration is the shortest that sells, unless /fmit duration set a fixed one this edition has (DB.opt.duration).
-- Set("price" | "qty" | "duration", value), Post(fromKey), Skip(), Open(i), Next(), Summary(), Entries(), Edition(),
-- Snapshot() / Restore(snap) (the screen's Esc undoes an edit in place), onChange(fn). The screen no longer sets a
-- duration; Set("duration") is kept for the API and the tests (the duration setting is DB.opt.duration).
-- Post is the only place that posts (PostCommodity / PostItem need a hardware event: the screen calls it from a click
-- or a key binding). Nothing is logged here: Post.lua records what the game confirms.
local _, ns = ...
local Q = {}
ns.Queue = Q
local S = ns.Sell

local FRESH = 60                       -- seconds a book stays good when its card opens
local entries, idx, state, progress, gen = {}, 0, "idle", { done = 0, total = 0 }, 0
local card, faction
local wasStuck = false                 -- a search timed out this session (until /reload or a relog)
local listeners = {}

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

-- What the app knows of an entry for the auction house that is open: {usual, perDay, market, otherHouse}.
local function appFor(entry, fac)
  local d = ns.appData()
  local v = num(d.v) or 1
  if v >= 2 and d.faction ~= fac then return { otherHouse = true } end
  if entry.variant then                -- a variant is priced by its full name only, never like the plain item
    local row = type(d.vn) == "table" and entry.variantName and d.vn[entry.variantName]
    if type(row) ~= "table" then return {} end
    return { usual = v >= 2 and num(row[4]) or nil, market = num(row[1]) }
  end
  local row = type(d.items) == "table" and d.items[entry.itemId]
  if type(row) ~= "table" then return {} end
  return { usual = v >= 2 and num(row[7]) or nil, perDay = num(row[5]), market = num(row[1]) }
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

-- fn(itemId, location, info, commodity, variant) for every Watch item in the bags that can be sold.
local function eachSellable(fn)
  local watch = ns.appData().watch
  if type(watch) ~= "table" then return end
  ns.Holdings.bagSlots(function(bag, slot, info)
    local id = info.itemID
    if not watch[id] then return end
    local loc = ItemLocation:CreateFromBagAndSlot(bag, slot)
    local commodity = sellable(loc, info)
    if commodity == nil then return end
    fn(id, loc, info, commodity, ns.isVariant(info.hyperlink))
  end)
end

local function keyOf(loc, id)
  local AH = C_AuctionHouse
  local ok, key = pcall(AH.GetItemKeyFromItem, loc)
  if ok and type(key) == "table" then return key end
  return AH.MakeItemKey(id)
end

function Q.Build()
  local fac = houseFaction()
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
          variant = variant, variantName = variant and name or nil, link = info.hyperlink, order = #out + 1 }
    out[#out + 1] = e
    if grouped then byId[id] = e end
  end)
  for _, e in ipairs(out) do
    local app = appFor(e, fac)
    e.app = app
    e.worth = e.qty * (app.usual or app.market or 0)
  end
  table.sort(out, function(a, b)
    if a.worth ~= b.worth then return a.worth > b.worth end
    return a.order < b.order
  end)
  return out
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
local function recompute(c)
  if not c.durationSet then
    c.duration = fixedDuration(c.edition) or S.Duration(S.HoursToSell(c.book, c.price, c.qty, c.perDay), c.edition)
  end
  c.durationIndex = indexOf(S.Durations(c.edition), c.duration)
  c.deposit = depositOf(c)
  c.net = c.price and S.Net(c.price, c.qty, c.cut, c.deposit) or nil
  c.warnings = S.Warnings(c)
  -- what the entry's row shows: the price and the most important warning
  c.entry.summary = { price = c.price, qty = c.qty, net = c.net, usual = c.usual, warnings = c.warnings }
end

local function makeCard(e)
  local app, d = appFor(e, faction), ns.appData()
  local c = {
    entry = e, book = e.book, err = e.err, edition = edition(), qty = e.qty, cut = S.Cut(faction),
    usual = app.usual, perDay = (not e.variant) and app.perDay or nil, otherHouse = app.otherHouse,
    vendor = vendorOf(e.itemId), state = state,
  }
  if num(d.at) then c.dataAge = ns.now() - d.at end
  for _, lv in ipairs(e.book and e.book.levels or {}) do
    if lv.own then
      c.ownUnits = (c.ownUnits or 0) + (lv.units or 0)
      c.ownPrice = c.ownPrice or lv.price
    end
  end
  c.proposal = S.Propose(e.book, { usual = c.usual, edition = c.edition })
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

local onBook                           -- set below (open and onBook call each other)

local function request(e)
  local my = gen
  ns.Book.Request(e.itemKey, function(book, err) onBook(my, e, book, err) end, e.commodity)
end

local function show()
  local e = entries[idx]
  card = makeCard(e)
  setState(e.book and "ready" or "error")
end

local function stale(e) return e.book and ns.now() - (e.book.at or 0) > FRESH end

local function refresh(e)
  card = makeCard(e)
  setState("refreshing")
  request(e)
end

-- The entry i becomes the card; past the last one the queue is done.
local function open(i)
  idx = i
  local e = entries[i]
  if not e then
    card = nil
    return setState("done")
  end
  if stale(e) then return refresh(e) end
  show()
end

local function close()
  if state == "idle" or state == "closed" then return end
  gen = gen + 1                        -- callbacks of this queue are ignored from now on
  card = nil
  setState(wasStuck and "stuck" or "closed")
  ns.Book.Cancel("closed")
end

-- A search the server did not answer leaves IsThrottledMessageSystemReady() false and the auction house stuck until the
-- player logs out (measured in the game, 22 Nov): stop at the first timeout and send nothing more.
local function stuck()
  gen = gen + 1                        -- the cancelled requests below are ignored
  wasStuck = true
  card = nil
  setState("stuck")
  ns.Book.Cancel("stuck")
end

onBook = function(my, e, book, err)
  if my ~= gen then return end
  if err == "closed" then return close() end
  if err == "timeout" then return stuck() end
  e.book, e.err = book, (not book) and (err or "unavailable") or nil
  if book then makeCard(e) end         -- the entry's summary for its row (the card itself is made when it opens)
  if state == "scanning" then
    progress.done = progress.done + 1
    if progress.done >= progress.total then return open(1) end
    return notify()
  end
  if state == "refreshing" and entries[idx] == e then show() end
end

function Q.Start()
  if wasStuck then
    local AH = C_AuctionHouse
    if not (AH and AH.IsThrottledMessageSystemReady and AH.IsThrottledMessageSystemReady()) then
      card = nil
      return setState("stuck")
    end
    wasStuck = false
  end
  local waiting = state == "scanning" or state == "refreshing"
  gen = gen + 1
  if waiting then ns.Book.Cancel("restart") end
  faction = houseFaction()
  entries, idx, card = Q.Build(), 0, nil
  progress = { done = 0, total = #entries }
  if #entries == 0 then return setState("done") end
  setState("scanning")
  for _, e in ipairs(entries) do request(e) end
end

function Q.Current() return card end
function Q.Edition() return edition() end
function Q.Entries() return entries end
function Q.State() return state, { done = progress.done, total = progress.total } end
function Q.onChange(fn) listeners[#listeners + 1] = fn end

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

-- What the card is now (price, quantity and the entry's edits), for Restore.
function Q.Snapshot()
  if not card then return nil end
  local e, copy = card.entry, nil
  if e.edits then
    copy = {}
    for k, v in pairs(e.edits) do copy[k] = v end
  end
  return { entry = e, price = card.price, qty = card.qty, edits = copy }
end

-- Back to a snapshot of the same card while it is ready; false otherwise.
function Q.Restore(snap)
  if type(snap) ~= "table" or state ~= "ready" or not card or card.entry ~= snap.entry then return false end
  card.price, card.qty = snap.price, snap.qty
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

-- The first entry without a result, top-down; nil when every entry has one.
function Q.Next()
  for i, e in ipairs(entries) do
    if not e.result then return i end
  end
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
-- ("price", "blocking", "duration", "refresh": the book was older than 60 s and is asked again, "gone", "error").
-- When the game asks for a confirmation the card waits in "confirm" until AUCTION_HOUSE_AUCTION_CREATED.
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
    refresh(c.entry)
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

-- The screen opens entry i (a click on its row): only once the scan is over and while the queue is open; never while
-- a post waits for the game's dialog ("confirm": Skip is the way out) nor for an entry already posted.
function Q.Open(i)
  local e = entries[i]
  if not card or state == "confirm" or state == "stuck" or not e or (e.result and e.result.state == "posted") then return false end
  open(i)
  return true
end

function Q.Skip()
  if not card or state == "stuck" then return false end
  entries[idx].result = { state = "skipped" }
  advance()
  return true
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
-- the player confirmed a post that waited in "confirm" (any other auction created leaves the queue alone)
ns.On("AUCTION_HOUSE_AUCTION_CREATED", function()
  ns.safe(function() if state == "confirm" and card then recordPosted(card) end end)
end)
