-- PriceHead: the page "Trades and expenses" (0.32.0): the rows of ns.Book, newest first. A sale is what is left after the
-- auction house's cut, so that these sums and the Gold ledger say the same.
local _, ns = ...
local K = ns.Kit
local L = ns.L.trades

-- what each kind is called, its filter; an expense has no item, so a name and an icon of the game
local KIND = {
  as = { L.sale, "sales" }, vs = { L.vendor, "sales" },
  ab = { L.purchase, "purchases" }, vb = { L.purchase, "purchases" }, cb = { L.purchase, "purchases" },
  rp = { L.expense, "expenses", L.repairs, "Trade_BlackSmithing" }, tx = { L.expense, "expenses", L.flight, "Ability_Hunter_EagleEye" },
  tr = { L.expense, "expenses", L.trainer, "INV_Misc_Book_09" }, tp = { L.expense, "expenses", L.professions, "INV_Misc_Book_11" },
}

local function nameOf(r)
  if KIND[r.kind][3] then return KIND[r.kind][3] end
  if r.name and r.name ~= "" then return r.name end
  local known = r.id and ns.itemName(r.id) or ""
  return known ~= "" and known or r.id and "#" .. r.id or L.unknown
end

-- "20 min ago", "3 h ago", "Yesterday", "4 days ago", "12 Nov": days are the calendar's, a late evening is still "2 h ago"
local function when(ts)
  local passed, today = ns.now() - ts, ns.Gold.day(ns.now())
  if passed < 3600 then return ns.Tooltip.agoText(ts) end
  local d, t = date("*t", ts), date("*t", ns.now())
  local days = math.floor((time({ year = t.year, month = t.month, day = t.day, hour = 12 }) - time({ year = d.year, month = d.month, day = d.day, hour = 12 })) / 86400 + 0.5)
  if days == 0 or passed < 43200 then return ns.Tooltip.agoText(ts) end
  if days == 1 then return L.yesterday end
  return days <= 30 and L.daysAgo:format(days) or ns.GoldPage.dayText(ns.Gold.day(ts), today)
end

local function cells(r)
  local kind = KIND[r.kind]
  local icon, quality
  if kind[4] then icon, quality = "Interface\\Icons\\" .. kind[4], 1 else icon, quality = ns.Window.itemLook(r.id) end
  return { icon = icon, quality = quality, tip = not kind[3] and r.id ~= nil, nameOf(r), kind[1], not kind[3] and K.count(r.qty) or nil, r.each and K.money(r.each, true) or nil,
           { K.money(r.total, true), r.total < 0 and "minus" or "white" }, when(r.ts) }
end

local spec = {
  title = L.title, about = L.about, hint = L.hint, nothing = L.nothing, empty = L.empty, sort = "when", sorted = true,
  filters = { { id = "all", label = L.all }, { id = "sales", label = L.sales }, { id = "purchases", label = L.purchases },
              { id = "expenses", label = L.expenses } },
  columns = {
    { id = "item", label = L.item, share = 0.36, first = "up", by = function(r) return ns.ListPage.fold(nameOf(r)) end },
    { id = "what", label = L.what, share = 0.14, first = "up", color = "soft", by = function(r) return KIND[r.kind][1] end },
    { id = "qty", label = L.qty, share = 0.09, right = true, money = true, by = function(r) return not KIND[r.kind][3] and r.qty or nil end },
    { id = "each", label = L.each, share = 0.14, right = true, money = true, by = function(r) return r.each end },
    { id = "total", label = L.total, share = 0.14, right = true, money = true, color = "white", by = function(r) return r.total end },
    { id = "when", label = L.when, share = 0.13, right = true, color = "soft", turned = true, by = function(r) return r.ts end },
  },
  rows = function() return ns.Book.rows() end,
  is = function(r, filter) return filter == "all" or KIND[r.kind][2] == filter end,
  name = nameOf, cells = cells,
  tip = function(r) return not KIND[r.kind][3] and r.id and { id = r.id } or nil end,
}
function spec.foot(list)
  local sum = 0
  for _, r in ipairs(list) do sum = sum + r.total end
  return #list == 1 and L.one or L.many:format(K.count(#list)), #list > 0 and L.shown or nil,
         #list > 0 and (sum > 0 and "+" or "") .. K.money(sum, true, true) or nil, sum > 0 and "plus" or sum < 0 and "minus" or "white"
end

ns.TradesPage = { spec = spec, when = when }
ns.Window.add({ key = "trades", label = L.title, build = function(page) return ns.ListPage.build(page, spec) end })
