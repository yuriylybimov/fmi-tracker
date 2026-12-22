-- PriceHead: every auction the character posts becomes one `ap` line in the log
--   ts|ap|itemId|name|qty|unitPrice|deposit|hours|character|house   (unitPrice and deposit in copper, hours 2/8/24 Forever,
--   12/24/48 Retail; house (0.18.0) = the auctioneer's side: Horde, Alliance or Neutral, so the app knows which auction
--   house the lot went to: a Forever character can post at its faction's house or at the neutral one)
-- 0.20.0: the line ends with the auction id of its confirmation (11th field), so the app can find the owner's own lot in
-- Blizzard's data by id instead of by its price (another seller's identical lot made a third of the posts ambiguous).
-- The game's AUCTION_HOUSE_AUCTION_CREATED carries only the auction id, so what was posted is read from the arguments of
-- C_AuctionHouse.PostCommodity / PostItem (hooksecurefunc, after the call: it works for any window that posts, Blizzard's
-- own included) and kept as a pending post. Each AUCTION_HOUSE_AUCTION_CREATED confirms the oldest pending post
-- (first in, first out). The hook cannot see the call's return value, so it cannot tell a post that waits for the game's
-- confirmation dialog from one the game turned down: every pending post lives for PENDING seconds and is dropped after
-- that, never logged. To keep a refused post from being logged in place of the next confirmed one, a post is confirmed
-- only when its items left the bags: the count of its item id in the bags (ns.Holdings.bagCounts) at the confirmation
-- must be at most the count at the hook minus its quantity; older pending posts whose items did not leave are dropped.
-- The match waits for the bag update (see below). Weak spot: two posts of the same item pending at once can vouch for each other (the later one's items leaving also
-- satisfies the older one when its quantity is not larger); rare, the hooks run only on a click or a key press.
-- This file is the only writer of `ap`.
local _, ns = ...
local PENDING = 60                     -- seconds a post waits for its confirmation
local pending = {}

-- the game's duration code (1, 2, 3) -> hours: 2/8/24 on Forever, 12/24/48 on Retail
local DURATIONS = { forever = { 2, 8, 24 }, retail = { 12, 24, 48 } }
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

local function write(p, qty, deposit, auction)
  ns.Log("ap", p.id, p.name, qty, p.price, deposit, p.hours, p.house, auction or nil)
end
local function deposit(p, from, to)      -- of the lots from + 1 .. to; all the parts together are the whole deposit
  return math.floor(p.deposit * to / p.of) - math.floor(p.deposit * from / p.of)
end

-- How many units of a post have left the bags. Kept while the game answers: at the logout the bags may not be told any more.
local function gone(p, counts) return p.have - (counts[p.id] or 0) end
-- The oldest post waits no more. Of its lots that were not confirmed only those whose pieces left the bags were posted (a series
-- can be stopped halfway); their ids never came.
local function drop()
  local p = table.remove(pending, 1)
  local rest = math.min(p.lots, p.gone or 0) - p.done
  if p.done > 0 and rest > 0 then write(p, rest, deposit(p, p.done, p.done + rest)) end
end
local function look(counts)
  for _, p in ipairs(pending) do if p.of > 1 then p.gone = gone(p, counts) end end
end
local function prune()
  local cutoff = ns.now() - PENDING
  while pending[1] and pending[1].at < cutoff do drop() end
end

-- kind "c": commodity (unit price), "i": item (buyout per unit, like Auctionator)
local function note(kind, loc, duration, qty, price)
  prune()
  local id = idOf(loc)
  if not id then ns.Dbg("ap: no item id"); return end
  if type(qty) ~= "number" or qty < 1 then return end
  local deposit = 0
  local calc = kind == "c" and C_AuctionHouse.CalculateCommodityDeposit or C_AuctionHouse.CalculateItemDeposit
  local ok, d = pcall(calc, kind == "c" and id or loc, duration, qty)
  if ok and type(d) == "number" then deposit = d end
  local hours = DURATIONS[edition()][duration] or 0
  local have = ns.Holdings.bagCounts()[id] or 0
  -- The same item posted again while pieces of an earlier post are still in the bags: that series was stopped (often to
  -- change the price). It waits only for the pieces that left.
  look(ns.Holdings.bagCounts())
  for i = #pending, 1, -1 do
    local p = pending[i]
    if p.id == id and p.done > 0 and p.gone < p.lots then
      p.lots = math.max(p.gone, p.done)
      if p.done >= p.lots then table.remove(pending, i) end
    end
  end
  local side = UnitFactionGroup and UnitFactionGroup("npc")
  pending[#pending + 1] = { at = ns.now(), id = id, have = have, name = nameOf(loc, id), qty = qty, price = price or 0,
    deposit = deposit, hours = hours, house = side or "Neutral", of = kind == "i" and qty or 1, lots = kind == "i" and qty or 1, done = 0 }
