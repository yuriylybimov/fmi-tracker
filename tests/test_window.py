"""0.32.0: the window. Here: what the Gold Ledger page says for a period (no frames), and how old the prices are."""
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

G = 10000


@unittest.skipIf(R is None, 'lupa is not installed')
class Base(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = nil')
        self.ns = self.lua.globals().ns = R.load_addon(self.lua)
        self.lua.globals().fire('ADDON_LOADED', 'PriceHead')
        self.lua.globals().fire('PLAYER_LOGIN')


class Axis(Base):
    def axis(self, copper):
        a = self.lua.eval('ns.GoldPage.axis')(copper)
        return [t['text'] for t in a.ticks.values()], a.top

    def test_two_or_three_round_steps_hold_the_highest_bar(self):
        self.assertEqual(self.axis(1284 * G), (['0', '500', '1,000', '1,500'], 1500 * G))       # mock-up 1
        self.assertEqual(self.axis(38 * G), (['0', '20', '40'], 40 * G))                         # mock-up 6
        for copper in (0, 1, 99, 100, 9999, G, 15000, 3 * G, 1000 * G, 999999 * G, 12345678 * G):
            ticks, top = self.axis(copper)
            self.assertIn(len(ticks), (3, 4), copper)
            self.assertGreaterEqual(top, copper)

    def test_millions_are_short_the_axis_has_no_room_for_seven_digits(self):
        self.assertEqual(self.axis(1284000 * G)[0], ['0', '0.5M', '1M', '1.5M'])

    def test_under_one_gold_the_axis_is_in_silver_not_all_zeros(self):
        self.assertEqual(self.axis(4500)[0], ['0', '20s', '40s', '60s'])
        self.assertEqual(self.axis(45)[0], ['0', '20c', '40c', '60c'])


class Columns(Base):
    def columns(self, n, first=20260101):
        self.lua.execute('''
          _bars, _t0 = {}, os.time{ year = 2026, month = 1, day = 1, hour = 12 }
          for i = 1, %d do local d = os.date("*t", _t0 + (i - 1) * 86400)
            _bars[i] = { day = d.year * 10000 + d.month * 100 + d.day, copper = i * 100, diff = 100 } end''' % n)
        return list(self.lua.eval('ns.GoldPage.columns(_bars)').values())

    def test_a_bar_a_day_up_to_half_a_year(self):
        cols = self.columns(180)
        self.assertEqual(len(cols), 180)
        self.assertEqual((cols[0].label, cols[5].hover, cols[5].note), ('1 Jan', '6 Jan', '+1s that day'))
        self.assertEqual((cols[-1].label, cols[-1].hover), ('Today', 'Today'))

    def test_longer_is_a_bar_a_week_the_last_week_ends_today_and_no_change_is_lost(self):
        cols = self.columns(200)
        self.assertEqual(len(cols), 29)                                  # 28 whole weeks and the 4 days before them
        self.assertEqual(cols[-1].copper, 200 * 100)
        self.assertEqual(sum(c.diff for c in cols), 200 * 100)
        self.assertEqual((cols[0].diff, cols[1].diff, cols[1].note), (400, 700, '+7s that week'))
        self.assertEqual(cols[0].hover, 'Week to 4 Jan')

    def test_a_day_of_another_year_says_the_year(self):
        self.lua.execute('_b = { { day = 20251231, copper = 1, diff = 0 }, { day = 20260101, copper = 1, diff = 0 } }')
        self.assertEqual(self.lua.eval('ns.GoldPage.columns(_b)[1].hover'), '31 Dec 2025')

    def test_no_bars_no_columns(self):
        self.lua.execute('_b = {}')
        self.assertEqual(self.lua.eval('#ns.GoldPage.columns(_b)'), 0)


class Says(Base):
    """ns.GoldPage.view(period, days): the words and numbers of the page."""
    PERIOD = dict(now=1284 * G + 3600, change=642 * G, income=1018 * G, auction=861 * G, vendor=57 * G, otherIn=100 * G,
                  expenses=376 * G, purchases=291 * G, repairs=38 * G, flights=17 * G, trainers=10 * G, postage=0, otherOut=20 * G,
                  moved=0, mail=0, mailKnown=True, sold=43, ahSales=861 * G, back=0, paid=20 * G, hasSales=True, hasTrades=True, first=1, start=1)

    def view(self, days=30, bars=30, best=(13468, 'Black Lotus', 294 * G), since=None, chart='income', **over):
        p = self.lua.table_from({'days': bars, **self.PERIOD, **over})
        flow = {'ahSales': 30 * G, 'vendor': 39, 'purchases': 9 * G, 'repairs': 50}
        p.flow = self.lua.table_from([self.lua.table_from({'day': int((date(2026, 12, 1) + timedelta(i)).strftime('%Y%m%d')), **(flow if i % 3 else {})}) for i in range(p.days)])
        p.bars = self.lua.table_from([self.lua.table_from({'day': 20261201 + i, 'copper': 1, 'diff': 0}) for i in range(bars)])
        if best:
            p.best = self.lua.table_from(dict(zip(('id', 'name', 'copper'), best)))
        p.since = since
        return self.lua.eval('ns.GoldPage.view')(p, days, chart)

    def parts(self, v):
        return [(r.label, r.text, r.unit) for r in v.parts.values()]

    def card(self, v, i):
        c = v.cards[i]
        return c.value, c.unit, c.note

    def test_the_month_of_the_mock_up(self):
        v = self.view()
        self.assertEqual(self.card(v, 1), ('1,018', 'g', '33 a day'))
        self.assertEqual(self.card(v, 2), ('376', 'g', 'Purchases 291'))
        self.assertEqual(self.card(v, 3), ('43', None, 'On the auction house'))
        self.assertEqual(self.card(v, 4), ('294', 'g', 'Black Lotus'))
        self.assertEqual(v.cards[4].id, 13468)
        self.assertEqual((v.title, v.sum, v.unit, v.under, v.tone, v.why), ('Income by day', '918', 'g', 'in 30 days', None, 'Income above: +100g other'))
        self.assertEqual(self.parts(v), [('Auction', '861', 'g'), ('Vendor', '57', 'g'), ('Other', '100', 'g')])
        v = self.view(chart='expenses')
        self.assertEqual((v.title, v.sum, v.unit, v.under, v.why), ('Expenses by day', '356', 'g', 'in 30 days', 'Expenses above: +20g auction deposits'))
        self.assertEqual(self.parts(v), [('Purchases', '291', 'g'), ('Repairs', '38', 'g'), ('Flights', '17', 'g'), ('Trainers', '10', 'g')])
        v = self.view(chart='gold')
        self.assertEqual((v.title, v.sum, v.unit, v.under, v.tone, v.why, self.parts(v)), ("Torak's gold", '1,284', 'g', '+642 in 30 days', 'plus', None, []))

    def test_the_first_day_with_no_auction_sale(self):
        v = self.view(bars=1, best=None, sold=0, now=38 * G, change=23 * G, income=26 * G, auction=0, vendor=4 * G,
                      otherIn=22 * G, expenses=3 * G, purchases=0, repairs=1 * G, flights=2 * G, trainers=0, otherOut=0, hasSales=False, ahSales=0)
        self.assertEqual(self.card(v, 1)[2], 'Vendor 4 · other 22')
        self.assertEqual(self.card(v, 2)[2], 'Flights 2 · repairs 1')
        self.assertEqual(self.card(v, 3), (None, None, 'No auction sales yet'))
        self.assertEqual(self.card(v, 4), (None, None, 'Your first sale shows here'))
        self.assertEqual((v.sum, v.first, self.parts(v)), ('4', True, [('Auction', '0', 'g'), ('Vendor', '4', 'g'), ('Other', '22', 'g')]))

    def test_a_week_without_sales_does_not_say_there_were_never_any(self):
        v = self.view(days=7, bars=7, best=None, sold=0, ahSales=0)
        self.assertEqual((self.card(v, 3)[2], self.card(v, 4)[2]), ('No auction sales in 7 days', 'No auction sales in 7 days'))

    def test_a_new_character_with_silver_is_not_all_zeros(self):
        v = self.view(now=4250, change=-1250, income=300, auction=0, vendor=250, otherIn=50, expenses=1550, purchases=0,
                      repairs=1500, flights=0, trainers=0, otherOut=50, ahSales=0, paid=0)
        self.assertEqual((v.sum, v.unit, v.why), ('2', 's', 'Income above: +50c other'))
        self.assertEqual(self.card(v, 1), ('3', 's', '10c a day'))
        self.assertEqual(self.parts(v), [('Auction', '0', 'g'), ('Vendor', '2', 's'), ('Other', '50', 'c')])
        self.assertEqual(self.card(v, 2), ('15', 's', 'Repairs 15 · other <1'))

    def test_a_sum_has_its_silver_until_a_thousand_gold(self):
        """20g 97s read as 20 (owner, 25 Dec 2026)."""
        v = self.view(expenses=20 * G + 937, purchases=9 * G + 7696, repairs=0, flights=0, trainers=11 * G + 3240, otherOut=0, paid=0, chart='expenses')
        self.assertEqual((v.cards[2].value, v.cards[2].low, v.sum, v.low), ('20', '9', '21', '9'))
        self.assertEqual([(r.text, r.low) for r in v.parts.values()], [('9', '76'), ('11', '32')])
        v = self.view(income=1000 * G + 9900)
        self.assertEqual((v.cards[1].value, v.cards[1].low), ('1,000', None))
        self.assertEqual(self.view(income=950).cards[1].low, '50')             # 9s 50c

    def test_retail_shows_no_copper(self):
        self.lua.execute('ns.Kit.COPPER = false')
        v = self.view(income=950, expenses=30, purchases=0, repairs=0, flights=0, trainers=0, postage=30, otherOut=0, paid=0, chart='expenses')
        self.assertEqual([(c.value, c.unit, c.low) for c in (v.cards[1], v.cards[2])], [('9', 's', None), ('<1', 's', None)])
        self.assertEqual((v.sum, v.unit, v.message, self.parts(v)), ('<1', 's', None, [('Postage', '<1', 's')]))
        for copper, money, purse in ((30, '<1s', '0s'), (-30, '−<1s', '−0s'), (0, '0s', '0s'), (1791, '17s', '17s'), (119492791, '11,949g 27s', '11,949g 27s')):
            self.assertEqual(self.lua.eval('ns.Kit.money')(copper), money)
            self.assertEqual(self.lua.eval('(ns.Kit.purse(%d):gsub("|c%%x%%x%%x%%x%%x%%x%%x%%x", ""):gsub("|r", ""))' % copper), purse)

    def test_postage_is_named_only_when_it_is_a_hundredth_of_the_expenses(self):
        for postage, named in ((3 * G, False), (4 * G, True)):
            v = self.view(postage=postage, chart='expenses')
            self.assertEqual('Postage' in [r.label for r in v.parts.values()], named)

    def test_the_parts_add_up_to_the_number_above_them(self):
        v = self.view(bars=1, income=1019 * G + 2000, auction=861 * G + 6000, vendor=0, otherIn=157 * G + 6000)
        self.assertEqual(self.card(v, 1)[0::2], ('1,019', 'Auction 861 · other 158'))

    def test_income_is_never_below_zero_while_the_sales_wait_in_the_mailbox(self):
        v = self.view(income=-3 * G, auction=-7 * G, vendor=4 * G, otherIn=0, mail=50 * G, ahSales=43 * G)
        self.assertEqual((self.card(v, 1)[0], self.parts(v)[0]), ('4', ('Auction', '43', 'g')))
        self.assertEqual((v.sum, v.why), ('47', 'Income above: −43g still in the mailbox'))

    def test_large_parts_are_short_and_still_add_up(self):
        for income, auction, note in ((5999, 3010, 'Auction 3.0k · other 2.9k'), (13579, 12345, 'Auction 12k · other 1k'),
                                      (1500000, 1499999, 'Auction 1.4M · other 0.1M'), (13579, 13578, 'Auction 13k · other <1k')):
            v = self.view(bars=1, income=income * G, auction=auction * G, vendor=0, otherIn=(income - auction) * G)
            self.assertEqual(self.card(v, 1)[2], note)

    def test_nothing_earned_or_spent_is_said(self):
        v = self.view(income=0, auction=0, vendor=0, otherIn=0, expenses=0, purchases=0, repairs=0, flights=0, trainers=0,
                      otherOut=0, change=0)
        self.assertEqual((self.card(v, 1), self.card(v, 2)), (('0', None, 'Nothing earned'), ('0', None, 'Nothing spent')))
        v = self.view(change=0, chart='gold')
        self.assertEqual((v.under, v.tone), ('No change in 30 days', None))

    def test_a_record_younger_than_the_period_and_the_whole_record_name_their_first_day(self):
        since = self.lua.eval('os.time{ year = 2026, month = 12, day = 24, hour = 12 }')
        self.lua.execute('_now = os.time{ year = 2026, month = 12, day = 28, hour = 12 }; ns.now = function() return _now end')
        self.assertEqual(self.view(since=since, chart='gold').under, '+642 since 24 Dec')
        self.assertEqual(self.view(days=None, since=since, chart='gold').under, '+642 since 24 Dec')

    def test_why_the_gold_did_not_change_by_income_less_expenses(self):
        def why(**over):
            return self.view(chart='gold', **over).why
        self.assertEqual(why(moved=100 * G), '100g from your other characters')
        self.assertEqual(why(moved=-100 * G), '100g to your other characters')
        self.assertEqual(why(mail=688 * G), '688g from your sales is still in the mailbox')
        self.assertIsNone(why(mail=-688 * G))                            # older sales were taken: they are in the income
        self.assertEqual(why(moved=100 * G, mailKnown=False),
                         '100g from your other characters · Some sale gold may still be in the mailbox')

    def test_why_the_number_of_the_chart_is_not_the_counter_above(self):
        """The bars are what the log says; the counter is what really came: without the gold in the mailbox, with the rest."""
        def why(chart='income', **over):
            return self.view(chart=chart, **over).why
        same = dict(income=918 * G, otherIn=0)
        self.assertIsNone(why(**same))
        self.assertIsNone(why(income=918 * G + 39, otherIn=39))           # both are shown as 918
        self.assertEqual(why(ahSales=1161 * G, mail=300 * G, **same), 'Income above: −300g still in the mailbox')
        self.assertEqual(why(ahSales=811 * G, back=0, **same), 'Income above: +50g from earlier sales')
        self.assertEqual(why(ahSales=841 * G, back=20 * G, income=1018 * G), 'Income above: +20g deposits back · +100g other')
        self.assertEqual(why(mailKnown=False, mail=None, **same), 'Some sale gold may still be in the mailbox')
        self.assertEqual(why('expenses', expenses=388 * G, otherOut=32 * G), 'Expenses above: +20g auction deposits · +12g other')
        self.assertIsNone(why('expenses', expenses=356 * G, otherOut=0, paid=0, mailKnown=False))

    def test_the_bars_of_income_and_expenses(self):
        v = self.view()
        self.assertEqual([(c.gold, c.unit, c.note) for c in list(v.columns.values())[:2]], [('0', 'c', 'No sales'), ('30', 'g', 'Auction 30g · Vendor 39c')])
        v = self.view(chart='expenses')
        self.assertEqual([c.note for c in list(v.columns.values())[:2]], ['No expenses', 'Purchases 9g · Repairs 50c'])
        v = self.view(bars=3, days=7, start=self.lua.eval('os.time{ year = 2026, month = 12, day = 1, hour = 12 }'))
        self.assertTrue(v.under.startswith('since 1 Dec'), v.under)        # the log is younger than the week
        v = self.view(days=None, bars=400)
        self.assertEqual(v.title, 'Income by week')
        self.assertIn(v.columns[2].copper, (4 * (30 * G + 39), 5 * (30 * G + 39)))
        self.assertIn(' · Vendor ', v.columns[2].note)

    def test_a_chart_with_nothing_in_it_says_so_without_an_axis(self):
        for chart, never, month, ever in (('income', 'Your first sale or expense shows here', 'No sales in 30 days', 'No sales yet'),
                                          ('expenses', 'Your first sale or expense shows here', 'No purchases or payments in 30 days', 'No purchases or payments yet')):
            none = dict(chart=chart, ahSales=0, vendor=0, purchases=0, repairs=0, flights=0, trainers=0, best=None, sold=0)
            for text, more in ((never, dict(hasTrades=False)), (month, {}), (ever, dict(days=None))):
                v = self.view(**none, **more)
                self.assertEqual((v.message, len(v.columns)), (text, 0))

    def test_other_gold_known_for_a_part_of_the_period_says_since_when(self):
        self.lua.execute('_now = os.time{ year = 2026, month = 12, day = 28, hour = 12 }; ns.now = function() return _now end')
        v = self.view(otherFrom=self.lua.eval('_now - 4 * 86400'))
        self.assertEqual(self.parts(v)[2], ('Other since 24 Dec', '100', 'g'))
        self.assertEqual(len(self.parts(self.view(otherFrom=1, otherIn=0))), 2)
        self.assertEqual(len(self.parts(self.view(income=1018 * G, otherIn=10 * G))), 2)             # under a hundredth of the income
        self.assertEqual(self.parts(self.view(income=1018 * G, otherIn=11 * G))[2][1], '11')

    def test_the_gold_has_a_chart_after_a_week_of_it(self):
        ready = self.lua.eval('function(age) return ns.GoldPage.goldReady({ first = ns.now() - age }) end')
        self.assertEqual([ready(7 * 86400 - 1), ready(7 * 86400)], [False, True])


class Age(Base):
    def age(self, data):
        self.lua.execute('PriceHeadAppData = ' + data)
        got = self.lua.eval('ns.Prices.age()')
        return got if isinstance(got, tuple) else (got, None)

    def test_the_app_prices_are_old_after_three_hours_and_none_is_none(self):
        self.lua.execute('_n = ns.now()')
        data = '{ at = _n - %d, house = "H", region = "eu", items = { [1] = { 1 } } }'
        now = self.lua.eval('_n')
        self.assertEqual(self.age(data % 10800), ('ok', now - 10800))
        self.assertEqual(self.age(data % 10801), ('old', now - 10801))
        self.assertEqual(self.age('nil'), ('none', None))


class Window(Base):
    def setUp(self):
        super().setUp()
        self.do('UIParent._width, UIParent._height = 1500, 900; _said = {}; _t = 1798000000; '
                'PriceHeadDB.chars[ns.char()].gold, PriceHeadDB.chars[ns.char()].goldFrom = nil, nil; setmoney(1284 * 10000)')

    def do(self, code):
        self.lua.execute(code)

    def ev(self, code):
        return self.lua.eval(code)

    def ph(self, word=''):
        self.do(f'SlashCmdList["PRICEHEAD"]("{word}")')
        self.assertNotIn('shown once', self.said())                 # ns.safe's line
        self.assertEqual(self.ev('PriceHeadDB.err and #PriceHeadDB.err or 0'), 0)

    def said(self):
        return self.ev('table.concat(_said, "\\n")')

    def tick(self, seconds):
        self.do(f'PriceHeadWindow._h.OnUpdate(PriceHeadWindow, {seconds})')

    def texts(self):
        """Every text on the open window."""
        self.do("""function seen(w, out) for _, k in ipairs(w._kids or {}) do if k._shown then
          if k._kind == "FontString" and (k._text or "") ~= "" then out[#out + 1] = k._text end; seen(k, out) end end return out end""")
        return list(self.ev('seen(PriceHeadWindow, {})').values())

    def test_ph_opens_and_closes_it_and_status_still_prints_the_state(self):
        self.assertIsNone(self.ev('PriceHeadWindow'))               # nothing is built before it is asked for
        self.ph()
        self.assertIs(self.ev('PriceHeadWindow:IsShown()'), True)
        self.assertEqual(self.said(), '')
        self.ph()
        self.assertIs(self.ev('PriceHeadWindow:IsShown()'), False)
        self.ph('status')
        self.assertIn('No errors', self.said())
        self.assertIs(self.ev('PriceHeadWindow:IsShown()'), False)

    def test_escape_knows_it_once(self):
        for _ in range(3):
            self.ph()
        self.assertEqual(list(self.ev('UISpecialFrames').values()), ['PriceHeadWindow'])

    def test_the_first_day_has_no_periods_and_no_axis(self):
        self.ph()
        texts = self.texts()
        for text in ('Income by day', 'Your first sale or expense shows here', 'No auction sales yet',
                     'Torak Gorehowl · Horde', 'No prices yet'):
            self.assertIn(text, texts)
        self.assertNotIn('7D', texts)
        self.assertNotIn('Gold', texts)                             # its chart needs a week
        for text in ('WoW Forever', 'Trading', 'My gold'):          # the game is known, and four pages need no groups
            self.assertNotIn(text, texts)
        self.assertEqual([t for t in texts if t in ('Gold Ledger', 'Inventory', 'Trades & Expenses', 'Settings')][:4],
                         ['Gold Ledger', 'Inventory', 'Trades & Expenses', 'Settings'])

    def test_the_surname_is_shortened_when_the_header_has_no_room(self):
        """A letter at a time, never the first name or the side; the title of the chart stays short."""
        self.do('UnitFullName = function() return "Mirel", "%s" end; fire("PLAYER_LOGIN")' % ('Ä' * 60))
        self.ph()
        who = next(t for t in self.texts() if t.startswith('Mirel'))
        self.assertRegex(who, '^Mirel Ä+… · Horde$')                # the regex also says no letter was cut in two
        self.assertLess(self.ev('PriceHeadWindow.who:GetWidth()'), 1300)
        self.do('PriceHeadWindow:SetGold(1); PriceHeadWindow:SetPlace(function(s) return s and "Mirel " .. s or "Mirel" end, ("R"):rep(400), "Example")')
        self.assertIn('Mirel E…', self.texts())

    def test_on_retail_the_header_names_the_realm_apart(self):
        self.do('WOW_PROJECT_ID = 1; GetRealmName = function() return "Far Realm" end; fire("PLAYER_LOGIN")')
        self.ph()
        self.assertIn('Torak · Horde', self.texts())
        self.assertIn('Far Realm', self.texts())

    def test_a_month_has_periods_and_a_click_changes_them(self):
        self.do("""local me = PriceHeadDB.chars[ns.char()]
          me.gold = me.gold or {}; for i = 1, 40 do local ts = ns.now() - i * 86400; me.gold[ns.Gold.day(ts)] = { (1284 - i) * 10000, ts }; me.goldFrom = { (1284 - i) * 10000, ts } end""")
        self.ph()
        self.do(self.FIND + '; click(button("Gold"))')
        self.assertIn('+30 in 30 days', self.texts())
        self.do('click(button("7D"))')
        self.assertIn('+7 in 7 days', self.texts())
        self.ph()
        self.ph()
        self.assertIn('Income by day', self.texts())                       # it opens afresh here too

    def test_a_log_older_than_the_gold_shows_its_income_and_expenses(self):
        """0.32.0 said "No auction sales yet" to a character with hundreds of them."""
        self.do("""for d = 20, 1, -1 do for i, l in ipairs({ "as|2589|Linen Cloth|2|10000|500|0", "vs|2589|Linen Cloth|1|100|0|0", "rp|0||1|300|0|0" }) do
          PriceHeadDB.log[#PriceHeadDB.log + 1] = ("%d|%s|%s"):format(ns.now() - d * 86400, l, ns.char()) end end """ + self.FIND)
        self.ph()
        texts = self.texts()
        for text in ('Income by day', '19', '7D', 'Auction'):
            self.assertIn(text, texts)
        self.assertNotIn('Gold', texts)
        self.do('kind("Bars").plot:SetSize(900, 300); ns.Window.open("gold"); _b = kind("Bars").bars[1]; _b._h.OnEnter(_b)')
        self.assertIn('Auction 95s · Vendor 1s', self.texts())
        self.do('click(button("Expenses"))')
        for text in ('Expenses by day', '60', 'Repairs'):
            self.assertIn(text, self.texts())
        self.assertEqual(self.ev('kind("Bars")._points[2][3]'), -99)
        self.do('for i, k in ipairs({ "tx", "tr", "ab" }) do PriceHeadDB.log[#PriceHeadDB.log + 1] = ("%d|%s|7|X|1|900|0|0|%s"):format(ns.now(), k, ns.char()) end; ns.Window.open("gold")')
        self.assertEqual(self.ev('kind("Bars")._points[#kind("Bars")._points][3]'), -117)      # four parts do not lie on the chart

    def test_a_small_screen_shrinks_it_a_usual_one_does_not(self):
        self.ph()
        self.assertEqual(self.ev('PriceHeadWindow:GetScale()'), 1)
        self.do('UIParent._width = 1300; fire("DISPLAY_SIZE_CHANGED")')
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 0.9, 3)

    def test_the_header_has_the_whole_purse_and_on_retail_the_realm(self):
        for copper, text in ((870160, '87g 1s 60c'), (12840000, '1,284g 0s 0c'), (870005, '87g 0s 5c'), (805, '8s 5c'), (7, '7c'), (0, '0c')):
            self.do('GetMoney = function() return %d end; ns.Window.open("gold")' % copper)
            self.assertEqual(self.ev('PriceHeadWindow.gold.label._text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")')[0], text)
        self.do('WOW_PROJECT_ID = 1; GetRealmName = function() return "Example Realm" end; ns.Window.open("gold")')
        self.assertIn('Example Realm', self.texts())
        self.assertIs(self.ev('PriceHeadWindow.who._points[1][2] == PriceHeadWindow.where'), True)
        self.do('WOW_PROJECT_ID = 18; ns.Window.open("gold")')
        self.assertIs(self.ev('PriceHeadWindow.who._points[1][2] == PriceHeadWindow.prices'), True)          # no gap where a realm would be

    def test_the_best_seller_has_the_games_tooltip(self):
        self.do(self.FIND + '''; _ids = {}; GameTooltip = CreateFrame("Frame"); GameTooltip.SetHyperlink = function(_, l) _ids[#_ids + 1] = l end
          PriceHeadDB.log[1] = ("%d|as|2589|Linen Cloth|2|10000|500|0|%s"):format(ns.now() - 60, ns.char()); ns.Window.open("gold")
          _z = find(PriceHeadWindow, function(k) return rawget(k, "kitKind") == "Counter" and k.zone:IsShown() end).zone; _z._h.OnEnter(_z)''')
        self.assertEqual(list(self.ev('_ids').values()), ['item:2589'])
        self.do('_z._h.OnLeave(_z)')
        self.assertFalse(self.ev('GameTooltip:IsShown()'))

    FIND = """function find(w, test) for _, k in ipairs(w._kids or {}) do if test(k) then return k end; local f = find(k, test); if f then return f end end end
      function button(text) return find(PriceHeadWindow, function(k) return k._kind == "Button" and type(rawget(k, "label")) == "table" and k.label._text == text and k:IsVisible() end) end
      function kind(name) return find(PriceHeadWindow, function(k) return rawget(k, "kitKind") == name and k:IsVisible() end) end"""

    def test_it_opens_afresh_every_time(self):
        """Owner, 25 Dec 2026: in the middle, on the Gold Ledger, with nothing searched and the usual filters and sorting."""
        self.do(self.FIND)
        self.do("""for d = 20, 1, -1 do PriceHeadDB.log[#PriceHeadDB.log + 1] = ("%d|as|2589|Linen Cloth|2|10000|500|0|%s"):format(ns.now() - d * 86400, ns.char()) end""")
        self.ph()
        self.do('click(button("7D")); ns.Window.open("trades"); click(button("Purchases")); type_in(kind("Search").box, "linen"); click(kind("Table").heads[1])')
        self.do('PriceHeadWindow:Place(100, -50)')
        self.do('_real = PriceHeadWindow._h.OnHide; _real(PriceHeadWindow)')                # hidden with the whole interface (Alt-Z): nothing changes
        self.assertEqual((self.ev('PriceHeadWindow.x'), self.ev('kind("Search").box:GetText()')), (100, 'linen'))
        self.ph()
        self.ph()
        self.assertEqual((self.ev('PriceHeadWindow.x'), self.ev('PriceHeadWindow.y')), (0, 0))
        self.assertIn('Items sold', self.texts())
        self.assertEqual(self.ev('kind("Choice").selected'), 30)
        self.do('ns.Window.open("trades")')
        self.assertEqual((self.ev('kind("Choice").selected'), self.ev('kind("Search").box:GetText()'), self.ev('kind("Search").hint:IsShown()')), ('all', '', True))
        self.assertEqual([self.ev('kind("Table").heads[%d].arrow:IsShown()' % i) for i in (1, 6)], [False, True])
        self.assertEqual(self.ev('kind("Table").count'), 20)

    def drag(self, dx, dy):
        """The corner, pulled by so much of the screen."""
        self.do('_g = PriceHeadWindow.grip; _mouse = { 1000, 200 }; _g._h.OnMouseDown(_g, "LeftButton"); _mouse = { 1000 + %f, 200 + %f }; _g._h.OnUpdate(_g); _g._h.OnMouseUp(_g)' % (dx, dy))

    def edges(self):
        s = self.ev('PriceHeadWindow:GetScale()')
        return (self.ev('PriceHeadWindow.x') - 650 * s, self.ev('PriceHeadWindow.y') + 376 * s)

    def reload(self):
        self.lua.globals().ns = self.ns = R.load_addon(self.lua)
        self.lua.globals().fire('ADDON_LOADED', 'PriceHead')
        self.lua.globals().fire('PLAYER_LOGIN')

    def test_the_corner_scales_it_and_the_size_is_kept_for_every_character(self):
        self.do('UIParent._width, UIParent._height = 1970, 1238')
        self.ph()
        before = self.edges()
        self.drag(130, -75.2)                                                              # a tenth of the window each way
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 1.1)
        for a, b in zip(before, self.edges()):
            self.assertAlmostEqual(a, b)                                                   # its top left did not move
        self.assertAlmostEqual(self.ev('PriceHeadDB.opt.size'), 1.1)
        self.ph()
        self.ph()
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 1.1)
        self.assertEqual(self.ev('PriceHeadWindow.x'), 0)
        self.do('UnitFullName = function() return "Bob", "Elsewhere" end; UnitName = function() return "Bob" end')
        self.reload()
        self.ph()
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 1.1)
        self.do('ns.Options.reset()')                                                      # the settings are not the window's size
        self.assertAlmostEqual(self.ev('PriceHeadDB.opt.size'), 1.1)

    def test_the_size_has_its_limits(self):
        self.do('UIParent._width, UIParent._height = 1970, 1238')
        self.ph()
        self.drag(-3000, 3000)
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 0.7)
        self.do('PriceHeadWindow:Place(-900, 600)')
        self.drag(3000, -3000)
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 0.9 * 1970 / 1300)     # nine tenths of the screen come before 1.5
        self.do('UIParent._width, UIParent._height = 4000, 3000; PriceHeadWindow:Place(-2000, 1500)')
        self.drag(5000, -5000)
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 1.5)
        self.do('UIParent._width, UIParent._height = 1970, 1238; PriceHeadWindow:SetOwnScale(1); PriceHeadWindow:Place(300, 0)')
        before = self.edges()
        self.drag(3000, -3000)                                                             # near the right edge: only up to it
        self.assertAlmostEqual(self.edges()[0], before[0])
        self.assertLessEqual(self.ev('PriceHeadWindow.x') + 650 * self.ev('PriceHeadWindow:GetScale()'), 985.001)

    def test_a_smaller_screen_shrinks_it_but_the_choice_stays(self):
        self.do('UIParent._width, UIParent._height = 1970, 1238')
        self.ph()
        self.drag(260, -150.4)
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 1.2)
        self.do('UIParent._width, UIParent._height = 1000, 768; fire("UI_SCALE_CHANGED")')
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 0.9 * 1000 / 1300)
        self.assertAlmostEqual(self.ev('PriceHeadDB.opt.size'), 1.2)
        self.do('UIParent._width, UIParent._height = 1970, 1238; fire("DISPLAY_SIZE_CHANGED")')
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), 1.2)

    def test_a_double_click_brings_the_size_of_the_screen_back_and_a_click_changes_nothing(self):
        self.do('UIParent._width, UIParent._height = 1970, 1238')
        self.ph()
        own = self.ev('PriceHeadWindow:GetScale()')
        self.drag(1, 0)
        self.assertIsNone(self.ev('PriceHeadDB.opt.size'))
        self.drag(-200, 100)
        self.assertLess(self.ev('PriceHeadWindow:GetScale()'), own)
        before = self.edges()
        self.do('_g._h.OnMouseDown(_g, "LeftButton"); _g._h.OnMouseUp(_g); _g._h.OnDoubleClick(_g)')
        self.assertIsNone(self.ev('PriceHeadDB.opt.size'))
        self.assertAlmostEqual(self.ev('PriceHeadWindow:GetScale()'), own)
        for a, b in zip(before, self.edges()):
            self.assertAlmostEqual(a, b)

    def test_the_corner_says_what_it_does_and_escape_ends_a_drag(self):
        self.ph()
        self.do('_g = PriceHeadWindow.grip; _grey = _g.icon._vertex[1]; _g._h.OnEnter(_g)')
        self.assertIn('Drag to resize, double-click to reset', self.texts())
        self.assertNotEqual(self.ev('_g.icon._vertex[1]'), self.ev('_grey'))
        self.do('_g._h.OnLeave(_g)')
        self.assertNotIn('Drag to resize, double-click to reset', self.texts())
        self.assertEqual(self.ev('_g.icon._vertex[1]'), self.ev('_grey'))
        self.do('_mouse = { 1000, 200 }; _g._h.OnMouseDown(_g, "LeftButton"); _mouse = { 800, 300 }; _g._h.OnUpdate(_g)')
        self.ph()
        self.assertIsNone(self.ev('_g._h.OnUpdate'))
        self.assertIsNotNone(self.ev('PriceHeadDB.opt.size'))

    def test_it_follows_the_gold_once_a_second_and_closed_it_calculates_nothing(self):
        self.ph()
        self.do('_n = 0; local real = ns.Book.ledger; ns.Book.ledger = function(d) _n = _n + 1; return real(d) end')
        self.tick(0.5)
        self.do('setmoney(1300 * 10000); setmoney(1301 * 10000)')
        self.assertEqual(self.ev('_n'), 0)
        self.tick(0.6)
        self.assertEqual(self.ev('_n'), 1)
        self.assertTrue(any(t.startswith('1,301') for t in self.texts()))
        self.tick(0.5)
        self.assertEqual(self.ev('_n'), 1)
        self.ph()
        self.do('setmoney(1400 * 10000)')
        self.assertEqual(self.ev('_n'), 1)

    def test_a_sale_shows_when_it_is_logged_before_its_gold_is_taken(self):
        self.ph()
        self.do('_n = 0; local real = ns.Book.ledger; ns.Book.ledger = function(d) _n = _n + 1; return real(d) end')
        self.tick(1.1)
        self.assertEqual(self.ev('_n'), 0)
        self.do('PriceHeadDB.log[#PriceHeadDB.log + 1] = "1798000000|as|2589|Linen Cloth|1|100|5|0|" .. ns.char()')
        self.tick(1.1)
        self.assertEqual(self.ev('_n'), 1)

    def test_an_item_that_never_loads_is_asked_for_once_and_one_that_loads_fills_the_page(self):
        self.do('_asked = 0; C_Item.RequestLoadItemDataByID = function() _asked = _asked + 1 end')
        for _ in range(3):
            self.do('ns.Window.itemLook(77)')
        self.assertEqual(self.ev('_asked'), 1)
        self.ph()
        self.do('_n = 0; local real = ns.Book.ledger; ns.Book.ledger = function(d) _n = _n + 1; return real(d) end; '
                'fire("ITEM_DATA_LOAD_RESULT", 77, false)')
        self.tick(1.1)
        self.assertEqual(self.ev('_n'), 0)
        self.do('fire("ITEM_DATA_LOAD_RESULT", 77, true)')
        self.tick(1.1)
        self.assertEqual(self.ev('_n'), 1)

    def test_the_age_of_the_prices(self):
        self.do('PriceHeadAppData = { at = ns.now() - 720, house = "H", region = "eu", items = { [1] = { 1 } } }')
        self.ph()
        self.assertIn('Prices 12 min ago', self.texts())
        fresh = self.ev('PriceHeadWindow.prices.fill._vertex[1]')
        self.do('PriceHeadAppData.at = ns.now() - 14400')
        self.tick(61)
        self.assertIn('Prices 4 h ago', self.texts())
        self.assertNotEqual(self.ev('PriceHeadWindow.prices.fill._vertex[1]'), fresh)


if __name__ == '__main__':
    unittest.main()
