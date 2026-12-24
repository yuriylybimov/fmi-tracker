"""0.32.0: the window. Here: what the Gold ledger page says for a period (no frames), and how old the prices are."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

ROOT = Path(__file__).resolve().parents[1]
G = 10000


def load(lua, ns, name):
    run = lua.eval('function(src, name, ns) return assert((loadstring or load)(src, "@" .. name))("PriceHead", ns) end')
    run((ROOT / name).read_text(encoding='utf-8'), name, ns)


@unittest.skipIf(R is None, 'lupa is not installed')
class Base(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = nil')
        self.ns = self.lua.globals().ns = R.load_addon(self.lua)
        if self.lua.eval('ns.GoldPage') is None:
            load(self.lua, self.ns, 'UI/GoldPage.lua')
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
        self.assertEqual((cols[0].label, cols[5].hover, cols[5].tail), ('1 Jan', '6 Jan', 'that day'))
        self.assertEqual((cols[-1].label, cols[-1].hover), ('Today', 'Today'))

    def test_longer_is_a_bar_a_week_the_last_week_ends_today_and_no_change_is_lost(self):
        cols = self.columns(200)
        self.assertEqual(len(cols), 29)                                  # 28 whole weeks and the 4 days before them
        self.assertEqual(cols[-1].copper, 200 * 100)
        self.assertEqual(sum(c.diff for c in cols), 200 * 100)
        self.assertEqual((cols[0].diff, cols[1].diff, cols[1].tail), (400, 700, 'that week'))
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
                  expenses=376 * G, purchases=291 * G, repairs=38 * G, flights=17 * G, trainers=10 * G, otherOut=20 * G,
                  moved=0, mail=0, mailKnown=True, sold=43)

    def view(self, days=30, bars=30, best=(13468, 'Black Lotus', 294 * G), since=None, **over):
        p = self.lua.table_from({**self.PERIOD, **over})
        p.bars = self.lua.table_from([self.lua.table_from({'day': 20261201 + i, 'copper': 1, 'diff': 0}) for i in range(bars)])
        if best:
            p.best = self.lua.table_from(dict(zip(('id', 'name', 'copper'), best)))
        p.since = since
        return self.lua.eval('ns.GoldPage.view')(p, days)

    def card(self, v, i):
        c = v.cards[i]
        return c.value, c.unit, c.note

    def test_the_month_of_the_mock_up(self):
        v = self.view()
        self.assertEqual(self.card(v, 1), ('1,018', 'g', 'Auction 861 · other 157'))
        self.assertEqual(self.card(v, 2), ('376', 'g', 'Purchases 291 · other 85'))
        self.assertEqual(self.card(v, 3), ('43', None, 'On the auction house'))
        self.assertEqual(self.card(v, 4), ('294', 'g', 'Black Lotus'))
        self.assertEqual(v.cards[4].id, 13468)
        self.assertEqual((v.gold, v.unit, v.change, v.tone, v.why), ('1,284', 'g', '+642 in 30 days', 'plus', None))

    def test_the_first_day_with_no_auction_sale(self):
        v = self.view(bars=1, best=None, sold=0, now=38 * G, change=23 * G, income=26 * G, auction=0, vendor=4 * G,
                      otherIn=22 * G, expenses=3 * G, purchases=0, repairs=1 * G, flights=2 * G, trainers=0, otherOut=0)
        self.assertEqual(self.card(v, 1)[2], 'Vendor 4 · other 22')
        self.assertEqual(self.card(v, 2)[2], 'Flights 2 · repairs 1')
        self.assertEqual(self.card(v, 3), ('—', None, 'No auction sales yet'))
        self.assertEqual(self.card(v, 4), ('—', None, 'Your first sale shows here'))
        self.assertEqual((v.change, v.first), ('+23 today', True))

    def test_a_week_without_sales_does_not_say_there_were_never_any(self):
        v = self.view(days=7, bars=7, best=None, sold=0)
        self.assertEqual((self.card(v, 3)[2], self.card(v, 4)[2]), ('No auction sales in 7 days', 'No auction sales in 7 days'))

    def test_a_new_character_with_silver_is_not_all_zeros(self):
        v = self.view(now=4250, change=-1250, income=300, auction=0, vendor=250, otherIn=50, expenses=1550, purchases=0,
                      repairs=1500, flights=0, trainers=0, otherOut=50)
        self.assertEqual((v.gold, v.unit, v.change, v.tone), ('42', 's', '-12s in 30 days', 'minus'))
        self.assertEqual(self.card(v, 1), ('3', 's', 'Vendor 2 · other 1'))
        self.assertEqual(self.card(v, 2), ('15', 's', 'Repairs 15 · other <1'))

    def test_the_parts_add_up_to_the_number_above_them(self):
        v = self.view(income=1019 * G + 2000, auction=861 * G + 6000, vendor=0, otherIn=157 * G + 6000)
        self.assertEqual(self.card(v, 1)[0::2], ('1,019', 'Auction 861 · other 158'))

    def test_income_is_never_below_zero_while_the_sales_wait_in_the_mailbox(self):
        v = self.view(income=-3 * G, auction=-7 * G, vendor=4 * G, otherIn=0, mail=50 * G)
        self.assertEqual(self.card(v, 1), ('4', 'g', 'Vendor'))
        self.assertEqual(v.why, '50 from your sales is still in the mailbox')

    def test_nothing_earned_or_spent_is_said(self):
        v = self.view(income=0, auction=0, vendor=0, otherIn=0, expenses=0, purchases=0, repairs=0, flights=0, trainers=0,
                      otherOut=0, change=0)
        self.assertEqual((self.card(v, 1), self.card(v, 2)), (('0', None, 'Nothing earned'), ('0', None, 'Nothing spent')))
        self.assertEqual((v.change, v.tone), ('No change in 30 days', None))

    def test_a_record_younger_than_the_period_and_the_whole_record_name_their_first_day(self):
        since = self.lua.eval('os.time{ year = 2026, month = 12, day = 24, hour = 12 }')
        self.lua.execute('_now = os.time{ year = 2026, month = 12, day = 28, hour = 12 }; ns.now = function() return _now end')
        self.assertEqual(self.view(since=since).change, '+642 since 24 Dec')
        self.assertEqual(self.view(days=None, since=since).change, '+642 since 24 Dec')

    def test_why_income_less_expenses_is_not_the_change(self):
        self.assertEqual(self.view(moved=100 * G).why, '100 from your other characters')
        self.assertEqual(self.view(moved=-100 * G).why, '100 to your other characters')
        self.assertEqual(self.view(mail=688 * G).why, '688 from your sales is still in the mailbox')
        self.assertIsNone(self.view(mail=-688 * G).why)                  # older sales were taken: they are in the income
        self.assertEqual(self.view(mailKnown=False, mail=None).why, 'Some sale gold may still be in the mailbox')
        self.assertEqual(self.view(moved=100 * G, mailKnown=False).why,
                         '100 from your other characters · Some sale gold may still be in the mailbox')


class Age(Base):
    def age(self, data):
        self.lua.execute('PriceHeadAppData = ' + data)
        got = self.lua.eval('ns.Prices.age()')
        return got if isinstance(got, tuple) else (got, None)

    def test_the_app_prices_are_old_after_an_hour_and_none_is_none(self):
        self.lua.execute('_n = ns.now()')
        data = '{ at = _n - %d, house = "H", region = "eu", items = { [1] = { 1 } } }'
        now = self.lua.eval('_n')
        self.assertEqual(self.age(data % 3600), ('ok', now - 3600))
        self.assertEqual(self.age(data % 3601), ('old', now - 3601))
        self.assertEqual(self.age('nil'), ('none', None))


if __name__ == '__main__':
    unittest.main()
