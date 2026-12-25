-- PriceHead: the texts the screens show (English), ns.L. Another language later overrides these keys.
-- A text with %d / %s is a format string; the screen fills it in.
local _, ns = ...
local L = {}
ns.L = L

-- 0.15.0 (PriceHead, owner 7.12): item tooltips (Tooltip.lua) in flat lines, every line "PH <what>" (mark); the age of
-- the data in the price line's brackets ("Price (28m)"); over a recipe one "PH Craft cost" line
L.tip = {
  mark = "PH %s",                -- every line
  meta = "%s (%s)",              -- a label and what its brackets say
  ago = { min = "%d min ago", h = "%d h ago", d = "%d d ago" },   -- owner, 7.12: "48 min ago" reads at once
  price = "Price",
  anyVersion = "Any version",     -- 0.28.1: the same on Retail: a piece whose own item level and suffix are not on the AH or
                                  -- not known, or a battle pet of another level or quality
  anySuffix = "Any suffix",      -- 0.22.0 (owner, 15.12; was "Similar"): the range of a suffix item's suffixes
  lastPrice = "Last price",      -- 0.31.0 (owner, 23.12): this suffix or level is not on the AH now, but was within a day
  notSeen = "Not seen on the AH",
  range = "%s – %s",
  sells = "Sells",
  perDay = "%s+/day",          -- "+": at least (the game's font may lack "≥")
  perWeek = "%s+/week",
  listed = "%s · %s listed",     -- 0.21.0: "42+/day · 214 listed"
  de = "Expected Disenchant Value",   -- owner, 7.12
  dePart = "   %s",              -- Shift over one piece: a result of disenchanting it, indented under the value
  dePartPriced = "%sx %s  %s",  -- like Disenchantry: how many, chance, the price of one ("1–2x 75%  6s 64c"; no "@")
  dePartValue = "%sx %s",
  pctWhole = "%d%%",
  pctTenth = "%.1f%%",
  qtyRange = "%d–%d",
  times = "%s %s",               -- Shift over a stack: "Price ×20"
  count = "×%d",
  deAbout = "~%s",
  deAtLeast = "%s+",           -- only part of the outcomes is known
  sold = "You sold",
  bought = "You bought",
  craftCost = "Craft cost",
  craftProfit = "AH profit",     -- 0.30.2: the second line there: selling the result, after the AH cut
  craftWindow = "%s: %s",        -- 0.30.0: the same in the profession window, without "PH"
  vendor = "Vendor beats the AH",             -- 0.24.1: names what it beats (was "Vendor pays more")
  vendorBound = "Vendor beats disenchant",    -- a bound piece cannot be sold on the AH: the vendor is weighed against disenchanting
  withProfit = "%s (%s)",        -- the reagents' cost, then the profit of one craft in brackets
  noPrice = "No AH price for %s",
  list = ", ",                   -- between the names of reagents without a price
  -- /ph why: which step of the variant order answered
  why = { scan = "variant price: step 1, the in-game scan of this house (at most 24 h old)",
          app = "variant price: step 2, the app's data or PriceHead Data",
          last = "variant price: step 3, its last price (not listed now, listed within a day before)",
          others = "variant price: step 4, any suffix only (this one not listed)",
          none = "variant price: none of the four steps has it",
          bound = "bound: the price for reference, no Sells line (it cannot be sold)" },
}

-- 0.32.0: the price of loot after the game's own chat line: " · 3g 28s auction", the sum in the window's gold, the rest in its
-- grey; "x1" after the dot when the game wrote no number (Kit.lua, "gold" and "muted"): white would run into the white name of a common item
L.loot = { tail = " |cff949494·%s|r |cffeda94b%s|r |cff949494%s|r", gold = "%sg", silver = "%ds", copper = "%dc", atLeast = "%s+", one = " x1",
           auction = "auction", vendor = "vendor", disenchant = "disenchant" }

-- 0.32.0: the window's header
L.window = { who = "%s · %s", resize = "Drag to resize, double-click to reset", prices = "Prices %s", noPrices = "No prices yet" }

-- 0.32.0: the window's page "Gold Ledger"
L.gold = {
  title = "Gold Ledger", about = "What this character earned and spent.", days = "%dD", all = "All", whose = "%s's gold", gold = "Gold",
  byDay = { income = "Income by day", expenses = "Expenses by day" }, byWeek = { income = "Income by week", expenses = "Expenses by week" },
  nothing = { income = "No sales", expenses = "No expenses" }, never = "Your first sale or expense shows here",
  noneIn = { income = "No sales in %d days", expenses = "No purchases or payments in %d days" }, noneYet = { income = "No sales yet", expenses = "No purchases or payments yet" },
  above = { income = "Income above: %s", expenses = "Expenses above: %s" },       -- why it is not the sum of the bars: "+12g other"
  waits = "%s still in the mailbox", came = "%s from earlier sales", back = "%s deposits back", paid = "%s auction deposits", rest = "%s other",
  aDay = "%s a day", part = "%s %s", otherSince = "Other since %s",
  months = { "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec" },
  day = "%d %s", today = "Today", weekTo = "Week to %s", thatDay = "that day", thatWeek = "that week", same = "No change",
  income = "Income", expenses = "Expenses", sold = "Items sold", best = "Best seller",
  parts = "%s %s · %s %s",       -- "Auction 861 · other 157"
  auction = "Auction", vendor = "Vendor", purchases = "Purchases", repairs = "Repairs", flights = "Flights", trainers = "Trainers", postage = "Postage",
  other = "other", onlyOther = "Other",
  noIncome = "Nothing earned", noExpenses = "Nothing spent",
  onAuction = "On the auction house", noSales = "No auction sales yet", firstSale = "Your first sale shows here",
  noSalesIn = "No auction sales in %d days",
  inDays = "in %d days", since = "since %s", noChange = "No change %s",
  movedIn = "%s from your other characters", movedOut = "%s to your other characters",
  mailWaits = "%s from your sales is still in the mailbox",
  mail = "Some sale gold may still be in the mailbox",
  unread = "The game has not told your gold yet",
}

-- 0.32.0: the window's page "Trades & Expenses"
L.trades = {
  title = "Trades & Expenses", about = "Every sale, purchase, payment and transfer of this character.", hint = "Find an item",
  nothing = "Nothing found", empty = "No trades yet. Your sales, purchases and payments show here.",
  all = "All", sales = "Sales", purchases = "Purchases", expenses = "Expenses",
  item = "Item", what = "What", qty = "Qty", each = "Each", total = "Total", when = "When",
  sale = "Sale", vendor = "Vendor", purchase = "Purchase", expense = "Expense",
  repairs = "Repairs", flight = "Flight", trainer = "Trainer", professions = "Profession trainer", unknown = "Unknown item",
  transfer = "Transfer", to = "To %s", from = "From %s", warband = "Warband bank",
  one = "1 record", many = "%s records", shown = "Shown here", shownMoves = "Transfers not counted. Shown here", movesOnly = "Transfers not counted", yesterday = "Yesterday", daysAgo = "%d days ago",
}

-- 0.32.0: the window's page "Inventory"
L.inventory = {
  title = "Inventory", hint = "Find an item",
  nothing = "Nothing found", empty = "Nothing in your bags to sell",
  all = "All", auction = "Auction", vendor = "Vendor", disenchant = "Disenchant",
  bags = "Bags", bank = "Bank", account = "Warband", soulbound = "soulbound", warbound = "warbound",
  item = "Item", pays = "Pays most", have = "Have", each = "Each", get = "You get for all", sells = "Sells a day",
  count = "%s × %s = %s", countCut = "%s × %s − 5%% = %s",
  one = "1 item you can sell", many = "%s items you can sell", without = ", %s without a price", sum = "If you sell it all",
  oneShown = "1 item", manyShown = "%s items", shown = "Shown here",
  bankSeen = "Bank seen %s", accountSeen = "Warband bank seen %s",
  bankUnseen = "Open your bank once to see it here", accountUnseen = "Open your Warband bank once to see it here",
  bankEmpty = "Your bank is empty", accountEmpty = "Your Warband bank is empty", accountNone = "You have no Warband bank tabs yet",
  bankNothing = "Nothing in your bank to sell", accountNothing = "Nothing in your Warband bank to sell",
}

-- 0.32.0: the window's page "Settings"
L.settings = {
  title = "Settings", about = "What PriceHead shows in the game.", reset = "Reset to defaults",
  chat = "Loot price in chat", chatAbout = "The highest of these is added to the game's own loot line",
  auction = "Auction price, before the 5% cut", vendor = "Vendor price", disenchant = "Disenchant value",
  quality = "Item quality", qualities = { "All", "Common+", "Uncommon+", "Rare+" }, least = "Worth at least",
  tip = "Item tooltip", tipAbout = "The price is always there, add what you need",
  sells = "Sales a day and how many are listed", craftCost = "Craft cost", trade = "Your last trade",
  craft = "Profession window", craftAbout = "Craft cost and profit under the reagents",
  scan = "Auction house scan", scanAbout = "Reads fresh prices when you open the auction house", scanSays = "Say in chat when it is done",
  see = "What you will see", seeChat = "Chat", loot = "You receive loot: %s", lootMany = "You receive loot: %sx%d",
  binds = "Binds when equipped", waist = "Waist", mail = "Mail",
}

-- /ph status and /ph help (0.19.3, owner 9 Dec 2026; /ph itself opens the window since 0.32.0). The state in three lines (a fourth when a switch is away from its
-- default); /ph help: every command by what it does, "%s" is the switch as it is now.
L.state = {
  unsaved = "%d new since the last save. /ph save writes them (reloads the UI).",
  nothing = "Nothing new to save.",
  app = "App data: %s %s, %d items, prices %s",
  appOld = "App data: %s %s, prices %s: start the app, then /reload",
  noApp = "No prices yet: install the addon PriceHead Data, or start the PriceHead app and /reload",
  data = "PriceHead Data: %s %s, prices %s",
  dataOld = ": update PriceHead Data",
  dataOtherGame = "this PriceHead Data is for the other game: install the file for this one",
  appAway = "App data is of %s %s, not of this character's auction house",
  appGoods = ": only the goods sold region-wide have prices",
  dataNoHouse = "PriceHead Data has no prices for your auction house yet",
  dataScan = ": open the auction house, PriceHead scans it",
  scanReady = "full scan: ready",
  scanIn = "next full scan in %d min",
  lastError = "Last error (%s, %d times, %s): %s",
  -- what /ph status says
  prices = "Prices: %s %s, %s",
  pricesOld = "Prices: %s %s, %s. Start the PriceHead app, then /reload",
  scanned = "Auction house scan: %s", notScanned = "Auction house scan: not yet. Open the auction house",
  scanOff = "Auction house scan: off. /ph scan on turns it on",
  recorded = "Recorded for %s: %s sales, purchases and payments", recordedOne = "Recorded for %s: 1 sale, purchase or payment",
  noError = "No errors", error = "There was an error %s. /ph debug shows it",
  helpHint = "/ph help: all commands and settings.",
  changed = "Changed: %s.",
  loot = "loot prices in chat off (/ph loot on)",
  tooltip = "PH lines in tooltips off (/ph tooltip on)",
  craft = "craft cost in the profession window off (/ph craft on)",
  scan = "full scan off (/ph scan on)",
  scanmsg = "scan chat line off (/ph scanmsg on)",
  autosync = "autosync on (/ph autosync off)",
  reminder = "save reminder: %s (/ph reminder off)",
}
L.help = {
  title = "commands:",
  saving = " Saving",
  tooltips = " Tooltips and the profession window",
  ah = " Auction house",
  save = "  /ph save: write what was recorded and load the app's prices (reloads the UI). The game also writes it at logout.",
  reminder = "  /ph reminder button|off: a save button in the mailbox, merchant and AH windows (now: %s).",
  autosync = "  /ph autosync on|off: reload by itself after the mailbox, a merchant or the AH (now: %s).",
  tooltip = "  /ph tooltip on|off: the PH lines in item tooltips (now: %s).",
  craft = "  /ph craft on|off: Craft cost and AH profit in the profession window (now: %s).",
  loot = "  /ph loot on|off: what your loot is worth, after its chat line (now: %s).",
  why = "  /ph why [itemId]: why an item has no PH lines.",
  scan = "  /ph scan on|off: the full scan when the auction house opens (now: %s).",
  scanmsg = "  /ph scanmsg on|off: the chat line when a scan is read (now: %s).",
  window = " /ph: open or close the PriceHead window.",
  status = " /ph status: how old the prices are, the last scan, how much is recorded.",
  debug = " /ph debug: the details for a bug report.",
  on = "on",
  off = "off",
}
