# FMI Tracker UI kit

One set of elements for every screen of the addon (the FMI auction tab, the Watch window, what comes later). Built once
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
Status words have no coloured background; their text colour follows the table above (warnings orange, others grey/white).

## Type (three sizes)
- Title: GameFontNormalLarge (gold). Body: GameFontHighlight (white). Small: GameFontHighlightSmall / GameFontDisableSmall.
- Column headers: small, upper case, dimmed gold.
- Numbers and money: the game's number font (NumberFontNormal family) so columns line up.
- The only larger text: "You get" on the item card (GameFontHighlightLarge).

## Elements
- **Window**: native frame (portrait/icon, gold title, close button); standalone windows move and remember position.
  Nothing under the portrait. Content only inside insets.
- **Inset**: dark panel with thin border (InsetFrameTemplate family). Padding 8 between insets, 8 inside.
- **Money**: one element; coins as icons (the addon's existing coin helper), leading zero units omitted ("70c");
  variants plain / signed (+ green, − red) / muted grey (app price before a live search); right-aligned.
- **Buttons**: Primary = native red UIPanelButtonTemplate, at most one per screen, verb in the label ("Post");
  Secondary = dark with border ("Skip", "Edit", "Save (3)"); Text button = no border ("Show all bags"). States: normal,
  hover, pressed, disabled with a tooltip saying why.
- **Side list**: rows 20 px; name left, count right (grey); section headers small gold upper case; selected = lighter
  background + 3 px gold bar on the left; hover = light highlight.
- **Table**: rows 20 px, alternate rows slightly lighter, one gold line under the header and no other lines inside;
  text left, numbers right; header click sorts (arrow shows direction); row states selected (lighter), current (▶ in
  the first column), done (grey + ✓); optional 16 px item icon in the first column; wheel scrolling and a scroll bar
  once rows overflow.
- **Inline switch**: underlined words ("Queue | Lots"); selected gold + underline. Not buttons, not frame tabs.
- **Item card**: icon 32 px, name in quality colour, status word right; below a 3-column grid of label: value pairs;
  "You get" larger; Edit (secondary) at the right.
- **Status word**: one upper-case word (READY, CHECKING, WAITING, POSTED, IDLE), small, coloured per the colour table.
- **Fields**: native InputBoxTemplate; money = gold / silver / copper boxes (copper hidden on Retail); quantity box +
  "Max". Shown only in edit mode; Enter applies, Esc restores everything.
- **Progress bar**: native status bar, centred text ("Posted 1 / 7").
- **Empty state**: inset card — small status word (IDLE) right, title (body size), one grey sentence, one button.
- **Tooltip**: native GameTooltip; first line white, then grey lines; money with coins.

## Preview
`/fmit kit` opens a standalone preview window with every element in every state (buttons in all states, side list
with a selection, a table with icons, sorting, alternate rows, current/done rows and enough rows to scroll, an item
card, all status words, fields in edit mode, money variants, a progress bar, an empty state, a tooltip on hover). It is
how the kit is judged — in the game, with the player's skin — before screens are built from it.

## Building screens
A screen is built through `K.BuildOnce(build)`: it is kept only once its build has finished; a build that fails part-way
leaves nothing on the screen, says why in chat (a new error its own line, the same one again "still failing") and is
tried again the next time the screen is opened.
