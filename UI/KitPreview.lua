-- FMI Tracker: the UI kit's preview window, /fmit kit (docs/ui-kit.md, "Preview"). Every element of UI/Kit.lua in
-- every state, on sample data built from real item ids, so the kit is judged in the game with the player's skin before
-- screens are built from it (through K.BuildOnce: a build that fails part-way keeps nothing, /fmit kit tries again).
-- It changes nothing outside this window: no saved data (but its position), no searches,
-- no posts. Built the first time it opens. Every visible text is in ns.L (L.kit); item names come from the game (an
-- item it has not loaded yet shows its id until GET_ITEM_INFO_RECEIVED).
--   left:        the side list (two sections, a selection)
--   middle:      one inset: Queue | Lots (the switch: which table) with the progress bar at the right, then the table
--                (icons, sorting, alternate rows, done and current rows, enough rows to scroll; a click puts the row on
--                the card, hover shows a tooltip); the item card; the empty state
--   right:       buttons in every kind and state, the status words, money variants, the fields in edit mode
local _, ns = ...
local K, L = ns.Kit, ns.L
local P = {}
ns.KitPreview = P

local W, H = 888, 544
local LEFT_W, MID_W, RIGHT_W = 180, 468, 208
local MID_X = 8 + LEFT_W + 8
local RIGHT_X = MID_X + MID_W + 8
local TOP = K.TOP

-- id, quantity, price per unit, usual price (copper); the first two done, the third the current one
local SAMPLE = {
  { 2589, 20, 105, 120 }, { 2592, 20, 330, 300 }, { 4306, 20, 1245, 1300 }, { 2770, 20, 600, 640 },
  { 2771, 20, 1520, 1400 }, { 2840, 20, 805, 800 }, { 2841, 10, 2600, 2900 }, { 2318, 20, 450, 400 },
  { 2319, 20, 1210, 1100 }, { 10940, 20, 70, 95 }, { 10938, 5, 2850, 3000 }, { 10978, 3, 4000, 3800 },
  { 2447, 20, 25, 30 }, { 765, 20, 40, 35 }, { 4865, 1, 5, 5 }, { 2041, 1, 98000, 120000 },
}
local DEPOSIT = 15                                   -- copper per unit, sample only

local win                                            -- the window, once it is completely built

local function pct(v) return L.pct:format(v) end

local function sampleRows()
  local out = {}
  for i, s in ipairs(SAMPLE) do
    local id, qty, price, usual = s[1], s[2], s[3], s[4]
    out[i] = { id = id, qty = qty, price = price, usual = usual,
               pct = math.floor(price * 100 / usual + 0.5),
               net = math.floor(qty * price * 0.95) - qty * DEPOSIT,
               state = (i <= 2 and "done") or (i == 3 and "current") or nil }
  end
  return out
end

-- names, qualities and icons from the game (again when it has loaded more of them)
local function fillNames(rows)
  for _, r in ipairs(rows) do
    local name, q, icon = K.ItemInfo(r.id)
    r.name, r.quality, r.icon = name, q, icon
  end
end

local function lotsOf(r)
  local out = {}
  for k = 1, 6 do
    local p = math.floor(r.price * (1 + (k - 1) * 0.04) + 0.5)
    out[k] = { price = p, avail = k * 20 + (r.id % 7) * 5, pct = math.floor(p * 100 / r.usual + 0.5),
               own = (k == 2) and L.kit.yours or nil }
  end
  return out
end

local function showCard(w, r)
  local c = w.card
  c:SetItem(r.id)
  local word = { done = "posted", current = "ready" }
  c:SetStatus(L.kit[word[r.state] or "ready"], r.state == "done" and "off" or "on")
  c:SetFields({
    { label = L.kit.price, value = r.price, money = true },
    { label = L.kit.usual, value = r.usual, money = true },
    { label = L.kit.qty, value = r.qty },
    { label = L.kit.deposit, value = r.qty * DEPOSIT, money = true },
    { label = L.kit.duration, value = L.kit.hours:format(24) },
    { label = L.kit.colPct, value = pct(r.pct) },
  })
  c:SetYouGet(r.net)
  w.lots:SetRows(lotsOf(r))
  w.moneyField:SetValue(r.price)
  w.qtyField:SetMax(r.qty)
  w.qtyField:SetValue(r.qty)
