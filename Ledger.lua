-- FMI Tracker: auction mail invoices, vendors, and the money spent right after repairs, flights and trainers. Part of the 0.14.2 module split.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local unpack = unpack or table.unpack
local now, Log, Dbg, safe = ns.now, ns.Log, ns.Dbg, ns.safe
local itemName, itemIdOf = ns.itemName, ns.itemIdOf
local bagCounts = ns.Holdings.bagCounts
local SEEN_DAYS = 45

-- ---------------------------------------------------------------- auction mail invoices
local stats = { mails = 0, invoices = 0 }   -- this session, shown by /ph

ns.stats = stats

local function invoiceFor(i)
  -- Reading the mail text loads the invoice (and marks the mail as read, nothing else). The "is an invoice" flag of the text is not
  -- trusted: on the Retail client an "Auction won" mail reports false and still has its invoice.
  if GetInboxText then pcall(GetInboxText, i) end
  local get = GetInboxInvoiceInfo or (C_Mail and C_Mail.GetInboxInvoiceInfo)
  if not get then return nil end
  local ok, invoiceType, itemName, playerName, bid, buyout, deposit, consignment, _, _, _, count = pcall(get, i)
  Dbg("invoice ok=" .. tostring(ok) .. " type=" .. tostring(invoiceType) .. " item=" .. tostring(itemName) .. " bid=" .. tostring(bid) ..
      " buyout=" .. tostring(buyout) .. " deposit=" .. tostring(deposit) .. " cut=" .. tostring(consignment) .. " count=" .. tostring(count))
  if not ok or not invoiceType then return nil end
  return invoiceType, itemName, playerName, bid, buyout, deposit, consignment, count
end

-- Without invoice data the subject still says what happened: "Auction won: X" / "Auction successful: X".
local function prefixOf(fmt)
  if type(fmt) ~= "string" then return nil end
  local p = fmt:gsub("%%s", "")
  p = p:gsub("^%s+", ""):gsub("%s+$", "")
  return p ~= "" and p or nil
end

-- 0.19.5: a lot bigger than one stack comes back (or is bought) as one mail with a stack per attachment: 25 Stonescale
-- Eel = 20 + 5. The item of the mail is its first attachment still there; the count is every attachment of that item
-- (reading only the first logged 20 of 25, and the app took the other 5 for sold).
local function attached(i)
  local itemId, total = nil, 0
  for j = 1, (ATTACHMENTS_MAX_RECEIVE or 16) do
    local ok, _, id, _, n = pcall(GetInboxItem, i, j)
    if ok and id and (itemId == nil or id == itemId) then itemId = id; total = total + (n or 1) end
  end
  return itemId, total
end

