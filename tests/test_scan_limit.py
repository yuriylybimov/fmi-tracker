"""A full scan is asked for once in 15 minutes; the chat says how long is left and, once, that it can be scanned again
(0.32.0, owner 26.12)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:
    R = None


@unittest.skipIf(R is None, 'lupa is not installed')
class ScanLimit(unittest.TestCase):
    def setUp(self):
        self.lua, self.g = R.boot()
        self.lua.execute('_repl = {}; C_AuctionHouse = C_AuctionHouse or {}; _asked = 0; '
                         'C_AuctionHouse.ReplicateItems = function() _asked = _asked + 1 end; _t = 3000000')

    def said(self):
        return self.lua.eval('table.concat(_said, "\\n")')

    def test_an_early_visit_says_how_long_is_left(self):
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.lua.execute('_said = {}; _t = 3000000 + 600'); self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertEqual(self.lua.eval('_asked'), 1)
        self.assertIn('next scan in 5 min', self.said())

    def test_away_from_the_auction_house_it_says_once_that_a_scan_is_possible(self):
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.g.fire('AUCTION_HOUSE_CLOSED')
        self.g.fire('AUCTION_HOUSE_SHOW')                       # a second visit: still one line later, not two
        self.g.fire('AUCTION_HOUSE_CLOSED')
        self.lua.execute('_said = {}; _t = 3000000 + 901'); self.g.run_timers()
        self.assertEqual(self.said().count('you can scan now'), 1)
        self.assertEqual(self.lua.eval('_asked'), 1)

    def test_at_the_open_auction_house_the_scan_starts_by_itself(self):
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.lua.execute('_said = {}; _t = 3000000 + 901'); self.g.run_timers()
        self.assertEqual(self.lua.eval('_asked'), 2)
        self.assertNotIn('you can scan now', self.said())

    def test_no_lines_with_the_switch_off(self):
        self.lua.execute('SlashCmdList["PRICEHEAD"]("scanmsg off")')
        self.g.fire('AUCTION_HOUSE_SHOW'); self.g.fire('AUCTION_HOUSE_CLOSED')
        self.lua.execute('_said = {}; _t = 3000000 + 600'); self.g.fire('AUCTION_HOUSE_SHOW')
        self.g.fire('AUCTION_HOUSE_CLOSED')
        self.lua.execute('_t = 3000000 + 901'); self.g.run_timers()
        self.assertEqual(self.said(), '')

    def test_after_a_relog_the_wait_goes_on(self):
        self.lua.execute('PriceHeadDB.ownScanAt = 3000000 - 600; _said = {}')
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.lua.execute('_t = 3000000 + 301'); self.g.run_timers()
        self.assertIn('you can scan now', self.said())

    def test_debug_shows_the_next_full_scan(self):
        self.lua.execute('SlashCmdList["PRICEHEAD"]("debug")')
        self.assertIn('full scan: ready', self.said())
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.lua.execute('_t = 3000000 + 600; _said = {}; SlashCmdList["PRICEHEAD"]("debug")')
        self.assertIn('next full scan in 5 min', self.said())
        self.lua.execute('_t = 3000000 + 901; _said = {}; SlashCmdList["PRICEHEAD"]("debug")')
        self.assertIn('full scan: ready', self.said())


if __name__ == '__main__':
    unittest.main()
