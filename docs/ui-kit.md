# PriceHead UI kit

> **Changed 24 Dec 2026 (owner): the look moves to our own dark style.** It replaces the native Blizzard look approved on
> 22 Nov, which the text below and `UI/Kit.lua` still describe. The new look reminds of the site (dark surfaces, bronze accent) without copying it one to one,
> and copies no other addon. Known cost: skins such as EllesmereUI no longer restyle our windows. Unchanged: item names in quality
> colours, white money with coins, green / red only for signed changes, one primary button per screen, explanations in tooltips.
> The mock-up is approved (24 Dec; `docs/design/pricehead-window/SPEC.md` in the app's repository): the kit and the rest of this file change with the code. Decisions: `docs/decisions.md` of the app, 24 Dec.

One set of elements for every screen of the addon (the Watchlist window, what comes later; the auction-house sell tab that used it first is parked on the git tag `parked/sell-tab-2026-11-22`). Built once
in `UI/Kit.lua` on native Blizzard templates and font objects, so skins (EllesmereUI and others) restyle them with the
rest of the game. Screens compose these elements; a screen never styles a frame by hand. Owner-approved 22 Nov 2026.

## Principles (why it looks good, or not)
- Restraint: few colours, one separation system, one primary action per screen.
- Item icons everywhere an item is named (16 px in rows, 28–32 px on a card): they make it read as the game.
- Rhythm: every spacing is a multiple of 4 (4 / 8 / 12); one row height for lists and tables; everything aligned to one
  left edge per panel; numbers right-aligned.
- Explanations live in tooltips, not on the screen.

## Colour (nothing else)
| Use | Colour |
|---|---|
| Item names | item quality colour only (poor grey, common white, uncommon green, rare blue, epic purple) |
| Money, main text | white |
| Labels, hints, secondary | grey (GameFontDisable colour) |
| Section titles, column headers, selection marks | game gold (GameFontNormal colour); column headers dimmed |
| Gains / losses (+ / −) | green / red — only for signed changes and profit |
| Warnings | orange |
| Item tooltip FMI lines, left text | light orange (0.86, 0.62, 0.36): the item tooltip lines only (below) |
Status words have no coloured background; their text colour follows the table above (warnings orange, others grey/white).

## Type (three sizes)
- Title: GameFontNormalLarge (gold). Body: GameFontHighlight (white). Small: GameFontHighlightSmall / GameFontDisableSmall.
- Column headers: small, upper case, dimmed gold.
- Numbers and money: the game's number font (NumberFontNormal family) so columns line up.
- The only larger text: "You get" on the item card (GameFontHighlightLarge).

## Elements
- **Window**: native frame (portrait/icon, gold title, close button); standalone windows move, resize from the
  standard bottom-right grip (within a minimum that keeps every block readable, and a maximum) and remember position
  and size. Insets are anchored to the window's edges, so the content reflows. Nothing under the portrait. Content only
  inside insets, except the action bar at the bottom.
- **Action bar** (owner, 22 Nov): across the bottom of a screen: the progress bar, then the buttons at its right
  (Skip secondary, Post primary rightmost). Every screen uses this layout. It sits inside the window: 12 px above the
  frame's bottom edge and clear of the resize grip; the insets end above it, and the window's minimum height counts it.
  Inside a host frame that has its own element at the bottom left (the auction house's money display) the bar starts
  12 px right of that element and keeps its buttons at the right edge (`K.PlaceBar(win, bar, after)`, 8d).
- **Inset**: dark panel with thin border (InsetFrameTemplate family). Padding 8 between insets, 8 inside.
- **Money**: one element; coins as icons (the addon's existing coin helper), leading zero units omitted ("70c");
  variants plain / signed (+ green, − red) / muted grey (app price before a live search); right-aligned. "You get" is
  plain white money without a sign: green / red only for a signed profit or change.
- **Buttons**: Primary = native red UIPanelButtonTemplate, at most one per screen, verb in the label ("Post");
  Secondary = dark with border ("Skip", "Edit", "Save (3)"); Text button = no border ("Show all bags"). States: normal,
  hover, pressed, disabled with a tooltip saying why.
- **Side list**: rows 20 px; name left, count right (grey); section headers small gold upper case; selected = lighter
  background + 3 px gold bar on the left; hover = light highlight, and a row that needs explaining carries one sentence
  in its tooltip (8d: "Vendor beats the AH"). Every name the addon ships fits the row without truncation.
- **Table**: rows 20 px, alternate rows slightly lighter, one gold line under the header and no other lines inside;
  text left, numbers right; header click sorts (arrow shows direction); row states selected (lighter), current (▶ in
  the first column), done (grey + ✓; on a post list the done rows go last under a "Done" label); optional 16 px item
  icon in the first column; wheel scrolling and a scroll bar once rows overflow. Columns: at least 12 px apart, each
  header aligned like its cells; every column fits its header and its widest value (money never truncates); one
  flexible column (the item name) takes the extra width; the scroll bar's room is outside the columns, its arrows
  inside that column from the first to the last visible row (never over a row); a taller table shows more rows. A
  column can be hidden when it would be empty on every row (% usual without a usual price); the others close up. A
  row's money can be muted (grey: a price before its live search).
- **Inline switch**: underlined words ("To sell (7) | Listings"); selected gold + underline. Not buttons, not frame tabs.
- **Item card**: icon 32 px, name in quality colour (a variant's own name), status word right; below a 3-column grid of
  label: value pairs (a value may be muted money and carry a short grey note: "85%"); "You get" larger; Edit
  (secondary) at the right.
- **Status word** (owner, 22 Nov): a short plain label ("Ready to post", "Checking prices...", "Waiting for the game",
  "Posted", "Idle"), small, coloured per the colour table (orange only for a warning); a sentence in its tooltip.
- **Fields**: native InputBoxTemplate; money = gold / silver / copper boxes (copper hidden on Retail); quantity box +
  "Max". A label column of fixed width, the boxes start after it. Numbers in the boxes are left-justified (owner,
  22 Nov). Shown only in edit mode; Enter applies, Esc restores everything; what the typed numbers would give (deposit,
  "You get") may follow the typing (`opts.onChange`), without applying anything.
- **Progress bar** (owner, 22 Nov): flat, not 3D: a dark track (black ~40 %), a solid fill in dimmed game gold, a 1 px
  border in the insets' border colour; 20 px, centred body-size text ("Posted 1 / 7"); it lives in the action bar.
- **Empty state**: inset card — small status word ("Idle") right, title (body size), one grey sentence, one button.
- **Tooltip**: native GameTooltip; first line white, then grey lines; money with coins.
- **Item tooltip lines** (8g, Tooltip.lua): flat lines like the other auction addons' (Auctionator, AuctionDB), no
  header and no indent. Every line starts with "FMI "; the whole left text is one colour, light orange (0.86, 0.62,
  0.36, `K.color("tip")`), the value white, money with coins (padded, "9s 07c", so the right-aligned column lines up).
  The first price line names its source and age in brackets: "(51 min ago)" for the app's data, "(in game, 5 min ago)"
  for the addon's own scan or a live search; the age has no colour. Green / red only for signed changes (24h,
  "+… vs lowest", craft profit). Over a recipe the same style: "FMI craft: reagents / sells / profit after 5% cut".

## Preview
Since 0.29.0 the kit is not in the shipped addon. To see it, add `UI/Locale.lua`, `UI/Kit.lua` and `UI/KitPreview.lua` to the end of
`PriceHead.toc` in your working copy and restart the game. `/phkit` opens a standalone preview window with every element in every state (buttons in all states, side list
with a selection, a table with icons, sorting, alternate rows, current/done rows and enough rows to scroll, an item
card, all status words, fields in edit mode, money variants, the action bar, an empty state, a tooltip on hover). It
is resizable, as every standalone window. It is
how the kit is judged — in the game, with the player's skin — before screens are built from it.

## Building screens
A screen is built through `K.BuildOnce(build)`: it is kept only once its build has finished; a build that fails part-way
leaves nothing on the screen, says why in chat (a new error its own line, the same one again "still failing") and is
tried again the next time the screen is opened.
