-- PriceHead: what the character sold, bought and spent, and what a period brought (0.32.0). Numbers only, no frames.
-- The rules are the site's (fmi/player/ledger.py, mail_gold.py); tests/period_contract.json is the same in both.
--   ns.Book.rows()        the trades and expenses, newest first
--   ns.Book.period(days)  the last `days` calendar days, today included; nil: since the first known gold
--   ns.Book.since(from)   the same from any moment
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

-- ---------------------------------------------------------------- the log, read once
local book                 -- what is read of DB.log for one character; every list is oldest first

local function newBook(log, char)
  return { log = log, n = 0, char = char,
           trades = {}, moves = {}, deposits = {}, sales = {}, uncounted = {}, looks = {},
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
    if row then put(b.trades, row) end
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
    put(b.moves, { ts = ts, copper = x - y })
  end
end

local function current()
  local log, char = DB.log, ns.char()
  -- Core.lua cuts a long log into a new table
  if not book or book.log ~= log or book.char ~= char or #log < book.n then book = newBook(log, char) end
  if #log > book.n then
    for i = book.n + 1, #log do read(book, log[i]) end
    book.n, book.rows = #log, nil
  end
  return book
end

local function rows()
  local b = current()
  if not b.rows then
    local out, n = {}, #b.trades
    for i = 1, n do out[i] = b.trades[n + 1 - i] end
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

local function sum(list, since)
  local total = 0
  for i = from(list, since), #list do total = total + list[i].copper end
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
  local p = { from = begins or first, now = held, ahSales = 0, vendor = 0, purchases = 0, repairs = 0, flights = 0, trainers = 0 }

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
  p.change = held - start

  local b = current()
  for i = from(b.trades, counted), #b.trades do
    local r = b.trades[i]
    local group = GROUP[r.kind]
    p[group] = p[group] + (SALE[r.kind] and r.total or -r.total)
  end
  p.moved = sum(b.moves, counted)
  p.mail = mailGain(b, counted, now)
  p.mailKnown = p.mail ~= nil
  p.deposits = depositsOf(b, counted, p.mailKnown)

  local mail, paid = p.mail or 0, math.max(-p.deposits, 0)
  -- the auction house: what really came from it, without the gold that waits in the mailbox
  p.auction = p.ahSales + math.max(p.deposits, 0) - mail
  local other = p.change - p.moved - (p.auction + p.vendor) + p.purchases + p.repairs + p.flights + p.trainers + paid
  p.otherIn, p.otherOut, p.unexplained = math.max(other, 0), paid, 0
  -- gold of a sale may still lie in a box nobody looked into: what is missing then is no expense
  if other < 0 then
    if p.mailKnown then p.otherOut = paid - other else p.unexplained = other end
  end
  p.income = p.auction + p.vendor + p.otherIn
  p.expenses = p.purchases + p.repairs + p.flights + p.trainers + p.otherOut
  p.sold, p.best = sold(b, counted)
  p.bars = barsOf(gold, p.since or begins, start, now, held)
  return p
end

local function period(days)
  if not days then return since(nil) end
  local today = date("*t", ns.now())
  return since(time({ year = today.year, month = today.month, day = today.day - (days - 1), hour = 0 }))
end

ns.Book = { rows = rows, period = period, since = since }
