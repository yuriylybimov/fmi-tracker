-- FMI Tracker: Sell from Watch, price and warnings as pure functions (no frames, no events, no game calls).
local _, ns = ...
ns.Sell = ns.Sell or {}
local S = ns.Sell

-- Thresholds (copper, hours, shares).
S.T = { MIN_USUAL = 0.70, CHEAP = 0.15, HIGH = 2.0, STALE_H = 6, BAIT_UNITS = 0.05, BAIT_GAP = 0.80 }
-- true: a new commodity lot goes behind the equal price (matching the lowest price is enough); an in-game check decides.
S.LIFO = true

local DURATIONS = { forever = { 2, 8, 24 }, retail = { 12, 24, 48 } }
local EPS = 1e-9

function S.Cut(faction)
  if faction == "Neutral" then return 0.15 end
  return 0.05
end

function S.Durations(edition)
  local d = DURATIONS[edition] or DURATIONS.forever
  return { d[1], d[2], d[3] }
end

-- The shortest duration that covers the hours; nil or too many hours: the longest.
function S.Duration(hours, edition)
  local d = S.Durations(edition)
  if hours then
    for _, h in ipairs(d) do
      if hours <= h then return h end
    end
  end
  return d[#d]
end

local function longest(edition)
  local d = S.Durations(edition)
  return d[#d]
end

-- Retail takes whole silver (multiples of 100 copper, at least 100); Forever takes any copper, at least 1.
local function fit(price, edition)
  if price == nil then return nil end
  price = math.floor(price)
  if edition == "retail" then
    return math.max(100, math.ceil(price / 100) * 100)
  end
  return math.max(1, price)
end

function S.ValidPrice(price, edition)
  if type(price) ~= "number" or price ~= math.floor(price) then return false end
  if edition == "retail" then return price >= 100 and price % 100 == 0 end
  return price >= 1
end

-- What the book looks like to a new lot: "none" (no levels), "own" (our lot is the lowest), "bait" (a tiny cheap
-- level far below the next one) or "normal". The one place the bait rule lives; Propose and Warnings both use it.
local function classify(book)
  local levels = book and book.levels
  local first, second = levels and levels[1], levels and levels[2]
  if not first then return "none" end
  if first.own then return "own" end
  if not second then return "normal" end
  local others = 0
  for _, lv in ipairs(levels) do
    if not lv.own then others = others + (lv.units or 0) end
  end
  if others > 0 and first.units < S.T.BAIT_UNITS * others and first.price < S.T.BAIT_GAP * second.price then
    return "bait"
  end
  return "normal"
end

-- The price that sits in the book beside a level: equal for a commodity when LIFO, else one copper below.
local function beside(book, level, edition)
  if book.commodity and S.LIFO then return fit(level.price, edition) end
  return fit(level.price - 1, edition)
end
S.Beside = beside                     -- the screen's click on a price level


function S.Propose(book, ctx)
  ctx = ctx or {}
  local edition = ctx.edition
  local kind = classify(book)
  if kind == "none" then
    if ctx.usual then return { price = fit(ctx.usual, edition), reason = "usual" } end
    return { reason = "none" }
  end
  local levels = book.levels
  if kind == "own" then
    return { price = fit(levels[1].price, edition), reason = "own" }
  end
  if kind == "bait" then
    return { price = beside(book, levels[2], edition), alt = beside(book, levels[1], edition), reason = "bait" }
  end
  return {
    price = beside(book, levels[1], edition),
    reason = (book.commodity and S.LIFO) and "match" or "undercut",
  }
end

-- Hours until a lot at `price` sells: the units at that price or cheaper, plus ours, at perDay units a day.
function S.HoursToSell(book, price, qty, perDay)
  if not perDay or perDay <= 0 or not price then return nil end
  local ahead = 0
  for _, lv in ipairs(book and book.levels or {}) do
    if lv.price <= price then ahead = ahead + (lv.units or 0) end
  end
  return (ahead + (qty or 1)) / perDay * 24
end

-- What we receive: the sale after the auction house cut, minus the deposit (copper).
function S.Net(price, qty, cut, deposit)
  return math.floor(price * (qty or 1) * (1 - (cut or 0.05)) + EPS) - (deposit or 0)
end

-- Warnings by importance. Each entry has a code and the numbers the screen needs.
function S.Warnings(card)
  local out = {}
  local price, qty = card.price, card.qty or 1
  local usual, vendor = card.usual, card.vendor
  local T = S.T
  local function add(w) out[#out + 1] = w end
  if not price then return out end
  local net = S.Net(price, qty, card.cut, card.deposit)
  local floor = math.max(vendor or 0, usual and T.MIN_USUAL * usual or 0)
  if vendor and vendor > 0 and vendor * qty >= net then
    add({ code = "vendor", vendor = vendor, vendorTotal = vendor * qty, net = net })
  end
  local belowMin = usual and price < floor
  if belowMin then
    add({ code = "below_min", floor = floor, usual = usual, vendor = vendor })
  end
  -- "cheap" is the soft warning (you could wait); below_min wins, never both for one card.
  if usual and not belowMin and price <= (1 - T.CHEAP) * usual + EPS then
    add({ code = "cheap", usual = usual, pct = math.floor((1 - price / usual) * 100 + 0.5) })
  end
  if classify(card.book) == "bait" then
    add({ code = "bait", price = card.book.levels[1].price, next = card.book.levels[2].price })
  end
  local hours = S.HoursToSell(card.book, price, qty, card.perDay)
  local edition = card.edition or "forever"
  if hours and hours > longest(edition) then
    add({ code = "slow", hours = hours, max = longest(edition) })
  end
  if usual and price >= T.HIGH * usual - EPS then
    add({ code = "high", usual = usual, pct = math.floor(price / usual * 100 + 0.5) })
  end
  if card.ownUnits and card.ownUnits > 0 then
    add({ code = "own", units = card.ownUnits, price = card.ownPrice })
  end
  if usual and card.dataAge and card.dataAge > T.STALE_H * 3600 then
    add({ code = "stale", age = card.dataAge })
  end
  return out
end

-- Warnings that stop the Post key.
function S.Blocking(code)
  return code == "vendor" or code == "below_min"
end