end

-- More item names arrived: the names, icons and table only. The card follows only when its own item changed, and
-- then only its name and icon: a field being edited, and the value Esc restores, are never touched.
local function refresh()
  if not win then return end
  local sel = win.queue.selected
  local was = sel and (tostring(sel.name) .. ":" .. tostring(sel.quality))
  fillNames(win.rows)
  win.queue:SetRows(win.rows)
  if sel and (tostring(sel.name) .. ":" .. tostring(sel.quality)) ~= was then win.card:SetItem(sel.id) end
end

-- Builds into locals; the module's win is set only by Open, from a finished build (K.BuildOnce).
local function build(track)
  local rows = sampleRows()
  local win = track(K.Window("kit", L.kit.title, W, H))
  win.rows, win.parts = rows, {}
  local function add(x) win.parts[#win.parts + 1] = x; return x end
  add(win)
  local function inset(x, y, w, h)
    local i = add(K.Inset(win))
    i:SetPoint("TOPLEFT", x, -y)
    i:SetSize(w, h)
    return i
  end
  local function heading(parent, text)
    local t = add(K.Text(parent, "header", text))
    t:SetPoint("TOPLEFT", 8, -8)
    return t
  end

  -- left: the side list
  local side = inset(8, TOP, LEFT_W, H - TOP - 8)
  win.side = add(K.SideList(side))
  win.side:SetPoint("TOPLEFT", 8, -8)
  win.side:SetPoint("BOTTOMRIGHT", -8, 8)
  win.side:SetItems({
    { section = L.kit.lists }, { id = "watch", name = L.kit.watch, count = #rows }, { id = "bags", name = L.kit.bags, count = 34 },
    { id = "bank", name = L.kit.bank, count = 8 }, { section = L.kit.gear }, { id = "gear", name = L.kit.gearBags, count = 5 },
  })
  win.side:Select("watch")

  -- middle: the switch and the progress bar over the table (and the lots behind the switch), the card, the empty state
  local tbl = inset(MID_X, TOP, MID_W, 244)
  win.switch = add(K.Switch(tbl, { { id = "queue", label = L.kit.queue }, { id = "lots", label = L.kit.lots } }))
  win.switch:SetPoint("TOPLEFT", 8, -8)
  win.switch.onSelect = function(id)
    win.queue:SetShown(id == "queue")
    win.lots:SetShown(id == "lots")
  end
  win.progress = add(K.Progress(tbl))
  win.progress:SetPoint("TOPRIGHT", -8, -8)
  win.progress:SetWidth(160)
  win.progress:Set(2, #rows, L.kit.progress:format(2, #rows))
  win.queue = add(K.Table(tbl, {
    { key = "name", title = L.kit.colItem, icon = true, width = 160 },
    { key = "qty", title = L.kit.colQty, align = "RIGHT", width = 32 },
    { key = "price", title = L.kit.colPrice, align = "RIGHT", width = 80, money = true },
    { key = "pct", title = L.kit.colPct, align = "RIGHT", width = 40, format = pct },
    { key = "net", title = L.kit.colGet, align = "RIGHT", width = 88, money = true, signed = true },
  }, 9))
  win.queue:SetPoint("TOPLEFT", 8, -32)
  win.queue:SetPoint("TOPRIGHT", -8, -32)
  win.lots = add(K.Table(tbl, {
    { key = "price", title = L.kit.colPrice, align = "RIGHT", width = 96, money = true },
    { key = "avail", title = L.kit.colAvail, align = "RIGHT", width = 72 },
    { key = "pct", title = L.kit.colPct, align = "RIGHT", width = 56, format = pct },
    { key = "own", title = L.kit.colOwn, width = 64 },
  }, 9))
  win.lots:SetPoint("TOPLEFT", 8, -32)
  win.lots:SetPoint("TOPRIGHT", -8, -32)
  win.lots:Hide()
  win.queue.onRowClick = function(r)
    win.queue:Select(r)
    showCard(win, r)
  end
  win.queue.onRowEnter = function(r, widget)
    K.Tip(widget, r.name, { { L.kit.tipUsual, ns.coins(r.usual, true) }, L.kit.tipHint })
  end

  win.card = add(K.ItemCard(win, MID_W))
  win.card:SetPoint("TOPLEFT", MID_X, -(TOP + 252))
  win.empty = add(K.EmptyState(win, L.kit.idle, L.kit.emptyTitle, L.kit.emptyText, L.kit.showAll,
                               function() win.side:Select("bags") end))
  win.empty:SetPoint("TOPLEFT", MID_X, -(TOP + 388))
  win.empty:SetSize(MID_W, 84)

  -- right: buttons in every kind and state
  local y = TOP
  local bx = inset(RIGHT_X, y, RIGHT_W, 140)
  heading(bx, L.kit.buttons)
  local function button(kind, label, col, row, why)
    local b = add(K.Button(bx, kind, label))
    if kind ~= "text" then b:SetWidth(92) end
    b:SetPoint("TOPLEFT", 8 + (col - 1) * 100, -24 - (row - 1) * 28)
    if why then b:SetDisabled(why) end
    return b
  end
  button("primary", L.kit.post, 1, 1)
  button("primary", L.kit.post, 2, 1, L.kit.whyPost)
  button("secondary", L.kit.skip, 1, 2)
  button("secondary", L.kit.saveN:format(3), 2, 2)
  button("secondary", L.ui.edit, 1, 3, L.kit.whyEdit)
  button("text", L.kit.showAll, 1, 4)
  button("text", L.kit.showAll, 2, 4, L.kit.whyShow)

  -- the status words
  y = y + 140 + 8
  local st = inset(RIGHT_X, y, RIGHT_W, 68)
  heading(st, L.kit.status)
  local words = { { "ready", "on" }, { "checking", "on" }, { "waiting", "off" }, { "posted", "off" }, { "idle", "off" } }
  for i, w in ipairs(words) do
    local s = add(K.Status(st, L.kit[w[1]], w[2]))
    s:SetJustifyH("LEFT")
    s:SetPoint("TOPLEFT", 8 + ((i - 1) % 3) * 64, -24 - math.floor((i - 1) / 3) * 20)
  end

  -- money variants
  y = y + 68 + 8
  local mo = inset(RIGHT_X, y, RIGHT_W, 156)
  heading(mo, L.kit.money)
  local money = { { "plain", 70 }, { "plain", 105 }, { "plain", 20000 }, { "signed", 12345 }, { "signed", -2500 },
                  { "muted", 4520 } }
  for i, m in ipairs(money) do
    local label = add(K.Text(mo, "hint", L.kit[m[1]]))
    label:SetPoint("TOPLEFT", 8, -24 - (i - 1) * 20)
    local v = add(K.Money(mo, { signed = m[1] == "signed", muted = m[1] == "muted" }))
    v:SetPoint("TOPRIGHT", -8, -24 - (i - 1) * 20)
    v:SetValue(m[2])
  end

  -- fields in edit mode
  y = y + 156 + 8
  local fi = inset(RIGHT_X, y, RIGHT_W, 84)
  heading(fi, L.kit.fields)
  local pl = add(K.Text(fi, "hint", L.kit.price))
  pl:SetPoint("TOPLEFT", 8, -28)
  win.moneyField = add(K.MoneyField(fi, {}))
  win.moneyField:SetPoint("TOPRIGHT", -8, -24)
  local ql = add(K.Text(fi, "hint", L.kit.qty))
  ql:SetPoint("TOPLEFT", 8, -56)
  win.qtyField = add(K.QtyField(fi, {}))
  win.qtyField:SetPoint("TOPRIGHT", -8, -52)

  fillNames(rows)
  win.queue:SetRows(rows)
  win.queue.onRowClick(rows[5])                       -- a selection, on the card
  return win
end
local built = K.BuildOnce(build)

function P.Open()
  if win then refresh() else win = built() end
  if win then win:Open() end                          -- a failed build said why once; /fmit kit tries again
end

function P.Toggle()
  if win and win:IsShown() then win:Close() else P.Open() end
end

ns.On("GET_ITEM_INFO_RECEIVED", function()
  if win and win:IsShown() then ns.safe(refresh) end
end)

FMITracker.kitPreview = function() return win end
