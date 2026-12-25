# The PriceHeadDB format

WoW writes it to `WTF/Account/<account>/SavedVariables/PriceHead.lua` on `/reload`, logout or exit. A reader needs a Lua *table literal* parser; the file is data, never run it as code.

```
PriceHeadDB = {
  version = "0.1.0",
  log   = { "ts|kind|itemId|name|qty|a|b|c|character", ... },        -- oldest first, at most 20,000 lines
  logFrom = ts,                                                       -- 0.32.0: only when old lines were cut off: the time of the oldest one kept
  chars = { ["<character>"] = { bags = {[itemId] = count}, bank = {...}, mail = {...},
                                 money = copper, level = n, class = "WARRIOR", bagsAt = ts, bankAt = ts, mailAt = ts, seen = ts,
                                 prof = {[skillLineId] = skillLevel}, profNames = {["English skill name"] = level}, profAt = ts } },
  -- 0.31.3: chars[...].gold = { [yyyymmdd] = { copper, ts } }: the last gold of each day the character was played, by the
  -- calendar of the player's computer, and when it was read; a missing day = no reading (not played, or an older addon): do not read it as zero.
  -- Order the entries by ts, not by the day: a player who travels west can write an earlier day later. Not seen: a character
  -- with empty bags who gives away the last copper keeps the amount before it (the client answers the same at a logout).
  -- 0.31.3: chars[...].goldFrom = { copper, ts }: the first gold known of the character; never changes. In a file an older
  -- version wrote it is the money and bagsAt that were there, except a zero with empty bags (a logout's), which is skipped.
  account = { [itemId] = count },       -- the shared (warband) bank, when it has been opened
  -- 0.15.0: chars[...].boundBags / boundBank and accountBound = { [key] = units }: of the units above, those the game
  -- says are bound (C_Container isBound: soulbound, warbound). Written with bags / bank / account; an empty table = none
  -- bound; missing = written by an older addon (binding not known). Mail is not read for binding.
  -- 0.23.0: chars[...].faction = "Horde" | "Alliance": the character's side, from UnitFactionGroup at login. Missing when
  -- the game gives none (Neutral, or no UnitFactionGroup); nothing else is stored. The app uses it in WoW Forever, where
  -- the game gives no realm name, to find the auction house the character sells on.
  -- 0.23.0: region = "us" | "kr" | "eu" | "tw" | "cn": top level, from GetCurrentRegion at login. Missing when the game
  -- does not say or the number is unknown. It keeps same-named realms of two regions apart (Ragnaros in EU and US).
  -- An old file gains both at the next login.
  seen = { [dedupe key] = ts }, seenN = { [dedupe key] = n },   -- the addon's own bookkeeping, ignore: auction mails logged and not taken yet
  takes = {...}, inbox = {...},   -- 0.28.2, ignore too: mails just clicked, and since when each has shown its days left
  savedAt = ts,                         -- 0.4.0: when the game last wrote this file (set at logout / reload)
  opt = { save = "button" | "off", loot = false, lootMin = 5000 },   -- how saving is offered; the settings away from their
  -- defaults only (0.32.0; the list is in Options.lua). `scan` was "on" | "off" before 0.32.0, now false when off
  -- size = 1.1: the scale the player gave the window, missing: the screen's (0.32.0)
  live = { [itemId] = { copper, quantity, ts, house, real, real ts, real units } },   -- 0.6.0: the newest auction price the player saw (lowest per unit), 3000 items at most
  -- 0.32.0: real = the price at 15 % of the units, from the last search of which every row was loaded, with its own time and
  -- units; nil without one. A later sighting of the lowest lot alone keeps it.
  -- 0.29.0: house = where it was seen: the realm on Retail ("region" for goods with one market in the region), on Forever
  -- the side and the server type ("Horde-pvp"). Missing in older entries: not used any more.
  de = { "ts|itemId|quality|itemLevel|classID|salvager|materials|character", ... },   -- 0.13.0: your disenchants, oldest first, 5000 at most
  scan = { at = ts, char = "<character>", faction = "Horde" | "Alliance" | "Neutral", house = as in live,   -- house: 0.29.0
           items = { [itemId] = { lowest per unit, units, ts, real price } },     -- the latest full scan, plain items
           gear = { [itemId] = { ["<variant name>"] = { lowest per unit, units, lots, real price } } },   -- (real price: 0.32.0) weapons / armour in the bags
           gearIds = { [itemId] = true } },     -- the gear ids that scan looked for (no gear entry: none listed)
  err = { { text, n, first = ts, last = ts, version }, ... },   -- 0.29.0: the addon's own errors, the newest last, 20 at most
  dbg = { "ts|note", ... }, dbgMail = {...},   -- notes that explain a missing entry, 80 each; the mailbox has its own (0.29.0)
  never = { [itemId | "v<itemId>:<suffix>:<itemLevel>"] = true },   -- written by the parked FMI sell tab (git tag parked/sell-tab-2026-11-22), not by this version; kept if present
}
```

