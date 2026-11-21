-- FMI Tracker: every auction the character posts becomes one `ap` line in the log
--   ts|ap|itemId|name|qty|unitPrice|deposit|hours|character   (unitPrice and deposit in copper, hours 2/8/24 Forever, 12/24/48 Retail)
-- The game's AUCTION_HOUSE_AUCTION_CREATED carries only the auction id, so what was posted is read from the arguments of
-- C_AuctionHouse.PostCommodity / PostItem (hooksecurefunc, after the call: it works for our Sell window and for Blizzard's
-- own window alike) and kept as a pending post. Each AUCTION_HOUSE_AUCTION_CREATED confirms the oldest pending post
-- (first in, first out). The hook cannot see the call's return value, so it cannot tell a post that waits for the game's
-- confirmation dialog from one the game turned down: every pending post lives for PENDING seconds and is dropped after
-- that, never logged. To keep a refused post from being logged in place of the next confirmed one, a post is confirmed
-- only when its items left the bags: the count of its item id in the bags (ns.Holdings.bagCounts) at the confirmation
-- must be at most the count at the hook minus its quantity; older pending posts whose items did not leave are dropped.
-- Weak spot: two posts of the same item pending at once can vouch for each other (the later one's items leaving also
-- satisfies the older one when its quantity is not larger); rare, the hooks run only on a click or a key press.
-- Nothing here depends on Sell/Queue.lua, and Queue does not log: this file is the only writer of `ap`.
local _, ns = ...
local PENDING = 60                     -- seconds a post waits for its confirmation
local pending = {}

local function edition() return (WOW_PROJECT_ID == 18) and "forever" or "retail" end

local function nameOf(loc, id)
  local fn = C_Item and C_Item.GetItemName
  if fn then local ok, n = pcall(fn, loc); if ok and n then return n end end
  local lk = C_Item and C_Item.GetItemLink
  if lk then
    local ok, link = pcall(lk, loc)
    local n = ok and type(link) == "string" and link:match("%[(.-)%]")
    if n then return n end
  end
  return ns.itemName(id)
end

local function idOf(loc)
  local fn = C_Item and C_Item.GetItemID
  if fn then local ok, id = pcall(fn, loc); if ok and type(id) == "number" then return id end end
  local lk = C_Item and C_Item.GetItemLink
  if lk then local ok, link = pcall(lk, loc); if ok and link then return ns.itemIdOf(link) end end
  return nil
end

-- kind "c": commodity (unit price), "i": item (buyout per unit, like Auctionator and Sell/Queue.lua)
local function note(kind, loc, duration, qty, price)
  local id = idOf(loc)
  if not id or type(qty) ~= "number" or qty < 1 then return end
  local deposit = 0
  local calc = kind == "c" and C_AuctionHouse.CalculateCommodityDeposit or C_AuctionHouse.CalculateItemDeposit
  local ok, d = pcall(calc, kind == "c" and id or loc, duration, qty)
  if ok and type(d) == "number" then deposit = d end
  local hours = ns.Sell.Durations(edition())[duration] or 0
  local have = ns.Holdings.bagCounts()[id] or 0
  pending[#pending + 1] = { at = ns.now(), id = id, have = have, name = nameOf(loc, id), qty = qty, price = price or 0,
    deposit = deposit, hours = hours }
end

if C_AuctionHouse and hooksecurefunc then
  hooksecurefunc(C_AuctionHouse, "PostCommodity", function(loc, duration, qty, unitPrice)
    ns.safe(note, "c", loc, duration, qty, unitPrice)
  end)
  hooksecurefunc(C_AuctionHouse, "PostItem", function(loc, duration, qty, bid, buyout)
    ns.safe(note, "i", loc, duration, qty, buyout or bid)
  end)
end

ns.On("AUCTION_HOUSE_AUCTION_CREATED", function()
  ns.safe(function()
    local cutoff = ns.now() - PENDING
    while pending[1] and pending[1].at < cutoff do table.remove(pending, 1) end
    local counts = ns.Holdings.bagCounts()
    while pending[1] do
      local p = table.remove(pending, 1)
      if (counts[p.id] or 0) <= p.have - p.qty then
        ns.Log("ap", p.id, p.name, p.qty, p.price, p.deposit, p.hours)
        return
      end                              -- its items are still in the bags: the game refused it, drop it
    end
  end)
end)
