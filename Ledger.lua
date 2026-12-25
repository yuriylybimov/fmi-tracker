-- PriceHead: auction mail invoices, vendors, and the money spent right after repairs, flights and trainers. Part of the 0.14.2 module split.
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
  ns.DbgMail("invoice ok=" .. tostring(ok) .. " type=" .. tostring(invoiceType) .. " item=" .. tostring(itemName) .. " bid=" .. tostring(bid) ..
      " buyout=" .. tostring(buyout) .. " deposit=" .. tostring(deposit) .. " cut=" .. tostring(consignment) .. " count=" .. tostring(count))
  if not ok or not invoiceType then return nil end
  return invoiceType, itemName or "", playerName, bid, buyout, deposit, consignment, count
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

local function ofAuction(subject)
  if type(subject) ~= "string" then return false end
  for _, fmt in ipairs({ AUCTION_WON_MAIL_SUBJECT or false, AUCTION_SOLD_MAIL_SUBJECT or false, AUCTION_EXPIRED_MAIL_SUBJECT or false,
                         AUCTION_REMOVED_MAIL_SUBJECT or false }) do
    local p = prefixOf(fmt)
    if p and subject:sub(1, #p) == p then return true end
  end
  return false
end

-- The units of a lot that came back: the subject says them ("Auction expired: Stonescale Eel (25)"; without a number it is
-- one). With full bags a stack may be taken and the other left, so what is attached can be less.
local function unitsOf(name, n)
  return math.max(tonumber(name:match("%((%d+)%)$")) or 0, n)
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
      return back[2], name, "", 0, 0, 0, 0, unitsOf(name, n), itemId
    end
  end
  if won and subject:sub(1, #won) == won then
    name = subject:sub(#won + 1):gsub("^%s+", "")
    local itemId, n = attached(i)
    return "buyer", name, "", 0, 0, 0, 0, n, itemId
  elseif sold and subject:sub(1, #sold) == sold then
    if (money or 0) <= 0 then return nil end                -- the gold is already taken: nothing to tell it by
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
-- 0.31.2: with it the gold of the player's sales that lies in the box. Only sales already logged: so what the log says was
-- sold and what came to the character add up. `known`: the server has sent the box, every sale in it is counted and no
-- click waits for its answer.
local box = nil               -- {num, total, gold, known}
local shut = true             -- the window is closed: what the game says of the box now is no look at it
local settling = nil          -- the line said "not certain" for a click alone: {num, total, gold, money, sum, at}, until its gold comes

-- After a login or a /reload the game shows a mail before it knows what it says: its gold is there, its subject is this.
local function notLoaded(subject, sender)
  return type(subject) ~= "string" or subject == "" and not sender or subject == "Retrieving data" or subject == RETRIEVING_DATA
end

-- 0.27.0: cash on delivery. What each mail of the box asks for, read at every look: once it is taken the mail answers
-- nothing any more. Logged only when the gold really goes (codPaid), so a mail returned or refused is no purchase.
local COD_WAIT = 15           -- seconds the server has to take the gold
local cods = {}               -- inbox index -> {from, key, price, id, name, qty, ids; clicks, expires, paid}
local codTaken = {}           -- the ones clicked and not paid yet, oldest first
local takes = {}              -- every click on a mail, newest last: {at, c = its entry of cods or nil}

-- The item and its count when the mail holds one kind of item. Several kinds have one price for all: no item id and the
-- names together, so the price is never put on one of them.
local function codGoods(i)
  local first, total, names, seen = nil, 0, {}, {}
  for j = 1, (ATTACHMENTS_MAX_RECEIVE or 16) do
    local ok, name, id, _, n = pcall(GetInboxItem, i, j)
    if ok and id then
      first = first or id
      total = total + (n or 1)
      if not seen[id] then seen[id] = true; names[#names + 1] = name or itemName(id) end
    end
  end
  if #names > 1 then return 0, table.concat(names, ", "), 1, seen end
  return first, names[1], total, seen
end

-- An entry stays with its mail from look to look (a click on it is remembered), though the places move as mails leave.
-- Equal mails cannot be told apart: when there are fewer of them than before, the ones taken are the ones that left; a new
-- one comes on top.
local function ScanCod()
  if not GetInboxNumItems then return end
  local t, old, fresh, order = GetTime(), {}, {}, {}
  for i = 1, #cods do
    local c = cods[i]
    if c and not (c.paid and t > c.expires) then
      old[c.key] = old[c.key] or {}
      table.insert(old[c.key], c)
    end
  end
  cods = {}
  for i = 1, GetInboxNumItems() or 0 do
    cods[i] = false
    local _, _, sender, subject, _, price = GetInboxHeaderInfo(i)
    if type(price) == "number" and price > 0 then
      local id, name, qty, ids = codGoods(i)
      if id then
        local key = table.concat({ tostring(sender), tostring(subject), price, id, qty }, ":")
        cods[i] = { from = sender, key = key, price = price, id = id, name = name, qty = qty, ids = ids }
        if not fresh[key] then fresh[key] = {}; order[#order + 1] = key end
        table.insert(fresh[key], i)
      end
    end
  end
  for _, key in ipairs(order) do
    local was, at = old[key] or {}, fresh[key]
    for _, gone in ipairs({ "paid", "clicks" }) do
      for k = #was, 1, -1 do if #was > #at and was[k][gone] then table.remove(was, k) end end
    end
    while #was > #at do table.remove(was) end
    for k = 1, #was do
      local i = at[#at - #was + k]
      was[k].name = cods[i].name                -- the game may name an item only at a later look
      cods[i] = was[k]
    end
  end
end

local function dropTaken(c)
  c.clicks = nil
  for k, x in ipairs(codTaken) do if x == c then table.remove(codTaken, k); return end end
end

local function codExpire()
  local t = GetTime()
  for k = #codTaken, 1, -1 do if t > codTaken[k].expires then dropTaken(codTaken[k]) end end
  for k = #takes, 1, -1 do if t > takes[k].at + COD_WAIT then table.remove(takes, k) end end
end

local function TakeCod(i)
  codExpire()
  local c = cods[i] or nil
  if c and c.paid then c = nil end
  takes[#takes + 1] = { at = GetTime(), c = c }
  if not c then return end
  if not c.clicks then codTaken[#codTaken + 1] = c end
  c.clicks = (c.clicks or 0) + 1
  c.expires = GetTime() + COD_WAIT
end

-- The game refused a take (full bags, the one before not done yet): the newest click, on the item it names when it does.
local function codRefused(id)
  codExpire()
  for k = #takes, 1, -1 do
    local c = takes[k].c
    if type(id) ~= "number" or (c and c.ids[id]) then
      table.remove(takes, k)
      if c and c.clicks then
        c.clicks = c.clicks - 1
        if c.clicks < 1 then dropTaken(c) end
      end
      return
    end
  end
end

local function codLog(c)
  dropTaken(c)
  c.paid = true
  local own = ns.Gold and ns.Gold.own and ns.Gold.own(c.from)
  if own then return ns.Gold.move(-c.price, own) end         -- between the player's own characters: no purchase (0.32.0)
  Log("cb", c.id, c.name, c.qty, c.price, 0, 0)
end

-- `spent` copper just left: the purchase it paid for is logged. True when there was one.
local function codPaid(spent)
  codExpire()
  local all = 0
  for _, c in ipairs(codTaken) do
    all = all + c.price
    if c.price == spent then
      codLog(c)
      return true
    end
  end
  if all ~= spent then return false end
  while codTaken[1] do codLog(codTaken[1]) end   -- several payments told as one change of the gold
  return true
end

-- 0.28.2 (22 Dec 2026): every mail exactly once. DB.seen / DB.seenN hold the auction mails logged and still in the box:
-- "<what the mail says>:<the minute it expires>@<character>" -> when logged / how many (a key without a character is of
-- 0.28.1 and older and fits any). A mail in the box is one of them when it says the same and expires within a minute of
-- it; the rest are new. One the player took leaves the count, so an equal mail that comes later (over 50 mails the game
-- shows 50) is a new one. Taken means both: it was clicked and it is not in the box any more.
--
-- After a login the game may not know a mail's item yet and gives an empty name (17 Dec: logged so, three purchases came
-- again with their names). Such a mail waits for its name; taken before it comes, it is logged without one, and a mail that
-- says the same with a name is then that mail.
local TAKE_WAIT = 60          -- seconds the server has to answer a click; a mail still there after them was not taken
local shown = {}              -- inbox index -> {key, base, blank, named, subject, ...} of the last look
local loaded = false          -- the server has sent the box since the login: before it an empty box says nothing

-- When mail i expires. The days left are as old as the server's last list: opened again 12 minutes later the box still
-- has the old numbers (9 Dec: 23 mails looked 726 s younger and were logged again). A mail with a number of the last look
-- counts from the look that first had it, unless the list is a new one: then the mails of the last look are there with
-- their numbers less by the time that passed, and one that has an old number is another mail (a lot is often cancelled the
-- same 15 s before the look). Kept in the file, for the look after a /reload; an empty box forgets it.
local function expiryOf(t, num)
  local was, days, out, left, old = DB.inbox, {}, {}, {}, {}
  was = type(was) == "table" and was.char == ns.char() and was.days or {}
  for k, v in pairs(was) do left[k], old[k] = v.n, v.n end
  local fresh, same, moved = {}, 0, 0
  for i = 1, num do
    local _, _, _, _, _, _, daysLeft = GetInboxHeaderInfo(i)
    local d = daysLeft or 0
    local k = ("%.17g"):format(d)
    if (left[k] or 0) > 0 then
      left[k], same = left[k] - 1, same + 1
      out[i] = { k = k, d = d, at = was[k].at }
    else
      out[i] = { k = k, d = d, at = t }
      fresh[#fresh + 1] = t + d * 86400
    end
  end
  for _, expires in ipairs(fresh) do
    for k, n in pairs(old) do
      if n > 0 and math.abs(was[k].at + tonumber(k) * 86400 - expires) <= 60 then
        old[k], moved = n - 1, moved + 1
        break
      end
    end
  end
  for i = 1, num do
    local m = out[i]
    if moved > 0 and moved >= same then m.at = t end           -- a new list
    local v = days[m.k] or { n = 0, at = m.at }
    days[m.k] = v
    v.n, v.at = v.n + 1, math.min(v.at, m.at)
    out[i] = m.at + m.d * 86400
  end
  if num > 0 then DB.inbox = { char = ns.char(), days = days } end
  return out
end

-- The logged mails that say `base` (or `blank`, the same without the item's name; or `named`, a key of 0.11.10 with the
-- buyer) and expire near one of `mails`: a list of {key, minute}, one entry per mail, by minute.
local function logged(base, mails)
  local out, had = {}, {}
  local function add(key, m)
    if DB.seen[key] and not had[key] then
      had[key] = true
      for _ = 1, DB.seenN[key] or 1 do out[#out + 1] = { key = key, minute = m } end
    end
  end
  for _, mail in ipairs(mails) do
    for m = mail.minute - 1, mail.minute + 1 do
      add(base .. ":" .. m .. "@" .. ns.char(), m)
      add(base .. ":" .. m, m)
      if mail.blank then
        add(mail.blank .. ":" .. m .. "@" .. ns.char(), m)
        add(mail.blank .. ":" .. m, m)                          -- 0.28.1 and older logged a mail without its name at once
      end
      if mail.named then add(mail.named .. ":" .. m, m) end
    end
  end
  -- a mail that waits for its name now may have been logged with it: the same but for the name
  local kind, rest = base:match("^(%a+)::(:.*)$")
  if kind and #mails > 0 then
    for key in pairs(DB.seen) do
      local says, m, who = key:match("^(.*):(%d+)(@?.*)$")
      m = tonumber(m)
      if m and (who == "" or who == "@" .. ns.char()) and says:sub(1, #kind + 1) == kind .. ":" and says:sub(-#rest) == rest then
        for _, mail in ipairs(mails) do
          if math.abs(mail.minute - m) <= 1 then add(key, m) end
        end
      end
    end
  end
  table.sort(out, function(a, b) return a.minute < b.minute end)
  return out
end

-- Pairs the mails with the logged ones, as many as can be (both by minute; the estimate moves by a second or two between
-- looks, so a neighbouring minute fits). `without`: one logged mail of this key left out. Returns how many pairs and
-- {mail -> key}. When it costs no pair, a mail goes with the mark of its own minute: the mark of the minute before may be of an
-- equal mail that is past the 50 shown.
local function pair(mails, records, without)
  local free = {}
  for _, rec in ipairs(records) do
    if rec.key == without then without = nil else free[#free + 1] = rec end
  end
  local n, keys, k = 0, {}, 1
  for _, mail in ipairs(mails) do
    while free[k] and free[k].minute < mail.minute - 1 do k = k + 1 end
    if free[k] and free[k].minute <= mail.minute + 1 then
      n, keys[mail], k = n + 1, free[k].key, k + 1
    end
  end
  local own, m, rest, used = {}, 0, {}, {}
  for _, mail in ipairs(mails) do
    for j, rec in ipairs(free) do
      if not used[j] and rec.minute == mail.minute then own[mail], used[j], m = rec.key, true, m + 1; break end
    end
    if not own[mail] then rest[#rest + 1] = mail end
  end
  for _, mail in ipairs(rest) do
    for j, rec in ipairs(free) do
      if not used[j] and math.abs(rec.minute - mail.minute) <= 1 then own[mail], used[j], m = rec.key, true, m + 1; break end
    end
  end
  if m >= n then return m, own end
  return n, keys
end

-- One more equal mail than logged so far: a new sale, purchase or lot back.
local function record(mail)
  local t, i = now(), mail.i
  if shut then settling = nil end                           -- the box is not what it was at closing
  mail.key = mail.base .. ":" .. mail.minute .. "@" .. ns.char()
  DB.seenN[mail.key] = DB.seen[mail.key] and (DB.seenN[mail.key] or 1) + 1 or 1
  DB.seen[mail.key] = t
  local invoiceType, name, _, _, _, deposit, consignment, count, itemId = unpack(mail.r, 1, 9)
  local id = itemId or itemIdOf(GetInboxItemLink and GetInboxItemLink(i, 1)) or (name ~= "" and itemIdOf(name)) or nil
  if name == "" and id then name = itemName(id) end
  if invoiceType == "seller" then
    Log("as", id, name, count or 0, mail.price, consignment or 0, deposit or 0)
  elseif invoiceType == "buyer" then
    Log("ab", id, name, count or 0, mail.price, 0, 0)
  elseif invoiceType == "expired" or invoiceType == "cancelled" then
    -- c: when the mail was sent (an auction house mail lasts 30 days), so the app can find the lot that left then
    Log(invoiceType == "expired" and "ae" or "ac", id, name, count or 1, 0, 0, math.max(0, math.floor(mail.expiry - 30 * 86400)))
  end
end

-- A click on a mail (its money, an item, delete): remembered until the mail has left the box or the answer is overdue.
-- In the file, so a /reload right after the click does not lose it.
local ScanMail
local otherClick, otherLast = nil, false                    -- when a mail of no auction was clicked, and whether it is the newest click
local function clicked(i)
  if shown[i] and shown[i].waits then ScanMail() end        -- its name may have come since the look
  local mail = shown[i]
  otherLast = not mail
  if not mail then otherClick = now(); return end
  if not mail.key then                                      -- without its name: there will be no other look. Its equals in
    for k = 1, GetInboxNumItems() or 0 do                   -- the box with it, else they would pass for this one
      local other = shown[k]
      if other and other.base == mail.base and not other.key then record(other) end
    end
  end
  DB.takes = DB.takes or {}
  for _, c in ipairs(DB.takes) do
    if c.i == i and c.key == mail.key then c.at, c.doubt = now(), nil; return end      -- the next stack of the same mail
  end
  local item = mail.r[9] or itemIdOf(GetInboxItemLink and GetInboxItemLink(i, 1))
  DB.takes[#DB.takes + 1] = { i = i, key = mail.key, base = mail.base, subject = mail.subject, item = item, at = now(), char = ns.char(), money = mail.money }
end

-- The game refused a take (full bags). Its click is dropped only when it can be of one alone: one dropped wrongly was a mail
-- that was taken. Else the newest click is in doubt: its mail gone from a box not shown whole may only wait on the server.
-- A refusal that names an item is of no sale: its mail holds gold alone.
local function refused(item)
  local takes, t, hit = DB.takes or {}, now(), nil
  local several = otherClick and t - otherClick <= TAKE_WAIT
  for k, c in ipairs(takes) do
    if c.char == ns.char() and t - c.at <= TAKE_WAIT and (item == nil or (c.item == nil or c.item == item) and tostring(c.base):sub(1, 7) ~= "seller:") then
      several, hit = several or hit ~= nil, k
    end
  end
  if not hit then return end
  if not several then table.remove(takes, hit) elseif not otherLast then takes[hit].doubt = true end
end

-- The clicked mails that are gone leave the count. `unread`: subjects of auction mails that tell nothing at this look; one
-- of them may be the clicked mail (`blind`: a mail not loaded yet may be any). `whole`: every mail is shown; else one not here may only wait on the server, and an old
-- click proves nothing.
local function settleTakes(t, unread, blind, whole)
  local keep = {}
  for _, c in ipairs(DB.takes or {}) do
    local n = DB.seen[c.key] and (DB.seenN[c.key] or 1) or 0
    if c.char ~= ns.char() or blind or unread[c.subject] then
      if t - c.at < 86400 then keep[#keep + 1] = c end
    elseif n > 0 then
      local mails = {}
      for _, mail in pairs(shown) do if mail.base == c.base or mail.blank == c.base then mails[#mails + 1] = mail end end
      table.sort(mails, function(a, b) return a.minute < b.minute end)
      local records = logged(c.base, mails)
      local fresh = t - c.at <= TAKE_WAIT
      if pair(mails, records, c.key) == pair(mails, records) then
        if whole or fresh and not c.doubt then DB.seenN[c.key] = n - 1 elseif fresh then keep[#keep + 1] = c end
      elseif fresh then
        keep[#keep + 1] = c
      end
    end
  end
  DB.takes = #keep > 0 and keep or nil
end

-- `answered`: the game says the box changed (MAIL_INBOX_UPDATE); on opening it may still show nothing.
function ScanMail(answered)
  if not GetInboxNumItems then return end
  local num, total = GetInboxNumItems()
  num = num or 0
  box = { num = num, total = math.max(total or num, num), gold = 0, known = false }
  local t = now()
  local order, groups, unread, expiry, blind = {}, {}, {}, expiryOf(t, num), false
  DB.seenN = DB.seenN or {}
  shown = {}
  for i = 1, num do
    local _, _, sender, subject, money = GetInboxHeaderInfo(i)
    local minute = math.floor(expiry[i] / 60)
    local sig0 = table.concat({ tostring(sender), tostring(subject), tostring(money), minute }, ":")
    order[sig0] = (order[sig0] or 0) + 1
    local sig = sig0 .. "#" .. order[sig0]
    local r = looked[sig]
    local silent = false
    if type(r) == "table" and r.invoice then                 -- two lots of one item sold at two prices look the same once their
      local res = pack(invoiceFor(i))                        -- gold is taken, and the second comes to the first one's place
      silent = r[1] == "seller" and money == 0 and (res[1] == nil or res[2] == "")     -- which of them this is, it does not say
      for k = 4, 8 do
        local was, is = r[k] or 0, res[k] or 0               -- a number that was not there yet is the same mail's
        if res[2] == r[2] and was > 0 and is > 0 and was ~= is then res.invoice = true; r, looked[sig] = res, res; break end
      end
    end
    if type(r) ~= "table" and ((r or 0) < 3 or ofAuction(subject)) then
      local res = pack(invoiceFor(i))
      res.invoice = res[1] ~= nil
      if res[1] == nil then res = pack(fromSubject(i, subject, money)) end
      stats.mails = stats.mails + 1
      if res[1] and res[2] ~= "" then stats.invoices = stats.invoices + 1; looked[sig] = res else looked[sig] = (r or 0) + 1 end
      ns.DbgMail("mail " .. tostring(sender) .. " / " .. tostring(subject) .. " money=" .. tostring(money) .. " -> " .. tostring(res[1]))
      r = res
    end
    if type(r) == "table" and r[1] and r[2] and not silent then
      local invoiceType, itemName, playerName, bid, buyout, deposit, consignment, count = unpack(r, 1, 8)
      local price = (bid and bid > 0) and bid or (buyout or 0)
      -- 0.11.11: the buyer's name is not part of the key. The game can give a mail's invoice first without the name and
      -- a moment later (after a reload) with it; with the name in the key one sale was logged twice. Keys written by
      -- 0.11.10 and older with a name still count as seen, so mails already logged are not logged again.
      local base = table.concat({ invoiceType, itemName, "", price, deposit or 0, consignment or 0, count or 0 }, ":")
      local mail = { i = i, base = base, subject = subject, minute = minute, expiry = expiry[i], r = r, price = price, money = money, waits = itemName == "" }
      if not mail.waits then mail.blank = table.concat({ invoiceType, "", "", price, deposit or 0, consignment or 0, count or 0 }, ":") end
      if playerName and playerName ~= "" then
        mail.named = table.concat({ invoiceType, itemName, playerName, price, deposit or 0, consignment or 0, count or 0 }, ":")
      end
      groups[base] = groups[base] or {}
      table.insert(groups[base], mail)
      shown[i] = mail
    else
      unread[subject or ""] = true
      blind = blind or notLoaded(subject, sender)
    end
  end
  for _, mails in pairs(groups) do table.sort(mails, function(a, b) return a.minute < b.minute end) end
  if answered and (num > 0 or loaded) then settleTakes(t, unread, blind, box.total <= num) end
  if answered and num == 0 and loaded then DB.inbox = nil end
  local sent = num > 0 or (answered and loaded) or false        -- an empty list may be one the server has not sent yet
  loaded = loaded or num > 0
  local keys = {}
  for base, mails in pairs(groups) do
    local _, known = pair(mails, logged(base, mails))
    for mail, key in pairs(known) do keys[mail] = key end
  end
  for i = 1, num do
    local mail = shown[i]
    if mail then
      mail.key = keys[mail]
      if not mail.key and not mail.waits then record(mail) end
    end
  end
  if shut then box = nil; return end
  box.known = sent
  local sold = prefixOf(AUCTION_SOLD_MAIL_SUBJECT)
  for i = 1, num do
    local _, _, _, subject, money = GetInboxHeaderInfo(i)
    local mail = shown[i]
    if type(money) == "number" and money > 0 then
      if mail and mail.key and mail.r[1] == "seller" then
        box.gold = box.gold + money
      elseif (mail and mail.r[1] == "seller") or (not mail and (notLoaded(subject, true) or subject == "" or (sold and subject:sub(1, #sold) == sold))) then
        box.known = false                                        -- a sale not logged yet, or a mail that may be one
      end
    end
  end
end

-- mb|0||shown|on the server|gold of the sales in it|known: the box was read whole when the first two are equal
local function boxClosed()
  if not box then return end
  local b, t, sum = box, now(), 0
  box = nil
  for _, c in ipairs(DB.takes or {}) do
    if c.char == ns.char() and t - c.at <= TAKE_WAIT and tostring(c.base):sub(1, 7) == "seller:" then
      for _, mail in pairs(shown) do                         -- a mail that stays without its gold: the click was answered
        if (mail.base == c.base or mail.blank == c.base) and (mail.money or 0) > 0 then sum = sum + mail.money; break end
      end
    end
  end
  if sum > 0 then
    if b.known then settling = { num = b.num, total = b.total, gold = b.gold, money = GetMoney(), sum = sum, at = t } end
    b.known = false
  end
  ns.LogQuiet("mb", 0, "", b.num, b.total, b.gold, b.known and 1 or 0)
end

-- The gold of the clicks the box closed on has come, all of it and nothing else: the line is written again, certain now.
local function takenGoldCame()
  local s = settling
  if not s then return end
  local came = GetMoney() - s.money
  if now() - s.at > TAKE_WAIT or came < 0 or came > s.sum then settling = nil return end
  if came == s.sum then
    settling = nil
    ns.LogQuiet("mb", 0, "", s.num, s.total, math.max(0, s.gold - s.sum), 1)
  end
end

-- ---------------------------------------------------------------- vendors
-- {bags = {itemId = count}, money, late = the last change of the bags no gold came for, since = when gold moved without an
-- item, repair = what "repair all" cost at the opening, repairing = its gold is awaited}
local merchant = nil
local leaving = nil           -- the merchant just closed, while the gold of its last trade may still come

local function sellPriceOf(id)
  local fn = (C_Item and C_Item.GetItemInfo) or GetItemInfo
  if not fn then return 0 end
  local ok, a, b, c, d, e, f2, g, h, i2, j, price = pcall(fn, id)
  if ok and type(price) == "number" then return price end
  return 0
end

local pendingMoney = nil      -- {kind, money, until}
local lastMoney = nil

local GOLD_WAIT = 2           -- seconds between an item leaving or coming at a merchant and its gold

-- one batch: only sales with gold that came, or only purchases with gold that went; anything else is not guessed
local function logTrade(t, dm)
  if t.nSold > 0 and t.nBought == 0 and dm > 0 then
    local weight, total = {}, 0
    for id, q in pairs(t.sold) do weight[id] = math.max(sellPriceOf(id), 1) * q; total = total + weight[id] end
    for id, q in pairs(t.sold) do Log("vs", id, itemName(id), q, dm * weight[id] / total, 0, 0) end
    return true
  elseif t.nBought > 0 and t.nSold == 0 and dm < 0 then
    -- things bought back cost what the vendor paid for them; of other goods the price of each is not known
    local units, back = 0, 0
    for id, q in pairs(t.bought) do units, back = units + q, back + sellPriceOf(id) * q end
    for id, q in pairs(t.bought) do
      Log("vb", id, itemName(id), q, back == -dm and sellPriceOf(id) * q or (-dm) * q / units, 0, 0)
    end
    return true
  end
  return false
end

local CheckMerchant
function CheckMerchant()
  if not merchant then return end
  local counts = bagCounts()
  local t = { sold = {}, bought = {}, nSold = 0, nBought = 0, at = GetTime() }
  for id, c in pairs(merchant.bags) do
    local n = counts[id] or 0
    if n < c then t.sold[id] = c - n; t.nSold = t.nSold + 1 end
  end
  for id, n in pairs(counts) do
    local c = merchant.bags[id] or 0
    if n > c then t.bought[id] = n - c; t.nBought = t.nBought + 1 end
  end
  local money = GetMoney()
  local dm = money - (merchant.money or money)
  if t.nSold > 0 or t.nBought > 0 then
    Dbg("merchant sold=" .. t.nSold .. " bought=" .. t.nBought .. " money change=" .. dm)
    if dm ~= 0 then logTrade(t, dm) end
    -- No gold yet: it may come a moment later, alone. Kept apart from what changes next, so an item used up or put on is
    -- never part of the trade after it.
    merchant.late = dm == 0 and t or nil
    merchant.bags, merchant.money, merchant.since = counts, money, nil
  elseif dm ~= 0 then
    local late = merchant.late
    if late and GetTime() - late.at <= GOLD_WAIT and logTrade(late, dm) then
      merchant.late, merchant.money, merchant.since = nil, money, nil
      return
    end
    -- Gold without an item: the item comes in a moment, or it was a repair. Then it is no part of the next trade.
    merchant.since = merchant.since or GetTime()
    if GetTime() - merchant.since < GOLD_WAIT then
      if C_Timer and C_Timer.After then C_Timer.After(GOLD_WAIT, function() safe(CheckMerchant) end) end
      return
    end
    if dm < 0 and merchant.repairing then Log("rp", 0, "", 1, -dm, 0, 0) end          -- it cost other than the game had said
    merchant.money, merchant.since, merchant.repairing = money, nil, nil
  end
end

-- ---------------------------------------------------------------- repairs, flights, trainers: the money spent right after
-- cost: what it takes when the game says so; most: the most it can take. Another sum is of something else.
local function Expect(kind, cost, most)
  pendingMoney, lastMoney = { kind = kind, expires = GetTime() + 3, cost = cost, most = most }, GetMoney()
end
local function pays(p, spent)
  if p.cost then return math.abs(spent - p.cost) <= p.cost * 0.01 end
  return not p.most or spent <= p.most
end
local function repairCost()
  local cost = type(GetRepairAllCost) == "function" and GetRepairAllCost()
  return type(cost) == "number" and cost or nil
end
-- "Repair all" was clicked, by the player or by an addon. Nothing to repair or too little gold: the game takes nothing.
local early = 0               -- when an addon clicked it before this file was told of the merchant
local function repairAll(guild)
  if guild then return end
  local cost, before = repairCost(), merchant and merchant.repair
  if merchant then merchant.repairing = true else early = GetTime() end      -- gold that goes now without an item was the repair's, whatever its sum
  if cost == 0 then                                          -- nothing is broken, or the client counts it as repaired already
    if before and before > 0 then Expect("rp", nil, before) end
    return
  end
  if cost and cost > GetMoney() then return end
  Expect("rp", cost)
end

local function OnMoney()
  safe(takenGoldCame)
  local m = GetMoney()
  local spent = lastMoney and lastMoney - m or 0             -- by this change alone: a sale's gold may come before a repair's
  if spent > 0 and codPaid(spent) then pendingMoney = nil end
  if pendingMoney then
    if GetTime() > pendingMoney.expires then
      pendingMoney = nil
    elseif spent > 0 and pays(pendingMoney, spent) then
      Log(pendingMoney.kind, 0, "", 1, spent, 0, 0)
      local at = merchant or leaving
      if at and at.money then at.money = at.money - spent end                                -- no part of a sale or a purchase
      if merchant then merchant.repair, merchant.repairing = nil, nil end
      pendingMoney = nil
    end
  elseif spent > 0 and merchant and merchant.money and InRepairMode and InRepairMode()
      and GetTime() - (merchant.buying or 0) > GOLD_WAIT then                           -- one piece with the hammer, no purchase
    Log("rp", 0, "", 1, spent, 0, 0)
    merchant.money = merchant.money - spent
  end
  if not merchant and leaving then                           -- the window closed before the gold of the last trade came
    merchant, leaving = leaving, nil
    safe(CheckMerchant)
    merchant = nil
  end
  if merchant then
    merchant.money = merchant.money or m
    if C_Timer and C_Timer.After then C_Timer.After(0.6, function() safe(CheckMerchant) end) end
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

-- Hooked as the file loads, not at login: a mail addon loaded later may keep its own copy of the function. The gold is
-- read at the click: before the server takes it, and the login may not have told it yet.
local function take(i) lastMoney = GetMoney(); safe(TakeCod, i); safe(clicked, i) end
if type(TakeInboxItem) == "function" then hooksecurefunc("TakeInboxItem", take) end
if type(AutoLootMailItem) == "function" then hooksecurefunc("AutoLootMailItem", take) end
if type(TakeInboxMoney) == "function" then hooksecurefunc("TakeInboxMoney", take) end   -- a click the game may refuse too
if type(DeleteInboxItem) == "function" then hooksecurefunc("DeleteInboxItem", function(i) safe(clicked, i) end) end
ns.On("MAIL_FAILED", function(id) safe(codRefused, id); safe(refused, id) end)

ns.On("ADDON_LOADED", function()
  local t = now()
  DB.seenN = DB.seenN or {}
  for k, v in pairs(DB.seen) do if t - v > SEEN_DAYS * 86400 then DB.seen[k], DB.seenN[k] = nil, nil end end
end)

ns.On("PLAYER_LOGIN", function()
  if type(RepairAllItems) == "function" then hooksecurefunc("RepairAllItems", function(guild) safe(repairAll, guild) end) end   -- true: the guild pays
  for _, name in ipairs({ "BuyMerchantItem", "PickupMerchantItem", "BuybackItem" }) do     -- the player can buy with the hammer on
    if type(_G[name]) == "function" then hooksecurefunc(name, function() if merchant then merchant.buying = GetTime() end end) end
  end
  hook("TakeTaxiNode", "tx")
  if type(BuyTrainerService) == "function" then hooksecurefunc("BuyTrainerService", function() Expect(trainerKind()) end) end
  if C_Trainer and C_Trainer.BuyProvidedService then hooksecurefunc(C_Trainer, "BuyProvidedService", function() Expect(trainerKind()) end) end
end)

-- The mailbox, the merchant and the bag change that follows are handled here in the order the single-file addon ran them
-- (Save.lua runs its part after this one; where a step must come between, this file calls it).
local mailWaits, mailOpened = false, nil
function mailOpened(answered)
  if not shut then ns.host = "mail" end                      -- a late answer after the window closed is no visit
  safe(ScanCod)
  -- a mail is marked as seen with the character's name: the look waits for it. What is taken before it comes (a second after
  -- the login) is not logged, only the gold is seen to grow.
  if ns.char() == "?" then
    if not mailWaits then
      mailWaits = true
      ns.Named(function() mailWaits = false; if ns.host == "mail" then mailOpened(false) end end, true)
    end
    return
  end
  safe(ScanMail, answered)
  safe(ns.Holdings.mailItems)
end
local function opened() shut, settling = false, nil end
ns.On("MAIL_SHOW", function() opened(); mailOpened(false) end)
ns.On("MAIL_INBOX_UPDATE", function() mailOpened(true) end)
-- 0.31.2: MAIL_CLOSED does not come any more (since 10.0), so no `mb` line was ever written; the game says that a window
-- closed with one event for all of them.
local MAILBOX = Enum and Enum.PlayerInteractionType and Enum.PlayerInteractionType.MailInfo or 17
function ns.OnMailClosed(fn)
  ns.On("MAIL_CLOSED", fn)
  ns.On("PLAYER_INTERACTION_MANAGER_FRAME_HIDE", function(kind) if kind == MAILBOX then fn() end end)
end
ns.OnMailClosed(function()
  if ns.host == "mail" then ns.host = nil end
  safe(boxClosed)
  shut = true
end)
ns.On("PLAYER_INTERACTION_MANAGER_FRAME_SHOW", function(kind) if kind == MAILBOX then opened() end end)
ns.On("PLAYER_LOGOUT", function() safe(boxClosed) end)       -- a /reload at the open box
ns.On("MERCHANT_SHOW", function()
  merchant, leaving = { bags = bagCounts(), money = GetMoney(), repair = repairCost(), repairing = GetTime() - early < 3 or nil }, nil
  lastMoney = GetMoney()
  ns.host = "merchant"
  safe(ns.Save.update)
  Dbg("merchant opened")
end)
ns.On("MERCHANT_CLOSED", function()
  safe(CheckMerchant)
  Dbg("merchant closed")
  leaving = merchant and merchant.late and GetTime() - merchant.late.at <= GOLD_WAIT and merchant or nil
  merchant = nil
  ns.host = nil
end)
ns.On("BAG_UPDATE_DELAYED", function()
  if merchant then safe(CheckMerchant) end
  safe(ns.Holdings.schedule)
end)
ns.On("PLAYER_MONEY", function() safe(OnMoney) end)
