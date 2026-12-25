-- PriceHead: the UI kit (docs/ui-kit.md). Our own dark style: every screen is composed of these elements and never
-- styles a frame by hand. Sizes and colours are those of the approved mock-up. A constructor returns a frame with a few
-- methods added and .kitKind set to its name; the texts are the caller's. A callback is a field the caller sets.
--
--   K.color(name[, quality]) -> r, g, b   a name of COLORS below, or "quality" with an item's quality
--   K.font(size[, weight]) -> font object   weight "regular" | "medium"; for numbers alone "sum" (large) and "table"
--                                         (digits of one width, for a column); "mark": only the letters of "PriceHead"
--   K.money(copper[, letters[, short]]) -> text      the two highest units, the lower one padded: 49g 00s, 8s 00c, 45c; "" for
--                                         nil. letters: g, s and c in their colours
--   K.purse(copper) -> text               every coin as the bags show them, the letters in their colours: 1,284g 0s 60c; "" for nil.
--                                         On Retail (K.COPPER false) neither of the two has copper: 17s, and money says <1s
--   K.count(n) -> "12,345"
--   K.Hint(host, anchor, text)            a small card with one line over the right end of `anchor`; host: the frame it is drawn
--                                         on, one card for each. No text: it goes
--   K.Label(parent, size, color[, text, weight]) -> font string, one line, aligned left
--   K.Window(name, hint)                  1300 x 752, hidden, movable by its header; name: the global one, for Escape.
--                                         :Toggle() :Place(x, y) (its centre from the screen's centre; nil: the middle)
--                                         :Fit() (the scale for this screen; runs on every show) :SetPlace(who, where)
--                                         :SetPrices(text, "fresh" | "old" | nil) :SetGold(copper)
--                                         .side (the menu's place) .page (a page's place, 1078 x 666) .close
--                                         .grip, the corner that scales it whole, its top left staying where it is; `hint` is
--                                         said over it. :SetOwnScale(scale) the player's own size (nil: the screen's);
--                                         .onSized(scale) after a drag, .onSized(nil) after a double-click
--   K.Nav(parent)                         fills parent. :SetItems({ { id =, label =, group = name, bottom = true } ... }): the
--                                         rows of a group come together; the names show when there are two groups. :Select(id)
--                                         (marks it, no callback); a click selects and calls .onSelect(id)
--   K.Card(parent)                        a dark panel with a thin border; the caller places and sizes it
--   K.Counter(parent, caption)            a card 82 high. :Set{ value = text (nil: a grey dash), color = (gold), coin =
--                                         "gold" | "silver" | "copper", low = the smaller unit as text, with its own coin, note = text, icon = texture, quality = }
--                                         .onTip(anchor, on): the mouse is over the icon and its note, or no more
--   K.Sum(parent)                         the large sum over a chart. :Set(text[, coin[, low]])
--   K.Rows(parent, width)                 a few names with a sum at the right edge, 18 high each. :Set({ { label =, text =, coin =, low = } ... })
--   K.Choice(parent, { { id =, label = } ... }[, height[, gap]])   buttons side by side, 30 high. :Select(id) :Offer(id, yes); a click selects
--                                         and calls .onSelect(id)
--   K.Tabs(parent, { { id =, label = } ... })   words in a row over a thin line, 35 high; the chosen one is white over a bronze
--                                         line. :SetSum(id, text) (the grey text beside its word, gold when chosen) :Select(id)
--                                         :Offer(id, yes); a click selects and calls .onSelect(id)
--   K.Rule(parent)                        a thin line along the top of a row
--   K.Button(parent, text)                a quiet button 30 high; .onClick()
--   K.Switch(parent)                      on or off, 38 x 22. :Set(on); a click changes it and calls .onChange(on)
--   K.Check(parent, text)                 a line 28 high with its box at the right edge, all of it answers. :Set(on)
--                                         :Allow(yes); .onChange(on)
--   K.Number(parent, letter)              a field of up to 4 digits before "g" or "s". :Set(n) (not while it is typed in)
--                                         :Allow(yes); .onChange(n), .onLeave(); K.Choice has :Allow(yes) too
--   K.Search(parent, hint)                a field with a glass and a cross; .onChange(text) :Clear() (calls nothing)
--   K.Sample(parent, "chat" | "tooltip", width)  what the game will show, in the game's own letters and tooltip frame.
--                                         :Set({ { left[, right[, { r, g, b }[, { r, g, b } of the right one]]] } ... });
--                                         a tooltip also has :SetIcon(texture, r, g, b), its item in a bag slot
--   K.Table(parent, { { id =, label =, share =, right = true, color =, money = true } ... })   a card with a head, rows 34 high and
--                                         a foot. The first column has the icons. :SetRows(count, get) (get(i) -> { icon =,
--                                         quality =, [1] = text, [2] = text or { text, color } ..., tip = true, hints = { [column]
--                                         = text } }, asked for what is seen alone). tip: .onTip(anchor, i) while the mouse is over
--                                         the icon and the name, .onTip(anchor, nil) after; hints: a line over that value
--                                         :SetSort(id, down) (marks it); a click on a head calls .onSort(id); :Top()
--                                         :SetFoot(text[, label, sum, color]) :SetMessage(text) (in place of the rows)
--   K.Bars(parent)                        :SetData{ max =, bars = { { value =, title =, text =, coin =, note =, color = } ... },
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
local WIDTH, HEIGHT, HEAD, SIDE = 1300, 752, 54, 188
local LEAST, MOST = 0.7, 1.5                           -- how far the player may scale it, and never over nine tenths of the screen
local MINUS, DASH = "\226\136\146", "\226\128\148"

local function round(v) return math.floor(v + 0.5) end

-- ---------------------------------------------------------------- colours

local COLORS = {
  window = "0a0a0a", windowEdge = "2c2926", head = "080808", headEdge = "262626", side = "060606", sideEdge = "222222",
  card = "111111", cardEdge = "272727", tip = "1b1b1b",
  pill = "171717", pillFresh = "0f2a1f", pillOld = "33240f",
  choice = "171717", choiceEdge = "2b2b2b", hoverEdge = "6b5136", chosen = "33240f", chosenEdge = "c98a3a", chosenText = "f3b661",
  nav = "251a0c", over = "251a0c", stripe = "161616", rule = "2a2a2a", foot = "0c0c0c", iconEdge = "4a4a4a", thumb = "4a4a4a",
  field = "0f0f0f", fieldEdge = "333333", focusEdge = "c98a3a", sample = "101010", off = "3a3a3a", tick = "111111", offText = "a2a2a2",
  chat = "050505", gameTip = "0a0b1c", gameTipEdge = "5d5d68", button = "c9c9c9", pays = "e8be8f",
  line = "222222", cursor = "5a5a5a",
  white = "ffffff", text = "e5e5e5", soft = "a2a2a2", muted = "949494", faint = "8b8b8b", option = "dcdcdc", say = "cfcfcf",
  light = "f2d9bd", bronze = "dc9d45", bright = "f6c47c", gold = "eda94b",
  plus = "34d399", minus = "e58d84", fresh = "43d39e", old = "f3b661",
  g = "eda94b", s = "aeb6c0", c = "d48a5c",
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
    local name, file = "PriceHeadFont_" .. key:gsub("%.", "_"), MEDIA .. FILES[weight]     -- the game wants a global name for a font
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

K.count = thousands
K.COPPER = WOW_PROJECT_ID == 18                         -- Retail shows no copper (owner, 25 Dec 2026)

function K.money(copper, letters, short)
  copper = tonumber(copper)
  if not copper then return "" end
  local n = round(math.abs(copper))
  local function unit(letter) return letters and "|cff" .. COLORS[letter] .. letter .. "|r" or letter end
  local function lower(v, letter) return short and v == 0 and "" or (" %02d"):format(v) .. unit(letter) end
  local text
  if n >= 10000 then text = thousands(math.floor(n / 10000)) .. unit("g") .. lower(math.floor(n / 100) % 100, "s")
  elseif not K.COPPER then text = (n > 0 and n < 100 and "<1" or math.floor(n / 100)) .. unit("s")
  elseif n >= 100 then text = math.floor(n / 100) .. unit("s") .. lower(n % 100, "c")
  else text = n .. unit("c") end
  return (copper < 0 and n > 0 and MINUS or "") .. text
end

function K.purse(copper)
  copper = tonumber(copper)
  if not copper then return "" end
  local n, text = round(math.abs(copper)), {}
  local least = K.COPPER and 1 or 100
  for _, unit in ipairs({ { 10000, "g" }, { 100, "s" }, { 1, "c" } }) do
    if unit[1] >= least and (n >= unit[1] or #text > 0 or unit[1] == least) then
      text[#text + 1] = thousands(math.floor(n / unit[1])) .. "|cff" .. COLORS[unit[2]] .. unit[2] .. "|r"
      n = n % unit[1]
    end
  end
  return (copper < 0 and MINUS or "") .. table.concat(text, " ")
end

-- ---------------------------------------------------------------- shapes

local function flat(parent, layer, color, sublevel)
  local t = parent:CreateTexture(nil, layer, nil, sublevel)
  t:SetColorTexture(K.color(color))
  return t
end

-- A line one unit thick, but never thinner than a pixel of the screen: a small scale would drop it.
local thins = {}                                       -- line -> its side
local function thin(t, side)
  thins[t] = side
  local set = PixelUtil and PixelUtil["Set" .. side]
  if set then set(t, 1, 1) else t["Set" .. side](t, 1) end
end
-- A pixel is another part of a unit at another scale.
local function rescale(f, scale)
  f:SetScale(scale)
  for t, side in pairs(thins) do thin(t, side) end
end

-- A line along the top of a row.
function K.Rule(parent)
  local t = flat(parent, "BORDER", "line")
  t:SetPoint("TOPLEFT")
  t:SetPoint("TOPRIGHT")
  thin(t, "Height")
  return t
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

-- The game's own coins, about as high as the digits beside them.
local COINS = { gold = "Interface\\MoneyFrame\\UI-GoldIcon", silver = "Interface\\MoneyFrame\\UI-SilverIcon",
                copper = "Interface\\MoneyFrame\\UI-CopperIcon" }
local function coinOf(f, label, size)
  local t = f:CreateTexture(nil, "ARTWORK")
  t:SetSize(round(size * 0.86), round(size * 0.86))
  t:SetPoint("LEFT", label, "RIGHT", 3, 0)
  return t
end

-- The smaller unit after a sum and its coin: 20 (gold) 9 (silver). :Set(coin of the sum, text or nil) -> how much wider it makes it
local function lowOf(f, coin, size, color, weight)
  local label = K.Label(f, size, color, "", weight)
  label:SetPoint("LEFT", coin, "RIGHT", round(size * 0.3), 0)
  local low = { label = label, coin = coinOf(f, label, size) }
  function low:Set(of, text)
    self.label:SetText(text or "")
    self.label:SetShown(text ~= nil)
    self.coin:SetShown(text ~= nil)
    if not text then return 0 end
    self.coin:SetTexture(COINS[of == "gold" and "silver" or "copper"])
    return round(size * 0.3) + self.label:GetStringWidth() + 3 + round(size * 0.86)
  end
  return low
end

local cards = {}                                       -- host -> its card
function K.Hint(host, anchor, text)
  local f = cards[host]
  if not text then
    if f then f:Hide() end
    return
  end
  if not f then
    f = CreateFrame("Frame", nil, host)
    cards[host] = f
    f:SetFrameLevel(host:GetFrameLevel() + 60)
    panel(f, 6, "tip", "windowEdge")
    f.label = K.Label(f, 13, "text")
    f.label:SetPoint("CENTER")
  end
  f.label:SetText(text)
  f:SetSize(math.ceil(f.label:GetStringWidth()) + 24, 30)
  f:ClearAllPoints()
  f:SetPoint("BOTTOMRIGHT", anchor, "TOPRIGHT", 0, 3)
  f:Show()
end

-- ---------------------------------------------------------------- window

function K.Window(name, hint)
  local f = CreateFrame("Frame", name, UIParent)
  f.kitKind, f.onSized, f.own, f.x, f.y = "Window", false, false, 0, 0
  f:Hide()
  f:SetSize(WIDTH, HEIGHT)
  f:SetFrameStrata("HIGH")
  f:SetToplevel(true)
  f:SetClampedToScreen(true)
  f:EnableMouse(true)
  f:SetMovable(true)

  local back = shape(f, "BACKGROUND", "Fill10", 10, "window", -8)
  back:SetAllPoints()
  local top = shape(f, "BACKGROUND", "Top10", 10, "head", -7)
  top:SetPoint("TOPLEFT", 1, -1)
  top:SetPoint("TOPRIGHT", -1, -1)
  top:SetHeight(HEAD)
  local left = shape(f, "BACKGROUND", "Foot10", 10, "side", -7)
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
  local edge = shape(f, "BORDER", "Line10", 10, "windowEdge", 1)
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
  local mark = K.Label(head, 17, "light", "PriceHead", "mark")
  mark:SetPoint("LEFT", sign, "RIGHT", 10, 0)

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

  -- the pills, from the right: the character's gold, the age of the prices, the realm (Retail), the character
  local function pill(right, gap, weight)
    local b = CreateFrame("Frame", nil, head)
    b:SetSize(1, 26)
    b:SetPoint("RIGHT", right, "LEFT", -gap, 0)
    b.fill = shape(b, "BACKGROUND", "Fill13", 13, "pill")
    b.fill:SetAllPoints()
    b.label = K.Label(b, 12.5, "soft", "", weight)
    b.label:SetPoint("CENTER")
    -- an empty one takes no place: the next stands where it would
    function b:Set(text)
      self.label:SetText(text or "")
      self.fill:SetShown((text or "") ~= "")
      self:SetWidth((text or "") ~= "" and math.ceil(self.label:GetStringWidth()) + 26 or 1)
    end
    b:Set()
    return b
  end
  f.gold = pill(close, 14, "table")
  f.gold.label:SetTextColor(K.color("white"))
  f.prices = pill(f.gold, 8)
  f.where = pill(f.prices, 8)
  f.who = pill(f.where, 8)

  -- The surname loses its end, never the first name or the side, when the pills would reach the name of the addon
  local whoOf, surname
  local function fit()
    if not whoOf then return end
    local room = WIDTH - 2 - 46 - 14 - f.gold:GetWidth() - 8 - f.prices:GetWidth() - 8 - (14 + 28 + 10 + mark:GetStringWidth() + 16)
    if f.where:GetWidth() > 1 then room = room - f.where:GetWidth() - 8 end
    local left = surname
    f.who:Set(whoOf(left))
    while left and f.who:GetWidth() > room do
      left = left:gsub("[%z\1-\127\194-\244][\128-\191]*$", "")      -- a letter, not a byte
      if left == "" then return end
      f.who:Set(whoOf(left .. "\226\128\166"))
    end
  end
  -- who(surname) -> the text of the pill
  function f:SetPlace(who, where, last)
    whoOf, surname = who, last
    self.where:Set(where)
    fit()
    self.who:ClearAllPoints()                            -- no realm to name: no gap where it would stand
    self.who:SetPoint("RIGHT", (where or "") ~= "" and self.where or self.prices, "LEFT", -8, 0)
  end
  function f:SetPrices(text, state)
    self.prices:Set(text)
    self.prices.fill:SetVertexColor(K.color(state == "fresh" and "pillFresh" or state == "old" and "pillOld" or "pill"))
    self.prices.label:SetTextColor(K.color(state or "soft"))
    fit()
  end
  function f:SetGold(copper) self.gold:Set(K.purse(copper)); fit() end

  f.side = CreateFrame("Frame", nil, f)
  f.side:SetPoint("TOPLEFT", 1, -1 - HEAD)
  f.side:SetPoint("BOTTOMLEFT", 1, 1)
  f.side:SetWidth(SIDE)
  f.page = CreateFrame("Frame", nil, f)
  f.page:SetPoint("TOPLEFT", 1 + SIDE + 16, -1 - HEAD - 14)
  f.page:SetPoint("BOTTOMRIGHT", -17, 17)

  -- x and y are in the screen's units, so a place means the same at any scale; an anchor is in the window's own
  function f:Place(x, y)
    local scale, w, h = self:GetScale(), UIParent:GetSize()
    local roomX, roomY = math.max(0, (w - WIDTH * scale) / 2), math.max(0, (h - HEIGHT * scale) / 2)
    self.x = math.max(-roomX, math.min(roomX, tonumber(x) or 0))
    self.y = math.max(-roomY, math.min(roomY, tonumber(y) or 0))
    self:ClearAllPoints()
    self:SetPoint("CENTER", UIParent, "CENTER", self.x / scale, self.y / scale)
  end
  local function limits()
    local w, h = UIParent:GetSize()
    local most = math.min(MOST, 0.9 * w / WIDTH, 0.9 * h / HEIGHT)
    return math.min(LEAST, most), most
  end
  function f:Fit()
    local w, h = UIParent:GetSize()
    if self.own then                                       -- the player's choice stays what it is, however small the screen
      local least, most = limits()
      rescale(self, math.max(least, math.min(most, self.own)))
      return self:Place(self.x, self.y)
    end
    -- whole on a usual screen, never over nine tenths of a small one; on a large one it grows with it, letters and all
    local fits, grown = math.min(1, 0.9 * w / WIDTH, 0.9 * h / HEIGHT), math.min(1.35, 0.66 * w / WIDTH, 0.72 * h / HEIGHT)
    rescale(self, math.max(fits, grown))
    self:Place(self.x, self.y)
  end
  function f:SetOwnScale(scale)
    self.own = type(scale) == "number" and scale > 0 and scale or false
    self:Fit()
  end
  function f:Toggle() self:SetShown(not self:IsShown()) end

  local function stop()
    f:StopMovingOrSizing()
    f:SetUserPlaced(false)                                 -- the client is not to remember the place
    local scale, cx, cy = f:GetScale(), f:GetCenter()
    local sx, sy = UIParent:GetCenter()
    f:Place(round(cx * scale - sx), round(cy * scale - sy))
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

  -- the corner: in the free margin right of the page and under it
  local grip = CreateFrame("Button", nil, f)
  grip:SetSize(17, 17)
  grip:SetPoint("BOTTOMRIGHT")
  grip:SetFrameLevel(f:GetFrameLevel() + 20)
  grip.icon = shape(grip, "ARTWORK", "Grip", nil, "thumb")
  grip.icon:SetSize(10, 10)
  grip.icon:SetPoint("BOTTOMRIGHT", -5, 5)
  f.grip = grip
  local over, held = false, nil
  local function look()
    grip.icon:SetVertexColor(K.color((over or held) and "bronze" or "thumb"))
    K.Hint(f, grip, over and not held and hint or nil)
  end
  local function mouse()
    local x, y = GetCursorPosition()
    local scale = UIParent:GetEffectiveScale()
    return x / scale, y / scale
  end
  -- the left and the top edge, in the screen's units; the window at a scale with these edges
  local function edges()
    local scale, w, h = f:GetScale(), UIParent:GetSize()
    return w / 2 + f.x - WIDTH * scale / 2, h / 2 + f.y + HEIGHT * scale / 2
  end
  local function scaled(scale, x, y)
    local w, h = UIParent:GetSize()
    rescale(f, scale)
    f:Place(x + WIDTH * scale / 2 - w / 2, y - HEIGHT * scale / 2 - h / 2)
  end
  local function pull()
    local x, y = mouse()
    local w = UIParent:GetSize()
    local least, most = limits()
    most = math.max(least, math.min(most, (w - held.left) / WIDTH, held.top / HEIGHT))      -- its top left stays, so it ends at the screen's edge
    local by = ((x - held.x) / WIDTH - (y - held.y) / HEIGHT) / 2
    if math.abs(by) < 0.004 and not held.moved then return end                              -- a click is no drag
    held.moved = true
    -- by hundredths: each new size makes the game draw every letter anew
    local to = math.max(least, math.min(most, round((held.scale + by) * 100) / 100))
    if to == held.now then return end
    held.now = to
    scaled(to, held.left, held.top)
  end
  local function drop()
    local was = held
    held = nil
    grip:SetScript("OnUpdate", nil)
    look()
    if was and was.moved then
      f.own = f:GetScale()
      if f.onSized then f.onSized(f.own) end
    end
  end
  grip:SetScript("OnEnter", function() over = true; look() end)
  grip:SetScript("OnLeave", function() over = false; look() end)
  grip:SetScript("OnMouseDown", function(_, button)
    if button and button ~= "LeftButton" then return end
    local x, y = mouse()
    local left, top = edges()
    held = { x = x, y = y, left = left, top = top, scale = f:GetScale(), moved = false }
    grip:SetScript("OnUpdate", function() ns.safe(pull) end)
    look()
  end)
  grip:SetScript("OnMouseUp", function() ns.safe(drop) end)
  grip:SetScript("OnDoubleClick", function()
    ns.safe(drop)
    local left, top = edges()
    f:SetOwnScale(nil)
    scaled(f:GetScale(), left, top)
    if f.onSized then f.onSized(nil) end
  end)

  f:SetScript("OnShow", function(self) self:Fit() end)
  f:SetScript("OnHide", function()                         -- Escape while it is dragged or scaled
    head:GetScript("OnDragStop")(head)
    over = false
    ns.safe(drop)
  end)
  f:Fit()
  return f
end

-- ---------------------------------------------------------------- menu

local NAV_ROW, NAV_HEAD, NAV_GAP, NAV_PAD = 28, 20, 16, 10     -- a row, a group's name, the space before a group, the ends

function K.Nav(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.onSelect, f.selected, f.rows, f.heads = "Nav", false, false, {}, {}
  f:SetAllPoints(parent)
  local scroll = CreateFrame("ScrollFrame", nil, f)                    -- a long menu scrolls, the bottom rows stay
  local list = CreateFrame("Frame", nil, scroll)
  list:SetSize(SIDE - 10, 1)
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
    row.label:SetTextColor(K.color(on and "gold" or row.over and "light" or "soft"))
  end
  local function make()
    local row = CreateFrame("Button", nil, list)
    row:SetSize(SIDE - 10, NAV_ROW)
    row.over = false
    row.back = flat(row, "BACKGROUND", "nav")
    row.back:SetAllPoints()
    row.mark = flat(row, "BORDER", "gold")
    row.mark:SetPoint("TOPLEFT")
    row.mark:SetPoint("BOTTOMLEFT")
    row.mark:SetWidth(3)
    row.label = K.Label(row, 13, "soft")
    row.label:SetPoint("LEFT", 20, 0)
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
    local groups, of, below = {}, {}, 0                                -- in the order their first rows came
    for i, item in ipairs(items) do
      local row = self.rows[i] or make()
      self.rows[i], row.id = row, item.id
      row.label:SetText(item.label)
      row:ClearAllPoints()
      row:SetParent(item.bottom and self or list)
      row:Show()
      if item.bottom then below = below + 1
      else
        local name = item.group or ""
        if not of[name] then
          of[name] = { name = name }
          groups[#groups + 1] = of[name]
        end
        table.insert(of[name], row)
      end
    end
    local y = 0
    for i, group in ipairs(groups) do
      local head = self.heads[i] or K.Label(list, 11.5, "faint")
      self.heads[i] = head
      if i > 1 then y = y + NAV_GAP end
      head:SetShown(#groups > 1 and group.name ~= "")
      if head:IsShown() then
        head:SetText(group.name)
        head:ClearAllPoints()
        head:SetPoint("LEFT", list, "TOPLEFT", 20, -y - 8)
        y = y + NAV_HEAD
      end
      for _, row in ipairs(group) do
        row:SetPoint("TOPLEFT", 0, -y)
        y = y + NAV_ROW
      end
    end
    for i = #groups + 1, #self.heads do self.heads[i]:Hide() end
    local left = below
    for i, item in ipairs(items) do
      if item.bottom then
        left = left - 1
        self.rows[i]:SetPoint("BOTTOMLEFT", 0, NAV_PAD + left * NAV_ROW)
      end
    end
    for i = #items + 1, #self.rows do self.rows[i]:Hide() end
    list:SetHeight(math.max(1, y))
    scroll:ClearAllPoints()
    scroll:SetPoint("TOPLEFT", 0, -NAV_PAD)
    scroll:SetPoint("BOTTOMRIGHT", 0, NAV_PAD + below * NAV_ROW)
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
  panel(f, 10, "card", "cardEdge")
  return f
end

function K.Counter(parent, caption)
  local f = K.Card(parent)
  f.kitKind, f.onTip = "Counter", false
  f:SetHeight(82)
  f.caption = K.Label(f, 12, "soft", caption)
  f.caption:SetPoint("LEFT", f, "TOPLEFT", 14, -19)
  f.value = K.Label(f, 18, "gold", "", "sum")
  f.value:SetPoint("LEFT", f, "TOPLEFT", 14, -40)
  f.coin = coinOf(f, f.value, 18)
  f.low = lowOf(f, f.coin, 18, "gold", "sum")
  f.icon = f:CreateTexture(nil, "ARTWORK")
  f.icon:SetSize(16, 16)
  f.icon:SetPoint("LEFT", f, "TOPLEFT", 14, -60)
  f.note = K.Label(f, 12, "muted")
  f.zone = CreateFrame("Frame", nil, f)
  f.zone:SetPoint("LEFT", f, "TOPLEFT", 12, -60)
  f.zone:EnableMouse(true)
  f.zone:SetScript("OnEnter", function(self) if f.onTip then f.onTip(self, true) end end)
  f.zone:SetScript("OnLeave", function(self) if f.onTip then f.onTip(self, false) end end)
  function f:Set(d)
    self.value:SetText(d.value or DASH)
    self.value:SetTextColor(K.color(d.value and (d.color or "gold") or "muted"))
    self.coin:SetShown(d.value ~= nil and d.coin ~= nil)
    if d.coin then self.coin:SetTexture(COINS[d.coin]) end
    self.low:Set(d.coin, d.value and d.coin and d.low or nil)
    self.icon:SetShown(d.icon ~= nil)
    if d.icon then self.icon:SetTexture(d.icon) end
    self.note:SetText(d.note or "")
    self.note:SetTextColor(K.color(d.quality and "quality" or "muted", d.quality))
    self.note:ClearAllPoints()
    self.note:SetPoint("LEFT", self, "TOPLEFT", d.icon and 36 or 14, -60)
    self.note:SetPoint("RIGHT", self, "TOPRIGHT", -14, -60)
    self.zone:SetSize(math.max(1, math.min(26 + math.ceil(self.note:GetStringWidth()), self:GetWidth() - 26)), 22)
    self.zone:SetShown(d.icon ~= nil)
  end
  f:Set({})
  return f
end

-- A large sum with its coin, over the chart.
function K.Sum(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind = "Sum"
  f:SetSize(1, 28)
  f.value = K.Label(f, 22, "gold", "", "sum")
  f.value:SetPoint("LEFT")
  f.coin = coinOf(f, f.value, 22)
  f.low = lowOf(f, f.coin, 22, "gold", "sum")
  function f:Set(text, coin, low)
    self.value:SetText(text)
    self.coin:SetTexture(COINS[coin or "gold"])
    self.low:Set(coin or "gold", low)
  end
  return f
end

-- Names on the left, sums with their coins on the right, a line under a line.
function K.Rows(parent, width)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.rows = "Rows", {}
  f:SetSize(width, 1)
  function f:Set(list)
    for i, d in ipairs(list) do
      local row = self.rows[i]
      if not row then
        row = { label = K.Label(self, 12.5, "muted"), text = K.Label(self, 12.5, "white", "", "table") }
        local y = -(i - 1) * 18 - 9
        row.label:SetPoint("LEFT", self, "TOPLEFT", 0, y)
        row.y, row.coin = y, coinOf(self, row.text, 13)
        row.low = lowOf(self, row.coin, 12.5, "white", "table")
        self.rows[i] = row
      end
      row.label:SetText(d.label)
      row.text:SetText(d.text)
      row.coin:SetTexture(COINS[d.coin or "gold"])
      row.text:SetPoint("RIGHT", self, "TOPRIGHT", -14 - row.low:Set(d.coin or "gold", d.low), row.y)     -- the coins end together
    end
    for i, row in ipairs(self.rows) do
      local there = list[i] ~= nil
      row.label:SetShown(there)
      row.text:SetShown(there)
      row.coin:SetShown(there)
      if not there then row.low:Set() end
    end
    self:SetHeight(math.max(1, #list * 18))
  end
  return f
end

-- ---------------------------------------------------------------- choice

function K.Choice(parent, items, height, gap)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.onSelect, f.selected, f.buttons = "Choice", false, false, {}
  local function paint(b)
    local on = b.id == f.selected
    b.fill:SetVertexColor(K.color(on and "chosen" or "choice"))
    b.edge:SetVertexColor(K.color(on and "chosenEdge" or b.over and "hoverEdge" or "choiceEdge"))
    b.label:SetTextColor(K.color(on and "chosenText" or "option"))
  end
  for i, item in ipairs(items) do
    local b = CreateFrame("Button", nil, f)
    b.id, b.over = item.id, false
    panel(b, 7, "choice", "choiceEdge")
    b.label = K.Label(b, 13, "option", item.label)
    b.label:SetPoint("CENTER")
    b.wide, b.there = math.ceil(b.label:GetStringWidth()) + 26, true
    b:SetSize(b.wide, height or 30)
    b:SetScript("OnEnter", function(self) self.over = true; paint(self) end)
    b:SetScript("OnLeave", function(self) self.over = false; paint(self) end)
    b:SetScript("OnClick", function(self)
      f:Select(self.id)
      if f.onSelect then f.onSelect(self.id) end
    end)
    f.buttons[i] = b
  end
  local function place()
    local x = 0
    for _, b in ipairs(f.buttons) do
      b:SetShown(b.there)
      if b.there then
        b:ClearAllPoints()
        b:SetPoint("LEFT", x, 0)
        x = x + b.wide + (gap or 6)
      end
    end
    f:SetSize(math.max(1, x - (gap or 6)), height or 30)
  end
  place()
  function f:Offer(id, yes)
    for _, b in ipairs(self.buttons) do if b.id == id then b.there = yes end end
    place()
  end
  function f:Select(id)
    self.selected = id
    for _, b in ipairs(self.buttons) do paint(b) end
  end
  function f:Allow(yes)
    for _, b in ipairs(self.buttons) do b:SetEnabled(yes) end
  end
  return f
end

function K.Tabs(parent, items)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.onSelect, f.selected, f.buttons = "Tabs", false, false, {}
  f:SetHeight(35)
  local line = flat(f, "BACKGROUND", "headEdge")
  line:SetPoint("BOTTOMLEFT")
  line:SetPoint("BOTTOMRIGHT")
  thin(line, "Height")
  local function paint(b)
    local on = b.id == f.selected
    b.label:SetTextColor(K.color(on and "white" or b.over and "light" or "soft"))
    b.sum:SetTextColor(K.color(on and "gold" or "faint"))
    b.mark:SetShown(on)
  end
  local function place()
    local x = 0
    for _, b in ipairs(f.buttons) do
      b:SetShown(b.there)
      if b.there then
        local sum = math.ceil(b.sum:GetStringWidth())
        local wide = math.ceil(b.label:GetStringWidth()) + (sum > 0 and sum + 8 or 0)
        b:SetSize(wide, 35)
        b:ClearAllPoints()
        b:SetPoint("LEFT", x, 0)
        x = x + wide + 28
      end
    end
  end
  for i, item in ipairs(items) do
    local b = CreateFrame("Button", nil, f)
    b.id, b.over, b.there = item.id, false, true
    b:SetHitRectInsets(-14, -14, 0, 0)
    b.label = K.Label(b, 14.5, "soft", item.label)
    b.label:SetPoint("LEFT", 0, 0)
    b.sum = K.Label(b, 13, "faint")
    b.sum:SetPoint("LEFT", b.label, "RIGHT", 8, 0)
    b.mark = flat(b, "ARTWORK", "bronze")
    b.mark:SetPoint("BOTTOMLEFT")
    b.mark:SetPoint("BOTTOMRIGHT")
    b.mark:SetHeight(2)
    b:SetScript("OnEnter", function(self) self.over = true; paint(self) end)
    b:SetScript("OnLeave", function(self) self.over = false; paint(self) end)
    b:SetScript("OnClick", function(self)
      f:Select(self.id)
      if f.onSelect then f.onSelect(self.id) end
    end)
    f.buttons[i] = b
    paint(b)
  end
  place()
  function f:SetSum(id, text)
    for _, b in ipairs(self.buttons) do
      if b.id == id and b.sum:GetText() ~= text then
        b.sum:SetText(text)
        place()
      end
    end
  end
  function f:Offer(id, yes)
    for _, b in ipairs(self.buttons) do if b.id == id then b.there = yes end end
    place()
  end
  function f:Select(id)
    self.selected = id
    for _, b in ipairs(self.buttons) do paint(b) end
  end
  return f
end

-- ---------------------------------------------------------------- settings

function K.Button(parent, text)
  local b = CreateFrame("Button", nil, parent)
  b.kitKind, b.onClick = "Button", false
  panel(b, 6, "choice", "choiceEdge")
  b.label = K.Label(b, 13, "button", text)
  b.label:SetPoint("CENTER")
  b:SetSize(math.ceil(b.label:GetStringWidth()) + 26, 30)
  b:SetScript("OnEnter", function(self) self.edge:SetVertexColor(K.color("hoverEdge")) end)
  b:SetScript("OnLeave", function(self) self.edge:SetVertexColor(K.color("choiceEdge")) end)
  b:SetScript("OnClick", function(self) if self.onClick then self.onClick() end end)
  return b
end

function K.Switch(parent)
  local b = CreateFrame("Button", nil, parent)
  b.kitKind, b.onChange, b.on = "Switch", false, false
  b:SetSize(38, 22)
  b:SetHitRectInsets(-8, -8, -8, -8)
  b.fill = shape(b, "BACKGROUND", "Fill11", 11, "off")
  b.fill:SetAllPoints()
  b.knob = shape(b, "ARTWORK", "Knob", nil, "white")
  b.knob:SetSize(16, 16)
  function b:Set(on)
    self.on = on and true or false
    self.fill:SetVertexColor(K.color(self.on and "bronze" or "off"))
    self.knob:ClearAllPoints()
    self.knob:SetPoint(self.on and "RIGHT" or "LEFT", self.on and -3 or 3, 0)
  end
  b:SetScript("OnClick", function(self)
    self:Set(not self.on)
    if self.onChange then self.onChange(self.on) end
  end)
  b:Set(false)
  return b
end

function K.Check(parent, text)
  local b = CreateFrame("Button", nil, parent)
  b.kitKind, b.onChange, b.on, b.over = "Check", false, false, false
  b:SetHeight(34)
  b.label = K.Label(b, 14, "text", text)
  b.label:SetPoint("LEFT")
  b.box = shape(b, "BACKGROUND", "Fill3", 3, "bronze")
  b.box:SetSize(18, 18)
  b.box:SetPoint("RIGHT")
  b.rim = shape(b, "BORDER", "Line3", 3, "fieldEdge")
  b.rim:SetAllPoints(b.box)
  b.tick = shape(b, "ARTWORK", "Tick", nil, "tick")
  b.tick:SetSize(14, 14)
  b.tick:SetPoint("CENTER", b.box)
  function b:Paint()
    self.box:SetShown(self.on)
    self.tick:SetShown(self.on)
    self.rim:SetVertexColor(K.color(self.on and "bronze" or self.over and "hoverEdge" or "iconEdge"))
    self.label:SetTextColor(K.color(self.over and "light" or self.on and "text" or "offText"))
  end
  function b:Set(on)
    self.on = on and true or false
    self:Paint()
  end
  function b:Allow(yes)
    self:SetEnabled(yes)
    if not yes then self.over = false; self:Paint() end
  end
  b:SetScript("OnEnter", function(self) self.over = true; self:Paint() end)
  b:SetScript("OnLeave", function(self) self.over = false; self:Paint() end)
  b:SetScript("OnClick", function(self)
    self:Set(not self.on)
    if self.onChange then self.onChange(self.on) end
  end)
  b:Set(false)
  return b
end

-- A typed text in a panel. The game leaves the keyboard in a field until Escape: here a click anywhere else ends it too.
local function field(parent, fill, size, weight)
  local f = CreateFrame("Button", nil, parent)
  panel(f, 6, fill, "fieldEdge")
  local box = CreateFrame("EditBox", nil, f)
  box:SetAutoFocus(false)
  box:SetFontObject(K.font(size, weight))
  box:SetTextColor(K.color("white"))
  f.box = box
  f:SetScript("OnClick", function() box:SetFocus() end)
  box:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
  box:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
  box:SetScript("OnEditFocusGained", function(self)
    f.edge:SetVertexColor(K.color("focusEdge"))
    self:RegisterEvent("GLOBAL_MOUSE_DOWN")
    self:HighlightText()
  end)
  box:SetScript("OnEditFocusLost", function(self)
    f.edge:SetVertexColor(K.color("fieldEdge"))
    self:UnregisterEvent("GLOBAL_MOUSE_DOWN")
    self:HighlightText(0, 0)
    if f.left then f.left() end
  end)
  box:SetScript("OnEvent", function(self) if not f:IsMouseOver() then self:ClearFocus() end end)
  box:SetScript("OnHide", function(self) self:ClearFocus() end)
  return f
end

function K.Number(parent, letter)
  local f = field(parent, "field", 13, "table")
  f.kitKind, f.onChange, f.onLeave, f.value = "Number", false, false, 0
  f:SetSize(70, 28)
  f.letter = K.Label(f, 13, letter, letter)
  f.letter:SetPoint("RIGHT", -10, 0)
  f.box:SetPoint("LEFT", 8, 0)
  f.box:SetPoint("RIGHT", f.letter, "LEFT", -5, 0)
  f.box:SetHeight(26)
  f.box:SetJustifyH("RIGHT")
  f.box:SetNumeric(true)
  f.box:SetMaxLetters(4)
  function f:Set(n)
    self.value = n
    if not self.box:HasFocus() then self.box:SetText(tostring(n)) end
  end
  function f:Allow(yes)
    self:SetEnabled(yes)
    self.box:SetEnabled(yes)
    if not yes then self.box:ClearFocus() end
  end
  function f.left()                                                    -- an emptied field is a zero
    f.box:SetText(tostring(f.value))
    if f.onLeave then f.onLeave() end
  end
  f.box:SetScript("OnTextChanged", function(self, typed)
    if not typed then return end
    f.value = tonumber(self:GetText()) or 0
    if f.onChange then f.onChange(f.value) end
  end)
  f:Set(0)
  return f
end

function K.Search(parent, hint)
  local f = field(parent, "sample", 13)
  f.kitKind, f.onChange = "Search", false
  f:SetHeight(30)
  local glass = shape(f, "ARTWORK", "Find", nil, "soft")
  glass:SetSize(15, 15)
  glass:SetPoint("LEFT", 10, 0)
  f.hint = K.Label(f, 13, "faint", hint)
  f.hint:SetPoint("LEFT", 33, 0)
  f.clear = CreateFrame("Button", nil, f)
  f.clear:SetSize(28, 28)
  f.clear:SetPoint("RIGHT", -1, 0)
  local cross = shape(f.clear, "ARTWORK", "Close", nil, "soft")
  cross:SetSize(12, 12)
  cross:SetPoint("CENTER")
  f.clear:SetScript("OnEnter", function() cross:SetVertexColor(K.color("light")) end)
  f.clear:SetScript("OnLeave", function() cross:SetVertexColor(K.color("soft")) end)
  f.box:SetPoint("LEFT", 33, 0)
  f.box:SetPoint("RIGHT", f.clear, "LEFT", -4, 0)
  f.box:SetHeight(28)
  f.box:SetMaxLetters(60)
  local function show(text)
    f.hint:SetShown(text == "")
    f.clear:SetShown(text ~= "")
  end
  local function say(text)
    show(text)
    if f.onChange then f.onChange(text) end
  end
  f.box:SetScript("OnTextChanged", function(self, typed) if typed then say(self:GetText() or "") end end)
  f.clear:SetScript("OnClick", function()
    f.box:SetText("")
    f.box:ClearFocus()
    say("")
  end)
  function f:Clear()
    self.box:SetText("")
    self.box:ClearFocus()
    show("")
  end
  f:Clear()
  return f
end

-- What the game itself shows: the tooltip in the game's own frame beside its item, the chat in the chat's own letters. An addon
-- that changes the game's fonts changes these too, so they stay what the player sees.
local SLOT, TIP_PAD, TIP_GAP, TIP_BETWEEN = 37, 10, 2, 40              -- the game's: a bag slot, and inside a tooltip
function K.Sample(parent, kind, width)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.rows = "Sample", {}
  f:SetWidth(width)
  local tip, box, pad = kind == "tooltip", f, 9
  if tip then
    pad = TIP_PAD
    local ok, made = pcall(CreateFrame, "Frame", nil, f, "TooltipBackdropTemplate")
    box = ok and made or CreateFrame("Frame", nil, f)
    if not ok then panel(box, 6, "gameTip", "gameTipEdge") end
    box:SetPoint("TOPLEFT", SLOT + 6, 0)
    f.rim = flat(f, "BORDER", "iconEdge")
    f.rim:SetSize(SLOT, SLOT)
    f.rim:SetPoint("TOPLEFT")
    f.icon = f:CreateTexture(nil, "ARTWORK")
    f.icon:SetPoint("TOPLEFT", f.rim, "TOPLEFT", 1, -1)
    f.icon:SetPoint("BOTTOMRIGHT", f.rim, "BOTTOMRIGHT", -1, 1)
    f.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
  else
    panel(f, 6, "chat", "chat")
  end
  local function letters(object)
    local fs = box:CreateFontString(nil, "OVERLAY")
    fs:SetFontObject(object)
    return fs
  end
  local function tall(fs)
    local h = fs:GetStringHeight()
    return type(h) == "number" and h > 0 and h or 14
  end
  -- lines: { left, right or nil, { r, g, b } or nil, { r, g, b } of the right one or nil }
  function f:Set(lines)
    local most, y = width - 2 * pad - (tip and SLOT + 6 or 0), pad
    for i, l in ipairs(lines) do
      local row = self.rows[i]
      if not row then
        row = { left = letters(not tip and ChatFontNormal or i == 1 and GameTooltipHeaderText or GameTooltipText), right = letters(GameTooltipText) }
        row.left:SetJustifyH("LEFT")
        row.right:SetJustifyH("RIGHT")
        row.right:SetWordWrap(false)
        self.rows[i] = row
      end
      local c, d = l[3] or { 1, 1, 1 }, l[4] or { 1, 1, 1 }
      row.right:SetText(l[2] or "")
      row.right:SetTextColor(d[1], d[2], d[3])
      row.left:SetWidth(0)
      row.left:SetText(l[1])
      row.left:SetTextColor(c[1], c[2], c[3])
      row.wide = row.left:GetStringWidth() + (l[2] and TIP_BETWEEN + row.right:GetStringWidth() or 0)
      if not l[2] and row.wide > most then row.left:SetWidth(most) end       -- a long line goes on below, as in the game
      row.left:ClearAllPoints()
      row.left:SetPoint("TOPLEFT", box, "TOPLEFT", pad, -y)
      row.right:ClearAllPoints()
      row.right:SetPoint("TOPRIGHT", box, "TOPRIGHT", -pad, -y)
      y = y + tall(row.left) + TIP_GAP
      row.left:Show()
      row.right:Show()
    end
    for i = #lines + 1, #self.rows do
      self.rows[i].left:Hide()
      self.rows[i].right:Hide()
    end
    local height = y - TIP_GAP + pad
    if tip then
      local wide = 0
      for i = 1, #lines do wide = math.max(wide, math.min(self.rows[i].wide, most)) end
      box:SetSize(wide + 2 * pad, height)
      height = math.max(height, SLOT)
    end
    self:SetHeight(height)
  end
  function f:SetIcon(texture, r, g, b)
    self.icon:SetTexture(texture)
    self.rim:SetColorTexture(r, g, b)
  end
  return f
end

-- ---------------------------------------------------------------- table

local TABLE_HEAD, TABLE_ROW, TABLE_FOOT, TABLE_PAD = 32, 34, 36, 14
function K.Table(parent, columns)
  local f = K.Card(parent)
  f.kitKind, f.onSort, f.onTip, f.rows, f.heads, f.count, f.get, f.at = "Table", false, false, {}, {}, 0, false, 0
  local head = CreateFrame("Frame", nil, f)
  head:SetPoint("TOPLEFT", 1, -1)
  head:SetPoint("TOPRIGHT", -1, -1)
  head:SetHeight(TABLE_HEAD)
  local rule = flat(head, "BORDER", "rule")
  rule:SetPoint("BOTTOMLEFT")
  rule:SetPoint("BOTTOMRIGHT")
  thin(rule, "Height")
  local foot = CreateFrame("Frame", nil, f)
  foot:SetPoint("BOTTOMLEFT", 1, 1)
  foot:SetPoint("BOTTOMRIGHT", -1, 1)
  foot:SetHeight(TABLE_FOOT)
  local base = shape(foot, "BACKGROUND", "Base10", 10, "foot")
  base:SetAllPoints()
  local over = flat(foot, "BORDER", "headEdge")
  over:SetPoint("TOPLEFT")
  over:SetPoint("TOPRIGHT")
  thin(over, "Height")
  foot.text, foot.label, foot.sum = K.Label(foot, 13, "soft"), K.Label(foot, 13, "soft"), K.Label(foot, 13, "white", "", "table")
  foot.text:SetPoint("LEFT", TABLE_PAD, 0)
  foot.sum:SetPoint("RIGHT", -TABLE_PAD, 0)
  foot.label:SetPoint("RIGHT", foot.sum, "LEFT", -8, 0)
  f.foot = foot
  local body = CreateFrame("Frame", nil, f)
  body:SetPoint("TOPLEFT", head, "BOTTOMLEFT")
  body:SetPoint("BOTTOMRIGHT", foot, "TOPRIGHT")
  body:SetClipsChildren(true)
  f.body = body
  f.message = K.Label(f, 13, "muted")
  f.message:SetPoint("CENTER", body)
  local wide = 0                                        -- the width the columns were last placed for

  -- where a column begins and ends, from the left of the table
  local function span(i)
    local from = 0
    for k = 1, i - 1 do from = from + columns[k].share end
    return round(from * wide) + TABLE_PAD, round((from + columns[i].share) * wide) - TABLE_PAD
  end
  local function place(region, i, to)
    local left, right = span(i)
    region:ClearAllPoints()
    if columns[i].right then region:SetPoint("RIGHT", to, "LEFT", right, 0)
    else
      region:SetPoint("LEFT", to, "LEFT", left + (i == 1 and to ~= head and 34 or 0), 0)
      region:SetPoint("RIGHT", to, "LEFT", right, 0)
    end
  end

  -- the sorted column is bronze, its name and its arrow
  local function paint(b, over)
    local r, g, bl = K.color(over and "light" or b.on and "bronze" or "muted")
    b.label:SetTextColor(r, g, bl)
    b.arrow:SetVertexColor(r, g, bl)
  end
  for i, column in ipairs(columns) do
    local b = CreateFrame("Button", nil, head)
    b.id, b.on = column.id, false
    b.label = K.Label(b, 12.5, "muted", column.label)
    b.arrow = shape(b, "ARTWORK", "Down", nil, "muted")
    b.arrow:SetSize(8, 8)
    b.arrow:Hide()
    b:SetScript("OnEnter", function(self) paint(self, true) end)
    b:SetScript("OnLeave", function(self) paint(self) end)
    b:SetScript("OnClick", function(self) if f.onSort then f.onSort(self.id) end end)
    f.heads[i] = b
  end

  local function hover(row, on)
    row.back:SetColorTexture(K.color(on and "over" or "stripe"))
    row.back:SetShown(on or row.index % 2 == 0)
    row.strip:SetShown(on)
  end
  -- A part of a row that says more under the mouse: the item's own tooltip (column 1) or a line over a value. The row stays lit.
  local near = nil                                      -- the one the mouse is over
  local function say(zone, on)
    if zone.column > 1 then K.Hint(f, zone, on and zone.text or nil)
    elseif f.onTip then f.onTip(zone, on and zone.row.index or nil) end
  end
  local function leave()
    if near then say(near, false) end
    near = nil
  end
  local function zoneOf(row, column)
    local zone = row.zones[column]
    if not zone then
      zone = CreateFrame("Frame", nil, row)
      zone.row, zone.column, zone.text = row, column, false
      zone:EnableMouse(true)
      zone:SetScript("OnEnter", function(self)
        leave()
        near = self
        hover(row, true)
        say(self, true)
      end)
      zone:SetScript("OnLeave", function() leave(); hover(row, false) end)
      row.zones[column] = zone
    end
    return zone
  end
  local function setZones(row, d)
    local left, right = span(1)
    if d.tip then
      local zone = zoneOf(row, 1)
      zone:ClearAllPoints()
      zone:SetPoint("LEFT", TABLE_PAD, 0)
      zone:SetSize(math.min(right - left, 34 + math.ceil(row.cells[1]:GetStringWidth())), TABLE_ROW)
      zone:Show()
    elseif row.zones[1] then row.zones[1]:Hide() end
    for k = 2, #columns do
      local text = d.hints and d.hints[k]
      if text then
        local zone = zoneOf(row, k)
        zone.text = text
        zone:ClearAllPoints()
        zone:SetPoint("RIGHT", row.cells[k], "RIGHT", 4, 0)
        zone:SetSize(math.ceil(row.cells[k]:GetStringWidth()) + 8, TABLE_ROW)
        zone:Show()
      elseif row.zones[k] then row.zones[k]:Hide() end
    end
  end
  local function make()
    local row = CreateFrame("Frame", nil, body)
    row.index, row.zones = 1, {}
    row:SetHeight(TABLE_ROW)
    row:EnableMouse(true)
    row.back = flat(row, "BACKGROUND", "stripe")
    row.back:SetAllPoints()
    row.strip = flat(row, "BORDER", "gold")
    row.strip:SetPoint("TOPLEFT")
    row.strip:SetPoint("BOTTOMLEFT")
    row.strip:SetWidth(3)
    row.rim = flat(row, "BORDER", "iconEdge")
    row.rim:SetSize(24, 24)
    row.rim:SetPoint("LEFT", TABLE_PAD, 0)
    row.icon = row:CreateTexture(nil, "ARTWORK")
    row.icon:SetSize(22, 22)
    row.icon:SetPoint("CENTER", row.rim)
    row.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)                 -- without the frame every icon of the game has
    row.cells = {}
    for i, column in ipairs(columns) do row.cells[i] = K.Label(row, 13, column.color or "text", "", column.money and "table" or nil) end
    row:SetScript("OnEnter", function(self) hover(self, true) end)
    row:SetScript("OnLeave", function(self) hover(self, false) end)
    return row
  end

  local bar = CreateFrame("Frame", nil, f)                          -- its place is wider than what is seen of it
  bar:SetPoint("TOPRIGHT", body, "TOPRIGHT", -1, -4)
  bar:SetPoint("BOTTOMRIGHT", body, "BOTTOMRIGHT", -1, 4)
  bar:SetWidth(12)
  bar:SetFrameLevel(body:GetFrameLevel() + 10)
  bar:EnableMouse(true)
  bar.thumb = shape(bar, "ARTWORK", "Fill3", 3, "thumb")
  bar.thumb:SetWidth(6)
  f.bar = bar

  local function range() return math.max(0, f.count * TABLE_ROW - body:GetHeight()) end
  local function draw()
    local height, width = body:GetHeight(), body:GetWidth()
    if height <= 0 or width <= 0 then return end
    local moved = width ~= wide
    if moved then
      wide = width
      for i, b in ipairs(f.heads) do
        local left, right = span(i)
        b:ClearAllPoints()
        b:SetPoint("LEFT", head, "LEFT", left, 0)
        b:SetSize(right - left, TABLE_HEAD)
        b.label:ClearAllPoints()
        b.arrow:ClearAllPoints()
        if columns[i].right then
          b.arrow:SetPoint("RIGHT")
          b.label:SetPoint("RIGHT", b.arrow:IsShown() and -12 or 0, 0)
        else
          b.label:SetPoint("LEFT")
          b.arrow:SetPoint("LEFT", b.label, "RIGHT", 4, 0)
        end
      end
    end
    f.at = math.max(0, math.min(range(), f.at))
    local first, used = math.floor(f.at / TABLE_ROW) + 1, 0
    for i = first, math.min(f.count, math.ceil((f.at + height) / TABLE_ROW)) do
      used = used + 1
      local row = f.rows[used] or make()
      if not f.rows[used] or moved then
        for k, cell in ipairs(row.cells) do place(cell, k, row) end
      end
      f.rows[used], row.index = row, i
      row:ClearAllPoints()
      row:SetPoint("TOPLEFT", 0, f.at - (i - 1) * TABLE_ROW)
      row:SetPoint("TOPRIGHT", 0, f.at - (i - 1) * TABLE_ROW)
      row:Show()
      local d = f.get(i)
      row.icon:SetTexture(d.icon)
      for k, cell in ipairs(row.cells) do
        local text, color = d[k], columns[k].color or "text"
        if type(text) == "table" then text, color = text[1], text[2] end
        cell:SetText(text or DASH)
        if k == 1 then cell:SetTextColor(K.color("quality", d.quality)) else cell:SetTextColor(K.color(text and color or "muted")) end
      end
      setZones(row, d)
      hover(row, row:IsMouseOver() and true or false)
    end
    for i = used + 1, #f.rows do f.rows[i]:Hide() end
    if near then                                        -- another item may have come under a still mouse
      local zone = near
      if zone:IsVisible() and zone:IsMouseOver() then say(zone, true) else leave() end
    end
    local room, all = height - 8, range()
    bar:SetShown(all > 0)
    if all > 0 then
      local size = math.max(28, round(room * height / (height + all)))
      bar.free = room - size
      bar.thumb:SetHeight(size)
      bar.thumb:ClearAllPoints()
      bar.thumb:SetPoint("TOP", 0, -round(bar.free * f.at / all))
    end
  end
  local function scroll(to)
    f.at = round(math.max(0, math.min(range(), to)))
    draw()
  end

  body:EnableMouseWheel(true)
  body:SetScript("OnMouseWheel", function(_, delta) ns.safe(scroll, f.at - delta * 3 * TABLE_ROW) end)
  body:SetScript("OnSizeChanged", function() ns.safe(draw) end)
  body:SetScript("OnHide", leave)

  -- the bar follows the mouse; a press beside the thumb brings its middle there
  local held
  local function mouse() return select(2, GetCursorPosition()) / bar:GetEffectiveScale() end
  local function drag()
    local from = bar:GetTop() - mouse() - held
    if bar.free > 0 then scroll(from / bar.free * range()) end
  end
  local function release()
    held = nil
    bar:SetScript("OnUpdate", nil)
    bar.thumb:SetVertexColor(K.color("thumb"))
  end
  bar:SetScript("OnMouseDown", function()
    local all = range()
    if all <= 0 then return end
    local top, size = bar.free * f.at / all, bar.thumb:GetHeight()
    local at = bar:GetTop() - mouse()
    held = (at >= top and at <= top + size) and at - top or size / 2
    bar.thumb:SetVertexColor(K.color("bronze"))
    bar:SetScript("OnUpdate", function() ns.safe(drag) end)
    ns.safe(drag)
  end)
  bar:SetScript("OnMouseUp", release)
  bar:SetScript("OnHide", release)

  function f:SetRows(count, get)
    self.count, self.get = count, get
    draw()
  end
  function f:Top() self.at = 0; draw() end
  function f:SetSort(id, down)
    for i, b in ipairs(self.heads) do
      local on = b.id == id
      b.on = on
      b.arrow:SetShown(on)
      paint(b)
      if down then b.arrow:SetTexCoord(0, 1, 0, 1) else b.arrow:SetTexCoord(0, 1, 1, 0) end
      if columns[i].right then
        b.label:ClearAllPoints()
        b.label:SetPoint("RIGHT", on and -12 or 0, 0)
      end
    end
  end
  function f:SetMessage(text) self.message:SetText(text or "") end
  function f:SetFoot(text, label, sum, color)
    foot.text:SetText(text or "")
    foot.label:SetText(label or "")
    foot.sum:SetText(sum or "")
    foot.sum:SetTextColor(K.color(color or "white"))
  end
  return f
end

-- ---------------------------------------------------------------- bars

-- inside the element: the values left of the plot, half a line above it, the days under it
-- A week and more fill the whole width. Fewer days: the widest place of a day and its bar, so that two or three are no walls
local AXIS, ABOVE, UNDER, WEEK, WIDEST, BAR = 48, 14, 22, 7, 104, 32

function K.Bars(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.data, f.bars, f.lines, f.over = "Bars", false, {}, {}, false
  local plot = CreateFrame("Frame", nil, f)
  plot:SetPoint("TOPLEFT", AXIS, -ABOVE)
  plot:SetPoint("BOTTOMRIGHT", 0, UNDER)
  f.plot = plot
  f.first, f.middle, f.last = K.Label(f, 11, "muted"), K.Label(f, 11, "muted"), K.Label(f, 11, "muted")
  f.message = K.Label(plot, 13, "say")
  f.cursor = flat(plot, "BORDER", "cursor")
  thin(f.cursor, "Width")
  f.cursor:Hide()

  local card = CreateFrame("Frame", nil, plot)
  card:SetFrameLevel(plot:GetFrameLevel() + 20)
  panel(card, 6, "tip", "windowEdge")
  card.title = K.Label(card, 12, "soft")
  card.title:SetPoint("LEFT", card, "TOPLEFT", 13, -17)
  card.text = K.Label(card, 14, "gold", "", "sum")
  card.text:SetPoint("LEFT", card, "TOPLEFT", 13, -36)
  card.coin = coinOf(card, card.text, 14)
  card.low = lowOf(card, card.coin, 14, "gold", "sum")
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
    card.coin:SetShown(d.coin ~= nil)
    if d.coin then card.coin:SetTexture(COINS[d.coin]) end
    local more = card.low:Set(d.coin, d.coin and d.low or nil)
    card.note:SetText(d.note or "")
    card.note:SetTextColor(K.color(d.color or "muted"))
    local wide = math.max(card.title:GetStringWidth(), card.text:GetStringWidth() + (d.coin and 15 or 0) + more, card.note:GetStringWidth())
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
    local step = width / math.max(1, #bars)
    if #bars < WEEK then step = #bars == 1 and BAR + 2 or math.min(WIDEST, step) end
    local widest = #bars < WEEK and BAR or math.max(BAR, round(step * 0.8))
    for i, b in ipairs(bars) do
      local bar = f.bars[i] or makeBar()
      f.bars[i], bar.data, bar.index = bar, b, i
      local from, to = round((i - 1) * step), round(i * step)          -- whole pixels: every gap is 2
      bar.center = (from + to) / 2
      bar:ClearAllPoints()
      bar:SetPoint("BOTTOMLEFT", from, 0)
      bar:SetSize(to - from, height)
      local w, h = math.max(1, math.min(widest, to - from - 2)), math.min(height, round(b.value / max * height))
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
