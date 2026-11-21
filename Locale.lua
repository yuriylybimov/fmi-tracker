-- FMI Tracker: the texts the screens show (English), ns.L. Another language later overrides these keys.
-- A text with %d / %s is a format string; the Sell screen fills it in. Marks may be texture or colour codes.
local _, ns = ...
local L = {}
ns.L = L

-- the Sell from Watch tab at the auction house (Sell/UI.lua)
L.tab = "FMI"
L.title = "Sell from Watch"
L.bags = "Bags: %d of %d Watch items"
L.scan = "Scan"
L.scanning = "Scan %d / %d"
L.position = "%d/%d"
L.qty = "×%d"
L.markOk = "|TInterface\\RaidFrame\\ReadyCheck-Ready:0|t"
L.markWarn = "|cffffd100!|r"
L.markFail = "|cffff6060!|r"
L.markPosted = "posted"
L.markSkipped = "skipped"
L.markGone = "gone"
L.sep = " · "
L.usual = "Usual %s"
L.vendor = "Vendor %s"
L.sells = "sells ~%d h"
L.auctionNow = "Auction now"
L.level = "%s ×%d"
L.you = "(you)"
L.noLots = "No lots on the auction house now."
L.postQty = "Post"
L.at = "at"
L.forHours = "for"
L.hours = "%d h"
L.deposit = "deposit %s"
L.youGet = "you get %s"
L.youLose = "you lose %s"
L.post = "Post"
L.postAnyway = "Post anyway"
L.skip = "Skip"

-- one sentence each
L.noData = "No Market Intelligence data: start the app, then /reload."
L.watchEmpty = "Your Watch list is empty: add items in the app."
L.noneInBags = "None of your Watch items are in your bags."
L.stuck = "The auction house is not answering. Log out and back in, then scan again."
L.otherHouse = "App data is for another auction house: prices from the live auction house only."
L.refreshing = "Checking the price again..."
L.confirm = "Confirm the post in the game's dialog, or skip it."
L.gone = "These items are no longer in your bags: skip them."
L.failed = "The auction house gave no prices for this item: skip it."
L.noPrice = "No price to propose: type one."
L.oldFormat = "No usual price yet: update the app."
L.summary = "Done: %d posted, %s (deposits %s), %d skipped."   -- the second is youGet or youLose

-- the warnings of a card (Sell/Price.lua codes), the most important one shown, the rest behind "i"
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
