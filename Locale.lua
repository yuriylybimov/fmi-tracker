-- FMI Tracker: the texts the screens show (English), ns.L. Another language later overrides these keys.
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
