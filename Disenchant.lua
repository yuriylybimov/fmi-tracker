-- PriceHead: your disenchants. Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, Dbg, safe, clean = ns.now, ns.Dbg, ns.safe, ns.clean
local bagCounts = ns.Holdings.bagCounts

-- ---------------------------------------------------------------- your disenchants (0.13.0)
-- Every Disenchant you cast (spell 13262) with what came out: PriceHeadDB.de, one string per disenchant,
--   "ts|itemId|quality|itemLevel|classID|salvager|materials|character"
-- materials "id:qty,id:qty"; salvager 1 with the Arcane Salvager buff (aura 1283701), 0 without, ? when it changed during
-- the cast (that cast teaches neither). The disenchanted item is the one you clicked while the spell asked for a target
-- (C_Container.UseContainerItem), else the one item of armour or weapons that left the bags. Nothing is cast for you.
-- The app compares your results item by item with the chances it uses (Wowhead), with and without Salvager.
local DE_SPELL, SALVAGER_AURA, MAX_DE = 13262, 1283701, 5000
local deTarget, deCast, dePending = nil, nil, nil
local function salvager()
  local U = C_UnitAuras
  if U and U.GetPlayerAuraBySpellID then
    local ok, aura = pcall(U.GetPlayerAuraBySpellID, SALVAGER_AURA)
    return (ok and type(aura) == "table") and 1 or 0
  end
  if AuraUtil and AuraUtil.FindAuraBySpellID then return AuraUtil.FindAuraBySpellID(SALVAGER_AURA, "player", "HELPFUL") and 1 or 0 end
  return 0
end
local function deInfo(id)
  local fn = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  if not (fn and id) then return nil end
  local ok, name, _, quality, level, _, _, _, _, _, _, _, class = pcall(fn, id)
  if not ok or not name then return nil end
  if not class then
    local inst = (C_Item and C_Item.GetItemInfoInstant) or GetItemInfoInstant
    class = inst and select(6, inst(id))
  end
  return quality, level, class
end
local function DeTargetClicked(bag, slot)
  if not (SpellIsTargeting and SpellIsTargeting()) then return end
  local C = C_Container
  local info = C and C.GetContainerItemInfo and C.GetContainerItemInfo(bag, slot)
  if info and info.itemID then deTarget = { id = info.itemID, at = GetTime() } end
end
-- 0.14.1: Disenchant by its id or, on a client that gives it another id (Forever), by the spell's name; the first casts
-- leave a short trail in PriceHeadDB.dbg ("de ...") so a missing record can be explained
local deName
local function isDe(spell)
  if spell == DE_SPELL then return true end
  if not spell then return false end
  local nameOf = (C_Spell and C_Spell.GetSpellName) or (GetSpellInfo and function(id) return (GetSpellInfo(id)) end)
  if not nameOf then return false end
  deName = deName or nameOf(DE_SPELL) or "Disenchant"
  local ok, n = pcall(nameOf, spell)
  return ok and n == deName
end
local function DeSent(unit, castGUID, spell)
  if unit ~= "player" or not isDe(spell) then return end
  Dbg("de sent spell=" .. tostring(spell) .. " target=" .. tostring(deTarget and deTarget.id))
  deCast = { guid = castGUID, bags = bagCounts(), salv = salvager(), at = GetTime(),
             id = deTarget and GetTime() - deTarget.at < 30 and deTarget.id or nil }
  deTarget = nil
end
local function DeSucceeded(unit, castGUID, spell)
  if unit ~= "player" or not isDe(spell) then return end
  local c = deCast
  deCast = nil
  Dbg("de succeeded cast=" .. tostring(c ~= nil) .. " pending=" .. tostring(dePending ~= nil))
  if dePending and dePending.done then dePending = nil return end   -- the loot came first and is already recorded
  if not c or (c.guid and castGUID and c.guid ~= castGUID) then return end
  local salv = salvager()
  dePending = { at = GetTime(), id = c.id, bags = c.bags, salv = (salv == c.salv) and salv or "?" }
end
local function DeStopped(unit, castGUID, spell)
  if unit == "player" and isDe(spell) then deCast = nil end
