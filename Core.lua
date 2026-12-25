-- PriceHead
-- Records, per character, what only the game knows and no scan can show:
--   as  auction sale      (mail invoice "seller"): gross price, AH cut, deposit
--   ab  auction purchase  (mail invoice "buyer"): price paid
--   vs  vendor sale, vb vendor purchase (bag change while a merchant is open)
--   rp  repair, tx flight, tr class trainer, tp profession trainer (money spent right after the action)
-- and, per character, what it holds: PriceHeadDB.chars[name] = {bags, bank, mail = {[itemId] = count}, money, ...};
-- the account (warband) bank is PriceHeadDB.account. A key "v<itemId>" is a VARIANT (bonus ids, enchant, gems, suffix):
-- never priced like the plain item.
-- It never buys, sells, posts, cancels, opens or takes mail. It does read the auction house while it is open: one full
-- scan when it opens (C_AuctionHouse.ReplicateItems, at most every 15 min, the game's limit; /ph scan off), kept as
-- PriceHeadDB.scan (the latest scan only), see "full scan of the auction house" below.
-- Output: PriceHeadDB.log, one string per entry: "ts|kind|itemId|name|qty|a|b|c|character" (`ap`: "|house" after it)
--   as: a = price (copper, all units), b = AH cut, c = deposit returned
--   ab: a = price paid (all units)
--   vs: a = copper received (all units)   vb: a = copper paid (all units)
--   rp / tx / tr / tp: a = copper paid (tr before 0.3.0 is any trainer)
-- The file is written by the game on /reload or logout. Money is in copper, time is server time (UTC epoch).
-- 0.4.0: after a mailbox or a merchant closes with new entries, a small plate offers to save them for the app; its button
-- reloads the interface (the only way the game writes the file). Never in combat or in an instance. /ph save. The plate is gone since 0.31.2.
-- 0.5.0: reads PriceHeadAppData (the addon PriceHead_App, written by the Market Intelligence app into the AddOns folder)
-- and adds market price, demand, your last sale / purchase and the Watch mark to item tooltips. /ph tooltip off|on.
-- 0.6.0: remembers the auction prices the game shows you while the auction house is open (search results and an item's
-- lots; it never searches by itself) and puts them in the tooltip at once, no /reload needed.
-- 0.7.0: quieter saving: by default no plate pops up; a small "Save for the app (N)" button sits under the mailbox or the
-- merchant window while something is unsaved. /ph reminder button|off.
-- 0.14.4: off by default, as is the autosync: no automatic reloads; the game writes the file on logout (/ph save
-- still saves now).
-- 0.12.0: PriceHeadDB.sell[itemId] = {copper, since, checked}: the vendor price the client itself knows (GetItemInfo
-- sellPrice, hotfixes included) for every plain item it sees in bags, bank, mail, tooltips and auction results; 0 means
-- vendors do not buy it. "since" is when that price was first seen, "checked" the last time. The app uses it instead of
-- its client tables, which are older than the hotfixes (Iron Grenade 5s -> 1s 25c on 10 Nov 2026). Since 0.19.0
-- every kept price is asked again after each login, so "checked" moves even for items not seen since.
-- 0.13.0: PriceHeadDB.de, every Disenchant you cast with what came out and whether the Arcane Salvager buff was on (the
-- app checks its chances against your results); the disenchant value in tooltips from the app's data.
-- 0.14.2: the addon is split into modules, one file per job, listed in PriceHead.toc in the order they load:
--   Core (the shared helpers, the one event frame and ns.On), Holdings (bags, bank, mail items, professions), Gold (each day's gold), Book (the sums of a period), Ledger (auction
--   mail, vendors, repairs, flights, trainers), Save (the save button and the sync), Scan (the live prices and the full
--   scan of the auction house), Disenchant, Tooltip (the item lines and the profession window), Slash (/ph).
--   Every file starts "local _, ns = ..." (the game gives each file the addon's name and ONE table shared by all of them).
--   A module listens to an event with ns.On(event, fn); the handlers of one event run in the order they subscribed: the
--   .toc order, then the order in the file. No change in the game.

local _, ns = ...

local VERSION = "0.31.3"
PriceHeadDB = PriceHeadDB or {}
local DB
local MAX_LOG = 20000          -- about 1.5 MB of saved variables at most; the oldest entries go first
local char = "?"
local f = CreateFrame("Frame")
ns.VERSION = VERSION
ns.host = nil              -- the window that is open: "mail", "merchant", "ah" or nil (set by the module that handles its event)

function ns.DB() return DB end
function ns.char() return char end
-- A module that keeps DB in a local asks to be given it the moment the saved data is read (ADDON_LOADED): ns.bindDB(function(d) DB = d end)
local dbUsers = {}
function ns.bindDB(fn)
  dbUsers[#dbUsers + 1] = fn
  if DB then fn(DB) end
end

local function now() return (GetServerTime and GetServerTime()) or time() end
ns.now = now

-- nil while the game has not given the whole name: "Torak" alone would be another character beside "Torak Gorehowl"
local function charKey()
  local function given(s) return type(s) == "string" and s ~= "" and s ~= UNKNOWNOBJECT and s or nil end
  local name, second = UnitFullName("player")
  name = given(name) or given(UnitName("player"))
  if WOW_PROJECT_ID == 18 then second = given(second)                          -- Forever: the second value is the surname
  else second = given(GetNormalizedRealmName()) or given(second) end
  return name and second and name .. (WOW_PROJECT_ID == 18 and " " or "-") .. second or nil
end

-- 0.32.0: what is written with the character's name waits for the whole name (fn runs at once when it is known, as nearly
-- always). A name that never comes leaves nothing in the file. `last`: a new look at the
-- bags or the mail: after all the lines, and not at a logout, when the game answers with only a part.
local waiting, lasts = {}, {}
function ns.Named(fn, last)
  if char ~= "?" then return fn() end
  local list = last and lasts or waiting
  list[#list + 1] = fn
end
-- for the screen only: the first name, also before the whole one is known
function ns.firstName()
  return (char ~= "?" and char or UnitName("player") or ""):match("^[^%s-]+") or ""
end

local function clean(s)
  s = tostring(s or "")
  s = s:gsub("[|\r\n]", " ")
  return s
end

local function trim()
  local log = DB.log
  if #log <= MAX_LOG then return end
  local keep, from = {}, #log - MAX_LOG + 1000
  for i = from, #log do keep[#keep + 1] = log[i] end
  DB.log, DB.logFrom = keep, tonumber((keep[1]:match("^%d+")))      -- 0.32.0: before it there is gold but no trades
end

local newN = 0                 -- entries logged since the game last wrote the file (this session)
function ns.unsaved() return newN end
-- one more entry waits for the next write (the log and the disenchant records): refresh the save button
function ns.Noted()
  newN = newN + 1
  if ns.afterLog then ns.afterLog() end        -- set by Save.lua
end
-- `where` (0.18.0, `ap` only): the auction house the line happened at, "Horde", "Alliance" or "Neutral", as a 10th field;
-- `auction` (0.20.0, `ap` only): the auction id the game gave the post, an 11th field after `where`
local function append(kind, itemId, name, qty, a, b, c, where, auction)
  local f = { now(), kind, itemId or 0, clean(name), qty or 0, math.floor(a or 0), math.floor(b or 0), math.floor(c or 0), char }
  if where then f[#f + 1] = clean(where) end
  if where and type(auction) == "number" and auction > 0 then f[#f + 1] = math.floor(auction) end
  ns.Named(function()
    f[9] = char
    local log = DB.log
    log[#log + 1] = table.concat(f, "|")
    if #log > MAX_LOG + 1000 then trim() end
  end)
end
local function Log(...)
  ns.Noted()
  append(...)
end
-- 0.25.0: a line that is no news to save (the mailbox's state when it closed): written, but it offers no reload
ns.Log, ns.LogQuiet, ns.clean = Log, append, clean

local function Dbg(msg, into)
  -- a short rolling diagnostic trail, kept in the saved file so a missing entry can be explained afterwards
  if not DB then return end
  local d = DB[into or "dbg"] or {}
  DB[into or "dbg"] = d
  d[#d + 1] = now() .. "|" .. tostring(msg)
  while #d > 80 do table.remove(d, 1) end
end
-- the mailbox has a trail of its own: a full one writes 100 lines at a look and pushed every other note out
local function DbgMail(msg) Dbg(msg, "dbgMail") end
ns.DbgMail = DbgMail

local function itemName(id)
  local fn = C_Item and C_Item.GetItemNameByID
  if fn then local ok, n = pcall(fn, id); if ok and n then return n end end
  if GetItemInfo then local ok, n = pcall(GetItemInfo, id); if ok and n then return n end end
  return ""
end

-- 0.12.0: the client's own vendor price of an item, kept only when the item is loaded (GetItemInfo answers with its name)
local function NoteSell(id)
  if not DB or type(id) ~= "number" or id <= 0 then return end
  local fn = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  if not fn then return end
  local ok, name, _, _, _, _, _, _, _, _, _, price = pcall(fn, id)
  if not ok or not name or type(price) ~= "number" or price < 0 then return end
  DB.sell = DB.sell or {}
  local e, t = DB.sell[id], now()
  if e and e[1] == price then e[3] = t else DB.sell[id] = { price, t, t } end
end

local function NoteSells(items)
  for id in pairs(items or {}) do if type(id) == "number" then NoteSell(id) end end
end

-- 0.19.0 (9 Dec 2026): a kept vendor price was refreshed only when the item was seen again, so a hotfix (Golem Heart
-- 2g 50s -> 50s) left the old price in the file for days. After each login every kept price is asked again, a batch
-- at a time; an item the client has not loaded is requested and read when ITEM_DATA_LOAD_RESULT says it loaded.
local SELL_BATCH = 200
local sellWaiting = {}
local function RecheckSells()
  if not DB or type(DB.sell) ~= "table" then return end
  local ids = {}
  for id in pairs(DB.sell) do if type(id) == "number" then ids[#ids + 1] = id end end
  local request = C_Item and C_Item.RequestLoadItemDataByID
  local loaded = C_Item and C_Item.IsItemDataCachedByID
  local i = 1
  local function step()
    for _ = 1, SELL_BATCH do
      local id = ids[i]
      if not id then return end
      i = i + 1
      local before = DB.sell[id] and DB.sell[id][3]
      if loaded and not loaded(id) and request then
        sellWaiting[id] = true
        pcall(request, id)
      else
        NoteSell(id)
        if request and DB.sell[id] and DB.sell[id][3] == before then   -- not answered yet: ask the client to load it
          sellWaiting[id] = true
          pcall(request, id)
        end
      end
    end
    if ids[i] and C_Timer then C_Timer.After(0.5, step) end
  end
  step()
end

local function itemIdOf(x)
  if not x then return nil end
  local fn = (C_Item and C_Item.GetItemInfoInstant) or GetItemInfoInstant
  if not fn then return nil end
  local ok, id = pcall(fn, x)
  if ok and type(id) == "number" then return id end
  return nil
end
ns.Dbg, ns.itemName, ns.NoteSell, ns.NoteSells, ns.itemIdOf = Dbg, itemName, NoteSell, NoteSells, itemIdOf

local PLAIN_BONUS = { [3524] = true }                              -- bonus ids that do not change the item
local function isVariant(link)
  if not link then return false end
  local body = link:match("item:([^|]*)")
  if not body then return false end
  local f = {}
  for part in (body .. ":"):gmatch("([^:]*):") do f[#f + 1] = part end
  for i = 2, 7 do local v = tonumber(f[i]); if v and v ~= 0 then return true end end
  -- 0.11.10: a bonus id makes a variant, except the default ones every plain copy carries (3524: the link of a
  -- recipe's Gold Bar was "item:3577::::::::42:1491:::1:3524" and lost its price)
  for i = 1, tonumber(f[13]) or 0 do
    local b = tonumber(f[13 + i])
    if b and not PLAIN_BONUS[b] then return true end
  end
  return false
end

ns.isVariant = isVariant

-- 3 Dec 2026: what the auction house lists apart from the plain item. Its item key is the item id, level and suffix,
-- so an enchant or gems (fields 2-6 of the link) do not make another product: an enchanted Krol Blade sells as Krol
-- Blade. A suffix (field 7) or a bonus id other than the default ones does. isVariant above stays the stricter test
-- (the holdings keep an enchanted piece apart).
local function auctionVariant(link)
  if not link then return false end
  local body = link:match("item:([^|]*)")
  if not body then return false end
  local f = {}
  for part in (body .. ":"):gmatch("([^:]*):") do f[#f + 1] = part end
  local suffix = tonumber(f[7])
  if suffix and suffix ~= 0 then return true end
  for i = 1, tonumber(f[13]) or 0 do
    local b = tonumber(f[13 + i])
    if b and not PLAIN_BONUS[b] then return true end
  end
  return false
end
ns.auctionVariant = auctionVariant

-- ---------------------------------------------------------------- events
-- An error of a module: said once each, SAY_ERRORS a session, and kept in the file with how often it came (DB.err: {text,
-- n, first, last, version}, the newest last), so one that a player reports can be found.
local SAY_ERRORS, KEEP_ERRORS = 3, 20
local told, toldN = {}, 0
local function noteError(err)
  local text = tostring(err)
  if DB then
    DB.err = DB.err or {}
    local e
    for i, x in ipairs(DB.err) do
      if x.text == text and x.version == VERSION then e = table.remove(DB.err, i); break end
    end
    e = e or { text = text, n = 0, first = now(), version = VERSION }
    e.n, e.last = e.n + 1, now()
    DB.err[#DB.err + 1] = e
    while #DB.err > KEEP_ERRORS do table.remove(DB.err, 1) end
  end
  if told[text] or toldN >= SAY_ERRORS then return end
  told[text], toldN = true, toldN + 1
  print("|cffff8844PriceHead|r: " .. text .. " (shown once; /ph debug has the last one)")
end
local function safe(fn, ...)
  local ok, err = pcall(fn, ...)
  if not ok then noteError(err) end
end

ns.safe = safe

-- The app's own data first: it has the player's trades. When the app has not run for APP_LEFT and the public addon's prices
-- (Prices.lua) are newer, those, with the trades the app wrote.
local APP_LEFT = 2 * 86400
-- 0.29.0: the app writes the prices of one auction house. For a character of another one only what is true there too is left:
-- the trades, the recipes and, on Retail, the goods the whole region shares (all but the ids in A.own).
local restOf, rest
local function shared(A)
  if restOf ~= A then
    local own = type(A.own) == "table" and A.own
    restOf, rest = A, { away = true, at = A.at, house = A.house, region = A.region, sold = A.sold, bought = A.bought,
                        crafts = A.crafts, craftsr = A.craftsr, taught = A.taught }
    if own then
      rest.items, rest.de, rest.deo = {}, A.de, A.deo
      for id, v in pairs(A.items) do if not own[id] then rest.items[id] = v end end
    end
  end
  return rest
end
local function appData()
  local A = type(PriceHeadAppData) == "table" and type(PriceHeadAppData.items) == "table" and PriceHeadAppData or nil
  if A and ns.Prices.elsewhere(A) then
    local P = ns.Prices.get()
    if not P then return shared(A) end
    P.sold, P.bought = A.sold, A.bought
    return P
  end
  local at = A and tonumber(A.at) or 0
  if A and now() - at <= APP_LEFT then return A end
  local P = ns.Prices.get()
  if not P or (A and at >= P.at) then return A or ns.Prices.recipes() or {} end
  if A then P.sold, P.bought = A.sold, A.bought end
  return P
end
ns.appData = appData

-- The addon's one frame gets every event; the modules subscribe with ns.On(event, fn). The handlers of one event run in
-- the order they subscribed (the .toc order, then the order in the file) and are called as fn(...) with the event's own
-- arguments. A handler is NOT wrapped in pcall: a module wraps what must not stop the others in ns.safe, as before.
-- An event the client does not have is skipped quietly (it was a pcall for some of them before).
local handlers = {}
function ns.On(event, fn)
  local list = handlers[event]
  if not list then
    list = {}
    handlers[event] = list
    pcall(f.RegisterEvent, f, event)
  end
  list[#list + 1] = fn
end

f:SetScript("OnEvent", function(_, event, ...)
  if event == "ADDON_LOADED" then
    if (...) ~= "PriceHead" then return end
  elseif not DB then
    return
  end
  local list = handlers[event]
  if list then for i = 1, #list do list[i](...) end end
end)

PriceHead = { version = VERSION }          -- the test hooks are added by the modules that own them

ns.On("ADDON_LOADED", function()
  PriceHeadDB = PriceHeadDB or {}
  DB = PriceHeadDB
  for _, fn in ipairs(dbUsers) do fn(DB) end
  DB.version, DB.log, DB.seen, DB.chars = VERSION, DB.log or {}, DB.seen or {}, DB.chars or {}
  DB.opt = DB.opt or {}
  if DB.opt.save == nil and DB.opt.prompt == false then DB.opt.save = "off" end      -- 0.4.0's switch-off stays off
  -- 0.14.4: no button under the windows by default. 0.7.0-0.14.3 wrote "button" as the default, so a stored "button"
  -- is turned off once; a choice made with /ph reminder from now on is kept.
  if not DB.opt.m0144 then
    if DB.opt.save == "button" then DB.opt.save = nil end
    DB.opt.m0144 = true
  end
  -- 0.31.2: the plate is gone; whoever had it is not reminded at all. "prompt" was its switch before 0.7.0
  if DB.opt.save == "popup" then DB.opt.save = nil end
  DB.opt.prompt = nil
  DB.live = DB.live or {}
end)

ns.On("ITEM_DATA_LOAD_RESULT", function(id, ok)
  if sellWaiting[id] then
    sellWaiting[id] = nil
    if ok then NoteSell(id) end
  end
end)

local function enter()
  local level = UnitLevel("player")
  -- update the character, never replace it: bank and mail are only read when opened and must survive a new login
  local me = DB.chars[char] or {}
  DB.chars[char] = me
  me.level, me.class, me.seen, me.forever = level, select(2, UnitClass("player")), now(), (WOW_PROJECT_ID == 18) or nil
  -- 0.23.0: the character's side (the app finds its auction house from it); anything but the two factions is not kept
  local faction = UnitFactionGroup and UnitFactionGroup("player")
  me.faction = (faction == "Horde" or faction == "Alliance") and faction or nil
end

local function learnName(leaving)
  if char ~= "?" then return end
  char = charKey() or "?"
  if char == "?" then return end
  local first, last = waiting, lasts
  waiting, lasts = {}, {}
  for _, fn in ipairs(first) do safe(fn) end
  if leaving then return end
  for _, fn in ipairs(last) do safe(fn) end
end
local function askName()
  learnName()
  if char == "?" and C_Timer then C_Timer.After(1, askName) end
end

ns.On("PLAYER_LOGIN", function()
  if C_Timer then C_Timer.After(5, RecheckSells) else RecheckSells() end
  char = "?"
  ns.Named(enter)
  askName()
  if char == "?" then Dbg("the game has not given the whole name yet") end
  -- 0.23.0: the file's region; absent when the game does not say or the number is unknown (an old file gains it here)
  local regions = { [1] = "us", [2] = "kr", [3] = "eu", [4] = "tw", [5] = "cn" }
  DB.region = GetCurrentRegion and regions[GetCurrentRegion()] or nil
end)
ns.On("PLAYER_ENTERING_WORLD", function() learnName() end)
ns.On("PLAYER_LOGOUT", function() learnName(true) end)                      -- the last chance: before the modules write what they hold
