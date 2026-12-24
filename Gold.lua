-- PriceHead: the gold of each day a character was played (0.31.3). A day that was not written cannot be read later.
--   chars[...].gold = { [20261224] = { copper, ts } }: the last gold of that day (the player's own calendar) and when it was
--   chars[...].goldFrom = { copper, ts }: the first gold known of the character; it never changes
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, safe = ns.now, ns.safe

local function day(ts)
  local d = date("*t", ts)
  return d.year * 10000 + d.month * 100 + d.day
end

local function keep(who, copper, ts)
  who.goldFrom = who.goldFrom or { copper, ts }
  who.gold = who.gold or {}
  who.gold[day(ts)] = { copper, ts }
end

-- The caller knows the reading is real: the client answers 0 while it logs out (Holdings.lua tells that by the empty bags).
local function note(copper)
  local me = DB.chars[ns.char()]
  if me then keep(me, copper, now()) end
end

ns.Gold = { day = day, note = note }

-- The gold an older version saved is the first one known, for every character of the file.
ns.On("ADDON_LOADED", function()
  safe(function()
    for _, who in pairs(DB.chars) do
      if not who.goldFrom and type(who.money) == "number" and type(who.bagsAt) == "number" then keep(who, who.money, who.bagsAt) end
    end
  end)
end)

ns.On("PLAYER_MONEY", function()
  safe(function()
    local copper = GetMoney() or 0
    if copper > 0 then note(copper) else ns.Holdings.schedule() end      -- 0: spent to the last copper, or no answer
  end)
end)
