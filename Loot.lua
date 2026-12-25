-- PriceHead: what your loot is worth, in the chat (0.32.0). The game's line stays as it is; the sum and where it comes from
-- follow it in light bronze and grey: "You receive loot: [Wildvine]x2. · 3g 28s auction". Only your own loot and bonus rolls:
-- "You receive item" (mail, vendors, quests) is left alone.
local _, ns = ...
local safe = ns.safe
local CUT = 0.05                                                      -- the auction house's cut of a sale

-- The two highest coins: 3g 28s, 85s, 1,284g; an empty second one is left out
local function money(c)
  local M = ns.L.loot
  c = math.floor(c)
  local g, s, co = math.floor(c / 10000), math.floor(c / 100) % 100, c % 100
  if g > 0 then return M.gold:format(ns.Tooltip.count(g)) .. (s > 0 and " " .. M.silver:format(s) or "") end
  if s > 0 then return M.silver:format(s) .. (co > 0 and " " .. M.copper:format(co) or "") end
  return M.copper:format(co)
end

-- What brings the most for all of them: the sum, "auction", "vendor" or "disenchant", and true when it is "at least" (only
-- part of the disenchant results is known). The auction is weighed after its cut and shown before it, as the tooltip does.
-- nil: nothing is known, or the client has not loaded the item yet
local function best(link, qty)
  local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  local id = tonumber(link:match("item:(%d+)"))
  local name, _, quality, _, _, _, _, _, _, _, vendor, class, _, bind = info(link)
  if not (id and name and quality) or quality < ns.Options.get("lootQuality") then return nil end
  local sum, from, least, weight = nil, nil, nil, 0
  local function consider(unit, what, share, atLeast)
    if unit and unit * qty * share > weight then sum, from, least, weight = unit * qty, what, atLeast, unit * qty * share end
  end
  -- 2 and 3: bound once worn or used, so it can still be sold; grey and quest items are not for the auction house
  local free = bind == 0 or bind == 2 or bind == 3
  if ns.Options.get("lootAh") and free and quality > 0 and class ~= 12 then
    consider(ns.Tooltip.priceOf(id, link), "auction", 1 - CUT)
  end
  if ns.Options.get("lootVendor") then consider(vendor, "vendor", 1) end
  if ns.Options.get("lootDe") then
    local de, full = ns.Tooltip.deOf(id)
    consider(de, "disenchant", 1, not full)
  end
  if not sum or sum < ns.Options.get("lootMin") then return nil end
  return math.floor(sum + 0.5), from, least
end

-- The game's text as a pattern: "You receive loot: %sx%d." The number may stand before the item ("%2$d ... %1$s")
local function patternOf(text)
  if type(text) ~= "string" then return nil end
  local order, at, out = {}, 1, ""
  local function plain(t) return (t:gsub("[%^%$%(%)%%%.%[%]%*%+%-%?]", "%%%0")) end
  while true do
    local from, to, kind = text:find("%%%d*%$?([sd])", at)
    if not from then break end
    out = out .. plain(text:sub(at, from - 1)) .. (kind == "d" and "(%d+)" or "(.+)")
    order[#order + 1] = kind
    at = to + 1
  end
  return { "^" .. out .. plain(text:sub(at)) .. "$", order[1] == "d" }
end
local patterns = {}

local function read(msg)
  for _, p in ipairs(patterns) do
    local item, n = msg:match(p[1])
    if item and p[2] then item, n = n, item end
    local link = item and (item:match("|c.-|Hitem:.-|h.-|h|r") or item:match("|Hitem:.-|h.-|h"))
    if link then return link, tonumber(n) or 1 end
  end
end

-- The game calls this for each chat window, and chat addons may do it once more over a finished line
local finished
local function priced(msg)
  if type(msg) ~= "string" or msg == finished or not ns.Options.get("loot") then return nil end
  local link, qty = read(msg)
  if not link then return nil end
  local sum, from, least = best(link, qty)
  if not sum then return nil end
  local M = ns.L.loot
  finished = msg .. M.tail:format((least and M.atLeast or "%s"):format(money(sum)), M[from])
  return finished
end

local function filter(_, _, msg, ...)
  if canaccessvalue and not canaccessvalue(msg) then return false end
  local text
  safe(function() text = priced(msg) end)
  if text then return false, text, ... end
  return false                                                         -- the game keeps its line
end

ns.Loot = { best = best, money = money, filter = filter }

ns.On("PLAYER_LOGIN", function()
  safe(function()
    -- the texts with a number first: "%s." alone would take "[Wildvine]x2" for the item
    for _, name in ipairs({ "LOOT_ITEM_SELF_MULTIPLE", "LOOT_ITEM_BONUS_ROLL_SELF_MULTIPLE", "LOOT_ITEM_SELF", "LOOT_ITEM_BONUS_ROLL_SELF" }) do
      patterns[#patterns + 1] = patternOf(_G[name])
    end
    local add = ChatFrameUtil and ChatFrameUtil.AddMessageEventFilter or ChatFrame_AddMessageEventFilter
    if add then add("CHAT_MSG_LOOT", filter) end
  end)
end)
