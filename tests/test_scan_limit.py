"""0.14.3: a skipped full scan says when the next one is possible; /fmit shows it."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:
    R = None

LINE = 'full scan again in %d min (the game allows one every 15 minutes)'


@unittest.skipIf(R is None, 'lupa is not installed')
class ScanLimit(unittest.TestCase):
    def setUp(self):
        self.lua, self.g = R.boot()
        self.lua.execute('_repl = {}; C_AuctionHouse = C_AuctionHouse or {}; _asked = 0; '
                         'C_AuctionHouse.ReplicateItems = function() _asked = _asked + 1 end; _t = 3000000')

    def said(self):
        return self.lua.eval('table.concat(_said, "\\n")')

    def test_a_skipped_scan_says_when_the_next_is_possible(self):
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertEqual(self.lua.eval('_asked'), 1)
        self.assertNotIn('full scan again', self.said())
        self.lua.execute('_t = 3000000 + 600'); self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertEqual(self.lua.eval('_asked'), 1)
        self.assertIn('FMI Tracker|r: ' + LINE % 5, self.said())           # 300 s left
        self.lua.execute('_t = 3000000 + 899'); self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertIn(LINE % 1, self.said())                                # 1 s left: at least 1 min

    def test_scanmsg_off_hides_the_skip_line(self):
        self.lua.execute('SlashCmdList["FMITRACKER"]("scanmsg off")')
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.lua.execute('_t = 3000000 + 600'); self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertEqual(self.lua.eval('_asked'), 1)
        self.assertNotIn('full scan again', self.said())

    def test_status_shows_the_next_full_scan(self):
        self.lua.execute('SlashCmdList["FMITRACKER"]("")')
        self.assertIn('full scan: ready', self.said())
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.lua.execute('_t = 3000000 + 600; _said = {}; SlashCmdList["FMITRACKER"]("")')
        self.assertIn('next full scan in 5 min', self.said())
        self.lua.execute('_t = 3000000 + 901; _said = {}; SlashCmdList["FMITRACKER"]("")')
        self.assertIn('full scan: ready', self.said())


if __name__ == '__main__':
    unittest.main()
