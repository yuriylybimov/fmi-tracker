# Changelog

## Unreleased
- **The auction house scan says when it can run again.** The game allows one full scan in 15 minutes. Open the auction
  house sooner and PriceHead says how many minutes are left; when they are over it says so, wherever you are, and with
  the auction house still open it starts the scan itself. `/ph scanmsg off` turns these lines off with the others.
- **`/ph` opens a window.** Its first page, Gold Ledger, shows what this character earned and spent in 7 days, 30 days or
  since the log began, the items sold and the best seller. The chart shows your income by day (auction house after its cut,
  and vendors) or your expenses (purchases, repairs, flights, training); the mouse over a day says what it is made of. When the
  number of the chart is not the one above, a line says why: gold still in the mailbox, deposits, other gold. Your gold by day
  has a chart too, after a week of it is recorded. Drag the window by its header, Escape closes it. The corner at the bottom
  right makes the whole window larger or smaller, for all your characters; a double-click brings the usual size back. It
  always opens in the middle, on this page, with nothing searched.
- **`/ph status` is short now**: the version, how old the prices are, the last auction house scan, how much is recorded and
  whether there was an error. What it used to print, with the last lines of the log, is in `/ph debug`.
- **App prices are called old after 3 hours**, not after one.
- **What you sell to a vendor and buy back is no longer counted** as a sale and a purchase. The log itself is not changed.
- **Trades & Expenses** lists every sale, purchase and payment of this character, with a search, filters and sorting. A
  search goes by the beginning of words, in any order. An item shows the game's own tooltip. A sale is what is left after the auction house's cut.
- **Inventory** shows what you have and where it brings the most: the auction house after its 5% cut, the vendor, or
  disenchanting, when this character has Enchanting and the value is known. Bags, Bank and on Retail Warband are tabs, each
  with what all of it brings. A closed bank is shown as it was when you last opened it, with the time; open your bank once
  after this update. The mouse over a sum shows how it came. Suffixes, item levels and ranks have rows of their own. A bound
  piece that a vendor buys says "soulbound" or "warbound"; what nobody buys is not listed. What you could sell but has no
  known price stays, without a sum.
- **Gold you send to your own characters is no longer an expense, and gold they send you is no income**: mail, cash on delivery
  and on Retail the Warband bank. It counts from this version on, for characters that have been in the game with the addon.
  Each has a grey row in Trades & Expenses with its postage; the sum under the list counts only the postage.
- **A character is recorded only under its whole name.** If the game has not given the surname (on Retail the realm) at login,
  the addon waits for it, so the same character cannot appear twice.
- **Postage is an expense**, for every mail you send. Sums in the window show silver next to gold up to 1,000g; on Retail the
  window shows no copper, as the game does.
- **Settings** has a switch for each thing PriceHead shows in the chat, the item tooltip, the profession window and the
  auction house, and an example of what you will see. A change works at once.
- **PH Price always means the same thing**: what a unit really sells for, at 15% of the units on sale. After a search it
  used to become the single cheapest lot. A search whose rows are all loaded now gives the same price as the scan. When only
  the cheapest lot is known, the price and age of the scan or the app stay, unless even the cheapest lot costs more. The
  tooltip, the chat and the craft cost take the price from one place, and gear in the bags follows the same rule.
- **The chat says what your loot is worth**: "You receive loot: [Wildvine]x2. · 3g 28s auction". It is the most the whole
  stack brings: the auction house (weighed after its 5% cut), the vendor, or disenchanting where its data is known and the character has Enchanting. The
  game's own line stays as it was; where it has no number, the price begins with "x1". What a box or a quest gives you ("You receive item") has its price too; what you take from
  the mailbox, a vendor, a trade or the auction house does not. `/ph loot off` turns it off. **Restart the game after this update**: `/reload` does not
  load new files.
- **Gold taken from the mail is saved at once.** Until now the saved amount waited for a change in the bags, so the app
  could show less gold than the character had.
- **Mails that old versions wrote twice (before 0.28.2) are counted once** in the window. The log itself is not changed.
- `/ph debug` shows the last entries whole: the chat took parts of them for its own codes.

## 0.31.3 (24 Dec 2026)
- **The addon now remembers how much gold each character had on every day you played.** Until now it kept only the latest
  amount. A gold chart in the game will be built on it. Days before this version cannot be restored: the record starts
  with the last amount already saved. **Restart the game after this update**: `/reload` does not load a new file.

## 0.31.2 (23 Dec 2026)
- **The log now says how much gold of your sales still lies in the mailbox**, and when it was seen. The app can then tell
  a sale you have not collected from money that is gone. The `mb` line of a closed mailbox carries it; it counts only
  sales already logged, and says when it is not sure (the mails have not come yet, a click is not answered).
- **Closing the mailbox is noticed again.** The game stopped sending the event the addon waited for, so the line that
  says whether every mail was shown (0.25.0) was never written, and `/ph autosync on` did nothing after the
  mailbox. (Whether the game lets autosync reload on its own is not checked yet.)
- **No window asks you to save any more.** The plate "N new entries not saved for the app yet" and `/ph reminder popup` are
  gone, also for those who had it on. Everything is saved when you log out or `/reload`; `/ph save` saves at once.
- A sale is no longer logged twice when you take its gold and `/reload` before the server answers.
- **Two sales of the same item at two prices are no longer logged a third time** when you take their gold one after the
  other. For a moment such a mail is empty, and the second passed for the first.

## 0.31.1 (23 Dec 2026)
- **AH profit in the profession window is now for the quality you would make.** It took the lowest quality of the result, so
  the window said +80g where the tooltip said +199g. It follows the reagents you put in and concentration, and changes
  when they do. A potion's better quality, which is another item, has its own price.
- Craft cost counts the reagents put into the recipe at their own prices, optional ones too. What you have
  not put in is still counted at the cheapest rank.

## 0.31.0 (23 Dec 2026)
- **A piece that is not on the auction house now shows its own last price** (owner: a cape "of the Bear" showed "Any suffix 1g 04s – 5g 21s"
  although that very suffix was listed that morning): `PH Last price (6 h ago)   1g 04s 94c`, for a random suffix on WoW Forever and
  an item level and suffix on Retail that was listed within a day before the prices. Shift adds the range of the others. After
  a day it is **PH Any suffix** / **PH Any version** as before.
- Why a day: over 9 days on two Forever houses, when a suffix came back its own last price was within 1.5x of the new one in
  63-66 % of the cases and the cheapest other suffix in 47-53 %; after three days the others are as good. These are asks, not sales.
