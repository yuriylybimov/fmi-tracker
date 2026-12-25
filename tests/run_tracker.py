"""Runs the addon (the .lua files of PriceHead.toc, in its order) in Lua (lupa) against a tiny fake of the WoW API.
Not a replacement for the game: it checks the logic of the addon (mail invoices, vendor diffs, expenses, dedupe)."""
import sys
from pathlib import Path
from lupa.lua51 import LuaRuntime          # the game's version of Lua

ROOT = Path(__file__).resolve().parents[1]


def toc_files():
    """The Lua files of the addon in the order the game loads them (the lines of PriceHead.toc that end in .lua)."""
    lines = (ROOT / 'PriceHead.toc').read_text(encoding='utf-8').splitlines()
    return [ln.strip() for ln in lines if ln.strip().endswith('.lua') and not ln.lstrip().startswith('#')]


SOURCES = {name: (ROOT / name).read_text(encoding='utf-8') for name in toc_files()}
SRC = '\n'.join(SOURCES.values())          # every file, for tests that look for a text in the addon

PRELUDE = r'''
WOW_PROJECT_ID = 18
NUM_BAG_SLOTS = 4
_t = 1000000
_events, _scripts, _hooks = {}, {}, {}
_money = 100000
_bags = {}          -- itemId -> count (all in bag 0)
_mail = {}          -- list of {sender, subject, money, daysLeft, invoice = {...}, link}
_timers = {}
function GetServerTime() return _t end
function GetTime() return _t end
function date(how, t) return os.date(how, math.floor(t)) end      -- a global in the game, in the computer's own time zone
time = os.time                                                    -- the same: a calendar date to a moment, or the present
function UnitFullName() return "Torak", "Gorehowl" end
_npc = "Horde"      -- the auctioneer's side (UnitFactionGroup("npc")); nil = a neutral auction house
function UnitFactionGroup(unit) if unit == "npc" then return _npc, _npc end return "Horde", "Horde" end
_region = 3         -- GetCurrentRegion(): 1 us, 2 kr, 3 eu, 4 tw, 5 cn
function GetCurrentRegion() return _region end
function UnitName() return "Torak" end
function GetNormalizedRealmName() return "Realm" end
function UnitLevel() return 12 end
function UnitClass() return "Warrior", "WARRIOR" end
function GetMoney() return _money end
_said = {}
function print(...) local t = {} for i = 1, select('#', ...) do t[#t + 1] = tostring(select(i, ...)) end _said[#_said + 1] = table.concat(t, ' ') end
AUCTION_WON_MAIL_SUBJECT = "Auction won: %s"
AUCTION_SOLD_MAIL_SUBJECT = "Auction successful: %s"
AUCTION_EXPIRED_MAIL_SUBJECT = "Auction expired: %s"
AUCTION_REMOVED_MAIL_SUBJECT = "Auction cancelled: %s"
C_Timer = { After = function(sec, fn) table.insert(_timers, fn) end }
C_Item = {
  GetItemInfoInstant = function(x) if type(x) == "number" then return x end
    if x == "Copper Ore" then return 2770 end
    if type(x) == "string" and x:find("item:2589") then return 2589 end
    return nil end,
  GetItemNameByID = function(id) return ({[2770]="Copper Ore",[2589]="Linen Cloth"})[id] end,
  GetItemInfo = function(id) return (type(id) == "string" and _names[id]) or "n", "l", 1, 1, 1, "c", "s", 20, "", 0, ({[2770]=10,[2589]=13})[id] or 0 end,
}
_names = {}         -- link -> full item name (GetItemInfo of a variant's link)
-- Slot-level bags (Post.lua, Scan.lua): _slots[bag][slot] = {id, n, link, bound, ilvl, suffix, q (quality, 1 by default)}. A bag listed here is read
-- from _slots; the others (bag 0 by default) from _bags / _bank as before.
_slots = {}
C_Container = {
  GetContainerNumSlots = function(bag) if bag == 0 or _slots[bag] then return 40 end if _bank[bag] then return 40 end return 0 end,
  GetContainerItemInfo = function(bag, slot)
    if _slots[bag] then
      local s = _slots[bag][slot]
      return s and { itemID = s.id, stackCount = s.n or 1, hyperlink = s.link or _links[s.id], isBound = s.bound or false,
                     hasNoValue = s.worthless or false, quality = s.q or 1 }
    end
    local src = bag == 0 and _bags or _bank[bag]
    local i = 0
    for id, n in pairs(src or {}) do i = i + 1; if i == slot then return { itemID = id, stackCount = n, hyperlink = _links[id] } end end
    return nil
  end,
}
function GetInboxNumItems() return #_mail, _mail_total or #_mail end  -- _mail_total: mails waiting on the server too
function GetInboxHeaderInfo(i) local m = _mail[i]; return "p", "s", m.sender, m.subject, m.money, m.cod or 0, m.daysLeft end
function GetInboxText(i) if _mail[i].hide then return nil end return "", "", false, (_mail[i].invoice ~= nil) and not _mail[i].flagfalse end
function GetInboxInvoiceInfo(i)
  local v = _mail[i].invoice; if not v or _mail[i].hide then return nil end
  return v.type, v.name, v.player, v.bid, v.buyout, v.deposit, v.cut, 0, 0, 0, v.count
end
function GetInboxItemLink(i, n) return _mail[i].link end
Enum = { BagIndex = { Backpack = 0, Bag_1 = 1, Bag_2 = 2, Bag_3 = 3, Bag_4 = 4, ReagentBag = 5, CharacterBankTab_1 = 6, CharacterBankTab_2 = 7, AccountBankTab_1 = 12, Keyring = -2 }, BankType = { Character = 0, Guild = 1, Account = 2 } }
_bank = {}          -- bagId -> {itemId -> count} while the bank is open
_links = {}
function GetInboxItem(i, j) local m = _mail[i]; local a = m.atts and m.atts[j] or (j == 1 and m.att) or nil; if a then return "n", a[1], "t", a[2] end end
function TakeInboxItem(i, j) end   -- the server answers later: setmoney / MAIL_INBOX_UPDATE in the test
function AutoLootMailItem(i) end
function TakeInboxMoney(i) end
function DeleteInboxItem(i) end
_letter = 0         -- the gold in the mail being written
function SetSendMailMoney(copper) _letter = copper end
function GetSendMailMoney() return _letter end
function SendMail(to, subject, body) end   -- answered by the test: setmoney, MAIL_SEND_SUCCESS, MAIL_FAILED
C_Bank = { DepositMoney = function(bank, copper) end, WithdrawMoney = function(bank, copper) end }
function GetRepairAllCost() return _repair or 0, true end      -- tests set _repair
function RepairAllItems() end
function BuyMerchantItem() end
function TakeTaxiNode() end
function BuyTrainerService() end
-- any widget: unknown methods do nothing (CreateFontString gives another widget); OnEvent of the addon frame is kept
_reloads, _combat, _instance = 0, false, false
function ReloadUI() _reloads = _reloads + 1 end
function InCombatLockdown() return _combat end
function IsInInstance() return _instance, _instance and "party" or "none" end
-- A widget remembers what the screen tests read: text (every text ever set is also in _texts), shown, enabled, focus,
-- highlight lock, text and vertex colour, its scripts (in _h; OnEvent of the addon frame goes to _scripts) and its
-- parent. Show/Hide run OnShow/OnHide when the state changes. Any other method does nothing.
_texts = {}
local M, WMT = {}, {}
WMT.__index = function(t, k)
  local m = M[k]
  if m ~= nil then return m end
  if type(k) == "string" and k:sub(1, 1) == "_" then return nil end     -- the fake's own fields: unset is nil
  return function() end
end
local function widget(kind, parent, template)
  local w = setmetatable({ _kind = kind or "Frame", _parent = parent, _template = template, _shown = true, _enabled = true,
                           _h = {} }, WMT)
  if getmetatable(parent) == WMT then parent._kids = parent._kids or {}; table.insert(parent._kids, w) end
  return w
end
function is_widget(x) return type(x) == "table" and getmetatable(x) == WMT end
function M.CreateFontString(self, name, layer, template)
  local w = widget("FontString", self, template); w._layer, w._sublevel = layer, 0; return w
end
function M.CreateTexture(self, name, layer, template, sublevel)
  local w = widget("Texture", self, template); w._layer, w._sublevel = layer, sublevel or 0; return w
end
function M.SetDrawLayer(self, layer, sublevel) self._layer, self._sublevel = layer, sublevel or 0 end
function M.SetText(self, t)
  self._text = t
  if t ~= nil and tostring(t) ~= "" then _texts[#_texts + 1] = tostring(t) end
end
function M.SetFormattedText(self, f, ...) M.SetText(self, f:format(...)) end
function M.GetText(self) return self._text end
function M.Show(self) local was = self._shown; self._shown = true; if not was and self._h.OnShow then self._h.OnShow(self) end end
function M.Hide(self) local was = self._shown; self._shown = false; if was and self._h.OnHide then self._h.OnHide(self) end end
function M.SetShown(self, b) if b then self:Show() else self:Hide() end end
function M.IsShown(self) return self._shown end
function M.IsVisible(self)
  if not self._shown then return false end
  if is_widget(self._parent) then return self._parent:IsVisible() end
  return true
end
function M.Enable(self) self._enabled = true end
function M.Disable(self) self._enabled = false end
function M.SetEnabled(self, b) self._enabled = b and true or false end
function M.IsEnabled(self) return self._enabled end
function M.SetScript(self, name, fn) if name == "OnEvent" and self._kind ~= "EditBox" then _scripts[name] = fn else self._h[name] = fn end end
function M.GetScript(self, name) return self._h[name] end
function M.HookScript(self, name, fn)
  local old = self._h[name]
  self._h[name] = function(...) if old then old(...) end fn(...) end
end
function M.RegisterEvent(self, e) _events[e] = true end
function M.SetTextColor(self, r, g, b) self._color = { r, g, b } end
function M.SetVertexColor(self, r, g, b) self._vertex = { r, g, b } end
function M.GetNormalTexture(self) self._normal = self._normal or widget("Texture", self); return self._normal end
-- a button's font string holds the button's text (as in the game), so its width can be measured
function M.GetFontString(self) self._fs = self._fs or widget("FontString", self); self._fs._text = self._text; return self._fs end
function M.IsObjectType(self, t) return t == "Frame" or t == self._kind end
function M.GetObjectType(self) return self._kind end
function M.GetParent(self) return self._parent end
function M.SetParent(self, p) self._parent = p end
function M.SetAlpha(self, a) self._alpha = a end
function M.SetTexture(self, t) self._tex = t end
function M.GetAlpha(self) return self._alpha or 1 end
function M.SetPoint(self, ...) self._points = self._points or {}; self._points[#self._points + 1] = { ... } end
function M.ClearAllPoints(self) self._points = {} end
function M.GetStringHeight(self) return self._font and rawget(self._font, "_size0") or 14 end
function M.HasFocus(self) return self._focus or false end
_focused = nil      -- one edit box has the keyboard at a time, as in the game: focusing one takes it from the other
function M.SetFocus(self)
  if _focused and _focused ~= self and _focused._focus then _focused:ClearFocus() end
  self._focus = true
  _focused = self
  if self._h.OnEditFocusGained then self._h.OnEditFocusGained(self) end
end
function M.ClearFocus(self)
  local had = self._focus
  self._focus = false
  if _focused == self then _focused = nil end
  if had and self._h.OnEditFocusLost then self._h.OnEditFocusLost(self) end
end
function M.SetMaxLetters(self, n) self._max = n end
function M.LockHighlight(self) self._locked = true end
function M.UnlockHighlight(self) self._locked = false end
function M.GetID(self) return self._id end
function M.SetID(self, id) self._id = id end
-- what the UI kit's tests read (UI/Kit.lua): sizes, alignment, fonts, texture state and a slider's or bar's value
-- a size change runs OnSizeChanged, as in the game; relayout(f) sizes f's children from their anchors (below)
local function sized(self, w, h)
  local ow, oh = self._width, self._height
  self._width, self._height = w, h
  if (ow ~= w or oh ~= h) and self._h.OnSizeChanged then self._h.OnSizeChanged(self, w, h) end
end
function M.SetSize(self, w, h) sized(self, w, h) end
function M.SetWidth(self, w) sized(self, w, self._height) end
function M.IsMouseOver(self) return self._over or false end          -- tests set it
function M.GetEffectiveScale(self) return 1 end
function M.GetTop(self) return self._top or 0 end
_mouse = { 0, 0 }
function GetCursorPosition() return _mouse[1], _mouse[2] end
ChatFontNormal, GameTooltipText, GameTooltipHeaderText = widget("Font"), widget("Font"), widget("Font")
function M.SetHeight(self, h) sized(self, self._width, h) end
function M.GetWidth(self) return self._width or 0 end
function M.GetHeight(self) return self._height or 0 end
-- about 7 px a character and 14 px a coin icon, colour codes left out: enough to fit columns to their values
function M.GetStringWidth(self)
  local s = tostring(self._text or "")
  local icons
  s, icons = s:gsub("|T.-|t", "")
  s = s:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("||", "|")
  return #s * 7 + icons * 14
end
function M.SetResizable(self, b) self._resizable = b end
function M.SetStatusBarTexture(self, t) self._bartex = t end
function M.SetStatusBarColor(self, ...) self._barcolor = { ... } end
function M.SetAllPoints(self, to) self._all = to or true end
local function stateTex(slot) return function(self) self[slot] = self[slot] or widget("Texture", self); return self[slot] end end
M.GetPushedTexture, M.GetDisabledTexture = stateTex("_pushed"), stateTex("_disabledTex")
M.GetHighlightTexture = stateTex("_highlightTex")
function M.SetResizeBounds(self, ...) self._bounds = { ... } end
-- The game's layout, for the simple case: a child anchored by its own corners or edges to the same points of its
-- parent (SetPoint("TOPLEFT", 8, -8) and SetPoint("BOTTOMRIGHT", -8, 8)) gets the size those anchors give it.
function relayout(f)
  for _, k in ipairs(f._kids or {}) do
    local left, right, top, bottom
    for _, p in ipairs(k._points or {}) do
      local point, x, y = p[1], p[2], p[3]
      local ok = type(x) == "number" or x == nil
      if not ok and (p[2] == f or p[2] == nil) and (p[3] == point or p[3] == nil) then ok, x, y = true, p[4], p[5] end
      if ok and type(point) == "string" then
        x, y = x or 0, y or 0
        if point:find("LEFT") then left = x end
        if point:find("RIGHT") then right = x end
        if point:find("TOP") then top = y end
        if point:find("BOTTOM") then bottom = y end
      end
    end
    local w, h = k._width, k._height
    if left and right then w = (f._width or 0) - left + right end
    if top and bottom then h = (f._height or 0) + top - bottom end
    if w ~= k._width or h ~= k._height then k:SetSize(w, h) end
    relayout(k)
  end
end
function M.SetJustifyH(self, j) self._justify = j end
function M.SetFontObject(self, f) self._font = f end
local function font(slot) return function(self, f) self._fonts = self._fonts or {}; self._fonts[slot] = f end end
M.SetNormalFontObject, M.SetHighlightFontObject, M.SetDisabledFontObject = font("normal"), font("highlight"), font("disabled")
function M.SetDesaturated(self, b) self._desat = b and true or false end
function M.SetTexCoord(self, ...) self._coord = { ... } end
function M.SetColorTexture(self, ...) self._colortex = { ... } end
function M.SetMovable(self, b) self._movable = b end
function M.SetBackdrop(self, b) self._backdrop = b end
function M.SetNormalTexture(self, t) self._tex = t end
function M.SetHighlightTexture(self, t) self._hlt = t end
function M.SetMinMaxValues(self, a, b) self._min, self._max = a, b end
function M.GetMinMaxValues(self) return self._min or 0, self._max or 0 end
function M.GetValue(self) return self._value or 0 end
function M.SetValue(self, v)
  local was = self._value
  self._value = v
  if was ~= v and self._h.OnValueChanged then self._h.OnValueChanged(self, v) end
end
-- what the UI kit needs: scale, layers over each other, sliced textures, a scroll frame and fonts of its own
function M.GetSize(self) return self:GetWidth(), self:GetHeight() end
function M.SetScale(self, s) self._scale = s end
function M.GetScale(self) return self._scale or 1 end
function M.GetCenter(self) return self._cx, self._cy end              -- tests set where a dragged window was left
function M.SetFrameLevel(self, n) self._level = n end
function M.GetFrameLevel(self) return self._level or 1 end
function M.SetTextureSliceMargins(self, ...) self._slice = { ... } end
function M.ClearTextureSlice(self) self._slice = nil end
function M.SetScrollChild(self, c) self._child = c end
function M.SetVerticalScroll(self, y) self._scrolled = y end
function M.GetVerticalScroll(self) return self._scrolled or 0 end
_locale = "enUS"
function GetLocale() return _locale end
local function newfont(name, members)
  local f = widget("Font")
  f._members = members
  if name then _G[name] = f end                                       -- as in the game: a font's name is global
  return f
end
function CreateFontFamily(name, members) return newfont(name, members) end
function CreateFont(name) return newfont(name) end
function M.SetFont(self, file, size, flags) self._file, self._size = file, size end
function M.GetFont(self) return self._file, self._size, "" end
function CreateFrame(kind, name, parent, template)
  local w = widget(kind, parent, template)
  if name then _G[name] = w end
  return w
end
UIParent = widget("Frame")
UISpecialFrames = {}
UIParent._width, UIParent._height, UIParent._cx, UIParent._cy = 1366, 768, 683, 384
-- a click, a key or a typed text the way the game delivers them to a widget's scripts
function click(w, ...) assert(w._enabled, "the widget is disabled"); return w._h.OnClick(w, ...) end
function type_in(box, text) M.SetFocus(box); box._text = text; if box._h.OnTextChanged then box._h.OnTextChanged(box, true) end end
-- A trap, not a dependency: the addon has no tab at the auction house (the sell tab is parked on the git tag
-- parked/sell-tab-2026-11-22) and embeds no libraries; if it ever asks LibAHTab for a tab, it is recorded in _ahtabs
-- (test_modules.py checks that it stays empty)
_ahtabs = {}
local fakeTab = { ids = {} }
function fakeTab:CreateTab(id, frame, text)
  assert(not self.ids[id], "The tab id already exists")
  local b = widget("Button", AuctionHouseFrame)
  b._text = text
  self.ids[id] = b
  _ahtabs[#_ahtabs + 1] = { id = id, frame = frame, text = text, button = b }
  frame:Hide()
  b._h.OnClick = function() self:SetSelected(id) end
end
function fakeTab:DoesIDExist(id) return self.ids[id] ~= nil end
function fakeTab:GetButton(id) return self.ids[id] end
function fakeTab:SetSelected(id) for _, t in ipairs(_ahtabs) do if t.id == id then t.frame:Show() end end end
LibStub = setmetatable({ libs = { ["LibAHTab-1-0"] = fakeTab } }, { __call = function(self, major, silent)
  local lib = self.libs[major]
  if not lib and not silent then error("Cannot find a library instance of " .. tostring(major)) end
  return lib
end })
Enum.PlayerInteractionType = { Auctioneer = 21, Merchant = 5, MailInfo = 17 }
function hooksecurefunc(a, b, c)
  local t, name, fn = _G, a, b
  if type(a) == "table" then t, name, fn = a, b, c end
  _hooks[name] = fn; local orig = t[name]; t[name] = function(...) local r = orig(...); fn(...); return r end
  _unhook[#_unhook + 1] = function() t[name] = orig end
end
_unhook = {}
function forget_hooks() for i = #_unhook, 1, -1 do _unhook[i]() end _unhook = {} end   -- a /reload: the game's own functions again
SlashCmdList = {}
function fire(ev, ...) _scripts.OnEvent(nil, ev, ...) end
function run_timers() local t = _timers; _timers = {}; for _, fn in ipairs(t) do fn() end end
-- Minimal fake of the search side of C_AuctionHouse. Tests fill _ah.commodity[itemID] = {rows} and
-- _ah.items[ah_key(itemKey)] = {rows}, then call ah_commodity_results(itemID) / ah_item_results(itemKey) to fire the event.
Enum.AuctionHouseSortOrder = { Price = 0 }
Enum.ItemCommodityStatus = { Unknown = 0, Item = 1, Commodity = 2 }
_ah = { sent = {}, ready = true, commodity = {}, items = {}, status = {} }
function ah_key(k) return table.concat({ k.itemID or 0, k.itemLevel or 0, k.itemSuffix or 0, k.battlePetSpeciesID or 0 }, ":") end
C_AuctionHouse = C_AuctionHouse or {}
C_AuctionHouse.MakeItemKey = function(id, lvl, suffix, pet)
  return { itemID = id, itemLevel = lvl or 0, itemSuffix = suffix or 0, battlePetSpeciesID = pet or 0 }
end
C_AuctionHouse.SendSearchQuery = function(key, sorts, separate) _ah.sent[#_ah.sent + 1] = { key = key, sorts = sorts, separate = separate } end
C_AuctionHouse.IsThrottledMessageSystemReady = function() return _ah.ready end
C_AuctionHouse.GetNumCommoditySearchResults = function(id) return #(_ah.commodity[id] or {}) end
C_AuctionHouse.GetCommoditySearchResultInfo = function(id, i) return (_ah.commodity[id] or {})[i] end
C_AuctionHouse.HasFullCommoditySearchResults = function(id) return false end
C_AuctionHouse.GetNumItemSearchResults = function(key) return #(_ah.items[ah_key(key)] or {}) end
C_AuctionHouse.GetItemSearchResultInfo = function(key, i) return (_ah.items[ah_key(key)] or {})[i] end
-- The sell side (what Post.lua hooks): item locations, binding, item keys, deposits and the two Post calls (recorded in _ah.posts).
ItemLocation = {}
ItemLocation.__index = ItemLocation
function ItemLocation:CreateFromBagAndSlot(bag, slot) return setmetatable({ bagID = bag, slotIndex = slot }, ItemLocation) end
function ItemLocation:GetBagAndSlot() return self.bagID, self.slotIndex end
function ItemLocation:IsValid() return true end
function slot_of(loc) local b, s = loc:GetBagAndSlot(); return _slots[b] and _slots[b][s] end
C_Item.IsBound = function(loc) local s = slot_of(loc); return (s and s.bound) or false end
C_Item.DoesItemExist = function(loc) return slot_of(loc) ~= nil end
C_Item.GetItemLink = function(loc) local s = slot_of(loc); return s and (s.link or _links[s.id]) end
C_AuctionHouse.GetItemCommodityStatus = function(x)
  local id = x
  if type(x) == "table" then local s = slot_of(x); id = s and s.id end
  return _ah.status[id] or 1
end
C_AuctionHouse.GetItemKeyFromItem = function(loc)
  local s = slot_of(loc)
  return s and C_AuctionHouse.MakeItemKey(s.id, s.ilvl or 0, s.suffix or 0, 0)
end
_ah.posts, _ah.deposits = {}, {}
_ah.deposit = function(duration, qty) return duration * 10 * qty end        -- copper: 10 per unit per duration step
C_AuctionHouse.CalculateCommodityDeposit = function(id, duration, qty)
  _ah.deposits[#_ah.deposits + 1] = { kind = "c", id = id, duration = duration, qty = qty }
  return _ah.deposit(duration, qty)
end
C_AuctionHouse.CalculateItemDeposit = function(loc, duration, qty)
  _ah.deposits[#_ah.deposits + 1] = { kind = "i", loc = loc, duration = duration, qty = qty }
  return _ah.deposit(duration, qty)
end
-- both return needsConfirmation (the game then shows its own warning dialog); tests set _ah.needsConfirm
C_AuctionHouse.PostCommodity = function(loc, duration, qty, unitPrice)
  _ah.posts[#_ah.posts + 1] = { kind = "c", loc = loc, duration = duration, qty = qty, unitPrice = unitPrice }
  return _ah.needsConfirm or false
end
C_AuctionHouse.PostItem = function(loc, duration, qty, bid, buyout)                  -- buyout per unit
  _ah.posts[#_ah.posts + 1] = { kind = "i", loc = loc, duration = duration, qty = qty, bid = bid, buyout = buyout }
  return _ah.needsConfirm or false
end
-- answers every search the addon sent and still sends
_ah.answered = 0
function ah_answer_all()
  while _ah.answered < #_ah.sent do
    _ah.answered = _ah.answered + 1
    local k = _ah.sent[_ah.answered].key
    if _ah.status[k.itemID] == 2 then ah_commodity_results(k.itemID) else ah_item_results(k) end
  end
end
function ah_commodity_results(id) fire("COMMODITY_SEARCH_RESULTS_UPDATED", id) end
function ah_item_results(key) fire("ITEM_SEARCH_RESULTS_UPDATED", key) end
function ah_ready() _ah.ready = true; fire("AUCTION_HOUSE_THROTTLED_SYSTEM_READY") end
function setmoney(m) _money = m; fire("PLAYER_MONEY"); run_timers() end
'''

