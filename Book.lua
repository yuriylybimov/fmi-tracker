-- PriceHead: what the character sold, bought and spent, and what a period brought (0.32.0). Numbers only, no frames.
-- The rules are the site's (fmi/player/ledger.py, mail_gold.py); tests/period_contract.json is the same in both.
--   ns.Book.rows()        the trades and expenses, newest first, and the gold moved between the player's own characters: kind "mv",
--                         `total` with the postage of the mail, `postage` the only part of it that is spent
--   ns.Book.period(days)  the last `days` calendar days, today included; nil: since the first known gold
--   ns.Book.since(from)   the same from any moment
--   ns.Book.ledger(days)  what the page shows: the period, and before the first known gold what the log alone tells
--   ns.Book.readTwice(log, char)   { [place in the log] = true } of the mails an old PriceHead wrote twice: rows() and
--                         period() leave them out, the log itself stays as it is
-- What was sold to a vendor and bought back is in none of the answers (buyback below).
-- Both answers are this file's own tables: read them, never change them.
local _, ns = ...
local DB
ns.bindDB(function(d) DB = d end)

local MAIL_KEPT = 30 * 86400        -- the game deletes an auction house mail after 30 days
local MAX_BARS = 3 * 366            -- a first gold with a broken time would make a bar of every day since 1970
local LINE = "^(%d+)|(%l%l)|(%d+)|([^|]*)|(%d+)|(%d+)|(%d+)|(%d+)|([^|]+)(.*)$"
local HOUSES = { Horde = true, Alliance = true, Neutral = true }
local GROUP = { as = "ahSales", vs = "vendor", ab = "purchases", vb = "purchases", cb = "purchases",
                rp = "repairs", tx = "flights", tr = "trainers", tp = "trainers" }
local SALE = { as = true, vs = true }
local PURCHASE = { ab = true, vb = true, cb = true }

-- ---------------------------------------------------------------- mails written twice by an old PriceHead
-- The site's rules (fmi/collect/tracker.py, drop_read_twice), on the same tests/read_twice_examples.json. Before 0.11.11 a
-- sale or a purchase could be written again 1 to 10 seconds later. Until 0.28.2 a whole box could be written again when it
-- was looked at again within a day; that is certain when a returned lot has the same age to the second in both looks (a
-- minute or more), or two different purchases come again. Mails of one second are different mails.
local READ_TWICE_UNTIL, READ_TWICE_MAX = 1794700800, 10                      -- 15 Nov 2026, UTC
local OLD_DAYS_UNTIL, AGAIN_WITHIN, SAME_AGE_MIN = 1797969600, 86400, 60     -- 22 Dec 2026, 20:00 UTC

-- What tells one mail from another; of a purchase only its units and copper, the name is compared apart.
local function signature(e)
  if e.kind == "ab" then return "ab|" .. e.qty .. "|" .. e.a end
  local last = e.kind == "as" and e.c or e.ts - e.c
  return table.concat({ e.kind, e.id, e.name, e.qty, e.a, e.b, last }, "|")
end

