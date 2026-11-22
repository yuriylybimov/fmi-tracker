-- FMI Tracker: the texts the screens show (English), ns.L. Another language later overrides these keys.
-- A text with %d / %s is a format string; the Sell screen fills it in.
local _, ns = ...
local L = {}
ns.L = L

-- the FMI tab at the auction house (Sell/UI.lua): the side list, the item card, To sell | Lots, the action bar
L.tab = "FMI"
L.saveN = "Save (%d)"
L.loadPrices = "Load app prices"
L.pct = "%d%%"                   -- of the usual price
L.hours = "%d h"
L.post = "Post"
L.postAnyway = "Post anyway"
L.skip = "Skip"
L.toSell = "To sell (%d)"        -- the switch: the open rows of the view
L.lots = "Lots"
L.done = "Done"                  -- the label over the done rows
L.progress = "Posted %d / %d"
L.yours = "yours"
L.col = { item = "Item", qty = "Qty", price = "Price", pct = "% usual", get = "You get", info = "Info",
          avail = "Available", own = "Yours" }
L.side = { sellFrom = "Sell from", bags = "All bags", watch = "Watch", other = "Other",
           vendor = "Vendor pays more", hidden = "Hidden", posted = "Posted today" }
-- a side list row's tooltip
L.sideTip = { vendor = "The auction house pays less than a vendor after the cut and deposit." }
L.card = { price = "Price", qty = "Quantity", duration = "Duration", deposit = "Deposit", vendor = "Vendor",
           de = "Disenchant" }
-- the card's status word, a sentence each in its tooltip
L.status = { ready = "Ready to post", checking = "Checking prices...", waiting = "Waiting for the game",
             posted = "Posted", idle = "Idle", gone = "Not in bags", error = "No prices", stuck = "Not answering",
             noAnswer = "No answer for this item" }
L.tips = {
  ready = "The price is live: Post puts it up.",
  checking = "Searching the auction house for this item.",
  waiting = "The game shows its own confirmation: answer it first.",
  posted = "It is on the auction house now.",
  idle = "Nothing to post here.",
  gone = "It left your bags: skip it.",
  error = "The auction house gave no prices for it: skip it.",
  stuck = "The auction house stopped answering searches.",
  noAnswer = "The auction house answers, but not this search: skip it, or open it again later.",
  estimate = "Grey prices are from the last full scan or the app, until this item is searched.",
}
-- one sentence each, in the status word's tooltip
L.notes = {
  noData = "No Market Intelligence data: prices from the auction house only.",
  otherHouse = "App data is for another auction house: prices from the live auction house only.",
  oldFormat = "No usual price yet: update the app.",
}
-- INFO: why the row has its price, in plain words
-- (only what deserves attention: matching the lowest other lot, the plain case, has no text)
L.info = {
  undercut = "Undercutting", usual = "No competition: usual price",
  appUsual = "Usual price", own = "Your lot is the lowest", bait = "Looks like bait: next level",
  similar = "Priced from %d similar", vendor = "Vendor pays more", below = "%d%% below usual", posted = "Posted",
  skipped = "Skipped", gone = "Not in bags", noPrices = "No prices", setPrice = "Set a price", manual = "Your price",
  ownListed = "You have lots up", slow = "Sells slowly", stale = "Old app data", noAnswer = "No answer for this item",
}
-- why a button is disabled (its tooltip)
L.why = {
  checking = "This item's prices are being checked.",
  confirm = "Answer the game's dialog first.",
  error = "No live prices for it: skip it.",
  gone = "It is not in your bags any more: skip it.",
  price = "Set a price first: Edit.",
  none = "Nothing left to post here.",
  stuck = "The auction house is not answering.",
  noAnswer = "No answer for this item: skip it.",
  edit = "Only a card that is ready can be edited.",
  skip = "Nothing to skip.",
}
-- the empty states (instead of the card and the table)
L.empty = {
  stuckTitle = "The auction house is not answering",
  stuckText = "This card is searched again as soon as the game is ready. If nothing changes, log out and back in.",
  noneTitle = "Nothing in your bags sells on the auction house",
  noneText = "Bound, grey and quest items stay out.",
  restTitle = "Nothing left to sell here",
  restText = "The rest is under Vendor pays more or Hidden.",
  listTitle = "Nothing to sell from %s",
  where = "Where they are: %s.",
  nowhere = "None of them is on your characters.",
  bank = "bank %d", mail = "mail %d", account = "warband bank %d", char = "%s %d",
  showAll = "Show all bags",
  vendorTitle = "Nothing where a vendor pays more",
  vendorText = "Rows a vendor pays more for than the auction house come here.",
  hiddenTitle = "Nothing hidden",
  hiddenText = "Right-click a row to never sell it.",
  postedTitle = "Nothing posted today",
  postedText = "What you post comes here, from any window.",
}
-- a row's tooltip
L.rowTip = { never = "Right-click: never sell this", again = "Right-click: sell it again",
             open = "Click: show it on the card" }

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

