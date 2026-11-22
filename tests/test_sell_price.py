"""Sell from Watch: price and warnings as pure functions (Sell/Price.lua). Values are in copper."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None


def L(*levels):
    """Lua text of a book's levels: (price, units) or (price, units, 'own')."""
    return '{' + ','.join('{price=%d,units=%d,own=%s}' % (p, u, 'true' if len(x) > 2 else 'false')
                          for x in levels for p, u in [x[:2]]) + '}'


@unittest.skipIf(R is None, 'lupa is not installed')
class SellPrice(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('FMITrackerDB = nil')
        self.ns = R.load_addon(self.lua)
        self.run_ = self.lua.eval('function(ns, code) return assert((loadstring or load)(code))(ns) end')

    def call(self, code):
        """Runs Lua code with ns as `...`; returns what the code returns."""
        return self.run_(self.ns, code)

    def propose(self, levels, commodity=True, lifo=True, usual=None, edition='forever'):
        return self.call('local ns = ... ns.Sell.LIFO = %s '
                         'local r = ns.Sell.Propose({commodity=%s, levels=%s}, {usual=%s, edition="%s"}) '
                         'return r.price, r.alt, r.reason'
                         % (str(lifo).lower(), str(commodity).lower(), levels, 'nil' if usual is None else usual, edition))

    def codes(self, card):
        s = self.call('local ns = ... local o = {} for _, w in ipairs(ns.Sell.Warnings({%s})) do o[#o+1] = w.code end '
                      'return table.concat(o, ",")' % card)
        return s.split(',') if s else []

    BOOK = '{commodity=true, levels=' + L((600, 212), (640, 80)) + '}'

    def test_beside_puts_a_price_next_to_a_level(self):
        # the lot click of the screen: a commodity matches the level (LIFO), an item goes one copper below
        b = lambda commodity, edition='forever': self.call(
            'local ns = ... ns.Sell.LIFO = true return ns.Sell.Beside({commodity=%s, levels=%s}, {price=1234, units=5}, "%s")'
            % (str(commodity).lower(), L((1234, 5)), edition))
        self.assertEqual(b(True), 1234)
        self.assertEqual(b(False), 1233)
        self.assertEqual(b(False, 'retail'), 1300)                    # whole silver, never 0

    def test_commodity_matches_the_lowest_other_price_when_lifo(self):
        self.assertEqual(self.propose(L((600, 212), (640, 80)), lifo=True), (600, None, 'match'))

    def test_commodity_undercuts_by_one_copper_without_lifo(self):
        self.assertEqual(self.propose(L((600, 212), (640, 80)), lifo=False), (599, None, 'undercut'))

    def test_item_undercuts_by_one_copper(self):
        self.assertEqual(self.propose(L((1500, 1)), commodity=False)[::2], (1499, 'undercut'))

    def test_own_lowest_lot_is_not_undercut(self):
        self.assertEqual(self.propose(L((600, 20, 'own'), (640, 80))), (600, None, 'own'))

    def test_bait_offers_the_next_level(self):
        lv = L((200, 1), (720, 300), (740, 100))
        self.assertEqual(self.propose(lv, commodity=True, lifo=True), (720, 200, 'bait'))
        self.assertEqual(self.propose(lv, commodity=True, lifo=False), (719, 199, 'bait'))
        self.assertEqual(self.propose(lv, commodity=False, lifo=True), (719, 199, 'bait'))

    def test_no_bait_when_the_cheap_level_is_not_tiny_or_not_far_below_the_next(self):
        self.assertEqual(self.propose(L((200, 100), (720, 300)))[2], 'match')       # 100 of 400 units
        self.assertEqual(self.propose(L((650, 1), (720, 300)))[2], 'match')         # 650 >= 0.8 * 720

    def test_no_competition_takes_the_usual_price(self):
        self.assertEqual(self.propose('{}', usual=740), (740, None, 'usual'))

    def test_no_competition_and_no_usual_gives_no_price(self):
        self.assertEqual(self.propose('{}'), (None, None, 'none'))

    def test_retail_price_rounds_up_to_silver_and_never_below_1s(self):
        self.assertEqual(self.propose(L((600, 5)), commodity=True, lifo=True, edition='retail')[0], 600)
        self.assertEqual(self.propose(L((1500, 1)), commodity=False, edition='retail')[0], 1500)   # 1499 up
        self.assertEqual(self.propose(L((1550, 1)), commodity=False, edition='retail')[0], 1600)   # 1549 up
        self.assertEqual(self.propose(L((50, 5)), commodity=True, lifo=True, edition='retail')[0], 100)
        self.assertEqual(self.propose(L((50, 5)), commodity=True, lifo=True, edition='forever')[0], 50)
        self.call('local ns = ... assert(ns.Sell.ValidPrice(99, "retail") == false) '
                  'assert(ns.Sell.ValidPrice(100, "retail") == true) '
                  'assert(ns.Sell.ValidPrice(1, "forever") == true) '
                  'assert(ns.Sell.ValidPrice(0, "forever") == false)')

    def test_cut_is_15_percent_at_the_neutral_house(self):
        self.assertEqual(self.call('local ns = ... return ns.Sell.Cut("Neutral"), ns.Sell.Cut("Horde"), ns.Sell.Cut("Alliance")'),
                         (0.15, 0.05, 0.05))

    def test_durations_per_edition(self):
        self.assertEqual(self.call('local ns = ... return table.concat(ns.Sell.Durations("forever"), ","), '
                                   'table.concat(ns.Sell.Durations("retail"), ",")'), ('2,8,24', '12,24,48'))
        self.assertEqual(self.call('local ns = ... return ns.Sell.Duration(5, "forever"), ns.Sell.Duration(30, "forever"), '
                                   'ns.Sell.Duration(nil, "forever")'), (8, 24, 24))

    def test_thresholds(self):
        self.assertEqual(self.call('local ns = ... local T = ns.Sell.T return T.MIN_USUAL, T.CHEAP, T.HIGH, T.STALE_H, T.BAIT_UNITS, T.BAIT_GAP'),
                         (0.70, 0.15, 2.0, 6, 0.05, 0.80))

    def test_hours_to_sell_counts_cheaper_units_first(self):
        h = self.call('local ns = ... return ns.Sell.HoursToSell(%s, 600, 40, 300)' % self.BOOK)
        self.assertAlmostEqual(h, (212 + 40) / 300 * 24)
        self.assertIsNone(self.call('local ns = ... return ns.Sell.HoursToSell(%s, 600, 40, nil)' % self.BOOK))

    def test_net_is_the_sale_after_the_cut_minus_the_deposit(self):
        self.assertEqual(self.call('local ns = ... return ns.Sell.Net(1000, 3, 0.05, 100)'), 2750)

    def test_vendor_pays_more_is_the_first_warning(self):
        card = 'price=21, qty=1, vendor=25, cut=0.05, deposit=0, usual=1000'
        self.assertEqual(self.codes(card)[0], 'vendor')
        self.assertTrue(self.call('local ns = ... return ns.Sell.Blocking("vendor")'))
        self.assertTrue(self.call('local ns = ... return ns.Sell.Blocking("below_min")'))
        self.assertFalse(self.call('local ns = ... return ns.Sell.Blocking("cheap")'))
        self.assertNotIn('vendor', self.codes('price=500, qty=1, vendor=25, cut=0.05, deposit=0'))
        self.assertNotIn('vendor', self.codes('price=500, qty=1, cut=0.05, deposit=0'))

    def test_the_vendor_warning_carries_the_vendor_total(self):
        w = self.call('local ns = ... return ns.Sell.Warnings({price=21, qty=4, vendor=25, cut=0.05, deposit=0})[1]')
        self.assertEqual((w.code, w.vendor, w.vendorTotal, w.net), ('vendor', 25, 100, 79))

    def test_below_min_uses_the_higher_of_vendor_and_70_percent_of_usual(self):
        self.assertIn('below_min', self.codes('price=690, qty=1, usual=1000, vendor=100, cut=0.05, deposit=0'))
        self.assertNotIn('below_min', self.codes('price=700, qty=1, usual=1000, vendor=100, cut=0.05, deposit=0'))
        self.assertIn('below_min', self.codes('price=700, qty=1, usual=1000, vendor=800, cut=0.05, deposit=0'))

    def test_cheap_and_high_against_usual(self):
        base = 'qty=1, usual=1000, cut=0.05, deposit=0, '
        self.assertEqual(self.codes(base + 'price=850'), ['cheap'])
        self.assertEqual(self.codes(base + 'price=851'), [])
        self.assertEqual(self.codes(base + 'price=690'), ['below_min'])
        self.assertIn('high', self.codes(base + 'price=2000'))
        self.assertNotIn('high', self.codes(base + 'price=1999'))

    def test_slow_when_the_supply_outlasts_the_longest_duration(self):
        card = 'price=640, qty=100, cut=0.05, deposit=0, perDay=10, edition="forever", book=' + self.BOOK
        self.assertIn('slow', self.codes(card))
        self.assertNotIn('slow', self.codes(card.replace('perDay=10', 'perDay=100000')))
        self.assertNotIn('slow', self.codes(card.replace('perDay=10, ', '')))

    def test_bait_warning_when_the_book_has_a_bait_level(self):
        book = '{commodity=true, levels=' + L((200, 1), (720, 300), (740, 100)) + '}'
        self.assertIn('bait', self.codes('price=719, qty=1, cut=0.05, deposit=0, book=' + book))
        self.assertNotIn('bait', self.codes('price=719, qty=1, cut=0.05, deposit=0, book=' + self.BOOK))

    def test_own_and_stale(self):
        base = 'price=700, qty=1, usual=1000, cut=0.05, deposit=0, '
        self.assertIn('own', self.codes(base + 'ownUnits=20, ownPrice=700'))
        self.assertNotIn('own', self.codes(base + 'ownUnits=0'))
        self.assertIn('stale', self.codes(base + 'dataAge=7*3600'))
        self.assertNotIn('stale', self.codes(base + 'dataAge=3600'))
        self.assertEqual(self.codes('price=1, qty=1, cut=0.05, deposit=0, dataAge=7*3600'), [])

    def test_warnings_come_most_important_first(self):
        card = ('price=21, qty=1, vendor=25, usual=1000, cut=0.05, deposit=0, dataAge=7*3600, ownUnits=5, ownPrice=21')
        self.assertEqual(self.codes(card), ['vendor', 'below_min', 'own', 'stale'])
        self.assertEqual(self.codes('price=800, qty=1, usual=1000, cut=0.05, deposit=0, ownUnits=5, dataAge=7*3600'),
                         ['cheap', 'own', 'stale'])
        self.assertEqual(self.codes('price=3000, qty=1, usual=1000, cut=0.05, deposit=0, ownUnits=5, dataAge=7*3600'),
                         ['high', 'own', 'stale'])


if __name__ == '__main__':
    unittest.main()
