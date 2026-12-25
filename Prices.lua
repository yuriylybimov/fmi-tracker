-- PriceHead 0.28.0: the prices of the public addon PriceHead Data, for players without the Market Intelligence app.
-- PriceHead_Data holds a file for every auction house (docs/FORMAT.md). Each one asks PriceHead.wants(...) first and ends
-- there when it is not the player's: the game then drops its text. The kept text is searched for the item under the
-- mouse and given to the tooltip in the shape of PriceHeadAppData, so the lines are the same whichever addon they are from.
local _, ns = ...
local now = ns.now

local TOO_OLD = 14 * 86400        -- prices older than this are not shown at all
local shared                      -- PriceHead.addShared: the recipes and the suffix numbers by bonus id
local kept = {}                   -- the houses that are, or may still turn out to be, the player's
local asked                       -- what the file that is loading asked for; its addPrices comes right after

local REGIONS = { [1] = "us", [2] = "kr", [3] = "eu", [4] = "tw", [5] = "cn" }

local function edition()
  if WOW_PROJECT_ID == 18 then return "forever" end
  if WOW_PROJECT_ID == (WOW_PROJECT_MAINLINE or 1) then return "retail" end
end

-- WoW Forever has no realms: its server types (rules) have an auction house of each faction
local function rules()
  local R, active = Enum and Enum.GameRule, C_GameRules and C_GameRules.IsGameRuleActive
  if not (R and active and R.PvPRuleset and R.RPRuleset and R.HardcoreRuleset) then return nil end
  if active(R.HardcoreRuleset) then return "hardcore" end
  local pvp, rp = active(R.PvPRuleset), active(R.RPRuleset)
  return rp and (pvp and "rp-pvp" or "rp") or (pvp and "pvp" or "pve")
end

-- Is it the player's? key: a server type (Forever), a list of realm ids (Retail), true (the region's goods).
local function mine(want)
  local ed, region, key = want[1], want[2], want[3]
  if ed ~= edition() or region ~= (GetCurrentRegion and REGIONS[GetCurrentRegion()]) then return false end
  if key == true then return true end
  if type(key) == "string" then return key == rules() end
  local realm = GetRealmID and GetRealmID()
  for _, id in ipairs(key) do if id == realm then return true end end
  return false
end

function PriceHead.wants(ed, region, key)
  asked = nil
  local want = { ed, region, key }
  local here = GetCurrentRegion and REGIONS[GetCurrentRegion()]
  if ed ~= edition() or (here and here ~= region) then return false end
  -- the rules and the realm may be told only at the login: a file that could be the player's is kept until then
  if type(key) == "table" and GetRealmID and (GetRealmID() or 0) > 0 and not mine(want) then return false end
  asked = want
  return true
end

