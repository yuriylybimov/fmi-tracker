-- FMI Tracker: Sell from Watch, the order book of one item from the live auction house.
-- ns.Book.Request(itemKey, cb, isCommodity) -> req: cb(book) or cb(nil, err), book as in Price.lua: {commodity, at,
--   levels = {{price, units, own}, ...}} by price ascending, one level per (price, own). err: "closed" (or the reason
--   given to Cancel), "unavailable", "noanswer" (no answer in 10 s while IsThrottledMessageSystemReady() is true: the
--   auction house answers, just not this search) or "timeout" (no answer and the system not ready: the hang measured
--   on 22 Nov, the auction house stops answering).
-- ns.Book.Forget(req): a request not sent yet is dropped (its cb is never called); true when it was.
-- One request at a time, first come first served; the next starts when the system is ready and our own full scan is not
-- being read. The request in flight is answered by the game's search event for its exact key, or for the same item id
-- (and battle pet species, when ours has one) with another itemLevel / itemSuffix, unless that key is exactly one of
-- a search abandoned (no answer, cancelled in flight) in the last 30 s: its late answer is another variant's. The lots
-- are read with the key the event carries; commodity and item events never answer each other.
-- ns.Book.Events(): the last 30 events, oldest first, in memory only (/fmit book prints them): {at, kind = "sent" |
--   "answer" (rows: lots read) | "timeout" (ready: the throttle at that moment) | "cancel" (reason, n) | "unmatched" (a
--   search event that answered nothing, with the key the game sent; waiting: the item id asked then, or nil), itemID,
--   itemLevel, itemSuffix, battlePetSpeciesID, commodity}. ns.Book.Waiting() -> {itemID, commodity, at} of the request
--   in flight, or nil.
-- Never buys or posts: only SendSearchQuery.
local _, ns = ...
local B = {}
ns.Book = B

local TIMEOUT, POLL, RING = 10, 1, 30
local queue, cur, polling = {}, nil, false
local ring = {}                          -- the last RING events, oldest first (evidence for /fmit book)

