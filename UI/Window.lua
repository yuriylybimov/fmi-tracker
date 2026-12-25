-- PriceHead: the window (0.32.0), /ph. It holds the pages: each says its name and how it is built (ns.Window.add), and is
-- built when it is first opened. A page is in the menu when it is ready, under the name of its group ("mine", "trading"). A closed window
-- calculates nothing; an open one follows the gold, the log and what a page asks for, at most once a second.
local _, ns = ...
local K = ns.Kit
local L = ns.L.window
local NAME = "PriceHeadWindow"         -- a global, because Escape closes the frames the game finds by name
local UNKNOWN = "Interface\\Icons\\INV_Misc_QuestionMark"
local EVERY, IDLE = 1, 60              -- seconds: after a change; with no change, for the age of the prices

local pages = {}                       -- in the menu's order
local shown                            -- the page that is open
local win, nav
local changed, waited = false, 0
local lines = 0                        -- of the log, when the window was last filled

-- the character and its side; the game, or on Retail the realm
local function place()
  local name, side = ns.char():match("^[^%s-]+") or "", UnitFactionGroup and select(2, UnitFactionGroup("player")) or ""
  return side ~= "" and L.who:format(name, side) or name, WOW_PROJECT_ID == 18 and L.forever or (GetRealmName and GetRealmName()) or L.retail
end

local function refresh()
  changed, waited, lines = false, 0, #ns.DB().log
  local state, at = ns.Prices.age()
  win:SetPlace(place())
  win:SetPrices(at and L.prices:format(ns.Tooltip.agoText(at)) or L.noPrices, state == "ok" and "fresh" or state == "old" and "old" or nil)
  win:SetGold(GetMoney())
  if shown and shown.fill then ns.safe(shown.fill) end
end

local function show(key)
  for _, page in ipairs(pages) do
    if page.key == key then
      page.get = page.get or K.BuildOnce(function(track)
        local f = track(CreateFrame("Frame", nil, win.page))
        f:SetAllPoints(win.page)
        page.fill = page.build(f)
        return f
      end)
      local f = page.get()
      if shown and shown.frame then shown.frame:Hide() end
      page.frame, shown = f, page
      if f then f:Show() end
      nav:Select(key)
    end
  end
end

local make = K.BuildOnce(function(track)
  win = track(K.Window(NAME))
  local at = type(ns.DB().opt.win) == "table" and ns.DB().opt.win or {}
  win:Place(at.x, at.y)
  function win.onMoved(x, y) ns.DB().opt.win = { x = x, y = y } end
  nav = K.Nav(win.side)
  local items = {}
  for i, page in ipairs(pages) do items[i] = { id = page.key, label = page.label, group = L.groups[page.group], bottom = page.bottom } end
  nav:SetItems(items)
  function nav.onSelect(key) show(key); refresh() end
  win:HookScript("OnShow", function() ns.safe(refresh) end)
  win:SetScript("OnUpdate", function(_, elapsed)
    waited = waited + elapsed
    if waited >= EVERY and #ns.DB().log ~= lines then changed = true end          -- a sale is logged before its gold is taken
    if waited >= (changed and EVERY or IDLE) then ns.safe(refresh) end
  end)
  table.insert(UISpecialFrames, NAME)
  return win
end)

local function open(key)
  if not make() then return end
  if key or not shown then show(key or pages[1].key) end
  if win:IsShown() then refresh() else win:Show() end
end
local function toggle()
  if win and win:IsShown() then win:Hide() else open() end
end

-- The icon and the quality of an item; what the client has not loaded is asked for once, and is white until it comes
local asked = {}
local function ask(id)
  if asked[id] or not (C_Item and C_Item.RequestLoadItemDataByID) then return end
  asked[id] = true
  C_Item.RequestLoadItemDataByID(id)
end
local function itemLook(id)
  if not id then return UNKNOWN, 1 end
  local icon = C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(id)
  local quality = C_Item and C_Item.GetItemQualityByID and C_Item.GetItemQualityByID(id)
  if not (icon and quality) then ask(id) end
  return icon or UNKNOWN, quality or 1
end

ns.Window = { add = function(page) pages[#pages + 1] = page end, open = open, toggle = toggle, itemLook = itemLook, ask = ask,
              stale = function(key) if shown and shown.key == key then changed = true end end }

local function stale() changed = true end
ns.On("PLAYER_MONEY", stale)
ns.On("ITEM_DATA_LOAD_RESULT", function(_, ok) if ok ~= false then changed = true end end)      -- the icon and colour of an item the client had not loaded
local function fit() if win then ns.safe(win.Fit, win) end end
ns.On("UI_SCALE_CHANGED", fit)
ns.On("DISPLAY_SIZE_CHANGED", fit)
