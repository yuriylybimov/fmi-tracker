-- PriceHead: the settings (0.32.0), one place for every switch: the window, the /ph commands and the modules all ask here.
-- PriceHeadDB.opt holds only what the player changed; a missing or damaged value is the default. `save` and `autosync`
-- are not settings of the window: Save.lua keeps them.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local safe = ns.safe

local DEFAULT = {
  loot = true, lootAh = true, lootVendor = true, lootDe = true,        -- the price of loot in the chat, and what it may be
  lootQuality = 1,                                                     -- from this item quality (0 grey, 1 white, 2 green)
  lootMin = 0,                                                         -- from this sum, copper
  tooltip = true, tipSells = true, tipCraft = true, tipDe = true, tipTrade = true,
  craft = true,                                                        -- the cost in the profession window
  scan = true, scanmsg = true,                                         -- the auction house scan and its chat line
}
local watchers = {}

local function get(key)
  local default = DEFAULT[key]
  if default == nil then error("no such setting: " .. tostring(key), 2) end
  local v = DB and DB.opt and DB.opt[key]
  if type(v) ~= type(default) then return default end
  return v
end

local function changed() for _, fn in ipairs(watchers) do safe(fn) end end

local function set(key, value)
  if type(value) ~= type(DEFAULT[key]) or value == nil then error("no such setting: " .. tostring(key) .. " = " .. tostring(value), 2) end
  if value == DEFAULT[key] then value = nil end
  DB.opt[key] = value
  changed()
end

local function reset()
  for key in pairs(DEFAULT) do DB.opt[key] = nil end
  changed()
end

ns.Options = { get = get, set = set, reset = reset, onChange = function(fn) watchers[#watchers + 1] = fn end }

ns.On("ADDON_LOADED", function()
  -- before 0.32.0 the scan alone was written as a word
  if DB.opt.scan == "off" then DB.opt.scan = false elseif DB.opt.scan == "on" then DB.opt.scan = nil end
end)
