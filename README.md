# PriceHead

`/ph` is the command. Until 0.25.0 the folder and the saved variables were called `FMITracker`; 0.26.0 renamed them, and the game sees a renamed folder as a new addon: it does not read the old file by itself.

A small, read-only World of Warcraft addon for players who track their gold. It records, per character, what only the game knows and no auction scan can show, and writes it to one saved-variables file that a companion app (or your own spreadsheet script) can read.

**Status: first public releases.** Used in the game every day by its author on WoW Forever and Retail since November 2026, and tested against a fake of the WoW API (`tests/`). Expect rough edges and please open an issue with what you see.

Works on Retail (Interface 120107, and 120200 ahead of patch 12.2.0) and WoW Forever (16001): both use the modern client API.

## What it records
- **Auction sales and purchases**, from the mail invoices ("Auction successful", "Auction won"): price, auction house cut, deposit. Needs the mailbox to be opened (you open it anyway to collect the gold). Each mail is recorded once.
- **Auctions you post**, one line each after the game confirms it: item, quantity, price per unit, deposit and duration (also when you post through the default auction house window).
- **Vendor sales and purchases**, from the change of your bags while a merchant window is open.
- **Repairs, flights, trainers**: the money spent right after the action.
- **Professions** of each character (skill line ids), so a reader can tell which crafts the player can make.
- **The vendor price the game knows** for every plain item it sees (bags, bank, mail, a tooltip, auction results): the sell price the client reports, hotfixes included, with when it was first and last seen at that price.
- **Your disenchants**: every Disenchant you cast, with the item, what came out and whether the Arcane Salvager buff was on, so the app can check its disenchant chances against your own results.
- **What each character holds**: bags (always), bank and shared bank (read while the bank is open, from the tabs you bought; kept across logins), mailbox attachments (when you open the mailbox). Items with bonus ids, enchants, gems or a suffix are kept as variants.
- **The gold of each day** you play a character: the last amount of that day.
- **Each character's faction** (Horde or Alliance) and **the file's region** (us, kr, eu, tw, cn). The companion app uses them to price a character's items on the auction house where that character can sell them.

Not recorded (yet): lost deposits (expired or cancelled auctions), quest and loot money, trades between players, the guild bank.

## What it never does
It does not buy, sell, post, cancel, open or take mail. It reads the auction house only while you have it open (see below). Everything stays in `WTF/.../SavedVariables/PriceHead.lua` on your computer. Nothing is sent anywhere.

## Install
Get PriceHead from [CurseForge](https://www.curseforge.com/wow/addons/pricehead-auction-house-prices-what-sells-craft).

The download holds two folders, `PriceHead` and `PriceHead_Data` (the prices of your game). Copy both into `World of Warcraft/_retail_/Interface/AddOns/` (or `_forever_`), from the download made for that game. Enable them on the character select screen. In the game `/ph` opens the window: what this character earned and spent, with its gold or its auction sales day by day; every trade and expense; what is in the bags and where it brings the most; and the settings. `/ph status` says how old the prices are, when the auction house was last scanned, how much is recorded and whether there was an error; `/ph debug` prints the rest for a bug report: what waits to be saved, when the next full scan comes, each switch away from its default with the way back, and the last entries; `/ph help` lists every command by what it does, with each switch as it is now.

The game writes the file only on `/reload`, logout or exit; that is a client rule, not a choice of the addon. Since 0.14.4 nothing reloads by itself and nothing sits under the windows: logging out saves everything, and the app shows how old the game's data is. To save now, type `/ph save` (it reloads the interface). `/ph reminder button` puts a save button inside the mailbox, merchant and auction house windows while something is unsaved, `/ph reminder off` hides it.


## Prices in the game
Prices come from one of two addons. **PriceHead Data** is the public one: the auction houses' prices, the demand and the recipes. It comes in the same download as PriceHead: one download for Retail, one for WoW Forever. `PriceHead_App` is written by the Market Intelligence app on your own computer: it is fresher and also knows your trades and disenchant values, so it is used first unless the app has not run for 2 days. Retail gear is priced by item level and random suffix, a battle pet by its level and quality: **PH Price** is for exactly that piece or pet; a piece listed within the last day but not now shows **PH Last price**; else **PH Any version** shows the range of all the others.

The app writes a small addon, `PriceHead_App`, into `Interface/AddOns` of each game client it knows, and refreshes it every 10 minutes when something changed. The game reads it at login or `/reload`. PriceHead then adds flat lines to item tooltips, each starting with **PH**, in this order: **PH Price (28m)** (what one really sells for, with the age of the data and the 24 h change in colour when the price moved by 1s or more), **PH Sells 8,500+/day** (only the units known to be bought; per week when fewer), **PH Craft cost** (the cheapest confirmed recipe with every reagent priced, recipes with reagent slots too at the cheapest priced rank per slot; housing Lumber and Sparks, which you gather and cannot buy, are not counted; the profit of one in brackets; on a recipe item, the item it teaches), **PH Expected Disenchant Value** (green when disenchanting beats selling after the cut), **PH Vendor beats the AH** (only when the vendor pays more than the auction house after the cut; **PH Vendor beats disenchant** on a bound piece, which cannot be sold there), and the newer of **PH You sold** / **PH You bought**. A random-suffix piece shows its own price as PH Price, from the addon's scan of this auction house (at most 24 h old) or the app's data, with the units listed ("1g 64s · 3 listed"); when that suffix is not listed but was within the last day, **PH Last price** with its age (Shift adds the range of the others, not on a bound piece); else **PH Any suffix** with the range of its other suffixes and their units listed. Shift over a priced suffix piece that can be sold adds **PH Any suffix** for every suffix of the item, this one at its PH Price. An item that could be sold but has no price says "PH Not seen on the AH"; bound pieces show their price (for reference), disenchanting and your trades, without Sells; grey and quest items get nothing. No lowest-lot line: the auction house, AuctionDB and Auctionator show it. Hold **Shift** for the totals of the stack under the mouse ("PH Price ×20") or, over one piece, the disenchant results with their chances. `/ph tooltip off` hides the lines. Enable "PriceHead App" on the character select screen once.

While the auction house is open, PriceHead also remembers what the game shows you there (the search list and the lots of an item) and uses it at once, for 24 h, without a reload: a search whose lots are all loaded gives **PH Price**, by the same rule as the scan (the price at 15% of the units on sale); the cheapest lot alone counts only when it costs more than the known price or no other is known. It never searches by itself. When the auction house opens, PriceHead scans it in full (at most every 15 min, whatever other addon is installed; weapons and armour only for the pieces in your bags, per variant name) and shows the lowest lot, the real price and the 24 h change from it until the app's next data is loaded; one chat line says when the scan is read (keep the auction house open until then; a scan cut by closing it is not saved; `/ph scanmsg off` hides the line). In the profession window **Craft cost** stands under the reagents of the recipe you picked: what they all cost on the auction house (those in your bags too; the ranks you put into the recipe, else the cheapest ones), and on the next line **AH profit**, what selling the result leaves after the AH cut, green or red, at the quality you would make with these reagents and concentration; a reagent without a price is named instead. `/ph craft off` hides both lines. What you loot has its worth after the game's chat line (the most of auction house, vendor and, for a character with Enchanting, disenchanting, for the whole stack); `/ph loot off` hides it. The item a recipe makes has the same as **PH Craft cost** in its tooltip. With `/ph autosync on` (off by default since 0.14.4) it reloads the interface by itself when a mailbox, merchant or the auction house closes with something to save, or with app prices older than an hour.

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
