-- PriceHead: the page "Inventory" (0.32.0): what is in the bags of this character and where it brings the most. The choice and the
-- prices are those of the loot in the chat (Loot.lua), but the chat's own settings (quality, least sum, what to weigh) do not
-- count here. The bags alone: no bank. Only what can be sold (owner, 25 Dec 2026): a bound piece has a filter and a sum of its own,
-- what nobody takes is not here at all, and what the auction house takes without a known price stays with a dash.
local _, ns = ...
local K = ns.Kit
local L = ns.L.inventory

-- What makes two stacks one row. A suffix, an item level, a rank or a binding makes another: they are sold apart
local function keyOf(info, name, level, bound)
  return table.concat({ info.itemID, name, level or "", bound and "bound" or "", info.hasNoValue and "none" or "" }, "|")
end

-- The name without the picture of its rank, and that picture
local function nameOf(info)
  local link = info.hyperlink or ""
  local shown = link:match("|h%[(.-)%]|h") or ""
  local rank = shown:match("|A.-|a")
  local name = link:find("item:", 1, true) and ns.Tooltip.fullName(link) or shown
  name = (name or ""):gsub("%s*|A.-|a", "")
  if name == "" then name = ns.itemName(info.itemID) end
  return name ~= "" and name or "#" .. info.itemID, rank
end

-- Made by magic and gone after a while: the item's data says nothing of it, only its tooltip does
local function conjured(bag, slot)
  if not (ITEM_CONJURED and C_TooltipInfo and C_TooltipInfo.GetBagItem) then return false end
  local ok, data = pcall(C_TooltipInfo.GetBagItem, bag, slot)
  for _, line in ipairs(ok and data and data.lines or {}) do if line.leftText == ITEM_CONJURED then return true end end
  return false
end

