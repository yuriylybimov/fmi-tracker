-- PriceHead: the page "Gold Ledger" (0.32.0). First what it says: ns.Book.ledger's numbers as words, columns and an axis,
-- with no frames. A sum beside its coins has gold and silver, from 1,000g on gold alone; under 1g it is in silver and copper, so
-- that a new character does not read a row of zeros. Among words it is one whole unit. Retail shows no copper (K.COPPER).
local _, ns = ...
local L = ns.L.gold
local K = ns.Kit

local ENOUGH = 7 * 86400    -- the gold has a chart once it is recorded for so long
local WEEKLY = 180         -- more days than this: a column a week

local function unitOf(copper)
  copper = math.abs(copper)
  if copper >= 10000 then return 10000, "g" end
  if copper >= 100 or not K.COPPER then return 100, "s" end
  return 1, "c"
end

local function thousands(n)
  local s, k = ("%d"):format(n), nil
  repeat s, k = s:gsub("^(%d+)(%d%d%d)", "%1,%2") until k == 0
  return s
end

-- a sum beside its coin, which says the unit
local function bare(copper)
  copper = math.abs(copper)
  local size = unitOf(copper)
  if copper > 0 and copper < size then return "<1" end                    -- copper on Retail
  return thousands(math.floor(copper / size))
end
-- the unit under it, beside its own coin: 20g "9"; nil: none, or the sum is too large for it to matter
local function low(copper)
  copper = math.abs(copper)
  local size, letter = unitOf(copper)
  if letter == "c" or copper >= 10000000 or letter == "s" and not K.COPPER then return nil end
  local rest = math.floor(copper % size / (size / 100))
  return rest > 0 and tostring(rest) or nil
end
local function shown(copper) return bare(copper) .. select(2, unitOf(copper)) .. (low(copper) or "") end
-- a sum among words: gold has no letter (the coin says it), the smaller units do
local function short(copper)
  local _, letter = unitOf(copper)
  return bare(copper) .. (letter == "g" and "" or letter)
end
-- the same in a sentence with no coin near it: "688g"
local function named(copper) return short(copper) .. (math.abs(copper) >= 10000 and "g" or "") end
local function signed(copper) return (copper < 0 and "\226\136\146" or "+") .. short(copper) end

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
  local millions = n * step >= 1000000                 -- the axis has room for six digits
  for i = 0, n do
    local text = millions and ("%gM"):format(i * step / 1000000) or thousands(i * step) .. (letter == "g" and "" or letter)
    ticks[i + 1] = { at = i / n, text = i == 0 and "0" or text }
  end
  return { top = n * step * size, ticks = ticks }
end

local function dayText(key, today)
  local year, month, day = math.floor(key / 10000), math.floor(key / 100) % 100, key % 100
  local text = L.day:format(day, L.months[month])
  return year == math.floor(today / 10000) and text or text .. " " .. year
end

-- What the bars of a chart are made of: the groups of ns.Book, in the order they are said
local FLOW = {
  income = { { "ahSales", L.auction }, { "vendor", L.vendor } },
  expenses = { { "purchases", L.purchases }, { "repairs", L.repairs }, { "flights", L.flights }, { "trainers", L.trainers }, { "postage", L.postage } },
}
-- Postage under a hundredth of the expenses says nothing in a list of what they are made of.
local function told(of, part, sum) return (of[part[1]] or 0) > 0 and (part[1] ~= "postage" or of.postage >= sum / 100) end

local function sumOf(of, flow)
  local sum = 0
  for _, part in ipairs(flow) do sum = sum + (of[part[1]] or 0) end
  return sum
end

