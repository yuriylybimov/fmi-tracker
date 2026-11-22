-- FMI Tracker: the texts the screens show (English), ns.L. Another language later overrides these keys.
-- A text with %d / %s is a format string; the Sell screen fills it in.
local _, ns = ...
local L = {}
ns.L = L

-- the Sell from Watch tab at the auction house (Sell/UI.lua): a post list
L.tab = "FMI"
L.scan = "Scan"
L.scanning = "Scan %d / %d"
L.saveN = "Save (%d)"
L.loadPrices = "Load app prices"
L.qty = "×%d"
L.approx = "~%s"                 -- the app's price, before the scan
L.pct = "%d%%"                   -- of the usual price
L.setPrice = "set a price"
L.youGet = "you get %s"
L.youLose = "you lose %s"
L.post = "Post"
L.postAnyway = "Post anyway"
L.skip = "Skip"
L.state = {                      -- a row's state, instead of what you get
  posted = "posted",
  skipped = "skipped",
  gone = "not in bags",
  error = "no prices",
  confirm = "confirm in the dialog",
  refreshing = "checking...",
}
-- the lots of the selected row, under the list
L.colPrice = "Price"
L.colAvail = "Available"
L.colPct = "% usual"
L.yours = "yours"
L.noLots = "No lots on the auction house now."
L.waitConfirm = "Waiting for the game's confirmation."

-- one sentence each
L.noData = "No Market Intelligence data: start the app, then /reload."
L.watchEmpty = "Your Watch list is empty: add items in the app."
L.noneInBags = "None of your Watch items are in your bags."
L.stuck = "The auction house is not answering. Log out and back in, then scan again."
L.otherHouse = "App data is for another auction house: prices from the live auction house only."
L.oldFormat = "No usual price yet: update the app."
L.summary = "Done: %d posted, %s (deposits %s), %d skipped."   -- the second is youGet or youLose

-- the warnings of a row (Sell/Price.lua codes), all in the tooltip of its "!"
L.warn = {
  vendor = "A vendor pays more: %s against %s here.",
  below_min = "Below your minimum (%s).",
  cheap = "%d%% below the usual price (%s): you could wait.",
  bait = "The lowest lot (%s) looks like bait: priced from the next level (%s).",
  slow = "It sells in about %d h, longer than the longest duration (%d h): the deposit is at risk.",
  high = "%s× the usual price (%s): it may come back unsold.",
  own = "You already have %d listed at %s.",
  stale = "App data is %d h old.",
}

-- the few words the UI kit's elements show themselves (UI/Kit.lua)
L.ui = {
  youGet = "You get",            -- the item card, over its larger money
  edit = "Edit",                 -- the item card's button
  max = "Max",                   -- beside the quantity box
  idle = "Idle",                 -- the empty state's status word when none is given
  progress = "%d / %d",          -- the progress bar's text when none is given
  stillFailing = "still failing: see the line above",   -- a screen's build failed again with the same error
}

-- the kit's preview window, /fmit kit (UI/KitPreview.lua): sample texts only
L.kit = {
  title = "FMI Tracker: UI kit",
  toSell = "To sell (%d)",       -- the switch: the rows still to sell
  done = "Done",                 -- the label over the done rows
  lots = "Lots",
  lists = "Lists",
  watch = "Watch",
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
  emptyText = "None of your Watch items are in your bags.",
  tipUsual = "Usual price",
  tipHint = "Click: show it on the card.",
}

-- key bindings (Bindings.xml)
L.bindHeader = "FMI Tracker"
L.bindPost = "FMI: Post"
L.bindSkip = "FMI: Skip"
