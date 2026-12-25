-- PriceHead: the PH lines in item tooltips and over a recipe (the profession window). Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, safe = ns.now, ns.safe
local NoteSell, itemIdOf, isVariant, appData = ns.NoteSell, ns.itemIdOf, ns.isVariant, ns.appData
local auctionVariant = ns.auctionVariant

-- ---------------------------------------------------------------- tooltip lines (0.5.0; 8g: flat lines again)
-- PriceHeadAppData comes from the addon PriceHead_App that the Market Intelligence app writes into the AddOns folder
-- (read by the game at login or /reload). items[id] = {market, min, units, tier, perDay, change, sure buys a day};
-- vn[full name] = {market, min, units} for a suffix variant; sold/bought[id] = {unit, ts}; de[id] = {copper, exact}.
-- Money with the game's coin icons (GetCoinTextureString does not exist on every client): 2s 9c, 1g 10s; zero units left out.
-- coins(c, true) pads silver and copper after a higher unit to two digits (1s 05c), so a column of money lines up: the
-- tooltip lines (right-aligned, "9s 07c") use it.
local ICON = { g = "|TInterface\\MoneyFrame\\UI-GoldIcon:0:0:2:0|t", s = "|TInterface\\MoneyFrame\\UI-SilverIcon:0:0:2:0|t",
               c = "|TInterface\\MoneyFrame\\UI-CopperIcon:0:0:2:0|t" }
