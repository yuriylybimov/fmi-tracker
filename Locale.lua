-- PriceHead: the texts the screens show (English), ns.L. Another language later overrides these keys.
-- A text with %d / %s is a format string; the screen fills it in.
local _, ns = ...
local L = {}
ns.L = L

L.pct = "%d%%"                   -- of the usual price (the kit preview)

-- the few words the UI kit's elements show themselves (UI/Kit.lua)
L.ui = {
  youGet = "You get",            -- the item card, over its larger money
  edit = "Edit",                 -- the item card's button
  max = "Max",                   -- beside the quantity box
  idle = "Idle",                 -- the empty state's status word when none is given
  progress = "%d / %d",          -- the progress bar's text when none is given
  stillFailing = "still failing: see the line above",   -- a screen's build failed again with the same error
}

-- the kit's preview window, /ph kit (UI/KitPreview.lua): sample texts only
L.kit = {
  title = "PriceHead: UI kit",
  toSell = "To sell (%d)",       -- the switch: the rows still to sell
  done = "Done",                 -- the label over the done rows
  lots = "Listings",
  lists = "Lists",
  watch = "Watchlist",
  bags = "All bags",
  bank = "Bank",
  gear = "Gear",
  gearBags = "Gear in bags",
  colItem = "Item",
  colQty = "Qty",
  colPrice = "Price",
  colPct = "% usual",
  colGet = "You get",
  colAvail = "Available",
  colOwn = "Yours",
  yours = "yours",
  buttons = "Buttons",
  status = "Status words",
  money = "Money",
  fields = "Fields",
  post = "Post",
  skip = "Skip",
  saveN = "Save (%d)",
  showAll = "Show all bags",
  whyPost = "Scan first: the prices are not live yet.",
  whyEdit = "Posted already: nothing to edit.",
  whyShow = "Every bag is shown already.",
  ready = "Ready to post",       -- status words: plain words, a tooltip each
  checking = "Checking prices...",
  waiting = "Waiting for the game",
  posted = "Posted",
  idle = "Idle",
  tips = {
    ready = "The price is live: Post puts it up.",
    checking = "Searching the auction house for this item.",
    waiting = "The game shows its own confirmation: answer it first.",
    posted = "It is on the auction house now.",
    idle = "Nothing is running.",
  },
  plain = "Plain",
  signed = "Profit",
  muted = "App price",
  price = "Price",
  qty = "Quantity",
  deposit = "Deposit",
  duration = "Duration",
  usual = "Usual",
  hours = "%d h",
  progress = "Posted %d / %d",
  emptyTitle = "Nothing to sell",
  emptyText = "None of your Watchlist items are in your bags.",
  tipUsual = "Usual price",
  tipHint = "Click: show it on the card.",
}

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
  vendor = "Vendor beats the AH",             -- 0.24.1: names what it beats (was "Vendor pays more")
  vendorBound = "Vendor beats disenchant",    -- a bound piece cannot be sold on the AH: the vendor is weighed against disenchanting
  withProfit = "%s (%s)",        -- the reagents' cost, then the profit of one craft in brackets
  noPrice = "No AH price for %s",
  list = ", ",                   -- between the names of reagents without a price
  -- /ph why: which step of the variant order answered
  why = { scan = "variant price: step 1, the in-game scan of this house (at most 24 h old)",
          app = "variant price: step 2, the app's data or PriceHead Data",
          others = "variant price: step 3, any suffix only (this one not listed)",
          none = "variant price: none of the three steps has it",
          bound = "bound: the price for reference, no Sells line (it cannot be sold)" },
}

-- /ph and /ph help (0.19.3, owner 9 Dec 2026). /ph: the state in three lines (a fourth when a switch is away from its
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
  dataNoHouse = "PriceHead Data has no prices for your auction house yet",
  scanReady = "full scan: ready",
  scanIn = "next full scan in %d min",
  helpHint = "/ph help: all commands and settings.",
  changed = "Changed: %s.",
  tooltip = "PH lines in tooltips off (/ph tooltip on)",
  scan = "full scan off (/ph scan on)",
  scanmsg = "scan chat line off (/ph scanmsg on)",
  autosync = "autosync on (/ph autosync off)",
  reminder = "save reminder: %s (/ph reminder off)",
}
L.help = {
  title = "commands:",
  saving = " Saving",
  tooltips = " Tooltips",
  ah = " Auction house",
  save = "  /ph save: write what was recorded and load the app's prices (reloads the UI). The game also writes it at logout.",
  reminder = "  /ph reminder button|popup|off: a reminder to save after the mailbox or a merchant (now: %s).",
  autosync = "  /ph autosync on|off: reload by itself after the mailbox, a merchant or the AH (now: %s).",
  tooltip = "  /ph tooltip on|off: the PH lines in item tooltips (now: %s).",
  why = "  /ph why [itemId]: why an item has no PH lines.",
  scan = "  /ph scan on|off: the full scan when the auction house opens (now: %s).",
  scanmsg = "  /ph scanmsg on|off: the chat line when a scan is read (now: %s).",
  status = " /ph status: the details and the last entries (for a bug report).",
  on = "on",
  off = "off",
}