function PriceHead.addPrices(t)
  if asked and type(t) == "table" and type(t.items) == "string" then
    t.asked = asked
    kept[#kept + 1] = t
  end
  asked = nil
end

function PriceHead.addShared(t) shared = t end

-- Only the realms: a Forever client may tell its rules later than this, and the choice is made again at every look
ns.On("PLAYER_LOGIN", function()
  if not (GetRealmID and (GetRealmID() or 0) > 0) then return end
  for i = #kept, 1, -1 do
    if type(kept[i].asked[3]) == "table" and not mine(kept[i].asked) then table.remove(kept, i) end
  end
end)

local function lineOf(text, itemId)
  local _, to = text:find("\n" .. itemId .. ",", 1, true)
  return to and text:sub(to + 1, text:find("\n", to, true) - 1)
end

local function numbers(line, sep)
  local out, i = {}, 0
  for part in (line .. sep):gmatch("([^" .. sep .. "]*)" .. sep) do i = i + 1; out[i] = tonumber(part) end
  return out
end

-- one item in the app's shape: {market, lowest, units, demand, a day (not here), change, sure buys a day}
local function itemOf(text, itemId)
  local line = lineOf(text, itemId)
  if not line then return nil end
  local v = numbers(line, ",")
  return { v[1], v[2], v[3], v[4], nil, v[5], v[6] }
end

local function fields(link)
  local f = {}
  for part in ((link:match("item:([^|]*)") or "") .. ":"):gmatch("([^:]*):") do f[#f + 1] = part end
  return f
end
-- the suffix's number in the link, by its bonus id (of two the lower one's): the same in every language of the client
local function suffixIn(link, bonus)
  local f = fields(link)
  local first
  for i = 1, tonumber(f[13]) or 0 do
    local b = tonumber(f[13 + i]) or 0
    if bonus[b] and (not first or b < first) then first = b end
  end
  return first and bonus[first]
end

local function data(house, goods)
  local items = setmetatable({}, { __index = function(t, id)
    if type(id) ~= "number" then return nil end
    local v = itemOf(house.items, id) or (goods and itemOf(goods.items, id)) or false
    rawset(t, id, v)          -- false too: a tooltip that is redrawn does not search again
    return v
  end })
  return {
    public = true, at = house.at, house = house.house, region = house.region, items = items, vn = {},
    crafts = shared.crafts, craftsr = shared.craftsr, taught = shared.taught,
    suffixes = house.suffixes, versions = house.versions, pets = house.pets, gone = house.gone, bonus = shared.bonus or {},
  }
end

local function levelOf(link)
  local get = (C_Item and C_Item.GetDetailedItemLevelInfo) or GetDetailedItemLevelInfo
  local level = get and link and get(link)
  return type(level) == "number" and level > 0 and level or nil
end

-- The variants of an item in A (the app's data or the public addon's): the piece of this link {market, lowest, units} or
-- nil, and the list of the others' {lowest, units}. Retail goes by the item level and the random suffix, as its auction
-- house does (1000 * suffix + level); the lots under 0 are of a level nobody can tell from the auction. WoW Forever goes
-- by the random suffix.
local function split(line, number)
  if not line then return nil, {} end
  local own, others = nil, {}
  for part in (line .. ";"):gmatch("([^;]+);") do
    local v = numbers(part, ":")
    if number and v[1] == number then own = { v[2], v[3], v[4] }
    elseif v[3] or v[2] then others[#others + 1] = { v[3] or v[2], v[4] } end
  end
  return own, others
end

local function numberOf(A, link)
  if not A.versions then return link and suffixIn(link, A.bonus or {}) end
  if (tonumber(fields(link or "")[7]) or 0) ~= 0 then return nil end      -- a suffix of the old kind: not in the data
  local level = levelOf(link)
  return level and 1000 * (suffixIn(link, A.bonus or {}) or 0) + level
end

local function variants(A, itemId, link)
  return split(lineOf(A.versions or A.suffixes or "\n", itemId), numberOf(A, link))
end

-- 0.31.0: the piece of this link was on sale within a day before the prices, but not in them: {its last price, when}
local function last(A, itemId, link)
  local line = type(A.gone) == "string" and tonumber(A.at) and lineOf(A.gone, itemId)
  local number = line and numberOf(A, link)
  if not number then return nil end
  local v = split(line, number)
  return v and v[1] and v[2] and { v[1], A.at - v[2] * 60 } or nil
end

-- a caged battle pet: this species, quality (0 poor .. 5) and level, and the others of the species
local function pet(A, species, level, quality)
  return split(lineOf(A.pets, species), 100 * quality + level)
end

local function current()
  local faction = UnitFactionGroup and UnitFactionGroup("player")
  local house, goods
  for _, t in ipairs(kept) do
    if mine(t.asked) then
      if t.asked[3] == true then goods = t
      elseif not t.faction or t.faction == faction then house = t end
    end
  end
  return house, goods
end

-- state: "none" (PriceHead Data is not there), "game" (it is the other game's file), "house" (nothing for this auction house), "old", "ok"
local function state()
  if not shared then return "none" end
  if shared.edition ~= edition() then return "game" end
  local house = current()
  if not house then return "house" end
  return now() - house.at > TOO_OLD and "old" or "ok", house
end

local function get()
  local s, house = state()
  if s ~= "ok" then return nil end
  if not house.data then
    local _, goods = current()
    house.data = data(house, goods)
  end
  return house.data
end

-- The recipes of PriceHead Data alone: the same on every auction house, so a house without prices keeps them and the
-- craft cost comes from this player's own scan
local function recipes()
  if not shared or shared.edition ~= edition() then return nil end
  return { crafts = shared.crafts, craftsr = shared.craftsr, taught = shared.taught }
end

-- The app's data (PriceHeadAppData.home, app v1300): is it surely of another auction house than this character's? What is
-- not known (an older app, a house whose server type nobody proved, a client that does not say) is no reason to hide a price.
local function elsewhere(A)
  local home = type(A.home) == "table" and A.home
  if not home then return false end
  local region, faction = GetCurrentRegion and REGIONS[GetCurrentRegion()], UnitFactionGroup and UnitFactionGroup("player")
  if region and type(A.region) == "string" and A.region ~= "" and A.region:lower() ~= region then return true end
  if type(home.realms) == "table" then
    local realm = GetRealmID and GetRealmID() or 0
    if realm == 0 or #home.realms == 0 then return false end
    for _, id in ipairs(home.realms) do if id == realm then return false end end
    return true
  end
  local type_ = home.rules and rules()
  if type_ and type_ ~= home.rules then return true end
  return (home.faction and (faction == "Horde" or faction == "Alliance") and faction ~= home.faction) or false
end

-- How old the prices of this character's auction house are: "ok", "old" (there are newer ones to get) or "none"; and when
-- they are from. The app writes them all the time, PriceHead Data comes once a day. An app that is a few hours behind is no
-- reason to start it (owner, 25 Dec 2026: 3 hours, not one).
local APP_OLD, DATA_OLD = 3 * 3600, 2 * 86400
local function age()
  local A = ns.appData()
  if A.away then return "none" end
  if A.items and not A.public then
    local at = tonumber(A.at) or 0
    return now() - at > APP_OLD and "old" or "ok", at
  end
  local s, house = state()
  if not house then return "none" end
  return (s == "old" or now() - house.at > DATA_OLD) and "old" or "ok", house.at
end

ns.Prices = { age = age, recipes = recipes, rules = rules, elsewhere = elsewhere, get = get, state = state, variants = variants, last = last, pet = pet, levelOf = levelOf }