`de` (0.13.0): one line per Disenchant the character cast (spell 13262). `materials` is `id:qty,id:qty` (what the loot
window held, summed per item). `salvager` is `1` when the Arcane Salvager buff (aura 1283701) was on at the start and the
end of the cast, `0` when it was off both times, `?` when it changed during the cast: treat `?` as unknown. The item is the
bag item clicked while the spell asked for a target, else the one armour or weapon item that left the bags; when that is
not certain, nothing is written.

* `<character>`: `Name-Realm` on Retail, `Name Surname` in WoW Forever.
* A holdings key is the item id, or the string `"v<itemId>"` for a variant (bonus ids, enchant, gems or suffix): never treat it as the plain item.
* `mb` (0.25.0, written since 0.31.2): the mailbox when it closed: `ts|mb|0||shown|on the server|gold|known|character`. `gold` is
  the copper of the player's sales in the box (the returned deposit included), only of sales that have their `as` line;
  other mails' gold is not in it. `known` is 1 when the server had sent the box, every sale was counted and no click was
  waiting for its answer; 0: do not use `gold`. When the gold of the last clicks comes just after the window closed, a
  second line says what is left, certain: of two lines in one second the certain one is the later. With more on the server than shown it is the gold of the mails shown.
* `ts` is server time (UTC epoch seconds). Money is copper.
* `bank` is read only while the bank window is open (0.2.0: from the purchased bank tabs). `bankAt` says when; a missing `bank` means "never seen", not "empty". A new login keeps it.
* 0.32.0: `chars[...].bankItems` and the top-level `accountItems` (the Warband bank, one for the account) = `{ at = ts, items = { "itemId|units|flags|link", ... } }`:
  the same bank as `bank` / `account`, piece by piece, for the page Inventory. Equal stacks are one entry. `flags` are letters, none or
  several: `b` bound, `v` no vendor buys it, `c` conjured. `link` is the game's item link (suffix, item level, rank; it has `|` inside and is
  the last field; empty when the client gave none; the link of a crafted piece may name its maker by the game's id). `at` is when it was read; a missing table
  means "never seen", empty `items` an empty bank. `accountItems.none = true`: the player has bought no tab of the Warband bank. `bank`, `account`,
  their bound counts and times stay as they were.
* 0.32.0: in the first 2 seconds of an open bank and at a logout, a reading that misses things does not replace the known one (nor
  `bank` / `account`) unless the bags took them, and a bank never seen is not written yet: the client sends the things after the
  window, tab by tab, and drops them at a logout. So a bank closed within those 2 seconds may be as it was until it is opened again.

## The app's craft recipes (PriceHeadAppData, 0.24.0 reads `craftsr`)

The app writes the recipes the "PH Craft cost" line prices, per crafted item id, in two keys:

```
crafts  = { [outputId] = { { made, id, n, id, n, ... }, ... } }                      -- 0.16.0: plain reagents only
craftsr = { [outputId] = { { made, { id, n, ... }, { id, n, id, n, ... }, { ... } }, ... } }   -- 0.24.0: with slots
```

* `made`: items one craft gives (a confirmed number). The item's cost is the recipe's cost divided by `made`.
* `craftsr` recipe: element 2 is the plain reagents (`id, n` pairs, may be empty); every element after it is one reagent
  slot: the alternatives (ranks of the same material) as `id, n` pairs. The player puts one alternative into the slot.
