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

-- key bindings (Bindings.xml)
L.bindHeader = "FMI Tracker"
L.bindPost = "FMI: Post"
L.bindSkip = "FMI: Skip"
