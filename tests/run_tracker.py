"""Runs the addon (the .lua files of FMITracker.toc, in its order) in Lua (lupa) against a tiny fake of the WoW API.
Not a replacement for the game: it checks the logic of the addon (mail invoices, vendor diffs, expenses, dedupe)."""
import sys
from pathlib import Path
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


def toc_files():
    """The Lua files of the addon in the order the game loads them (the lines of FMITracker.toc that end in .lua)."""
    lines = (ROOT / 'FMITracker.toc').read_text(encoding='utf-8').splitlines()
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
function UnitFullName() return "Orakh", "Gorehowl" end
_npc = "Horde"      -- the auctioneer's side (UnitFactionGroup("npc")); nil = a neutral auction house
function UnitFactionGroup(unit) if unit == "npc" then return _npc, _npc end return "Horde", "Horde" end
function UnitName() return "Orakh" end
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
-- Slot-level bags (Sell/Queue.lua): _slots[bag][slot] = {id, n, link, bound, ilvl, suffix}. A bag listed here is read
-- from _slots; the others (bag 0 by default) from _bags / _bank as before.
_slots = {}
C_Container = {
  GetContainerNumSlots = function(bag) if bag == 0 or _slots[bag] then return 40 end if _bank[bag] then return 40 end return 0 end,
  GetContainerItemInfo = function(bag, slot)
    if _slots[bag] then
      local s = _slots[bag][slot]
      return s and { itemID = s.id, stackCount = s.n or 1, hyperlink = s.link or _links[s.id], isBound = s.bound or false }
    end
    local src = bag == 0 and _bags or _bank[bag]
    local i = 0
    for id, n in pairs(src or {}) do i = i + 1; if i == slot then return { itemID = id, stackCount = n, hyperlink = _links[id] } end end
    return nil
  end,
}
function GetInboxNumItems() return #_mail, #_mail end
function GetInboxHeaderInfo(i) local m = _mail[i]; return "p", "s", m.sender, m.subject, m.money, 0, m.daysLeft end
function GetInboxText(i) if _mail[i].hide then return nil end return "", "", false, (_mail[i].invoice ~= nil) and not _mail[i].flagfalse end
function GetInboxInvoiceInfo(i)
  local v = _mail[i].invoice; if not v or _mail[i].hide then return nil end
  return v.type, v.name, v.player, v.bid, v.buyout, v.deposit, v.cut, 0, 0, 0, v.count
end
function GetInboxItemLink(i, n) return _mail[i].link end
Enum = { BagIndex = { Backpack = 0, Bag_1 = 1, Bag_2 = 2, Bag_3 = 3, Bag_4 = 4, ReagentBag = 5, CharacterBankTab_1 = 6, CharacterBankTab_2 = 7, AccountBankTab_1 = 12, Keyring = -2 } }
_bank = {}          -- bagId -> {itemId -> count} while the bank is open
_links = {}
function GetInboxItem(i, j) local m = _mail[i]; if m.att and j == 1 then return "n", m.att[1], "t", m.att[2] end end
function GetRepairAllCost() return 0 end
function RepairAllItems() end
function TakeTaxiNode() end
function BuyTrainerService() end
-- any widget: unknown methods do nothing (CreateFontString gives another widget); OnEvent of the addon frame is kept
_reloads, _combat, _instance = 0, false, false
function ReloadUI() _reloads = _reloads + 1 end
function InCombatLockdown() return _combat end
function IsInInstance() return _instance, _instance and "party" or "none" end
UIParent = {}
local function widget()
  return setmetatable({}, { __index = function(t, k)
    if k == "CreateFontString" then return function() return widget() end end
    return function() end end })
end
function CreateFrame()
  local o = widget()
  o.RegisterEvent = function(self, e) _events[e] = true end
  o.SetScript = function(self, name, fn) if name == "OnEvent" then _scripts[name] = fn else rawset(self, "_" .. name, fn) end end
  return o
end
function hooksecurefunc(a, b, c)
  local t, name, fn = _G, a, b
  if type(a) == "table" then t, name, fn = a, b, c end
  _hooks[name] = fn; local orig = t[name]; t[name] = function(...) local r = orig(...); fn(...); return r end
end
SlashCmdList = {}
function fire(ev, ...) _scripts.OnEvent(nil, ev, ...) end
function run_timers() local t = _timers; _timers = {}; for _, fn in ipairs(t) do fn() end end
-- Minimal fake of the search side of C_AuctionHouse (Sell/Book.lua). Tests fill _ah.commodity[itemID] = {rows} and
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
-- The sell side (Sell/Queue.lua): item locations, binding, item keys, deposits and the two Post calls (recorded in _ah.posts).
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
-- answers every search the addon sent and still sends (each answer lets Book send the next one)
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

def load_addon(lua):
    """Runs every file of the .toc as the game does: one chunk per file, called with ("FMITracker", ns), one shared ns.
    Returns ns (the table the files share)."""
    ns = lua.table()
    run = lua.eval('function(src, name, ns) return assert((loadstring or load)(src, "@" .. name))("FMITracker", ns) end')
    for name, src in SOURCES.items():
        run(src, name, ns)
    return ns


def boot():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(PRELUDE)
    g = lua.globals()
    lua.execute('FMITrackerDB = nil')
    load_addon(lua)
    g.fire('ADDON_LOADED', 'FMITracker')
    g.fire('PLAYER_LOGIN')
    return lua, g

def log(lua):
    return [str(x) for x in lua.eval('(function() local o = {} for i, v in ipairs(FMITrackerDB.log) do o[#o+1] = v end return o end)()').values()] if False else \
        [lua.eval('FMITrackerDB.log[%d]' % (i + 1)) for i in range(int(lua.eval('#FMITrackerDB.log')))]