-- "Auction 30g · Vendor 12g"; nil: nothing
local function madeOf(of, flow)
  local out, all = {}, sumOf(of, flow)
  for _, part in ipairs(flow) do
    if told(of, part, all) then out[#out + 1] = L.part:format(part[2], named(of[part[1]])) end
  end
  return #out > 0 and table.concat(out, " · ") or nil
end

-- bars, oldest first, the last is today: { day, copper, diff } of the gold, or with chart "income" or "expenses" ns.Book's flow.
-- A week has the gold of its last day, and what was earned or spent on all its days.
local function columns(bars, chart)
  local flow = FLOW[chart]
  local out, n = {}, #bars
  local size = n > WEEKLY and 7 or 1
  local today = n > 0 and bars[n].day
  local i = 1
  while i <= n do
    local last = i + (n - i) % size                  -- the first week may be short, the last one ends today
    local diff, all = 0, {}
    for k = i, last do
      diff = diff + (bars[k].diff or 0)
      for _, part in ipairs(flow or {}) do all[part[1]] = (all[part[1]] or 0) + (bars[k][part[1]] or 0) end
    end
    local copper, name = flow and sumOf(all, flow) or bars[last].copper, last == n and L.today or dayText(bars[last].day, today)
    local _, unit = unitOf(copper)
    out[#out + 1] = {
      copper = copper, diff = diff, label = last == n and L.today or dayText(bars[i].day, today),
      hover = (size == 1 or last == n) and name or L.weekTo:format(name), gold = copper > 0 and bare(copper) or "0", low = low(copper), unit = unit,
      note = flow and (madeOf(all, flow) or L.nothing[chart]) or not flow and (diff == 0 and L.same or signed(diff)) .. " " .. (size == 1 and L.thatDay or L.thatWeek),
      tone = not flow and (diff > 0 and "plus" or diff < 0 and "minus") or "muted",
    }
    i = last + 1
  end
  return out
end

-- Large sums are cut to what a card can hold: 5.9k, 12k, 1.5M. In gold: from which total, one step, its text.
local BIG = { { 1000000, 100000, function(n) return ("%.1fM"):format(n / 10) end }, { 10000, 1000, function(n) return n .. "k" end },
              { 2000, 100, function(n) return ("%.1fk"):format(n / 10) end } }

-- "Auction 861 · other 157": the first part, then all the rest, so that the two make the number above them
local function split(total, name, part, rest)
  if part >= total then return name end
  local size, write = unitOf(total), thousands
  for _, big in ipairs(BIG) do
    if total >= big[1] * 10000 then size, write = big[2] * 10000, big[3]; break end
  end
  local a = math.floor(part / size)
  local b = math.floor(total / size) - a
  local function text(n) return n > 0 and write(n) or "<" .. write(1) end
  return L.parts:format(name, text(a), rest, text(b))
end

-- Deposits paid for sales whose gold is still in the mailbox can put the auction's part under zero: that is no income yet,
-- not a negative one. `why` below tells how much waits.
local function incomeOf(p) return p.income - math.min(p.auction, 0) end

local function incomeNote(p)
  local income = incomeOf(p)
  if income <= 0 then return L.noIncome end
  if p.days > 1 then return L.aDay:format(short(income / p.days)) end
  if p.auction > 0 then return split(income, L.auction, p.auction, L.other) end
  if p.vendor > 0 then return split(income, L.vendor, p.vendor, L.other) end
  return L.onlyOther
end

local function expenseNote(p)
  if p.expenses <= 0 then return L.noExpenses end
  if p.purchases > 0 then return L.part:format(L.purchases, short(p.purchases)) end
  local list = {}
  for i, part in ipairs({ { L.repairs, p.repairs }, { L.flights, p.flights }, { L.trainers, p.trainers }, { L.postage, p.postage }, { L.onlyOther, p.otherOut } }) do
    if part[2] > 0 then part.i = i; list[#list + 1] = part end
  end
  table.sort(list, function(a, b) if a[2] ~= b[2] then return a[2] > b[2] end return a.i < b.i end)
  if #list == 0 then return L.onlyOther end
  return split(p.expenses, list[1][1], list[1][2], #list == 2 and list[2][1]:lower() or L.other)
end

local function card(title, copper, note)
  local _, letter = unitOf(copper)
  return { title = title, value = bare(copper), low = low(copper), unit = copper > 0 and letter or nil, note = note }
end

-- What the sum is made of, beside the chart. Other income is known only while the gold is recorded, and under a hundredth of the
-- income it says nothing (owner, 25 Dec 2026).
local function partsOf(p, chart)
  local out = {}
  local function add(label, copper)
    local _, unit = unitOf(copper)
    out[#out + 1] = { label = label, text = copper > 0 and bare(copper) or "0", low = low(copper), unit = copper > 0 and unit or "g" }
  end
  for _, part in ipairs(FLOW[chart] or {}) do
    if chart == "income" or told(p, part, sumOf(p, FLOW[chart])) then add(part[2], p[part[1]]) end
  end
  if chart == "income" and p.otherIn > 0 and p.otherIn >= incomeOf(p) / 100 then
    add(p.otherFrom and L.otherSince:format(dayText(ns.Gold.day(p.otherFrom), ns.Gold.day(ns.now()))) or L.onlyOther, p.otherIn)
  end
  return out
end

-- Why the counter above is not the sum of the bars: "Income above: −300g still in the mailbox · +12g other"; nil: it is, as far as
-- the two are shown.
local function whyNot(p, chart, sum)
  local counter, parts
  if chart == "income" then
    counter = incomeOf(p)
    local mail = p.ahSales + p.back - math.max(p.auction, 0)
    if mail > 0 and not p.mailKnown then mail = 0 end    -- a box nobody looked into: the line under this one says "may"
    parts = { { mail > 0 and L.waits or L.came, -mail }, { L.back, p.back }, { L.rest, p.otherIn } }
  else
    counter = p.expenses
    parts = { { L.paid, p.paid }, { L.rest, p.otherOut - p.paid } }
  end
  if shown(counter) == shown(sum) then return nil end
  local out, least = {}, math.abs(counter - sum) / 100
  for _, part in ipairs(parts) do
    if part[2] ~= 0 and math.abs(part[2]) >= least then
      out[#out + 1] = part[1]:format(signed(part[2]) .. (math.abs(part[2]) >= 10000 and "g" or ""))
    end
  end
  return #out > 0 and L.above[chart]:format(table.concat(out, " · ")) or nil
end

-- A chart of the gold needs a week of it.
local function goldReady(p) return ns.now() - p.first >= ENOUGH end

-- p: ns.Book.ledger(days); days nil is the whole record; chart: "income", "expenses" or "gold"
local function view(p, days, chart)
  local first, today = p.days <= 1, ns.Gold.day(ns.now())
  local function since(ts)
    local day = ns.Gold.day(ts)
    return day == today and L.today:lower() or L.since:format(dayText(day, today))
  end
  local none = p.hasSales and days and not first and L.noSalesIn:format(days)
  local flow = FLOW[chart]
  local best, sum = p.best, flow and sumOf(p, flow) or p.now
  local why = {}
  if flow then why[1] = whyNot(p, chart, sum)
  elseif p.moved ~= 0 then why[1] = (p.moved > 0 and L.movedIn or L.movedOut):format(named(p.moved)) end
  if chart ~= "expenses" and not p.mailKnown then why[#why + 1] = L.mail
  elseif not flow and p.mail > 0 then why[#why + 1] = L.mailWaits:format(named(p.mail)) end
  local _, letter = unitOf(sum)
  local v = {
    cards = {
      card(L.income, incomeOf(p), incomeNote(p)),
      card(L.expenses, p.expenses, expenseNote(p)),
      p.sold > 0 and { title = L.sold, value = thousands(p.sold), note = L.onAuction } or { title = L.sold, note = none or L.noSales },
      best and { title = L.best, value = bare(best.copper), low = low(best.copper), unit = select(2, unitOf(best.copper)), note = best.name, item = true, id = best.id }
        or { title = L.best, note = none or L.firstSale },
    },
    parts = partsOf(p, chart),
    sum = bare(sum), low = low(sum), unit = sum > 0 and letter or "g",
    why = #why > 0 and table.concat(why, " · ") or nil,
    first = first,
  }
  if flow then
    v.columns = sum > 0 and columns(p.flow, chart) or {}
    v.title = (#p.flow > WEEKLY and L.byWeek or L.byDay)[chart]
    v.under = days and p.days >= days and L.inDays:format(days) or since(p.start)
    if sum <= 0 then v.message = not p.hasTrades and L.never or days and not first and L.noneIn[chart]:format(days) or L.noneYet[chart] end
  else
    v.columns = columns(p.bars)
    v.title = L.whose:format((ns.char():match("^[^%s-]+")))
    local when = first and L.today:lower() or (p.since or not days) and since(p.since or p.from) or L.inDays:format(days)
    v.under = p.change == 0 and L.noChange:format(when) or signed(p.change) .. " " .. when
    v.tone = p.change > 0 and "plus" or p.change < 0 and "minus" or nil
  end
  return v
end

ns.GoldPage = { dayText = dayText, axis = axis, columns = columns, view = view, goldReady = goldReady }

-- ---------------------------------------------------------------- the page itself
local COIN = { g = "gold", s = "silver", c = "copper" }

local function chartOf(v)
  local cols, bars, high = v.columns, {}, 0
  if #cols == 0 then return { message = v.message } end
  for i, c in ipairs(cols) do
    high = math.max(high, c.copper)
    bars[i] = { value = c.copper, title = c.hover, text = c.gold, low = c.low, coin = COIN[c.copper > 0 and c.unit or "g"], note = c.note, color = c.tone }
  end
  local a, lines = axis(high), {}
  for i, t in ipairs(a.ticks) do lines[i] = { value = t.at * a.top, label = t.text } end
  local n = #cols
  return { max = a.top, bars = bars, lines = lines, first = n > 1 and cols[1].label or nil,
           middle = n >= 5 and cols[math.floor(n / 2) + 1].label or nil, last = n > 1 and cols[n].label or nil, message = v.message }
end

-- Builds the page on `page`, a frame of the window; returns what fills it again.
local function build(page)
  local USUAL = 30                                     -- the days it opens with; 0 is the whole record
  local days, fill = USUAL, nil
  local chosen = "income"
  K.Label(page, 17.5, "white", L.title, "medium"):SetPoint("LEFT", page, "TOPLEFT", 0, -11)
  K.Label(page, 12.5, "faint", L.about):SetPoint("LEFT", page, "TOPLEFT", 0, -29)
  local choice = K.Choice(page, { { id = 7, label = L.days:format(7) }, { id = 30, label = L.days:format(30) }, { id = 0, label = L.all } })
  choice:SetPoint("TOPRIGHT", 0, -4)
  choice:Select(days)
  function choice.onSelect(id) days = id; ns.safe(fill) end

  local cards, wide = {}, (page:GetWidth() - 33) / 4
  for i, title in ipairs({ L.income, L.expenses, L.sold, L.best }) do
    cards[i] = K.Counter(page, title)
    cards[i]:SetWidth(wide)
    cards[i]:SetPoint("TOPLEFT", (i - 1) * (wide + 11), -49)
  end
  local best                                           -- the id of the best seller
  cards[4].onTip = function(anchor, on) ns.Window.tip(anchor, on and best and { id = best } or nil) end

  local card = K.Card(page)
  card:SetPoint("TOPLEFT", 0, -142)
  card:SetPoint("BOTTOMRIGHT")
  local title, sum, under, why = K.Label(card, 13, "text"), K.Sum(card), K.Label(card, 12, "muted"), K.Label(card, 12, "muted")
  title:SetPoint("LEFT", card, "TOPLEFT", 15, -22)
  sum:SetPoint("LEFT", card, "TOPLEFT", 15, -52)
  under:SetPoint("LEFT", card, "TOPLEFT", 15, -75)
  why:SetPoint("LEFT", card, "TOPLEFT", 15, -92)
  local kind = K.Choice(card, { { id = "income", label = L.income }, { id = "expenses", label = L.expenses }, { id = "gold", label = L.gold } }, 29, 5)
  kind:SetPoint("TOPRIGHT", -15, -13)
  function kind.onSelect(id) chosen = id; ns.safe(fill) end
  local parts = K.Rows(card, 196)
  parts:SetPoint("TOPRIGHT", -15, -51)
  local chart = K.Bars(card)
  chart:SetPoint("BOTTOMRIGHT", -15, 12)

  function fill()
    local p = ns.Book.ledger(days > 0 and days or nil)
    local ready = p ~= nil and goldReady(p)
    if chosen == "gold" and not ready then chosen = "income" end
    local v = p and view(p, days > 0 and days or nil, chosen)
    kind:Offer("gold", ready)
    kind:Select(chosen)
    kind:SetShown(v ~= nil)
    choice:SetShown(v ~= nil and not v.first)
    sum:SetShown(v ~= nil)
    for i, c in ipairs(cards) do
      local d = v and v.cards[i] or {}
      local icon, quality
      if d.item then icon, quality = ns.Window.itemLook(d.id) end
      if i == 4 then best = d.id end
      c:Set({ value = d.value, low = d.low, coin = COIN[d.unit], color = i == 3 and "white" or nil, note = d.note, icon = icon, quality = quality })
    end
    if v then sum:Set(v.sum, COIN[v.unit], v.low) end
    title:SetText(v and v.title or "")
    under:SetText(v and v.under or L.unread)
    under:SetTextColor(K.color(v and v.tone or "muted"))
    why:SetText(v and v.why or "")
    local rows = {}
    for i, part in ipairs(v and v.parts or {}) do rows[i] = { label = part.label, text = part.text, low = part.low, coin = COIN[part.unit] } end
    parts:Set(rows)
    chart:SetPoint("TOPLEFT", 15, -99 - 18 * math.max(0, #rows - 3))          -- a fourth row needs the place of its own
    chart:SetData(v and chartOf(v) or nil)
  end
  return fill, function()
    days, chosen = USUAL, "income"
    choice:Select(days)
  end
end

ns.GoldPage.build = build
ns.Window.add({ key = "gold", label = L.title, build = build })
