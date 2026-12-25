-- PriceHead: what your loot is worth, in the chat (0.32.0). The game's line stays as it is; the sum and where it comes from
-- follow it in light bronze and grey: "You receive loot: [Wildvine]x2. · 3g 28s auction". Your own loot, bonus rolls
-- and "You receive item" (a box opened, a quest reward), but not what you take from the mail, a vendor, a trade or the auction house.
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

-- Retail: "Warbound until equipped" gear reads as not bound and "binds when equipped", yet the auction house refuses it
local function warbound(link)
  return C_Item and C_Item.IsItemBindToAccountUntilEquip and C_Item.IsItemBindToAccountUntilEquip(link) or false
end

-- What one piece may bring, whatever the player chose to see: { quality =, auction =, vendor =, disenchant =, free = true when the
-- auction house takes it, least = true when only part of the disenchant results is known, bind = the game's kind of binding }. bound: the game says this very piece cannot be sold; worthless: that no vendor buys it. nil: the client has
-- not loaded the item yet
local function pricesOf(link, bound, worthless)
  local species, petLevel, petQuality = link:match("battlepet:(%d+):(%d+):(%d+)")
  if species then
    species, petLevel, petQuality = tonumber(species), tonumber(petLevel), tonumber(petQuality)
    return { quality = petQuality, free = not bound, auction = not bound and ns.Tooltip.petPrice(species, petLevel, petQuality) or nil }
  end
  local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  local id = tonumber(link:match("item:(%d+)"))
  local name, _, quality, _, _, _, _, _, _, _, vendor, class, _, bind = info(link)
  if not (id and name and quality) then return nil end
  local p, full = { quality = quality, bind = bind, vendor = vendor and vendor > 0 and not worthless and vendor or nil }, nil
  -- 2 and 3: bound once worn or used, so it can still be sold; grey and quest items are not for the auction house
  p.free = not bound and not warbound(link) and (bind == 0 or bind == 2 or bind == 3) and quality > 0 and class ~= 12
  if p.free then p.auction = ns.Tooltip.priceOf(id, link) end
  p.disenchant, full = ns.Tooltip.deOf(id)
  p.least = p.disenchant ~= nil and not full
  return p
end

-- Which of them brings the most, and what one brings then: the auction is weighed after its cut. allowed(from): may it be this
-- one; nil: any. Disenchanting is for a character with Enchanting alone (owner, 25 Dec 2026). The one choice of the addon: the
-- chat and the Inventory page ask here.
local WAYS = { { "auction", 1 - CUT }, { "vendor", 1 }, { "disenchant", 1 } }
local function choose(p, allowed)
  local from, brings = nil, 0
  for _, way in ipairs(WAYS) do
    local unit = p[way[1]]
    if unit and unit * way[2] > brings and (way[1] ~= "disenchant" or ns.Holdings.enchants()) and (not allowed or allowed(way[1])) then from, brings = way[1], unit * way[2] end
  end
  return from, brings
end

local OPTION = { auction = "lootAh", vendor = "lootVendor", disenchant = "lootDe" }
local function wanted(from) return ns.Options.get(OPTION[from]) end

-- For the chat, by its settings: the sum, "auction", "vendor" or "disenchant", and true when it is "at least". The auction's
-- price is shown before its cut, as the tooltip does. nil: nothing to say
local function worth(p, qty)
  if p.quality < ns.Options.get("lootQuality") then return nil end
  local from = choose(p, wanted)
  if not from or p[from] * qty < ns.Options.get("lootMin") then return nil end
  return math.floor(p[from] * qty + 0.5), from, from == "disenchant" and p.least or nil
end
local function best(link, qty)
  local p = pricesOf(link)
  if p then return worth(p, qty) end
end

-- What follows the game's line, for these prices; nil: nothing. qty nil: the game wrote no number, so it is one and we say it
local function tail(p, qty)
  if not ns.Options.get("loot") then return nil end
  local sum, from, least = worth(p, qty or 1)
  if not sum then return nil end
  local M = ns.L.loot
  return M.tail:format(qty and "" or M.one, (least and M.atLeast or "%s"):format(money(sum)), M[from])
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

-- The windows whose goods come as "You receive item" too. The game may write the line a moment after the window closed.
local QUIET = 3                                                       -- seconds
local open, closedAt = {}, nil
local function window(name, shown)
  if open[name] and not shown then closedAt = GetTime() end
  open[name] = shown or nil
end
local function quiet() return next(open) ~= nil or closedAt ~= nil and GetTime() - closedAt <= QUIET end
for name, events in pairs({ mail = { "MAIL_SHOW", "MAIL_CLOSED" }, merchant = { "MERCHANT_SHOW", "MERCHANT_CLOSED" },
                            trade = { "TRADE_SHOW", "TRADE_CLOSED" }, ah = { "AUCTION_HOUSE_SHOW", "AUCTION_HOUSE_CLOSED" } }) do
  ns.On(events[1], function() window(name, true) end)
  ns.On(events[2], function() window(name, false) end)
end
local TYPE = Enum and Enum.PlayerInteractionType or {}
local KIND = { [TYPE.MailInfo or 17] = "mail", [TYPE.Merchant or 5] = "merchant", [TYPE.Auctioneer or 21] = "ah" }
ns.On("PLAYER_INTERACTION_MANAGER_FRAME_HIDE", function(kind) if KIND[kind] then window(KIND[kind], false) end end)      -- MAIL_CLOSED does not come any more
ns.On("PLAYER_ENTERING_WORLD", function()                             -- none outlives a loading screen
  for _, name in ipairs({ "mail", "merchant", "trade", "ah" }) do window(name, false) end
end)

local function read(msg)
  for _, p in ipairs(patterns) do
    local item, n = msg:match(p[1])
    if item and p[2] then item, n = n, item end
    local link = item and (item:match("|c.-|Hitem:.-|h.-|h|r") or item:match("|Hitem:.-|h.-|h"))
    if link then return link, tonumber(n), p.pushed end
  end
end

-- The game calls this for each chat window, and chat addons may do it once more over a finished line
local function priced(msg)
  if type(msg) ~= "string" or not ns.Options.get("loot") then return nil end
  if msg:find(ns.L.loot.tail:match("^(.-)%%s"), 1, true) then return nil end      -- it has our sum already
  local link, qty, pushed = read(msg)
  if not link or pushed and quiet() then return nil end
  local p = pricesOf(link)
  local more = p and tail(p, qty)
  return more and msg .. more
end

local function filter(_, _, msg, ...)
  if canaccessvalue and not canaccessvalue(msg) then return false end
  local text
  safe(function() text = priced(msg) end)
  if text then return false, text, ... end
  return false                                                         -- the game keeps its line
end

ns.Loot = { best = best, prices = pricesOf, warbound = warbound, choose = choose, CUT = CUT, tail = tail, money = money, filter = filter }

ns.On("PLAYER_LOGIN", function()
  safe(function()
    -- the texts with a number first: "%s." alone would take "[Wildvine]x2" for the item
    for _, name in ipairs({ "LOOT_ITEM_PUSHED_SELF_MULTIPLE", "LOOT_ITEM_SELF_MULTIPLE", "LOOT_ITEM_BONUS_ROLL_SELF_MULTIPLE",
                            "LOOT_ITEM_PUSHED_SELF", "LOOT_ITEM_SELF", "LOOT_ITEM_BONUS_ROLL_SELF" }) do
      local p = patternOf(_G[name])
      if p then
        p.pushed = name:find("PUSHED", 1, true) ~= nil
        patterns[#patterns + 1] = p
      end
    end
    local add = ChatFrameUtil and ChatFrameUtil.AddMessageEventFilter or ChatFrame_AddMessageEventFilter
    if add then add("CHAT_MSG_LOOT", filter) end
  end)
end)
