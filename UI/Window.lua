-- PriceHead: the window (0.32.0), /ph. It holds the pages: each says its name and how it is built (ns.Window.add), and is
-- built when it is first opened. A page is in the menu when it is ready, in the order of the .toc. A closed window
-- calculates nothing; an open one follows the gold, the log and what a page asks for, at most once a second. It always opens
-- afresh (owner, 25 Dec 2026): in the middle, on the first page, with nothing searched and the usual filters. Only the size the
-- player gave it is kept, for every character (DB.opt.size).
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
local lines, whose = 0, nil            -- of the log, and the character, when the window was last filled

-- the character and its side; on Retail the realm, on Forever the surname, which the header may shorten
local function place()
  local name, side = ns.firstName(), UnitFactionGroup and select(2, UnitFactionGroup("player")) or ""
  local function who(last)
    local all = last and name .. " " .. last or name
    return side ~= "" and L.who:format(all, side) or all
  end
  if WOW_PROJECT_ID == 18 then return who, nil, ns.char():match("^%S+%s+(.+)$") end
  return who, GetRealmName and GetRealmName() or nil
end

local function refresh()
  changed, waited, lines, whose = false, 0, #ns.DB().log, ns.char()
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
        page.fill, page.reset = page.build(f)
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

-- What the next opening finds. A window hidden with the whole interface (Alt-Z, a film) is still open.
local function closed()
  if win:IsShown() then return end
  win:Place()
  for _, page in ipairs(pages) do if page.reset then ns.safe(page.reset) end end
  if shown then show(pages[1].key) end
end

local make = K.BuildOnce(function(track)
  win = track(K.Window(NAME, L.resize))
  win:SetOwnScale(tonumber(ns.DB().opt.size))
  function win.onSized(scale) ns.DB().opt.size = scale end
  nav = K.Nav(win.side)
  local items = {}
  for i, page in ipairs(pages) do items[i] = { id = page.key, label = page.label, bottom = page.bottom } end
  nav:SetItems(items)
  function nav.onSelect(key) show(key); refresh() end
  win:HookScript("OnShow", function() ns.safe(refresh) end)
  win:HookScript("OnHide", function() ns.safe(closed) end)
  win:SetScript("OnUpdate", function(_, elapsed)
    waited = waited + elapsed
    if waited >= EVERY and (#ns.DB().log ~= lines or ns.char() ~= whose) then changed = true end          -- a sale is logged before its gold is taken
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

-- ---------------------------------------------------------------- the game's own tooltip
-- Where it stands: left of the icon, over the menu, so that the numbers of the row stay in sight; with no room there under the row,
-- or over it at the foot of the screen. Its width is known only once it is shown.
local function beside(tip, anchor)
  local ours, its = anchor:GetEffectiveScale(), tip:GetEffectiveScale()
  tip:ClearAllPoints()
  if (anchor:GetLeft() or 0) * ours >= (tip:GetWidth() + 8) * its then tip:SetPoint("TOPRIGHT", anchor, "TOPLEFT", -6, 0)
  elseif (anchor:GetBottom() or 0) * ours >= (tip:GetHeight() + 8) * its then tip:SetPoint("TOPLEFT", anchor, "BOTTOMLEFT", 0, -4)
  else tip:SetPoint("BOTTOMLEFT", anchor, "TOPLEFT", 0, 4) end
end

-- item: { bag =, slot = } that very piece, while it still lies there; else { link = } or { id = }. nil: nothing any more
local tipped
local function tip(anchor, item)
  if not item then
    if tipped then
      GameTooltip:Hide()
      if BattlePetTooltip then BattlePetTooltip:Hide() end
    end
    tipped = nil
    return
  end
  tipped = true
  if BattlePetTooltip then BattlePetTooltip:Hide() end      -- the list moved under a still mouse: the row before may have been a pet
  GameTooltip:SetOwner(anchor, "ANCHOR_NONE")
  local link = item.link
  local species, level, quality, health, power, speed = (link or ""):match("battlepet:(%d+):(%d+):(%d+):(%d+):(%d+):(%d+)")
  if species then                                      -- a caged pet has a tooltip of its own, placed by the item's
    if not BattlePetToolTip_Show then return end
    GameTooltip:SetPoint("TOPRIGHT", anchor, "TOPLEFT", -6, 0)
    BattlePetToolTip_Show(tonumber(species), tonumber(level), tonumber(quality), tonumber(health), tonumber(power), tonumber(speed), link:match("|h%[(.-)%]|h"))
    if BattlePetTooltip then beside(BattlePetTooltip, anchor) end
    return
  end
  local there = item.bag and C_Container.GetContainerItemInfo(item.bag, item.slot)
  if there and there.itemID == item.id and there.hyperlink == link then GameTooltip:SetBagItem(item.bag, item.slot)
  else GameTooltip:SetHyperlink(link and link:match("|H(item:.-)|h") or "item:" .. item.id) end
  GameTooltip:Show()
  beside(GameTooltip, anchor)
end

ns.Window = { tip = function(anchor, item) ns.safe(tip, anchor, item) end, add = function(page) pages[#pages + 1] = page end, open = open, toggle = toggle, itemLook = itemLook, ask = ask,
              stale = function(key) if shown and shown.key == key then changed = true end end }

local function stale() changed = true end
ns.On("PLAYER_MONEY", stale)
ns.On("ITEM_DATA_LOAD_RESULT", function(_, ok) if ok ~= false then changed = true end end)      -- the icon and colour of an item the client had not loaded
local function fit() if win then ns.safe(win.Fit, win) end end
ns.On("UI_SCALE_CHANGED", fit)
ns.On("DISPLAY_SIZE_CHANGED", fit)
