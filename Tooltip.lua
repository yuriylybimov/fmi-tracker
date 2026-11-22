-- FMI Tracker: the FMI lines in item tooltips and over a recipe (the profession window). Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, safe = ns.now, ns.safe
local NoteSell, itemIdOf, isVariant, appData = ns.NoteSell, ns.itemIdOf, ns.isVariant, ns.appData

-- ---------------------------------------------------------------- tooltip lines from the app (0.5.0)
-- FMITrackerAppData comes from the addon FMITracker_Data that the Market Intelligence app writes into the AddOns folder
-- (read by the game at login or /reload). items[id] = {market, min, units, tier, perDay}; sold/bought[id] = {unit, ts}.
local TIER = { [3] = "sells fast", [2] = "sells steadily", [1] = "sells slowly", [0] = "not selling" }
-- Money with the game's coin icons (GetCoinTextureString does not exist on every client): 2s 9c, 1g 10s; zero units left out.
-- coins(c, true) pads silver and copper after a higher unit to two digits (1s 05c), so a column of money lines up: the
-- UI kit's Money element (UI/Kit.lua) uses it; the tooltip lines keep the short form.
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
local function agoText(ts)
  local d = now() - (tonumber(ts) or 0)
  if d < 3600 then return math.max(1, math.floor(d / 60)) .. " min ago" end
  if d < 172800 then return math.floor(d / 3600) .. " h ago" end
  return math.floor(d / 86400) .. " d ago"
end
local function pct(v)
  v = tonumber(v)
  if not v then return nil end
  local t = (v > 0 and "+" or "") .. v .. "%"
  if v >= 3 then return "|cff4fd27a" .. t .. "|r" end
  if v <= -3 then return "|cfff07a6a" .. t .. "|r" end
  return t
end
-- The FMI lines of one item, in the style of the other auction addons: "FMI <what> (<when>, <how many>)" on the left,
-- the value on the right; a list of {left, right}. A variant (bonus ids, enchant, suffix) gets no price of the plain
-- item. The age of the app's scan turns orange when older than 6 h. Nothing at all when there is nothing to say.
-- AHDB already shows the lowest lot with its age: then FMI shows only what AHDB does not (real price, 24 h, demand, your
-- trades). /fmit min on|off|auto (auto by default).
local function hideMin()
  local o = DB and DB.opt and DB.opt.min
  if o == "on" then return false end
  if o == "off" then return true end
  return ns.Scan.ahdbLoaded()
end
-- the in-game scan of an item when it is newer than the app's data, else nil
local function freshScan(itemId)
  local sc = ns.Scan.at() and ns.Scan.item(itemId)
  local A = appData()
  if sc and A.at and A.at >= sc[3] then return nil end
  return sc
