-- PriceHead: the page "Settings" (0.32.0). Every control is one setting of ns.Options and works at once. On the right what the
-- game will show with them: the lines come from the same code (Loot.lua, Tooltip.lua) over prices that are made up.
local _, ns = ...
local K, O = ns.Kit, ns.Options
local L = ns.L.settings

local LEFT, RIGHT, PAD = 686, 380, 14
local HEAD, LINE, FIELD, GAP = 48, 28, 35, 8

-- What "drops" in the sample. Two are worth more elsewhere than on the auction house, the last one is grey
local LOOT = {
  { text = "Wildvine", color = "1eff00", qty = 2, quality = 2, auction = 16400, vendor = 250 },
  { text = "Rigid Belt", color = "1eff00", qty = 1, quality = 2, auction = 4000, vendor = 1125, disenchant = 8500 },
  { text = "Wool Cloth", color = "ffffff", qty = 2, quality = 1, auction = 130, vendor = 133 },
  { text = "Cracked Bill", color = "9d9d9d", qty = 3, quality = 0, vendor = 19 },
}

local function chatLines()
  local info, out = ChatTypeInfo and ChatTypeInfo.LOOT, {}
  local color = info and { info.r, info.g, info.b } or { 0, 0.67, 0 }
  for i, d in ipairs(LOOT) do
    local p = { quality = d.quality, auction = d.auction, vendor = d.vendor, disenchant = ns.Tooltip.hasDe() and d.disenchant or nil }
    local item = ("|cff%s[%s]|r"):format(d.color, d.text)
    local text = d.qty > 1 and (LOOT_ITEM_SELF_MULTIPLE or L.lootMany):format(item, d.qty) or (LOOT_ITEM_SELF or L.loot):format(item)
    out[i] = { text .. (ns.Loot.tail(p, d.qty) or ""), nil, color }
  end
  return out
end