local function coins(c, pad)
  c = math.floor((tonumber(c) or 0) + 0.5)
  local g, si, co = math.floor(c / 10000), math.floor(c / 100) % 100, c % 100
  local out = {}
  if g > 0 then out[#out + 1] = g .. ICON.g end
  if si > 0 then out[#out + 1] = ((pad and #out > 0) and ("%02d"):format(si) or si) .. ICON.s end
  if co > 0 or #out == 0 then out[#out + 1] = ((pad and #out > 0) and ("%02d"):format(co) or co) .. ICON.c end
  return table.concat(out, " ")
end
local GREEN, RED = "|cff4fd27a", "|cfff07a6a"                      -- signed changes only
local BLUE = "|cff66b3ff"                                           -- 0.17.0: the "×N" of a stack total (Shift)
local function agoText(ts)
  local A, d = ns.L.tip.ago, now() - (tonumber(ts) or 0)
  if d < 3600 then return A.min:format(math.max(1, math.floor(d / 60))) end
  if d < 172800 then return A.h:format(math.floor(d / 3600)) end
  return A.d:format(math.floor(d / 86400))
end
local function pct(v)
  v = tonumber(v)
  if not v then return nil end
  local t = (v > 0 and "+" or "") .. v .. "%"
  if v > 0 then return GREEN .. t .. "|r" end          -- 0.15.0: the colour by its sign (the caller shows it only
  if v < 0 then return RED .. t .. "|r" end            -- when the price moved by 1s or more)
  return t
end
-- the time of the saved full scan when it speaks for the auction house here (its side; on Retail its realm) and is at
-- most maxAge old (nil: any age), else nil
local function scanHere(maxAge)
  local at = ns.Scan.at()
  if not at or not ns.Scan.fromHouse(ns.Scan.here()) then return nil end
  if maxAge and now() - at > maxAge then return nil end
  return at
end
local DAY = 24 * 3600
-- the in-game scan of a plain item when it is from here and newer than the app's data (or the app lacks the item)
local function freshScan(itemId)
  local at = scanHere()
  local sc = at and ns.Scan.item(itemId)
  local A = appData()
  if sc and A.at and A.at >= sc[3] and A.items and A.items[itemId] then return nil end
  return sc
end
local function fullName(link)
  local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  local ok, full = false, nil
  if info and link then ok, full = pcall(info, link) end
  if ok and type(full) == "string" and full ~= "" then return full end
  return link and link:match("|h%[(.-)%]|h")
end
-- can it go on the auction house at all: not bound (the caller knows), not grey (the vendor's), not a quest item
local function sellable(itemId, link)
  local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  if info then
    local ok, name, _, quality = pcall(info, link or itemId)
    if ok and name and quality == 0 then return false end
  end
  local inst = (C_Item and C_Item.GetItemInfoInstant) or GetItemInfoInstant
  if inst then
    local ok, class = pcall(function() return select(6, inst(itemId)) end)
    if ok and class == 12 then return false end
  end
  return true
end
-- the suffixes of a variant: {low, high, n, units} from the scan's gear of this id (by name), else the app's names of
-- the same base item ("Lodestone Hoop of ..."); n the suffixes, units the pieces listed (0.22.0); nil when none is known
local function range(list)
  local lo, hi, n, units = nil, nil, 0, 0
  for _, e in ipairs(list) do
    local p = e[1]
    n = n + 1
    -- units unknown for one suffix (app data before 0.22.0, a scan entry without them): the total is unknown, never
    -- shown as a smaller exact count
    local u = tonumber(e[2])
    units = (units and u) and units + u or nil
    if not lo or p < lo then lo = p end
    if not hi or p > hi then hi = p end
  end
  return n > 0 and { lo, hi, n, units } or nil
end
-- The app's variant names by base item, built once per loaded vn table (PriceHeadAppData is replaced on /reload; a
-- hover must not walk its thousands of names): a name "A of B of C" is listed under "A" and "A of B", so a lookup by
-- the base item's name finds every name that starts with "<base> of ". byBase[base] = {{name, lowest, units}, ...}
local vnIndex = { vn = nil, byBase = nil }
local function namesOf(base)
  local vn = appData().vn
  if type(vn) ~= "table" then return nil end
  if vnIndex.vn ~= vn then
    local by = {}
    for name, v in pairs(vn) do
      local p = type(name) == "string" and type(v) == "table" and (tonumber(v[2]) or tonumber(v[1]))
      if p then
        local from = 1
        while true do
          local i = name:find(" of ", from, true)
          if not i then break end
          local key = name:sub(1, i - 1)
          local list = by[key] or {}
          by[key] = list
          list[#list + 1] = { name, p, tonumber(v[3]) }
          from = i + 4
        end
      end
    end
    vnIndex.vn, vnIndex.byBase = vn, by
  end
  return vnIndex.byBase[base]
end
-- extra (0.22.0, Shift over a priced variant): {price, units} of this suffix as its Price line shows them, added to
-- the others ("any suffix" = this one too); nil when no other suffix is known, whatever extra is
local function othersOf(itemId, full, fromScan, extra, link)
  local list = {}
  if fromScan then
    for name, v in pairs(ns.Scan.gear(itemId) or {}) do
      if name ~= full and type(v) == "table" and tonumber(v[1]) then list[#list + 1] = { v[1], tonumber(v[2]) } end
    end
    if #list > 0 then
      if extra then list[#list + 1] = extra end
      return range(list), "scan"
    end
  end
  local A = appData()
  if A.versions or A.suffixes then                                     -- by the item's id, no name needed (Prices.lua)
    local _, rest = ns.Prices.variants(A, itemId, link)
    local plain = A.versions and A.items and A.items[itemId]
    if #rest == 0 and plain and not extra then rest[1] = { plain[2] or plain[1], plain[3] } end     -- on sale only without bonus ids
    if #rest == 0 then return nil end
    if extra then rest[#rest + 1] = extra end
    return range(rest), "app"
  end
  if not full then return nil end
  local base = ns.itemName(itemId)
  if base == "" then base = full:match("^(.*) of ") or "" end
  if base == "" then return nil end
  for _, e in ipairs(namesOf(base) or {}) do
    if e[1] ~= full then list[#list + 1] = { e[2], e[3] } end
  end
  if #list == 0 then return nil end
  if extra then list[#list + 1] = extra end
  return range(list), "app"
end
-- the suffix part of a variant's name ("of the Eagle"): the full name after the base item's name, else after its last
-- " of "; nil for a piece without a suffix (bonus ids only)
local function suffixOf(itemId, full)
  if not full then return nil end
  local base = ns.itemName(itemId)
  if base ~= "" then
    if full == base then return nil end                               -- "Band of Kings" itself has no suffix
    if full:sub(1, #base + 1) == base .. " " then return full:sub(#base + 2) end
  end
  local tail = full:match("^.* (of .+)$")
  return tail
end
-- 0.32.0 (owner, 25 Dec): the price of a plain item, read here for the tooltip, the chat and the crafts alike: {price, at =,
-- listed =, from = "scan" | "app" | "search" | "lowest"} or nil. It means one thing, the price at 15% of the units on sale,
-- from the newest of the scan, a search with every row and the app. A lowest lot seen later says only that nothing is
-- cheaper: it is the price when it stands above the known one, or when nothing else is known.
local function plainPrice(itemId, link)
  local A = appData()
  local it, sc, P = A.items and A.items[itemId], freshScan(itemId), nil
  -- gear in the bags has no plain scan price: its own name in the scan's gear (a piece without a suffix, or an
  -- enchanted or gemmed one: the same lots). The scan keeps only weapons and armour there (Scan.lua bagGear)
  if not sc and WOW_PROJECT_ID == 18 then
    local at = scanHere(DAY)
    local g = at and (ns.Scan.gear(itemId) or {})[(link and fullName(link)) or ns.itemName(itemId)]
    if type(g) == "table" and not (it and A.at and A.at >= at) then sc = { g[1], g[2], at, g[4] } end
  end
  if sc then P = { sc[4] or sc[1], at = sc[3], listed = sc[2], from = "scan" }
  elseif it and (it[1] or it[2]) then P = { it[1] or it[2], at = A.at, listed = it[3], from = "app" } end
  local lv = DB and DB.live and DB.live[itemId]
  if not (lv and ns.Scan.isHere(lv[4])) then return P end              -- 0.29.0: seen on this auction house
  local function newer(at) return now() - at < DAY and not (P and tonumber(P.at) and P.at >= at) end
  if lv[5] and newer(lv[6]) then P = { lv[5], at = lv[6], listed = lv[7], from = "search" } end
  if newer(lv[3]) and (not P or lv[1] > P[1]) then P = { lv[1], at = lv[3], listed = lv[2], from = "lowest" } end
  return P
end
local function unitPrice(itemId)
  local P = plainPrice(itemId)
  return P and P[1]
end
local lastStep = nil                                                  -- the variant step that answered (/ph why)
local CUT = 0.05                                                      -- the auction house's cut of a sale
-- "8,500": thousands with a comma
local function count(n)
  local t = tostring(math.floor(n))
  while true do
    local k
    t, k = t:gsub("^(%d+)(%d%d%d)", "%1,%2")
    if k == 0 then return t end
  end
end
-- 0.24.0: the cost of the pairs {id, n, id, n, ...} of list from index first; nil when a reagent has no price (a lone
-- tail is dropped, as before)
local function plainCost(list, first)
  local cost = 0
  for i = first, #list - 1, 2 do
    local p = unitPrice(list[i])
    if not p then return nil end
    cost = cost + p * (tonumber(list[i + 1]) or 1)
  end
  return cost
end
-- 0.24.0: the app's craftsr[id] = {{made, {plain id, n, ...}, {id, n, id, n, ...ranks of slot 1}, {slot 2...}}, ...};
-- a slot costs its cheapest priced rank, a slot with no priced rank leaves the recipe unpriced. A rank without a count
-- (an odd tail or a non-number n) cannot be priced and is skipped; malformed parts leave the recipe unpriced.
local function slotRecipeCost(r)
  if type(r[2]) ~= "table" then return nil end
  local cost = plainCost(r[2], 1)
  if not cost then return nil end
  for s = 3, #r do
    local slot, cheapest = r[s], nil
    if type(slot) ~= "table" then return nil end
    for i = 1, #slot, 2 do
      local n = tonumber(slot[i + 1])
      local p = n and unitPrice(slot[i])
      if p then
        local c = p * n
        if not cheapest or c < cheapest then cheapest = c end
      end
    end
    if not cheapest then return nil end
    cost = cost + cheapest
  end
  return cost
end
-- 0.16.0 (PriceHead step 3): what one item costs to craft, the cheapest of its confirmed recipes (the app's crafts[id]
-- = {{made, reagentId, count, ...}, ...}) with every reagent priced (the in-game scan, else the app); nil when none is
-- 0.24.0: also the recipes with slots (craftsr[id]); entries that are not tables are skipped
local function craftCost(itemId)
  local best
  local function consider(cost, made)
    if cost and cost > 0 then
      cost = cost / math.max(1, tonumber(made) or 1)
      if not best or cost < best then best = cost end
    end
  end
  local list = appData().crafts and appData().crafts[itemId]
  if type(list) == "table" then
    for _, r in ipairs(list) do
      if type(r) == "table" then consider(plainCost(r, 2), r[1]) end
    end
  end
  local ranked = appData().craftsr and appData().craftsr[itemId]
  if type(ranked) == "table" then
    for _, r in ipairs(ranked) do
      if type(r) == "table" then consider(slotRecipeCost(r), r[1]) end
    end
  end
  return best
end
-- 0.17.3 (owner, 7.12, like Disenchantry): a material in Shift's disenchant results with its icon and its name in its
-- quality's colour; the plain name (or "#id") where the client does not know them yet
local function matLabel(mat)
  local name = ns.itemName(mat)
  if name == "" then name = "#" .. tostring(mat) end
  local icon = (C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(mat)) or (GetItemIcon and GetItemIcon(mat))
  local quality = C_Item and C_Item.GetItemQualityByID and C_Item.GetItemQualityByID(mat)
  if quality == nil then
    local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
    if info then
      local ok, q = pcall(function() return select(3, info(mat)) end)
      quality = ok and tonumber(q) or nil
    end
  end
  -- 0.17.5: the colour from whichever the client has (Forever's client has no global GetItemQualityColor): the
  -- quality table's "|cff...", C_Item.GetItemQualityColor or the old global; the hex without "|c" in the last two
  local hex
  local q = tonumber(quality)
  local row = q and type(ITEM_QUALITY_COLORS) == "table" and ITEM_QUALITY_COLORS[q]
  if type(row) == "table" and type(row.hex) == "string" and row.hex:find("^|c") then
    hex = row.hex:sub(3)
  else
    local get = (C_Item and C_Item.GetItemQualityColor) or GetItemQualityColor
    if q and get then
      local ok, _, _, _, h = pcall(get, q)
      hex = ok and type(h) == "string" and h or nil
    end
  end
  if hex then name = "|c" .. (#hex == 6 and "ff" .. hex or hex) .. name .. "|r" end
  if icon then name = "|T" .. tostring(icon) .. ":0|t " .. name end
  return name
end
-- the vendor's price of one unit (GetItemInfo's 11th value), 0 when it buys none
local function vendorPrice(itemId)
  local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  if not info then return 0 end
  local ok, v = pcall(function() return select(11, info(itemId)) end)
  return ok and tonumber(v) or 0
end
-- 0.15.0 (PriceHead): the PH lines of one item, a list of {left, right}, every left text "PH <what>", in this order:
--   Price (or Any suffix, or Not seen on the AH), Sells, Craft cost, Disenchant avg, Vendor pays more, your newest trade.
-- Price: what a unit really sells for, the price at 15% of the units on sale (plainPrice above says from where); the age of
-- its data in brackets, the 24 h change in colour when it moved by 1s or more.
-- No lowest-lot line (owner, 7.12): the auction house, AuctionDB and Auctionator show it. A suffix variant is priced by
-- its own full name (no suffix in the label: the item's name shows it): 1) this house's scan of the gear in the bags
-- (at most 24 h old), 2) the app's data; when neither has it, "Any suffix" (0.22.0; was "Similar") with the range of
-- its other suffixes and their units listed. A
-- sellable item without any price: "Not seen on the AH"; a bound one (0.15.1): its price, disenchant and your trades.
-- Sells: only the sure buys a day (the lower bound of the app's demand, owner 7.12: we show what we know was bought),
-- per week when under one a day, and (0.21.0) how many are listed. bound: the caller read the tooltip (nil: not
-- known, treated as sellable).
-- "80s – 1g 80s · 4 listed": the range of a variant's suffixes and the pieces listed of all of them (0.22.0)
local function anyValue(r)
  local T = ns.L.tip
  local value = r[1] == r[2] and coins(r[1], true) or T.range:format(coins(r[1], true), coins(r[2], true))
  local units = tonumber(r[4])
  return (units and units >= 1) and T.listed:format(value, count(units)) or value
end
-- Every price known of one item and what it was read from. price: what a unit goes for, nil when this very suffix or level
-- has none (then `last` or `others` may say something)
local function pricesOf(itemId, link, bound)
  local A = appData()
  local step
  local variant = auctionVariant(link)          -- an enchant or gems do not make another AH product (3 Dec)
  -- Retail (0.28.0): gear is one AH product per item level and suffix, whether this piece carries bonus ids or not. The addon's own
  -- scan knows a piece only by its name, which every level shares, so there it gives "Any version", never "Price"
  local retail, levels = WOW_PROJECT_ID ~= 18, A.versions
  if retail and not variant then
    local own, rest = nil, {}
    if levels then own, rest = ns.Prices.variants(A, itemId, link) end
    variant = own ~= nil or #rest > 0 or ns.Prices.last(A, itemId, link) ~= nil or (not (A.items and A.items[itemId]) and scanHere(DAY) and next(ns.Scan.gear(itemId) or {}) ~= nil)
  end
  -- the prices: each with its source {at = when}
  local minP, minSrc, realP, realSrc, others, othersSrc, change, it
  local last                                    -- 0.31.0: {price, when} of a variant that is not on sale now
  local listed                                  -- 0.21.0: the units on the AH, from the same data as the price
  -- 0.15.1 (owner, 7.12): a bound piece (worn, soulbound) shows its price too: what it is worth, what a new one costs.
  -- It cannot be sold, so it gets no Sells line and no "not seen", and disenchanting is never green against that price.
  if bound and not variant then step = "bound" end
  if variant then
    local full = fullName(link)
    local at = scanHere(DAY)
    local mine = not retail and at and full and (ns.Scan.gear(itemId) or {})[full]
    local v
    if levels or A.suffixes then v = ns.Prices.variants(A, itemId, link)
    else v = full and type(A.vn) == "table" and A.vn[full] end
    if type(mine) == "table" then
      step = "scan"
      realP, realSrc, listed = mine[4] or mine[1], { at = at }, mine[2]
    elseif type(v) == "table" then
      step = "app"
      local src = { at = A.at }
      minP, minSrc, realP, realSrc, listed = v[2] or v[1], src, v[1], src, v[3]
    else
      local looked = not levels and at and ns.Scan.gearLooked(itemId)
      local r, from = othersOf(itemId, not retail and full or nil, looked, nil, link)
      if not r and levels and at then r, from = othersOf(itemId, nil, true, nil, link) end    -- the scan knows its name
      if r then others, othersSrc = r, (from == "scan") and { at = at } or { at = A.at } end
      -- 0.31.0: its own last price, when it was listed within a day before the newest look that did not find it. The
      -- app's data has no older one; the scan may have looked later
      last = ns.Prices.last(A, itemId, link)
      if last and looked and at - last[2] > DAY then last = nil end
      step = last and "last" or r and "others" or "none"
    end
  else
    it = A.items and A.items[itemId]
    local P = plainPrice(itemId, link)
    if P then
      realP, realSrc, listed = P[1], { at = P.at }, P.listed
      -- 24 h: the app's own; for a scan or a search against the app's market a day before its data (market / (1 + change)).
      -- A lowest lot is no market price, so it has none
      local market, ch = it and it[1], it and it[6]
      if P.from == "app" then change = ch
      elseif P.from ~= "lowest" and market and ch then
        local before = market / (1 + ch / 100)
        if before > 0 then change = math.floor((P[1] / before - 1) * 100 + 0.5) end
      end
    end
  end
  return { variant = variant, retail = retail, levels = levels, price = realP or minP, src = realP and realSrc or minSrc,
           others = others, othersSrc = othersSrc, change = change, it = it, last = last, listed = listed, step = step }
end
local function TooltipLines(itemId, link, bound, stack, shift)
  lastStep = nil
  -- 0.17.0 (Shift, owner 7.12): over a stack the money lines are the stack's total and say "×N" in blue; over one piece
  -- (gear) the disenchant line opens into its results
  local n = (shift and tonumber(stack) and tonumber(stack) > 1) and math.floor(tonumber(stack)) or 1
  if not itemId then return {} end
  if not ns.Options.get("tooltip") then return {} end
  local T, A = ns.L.tip, appData()
  local P = pricesOf(itemId, link, bound)
  lastStep = P.step
  local variant, retail, levels, others, othersSrc = P.variant, P.retail, P.levels, P.others, P.othersSrc
  local change, it, last, listed = P.change, P.it, P.last, P.listed
  local anyLabel = retail and T.anyVersion or T.anySuffix
  local out = {}
  local function row(label, value) out[#out + 1] = { T.mark:format(label), value } end
  local function times(label) return n > 1 and T.times:format(label, BLUE .. T.count:format(n) .. "|r") or label end
  local function aged(label, src)
    local at = src and tonumber(src.at)
    return at and T.meta:format(label, agoText(at)) or label
  end
  local priceP, priceSrc = P.price, P.src
  if priceP then
    local value = coins(priceP * n, true)
    -- the 24 h change only when it moved the price by 1s or more (a few copper of a cheap item is noise)
    local ch = tonumber(change)
    if ch and ch ~= 0 and math.abs(priceP - priceP / (1 + ch / 100)) >= 100 then value = value .. " " .. pct(ch) end
    -- 0.22.0 (owner, 15.12): a suffix variant has no Sells line, so its units listed stand beside its price ("1g 64s ·
    -- 3 listed"): 43 % of the Forever variants have one lot, one seller's ask rather than a market. Per unit, not ×N.
    local units = variant and tonumber(listed)
    if units and units >= 1 then value = T.listed:format(value, count(units)) end
    row(aged(times(T.price), priceSrc), value)
    -- 0.22.0: Shift over a priced variant that can be sold adds every suffix of the item: the others (the scan when it
    -- saw another one, else the app) and this one as its Price line shows it, so the range always holds that price.
    -- Whether it is a cheap or a dear suffix: Forever, 15.12, 47 % of the variants cost 1.5x or more over the
    -- cheapest suffix of their item. Only when another suffix is known; its age only when it is not the price's.
    if variant and shift and not bound then
      local full = fullName(link)
      local at = scanHere(DAY)
      local r, from = othersOf(itemId, full, not levels and at and ns.Scan.gearLooked(itemId), { priceP, tonumber(listed) }, link)
      if r then
        local src = (from == "scan") and { at = at } or { at = A.at }
        local label = (priceSrc and src.at == priceSrc.at) and anyLabel or aged(anyLabel, src)
        row(label, anyValue(r))
      end
    end
  elseif last then
    -- 0.31.0 (owner, 23.12): "Last price (6 h ago)", nobody's ask any more: only to be read, so disenchanting, the vendor
    -- and the craft are not weighed against it. The range of the others on Shift, as over a priced variant
    row(aged(T.lastPrice, { at = last[2] }), coins(last[1], true))
    if shift and others and not bound then row(aged(anyLabel, othersSrc), anyValue(others)) end
  elseif others then
    row(aged(anyLabel, othersSrc), anyValue(others))
  elseif not bound and sellable(itemId, link) then
    -- nothing priced: "Not seen on the AH" when something looked (the app's data, or this house's scan of such items),
    -- with the age of the newer look. Without the levels (an older app's file) the app's
    -- data says nothing of a Retail variant
    local at = scanHere()
    local looked = at and (variant and ns.Scan.gearLooked(itemId) or (not variant and not ns.Scan.isGear(itemId))
                           or ns.Scan.gearLooked(itemId))
    local appLooked = type(A.items) == "table" and not A.away and (not variant or levels ~= nil or (not retail and type(A.vn) == "table"))
    if looked or appLooked then
      local seen = looked and { at = at } or nil
      if appLooked and tonumber(A.at) and (not seen or A.at > seen.at) then seen = { at = A.at } end
      out[#out + 1] = { T.mark:format(aged(T.notSeen, seen)) }
    end
  end
  local low = not bound and it and tonumber(it[7])
  if low and low > 0 and ns.Options.get("tipSells") then
    -- 0.21.0 (owner, 12.12): "42+/day · 214 listed", the supply beside the sure buys (never as "days": the buys are a
    -- lower bound); per unit, Shift does not multiply it
    local units = tonumber(listed)
    local function withListed(t) return (units and units >= 1) and T.listed:format(t, count(units)) or t end
    if low >= 1 then row(T.sells, withListed(T.perDay:format(count(low))))
    elseif math.floor(low * 7) >= 1 then row(T.sells, withListed(T.perWeek:format(count(low * 7)))) end
  end
  -- 0.16.0: what one costs to craft; beside it in brackets the profit of crafting and selling one after the AH cut (a
  -- bound piece too: a new one can be sold). A recipe item ("Pattern: X", the app's taught[id]) shows the cost of what it teaches,
  -- against that item's price.
  local makes = A.taught and tonumber(A.taught[itemId])
  local craftOf, sellOf = itemId, priceP
  if makes then craftOf, sellOf = makes, unitPrice(makes) end
  local cc = ns.Options.get("tipCraft") and craftCost(craftOf)
  if cc then
    local value = coins(cc * n, true)
    if sellOf then                               -- 0.16.1: a bound piece too: the profit of crafting and selling a new one
      local profit = (sellOf * (1 - CUT) - cc) * n
      value = T.withProfit:format(value, (profit >= 0 and GREEN .. "+" or RED .. "-") .. coins(math.abs(profit), true) .. "|r")
    end
    row(times(T.craftCost), value)
  end
  -- 0.13.0: what disenchanting it gives on average (the app's chances, materials at the market after the AH cut),
  -- "at least" when only part of the outcomes is known; green when it beats selling (after the cut). A suffix variant
  -- too: the item level and quality decide, not the suffix.
  local de = A.de and A.de[itemId]
  if de and de[1] and de[1] > 0 and ns.Options.get("tipDe") then
    local txt = (de[2] == 1 and T.deAbout or T.deAtLeast):format(coins(de[1], true))
    if priceP and not bound and de[1] > priceP * (1 - CUT) then txt = GREEN .. txt .. "|r" end
    row(T.de, txt)
    -- Shift over one piece: each result, its chance, how many and the price of one (the app's results, deo[k])
    local parts = shift and n == 1 and tonumber(de[3]) and A.deo and A.deo[tonumber(de[3])]
    if type(parts) == "table" then
      for i = 1, #parts - 3, 4 do
        local mat, chance, lo, hi = parts[i], tonumber(parts[i + 1]) or 0, parts[i + 2], parts[i + 3]
        local p = chance * 100
        local pctText = (p >= 1 or p == 0) and T.pctWhole:format(math.floor(p + 0.5)) or T.pctTenth:format(p)
        local qty = (lo == hi) and tostring(lo) or T.qtyRange:format(lo, hi)
        -- the price the value was counted with: the app's lowest lot of the material (the Market column's rule), so
        -- the results add up to the value; else the freshest price there is
        local it = A.items and A.items[mat]
        local each = (it and tonumber(it[2])) or unitPrice(mat)
        row(T.dePart:format(matLabel(mat)),
            each and T.dePartPriced:format(qty, pctText, coins(each, true)) or T.dePartValue:format(qty, pctText))
      end
    end
  end
  -- 0.16.0: the vendor, only when it pays more than selling on the AH after the cut (a bound piece: more than
  -- disenchanting it; the game shows its sell price anyway)
  local vend = vendorPrice(itemId)
  if vend > 0 then
    local other = bound and (de and de[1]) or (not bound and priceP and priceP * (1 - CUT))
    if other and vend > other then row(times(bound and T.vendorBound or T.vendor), coins(vend * n, true)) end
  end
  -- your newest trade of it, one line
  local s, b = A.sold and A.sold[itemId], A.bought and A.bought[itemId]
  local t, label = s, T.sold
  if b and (not s or (tonumber(b[2]) or 0) > (tonumber(s[2]) or 0)) then t, label = b, T.bought end
  if t and ns.Options.get("tipTrade") then row(T.meta:format(label, agoText(t[2])), coins(t[1], true)) end
  return out
end
-- the drawing (8g): the whole left text light orange, values white
local TIP = { 0.86, 0.62, 0.36 }
local function draw(tt, lines)
  local r, g, b = TIP[1], TIP[2], TIP[3]
  for _, l in ipairs(lines) do
    if l[2] then tt:AddDoubleLine(l[1], l[2], r, g, b, 1, 1, 1) else tt:AddLine(l[1], r, g, b) end
  end
end
-- bound to a character or the account (or a quest item): the tooltip says so in one of its lines. data: the tooltip
-- data the game hands the post call (lines with leftText); else the tooltip's own left texts.
local BOUND = { "ITEM_SOULBOUND", "ITEM_BIND_ON_PICKUP", "ITEM_BIND_QUEST", "ITEM_ACCOUNTBOUND", "ITEM_BNETACCOUNTBOUND",
                "ITEM_BIND_TO_ACCOUNT", "ITEM_BIND_TO_BNETACCOUNT", "ITEM_CONJURED",
                "ITEM_ACCOUNTBOUND_UNTIL_EQUIP", "ITEM_BIND_TO_ACCOUNT_UNTIL_EQUIP" }   -- Retail: warbound until equipped
local function boundText(t)
  if type(t) ~= "string" then return false end
  for _, k in ipairs(BOUND) do
    local v = _G[k]
    if type(v) == "string" and v ~= "" and t == v then return true end
  end
  return false
end
local function isBound(tt, data)
  if type(data) == "table" and type(data.lines) == "table" then
    for _, l in ipairs(data.lines) do
      if type(l) == "table" and boundText(l.leftText) then return true end
    end
    return false
  end
  local name = tt and tt.GetName and tt:GetName()
  if type(name) ~= "string" then return nil end
  for i = 2, (tt.NumLines and tt:NumLines() or 0) do
    local fs = _G[name .. "TextLeft" .. i]
    if fs and fs.GetText and boundText(fs:GetText()) then return true end
  end
  return false
end
local lastTip = nil                                                   -- 0.11.9: the last item a tooltip was built for (/ph why)
-- 0.19.4 (owner, 9 Dec 2026): the item a tooltip's own lines last gave "PH Craft cost" for; the profession window's
-- recipe line (AddCraft) is left out for that item, so the line shows once
local craftShown = setmetatable({}, { __mode = "k" })
local function AddLines(tt, itemId, link, data)
  -- 0.11.10: a recipe's tooltip answers GetItem() with the item the recipe makes (Recipe: Transmute Iron to Gold gave the
  -- Gold Bar link), so a link of another item is not this item's link
  local linked = link and tonumber(link:match("item:(%d+)"))
  if linked and itemId and linked ~= itemId then link = nil end
  local bound = isBound(tt, data)
  lastTip = { id = itemId, link = link, bound = bound }
  NoteSell(itemId)
  -- the stack under the mouse: the item button the tooltip belongs to keeps its count (SetItemButtonCount sets .count:
  -- bags, bank, mail, loot, merchant, other addons' bag frames built on ItemButton)
  local owner = tt.GetOwner and tt:GetOwner()
  local stack = type(owner) == "table" and tonumber(rawget(owner, "count")) or nil
  local shift = IsShiftKeyDown and IsShiftKeyDown() and true or false
  lastTip.stack, lastTip.shift = stack, shift
  local lines = TooltipLines(itemId, link, bound, stack, shift)
  craftShown[tt] = nil
  for _, l in ipairs(lines) do
    if type(l[1]) == "string" and l[1]:find(ns.L.tip.craftCost, 1, true) then   -- "PH Craft cost", also "×N" over a stack
      craftShown[tt] = itemId
      break
    end
  end
  draw(tt, lines)
end
-- ---------------------------------------------------------------- the profession window (0.11.0)
-- What the reagents cost on the AH and the profit of selling what one craft makes after the AH cut, with the freshest
-- prices (the in-game scan, else the app): over the item a recipe makes (craftLines) and in the window itself (CraftLine).

-- What a reagent of one craft costs; nil without a price. The ranks put into the window (0.31.1) at their own prices: they
-- decide the quality made. What is not put in: the cheapest rank, as the item's own craft line counts it (0.29.0)
local function reagentCost(r)
  local sum, left = 0, r.count
  for _, c in ipairs(r.chosen or {}) do
    local one = unitPrice(c.id)
    if not one then return nil end
    sum, left = sum + one * c.count, left - c.count
  end
  if left <= 0 and r.chosen then return sum end
  local p = r.id and unitPrice(r.id)
  for _, id in ipairs(r.ranks or {}) do
    local other = unitPrice(id)
    if other and (not p or other < p) then p = other end
  end
  return p and sum + p * left
end
-- 0.30.0: the reagents without a price are what the app leaves out of the cost (Lumber and Sparks: gathered, never
-- bought): the app has this very recipe, with every priced reagent and nothing else, and no recipe of the item in the
-- app names one of the missing
local function leftOut(outId, priced, missing)
  local A = appData()
  local function has(ids, r)
    if r.id and ids[r.id] then return true end
    for _, id in ipairs(r.ranks or {}) do if ids[id] then return true end end
    return false
  end
  local found = false
  local function look(ids, n)                                         -- false: the app counts a missing one
    for _, r in ipairs(missing) do if has(ids, r) then return false end end
    local same = n == #priced
    for _, r in ipairs(priced) do same = same and has(ids, r) end
    found = found or same
    return true
  end
  local function add(ids, list, first)
    local n = 0
    for i = first, #list - 1, 2 do ids[list[i]] = true; n = n + 1 end
    return n
  end
  for _, r in ipairs(A.crafts and A.crafts[outId] or {}) do
    local ids = {}
    if not look(ids, add(ids, r, 2)) then return false end
  end
  for _, r in ipairs(A.craftsr and A.craftsr[outId] or {}) do
    local ids = {}
    local n = add(ids, r[2], 1)
    for s = 3, #r do add(ids, r[s], 1); n = n + 1 end
    if not look(ids, n) then return false end
  end
  return found
end
-- What the result sells for: the price its own tooltip shows. Gear of a version is only worth that version's price; what
-- you just searched on this auction house counts when it is newer than the scan and the app.
local function resultPrice(outId, link)
  local A = appData()
  outId = link and tonumber(link:match("item:(%d+)")) or outId         -- 0.31.1: a potion's better quality is another item
  local retail = WOW_PROJECT_ID ~= 18
  local own, rest = nil, {}
  if A.versions or A.suffixes then own, rest = ns.Prices.variants(A, outId, link) end
  if auctionVariant(link) or (retail and (own or #rest > 0)) then
    return own and (own[1] or own[2]) or nil
  end
  return unitPrice(outId)
end
-- The cost "3g 01s" and, when the result has a price, the profit "+1g" in green or "-1g" in red; or nil, nil and the text
-- that names the reagents without a price; nothing for a recipe without reagents
local function craftValue(reagents, outId, made, link)
  local T = ns.L.tip
  local cost, priced, missing, extra = 0, {}, {}, false
  for _, r in ipairs(reagents) do
    local p = reagentCost(r)
    if p then
      cost = cost + p
      if not r.extra then priced[#priced + 1] = r end                 -- the app knows no optional reagents
    else
      missing[#missing + 1] = r
      extra = extra or r.extra
    end
  end
  if #missing > 0 and not (not extra and #priced > 0 and outId and leftOut(outId, priced, missing)) then
    local names = {}
    for i, r in ipairs(missing) do names[i] = r.name or "#" .. tostring(r.id) end
    return nil, nil, T.noPrice:format(table.concat(names, T.list))
  end
  if #reagents == 0 then return nil end
  local sell = outId and resultPrice(outId, link)
  local profit = sell and sell * math.max(1, made or 1) * (1 - CUT) - cost
  return coins(cost, true), profit and (profit >= 0 and GREEN .. "+" or RED .. "-") .. coins(math.abs(profit), true) .. "|r"
end
local function craftLines(reagents, outId, made, link)
  if not (ns.Options.get("tooltip") and ns.Options.get("tipCraft")) then return {} end
  local T = ns.L.tip
  local value, profit, missing = craftValue(reagents, outId, made, link)
  -- the profit in brackets (owner, 7.12: two sums side by side read as two prices)
  if value and profit then value = T.withProfit:format(value, profit) end
  if value then return { { T.mark:format(T.craftCost), value } } end
  return missing and { { T.mark:format(missing) } } or {}
end
-- classic trade skill window: reagents of recipe `skill`
local function tradeSkillReagents(skill)
  local list = {}
  local n = GetTradeSkillNumReagents and GetTradeSkillNumReagents(skill) or 0
  for r = 1, n do
    local name, _, count = GetTradeSkillReagentInfo(skill, r)
    local link = GetTradeSkillReagentItemLink and GetTradeSkillReagentItemLink(skill, r)
    list[#list + 1] = { id = itemIdOf(link), name = name, count = count or 1 }
  end
  local made = GetTradeSkillNumMade and GetTradeSkillNumMade(skill) or 1
  local outLink = GetTradeSkillItemLink and GetTradeSkillItemLink(skill)
  return list, itemIdOf(outLink), made
end
-- The ranks put into one slot (`infos`: the game's list of the reagents chosen): { {id, count}, ... }.
-- The reagent may be in a table of its own or be the info itself.
local function chosenOf(slot, infos)
  local list = {}
  for _, info in ipairs(type(infos) == "table" and infos or {}) do
    local id = info.dataSlotIndex == slot.dataSlotIndex and (info.reagent or info).itemID
    for _, r in ipairs(id and slot.reagents or {}) do
      if r.itemID == id then
        list[#list + 1] = { id = id, count = info.quantity or 0 }
        break
      end
    end
  end
  return list
end
-- a Spark and the like: bound, never bought, so it adds nothing to the cost (owner, 20 Dec 2026)
local function neverSold(id)
  local info = C_Item and C_Item.GetItemInfo or GetItemInfo
  local bind = info and select(14, info(id))
  return type(bind) == "number" and bind ~= 0 and bind ~= 2 and bind ~= 3     -- 2 and 3: bound once worn or used
end
-- the newer professions window: reagents of a recipe id. 0.31.1: with the reagents chosen, the item worked on and the
-- quality expected, as the game asks for its own tooltip; without them it names the lowest quality of the result
local function schematicReagents(recipeId, level, infos, guid, qualityId)
  local S = C_TradeSkillUI and C_TradeSkillUI.GetRecipeSchematic and C_TradeSkillUI.GetRecipeSchematic(recipeId, false, level)
  if not S then return {}, nil, 1 end
  local list, basic = {}, false
  for _, slot in ipairs(S.reagentSlotSchematics or {}) do
    local r = slot.reagents and slot.reagents[1]
    if r and r.itemID and (slot.reagentType == nil or slot.reagentType == 1) then
      local name = C_Item and C_Item.GetItemNameByID and C_Item.GetItemNameByID(r.itemID)
      local ranks = {}
      for i, rank in ipairs(slot.reagents) do ranks[i] = rank.itemID end
      basic = true
      list[#list + 1] = { id = r.itemID, name = name, count = slot.quantityRequired or 1, ranks = ranks, chosen = chosenOf(slot, infos) }
    elseif slot.reagentType and slot.reagentType ~= 1 then              -- an optional or finishing reagent put in
      for _, c in ipairs(chosenOf(slot, infos)) do
        local name = C_Item and C_Item.GetItemNameByID and C_Item.GetItemNameByID(c.id)
        if unitPrice(c.id) or not neverSold(c.id) then
          list[#list + 1] = { id = c.id, name = name, count = c.count, extra = true }
        end
      end
    end
  end
  if not basic then list = {} end                                       -- milling and the like: the herbs are not listed here
  local link
  if S.outputItemID and C_TradeSkillUI.GetRecipeOutputItemData then
    local ok, out = pcall(C_TradeSkillUI.GetRecipeOutputItemData, recipeId, infos, guid, qualityId)
    link = ok and type(out) == "table" and out.hyperlink or nil
  end
  return list, S.outputItemID, S.quantityMin or 1, link
end
local function AddCraft(tt, reagents, outId, made, link)
  local shown = craftShown[tt]
  craftShown[tt] = nil
  if shown and (shown == outId or link and shown == tonumber(link:match("item:(%d+)"))) then return end   -- the item's own lines already have its craft cost
  local lines = craftLines(reagents, outId, made, link)
  draw(tt, lines)
  if #lines > 0 and tt.Show then tt:Show() end
end
local craftFrame, craftForm
local function recrafting()                                             -- a piece you have already: its cost is another one
  local deal = craftForm and craftForm.GetTransaction and craftForm:GetTransaction()
  return deal and deal.IsRecraft and deal:IsRecraft() or false
end
local function HookCrafts()
  if not GameTooltip then return end
  if GameTooltip.SetTradeSkillItem then
    hooksecurefunc(GameTooltip, "SetTradeSkillItem", function(tt, skill, reagent)
      if reagent then return end                                    -- a reagent: its own price lines are enough
      safe(function() AddCraft(tt, tradeSkillReagents(skill)) end)
    end)
  end
  if GameTooltip.SetRecipeResultItem then
    hooksecurefunc(GameTooltip, "SetRecipeResultItem", function(tt, recipeId, infos, guid, level, qualityId)
      safe(function() if not recrafting() then AddCraft(tt, schematicReagents(recipeId, level, infos, guid, qualityId)) end end)
    end)
  end
end

-- 0.30.0 (owner, 23 Dec 2026): the same sum in the window itself, under the reagents: "Craft cost: 11g 83s 03c" and on
-- the second line "AH profit: -4g 70s 54c", without "PH" (it is alone there, not among other addons' lines). ProfessionsFrame is the window of Forever and
-- Retail both, loaded when it first opens; Retail's crafting orders are left alone.
local CraftLine = {}
-- under the lowest block of the form, in line with the reagents; Auctionator puts its own cost there: under it
local function placeCraft()
  local reagents = craftForm.Reagents
  local under = reagents
  local function lower(f)
    if f and f:IsShown() and f:GetBottom() and under:GetBottom() and f:GetBottom() < under:GetBottom() then under = f end
  end
  lower(craftForm.OptionalReagents)
  for _, f in ipairs(craftForm.extraSlotFrames or {}) do lower(f) end
  local theirs = AuctionatorCraftingInfoProfessionsFrame
  if theirs and theirs:IsShown() and theirs:GetBottom() then under = theirs end
  craftFrame:ClearAllPoints()
  craftFrame:SetPoint("TOPLEFT", under, "BOTTOMLEFT", (reagents:GetLeft() or 0) - (under:GetLeft() or 0), -8)
end
-- the letters of the reagents' names (owner, 23 Dec: the same size), read from a row of the form: another addon may have
-- changed them. No row: the font the line was made with stays
local function likeReagents()
  local pool = craftForm.reagentSlotPool
  if type(pool) ~= "table" or not pool.EnumerateActive then return end
  for slot in pool:EnumerateActive() do
    local name = slot.Name
    if type(name) == "table" and name.GetFont then
      local file, size, flags = name:GetFont()
      if file and size and size > 0 then craftFrame.text:SetFont(file, size, flags or "") end
      return
    end
  end
end
-- What the window is set to make: the reagents put in, the item worked on, the quality expected. Only read: the form's own
-- GetRecipeOperationInfo may switch concentration off, and an addon must not change the craft.
local function planned(info, deal)
  local infos = deal and deal.CreateCraftingReagentInfoTbl and deal:CreateCraftingReagentInfoTbl() or nil
  local guid = deal and deal.GetAllocationItemGUID and deal:GetAllocationItemGUID() or nil
  local ask = C_TradeSkillUI.GetCraftingOperationInfo
  if not (infos and info.qualityIDs and ask) then return infos, guid end
  local focus = deal.IsApplyingConcentration and deal:IsApplyingConcentration() or false
  local ok, op = pcall(ask, info.recipeID, infos, guid, focus)
  if focus and not (ok and op) then ok, op = pcall(ask, info.recipeID, infos, guid, false) end
  return infos, guid, ok and op and info.qualityIDs[op.craftingQuality] or nil
end
function CraftLine.update()
  if not craftFrame then return end
  craftFrame:Hide()                                                       -- first: no sum of the last recipe after an error
  if not ns.Options.get("craft") then return end                          -- 0.30.4: /ph craft off
  local info = craftForm:GetRecipeInfo()
  local deal = craftForm.GetTransaction and craftForm:GetTransaction()
  local value, profit, missing
  if info and not recrafting() then
    local reagents, outId, made, link = schematicReagents(info.recipeID,
      craftForm.GetCurrentRecipeLevel and craftForm:GetCurrentRecipeLevel() or nil, planned(info, deal))
    value, profit, missing = craftValue(reagents, outId, made, link)
    -- the client may not know a reagent's name yet: say it once it does
    for _, r in ipairs(missing and Item and Item.CreateFromItemID and reagents or {}) do
      if not r.name then
        Item:CreateFromItemID(r.id):ContinueOnItemLoad(function()
          local open = craftForm:GetRecipeInfo()
          if open and open.recipeID == info.recipeID and C_Item.GetItemNameByID(r.id) then safe(CraftLine.update) end
        end)
      end
    end
  end
  if not (value or missing) then return end
  local T = ns.L.tip
  local text = value and T.craftWindow:format(T.craftCost, "|cffffffff" .. value .. "|r") or missing
  if profit then text = text .. "\n" .. T.craftWindow:format(T.craftProfit, profit) end
  likeReagents()
  craftFrame.text:SetText(text)
  placeCraft()
  craftFrame:Show()
end
-- other reagents, concentration, skill: the game redraws its details, several times a frame
local waiting = false
function CraftLine.later()
  if not (C_Timer and C_Timer.After) then return CraftLine.update() end
  if waiting then return end
  waiting = true
  C_Timer.After(0, function() waiting = false; safe(CraftLine.update) end)
end
function CraftLine.frame() return craftFrame end                          -- the tests
ns.CraftLine = CraftLine
ns.Options.onChange(CraftLine.update)
ns.On("TRADE_SKILL_SHOW", function()
  safe(function()
    local page = ProfessionsFrame and ProfessionsFrame.CraftingPage
    local form = page and page.SchematicForm
    if craftFrame or not (form and form.Reagents and form.Init and form.GetRecipeInfo) then return end
    craftForm = form
    local frame = CreateFrame("Frame", nil, form)
    frame:SetSize(300, 32)
    frame:SetFrameLevel(520)                                              -- over the form's art, as Auctionator's
    frame.text = frame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    frame.text:SetPoint("TOPLEFT")
    frame.text:SetWidth(300)
    frame.text:SetJustifyH("LEFT")
    frame.text:SetSpacing(3)
    craftFrame = frame
    hooksecurefunc(form, "Init", function() safe(CraftLine.update) end)
    for _, redraw in ipairs({ "UpdateDetailsStats", "UpdateOutputItem" }) do
      if form[redraw] then hooksecurefunc(form, redraw, function() safe(CraftLine.later) end) end
    end
    CraftLine.update()                                                    -- the first recipe may be drawn already
  end)
end)

-- 0.28.1 (owner, 22 Dec 2026): battle pets. The game shows them in a window of its own, not an item tooltip: a caged pet
-- in the bags, a lot, a pet link in the chat.
local function PetLines(species, level, quality)
  if not ns.Options.get("tooltip") then return {} end
  local T, A = ns.L.tip, appData()
  if type(A.pets) ~= "string" or type(species) ~= "number" then return {} end
  local journal = C_PetJournal and C_PetJournal.GetPetInfoBySpeciesID
  if journal and select(9, journal(species)) == false then return {} end      -- cannot be sold: nothing to say
  local own, others = ns.Prices.pet(A, species, tonumber(level) or 0, tonumber(quality) or -1)
  local function row(label, value) return { T.mark:format(tonumber(A.at) and T.meta:format(label, agoText(A.at)) or label), value } end
  if own then
    local value, units = coins(own[1] or own[2], true), tonumber(own[3])
    return { row(T.price, units and units >= 1 and T.listed:format(value, count(units)) or value) }
  end
  if #others > 0 then return { row(T.anyVersion, anyValue(range(others))) } end
  return { row(T.notSeen) }
end
-- The window has no two-column line: the value is a text of our own at the right edge of the line.
local petValues = {}                                           -- window -> its texts, used again at every look
local function HidePet(tt)
  for _, text in ipairs(petValues[tt] or {}) do text:Hide() end
end
local function DrawPet(tt, lines)
  local texts = petValues[tt] or {}
  petValues[tt] = texts
  local r, g, b = TIP[1], TIP[2], TIP[3]
  for i, l in ipairs(lines) do
    tt:AddLine(l[1], r, g, b)
    local left = tt.textLineAnchor
    if l[2] and left then
      local text = texts[i] or tt:CreateFontString(nil, "ARTWORK", "GameTooltipText")
      texts[i] = text
      text:ClearAllPoints()
      text:SetPoint("TOP", left)
      text:SetPoint("RIGHT", tt, -10, 0)
      text:SetText(l[2])
      text:Show()
      local width = left:GetStringWidth() + text:GetStringWidth() + 45
      if width > tt:GetWidth() then                              -- the game sets its own width at every show
        tt:SetWidth(width)
        if tt.Name then tt.Name:SetPoint("LEFT", tt, 11, 0) end   -- else its column stays centred, under our value
      end
    end
  end
end
local function HookPets()
  local function hook(name, window)
    if type(_G[name]) ~= "function" or not _G[window] then return end
    hooksecurefunc(name, function(species, level, quality)
      safe(function()
        local tt = _G[window]
        HidePet(tt)                                              -- first: no value of the last pet stays after an error
        if tt.AddLine and tt:IsShown() then DrawPet(tt, PetLines(species, level, quality)) end
      end)
    end)
  end
  hook("BattlePetToolTip_Show", "BattlePetTooltip")
  hook("FloatingBattlePet_Show", "FloatingBattlePetTooltip")
end

local hooked = false
local function HookTooltips()
  if hooked then return end
  hooked = true
  if TooltipDataProcessor and TooltipDataProcessor.AddTooltipPostCall and Enum and Enum.TooltipDataType then
    TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, function(tt, data)
      -- 0.10.0: every item tooltip (the profession window, other addons' frames), only the side-by-side comparison
      -- tooltips are left out
      if not (tt and tt.AddDoubleLine) or tt == ShoppingTooltip1 or tt == ShoppingTooltip2 then return end
      if data and data.type and Enum.TooltipDataType.Item and data.type ~= Enum.TooltipDataType.Item then return end
      local link
      if tt.GetItem then local _, l = tt:GetItem(); link = l end
      safe(AddLines, tt, (data and data.id) or itemIdOf(link), link, data)
    end)
  elseif GameTooltip and GameTooltip.HookScript then
    for _, tt in ipairs({ GameTooltip, ItemRefTooltip }) do
      if tt then tt:HookScript("OnTooltipSetItem", function(self) local _, link = self:GetItem(); safe(AddLines, self, itemIdOf(link), link) end) end
    end
  end
end
PriceHead.tooltipLines = TooltipLines
PriceHead.addLines = AddLines
PriceHead.isVariant = isVariant
PriceHead.auctionVariant = auctionVariant
PriceHead.craftLines = craftLines
ns.Tooltip = { lines = TooltipLines, petLines = PetLines, agoText = agoText, last = function() return lastTip end,
               step = function() return lastStep end }        -- the variant step of the last lines built (/ph why)
ns.coins = coins
ns.Tooltip.count = count
-- 0.32.0, for the price of loot: the "PH Price" of one unit, never a range of others nor a last price; nil without one
function ns.Tooltip.priceOf(itemId, link) return pricesOf(itemId, link).price end
-- what disenchanting one gives on average (after the AH cut), and whether every result is known
function ns.Tooltip.deOf(itemId)
  local A = appData()
  local de = A.de and A.de[itemId]
  if de and tonumber(de[1]) and de[1] > 0 then return de[1], de[2] == 1 end
end
-- the sure sales a day of a plain item (the app's); a suffix or a level has none of its own
function ns.Tooltip.sellsOf(itemId, link)
  local it = pricesOf(itemId, link).it
  return it and tonumber(it[7]) or nil
end
-- a caged battle pet: the price of its species, level and quality
function ns.Tooltip.petPrice(species, level, quality)
  local A = appData()
  local own = type(A.pets) == "string" and ns.Prices.pet(A, species, level, quality)
  return own and (own[1] or own[2]) or nil
end
ns.Tooltip.fullName = fullName
-- a weapon or armour: it may come in several item levels
function ns.Tooltip.isGear(itemId) return ns.Scan.isGear(itemId) and true or false end
-- is there any disenchant data at all: without it no screen offers it
function ns.Tooltip.hasDe()
  local de = appData().de
  return type(de) == "table" and next(de) ~= nil
end

-- The PH lines of a belt that is not there, for the settings: the same words, order and switches as TooltipLines above
-- (tests/test_settings.py holds the two together)
function ns.Tooltip.sample()
  local get, T, out = ns.Options.get, ns.L.tip, {}
  if not get("tooltip") then return out end
  local function row(label, value) out[#out + 1] = { T.mark:format(label), value } end
  local price, cost = 4000, 3100
  row(T.meta:format(T.price, T.ago.min:format(12)), coins(price, true))
  if get("tipSells") then row(T.sells, T.listed:format(T.perDay:format(count(12)), count(38))) end
  if get("tipCraft") then row(T.craftCost, T.withProfit:format(coins(cost, true), GREEN .. "+" .. coins(price * (1 - CUT) - cost, true) .. "|r")) end
  if get("tipDe") and ns.Tooltip.hasDe() then row(T.de, GREEN .. T.deAbout:format(coins(8500, true)) .. "|r") end
  if get("tipTrade") then row(T.meta:format(T.sold, T.ago.d:format(2)), coins(3800, true)) end
  return out
end
function ns.Tooltip.color() return TIP[1], TIP[2], TIP[3] end

-- 0.17.0: Shift pressed or released over an item: build its tooltip again (the button's own OnEnter), so the totals or
-- the disenchant results show without moving the mouse.
-- 0.21.1 (owner's screenshot, 13 Dec, Retail battleground): only for an item tooltip, never in combat and never over a
-- secure (protected) button. An action bar slot's OnEnter updates its cooldown; run from addon code that is tainted
-- execution, and while the game hides values (combat, battlegrounds, instances) the cooldown is a secret value, so
-- Blizzard's ActionButton.lua stopped with "Secret values are only allowed during untainted execution". Running a secure
-- button's script from an addon also taints it, which can block its action later. Other frames (auras, the cooldown
-- manager, the spellbook) show secret values too, so the rebuild is for item tooltips only: the totals and disenchant
-- results are about items. Bag and bank slots out of combat still rebuild.
ns.On("MODIFIER_STATE_CHANGED", function(key)
  if type(key) ~= "string" or not key:find("SHIFT") then return end
  if InCombatLockdown and InCombatLockdown() then return end
  safe(function()
    local tt = GameTooltip
    if not (tt and tt.IsShown and tt:IsShown() and tt.GetOwner) then return end
    if not tt.GetItem then return end
    local _, link = tt:GetItem()
    if not link then return end                                  -- not an item: nothing of ours to rebuild
    local owner = tt:GetOwner()
    if owner and owner.IsProtected and owner:IsProtected() then return end
    if owner and owner.IsMouseOver and owner:IsMouseOver() and owner.GetScript then
      local enter = owner:GetScript("OnEnter")
      if enter then enter(owner) end
    end
  end)
end)

ns.On("PLAYER_LOGIN", function()
  safe(HookTooltips)
  safe(HookPets)
  safe(HookCrafts)
end)
