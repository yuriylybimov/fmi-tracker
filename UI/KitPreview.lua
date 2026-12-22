-- PriceHead: the UI kit's preview window, /phkit (docs/ui-kit.md, "Preview"). Every element of UI/Kit.lua in
-- every state, on sample data built from real item ids, so the kit is judged in the game with the player's skin before
-- screens are built from it (through K.BuildOnce: a build that fails part-way keeps nothing, /phkit tries again).
-- It changes nothing outside this window: no saved data (but its position), no searches,
-- no posts. Built the first time it opens. Every visible text is in ns.L (L.kit); item names come from the game (an
-- item it has not loaded yet shows its id until GET_ITEM_INFO_RECEIVED).
--   left:        the side list (two sections, a selection)
--   middle:      one inset: To sell (N) | Listings (the switch: which table), then the table (icons, sorting, alternate
--                rows, the current row, the done rows last under "Done", enough rows to scroll; a click puts the row on
--                the card, hover shows a tooltip); the item card; the empty state
--   right:       buttons in every kind and state, the status words, money variants, the fields in edit mode
--   bottom:      the action bar: progress, Skip, Post (K.ActionBar; Post / Skip move the current row along)
-- The window is resizable (the grip at the bottom right); the middle takes the extra width, the table more rows.
local _, ns = ...
local K, L = ns.Kit, ns.L
local P = {}
ns.KitPreview = P

local LEFT_W, MID_MIN, RIGHT_W = 180, 540, 256
local RIGHT_H = 140 + 8 + 112 + 8 + 156 + 8 + 84                   -- the right column's insets
local W, H = 8 + LEFT_W + 8 + MID_MIN + 8 + RIGHT_W + 8, K.TOP + RIGHT_H + K.BOTTOM   -- the default is the smallest
local MID_X, MID_R = 8 + LEFT_W + 8, -(8 + RIGHT_W + 8)             -- the middle: from the side list to the right column
local TOP, BOTTOM = K.TOP, K.BOTTOM                                -- under the portrait; over the bottom bar
local LABEL_W = 56                                                 -- the fields' label column
-- the status words, their tone (plain words, a tooltip each; orange is for warnings only)
local STATUS = { { "ready", "on" }, { "checking", "on" }, { "waiting", "off" }, { "posted", "off" }, { "idle", "off" } }

