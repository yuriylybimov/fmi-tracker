-- PriceHead: the /ph command. Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local safe, appData = ns.safe, ns.appData
local agoText = ns.Tooltip.agoText

SLASH_PRICEHEAD1 = "/ph"                         -- 0.15.0: PriceHead
-- 0.19.3 (owner, 9 Dec 2026): /ph is the state a player checks often, in three lines, what to do first (save, start
-- the app); a switch away from its default adds one line with the way back. /ph help (also ?, or a word it does not
-- know) lists every command by what it does, with each switch as it is now. /ph status has the details.
local APP_OLD = 3600          -- app prices older than this: say to start the app and reload

local DATA_OLD = 2 * 86400     -- PriceHead Data comes once a day: older than this, there is a newer one

local function scanText()
  local S, wait = ns.L.state, ns.Scan.nextIn()
  return wait and S.scanIn:format(wait) or S.scanReady
end

local function appText()
  local S, A = ns.L.state, appData()
  if A.away then return S.appAway:format(tostring(A.house or "?"), tostring(A.region or ""):upper()) .. (A.items and S.appGoods or "") end
  if A.public or not A.items then
    local state, p = ns.Prices.state()
    if state == "none" then return S.noApp end
    if state == "game" then return S.dataOtherGame end
    if state == "house" then return S.dataNoHouse .. (ns.Options.get("scan") and S.dataScan or "") end
    local text = S.data:format(p.house, p.region, agoText(p.at))
    return (state == "old" or ns.now() - p.at > DATA_OLD) and text .. S.dataOld or text
  end
  local n = 0
  for _ in pairs(A.items) do n = n + 1 end
  local house, region = tostring(A.house or "?"), tostring(A.region or ""):upper()
  if ns.now() - (tonumber(A.at) or 0) > APP_OLD then return S.appOld:format(house, region, agoText(A.at or 0)) end
  return S.app:format(house, region, n, agoText(A.at or 0))
end

