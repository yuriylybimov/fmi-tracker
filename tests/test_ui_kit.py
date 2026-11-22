"""The UI kit (UI/Kit.lua) and its preview window (/fmit kit, UI/KitPreview.lua) on the widget fake of run_tracker.py.
docs/ui-kit.md is the requirement: one set of elements on native templates and font objects, few colours, spacing in
multiples of 4, one row height. These tests read what a player would see; the look itself is judged in the game."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

ROOT = Path(__file__).resolve().parents[1]
ICON_RE = r'\|TInterface\\MoneyFrame\\UI-(Gold|Silver|Copper)Icon[^|]*\|t'
GOLD, GREY, WHITE = (1.0, 0.82, 0.0), (0.5, 0.5, 0.5), (1.0, 1.0, 1.0)
NAMES = {2589: ('Linen Cloth', 1), 2592: ('Wool Cloth', 1), 4306: ('Silk Cloth', 1), 2770: ('Copper Ore', 1),
         2771: ('Tin Ore', 1), 2840: ('Copper Bar', 1), 2841: ('Bronze Bar', 1), 2318: ('Light Leather', 1),
         2319: ('Medium Leather', 1), 2447: ('Peacebloom', 1), 765: ('Silverleaf', 1), 10940: ('Strange Dust', 1),
         10938: ('Lesser Magic Essence', 2), 10978: ('Small Glimmering Shard', 3), 4865: ('Ruined Pelt', 0),
         2041: ('Tunic of Westfall', 2)}


def plain(s):
    """Money text without the coin icons: 1s 05c."""
    return re.sub(ICON_RE, lambda m: m.group(1)[0].lower(), s or '')


class Base(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('FMITrackerDB = nil')
        self.ns = R.load_addon(self.lua)
        g = self.lua.globals()
        g.ns = self.ns                                   # a test-only global of this runtime
        g.fire('ADDON_LOADED', 'FMITracker')
        g.fire('PLAYER_LOGIN')
        names = ', '.join('[%d] = { "%s", %d }' % (k, n, q) for k, (n, q) in NAMES.items())
        self.run_('_known = { %s }; _cached = {}; '
                  'C_Item.GetItemInfo = function(id) local k = _known[id]; if not (k and _cached[id] ~= false) then return nil end '
                  '  return k[1], "|Hitem:" .. id .. "|h[" .. k[1] .. "]|h", k[2], 1, 1, "c", "s", 20, "", 0, 0 end; '
                  'C_Item.GetItemIconByID = function(id) return 1000 + id end; '
                  'C_Item.RequestLoadItemDataByID = function(id) end; '
                  'ITEM_QUALITY_COLORS = { [0] = { r = 0.62, g = 0.62, b = 0.62 }, [1] = { r = 1, g = 1, b = 1 }, '
                  '  [2] = { r = 0.12, g = 1, b = 0 }, [3] = { r = 0, g = 0.44, b = 0.87 } }; '
                  'GameTooltip = CreateFrame("GameTooltip"); GameTooltip._lines = {}; '
                  'GameTooltip.AddLine = function(self, t, r, g, b) self._lines[#self._lines + 1] = { t, r, g, b }; _texts[#_texts + 1] = t end; '
                  'GameTooltip.AddDoubleLine = function(self, a, b2) self._lines[#self._lines + 1] = { a, b2 }; '
                  '  _texts[#_texts + 1] = a; _texts[#_texts + 1] = b2 end; '
                  'GameTooltip.ClearLines = function(self) self._lines = {} end; '
                  'P = CreateFrame("Frame")' % names)

    def run_(self, code):
        return self.lua.execute(code)

    def ev(self, code):
        return self.lua.eval(code)

    def L(self, *path):
        t = self.ns['L']
        for k in path:
            t = t[k]
        return t

    def colour(self, w):
        c = w._color
        return tuple(round(c[i], 2) for i in (1, 2, 3)) if c else None

    def tip(self):
        return [tuple(x.values()) for x in self.ev('GameTooltip._lines').values()]



@unittest.skipIf(R is None, 'lupa is not installed')
class Kit(Base):
    # ---------------------------------------------------------------- the module

    def test_kit_loads_after_the_locale_and_before_the_screens(self):
        toc = R.toc_files()
        self.assertLess(toc.index('Locale.lua'), toc.index('UI/Kit.lua'))
        self.assertLess(toc.index('UI/Kit.lua'), toc.index('UI/KitPreview.lua'))
        self.assertLess(toc.index('UI/KitPreview.lua'), toc.index('Sell/UI.lua'))
        self.assertLess(toc.index('UI/KitPreview.lua'), toc.index('Slash.lua'))

    def test_every_constructor_builds(self):
        self.run_('local K = ns.Kit; _b = {'
                  ' K.Window("test", "t"), K.Inset(P), K.Money(P), K.Money(P, { signed = true }), K.Money(P, { muted = true }),'
                  ' K.Button(P, "primary", "a"), K.Button(P, "secondary", "b"), K.Button(P, "text", "c"),'
                  ' K.SideList(P), K.Table(P, { { key = "name", title = "N", icon = true, width = 120 } }),'
                  ' K.Switch(P, { { id = "a", label = "A" }, { id = "b", label = "B" } }), K.ItemCard(P),'
                  ' K.Status(P, "ready", "on"), K.MoneyField(P, {}), K.QtyField(P, { max = 5 }), K.Field(P, "money", {}),'
                  ' K.Field(P, "qty", {}), K.Progress(P), K.EmptyState(P, "idle", "t", "s", "b", function() end),'
                  ' K.Text(P, "body", "x"), K.ActionBar(P, { { kind = "primary", label = "Post" } }) }')
        kinds = [self.ev('_b[%d].kitKind' % (i + 1)) for i in range(int(self.ev('#_b')))]
        self.assertEqual(kinds, ['Window', 'Inset', 'Money', 'Money', 'Money', 'Button', 'Button', 'Button', 'SideList',
                                 'Table', 'Switch', 'ItemCard', 'Status', 'MoneyField', 'QtyField', 'MoneyField',
                                 'QtyField', 'Progress', 'EmptyState', 'Text', 'ActionBar'])
        self.assertEqual(self.ev('#_said'), 0)

    def test_the_elements_use_native_templates_and_font_objects(self):
        self.run_('local K = ns.Kit; _i = K.Inset(P); _p = K.Button(P, "primary", "Post"); '
                  '_s = K.Button(P, "secondary", "Skip"); _t = K.Button(P, "text", "Show"); _m = K.Money(P); '
                  '_x = K.Text(P, "title", "T"); _w = K.Window("w", "Title"); _f = K.MoneyField(P, {}); _q = K.QtyField(P, {});'
                  '_g = K.Progress(P)')
        self.assertEqual(self.ev('_i._template'), 'InsetFrameTemplate')
        self.assertEqual(self.ev('_p._template'), 'UIPanelButtonTemplate')
        self.assertEqual(self.ev('_s._template'), 'UIMenuButtonStretchTemplate')
        self.assertIsNone(self.ev('_t._template'))                                # a text button: no border
        self.assertEqual(self.ev('_t._fonts.normal'), 'GameFontNormal')
        self.assertEqual(self.ev('_t._fonts.highlight'), 'GameFontHighlight')
        self.assertEqual(self.ev('_t._fonts.disabled'), 'GameFontDisable')
        self.assertEqual(self.ev('_m._template'), 'NumberFontNormal')             # numbers line up
        self.assertEqual(self.ev('_x._template'), 'GameFontNormalLarge')
        self.assertEqual(self.ev('_w._template'), 'PortraitFrameTemplate')
        self.assertEqual(self.ev('_w.titleText._font'), 'GameFontNormalLarge')
        self.assertEqual(self.ev('_w.close._template'), 'UIPanelCloseButton')
        for k in ('gold', 'silver', 'copper'):
            self.assertEqual(self.ev('_f.boxes.%s._template' % k), 'InputBoxTemplate')
        self.assertEqual(self.ev('_q.box._template'), 'InputBoxTemplate')
        self.assertEqual(self.ev('_g._kind'), 'StatusBar')

    def test_without_any_template_plain_frames_still_have_fonts_and_a_background(self):
        self.run_('local cf = CreateFrame; CreateFrame = function(k, n, p, t) '
                  'if t and t ~= "BackdropTemplate" then error("Couldn\'t find inherited node") end return cf(k, n, p, t) end; '
                  '_w = ns.Kit.Window("w3", "x"); _b = ns.Kit.Button(P, "primary", "Post"); '
                  '_s = ns.Kit.Button(P, "secondary", "Skip"); _f = ns.Kit.MoneyField(P, {}); _q = ns.Kit.QtyField(P, {}); '
                  '_t = ns.Kit.Table(P, { { key = "a", title = "A", width = 40 } }, 2)')
        self.assertEqual(self.ev('_w._template'), 'BackdropTemplate')
        self.assertIsNotNone(self.ev('_w._backdrop'))                                  # a dark background
        self.assertEqual(self.ev('_w.close._tex'), 'Interface\\Buttons\\UI-Panel-MinimizeButton-Up')
        for b in ('_b', '_s'):
            self.assertEqual(self.ev('%s._fonts.normal' % b), 'GameFontNormal')       # SetText has a font
            self.assertEqual(self.ev('%s._text' % b), {'_b': 'Post', '_s': 'Skip'}[b])
        for k in ('gold', 'silver', 'copper'):
            self.assertEqual(self.ev('_f.boxes.%s._font' % k), 'ChatFontNormal')
        self.assertEqual(self.ev('_q.box._font'), 'ChatFontNormal')
        self.assertEqual(self.ev('_t.bar.up._tex'), 'Interface\\Buttons\\UI-ScrollBar-ScrollUpButton-Up')
        self.assertEqual(self.ev('#_said'), 0)

    def test_a_missing_template_falls_back_to_the_next_native_one(self):
        self.run_('local cf = CreateFrame; CreateFrame = function(k, n, p, t) '
                  'if t == "PortraitFrameTemplate" or t == "UIMenuButtonStretchTemplate" then error("Couldn\'t find inherited node") end '
                  'return cf(k, n, p, t) end; '
                  '_w = ns.Kit.Window("w2", "x"); _s = ns.Kit.Button(P, "secondary", "Skip")')
        self.assertEqual(self.ev('_w._template'), 'ButtonFrameTemplate')
        self.assertEqual(self.ev('_s._template'), 'UIPanelButtonTemplate')

    # ---------------------------------------------------------------- colours and money

    def test_colours_come_from_the_game(self):
        self.run_('local function fo(r, g, b) local f = CreateFrame("Frame"); f.GetTextColor = function() return r, g, b end; return f end; '
                  'GameFontNormal = fo(0.9, 0.8, 0.1); GameFontDisable = fo(0.4, 0.4, 0.4); GameFontHighlight = fo(0.95, 0.95, 0.95)')
        self.assertEqual(tuple(round(x, 2) for x in self.ev('{ ns.Kit.color("gold") }').values()), (0.9, 0.8, 0.1))
        self.assertEqual(tuple(round(x, 2) for x in self.ev('{ ns.Kit.color("grey") }').values()), (0.4, 0.4, 0.4))
        self.assertEqual(tuple(round(x, 2) for x in self.ev('{ ns.Kit.color("white") }').values()), (0.95, 0.95, 0.95))
        self.run_('C_Item.GetItemQualityColor = function(q) return 0.1, 0.2, 0.3, "ff" end')
        self.assertEqual(tuple(round(x, 2) for x in self.ev('{ ns.Kit.color("quality", 2) }').values()), (0.1, 0.2, 0.3))
        self.run_('C_Item.GetItemQualityColor = nil')
        self.assertEqual(tuple(round(x, 2) for x in self.ev('{ ns.Kit.color("quality", 2) }').values()), (0.12, 1.0, 0.0))
        # without the font objects (the fake): the game's own values
        self.run_('GameFontNormal, GameFontDisable, GameFontHighlight = nil, nil, nil')
        self.assertEqual(tuple(round(x, 2) for x in self.ev('{ ns.Kit.color("gold") }').values()), GOLD)

    def test_money_omits_leading_zero_units_and_pads_the_lower_ones(self):
        self.run_('_m = ns.Kit.Money(P)')
        for copper, text in ((70, '70c'), (105, '1s 05c'), (20000, '2g'), (10005, '1g 05c'), (123456, '12g 34s 56c'),
                             (0, '0c')):
            self.run_('_m:SetValue(%d)' % copper)
            self.assertEqual(plain(self.ev('_m._text')), text, copper)
            self.assertEqual(self.colour(self.ev('_m')), WHITE)
        self.run_('_m:SetValue(-70)')                                                 # plain: the sign, no colour
        self.assertEqual((plain(self.ev('_m._text')), self.colour(self.ev('_m'))), ('-70c', WHITE))
        self.run_('_m:SetValue(nil)')
        self.assertEqual(self.ev('_m._text'), '')
        self.assertEqual(self.ev('_m._justify'), 'RIGHT')
        self.assertEqual(plain(self.ev('ns.coins(105)')), '1s 5c')               # the tooltips keep their format

    def test_signed_money_is_green_or_red_and_muted_money_grey(self):
        self.run_('_s = ns.Kit.Money(P, { signed = true }); _m = ns.Kit.Money(P, { muted = true })')
        self.run_('_s:SetValue(12345)')
        self.assertEqual(plain(self.ev('_s._text')), '+1g 23s 45c')
        self.assertEqual(self.colour(self.ev('_s')), (0.1, 1.0, 0.1))
        self.run_('_s:SetValue(-2500)')
        self.assertEqual(plain(self.ev('_s._text')), '-25s')
        self.assertEqual(self.colour(self.ev('_s')), (1.0, 0.1, 0.1))
        self.run_('_s:SetValue(0)')
        self.assertEqual(plain(self.ev('_s._text')), '0c')
        self.assertEqual(self.colour(self.ev('_s')), WHITE)
        self.run_('_m:SetValue(4520)')
        self.assertEqual(plain(self.ev('_m._text')), '45s 20c')
        self.assertEqual(self.colour(self.ev('_m')), GREY)

    # ---------------------------------------------------------------- buttons

    def test_a_disabled_button_says_why_in_its_tooltip(self):
        self.run_('_b = ns.Kit.Button(P, "primary", "Post"); _n = 0; _b:SetScript("OnClick", function() _n = _n + 1 end)')
        self.assertEqual(self.ev('_b._text'), 'Post')
        self.run_('click(_b)')
        self.assertEqual(self.ev('_n'), 1)
        self.run_('_b:SetDisabled("Scan first.")')
        self.assertFalse(self.ev('_b._enabled'))
        self.run_('_b._h.OnEnter(_b)')
        lines = self.tip()
        self.assertEqual(lines[0][0], 'Post')
        self.assertEqual(tuple(round(x, 2) for x in lines[0][1:4]), WHITE)          # first line white
        self.assertEqual(lines[1][0], 'Scan first.')
        self.assertEqual(tuple(round(x, 2) for x in lines[1][1:4]), GREY)           # then grey
        self.assertTrue(self.ev('GameTooltip._shown'))
        self.run_('_b._h.OnLeave(_b)')
        self.assertFalse(self.ev('GameTooltip._shown'))
        self.run_('_b:SetDisabled(nil); GameTooltip._lines = {}; _b._h.OnEnter(_b)')
        self.assertTrue(self.ev('_b._enabled'))
        self.assertEqual(self.tip(), [])                                              # enabled: no reason to give

    # ---------------------------------------------------------------- side list

    def test_side_list_sections_rows_and_selection(self):
        self.run_('_l = ns.Kit.SideList(P); _sel = {}; _l.onSelect = function(id) _sel[#_sel + 1] = id end; '
                  '_l:SetItems({ { section = "Lists" }, { id = "watch", name = "Watch", count = 12 }, '
                  '{ id = "bags", name = "Bags", count = 34 }, { section = "Gear" }, { id = "gear", name = "Gear in bags" } })')
        rows = self.ev('_l.rows')
        head = rows[1]
        self.assertEqual(head.label._text, 'LISTS')
        self.assertEqual(head.label._font, 'GameFontNormalSmall')
        self.assertEqual(rows[2].label._font, 'GameFontHighlight')
        self.assertEqual(self.colour(head.label), GOLD)
        self.assertEqual((rows[2].label._text, rows[2].count._text), ('Watch', '12'))
        self.assertEqual(self.colour(rows[2].count), GREY)
        self.assertEqual(rows[2].count._justify, 'RIGHT')
        self.assertEqual(rows[2].count._template, 'NumberFontNormalSmall')             # numbers line up
        self.assertEqual(rows[5].count._text, '')
        self.assertEqual(rows[2]._height, 20)
        self.run_('_l:Select("bags")')
        self.assertTrue(rows[3].bar._shown and rows[3].sel._shown)
        self.assertEqual(rows[3].bar._width, 3)
        self.assertFalse(rows[2].bar._shown or rows[2].sel._shown)
        self.assertEqual(list(self.ev('_sel').values()), [])                          # Select itself does not call back
        self.run_('click(_l.rows[5])')
        self.assertEqual(list(self.ev('_sel').values()), ['gear'])
        self.assertTrue(rows[5].bar._shown)
        self.assertFalse(rows[3].bar._shown)
        self.assertFalse(head.bar._shown)

    def test_a_side_list_row_may_carry_a_tooltip(self):
        self.run_('_l = ns.Kit.SideList(P); _l:SetItems({ { section = "Other" }, '
                  '{ id = "vendor", name = "Vendor pays more", count = 2, tip = "Why it is here." }, '
                  '{ id = "hidden", name = "Hidden" } })')
        rows = self.ev('_l.rows')
        rows[2]._h.OnEnter(rows[2])
        self.assertEqual(self.tip(), [('Vendor pays more', 1.0, 1.0, 1.0), ('Why it is here.', 0.5, 0.5, 0.5)])
        self.run_('GameTooltip._lines = {}')
        rows[3]._h.OnEnter(rows[3])
        self.assertEqual(self.tip(), [])                                               # no tip: no tooltip
        rows[1]._h.OnEnter(rows[1])
        self.assertEqual(self.tip(), [])

    # ---------------------------------------------------------------- table

    def table(self, n=16, visible=10):
        self.run_('_cols = { { key = "name", title = "Item", icon = true, width = 160 }, '
                  '{ key = "qty", title = "Qty", align = "RIGHT", width = 40 }, '
                  '{ key = "price", title = "Price", align = "RIGHT", width = 100, money = true }, '
                  '{ key = "net", title = "Net", align = "RIGHT", width = 100, money = true, signed = true } }; '
                  '_t = ns.Kit.Table(P, _cols, %d); _clicked = {}; '
                  '_t.onRowClick = function(row, i) _clicked[#_clicked + 1] = row.name; _t:Select(row) end; _rows = {}; '
                  'for i = 1, %d do _rows[i] = { name = "item" .. string.char(96 + i), qty = (i * 7) %% 11, '
                  'price = i * 105, net = (i %% 2 == 0) and -i * 10 or i * 10, icon = 1000 + i, quality = 2 } end; '
                  '_rows[1].state = "done"; _rows[2].state = "current"; _t:SetRows(_rows)' % (visible, n))

    def shown_names(self):
        return [r.cells.name._text if r._shown else None for r in self.ev('_t.rows').values()]

    def test_table_header_is_small_upper_case_dimmed_gold_with_one_gold_line(self):
        self.table()
        h = self.ev('_t.heads')
        self.assertEqual([h[i].label._text for i in (1, 2, 3, 4)], ['ITEM', 'QTY', 'PRICE', 'NET'])
        self.assertEqual(h[1].label._template, 'GameFontNormalSmall')
        dim = self.colour(h[1].label)
        self.assertTrue(all(dim[i] < GOLD[i] or GOLD[i] == 0 for i in range(3)) and dim[0] > 0.5, dim)
        self.assertEqual(h[2].label._justify, 'RIGHT')
        self.assertEqual(h[1].label._justify, 'LEFT')
        line = self.ev('_t.line')
        self.assertEqual(line._height, 1)
        self.assertEqual(tuple(round(x, 2) for x in list(line._colortex.values())[:3]), GOLD)

    def test_table_rows_icons_alternate_shading_and_numbers_right(self):
        self.table()
        r1, r2 = self.ev('_t.rows[1]'), self.ev('_t.rows[2]')
        self.assertEqual(r1._height, 20)
        self.assertEqual((r1.icon._width, r1.icon._height), (16, 16))
        self.assertEqual(r1.icon._tex, 1001)
        self.assertFalse(r1.alt._shown)
        self.assertTrue(r2.alt._shown)
        self.assertEqual(r1.cells.qty._justify, 'RIGHT')
        self.assertEqual(r1.cells.qty._template, 'NumberFontNormal')
        self.assertEqual(r1.cells.name._template, 'GameFontHighlight')
        self.assertEqual(plain(r2.cells.price._text), '2s 10c')
        self.assertEqual(plain(r2.cells.net._text), '-20c')
        self.assertEqual(self.colour(r2.cells.name), (0.12, 1.0, 0.0))             # quality colour

    def test_table_row_states_done_current_selected(self):
        self.table()
        r1, r2, r3 = self.ev('_t.rows[1]'), self.ev('_t.rows[2]'), self.ev('_t.rows[3]')
        # done: grey text, a grey check in the first column, the icon greyed
        self.assertTrue(r1.check._shown)
        self.assertTrue(r1.check._desat)
        self.assertFalse(r1.cur._shown)
        self.assertEqual(self.colour(r1.cells.name), GREY)
        self.assertEqual(self.colour(r1.cells.qty), GREY)
        self.assertEqual(self.colour(r1.cells.price), GREY)
        self.assertTrue(r1.icon._desat)
        # current: the arrow in the first column, normal colours
        self.assertTrue(r2.cur._shown)
        self.assertFalse(r2.check._shown)
        self.assertEqual(self.colour(r2.cells.name), (0.12, 1.0, 0.0))
        self.assertFalse(r2.icon._desat)
        # selected: lighter background, by a click
        self.assertFalse(r3.sel._shown)
        self.run_('click(_t.rows[3])')
        self.assertEqual(list(self.ev('_clicked').values()), ['itemc'])
        self.assertTrue(r3.sel._shown)
        self.assertFalse(r2.sel._shown)
        self.assertTrue(self.ev('_t.rows[3]._hlt') is not None)                       # hover: a light highlight

    def test_table_sorts_by_header_click_with_an_arrow(self):
        self.table()
        self.assertEqual(self.shown_names()[:3], ['itema', 'itemb', 'itemc'])           # unsorted: the given order
        self.assertFalse(self.ev('_t.heads[3].arrow._shown'))
        self.run_('click(_t.heads[2])')                                                # Qty, ascending
        qty = [int(self.ev('_t.rows[%d].cells.qty._text' % i)) for i in range(1, 11)]
        self.assertEqual(qty, sorted(qty))
        self.assertTrue(self.ev('_t.heads[2].arrow._shown'))
        self.assertFalse(self.ev('_t.heads[1].arrow._shown'))
        up = list(self.ev('_t.heads[2].arrow._coord').values())
        self.run_('click(_t.heads[2])')                                                # again: descending
        qty = [int(self.ev('_t.rows[%d].cells.qty._text' % i)) for i in range(1, 11)]
        self.assertEqual(qty, sorted(qty, reverse=True))
        down = list(self.ev('_t.heads[2].arrow._coord').values())
        self.assertNotEqual(up, down)                                                  # the arrow turned
        self.run_('click(_t.heads[3])')                                                # money: by value
        self.assertEqual(self.shown_names()[:2], ['itema', 'itemb'])
        self.run_('click(_t.heads[3])')
        self.assertEqual(self.shown_names()[:2], ['itemp', 'itemo'])
        self.run_('click(_t.heads[1])')                                                # text
        self.assertEqual(self.shown_names()[:2], ['itema', 'itemb'])
        self.run_('_rows[3].state = "done"; _t:SetRows(_rows)')                       # new rows keep the sort
        self.assertEqual(self.shown_names()[:2], ['itema', 'itemb'])
        self.assertTrue(self.ev('_t.heads[1].arrow._shown'))

    def test_table_scrolls_with_the_wheel_and_a_scroll_bar_once_rows_overflow(self):
        self.table(n=16, visible=10)
        bar = self.ev('_t.bar')
        self.assertTrue(bar._shown)
        self.assertEqual(tuple(self.ev('{ _t.bar:GetMinMaxValues() }').values()), (0, 6))
        self.run_('_t._h.OnMouseWheel(_t, -1)')                                        # down one row
        self.assertEqual(self.shown_names()[0], 'itemb')
        self.assertEqual(self.ev('_t.bar:GetValue()'), 1)
        self.run_('for i = 1, 20 do _t._h.OnMouseWheel(_t, -1) end')
        self.assertEqual(self.shown_names()[0], 'itemg')                               # never past the end
        self.assertEqual(self.shown_names()[-1], 'itemp')
        self.run_('_t.bar:SetValue(2)')                                                # dragging the bar
        self.assertEqual(self.shown_names()[0], 'itemc')
        self.assertFalse(self.ev('_t.rows[1].alt._shown'))                             # 3rd data row: not shaded
        self.assertTrue(self.ev('_t.rows[2].alt._shown'))
        self.run_('_t:SetRows({ _rows[1], _rows[2], _rows[3] })')
        self.assertFalse(self.ev('_t.bar._shown'))
        self.assertEqual(self.shown_names(), ['itema', 'itemb', 'itemc'] + [None] * 7)

    # ---------------------------------------------------------------- switch, card, status, progress, empty

    def test_switch_selected_word_is_gold_and_underlined(self):
        self.run_('_w = ns.Kit.Switch(P, { { id = "queue", label = "Queue" }, { id = "lots", label = "Lots" } }); '
                  '_got = {}; _w.onSelect = function(id) _got[#_got + 1] = id end')
        q, l = self.ev('_w.words[1]'), self.ev('_w.words[2]')
        self.assertTrue(q.line._shown)                                                 # the first is selected
        self.assertFalse(l.line._shown)
        self.assertEqual(self.colour(q.label), GOLD)
        self.assertEqual(self.colour(l.label), GREY)
        self.assertIsNone(q._template)                                                 # words, not buttons or tabs
        self.run_('click(_w.words[2])')
        self.assertEqual(list(self.ev('_got').values()), ['lots'])
        self.assertTrue(l.line._shown)
        self.assertFalse(q.line._shown)
        self.assertEqual(self.colour(l.label), GOLD)
        self.assertEqual(self.ev('_w.selected'), 'lots')
        self.run_('_w:Select("queue")')
        self.assertEqual(self.colour(q.label), GOLD)
        self.assertEqual(list(self.ev('_got').values()), ['lots'])

    def test_item_card(self):
        self.run_('_c = ns.Kit.ItemCard(P); _c:SetItem(10938); _c:SetStatus("ready", "on"); '
                  '_c:SetFields({ { label = "Price", value = 105, money = true }, { label = "Stack", value = "20" }, '
                  '{ label = "Deposit", value = 70, money = true } }); _c:SetYouGet(12345)')
        c = self.ev('_c')
        self.assertEqual(c._template, 'InsetFrameTemplate')
        self.assertEqual((c.icon._width, c.icon._height), (32, 32))
        self.assertEqual(c.icon._tex, 11938)
        self.assertEqual(c.name._text, 'Lesser Magic Essence')
        self.assertEqual(self.colour(c.name), (0.12, 1.0, 0.0))
        self.assertEqual(c.status.label._text, 'ready')                               # plain words, as given
        self.assertEqual([c.cells[i].label._text for i in (1, 2, 3)], ['Price:', 'Stack:', 'Deposit:'])
        self.assertEqual(plain(c.cells[1].money._text), '1s 05c')
        self.assertEqual(c.cells[2].value._text, '20')
        self.run_('_c:SetFields({ { label = "Stack", value = 20 } })')
        self.assertEqual(self.ev('_c.cells[1].value._font'), 'NumberFontNormal')
        self.assertFalse(self.ev('_c.cells[2]._shown'))
        self.assertFalse(c.cells[4]._shown)
        self.assertEqual(self.colour(c.cells[1].label), GREY)
        self.assertEqual(c.youGetLabel._text, self.L('ui', 'youGet'))
        self.assertEqual(c.youGet._template, 'GameFontHighlightLarge')               # the only larger text
        self.assertEqual(plain(c.youGet._text), '1g 23s 45c')
        self.assertEqual(c.edit.kitKind, 'Button')
        self.assertEqual(c.edit._template, 'UIMenuButtonStretchTemplate')
        self.run_('_cached[2770] = false; _c:SetItem(2770)')                           # not loaded yet: its id
        self.assertEqual(self.ev('_c.name._text'), '2770')

    def test_status_is_a_short_plain_label_coloured_by_tone_with_a_tooltip(self):
        self.run_('_s = ns.Kit.Status(P, "Below your minimum", "warn", "A vendor pays more.")')
        s = self.ev('_s')
        self.assertEqual(s.label._text, 'Below your minimum')                          # as given: no upper case
        self.assertEqual(s.label._template, 'GameFontHighlightSmall')
        self.assertEqual(self.colour(s.label), (1.0, 0.5, 0.25))                       # orange: a warning
        self.run_('GameTooltip._lines = {}; _s._h.OnEnter(_s)')
        self.assertEqual([x[0] for x in self.tip()], ['Below your minimum', 'A vendor pays more.'])
        self.assertEqual(tuple(round(v, 2) for v in self.tip()[1][1:4]), GREY)
        self.run_('_s._h.OnLeave(_s)')
        self.assertFalse(self.ev('GameTooltip._shown'))
        self.run_('_s:Set("Posted", "off")')
        self.assertEqual((s.label._text, self.colour(s.label)), ('Posted', GREY))
        self.run_('GameTooltip._lines = {}; _s._h.OnEnter(_s)')
        self.assertEqual(self.tip(), [])                                               # no tooltip text: none
        self.run_('_s:Set("Ready to post", "on")')
        self.assertEqual((s.label._text, self.colour(s.label)), ('Ready to post', WHITE))
        self.run_('_s:Set("Idle")')
        self.assertEqual((s.label._text, self.colour(s.label)), ('Idle', GREY))

    def test_progress_bar(self):
        self.run_('_g = ns.Kit.Progress(P); _g:Set(1, 7, "Posted 1 / 7")')
        g = self.ev('_g')
        self.assertEqual(g._height, 20)                                                # flat, 20 px, body text
        self.assertEqual(g.text._template, 'GameFontHighlight')
        self.assertEqual(tuple(self.ev('{ _g:GetMinMaxValues() }').values()), (0, 7))
        self.assertEqual(self.ev('_g:GetValue()'), 1)
        self.assertEqual(g.text._text, 'Posted 1 / 7')
        self.assertEqual(g.text._justify, 'CENTER')
        self.run_('_g:Set(0, 0)')
        self.assertEqual(tuple(self.ev('{ _g:GetMinMaxValues() }').values()), (0, 1))
        self.assertEqual(g.text._text, self.L('ui', 'progress') % (0, 0))            # the default text: ns.L
        self.run_('_e = ns.Kit.EmptyState(P, nil, "t", "s", "b")')
        self.assertEqual(self.ev('_e.status.label._text'), self.L('ui', 'idle'))
        self.run_('local ui = ns.L.ui; ns.L.ui = nil; _e = ns.Kit.EmptyState(P, nil, "t", "s", "b"); '
                  '_g:Set(1, 2); ns.L.ui = ui')                                          # without the texts
        self.assertEqual(self.ev('_e.status.label._text'), 'Idle')
        self.assertEqual(self.ev('_g.text._text'), '1 / 2')

    def test_empty_state(self):
        self.run_('_n = 0; _e = ns.Kit.EmptyState(P, "idle", "Nothing to sell", "None in bags.", "Show all bags", '
                  'function() _n = _n + 1 end)')
        e = self.ev('_e')
        self.assertEqual(e._template, 'InsetFrameTemplate')
        self.assertEqual((e.status.label._text, self.colour(e.status.label)), ('idle', GREY))
        self.assertEqual(e.title._template, 'GameFontHighlight')                     # body size
        self.assertEqual(e.text._text, 'None in bags.')
        self.assertEqual(self.colour(e.text), GREY)
        self.assertEqual(e.button._text, 'Show all bags')
        self.run_('click(_e.button)')
        self.assertEqual(self.ev('_n'), 1)

    # ---------------------------------------------------------------- fields

    def test_money_field_enter_applies_esc_restores(self):
        self.run_('_ap, _cn = {}, 0; _f = ns.Kit.MoneyField(P, { onApply = function(v) _ap[#_ap + 1] = v end, '
                  'onCancel = function() _cn = _cn + 1 end }); _f:SetValue(12345)')
        B = lambda k: self.ev('_f.boxes.%s._text' % k)
        self.assertEqual((B('gold'), B('silver'), B('copper')), ('1', '23', '45'))
        self.assertTrue(self.ev('_f.boxes.copper._shown'))                            # Forever: copper
        self.run_('type_in(_f.boxes.gold, "5"); type_in(_f.boxes.silver, "1"); _f.boxes.silver._h.OnEscapePressed(_f.boxes.silver)')
        self.assertEqual((B('gold'), B('silver'), B('copper')), ('1', '23', '45'))     # everything restored
        self.assertEqual((self.ev('_cn'), len(self.ev('_ap'))), (1, 0))
        self.assertFalse(self.ev('_f.boxes.silver._focus'))
        self.run_('type_in(_f.boxes.gold, "5"); _f.boxes.gold._h.OnEnterPressed(_f.boxes.gold)')
        self.assertEqual(list(self.ev('_ap').values()), [52345])
        self.assertEqual(self.ev('_f:GetValue()'), 52345)
        self.run_('type_in(_f.boxes.copper, "9"); _f.boxes.copper._h.OnEscapePressed(_f.boxes.copper)')
        self.assertEqual(B('copper'), '45')                                            # back to what Enter applied
        self.run_('_f:SetValue(nil)')
        self.assertEqual((B('gold'), B('silver'), B('copper')), ('', '', ''))
        self.assertIsNone(self.ev('_f:GetValue()'))

    def test_money_field_hides_copper_on_retail(self):
        self.run_('WOW_PROJECT_ID = 1; _ap = {}; _f = ns.Kit.MoneyField(P, { onApply = function(v) _ap[#_ap + 1] = v end }); '
                  '_f:SetValue(12345)')
        self.assertFalse(self.ev('_f.boxes.copper._shown'))
        self.assertFalse(self.ev('_f.icons.copper._shown'))
        self.assertEqual(self.ev('_f.boxes.silver._text'), '23')
        self.run_('_f.boxes.gold._h.OnEnterPressed(_f.boxes.gold)')
        self.assertEqual(list(self.ev('_ap').values()), [12300])                       # whole silver only

    def test_quantity_field_with_max(self):
        self.run_('_ap, _cn = {}, 0; _q = ns.Kit.QtyField(P, { max = 40, onApply = function(v) _ap[#_ap + 1] = v end, '
                  'onCancel = function() _cn = _cn + 1 end }); _q:SetValue(20)')
        self.assertEqual(self.ev('_q.box._text'), '20')
        self.assertEqual(self.ev('_q.max._text'), self.L('ui', 'max'))
        self.assertEqual(self.ev('_q.max.kitKind'), 'Button')
        self.run_('type_in(_q.box, "33"); _q.box._h.OnEscapePressed(_q.box)')
        self.assertEqual((self.ev('_q.box._text'), self.ev('_cn')), ('20', 1))
        self.run_('type_in(_q.box, "30"); _q.box._h.OnEnterPressed(_q.box)')
        self.assertEqual(list(self.ev('_ap').values()), [30])
        self.run_('click(_q.max)')
        self.assertEqual(self.ev('_q.box._text'), '40')
        self.assertEqual(list(self.ev('_ap').values()), [30, 40])
        self.run_('_q:SetMax(nil)')
        self.assertFalse(self.ev('_q.max._enabled'))

    def test_fields_show_numbers_on_the_left_and_say_when_the_player_types(self):
        # 8d B: the owner's call: the numbers in the boxes are left-justified; opts.onChange(value) on every typed change
        self.run_('_ch = {}; _f = ns.Kit.MoneyField(P, { onChange = function(v) _ch[#_ch + 1] = v end }); '
                  '_q = ns.Kit.QtyField(P, { max = 40, onChange = function(v) _ch[#_ch + 1] = v end }); '
                  '_f:SetValue(12345); _q:SetValue(3)')
        for k in ('gold', 'silver', 'copper'):
            self.assertEqual(self.ev('_f.boxes.%s._justify' % k), 'LEFT', k)
        self.assertEqual(self.ev('_q.box._justify'), 'LEFT')
        self.assertEqual(len(self.ev('_ch')), 0)                                       # SetValue is not typing
        self.run_('type_in(_f.boxes.silver, "5"); _f.boxes.silver._h.OnTextChanged(_f.boxes.silver, false); '
                  'type_in(_q.box, "7")')
        self.assertEqual(list(self.ev('_ch').values()), [10545, 7])                    # typed only, as a value

    # ---------------------------------------------------------------- window

    def test_window_moves_remembers_its_position_and_has_a_close_button(self):
        self.run_('_w = ns.Kit.Window("kitTest", "Title", 400, 300)')
        w = self.ev('_w')
        self.assertFalse(w._shown)                                                    # opened by its owner
        self.assertEqual(w.titleText._text, 'Title')
        self.assertTrue(self.ev('_w._movable'))
        self.run_('_w:Open()')
        self.assertTrue(self.ev('_w._shown'))
        self.run_('_w.GetPoint = function() return "TOPLEFT", UIParent, "BOTTOMLEFT", 120, 640 end; '
                  '_w._h.OnDragStart(_w); _w._h.OnDragStop(_w)')
        self.assertEqual(list(self.ev('FMITrackerDB.opt.pos.kitTest').values()), ['TOPLEFT', 'BOTTOMLEFT', 120, 640,
                                                                                400, 300])
        self.run_('_w2 = ns.Kit.Window("kitTest", "Again")')                         # the next session
        pts = [list(p.values()) for p in self.ev('_w2._points').values()]
        self.assertEqual(pts[-1][0], 'TOPLEFT')
        self.assertEqual(pts[-1][2:], ['BOTTOMLEFT', 120, 640])
        self.run_('click(_w.close)')
        self.assertFalse(self.ev('_w._shown'))
        self.assertIsNone(self.ev('UISpecialFrames'))                                  # Esc would need a global name

    def test_a_window_resizes_from_its_grip_within_bounds_and_remembers_its_size(self):
        self.run_('_w = ns.Kit.Window("kitSize", "T", 400, 300, { minWidth = 400, minHeight = 300, maxWidth = 800, '
                  'maxHeight = 600 })')
        w = self.ev('_w')
        self.assertTrue(w._resizable)
        self.assertEqual(list(w._bounds.values()), [400, 300, 800, 600])
        g = w.grip
        self.assertEqual((g._width, g._height), (16, 16))
        self.assertEqual(g._tex, 'Interface\\ChatFrame\\UI-ChatIM-SizeGrabber-Up')
        self.run_('_w._sized = nil; _w.StartSizing = function(self, c) self._sizing = c end; '
                  '_w.GetPoint = function() return "TOPLEFT", UIParent, "BOTTOMLEFT", 100, 700 end')
        self.run_('_w.grip._h.OnMouseDown(_w.grip, "LeftButton")')
        self.assertEqual(self.ev('_w._sizing'), 'BOTTOMRIGHT')
        self.run_('_w:SetSize(640, 480); _w.grip._h.OnMouseUp(_w.grip, "LeftButton")')
        self.assertEqual(list(self.ev('FMITrackerDB.opt.pos.kitSize').values()), ['TOPLEFT', 'BOTTOMLEFT', 100, 700,
                                                                                640, 480])
        self.run_('_w2 = ns.Kit.Window("kitSize", "T", 400, 300, { minWidth = 400, minHeight = 300 })')
        self.assertEqual((self.ev('_w2._width'), self.ev('_w2._height')), (640, 480))  # restored
        self.run_('FMITrackerDB.opt.pos.kitSize[5] = 100; _w3 = ns.Kit.Window("kitSize", "T", 400, 300, '
                  '{ minWidth = 400, minHeight = 300 })')
        self.assertEqual(self.ev('_w3._width'), 400)                                     # never below the minimum

    def flex_table(self):
        self.run_('_t = ns.Kit.Table(P, { { key = "name", title = "Item", icon = true, flex = true, width = 120 }, '
                  '{ key = "qty", title = "Qty", align = "RIGHT", width = 32 }, '
                  '{ key = "price", title = "Price", align = "RIGHT", money = true }, '
                  '{ key = "pct", title = "% usual", align = "RIGHT", width = 32 }, '
                  '{ key = "get", title = "You get", align = "RIGHT", money = true } }, 4); '
                  '_rows = {}; for i = 1, 12 do _rows[i] = { name = "item" .. i, qty = i, price = i * 1234567, pct = i, '
                  'get = i * 99 } end; _t:SetRows(_rows); _t:SetSize(600, 24 + 4 * 20); ns.Kit.flush()')
        cols = self.ev('_t.columns')
        return [cols[i] for i in range(1, 6)]

    def test_table_columns_never_run_together_and_money_never_truncates(self):
        cols = self.flex_table()
        heads = self.ev('_t.heads')
        for a, b in zip(cols, cols[1:]):
            self.assertGreaterEqual(b.x - (a.x + a.w), 12)                               # padding between columns
        for i, c in enumerate(cols, 1):
            h = heads[i]
            self.assertLessEqual(h.label.GetStringWidth(h.label) + 12, c.w, c.title)     # header + arrow fit
            pts = list(list(h._points.values())[-1].values())
            self.assertEqual(pts[1:3], [c.x, 0])                                          # header over its cells
        r = self.ev('_t.rows[1]')
        for key in ('price', 'get'):
            c = [c for c in cols if c.key == key][0]
            widest = max(r.cells[key].GetStringWidth(r.cells[key]) for r in self.ev('_t.rows').values())
            self.assertGreaterEqual(c.w, widest, key)                                    # the widest value fits
        self.run_('_t:Scroll(8)')                                                        # the widest rows in sight
        for rr in self.ev('_t.rows').values():
            for c in cols:
                if c.money:
                    self.assertLessEqual(rr.cells[c.key].GetStringWidth(rr.cells[c.key]), c.w)
        last = cols[-1]
        self.assertLessEqual(last.x + last.w, 600 - 20)                                  # the scroll bar stays outside
        flex = cols[0]
        self.assertEqual(flex.x + flex.w + 12, cols[1].x)

    def test_a_flexible_column_takes_the_extra_width_and_the_table_shows_more_rows_when_taller(self):
        cols = self.flex_table()
        w0 = cols[0].w
        others = [(c.x - cols[0].w, c.w) for c in cols[1:]]
        self.assertEqual(sum(1 for r in self.ev('_t.rows').values() if r._shown), 4)
        self.run_('_t:SetSize(800, 24 + 8 * 20); ns.Kit.flush()')
        cols = self.ev('_t.columns')
        cols = [cols[i] for i in range(1, 6)]
        self.assertEqual(cols[0].w, w0 + 200)                                            # the item name takes it
        self.assertEqual([(c.x - cols[0].w, c.w) for c in cols[1:]], others)             # the rest stay fixed
        self.assertEqual(sum(1 for r in self.ev('_t.rows').values() if r._shown), 8)
        self.assertEqual(tuple(self.ev('{ _t.bar:GetMinMaxValues() }').values()), (0, 4))
        r = self.ev('_t.rows[8]')
        pts = list(list(r.cells.qty._points.values())[-1].values())
        self.assertEqual(pts[1], cols[1].x)                                              # new rows aligned too

    def test_resize_redraws_are_throttled_and_flushed_when_sizing_stops(self):
        self.flex_table()
        self.run_('_t.draws, _t.fits = 0, 0')
        self.run_('for i = 1, 30 do _t:SetSize(600, 104 + i * 4); if _t._h.OnUpdate then _t._h.OnUpdate(_t, 0.016) end end')
        self.assertLessEqual(self.ev('_t.draws'), 10)                                   # ~every 0.05 s, not 30 times
        self.assertGreater(self.ev('_t.draws'), 0)
        self.assertEqual(self.ev('_t.fits'), 0)                                          # only the height changed
        self.run_('_t.draws = 0; for i = 1, 30 do _t:SetSize(600 + i * 4, 224) end')    # no frame passed yet
        self.assertEqual(self.ev('_t.draws'), 0)
        self.run_('_w = ns.Kit.Window("kitT", "T", 400, 300); _w.grip._h.OnMouseUp(_w.grip, "LeftButton")')
        self.assertEqual((self.ev('_t.draws'), self.ev('_t.fits')), (1, 1))             # once, when sizing stops
        self.assertEqual(sum(1 for r in self.ev('_t.rows').values() if r._shown), 10)   # (224 - 24) / 20
        cols = self.ev('_t.columns')
        self.assertEqual(cols[2].x, cols[1].w + 12)
        self.assertEqual(cols[1].x + cols[1].w, cols[2].x - 12)
        self.assertIsNone(self.ev('_t._h.OnUpdate'))                                     # the OnUpdate is gone
        self.run_('_w.grip._h.OnMouseUp(_w.grip, "LeftButton")')
        self.assertEqual(self.ev('_t.draws'), 1)                                         # nothing pending: no draw

    def test_the_progress_bar_is_flat(self):
        self.run_('_g = ns.Kit.Progress(P)')
        g = self.ev('_g')
        self.assertEqual(g._bartex, 'Interface\\Buttons\\WHITE8X8')                  # a solid fill, no gradient
        fill = [round(x, 2) for x in list(g._barcolor.values())[:3]]
        self.assertEqual(fill, [round(c * 0.6, 2) for c in GOLD])                        # dimmed game gold
        self.assertEqual(list(g.bg._colortex.values()), [0, 0, 0, 0.4])                  # a flat dark track
        self.assertEqual(len(g.edges), 4)                                                # a 1 px border all round
        for e in g.edges.values():
            self.assertEqual(min(e._width or 99, e._height or 99), 1)
            self.assertEqual([round(x, 2) for x in list(e._colortex.values())], list(self.ev('{ ns.Kit.color("edge") }').values()))
        src = (ROOT / 'UI/Kit.lua').read_text(encoding='utf-8')
        self.assertNotIn('UI-StatusBar', src)

    def test_scroll_arrows_sit_in_their_column_within_the_rows(self):
        self.flex_table()                                                                # 600 wide, 4 rows, 12 data
        self.run_('_t:SetSize(600, 24 + 4 * 20 + 12); ns.Kit.flush()')                   # 12 px more than the rows
        up, down, bar = self.ev('_t.bar.up'), self.ev('_t.bar.down'), self.ev('_t.bar')
        for b in (up, down):
            self.assertEqual((b._width, b._height), (16, 16))
            pts = list(list(b._points.values())[-1].values())
            self.assertEqual(pts[0], 'TOPRIGHT')
            self.assertEqual(pts[-2], 0)                                                 # at the table's right edge
            for tex in (b.GetNormalTexture(b), b.GetPushedTexture(b), b.GetDisabledTexture(b), b.GetHighlightTexture(b)):
                self.assertTrue(self.ev('function(t, b) return t._all == b end')(tex, b))  # its art kept inside
        self.assertEqual(list(list(up._points.values())[-1].values())[-1], -24)          # from the first row
        self.assertEqual(list(list(down._points.values())[-1].values())[-1], -(24 + 4 * 20 - 16))   # to the last one
        for r in self.ev('_t.rows').values():                                            # every row ends left of them
            right = [list(p.values()) for p in r._points.values() if p[1] == 'TOPRIGHT'][-1]
            self.assertLessEqual(right[-2], list(list(up._points.values())[-1].values())[-2] - up._width)
        self.run_('_t:SetSize(600, 24 + 6 * 20); ns.Kit.flush()')                         # follows the row count
        self.assertEqual(list(list(self.ev('_t.bar.down')._points.values())[-1].values())[-1], -(24 + 6 * 20 - 16))

    def test_the_progress_border_is_drawn_above_the_fill_and_below_the_text(self):
        self.run_('_g = ns.Kit.Progress(P)')
        g = self.ev('_g')
        for e in g.edges.values():
            self.assertEqual(e._layer, 'OVERLAY')                                        # the fill is ARTWORK
            self.assertLess(e._sublevel, g.text._sublevel)
        self.assertEqual(g.text._layer, 'OVERLAY')

    def test_a_short_table_keeps_its_scroll_controls_sane(self):
        self.flex_table()
        self.run_('_t:SetSize(600, 24 + 2 * 20); ns.Kit.flush()')                        # 2 rows: arrows, no slider
        self.assertTrue(self.ev('_t.bar.up._shown') and self.ev('_t.bar.down._shown'))
        self.assertFalse(self.ev('_t.bar._shown'))
        self.run_('_t:SetSize(600, 24 + 1 * 20); ns.Kit.flush()')                        # 1 row: the wheel only
        self.assertFalse(self.ev('_t.bar.up._shown') or self.ev('_t.bar.down._shown') or self.ev('_t.bar._shown'))
        self.run_('_t._h.OnMouseWheel(_t, -1)')
        self.assertEqual(self.ev('_t.offset'), 1)
        self.run_('_t:SetSize(600, 24 + 3 * 20); ns.Kit.flush()')
        self.assertTrue(self.ev('_t.bar._shown'))

    def test_a_window_without_resize_limits_does_not_resize(self):
        self.run_('local cf = CreateFrame; CreateFrame = function(k, n, p, t) local f = cf(k, n, p, t); '
                  'if t == "PortraitFrameTemplate" then f.SetResizeBounds = false; f.SetMinResize = false end; return f end; '
                  '_w = ns.Kit.Window("nolimit", "T", 400, 300)')
        self.assertFalse(self.ev('_w.grip._shown'))                                      # no grip: it never shrinks
        self.assertFalse(self.ev('_w._resizable'))

    def test_action_bar_buttons_keep_their_width(self):
        self.run_('_a = ns.Kit.ActionBar(P, { { kind = "secondary", label = "Skip", width = 92 }, '
                  '{ kind = "primary", label = "Post" } })')
        w1, w2 = self.ev('_a.buttons[1]._width'), self.ev('_a.buttons[2]._width')
        self.assertEqual(w1, 92)
        self.run_('_a.buttons[1]:SetLabel("Skip all of them, every one"); _a.buttons[2]:SetLabel("Post anyway, now")')
        self.assertEqual((self.ev('_a.buttons[1]._width'), self.ev('_a.buttons[2]._width')), (w1, w2))
        self.run_('_b = ns.Kit.Button(P, "primary", "x"); _b:SetLabel("a much longer label here")')
        self.assertGreater(self.ev('_b._width'), 80)                                     # other buttons still fit

    def test_a_restored_size_never_exceeds_the_screen(self):
        self.run_('UIParent.GetWidth = function() return 900 end; UIParent.GetHeight = function() return 500 end; '
                  'FMITrackerDB.opt.pos = { big = { "CENTER", "CENTER", 0, 0, 1500, 1100 } }; '
                  '_w = ns.Kit.Window("big", "T", 400, 300, { maxWidth = 2000, maxHeight = 2000 })')
        self.assertEqual((self.ev('_w._width'), self.ev('_w._height')), (900, 500))

    def test_the_old_resize_limits_are_used_without_set_resize_bounds(self):
        self.run_('local cf = CreateFrame; CreateFrame = function(k, n, p, t) local f = cf(k, n, p, t); '
                  'if t == "PortraitFrameTemplate" then f.SetResizeBounds = false; '
                  'f.SetMinResize = function(self, w, h) self._minr = { w, h } end; '
                  'f.SetMaxResize = function(self, w, h) self._maxr = { w, h } end end; return f end; '
                  '_w = ns.Kit.Window("old", "T", 400, 300, { maxWidth = 800, maxHeight = 600 })')
        self.assertEqual(list(self.ev('_w._minr').values()), [400, 300])
        self.assertEqual(list(self.ev('_w._maxr').values()), [800, 600])
        self.assertEqual(self.ev('#_said'), 0)

    def test_done_rows_go_last_under_a_group_label(self):
        self.run_('_t = ns.Kit.Table(P, { { key = "name", title = "Item", width = 120 }, '
                  '{ key = "qty", title = "Qty", align = "RIGHT", width = 32 } }, 6, { doneLabel = "Done" }); '
                  '_t:SetRows({ { name = "a", qty = 3, state = "done" }, { name = "b", qty = 1, state = "current" }, '
                  '{ name = "c", qty = 2 }, { name = "d", qty = 9, state = "done" } })')
        rows = self.ev('_t.rows')
        got = [(r.cells.name._text if not r.group._shown else '#' + r.group._text) for i, r in rows.items()
               if r._shown]
        self.assertEqual(got, ['b', 'c', '#DONE', 'a', 'd'])
        self.assertEqual(rows[3].group._template, 'GameFontNormalSmall')
        self.assertFalse(rows[3].data)                                                   # a label: not a row to click
        self.run_('click(_t.heads[2])')                                                  # sorting stays in each group
        got = [(r.cells.name._text if not r.group._shown else '#') for i, r in self.ev('_t.rows').items() if r._shown]
        self.assertEqual(got, ['b', 'c', '#', 'a', 'd'])
        self.run_('click(_t.heads[2])')
        got = [(r.cells.name._text if not r.group._shown else '#') for i, r in self.ev('_t.rows').items() if r._shown]
        self.assertEqual(got, ['c', 'b', '#', 'd', 'a'])

    def test_action_bar_progress_then_buttons_at_the_right(self):
        self.run_('_n = 0; _a = ns.Kit.ActionBar(P, { { kind = "secondary", label = "Skip" }, '
                  '{ kind = "primary", label = "Post", onClick = function() _n = _n + 1 end } })')
        a = self.ev('_a')
        self.assertEqual(a._height, 24)
        skip, post = a.buttons[1], a.buttons[2]
        self.assertEqual((skip._template, post._template), ('UIMenuButtonStretchTemplate', 'UIPanelButtonTemplate'))
        self.assertEqual(list(post._points[1].values()), ['RIGHT', 0, 0])
        self.assertEqual(list(skip._points[1].values())[0:1] + list(skip._points[1].values())[2:], ['RIGHT', 'LEFT', -8, 0])
        self.assertTrue(self.ev('_a.buttons[1]._points[1][2] == _a.buttons[2]'))
        self.assertTrue(self.ev('_a.progress._points[2][2] == _a.buttons[1]'))         # progress: up to the buttons
        self.assertEqual(a.progress.kitKind, 'Progress')
        self.run_('click(_a.buttons[2])')
        self.assertEqual(self.ev('_n'), 1)

    def bar_points(self, bar='_a'):
        """The bar's anchors; one vertical source only: never a centre point (LEFT, RIGHT, CENTER) with an edge one."""
        pts = {p[1]: list(p.values()) for p in self.ev('%s._points' % bar).values()}
        names = set(pts)
        if names & {'TOP', 'BOTTOM', 'TOPLEFT', 'TOPRIGHT', 'BOTTOMLEFT', 'BOTTOMRIGHT'}:
            self.assertFalse(names & {'LEFT', 'RIGHT', 'CENTER'}, names)            # over-constrained vertically
        return pts

    def test_place_bar_starts_right_of_a_frame_when_one_is_given(self):
        # 8d A: inside the auction house the bar starts right of Blizzard's money display, 12 px clear of it; both
        # edges and the bottom come from the window only (fix round 1: a LEFT point on that frame set the centre too)
        self.run_('_w = CreateFrame("Frame"); _a = ns.Kit.ActionBar(_w, { { kind = "primary", label = "Post" } }); '
                  'ns.Kit.PlaceBar(_w, _a)')
        pts = self.bar_points()
        self.assertEqual(set(pts), {'BOTTOMLEFT', 'BOTTOMRIGHT'})
        self.assertEqual(pts['BOTTOMLEFT'][2:], ['BOTTOMLEFT', 8, 12])
        self.assertTrue(self.ev('_a._points[1][2] == _w and _a._points[2][2] == _w'))
        self.assertEqual(pts['BOTTOMRIGHT'][2:], ['BOTTOMRIGHT', -28, 12])
        # a frame with no rect yet (before the first layout): the window's own left inset
        self.run_('_m = CreateFrame("Frame", nil, _w); ns.Kit.PlaceBar(_w, _a, _m)')
        pts = self.bar_points()
        self.assertEqual(set(pts), {'BOTTOMLEFT', 'BOTTOMRIGHT'})                     # placed again: old anchors gone
        self.assertEqual(pts['BOTTOMLEFT'][2:], ['BOTTOMLEFT', 8, 12])
        # with a rect: its right edge, from the window's left, plus 12
        self.run_('_w.GetLeft = function() return 100 end; _m.GetRight = function() return 220.4 end; '
                  '_w._h.OnShow(_w)')
        pts = self.bar_points()
        self.assertEqual(pts['BOTTOMLEFT'][2:], ['BOTTOMLEFT', 132, 12])
        self.assertTrue(self.ev('_a._points[1][2] == _w and _a._points[2][2] == _w'))
        self.assertEqual(pts['BOTTOMRIGHT'][2:], ['BOTTOMRIGHT', -28, 12])           # the buttons at the right edge
        self.run_('_m.GetRight = function() return 240 end; _w._h.OnSizeChanged(_w, 800, 600)')   # moved: placed again
        self.assertEqual(self.bar_points()['BOTTOMLEFT'][2:], ['BOTTOMLEFT', 152, 12])
        self.assertEqual(self.ev('ns.Kit.MARGIN'), 12)

    # ---------------------------------------------------------------- spacing

    def test_spacing_is_in_multiples_of_four(self):
        allowed = {1, 3}                                                               # the gold line, the gold bar
        for name in ('UI/Kit.lua', 'UI/KitPreview.lua'):
            src = (ROOT / name).read_text(encoding='utf-8')
            for call in re.finditer(r'(?:SetPoint|SetSize|SetWidth|SetHeight)\(([^()]*)\)', src):
                for n in re.findall(r'(?<![\w.\[])-?\d+(?:\.\d+)?(?![\w.])', call.group(1)):
                    v = abs(float(n))
                    self.assertTrue(v % 4 == 0 or v in allowed, '%s: %s' % (name, call.group(0)))

    # ---------------------------------------------------------------- 8c: what the FMI tab needs of the kit

    def test_money_changes_its_kind_and_keeps_its_value(self):
        self.run_('_m = ns.Kit.Money(P); _m:SetValue(105)')
        m = self.ev('_m')
        self.assertEqual(self.colour(m), WHITE)
        self.run_('_m:SetKind("muted")')
        self.assertEqual((m.moneyKind, plain(m._text), self.colour(m)), ('muted', '1s 05c', GREY))
        self.run_('_m:SetKind("signed")')
        self.assertEqual((plain(m._text), self.colour(m)), ('+1s 05c', (0.1, 1.0, 0.1)))
        self.run_('_m:SetKind("plain")')
        self.assertEqual((plain(m._text), self.colour(m)), ('1s 05c', WHITE))

    def test_table_rows_may_mute_their_money(self):
        self.table()
        self.run_('_rows[3].muted = { price = true }; _rows[4].muted = true; _t:SetRows(_rows)')
        r3, r4, r5 = self.ev('_t.rows[3]'), self.ev('_t.rows[4]'), self.ev('_t.rows[5]')
        self.assertEqual(self.colour(r3.cells.price), GREY)                 # an app price before the live search
        self.assertEqual(r3.cells.price.moneyKind, 'muted')
        self.assertEqual(r3.cells.net.moneyKind, 'signed')                  # only the muted key
        self.assertEqual((r4.cells.price.moneyKind, r4.cells.net.moneyKind), ('muted', 'muted'))
        self.assertEqual((r5.cells.price.moneyKind, self.colour(r5.cells.price)), ('plain', WHITE))
        self.run_('_rows[3].muted = nil; _t:SetRows(_rows)')                 # checked: plain again
        self.assertEqual(r3.cells.price.moneyKind, 'plain')

    def test_a_table_column_can_be_hidden_and_the_rest_close_up(self):
        cols = self.flex_table()
        pct = [c for c in cols if c.key == 'pct'][0]
        get = [c for c in cols if c.key == 'get'][0]
        x_get, w_name = get.x, cols[0].w
        self.run_('_t:ShowColumn("pct", false)')
        heads = self.ev('_t.heads')
        self.assertFalse(heads[4]._shown)
        self.assertTrue(heads[5]._shown)
        r = self.ev('_t.rows[1]')
        self.assertFalse(r.cells.pct._shown)
        self.assertTrue(r.cells.get._shown)
        self.assertEqual(get.x, pct.x)                                       # the next column takes its place
        self.assertEqual(cols[0].w, w_name + pct.w + 12)                     # the flexible one the room
        self.run_('_t:ShowColumn("pct", true)')
        self.assertTrue(heads[4]._shown and r.cells.pct._shown)
        self.assertEqual((get.x, cols[0].w), (x_get, w_name))

    def test_item_card_takes_a_shown_name_a_note_and_a_muted_price(self):
        self.run_('_c = ns.Kit.ItemCard(P); _c:SetItem(2041, "Tunic of Westfall of the Bear"); '
                  '_c:SetFields({ { label = "Price", value = 105, money = true, muted = true, note = "85%" }, '
                  '{ label = "Quantity", value = 3 } })')
        c = self.ev('_c')
        self.assertEqual(c.name._text, 'Tunic of Westfall of the Bear')     # a variant's own name
        self.assertEqual(c.icon._tex, 3041)
        cell = c.cells[1]
        self.assertEqual((cell.money.moneyKind, self.colour(cell.money)), ('muted', GREY))
        self.assertEqual((cell.note._text, cell.note._shown), ('85%', True))
        self.assertEqual(cell.note._template, 'GameFontDisableSmall')
        self.assertFalse(c.cells[2].note._shown)
        self.run_('_c:SetFields({ { label = "Price", value = 105, money = true } })')
        self.assertEqual((cell.money.moneyKind, cell.note._shown), ('plain', False))
        self.run_('_c:SetItem(2041)')
        self.assertEqual(self.ev('_c.name._text'), 'Tunic of Westfall')