local function note(kind, key, commodity, extra)
  local ev = extra or {}
  ev.at, ev.kind, ev.commodity = ns.now(), kind, commodity
  if type(key) == "table" then
    ev.itemID, ev.itemLevel, ev.itemSuffix = key.itemID, key.itemLevel or 0, key.itemSuffix or 0
    ev.battlePetSpeciesID = key.battlePetSpeciesID or 0
  elseif key then
    ev.itemID, ev.itemLevel, ev.itemSuffix, ev.battlePetSpeciesID = key, 0, 0, 0
  end
  ring[#ring + 1] = ev
  if #ring > RING then table.remove(ring, 1) end
end

local function sameKey(a, b)
  return a.itemID == b.itemID and (a.itemLevel or 0) == (b.itemLevel or 0)
    and (a.itemSuffix or 0) == (b.itemSuffix or 0) and (a.battlePetSpeciesID or 0) == (b.battlePetSpeciesID or 0)
end

-- The item keys of searches we gave up on (no answer in time, or cancelled while in flight) in the last ABANDON_S
-- seconds: their late answer must never become the book of another variant of the same item.
local ABANDON_S, ABANDON_N = 30, 8
local abandoned = {}

local function abandon(req)
  abandoned[#abandoned + 1] = { key = req.key, at = ns.now() }
  if #abandoned > ABANDON_N then table.remove(abandoned, 1) end
end

local function wasAbandoned(key)
  local now = ns.now()
  for _, a in ipairs(abandoned) do
    if now - a.at <= ABANDON_S and sameKey(a.key, key) then return true end
  end
  return false
end

-- One search is in flight at a time. Our exact key always answers it. A key of the same item id that differs only in
-- itemLevel / itemSuffix answers it too (the game's key may differ from ours), unless it is exactly the key of a search
-- we abandoned in the last 30 s (its late answer: another variant's lots). A battle pet must be the same species.
local function answers(req, key)
  if sameKey(req.key, key) then return true end
  if req.key.itemID ~= key.itemID then return false end
  local pet = req.key.battlePetSpeciesID or 0
  if pet ~= 0 and pet ~= (key.battlePetSpeciesID or 0) then return false end
  return not wasAbandoned(key)
end

local function pump() end                -- set below (finish and pump call each other)

local function finish(req, book, err)
  if cur ~= req then return end
  cur = nil
  ns.safe(req.cb, book, err)
  pump()
end

-- Lots of one price and owner go into one level; a level is {price, units, own}.
local function build(commodity, rows)
  local levels, at = {}, {}
  for _, r in ipairs(rows) do
    local k = r.price .. (r.own and "o" or "x")
    local l = at[k]
    if not l then
      l = { price = r.price, units = 0, own = r.own }
      at[k] = l
      levels[#levels + 1] = l
    end
    l.units = l.units + r.units
  end
  table.sort(levels, function(a, b)
    if a.price ~= b.price then return a.price < b.price end
    return (not a.own) and b.own == true      -- another's lot before ours at the same price
  end)
  return { commodity = commodity, levels = levels, at = ns.now() }
end

local function readCommodity(itemID)
  local AH, rows = C_AuctionHouse, {}
  for i = 1, AH.GetNumCommoditySearchResults(itemID) or 0 do
    local r = AH.GetCommoditySearchResultInfo(itemID, i)
    if r and r.unitPrice and (r.quantity or 0) > 0 then
      rows[#rows + 1] = { price = r.unitPrice, units = r.quantity, own = r.containsOwnerItem == true }
    end
  end
  return rows
end

local function readItems(key)
  local AH, rows = C_AuctionHouse, {}
  for i = 1, AH.GetNumItemSearchResults(key) or 0 do
    local r = AH.GetItemSearchResultInfo(key, i)
    local q = r and r.quantity or 0
    -- buyoutAmount is the price of ONE unit (as Auctionator reads it); bid-only lots have no buyout
    if r and r.buyoutAmount and r.buyoutAmount > 0 and q > 0 then
      rows[#rows + 1] = { price = r.buyoutAmount, units = q, own = r.containsOwnerItem == true }
    end
  end
  return rows
end

local function retryLater()
  if polling then return end
  polling = true
  C_Timer.After(POLL, function()
    polling = false
    pump()
  end)
end

pump = function()
  if cur or #queue == 0 then return end
  local AH = C_AuctionHouse
  if not (AH and AH.SendSearchQuery) then
    return B.Cancel("unavailable")
  end
  -- the full scan has no event when it ends: wait and ask again once a second
  if ns.Scan.reading() or not AH.IsThrottledMessageSystemReady() then return retryLater() end
  local req = table.remove(queue, 1)
  cur, req.sentAt = req, ns.now()
  note("sent", req.key, req.commodity)
  AH.SendSearchQuery(req.key, { { sortOrder = Enum.AuctionHouseSortOrder.Price, reverseSort = false } }, true)
  C_Timer.After(TIMEOUT, function()
    if cur ~= req then return end
    -- the hang leaves the throttle not ready; a ready system answers others, only not this search
    local ready = AH.IsThrottledMessageSystemReady() and true or false
    note("timeout", req.key, req.commodity, { ready = ready })
    abandon(req)
    finish(req, nil, ready and "noanswer" or "timeout")
  end)
end

function B.Request(itemKey, cb, isCommodity)
  if isCommodity == nil then
    local AH = C_AuctionHouse
    isCommodity = AH and AH.GetItemCommodityStatus and AH.GetItemCommodityStatus(itemKey.itemID) == Enum.ItemCommodityStatus.Commodity
  end
  local req = { key = itemKey, cb = cb, commodity = isCommodity and true or false }
  queue[#queue + 1] = req
  pump()
  return req
end

-- The caller no longer needs an answer (the player moved to another item): a request still waiting is dropped; one
-- already sent runs to its end, so the game's request queue is never left with a question nobody reads.
function B.Forget(req)
  for i, r in ipairs(queue) do
    if r == req then
      table.remove(queue, i)
      return true
    end
  end
  return false
end

-- The auction house closed (or the caller gave up): every waiting callback hears err.
function B.Cancel(err)
  err = err or "closed"
  local all = queue
  queue = {}
  if cur then
    abandon(cur)                                      -- sent: the game may still answer it
    table.insert(all, 1, cur)
    cur = nil
  end
  if #all > 0 then note("cancel", nil, nil, { reason = err, n = #all }) end
  for _, req in ipairs(all) do ns.safe(req.cb, nil, err) end
end

function B.Events()
  local out = {}
  for i, ev in ipairs(ring) do out[i] = ev end
  return out
end

function B.Waiting()
  if not cur then return nil end
  return { itemID = cur.key.itemID, commodity = cur.commodity, at = cur.sentAt }
end

local function unmatched(key, commodity)
  note("unmatched", key, commodity, { waiting = cur and cur.key.itemID or nil })
end

ns.On("COMMODITY_SEARCH_RESULTS_UPDATED", function(itemID)
  local req = cur
  if req and req.commodity and req.key.itemID == itemID then
    local rows = readCommodity(itemID)
    note("answer", req.key, true, { rows = #rows })
    finish(req, build(true, rows))
  else
    unmatched(itemID, true)
  end
end)

ns.On("ITEM_SEARCH_RESULTS_UPDATED", function(itemKey)
  if type(itemKey) ~= "table" then return end
  local req = cur
  if req and not req.commodity and answers(req, itemKey) then
    local rows = readItems(itemKey)                   -- the key the game answered with
    note("answer", itemKey, false, { rows = #rows })
    finish(req, build(false, rows))
  else
    unmatched(itemKey, false)
  end
end)

ns.On("AUCTION_HOUSE_THROTTLED_SYSTEM_READY", function() pump() end)
ns.On("AUCTION_HOUSE_CLOSED", function() B.Cancel("closed") end)
