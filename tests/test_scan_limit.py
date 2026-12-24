"""A full scan is asked for once in 15 minutes; when the next one is possible is in /ph, not in the chat (0.29.0)."""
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

    def test_a_skipped_scan_says_nothing(self):
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.lua.execute('_said = {}; _t = 3000000 + 600'); self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertEqual((self.lua.eval('_asked'), self.said()), (1, ''))

    def test_status_shows_the_next_full_scan(self):
        self.lua.execute('SlashCmdList["PRICEHEAD"]("status")')
        self.assertIn('full scan: ready', self.said())
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.lua.execute('_t = 3000000 + 600; _said = {}; SlashCmdList["PRICEHEAD"]("status")')
        self.assertIn('next full scan in 5 min', self.said())
        self.lua.execute('_t = 3000000 + 901; _said = {}; SlashCmdList["PRICEHEAD"]("status")')
        self.assertIn('full scan: ready', self.said())


if __name__ == '__main__':
    unittest.main()