UI_KIT = ('UI/Locale.lua', 'UI/Kit.lua', 'UI/KitPreview.lua')        # the preview is never in the addon


def load_kit(lua, ns):
    """The UI kit on top of a loaded addon, as its files would load at the end of the .toc."""
    run = lua.eval('function(src, name, ns) return assert((loadstring or load)(src, "@" .. name))("PriceHead", ns) end')
    for name in UI_KIT:
        if name not in SOURCES:                                       # once in the .toc, load_addon has run it
            run((Path(__file__).resolve().parents[1] / name).read_text(encoding='utf-8'), name, ns)


def load_addon(lua):
    """Runs every file of the .toc as the game does: one chunk per file, called with ("PriceHead", ns), one shared ns.
    Returns ns (the table the files share)."""
    lua.execute('forget_hooks()')
    ns = lua.table()
    run = lua.eval('function(src, name, ns) return assert((loadstring or load)(src, "@" .. name))("PriceHead", ns) end')
    for name, src in SOURCES.items():
        run(src, name, ns)
    return ns


def boot():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(PRELUDE)
    g = lua.globals()
    lua.execute('PriceHeadDB = nil')
    load_addon(lua)
    g.fire('ADDON_LOADED', 'PriceHead')
    g.fire('PLAYER_LOGIN')
    return lua, g

def log(lua):
    return [str(x) for x in lua.eval('(function() local o = {} for i, v in ipairs(PriceHeadDB.log) do o[#o+1] = v end return o end)()').values()] if False else \
        [lua.eval('PriceHeadDB.log[%d]' % (i + 1)) for i in range(int(lua.eval('#PriceHeadDB.log')))]