end
-- the item that left the bags: one itemId of armour or weapons whose count went down
local function deGone(before)
  local now_, found = bagCounts(), nil
  for id, n in pairs(before or {}) do
    if (now_[id] or 0) < n then
      local _, _, class = deInfo(id)
      if class == 2 or class == 4 then
        if found then return nil end                       -- two candidates: not sure which, record nothing
        found = id
      end
    end
  end
  return found
end
local DeRecord
local function DeLoot()
  local p = dePending
  -- 0.14.1: the loot window can open before the cast reports success; a cast sent in the last 10 s then counts too
  if (not p or p.done) and deCast and GetTime() - deCast.at < 10 then
    p = { at = GetTime(), id = deCast.id, bags = deCast.bags, salv = deCast.salv, early = true }
    dePending = p
  end
  if not p or GetTime() - p.at > 8 or p.done then dePending = (p and not p.done and GetTime() - p.at <= 8) and p or nil return end
  local n = GetNumLootItems and GetNumLootItems() or 0
  Dbg("de loot slots=" .. n .. (p.early and " (before success)" or ""))
  if n < 1 then return end
  local mats = {}
  for slot = 1, n do
    local link = GetLootSlotLink and GetLootSlotLink(slot)
    local id = link and tonumber(link:match("item:(%d+)"))
    local qty = GetLootSlotInfo and select(3, GetLootSlotInfo(slot))
    if not id or not qty or qty <= 0 then return end         -- not loaded yet: LOOT_OPENED reads it again
    mats[id] = (mats[id] or 0) + qty
  end
  p.done = true
  dePending = nil
  if p.early then deCast = nil end
  DeRecord(p, mats, 0)
end
-- the item: the one clicked, else the one that left the bags; the bags may update a moment after the loot (two tries)
function DeRecord(p, mats, tries)
  local id = p.id or deGone(p.bags)
  if not id and tries < 2 and C_Timer and C_Timer.After then
    C_Timer.After(1, function() safe(DeRecord, p, mats, tries + 1) end)
    return
  end
  local quality, level, class = deInfo(id)
  if not id or not quality then Dbg("de no item: id=" .. tostring(id)) return end
  Dbg("de recorded " .. id)
  local parts = {}
  for mid, q in pairs(mats) do parts[#parts + 1] = mid .. ":" .. q end
  table.sort(parts)
  local line = { now(), id, quality, level or 0, class or 0, p.salv, table.concat(parts, ",") }
  ns.Named(function()
    line[8] = clean(ns.char())
    DB.de = DB.de or {}
    DB.de[#DB.de + 1] = table.concat(line, "|")
    if #DB.de > MAX_DE then table.remove(DB.de, 1) end
  end)
  ns.Noted()
end
PriceHead.deTargetClicked = DeTargetClicked

ns.On("PLAYER_LOGIN", function()
  -- 0.13.0: the bag item clicked while Disenchant asks for a target is the item disenchanted
  if C_Container and C_Container.UseContainerItem then hooksecurefunc(C_Container, "UseContainerItem", function(b, sl) safe(DeTargetClicked, b, sl) end) end
  -- 0.14.1: a left click on a bag slot while the spell waits for a target goes through PickupContainerItem
  if C_Container and C_Container.PickupContainerItem then hooksecurefunc(C_Container, "PickupContainerItem", function(b, sl) safe(DeTargetClicked, b, sl) end) end
end)
ns.On("UNIT_SPELLCAST_SENT", function(unit, _, castGUID, spell) safe(DeSent, unit, castGUID, spell) end)   -- unit, target name, cast GUID, spell id
ns.On("UNIT_SPELLCAST_SUCCEEDED", function(unit, castGUID, spell) safe(DeSucceeded, unit, castGUID, spell) end)   -- unit, cast GUID, spell id
local function stopped(unit, castGUID, spell) safe(DeStopped, unit, castGUID, spell) end
ns.On("UNIT_SPELLCAST_FAILED", stopped)
ns.On("UNIT_SPELLCAST_INTERRUPTED", stopped)
ns.On("LOOT_READY", function() safe(DeLoot) end)
ns.On("LOOT_OPENED", function() safe(DeLoot) end)