-- id, quantity, price per unit, usual price (copper); the first two done, the third the current one
local SAMPLE = {
  { 2589, 20, 105, 120 }, { 2592, 20, 330, 300 }, { 4306, 20, 1245, 1300 }, { 2770, 20, 600, 640 },
  { 2771, 20, 1520, 1400 }, { 2840, 20, 805, 800 }, { 2841, 10, 2600, 2900 }, { 2318, 20, 450, 400 },
  { 2319, 20, 1210, 1100 }, { 10940, 20, 70, 95 }, { 10938, 5, 2850, 3000 }, { 10978, 3, 4000, 3800 },
  { 2447, 20, 25, 30 }, { 765, 20, 40, 35 }, { 4865, 1, 40, 40 }, { 2041, 1, 98000, 120000 },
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
  local word = ({ done = "posted", current = "ready" })[r.state] or "checking"
  c:SetStatus(L.kit[word], r.state == "done" and "off" or "on", L.kit.tips[word])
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

-- Post / Skip in the bottom bar: the current row is done, the next open one becomes current (sample only)
local function advance(win)
  local rows, nextCur, done = win.rows, nil, 0
  for _, r in ipairs(rows) do
    if r.state == "current" then r.state = "done" end
  end
  for _, r in ipairs(rows) do
    if r.state == "done" then done = done + 1 elseif not nextCur then nextCur = r end
  end
  if nextCur then nextCur.state = "current" end
  win.queue:SetRows(rows)
  win.bottom.progress:Set(done, #rows, L.kit.progress:format(done, #rows))
  win.switch.words[1].label:SetText(L.kit.toSell:format(#rows - done))
end

-- Builds into locals; the module's win is set only by Open, from a finished build (K.BuildOnce). Every inset is
-- anchored to the window's edges: the side list and the right column keep their width, the middle (the table)
-- takes what the window gains; the table shows more rows when taller.
local function build(track)
  local rows = sampleRows()
  local win = track(K.Window("kit", L.kit.title, W, H, { minWidth = W, minHeight = H, maxWidth = 1600, maxHeight = 1200 }))
  win.rows, win.parts = rows, {}
  local function add(x) win.parts[#win.parts + 1] = x; return x end
  add(win)
  local function column(y, h)                          -- an inset of the right column, y from the top
    local i = add(K.Inset(win))
    i:SetPoint("TOPRIGHT", -8, -y)
    i:SetSize(RIGHT_W, h)
    return i
  end
  local function heading(parent, text)
    local t = add(K.Text(parent, "header", text))
    t:SetPoint("TOPLEFT", 8, -8)
    return t
  end
  local open = 0
  for _, r in ipairs(rows) do if r.state ~= "done" then open = open + 1 end end

  -- the bottom bar across the window: progress, then Skip and Post (the layout every screen uses)
  win.bottom = add(K.ActionBar(win, { { kind = "secondary", label = L.kit.skip, width = 92, onClick = function() advance(win) end },
                                      { kind = "primary", label = L.kit.post, width = 92, onClick = function() advance(win) end } }))
  K.PlaceBar(win, win.bottom)                           -- inside the frame's edge, clear of the resize grip
  add(win.bottom.progress)
  add(win.bottom.buttons[1])
  add(win.bottom.buttons[2])
  win.bottom.progress:Set(#rows - open, #rows, L.kit.progress:format(#rows - open, #rows))

  -- left: the side list
  local side = add(K.Inset(win))
  side:SetPoint("TOPLEFT", 8, -TOP)
  side:SetPoint("BOTTOMLEFT", 8, BOTTOM)
  side:SetWidth(LEFT_W)
  win.side = add(K.SideList(side))
  win.side:SetPoint("TOPLEFT", 8, -8)
  win.side:SetPoint("BOTTOMRIGHT", -8, 8)
  win.side:SetItems({
    { section = L.kit.lists }, { id = "watch", name = L.kit.watch, count = #rows }, { id = "bags", name = L.kit.bags, count = 34 },
    { id = "bank", name = L.kit.bank, count = 8 }, { section = L.kit.gear }, { id = "gear", name = L.kit.gearBags, count = 5 },
  })
  win.side:Select("watch")

  -- middle: the switch over the table (and the lots behind it), the card, the empty state
  local tbl = add(K.Inset(win))
  tbl:SetPoint("TOPLEFT", MID_X, -TOP)
  tbl:SetPoint("BOTTOMRIGHT", MID_R, BOTTOM + 84 + 8 + 128 + 8)
  win.switch = add(K.Switch(tbl, { { id = "queue", label = L.kit.toSell:format(open) }, { id = "lots", label = L.kit.lots } }))
  win.switch:SetPoint("TOPLEFT", 8, -8)
  win.switch.onSelect = function(id)
    win.queue:SetShown(id == "queue")
    win.lots:SetShown(id == "lots")
  end
  win.queue = add(K.Table(tbl, {
    { key = "name", title = L.kit.colItem, icon = true, flex = true, width = 120 },
    { key = "qty", title = L.kit.colQty, align = "RIGHT", width = 32 },
    { key = "price", title = L.kit.colPrice, align = "RIGHT", money = true },
    { key = "pct", title = L.kit.colPct, align = "RIGHT", format = pct },
    { key = "net", title = L.kit.colGet, align = "RIGHT", money = true },          -- what you get: plain, unsigned
  }, 9, { doneLabel = L.kit.done }))
  win.queue:SetPoint("TOPLEFT", 8, -32)
  win.queue:SetPoint("BOTTOMRIGHT", -8, 8)
  win.lots = add(K.Table(tbl, {
    { key = "price", title = L.kit.colPrice, align = "RIGHT", money = true },
    { key = "avail", title = L.kit.colAvail, align = "RIGHT" },
    { key = "pct", title = L.kit.colPct, align = "RIGHT", format = pct },
    { key = "own", title = L.kit.colOwn, flex = true, width = 64 },
  }, 9))
  win.lots:SetPoint("TOPLEFT", 8, -32)
  win.lots:SetPoint("BOTTOMRIGHT", -8, 8)
  win.lots:Hide()
  win.queue.onRowClick = function(r)
    win.queue:Select(r)
    showCard(win, r)
  end
  win.queue.onRowEnter = function(r, widget)
    K.Tip(widget, r.name, { { L.kit.tipUsual, ns.coins(r.usual, true) }, L.kit.tipHint })
  end

  win.card = add(K.ItemCard(win, MID_MIN))
  win.card:SetPoint("BOTTOMLEFT", MID_X, BOTTOM + 84 + 8)
  win.card:SetPoint("BOTTOMRIGHT", MID_R, BOTTOM + 84 + 8)
  win.empty = add(K.EmptyState(win, L.kit.idle, L.kit.emptyTitle, L.kit.emptyText, L.kit.showAll,
                               function() win.side:Select("bags") end))
  win.empty:SetPoint("BOTTOMLEFT", MID_X, BOTTOM)
  win.empty:SetPoint("BOTTOMRIGHT", MID_R, BOTTOM)
  win.empty:SetHeight(84)

  -- right: buttons in every kind and state
  local y = TOP
  local bx = column(y, 140)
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

  -- the status words: plain words, each with its tooltip
  y = y + 140 + 8
  local st = column(y, 112)
  heading(st, L.kit.status)
  for i, w in ipairs(STATUS) do
    local s = add(K.Status(st, L.kit[w[1]], w[2], L.kit.tips[w[1]]))
    s:SetJustifyH("LEFT")
    s:SetPoint("TOPLEFT", 8, -24 - (i - 1) * 16)
  end

  -- money variants
  y = y + 112 + 8
  local mo = column(y, 156)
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

  -- fields in edit mode: a label column of its own, the boxes after it
  y = y + 156 + 8
  local fi = column(y, 84)
  heading(fi, L.kit.fields)
  win.fieldLabels = {}
  local function label(text, top)
    local l = add(K.Text(fi, "hint", text))
    l:SetPoint("TOPLEFT", 8, -top)
    l:SetWidth(LABEL_W)
    win.fieldLabels[#win.fieldLabels + 1] = l
  end
  label(L.kit.price, 28)
  win.moneyField = add(K.MoneyField(fi, {}))
  win.moneyField:SetPoint("TOPLEFT", 8 + LABEL_W + 8, -24)
  label(L.kit.qty, 56)
  win.qtyField = add(K.QtyField(fi, {}))
  win.qtyField:SetPoint("TOPLEFT", 8 + LABEL_W + 8, -52)

  fillNames(rows)
  win.queue:SetRows(rows)
  win.queue.onRowClick(rows[5])                       -- a selection, on the card
  return win
end
local built = K.BuildOnce(build)

function P.Open()
  if win then refresh() else win = built() end
  if win then win:Open() end                          -- a failed build said why once; /phkit tries again
end

function P.Toggle()
  if win and win:IsShown() then win:Close() else P.Open() end
end

ns.On("GET_ITEM_INFO_RECEIVED", function()
  if win and win:IsShown() then ns.safe(refresh) end
end)

PriceHead.kitPreview = function() return win end

SLASH_PRICEHEADKIT1 = "/phkit"
SlashCmdList["PRICEHEADKIT"] = function() ns.safe(P.Toggle) end
