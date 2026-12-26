-- PriceHead: the auction prices you see and the full scan of the auction house. Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, safe = ns.now, ns.safe
local NoteSell = ns.NoteSell

-- ---------------------------------------------------------------- whose auction house
-- PriceHeadDB is account-wide, so what is kept of an auction house names it, and speaks only for a character who trades there:
-- on Retail the realm (both factions share its house) or GOODS, on WoW Forever the side (Neutral: the goblins' house) and
-- the server type when the game tells it.
local GOODS = "region"                                                 -- Retail: goods sold by quantity are one market of the region
local function sideOf(f)
  if f == "Alliance" or f == "Horde" then return f end
  return "Neutral"
end
-- the realm in a character key: Retail "Name-Realm"; nil on Forever ("Name Surname" carries none)
local function realmOf(key)
  if WOW_PROJECT_ID == 18 or type(key) ~= "string" then return nil end
  return key:match("%-(.+)$")
end
-- the side "here" means: the open auctioneer's while the auction house is open, else the player's own
local openHouse = nil
local function here()
  if openHouse then return openHouse end
  return sideOf(UnitFactionGroup and UnitFactionGroup("player"))
end
local function houseKey(side)
  if WOW_PROJECT_ID ~= 18 then return realmOf(ns.char()) or "?" end
  local rules = ns.Prices.rules()
  return sideOf(side or here()) .. (rules and "-" .. rules or "")
end
-- is `house` the one at `side`: on Retail also a realm connected to this one, they share the auction house
local function same(house, side)
  if house == houseKey(side) then return true end
  if WOW_PROJECT_ID == 18 or not house then return false end
  for _, realm in ipairs(GetAutoCompleteRealms and GetAutoCompleteRealms() or {}) do if realm == house then return true end end
  return false
end
local function isHere(house) return house ~= nil and ((WOW_PROJECT_ID ~= 18 and house == GOODS) or same(house, here())) end
local function fromHouse(side)
  local sc = DB and type(DB.scan) == "table" and DB.scan
  if not sc then return false end
  if sc.house then return same(sc.house, side) end
  if WOW_PROJECT_ID ~= 18 then return same(realmOf(sc.char), side) end       -- a scan of before 0.29.0
  return sc.faction ~= nil and sideOf(sc.faction) == sideOf(side)
end

-- ---------------------------------------------------------------- live auction prices you see (0.6.0)
-- While the auction house is open the game hands addons what it shows the player: the browse / search list (lowest
-- price and quantity per item) and the lots of one item. PriceHead keeps the newest reading per plain item in
-- PriceHeadDB.live[itemId] = {lowest copper per unit, quantity listed, time, house (above; 0.29.0), real price, its time, its
-- units}. It never sends a search itself. The real price (0.32.0) is the scan's, at 15% of the units, and needs every row of
-- a search; the list and a search still loading know only the lowest lot, so they leave the last real price as it was.
-- Variants (suffix, pet species) are not kept. The oldest readings go first past MAX_LIVE.
-- per item: lowest unit price, units listed, real price (the price at 15% of the listed units, cheapest first)
local REAL_SHARE = 0.15
local function summarise(prices, counts)
  local order = {}
  for k = 1, #prices do order[k] = k end
  table.sort(order, function(x, y) return prices[x] < prices[y] end)
  local total = 0
  for k = 1, #counts do total = total + counts[k] end
  local want, run, real = total * REAL_SHARE, 0, prices[order[#order]]
  for _, k in ipairs(order) do
    run = run + counts[k]
    if run >= want then real = prices[k]; break end
  end
  return math.floor(prices[order[1]] + 0.5), total, math.floor(real + 0.5)
end
local MAX_LIVE = 3000
local liveN = 0
local function trimLive()
  local all = {}
  for id, v in pairs(DB.live) do all[#all + 1] = { id, v[3] or 0 } end
  table.sort(all, function(a, b) return a[2] > b[2] end)
  for i = MAX_LIVE + 1, #all do DB.live[all[i][1]] = nil end
  liveN = math.min(#all, MAX_LIVE)
end
local function Seen(itemId, unit, qty, goods, real)
  if not DB or not itemId or not unit or unit <= 0 then return end
  if ns.char() == "?" and WOW_PROJECT_ID ~= 18 and not goods then      -- the house is the realm of the name
    ns.Named(function() Seen(itemId, unit, qty, goods, real) end)
    return
  end
  if not DB.live[itemId] then liveN = liveN + 1 end
  local house, was, at, units = (goods and WOW_PROJECT_ID ~= 18) and GOODS or houseKey(here()), DB.live[itemId], now(), nil
  qty = math.floor(qty or 0)
  if real then units = qty
  elseif was and was[4] == house then real, at, units = was[5], was[6], was[7] end
  DB.live[itemId] = { math.floor(unit), qty, now(), house, real, real and at, real and units }
  if ns.InventoryPage then ns.InventoryPage.changed() end      -- its sums are of the newest prices
  NoteSell(itemId)
  if liveN > MAX_LIVE + 200 then trimLive() end
end
local function plainKey(key)
  return type(key) == "table" and key.itemID and (key.itemSuffix or 0) == 0 and (key.battlePetSpeciesID or 0) == 0
end
local function ReadBrowse(results)
  local AH = C_AuctionHouse
  results = results or (AH and AH.GetBrowseResults and AH.GetBrowseResults())
  for _, r in ipairs(results or {}) do
    if plainKey(r.itemKey) and r.minPrice then
      local id = r.itemKey.itemID
      local info = WOW_PROJECT_ID ~= 18 and AH and AH.GetItemKeyInfo and AH.GetItemKeyInfo(r.itemKey)
      local was = DB and DB.live[id]                                 -- the game has not loaded the item yet: as it was known before
      local goods = info and info.isCommodity
      if not info then goods = was and was[4] == GOODS end
      Seen(id, r.minPrice, r.totalQuantity, goods)
    end
  end
end
local function ReadCommodity(itemId)
  local AH = C_AuctionHouse
  if not (AH and itemId and AH.GetNumCommoditySearchResults) then return end
  local n = AH.GetNumCommoditySearchResults(itemId) or 0
  if n < 1 then return end
  if not AH.HasFullCommoditySearchResults or AH.HasFullCommoditySearchResults(itemId) then
    local prices, counts = {}, {}
    for i = 1, n do
      local r = AH.GetCommoditySearchResultInfo(itemId, i)
      if r and r.unitPrice and (r.quantity or 0) > 0 then prices[#prices + 1], counts[#counts + 1] = r.unitPrice, r.quantity end
    end
    if #prices > 0 then
      local low, units, real = summarise(prices, counts)
      return Seen(itemId, low, units, true, real)
    end
  end
  -- 0.21.0: rows not all loaded yet would undercount the units the tooltip shows: 0 (unknown) until they are
  local first = AH.GetCommoditySearchResultInfo(itemId, 1)
  local qty = AH.GetCommoditySearchResultsQuantity and AH.GetCommoditySearchResultsQuantity(itemId)
  if first and first.unitPrice then Seen(itemId, first.unitPrice, qty, true) end
end
local function ReadItem(itemKey)
  local AH = C_AuctionHouse
  if not (AH and plainKey(itemKey) and AH.GetNumItemSearchResults) then return end
  local n, prices, counts = AH.GetNumItemSearchResults(itemKey) or 0, {}, {}
  for i = 1, n do
    local r = AH.GetItemSearchResultInfo(itemKey, i)
    if r and r.buyoutAmount and (r.quantity or 0) > 0 then
      prices[#prices + 1], counts[#counts + 1] = r.buyoutAmount, r.quantity      -- 0.14.3: already per unit
    end
  end
  if #prices == 0 then return end
  local low, units, real = summarise(prices, counts)
  -- 0.21.0: a search whose rows are not all loaded keeps its lowest lot (cheapest first) but no units (0: unknown)
  if AH.HasFullItemSearchResults and not AH.HasFullItemSearchResults(itemKey) then units, real = 0, nil end
  Seen(itemKey.itemID, low, units, nil, real)
end

-- ---------------------------------------------------------------- full scan of the auction house (0.10.0, 0.11.0)
-- When the auction house opens, one full scan of it is asked for (C_AuctionHouse.ReplicateItems, at most every 15 min,
-- the game's own limit) unless AuctionDB (AHDB) is loaded: it asks for the same scan itself and both read the one answer.
-- REPLICATE_ITEM_LIST_UPDATE says the list is there. It is read in chunks so the game does not stall: per plain item the
-- lowest buyout per unit, the units listed and the real price (the price at 15% of the listed units, cheapest first, so a
-- few bait lots cannot fake it). Kept in PriceHeadDB.scan (the latest scan only), so it also survives a /reload; the
-- app's data wins whenever it is newer. Nothing is ever bought or posted.
local SCAN, scanAt, scanGen = {}, nil, 0
-- 8c: gear in the bags, per variant: GEAR[itemId][name] = {lowest per unit, units, lots, real price}; GEAR_IDS[itemId] = true for
-- every id that was looked for (no entry in GEAR then means no lots of it). The name is the one in the lot's link, the
-- app's variant name ("Mail Vest of the Bear").
local GEAR, GEAR_IDS = {}, {}
local scanState, scanOpenAt, scanHouse = nil, 0, nil                 -- nil, "waiting", "reading"; Save.lua asks ns.Scan.reading()
-- 0.11.2: PriceHead scans on its own, whatever else is installed. When the auction house opens it asks for the full
-- scan (at most every 15 min, the game's limit) and waits for the answer. The game sends REPLICATE_ITEM_LIST_UPDATE once
-- with the data and then thousands of times while it loads item info: only the first one after opening is read (0.11.0
-- started over on every one of them and stalled the game). The list is shared: if another addon asked first, its
-- answer is read the same way. 1000 lots a frame, flat arrays, weapons and armour left out (their suffix variants would
-- need an item link each), paused in combat. /ph scan off switches it off.
-- 8c: except the weapon and armour ids in the bags (a set made when the read starts, a handful of ids): their lots get
-- one GetReplicateItemLink each and are kept per variant name in PriceHeadDB.scan.gear, for the tooltip's prices.
local SCAN_BATCH = 1000
local WAIT_TIMEOUT = 60
local function ahdbLoaded()
  local fn = (C_AddOns and C_AddOns.IsAddOnLoaded) or IsAddOnLoaded
  return fn and fn("AuctionDB") and true or false
end
local function scanOn() return ns.Options.get("scan") end
local classOf = {}
local function gearItem(itemId)
  local c = classOf[itemId]
  if c == nil then
    local fn = (C_Item and C_Item.GetItemInfoInstant) or GetItemInfoInstant
    c = (fn and select(6, fn(itemId))) or 0
    classOf[itemId] = c
  end
  return c == 2 or c == 4
end
local function busy() return InCombatLockdown and InCombatLockdown() end
-- the weapon and armour ids in the bags that could be sold (not bound, not grey): only their lots get a link
local function bagGear()
  local out = {}
  if not (ns.Holdings and ns.Holdings.bagSlots) then return out end
  ns.Holdings.bagSlots(function(_, _, info)
    local id = info.itemID
    if id and not info.isBound and info.quality ~= 0 and gearItem(id) then out[id] = true end
  end)
  return out
end
local SCAN_MS = 20                                                    -- work per frame, in milliseconds (0.11.5: 8; 0.11.8: 20, the read of 215,000 Forever lots was cut at 45%)
local function ReadReplicate()
  local AH = C_AuctionHouse
  if not (AH and AH.GetNumReplicateItems and AH.GetReplicateItemInfo) then scanState = nil return end
  local n = AH.GetNumReplicateItems() or 0
  if n < 1 then scanState = nil return end
  scanGen = scanGen + 1
  local gen, i = scanGen, 0
  local clock = debugprofilestop                                      -- ms; nil outside the game (tests): fixed batches
  local ids, unit, cnt, nl, missing = {}, {}, {}, 0, 0                -- flat: one entry per lot
  -- 8c: weapon / armour lots of the ids in the bags only, one link each (0.11.0 stalled asking a link for every lot)
  local wanted, gid, gname, gunit, gcnt, gl = bagGear(), {}, {}, {}, {}, 0
  local linkOf = AH.GetReplicateItemLink
  local function cut()
    scanState = nil
    if ns.Options.get("scanmsg") then
      print("|cff66ccffPriceHead|r: the auction house list went away before the scan was read (" .. math.floor(100 * i / n) ..
            "%): not saved. Keep the auction house open until PriceHead says it is done.")
    end
  end
  local function step()
    if gen ~= scanGen then return end
    -- 0.11.5: closing the window does not stop the read while the game still holds the list (AuctionDB reads on too);
    -- only a list that is gone or shrank cuts it, and a cut scan is never saved
    if ns.host ~= "ah" and (AH.GetNumReplicateItems() or 0) ~= n then cut() return end
    if busy() then C_Timer.After(1, step) return end                -- never during combat
    -- 0.11.5: as many lots as fit in SCAN_MS of this frame (AuctionDB's whole read takes about a second)
    local stop = clock and (clock() + SCAN_MS) or nil
    local last = stop and (n - 1) or (math.min(n, i + SCAN_BATCH) - 1)
    local idx = i
    while idx <= last do
      local _, _, count, _, _, _, _, _, _, buyout, _, _, _, _, _, _, itemId = AH.GetReplicateItemInfo(idx)
      if not itemId then
        missing = missing + 1
      elseif buyout and buyout > 0 and count and count > 0 then
        if not gearItem(itemId) then
          nl = nl + 1
          ids[nl], unit[nl], cnt[nl] = itemId, buyout / count, count
        elseif wanted[itemId] and linkOf then
          local link = linkOf(idx)
          local name = type(link) == "string" and link:match("|h%[(.-)%]|h")
          if name then
            gl = gl + 1
            gid[gl], gname[gl], gunit[gl], gcnt[gl] = itemId, name, buyout / count, count
          end
        end
      end
      idx = idx + 1
      if stop and idx % 200 == 0 and clock() > stop then break end
    end
    i = idx
    if i < n then C_Timer.After(0, step) return end
    if missing > n * 0.05 then cut() return end                       -- the list emptied under us
    local byP, byC = {}, {}
    for k = 1, nl do
      local id = ids[k]
      local p = byP[id]
      if not p then p = {}; byP[id] = p; byC[id] = {} end
      p[#p + 1] = unit[k]
      byC[id][#byC[id] + 1] = cnt[k]
    end
    local t = now()
    SCAN = {}
    for id, p in pairs(byP) do
      local low, units, real = summarise(p, byC[id])
      SCAN[id] = { low, units, t, real }
    end
    GEAR, GEAR_IDS = {}, wanted
    for k = 1, gl do
      local byName = GEAR[gid[k]] or {}
      GEAR[gid[k]] = byName
      local lots = byName[gname[k]]
      if not lots then lots = { {}, {} }; byName[gname[k]] = lots end
      lots[1][#lots[1] + 1], lots[2][#lots[2] + 1] = gunit[k], gcnt[k]
    end
    for _, byName in pairs(GEAR) do
      for name, lots in pairs(byName) do                              -- fields that are there already: the loop allows it
        local low, units, real = summarise(lots[1], lots[2])
        byName[name] = { low, units, #lots[1], real }
      end
    end
    scanAt, scanState = t, nil
    -- 0.11.3: who scanned which side, so the app can check the scan against the right API house (price_check.py)
    local scan = { at = t, items = SCAN, faction = scanHouse, gear = GEAR, gearIds = GEAR_IDS }
    ns.Named(function()
      scan.char, scan.house = ns.char(), houseKey(scan.faction)
      if DB then DB.scan = scan end
    end)
    if ns.InventoryPage then ns.InventoryPage.changed() end
    ns.safe(ns.CraftLine.update)                                      -- an open profession window: the new prices
    if ns.Options.get("scanmsg") then
      local items = 0
      for _ in pairs(SCAN) do items = items + 1 end
      print(string.format("|cff66ccffPriceHead|r: |cff40ff40scan done, you can close the auction house|r (%d items).", items))
    end
  end
  step()
end
-- the first list event after the auction house opened (or after our own request) is the data; the rest are not
local function OnReplicate()
  if scanState ~= "waiting" or not scanOn() then return end
  scanState = "reading"
  ReadReplicate()
end
-- 0.32.0 (owner, 26.12): a visit before the game allows the next scan says how long is left, and one line comes when it
-- can be scanned again, wherever the character is; with the auction house open the scan simply starts
local readyFor                                                       -- the ownScanAt a timer already waits for
local function say(text)
  if ns.Options.get("scanmsg") then print("|cff66ccffPriceHead|r: " .. text) end
end
local AskScan
local function watchReady()
  local asked = DB and DB.ownScanAt
  local left = asked and 900 - (now() - asked) or 0
  if left <= 0 or readyFor == asked then return end
  readyFor = asked
  C_Timer.After(left, function()
    if DB.ownScanAt ~= asked or not scanOn() or ns.Scan.nextIn() then return end
    if openHouse then safe(AskScan) else say("|cff40ff40you can scan now|r. Open the auction house.") end
  end)
end
function AskScan()
  if not (DB and scanOn()) then return end
  -- the auctioneer's side, as AuctionDB reads it: Alliance, Horde, or Neutral for the goblin auction houses
  scanHouse = (UnitFactionGroup and UnitFactionGroup("npc")) or "Neutral"
  local AH = C_AuctionHouse
  scanState, scanOpenAt = "waiting", now()
  local opened = scanOpenAt
  C_Timer.After(WAIT_TIMEOUT, function() if scanState == "waiting" and scanOpenAt == opened then scanState = nil end end)
  if not (AH and AH.ReplicateItems) then return end
  local wait = ns.Scan.nextIn()                                       -- the game allows one every 15 min
  if wait then
    say("next scan in " .. wait .. " min. I'll tell you when it's ready.")
    watchReady()
    return
  end
  DB.ownScanAt = now()
  AH.ReplicateItems()
  watchReady()
  -- One line at once (owner, 7.12: the game takes up to a minute to hand the lots over, and drops them when the window
  -- closes) and one when it is done or cut: no more (0.29.0)
  if ns.Options.get("scanmsg") then
    print("|cff66ccffPriceHead|r: scanning. Keep the auction house open, it can take a minute.")
  end
end
local function LoadScan()
  if DB and type(DB.scan) == "table" and type(DB.scan.items) == "table" then
    SCAN, scanAt = DB.scan.items, DB.scan.at
    GEAR = type(DB.scan.gear) == "table" and DB.scan.gear or {}
    GEAR_IDS = type(DB.scan.gearIds) == "table" and DB.scan.gearIds or {}
  end
end
PriceHead.houseKey = houseKey
PriceHead.live = function(itemId) return DB and DB.live and DB.live[itemId] end
PriceHead.scan = function(itemId) return SCAN[itemId] end
-- 0.14.3: minutes until the game allows the next full scan (at least 1), or nil when one may be asked for now
local function nextIn()
  local left = 900 - (now() - (DB and DB.ownScanAt or 0))
  if left <= 0 then return nil end
  return math.max(1, math.ceil(left / 60))
end
ns.Scan = {
  nextIn = nextIn,
  last = function()                                                  -- when the auction house of this character was last read whole
    local s = DB and type(DB.scan) == "table" and DB.scan
    return s and isHere(s.house) and tonumber(s.at) or nil
  end,
  reading = function() return scanState == "reading" end,
  houseClosed = function() if scanState == "waiting" then scanState = nil end end,
  stop = function() scanGen, scanState = scanGen + 1, nil end,       -- /ph scan off: stops a read that is running
  item = function(itemId) return SCAN[itemId] end,
  gear = function(itemId) return GEAR[itemId] end,                   -- {[variant name] = {lowest, units, lots, real}} | nil
  gearLooked = function(itemId) return GEAR_IDS[itemId] == true end, -- the last scan looked for this gear id
  isGear = gearItem,
  at = function() return scanAt end,
  ahdbLoaded = ahdbLoaded,
  sideOf = sideOf,
  fromHouse = fromHouse,                                              -- (house) -> the saved scan was read there
  here = here,
  isHere = isHere,                                                    -- (house of a kept price) -> it is the one here
}
ns.Options.onChange(function() if not scanOn() then ns.Scan.stop() end end)

ns.On("ADDON_LOADED", function()
  LoadScan()
  for _ in pairs(DB.live) do liveN = liveN + 1 end
  watchReady()
end)
ns.On("AUCTION_HOUSE_SHOW", function()
  openHouse = sideOf(UnitFactionGroup and UnitFactionGroup("npc"))
  safe(AskScan)
end)
ns.On("AUCTION_HOUSE_CLOSED", function() openHouse = nil end)
ns.On("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED", function() safe(ReadBrowse) end)
ns.On("AUCTION_HOUSE_BROWSE_RESULTS_ADDED", function(results) safe(ReadBrowse, results) end)
ns.On("COMMODITY_SEARCH_RESULTS_UPDATED", function(itemId) safe(ReadCommodity, itemId) end)
ns.On("ITEM_SEARCH_RESULTS_UPDATED", function(itemKey) safe(ReadItem, itemKey) end)
-- 0.32.0: more rows of the same search, loaded as the player scrolls
ns.On("COMMODITY_SEARCH_RESULTS_ADDED", function(itemId) safe(ReadCommodity, itemId) end)
ns.On("ITEM_SEARCH_RESULTS_ADDED", function(itemKey) safe(ReadItem, itemKey) end)
ns.On("REPLICATE_ITEM_LIST_UPDATE", function() safe(OnReplicate) end)
