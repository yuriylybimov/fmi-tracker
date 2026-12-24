-- PriceHead: the page "Gold ledger" (0.32.0). First what it says: ns.Book.period's numbers as words, columns and an axis,
-- with no frames. Money here is one whole unit, gold; a sum under 1g is in silver, under 1s in copper, so that a new
-- character does not read a row of zeros.
local _, ns = ...
local L = ns.L.gold

local WEEKLY = 180         -- more days than this: a column a week
local UNITS = { { 10000, "g" }, { 100, "s" }, { 1, "c" } }

local function unitOf(copper)
  copper = math.abs(copper)
  for _, u in ipairs(UNITS) do if copper >= u[1] then return u[1], u[2] end end
  return 1, "c"
end

local function thousands(n)
  local s, k = ("%d"):format(n), nil
  repeat s, k = s:gsub("^(%d+)(%d%d%d)", "%1,%2") until k == 0
  return s
end

-- a sum among words: gold has no letter (the coin says it), the smaller units do
local function short(copper)
  local size, letter = unitOf(copper)
  return thousands(math.floor(math.abs(copper) / size)) .. (letter == "g" and "" or letter)
end
local function signed(copper) return (copper < 0 and "-" or "+") .. short(copper) end

-- The highest bar fits under two or three round steps (1, 2 or 5 and zeros).
local function axis(copper)
  local size, letter = unitOf(copper)
  local high, power, step = copper / size, 1, nil
  while not step do
    for _, m in ipairs({ 1, 2, 5 }) do
      if not step and high <= 3 * m * power then step = m * power end
    end
    power = power * 10
  end
  local n = math.max(2, math.ceil(high / step))
  local ticks = {}
  for i = 0, n do
    ticks[i + 1] = { at = i / n, text = i == 0 and "0" or thousands(i * step) .. (letter == "g" and "" or letter) }
  end
  return { top = n * step * size, ticks = ticks }
end

local function dayText(key, today)
  local year, month, day = math.floor(key / 10000), math.floor(key / 100) % 100, key % 100
  local text = L.day:format(day, L.months[month])
  return year == math.floor(today / 10000) and text or text .. " " .. year
end

-- bars: { { day, copper, diff }, ... }, oldest first, the last is today
local function columns(bars)
  local out, n = {}, #bars
  local size = n > WEEKLY and 7 or 1
  local today = n > 0 and bars[n].day
  local i = 1
  while i <= n do
    local last = i + (n - i) % size                  -- the first week may be short, the last one ends today
    local diff = 0
    for k = i, last do diff = diff + (bars[k].diff or 0) end
    local name = last == n and L.today or dayText(bars[last].day, today)
    out[#out + 1] = {
      copper = bars[last].copper, diff = diff, label = last == n and L.today or dayText(bars[i].day, today),
      hover = (size == 1 or last == n) and name or L.weekTo:format(name),
      gold = short(bars[last].copper), change = diff == 0 and L.same or signed(diff), tail = size == 1 and L.thatDay or L.thatWeek,
    }
    i = last + 1
  end
  return out
end

-- "Auction 861 · other 157": the first part, then all the rest, so that the two make the number above them
local function split(total, name, part, rest)
  if part >= total then return name end
  local size = unitOf(total)
  local a = math.floor(part / size)
  local b = math.floor(total / size) - a
  local function text(n) return n > 0 and thousands(n) or "<1" end
  return L.parts:format(name, text(a), rest, text(b))
end

-- Deposits paid for sales whose gold is still in the mailbox can put the auction's part under zero: that is no income yet,
-- not a negative one. `why` below tells how much waits.
local function incomeOf(p) return p.income - math.min(p.auction, 0) end

local function incomeNote(p)
  local income = incomeOf(p)
  if income <= 0 then return L.noIncome end
  if p.auction > 0 then return split(income, L.auction, p.auction, L.other) end
  if p.vendor > 0 then return split(income, L.vendor, p.vendor, L.other) end
  return L.onlyOther
end

local function expenseNote(p)
  if p.expenses <= 0 then return L.noExpenses end
  if p.purchases > 0 then return split(p.expenses, L.purchases, p.purchases, L.other) end
  local list = {}
  for i, part in ipairs({ { L.repairs, p.repairs }, { L.flights, p.flights }, { L.trainers, p.trainers }, { L.onlyOther, p.otherOut } }) do
    if part[2] > 0 then part.i = i; list[#list + 1] = part end
  end
  table.sort(list, function(a, b) if a[2] ~= b[2] then return a[2] > b[2] end return a.i < b.i end)
  if #list == 0 then return L.onlyOther end
  return split(p.expenses, list[1][1], list[1][2], #list == 2 and list[2][1]:lower() or L.other)
end

local function card(title, copper, note)
  local size, letter = unitOf(copper)
  return { title = title, value = thousands(math.floor(copper / size)), unit = copper > 0 and letter or nil, note = note }
end

-- p: ns.Book.period(days); days nil is the whole record
local function view(p, days)
  local first = #p.bars <= 1
  local when = first and L.today:lower()
    or ((p.since or not days) and L.since:format(dayText(ns.Gold.day(p.since or p.from), ns.Gold.day(ns.now()))))
    or L.inDays:format(days)
  local none = days and not first and L.noSalesIn:format(days)
  local why = {}
  if p.moved ~= 0 then why[1] = (p.moved > 0 and L.movedIn or L.movedOut):format(short(p.moved)) end
  if not p.mailKnown then why[#why + 1] = L.mail
  elseif p.mail > 0 then why[#why + 1] = L.mailWaits:format(short(p.mail)) end
  local size, letter = unitOf(p.now)
  local best = p.best
  return {
    cards = {
      card(L.income, incomeOf(p), incomeNote(p)),
      card(L.expenses, p.expenses, expenseNote(p)),
      p.sold > 0 and { title = L.sold, value = thousands(p.sold), note = L.onAuction } or { title = L.sold, value = "—", note = none or L.noSales },
      best and { title = L.best, value = card("", best.copper).value, unit = card("", best.copper).unit, note = best.name, id = best.id }
        or { title = L.best, value = "—", note = none or L.firstSale },
    },
    gold = thousands(math.floor(p.now / size)), unit = letter,
    change = p.change == 0 and L.noChange:format(when) or signed(p.change) .. " " .. when,
    tone = p.change > 0 and "plus" or p.change < 0 and "minus" or nil,
    why = #why > 0 and table.concat(why, " · ") or nil,
    first = first,
  }
end

ns.GoldPage = { axis = axis, columns = columns, view = view }