local function rows()
  local found, out, of, levels, free = {}, {}, {}, {}, {}
  ns.Holdings.bagSlots(function(bag, slot, info)
    local link = info.hyperlink
    local name, rank = nameOf(info)
    local pet, petLevel = nil, nil
    if link then pet, petLevel = link:match("(battlepet:%d+:(%d+):%d+)") end
    local item = link and not pet
    local level = tonumber(petLevel) or item and ns.Tooltip.isGear(info.itemID) and ns.Prices.levelOf(link) or nil
    local bound = info.isBound or item and ns.Loot.warbound(link) or false
    local key = keyOf(info, pet or name .. (rank or ""), level, bound)
    local row = of[key]
    if not row then
      row = { id = info.itemID, link = link, name = name, rank = rank, level = level, quality = info.quality, icon = info.iconFileID,
              bound = bound, worthless = info.hasNoValue or false, look = table.concat({ name, rank or "", level or "" }, "|"), have = 0,
              bag = bag, slot = slot }
      of[key], found[#found + 1] = row, row
      if not bound then free[row.look] = true end
      if level then
        levels[name] = levels[name] or level
        if levels[name] ~= level then levels[name] = 0 end            -- several levels of one name: the rows say theirs
      end
    end
    row.have = row.have + (info.stackCount or 1)
  end)
  for _, row in ipairs(found) do
    -- what tells apart rows of one name: the level, and "bound" beside a free one
    row.tell = (row.level and levels[row.name] == 0 and " " .. row.level or "") .. (row.bound and free[row.look] and " " .. L.bound or "")
    local p = row.link and ns.Loot.prices(row.link, row.bound, row.worthless)
    if row.link and not p then ns.Window.ask(row.id) end
    if p then
      local from, brings = ns.Loot.choose(p)
      if from then
        row.from, row.each, row.get = from, p[from], brings * row.have
        row.least = from == "disenchant" and p.least or false
        if from == "auction" then row.sells = ns.Tooltip.sellsOf(row.id, row.link) end
      end
    end
    -- what the client has not loaded yet may be anything: a free one waits in the list, a bound one is most often of no price
    if row.from or not row.bound and (not p or p.free and not (row.worthless and conjured(row.bag, row.slot))) then out[#out + 1] = row end
  end
  return out
end

-- "9+": the sure sales of a day; under one a day the week's, as the tooltip says them
local function sellsText(n)
  if not n then return nil end
  if n >= 1 then return K.count(math.floor(n)) .. "+" end
  local week = math.floor(n * 7)
  return week >= 1 and ns.L.tip.perWeek:format(week) or nil
end

-- How the sum came: "10 × 35s 19c − 5% = 3g 34s"
local function countText(r)
  if not r.from then return nil end
  local plus = r.least and "+" or ""
  -- a price whole, copper too: else the numbers shown do not make the sum
  local each = r.each >= 10000 and math.floor(r.each + 0.5) % 100 > 0 and K.purse(r.each) or K.money(r.each, true, true)
  return (r.from == "auction" and L.countCut or L.count):format(K.count(r.have), each .. plus, K.money(r.get, true, true) .. plus)
end

local function cells(r)
  local icon, quality = ns.Window.itemLook(r.id)
  local name = r.name .. (r.rank and " " .. r.rank or "") .. (r.tell ~= "" and "|cff949494" .. r.tell .. "|r" or "")
  local function money(copper) return copper and K.money(copper, true) .. (r.least and "+" or "") or nil end
  return { icon = r.icon or icon, quality = r.quality or quality, tip = true, hints = { [5] = countText(r) }, name, r.from and { L[r.from], r.from == "auction" and "soft" or "pays" } or nil,
           K.count(r.have), money(r.each), money(r.get), sellsText(r.sells) }
end

-- A bound piece is under Soulbound alone
local function is(r, filter)
  if filter == "soulbound" then return r.bound end
  return not r.bound and (filter == "all" or r.from == filter)
end
local function any(list, filter)
  for _, r in ipairs(list) do if is(r, filter) then return true end end
  return false
end

local spec = {
  title = L.title, about = L.about, hint = L.hint, nothing = L.nothing, empty = L.empty, sort = "get",
  filters = { { id = "all", label = L.all }, { id = "auction", label = L.auction }, { id = "vendor", label = L.vendor },
              { id = "disenchant", label = L.disenchant, when = function(list) return any(list, "disenchant") end },
              { id = "soulbound", label = L.soulbound, when = function(list) return any(list, "soulbound") end } },
  columns = {
    { id = "item", label = L.item, share = 0.36, first = "up", by = function(r) return ns.ListPage.fold(r.name) end },
    { id = "pays", label = L.pays, share = 0.14, first = "up", color = "soft", by = function(r) return r.from and L[r.from] end },
    { id = "have", label = L.have, share = 0.09, right = true, money = true, by = function(r) return r.have end },
    { id = "each", label = L.each, share = 0.14, right = true, money = true, by = function(r) return r.each end },
    { id = "get", label = L.get, share = 0.14, right = true, money = true, color = "white", by = function(r) return r.get end },
    { id = "sells", label = L.sells, share = 0.13, right = true, color = "soft", by = function(r) return r.sells end },
  },
  rows = rows,
  is = is,
  name = function(r) return r.name end,
  cells = cells,
  tip = function(r) return { id = r.id, link = r.link, bag = r.bag, slot = r.slot } end,
}
function spec.foot(list, narrowed)
  local sum, priced, least = 0, 0, false
  for _, r in ipairs(list) do if r.get then sum, priced, least = sum + r.get, priced + 1, least or r.least end end
  local text = #list == 1 and (narrowed and L.oneShown or L.one) or (narrowed and L.manyShown or L.many):format(K.count(#list))
  if priced < #list then text = text .. L.without:format(K.count(#list - priced)) end
  return text, priced > 0 and (narrowed and L.shown or L.sum) or nil, priced > 0 and K.money(sum, true, true) .. (least and "+" or "") or nil
end

ns.InventoryPage = { rows = rows, spec = spec }
ns.Window.add({ key = "inventory", label = L.title, build = function(page) return ns.ListPage.build(page, spec) end })
ns.On("BAG_UPDATE_DELAYED", function() ns.Window.stale("inventory") end)