- It needs the prices of app v1324 (`gone` in docs/FORMAT.md). Nothing else is weighed against that price.

## 0.30.4 (23 Dec 2026)
- `/ph craft off` hides Craft cost and AH profit in the profession window, `/ph craft on` brings them back. The choice is
  kept. `/ph tooltip off` is now only about the tooltips.

## 0.30.3 (23 Dec 2026)
- Craft cost and AH profit in the profession window take the font and size of the reagents' names from the window itself.

## 0.30.2 (23 Dec 2026)
- The profession window has two lines: **Craft cost**, and under it **AH profit**, what selling the result on the auction
  house leaves after the cut and the reagents: green for a gain, red for a loss. No second line while the result has no price.

## 0.30.1 (23 Dec 2026)
- The craft cost in the profession window is as large as the names of the reagents.

## 0.30.0 (23 Dec 2026)
- **The profession window shows the craft cost under the reagents:** "Craft cost: 11g 83s 03c (-4g 70s 54c)", what all
  the reagents cost on your auction house and, in brackets, the profit of selling the result after the cut. It is the sum of one craft, as the reagents above it; the tooltip of an
  item made several at once stays per item. The same on WoW
  Forever and Retail. A reagent without a price is named instead of a sum with a part missing. With Auctionator on, the line
  stands under its own. `/ph tooltip off` hides it with the tooltip lines.
- Over a recipe's result: Lumber and Sparks no longer hide the cost there either, and Retail gear gets a profit only
  from the price of its own item level.

## 0.29.2 (22 Dec 2026)
- Retail 12.1.7 (interface 120107): the game no longer calls PriceHead out of date.
- 12.2.0 (120200) is named ahead of its release, so the addon stays on when the patch comes. Not tried on the test server.

## 0.29.1 (22 Dec 2026)
- A character whose auction house is not in PriceHead Data (another region, a server type without prices yet) now gets
  "PH Craft cost" too: the recipes of the download, priced from the addon's own scan. `/ph` says to open the auction
  house.

## 0.29.0 (22 Dec 2026)

Restart the game for this version (`/reload` does not see that files left the addon).

- **A sale after a repair is logged with its own gold.** A repair on the same visit was taken out of the first sale's
  gold, and when the repair cost more, that sale was not logged at all. A purchase after a repair had the repair added to
  its price. The same goes for one piece repaired with
  the hammer. A repair the guild pays for is no longer an expense, and a repair that took nothing no longer takes the next purchase.
- **Prices of another auction house are not shown.** The searched prices, the full scan and the app's file are shared by all
  your characters. Now a character of another realm (Retail), or of another faction or server type (Forever), does not see them
  as his own. On Retail he keeps the goods that are sold region-wide. `/ph` says when the app's data is not his. The app's file needs app
  v1300 for this.
- **Several pieces posted at once keep their auctions.** Two pieces of gear or decor make two auctions; the second one's
  number went to the next item you posted, and that item could be missing from the log. Each piece is now its own line, also in
  a long series; of a stopped one only the pieces that left your bags.
- **An error leaves a trace.** Each new error is said once (three at most a session) and kept in the saved file with its count;
  `/ph status` shows the last one. The mailbox has its own notes, so it no longer pushes the others out.
- The profession window counts the cheapest rank of a material, as "PH Craft cost" on an item already did.
- The full scan says two lines, not four: that it started and that it is done. When the next one is possible is in `/ph`.
- The UI kit is no longer part of the addon. It stays in the repository for future windows.

## 0.28.2 (22 Dec 2026)

- **Equal auction mails are no longer lost, and no mail is logged twice.** Restart the game for this version: after a
  `/reload` alone the mailbox can be logged once more.
  - Lost before: over 50 mails the game shows 50. When you took one and an equal mail (same item, units and price, back in
    the same minute) came with the next ones, it counted as already logged. Now a mail you took makes room for its twin. A click
    the game refused (full bags) does not.
  - Logged twice before: opened again, the mailbox can still give the days left of its last answer. The mails then seemed
    to expire later and were all logged again (9 Dec, Forever: 23 mails). The age now counts from the first look, also
    after a `/reload`.
  - Logged twice before: right after a login the game may give a mail without the item's name (17 Dec). Such a mail waits
    for its name. Taken before the name comes, it is logged without one.
  - A mail half taken with full bags stays one mail after a `/reload`, and an equal mail of another character is its own.
- Marks of mails logged by older versions still count, so nothing in the mailbox is logged again.

## 0.28.1 (22 Dec 2026)

- **Battle pets have a price** (Retail). The game shows a caged pet in a window of its own, so PriceHead added nothing
  there. Now the window shows "PH Price" for this species, level and quality. When no such pet is on sale, "PH Any
  version" shows the range of the others of its species. It works in the bags, on the auction house and for a pet link in the
  chat. PriceHead App needs a file from app v1298 for this.
- **Retail gear: a random suffix is a version of its own.** Pieces of one item level "of the Aurora" and "of the
  Quickblade" shared one price in 0.28.0; the auction house sells them apart, and so does "PH Price" now. Gear prices need
  data from app v1298 too: the older ones are not read.
- "PH Any item level" is now "PH Any version": it covers the level, the suffix and the pets.

## 0.28.0 (22 Dec 2026)

- **Prices without the app.** With the public addon PriceHead Data the item tooltip shows the price, the demand and the
  craft cost on your own auction house. PriceHead_App still comes first while the app runs.
- PriceHead picks your auction house by the realm (Retail) or by the server type and faction (WoW Forever). When it has
  no prices for that house, it shows none and `/ph` says so. Prices older than 14 days are not shown.
- Random suffixes are found by the number in the item's link, so they work in every language of the game.
- **Retail gear has a price.** It is priced by its item level, as the auction house groups it: "PH Price" is for the level
  of the piece under the mouse. When that level is not on sale, or the auction does not tell it (old drops), "PH Any item
  level" shows the range of all its lots. Such gear used to say "Not seen on the AH", also with PriceHead App; PriceHead App
  needs a file from app v1297 for this. A price found only by the piece's name is no longer given as its own.
- PriceHead App data older than 2 days gives way to newer PriceHead Data; your own last sale and purchase stay.

## 0.27.0 (22 Dec 2026)

- **A mail paid cash on delivery is a purchase.** The gold went and the log said nothing (22 Dec, Forever: about 9g for
  lockboxes from a player). Taking such a mail now writes one `cb` line, only once the gold has really gone: the item,
  the units, the price for all of them. A mail with different items has one price for all, so it gets no item id.
- Goods of an unpaid cash on delivery mail are no longer counted as the character's own.