end
local function TooltipLines(itemId, link)
  if not itemId then return {} end
  if DB and DB.opt and DB.opt.tooltip == false then return {} end
  local A = appData()
  local variant = isVariant(link)
  local it = (not variant) and A.items and A.items[itemId]
  -- 0.14.0: a random-suffix variant ("... of the Eagle") has its own prices in the app's data, by the name the game
  -- gives the link; no demand, 24 h or in-game scan for it (the scan leaves weapons and armour to the app)
  if variant and A.vn and link then
    local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
    local full = info and info(link)
    local v = full and A.vn[full]
    if v then it = { v[1], v[2], v[3] } end
  end
  local lv = (not variant) and DB and DB.live and DB.live[itemId]
  if lv and now() - lv[3] >= 24 * 3600 then lv = nil end
  local sc = (not variant) and freshScan(itemId)
  if sc and lv and lv[3] > sc[3] then sc = nil end                -- what you searched after the scan is newer
  if sc then lv = nil end
  local noMin = hideMin()
  local s, b = A.sold and A.sold[itemId], A.bought and A.bought[itemId]
  local out = {}
  if lv and not noMin then
    out[#out + 1] = { "FMI last seen (" .. agoText(lv[3]) .. ((lv[2] or 0) > 0 and (", " .. lv[2] .. " listed") or "") .. ")", coins(lv[1]) }
  end
  if sc then
    local low, units, real = sc[1], sc[2], sc[4]
    if not noMin then out[#out + 1] = { "FMI min (in game, " .. agoText(sc[3]) .. ", " .. units .. " listed)", coins(low) } end
    -- 0.11.6: the 3% rule only avoids repeating FMI min; with FMI min hidden (AuctionDB loaded) the real price is the
    -- only FMI price and always shows (Coal showed no FMI price at all: 5s 55c is within 3% of 5s 40c)
    if real and (noMin or real >= low * 1.03) then
      out[#out + 1] = { "FMI real price" .. (noMin and (" (in game, " .. agoText(sc[3]) .. ")") or ""), coins(real) }
    end
    -- 24 h against the app's market a day before its snapshot (market / (1 + change))
    local market, change = it and it[1], it and it[6]
    if market and change and real then
      local before = market / (1 + change / 100)
      if before > 0 then out[#out + 1] = { "FMI 24h", pct(math.floor((real / before - 1) * 100 + 0.5)) } end
    end
  end
  if it then
    local market, min, units, tier, perDay, change = it[1], it[2], it[3], it[4], it[5], it[6]
    if not sc then
      local when = A.at and agoText(A.at) or nil
      if when and now() - A.at > 6 * 3600 then when = "|cffff9a3d" .. when .. "|r" end
      local info = {}
      if when then info[#info + 1] = when end
      if units and units > 0 then info[#info + 1] = units .. " listed" end
      local low = min or market
      if low and not noMin then
        out[#out + 1] = { "FMI min" .. (#info > 0 and (" (" .. table.concat(info, ", ") .. ")") or ""), coins(low) }
      end
      if market and (noMin or (min and market >= min * 1.03)) then
        out[#out + 1] = { "FMI real price" .. (noMin and when and (" (" .. when .. ")") or ""), coins(market) }
      end
      if change then out[#out + 1] = { "FMI 24h", pct(change) } end
    end
    if tier and TIER[tier] then
      out[#out + 1] = { "FMI demand", TIER[tier] .. ((perDay and perDay > 0) and (" · ~" .. math.floor(perDay + 0.5) .. "/day") or "") }
    end
  end
  -- 0.13.0: what disenchanting it gives on average (the app's chances, materials at the market after the AH cut), and by
  -- how much that beats the lowest lot you or the app saw; "at least" when only part of the outcomes is known. The same
  -- for a suffix variant: the item level and quality decide, not the suffix.
  local de = A.de and A.de[itemId]
  if de and de[1] and de[1] > 0 then
    local txt = (de[2] == 1 and "~" or "at least ") .. coins(de[1])
    local low = (lv and lv[1]) or (sc and sc[1]) or (it and it[2])
    if low and not variant and de[1] > low then txt = txt .. " |cff4fd27a(+" .. coins(de[1] - low) .. " vs lowest)|r" end
    out[#out + 1] = { "FMI disenchant", txt }
  end
  if s then out[#out + 1] = { "FMI your last sale (" .. agoText(s[2]) .. ")", coins(s[1]) } end
  if b then out[#out + 1] = { "FMI your last buy (" .. agoText(b[2]) .. ")", coins(b[1]) } end
  return out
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
local lastTip = nil                                                   -- 0.11.9: the last item a tooltip was built for (/fmit why)
local function AddLines(tt, itemId, link)
  -- 0.11.10: a recipe's tooltip answers GetItem() with the item the recipe makes (Recipe: Transmute Iron to Gold gave the
  -- Gold Bar link), so a link of another item is not this item's link
  local linked = link and tonumber(link:match("item:(%d+)"))
  if linked and itemId and linked ~= itemId then link = nil end
  lastTip = { id = itemId, link = link }
  NoteSell(itemId)
  for _, l in ipairs(TooltipLines(itemId, link)) do
    if l[2] then tt:AddDoubleLine(l[1], l[2], 0.86, 0.62, 0.36, 1, 1, 1)
    else tt:AddLine(l[1], 0.86, 0.62, 0.36) end
  end
end
-- ---------------------------------------------------------------- the profession window (0.11.0)
-- Over the item a recipe makes: what the reagents cost on the AH, what the result sells for, and the profit after the
-- AH cut, all with the freshest prices (the in-game scan, else the app). A reagent without a price is named instead.
local CUT = 0.05
local function craftLines(reagents, outId, made)
  if DB and DB.opt and DB.opt.tooltip == false then return {} end
  local cost, missing = 0, {}
  for _, r in ipairs(reagents) do
    local p = r.id and unitPrice(r.id)
    if p then cost = cost + p * r.count else missing[#missing + 1] = r.name or ("item " .. tostring(r.id)) end
  end
  local out = {}
  if #missing > 0 then
    out[#out + 1] = { "FMI craft: no AH price for " .. table.concat(missing, ", "), nil }
    return out
  end
  if #reagents == 0 then return out end
  out[#out + 1] = { "FMI craft: reagents", coins(cost) }
  local sell = outId and unitPrice(outId)
  if sell then
    made = math.max(1, made or 1)
    local net = sell * made * (1 - CUT)
    out[#out + 1] = { "FMI craft: sells" .. (made > 1 and (" (" .. made .. " per craft)") or ""), coins(sell * made) }
    local profit = net - cost
    local txt = (profit >= 0 and "+" or "-") .. coins(math.abs(profit))
    out[#out + 1] = { "FMI craft: profit after " .. math.floor(CUT * 100 + 0.5) .. "% cut", profit >= 0 and ("|cff4fd27a" .. txt .. "|r") or ("|cfff07a6a" .. txt .. "|r") }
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
  for _, l in ipairs(lines) do
    if l[2] then tt:AddDoubleLine(l[1], l[2], 0.86, 0.62, 0.36, 1, 1, 1) else tt:AddLine(l[1], 0.86, 0.62, 0.36) end
  end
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
      safe(AddLines, tt, (data and data.id) or itemIdOf(link), link)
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
FMITracker.craftLines = craftLines
ns.Tooltip = { lines = TooltipLines, hideMin = hideMin, agoText = agoText, last = function() return lastTip end }
ns.coins = coins                             -- the Sell screen shows money the same way

ns.On("PLAYER_LOGIN", function()
  safe(HookTooltips)
  safe(HookCrafts)
end)
