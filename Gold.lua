-- PriceHead: the gold of each day a character was played (0.31.3). A day that was not written cannot be read later.
--   chars[...].gold = { [20261224] = { copper, ts } }: the last gold of that day (the player's own calendar) and when it was
--   chars[...].goldFrom = { copper, ts }: the first gold known of the character; it never changes
-- 0.32.0: gold between the player's own characters is a line of the log, `mv`: neither income nor an expense.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)
local now, safe, Dbg = ns.now, ns.safe, ns.Dbg
local last                 -- the last gold read in this session; nil after a zero nobody could confirm

local function day(ts)
  local d = date("*t", ts)
  return d.year * 10000 + d.month * 100 + d.day
end

local function keep(who, copper, ts)
  local key = day(ts)
  if type(who.gold) ~= "table" then who.gold = {} end
  who.gold[key] = { copper, ts }
  who.goldFrom = who.goldFrom or { copper, ts }
end

-- The caller knows the reading is real: the client answers 0 while it logs out (Holdings.lua tells that by the empty bags).
local function note(copper)
  local me = DB.chars[ns.char()]
  if not me then return end
  last = copper
  me.money = copper                                  -- the site reads this one; the bags' reading may come much later (25 Dec)
  keep(me, copper, now())
end

-- The client gave no reading (a logout): every change of gold is an event, so the last one read still holds. Without this
-- a night played past midnight with no change has no entry for the new day.
local function still()
  if last then note(last) end
end

ns.Gold = { day = day, note = note, still = still }

-- What an older version saved: the first gold known, or a day this version was not there for. The zero with empty bags
-- is a logout's, not the character's.
local function fromSaved(who)
  if type(who) ~= "table" or type(who.money) ~= "number" or type(who.bagsAt) ~= "number" then return end
  if who.money == 0 and not (type(who.bags) == "table" and next(who.bags)) then return end
  -- a reading as new as this one is there already, maybe under the day of another time zone: nothing to add
  for _, e in pairs(type(who.gold) == "table" and who.gold or {}) do
    if type(e) == "table" and type(e[2]) == "number" and e[2] >= who.bagsAt then return end
  end
  keep(who, who.money, who.bagsAt)
end

ns.On("ADDON_LOADED", function()
  for _, who in pairs(DB.chars) do safe(fromSaved, who) end
end)

ns.On("PLAYER_MONEY", function()
  safe(function()
    local copper = GetMoney() or 0
    if copper > 0 then return note(copper) end
    last = nil                                       -- spent to the last copper, or no answer: the bags will tell
    ns.Holdings.schedule()
  end)
end)

-- ---------------------------------------------------------------- gold between the player's own characters
-- A move is written only when both are known: whose the other side is, and that the gold really changed by that sum. What is
-- not certain stays what it was, other gold, with a note in DB.dbg.
local WAIT = 15               -- seconds the server has to answer
local ASKED = 120             -- and the player, when the game asks them first
local POSTAGE = 480           -- the most a mail costs beside its gold (30c a thing in it): an expense, in the line of the move or its own `po`

local function same(a, b)
  return a == b or a:lower() == b:lower() or (type(strcmputf8i) == "function" and strcmputf8i(a, b) == 0)
end

-- "Name-Realm" of Retail; a realm is written with and without its spaces, hyphens and apostrophes.
local function split(name)
  local who, realm = name:match("^([^%-]+)%-(.+)$")
  return who or name, realm and (realm:gsub("[%s%-']", "")) or nil
end

-- The key of DB.chars a name of the mail is; nil: nobody known, or not surely that one. On Retail a bare name is of this
-- character's realm; WoW Forever writes the surname too, so a bare first name there says too little.
local function own(name)
  name = type(name) == "string" and name:match("^%s*(.-)%s*$") or ""
  if name == "" then return nil end
  local forever, me, close = WOW_PROJECT_ID == 18, ns.char(), nil
  local who, realm = split(name)
  realm = realm or select(2, split(me)) or GetRealmName and select(2, split("?-" .. (GetRealmName() or "")))
  for key in pairs(DB.chars) do
    if type(key) == "string" and key ~= me then
      if forever then
        if key:find(" ", 1, true) and (same(key, name) or same(key, (name:gsub("%-", " ", 1)))) then return key end
        if same(key:match("^%S+") or key, name) then close = key end
      else
        local other, its = split(key)
        if same(other, who) then
          if its and realm and same(its, realm) then return key end
          close = key
        end
      end
    end
  end
  if close then Dbg("mail name " .. ns.clean(name) .. " is not surely " .. close) end
  return nil
end

-- The gold is read again after a line: that reading holds it, so it must not be older.
local function again()
  local held = GetMoney() or 0
  if held > 0 then note(held) end
end

-- `copper` came (or went, below zero); postage: what the mail itself cost.
local function move(copper, other, postage)
  ns.Log("mv", 0, other, 1, math.max(copper, 0), math.max(-copper, 0), postage or 0)
  again()
end

-- What was asked of the server, oldest first: { money, who = the own side or nil, at, slack, paid }. What is not the
-- player's own is here too: its gold must not be taken for a move.
local going, coming = {}, {}  -- mails sent, gold put into the Warband bank; mails taken, gold from that bank
local purse                   -- the gold before the answers

local function drop(list, keep)
  for i = #list, 1, -1 do if not keep(list[i]) then table.remove(list, i) end end
end

-- Takes of one sum from two sides: which of them the gold is of shows only when all of it has come.
local function rivals(a, b) return a.money == b.money and a.who ~= b.who end

local function expire()
  local t = GetTime()
  local function fresh(e)
    if t - e.at <= WAIT then return true end
    if e.who and not e.done then Dbg("gold with " .. e.who .. " not confirmed: " .. e.money) end
    return false
  end
  drop(going, fresh)
  -- gold came for one of equal sums and never for the other: whose it was is not known
  for _, x in ipairs(coming) do
    if not x.paid and t - x.at > WAIT then
      for _, e in ipairs(coming) do if rivals(e, x) then e.done, e.who = true, nil end end
    end
  end
  drop(coming, fresh)
end

-- The game may first ask the player whether to go on (Retail, gold to or from a stranger), inside the call or after it.
local question
local function questioned(list)
  return function()
    question = GetTime()
    local e = list[#list]
    if e and not e.paid and question - e.at <= 1 then e.at = question + ASKED end
  end
end
ns.On("SECURE_TRANSFER_CONFIRM_SEND_MAIL", questioned(going))
ns.On("SECURE_TRANSFER_CONFIRM_TAKE_MAIL_MONEY", questioned(coming))

local function ask(list, e)
  expire()
  if #going == 0 and #coming == 0 then purse = GetMoney() end
  e.at = GetTime() + (question == GetTime() and ASKED or 0)
  list[#list + 1] = e
  return e
end

-- The entries a change of `sum` is of: the oldest ones that make it together, or one of that very sum. When it could be
-- several together or another one alone, none: not known. A mail without gold makes no difference to whose the gold is.
local function paidBy(list, sum)
  local function fits(all, slack) return sum >= all and sum - all <= slack end
  local wait, all, slack, first, one = {}, 0, 0, nil, nil
  for _, e in ipairs(list) do
    if not e.paid then
      if not first then
        wait[#wait + 1] = e
        all, slack = all + e.money, slack + (e.slack or 0)
        if fits(all, slack) then first = wait end
      end
      if not one and fits(e.money, e.slack or 0) then one = e end
    end
  end
  if first and #first > 1 and one then
    for _, e in ipairs(first) do if e ~= one and e.money > 0 then return {} end end
  end
  return first or { one }
end

-- A mail sent is done when the game has said so and its gold is gone, in either order.
local function finish()
  local done = {}
  for _, e in ipairs(going) do if e.paid and e.sent then done[#done + 1] = e end end
  drop(going, function(e) return not (e.paid and e.sent) end)
  for _, e in ipairs(done) do
    if e.who then move(-e.money, e.who, e.postage)
    elseif (e.postage or 0) > 0 then
      ns.Log("po", 0, "", 1, e.postage, 0, 0)             -- whom it went to is nobody's business
      again()
    end
  end
end

local function received()
  for _, e in ipairs(coming) do
    if e.paid and not e.done then
      local sure = true
      for _, x in ipairs(coming) do if not x.paid and rivals(e, x) then sure = false end end
      if sure then
        e.done = true
        if e.who then move(e.money, e.who) end
      end
    end
  end
end

local function changed()
  expire()
  if #going == 0 and #coming == 0 then return end
  local held = GetMoney() or 0
  local by = held - purse
  purse = held
  if by < 0 then
    local over, first = -by, nil
    for _, e in ipairs(paidBy(going, -by)) do
      e.paid, over = true, over - e.money
      if e.slack and not first then first = e end
    end
    if first then
      first.postage = over                                      -- of several mails told as one change: together, with the first
      -- a sent mail without gold still waiting was most likely in this change: the next small expense must not be taken for its postage
      drop(going, function(e) return e.paid or not e.sent or e.money > 0 end)
    end
    finish()
  elseif by > 0 then
    for _, e in ipairs(paidBy(coming, by)) do e.paid = true end
    received()
  end
end

-- Hooked as the file loads: an addon loaded later may keep its own copy of a function.
local function hook(where, name, fn)
  if type(where) == "table" and type(where[name]) == "function" then
    hooksecurefunc(where, name, function(...) safe(fn, ...) end)
  end
end

local typed                   -- the gold put into the mail being written
hook(_G, "SetSendMailMoney", function(copper) typed = tonumber(copper) end)
hook(_G, "SendMail", function(to)
  local money = type(GetSendMailMoney) == "function" and GetSendMailMoney() or 0
  if money <= 0 then money = typed or 0 end
  typed = nil
  drop(going, function(e) return e.sent or e.paid end)          -- the game sends one mail at a time: that one was not sent
  ask(going, { money = money, who = money > 0 and own(to) or nil, slack = POSTAGE })
end)
ns.On("MAIL_SEND_SUCCESS", function()
  safe(function()
    expire()
    for _, e in ipairs(going) do
      if not e.sent then e.sent = true break end
    end
    finish()
  end)
end)

-- The mails with gold as last shown: once it is taken a mail answers nothing any more.
local shown = {}
local function look()
  shown = {}
  for i = 1, GetInboxNumItems and GetInboxNumItems() or 0 do
    local _, _, sender, subject, money, _, left = GetInboxHeaderInfo(i)
    if type(money) == "number" and money > 0 then
      shown[i] = { money = money, from = sender, key = ("%d:%s:%s:%d:%.17g"):format(i, tostring(sender), tostring(subject), money, left or 0) }
    end
  end
end
ns.On("MAIL_SHOW", function() safe(look) end)
ns.On("MAIL_INBOX_UPDATE", function() safe(look) end)

local function taken(i)
  local mail = shown[i]
  if not mail then return end
  expire()
  local e = mail.ask
  if e and not e.paid then                                    -- not answered in time: asked anew
    local waits = false
    for _, x in ipairs(coming) do waits = waits or x == e end
    if not waits then e = nil end
  end
  if not e then                                               -- clicked before this look at the box
    for _, x in ipairs(coming) do if x.key == mail.key and not x.paid then e = x end end
  end
  if not e then
    local from = mail.from or select(3, GetInboxHeaderInfo(i))        -- the name may have come since the look
    e = ask(coming, { money = mail.money, who = own(from), key = mail.key })
  end
  mail.ask = e
  if not e.paid then e.at = math.max(e.at, GetTime()) end
end
hook(_G, "TakeInboxMoney", taken)
hook(_G, "AutoLootMailItem", taken)

-- The game refused something. Of a take it does not say which one: a click stays asked, as gold of its very sum proves it.
ns.On("MAIL_FAILED", function(item)
  if type(item) ~= "number" then safe(drop, going, function(e) return e.sent or e.paid end) end
end)

local WARBAND = Enum and Enum.BankType and Enum.BankType.Account
local function banked(list)
  return function(bank, copper)
    if WARBAND and bank == WARBAND and (tonumber(copper) or 0) > 0 then ask(list, { money = tonumber(copper), who = "warband", sent = true }) end
  end
end
hook(C_Bank, "DepositMoney", banked(going))
hook(C_Bank, "WithdrawMoney", banked(coming))

ns.On("PLAYER_MONEY", function() safe(changed) end)            -- after the reading above
ns.Gold.own, ns.Gold.move = own, move