-- /fmit book: the last auction house searches of the FMI tab (Sell/Book.lua), newest last; times relative to now
L.book = {
  title = "FMI Tracker: the last auction house searches, newest last. Tab: %s; the game ready now: %s.",
  waiting = "  Waiting for %s %s since %s.",
  none = "  No auction house search yet this session.",
  sent = "  %s sent: %s %s",
  answer = "  %s answer: %s %s, %d lots",
  timeout = "  %s no answer in 10 s: %s %s; the game ready: %s",
  cancel = "  %s cancelled (%s), searches: %d",
  unmatched = "  %s event that answers nothing: %s %s (waiting for: %s)",
  nothing = "nothing",
  ago = "-%ds",
  variant = " (level %d, suffix %d)",
  pet = " (pet %d)",
  commodity = "commodity",
  item = "item",
  yes = "yes",
  no = "no",
  states = { idle = "not opened", checking = "checking prices", ready = "ready", error = "a search failed",
             gone = "not in bags", confirm = "waiting for the game's dialog", done = "nothing left",
             closed = "closed", stuck = "the auction house is not answering" },
}

-- 8e: item tooltips (Tooltip.lua) in the TSM layout: one header "FMI · <source>" with the units listed and the age at the
-- right, rows under it (indented by the tooltip code); "over a recipe" the craft block with its own header
L.tip = {
  head = "FMI · %s",             -- %s: the source of the prices, or notSeen
  inGame = "in game",            -- the addon's own full scan or a live search
  app = "app",                   -- the app's data when it names no house (else its house, "Horde #113")
  notSeen = "not seen on the AH",
  listed = "%d listed",
  notListed = "not listed",      -- a variant the scan looked for and the app does not have
  sep = " · ",
  ago = { min = "%d min ago", h = "%d h ago", d = "%d d ago" },
  min = "Min buyout",
  real = "Real price",
  day = "24 h",
  demand = "Demand",
  perDay = "%s · ~%d/day",
  tier = { [3] = "sells fast", [2] = "sells steadily", [1] = "sells slowly", [0] = "not selling" },
  de = "Disenchant",
  deAbout = "~%s",
  deAtLeast = "at least %s",
  deOver = "(+%s vs lowest)",
  sale = "Your last sale (%s)",
  buy = "Your last buy (%s)",
  others = "Other suffixes (%d)",
  range = "%s – %s",
  craft = "FMI craft",
  reagents = "Reagents",
  sells = "Sells",
  sellsN = "Sells (%d per craft)",
  profit = "Profit after %d%% cut",
  noPrice = "No AH price",
  -- /fmit why: which step of the variant order answered
  why = { scan = "variant price: step 1, the in-game scan of this house (at most 24 h old)",
          app = "variant price: step 2, the app's data by its name",
          others = "variant price: step 3, other suffixes only (this one not listed)",
          none = "variant price: none of the three steps has it",
          bound = "bound: no auction house price, only disenchant and your last trades" },
}

-- key bindings (Bindings.xml)
L.bindHeader = "FMI Tracker"
L.bindPost = "FMI: Post"
L.bindSkip = "FMI: Skip"
