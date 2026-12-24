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
  if p.moved ~= 0 then why[1] = (p.moved > 0 and L.movedIn or L.movedOut):format(named(p.moved)) end
  if not p.mailKnown then why[#why + 1] = L.mail
  elseif p.mail > 0 then why[#why + 1] = L.mailWaits:format(named(p.mail)) end
  local size, letter = unitOf(p.now)
  local best = p.best
  return {
    cards = {
      card(L.income, incomeOf(p), incomeNote(p)),
      card(L.expenses, p.expenses, expenseNote(p)),
      p.sold > 0 and { title = L.sold, value = thousands(p.sold), note = L.onAuction } or { title = L.sold, note = none or L.noSales },
      best and { title = L.best, value = card("", best.copper).value, unit = card("", best.copper).unit, note = best.name, item = true, id = best.id }
        or { title = L.best, note = none or L.firstSale },
    },
    gold = thousands(math.floor(p.now / size)), unit = letter,
    change = p.change == 0 and L.noChange:format(when) or signed(p.change) .. " " .. when,
    tone = p.change > 0 and "plus" or p.change < 0 and "minus" or nil,
    why = #why > 0 and table.concat(why, " · ") or nil,
    first = first,
  }
end

ns.GoldPage = { axis = axis, columns = columns, view = view }

-- ---------------------------------------------------------------- the page itself
local K = ns.Kit
local COIN = { g = "gold", s = "silver", c = "copper" }

local function itemLook(id)
  if not id then return "Interface\\Icons\\INV_Misc_QuestionMark", 1 end      -- white: the quality is not known
  local icon = C_Item and C_Item.GetItemIconByID and C_Item.GetItemIconByID(id)
  local quality = C_Item and C_Item.GetItemQualityByID and C_Item.GetItemQualityByID(id)
  if (not icon or not quality) and C_Item and C_Item.RequestLoadItemDataByID then C_Item.RequestLoadItemDataByID(id) end
  return icon or "Interface\\Icons\\INV_Misc_QuestionMark", quality or 1
end

local function chartOf(p)
  local cols, bars, high = columns(p.bars), {}, 0
  for i, c in ipairs(cols) do
    high = math.max(high, c.copper)
    bars[i] = { value = c.copper, title = c.hover, text = c.gold, note = c.change .. " " .. c.tail,
                color = c.diff > 0 and "plus" or c.diff < 0 and "minus" or "muted" }
  end
  local a, lines = axis(high), {}
  for i, t in ipairs(a.ticks) do lines[i] = { value = t.at * a.top, label = t.text } end
  local n = #cols
  return { max = a.top, bars = bars, lines = lines, first = n > 1 and cols[1].label or nil,
           middle = n >= 5 and cols[math.floor(n / 2) + 1].label or nil, last = n > 1 and cols[n].label or nil,
           message = n == 1 and L.firstDay or nil }
end

-- Builds the page on `page`, a frame of the window; returns what fills it again.
local function build(page)
  local days = 30                                      -- 0 is the whole record
  local fill
  K.Label(page, 18, "white", L.title, "medium"):SetPoint("LEFT", page, "TOPLEFT", 0, -17)
  local choice = K.Choice(page, { { id = 7, label = L.days:format(7) }, { id = 30, label = L.days:format(30) }, { id = 0, label = L.all } })
  choice:SetPoint("TOPRIGHT", 0, -2)
  choice:Select(days)
  function choice.onSelect(id) days = id; ns.safe(fill) end

  local cards, wide = {}, (page:GetWidth() - 36) / 4
  for i, title in ipairs({ L.income, L.expenses, L.sold, L.best }) do
    cards[i] = K.Counter(page, title)
    cards[i]:SetWidth(wide)
    cards[i]:SetPoint("TOPLEFT", (i - 1) * (wide + 12), -46)
  end

  local card = K.Card(page)
  card:SetPoint("TOPLEFT", 0, -146)
  card:SetPoint("BOTTOMRIGHT")
  K.Label(card, 13, "text", L.whose:format((ns.char():match("^[^%s-]+")))):SetPoint("LEFT", card, "TOPLEFT", 17, -22)
  local sum, change, why = K.Sum(card), K.Label(card, 12, "muted"), K.Label(card, 12, "muted")
  sum:SetPoint("LEFT", card, "TOPLEFT", 17, -48)
  change:SetPoint("LEFT", card, "TOPLEFT", 17, -73)
  why:SetPoint("LEFT", card, "TOPLEFT", 17, -91)
  local chart = K.Bars(card)

  function fill()
    local p = ns.Book.period(days > 0 and days or nil)
    local v = p and view(p, days > 0 and days or nil)
    choice:SetShown(v ~= nil and not v.first)
    sum:SetShown(v ~= nil)
    for i, c in ipairs(cards) do
      local d = v and v.cards[i] or {}
      local icon, quality
      if d.item then icon, quality = itemLook(d.id) end
      c:Set({ value = d.value, coin = COIN[d.unit], color = i == 3 and "white" or nil, note = d.note, icon = icon, quality = quality })
    end
    if v then sum:Set(v.gold, COIN[v.unit]) end
    change:SetText(v and v.change or L.unread)
    change:SetTextColor(K.color(v and v.tone or "muted"))
    why:SetText(v and v.why or "")
    chart:ClearAllPoints()
    chart:SetPoint("TOPLEFT", 17, v and v.why and -100 or -82)
    chart:SetPoint("BOTTOMRIGHT", -17, 11)
    chart:SetData(p and chartOf(p) or nil)
  end
  return fill
end

ns.GoldPage.build = build
ns.Window.add({ key = "gold", label = L.title, build = build })
