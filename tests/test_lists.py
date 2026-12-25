"""0.32.0: the table of the kit and the page "Trades & Expenses" that stands on it."""
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_settings import FIND, R  # noqa: E402


@unittest.skipIf(R is None, 'lupa is not installed')
class Base(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.do, self.ev = self.lua.execute, self.lua.eval
        self.do(R.PRELUDE + FIND)
        self.do('PriceHeadDB = nil; _t = os.time{ year = 2026, month = 12, day = 24, hour = 20 }')
        self.lua.globals().ns = R.load_addon(self.lua)
        self.do('fire("ADDON_LOADED", "PriceHead"); fire("PLAYER_LOGIN"); _said = {}; K = ns.Kit; P = CreateFrame("Frame")')

    def well(self):
        self.assertEqual(self.ev('#_said'), 0, self.ev('_said[1]'))
        self.assertIsNone(self.ev('PriceHeadDB.err'))

    def sized(self, height=476, width=1000):
        self.do('_tab = kinds("Table", _tabs, {})[1] or _tab; _tab.body:SetSize(%d, %d)' % (width, height))

    def shown(self):
        """The rows on the screen, each as its texts."""
        self.do('''function rows() local out = {}; for _, r in ipairs(_tab.rows) do if r:IsShown() then local t = {}
          for i, c in ipairs(r.cells) do t[i] = tostring(c._text):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "") end; out[#out + 1] = table.concat(t, " ~ ") end end return out end''')
        return list(self.ev('rows()').values())


class Table(Base):
    def table(self, count, height=476):
        self.do('''_tab = K.Table(P, { { id = "a", label = "A", share = .6 }, { id = "b", label = "B", share = .4, right = true } })
          _asked = {}; _get = function(i) _asked[#_asked + 1] = i; return { icon = "x", quality = 1, "row " .. i, i %% 2 == 0 and { i, "minus" } or nil } end
          _tab.body:SetSize(1000, %d); _tab.bar:SetHeight(%d); _tab:SetRows(%d, _get)''' % (height, height - 8, count))

    def test_only_what_is_seen_is_made_however_long_the_list(self):
        self.table(20000)
        self.assertLessEqual(self.ev('#_tab.rows'), 20)
        self.do('for i = 1, 300 do _tab.body._h.OnMouseWheel(_tab.body, -1) end; _asked = {}; _tab:SetRows(20000, _get)')
        self.assertLessEqual(self.ev('#_tab.rows'), 20)
        self.assertLessEqual(self.ev('#_asked'), 20)
        self.assertEqual(self.ev('_asked[1]'), 901)
        self.well()

    def test_it_stops_at_both_ends_and_a_shorter_list_comes_back_into_view(self):
        self.table(100, height=486)
        self.do('_tab.body._h.OnMouseWheel(_tab.body, 1)')
        self.assertEqual(self.ev('_tab.at'), 0)
        self.do('for i = 1, 90 do _tab.body._h.OnMouseWheel(_tab.body, -1) end')
        self.assertEqual(self.ev('_tab.at'), 100 * 34 - 486)
        self.assertEqual(self.shown()[-1].split(' ~ ')[0], 'row 100')
        self.do('_tab:SetRows(3, _get)')
        self.assertEqual((self.ev('_tab.at'), len(self.shown())), (0, 3))
        self.assertFalse(self.ev('_tab.bar:IsShown()'))
        self.do('_tab:SetRows(0, _get)')
        self.assertEqual(self.shown(), [])

    def test_the_bar_is_dragged_and_a_press_beside_the_thumb_goes_there(self):
        self.table(200)
        self.do('_tab.bar._top = 1000; _mouse = { 0, 1000 }; _tab.bar._h.OnMouseDown(_tab.bar)')
        self.assertEqual(self.ev('_tab.at'), 0)
        self.do('_mouse = { 0, 0 }; _tab.bar._h.OnUpdate(_tab.bar)')
        self.assertEqual(self.ev('_tab.at'), 200 * 34 - 476)
        self.do('_tab.bar._h.OnMouseUp(_tab.bar)')
        self.assertIsNone(self.ev('_tab.bar._h.OnUpdate'))
        self.do('_mouse = { 0, 1000 - 234 }; _tab.bar._h.OnMouseDown(_tab.bar)')
        self.assertAlmostEqual(self.ev('_tab.at / (200 * 34 - 476)'), 0.5, 1)
        self.well()

    def test_an_empty_cell_is_a_dash_and_an_own_colour_is_kept(self):
        self.table(2)
        self.assertEqual(self.shown(), ['row 1 ~ —', 'row 2 ~ 2'])
        self.assertEqual(self.ev('_tab.rows[2].cells[2]._color[1]'), self.ev('(K.color("minus"))'))
        self.assertEqual(self.ev('_tab.rows[1].cells[2]._color[1]'), self.ev('(K.color("muted"))'))

    def test_the_arrow_stands_at_the_sorted_column(self):
        self.table(2)
        self.do('_tab:SetSort("b", true)')
        self.assertEqual([self.ev('_tab.heads[%d].arrow:IsShown()' % i) for i in (1, 2)], [False, True])
        self.assertEqual(self.ev('_tab.heads[2].arrow._coord[3]'), 0)
        for part in ('label._color', 'arrow._vertex'):
            self.assertEqual([self.ev('_tab.heads[%d].%s[1]' % (i, part)) for i in (1, 2)], [self.ev('(K.color("muted"))'), self.ev('(K.color("bronze"))')])
        self.do('_tab:SetSort("a", false)')
        self.assertEqual([self.ev('_tab.heads[%d].arrow:IsShown()' % i) for i in (1, 2)], [True, False])
        self.assertEqual(self.ev('_tab.heads[1].arrow._coord[3]'), 1)


class Trades(Base):
    LOG = '''
      local function add(ago, k, id, n, q, a, b) table.insert(PriceHeadDB.log, 1, ("%d|%s|%d|%s|%d|%d|%d|0|%s"):format(_t - ago, k, id, n, q, a, b or 0, ns.char())) end
      add(1200, "as", 13468, "Black Lotus", 1, 500000, 25000); add(3 * 3600, "ab", 12363, "Arcane Crystal", 1, 239000)
      add(6 * 3600, "rp", 0, "", 1, 11200); add(25 * 3600, "vs", 8170, "Rugged Leather", 12, 6000); add(3 * 86400, "tx", 0, "", 1, 4500)
      add(4 * 86400, "vb", 2880, "Weak Flux", 20, 2000); add(5 * 86400, "tr", 0, "", 1, 900); add(40 * 86400, "tp", 0, "", 1, 100)
    '''

    def open(self, log=LOG):
        self.do(log)
        self.do('ns.Window.open("trades"); _tabs = PriceHeadWindow')
        self.sized()
        self.well()

    def foot(self):
        return self.ev('(_tab.foot.text._text .. " / " .. _tab.foot.label._text .. " " .. _tab.foot.sum._text):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")')[0]

    def head(self, label):
        self.do('for _, h in ipairs(_tab.heads) do if h.label._text == "%s" then click(h) end end' % label)

    def items(self):
        return [row.split(' ~ ')[0] for row in self.shown()]

    def test_every_kind_reads_as_what_it_is(self):
        self.open()
        self.assertEqual(self.shown(), [
            'Black Lotus ~ Sale ~ 1 ~ 47g 50s ~ 47g 50s ~ 20 min ago', 'Arcane Crystal ~ Purchase ~ 1 ~ 23g 90s ~ −23g 90s ~ 3 h ago',
            'Repairs ~ Expense ~ — ~ — ~ −1g 12s ~ 6 h ago', 'Rugged Leather ~ Vendor ~ 12 ~ 5s 00c ~ 60s 00c ~ Yesterday',
            'Flight ~ Expense ~ — ~ — ~ −45s 00c ~ 3 days ago', 'Weak Flux ~ Purchase ~ 20 ~ 1s 00c ~ −20s 00c ~ 4 days ago',
            'Trainer ~ Expense ~ — ~ — ~ −9s 00c ~ 5 days ago', 'Profession trainer ~ Expense ~ — ~ — ~ −1s 00c ~ 14 Nov'])
        self.assertEqual(self.foot(), '8 records / Shown here +22g 33s')

    def test_a_transfer_is_one_row_with_its_postage_and_only_the_postage_counts(self):
        """1g sent was nowhere in the list; in its sum it would read as lost (owner, 25 Dec 2026)."""
        self.open('''local function add(ago, k, n, a, b, c) table.insert(PriceHeadDB.log, 1, ("%d|%s|0|%s|1|%d|%d|%d|%s"):format(_t - ago, k, n, a, b, c, ns.char())) end
          add(60, "mv", "Bob Example", 0, 10000, 30); add(120, "po", "", 60, 0, 0); add(180, "mv", "Eve-Realm", 20000, 0, 0)
          add(240, "mv", "warband", 0, 5000, 0); add(300, "rp", "", 100, 0, 0)''')
        self.assertEqual([row.rsplit(' ~ ', 1)[0] for row in self.shown()], [
            'To Bob ~ Transfer ~ — ~ — ~ −1g 0s 30c', 'From Eve ~ Transfer ~ — ~ — ~ +2g', 'To Warband bank ~ Transfer ~ — ~ — ~ −50s',
            'Repairs ~ Expense ~ — ~ — ~ −1s 00c'])
        self.assertEqual(self.foot(), '4 records / Transfers not counted. Shown here −1s 30c')
        self.assertEqual(self.ev('_tab.rows[1].cells[5]._color[1]'), self.ev('(K.color("muted"))'))
        self.do('click(button("Expenses"))')
        self.assertEqual(self.items(), ['Repairs'])

    def test_two_characters_with_one_first_name_are_told_apart(self):
        """The surname (Forever) or the realm (Retail), only for the name that two of the player's characters share."""
        self.open('''local function add(ago, n) table.insert(PriceHeadDB.log, 1, ("%d|mv|0|%s|1|0|10000|0|%s"):format(_t - ago, n, ns.char())) end
          for _, n in ipairs({ "Bob Example", "Bob Sample", "Torak Other", "Eve Example", "Ann-Realm", "Ann-Far" }) do PriceHeadDB.chars[n] = {} end
          add(1, "Bob Example"); add(2, "Torak Other"); add(3, "Eve Example"); add(4, "Ann-Far")''')
        self.assertEqual(self.items(), ['To Bob Example', 'To Torak Other', 'To Eve', 'To Ann-Far'])

    def test_on_retail_the_postage_of_transfers_alone_is_no_sum(self):
        """"−<1s" said nothing (owner's screen, 25 Dec 2026)."""
        self.do('K.COPPER = false')
        self.open('''table.insert(PriceHeadDB.log, ("%d|mv|0|Eve-Realm|1|0|10000|30|%s"):format(_t - 60, ns.char()))''')
        self.assertEqual(self.items(), ['To Eve'])
        self.assertEqual(self.foot().strip(), '1 record / Transfers not counted')

    def test_filter_search_and_sorting_work_together_and_the_sum_is_of_what_is_shown(self):
        self.open()
        self.do('click(button("Purchases"))')
        self.assertEqual(self.items(), ['Arcane Crystal', 'Weak Flux'])
        self.assertEqual(self.foot(), '2 records / Shown here −24g 10s')
        self.do('click(button("Sales"))')
        self.assertEqual(self.items(), ['Black Lotus', 'Rugged Leather'])
        self.do('click(button("Expenses"))')
        self.head('Total')
        self.assertEqual(self.items(), ['Profession trainer', 'Trainer', 'Flight', 'Repairs'])
        self.head('Total')
        self.assertEqual(self.items()[0], 'Repairs')
        self.do('_box = kinds("Search", nil, {})[1]; type_in(_box.box, " TRAIN")')
        self.assertEqual(self.items(), ['Trainer', 'Profession trainer'])
        self.assertEqual(self.foot(), '2 records / Shown here −10s')
        self.do('type_in(_box.box, "zzz")')
        self.assertEqual((self.items(), self.ev('_tab.message._text'), self.foot()), ([], 'Nothing found', '0 records /  '))
        self.do('click(_box.clear)')
        self.assertEqual(len(self.items()), 4)
        self.assertEqual(self.ev('_tab.message._text'), '')
        self.well()

    def test_the_first_click_on_a_column_sorts_as_it_is_read(self):
        self.open()
        self.head('Item')
        self.assertEqual(self.items()[:2], ['Arcane Crystal', 'Black Lotus'])
        self.head('Qty')
        self.assertEqual(self.items()[:3], ['Weak Flux', 'Rugged Leather', 'Black Lotus'])            # no number: last, both ways
        self.head('Qty')
        self.assertEqual(self.items()[:2], ['Black Lotus', 'Arcane Crystal'])
        self.assertEqual(self.items()[-1], 'Profession trainer')
        self.head('When')
        self.assertEqual(self.items()[0], 'Black Lotus')

    def names(self, typed, names):
        self.do('_rows = {}; for n in (%r):gmatch("[^;]+") do _rows[#_rows + 1] = { n = n } end' % ';'.join(names))
        self.do('_spec = { sort = "n", filters = { { id = "all" } }, columns = { { id = "n", by = function(r) return r.n end } }, '
                'is = function() return true end, name = function(r) return r.n end }')
        return [r['n'] for r in self.ev('ns.ListPage.choose(_spec, _rows, "all", %r, "n", false)' % typed).values()]

    def test_a_search_goes_by_the_beginning_of_words(self):
        names = ['Felcloth', 'Lifeless Skull', 'Pressed Felt Robe', "Hyjal's Mark", 'Two-Hand Axe', 'Сияние Рун']
        self.assertEqual(self.names('fel', names), ['Felcloth', 'Pressed Felt Robe'])
        self.assertEqual(self.names('robe  PRES', names), ['Pressed Felt Robe'])         # words in any order
        self.assertEqual(self.names('hand', names), ['Two-Hand Axe'])
        self.assertEqual(self.names('рун', names), ['Сияние Рун'])
        self.assertEqual(self.names('ess', names), ['Lifeless Skull', 'Pressed Felt Robe'])          # no word begins so: inside them
        self.assertEqual(self.names('s', names), ['Lifeless Skull'])                     # what follows an apostrophe is no word
        self.assertEqual(self.names('ияние', names), ['Сияние Рун'])
        self.assertEqual(self.names('  ', names), sorted(names))

    def test_a_filter_does_not_change_what_a_search_means(self):
        self.open('''for i, n in ipairs({ "Felcloth", "Lifeless Skull" }) do PriceHeadDB.log[i] = ("%d|%s|%d|%s|1|7|0|0|%s"):format(_t - 60 * i, i == 1 and "as" or "vb", i, n, ns.char()) end''')
        self.do('type_in(kinds("Search", nil, {})[1].box, "fel"); click(button("Purchases"))')
        self.assertEqual((self.items(), self.ev('_tab.message._text')), ([], 'Nothing found'))

    def test_an_item_has_the_games_tooltip_a_repair_has_none(self):
        self.open()
        self.do('_ids = {}; GameTooltip = CreateFrame("Frame"); GameTooltip.SetHyperlink = function(_, l) _ids[#_ids + 1] = l end; '
                'for _, r in ipairs(_tab.rows) do local z = r.zones[1]; if r:IsShown() and z and z:IsShown() then z._h.OnEnter(z); z._h.OnLeave(z) end end')
        self.assertEqual(list(self.ev('_ids').values()), ['item:13468', 'item:12363', 'item:8170', 'item:2880'])
        self.well()

    def test_the_tooltip_follows_the_list_under_a_still_mouse(self):
        self.open()
        self.do('_ids = {}; GameTooltip = CreateFrame("Frame"); GameTooltip.SetHyperlink = function(_, l) _ids[#_ids + 1] = l end; '
                '_z = _tab.rows[1].zones[1]; _z._over = true; _z._h.OnEnter(_z); '
                'table.insert(PriceHeadDB.log, ("%d|vs|777|New Thing|1|7|0|0|%s"):format(_t, ns.char())); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertEqual(list(self.ev('_ids').values()), ['item:13468', 'item:777'])
        self.do('type_in(kinds("Search", nil, {})[1].box, "repairs")')
        self.assertFalse(self.ev('GameTooltip:IsShown()'))
        self.well()

    def test_a_search_takes_signs_as_they_are(self):
        self.open()
        self.do('_box = kinds("Search", nil, {})[1]')
        for typed in ('(', '%', '[a', 'black.lotus'):
            self.do('type_in(_box.box, "%s")' % typed)
            self.assertEqual(self.ev('_tab.message._text'), 'Nothing found', typed)
        self.well()

    def test_the_newest_first_has_the_arrow_of_the_least_ago(self):
        self.open()
        self.assertEqual(self.ev('_tab.heads[6].arrow._coord[3]'), 1)
        self.head('Total')
        self.assertEqual(self.ev('_tab.heads[5].arrow._coord[3]'), 0)

    def test_a_name_that_comes_late_is_found(self):
        self.do('_late = true; C_Item.GetItemNameByID = function(id) return id == 777 and not _late and "Zephyr Ore" or nil end')
        self.open('table.insert(PriceHeadDB.log, ("%d|vs|777||1|7|0|0|%s"):format(_t - 60, ns.char()))')
        self.do('type_in(kinds("Search", nil, {})[1].box, "zeph")')
        self.assertEqual(self.items(), [])
        self.do('_late = false; fire("ITEM_DATA_LOAD_RESULT", 777, true); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertEqual(self.items(), ['Zephyr Ore'])

    def test_the_bags_do_not_wake_another_page(self):
        self.open()
        self.do('_n = 0; local real = ns.Book.rows; ns.Book.rows = function(...) _n = _n + 1; return real(...) end; '
                'fire("BAG_UPDATE_DELAYED"); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertEqual(self.ev('_n'), 0)

    def test_the_keyboard_goes_back_to_the_game(self):
        """Escape and a closed page: a field that keeps it would swallow every key of the player."""
        self.open()
        self.do('_b = kinds("Search", nil, {})[1].box; _b:SetFocus(); _b._h.OnEscapePressed(_b)')
        self.assertFalse(self.ev('_b:HasFocus()'))
        self.do('_b:SetFocus(); _b._h.OnHide(_b)')
        self.assertFalse(self.ev('_b:HasFocus()'))

    def test_a_filter_goes_to_the_top_a_new_sale_does_not_move_the_list(self):
        self.open('for i = 1, 200 do PriceHeadDB.log[i] = ("%d|vs|2589|Linen Cloth|1|7|0|0|%s"):format(_t - 86400 + i, ns.char()) end')
        self.do('_tab.body._h.OnMouseWheel(_tab.body, -1); PriceHeadDB.log[201] = ("%d|vs|2589|Linen Cloth|1|7|0|0|%s"):format(_t, ns.char()); '
                'PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertEqual((self.ev('_tab.at'), self.ev('_tab.count')), (102, 201))
        self.do('click(button("Sales"))')
        self.assertEqual(self.ev('_tab.at'), 0)

    def test_an_empty_log_says_so(self):
        self.open('')
        self.assertEqual(self.ev('_tab.message._text'), 'No trades yet. Your sales, purchases and payments show here.')

    def test_a_search_knows_capitals_outside_of_english(self):
        fold = self.ev('ns.ListPage.fold')
        for a, b in (('Сияние РУНЫ Ёлки', 'сияние руны ёлки'), ('ÉPÉE Ärmel', 'épée ärmel'), ('× 5', '× 5')):
            self.assertEqual(fold(a), b)

    def test_twenty_thousand_rows_open_and_filter_at_once(self):
        self.do('for i = 1, 20000 do PriceHeadDB.log[i] = ("%d|vs|%d|Linen %d|1|%d|0|0|%s"):format(_t - 2000000 + i * 60, i % 500 + 1, i % 500, i % 977 + 1, ns.char()) end')
        self.do('ns.Book.rows(); ns.Window.open("trades"); _tabs = PriceHeadWindow')
        self.sized()
        began = time.process_time()
        self.do('type_in(kinds("Search", nil, {})[1].box, "linen 4")')
        self.assertLess(time.process_time() - began, 0.3)
        self.do('setmoney(5); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertLessEqual(self.ev('#_tab.rows'), 20)
        self.well()


if __name__ == '__main__':
    unittest.main()
