-- FMI Tracker: Sell from Watch, the order book of one item from the live auction house.
-- ns.Book.Request(itemKey, cb, isCommodity) -> req: cb(book) or cb(nil, "closed" | "timeout" | "unavailable"), book as in
-- Price.lua: {commodity, at, levels = {{price, units, own}, ...}} by price ascending, one level per (price, own).
-- ns.Book.Forget(req): a request not sent yet is dropped (its cb is never called); true when it was.
-- One request at a time, first come first served; the next starts when the system is ready and our own full scan is not
-- being read. Never buys or posts: only SendSearchQuery.
local _, ns = ...
local B = {}
ns.Book = B

local TIMEOUT, POLL = 10, 1
local queue, cur, polling = {}, nil, false

local function sameKey(a, b)
  return a.itemID == b.itemID and (a.itemLevel or 0) == (b.itemLevel or 0)
    and (a.itemSuffix or 0) == (b.itemSuffix or 0) and (a.battlePetSpeciesID or 0) == (b.battlePetSpeciesID or 0)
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
  cur = req
  AH.SendSearchQuery(req.key, { { sortOrder = Enum.AuctionHouseSortOrder.Price, reverseSort = false } }, true)
  C_Timer.After(TIMEOUT, function() finish(req, nil, "timeout") end)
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
  if cur then table.insert(all, 1, cur); cur = nil end
  for _, req in ipairs(all) do ns.safe(req.cb, nil, err) end
end

ns.On("COMMODITY_SEARCH_RESULTS_UPDATED", function(itemID)
  local req = cur
  if req and req.commodity and req.key.itemID == itemID then
    finish(req, build(true, readCommodity(itemID)))
  end
end)

ns.On("ITEM_SEARCH_RESULTS_UPDATED", function(itemKey)
  local req = cur
  if req and not req.commodity and type(itemKey) == "table" and sameKey(req.key, itemKey) then
    finish(req, build(false, readItems(req.key)))
  end
end)

ns.On("AUCTION_HOUSE_THROTTLED_SYSTEM_READY", function() pump() end)
ns.On("AUCTION_HOUSE_CLOSED", function() B.Cancel("closed") end)
