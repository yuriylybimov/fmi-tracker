-- FMI Tracker: the UI kit (docs/ui-kit.md is the requirement). One set of elements for every screen, built on native
-- Blizzard templates and font objects so skins restyle them with the rest of the game. A screen composes these; it
-- never styles a frame by hand. Every constructor returns a widget (a frame, font string or status bar) with a few
-- methods added and .kitKind set to its name. Texts are the caller's (from ns.L); the kit's own words are in L.ui.
--
--   K.color(name[, quality]) -> r, g, b   gold (GameFontNormal), white (GameFontHighlight), grey (GameFontDisable),
--                                         green / red (GREEN_ / RED_FONT_COLOR: signed money only), orange (warnings),
--                                         quality (C_Item.GetItemQualityColor, ITEM_QUALITY_COLORS)
--   K.Text(parent, kind, text)            title GameFontNormalLarge gold | body GameFontHighlight | small
--                                         GameFontHighlightSmall | hint GameFontDisableSmall | grey GameFontDisable |
--                                         header GameFontNormalSmall gold, upper case | number NumberFontNormal |
--                                         large GameFontHighlightLarge
--   K.Window(key, title[, w, h])          PortraitFrameTemplate (else ButtonFrameTemplate, BasicFrameTemplate): icon,
--                                         gold title, close button; moves, remembers where in FMITrackerDB.opt.pos[key].
--                                         Made hidden. :Open() :Close() :Toggle(); .titleText .close. Content goes in
--                                         insets from y = -K.TOP (under the portrait); x >= K.SIDE may use y = -K.STRIP.
--                                         No Esc: UISpecialFrames needs a global frame name, the kit adds no globals.
--   K.Inset(parent)                       InsetFrameTemplate; padding K.PAD (8) inside and between insets
--   K.Money(parent[, opts])               a right-aligned NumberFontNormal string; :SetValue(copper | nil). Coins as
--                                         icons (ns.coins, padded: 70c, 1s 05c, 2g). opts.signed: + green, - red;
--                                         opts.muted: grey (the app's price before a live search); opts.font
--                                         "large" (GameFontHighlightLarge); opts.justify. .moneyKind plain|signed|muted
--   K.Button(parent, kind, label[, onClick])  primary UIPanelButtonTemplate (one per screen) | secondary
--                                         UIMenuButtonStretchTemplate | text: no border, GameFontNormal / Highlight /
--                                         Disable. :SetDisabled(reason | true | nil): disabled with the reason in its
--                                         tooltip (label white, reason grey). :SetLabel(text). .buttonKind
--   K.SideList(parent)                    :SetItems({ { section = text } | { id =, name =, count = } ... });
--                                         :Select(id) (marks it, no callback); a click selects and calls .onSelect(id).
--                                         Rows 20 px; selected: lighter + 3 px gold bar; hover: light highlight
--   K.Table(parent, columns[, visible])   columns { key, title, align "LEFT"|"RIGHT", width, money, signed, icon,
--                                         format(v) }. :SetRows(rows) (row = { [key] = value, icon =, quality =,
--                                         state = "done" | "current" }), :Sort(key, ascending), :Select(row),
--                                         :Scroll(offset); .onRowClick(row, index, button), .onRowEnter(row, widget)
--                                         (a tooltip). Header click sorts (arrow), one gold line under the header,
--                                         alternate rows lighter, done = grey + check, current = arrow, wheel + bar
--   K.Switch(parent, { { id =, label = } ... })  underlined words; :Select(id); a click calls .onSelect(id); .selected
--   K.ItemCard(parent[, width])           inset: 32 px icon, quality-coloured name, status word right, a 3-column
--                                         label: value grid, larger "You get", .edit (a secondary button).
--                                         :SetItem(itemId) :SetStatus(word, tone) :SetFields({ { label, value,
--                                         money } ... }) :SetYouGet(copper)
--   K.Status(parent, word, tone)          one small upper-case word; tone "warn" orange, "on" white, else grey. :Set
--   K.MoneyField(parent, opts)            gold / silver / copper InputBoxTemplate boxes (copper hidden on Retail);
--   K.QtyField(parent, opts)              a quantity box + "Max" (opts.max, :SetMax(n)). Both: :SetValue(v)
--   K.Field(parent, "money" | "qty", opts) :GetValue() :Focus(); Enter applies (opts.onApply(value)), Esc restores
--                                         every box to the last applied value (opts.onCancel())
--   K.Progress(parent)                    a status bar with centred text; :Set(done, total[, text])
--   K.EmptyState(parent, status, title, sentence, buttonLabel, onClick)  inset: status word right, title (body),
--                                         one grey sentence, one secondary button
--   K.Tip(owner, first, lines)            GameTooltip: first line white, then grey lines; { left, right } pairs for
--                                         money. K.Untip(owner) hides it if owner showed it.
--   K.ItemInfo(id) -> name (or the id while the game loads it), quality, icon, loaded
--   K.BuildOnce(build) -> get             build(track) makes a screen and returns its root; get() returns it, building
--                                         it the first time. An error part-way hides what build passed to track(f),
--                                         prints a chat line and returns nil: the next get() builds again. Nothing
--                                         half-built is ever kept, and a failure is never silent: a new error prints
--                                         its line, the same error again a short "still failing" line.
-- A client without a template gets a plain frame that still works: buttons and edit boxes get a font object (so SetText
-- cannot fail), the close and scroll buttons the game's textures, a window a dark backdrop (BackdropTemplate).
local _, ns = ...
local K = {}
ns.Kit = K

K.PAD, K.ROW, K.TOP, K.STRIP, K.SIDE = 8, 20, 64, 32, 64
local ROW, HEAD, BAR = 20, 24, 20                -- row height; header height (row + the gold line); scroll bar room
local HL = "Interface\\QuestFrame\\UI-QuestTitleHighlight"
local QUESTION = "Interface\\Icons\\INV_Misc_QuestionMark"

local function L() return ns.L.ui or {} end

-- a template's own child (parentKey) or nil: never a method, never the fake's catch-all
local function child(t, ...)
  for i = 1, select("#", ...) do
    if type(t) ~= "table" then return nil end
    t = rawget(t, (select(i, ...)))
  end
  return type(t) == "table" and t or nil
end

-- The first of the native templates the client has (a missing one is an error in CreateFrame); else a plain frame,
-- given a font object (buttons, edit boxes) and then plain(w) for the rest of its look.
local function make(kind, parent, templates, plain)
  for _, tpl in ipairs(templates) do
    local ok, w = pcall(CreateFrame, kind, nil, parent, tpl)
    if ok and w then return w, tpl end
  end
  local w = CreateFrame(kind, nil, parent)
  if kind == "Button" then
    w:SetNormalFontObject("GameFontNormal")
    w:SetHighlightFontObject("GameFontHighlight")
    w:SetDisabledFontObject("GameFontDisable")
  elseif kind == "EditBox" then
    w:SetFontObject("ChatFontNormal")
  end
  if plain then plain(w) end
  return w, nil
end

local function isRetail()
  if ns.Queue and ns.Queue.Edition then return ns.Queue.Edition() == "retail" end
  return WOW_PROJECT_ID ~= 18
end
K.isRetail = isRetail

-- ---------------------------------------------------------------- colour and type

local function fontRGB(name, r, g, b)
  local fo = _G[name]
  if type(fo) == "table" and type(rawget(fo, "GetTextColor") or fo.GetTextColor) == "function" then
    local ok, fr, fg, fb = pcall(fo.GetTextColor, fo)
    if ok and type(fr) == "number" then return fr, fg, fb end
  end
  return r, g, b
end

local function colorRGB(name, r, g, b)
  local c = _G[name]
  if type(c) == "table" and type(c.r) == "number" then return c.r, c.g, c.b end
  return r, g, b
end

function K.color(name, q)
  if name == "gold" then return fontRGB("GameFontNormal", 1, 0.82, 0) end
  if name == "white" then return fontRGB("GameFontHighlight", 1, 1, 1) end
  if name == "grey" then return fontRGB("GameFontDisable", 0.5, 0.5, 0.5) end
  if name == "green" then return colorRGB("GREEN_FONT_COLOR", 0.1, 1, 0.1) end
  if name == "red" then return colorRGB("RED_FONT_COLOR", 1, 0.1, 0.1) end
  if name == "orange" then return colorRGB("ORANGE_FONT_COLOR", 1, 0.5, 0.25) end
  if name == "quality" and q then
    local fn = (C_Item and C_Item.GetItemQualityColor) or GetItemQualityColor
    if fn then
      local ok, r, g, b = pcall(fn, q)
      if ok and type(r) == "number" then return r, g, b end
    end
    local c = ITEM_QUALITY_COLORS and ITEM_QUALITY_COLORS[q]
    if c then return c.r, c.g, c.b end
  end
  return K.color("white")
end

local function paint(w, name, q) w:SetTextColor(K.color(name, q)) end

local FONT = { title = "GameFontNormalLarge", body = "GameFontHighlight", small = "GameFontHighlightSmall",
               hint = "GameFontDisableSmall", grey = "GameFontDisable", header = "GameFontNormalSmall",
               number = "NumberFontNormal", large = "GameFontHighlightLarge" }
local TINT = { title = "gold", header = "gold", hint = "grey", grey = "grey" }

function K.Text(parent, kind, text)
  kind = FONT[kind] and kind or "body"
  local fs = parent:CreateFontString(nil, "OVERLAY", FONT[kind])
  fs.kitKind = "Text"
  fs:SetJustifyH(kind == "number" and "RIGHT" or "LEFT")
  paint(fs, TINT[kind] or "white")
  if text then fs:SetText(kind == "header" and tostring(text):upper() or text) end
  return fs
end

-- ---------------------------------------------------------------- tooltip

function K.Tip(owner, first, lines)
  local tt = GameTooltip
  if not tt then return end
  tt:SetOwner(owner, "ANCHOR_RIGHT")
  tt:ClearLines()
  local wr, wg, wb = K.color("white")
  local gr, gg, gb = K.color("grey")
  tt:AddLine(first, wr, wg, wb)
  for _, l in ipairs(lines or {}) do
    if type(l) == "table" then tt:AddDoubleLine(l[1], l[2], gr, gg, gb, wr, wg, wb)
    else tt:AddLine(l, gr, gg, gb, true) end
  end
  tt:Show()
  owner.kitTip = true
end

function K.Untip(owner)
  if owner.kitTip == true and GameTooltip then GameTooltip:Hide() end
  owner.kitTip = false
end

-- ---------------------------------------------------------------- items

function K.ItemInfo(id)
  local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  local name, q
  if info then
    local ok, n, _, quality = pcall(info, id)
    if ok and n then name, q = n, quality end
  end
  if not name and C_Item and C_Item.RequestLoadItemDataByID then pcall(C_Item.RequestLoadItemDataByID, id) end
  local fn = (C_Item and C_Item.GetItemIconByID) or GetItemIcon
  local icon
  if fn then
    local ok, v = pcall(fn, id)
    if ok then icon = v end
  end
  return name or tostring(id), q, icon or QUESTION, name ~= nil
end

-- ---------------------------------------------------------------- window, inset

local function savePos(key, f)
  local DB = ns.DB()
  local p, _, rp, x, y = f:GetPoint(1)
  if not (DB and type(p) == "string") then return end
  DB.opt.pos = DB.opt.pos or {}
  DB.opt.pos[key] = { p, rp or p, math.floor((x or 0) + 0.5), math.floor((y or 0) + 0.5) }
end

local BACKDROP = { bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background-Dark",
                   edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", tile = true, tileSize = 16, edgeSize = 16,
                   insets = { left = 4, right = 4, top = 4, bottom = 4 } }

function K.Window(key, title, w, h)
  local f, tpl = make("Frame", UIParent, { "PortraitFrameTemplate", "ButtonFrameTemplate", "BasicFrameTemplate",
                                           "BackdropTemplate" })
  if tpl == "BackdropTemplate" or tpl == nil then                   -- no native window: a dark panel at least
    if f.SetBackdrop then pcall(f.SetBackdrop, f, BACKDROP) end
  end
  f.kitKind = "Window"
  f:SetSize(w or 640, h or 480)
  f:SetFrameStrata("HIGH")
  f:SetToplevel(true)
  f:SetClampedToScreen(true)
  f:EnableMouse(true)
  f:SetMovable(true)
  f:RegisterForDrag("LeftButton")
  f:SetScript("OnDragStart", function(self) self:StartMoving() end)
  f:SetScript("OnDragStop", function(self)
    self:StopMovingOrSizing()
    ns.safe(savePos, key, self)
  end)
  local inset = child(f, "Inset")                      -- ButtonFrameTemplate's own inset: screens place their own
  if inset then inset:Hide() end
  if tpl == "ButtonFrameTemplate" and ButtonFrameTemplate_HideButtonBar then pcall(ButtonFrameTemplate_HideButtonBar, f) end

  local fs = child(f, "TitleContainer", "TitleText") or child(f, "TitleText")
  if not fs then
    fs = f:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    fs:SetPoint("TOP", 0, -4)
  end
  fs:SetFontObject("GameFontNormalLarge")
  fs:SetText(title)
  f.titleText = fs

  local portrait = child(f, "PortraitContainer", "portrait") or child(f, "portrait")
  local icon = "Interface\\Icons\\INV_Misc_Coin_02"
  local toAsset = rawget(f, "SetPortraitToAsset")
  if toAsset then pcall(toAsset, f, icon)
  elseif portrait then
    if SetPortraitToTexture then pcall(SetPortraitToTexture, portrait, icon) else portrait:SetTexture(icon) end
  end

  local close = child(f, "CloseButton")
  if not close then
    close = make("Button", f, { "UIPanelCloseButton" }, function(b)
      b:SetSize(24, 24)
      b:SetNormalTexture("Interface\\Buttons\\UI-Panel-MinimizeButton-Up")
      b:SetPushedTexture("Interface\\Buttons\\UI-Panel-MinimizeButton-Down")
      b:SetHighlightTexture("Interface\\Buttons\\UI-Panel-MinimizeButton-Highlight", "ADD")
    end)
    close:SetPoint("TOPRIGHT", 4, 4)
  end
  close:SetScript("OnClick", function() f:Hide() end)
  f.close = close

  local DB = ns.DB()
  local pos = DB and DB.opt and DB.opt.pos and DB.opt.pos[key]
  f:ClearAllPoints()
  if type(pos) == "table" and pos[1] then f:SetPoint(pos[1], UIParent, pos[2], pos[3], pos[4])
  else f:SetPoint("CENTER", UIParent, "CENTER", 0, 0) end
  f:Hide()
  f.Open = function(self) self:Show() end
  f.Close = function(self) self:Hide() end
  f.Toggle = function(self) self:SetShown(not self:IsShown()) end
  return f
end

function K.Inset(parent)
  local f = make("Frame", parent, { "InsetFrameTemplate", "InsetFrameTemplate3" })
  f.kitKind = "Inset"
  return f
end

-- ---------------------------------------------------------------- money, status

function K.Money(parent, opts)
  opts = opts or {}
  local fs = parent:CreateFontString(nil, "OVERLAY", opts.font == "large" and FONT.large or FONT.number)
  fs.kitKind = "Money"
  fs.moneyKind = (opts.signed and "signed") or (opts.muted and "muted") or "plain"
  fs.value = false
  fs:SetJustifyH(opts.justify or "RIGHT")
  fs:SetWordWrap(false)
  fs.SetValue = function(self, c)
    c = tonumber(c)
    self.value = c or false
    if not c then self:SetText(""); return end
    local coins = ns.coins
    if self.moneyKind == "signed" and c ~= 0 then
      self:SetText((c > 0 and "+" or "-") .. coins(math.abs(c), true))
      paint(self, c > 0 and "green" or "red")
      return
    end
    self:SetText((c < 0 and "-" or "") .. coins(math.abs(c), true))      -- a loss shown plain keeps its sign
    paint(self, self.moneyKind == "muted" and "grey" or "white")
  end
  paint(fs, fs.moneyKind == "muted" and "grey" or "white")
  return fs
end

local TONE = { warn = "orange", on = "white" }

function K.Status(parent, word, tone)
  local fs = parent:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  fs.kitKind = "Status"
  fs:SetJustifyH("RIGHT")
  fs.Set = function(self, w, t)
    self:SetText(tostring(w or ""):upper())
    paint(self, TONE[t] or "grey")
  end
  fs:Set(word, tone)
  return fs
end

-- ---------------------------------------------------------------- buttons

local function width4(px, min) return math.max(min, math.ceil((tonumber(px) or 0) / 4) * 4) end

function K.Button(parent, kind, label, onClick)
  kind = (kind == "secondary" or kind == "text") and kind or "primary"
  local b
  if kind == "text" then
    b = CreateFrame("Button", nil, parent)
    b:SetNormalFontObject("GameFontNormal")
    b:SetHighlightFontObject("GameFontHighlight")
    b:SetDisabledFontObject("GameFontDisable")
    b:SetPushedTextOffset(1, -1)                         -- pressed: the word moves, as on the game's buttons
  elseif kind == "secondary" then
    b = make("Button", parent, { "UIMenuButtonStretchTemplate", "UIPanelButtonTemplate" })
  else
    b = make("Button", parent, { "UIPanelButtonTemplate" })
  end
  b.kitKind, b.buttonKind, b.reason, b.kitTip = "Button", kind, false, false
  if b.SetMotionScriptsWhileDisabled then b:SetMotionScriptsWhileDisabled(true) end   -- the reason shows on hover
  b.SetLabel = function(self, t)
    self:SetText(t)
    local fs = self:GetFontString()
    local px = fs and fs.GetStringWidth and fs:GetStringWidth()
    if kind == "text" then self:SetSize(width4((tonumber(px) or 64) + 8, 24), 20)
    else self:SetSize(width4((tonumber(px) or 56) + 24, 80), 24) end
  end
  b.SetDisabled = function(self, reason)
    self.reason = reason or false
    self:SetEnabled(not reason)
    if self.kitTip and GameTooltip then K.Untip(self) end
  end
  b:HookScript("OnEnter", function(self)
    if type(self.reason) == "string" then ns.safe(K.Tip, self, self:GetText(), { self.reason }) end
  end)
  b:HookScript("OnLeave", function(self) K.Untip(self) end)
  if onClick then b:SetScript("OnClick", onClick) end
  b:SetLabel(label or "")
  return b
end

-- ---------------------------------------------------------------- side list

function K.SideList(parent)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.rows, f.items, f.selected, f.onSelect = "SideList", {}, {}, false, false

  local function row(i)
    local r = f.rows[i]
    if r then return r end
    r = CreateFrame("Button", nil, f)
    r:SetHeight(ROW)
    r:SetPoint("TOPLEFT", 0, -(i - 1) * ROW)
    r:SetPoint("TOPRIGHT", 0, -(i - 1) * ROW)
    r.sel = r:CreateTexture(nil, "BACKGROUND")
    r.sel:SetAllPoints()
    r.sel:SetTexture(HL)
    r.sel:SetBlendMode("ADD")
    r.sel:SetAlpha(0.5)
    r.bar = r:CreateTexture(nil, "ARTWORK")
    r.bar:SetWidth(3)
    r.bar:SetPoint("TOPLEFT", 0, 0)
    r.bar:SetPoint("BOTTOMLEFT", 0, 0)
    r.bar:SetColorTexture(K.color("gold"))
    r.hl = r:CreateTexture(nil, "HIGHLIGHT")
    r.hl:SetAllPoints()
    r.hl:SetTexture(HL)
    r.hl:SetBlendMode("ADD")
    r:SetHighlightTexture(r.hl)
    r.label = r:CreateFontString(nil, "OVERLAY", FONT.body)
    r.label:SetPoint("LEFT", 8, 0)
    r.label:SetPoint("RIGHT", -40, 0)
    r.label:SetJustifyH("LEFT")
    r.label:SetWordWrap(false)
    r.count = r:CreateFontString(nil, "OVERLAY", "NumberFontNormalSmall")
    r.count:SetPoint("RIGHT", -8, 0)
    r.count:SetJustifyH("RIGHT")
    r.item = false
    r:SetScript("OnClick", function(self)
      local it = self.item
      if not (it and it.id ~= nil) then return end
      f:Select(it.id)
      if type(f.onSelect) == "function" then f.onSelect(it.id) end
    end)
    f.rows[i] = r
    return r
  end

  local function draw()
    for i, r in ipairs(f.rows) do
      local it = f.items[i]
      r:SetShown(it ~= nil)
      r.item = it or false
      if it then
        local head = it.section ~= nil
        local on = (not head) and f.selected ~= false and it.id == f.selected
        r.sel:SetShown(on)
        r.bar:SetShown(on)
        r.hl:SetAlpha(head and 0 or 0.25)
        if head then
          r.label:SetFontObject(FONT.header)
          r.label:SetText(tostring(it.section):upper())
          paint(r.label, "gold")
          r.count:SetText("")
        else
          r.label:SetFontObject(FONT.body)
          r.label:SetText(it.name or "")
          paint(r.label, "white")
          r.count:SetText(it.count ~= nil and tostring(it.count) or "")
          paint(r.count, "grey")
        end
      end
    end
  end

  f.SetItems = function(self, items)
    self.items = items or {}
    for i = 1, #self.items do row(i) end
    draw()
  end
  f.Select = function(self, id)
    self.selected = id == nil and false or id
    draw()
  end
  return f
end

-- ---------------------------------------------------------------- table

local ARROW, CUR, CHECK = "Interface\\Buttons\\UI-SortArrow", "Interface\\ChatFrame\\ChatFrameExpandArrow",
                          "Interface\\RaidFrame\\ReadyCheck-Ready"

local function before(a, b, key, asc)
  local va, vb = a.row[key], b.row[key]
  if va == vb then return a.i < b.i end
  if va == nil then return false end                     -- empty cells last, either way
  if vb == nil then return true end
  if type(va) ~= "number" or type(vb) ~= "number" then va, vb = tostring(va):lower(), tostring(vb):lower() end
  if va == vb then return a.i < b.i end
  if asc then return va < vb end
  return va > vb
end

function K.Table(parent, columns, visible)
  visible = visible or 10
  local t = CreateFrame("Frame", nil, parent)
  t.kitKind, t.columns, t.visible = "Table", columns, visible
  t.heads, t.rows, t.data, t.sorted = {}, {}, {}, {}
  t.sortKey, t.sortAsc, t.offset, t.selected = false, true, 0, false
  t.onRowClick, t.onRowEnter = false, false
  t:SetHeight(HEAD + visible * ROW)
  local hasIcon = false
  for _, c in ipairs(columns) do if c.icon then hasIcon = true end end
  local lead = hasIcon and 40 or 20                      -- the first column: mark (16) + 4, icon (16) + 4

  local x = 0
  for i, c in ipairs(columns) do
    c.x = x
    c.inner = i == 1 and lead or 0
    x = x + (c.width or 80) + 8
  end

  -- the header: small, upper case, dimmed gold; a click sorts (again: the other way)
  for i, c in ipairs(columns) do
    local h = CreateFrame("Button", nil, t)
    h:SetPoint("TOPLEFT", c.x, 0)
    h:SetSize(c.width or 80, ROW)
    local right = c.align == "RIGHT"
    h.label = h:CreateFontString(nil, "OVERLAY", FONT.header)
    h.label:SetJustifyH(right and "RIGHT" or "LEFT")
    if right then h.label:SetPoint("RIGHT", 0, 0) else h.label:SetPoint("LEFT", c.inner, 0) end
    h.label:SetText(tostring(c.title or ""):upper())
    local r, g, b = K.color("gold")
    h.label:SetTextColor(r * 0.8, g * 0.8, b * 0.8)
    h.arrow = h:CreateTexture(nil, "ARTWORK")
    h.arrow:SetTexture(ARROW)
    h.arrow:SetSize(8, 8)
    if right then h.arrow:SetPoint("RIGHT", h.label, "LEFT", -4, 0) else h.arrow:SetPoint("LEFT", h.label, "RIGHT", 4, 0) end
    h.arrow:Hide()
    h.key = c.key
    h:SetScript("OnClick", function()
      if t.sortKey == c.key then t:Sort(c.key, not t.sortAsc) else t:Sort(c.key, true) end
    end)
    t.heads[i] = h
  end
  t.line = t:CreateTexture(nil, "ARTWORK")
  t.line:SetHeight(1)
  t.line:SetPoint("TOPLEFT", 0, -ROW)
  t.line:SetPoint("TOPRIGHT", 0, -ROW)
  local gr, gg, gb = K.color("gold")
  t.line:SetColorTexture(gr, gg, gb, 0.5)

  for i = 1, visible do
    local r = CreateFrame("Button", nil, t)
    r:SetHeight(ROW)
    r:SetPoint("TOPLEFT", 0, -HEAD - (i - 1) * ROW)
    r:SetPoint("TOPRIGHT", -BAR, -HEAD - (i - 1) * ROW)
    r:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    r.alt = r:CreateTexture(nil, "BACKGROUND")
    r.alt:SetAllPoints()
    r.alt:SetColorTexture(1, 1, 1, 0.04)
    r.sel = r:CreateTexture(nil, "BORDER")
    r.sel:SetAllPoints()
    r.sel:SetTexture(HL)
    r.sel:SetBlendMode("ADD")
    r.sel:SetAlpha(0.5)
    r.hl = r:CreateTexture(nil, "HIGHLIGHT")
    r.hl:SetAllPoints()
    r.hl:SetTexture(HL)
    r.hl:SetBlendMode("ADD")
    r.hl:SetAlpha(0.25)
    r:SetHighlightTexture(r.hl)
    r.cur = r:CreateTexture(nil, "ARTWORK")
    r.cur:SetTexture(CUR)
    r.cur:SetSize(16, 16)
    r.cur:SetPoint("LEFT", 0, 0)
    r.check = r:CreateTexture(nil, "ARTWORK")
    r.check:SetTexture(CHECK)
    r.check:SetSize(16, 16)
    r.check:SetPoint("LEFT", 0, 0)
    r.check:SetDesaturated(true)                         -- grey: green is for money only
    r.icon = r:CreateTexture(nil, "ARTWORK")
    r.icon:SetSize(16, 16)
    r.icon:SetPoint("LEFT", 20, 0)
    r.icon:SetShown(hasIcon)
    r.cells = {}
    for _, c in ipairs(columns) do
      local right = c.align == "RIGHT"
      local fs
      if c.money then fs = K.Money(r, { signed = c.signed, justify = right and "RIGHT" or "LEFT" })
      else
        fs = r:CreateFontString(nil, "OVERLAY", right and FONT.number or FONT.body)
        fs:SetJustifyH(right and "RIGHT" or "LEFT")
        fs:SetWordWrap(false)
      end
      fs:SetPoint("LEFT", c.x + c.inner, 0)
      fs:SetWidth((c.width or 80) - c.inner)
      r.cells[c.key] = fs
    end
    r.data, r.index = false, 0
    r:SetScript("OnClick", function(self, button)
      if self.data and type(t.onRowClick) == "function" then t.onRowClick(self.data, self.index, button) end
    end)
    r:SetScript("OnEnter", function(self)
      if self.data and type(t.onRowEnter) == "function" then t.onRowEnter(self.data, self) end
    end)
    r:SetScript("OnLeave", function(self) K.Untip(self) end)
    t.rows[i] = r
  end

  -- the scroll bar: a native slider with the game's knob and arrow buttons, shown once the rows overflow
  local bar = CreateFrame("Slider", nil, t)
  t.bar = bar
  bar:SetOrientation("VERTICAL")
  bar:SetWidth(16)
  bar:SetPoint("TOPRIGHT", 0, -HEAD - 16)
  bar:SetPoint("BOTTOMRIGHT", 0, 16)
  bar:SetThumbTexture("Interface\\Buttons\\UI-ScrollBar-Knob")
  bar:SetValueStep(1)
  if bar.SetObeyStepOnDrag then bar:SetObeyStepOnDrag(true) end
  bar:SetMinMaxValues(0, 0)
  local function arrow(dir)
    return function(b)
      local base = "Interface\\Buttons\\UI-ScrollBar-Scroll" .. dir .. "Button-"
      b:SetNormalTexture(base .. "Up")
      b:SetPushedTexture(base .. "Down")
      b:SetDisabledTexture(base .. "Disabled")
      b:SetHighlightTexture(base .. "Highlight", "ADD")
    end
  end
  local up = make("Button", bar, { "UIPanelScrollUpButtonTemplate" }, arrow("Up"))
  up:SetSize(16, 16)
  up:SetPoint("BOTTOM", bar, "TOP", 0, 0)
  up:SetScript("OnClick", function() t:Scroll(t.offset - 1) end)
  local down = make("Button", bar, { "UIPanelScrollDownButtonTemplate" }, arrow("Down"))
  down:SetSize(16, 16)
  down:SetPoint("TOP", bar, "BOTTOM", 0, 0)
  down:SetScript("OnClick", function() t:Scroll(t.offset + 1) end)
  bar.up, bar.down = up, down
  local moving = false
  bar:SetScript("OnValueChanged", function(_, v)
    if moving then return end
    t:Scroll(math.floor((tonumber(v) or 0) + 0.5))
  end)
  t:EnableMouseWheel(true)
  t:SetScript("OnMouseWheel", function(self, delta) self:Scroll(self.offset - delta) end)

  local function draw()
    local n = #t.sorted
    local last = math.max(0, n - visible)
    t.offset = math.max(0, math.min(t.offset, last))
    bar:SetShown(n > visible)
    moving = true
    bar:SetMinMaxValues(0, last)
    bar:SetValue(t.offset)
    moving = false
    up:SetEnabled(t.offset > 0)
    down:SetEnabled(t.offset < last)
    for _, h in ipairs(t.heads) do
      local on = t.sortKey ~= false and h.key == t.sortKey
      h.arrow:SetShown(on)
      if on then
        if t.sortAsc then h.arrow:SetTexCoord(0, 0.5625, 1, 0) else h.arrow:SetTexCoord(0, 0.5625, 0, 1) end
      end
    end
    for i, r in ipairs(t.rows) do
      local k = t.offset + i
      local d = t.sorted[k]
      r.data, r.index = d or false, d and k or 0
      r:SetShown(d ~= nil)
      if d then
        local done = d.state == "done"
        r.alt:SetShown(k % 2 == 0)
        r.sel:SetShown(t.selected ~= false and d == t.selected)
        r.cur:SetShown(d.state == "current")
        r.check:SetShown(done)
        if hasIcon then
          r.icon:SetTexture(d.icon or QUESTION)
          r.icon:SetDesaturated(done)
        end
        for _, c in ipairs(columns) do
          local fs, v = r.cells[c.key], d[c.key]
          if c.money then fs:SetValue(v)
          elseif v == nil then fs:SetText("")
          else fs:SetText(c.format and c.format(v) or tostring(v)) end
          if done then paint(fs, "grey")
          elseif c.icon then paint(fs, "quality", d.quality)
          elseif not c.money then paint(fs, "white") end
        end
      end
    end
  end

  local function resort()
    local list = {}
    for i, row in ipairs(t.data) do list[i] = { row = row, i = i } end
    if t.sortKey ~= false then
      local key, asc = t.sortKey, t.sortAsc
      table.sort(list, function(a, b) return before(a, b, key, asc) end)
    end
    t.sorted = {}
    for i, x in ipairs(list) do t.sorted[i] = x.row end
  end

  t.SetRows = function(self, rows)
    self.data = rows or {}
    resort()
    draw()
  end
  t.Sort = function(self, key, asc)
    self.sortKey, self.sortAsc = key or false, asc ~= false
    resort()
    draw()
  end
  t.Select = function(self, row)
    self.selected = row or false
    draw()
  end
  t.Scroll = function(self, o)
    self.offset = tonumber(o) or 0
    draw()
  end
  draw()
  return t
end

-- ---------------------------------------------------------------- switch

function K.Switch(parent, items)
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.words, f.onSelect = "Switch", {}, false
  f.selected = items[1] and items[1].id or false
  local x = 0
  for i, it in ipairs(items) do
    if i > 1 then
      local sep = K.Text(f, "hint", "||")               -- "|" (a bar is written twice in the game's texts)
      sep:SetPoint("LEFT", x, 0)
      x = x + 12
    end
    local b = CreateFrame("Button", nil, f)
    b.id = it.id
    b.label = b:CreateFontString(nil, "OVERLAY", FONT.body)
    b.label:SetPoint("LEFT", 0, 0)
    b.label:SetText(it.label)
    local px = b.label:GetStringWidth()
    local w = tonumber(px) and width4(px, 24) or 48
    b:SetSize(w, 16)
    b:SetPoint("LEFT", x, 0)
    b.line = b:CreateTexture(nil, "ARTWORK")
    b.line:SetHeight(1)
    b.line:SetPoint("BOTTOMLEFT", 0, 0)
    b.line:SetPoint("BOTTOMRIGHT", 0, 0)
    b.line:SetColorTexture(K.color("gold"))
    b:SetScript("OnClick", function()
      f:Select(it.id)
      if type(f.onSelect) == "function" then f.onSelect(it.id) end
    end)
    b:SetScript("OnEnter", function(self) if self.id ~= f.selected then paint(self.label, "white") end end)
    b:SetScript("OnLeave", function() f:Select(f.selected) end)
    f.words[i] = b
    x = x + w + 12
  end
  f:SetSize(math.max(x - 12, 4), 16)
  f.Select = function(self, id)
    self.selected = id
    for _, b in ipairs(self.words) do
      local on = b.id == id
      b.line:SetShown(on)
      paint(b.label, on and "gold" or "grey")
    end
  end
  f:Select(f.selected)
  return f
end

-- ---------------------------------------------------------------- item card

function K.ItemCard(parent, width)
  width = width or 412
  local c = K.Inset(parent)
  c.kitKind = "ItemCard"
  c:SetSize(width, 128)
  c.itemId = false
  c.icon = c:CreateTexture(nil, "ARTWORK")
  c.icon:SetSize(32, 32)
  c.icon:SetPoint("TOPLEFT", 8, -8)
  c.status = K.Status(c, "", "off")
  c.status:SetPoint("RIGHT", c, "TOPRIGHT", -8, -24)
  c.name = K.Text(c, "body", "")
  c.name:SetPoint("LEFT", c.icon, "RIGHT", 8, 0)
  c.name:SetPoint("RIGHT", c, "TOPRIGHT", -96, -24)
  c.name:SetWordWrap(false)
  local colw = math.floor((width - 16) / 12) * 4         -- three columns, each a multiple of 4
  c.cells = {}
  for k = 1, 6 do
    local cell = CreateFrame("Frame", nil, c)
    cell:SetSize(colw, ROW)
    cell:SetPoint("TOPLEFT", 8 + ((k - 1) % 3) * colw, -48 - math.floor((k - 1) / 3) * ROW)
    cell.label = K.Text(cell, "hint", "")
    cell.label:SetPoint("LEFT", 0, 0)
    cell.value = K.Text(cell, "body", "")
    cell.value:SetPoint("LEFT", cell.label, "RIGHT", 4, 0)
    cell.money = K.Money(cell, { justify = "LEFT" })
    cell.money:SetPoint("LEFT", cell.label, "RIGHT", 4, 0)
    cell:Hide()
    c.cells[k] = cell
  end
  c.youGetLabel = K.Text(c, "hint", L().youGet)
  c.youGetLabel:SetPoint("LEFT", c, "TOPLEFT", 8, -108)
  c.youGet = K.Money(c, { font = "large", signed = false, justify = "LEFT" })
  c.youGet:SetPoint("LEFT", c.youGetLabel, "RIGHT", 8, 0)
  c.edit = K.Button(c, "secondary", L().edit)
  c.edit:SetPoint("RIGHT", c, "TOPRIGHT", -8, -108)

  c.SetItem = function(self, id)
    self.itemId = id or false
    if not id then
      self.icon:SetTexture(nil)
      self.name:SetText("")
      return
    end
    local name, q, icon = K.ItemInfo(id)
    self.icon:SetTexture(icon)
    self.name:SetText(name)
    paint(self.name, "quality", q)
  end
  c.SetStatus = function(self, word, tone) self.status:Set(word, tone) end
  c.SetFields = function(self, list)
    for k, cell in ipairs(self.cells) do
      local f = list and list[k]
      cell:SetShown(f ~= nil)
      if f then
        cell.label:SetText(tostring(f.label or "") .. ":")
        cell.value:SetShown(not f.money)
        cell.money:SetShown(f.money == true)
        if f.money then cell.money:SetValue(f.value)
        else
          cell.value:SetFontObject(type(f.value) == "number" and FONT.number or FONT.body)
          cell.value:SetText(f.value ~= nil and tostring(f.value) or "")
        end
      end
    end
  end
  c.SetYouGet = function(self, copper) self.youGet:SetValue(copper) end
  return c
end

-- ---------------------------------------------------------------- fields

local function inputBox(parent, w, letters)
  local e = make("EditBox", parent, { "InputBoxTemplate" })
  e:SetSize(w, ROW)
  e:SetAutoFocus(false)
  e:SetNumeric(true)
  e:SetMaxLetters(letters)
  e:SetJustifyH("RIGHT")
  return e
end

local COIN = { gold = "Interface\\MoneyFrame\\UI-GoldIcon", silver = "Interface\\MoneyFrame\\UI-SilverIcon",
               copper = "Interface\\MoneyFrame\\UI-CopperIcon" }
local UNITS = { "gold", "silver", "copper" }

function K.MoneyField(parent, opts)
  opts = opts or {}
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.boxes, f.icons, f.snap = "MoneyField", {}, {}, false
  local retail = opts.retail
  if retail == nil then retail = isRetail() end
  f.retail = retail and true or false                    -- Retail: whole silver only, no copper box
  local prev
  for _, k in ipairs(UNITS) do
    local b = inputBox(f, k == "gold" and 48 or 28, k == "gold" and 7 or 2)
    if prev then b:SetPoint("LEFT", prev, "RIGHT", 8, 0) else b:SetPoint("LEFT", 4, 0) end
    local icon = f:CreateTexture(nil, "ARTWORK")
    icon:SetTexture(COIN[k])
    icon:SetSize(12, 12)
    icon:SetPoint("LEFT", b, "RIGHT", 4, 0)
    f.boxes[k], f.icons[k], prev = b, icon, icon
  end
  f.boxes.copper:SetShown(not f.retail)
  f.icons.copper:SetShown(not f.retail)
  f:SetSize(f.retail and 128 or 172, 24)

  local function fill(c)
    local B = f.boxes
    if not c then
      for _, k in ipairs(UNITS) do B[k]:SetText("") end
      return
    end
    local g, s = math.floor(c / 10000), math.floor(c / 100) % 100
    B.gold:SetText(g > 0 and tostring(g) or "")
    B.silver:SetText((g > 0 or s > 0) and tostring(s) or "")
    B.copper:SetText(tostring(c % 100))
  end
  local function blur() for _, k in ipairs(UNITS) do if f.boxes[k]:HasFocus() then f.boxes[k]:ClearFocus() end end end

  f.GetValue = function()
    local B = f.boxes
    local g, s = B.gold:GetText() or "", B.silver:GetText() or ""
    local c = f.retail and "" or (B.copper:GetText() or "")
    if g == "" and s == "" and c == "" then return nil end
    return (tonumber(g) or 0) * 10000 + (tonumber(s) or 0) * 100 + (tonumber(c) or 0)
  end
  f.SetValue = function(self, c)
    c = tonumber(c)
    self.snap = c or false
    fill(c)
  end
  f.Focus = function(self)
    self.boxes.gold:SetFocus()
    self.boxes.gold:HighlightText()
  end
  local order = f.retail and { "gold", "silver" } or UNITS
  for i, k in ipairs(order) do
    local b = f.boxes[k]
    b:SetScript("OnEnterPressed", function()
      local v = f.GetValue()
      f.snap = v or false
      blur()
      if opts.onApply then ns.safe(opts.onApply, v) end
    end)
    b:SetScript("OnEscapePressed", function()
      fill(f.snap or nil)
      blur()
      if opts.onCancel then ns.safe(opts.onCancel) end
    end)
    b:SetScript("OnTabPressed", function()
      local nx = f.boxes[order[i % #order + 1]]
      nx:SetFocus()
      nx:HighlightText()
    end)
  end
  return f
end

function K.QtyField(parent, opts)
  opts = opts or {}
  local f = CreateFrame("Frame", nil, parent)
  f.kitKind, f.snap, f.maxValue = "QtyField", false, opts.max or false
  f.box = inputBox(f, 44, 6)
  f.box:SetPoint("LEFT", 4, 0)
  f.max = K.Button(f, "text", L().max)
  f.max:SetPoint("LEFT", f.box, "RIGHT", 8, 0)
  f:SetSize(100, 24)
  f.GetValue = function() return tonumber(f.box:GetText() or "") end
  f.SetValue = function(self, n)
    n = tonumber(n)
    self.snap = n or false
    self.box:SetText(n and tostring(n) or "")
  end
  f.SetMax = function(self, n)
    self.maxValue = tonumber(n) or false
    self.max:SetDisabled(not self.maxValue)
  end
  f.Focus = function(self)
    self.box:SetFocus()
    self.box:HighlightText()
  end
  local function apply(v)
    f.snap = v or false
    if f.box:HasFocus() then f.box:ClearFocus() end
    if opts.onApply then ns.safe(opts.onApply, v) end
  end
  f.box:SetScript("OnEnterPressed", function() apply(f.GetValue()) end)
  f.box:SetScript("OnEscapePressed", function()
    f.box:SetText(f.snap and tostring(f.snap) or "")
    f.box:ClearFocus()
    if opts.onCancel then ns.safe(opts.onCancel) end
  end)
  f.max:SetScript("OnClick", function()
    if not f.maxValue then return end
    f.box:SetText(tostring(f.maxValue))
    apply(f.maxValue)
  end)
  f:SetMax(f.maxValue)
  return f
end

function K.Field(parent, kind, opts)
  if kind == "qty" then return K.QtyField(parent, opts) end
  return K.MoneyField(parent, opts)
end

-- ---------------------------------------------------------------- progress, empty state

function K.Progress(parent)
  local b = CreateFrame("StatusBar", nil, parent)
  b.kitKind = "Progress"
  b:SetHeight(16)
  b:SetStatusBarTexture("Interface\\TargetingFrame\\UI-StatusBar")
  local r, g, bl = K.color("gold")
  b:SetStatusBarColor(r * 0.7, g * 0.7, bl * 0.7)
  b.bg = b:CreateTexture(nil, "BACKGROUND")
  b.bg:SetAllPoints()
  b.bg:SetColorTexture(0, 0, 0, 0.5)
  b.text = b:CreateFontString(nil, "OVERLAY", FONT.small)
  b.text:SetPoint("CENTER", 0, 0)
  b.text:SetJustifyH("CENTER")
  b:SetMinMaxValues(0, 1)
  b:SetValue(0)
  b.Set = function(self, done, total, text)
    done, total = tonumber(done) or 0, math.max(tonumber(total) or 0, 0)
    local top = math.max(total, 1)
    self:SetMinMaxValues(0, top)
    self:SetValue(math.min(done, top))
    self.text:SetText(text or (L().progress or "%d / %d"):format(done, total))
  end
  return b
end

function K.EmptyState(parent, status, title, sentence, buttonLabel, onClick)
  local e = K.Inset(parent)
  e.kitKind = "EmptyState"
  e.status = K.Status(e, status or L().idle or "idle", "off")
  e.status:SetPoint("TOPRIGHT", -8, -8)
  e.title = K.Text(e, "body", title)
  e.title:SetPoint("TOPLEFT", 8, -8)
  e.text = K.Text(e, "grey", sentence)
  e.text:SetPoint("TOPLEFT", e.title, "BOTTOMLEFT", 0, -4)
  e.text:SetPoint("RIGHT", e, "RIGHT", -8, 0)
  e.button = K.Button(e, "secondary", buttonLabel, function() if onClick then ns.safe(onClick) end end)
  e.button:SetPoint("TOPLEFT", e.text, "BOTTOMLEFT", 0, -8)
  return e
end

-- ---------------------------------------------------------------- building a screen safely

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
    if msg ~= last then
      last = msg
      print("|cffff8844FMI Tracker|r: " .. msg)
    else
      print("|cffff8844FMI Tracker|r: " .. (L().stillFailing or "still failing: see the line above"))
    end
    return nil
  end
end
