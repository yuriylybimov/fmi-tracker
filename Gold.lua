-- PriceHead: the gold of each day a character was played (0.31.3). A day that was not written cannot be read later.
--   chars[...].gold = { [20261224] = { copper, ts } }: the last gold of that day (the player's own calendar) and when it was
--   chars[...].goldFrom = { copper, ts }: the first gold known of the character; it never changes
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, safe = ns.now, ns.safe
local last                 -- the last gold read in this session; nil after a zero nobody could confirm

local function day(ts)
  local d = date("*t", ts)
  return d.year * 10000 + d.month * 100 + d.day
end

local function keep(who, copper, ts)
  local key = day(ts)
  if type(who.gold) ~= "table" then who.gold = {} end
  who.gold[key] = { copper, ts }
  who.goldFrom = who.goldFrom or { copper, ts }
end

-- The caller knows the reading is real: the client answers 0 while it logs out (Holdings.lua tells that by the empty bags).
local function note(copper)
  local me = DB.chars[ns.char()]
  if not me then return end
  last = copper
  me.money = copper                                  -- the site reads this one; the bags' reading may come much later (25 Dec)
  keep(me, copper, now())
end

-- The client gave no reading (a logout): every change of gold is an event, so the last one read still holds. Without this
-- a night played past midnight with no change has no entry for the new day.
local function still()
  if last then note(last) end
end

ns.Gold = { day = day, note = note, still = still }

-- What an older version saved: the first gold known, or a day this version was not there for. The zero with empty bags
-- is a logout's, not the character's.
local function fromSaved(who)
  if type(who) ~= "table" or type(who.money) ~= "number" or type(who.bagsAt) ~= "number" then return end
  if who.money == 0 and not (type(who.bags) == "table" and next(who.bags)) then return end
  -- a reading as new as this one is there already, maybe under the day of another time zone: nothing to add
  for _, e in pairs(type(who.gold) == "table" and who.gold or {}) do
    if type(e) == "table" and type(e[2]) == "number" and e[2] >= who.bagsAt then return end
  end
  keep(who, who.money, who.bagsAt)
end

ns.On("ADDON_LOADED", function()
  for _, who in pairs(DB.chars) do safe(fromSaved, who) end
end)

ns.On("PLAYER_MONEY", function()
  safe(function()
    local copper = GetMoney() or 0
    if copper > 0 then return note(copper) end
    last = nil                                       -- spent to the last copper, or no answer: the bags will tell
    ns.Holdings.schedule()
  end)
end)