@unittest.skipIf(R is None, 'lupa is not installed')
class Preview(Base):
    """/fmit kit: every element in every state, on sample data from real item ids."""

    def open(self):
        self.run_('SlashCmdList.FMITRACKER("kit")')
        return self.ev('FMITracker.kitPreview()')

    def test_slash_kit_opens_and_closes_the_preview(self):
        self.assertIsNone(self.ev('FMITracker.kitPreview()'))                          # built on first use
        w = self.open()
        self.assertTrue(w._shown)
        self.assertEqual(w.kitKind, 'Window')
        self.assertEqual(w.titleText._text, self.L('kit', 'title'))
        self.run_('SlashCmdList.FMITRACKER("kit")')
        self.assertFalse(self.ev('FMITracker.kitPreview()._shown'))
        self.run_('SlashCmdList.FMITRACKER("kit")')
        self.assertTrue(self.ev('FMITracker.kitPreview()._shown'))
        self.assertEqual(self.ev('#_said'), 0)

    def test_the_preview_shows_every_element_kind_and_state(self):
        w = self.open()
        parts = self.ev('FMITracker.kitPreview().parts')
        kinds = {self.ev('function(t) return t.kitKind end')(p) for p in parts.values()}
        for k in ('Window', 'Inset', 'Money', 'Button', 'SideList', 'Table', 'Switch', 'ItemCard', 'Status',
                  'MoneyField', 'QtyField', 'Progress', 'EmptyState', 'Text'):
            self.assertIn(k, kinds, k)
        buttons = [p for p in parts.values() if p.kitKind == 'Button']
        for kind in ('primary', 'secondary', 'text'):
            states = {bool(b._enabled) for b in buttons if b.buttonKind == kind}
            self.assertEqual(states, {True, False}, kind)                              # normal and disabled
        words = {p.label._text for p in parts.values() if p.kitKind == 'Status'}
        for st in ('ready', 'checking', 'waiting', 'posted', 'idle'):
            self.assertIn(self.L('kit', st), words, st)                                 # plain words
        self.assertTrue(all(p.tip for p in parts.values() if p.kitKind == 'Status'))   # each with its tooltip
        money = [p for p in parts.values() if p.kitKind == 'Money']
        self.assertTrue({'plain', 'signed', 'muted'} <= {m.moneyKind for m in money})
        signs = {plain(m._text)[:1] for m in money if m.moneyKind == 'signed'}
        self.assertTrue({'+', '-'} <= signs)
        t = w.queue
        rows = t.rows
        self.assertTrue(t.bar._shown)                                                  # enough rows to scroll
        self.assertTrue(any(r.cur._shown for r in rows.values()))                      # the current row
        self.assertTrue(rows[1].icon._tex)                                             # icons
        self.assertTrue(any(r.sel._shown for r in rows.values()))                      # a selection
        self.run_('FMITracker.kitPreview().queue:Scroll(100)')                         # the done rows: at the end
        rows = self.ev('FMITracker.kitPreview().queue.rows')
        self.assertTrue(any(r.check._shown for r in rows.values()))
        self.assertTrue(any(r.bar._shown for r in w.side.rows.values()))               # the side list's selection
        self.assertTrue(w.moneyField.boxes.gold._shown)                                 # fields in edit mode
        for p in parts.values():                                                       # content only inside insets
            if p.kitKind not in ('Window', 'Inset', 'ItemCard', 'EmptyState', 'ActionBar'):
                self.assertFalse(self.ev('function(p, w) return p._parent == w end')(p, w), p.kitKind)

    def test_the_preview_uses_real_items_and_refreshes_when_the_game_loads_them(self):
        self.run_('_cached[4306] = false; _cached[2041] = false')
        w = self.open()
        names = [r.cells.name._text for r in w.queue.rows.values() if r._shown]
        self.assertIn('Copper Ore', names)
        self.assertIn('4306', names)                                                   # not loaded yet: the id
        self.run_('_cached[4306] = nil; _cached[2041] = nil; fire("GET_ITEM_INFO_RECEIVED", 4306, true)')
        names = [r.cells.name._text for r in self.ev('FMITracker.kitPreview().queue.rows').values() if r._shown]
        self.assertIn('Silk Cloth', names)
        self.assertNotIn('4306', names)
        self.assertEqual(self.ev('FMITracker.kitPreview().queue.rows[1].icon._tex'), 1000 + 4306)   # done rows last

    def test_clicking_a_row_puts_its_item_on_the_card_and_hover_shows_a_tooltip(self):
        w = self.open()
        self.run_('click(FMITracker.kitPreview().queue.rows[4])')
        row4 = self.ev('FMITracker.kitPreview().queue.rows[4]')
        self.assertTrue(row4.sel._shown)
        self.assertEqual(self.ev('FMITracker.kitPreview().card.name._text'), row4.cells.name._text)
        self.run_('local r = FMITracker.kitPreview().queue.rows[4]; r._h.OnEnter(r)')
        lines = self.tip()
        self.assertEqual(lines[0][0], row4.cells.name._text)
        self.assertTrue(any(re.search(ICON_RE, str(x[-1] or '')) for x in lines[1:]))    # money with coins
        self.run_('local w = FMITracker.kitPreview(); click(w.switch.words[2])')
        self.assertTrue(self.ev('FMITracker.kitPreview().lots._shown'))
        self.assertFalse(self.ev('FMITracker.kitPreview().queue._shown'))

    def test_a_failed_build_leaves_no_half_window_and_the_next_kit_builds_again(self):
        self.run_('_wins = {}; local cf = CreateFrame; CreateFrame = function(k, n, p, t) local f = cf(k, n, p, t); '
                  'if t == "PortraitFrameTemplate" then _wins[#_wins + 1] = f end return f end; '
                  'local orig = ns.Kit.ItemCard; ns.Kit.ItemCard = function() ns.Kit.ItemCard = orig; error("boom") end')
        self.run_('SlashCmdList.FMITRACKER("kit")')
        self.assertIsNone(self.ev('FMITracker.kitPreview()'))
        self.assertEqual(self.ev('#_wins'), 1)
        self.assertFalse(self.ev('_wins[1]._shown'))                                    # the partial window is gone
        said = list(self.ev('_said').values())
        self.assertEqual(len(said), 1)
        self.assertIn('boom', said[0])                                                  # one chat line
        self.run_('SlashCmdList.FMITRACKER("kit")')                                     # retry: builds and opens
        w = self.ev('FMITracker.kitPreview()')
        self.assertTrue(w._shown)
        self.assertEqual(self.ev('#_wins'), 2)
        self.assertTrue(self.ev('FMITracker.kitPreview() == _wins[2]'))
        self.assertFalse(self.ev('_wins[1]._shown'))
        self.assertEqual(len(self.ev('_said')), 1)

    def build_failing(self, *errors):
        """A BuildOnce whose builds fail with these errors in turn, then succeed."""
        self.run_('_errs = { %s }; _k = 0; _get = ns.Kit.BuildOnce(function(track) _k = _k + 1; '
                  'track(CreateFrame("Frame")); if _errs[_k] then error(_errs[_k], 0) end; return CreateFrame("Frame") end)'
                  % ', '.join('"%s"' % e for e in errors))

    def said(self):
        return list(self.ev('_said').values())

    def test_a_build_error_is_never_silent(self):
        self.build_failing('first', 'second', 'second')
        self.assertIsNone(self.ev('_get()'))
        self.assertEqual(len(self.said()), 1)
        self.assertIn('first', self.said()[0])
        self.assertIsNone(self.ev('_get()'))                                             # another error: another line
        self.assertEqual(len(self.said()), 2)
        self.assertIn('second', self.said()[1])
        self.assertIsNone(self.ev('_get()'))                                             # the same again: still a line
        self.assertEqual(len(self.said()), 3)
        self.assertIn(self.L('ui', 'stillFailing'), self.said()[2])
        self.assertIsNotNone(self.ev('_get()'))
        self.assertEqual(len(self.said()), 3)

    def test_a_build_error_prints_even_after_another_error_was_shown(self):
        self.run_('ns.safe(function() error("earlier") end); ns.safe(function() error("later") end)')
        self.assertEqual(len(self.said()), 1)                                            # ns.safe: the first only
        self.build_failing('boom')
        self.assertIsNone(self.ev('_get()'))
        self.assertEqual(len(self.said()), 2)
        self.assertIn('boom', self.said()[1])

    def test_build_once_builds_one_time_and_retries_after_an_error(self):
        self.run_('_n = 0; _get = ns.Kit.BuildOnce(function(track) _n = _n + 1; local f = track(CreateFrame("Frame")); '
                  'if _n == 1 then error("first") end; return f end)')
        self.assertIsNone(self.ev('_get()'))
        self.assertIsNotNone(self.ev('_get()'))
        self.assertTrue(self.ev('_get() == _get()'))
        self.assertEqual(self.ev('_n'), 2)

    def test_item_info_arriving_does_not_touch_a_field_being_edited(self):
        self.run_('_cached[2771] = false')                                               # row 5, the selected one
        w = self.open()
        self.assertEqual(w.card.name._text, '2771')
        self.run_('local f = FMITracker.kitPreview().moneyField; type_in(f.boxes.gold, "9")')
        price = self.ev('FMITracker.kitPreview().moneyField.snap')
        self.run_('fire("GET_ITEM_INFO_RECEIVED", 2589, true)')                         # nothing new for the card
        self.assertEqual(self.ev('FMITracker.kitPreview().moneyField.boxes.gold._text'), '9')
        self.run_('_cached[2771] = nil; fire("GET_ITEM_INFO_RECEIVED", 2771, true)')    # the card's item loads
        self.assertEqual(self.ev('FMITracker.kitPreview().card.name._text'), 'Tin Ore')
        self.assertEqual(self.ev('FMITracker.kitPreview().moneyField.boxes.gold._text'), '9')
        self.assertTrue(self.ev('FMITracker.kitPreview().moneyField.boxes.gold._focus'))
        self.assertEqual(self.ev('FMITracker.kitPreview().moneyField.snap'), price)     # the restore point stays
        self.run_('local b = FMITracker.kitPreview().moneyField.boxes.gold; b._h.OnEscapePressed(b)')
        self.assertEqual(self.ev('FMITracker.kitPreview().moneyField:GetValue()'), price)

    def test_waiting_is_a_neutral_word_not_a_warning(self):
        self.open()
        parts = self.ev('FMITracker.kitPreview().parts')
        st = [p for p in parts.values() if p.kitKind == 'Status' and p.label._text == self.L('kit', 'waiting')]
        self.assertEqual(len(st), 1)
        self.assertEqual(self.colour(st[0].label), GREY)

    def test_the_preview_resizes_reflows_and_remembers_its_size(self):
        w = self.open()
        self.run_('relayout(FMITracker.kitPreview()); ns.Kit.flush()')
        q = self.ev('FMITracker.kitPreview().queue')
        n0 = sum(1 for r in q.rows.values() if r._shown)
        flex0 = q.columns[1].w
        W, H = w._width, w._height
        self.assertEqual(list(w._bounds.values())[:2], [W, H])                            # the default is the minimum
        self.run_('local w = FMITracker.kitPreview(); w:SetSize(w._width + 200, w._height + 100); relayout(w); '
                  'w.GetPoint = function() return "CENTER", UIParent, "CENTER", 0, 0 end; '
                  'w.grip._h.OnMouseUp(w.grip, "LeftButton")')
        q = self.ev('FMITracker.kitPreview().queue')
        self.assertEqual(sum(1 for r in q.rows.values() if r._shown), n0 + 5)            # 100 px: five more rows
        self.assertEqual(q.columns[1].w, flex0 + 200)                                   # the item name is wider
        for i in range(1, 6):                                                           # and every column aligned
            c = q.columns[i]
            self.assertEqual(list(list(q.heads[i]._points.values())[-1].values())[1], c.x)
            self.assertEqual(list(list(q.rows[n0 + 5].cells[c.key]._points.values())[-1].values())[1], c.x + c.inner)
        self.assertEqual(list(self.ev('FMITrackerDB.opt.pos.kit').values())[4:], [W + 200, H + 100])
        self.assertGreater(self.ev('FMITracker.kitPreview().card._width'), 0)
        self.assertEqual(self.ev('FMITracker.kitPreview().bottom._width'), W + 200 - 8 - 28)   # the bar spans it

    def test_the_preview_words_and_the_bottom_action_bar(self):
        w = self.open()
        sw = w.switch.words
        self.assertEqual(sw[1].label._text, self.L('kit', 'toSell') % 14)                # To sell (N): the open rows
        self.assertEqual(w.queue.doneLabel, self.L('kit', 'done'))
        bar = w.bottom
        self.assertEqual(bar.kitKind, 'ActionBar')
        self.assertTrue(self.ev('FMITracker.kitPreview().bottom._parent == FMITracker.kitPreview()'))
        self.assertEqual([b._text for b in bar.buttons.values()], [self.L('kit', 'skip'), self.L('kit', 'post')])
        self.assertEqual([b.buttonKind for b in bar.buttons.values()], ['secondary', 'primary'])
        self.assertEqual(bar.progress.text._text, self.L('kit', 'progress') % (2, 16))
        self.run_('click(FMITracker.kitPreview().bottom.buttons[2])')                    # Post: the current row done
        self.assertEqual(self.ev('FMITracker.kitPreview().bottom.progress.text._text'), self.L('kit', 'progress') % (3, 16))
        self.assertEqual(self.ev('FMITracker.kitPreview().switch.words[1].label._text'), self.L('kit', 'toSell') % 13)
        cur = [r.cells.name._text for r in self.ev('FMITracker.kitPreview().queue.rows').values() if r._shown and r.cur._shown]
        self.assertEqual(cur, ['Copper Ore'])                                             # the next one is current
        # the card's status: plain words with a tooltip
        st = self.ev('FMITracker.kitPreview().card.status')
        self.assertIn(st.label._text, [self.L('kit', k) for k in ('ready', 'posted', 'checking')])
        self.assertTrue(st.tip)
        # "you get": plain white money, no sign
        net = [c for c in w.queue.columns.values() if c.key == 'net'][0]
        self.assertFalse(net.signed)
        r1 = self.ev('FMITracker.kitPreview().queue.rows[1]')
        self.assertNotIn(plain(r1.cells.net._text)[:1], '+-')
        self.assertEqual(self.colour(r1.cells.net), WHITE)

    def test_the_action_bar_sits_inside_the_window_clear_of_the_border_and_grip(self):
        w = self.open()
        self.run_('relayout(FMITracker.kitPreview())')
        bar = self.ev('FMITracker.kitPreview().bottom')
        pts = {p[1]: list(p.values()) for p in bar._points.values()}
        self.assertEqual(pts['BOTTOMLEFT'][-2:], [8, 12])                                # the standard bottom margin
        self.assertEqual(pts['BOTTOMRIGHT'][-2:], [-28, 12])                             # left of the grip (16 + 4 + 8)
        self.assertTrue(self.ev('FMITracker.kitPreview().bottom._points[1][2] == FMITracker.kitPreview()'))
        self.assertEqual(self.ev('ns.Kit.BOTTOM'), 12 + 24 + 8)                          # insets end above the bar
        self.assertEqual(bar._height, 24)
        self.assertTrue(all(b._height <= 24 for b in bar.buttons.values()))              # nothing taller than the bar
        side = [p for p in w.parts.values() if p.kitKind == 'Inset'][0]
        spts = {p[1]: list(p.values()) for p in side._points.values()}
        self.assertEqual(spts['BOTTOMLEFT'][-1], 12 + 24 + 8)
        bounds = list(w._bounds.values())
        self.assertGreaterEqual(bounds[1], 64 + 516 + 12 + 24 + 8)                       # the minimum height has room

    def test_a_saved_height_below_the_minimum_restores_at_the_minimum(self):
        self.run_('FMITrackerDB.opt.pos = { kit = { "CENTER", "CENTER", 0, 0, 1008, 620 } }')
        w = self.open()
        self.assertEqual((w._width, w._height), (1008, 624))

    def test_the_fields_labels_have_their_own_column(self):
        w = self.open()
        for lab, field in ((w.fieldLabels[1], w.moneyField), (w.fieldLabels[2], w.qtyField)):
            lp = list(list(lab._points.values())[-1].values())
            fp = list(list(field._points.values())[-1].values())
            self.assertEqual(lp[0], 'TOPLEFT')
            self.assertEqual(fp[0], 'TOPLEFT')
            self.assertGreaterEqual(fp[1], lp[1] + lab._width + 8)                       # boxes start after the label
            self.assertLessEqual(lab.GetStringWidth(lab), lab._width)
        inset_w = self.ev('FMITracker.kitPreview().moneyField._parent._width')
        self.assertLessEqual(list(list(w.moneyField._points.values())[-1].values())[1] + w.moneyField._width,
                             inset_w - 8)                                                 # and fit the inset

    def test_the_preview_changes_nothing_outside_and_adds_no_globals(self):
        before = set(self.lua.globals().keys())
        n = self.ev('#FMITrackerDB.log')
        self.open()
        self.run_('local w = FMITracker.kitPreview(); click(w.queue.rows[3]); click(w.queue.heads[2]); '
                  'click(w.side.rows[3]); click(w.switch.words[2]); w:Hide()')
        self.assertEqual(set(self.lua.globals().keys()) - before, set())
        self.assertEqual(self.ev('#FMITrackerDB.log'), n)
        self.assertEqual(self.ev('#_ah.sent + #_ah.posts'), 0)
        self.assertEqual(self.ev('ns.unsaved()'), 0)

    def test_every_visible_string_of_the_preview_comes_from_the_locale_table(self):
        self.run_('local function mark(t) for k, v in pairs(t) do '
                  'if type(v) == "table" then mark(v) else t[k] = "\\1" .. v .. "\\2" end end end; mark(ns.L)')
        self.run_('_texts = {}')
        self.open()
        self.run_('local w = FMITracker.kitPreview(); local r = w.queue.rows[4]; r._h.OnEnter(r); '
                  'for _, p in ipairs(w.parts) do if p.kitKind == "Button" and not p._enabled then p._h.OnEnter(p) end end; '
                  'click(w.switch.words[2]); click(w.queue.heads[1])')
        texts = list(self.ev('_texts').values())
        self.assertGreater(len(texts), 40)
        names = sorted((n for n, _ in NAMES.values()), key=len, reverse=True)
        left = []
        for t in texts:
            s, n = t, 1
            while n:
                s, n = re.subn('\x01[^\x01\x02]*\x02', '', s)
            s = re.sub(r'\|T.*?\|t', '', s)
            s = re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', s)
            for nm in names:
                s = s.replace(nm, '')
            if re.search('[A-Za-z]', s):
                left.append(t)
        self.assertEqual(left, [])



if __name__ == '__main__':
    unittest.main()
