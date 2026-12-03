-- FMI Tracker: the FMI lines in item tooltips and over a recipe (the profession window). Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, safe = ns.now, ns.safe
local NoteSell, itemIdOf, isVariant, appData = ns.NoteSell, ns.itemIdOf, ns.isVariant, ns.appData
local auctionVariant = ns.auctionVariant

-- ---------------------------------------------------------------- tooltip lines (0.5.0; 8g: flat lines again)
-- FMITrackerAppData comes from the addon FMITracker_Data that the Market Intelligence app writes into the AddOns folder
-- (read by the game at login or /reload). items[id] = {market, min, units, tier, perDay, change}; vn[full name] =
-- {market, min, units} for a suffix variant; sold/bought[id] = {unit, ts}; de[id] = {copper, exact}.
-- Money with the game's coin icons (GetCoinTextureString does not exist on every client): 2s 9c, 1g 10s; zero units left out.
-- coins(c, true) pads silver and copper after a higher unit to two digits (1s 05c), so a column of money lines up: the
-- UI kit's Money element (UI/Kit.lua) and, since 8g, the tooltip lines (right-aligned, "9s 07c") use it.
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
  if v >= 3 then return GREEN .. t .. "|r" end
  if v <= -3 then return RED .. t .. "|r" end
  return t
end
-- AHDB already shows the lowest lot with its age: then FMI shows only what AHDB does not (real price, 24 h, demand, your
-- trades). /fmit min on|off|auto (auto by default).
local function hideMin()
  local o = DB and DB.opt and DB.opt.min
  if o == "on" then return false end
  if o == "off" then return true end
  return ns.Scan.ahdbLoaded()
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
-- the other suffixes of a variant: {low, high, n} from the scan's gear of this id (by name), else the app's names of
-- the same base item ("Lodestone Hoop of ..."); nil when none is known
local function range(list)
  local lo, hi, n = nil, nil, 0
  for _, p in ipairs(list) do
    n = n + 1
    if not lo or p < lo then lo = p end
    if not hi or p > hi then hi = p end
  end
  return n > 0 and { lo, hi, n } or nil