local function fromSubject(i, subject, money)
  if type(subject) ~= "string" then return nil end
  local won, sold = prefixOf(AUCTION_WON_MAIL_SUBJECT), prefixOf(AUCTION_SOLD_MAIL_SUBJECT)
  local expired, removed = prefixOf(AUCTION_EXPIRED_MAIL_SUBJECT), prefixOf(AUCTION_REMOVED_MAIL_SUBJECT)
  local name
  -- 0.14.0: an auction that came back unsold ("Auction expired: X") or that you cancelled ("Auction cancelled: X"). The
  -- item is attached; the mail has no price. The app uses these to tell which of your lots left the auction house
  -- without a sale (the demand audit), never as money.
  for _, back in ipairs({ { expired, "expired" }, { removed, "cancelled" } }) do
    if back[1] and subject:sub(1, #back[1]) == back[1] then
      name = subject:sub(#back[1] + 1):gsub("^%s+", "")
      local itemId, n = attached(i)
      if not itemId then return nil end                    -- the item is already taken: nothing to tell it by
      return back[2], name, "", 0, 0, 0, 0, n, itemId
    end
  end
  if won and subject:sub(1, #won) == won then
    name = subject:sub(#won + 1):gsub("^%s+", "")
    local itemId, n = attached(i)
    return "buyer", name, "", 0, 0, 0, 0, n, itemId
  elseif sold and subject:sub(1, #sold) == sold then
    name = subject:sub(#sold + 1):gsub("^%s+", "")
    return "seller", name, "", 0, money or 0, 0, 0, 0, nil
  end
  return nil
end

-- What each mail said, per session. Identical mails (same sender, subject, money, expiry minute) are told apart by their
-- order in the inbox ("#1", "#2"), so two equal sales are two entries. A mail that told nothing gets three looks at most.
local looked = {}

local function pack(...) return { n = select("#", ...), ... } end

-- 0.25.0: what the last look at the box saw, shown and waiting on the server (over 50 mails the game shows 50); logged
-- as one `mb` line when the box closes, so the app knows whether every mail could be read (21 Dec, Retail: 28 posts
-- stayed unpaid because their mails were past the 50 shown)
local box = nil

local function ScanMail()
  if not GetInboxNumItems then return end
  local num, total = GetInboxNumItems()
  num = num or 0
  box = { num = num, total = math.max(total or num, num) }
  local t = now()
  local order, here = {}, {}
  DB.seenN = DB.seenN or {}
  for i = 1, num do
    local _, _, sender, subject, money, _, daysLeft = GetInboxHeaderInfo(i)
    local minute = math.floor((t + (daysLeft or 0) * 86400) / 60)
    local sig0 = table.concat({ tostring(sender), tostring(subject), tostring(money), minute }, ":")
    order[sig0] = (order[sig0] or 0) + 1
    local sig = sig0 .. "#" .. order[sig0]
    local r = looked[sig]
    if type(r) ~= "table" and (r or 0) < 3 then
      local res = pack(invoiceFor(i))
      if not res[1] then res = pack(fromSubject(i, subject, money)) end
      stats.mails = stats.mails + 1
      if res[1] then stats.invoices = stats.invoices + 1; looked[sig] = res else looked[sig] = (r or 0) + 1 end
      Dbg("mail " .. tostring(sender) .. " / " .. tostring(subject) .. " money=" .. tostring(money) .. " -> " .. tostring(res[1]))
      r = looked[sig]
    end
    if type(r) == "table" and r[1] and r[2] then
      local invoiceType, itemName, playerName, bid, buyout, deposit, consignment, count, itemId = unpack(r, 1, 9)
      local price = (bid and bid > 0) and bid or (buyout or 0)
      -- 0.11.11: the buyer's name is not part of the key. The game can give a mail's invoice first without the name and
      -- a moment later (after a reload) with it; with the name in the key one sale was logged twice. Keys written by
      -- 0.11.10 and older with a name still count as seen, so mails already logged are not logged again.
      local base = table.concat({ invoiceType, itemName, "", price, deposit or 0, consignment or 0, count or 0 }, ":")
      local named = (playerName and playerName ~= "") and
        table.concat({ invoiceType, itemName, playerName, price, deposit or 0, consignment or 0, count or 0 }, ":") or nil
      -- the expiry estimate moves by a second or two between looks: a neighbouring minute is the same group of mails
      local key = base .. ":" .. minute
      if not DB.seen[key] then
        for _, m in ipairs({ minute - 1, minute + 1 }) do
          if DB.seen[base .. ":" .. m] then key = base .. ":" .. m; break end
        end
      end
      if not DB.seen[key] and named then
        for _, m in ipairs({ minute, minute - 1, minute + 1 }) do
          if DB.seen[named .. ":" .. m] then key = named .. ":" .. m; break end
        end
      end
      here[key] = (here[key] or 0) + 1
      local logged = DB.seenN[key] or (DB.seen[key] and 1 or 0)
      if here[key] > logged then              -- one more identical mail than recorded so far: a new sale or purchase
        DB.seen[key], DB.seenN[key] = t, here[key]
        local id = itemId or itemIdOf(GetInboxItemLink and GetInboxItemLink(i, 1)) or itemIdOf(itemName)
        if invoiceType == "seller" then
          Log("as", id, itemName, count or 0, price, consignment or 0, deposit or 0)
        elseif invoiceType == "buyer" then
          Log("ab", id, itemName, count or 0, price, 0, 0)
        elseif invoiceType == "expired" or invoiceType == "cancelled" then
          -- c: when the mail was sent (an auction house mail lasts 30 days), so the app can find the lot that left then
          local sent = math.max(0, math.floor(t + (daysLeft or 0) * 86400 - 30 * 86400))
          Log(invoiceType == "expired" and "ae" or "ac", id, itemName, count or 1, 0, 0, sent)
        end
      end
    end
  end
end

-- ---------------------------------------------------------------- vendors
local merchant = nil          -- {bags = {itemId = count}, at = time}

local function sellPriceOf(id)
  local fn = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  if not fn then return 0 end
  local ok, a, b, c, d, e, f2, g, h, i2, j, price = pcall(fn, id)
  if ok and type(price) == "number" then return price end
  return 0
end

local pendingMoney = nil      -- {kind, money, until}
local lastMoney = nil

local function CheckMerchant()
  if not merchant then return end
  local counts = bagCounts()
  local sold, bought, nSold, nBought = {}, {}, 0, 0
  for id, c in pairs(merchant.bags) do
    local n = counts[id] or 0
    if n < c then sold[id] = c - n; nSold = nSold + 1 end
  end
  for id, n in pairs(counts) do
    local c = merchant.bags[id] or 0
    if n > c then bought[id] = n - c; nBought = nBought + 1 end
  end
  local money = GetMoney()
  local dm = money - (merchant.money or money)
  if nSold > 0 or nBought > 0 then Dbg("merchant sold=" .. nSold .. " bought=" .. nBought .. " money change=" .. dm) end
  if nSold > 0 and nBought == 0 and dm > 0 then
    local weight, total = {}, 0
    for id, q in pairs(sold) do weight[id] = math.max(sellPriceOf(id), 1) * q; total = total + weight[id] end
    for id, q in pairs(sold) do
      Log("vs", id, itemName(id), q, dm * weight[id] / total, 0, 0)
    end
  elseif nBought > 0 and nSold == 0 and dm < 0 then
    local total = 0
    for id, q in pairs(bought) do total = total + q end
    for id, q in pairs(bought) do
      Log("vb", id, itemName(id), q, (-dm) * q / total, 0, 0)
    end
  end
  if nSold > 0 or nBought > 0 then
    merchant.bags, merchant.money = counts, money
  end
end

-- ---------------------------------------------------------------- repairs, flights, trainers: the money spent right after
local function Expect(kind)
  pendingMoney = { kind = kind, money = GetMoney(), expires = GetTime() + 3 }
end

local function OnMoney()
  local m = GetMoney()
  if pendingMoney then
    if GetTime() > pendingMoney.expires then
      pendingMoney = nil
    elseif m < pendingMoney.money then
      Log(pendingMoney.kind, 0, "", 1, pendingMoney.money - m, 0, 0)
      pendingMoney = nil
    end
  end
  if merchant then
    merchant.money = merchant.money or m
    if C_Timer and C_Timer.After then C_Timer.After(0.6, CheckMerchant) end
  end
  lastMoney = m
end

-- a profession trainer (IsTradeskillTrainer) or a class / riding one; asked at the purchase, while the trainer is open
local function trainerKind()
  if IsTradeskillTrainer and IsTradeskillTrainer() then return "tp" end
  return "tr"
end

local function hook(name, kind)
  local fn = _G[name]
  if type(fn) == "function" then hooksecurefunc(name, function() Expect(kind) end) return true end
  return false
end


ns.On("ADDON_LOADED", function()
  local t = now()
  DB.seenN = DB.seenN or {}
  for k, v in pairs(DB.seen) do if t - v > SEEN_DAYS * 86400 then DB.seen[k], DB.seenN[k] = nil, nil end end
end)

ns.On("PLAYER_LOGIN", function()
  hook("RepairAllItems", "rp")
  hook("TakeTaxiNode", "tx")
  if type(BuyTrainerService) == "function" then hooksecurefunc("BuyTrainerService", function() Expect(trainerKind()) end) end
  if C_Trainer and C_Trainer.BuyProvidedService then hooksecurefunc(C_Trainer, "BuyProvidedService", function() Expect(trainerKind()) end) end
end)

-- The mailbox, the merchant and the bag change that follows are handled here in the order the single-file addon ran them
-- (Save.lua runs its part after this one; where a step must come between, this file calls it).
local function mailOpened()
  ns.host = "mail"
  safe(ScanMail)
  safe(ns.Holdings.mailItems)
end
ns.On("MAIL_SHOW", mailOpened)
ns.On("MAIL_INBOX_UPDATE", mailOpened)
ns.On("MAIL_CLOSED", function()
  ns.host = nil
  if box then
    -- mb|0||shown|on the server: the box was read whole when the two are equal
    safe(ns.LogQuiet, "mb", 0, "", box.num, box.total, 0, 0)
    box = nil
  end
end)
ns.On("MERCHANT_SHOW", function()
  merchant = { bags = bagCounts(), money = GetMoney() }
  ns.host = "merchant"
  safe(ns.Save.update)
  Dbg("merchant opened")
end)
ns.On("MERCHANT_CLOSED", function()
  safe(CheckMerchant)
  Dbg("merchant closed")
  merchant = nil
  ns.host = nil
end)
ns.On("BAG_UPDATE_DELAYED", function()
  if merchant then safe(CheckMerchant) end
  safe(ns.Holdings.schedule)
end)
ns.On("PLAYER_MONEY", function() safe(OnMoney) end)
