-- PriceHead: the UI kit's preview, /phkit (docs/ui-kit.md, "Preview"): the elements as on the approved mock-up of the
-- gold ledger. Not in the addon the players get, so its sample texts are here. Its character and sums are made up.
local _, ns = ...
local K = ns.Kit

local DAYS = { 655, 701, 688, 730, 774, 769, 812, 856, 840, 861, 902, 934, 921, 948, 977, 990, 1002, 968, 1015, 1048, 1071,
               1090, 1102, 1131, 1120, 1158, 1214, 1198, 1246, 1284 }

local function thousands(n) return (K.money(n * 10000):match("^(.-)g")) end

local function bars(count)
  local out = {}
  for i = #DAYS - count + 1, #DAYS do
    local d, diff = i + 24, DAYS[i] - (DAYS[i - 1] or DAYS[i])
    out[#out + 1] = { value = DAYS[i], text = thousands(DAYS[i]),
                      title = i == #DAYS and "Today" or d > 30 and (d - 30) .. " Dec" or d .. " Nov",
                      note = (diff < 0 and "\226\136\146" or "+") .. math.abs(diff) .. " that day",
                      color = diff < 0 and "minus" or "plus" }
  end
  return out
end

local get = K.BuildOnce(function(track)
  local win = track(K.Window(nil))
  win:SetPlace("Horde \194\183 WoW Forever")
  win:SetPrices("Prices 12 min ago", "fresh")
  win:SetGold(12843600)
  local nav = K.Nav(win.side)
  nav:SetItems({ { id = "gold", label = "Gold ledger" }, { id = "trades", label = "Trades and expenses" },
                 { id = "settings", label = "Settings", bottom = true } })
  nav:Select("gold")

  local page = win.page
  K.Label(page, 18, "white", "Gold ledger", "medium"):SetPoint("LEFT", page, "TOPLEFT", 0, -17)
  local period = K.Choice(page, { { id = 7, label = "7 days" }, { id = 30, label = "30 days" }, { id = 0, label = "All" } })
  period:SetPoint("TOPRIGHT", 0, -2)

  local sums = { { "Income", value = "1,018", coin = "gold", note = "Auction 861 \194\183 other 157" },
                 { "Expenses", value = "376", coin = "gold", note = "Purchases 291 \194\183 other 85" },
                 { "Items sold", value = "43", color = "white", note = "On the auction house" },
                 { "Best seller", value = "294", coin = "gold", note = "Black Lotus", quality = 2,
                   icon = "Interface\\Icons\\INV_Misc_Herb_BlackLotus" } }
  local wide = (page:GetWidth() - 36) / 4
  for i, s in ipairs(sums) do
    local c = K.Counter(page, s[1])
    c:SetWidth(wide)
    c:SetPoint("TOPLEFT", (i - 1) * (wide + 12), -46)
    c:Set(s)
  end

  local card = K.Card(page)
  card:SetPoint("TOPLEFT", 0, -146)
  card:SetPoint("BOTTOMRIGHT")
  K.Label(card, 13, "text", "Firae's gold"):SetPoint("LEFT", card, "TOPLEFT", 17, -22)
  local sum = K.Sum(card)
  sum:SetPoint("LEFT", card, "TOPLEFT", 17, -48)
  sum:Set("1,284")
  K.Label(card, 12, "plus", "+642 in 30 days"):SetPoint("LEFT", card, "TOPLEFT", 17, -73)
  local chart = K.Bars(card)
  chart:SetPoint("TOPLEFT", 17, -82)
  chart:SetPoint("BOTTOMRIGHT", -17, 11)
  win.chart = chart

  function period.onSelect(id)
    local n = id == 0 and 1 or id
    chart:SetData({ max = 1500, bars = bars(n), first = n > 1 and bars(n)[1].title, middle = n == 30 and "10 Dec", last = n > 1 and "Today",
                    message = n == 1 and "Your first day. Each day you play adds a bar.",
                    lines = { { value = 0, label = "0" }, { value = 500, label = "500" }, { value = 1000, label = "1,000" },
                              { value = 1500, label = "1,500" } } })
  end
  period:Select(30)
  period.onSelect(30)
  return win
end)
ns.KitPreview = get

SLASH_PHKIT1 = "/phkit"
SlashCmdList["PHKIT"] = function()
  local win = get()
  if win then win:Toggle() end
end