local function tipLines()
  local out = { { "|cff1eff00Rigid Belt|r" }, { L.waist, L.mail }, { L.armor } }
  local r, g, b = ns.Tooltip.color()
  for _, line in ipairs(ns.Tooltip.sample()) do out[#out + 1] = { line[1], line[2], { r, g, b } } end
  return out
end

-- Builds the page on `page`, a frame of the window; returns what fills it again.
local function build(page)
  K.Label(page, 17.5, "white", L.title, "medium"):SetPoint("LEFT", page, "TOPLEFT", 0, -11)
  K.Label(page, 12.5, "faint", L.about):SetPoint("LEFT", page, "TOPLEFT", 0, -29)
  local reset = K.Button(page, L.reset)
  reset:SetPoint("TOPRIGHT", 0, -4)
  function reset.onClick() O.reset() end

  local shows = {}                                     -- each brings one control to its setting
  local top = 49

  -- A card: its name, what it does, its switch; then the lines, dim and still while it is off. They keep what was chosen
  local function group(key, name, about, lines)
    local card = K.Card(page)
    local height = HEAD
    card:SetPoint("TOPLEFT", 0, -top)
    K.Label(card, 14, "white", name, "medium"):SetPoint("LEFT", card, "TOPLEFT", PAD, -16)
    K.Label(card, 12, "muted", about):SetPoint("LEFT", card, "TOPLEFT", PAD, -34)
    local switch = K.Switch(card)
    switch:SetPoint("RIGHT", card, "TOPRIGHT", -PAD, -HEAD / 2)
    function switch.onChange(on) O.set(key, on) end
    local body = CreateFrame("Frame", nil, card)
    body:SetPoint("TOPLEFT", PAD, -HEAD)
    body:SetPoint("BOTTOMRIGHT", -PAD, 0)
    local controls = {}
    for _, make in ipairs(lines) do
      local frame, tall, parts = make(body)
      K.Rule(frame)
      controls[#controls + 1] = { frame = frame, tall = tall, parts = parts }
    end
    shows[#shows + 1] = function()
      local on = O.get(key)
      switch:Set(on)
      body:SetAlpha(on and 1 or 0.4)
      height = HEAD
      for _, c in ipairs(controls) do
        local there = not c.parts.when or c.parts.when()
        c.frame:SetShown(there)
        if there then
          c.frame:ClearAllPoints()
          c.frame:SetPoint("TOPLEFT", 0, HEAD - height)
          c.frame:SetPoint("TOPRIGHT", 0, HEAD - height)
          height = height + c.tall
        end
        for _, part in ipairs(c.parts) do part:Allow(on) end
        c.parts.show()
      end
      card:SetSize(LEFT, height)
    end
    return card
  end

  local function check(key, text, when)
    return function(parent)
      local c = K.Check(parent, text)
      function c.onChange(on) O.set(key, on) end
      return c, LINE, { c, when = when, show = function() c:Set(O.get(key)) end }
    end
  end

  local function quality(parent)
    local f = CreateFrame("Frame", nil, parent)
    f:SetHeight(FIELD)
    K.Label(f, 13, "say", L.quality):SetPoint("LEFT")
    local items = {}
    for i, name in ipairs(L.qualities) do items[i] = { id = i - 1, label = name } end
    local choice = K.Choice(f, items, 28)
    choice:SetPoint("RIGHT")
    function choice.onSelect(id) O.set("lootQuality", id) end
    return f, FIELD, { choice, show = function() choice:Select(O.get("lootQuality")) end }
  end

  local function least(parent)
    local f = CreateFrame("Frame", nil, parent)
    f:SetHeight(FIELD)
    K.Label(f, 13, "say", L.least):SetPoint("LEFT")
    local silver, gold = K.Number(f, "s"), K.Number(f, "g")
    silver:SetPoint("RIGHT")
    gold:SetPoint("RIGHT", silver, "LEFT", -6, 0)
    local function say() O.set("lootMin", math.min(gold.value * 10000 + silver.value * 100, 99999900)) end
    gold.onChange, silver.onChange = say, say
    local function show()
      if gold.box:HasFocus() or silver.box:HasFocus() then return end
      local min = O.get("lootMin")
      gold:Set(math.floor(min / 10000))
      silver:Set(math.floor(min / 100) % 100)
    end
    gold.onLeave, silver.onLeave = show, show
    -- 250 silver is 2g 50s, but only once the field is left: a number does not change under the hand that types it
    return f, FIELD, { gold, silver, show = show }
  end

  local hasDe = ns.Tooltip.hasDe
  local cards = {
    group("loot", L.chat, L.chatAbout, { check("lootAh", L.auction), check("lootVendor", L.vendor), check("lootDe", L.disenchant, hasDe), quality, least }),
    group("tooltip", L.tip, L.tipAbout, { check("tipSells", L.sells), check("tipCraft", L.craftCost), check("tipDe", L.disenchant, hasDe), check("tipTrade", L.trade) }),
    group("craft", L.craft, L.craftAbout, {}),
    group("scan", L.scan, L.scanAbout, { check("scanmsg", L.scanSays) }),
  }

  local see = K.Card(page)
  see:SetPoint("TOPRIGHT", 0, -top)
  K.Label(see, 14, "white", L.see, "medium"):SetPoint("LEFT", see, "TOPLEFT", PAD, -22)
  K.Label(see, 12, "muted", L.seeChat):SetPoint("LEFT", see, "TOPLEFT", PAD, -46)
  local chat = K.Sample(see, "chat")
  chat:SetPoint("TOPLEFT", PAD, -59)
  chat:SetPoint("TOPRIGHT", -PAD, -59)
  K.Label(see, 12, "muted", L.tip):SetPoint("TOPLEFT", chat, "BOTTOMLEFT", 0, -14)
  local tip = K.Sample(see, "tooltip")
  tip:SetPoint("TOPLEFT", chat, "BOTTOMLEFT", 0, -34)
  tip:SetPoint("TOPRIGHT", chat, "BOTTOMRIGHT", 0, -34)

  local function fill()
    local y = top
    for i, show in ipairs(shows) do
      show()
      cards[i]:ClearAllPoints()
      cards[i]:SetPoint("TOPLEFT", 0, -y)
      y = y + cards[i]:GetHeight() + GAP
    end
    chat:Set(chatLines())
    tip:Set(tipLines())
    see:SetSize(RIGHT, 59 + chat:GetHeight() + 34 + tip:GetHeight() + PAD)
  end
  O.onChange(function() if page:IsVisible() then fill() end end)                     -- also by /ph loot off
  return fill
end

ns.SettingsPage = { build = build }
ns.Window.add({ key = "settings", label = L.title, bottom = true, build = build })
