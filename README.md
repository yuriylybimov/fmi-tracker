# FMI Tracker

A small, read-only World of Warcraft addon for players who track their gold. It records, per character, what only the game knows and no auction scan can show, and writes it to one saved-variables file that a companion app (or your own spreadsheet script) can read.

**Status: alpha.** Used in the game every day by its author on WoW Forever and Retail since November 2026, and tested against a fake of the WoW API (`tests/`). Expect rough edges and please open an issue with what you see.

Works on Retail (Interface 120105) and WoW Forever (16001): both use the modern client API.

## What it records
- **Auction sales and purchases**, from the mail invoices ("Auction successful", "Auction won"): price, auction house cut, deposit. Needs the mailbox to be opened (you open it anyway to collect the gold). Each mail is recorded once.
- **Auctions you post**, one line each after the game confirms it: item, quantity, price per unit, deposit and duration (also when you post through the default auction house window).
- **Vendor sales and purchases**, from the change of your bags while a merchant window is open.
- **Repairs, flights, trainers**: the money spent right after the action.
- **Professions** of each character (skill line ids), so a reader can tell which crafts the player can make.
- **The vendor price the game knows** for every plain item it sees (bags, bank, mail, a tooltip, auction results): the sell price the client reports, hotfixes included, with when it was first and last seen at that price.
- **Your disenchants**: every Disenchant you cast, with the item, what came out and whether the Arcane Salvager buff was on, so the app can check its disenchant chances against your own results.
- **What each character holds**: bags (always), bank and shared bank (read while the bank is open, from the tabs you bought; kept across logins), mailbox attachments (when you open the mailbox). Items with bonus ids, enchants, gems or a suffix are kept as variants.

Not recorded (yet): lost deposits (expired or cancelled auctions), quest and loot money, trades between players, the guild bank.

## What it never does
It does not buy, sell, post, cancel, open or take mail. It reads the auction house only while you have it open (see below). Everything stays in `WTF/.../SavedVariables/FMITracker.lua` on your computer. Nothing is sent anywhere.

## Install
Copy the `FMITracker` folder into `World of Warcraft/_retail_/Interface/AddOns/` (or `_forever_`). Enable it on the character select screen. In the game `/fmit` shows how many entries are recorded.

The game writes the file only on `/reload`, logout or exit; that is a client rule, not a choice of the addon. Since 0.14.4 nothing reloads by itself and nothing sits under the windows: logging out saves everything, and the app shows how old the game's data is. To save now, type `/fmit save` (it reloads the interface). `/fmit reminder button` puts a save button inside the mailbox, merchant and auction house windows while something is unsaved, `/fmit reminder popup` brings back a plate after the mailbox or a merchant (at most every 30 minutes), `/fmit reminder off` hides both.


## Prices in the game (with the Market Intelligence app)
The app writes a small addon, `FMITracker_Data`, into `Interface/AddOns` of each game client it knows, and refreshes it every 10 minutes when something changed. The game reads it at login or `/reload`. FMI Tracker then adds flat lines to item tooltips, like the other auction addons' lines: each starts with **FMI** and the first price says how old it is ("FMI real price (51 min ago)" for the app's data, "(in game, 5 min ago)" for the addon's own scan or what you saw at the auction house). The lines: **FMI min** (the cheapest lot, with the units listed; hidden while AuctionDB is loaded, it shows its own), **FMI real price** (the price at 15% of the listed units, cheapest first, so a few bait lots cannot fake it; shown when at least 3% away from the min, or always when the min is hidden), **FMI 24h** (the change over 24 hours), **FMI demand** (how fast it sells, about how many a day), **FMI disenchant** (what disenchanting gives on average, and by how much that beats the lowest lot), and your last sale and purchase. A random-suffix piece ("... of the Eagle") gets its own line, "FMI of the Eagle (age, N listed)", from the addon's scan of this auction house (at most 24 h old), else the app's data, else "FMI other suffixes (N, age)" with their range; it shows with AuctionDB too. An item that could be sold there but has no price says "FMI not seen on the AH"; bound pieces (soulbound, equipped, warbound) show only disenchanting and your last trades; grey and quest items get nothing. `/fmit tooltip off` hides them. Enable "FMI Tracker Data" on the character select screen once.

While the auction house is open, FMI Tracker also remembers what the game shows you there (the search list and the lots of an item) and puts it in the tooltip at once as its Min buyout ("in game", for 24 h), without a reload. It never searches by itself. When the auction house opens, FMI Tracker scans it in full (at most every 15 min, whatever other addon is installed; weapons and armour only for the pieces in your bags, per variant name) and shows the lowest lot, the real price and the 24 h change from it until the app's next data is loaded; one chat line says when the scan is read (keep the auction house open until then; a scan cut by closing it is not saved; `/fmit scanmsg off` hides the line). With AuctionDB loaded, Min buyout is left out (`/fmit min on|off|auto`) and Real price is always shown, so the tooltip still has an FMI price. In the profession window the item a recipe makes also shows the cost of its reagents, what it sells for and the profit after the AH cut. With `/fmit autosync on` (off by default since 0.14.4) it reloads the interface by itself when a mailbox, merchant or the auction house closes with something to save, or with app prices older than an hour.

## Parked: the sell tab
An auction-house sell tab was built and is parked on the git tag `parked/sell-tab-2026-11-22` (sell from all bags, lists as filters, Post/Skip with warnings). It is not part of this version.

## Size
About 60 bytes per log line; the last 20,000 lines are kept (about 1.2 MB). Holdings are a few kilobytes per character.

## The file format
See [docs/FORMAT.md](docs/FORMAT.md). It is the whole contract with any reader.

## Development
`pip install -r requirements-dev.txt && python -m unittest discover -s tests -v` runs the addon in Lua (via `lupa`) against a small fake of the WoW API: mail invoices, vendors, repairs, holdings. Pull requests with tests for new behaviour are welcome.

## License
MIT.