end

if C_AuctionHouse and hooksecurefunc then
  hooksecurefunc(C_AuctionHouse, "PostCommodity", function(loc, duration, qty, unitPrice)
    ns.safe(note, "c", loc, duration, qty, unitPrice)
  end)
  hooksecurefunc(C_AuctionHouse, "PostItem", function(loc, duration, qty, bid, buyout)
    ns.safe(note, "i", loc, duration, qty, buyout or bid)
  end)
end

-- The event can come before the bag update, so it only marks one confirmation as owed. The match runs on the next
-- BAG_UPDATE_DELAYED, or after 1 s if no bag event came; the timer retries once more after another second and then gives up.
local owed, tries, timerSet = 0, 0, false
local ids = {}                -- the auction ids of the owed confirmations, oldest first (false: the event gave none)

-- Gear, decor and the like (PostItem) are sold one by one: a post of 3 makes 3 lots with an id and a confirmation each
-- (22 Dec 2026: the second id of a pair went to the next post, whose own confirmation then matched nothing).
local function left(p, counts) return gone(p, counts) >= (p.of > 1 and p.done + 1 or p.qty) end

-- Pays owed confirmations with the oldest pending post whose items left the bags. Older posts whose items did not leave
-- are dropped (the game refused them) only when a later post qualifies; otherwise they stay pending.
local function match()
  prune()
  while owed > 0 do
    local counts = ns.Holdings.bagCounts()
    look(counts)
    local hit
    for i, p in ipairs(pending) do
      if left(p, counts) then hit = i; break end
    end
    if not hit then return end
    local p = pending[hit]
    for _ = 1, hit - 1 do drop() end
    local auction = table.remove(ids, 1)
    if p.of > 1 then
      write(p, 1, deposit(p, p.done, p.done + 1), auction)
      p.done, p.at = p.done + 1, ns.now()                    -- a long series takes minutes: it waits from its last lot
    else
      write(p, p.qty, p.deposit, auction)
      p.done = 1
    end
    if p.done >= p.lots then table.remove(pending, 1) end
    owed = owed - 1
  end
  tries = 0
end

local function onTimer()
  timerSet = false
  if owed == 0 then return end
  ns.safe(match)
  if owed == 0 then return end
  if tries == 0 then
    tries, timerSet = 1, true
    C_Timer.After(1, onTimer)
  else
    local wait, counts = {}, ns.Holdings.bagCounts()
    for i, p in ipairs(pending) do
      wait[i] = ("%d x%d, %d in the bags before, %d now"):format(p.id, p.qty, p.have, counts[p.id] or 0)
    end
    ns.Dbg("ap: confirmation without a matching post: auction " .. tostring(ids[1] or "?") .. "; waiting: " ..
           (#wait > 0 and table.concat(wait, "; ") or "nothing"))
    owed, tries, ids = 0, 0, {}
  end
end

ns.On("AUCTION_HOUSE_AUCTION_CREATED", function(auctionID)
  owed = owed + 1
  ids[#ids + 1] = type(auctionID) == "number" and auctionID or false
  if not timerSet then
    timerSet = true
    C_Timer.After(1, onTimer)
  end
end)
ns.On("BAG_UPDATE_DELAYED", function()
  if owed > 0 then ns.safe(match) end
  if pending[1] and pending[1].of > 1 then ns.safe(function() look(ns.Holdings.bagCounts()) end) end
end)
ns.On("PLAYER_LOGOUT", function() ns.safe(function() while pending[1] do drop() end end) end)
