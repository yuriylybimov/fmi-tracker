-- FMI Tracker: the /fmit command. Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local safe, appData, isVariant = ns.safe, ns.appData, ns.isVariant
local agoText = ns.Tooltip.agoText

SLASH_FMITRACKER1 = "/fmit"
SlashCmdList["FMITRACKER"] = function(msg)
  if not DB then return end
  msg = tostring(msg or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
  if msg == "save" then ns.Save.now(); return end
  if msg == "tooltip off" or msg == "tooltip on" then
    DB.opt.tooltip = (msg == "tooltip on")
    print("|cff66ccffFMI Tracker|r: the tooltip lines are " .. (DB.opt.tooltip and "on" or "off") .. ".")
    return
  end
  if msg == "sync" then ns.Save.now(); return end
  if msg == "kit" then safe(ns.KitPreview.Toggle); return end       -- the UI kit's preview window (UI/KitPreview.lua)
  -- 0.11.9: /fmit why [itemId]: why the tooltip of the last item (or of the id) has no FMI price lines
  if msg == "why" or msg:match("^why %d+$") then
    local id, link = tonumber(msg:match("^why (%d+)$")), nil
    local last = ns.Tooltip.last()
    if not id then id, link = last and last.id, last and last.link end
    local say = function(t) print("|cff66ccffFMI Tracker|r: " .. t) end
    if not id then say("hover an item first (or /fmit why <itemId>).") return end
    local A = appData()
    local sc = ns.Scan.item(id)
    local n = 0
    for _ in pairs(A.items or {}) do n = n + 1 end
    say("item " .. id .. ", link " .. (link and link:gsub("|", "||") or "none") .. (isVariant(link) and ": a variant (bonus ids or gems), not priced like the plain item" or ": plain"))
    say("app data: " .. (A.items and (n .. " items of " .. tostring(A.house or "?") .. " " .. tostring(A.region or "")) or "none") ..
        ", this item " .. ((A.items and A.items[id]) and "is in it" or "is NOT in it") ..
        "; in-game scan: " .. (sc and ("yes, " .. agoText(sc[3])) or "no (the last scan was not saved)") .. ".")
    local out = ns.Tooltip.lines(id, link)
    say(#out .. " FMI lines" .. (DB.opt.tooltip == false and " (tooltip lines are off: /fmit tooltip on)" or "") .. (ns.Tooltip.hideMin() and "; FMI min is hidden while AuctionDB is loaded (/fmit min on)" or "") .. ".")
    return
  end
  if msg == "scanmsg off" or msg == "scanmsg on" then
    DB.opt.scanmsg = (msg == "scanmsg on")
    print("|cff66ccffFMI Tracker|r: the line after an auction house scan is " .. (DB.opt.scanmsg and "on" or "off") .. ".")
    return
  end
  local sm = msg:match("^scan (%a+)$")
  if sm == "on" or sm == "off" then
    DB.opt.scan = sm
    if sm == "off" then ns.Scan.stop() end   -- stops a read that is running
    print("|cff66ccffFMI Tracker|r: auction house scan " .. sm .. ".")
    return
  end
  local mo = msg:match("^min (%a+)$")
  if mo == "on" or mo == "off" or mo == "auto" then
    DB.opt.min = mo
    print("|cff66ccffFMI Tracker|r: FMI min lines " .. ({ on = "always shown", off = "hidden", auto = "hidden while AuctionDB is loaded" })[mo] .. ".")
    return
  end
  local au = msg:match("^autosync (%a+)$")
  if au == "on" or au == "off" then
    DB.opt.autosync = (au == "on")
    print("|cff66ccffFMI Tracker|r: automatic sync when a mailbox, merchant or the auction house closes is " .. au .. ".")
    return
  end
  local m = msg:match("^reminder (%a+)$") or ({ ["prompt off"] = "off", ["prompt on"] = "popup" })[msg]
  if m == "button" or m == "popup" or m == "off" then
    DB.opt.save = m
    DB.opt.m0144 = true                              -- a choice: never turned off by the 0.14.4 default change
    if m ~= "popup" then ns.Save.hidePrompt() end
    safe(ns.Save.update)
    print("|cff66ccffFMI Tracker|r: save reminder: " .. ({ button = "a button under the mailbox and merchant windows", popup = "a plate after the mailbox or a merchant (at most every 30 min)", off = "off (logout and /fmit save still save)" })[m] .. ".")
    return
  end
  -- 0.14.4: /fmit duration auto|2|8|24 (Retail 12|24|48): the duration of the FMI tab's posts
  local du = msg:match("^duration (%w+)$")
  if du then
    local list = ns.Sell.Durations(ns.Queue.Edition())
    local h = tonumber(du)
    local ok = du == "auto"
    for _, x in ipairs(list) do if x == h then ok = true end end
    if ok then
      DB.opt.duration = h
      print("|cff66ccffFMI Tracker|r: post duration " .. (h and (h .. " h") or "auto (the shortest that sells)") .. ".")
    else
      print("|cff66ccffFMI Tracker|r: /fmit duration auto|" .. table.concat(list, "|") .. ".")
    end
    return
  end
  print("|cff66ccffFMI Tracker|r: " .. ns.unsaved() .. " new since the last save. /fmit save (or sync) writes them and loads the app's prices (reloads the interface); /fmit autosync on|off (off by default); /fmit duration auto|N; /fmit scan on|off; /fmit min on|off|auto; /fmit reminder button|popup|off; /fmit tooltip off|on; /fmit kit (the UI kit's preview).")
  local A = FMITrackerAppData
  if type(A) == "table" and A.items then
    local n = 0
    for _ in pairs(A.items) do n = n + 1 end
    print("  App data: " .. tostring(A.house or "?") .. " " .. tostring(A.region or "") .. ", " .. n .. " items, prices " .. agoText(A.at or 0) .. ".")
  else
    print("  No app data yet: start the Market Intelligence app, then /reload (the addon FMITracker_Data must be enabled).")
  end
  local wait = ns.Scan.nextIn()
  print("  " .. (wait and ("next full scan in " .. wait .. " min.") or "full scan: ready."))
  local n = #DB.log
  print("|cff66ccffFMI Tracker " .. ns.VERSION .. "|r: " .. n .. " entries (written to the file on /reload or logout). Mails looked at: " .. ns.stats.mails .. ", auction invoices found: " .. ns.stats.invoices .. ".")
  for i = math.max(1, n - 4), n do print("  " .. DB.log[i]) end
end
