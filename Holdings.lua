-- PriceHead: what the character holds (bags, bank, mail items, professions). Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, NoteSells, isVariant = ns.now, ns.NoteSells, ns.isVariant
local safe = ns.safe

-- ---------------------------------------------------------------- what the character holds
local function bagGroups()
  local out = { bags = {}, bank = {}, account = {} }
  local E = Enum and Enum.BagIndex
  if E then
    for name, id in pairs(E) do
      if type(id) == "number" then
        if name:find("^AccountBankTab") then out.account[#out.account + 1] = id
        elseif name:find("^CharacterBankTab") or name == "Bank" or name == "Reagentbank" or name:find("^BankBag") then out.bank[#out.bank + 1] = id
        elseif name == "Backpack" or name:find("^Bag_") or name == "ReagentBag" then out.bags[#out.bags + 1] = id end
      end
    end
  end
  local nb = NUM_BAG_SLOTS or 4
  if #out.bags == 0 then for id = 0, nb + 1 do out.bags[#out.bags + 1] = id end end
  if #out.bank == 0 then
    out.bank = { -1, -3 }
    for id = nb + 2, nb + 1 + (NUM_BANKBAGSLOTS or 7) do out.bank[#out.bank + 1] = id end
  end
  for _, ids in pairs(out) do table.sort(ids) end          -- a fixed walking order (pairs over Enum has none)
  return out
end

local function addTo(into, id, n, link)
  local key = isVariant(link) and ("v" .. id) or id
  into[key] = (into[key] or 0) + n
end

-- fn(bag, slot, info) for every filled slot of the containers; returns the number of slots the client answered for
local function eachSlot(ids, fn)
  local C, total = C_Container, 0
  if not C then return 0 end
  for _, bag in ipairs(ids) do
    local slots = C.GetContainerNumSlots(bag) or 0
    total = total + slots
    for slot = 1, slots do
      local info = C.GetContainerItemInfo(bag, slot)
      if info and info.itemID then fn(bag, slot, info) end
    end
  end
  return total
end

local function countBags(ids)
  -- returns the items, the number of slots the client answered for (0 slots = the client gave no reading) and, 0.15.0,
  -- the units the game says are bound (soulbound, warbound), per key: a worn piece shares its id with sellable ones
  local out, bound = {}, {}
  local total = eachSlot(ids, function(_, _, info)
    local n = info.stackCount or 1
    addTo(out, info.itemID, n, info.hyperlink)
    if info.isBound then addTo(bound, info.itemID, n, info.hyperlink) end
  end)
  return out, total, bound
end

-- Every filled slot of the character's bags (backpack, bags, reagent bag; never the bank): fn(bag, slot, info).
local function bagSlots(fn) eachSlot(bagGroups().bags, fn) end

-- The bank of the modern client (WoW Forever, Retail): tabs the player bought, asked from the game as BagBrother does
-- (C_Bank.FetchPurchasedBankTabData(Enum.BankType.Character / .Account), each tab is a container with its own bag id).
-- Older clients: the fixed bank containers from bagGroups().
local function bankBagIds()
  local out = { char = {}, account = {} }
  local CB, BT = C_Bank, Enum and Enum.BankType
  if CB and CB.FetchPurchasedBankTabData and BT then
    for key, kind in pairs({ char = BT.Character, account = BT.Account }) do
      if kind ~= nil then
        local ok, tabs = pcall(CB.FetchPurchasedBankTabData, kind)
        if ok and type(tabs) == "table" then
          for _, tab in pairs(tabs) do
            if type(tab) == "table" and tab.ID then out[key][#out[key] + 1] = tab.ID end
          end
        end
      end
    end
  end
  if #out.char == 0 then
    local g = bagGroups()
    out.char = g.bank
    if #out.account == 0 then out.account = g.account end
  end
  return out
end

local bankOpen, bagTimer = false, false

-- Professions: skill line ids from GetProfessions (the same ids on every client language). Where that call does not exist,
-- the English skill names from the skill list are kept as a fallback. An empty answer never replaces a known list (logout).
local function packed(...) return select("#", ...), { ... } end
local function ScanProfessions()
  local me = DB.chars[ns.char()]
  if not me then return end
  local found, names = {}, {}
  if GetProfessions and GetProfessionInfo then
    local n, list = packed(GetProfessions())
    for i = 1, n do
      local idx = list[i]
      if idx then
        local _, _, level, _, _, _, line = GetProfessionInfo(idx)
        if line then found[line] = level or 0 end
      end
    end
  end
  if not next(found) and GetNumSkillLines and GetSkillLineInfo then
    for i = 1, GetNumSkillLines() do
      local name, header, _, level = GetSkillLineInfo(i)
      if name and not header then names[name] = level or 0 end
    end
  end
  if next(found) or next(names) or not me.prof then
    me.prof, me.profNames, me.profAt = found, names, now()
  end
end


-- Read only while the bank window is open: the client answers for the bank then and not after it closes.
-- A reading with no slots at all is "no answer" and never replaces what is known; an empty bank with slots is real.
local function ScanBank()
  local me = DB.chars[ns.char()]
  if not me or not bankOpen then return end
  local ids = bankBagIds()
  local bank, slots, bbound = countBags(ids.char)
  if slots > 0 then me.bank, me.boundBank, me.bankAt = bank, bbound, now() end
  local account, aslots, abound = countBags(ids.account)
  if aslots > 0 then DB.account, DB.accountBound, DB.accountAt = account, abound, now() end
  NoteSells(bank)
  NoteSells(account)
end

local function ScanHoldings()
  local me = DB.chars[ns.char()]
  if not me then return end
  pcall(ScanProfessions)
  local g = bagGroups()
  local bags, _, bound = countBags(g.bags)
  local money = GetMoney() or 0
  -- During logout and reload the client answers with empty bags and 0 money: keep the last real reading instead, and
  -- write nothing when there was none (0.31.3).
  local Gold = ns.Gold                               -- nil after an update without a restart of the game: the file is new
  if not next(bags) and money == 0 then
    if Gold then safe(Gold.still) end
    return
  end
  me.bags, me.boundBags, me.bagsAt = bags, bound, now()
  NoteSells(bags)
  me.money, me.level = money, UnitLevel("player")
  if Gold then safe(Gold.note, money) end
  if bankOpen then ScanBank() end
end

local function ScanMailItems()
  local me = DB.chars[ns.char()]
  if not me or not GetInboxNumItems or not GetInboxItem then return end
  local out, num = {}, GetInboxNumItems() or 0
  for i = 1, num do
    -- 0.27.0: goods sent cash on delivery are the sender's until they are paid
    local _, _, _, _, _, cod = GetInboxHeaderInfo(i)
    for j = 1, ((cod or 0) > 0 and 0) or ATTACHMENTS_MAX_RECEIVE or 16 do
      local ok, _, id, _, count = pcall(GetInboxItem, i, j)
      if ok and id then
        local link = GetInboxItemLink and GetInboxItemLink(i, j)
        addTo(out, id, count or 1, link)
      end
    end
  end
  me.mail, me.mailAt = out, now()
  NoteSells(out)
end

local function ScheduleHoldings()
  if bagTimer then return end
  bagTimer = true
  local function run() bagTimer = false; if DB then ScanHoldings() end end
  if C_Timer and C_Timer.After then C_Timer.After(1, run) else run() end
end

local function bagCounts()
  local counts = {}
  local C = C_Container
  if not C then return counts end
  local last = (NUM_BAG_SLOTS or 4) + 1                  -- the reagent bag slot where there is one
  for bag = 0, last do
    local slots = C.GetContainerNumSlots(bag) or 0
    for slot = 1, slots do
      local info = C.GetContainerItemInfo(bag, slot)
      if info and info.itemID then counts[info.itemID] = (counts[info.itemID] or 0) + (info.stackCount or 1) end
    end
  end
  return counts
end

-- Can this character disenchant: it has Enchanting (its skill line; its English name on a client without the lines)
local function enchants()
  local me = DB and DB.chars[ns.char()]
  return me and ((me.prof or {})[333] or (me.profNames or {}).Enchanting) and true or false
end

ns.Holdings = { enchants = enchants, bagCounts = bagCounts, bagSlots = bagSlots, schedule = ScheduleHoldings, mailItems = ScanMailItems }

ns.On("PLAYER_ENTERING_WORLD", function() safe(ScheduleHoldings) end)
ns.On("PLAYER_LOGOUT", function()
  bagTimer = false
  safe(ScanHoldings)
  DB.savedAt = now()                                 -- the game writes the file right after this event
end)
ns.On("BANKFRAME_OPENED", function()
  bankOpen = true
  safe(ScanBank)
  safe(ScheduleHoldings)
end)
local function bankChanged() if bankOpen then safe(ScheduleHoldings) end end
ns.On("PLAYERBANKSLOTS_CHANGED", bankChanged)
ns.On("BANK_TABS_CHANGED", bankChanged)             -- not on every client
ns.On("BANKFRAME_CLOSED", function()
  bankOpen = false                                   -- the last reading taken while it was open stands
end)
-- BAG_UPDATE_DELAYED: ScheduleHoldings runs after the merchant check, so Ledger.lua handles that event and calls ns.Holdings.schedule