* The addon prices a slot at the cheapest alternative that has a price (`unitPrice(id) * n`, the same price a plain
  reagent gets: the in-game scan, else the app). A slot with no priced alternative leaves the recipe unpriced.
  An alternative without a count (an odd tail, a non-number `n`) cannot be priced and is skipped, never costed from half
  a pair; entries that are not tables are skipped.
* The item's cost is the cheapest recipe over `crafts[id]` and `craftsr[id]`. Slots never sit inside `crafts`: 0.23.0
  and older read only `crafts` (pairs) and skip `craftsr`, so they never under-price a recipe. A missing `craftsr`
  (older data) changes nothing.
* The lists hold only what is bought: the app leaves housing Lumber and "Spark of ..." out of `crafts` and `craftsr`
  (gathered or bound, never on the auction house), so a list is not always the full recipe. A slot left with no
  alternative is dropped, and a recipe with nothing left to buy is not written. Any other reagent that cannot be bought
  stays in the list: it has no price, so the recipe stays unpriced.

## Whose prices the app's file has (PriceHeadAppData, 0.29.0 reads `home` and `own`)

`home = { rules = "pvp", faction = "Horde" }` (Forever, a part nobody proved is left out) or `{ realms = { ids } }` (Retail,
the answers of `GetRealmID` there). For a character who is surely elsewhere the addon takes PriceHead Data, and without it
shows no price of the file but the goods of the region: Retail items that are not in `own = { [itemId] = true }`. Without
`home` (app before v1300, a house that is not known) the prices are shown to everyone.

## The public price addon (PriceHead_Data, 0.28.0)

`fmi/player/price_addon.py` of the app writes it, `Prices.lua` reads it. One folder per game, a file per auction house:

```
-- Shared.lua
if not PriceHead.addShared then return end
PriceHead.addShared{ v = 1, edition = "forever" | "retail", written = <ts>, bonus = { [bonus id] = <suffix no>, ... }, crafts = ..., craftsr = ..., taught = ... }

-- eu_pvp_Horde.lua, eu_realm-3674.lua, eu_commodities.lua
if not (PriceHead.wants and PriceHead.wants("retail", "eu", {625})) then return end
PriceHead.addPrices{ house = "Twisting Nether", faction = "Horde", region = "EU", at = <ts>, items = [=[...]=], versions = [=[...]=], pets = [=[...]=] }
```

* `wants(edition, region, key)`: key is a server type of WoW Forever (`"pvp"`, `"rp"`, `"rp-pvp"`, `"hardcore"`, `"pve"`), the
  realm ids of a connected realm (`GetRealmID()`), or `true` for the region's commodities. `addPrices` comes right after it.
  `faction` is only in the Forever files.
* `items`: a line per plain item, `<id>,<market>,<lowest>,<units>,<demand 0-3>,<24 h change %>,<sure buys a day>`. An empty field is
  unknown, never 0.
* `suffixes` (Forever): a line per item, `<id>,<suffix no>:<market>:<lowest>:<units>;...`.
* `versions` (Retail, 0.28.1): the same, the number is 1000 * suffix no (0 without a suffix) + item level, or 0 where the
  auction does not tell the level. Only items with a variant on sale, their plain lots too. The suffix no is the game's
  ItemNameDescription id. App v1297 wrote `levels`, without the suffixes: 0.28.1 does not read it.
* `pets` (Retail, 0.28.1): a line per species, `<species id>,<100 * quality + level>:<market>:<lowest>:<units>;...`; quality
  0 poor .. 5, as in a `battlepet` link.
* `gone` (0.31.0): the variants that were on sale within a day before `at` (the US: since the last build, at most 36 h) but not at
  `at`: a line per item, `<id>,<the same number>:<last price>:<minutes before at>;...`. Older files have none.
* `PriceHeadAppData` has the same `versions`, `pets`, `gone` (WoW Forever too, by the suffix no) and `bonus` for the app's own house.
* The texts start with an empty line: Lua drops the line break right after `[=[`, and an item is found by the break
  before its id.

## Log lines

