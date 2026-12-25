-- PriceHead: the UI kit (docs/ui-kit.md). Our own dark style: every screen is composed of these elements and never
-- styles a frame by hand. Sizes and colours are those of the approved mock-up. A constructor returns a frame with a few
-- methods added and .kitKind set to its name; the texts are the caller's. A callback is a field the caller sets.
--
--   K.color(name[, quality]) -> r, g, b   a name of COLORS below, or "quality" with an item's quality
--   K.font(size[, weight]) -> font object   weight "regular" | "medium"; for numbers alone "sum" (large) and "table"
--                                         (digits of one width, for a column); "mark": only the letters of "PriceHead"
--   K.money(copper[, letters[, short]]) -> text      the two highest units, the lower one padded: 49g 00s, 8s 00c, 45c; "" for
--                                         nil. letters: g, s and c in their colours
--   K.Label(parent, size, color[, text, weight]) -> font string, one line, aligned left
--   K.Window(name)                        1040 x 656, hidden, movable by its header; name: the global one, for Escape.
--                                         :Toggle() :Place(x, y) (its centre from the screen's centre; nil: the middle)
--                                         :Fit() (the scale for this screen; runs on every show) :SetPlace(text)
--                                         :SetPrices(text, "fresh" | "old" | nil) :SetGold(copper); .onMoved(x, y);
--                                         .side (the menu's place) .page (a page's place, 822 x 570) .close
--   K.Nav(parent)                         fills parent. :SetItems({ { id =, label =, bottom = true } ... }) :Select(id)
--                                         (marks it, no callback); a click selects and calls .onSelect(id)
--   K.Card(parent)                        a dark panel with a thin border; the caller places and sizes it
--   K.Counter(parent, caption)            a card 88 high. :Set{ value = text (nil: a grey dash), color = (gold), coin =
--                                         "gold" | "silver" | "copper", note = text, icon = texture, quality = }
--   K.Sum(parent)                         the large sum over a chart. :Set(text[, coin])
--   K.Choice(parent, { { id =, label = } ... }[, height])   buttons side by side, 30 high. :Select(id); a click selects
--                                         and calls .onSelect(id)
--   K.Bars(parent)                        :SetData{ max =, bars = { { value =, title =, text =, note =, color = } ... },
--                                         lines = { { value =, label = } ... }, first =, middle =, last = (under the
--                                         axis), message = (beside the last bar) }. Every text is ready made: it
--                                         calculates no money. title, text and note are the lines of the hover card
--   K.BuildOnce(build) -> get             build(track) makes a screen and returns its root; get() returns it, building
--                                         it the first time. An error part-way hides what build passed to track(f),
--                                         prints a chat line and returns nil: the next get() builds again
local ADDON, ns = ...
local K = {}
ns.Kit = K

local MEDIA = "Interface\\AddOns\\" .. ADDON .. "\\Media\\"
local WIDTH, HEIGHT, HEAD, SIDE = 1040, 656, 48, 176
local MINUS, DASH = "\226\136\146", "\226\128\148"

local function round(v) return math.floor(v + 0.5) end

-- ---------------------------------------------------------------- colours

local COLORS = {
  window = "0c0c0d", windowEdge = "4b3b2b", head = "151413", headEdge = "2e2a26", side = "0f0f0f", sideEdge = "262626",
  card = "141414", cardEdge = "282828", chip = "0f0e0d", chipEdge = "3a2f24", tip = "1d1b19",
  choice = "191919", choiceEdge = "303030", hoverEdge = "6b5136", chosen = "33261a", chosenEdge = "b0733a",
  nav = "2e2113", navMark = "f0a850", line = "222222", cursor = "6a5a48",
  white = "ffffff", text = "e5e5e5", soft = "a3a3a3", muted = "969696", menu = "b5b5b5", option = "c9c9c9",
  light = "f2d9bd", bronze = "dc9d5d", bright = "f6dcb8", gold = "f0c27a",
  plus = "34d399", minus = "f0aaa2", fresh = "34d399", old = "f0a850",
  g = "f0c27a", s = "b9c0ca", c = "d48a5c",
}

function K.color(name, quality)
  if name == "quality" then
    local fn = (C_Item and C_Item.GetItemQualityColor) or GetItemQualityColor
    if fn and quality then
      local r, g, b = fn(quality)
      if r then return r, g, b end
    end
    name = "text"
  end
  local hex = COLORS[name] or error("no colour " .. tostring(name), 2)
  return tonumber(hex:sub(1, 2), 16) / 255, tonumber(hex:sub(3, 4), 16) / 255, tonumber(hex:sub(5, 6), 16) / 255
end

-- ---------------------------------------------------------------- type

local FILES = { regular = "Onest-Regular.ttf", medium = "Onest-Medium.ttf", sum = "Onest-Sum.ttf", table = "Onest-Table.ttf", mark = "Onest-Mark.ttf" }
-- Onest has no Korean nor Chinese: there the letters are the game's
local OTHERS = { korean = "Fonts\\2002.ttf", simplifiedchinese = "Fonts\\ARKai_T.ttf",
                 traditionalchinese = "Fonts\\blei00d.TTF" }
local EAST = { koKR = true, zhCN = true, zhTW = true }
local fonts = {}

local function family(name, file, size)
  local members = {}
  for _, alphabet in ipairs({ "roman", "russian" }) do
    members[#members + 1] = { alphabet = alphabet, file = file, height = size, flags = "" }
  end
  for alphabet, other in pairs(OTHERS) do
    members[#members + 1] = { alphabet = alphabet, file = other, height = size, flags = "" }
  end
  return CreateFontFamily(name, members)
end

local function single(name, file, size)
  local f = CreateFont(name)
  if EAST[GetLocale()] then file = (GameFontNormal:GetFont()) end
  f:SetFont(file, size, "")
  return f
end

function K.font(size, weight)
  weight = weight or "regular"
  local key = weight .. size
  if not fonts[key] then
    local name, file = "PriceHeadFont_" .. key, MEDIA .. FILES[weight]     -- the game wants a global name for a font
    local ok, made = false, nil
    if CreateFontFamily then ok, made = pcall(family, name, file, size) end
    fonts[key] = ok and made or single(name, file, size)
  end
  return fonts[key]
end

function K.Label(parent, size, color, text, weight)
  local fs = parent:CreateFontString(nil, "OVERLAY")
  fs:SetFontObject(K.font(size, weight))
  fs:SetTextColor(K.color(color))
  fs:SetJustifyH("LEFT")
  fs:SetWordWrap(false)
  fs:SetText(text or "")
  return fs
end

-- ---------------------------------------------------------------- money

local function thousands(n)
  local s, k = tostring(n), nil
  repeat s, k = s:gsub("^(%d+)(%d%d%d)", "%1,%2") until k == 0
  return s
end

function K.money(copper, letters, short)
  copper = tonumber(copper)
  if not copper then return "" end
  local n = round(math.abs(copper))
  local function unit(letter) return letters and "|cff" .. COLORS[letter] .. letter .. "|r" or letter end
  local function lower(v, letter) return short and v == 0 and "" or (" %02d"):format(v) .. unit(letter) end
  local text
  if n >= 10000 then text = thousands(math.floor(n / 10000)) .. unit("g") .. lower(math.floor(n / 100) % 100, "s")
  elseif n >= 100 then text = math.floor(n / 100) .. unit("s") .. lower(n % 100, "c")
  else text = n .. unit("c") end
  return (copper < 0 and n > 0 and MINUS or "") .. text
end

-- ---------------------------------------------------------------- shapes

local function flat(parent, layer, color, sublevel)
  local t = parent:CreateTexture(nil, layer, nil, sublevel)
  t:SetColorTexture(K.color(color))
  return t
end

-- A line one unit thick, but never thinner than a pixel of the screen: a small scale would drop it.
local function thin(t, side)
  local set = PixelUtil and PixelUtil["Set" .. side]
  if set then set(t, 1, 1) else t["Set" .. side](t, 1) end
end

-- A white shape of Media/, coloured; its corners keep their size, whatever the size of the region.
local function shape(parent, layer, file, corner, color, sublevel)
  local t = parent:CreateTexture(nil, layer, nil, sublevel)
  t:SetTexture(MEDIA .. file .. ".tga")
  if corner then t:SetTextureSliceMargins(corner, corner, corner, corner) end
  t:SetVertexColor(K.color(color))
  return t
end

-- A panel: its fill and its 1 px border, both for the caller to recolour.
local function panel(f, radius, fill, edge)
  f.fill = shape(f, "BACKGROUND", "Fill" .. radius, radius, fill)
  f.fill:SetAllPoints()
  f.edge = shape(f, "BORDER", "Line" .. radius, radius, edge)
  f.edge:SetAllPoints()
end

-- The game's own coins, as high as the digits beside them: a digit is 0.707 of the font's size, a coin 14 of its 16 pixels.
local COINS = { gold = "Interface\\MoneyFrame\\UI-GoldIcon", silver = "Interface\\MoneyFrame\\UI-SilverIcon",
                copper = "Interface\\MoneyFrame\\UI-CopperIcon" }
local function coinOf(f, label, size)
  local t = f:CreateTexture(nil, "ARTWORK")
  t:SetSize(round(size * 0.808), round(size * 0.808))
  t:SetPoint("LEFT", label, "RIGHT", 5, 0)
  return t
end

-- ---------------------------------------------------------------- window

function K.Window(name)
  local f = CreateFrame("Frame", name, UIParent)
  f.kitKind, f.onMoved, f.x, f.y = "Window", false, 0, 0
  f:Hide()
  f:SetSize(WIDTH, HEIGHT)
  f:SetFrameStrata("HIGH")
  f:SetToplevel(true)
  f:SetClampedToScreen(true)
  f:EnableMouse(true)
  f:SetMovable(true)

  local back = shape(f, "BACKGROUND", "Fill8", 8, "window", -8)
  back:SetAllPoints()
  local top = shape(f, "BACKGROUND", "Top8", 8, "head", -7)
  top:SetPoint("TOPLEFT", 1, -1)
  top:SetPoint("TOPRIGHT", -1, -1)
  top:SetHeight(HEAD)
  local left = shape(f, "BACKGROUND", "Foot8", 8, "side", -7)
  left:SetPoint("TOPLEFT", 1, -1 - HEAD)
  left:SetPoint("BOTTOMLEFT", 1, 1)
  left:SetWidth(SIDE)
  local under = flat(f, "BORDER", "headEdge")
  under:SetPoint("TOPLEFT", 1, -HEAD)
  under:SetPoint("TOPRIGHT", -1, -HEAD)
  thin(under, "Height")
  local beside = flat(f, "BORDER", "sideEdge")
  beside:SetPoint("TOPLEFT", SIDE, -1 - HEAD)
  beside:SetPoint("BOTTOMLEFT", SIDE, 1)
  thin(beside, "Width")
  local edge = shape(f, "BORDER", "Line8", 8, "windowEdge", 1)
  edge:SetAllPoints()

  local head = CreateFrame("Frame", nil, f)
  head:SetPoint("TOPLEFT", 1, -1)
  head:SetPoint("TOPRIGHT", -1, -1)
  head:SetHeight(HEAD)
  head:EnableMouse(true)
  head:RegisterForDrag("LeftButton")
  local sign = head:CreateTexture(nil, "ARTWORK")
  sign:SetTexture(MEDIA .. "Sign.tga")
  sign:SetSize(28, 28)
  sign:SetPoint("LEFT", 14, 0)
  K.Label(head, 16, "light", "PriceHead", "mark"):SetPoint("LEFT", sign, "RIGHT", 10, 0)

  local close = CreateFrame("Button", nil, head)
  close:SetSize(40, 40)
  close:SetPoint("RIGHT", -6, 0)
  close.icon = shape(close, "ARTWORK", "Close", nil, "soft")
  close.icon:SetSize(16, 16)
  close.icon:SetPoint("CENTER")
  close:SetScript("OnEnter", function(self) self.icon:SetVertexColor(K.color("light")) end)
  close:SetScript("OnLeave", function(self) self.icon:SetVertexColor(K.color("soft")) end)
  close:SetScript("OnClick", function() f:Hide() end)
  f.close = close

  -- from the right: the character's gold, the age of the prices, the side and the game
  local gold = CreateFrame("Frame", nil, head)
  gold:SetSize(1, 28)
  gold:SetPoint("RIGHT", close, "LEFT", -10, 0)
  panel(gold, 4, "chip", "chipEdge")
  gold.text = K.Label(gold, 13, "white", "", "sum")
  gold.text:SetPoint("CENTER")
  gold:Hide()
  local prices = K.Label(head, 12, "soft")
  prices:SetPoint("RIGHT", gold, "LEFT", -14, 0)
  local dot = shape(head, "ARTWORK", "Dot", nil, "fresh")
  dot:SetSize(8, 8)
  dot:SetPoint("RIGHT", prices, "LEFT", -7, 0)
  dot:Hide()
  local place = K.Label(head, 12, "soft")
  place:SetPoint("RIGHT", dot, "LEFT", -14, 0)
  f.gold, f.pricesText, f.dot, f.placeText = gold, prices, dot, place

  function f:SetPlace(text) place:SetText(text or "") end
  function f:SetPrices(text, state)
    prices:SetText(text or "")
    dot:SetShown(state ~= nil)
    if state then dot:SetVertexColor(K.color(state)) end
  end
  function f:SetGold(copper)
    gold:SetShown(copper ~= nil)
    gold.text:SetText(K.money(copper, true, true))
    gold:SetWidth(math.ceil(gold.text:GetStringWidth()) + 22)
  end

  f.side = CreateFrame("Frame", nil, f)
  f.side:SetPoint("TOPLEFT", 1, -1 - HEAD)
  f.side:SetPoint("BOTTOMLEFT", 1, 1)
  f.side:SetWidth(SIDE)
  f.page = CreateFrame("Frame", nil, f)
  f.page:SetPoint("TOPLEFT", 1 + SIDE + 20, -1 - HEAD - 16)
  f.page:SetPoint("BOTTOMRIGHT", -21, 21)

  -- x and y are in the screen's units, so a place means the same at any scale; an anchor is in the window's own
  function f:Place(x, y)
    local scale, w, h = self:GetScale(), UIParent:GetSize()
    local roomX, roomY = math.max(0, (w - WIDTH * scale) / 2), math.max(0, (h - HEIGHT * scale) / 2)
    self.x = math.max(-roomX, math.min(roomX, tonumber(x) or 0))
    self.y = math.max(-roomY, math.min(roomY, tonumber(y) or 0))
    self:ClearAllPoints()
    self:SetPoint("CENTER", UIParent, "CENTER", self.x / scale, self.y / scale)
  end
  function f:Fit()
    local w, h = UIParent:GetSize()
    -- whole on a usual screen, never over nine tenths of a small one; on a large one it grows with it, letters and all
    local fits, grown = math.min(1, 0.9 * w / WIDTH, 0.9 * h / HEIGHT), math.min(1.35, 0.66 * w / WIDTH, 0.72 * h / HEIGHT)
    self:SetScale(math.max(fits, grown))
    self:Place(self.x, self.y)
  end
  function f:Toggle() self:SetShown(not self:IsShown()) end

  local function stop()
    f:StopMovingOrSizing()
    f:SetUserPlaced(false)                                 -- the place is ours to remember, not the client's
    local scale, cx, cy = f:GetScale(), f:GetCenter()
    local sx, sy = UIParent:GetCenter()
    f:Place(round(cx * scale - sx), round(cy * scale - sy))
    if f.onMoved then f.onMoved(f.x, f.y) end
  end
  local moving = false
  head:SetScript("OnDragStart", function()
    moving = true
    f:StartMoving()
  end)
  head:SetScript("OnDragStop", function()
    if moving then
      moving = false
      ns.safe(stop)
    end
  end)
  f.head = head
  f:SetScript("OnShow", function(self) self:Fit() end)
  f:SetScript("OnHide", function() head:GetScript("OnDragStop")(head) end)      -- Escape while it is dragged
  f:Fit()
  return f
end

-- ---------------------------------------------------------------- menu

local NAV_ROW = 30

function K.Nav(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.onSelect, f.selected, f.rows = "Nav", false, false, {}
  f:SetAllPoints(parent)
  local scroll = CreateFrame("ScrollFrame", nil, f)                    -- a long menu scrolls, the bottom rows stay
  local list = CreateFrame("Frame", nil, scroll)
  list:SetSize(SIDE - 8, 1)
  scroll:SetScrollChild(list)
  scroll:EnableMouseWheel(true)
  scroll:SetScript("OnMouseWheel", function(self, delta)
    local range = math.max(0, list:GetHeight() - self:GetHeight())
    self:SetVerticalScroll(math.max(0, math.min(range, self:GetVerticalScroll() - delta * NAV_ROW)))
  end)
  f.scroll, f.list = scroll, list

  local function paint(row)
    local on = row.id == f.selected
    row.back:SetShown(on)
    row.mark:SetShown(on)
    row.label:SetTextColor(K.color(on and "gold" or row.over and "light" or "menu"))
  end
  local function make()
    local row = CreateFrame("Button", nil, list)
    row:SetSize(SIDE - 8, NAV_ROW)
    row.over = false
    row.back = flat(row, "BACKGROUND", "nav")
    row.back:SetAllPoints()
    row.mark = flat(row, "BORDER", "navMark")
    row.mark:SetPoint("TOPLEFT")
    row.mark:SetPoint("BOTTOMLEFT")
    row.mark:SetWidth(3)
    row.label = K.Label(row, 13, "menu")
    row.label:SetPoint("LEFT", 16, 0)
    row.label:SetPoint("RIGHT", -4, 0)
    row:SetScript("OnEnter", function(self) self.over = true; paint(self) end)
    row:SetScript("OnLeave", function(self) self.over = false; paint(self) end)
    row:SetScript("OnClick", function(self)
      f:Select(self.id)
      if f.onSelect then f.onSelect(self.id) end
    end)
    return row
  end

  function f:SetItems(items)
    local above, below = 0, 0
    for i, item in ipairs(items) do
      local row = self.rows[i] or make()
      self.rows[i], row.id = row, item.id
      row.label:SetText(item.label)
      row:ClearAllPoints()
      if item.bottom then below = below + 1 else above = above + 1 end
      row:SetParent(item.bottom and self or list)
      if not item.bottom then row:SetPoint("TOPLEFT", 0, -(above - 1) * NAV_ROW) end
      row:Show()
    end
    local left = below
    for i, item in ipairs(items) do
      if item.bottom then
        left = left - 1
        self.rows[i]:SetPoint("BOTTOMLEFT", 0, 12 + left * NAV_ROW)
      end
    end
    for i = #items + 1, #self.rows do self.rows[i]:Hide() end
    list:SetHeight(math.max(1, above * NAV_ROW))
    scroll:ClearAllPoints()
    scroll:SetPoint("TOPLEFT", 0, -14)
    scroll:SetPoint("BOTTOMRIGHT", 0, 12 + below * NAV_ROW)
    scroll:SetVerticalScroll(0)
    self:Select(self.selected)
  end
  function f:Select(id)
    self.selected = id
    for _, row in ipairs(self.rows) do paint(row) end
  end
  return f
end

-- ---------------------------------------------------------------- cards

function K.Card(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind = "Card"
  panel(f, 8, "card", "cardEdge")
  return f
end

function K.Counter(parent, caption)
  local f = K.Card(parent)
  f.kitKind = "Counter"
  f:SetHeight(88)
  f.caption = K.Label(f, 12, "soft", caption)
  f.caption:SetPoint("LEFT", f, "TOPLEFT", 15, -19)
  f.value = K.Label(f, 20, "gold", "", "sum")
  f.value:SetPoint("LEFT", f, "TOPLEFT", 15, -42)
  f.coin = coinOf(f, f.value, 20)
  f.icon = f:CreateTexture(nil, "ARTWORK")
  f.icon:SetSize(16, 16)
  f.icon:SetPoint("LEFT", f, "TOPLEFT", 15, -64)
  f.note = K.Label(f, 12, "muted")
  function f:Set(d)
    self.value:SetText(d.value or DASH)
    self.value:SetTextColor(K.color(d.value and (d.color or "gold") or "muted"))
    self.coin:SetShown(d.value ~= nil and d.coin ~= nil)
    if d.coin then self.coin:SetTexture(COINS[d.coin]) end
    self.icon:SetShown(d.icon ~= nil)
    if d.icon then self.icon:SetTexture(d.icon) end
    self.note:SetText(d.note or "")
    self.note:SetTextColor(K.color(d.quality and "quality" or "muted", d.quality))
    self.note:ClearAllPoints()
    self.note:SetPoint("LEFT", self, "TOPLEFT", d.icon and 37 or 15, -64)
    self.note:SetPoint("RIGHT", self, "TOPRIGHT", -6, -64)
  end
  f:Set({})
  return f
end

-- A large sum with its coin, over the chart.
function K.Sum(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind = "Sum"
  f:SetSize(1, 34)
  f.value = K.Label(f, 26, "gold", "", "sum")
  f.value:SetPoint("LEFT")
  f.coin = coinOf(f, f.value, 26)
  function f:Set(text, coin)
    self.value:SetText(text)
    self.coin:SetTexture(COINS[coin or "gold"])
  end
  return f
end

-- ---------------------------------------------------------------- choice

function K.Choice(parent, items, height)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.onSelect, f.selected, f.buttons = "Choice", false, false, {}
  local x = 0
  local function paint(b)
    local on = b.id == f.selected
    b.fill:SetVertexColor(K.color(on and "chosen" or "choice"))
    b.edge:SetVertexColor(K.color(on and "chosenEdge" or b.over and "hoverEdge" or "choiceEdge"))
    b.label:SetTextColor(K.color(on and "light" or "option"))
  end
  for i, item in ipairs(items) do
    local b = CreateFrame("Button", nil, f)
    b.id, b.over = item.id, false
    panel(b, 5, "choice", "choiceEdge")
    b.label = K.Label(b, 13, "option", item.label)
    b.label:SetPoint("CENTER")
    b:SetSize(math.ceil(b.label:GetStringWidth()) + 26, height or 30)
    b:SetPoint("LEFT", x, 0)
    x = x + b:GetWidth() + 6
    b:SetScript("OnEnter", function(self) self.over = true; paint(self) end)
    b:SetScript("OnLeave", function(self) self.over = false; paint(self) end)
    b:SetScript("OnClick", function(self)
      f:Select(self.id)
      if f.onSelect then f.onSelect(self.id) end
    end)
    f.buttons[i] = b
  end
  f:SetSize(math.max(1, x - 6), height or 30)
  function f:Select(id)
    self.selected = id
    for _, b in ipairs(self.buttons) do paint(b) end
  end
  return f
end

-- ---------------------------------------------------------------- bars

-- inside the element: the values left of the plot, half a line above it, the days under it
-- the widest place of a day and the widest bar in it
local AXIS, ABOVE, UNDER, WIDEST, BAR = 48, 14, 22, 104, 28

function K.Bars(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.data, f.bars, f.lines, f.over = "Bars", false, {}, {}, false
  local plot = CreateFrame("Frame", nil, f)
  plot:SetPoint("TOPLEFT", AXIS, -ABOVE)
  plot:SetPoint("BOTTOMRIGHT", 0, UNDER)
  f.plot = plot
  f.first, f.middle, f.last = K.Label(f, 11, "muted"), K.Label(f, 11, "muted"), K.Label(f, 11, "muted")
  f.message = K.Label(plot, 13, "option")
  f.cursor = flat(plot, "BORDER", "cursor")
  thin(f.cursor, "Width")
  f.cursor:Hide()

  local card = CreateFrame("Frame", nil, plot)
  card:SetFrameLevel(plot:GetFrameLevel() + 20)
  panel(card, 6, "tip", "windowEdge")
  card.title = K.Label(card, 12, "soft")
  card.title:SetPoint("LEFT", card, "TOPLEFT", 13, -17)
  card.text = K.Label(card, 15, "gold", "", "sum")
  card.text:SetPoint("LEFT", card, "TOPLEFT", 13, -36)
  card.note = K.Label(card, 12, "muted")
  card.note:SetPoint("LEFT", card, "TOPLEFT", 13, -55)
  card:Hide()
  f.card = card

  local function leave()
    if f.over then f.over.fill:SetVertexColor(K.color("bronze")) end
    f.over = false
    f.cursor:Hide()
    card:Hide()
  end
  local function enter(bar)
    leave()
    local d, width, height = bar.data, plot:GetWidth(), plot:GetHeight()
    f.over = bar
    bar.fill:SetVertexColor(K.color("bright"))
    f.cursor:ClearAllPoints()
    f.cursor:SetPoint("TOP", plot, "TOPLEFT", bar.center, 0)
    f.cursor:SetPoint("BOTTOM", plot, "BOTTOMLEFT", bar.center, 0)
    f.cursor:Show()
    card.title:SetText(d.title or "")
    card.text:SetText(d.text or "")
    card.note:SetText(d.note or "")
    card.note:SetTextColor(K.color(d.color or "muted"))
    local wide = math.max(card.title:GetStringWidth(), card.text:GetStringWidth(), card.note:GetStringWidth())
    card:SetSize(math.max(150, math.ceil(wide) + 26), d.note and 72 or 53)
    card:ClearAllPoints()
    if bar.center + 14 + card:GetWidth() > width then
      card:SetPoint("TOPRIGHT", plot, "TOPLEFT", bar.center - 14, -round(0.26 * height))
    else card:SetPoint("TOPLEFT", plot, "TOPLEFT", bar.center + 14, -round(0.26 * height)) end
    card:Show()
  end

  local function makeBar()
    local bar = CreateFrame("Frame", nil, plot)             -- the whole height answers the mouse, not only the fill
    bar.fill = bar:CreateTexture(nil, "ARTWORK")
    bar:EnableMouse(true)
    bar:SetScript("OnEnter", function(self) ns.safe(enter, self) end)
    bar:SetScript("OnLeave", leave)
    return bar
  end

  local function draw()
    local hovered = f.over and f.over.index            -- fresh numbers under a still mouse: its card stays
    leave()
    local d, width, height = f.data or {}, plot:GetWidth(), plot:GetHeight()
    local bars, lines, max = d.bars or {}, d.lines or {}, d.max or 0
    if width <= 0 or height <= 0 or max <= 0 then bars, lines = {}, {} end
    for i, l in ipairs(lines) do
      local line = f.lines[i]
      if not line then
        line = { rule = flat(plot, "BACKGROUND", "line"), label = K.Label(f, 11, "muted", "", "table") }
        thin(line.rule, "Height")
        f.lines[i] = line
      end
      local y = round(l.value / max * height)
      line.rule:ClearAllPoints()
      line.rule:SetPoint("BOTTOMLEFT", 0, y)
      line.rule:SetPoint("BOTTOMRIGHT", 0, y)
      line.label:ClearAllPoints()
      line.label:SetPoint("RIGHT", plot, "BOTTOMLEFT", -10, y)
      line.label:SetText(l.label)
      line.rule:Show()
      line.label:Show()
    end
    for i = #lines + 1, #f.lines do
      f.lines[i].rule:Hide()
      f.lines[i].label:Hide()
    end
    -- few days: each has a wide place that answers the mouse, with its bar in the middle; one day stands at the axis
    local step = #bars == 1 and BAR + 2 or math.min(WIDEST, width / math.max(1, #bars))
    for i, b in ipairs(bars) do
      local bar = f.bars[i] or makeBar()
      f.bars[i], bar.data, bar.index = bar, b, i
      local from, to = round((i - 1) * step), round(i * step)          -- whole pixels: every gap is 2
      bar.center = (from + to) / 2
      bar:ClearAllPoints()
      bar:SetPoint("BOTTOMLEFT", from, 0)
      bar:SetSize(to - from, height)
      local w, h = math.max(1, math.min(BAR, to - from - 2)), math.min(height, round(b.value / max * height))
      if b.value > 0 then h = math.max(1, h) end
      bar.fill:SetTexture(MEDIA .. (w > 8 and h > 4 and "Bar" or "Block") .. ".tga")
      if w > 8 and h > 4 then bar.fill:SetTextureSliceMargins(4, 4, 4, 0) else bar.fill:ClearTextureSlice() end
      bar.fill:SetVertexColor(K.color("bronze"))
      bar.fill:ClearAllPoints()
      bar.fill:SetPoint("BOTTOMLEFT", math.floor((to - from - w) / 2), 0)
      bar.fill:SetSize(w, math.max(1, h))
      bar.fill:SetShown(h > 0)
      bar:Show()
    end
    for i = #bars + 1, #f.bars do f.bars[i]:Hide() end
    for _, side in ipairs({ "first", "middle", "last" }) do f[side]:SetText(d[side] or "") end
    local across = round(#bars * step)                                -- a few bars end before the plot does: the days too
    f.middle:ClearAllPoints()
    f.first:ClearAllPoints()
    f.last:ClearAllPoints()
    if #bars > 0 and step > 2 * BAR then                                            -- bars far apart: each day right under its own
      f.first:SetPoint("CENTER", plot, "BOTTOMLEFT", f.bars[1].center, -14)
      f.middle:SetPoint("CENTER", plot, "BOTTOMLEFT", f.bars[math.floor(#bars / 2) + 1].center, -14)
      f.last:SetPoint("CENTER", plot, "BOTTOMLEFT", f.bars[#bars].center, -14)
    else
      f.first:SetPoint("LEFT", plot, "BOTTOMLEFT", 0, -14)
      f.middle:SetPoint("CENTER", plot, "BOTTOMLEFT", round(across / 2), -14)
      f.last:SetPoint("RIGHT", plot, "BOTTOMLEFT", across, -14)
    end
    f.message:SetText(d.message or "")
    f.message:ClearAllPoints()
    f.message:SetPoint("LEFT", plot, "BOTTOMLEFT", round(#bars * step) + 26, 31)
    if hovered and bars[hovered] and f.bars[hovered]:IsMouseOver() then enter(f.bars[hovered]) end
  end

  function f:SetData(d)
    self.data = d or false
    draw()
  end
  plot:SetScript("OnSizeChanged", function() if f.data then ns.safe(draw) end end)
  return f
end

-- ---------------------------------------------------------------- building a screen

function K.BuildOnce(build)
  local built, last                                     -- the screen; the last error this builder printed
  return function()
    if built then return built end
    local made = {}
    local function track(f) made[#made + 1] = f; return f end
    local ok, res = pcall(build, track)
    if ok and res then
      built = res
      return built
    end
    for _, f in ipairs(made) do                          -- nothing half-built stays on the screen
      pcall(f.Hide, f)
      pcall(f.ClearAllPoints, f)
    end
    -- its own chat line, not ns.safe (that one shows only the first error of the session)
    local msg = ok and "the screen was not built" or tostring(res)
    print("|cffff8844PriceHead|r: " .. (msg == last and ns.L.ui.stillFailing or msg))
    last = msg
    return nil
  end
end
