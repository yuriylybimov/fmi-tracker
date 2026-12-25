# PriceHead UI kit

One set of elements for the addon's window, in our own dark style (owner, 25 Dec 2026, the second look): neutral dark surfaces, a bronze
accent, no gradients, and a copy of no other addon. Screens are composed of `UI/Kit.lua` and never style a frame by hand. The approved
mock-up is `docs/design/pricehead-window/v2/V2.md` in the app's repository: a size or a colour that differs from it is a mistake here. What each
element takes and gives is at the top of `UI/Kit.lua`; its colours are `COLORS` there.

It replaces the native Blizzard look of 22 Nov, so skins such as EllesmereUI no longer restyle our windows (a known cost).

## Rules
- Few colours: gold for sums, white and greys for text, plus and minus only for a signed change, item names in their quality colour.
- Texts and numbers are ready made: an element calculates no money and holds no words of a screen.
- A callback is a field (`nav.onSelect = function(id) ... end`). `:Select(id)` from code marks and calls nothing back.
- The window sets its own `OnShow` and `OnHide`: a screen uses `HookScript`.
- Positions are in whole units, the text is anchored by its middle: a font of another height does not move the rows.
- A screen is built through `K.BuildOnce(build)`: a build that fails part-way leaves nothing on the screen, says why in chat and is tried
  again the next time the screen is opened.

- **Size:** 1300 x 752: a larger window is more room, not larger letters. On a very large screen it grows, letters and all: the smaller of 66 % of its width and 72 % of its height, at most 1.35
  times. A screen too small for that keeps the plain size, and one smaller still gets nine tenths of itself (`Window:Fit`).
  The player may scale it by its corner, 0.7 to 1.5 and never over nine tenths of the screen; its top left stays. At 0.7 the main text is
  13 px on a 1080p screen with the usual interface scale.
- **Closing** forgets the place, the page, the search, the filters and the sorting. Only the player's own size is kept.
- **Bars** of a week and more fill the whole width, four fifths of a day's place each. With fewer days a bar is at most 32 wide, each day keeps a wide place that answers the mouse, its bar in the middle and its day under
  it; a single day stands at the axis.
- **Money** has its two highest units, the lower one padded (`49g 00s`), so that a column lines up. Alone, an empty lower
  unit is left out (`87g`): the third argument of `K.money`. The header has every coin, as the bags do (`87g 1s 60c`, `K.purse`).
- **Header:** four pills 26 high: the character and its side, the realm (Retail alone), the age of the prices (green fresh, orange old after 3 hours), the gold.
- **Menu:** a page joins it when it is ready. `K.Nav` can name groups of rows; with four pages the names only looked like more pages, so none are given.
- **Settings:** a control changes its setting at once. A group that is switched off is drawn at 0.4 and does not answer, but keeps what was chosen. Rows are 34 high, fields 40, letters 14. The sample on the right is the game's own tooltip of a real item (`C_TooltipInfo`, `TooltipBackdropTemplate`) and the chat's own font, with made-up prices.
- **Typing:** a field gives the keyboard back on Escape, Enter, a click anywhere else, or when its page closes.
- **Table:** rows 34 high, made only for what is seen and used again as it scrolls; a page gives the number of rows and a function for one
  row. A number a row does not have is a dash and sorts last both ways. The sorted column's name and arrow are bronze. The game's tooltip opens over the icon and the name, a line over a value
  that has one (`K.Hint`), and neither covers the numbers of that row. `UI/ListPage.lua` puts the search, the filters and the sorting on top of it.
- **The chat** takes two of the kit's colours after the game's line: a grey dot, the sum in `gold`, its source in `muted` (`L.loot.tail`).

## Media
`Media/` holds what the addon ships; all of it is built by one command (it downloads Onest and checks its hash; the same input gives the
same bytes):

    uv run --no-project --python 3.13 --with fonttools==4.60.1 --with pillow==12.0.0 docs/media/build.py

- **Fonts:** Onest 2.001 (SIL Open Font License, `Media/OFL.txt`; no reserved name) from Google Fonts, commit `4c1db3ae`. Regular and
  Medium: Latin and Cyrillic, the mock-up's letter spacing (0.025 em) added to every letter, because the game has neither font
  features nor letter spacing. Sum: the large sums, digits only, with no added spacing. Table: digits of one width, for the axis and the
  table. Mark: Bold, only the letters of "PriceHead". Korean and Chinese letters come from the game's fonts.
  Onest has no ▴ ▾: the sort arrow is a texture (`Down`, upside down for the other way).
- **Textures:** TGA, 32 bit, not compressed, sides a power of two. Shapes are white and get their colour from `K.color`; `Fill10`, `Line10` and the
  like are a rounded panel and its 1 px border, the number is the radius, the corners are kept by `SetTextureSliceMargins`.
- **Coins** are the game's own (`Interface\MoneyFrame\UI-GoldIcon` and its silver and copper), as high as the digits beside them.
- A new or changed file is seen only after the game is restarted, not after `/reload`.

## Preview
- **Without the game:** `tests/render_kit.py` runs the same Lua and draws every region from its anchors, with the files of `Media/`:

      uv run --no-project --python 3.13 --with lupa --with pillow==12.0.0 tests/render_kit.py out.png

  It shows places, sizes and colours. How the game sets a line of text, smooths an edge or slices a texture is not known to it.
- **In the game:** add `UI/Locale.lua`, `UI/Kit.lua` (when the `.toc` does not have them yet) and `UI/KitPreview.lua` to the end of `PriceHead.toc`
  in your working copy, restart the game, `/phkit`. The preview is never shipped.

## Item tooltip lines (Tooltip.lua)
Not part of the kit: they stand in the game's own tooltip, in the game's font.
Flat lines like the other auction addons' (Auctionator, AuctionDB), no
header and no indent. Every line starts with "PH "; the whole left text is one colour, light orange (0.86, 0.62,
0.36), the value white, money with coins (padded, "9s 07c", so the right-aligned column lines up).
The first price line names its source and age in brackets: "(51 min ago)" for the app's data, "(5 min ago)";
the price is always the one at 15 % of the units on sale (`plainPrice`), the age is of the data it came from and has no colour. Green / red only for signed changes (24h,
"+… vs lowest", craft profit). Over a recipe the same style: "PH craft: reagents / sells / profit after 5% cut".
