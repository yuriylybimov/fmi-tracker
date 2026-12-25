-- PriceHead: the page "Inventory" (0.32.0): what this character has in the bags, in the bank and on Retail in the Warband bank, each on
-- its own, and where it brings the most. The choice and the prices are those of the loot in the chat (Loot.lua), but the chat's own
-- settings (quality, least sum, what to weigh) do not count here. Only what can be sold (owner, 25 Dec 2026): a bound piece a vendor
-- buys is in the list and says that it is bound, what nobody takes is not here at all, and what the auction house takes without a
-- known price stays with a dash. A bank that is closed is what it was when it was last open (Holdings.lua).
local _, ns = ...
local K = ns.Kit
local L = ns.L.inventory

-- What makes two stacks one row. A suffix, an item level, a rank or a binding makes another: they are sold apart
local function keyOf(info, name, level, bound)
  return table.concat({ info.itemID, name, level or "", bound or "", info.hasNoValue and "none" or "" }, "|")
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

local function petIcon(species)
  local ok, _, icon = pcall(function() return C_PetJournal.GetPetInfoBySpeciesID(species) end)
  return ok and icon or nil
end

-- What the grey word beside the name says. "until" is a piece that is the account's until somebody wears it.
local function boundText(row, place)
  if not row.bound then return "" end
  local shared = row.bound == "until" or WOW_PROJECT_ID ~= 18 and (place == "account" or row.bind == 7 or row.bind == 8)   -- Enum.ItemBind: to the account
  return " " .. (shared and L.warbound or L.soulbound)
end

-- place: "bags", "bank" or "account". The second answer: when that bank was seen (Holdings.bankSlots); nil: never; true: now
local function rows(place)
  local found, out, of, levels = {}, {}, {}, {}
  local function add(bag, slot, info)
    local link = info.hyperlink
    local name, rank = nameOf(info)
    local pet, species, petLevel = nil, nil, nil
    if link then pet, species, petLevel = link:match("(battlepet:(%d+):(%d+):%d+)") end
    local item = link and not pet
    local level = tonumber(petLevel) or item and ns.Tooltip.isGear(info.itemID) and ns.Prices.levelOf(link) or nil
    local bound = info.isBound and "own" or item and ns.Loot.warbound(link) and "until" or false
    local key = keyOf(info, pet or name .. (rank or ""), level, bound)
    local row = of[key]
    if not row then
      row = { id = info.itemID, link = link, name = name, rank = rank, level = level, quality = info.quality,
              icon = info.iconFileID or species and petIcon(tonumber(species)), bound = bound, worthless = info.hasNoValue or false,
              conjured = info.conjured, have = 0, bag = bag, slot = slot }
      of[key], found[#found + 1] = row, row
      if level then
        levels[name] = levels[name] or level
        if levels[name] ~= level then levels[name] = 0 end            -- several levels of one name: the rows say theirs
      end
    end
    row.have = row.have + (info.stackCount or 1)
  end
  local seen = true
  if place == "bank" or place == "account" then seen = ns.Holdings.bankSlots(place, add) else ns.Holdings.bagSlots(add) end
  for _, row in ipairs(found) do
    local p = row.link and ns.Loot.prices(row.link, row.bound and true or false, row.worthless)
    if row.link and not p then ns.Window.ask(row.id) end
    if p then
      row.bind, row.quality = p.bind, row.quality or p.quality
      local from, brings = ns.Loot.choose(p)
      if from then
        row.from, row.each, row.get = from, p[from], brings * row.have
        row.least = from == "disenchant" and p.least or false
        if from == "auction" then row.sells = ns.Tooltip.sellsOf(row.id, row.link) end
      end
    end
    row.tell = (row.level and levels[row.name] == 0 and " " .. row.level or "") .. boundText(row, place)
    local function gone() if row.bag then return ns.Holdings.conjured(row.bag, row.slot) end return row.conjured end
    -- what the client has not loaded yet may be anything: a free one waits in the list, a bound one is most often of no price
    if row.from or not row.bound and (not p or p.free and not (row.worthless and gone())) then out[#out + 1] = row end
  end
  return out, seen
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

local function is(r, filter) return filter == "all" or r.from == filter end
local function any(list, filter)
  for _, r in ipairs(list) do if is(r, filter) then return true end end
  return false
end

-- What stands in place of the rows: a bank nobody opened is not an empty one
local function emptyText(place, seen)
  if place == "bags" then return L.empty end
  if not seen then return place == "bank" and L.bankUnseen or L.accountUnseen end
  if seen.none then return L.accountNone end
  local any
  ns.Holdings.bankSlots(place, function() any = true end)
  if any then return place == "bank" and L.bankNothing or L.accountNothing end
  return place == "bank" and L.bankEmpty or L.accountEmpty
end

local spec = {
  title = L.title, about = L.about, hint = L.hint, nothing = L.nothing, empty = emptyText, sort = "get",
  filters = { { id = "all", label = L.all }, { id = "auction", label = L.auction }, { id = "vendor", label = L.vendor },
              { id = "disenchant", label = L.disenchant, when = function(list) return any(list, "disenchant") end } },
  places = { { id = "bags", label = L.bags }, { id = "bank", label = L.bank }, { id = "account", label = L.account, when = function() return WOW_PROJECT_ID ~= 18 end } },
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
function spec.foot(list, narrowed, place, seen)
  if not seen or seen ~= true and seen.none then return "" end
  local sum, priced, least = 0, 0, false
  for _, r in ipairs(list) do if r.get then sum, priced, least = sum + r.get, priced + 1, least or r.least end end
  local text = #list == 1 and (narrowed and L.oneShown or L.one) or (narrowed and L.manyShown or L.many):format(K.count(#list))
  if priced < #list then text = text .. L.without:format(K.count(#list - priced)) end
  if seen ~= true and seen.at then text = text .. " · " .. (place == "bank" and L.bankSeen or L.accountSeen):format(ns.Tooltip.agoText(seen.at)) end
  return text, priced > 0 and (narrowed and L.shown or L.sum) or nil, priced > 0 and K.money(sum, true, true) .. (least and "+" or "") or nil
end

ns.InventoryPage = { rows = rows, spec = spec }
ns.Window.add({ key = "inventory", label = L.title, build = function(page) return ns.ListPage.build(page, spec) end })
for _, event in ipairs({ "BAG_UPDATE_DELAYED", "BANKFRAME_OPENED", "BANKFRAME_CLOSED", "PLAYERBANKSLOTS_CHANGED", "BANK_TABS_CHANGED" }) do
  ns.On(event, function() ns.Window.stale("inventory") end)
end