| kind | meaning | qty | a | b | c |
|---|---|---|---|---|---|
| `as` | auction sale (seller invoice) | units | price for all units | AH cut | deposit returned |
| `ab` | auction purchase (buyer invoice) | units | price paid for all units | 0 | 0 |
| `vs` | vendor sale | units | copper received | 0 | 0 |
| `vb` | vendor purchase | units | copper paid | 0 | 0 |
| `cb` (0.27.0) | purchase by mail, cash on delivery, written when the gold has gone. A mail with different items: item 0, the names joined by a comma, units 1 | units | copper paid | 0 | 0 |
| `mv` (0.32.0) | gold between the player's own characters, neither income nor an expense: item 0, the name is the other one's key of `chars`, or `warband` for the Warband bank | 1 | copper that came | copper that went | what the mail itself cost |
| `po` (0.32.0) | postage: what sending any other mail cost; not to whom, not with what: item 0, no name | 1 | copper | 0 | 0 |
| `rp` / `tx` / `tr` | repair / flight / trainer | 1 | copper paid | 0 | 0 |
| `ae` / `ac` (0.14.0) | auction back unsold: expired / cancelled (the mail with the item) | units | 0 | 0 | when the mail was sent (estimated from its days left; an auction house mail lasts 30 days) |
| `ap` | auction posted by the character | units | price per unit | deposit | duration in hours (then a 10th field, 0.18.0: the house) |
| `mb` (0.25.0) | the mailbox when it closed: item 0, no name | mails shown | mails on the server (shown + waiting; over 50 the game shows 50) | gold of the player's logged sales in it | 1: that gold is certain, 0: do not use it |

A `vb` may be a buyback: the same character sold that item to a vendor at that very price among its last twelve such sales (those of
one second count together). The
window and the app then count neither line (tests/buyback_examples.json); the log keeps both.

* 0.29.0: gear, decor and the like (`PostItem`) are sold one by one, so a post of n pieces is n `ap` lines of one unit, each with its auction id (pieces that left the bags and whose id never came are one line without an id). Up to 0.28.2 it was one line with the first id, and the next post could carry the id of the second piece.
* `ap` is written after the game confirms the post (`AUCTION_HOUSE_AUCTION_CREATED`), for posts made through any window (ours or Blizzard's): item, quantity, price and duration come from the arguments of `C_AuctionHouse.PostCommodity` / `PostItem` (for an item, the buyout per unit), the deposit from the game's own calculation. Hours are 2/8/24 on Forever and 12/24/48 on Retail. Unit price 0 means no buyout (a bid-only item auction). A post the game turns down writes nothing (a pending post is dropped after 60 s). Since 0.18.0 the line ends with a 10th field after the character: the auctioneer's side when it was posted, `Horde`, `Alliance` or `Neutral` (the neutral auction house); lines without it are older.
* `mv` is written once the gold has really changed by that sum: a mail to or from an own character (its postage, an expense, is in the same line), cash on
  delivery between them (then there is no `cb`), gold put into or taken from the Warband bank. An own character is one that `chars` has:
  it has been in the game with the addon, on this account. A name that is not surely one (a bare first name in WoW Forever, a bare name of
  another realm on Retail) and gold that did not change by that sum write no `mv`, with a note in `dbg`: that gold stays "other" (a sent mail's postage is a `po` line). Trades
  face to face and the guild bank are not read. The two lines of one mail are of two characters and days may lie between them.
* Two equal lines are two events (two equal mails or purchases of one second): count them, never drop one.
* `itemId` is 0 when the game gave no id (a sale mail has the item *name* only); resolve the name yourself, and only when it belongs to exactly one item.
* `qty` 0 means the game gave no quantity: do not guess one.
* The sale's unit price after the cut is `(a - b) / qty`.

`prof` holds the professions from `GetProfessions`/`GetProfessionInfo`, keyed by skill line id (171 Alchemy, 164 Blacksmithing, 185 Cooking, 333 Enchanting, 202 Engineering, 129 First Aid, 356 Fishing, 182 Herbalism, 773 Inscription, 755 Jewelcrafting, 165 Leatherworking, 186 Mining, 393 Skinning, 197 Tailoring). `profNames` is the fallback for a client without that call (English skill names from the skill list). An empty reading, as at logout, never replaces a known list. A reader treats a missing `profAt` as "not recorded", which is different from "no profession".
