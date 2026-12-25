"""The UI kit (UI/Kit.lua) and its preview (/phkit) on the widget fake of run_tracker.py: what the elements do with what
they are given. The look is judged on tests/render_kit.py's picture and in the game."""
import re
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

ROOT = Path(__file__).resolve().parents[1]
MEDIA = 'Interface\\AddOns\\PriceHead\\Media\\'


class Base(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = nil')
        self.ns = R.load_addon(self.lua)
        R.load_kit(self.lua, self.ns)
        g = self.lua.globals()
        g.ns = self.ns                               # test-only globals of this runtime
        g.fire('ADDON_LOADED', 'PriceHead')
        g.fire('PLAYER_LOGIN')
        self.run_('K = ns.Kit; P = CreateFrame("Frame"); _said = {}')

    def run_(self, code):
        return self.lua.execute(code)

    def ev(self, code):
        return self.lua.eval(code)

    def is_colour(self, field, name):
        """A widget's text or vertex colour is the kit's colour `name`."""
        return self.ev('(function() local r, g, b = K.color("%s"); local c = %s; '
                       'return c[1] == r and c[2] == g and c[3] == b end)()' % (name, field))


@unittest.skipIf(R is None, 'lupa is not installed')
class Money(Base):
    def test_two_highest_units_the_lower_one_padded(self):
        for copper, text in ((490000, '49g 00s'), (800, '8s 00c'), (45, '45c'), (12840000, '1,284g 00s'), (0, '0c'),
                             (10000, '1g 00s'), (9999, '99s 99c'), (100, '1s 00c'), (99, '99c'), (12345678, '1,234g 56s'),
                             (99999990000, '9,999,999g 00s'), (490000.4, '49g 00s'), (99.6, '1s 00c')):
            self.assertEqual(self.ev('K.money(%s)' % copper), text)

    def test_a_loss_keeps_its_sign_at_every_size(self):
        for copper, text in ((-490000, '−49g 00s'), (-800, '−8s 00c'), (-45, '−45c'), (-0.2, '0c')):
            self.assertEqual(self.ev('K.money(%s)' % copper), text)

    def test_no_sum_is_no_text_and_coloured_letters_change_only_the_letters(self):
        self.assertEqual(self.ev('K.money(nil)'), '')
        for copper, text in ((870037, '87g'), (870500, '87g 05s'), (800, '8s'), (45, '45c'), (0, '0c')):
            self.assertEqual(self.ev('K.money(%d, false, true)' % copper), text)
        coloured = self.ev('K.money(12843600, true)')
        self.assertEqual(coloured, '1,284|cffeda94bg|r 36|cffaeb6c0s|r')


@unittest.skipIf(R is None, 'lupa is not installed')
class Fonts(Base):
    def members(self, call):
        self.run_('_f = %s; _m = {}; for _, m in ipairs(_f._members) do _m[m.alphabet] = m end' % call)
        return {k: (m.file, m.height) for k, m in self.ev('_m').items()}

    def test_latin_and_cyrillic_are_ours_the_east_is_the_games(self):
        found = self.members('K.font(13, "medium")')
        self.assertEqual(found['roman'], (MEDIA + 'Onest-Medium.ttf', 13))
        self.assertEqual(found['russian'], (MEDIA + 'Onest-Medium.ttf', 13))
        for alphabet in ('korean', 'simplifiedchinese', 'traditionalchinese'):
            self.assertTrue(found[alphabet][0].startswith('Fonts\\'), alphabet)
        self.assertTrue(self.ev('K.font(13, "medium") == _f'))                      # made once

    def test_without_font_families_a_plain_font_which_an_eastern_client_takes_from_the_game(self):
        for broken in ('nil', 'function() error("no") end'):
            for locale, file in (('enUS', MEDIA + 'Onest-Regular.ttf'), ('koKR', 'Fonts\\2002.TTF')):
                self.setUp()
                self.run_('CreateFontFamily = %s; _locale = "%s"; GameFontNormal = CreateFont("GameFontNormal"); '
                          'GameFontNormal:SetFont("Fonts\\\\2002.TTF", 12, "")' % (broken, locale))
                self.assertEqual(self.ev('{ K.font(12):GetFont() }')[1], file)


@unittest.skipIf(R is None, 'lupa is not installed')
class Window(Base):
    def screen(self, w, h):
        self.run_('UIParent._width, UIParent._height, UIParent._cx, UIParent._cy = %s, %s, %s, %s' % (w, h, w / 2, h / 2))

    def test_the_scale_fits_a_small_screen_and_grows_with_a_large_one(self):
        for w, h, scale in ((1500, 850, 1), (1365, 768, 0.9 * 768 / 752), (1024, 768, 0.9 * 1024 / 1300), (1366, 600, 0.9 * 600 / 752),
                            (1970, 1238, 0.66 * 1970 / 1300), (3000, 1100, 0.72 * 1100 / 752), (3000, 1600, 1.35)):
            self.screen(w, h)
            self.run_('_w = K.Window(); _w:Show()')
            self.assertAlmostEqual(self.ev('_w:GetScale()'), scale)

    def test_a_thin_line_is_measured_again_at_another_scale(self):
        """A line one unit thick is under a pixel at 0.7: some of them would not be drawn."""
        self.screen(1970, 1238)
        self.run_('_n = 0; PixelUtil = { SetHeight = function(t, v) t:SetHeight(v); if t == _r then _n = _n + 1 end end, SetWidth = function(t, v) t:SetWidth(v) end }; '
                  '_w = K.Window(); _r = K.Rule(_w); _w:Show(); _n = 0; _w:SetOwnScale(0.7)')
        self.assertEqual(self.ev('_n'), 1)

    def test_a_saved_place_comes_back_onto_a_smaller_screen(self):
        self.screen(1970, 1238)
        self.run_('_w = K.Window(); _w:Place(300, -200); _w:Show()')
        self.assertEqual((self.ev('_w.x'), self.ev('_w.y')), (300, -200))
        self.screen(1024, 768)
        self.run_('_w:Hide(); _w:Show()')
        room = 1024 * 0.1 / 2
        self.assertAlmostEqual(self.ev('_w.x'), room)
        self.assertAlmostEqual(self.ev('_w._points[1][4] * _w:GetScale()'), room)    # the anchor is in its own units
        self.run_('_w:Place(nil, nil)')
        self.assertEqual((self.ev('_w.x'), self.ev('_w.y')), (0, 0))

    def test_dragging_tells_the_place_in_the_screens_units(self):
        self.screen(1024, 768)
        self.run_('_w = K.Window(); _w:Show(); '
                  '_w.head._h.OnDragStart(_w.head); _w._cx, _w._cy = (512 + 20) / _w:GetScale(), (384 - 30) / _w:GetScale(); '
                  '_w.head._h.OnDragStop(_w.head)')
        self.assertEqual((self.ev('_w.x'), self.ev('_w.y')), (20, -30))

    def test_hiding_it_ends_a_drag_and_only_a_drag(self):
        self.run_('_w = K.Window(); _n = 0; _w.StopMovingOrSizing = function() _n = _n + 1 end; _w._cx, _w._cy = 683, 384; '
                  '_w:Show(); _w:Hide(); _w:Show(); _w.head._h.OnDragStart(_w.head); _w:Hide()')
        self.assertEqual(self.ev('_n'), 1)

    def test_it_is_hidden_first_has_its_global_name_and_closes(self):
        self.run_('_w = K.Window("KitTestWindow")')
        self.assertTrue(self.ev('KitTestWindow == _w'))
        self.assertFalse(self.ev('_w:IsShown()'))
        self.run_('_w:Toggle()')
        self.assertTrue(self.ev('_w:IsShown()'))
        self.run_('click(_w.close)')
        self.assertFalse(self.ev('_w:IsShown()'))

    def test_the_header(self):
        self.run_('_w = K.Window(); _w:SetPrices("No prices yet")')
        self.assertTrue(self.is_colour('_w.prices.fill._vertex', 'pill'))             # nothing to be fresh or old
        self.assertFalse(self.ev('_w.gold.fill:IsShown()') or self.ev('_w.who.fill:IsShown()'))
        self.run_('_w:SetPrices("Prices 3 days ago", "old"); _w:SetGold(0)')
        self.assertTrue(self.is_colour('_w.prices.fill._vertex', 'pillOld') and self.is_colour('_w.prices.label._color', 'old'))
        self.assertTrue(self.ev('_w.gold.fill:IsShown()'))
        self.run_('_w:SetPrices("Prices 5 min ago", "fresh")')
        self.assertTrue(self.is_colour('_w.prices.fill._vertex', 'pillFresh'))


@unittest.skipIf(R is None, 'lupa is not installed')
class Elements(Base):
    def test_the_menu_marks_what_is_selected_and_says_what_was_clicked(self):
        self.run_('_n = K.Nav(P); _n:SetItems({ { id = "a", label = "A" }, { id = "s", label = "S", bottom = true }, '
                  '{ id = "b", label = "B" } }); _got = {}; _n.onSelect = function(id) _got[#_got + 1] = id end; _n:Select("a")')
        self.assertEqual(self.ev('#_got'), 0)                                         # the caller's own Select: no answer
        self.run_('click(_n.rows[3])')
        self.assertEqual(self.ev('_got[1]'), 'b')
        self.assertEqual([self.ev('_n.rows[%d].mark:IsShown()' % i) for i in (1, 2, 3)], [False, False, True])
        self.assertEqual(self.ev('_n.rows[3]._points[1][3]'), -28)                    # second of the rows above
        self.assertEqual(self.ev('_n.rows[2]._points[1][1]'), 'BOTTOMLEFT')
        self.run_('_n:SetItems({ { id = "b", label = "B" } })')
        self.assertEqual([self.ev('_n.rows[%d]:IsShown()' % i) for i in (1, 2, 3)], [True, False, False])

    def test_the_names_of_the_groups_show_when_there_are_two(self):
        """Trading joins the menu with its first page, and nothing is rebuilt for it."""
        self.run_('_n = K.Nav(P); _n:SetItems({ { id = "a", label = "A", group = "My gold" }, { id = "s", label = "S", bottom = true } })')
        self.assertFalse(self.ev('_n.heads[1]:IsShown()'))
        self.assertEqual(self.ev('_n.rows[1]._points[1][3]'), 0)
        self.run_('_n:SetItems({ { id = "a", label = "A", group = "My gold" }, { id = "i", label = "I", group = "Trading" }, '
                  '{ id = "b", label = "B", group = "My gold" }, { id = "s", label = "S", bottom = true } })')
        self.assertEqual([self.ev('_n.heads[%d]:GetText()' % i) for i in (1, 2)], ['My gold', 'Trading'])
        self.assertEqual([self.ev('_n.rows[%d]._points[1][3]' % i) for i in (1, 3, 2)], [-20, -48, -112])

    def test_a_long_menu_scrolls_within_its_rows(self):
        self.run_('_n = K.Nav(P); local t = {}; for i = 1, 10 do t[i] = { id = i, label = "x" } end; _n:SetItems(t); '
                  '_n.scroll:SetHeight(200); _wheel = function(d) _n.scroll._h.OnMouseWheel(_n.scroll, d) end; _wheel(1)')
        self.assertEqual(self.ev('_n.scroll._scrolled'), 0)
        self.run_('for i = 1, 9 do _wheel(-1) end')
        self.assertEqual(self.ev('_n.scroll._scrolled'), 80)

    def test_choice(self):
        self.run_('_c = K.Choice(P, { { id = 7, label = "7 days" }, { id = 30, label = "30 days" } }, 28); '
                  '_c.onSelect = function(id) _got = id end; click(_c.buttons[2])')
        self.assertEqual((self.ev('_got'), self.ev('_c.selected')), (30, 30))
        self.assertTrue(self.is_colour('_c.buttons[2].edge._vertex', 'chosenEdge'))
        self.assertTrue(self.is_colour('_c.buttons[1].edge._vertex', 'choiceEdge'))
        self.assertEqual(self.ev('_c:GetHeight()'), 28)

    def test_a_counter_without_a_value_shows_a_grey_dash_and_no_coin(self):
        self.run_('_c = K.Counter(P, "Income"); _c:Set{ value = "26", coin = "silver", note = "Vendor 4", icon = "x" }')
        self.assertTrue(self.ev('_c.coin:IsShown()') and self.ev('_c.icon:IsShown()'))
        self.run_('_c:Set{ coin = "gold", note = "No auction sales yet" }')
        self.assertEqual(self.ev('_c.value:GetText()'), '—')
        self.assertFalse(self.ev('_c.coin:IsShown()') or self.ev('_c.icon:IsShown()'))
        self.assertTrue(self.is_colour('_c.value._color', 'muted'))

    def test_an_unknown_colour_is_an_error_not_a_guess(self):
        with self.assertRaisesRegex(R_error(), 'no colour'):
            self.run_('K.color("golden")')


def R_error():
    from lupa.lua51 import LuaError
    return LuaError


@unittest.skipIf(R is None, 'lupa is not installed')
class Bars(Base):
    def chart(self, values, extra=''):
        rows = ', '.join('{ value = %s, title = "t%d", text = "x", note = "n", color = "minus" }' % (v, i + 1)
                         for i, v in enumerate(values))
        self.run_('_b = _b or K.Bars(P); _b.plot:SetSize(740, 300); _b:SetData({ max = 100, bars = { %s }, '
                  'lines = { { value = 0, label = "0" }, { value = 50, label = "50" } } %s })' % (rows, extra))

    def test_bars_stand_on_zero_two_pixels_apart(self):
        self.chart([50, 100, 0] + [10] * 27)
        self.assertEqual([self.ev('_b.bars[%d].fill:GetHeight()' % i) for i in (1, 2)], [150, 300])
        self.assertFalse(self.ev('_b.bars[3].fill:IsShown()'))
        edges = [(self.ev('_b.bars[%d]._points[1][2]' % i), self.ev('_b.bars[%d]:GetWidth()' % i),
                  self.ev('_b.bars[%d].fill:GetWidth()' % i)) for i in range(1, 31)]
        for (x, w, fill), (after, _, _) in zip(edges, edges[1:]):
            self.assertEqual((x + w, fill), (after, w - 2))
        self.assertEqual(edges[-1][0] + edges[-1][1], 740)

    def test_one_day_is_not_a_wall_and_a_small_sum_is_still_seen(self):
        self.chart([0.01])
        self.assertEqual(self.ev('_b.bars[1].fill:GetWidth()'), 32)
        self.assertEqual(self.ev('_b.bars[1].fill:GetHeight()'), 1)
        self.assertIsNone(self.ev('_b.bars[1].fill._slice'))                          # no corners on one pixel

    def test_a_few_days_are_thin_bars_with_their_days_under_them(self):
        self.chart([50] * 5, ', first = "18 Dec", middle = "21 Dec", last = "Today"')
        for i, day in ((1, 'first'), (3, 'middle'), (5, 'last')):
            left = self.ev('_b.bars[%d]._points[1][2] + _b.bars[%d].fill._points[1][2]' % (i, i))
            self.assertEqual(self.ev('_b.bars[%d].fill:GetWidth()' % i), 32)
            self.assertEqual((left + 16, self.ev('_b.bars[%d].center' % i)), (self.ev('_b.%s._points[1][4]' % day),) * 2)
        self.chart([50] * 30, ', first = "26 Nov"')
        self.assertEqual(self.ev('_b.first._points[1][1]'), 'LEFT')

    def test_a_week_fills_the_whole_width(self):
        self.chart([50] * 7, ', first = "18 Dec", last = "Today"')
        self.assertEqual(self.ev('_b.bars[1]._points[1][2]'), 0)
        self.assertEqual(self.ev('_b.bars[7]._points[1][2] + _b.bars[7]:GetWidth()'), 740)
        self.assertGreater(self.ev('_b.bars[4].fill:GetWidth()'), 0.7 * 740 / 7)
        self.assertEqual(self.ev('_b.last._points[1][4]'), self.ev('_b.bars[7].center'))
        self.chart([50] * 14)
        self.assertEqual(self.ev('_b.bars[14]._points[1][2] + _b.bars[14]:GetWidth()'), 740)

    def test_the_hover_card_turns_left_near_the_right_edge(self):
        self.chart([50] * 30)
        self.run_('_h = function(i, s) _b.bars[i]._h[s](_b.bars[i]) end; _h(1, "OnEnter")')
        self.assertEqual(self.ev('_b.card._points[1][1]'), 'TOPLEFT')
        self.assertEqual(self.ev('_b.card.title:GetText()'), 't1')
        self.assertTrue(self.is_colour('_b.bars[1].fill._vertex', 'bright'))
        self.run_('_h(1, "OnLeave"); _h(30, "OnEnter")')
        self.assertEqual(self.ev('_b.card._points[1][1]'), 'TOPRIGHT')
        self.assertTrue(self.is_colour('_b.bars[1].fill._vertex', 'bronze'))
        for i in range(1, 31):                                                        # the card is always inside the plot
            self.run_('_h(%d, "OnEnter")' % i)
            side, x, w = self.ev('_b.card._points[1][1]'), self.ev('_b.card._points[1][4]'), self.ev('_b.card:GetWidth()')
            left = x if side == 'TOPLEFT' else x - w
            self.assertTrue(left >= 0 and left + w <= 740, i)

    def test_new_data_leaves_nothing_of_the_old(self):
        self.chart([50] * 30)
        self.run_('_b.bars[30]._h.OnEnter(_b.bars[30])')
        self.chart([50] * 7)
        self.assertFalse(self.ev('_b.card:IsShown()') or self.ev('_b.cursor:IsShown()'))
        self.assertFalse(self.ev('_b.bars[8]:IsShown()'))
        self.run_('_b:SetData(nil)')
        self.assertFalse(self.ev('_b.bars[1]:IsShown()') or self.ev('_b.lines[1].label:IsShown()'))
        self.chart([], ', max = 0')                                                   # nothing to draw is not an error
        self.assertEqual(self.ev('#_said'), 0)

    def test_fresh_numbers_under_a_still_mouse_keep_its_card(self):
        self.chart([50] * 30)
        self.run_('_b.bars[7].IsMouseOver = function() return true end; _b.bars[7]._h.OnEnter(_b.bars[7])')
        self.chart([50] * 6 + [60] * 24)
        self.assertTrue(self.ev('_b.card:IsShown()') and self.ev('_b.cursor:IsShown()'))
        self.run_('_b.bars[7].IsMouseOver = function() return false end')
        self.chart([50] * 30)
        self.assertFalse(self.ev('_b.card:IsShown()'))

    def test_it_draws_again_when_it_gets_its_size(self):
        self.run_('_b = K.Bars(P); _b:SetData({ max = 100, bars = { { value = 50 } } })')
        self.assertEqual(self.ev('#_b.bars'), 0)
        self.run_('_b.plot:SetSize(740, 300)')
        self.assertEqual(self.ev('_b.bars[1].fill:GetHeight()'), 150)


@unittest.skipIf(R is None, 'lupa is not installed')
class Building(Base):
    def test_a_failed_build_leaves_nothing_says_why_and_is_tried_again(self):
        self.run_('_bad = true; _get = K.BuildOnce(function(track) _f = track(CreateFrame("Frame")); '
                  'if _bad then error("broken") end return _f end); _first = _get()')
        self.assertIsNone(self.ev('_first'))
        self.assertFalse(self.ev('_f:IsShown()'))
        self.assertIn('broken', self.ev('_said[1]'))
        self.run_('_get()')
        self.assertIn('still failing', self.ev('_said[2]'))
        self.run_('_bad = false')
        self.assertTrue(self.ev('_get() == _f and _get() == _f'))

    def test_the_preview_opens_and_closes(self):
        self.run_('SlashCmdList.PHKIT()')
        self.assertEqual(self.ev('table.concat(_said, "\\n")'), '')
        self.assertTrue(self.ev('ns.KitPreview():IsShown()'))
        self.run_('SlashCmdList.PHKIT()')
        self.assertFalse(self.ev('ns.KitPreview():IsShown()'))


class Media(unittest.TestCase):
    def test_every_file_the_kit_names_is_there_and_no_other(self):
        code = (ROOT / 'UI/Kit.lua').read_text(encoding='utf-8')
        named = set(re.findall(r'"([\w-]+\.ttf)"', code)) - {'2002.ttf'}
        named |= {f'{n}.tga' for n in re.findall(r'"(Top10|Foot10|Base10|Bar|Block|Close|Sign|Knob|Tick|Find|Down|Grip|Fill10|Line10|Fill13|Fill11|Fill3|Line3)\b', code)}
        named |= {f'{kind}{r}.tga' for r in re.findall(r'panel\(\w+, (\d+)', code) for kind in ('Fill', 'Line')}
        self.assertEqual({p.name for p in (ROOT / 'Media').iterdir() if p.name[0] != '.'}, named | {'OFL.txt'})

    def test_textures_are_what_the_game_reads(self):
        """A wrong format shows as a green square in the game, without an error."""
        for path in (ROOT / 'Media').glob('*.tga'):
            data = path.read_bytes()
            w, h, bits = struct.unpack('<HHB', data[12:17])
            self.assertEqual((data[2], bits, w & (w - 1), h & (h - 1)), (2, 32, 0, 0), path.name)
            self.assertEqual(len(data), 18 + w * h * 4, path.name)


if __name__ == '__main__':
    unittest.main()