end
-- The app's variant names by base item, built once per loaded vn table (FMITrackerAppData is replaced on /reload; a
-- hover must not walk its thousands of names): a name "A of B of C" is listed under "A" and "A of B", so a lookup by
-- the base item's name finds every name that starts with "<base> of ". byBase[base] = {{name, lowest}, ...}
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
          list[#list + 1] = { name, p }
          from = i + 4
        end
      end
    end
    vnIndex.vn, vnIndex.byBase = vn, by
  end
  return vnIndex.byBase[base]
end
local function othersOf(itemId, full, fromScan)
  local list = {}
  if fromScan then
    for name, v in pairs(ns.Scan.gear(itemId) or {}) do
      if name ~= full and type(v) == "table" and tonumber(v[1]) then list[#list + 1] = v[1] end
    end
    if #list > 0 then return range(list), "scan" end
  end
  if not full then return nil end
  local base = ns.itemName(itemId)
  if base == "" then base = full:match("^(.*) of ") or "" end
  if base == "" then return nil end
  for _, e in ipairs(namesOf(base) or {}) do
    if e[1] ~= full then list[#list + 1] = e[2] end
  end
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
local lastStep = nil                                                  -- the variant step that answered (/fmit why)
-- The FMI lines of one item: a list of {left, right}, flat like the other auction addons' lines (8g): every left text
-- "FMI <what>", no header, no indent. The first price line names its source and age in brackets ("(51 min ago)" for
-- the app, "(in game, 5 min ago)" for the addon's own scan or a live search); a later price line of another source
-- names its own. A variant (a suffix or bonus ids; not an enchant or gems) gets no price of the plain item; a suffix variant is priced by
-- its full name: 1) this house's scan of the gear in the bags (at most 24 h old), 2) the app's data, 3) the range of
-- its other suffixes. A sellable item without any price: "FMI not seen on the AH"; a bound one: only disenchant and
-- your trades. bound: the caller read the tooltip (nil: not known, treated as sellable).
local function TooltipLines(itemId, link, bound)
  lastStep = nil
  if not itemId then return {} end
  if DB and DB.opt and DB.opt.tooltip == false then return {} end
  local T, A = ns.L.tip, appData()
  local variant = auctionVariant(link)          -- an enchant or gems do not make another AH product (3 Dec)
  local noMin = hideMin()
  local function fmi(text) return T.fmi:format(text) end
  local prices, rows = {}, {}
  local function row(label, value) rows[#rows + 1] = { fmi(label), value } end
  -- a price line: the source and age in brackets when it is the first one or its source differs from the first one's;
  -- lead: a part before them (the count of other suffixes), count: the units listed after them
  local first = nil
  local function price(text, value, src, lead, count)
    local parts = {}
    if lead then parts[#parts + 1] = lead end
    if src and not (first and first.game == src.game and first.at == src.at) then
      if src.game then parts[#parts + 1] = T.inGame end
      if src.at then parts[#parts + 1] = agoText(src.at) end
    end
    first = first or src
    if (tonumber(count) or 0) > 0 then parts[#parts + 1] = T.listed:format(count) end
    prices[#prices + 1] = { fmi(#parts > 0 and T.meta:format(text, table.concat(parts, T.sep)) or text), value }
  end
  -- the prices: each with its source {game = the addon's own scan or a live search, n = units listed, at = when}
  local minP, minSrc, realP, realSrc, others, othersSrc, change, it, suffix
  -- a bound piece (soulbound, equipped, warbound) cannot be listed: no auction prices at all, only what disenchanting
  -- it gives and your last trades
  if bound then
    lastStep = "bound"
  elseif variant then
    local full = fullName(link)
    suffix = suffixOf(itemId, full)
    local at = scanHere(DAY)
    local mine = at and full and (ns.Scan.gear(itemId) or {})[full]
    local v = (not mine) and full and type(A.vn) == "table" and A.vn[full]
    if type(mine) == "table" then
      lastStep = "scan"
      minP, minSrc = mine[1], { game = true, n = mine[2], at = at }
    elseif type(v) == "table" then
      lastStep = "app"
      local src = { game = false, n = v[3], at = A.at }
      minP, minSrc, realP, realSrc = v[2] or v[1], src, v[1], src
    else
      local looked = at and ns.Scan.gearLooked(itemId)
      local r, from = othersOf(itemId, full, looked)
      if r then
        lastStep = "others"
        -- "in game" only for the scan's range; the app's range carries the app's age
        others, othersSrc = r, (from == "scan") and { game = true, at = at } or { game = false, at = A.at }
      else                                                            -- nothing at all: "not seen" below, when looked
        lastStep = "none"
      end
    end
  else
    it = A.items and A.items[itemId]
    local lv = DB and DB.live and DB.live[itemId]
    if lv and now() - lv[3] >= DAY then lv = nil end
    local sc = freshScan(itemId)
    if sc and lv and lv[3] > sc[3] then sc = nil end                  -- what you searched after the scan is newer
    if sc then lv = nil end
    -- gear in the bags has no plain scan price: its own name in the scan's gear (a piece without a suffix, or an
    -- enchanted or gemmed one: the same lots). The scan keeps only weapons and armour there (Scan.lua bagGear), so the
    -- table itself is the class test
    if not sc and not lv then
      local at = scanHere(DAY)
      local g = at and (ns.Scan.gear(itemId) or {})[(link and fullName(link)) or ns.itemName(itemId)]
      if type(g) == "table" and not (it and A.at and A.at >= at) then sc = { g[1], g[2], at } end
    end
    local appSrc = it and { game = false, n = it[3], at = A.at }
    if sc then
      minP, minSrc = sc[1], { game = true, n = sc[2], at = sc[3] }
      realP, realSrc = sc[4], minSrc
      -- 24 h against the app's market a day before its snapshot (market / (1 + change))
      local market, ch = it and it[1], it and it[6]
      if market and ch and sc[4] then
        local before = market / (1 + ch / 100)
        if before > 0 then change = math.floor((sc[4] / before - 1) * 100 + 0.5) end
      end
    else
      if lv then minP, minSrc = lv[1], { game = true, n = lv[2], at = lv[3] }
      elseif it then minP, minSrc = it[2] or it[1], appSrc end
      if it then realP, realSrc, change = it[1], appSrc, it[6] end
    end
  end
  -- AuctionDB's own line is per item id, any suffix: a suffix variant's min is its own and shows anyway; a variant
  -- without a suffix (enchant, gems, bonus ids) has the lots of its base name, the min and count AuctionDB shows
  local showMin = minP and ((variant and suffix) or not noMin)
  -- 0.11.6: the 3% rule only avoids repeating the min; with the min hidden (AuctionDB loaded) the real price is the
  -- only FMI price and always shows
  local showReal = realP and (not showMin or math.abs(realP - minP) >= minP * 0.03)
  -- the min of this suffix always shows with its count; the plain min only without AuctionDB (it shows the count)
  if showMin then price(variant and suffix or T.min, coins(minP, true), minSrc, nil, minSrc.n) end
  if showReal then price(T.real, coins(realP, true), realSrc) end
  if others then
    price(T.others, others[1] == others[2] and coins(others[1], true)
          or T.range:format(coins(others[1], true), coins(others[2], true)), othersSrc, tostring(others[3]))
  end
  if change then row(T.day, pct(change)) end
  local tier, perDay = it and it[4], it and it[5]
  if tier and T.tier[tier] then
    row(T.demand, (perDay and perDay > 0) and T.perDay:format(T.tier[tier], math.floor(perDay + 0.5)) or T.tier[tier])
  end
  -- 0.13.0: what disenchanting it gives on average (the app's chances, materials at the market after the AH cut), and by
  -- how much that beats the lowest lot; "at least" when only part of the outcomes is known. The same for a suffix
  -- variant: the item level and quality decide, not the suffix.
  local de = A.de and A.de[itemId]
  if de and de[1] and de[1] > 0 then
    local txt = (de[2] == 1 and T.deAbout or T.deAtLeast):format(coins(de[1], true))
    if minP and de[1] > minP then txt = txt .. " " .. GREEN .. T.deOver:format(coins(de[1] - minP, true)) .. "|r" end
    row(T.de, txt)
  end
  local s, b = A.sold and A.sold[itemId], A.bought and A.bought[itemId]
  if s then row(T.sale:format(agoText(s[2])), coins(s[1], true)) end
  if b then row(T.buy:format(agoText(b[2])), coins(b[1], true)) end
  -- nothing priced (and nothing hidden for AuctionDB): "not seen on the AH" when something looked (the app's data, or
  -- this house's scan of such items) and the item could be sold there, with the age of the newer look in brackets
  if #prices == 0 and not (minP or realP) and not bound and sellable(itemId, link) then
    local at = scanHere()
    local looked = at and (variant and ns.Scan.gearLooked(itemId) or (not variant and not ns.Scan.isGear(itemId))
                           or ns.Scan.gearLooked(itemId))
    local appLooked = type(A.items) == "table" and (not variant or type(A.vn) == "table")
    if looked or appLooked then
      local seen = looked and { game = true, at = at } or nil
      if appLooked and tonumber(A.at) and (not seen or A.at > seen.at) then seen = { game = false, at = A.at } end
      if seen then price(T.notSeen, nil, seen) else prices[1] = { fmi(T.notSeen) } end
    end
  end
  for _, r in ipairs(rows) do prices[#prices + 1] = r end
  return prices
end
-- The price one unit costs or brings, the freshest there is: the in-game scan, else the app; the real price before the
-- lowest lot. nil when nothing is known.
local function unitPrice(itemId)
  local sc = freshScan(itemId)
  if sc then return sc[4] or sc[1] end
  local it = appData().items and appData().items[itemId]
  if it then return it[1] or it[2] end
  return nil
end
-- the drawing (8g): the whole left text light orange (the UI kit's "tip" colour), values white
local function draw(tt, lines)
  local r, g, b = 0.86, 0.62, 0.36
  if ns.Kit and ns.Kit.color then r, g, b = ns.Kit.color("tip") end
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
local lastTip = nil                                                   -- 0.11.9: the last item a tooltip was built for (/fmit why)
local function AddLines(tt, itemId, link, data)
  -- 0.11.10: a recipe's tooltip answers GetItem() with the item the recipe makes (Recipe: Transmute Iron to Gold gave the
  -- Gold Bar link), so a link of another item is not this item's link
  local linked = link and tonumber(link:match("item:(%d+)"))
  if linked and itemId and linked ~= itemId then link = nil end
  local bound = isBound(tt, data)
  lastTip = { id = itemId, link = link, bound = bound }
  NoteSell(itemId)
  draw(tt, TooltipLines(itemId, link, bound))
end
-- ---------------------------------------------------------------- the profession window (0.11.0)
-- Over the item a recipe makes: what the reagents cost on the AH, what the result sells for, and the profit after the
-- AH cut, all with the freshest prices (the in-game scan, else the app). A reagent without a price is named instead.
local CUT = 0.05
local function craftLines(reagents, outId, made)
  if DB and DB.opt and DB.opt.tooltip == false then return {} end
  local T = ns.L.tip
  local cost, missing = 0, {}
  for _, r in ipairs(reagents) do
    local p = r.id and unitPrice(r.id)
    if p then cost = cost + p * r.count else missing[#missing + 1] = r.name or tostring(r.id) end
  end
  local out = {}
  local function row(label, value) out[#out + 1] = { T.fmi:format(T.craft:format(label)), value } end
  if #missing > 0 then
    row(T.noPrice:format(table.concat(missing, T.list)))
    return out
  end
  if #reagents == 0 then return {} end
  row(T.reagents, coins(cost, true))
  local sell = outId and unitPrice(outId)
  if sell then
    made = math.max(1, made or 1)
    local net = sell * made * (1 - CUT)
    row(made > 1 and T.sellsN:format(made) or T.sells, coins(sell * made, true))
    local profit = net - cost
    local txt = (profit >= 0 and "+" or "-") .. coins(math.abs(profit), true)
    row(T.profit:format(math.floor(CUT * 100 + 0.5)), (profit >= 0 and GREEN or RED) .. txt .. "|r")
  end
  return out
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
-- the newer professions window: reagents of a recipe id
local function schematicReagents(recipeId)
  local S = C_TradeSkillUI and C_TradeSkillUI.GetRecipeSchematic and C_TradeSkillUI.GetRecipeSchematic(recipeId, false)
  if not S then return {}, nil, 1 end
  local list = {}
  for _, slot in ipairs(S.reagentSlotSchematics or {}) do
    local r = slot.reagents and slot.reagents[1]
    if r and r.itemID and (slot.reagentType == nil or slot.reagentType == 1) then
      local name = C_Item and C_Item.GetItemNameByID and C_Item.GetItemNameByID(r.itemID)
      list[#list + 1] = { id = r.itemID, name = name, count = slot.quantityRequired or 1 }
    end
  end
  return list, S.outputItemID, S.quantityMin or 1
end
local function AddCraft(tt, reagents, outId, made)
  local lines = craftLines(reagents, outId, made)
  draw(tt, lines)
  if #lines > 0 and tt.Show then tt:Show() end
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
    hooksecurefunc(GameTooltip, "SetRecipeResultItem", function(tt, recipeId)
      safe(function() AddCraft(tt, schematicReagents(recipeId)) end)
    end)
  end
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
FMITracker.tooltipLines = TooltipLines
FMITracker.addLines = AddLines
FMITracker.isVariant = isVariant
FMITracker.auctionVariant = auctionVariant
FMITracker.craftLines = craftLines
ns.Tooltip = { lines = TooltipLines, hideMin = hideMin, agoText = agoText, last = function() return lastTip end,
               step = function() return lastStep end }        -- the variant step of the last lines built (/fmit why)
ns.coins = coins                             -- the UI kit shows money the same way (UI/Kit.lua)

ns.On("PLAYER_LOGIN", function()
  safe(HookTooltips)
  safe(HookCrafts)
end)