## 0.26.0 (22 Dec 2026)

- **The folder and the saved data are called PriceHead** (they were FMITracker): the folder and its .toc, the saved table
  `PriceHeadDB` (file `PriceHead.lua`), and the app's data addon, now `PriceHead_App` with `PriceHeadAppData`. For the game
  a renamed folder is a new addon, so this comes before the first release. The addon does not move old data: the one
  existing file is copied by the app's `scripts/rename_addon.py`. `PriceHead_Data` stays free for the public price addon.
- `/fmit` is gone; the command is `/ph`.

## 0.25.0 (21 Dec 2026)

- **The log says whether the mailbox was read whole.** Over 50 mails the game shows 50 and keeps the rest on the server
  until the box has room. The app took a box that was opened for read, so the oldest mails it never saw left their
  auctions unpaid (21 Dec, Retail: 28 of the owner's posts). Now closing the mailbox writes one `mb` line: the mails
  shown and the mails on the server. When they differ the app waits for the next look instead of calling the lots
  unsold. The line is no news to save: it offers no reload.

## 0.24.2 (21 Dec 2026)

- **Names follow the app** (owner, 21 Dec): the list called "Watch" is "Watchlist", and "Lots" is "Listings", in the
  window preview and its empty state ("None of your Watchlist items are in your bags."). Texts only.

## 0.24.1 (21 Dec 2026)

- **The vendor line says what it beats.** "PH Vendor pays more" read as a bare claim, and on a bound piece (soulbound,
  "Binds when picked up") it looked wrong, because such a piece cannot be sold on the auction house at all. Now it is
  **PH Vendor beats the AH** on a piece that can be sold, and **PH Vendor beats disenchant** on a bound one (the vendor
  is weighed against disenchanting it). The rule when it shows is unchanged: only when the vendor pays more than the
  other way after the cut, and the value is still the vendor's price.

## 0.24.0 (20 Dec 2026)

- **"PH Craft cost" prices recipes with reagent slots** (Retail: most decor and many other crafts). The app now writes
  these recipes as `craftsr`: plain reagents plus slots, each slot with the ranks of one material. A slot is priced at
  its cheapest rank that has a price (your scan first, else the app's); a slot with no priced rank leaves the recipe
  unpriced, never a price without the slot. The line shows the cheapest recipe over `crafts` and `craftsr`. Old data
  without `craftsr` works as before; the older addon skips `craftsr`. Format: `docs/FORMAT.md`.
- **Housing Lumber and Sparks are not in the cost** (owner, 20 Dec): you gather them or they are bound, so they are never
  bought. The app leaves them out of `crafts` and `craftsr`; recipes that need a "Spark of ..." now get a cost too.
  Higher quality ranks of a result are not priced yet: only the rank-1 result gets a recipe.
- A malformed entry in `crafts` or `craftsr` is skipped, and a slot rank without a count is never priced from half a
  pair.

## 0.23.0 (20 Dec 2026)

- **The character's faction and the file's region are recorded** for the app's "What I have": each character gets
  `faction` ("Horde" or "Alliance"; nothing else is kept) and the file gets `region` ("us", "kr", "eu", "tw", "cn"; left
  out when the game does not say). Why: Forever gives no realm name, so the app finds the auction house a character can
  sell on from its faction, and the region keeps same-named realms of two regions apart. An old file gains both at the
  next login.

## 0.22.0 (15 Dec 2026)

- **A suffix piece's price says how many are listed** (owner, 15 Dec): `PH Price (1 h ago)   1g 64s · 3 listed`. A
  random-suffix variant has no Sells line, so its units stand beside its price, from the same data (the addon's scan,
  else the app's `vn`). Per unit: Shift does not multiply it. Why: on the app's Forever data of 15 Dec, 12,694 of the
  29,727 suffix variants (43 %) have one lot listed, so their price is one seller's ask, not a market.
- **"Similar" is now "Any suffix"** (owner, 15 Dec: "Similar" did not say what it is; other addons call it "any
  suffix"). When this suffix is not listed: `PH Any suffix (1 h ago)   1g 64s – 29g · 21 listed`, the range of the
  item's other suffixes and the pieces listed of all of them.
- **Shift over a priced suffix piece adds "PH Any suffix"**: the range of every suffix of the item, this one too, with
  the pieces listed. It shows whether this is a cheap or a dear suffix: on the same data, the suffixes of 1,579 of
  1,615 items differ 2x or more, and 47 % of the variants cost 1.5x or more than the cheapest suffix of their item. The
  other suffixes come from the scan when it saw one, else from the app; this suffix joins them as its Price line shows
  it (price and units), so the range always holds that price. Only when another suffix is known, and not on a bound
  piece (it cannot be sold). Its age is shown only when it is not the price line's.
- **Units unknown are not counted as zero**: when one suffix has no units (app data before this version, a scan entry
  without them), the "listed" part is left out rather than showing too few.
- `/ph why`: step 3 now reads "any suffix only (this one not listed)".

## 0.21.1 (13 Dec 2026)

- **Shift no longer reruns an action bar button** (owner's screenshot, 13 Dec, Retail battleground: "ActionButton.lua:
  bad argument #1 to 'SetCooldown' ... Secret values are only allowed during untainted execution"). Since 0.17.0
  Shift over an item ran the hovered button's own OnEnter to rebuild the tooltip. Over an action bar slot that OnEnter
  updates the slot's cooldown; run from the addon it is tainted execution, and in combat a cooldown is a secret value,
  so the game stopped it (values are hidden in combat, battlegrounds and instances). Now Shift rebuilds only an item
  tooltip, never in combat and never over a secure (protected) button: auras, the cooldown manager and the spellbook
  show hidden values too, and running a secure button's script from an addon taints it. Over bag and bank slots out of
  combat the totals still rebuild.

## 0.21.0 (12 Dec 2026)

- **"PH Sells" says how many are listed** (owner, 12 Dec): `PH Sells   42+/day · 214 listed`. The units on the auction
  house beside the sure buys tell whether a stack will go soon (live Forever data: `572+/day · 200 listed` and
  `448+/day · 15,588 listed` read alike without it). The count comes from the same data as the price: the addon's own
  scan, a search newer than the app's data, else the app's. Per unit: Shift does not multiply it. No "days of supply":
  the buys are a lower bound, so a division would mislead (owner, 11 Dec). No count, or zero: the line stays as it was.
- **A search whose rows are not all loaded keeps no unit count** (0, unknown) until the game says the results are
  complete (`HasFullItemSearchResults`, `HasFullCommoditySearchResults`): a partial count would show too few listed. Its
  lowest lot is kept as before (the rows come cheapest first).

## 0.20.0 (11 Dec 2026)

- **A post line carries its auction id** (11th field of `ap`, after the house side). The game's
  `AUCTION_HOUSE_AUCTION_CREATED` gives the id; each confirmed post takes the id of its own confirmation, in the same
  order the posts are confirmed. The app (v1132+) uses it to find the owner's own lot in Blizzard's auction data by id
  instead of by its price: another seller's identical lot at the same price left a third of the posts out of the demand
  audit. A confirmation without an id writes the 10-field line as before. Needs the app v1132 or later: an older app
  refuses an 11-field line.

## 0.19.5 (11 Dec 2026)

- **A returned or won lot of several stacks counts every attachment** (owner's test, 11 Dec: cancelled Stonescale Eel
  (25), Tin Bar (40) and Oily Blackmouth (40) were logged as 20 each). The game sends such a lot as one mail with a
  stack per attachment; the expired, cancelled and won lines read only the first. They now add up every attachment of
  the mail's item, so the app's demand audit no longer takes the rest for sold.

## 0.19.4 (9 Dec 2026)

- **"PH Craft cost" once in the profession window** (owner, 9 Dec: Mithril Shield Spike and Coarse Sharpening Stone
  showed it twice). The item's own lines carry the app's craft cost (0.16.0), and the window's recipe line (0.11.0)
  added a second one for the same item. The recipe line is now left out when the item's lines already have the craft
  cost for the item the recipe makes; a recipe whose item has no app craft (or an enchant) still gets it.

## 0.19.3 (9 Dec 2026)

- **`/ph` is the state, `/ph help` the commands** (owner, 9 Dec, after a UX look: `/ph` is typed often to check, the
  commands are looked up rarely; ten lines each time pushed the chat away and put the state last). `/ph`: three lines,
  what to do first: what waits to be saved and how to save it, the app's data with its age ("start the app, then
  /reload" when older than an hour or missing) and the next full scan, then the hint to `/ph help`; a fourth line names
  every switch away from its default with the way back. `/ph help` (also `/ph ?` and an unknown word): every command
  grouped by what it does (Saving, Tooltips, Auction house) with each switch as it is now, and `/ph status`.

## 0.19.2 (9 Dec 2026)

- **`/ph` itself is the list** (owner, 9 Dec: "not /ph help, just /ph"): every command with what it is for and how
  each switch is set, then one line of state (new entries since the last save, the app's data, the next full scan).
  `/ph help`, `/ph ?` and an unknown word show the same. The old details (and the last five entries) are `/ph status`.

## 0.19.1 (9 Dec 2026)

- **`/ph help`** (also `/ph ?`; owner, 9 Dec): every command in the chat, one line each, with what it is for and how
  each switch is set now (tooltip lines, the full scan, its chat line, autosync, the save reminder). Saving stays a
  command: the game writes an addon's file only at logout or a reload, so `/ph save` reloads the interface, and
  autosync stays off by default. The bare `/ph` points to the help instead of naming every command itself. `/ph sync`
  (the same as save) and `/ph kit` (a developer preview) still work and are left out of the list.

## 0.19.0 (9 Dec 2026)

- **The vendor prices are asked again after each login.** A price in `FMITrackerDB.sell` was only refreshed when the
  item was seen again (bags, bank, mail, tooltip, auction results), so a hotfix left the old price in the file: Golem
  Heart's 2g 50s of 5 Dec outlived the cut to 50s, and the app showed a vendor flip that loses gold
  (wowresearchmarket v1058). Now, 5 s after a login, every kept price is read again, 200 items every half second; an
  item the client has not loaded is requested (`C_Item.RequestLoadItemDataByID`) and read when
  `ITEM_DATA_LOAD_RESULT` says it loaded. A changed price starts a new "since"; the same one moves "checked", which
  the app now needs to be within 48 h to believe a price outright (v1058).

## 0.18.0 (8 Dec 2026)

- **A posted auction says where it went:** the `ap` line gets a 10th field, the auctioneer's side (`Horde`, `Alliance`
  or `Neutral`). A Forever character can post at its faction's auction house or at the neutral one, and the app's
  own-lot audit has to know which house's lots to look in; without it a post at the neutral house would read as a lot
  the API never saw. Other lines keep 9 fields. The app reads both (wowresearchmarket v1003).

## 0.17.6 (7 Dec 2026)

- **A chat line as soon as the auction house opens and the full scan is asked** (owner, 7 Dec: the first line came only
  when the game sent the lots, a while later): "full scan asked. Keep the auction house open: the game sends the lots in
  a moment." The lines when reading starts and when it is done stay; `/ph scanmsg off` hides all of them.

## 0.17.5 (7 Dec 2026)

- The materials' quality colour now shows on Forever (0.17.3 asked a function its client does not have, so the names
  stayed orange): the colour comes from the game's quality table, else `C_Item.GetItemQualityColor`.

## 0.17.4 (7 Dec 2026)

- The "Not known yet" line of 0.17.1 is gone (owner, 7 Dec): the value's "+" already says only part of the results is
  known.

## 0.17.3 (7 Dec 2026)

- **Shift's disenchant results show each material's icon and its name in its quality's colour**, like Disenchantry
  (owner, 7 Dec), and read like it: "1–2x 75%  6s 64c" (how many, chance, the price of one; no "@").

## 0.17.2 (7 Dec 2026)

- **Shift's disenchant results use the same material prices as the value**: the app counts the value with each
  material's lowest lot (the Market column's rule), the results showed the real price, so they did not add up
  (Dervish Spaulders: Greater Astral Essence 25s 70c in the results, a lower price in the value).

## 0.17.1 (7 Dec 2026)

- **Shift's disenchant results say what is not known yet**: when the sources confirm only part of the chance (the value
  ends in "+"), one more line, "Not known yet 20% · ?" (Training Sword of Agility listed only its essence, 80%).

## 0.17.0 (7 Dec 2026)

- **Shift over a stack shows the totals**: Price, Craft cost and Vendor pays more for the whole stack under the mouse,
  with "×20" in blue after the label ("PH Price ×20 (48 min ago)"). Sells and your trades stay per unit. A single
  unit shows no "×1". The count comes from the item button the tooltip belongs to (bags, bank, mail, loot, merchant,
  bag addons built on the game's item buttons).
- **Shift over one piece (gear) opens the disenchant value into its results**: each material, its chance, how many,
  and the price of one ("Strange Dust 75% · 1–2 @ 12s"). Needs the app's v987 (`deo` in `FMITracker_Data`).
- Pressing or releasing Shift rebuilds the tooltip at once, without moving the mouse.
- **"PH Expected Disenchant Value"** is the disenchant line's new name (owner, 7 Dec).

## 0.16.1 (7 Dec 2026)

- The age reads "(48 min ago)", "(3 h ago)", "(2 d ago)" again (owner, 7 Dec: "48m" was too short to read at once).
- **PH Craft cost on a worn piece shows the profit too**: it is the profit of crafting and selling a new one, which a
  bound copy does not change (owner, 7 Dec: Timbermaw Tunic had the cost only). The app does not know which recipes
  you know, so the line is the same for everyone.

## 0.16.0 (7 Dec 2026)

- **PH Craft cost on every item that is crafted** (bags, bank, chat links, loot), not only in the profession window:
  what one costs from the cheapest confirmed recipe with every reagent priced (the in-game scan, else the app), and in
  brackets the profit of crafting and selling one after the 5% cut, green or red. A worn piece: the cost alone. A
  recipe item ("Pattern: Belt of the Archmage") shows the cost of what it teaches against that item's price. No line
  when a reagent has no price. Needs the app's v985 (`crafts`, `taught` in `FMITracker_Data`).
- **PH Vendor pays more**: only when the vendor pays more than the auction house after the cut (a worn piece: more
  than disenchanting it).
- Order: Price, Sells, Craft cost, Disenchant avg, Vendor pays more, your newest trade.

## 0.15.3 (7 Dec 2026)

- **The 24 h change shows on a searched price too** (owner, 7 Dec: Elixir of the Mongoose had none). When the lowest lot
  you searched at the auction house is the price, its change is counted against the app's price a day before.

## 0.15.2 (7 Dec 2026)

- **PH Craft cost** puts the profit in brackets: "2g (+59g 98s 75c)" (owner, 7 Dec: two sums side by side read as two
  prices).
- Disenchant values now come for every item the rules value, listed or not, worn or soulbound (app v984); nothing
  changed in the addon for it.

## 0.15.1 (7 Dec 2026)

- **A worn or soulbound piece shows its price again** (owner, 7 Dec: a crafted piece you wear said nothing): PH Price
  is what it is worth, what a new one costs. It cannot be sold, so no PH Sells, no "Not seen on the AH", and its
  disenchant value is never green against that price.

## 0.15.0 (7 Dec 2026): PriceHead

- **The addon is called PriceHead** (owner, 7 Dec: "FMI" was taken on CurseForge). The add-on list shows "PriceHead",
  chat lines start with "PriceHead:", the command is `/ph` (`/fmit` still works until the release). The folder, the
  saved variables (`FMITrackerDB`) and the app's data addon (`FMITracker_Data`) keep their names until the release, so
  nothing is lost.
- **A shorter item tooltip**, every line "PH <what>", in this order:
  - **PH Price (28m)**: what one really sells for (the app's real price, the scan's, or the lowest lot you searched if
    that is newer), the age of the data in brackets, and the 24 h change, green up or red down, only when the price
    moved by 1s or more;
  - **PH Sells 8,500+/day** (or "+/week"): only the units known to be bought (the lower bound of the app's demand); no
    line when that is zero or the app does not send it yet;
  - **PH Disenchant avg ~1g 60s** (or "1g 60s+" when only part of the outcomes is known), green when disenchanting beats
    selling after the 5% cut;
  - **PH You sold (2h)** or **PH You bought (2d)**: only the newer of the two.
  - A suffix piece shows its own price as "PH Price" (its name says the suffix); when that suffix is not listed,
    **PH Similar (36m)** with the range of the other suffixes. "PH Not seen on the AH (age)" as before.
- **Gone:** the lowest-lot line with its listed count (the auction house, AuctionDB and Auctionator show it) and
  `/fmit min`; the separate "24h" and "demand" lines; "(+X vs lowest)".
- **The profession window** shows one line, **PH Craft cost 4g 92s −3g 11s**: the reagents and the profit of selling
  what one craft makes after the cut (or "PH No AH price for ...").

## Unreleased (before 0.15.0)

- **An enchanted or gemmed piece gets the item's prices** (an enchanted Krol Blade said "FMI not seen on the AH" while 19 were listed). The auction house lists an item by its id, level and suffix: an enchant or gems do not make another product, so the tooltip prices such a piece as the plain item. Only a suffix or a real bonus id still makes a variant (`ns.auctionVariant`). The gear the full scan saw by its plain name prices such a piece too.
- **Bound items are counted apart** (for the app's What I have, which hides what cannot be sold). Beside the bags, the bank and the warband bank the addon now keeps how many units of each item the game says are bound (`boundBags`, `boundBank`, `accountBound`, see `docs/FORMAT.md`): a piece that was worn shares its id with sellable ones, so the item table alone cannot tell. Nothing changes in the game.
- **The item tooltip in flat lines again** (the 8e block looked shifted among Auctionator's and AuctionDB's lines). No header and no indent: every line starts with "FMI ", the left text light orange, the value white ("FMI real price (51 min ago)", "FMI 24h", "FMI demand", "FMI your last sale (42 h ago)"). The age sits in the first price line's brackets, "(in game, 5 min ago)" for the addon's own scan or a live search, without colour. With AuctionDB loaded no FMI line repeats the lowest price or the listed count, except a suffix piece's own line, "FMI of the Eagle (in game, 36 min ago, 2 listed)"; else "FMI other suffixes (N, age)" with the range. Money padded like a column ("9s 07c"). Over a recipe the "FMI craft: ..." lines are back.
- The auction-house sell tab is not in this version (kept on tag parked/sell-tab-2026-11-22). Gone with it: the FMI tab at the auction house (LibStub and LibAHTab in `Libs/`), the key bindings "FMI: Post" and "FMI: Skip" (`Bindings.xml`), `/fmit book` and `/fmit duration`, and the Save button that was in the tab. `/fmit save`, `/fmit reminder` and `/fmit autosync` stay (autosync off by default); the log of posted auctions (`ap`, `Post.lua`) stays and still works with any auction house window.
- `/fmit kit` previews the addon's UI elements.
- **Gear in your bags is priced by its variant.** The full scan now reads the lots of the weapons and armour that are in your bags (only those) per suffix; the tooltip prices a piece without lots of its own from its other suffixes.
- **Suffix gear, unknown and bound items in the item tooltip.** A random-suffix piece ("Lodestone Hoop of the Eagle") is priced by its name from the addon's own scan of this auction house (at most 24 h old), else the app's data, else from its other suffixes; `/fmit why` names the step. An item that could be sold but has no price: "FMI not seen on the AH"; bound pieces (soulbound, equipped, warbound) show only disenchanting and your last trades; grey and quest items get nothing. A scan of another auction house (another side, or on Retail another realm) never prices the tooltip. (A TSM-style block was tried for these lines and replaced by the flat lines above.)

## 0.14.4 (22 Nov 2026)

- **Sell from Watch: the FMI tab as a post list.** The FMI tab at the auction house, in the auction house's own look: one row per Watch item in your bags (icon, name, quantity, price, % of the usual price, "!" with every warning in its tooltip, what you get) with **Post** and **Skip** on the row. The rows are there when the tab opens, with the app's prices ("~"); the big **Scan** button makes them live. A click on a price or a quantity edits it in place (Enter applies, Esc cancels). Under the list, the auction's lots of the row under the mouse; a click on a lot puts the row's price beside it. Posted and skipped rows are dimmed; after the last one, one summary line. Post duration: the shortest that sells, or a fixed one with `/fmit duration auto|2|8|24` (Retail 12|24|48). Key bindings "FMI: Post" and "FMI: Skip" (no keys by default) act on the first open row; the Post key does nothing on a row that would sell below the vendor price or your minimum, a click on "Post anyway" does.
- **No automatic reloads by default.** `/fmit autosync` is off and there is no save button under the mailbox, merchant and auction house windows: the game writes everything on logout. The FMI tab has a small "Save (N)" button; `/fmit autosync on` and `/fmit reminder button` bring the old ways back (the button now sits inside its window, above the bottom-right corner, and hides with it). When the auction house stops answering a search, the tab stops and asks you to log out and back in. Texts in `Locale.lua`; the tab is made with LibAHTab (`Libs/`), so the bags stay untainted.
- **Posted auctions are recorded.** Every auction you post is one `ap` line in the log (item, quantity, price per unit, deposit, duration), written after the game confirms it, from the default window or ours (`Post.lua`).
- The header of `FMITracker.lua` said the addon does not scan the auction house; it has scanned it itself since 0.11.0, working since 0.11.2 (one full scan when the auction house opens; 0.10.0 read AuctionDB's scan answer). Comment only; no change in the game.

## 0.14.3 (22 Nov 2026)

- **A skipped full scan says why.** When the auction house opens less than 15 minutes after the last scan request, one chat line tells when the next scan is possible (off with `/fmit scanmsg off`); `/fmit` shows "next full scan in N min" or "full scan: ready".
- **"FMI last seen" for stacks.** The live price from an item search used the lot's buyout divided by the stack size, but the game's buyout is already per unit, so stacks looked too cheap. Now it is used as is.

## 0.14.2 (21 Nov 2026)

- The addon is split into modules; no change in the game.

## 0.14.1 (16 Nov 2026)

- **Disenchant records on Forever.** 0.13.0 recorded nothing there (two disenchants on 16 Nov left no record). Now:
  Disenchant is recognised by its id or, on a client that gives it another id, by the spell's name; a loot window that
  opens before the cast reports success counts; a left click on the bag slot (PickupContainerItem) names the item too;
  when the bags update a moment after the loot, the item is looked for again (twice, 1 s apart). The first steps leave
  a short "de ..." trail in `FMITrackerDB.dbg`, so a missing record can be explained.

## 0.14.0 (16 Nov 2026)

- **Records auctions that came back unsold.** An "Auction expired" or "Auction cancelled" mail is logged (`ae`, `ac`) with
  the item, the units and when the mail was sent; no money. The Market Intelligence app uses them to see which of your
  lots left the auction house without a sale, and so how often its demand estimate takes a non-sale for a sale (weapons
  and armour apart). The mail is only read, never opened or taken.
- **Prices for random-suffix items in tooltips** ("... of the Eagle"): the app's data now carries them by the name the
  player sees, and the tooltip shows FMI min and real price for them. Plain items are unchanged.
- The scan line says where weapons and armour come from ("weapons and armour come from the app") instead of only that
  they are left out of the in-game scan.

## 0.13.0 (16 Nov 2026)

- **Records your disenchants.** Every Disenchant you cast is kept in `FMITrackerDB.de` with the item (quality, item level,
  armour or weapon), what came out and whether the Arcane Salvager buff was on. The Market Intelligence app compares your
  results item by item with the chances it uses, and with and without Salvager, which gives the first measured size of its
  bonus. Nothing is cast or looted for you. Learned from how Disenchantry 1.2 does it (MIT); no data or table of it is used.
- **"FMI disenchant" in item tooltips**, from the app's data: what disenchanting the item gives on average (the materials
  at the market after the AH cut; "at least" when only part of the outcomes is known) and, when you or the app saw a lower
  price, by how much it beats the lowest lot. Hover a lot at the auction house to see it at the moment you buy.

## 0.12.0 (15 Nov 2026)

- **Remembers the vendor price the game itself knows.** For every plain item the addon sees (bags, bank, account bank,
  mail, a tooltip, auction results) it keeps `FMITrackerDB.sell[itemId] = {copper, since, checked}`: the item's sell
  price as the client reports it (`GetItemInfo`), hotfixes included, and when it was first and last seen at that price.
  0 means vendors do not buy it. Only items the client has loaded are kept (an unloaded item gives no answer). The
  Market Intelligence app uses it instead of its client tables, which can be older than a hotfix (Iron Grenade went from
  5s to 1s 25c on 10 Nov 2026 and showed a false deal).

## 0.11.11 (14 Nov 2026)

- Fix: one auction sale could be logged twice. The game sometimes gives a mail's invoice first without the buyer's
  name and, after a reload a second later, with it; the name was part of the key that tells mails apart. The key no
  longer has the name, and mails already logged with a name by older versions still count as seen. Found in the app's
  demand audit: 21 of 307 Forever trades were such doubles.

## 0.11.10 (14 Nov 2026)
- **Recipes get their FMI price lines again.** A recipe's tooltip answers the game's "which item is this" with the item the recipe makes: for Recipe: Transmute Iron to Gold that was the Gold Bar link (`/fmit why` showed it), so the recipe was treated as a Gold Bar variant and got no lines. Now a link of another item is ignored and the recipe is priced by its own id.
- **The default bonus id 3524 no longer makes a variant.** Plain copies of an item (the Gold Bar above) carry it, so they lost the plain item's price. Enchants, gems, suffixes and other bonus ids still make a variant.

## 0.11.9 (13 Nov 2026)
- **`/fmit why` tells why an item has no FMI price lines** (a vendor's recipe, say): hover the item, then type `/fmit why` (or `/fmit why <itemId>`). It shows the link (a variant with bonus ids is not priced like the plain item), whether the app data and the in-game scan have the item, and whether the lines are switched off.

## 0.11.8 (13 Nov 2026)
- **Reads a big auction house faster and says to keep it open.** The game drops the auction house list when the window closes (in the log the read stopped at 45% right after closing, before any reload), so a read cannot go on without the window. It now works 20 ms a frame instead of 8 (0.11.7 still holds: the automatic reload waits for a read that is running), and a line when the read starts (like AuctionDB's) tells you to keep the window open until "scan done".

## 0.11.7 (13 Nov 2026)
- **The automatic save no longer cuts a scan that is being read.** Closing the auction house started the reload 1 s later; on a big house (Forever, 215,000 lots) the read was still running and stopped at 45%, so the scan was not saved. Now the reload waits until the read is done (at most 2 minutes), and the full scan is saved first.
- **The line when the scan is done says so:** "scan done, you can close the auction house. Read 215,771 lots of ..." (green), instead of the technical "auction house read".

## 0.11.6 (13 Nov 2026)
- **FMI real price always shows next to AuctionDB.** With FMI min hidden (AuctionDB loaded), the real price was still left out when it was within 3% of the min, so an item like Coal (5s 40c min, 5s 55c real) showed no FMI price at all. The 3% rule now applies only when FMI min is shown.

## 0.11.5 (13 Nov 2026)
- **Reads as fast as the frame allows:** each frame reads lots for 8 ms instead of a fixed 1000, so a 300,000-lot scan takes about as long as AuctionDB's (0.11.4 had read 24% when AuctionDB was done).
- **Closing the auction house no longer cuts the scan** while the game still holds the list (AuctionDB reads on the same way); only when the list is gone or shrank is the scan dropped, as before never saved half.

## 0.11.4 (13 Nov 2026)
- **One chat line when the auction house scan is read**, like AuctionDB's: "auction house read: 299,305 lots of 28,000 items in 4.8 s". Then you know you can close it. `/fmit scanmsg off` hides it.
- **A cut scan is never saved:** if the auction house closes before the list was read, the read stops, a chat line says how far it got, and the last complete scan stays (the scan of 12 Nov held 539 items: it was cut, and the app's price check could not use it).

## 0.11.3 (12 Nov 2026)
- The saved scan also says which character made it and on which side (`FMITrackerDB.scan.char`, `.faction`), so the Market Intelligence app can check the game's prices against the API of the right auction house (the app's Data page, "API prices against the game").

## 0.11.2 (12 Nov 2026)
- **Its own scan again, whatever else is installed, without the stall.** The stall had one cause: the game sends REPLICATE_ITEM_LIST_UPDATE once with the data and then thousands of times while it loads item info, and 0.11.0 started reading over on every one of them. Now, as AuctionDB does: the auction house opens, FMI Tracker asks for the full scan (at most every 15 min), and only the first list event after that is read; the rest are ignored. If another addon asked first, the same shared answer is read. 1000 lots a frame into flat arrays, weapons and armour left out, paused in combat. `/fmit scan on|off` (the "auto" of 0.11.1 is gone: no dependence on AuctionDB).

## 0.11.1 (12 Nov 2026)
- **Fix: the game stalled when the auction house opened.** 0.11.0 read the full scan 2000 lots a frame, fetched an item link for every weapon and armour lot, started over on each of the many list events the game sends while it fills the list, and did all that on top of AuctionDB's own read. Now: nothing at all while AuctionDB is loaded (it shows the fresh lowest lot itself); otherwise one read 3 s after the last list event, 300 lots a frame, weapons and armour left out, paused in combat. `/fmit scan on|off|auto` (auto: only without AuctionDB).

## 0.11.0 (12 Nov 2026)
- **Its own full scan, like AuctionDB:** when the auction house opens, FMI Tracker asks the game for a full scan of it (at most every 15 min, the game's own limit), unless AuctionDB is loaded: then AuctionDB asks and both read the same answer. From the scan, per plain item: the lowest lot, the units listed and now also the **real price** (the price at 15% of the listed units) and **FMI 24h** (against the app's market a day before). Kept in `FMITrackerDB.scan` (the latest scan only), so it survives a /reload; the app's data wins whenever it is newer. Still never buys or posts.
- **No double min with AuctionDB:** while AuctionDB is loaded, FMI min and FMI last seen are left out (AuctionDB shows the lowest lot with its age); the real price then says how old it is. `/fmit min on|off|auto` (auto by default).
- **Sync on its own:** when a mailbox, a merchant or the auction house closes and there are unsaved entries or the app's prices in the game are older than an hour, FMI Tracker reloads the interface by itself (one chat line says so): never in combat or an instance, at most every 20 min. If the reload brings nothing newer (the app is not running) it does not try again for 2 h. `/fmit autosync off` switches it off; `/fmit sync` does it now. The button under the window now also shows at the auction house and says **Load the app's prices** when only the prices are stale.
- **Profession window:** over the item a recipe makes, **FMI craft: reagents** (their cost at the freshest prices), **FMI craft: sells** (times the number made) and **FMI craft: profit after 5% cut** (green or red); a reagent without an AH price is named instead. Works with the classic trade skill window and the newer professions window.
- Tests: 8 new (42 in all).

## 0.10.0 (12 Nov 2026)
- **Fresh prices when the auction house opens:** AuctionDB (AHDB) asks the game for a full scan of the house when you open it; FMI Tracker now reads the same answer (REPLICATE_ITEM_LIST_UPDATE), without asking for anything itself: the lowest buyout per unit and the listed quantity of every plain item, in chunks of 2000 lots per frame so the game does not stall. The tooltip then shows **FMI min (in game, 2 min ago, 758 listed)** instead of the app's older min; FMI real price keeps the app's age in brackets. After a /reload the app's data (rewritten every few minutes) leads again. Kept in memory only. Without an addon that scans, nothing changes.
- **Every item tooltip,** not only the main one: the profession window and other frames now get the FMI lines too (the side-by-side comparison tooltips do not).
- Tests: 4 new (scan read in chunks with variants left out, a 4500-lot scan over several frames, scan against app data in the tooltip, the tooltip hook).

## 0.9.0 (10 Nov 2026)
- Tooltip prices named by what they are:
  - **FMI last seen (7 min ago, 267 listed)**: the cheapest lot you saw yourself on the auction house (was "FMI AH now"); now shown for 24 h, also when the app's data is newer.
  - **FMI min (13 min ago, 426 listed)**: the cheapest lot of the whole auction house in the app's latest snapshot (was "FMI lowest lot", shown only when far under the market).
  - **FMI real price**: the price at 15% of the listed units, cheapest first, so a few bait lots cannot fake it (was "FMI market"); shown only when at least 3% above the min.

## 0.8.2 (10 Nov 2026)
- The "FMI: on your Watch list" line is gone from the tooltip (the app still sends the list; nothing shows it in the game for now).

## 0.8.1 (10 Nov 2026)
- Tooltip lines in the style of the other auction addons (AuctionDB): no header and no auction-house name; each line says what it is with the time and the quantity in brackets, value on the right: **FMI market (23 min ago, 500 listed)**, FMI lowest lot, FMI 24h, FMI demand, **FMI AH now (3 min ago, 450 listed)**, **FMI your last sale (2 d ago)**, FMI your last buy, FMI: on your Watch list. One label colour (bronze), white values; the age turns orange past 6 h.

## 0.8.0 (10 Nov 2026)
- **One FMI block in the tooltip** with a header **FMI · <auction house>** and the age of the app's scan on the right ("scan 40 min ago"; orange when older than 6 h). Under it, indented: AH now (live, when newer), Market, Lowest lot (when more than 10% under), Listed (units on the AH), 24h (the market price against the app's snapshot a day before, green / red from 3%), Demand, Your last sale / buy, On your Watch list.
- Money with the game's coin icons (the client of WoW Forever has no `GetCoinTextureString`, so 0.5.0 showed "2s 9c"); zero units left out (1g 10s, not 1g 10s 0c).
- The separate "prices from N h ago" line is gone: the header says it.

## 0.7.0 (10 Nov 2026)
- **Quieter saving:** the plate no longer pops up by default. Instead a small **Save for the app (N)** button sits under the mailbox or the merchant window, only while one of them is open and something is unsaved; its tooltip says what it does. Logging out still saves everything.
- `/fmit reminder button` (default), `/fmit reminder popup` (the plate, now at most once per 30 minutes after "Later"), `/fmit reminder off`. The old `/fmit prompt off|on` still works. Whoever switched the plate off in 0.4.0 stays off.
- Tests: 3 new (button by default, popup snooze and off, an old switch-off kept).

## 0.6.0 (10 Nov 2026)
- **Live auction prices, no /reload:** while the auction house is open, FMI Tracker keeps what the game already shows you: the browse / search list (lowest price, quantity listed), the lots of a commodity and the lots of one item (lowest buyout per unit, bid-only lots left out). The tooltip shows it at once as **FMI AH now: price · N min ago · N listed**, above the app's lines, when it is newer than the app data and under 6 h old. It never sends a search itself.
- Kept in `FMITrackerDB.live[itemId] = {copper per unit, quantity, time}` (the newest 3000 items), so it survives a reload. Variants (suffix, pet species) are not kept.
- Tests: 3 new (browse / commodity / item results and variants, the tooltip line against app data, after a reload and when old).

## 0.5.0 (10 Nov 2026)
- **Tooltip lines from the app:** the Market Intelligence app writes a small addon `FMITracker_Data` (`Data.lua`, the table `FMITrackerAppData`) into the game's AddOns folder every 10 minutes when its data changed, the way the TSM desktop app feeds its helper addon. FMI Tracker reads it (the game loads it at login or `/reload`) and adds to item tooltips: **FMI market** (market price; the lowest lot too when it is more than 10% under it), **FMI demand** (sells fast / steadily / slowly / not selling, about N a day, once the app has 48 h of turnover), **FMI your last sale / last buy** (per unit, how long ago) and **on your Watch list**. Prices older than 6 h add a grey note. A variant (bonus ids, enchant, suffix) never gets the price of the plain item.
- `/fmit tooltip off|on`; `/fmit` also says which app data is loaded (house, items, age).
- `FMITracker.tooltipLines(itemId, link)` for other addons.
- The addon list: category "Auction & Economy" and a coin icon; the app's `FMITracker_Data` has the same category and a name starting with `FMITracker`, so it is listed under FMI Tracker (like QuestieDB under Questie), and loads only with it.
- Tests: 4 new (lines, variants, old prices and switching off, no app data).

## 0.4.0 (10 Nov 2026)
- **Save reminder:** the game writes the file only on `/reload`, logout or exit. When a mailbox or a merchant window closes and something new was recorded, a small plate offers "N new entries not saved for the app yet" with **Save for the app** (reloads the interface; a click, so the player's own action) and **Later** (waits until there is something new again). It never shows in combat or in an instance (it comes back after), and hides by itself after 45 s.
- `/fmit save` writes the file now (reloads the interface); `/fmit prompt off|on` switches the reminder (kept in `FMITrackerDB.opt.prompt`); `/fmit` also says how many entries wait.
- `FMITrackerDB.savedAt`: the time of the last write (set at `PLAYER_LOGOUT`, which also fires on `/reload`).
- A global `FMITracker` table for other addons: `unsaved()`, `promptShown()`, `offer()`, `save()`, `later()`.
- Tests: 4 new (plate after the mailbox, combat and instances, Later and switching off, the time of the write).

## 0.3.0 (9 Nov 2026)
- **Profession trainers apart:** money paid to a profession trainer is logged as `tp`, to a class or riding trainer as `tr` (`IsTradeskillTrainer()` at the purchase). Entries written before keep `tr` for any trainer.
- Test: 1 new (class and profession trainer).

## 0.2.0 (6 Nov 2026)
- **Bank on WoW Forever and modern Retail:** the bank is read from the tabs the player bought (`C_Bank.FetchPurchasedBankTabData`, the way BagBrother does), while the bank window is open: on opening and on every change of its slots. Before, it was read when the window closed, when the client may no longer answer. Older clients keep the fixed bank containers.
- **A new login no longer wipes the character:** level, class and the login time are updated; bags, bank, mail and professions are kept. Before, the bank disappeared after every login until the bank was opened again.
- **Identical auction mails are counted, not merged:** two equal sales (same item, price, deposit, cut, quantity, expiry minute) are two entries. Taking one mail or reading the inbox again adds nothing. Keys written by 0.1.0 still count as recorded.
- Tests: 6 new (bank tabs, bank after closing and a new login, deposit while open, identical sales, a later identical sale, old keys).

## 0.1.0 (unreleased)
- First version. Auction mail invoices (sales and purchases), vendor sales and purchases, repairs, flights, trainers and the holdings of each character (bags, bank, mailbox attachments, shared bank), written to `FMITrackerDB`.
- Tested only against a fake of the WoW API (`tests/`), not yet in the game.