local function State()
  local S, o, n = ns.L.state, DB.opt, ns.unsaved()
  print("|cff66ccffPriceHead " .. ns.VERSION .. "|r: " .. (n > 0 and S.unsaved:format(n) or S.nothing))
  print("  " .. appText() .. " · " .. scanText() .. ".")
  local changed = {}
  for _, key in ipairs({ "loot", "tooltip", "craft", "scan", "scanmsg" }) do
    if not ns.Options.get(key) then changed[#changed + 1] = S[key] end
  end
  if o.autosync == true then changed[#changed + 1] = S.autosync end
  if o.save == "button" then changed[#changed + 1] = S.reminder:format(o.save) end
  if #changed > 0 then print("  " .. S.changed:format(table.concat(changed, "; "))) end
  print("  " .. S.helpHint)
end

local function Help()
  local H, o = ns.L.help, DB.opt
  local onoff = function(x) return x and H.on or H.off end
  print("|cff66ccffPriceHead " .. ns.VERSION .. "|r " .. H.title)
  for _, line in ipairs({
    H.saving,
    H.save,
    H.reminder:format(o.save == "button" and o.save or H.off),
    H.autosync:format(onoff(o.autosync == true)),
    H.tooltips,
    H.loot:format(onoff(ns.Options.get("loot"))),
    H.tooltip:format(onoff(ns.Options.get("tooltip"))),
    H.craft:format(onoff(ns.Options.get("craft"))),
    H.why,
    H.ah,
    H.scan:format(onoff(ns.Options.get("scan"))),
    H.scanmsg:format(onoff(ns.Options.get("scanmsg"))),
    H.status,
  }) do print(line) end
end

SlashCmdList["PRICEHEAD"] = function(msg)
  if not DB then return end
  msg = tostring(msg or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
  if msg == "save" then ns.Save.now(); return end
  if msg == "tooltip off" or msg == "tooltip on" then
    ns.Options.set("tooltip", msg == "tooltip on")
    print("|cff66ccffPriceHead|r: the tooltip lines are " .. (ns.Options.get("tooltip") and "on" or "off") .. ".")
    return
  end
  if msg == "loot off" or msg == "loot on" then
    ns.Options.set("loot", msg == "loot on")
    print("|cff66ccffPriceHead|r: the price of your loot in the chat is " .. (ns.Options.get("loot") and "on" or "off") .. ".")
    return
  end
  if msg == "craft off" or msg == "craft on" then                 -- 0.30.4 (owner, 23 Dec): the profession window's lines
    ns.Options.set("craft", msg == "craft on")
    print("|cff66ccffPriceHead|r: the craft cost in the profession window is " .. (ns.Options.get("craft") and "on" or "off") .. ".")
    return
  end
  if msg == "sync" then ns.Save.now(); return end
  -- 0.11.9: /ph why [itemId]: why the tooltip of the last item (or of the id) has no FMI price lines
  if msg == "why" or msg:match("^why %d+$") then
    local id, link = tonumber(msg:match("^why (%d+)$")), nil
    local last = ns.Tooltip.last()
    if not id then id, link = last and last.id, last and last.link end
    local say = function(t) print("|cff66ccffPriceHead|r: " .. t) end
    if not id then say("hover an item first (or /ph why <itemId>).") return end
    local A = appData()
    local sc = ns.Scan.item(id)
    local n = 0
    for _ in pairs(not A.public and A.items or {}) do n = n + 1 end    -- the public prices are unpacked one by one
    say("item " .. id .. ", link " .. (link and link:gsub("|", "||") or "none") .. (ns.auctionVariant(link) and ": a variant (a suffix or bonus ids), not priced like the plain item" or ": priced as the plain item (an enchant or gems do not change it)"))
    say("app data: " .. (A.items and ((A.public and "PriceHead Data" or n .. " items") .. " of " .. tostring(A.house or "?") .. " " .. tostring(A.region or "")) or "none") ..
        ", this item " .. ((A.items and A.items[id]) and "is in it" or "is NOT in it") ..
        "; in-game scan: " .. (sc and ("yes, " .. agoText(sc[3])) or "no (the last scan was not saved)") .. ".")
    local out = ns.Tooltip.lines(id, link, (not msg:match("%d")) and last and last.bound or nil)
    local step = ns.Tooltip.step()
    if step and ns.L.tip.why[step] then say(ns.L.tip.why[step]) end
    say(#out .. " PH lines" .. (not ns.Options.get("tooltip") and " (tooltip lines are off: /ph tooltip on)" or "") .. ".")
    return
  end
  if msg == "scanmsg off" or msg == "scanmsg on" then
    ns.Options.set("scanmsg", msg == "scanmsg on")
    print("|cff66ccffPriceHead|r: the line after an auction house scan is " .. (ns.Options.get("scanmsg") and "on" or "off") .. ".")
    return
  end
  local sm = msg:match("^scan (%a+)$")
  if sm == "on" or sm == "off" then
    ns.Options.set("scan", sm == "on")
    print("|cff66ccffPriceHead|r: auction house scan " .. sm .. ".")
    return
  end
  local au = msg:match("^autosync (%a+)$")
  if au == "on" or au == "off" then
    DB.opt.autosync = (au == "on")
    print("|cff66ccffPriceHead|r: automatic sync when a mailbox, merchant or the auction house closes is " .. au .. ".")
    return
  end
  local m = msg:match("^reminder (%a+)$")
  if m == "button" or m == "off" then
    DB.opt.save = m
    DB.opt.m0144 = true                              -- a choice: never turned off by the 0.14.4 default change
    safe(ns.Save.update)
    print("|cff66ccffPriceHead|r: save reminder: " .. ({ button = "a button under the mailbox and merchant windows", off = "off (logout and /ph save still save)" })[m] .. ".")
    return
  end
  if msg == "" then State() return end
  if msg ~= "status" then Help() return end
  print("|cff66ccffPriceHead|r: " .. ns.unsaved() .. " new since the last save (/ph save writes them).")
  print("  " .. appText() .. ".")
  print("  " .. scanText() .. ".")
  local n = #DB.log
  print("|cff66ccffPriceHead " .. ns.VERSION .. "|r: " .. n .. " entries (written to the file on /reload or logout). Mails looked at: " .. ns.stats.mails .. ", auction invoices found: " .. ns.stats.invoices .. ".")
  for i = math.max(1, n - 4), n do print("  " .. (DB.log[i]:gsub("|", "||"))) end    -- "|r" of "|rp|" is a code to the chat
  local last = DB.err and DB.err[#DB.err]
  if last then print("  " .. ns.L.state.lastError:format(last.version, last.n, agoText(last.last), last.text)) end
end