-- The mails of the look `again` that say the same as a mail of the look `first`, each of those used once.
local function repeated(first, again, drop)
  local used, out = {}, {}
  for _, e in ipairs(again) do
    if not drop[e.i] then
      for j, o in ipairs(first) do
        if not used[j] and e.sig == o.sig and (e.kind ~= "ab" or e.name == o.name or e.name == "" or o.name == "") then
          used[j], out[#out + 1] = true, e
          break
        end
      end
    end
  end
  return out
end

local function sameBox(same)
  local buys, seen = 0, {}
  for _, e in ipairs(same) do
    if e.kind == "ab" and not seen[e.sig] then seen[e.sig], buys = true, buys + 1 end
    if (e.kind == "ae" or e.kind == "ac") and e.ts - e.c >= SAME_AGE_MIN then return true end
  end
  return buys > 1
end

local function readTwice(log, char)
  local drop, mails, looks = {}, {}, {}
  for i, line in ipairs(log) do
    local at = type(line) == "string" and tonumber(line:match("^(%d+)|a[sbec]|"))
    if at and at < OLD_DAYS_UNTIL then
      local _, kind, id, name, qty, a, b, c, who, tail = line:match(LINE)
      if kind and who == char and tail == "" then
        mails[#mails + 1] = { i = i, ts = at, kind = kind, id = tonumber(id), name = name, qty = tonumber(qty),
                              a = tonumber(a), b = tonumber(b), c = tonumber(c) }
      end
    end
  end
  table.sort(mails, function(x, y) if x.ts ~= y.ts then return x.ts < y.ts end return x.i < y.i end)
  for _, e in ipairs(mails) do
    e.sig = signature(e)
    local look = looks[#looks]
    if not look or look[1].ts ~= e.ts then
      look = {}
      looks[#looks + 1] = look
    end
    look[#look + 1] = e
  end
  -- only a returned lot or two different purchases can say "the same box": the looks that share those, and no other, are
  -- compared (a full log has thousands of looks a day apart from one another)
  local near, seen = 1, {}                             -- signature -> the places of the looks that had it
  for n, look in ipairs(looks) do
    while look[1].ts - looks[near][1].ts > AGAIN_WITHIN do near = near + 1 end
    local shared, asked, order = {}, {}, {}
    for _, e in ipairs(look) do
      if e.kind ~= "as" and not asked[e.sig] then
        asked[e.sig] = true
        local places = seen[e.sig] or {}
        for k = #places, 1, -1 do
          local f = places[k]
          if f < near then break end
          if not shared[f] then order[#order + 1] = f end
          shared[f] = (shared[f] or 0) + (e.kind == "ab" and 1 or 2)
        end
        places[#places + 1] = n
        seen[e.sig] = places
      end
    end
    table.sort(order)
    for _, f in ipairs(order) do
      local same = shared[f] > 1 and repeated(looks[f], look, drop) or {}
      if sameBox(same) then
        for _, e in ipairs(same) do drop[e.i] = true end
      end
    end
  end
  local last = {}
  for _, e in ipairs(mails) do
    if e.ts < READ_TWICE_UNTIL and not drop[e.i] and (e.kind == "as" or e.kind == "ab") then
      local key = table.concat({ e.kind, e.id, e.name, e.qty, e.a, e.b, e.c }, "|")
      local before = last[key]
      last[key] = e.ts
      if before and e.ts - before >= 1 and e.ts - before <= READ_TWICE_MAX then drop[e.i] = true end
    end
  end
  return drop
end

-- ---------------------------------------------------------------- the log, read once
local book                 -- what is read of DB.log for one character; every list is oldest first

local function newBook(log, char)
  return { log = log, n = 0, char = char, twice = readTwice(log, char),
           kept = {},          -- the sales a vendor still keeps to be bought back
           trades = {}, moves = {}, postage = {}, deposits = {}, sales = {}, uncounted = {}, looks = {},
           ids = {},           -- name -> the only item id the log has for it; false: it has several
           nameless = {} }     -- name -> the rows that came without an id
end

-- Lines come in order of time; one that does not (the clock was moved) goes to its place.
local function put(list, e)
  local i = #list
  while i > 0 and (list[i].ts > e.ts or (list[i].ts == e.ts and list[i].known and e.known == false)) do
    list[i + 1] = list[i]    -- of two looks in one second the certain one is the later
    i = i - 1
  end
  list[i + 1] = e
end

-- A sale's mail has the item's name only. One id in the whole log for that name: it is that item.
local function learn(b, name, id)
  local known = b.ids[name]
  if known == id or known == false then return end
  if known then id = nil end
  b.ids[name] = id or false
  for _, row in ipairs(b.nameless[name] or {}) do row.id = id end
end

-- A purchase from a vendor of a thing sold to one at that very price, among the last twelve sales not bought back yet, is
-- that sale taken back: neither income nor a purchase (a vendor's own goods cost more than it pays for them). Of a sale
-- bought back in part the rest stays. The site's rule: fmi/collect/tracker.py, drop_buybacks, on the same
-- tests/buyback_examples.json.
local BUYBACK_KEPT = 12

local function without(list, row)
  for i = #list, 1, -1 do
    if list[i] == row then table.remove(list, i) return end
  end
end

-- true: the purchase `e` was one, and its sales are taken out of the book
local function buyback(b, e)
  local need, taken = e.qty, {}
  for i = #b.kept, 1, -1 do
    local s = b.kept[i]
    if need > 0 and s.id == e.id and math.abs(s.copper * e.qty - e.copper * s.units) < s.units then
      local qty = math.min(need, s.row.qty)
      taken[#taken + 1], need = { s = s, qty = qty }, need - qty
    end
  end
  if need > 0 then return false end
  local left = e.copper
  for i, t in ipairs(taken) do
    local row = t.s.row
    local part = i == #taken and left or math.floor(e.copper * t.qty / e.qty + 0.5)
    left, row.qty, row.total = left - part, row.qty - t.qty, row.total - part
    if row.qty == 0 then
      without(b.trades, row)
      without(b.kept, t.s)
    else row.each = row.total / row.qty end
  end
  return true
end

local function read(b, line)
  if type(line) ~= "string" then return end
  local ts, kind, id, name, qty, x, y, z, who, tail = line:match(LINE)
  if not ts then return end
  if tail ~= "" then                                    -- a post has the house, then the auction id
    local house = kind == "ap" and (tail:match("^|(%a+)$") or tail:match("^|(%a+)|%d*$"))
    if not HOUSES[house or ""] then return end
  end
  ts, id, qty, x, y, z = tonumber(ts), tonumber(id), tonumber(qty), tonumber(x), tonumber(y), tonumber(z)
  if ts <= 0 then return end
  if id > 0 and name ~= "" then learn(b, name, id) end
  if who ~= b.char then return end

  local group = GROUP[kind]
  if group then
    local row
    if SALE[kind] or PURCHASE[kind] then
      -- no units or no price: the game did not say, and a guess would be a free purchase
      if qty > 0 and (SALE[kind] or x > 0) then
        local copper = kind == "as" and x - y or x      -- a sale: what is left after the cut
        row = { ts = ts, kind = kind, id = id > 0 and id or nil, name = name, qty = qty, each = copper / qty,
                total = SALE[kind] and copper or -copper }
        if id == 0 and name ~= "" then
          row.id = b.ids[name] or nil
          b.nameless[name] = b.nameless[name] or {}
          table.insert(b.nameless[name], row)
        end
      end
    else
      row = { ts = ts, kind = kind, name = name, qty = qty, total = -x }
    end
    if row and kind == "vb" and id > 0 and buyback(b, { id = id, qty = qty, copper = x }) then row = nil end
    if row then
      put(b.trades, row)
      if kind == "vs" and id > 0 and x > 0 then
        b.kept[#b.kept + 1] = { ts = ts, id = id, units = qty, copper = x, row = row }
        -- sales of one second have no order among them (a bag emptied at once): they leave together
        while #b.kept > BUYBACK_KEPT and b.kept[1].ts < b.kept[#b.kept - BUYBACK_KEPT + 1].ts do table.remove(b.kept, 1) end
      end
      if kind == "as" then b.sold = true end
    end
  end

  if kind == "as" then
    put(b.sales, { ts = ts })
    put(b.deposits, { ts = ts, copper = z })
    if qty == 0 then put(b.uncounted, { ts = ts }) end
  elseif kind == "ap" then
    put(b.deposits, { ts = ts, copper = -y })
    if y > 0 and ts < (b.firstPaid or math.huge) then b.firstPaid = ts end
  elseif kind == "mb" and (z > 0 or qty > 0 or x > 0) then   -- empty and not certain: the server had not sent the box
    put(b.looks, { ts = ts, gold = y, known = z > 0, whole = qty >= x })
  elseif kind == "mv" then                              -- gold between the player's own characters: came, went
    put(b.moves, { ts = ts, kind = kind, name = name, copper = x - y, postage = z, total = x - y - z })
    if z > 0 then put(b.postage, { ts = ts, copper = z }) end
  elseif kind == "po" and x > 0 then                    -- what any other mail cost
    put(b.postage, { ts = ts, copper = x })
  end
end

local function current()
  local log, char = DB.log, ns.char()
  -- Core.lua cuts a long log into a new table
  if not book or book.log ~= log or book.char ~= char or #log < book.n then book = newBook(log, char) end
  if #log > book.n then
    for i = book.n + 1, #log do
      if not book.twice[i] then read(book, log[i]) end
    end
    book.n, book.rows = #log, nil
  end
  return book
end

local function rows()
  local b = current()
  if not b.rows then
    local out, i, k = {}, #b.trades, #b.moves
    while i > 0 or k > 0 do
      if k == 0 or i > 0 and b.trades[i].ts >= b.moves[k].ts then out[#out + 1], i = b.trades[i], i - 1
      else out[#out + 1], k = b.moves[k], k - 1 end
    end
    b.rows = out
  end
  return b.rows
end

-- ---------------------------------------------------------------- the mailbox
-- The place of the first entry at or after `ts`.
local function from(list, ts)
  local low, high = 1, #list + 1
  while low < high do
    local mid = math.floor((low + high) / 2)
    if list[mid].ts < ts then low = mid + 1 else high = mid end
  end
  return low
end

-- Gold of the character's sales in the box at a moment; nil: not known.
local function boxAt(b, moment)
  local kept = moment - MAIL_KEPT
  local look = b.looks[from(b.looks, moment + 0.5) - 1]           -- the stamps are whole seconds
  if look and look.ts <= kept then look = nil end
  if look and not (look.known and look.whole) then return nil end
  -- a sale of the look's own second counts as later: it may have been logged after it
  local sale = b.sales[from(b.sales, look and look.ts or kept)]
  if sale and sale.ts <= moment then return nil end
  return look and look.gold or 0
end

-- What the box gained since `since`; nil: not known. A box nobody opened neither gained nor lost.
local function mailGain(b, since, now)
  if b.uncounted[from(b.uncounted, since)] then return nil end
  if not b.sales[from(b.sales, since)] and not b.looks[from(b.looks, since)] then return 0 end
  local before, after = boxAt(b, since), boxAt(b, now)
  return before and after and after - before or nil
end

local function sum(list, since, before)
  local total = 0
  for i = from(list, since), before and from(list, before) - 1 or #list do total = total + list[i].copper end
  return total
end

-- Returned minus paid. The paid ones are in the log since 0.18.0: one returned before the first of them has no pair.
local function depositsOf(b, since, mailKnown)
  local paired = b.firstPaid or (mailKnown and 0 or math.huge)
  return sum(b.deposits, math.max(since, paired))
end

-- ---------------------------------------------------------------- the gold
-- Every reading, oldest first: { ts, copper }. Of a log that was cut (Core.lua) only those since its oldest line: the
-- sales and purchases before it are gone, and their gold would be taken for something else.
local function readings(me)
  local out = {}
  local function add(e)
    if type(e) == "table" and type(e[1]) == "number" and type(e[2]) == "number" then out[#out + 1] = { ts = e[2], copper = e[1] } end
  end
  for _, e in pairs(type(me.gold) == "table" and me.gold or {}) do add(e) end
  table.sort(out, function(a, b) return a.ts < b.ts end)
  local first = type(me.goldFrom) == "table" and me.goldFrom
  if first and type(first[2]) == "number" and (not out[1] or first[2] < out[1].ts) then
    add(first)
    table.insert(out, 1, table.remove(out))
  end
  local cut = tonumber(DB.logFrom) or 0
  while #out > 1 and out[1].ts < cut do table.remove(out, 1) end
  return out
end

-- A bar a day of the player's calendar, `diff` against the day before; a day without the game keeps the gold.
local function barsOf(gold, begins, start, now, held)
  local first = date("*t", math.max(begins, now - (MAX_BARS - 1) * 86400))
  local last, bars, at, before = ns.Gold.day(now), {}, 1, start
  for i = 0, MAX_BARS do
    local noon = time({ year = first.year, month = first.month, day = first.day + i, hour = 12 })
    local ends = time({ year = first.year, month = first.month, day = first.day + i + 1, hour = 0 })
    local day, copper = ns.Gold.day(noon), before
    while gold[at] and gold[at].ts < ends do
      if gold[at].ts >= begins then copper = gold[at].copper end
      at = at + 1
    end
    if day >= last then copper = held end
    bars[#bars + 1] = { day = day, copper = copper, diff = copper - before }
    before = copper
    if day >= last then break end
  end
  return bars
end

-- ---------------------------------------------------------------- a period
-- Units sold on the auction house and the item that brought the most; one item with and without its id is one.
local function sold(b, since)
  local units, of, order = 0, {}, {}
  for i = from(b.trades, since), #b.trades do
    local r = b.trades[i]
    if r.kind == "as" then
      units = units + r.qty
      local key = r.name ~= "" and r.name or r.id or ""
      local item = of[key]
      if not item then
        item = { name = r.name, copper = 0, ids = {} }
        of[key], order[#order + 1] = item, item
      end
      item.copper = item.copper + r.total
      if r.id then
        item.ids[r.id] = (item.ids[r.id] or 0) + r.total
        if not item.id or item.ids[r.id] > item.ids[item.id] then item.id = r.id end
      end
    end
  end
  local best
  for _, item in ipairs(order) do
    if item.copper > (best and best.copper or 0) then best = item end
  end
  return units, best and { id = best.id, name = best.name, copper = best.copper } or nil
end

local function since(begins)
  local me = DB.chars[ns.char()]
  local gold = me and readings(me) or {}
  if not gold[1] then return nil end
  local now, held = ns.now(), gold[#gold].copper
  local first = gold[1].ts
  local p = { from = begins or first, first = first, now = held, ahSales = 0, vendor = 0, purchases = 0, repairs = 0, flights = 0, trainers = 0 }

  -- The gold at the start is the last reading before it, and what was logged since that reading is not in it yet: such a
  -- line counts, a line of the reading's own second does not. A record that starts later starts at its first gold.
  local start, counted
  if not begins or first >= begins then
    start, counted, p.since = gold[1].copper, first + 0.5, first
  else
    for _, e in ipairs(gold) do
      if e.ts >= begins then break end
      start, counted = e.copper, e.ts + 0.5
    end
  end
  p.change, p.counted = held - start, counted

  local b = current()
  for i = from(b.trades, counted), #b.trades do
    local r = b.trades[i]
    local group = GROUP[r.kind]
    p[group] = p[group] + (SALE[r.kind] and r.total or -r.total)
  end
  p.moved, p.postage = sum(b.moves, counted), sum(b.postage, counted)
  p.mail = mailGain(b, counted, now)
  p.mailKnown = p.mail ~= nil
  p.deposits = depositsOf(b, counted, p.mailKnown)

  local mail, paid = p.mail or 0, math.max(-p.deposits, 0)
  p.back, p.paid = math.max(p.deposits, 0), paid        -- the deposits by their side: what the log's sales and purchases do not have
  -- the auction house: what really came from it, without the gold that waits in the mailbox
  p.auction = p.ahSales + math.max(p.deposits, 0) - mail
  local other = p.change - p.moved - (p.auction + p.vendor) + p.purchases + p.repairs + p.flights + p.trainers + p.postage + paid
  p.otherIn, p.otherOut, p.unexplained = math.max(other, 0), paid, 0
  -- gold of a sale may still lie in a box nobody looked into: what is missing then is no expense
  if other < 0 then
    if p.mailKnown then p.otherOut = paid - other else p.unexplained = other end
  end
  p.income = p.auction + p.vendor + p.otherIn
  p.expenses = p.purchases + p.repairs + p.flights + p.trainers + p.postage + p.otherOut
  p.sold, p.best = sold(b, counted)
  p.bars = barsOf(gold, p.since or begins, start, now, held)
  return p
end

-- Midnight of the first of the last `days` calendar days.
local function dawn(days)
  local today = date("*t", ns.now())
  return time({ year = today.year, month = today.month, day = today.day - (days - 1), hour = 0 })
end

local function period(days) return since(days and dawn(days)) end

-- ---------------------------------------------------------------- the page
-- What the log has of each day of the player's calendar, by the groups of GROUP, a day without anything included. A line counted
-- since the last gold before the period belongs to its first day, as its gold does.
local function flowOf(b, since, begins, now)
  local first, last = date("*t", math.max(begins, now - (MAX_BARS - 1) * 86400)), ns.Gold.day(now)
  local bars, at, mail = {}, from(b.trades, since), from(b.postage, since)
  for i = 0, MAX_BARS do
    local bar = { day = ns.Gold.day(time({ year = first.year, month = first.month, day = first.day + i, hour = 12 })) }
    local ends = time({ year = first.year, month = first.month, day = first.day + i + 1, hour = 0 })
    while b.trades[at] and (b.trades[at].ts < ends or bar.day >= last) do
      local r = b.trades[at]
      local group = GROUP[r.kind]
      bar[group] = (bar[group] or 0) + math.abs(r.total)
      at = at + 1
    end
    while b.postage[mail] and (b.postage[mail].ts < ends or bar.day >= last) do
      bar.postage = (bar.postage or 0) + b.postage[mail].copper
      mail = mail + 1
    end
    bars[#bars + 1] = bar
    if bar.day >= last then break end
  end
  return bars
end

-- The days before the first known gold: what was sold, bought and paid is in the log, all other gold is not known.
local function addEarlier(b, p, begins)
  local till = p.counted
  if ns.Gold.day(begins) < ns.Gold.day(p.first) then p.otherFrom = p.first end
  for i = from(b.trades, begins), from(b.trades, till) - 1 do
    local r = b.trades[i]
    local group, copper = GROUP[r.kind], math.abs(r.total)
    p[group] = p[group] + copper
    if r.kind == "vs" then p.income = p.income + copper
    elseif r.kind == "as" then p.auction, p.income = p.auction + copper, p.income + copper
    else p.expenses = p.expenses + copper end
  end
  local postage = sum(b.postage, begins, till)
  p.postage, p.expenses = p.postage + postage, p.expenses + postage
  local deposits = sum(b.deposits, math.max(begins, b.firstPaid or math.huge), till)
  -- gold that waited in the box at that moment is counted when it was taken, or waits there still
  local box = boxAt(b, p.first)
  -- a box seen in part held at least that much of sales counted above: later, from nowhere, it is not other gold
  local look = not box and not p.mailKnown and b.looks[from(b.looks, p.first + 0.5) - 1]
  if look and look.known and look.ts > p.first - MAIL_KEPT then
    local again = math.min(look.gold, p.otherIn)
    p.otherIn, p.income = p.otherIn - again, p.income - again
  end
  local waited = (box or 0) - (boxAt(b, begins) or 0)
  -- the box is not known now, but it was at the first gold: gold from nowhere since then is that gold, taken
  if box and not p.mailKnown then
    local taken = math.min(box, p.otherIn)
    p.otherIn, p.income, waited = p.otherIn - taken, p.income - taken, waited - taken
  end
  local came = math.max(deposits, 0) - waited
  p.auction, p.income = p.auction + came, p.income + came
  p.otherOut, p.expenses = p.otherOut + math.max(-deposits, 0), p.expenses + math.max(-deposits, 0)
  p.back, p.paid = p.back + math.max(deposits, 0), p.paid + math.max(-deposits, 0)
  if p.mail then p.mail = p.mail + waited end
end

-- days: calendar days with any record in the period; flow: { day =, ahSales =, vendor =, purchases = ... } for each of them;
-- hasSales: whether the character ever sold on the auction house; hasTrades: whether the log has anything of it; otherFrom: "other" is known only since then
local function ledger(days)
  local p = period(days)
  if not p then return nil end
  local b, begins = current(), days and dawn(days)
  local oldest = math.min(p.first, b.trades[1] and b.trades[1].ts or p.first, b.firstPaid or p.first, b.postage[1] and b.postage[1].ts or p.first)
  p.start = math.max(begins or oldest, oldest)
  if p.since and p.start < p.counted then
    addEarlier(b, p, p.start)
    p.counted = p.start
    p.sold, p.best = sold(b, p.start)
  end
  p.flow = flowOf(b, p.counted, p.start, ns.now())
  p.days, p.hasSales, p.hasTrades = #p.flow, b.sold or false, #b.trades > 0 or #b.postage > 0
  return p
end

ns.Book = { rows = rows, period = period, since = since, ledger = ledger, readTwice = readTwice }
