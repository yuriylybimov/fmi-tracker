-- FMI Tracker: saving for the app: the save button, the plate and the sync. Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, safe = ns.now, ns.safe

-- ---------------------------------------------------------------- saving for the app
-- The game writes FMITracker.lua only on /reload, logout or exit; an addon cannot write it in any other way. So after a
-- mailbox or a merchant closes with new entries, a small plate offers a one-click save: its button calls ReloadUI() (a
-- click is the player's own action). Never in combat or in an instance (it waits and comes back after); "Later" waits
-- until there is something new again; the plate hides by itself after 45 s. /fmit prompt off switches it off.
local prompt, promptShown, snoozedAt, pending = nil, false, 0, false
local function quietPlace()
  if InCombatLockdown and InCombatLockdown() then return true end
  if IsInInstance then local inside = IsInInstance(); if inside then return true end end
  return false
end
local function HidePrompt()
  promptShown = false
  if prompt then prompt:Hide() end
end
-- 0.11.0: the app's prices in the game are older than an hour (the game reads them only on a reload). Not when the last
-- sync reload brought nothing newer (the app is not running): then not again for 2 h.
local function appStale()
  local A = type(FMITrackerAppData) == "table" and FMITrackerAppData or nil
  if not (A and DB) then return false end
  local w = A.written or A.at
  if not w or now() - w < 3600 then return false end
  if DB.syncFrom and DB.syncFrom == w and now() - (DB.syncAt or 0) < 7200 then return false end
  return true
end
local function SaveNow()
  local A = type(FMITrackerAppData) == "table" and FMITrackerAppData or nil
  if DB then DB.syncFrom, DB.syncAt = A and (A.written or A.at) or nil, now() end
  ReloadUI()
end
local function agoTextShort()
  local A = type(FMITrackerAppData) == "table" and FMITrackerAppData or {}
  local d = now() - (A.written or A.at or now())
  return d < 7200 and (math.floor(d / 60) .. " min") or (math.floor(d / 3600) .. " h")
end
-- 0.11.0: sync on its own when a mailbox, a merchant or the auction house closes, if there is something to save or the
-- app's prices are stale: never in combat or an instance, at most every 20 min. 0.14.4: only after /fmit autosync on.
local function AutoSync()
  if not (DB and DB.opt and DB.opt.autosync == true) then return end
  if not (ns.unsaved() > 0 or appStale()) or quietPlace() then return end
  if now() - (DB.lastAuto or 0) < 1200 then return end
  DB.lastAuto = now()
  print("|cff66ccffFMI Tracker|r: saving for the app and loading its newest prices (reloads the interface). /fmit autosync off stops this.")
  -- 0.11.7: never reload while the auction house list is being read (the reload cut the Forever read at 45%); it waits for
  -- the end of the read, at most 2 minutes
  local waited = 0
  local function go()
    if ns.Scan.reading() and waited < 120 and C_Timer and C_Timer.After then waited = waited + 1; C_Timer.After(1, go) return end
    SaveNow()
  end
  if C_Timer and C_Timer.After then C_Timer.After(1, go) else SaveNow() end
end
local function SavePrompt()
  if prompt then return prompt end
  local p = CreateFrame("Frame", "FMITrackerSavePrompt", UIParent, BackdropTemplateMixin and "BackdropTemplate" or nil)
  p:SetSize(320, 78)
  p:SetPoint("TOP", UIParent, "TOP", 0, -110)
  p:SetFrameStrata("DIALOG")
  if p.SetBackdrop then
    p:SetBackdrop({ bgFile = "Interface\\Tooltips\\UI-Tooltip-Background", edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
                    tile = true, tileSize = 16, edgeSize = 14, insets = { left = 4, right = 4, top = 4, bottom = 4 } })
    p:SetBackdropColor(0.06, 0.05, 0.04, 0.95)
    p:SetBackdropBorderColor(0.80, 0.50, 0.20, 0.9)
  end
  p.text = p:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  p.text:SetPoint("TOPLEFT", 12, -10)
  p.text:SetPoint("TOPRIGHT", -12, -10)
  p.text:SetJustifyH("LEFT")
  local save = CreateFrame("Button", nil, p, "UIPanelButtonTemplate")
  save:SetSize(150, 22)
  save:SetPoint("BOTTOMLEFT", 12, 10)
  save:SetText("Save for the app")
  save:SetScript("OnClick", SaveNow)
  local later = CreateFrame("Button", nil, p, "UIPanelButtonTemplate")
  later:SetSize(80, 22)
  later:SetPoint("LEFT", save, "RIGHT", 8, 0)
  later:SetText("Later")
  later:SetScript("OnClick", function() FMITracker.later() end)
  p:Hide()
  prompt = p
  return p
end
local snoozeUntil = 0
local function saveMode() return (DB and DB.opt and DB.opt.save) or "off" end        -- 0.14.4: off by default
local function OfferSave()
  if not DB or saveMode() ~= "popup" then return end
  if ns.unsaved() < 1 or ns.unsaved() <= snoozedAt or now() < snoozeUntil then return end
  if quietPlace() then pending = true; return end
  pending = false
  local p = SavePrompt()
  p.text:SetText(("|cff66ccffFMI Tracker|r: %d new %s not saved for the app yet. Saving reloads the interface (a few seconds).")
    :format(ns.unsaved(), ns.unsaved() == 1 and "entry" or "entries"))
  p:Show()
  promptShown = true
  local shownAt = ns.unsaved()
  if C_Timer and C_Timer.After then C_Timer.After(45, function() if promptShown and ns.unsaved() == shownAt then HidePrompt() end end) end
end
-- for other addons and the tests: how many entries wait for the next write, and whether the plate is up
-- /fmit reminder button: a small button inside the mailbox, merchant or auction house window, above its bottom-right
-- corner (a child of the window: it hides with it and covers none of the tabs under it), only while one is open and
-- something is unsaved. Nothing pops up. Off by default since 0.14.4.
local saveBtn, btnShown = nil, false
local function hostFrame()
  return (ns.host == "mail" and MailFrame) or (ns.host == "merchant" and MerchantFrame)
    or (ns.host == "ah" and (AuctionHouseFrame or AuctionFrame)) or nil
end
local function UpdateSaveButton()
  local host = hostFrame()
  if host and host.IsShown and host:IsShown() == false then ns.host, host = nil, nil end   -- the window is gone
  local want = DB and saveMode() == "button" and ns.host and (ns.unsaved() > 0 or appStale())
  if not want then
    if saveBtn then saveBtn:Hide() end
    btnShown = false
    return
  end
  if not saveBtn then
    saveBtn = CreateFrame("Button", "FMITrackerSaveButton", host or UIParent, "UIPanelButtonTemplate")
    saveBtn:SetSize(176, 22)
    saveBtn:SetScript("OnClick", SaveNow)
    saveBtn:SetScript("OnEnter", function(self)
      if not GameTooltip then return end
      GameTooltip:SetOwner(self, "ANCHOR_TOP")
      GameTooltip:AddLine("FMI Tracker")
      if ns.unsaved() > 0 then
        GameTooltip:AddLine("Writes the new entries for the Market Intelligence app and loads its newest prices. The game does both only on a reload or logout, so this reloads the interface (a few seconds).", 1, 1, 1, true)
      else
        GameTooltip:AddLine("The app's prices in your tooltips are " .. agoTextShort() .. " old. The game reads the app's newer ones only on a reload, so this reloads the interface (a few seconds).", 1, 1, 1, true)
      end
      GameTooltip:Show()
    end)
    saveBtn:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
  end
  saveBtn:SetParent(host or UIParent)
  saveBtn:ClearAllPoints()
  if host then
    saveBtn:SetPoint("BOTTOMRIGHT", host, "BOTTOMRIGHT", -8, 8)
    local lvl = host.GetFrameLevel and host:GetFrameLevel()
    if lvl then saveBtn:SetFrameLevel(lvl + 20) end
  else
    saveBtn:SetPoint("TOP", UIParent, "TOP", 0, -110)
  end
  saveBtn:SetText(ns.unsaved() > 0 and ("Save for the app (%d)"):format(ns.unsaved()) or "Load the app's prices")
  saveBtn:Show()
  btnShown = true
end
local listeners = {}                     -- the FMI tab's "Save (N)" (Sell/UI.lua)
ns.afterLog = function()
  if ns.host then UpdateSaveButton() end
  for _, fn in ipairs(listeners) do safe(fn) end
end
local function later() snoozedAt = ns.unsaved(); snoozeUntil = now() + 1800; HidePrompt() end
FMITracker.unsaved = ns.unsaved
FMITracker.promptShown = function() return promptShown end
FMITracker.buttonShown = function() return btnShown end
FMITracker.saveButton = function() return saveBtn end
FMITracker.offer, FMITracker.save, FMITracker.later = OfferSave, SaveNow, later
ns.Save = { now = SaveNow, hidePrompt = HidePrompt, update = UpdateSaveButton, stale = appStale,
            onChange = function(fn) listeners[#listeners + 1] = fn end }

-- Ledger.lua has already set ns.host for the mailbox and the merchant and runs the merchant's own steps; the steps here
-- follow it. The merchant opening is finished in Ledger.lua (it must write its Dbg line after the button).
ns.On("MAIL_SHOW", function() safe(UpdateSaveButton) end)
ns.On("MAIL_INBOX_UPDATE", function() safe(UpdateSaveButton) end)
ns.On("MAIL_CLOSED", function()
  safe(UpdateSaveButton)
  safe(OfferSave)
  safe(AutoSync)
end)
ns.On("MERCHANT_CLOSED", function()
  safe(UpdateSaveButton)
  safe(OfferSave)
  safe(AutoSync)
end)
ns.On("AUCTION_HOUSE_SHOW", function()
  ns.host = "ah"
  safe(UpdateSaveButton)
end)
ns.On("AUCTION_HOUSE_CLOSED", function()
  if ns.host == "ah" then ns.host = nil end
  ns.Scan.houseClosed()                              -- a scan that was only waiting stops waiting (Scan.lua)
  safe(UpdateSaveButton)
  safe(AutoSync)
end)
-- a window closed: the button goes with it (it is the window's child; this also clears ns.host)
ns.On("PLAYER_INTERACTION_MANAGER_FRAME_HIDE", function() safe(UpdateSaveButton) end)
ns.On("PLAYER_REGEN_ENABLED", function() if pending then safe(OfferSave) end end)
ns.On("PLAYER_ENTERING_WORLD", function() if pending then safe(OfferSave) end end)
