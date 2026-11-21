"""Sell from Watch: the order book of one item from the live auction house (Sell/Book.lua)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None


@unittest.skipIf(R is None, 'lupa is not installed')
class SellBook(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('FMITrackerDB = nil')
        self.ns = R.load_addon(self.lua)
        self.lua.globals().ns = self.ns                  # a test-only global of this runtime
        self.lua.globals().fire('ADDON_LOADED', 'FMITracker')
        self.lua.globals().fire('PLAYER_LOGIN')
        self.lua.execute('_got = {}; '
                         'function ask(key, commodity, tag) ns.Book.Request(key, function(book, err) '
                         '_got[#_got + 1] = { tag = tag, book = book, err = err } end, commodity) end')

    def run_(self, code):
        return self.lua.execute(code)

    def got(self):
        return self.lua.eval('#_got')

    def test_commodity_levels_are_sorted_and_own_lots_marked(self):
        self.run_('''
          _ah.commodity[2770] = {
            { unitPrice = 640, quantity = 80, containsOwnerItem = false },
            { unitPrice = 600, quantity = 100, containsOwnerItem = false },
            { unitPrice = 600, quantity = 12, containsOwnerItem = true },
            { unitPrice = 600, quantity = 40, containsOwnerItem = false },
          }
          ask(C_AuctionHouse.MakeItemKey(2770), true, "a")
        ''')
        self.assertEqual(self.lua.eval('#_ah.sent'), 1)
        self.assertTrue(self.lua.eval('_ah.sent[1].separate'))
        self.assertEqual(self.lua.eval('_ah.sent[1].sorts[1].sortOrder'), 0)
        self.assertFalse(self.lua.eval('_ah.sent[1].sorts[1].reverseSort'))
        self.run_('ah_commodity_results(2770)')
        self.assertEqual(self.got(), 1)
        out = self.lua.eval('(function() local b, o = _got[1].book, {} for _, l in ipairs(b.levels) do '
                            'o[#o + 1] = l.price .. "/" .. l.units .. "/" .. tostring(l.own) end '
                            'return b.commodity, table.concat(o, " "), b.at end)()')
        self.assertEqual(out, (True, '600/140/false 600/12/true 640/80/false', 1000000))

    def test_item_results_use_the_full_item_key(self):
        self.run_('''
          local mine = C_AuctionHouse.MakeItemKey(100, 200, 0, 0)
          local other = C_AuctionHouse.MakeItemKey(100, 200, 55, 0)
          _ah.items[ah_key(mine)] = {
            { buyoutAmount = 5000, quantity = 1, containsOwnerItem = false },
            { buyoutAmount = 9000, quantity = 2, containsOwnerItem = true },
            { quantity = 1, containsOwnerItem = false },
          }
          _ah.items[ah_key(other)] = { { buyoutAmount = 1, quantity = 1 } }
          ask(mine, false, "i")
          ah_item_results(other)
        ''')
        self.assertEqual(self.got(), 0)          # another suffix is ignored
        self.run_('ah_item_results(_ah.sent[1].key)')
        self.assertEqual(self.got(), 1)
        out = self.lua.eval('(function() local b, o = _got[1].book, {} for _, l in ipairs(b.levels) do '
                            'o[#o + 1] = l.price .. "/" .. l.units .. "/" .. tostring(l.own) end '
                            'return b.commodity, table.concat(o, " ") end)()')
        self.assertEqual(out, (False, '5000/1/false 9000/2/true'))      # buyoutAmount is per unit

    def test_item_buyout_is_a_unit_price(self):
        self.run_('local key = C_AuctionHouse.MakeItemKey(7); '
                  '_ah.items[ah_key(key)] = { { buyoutAmount = 1500, quantity = 5, containsOwnerItem = false } }; '
                  'ask(key, false, "i"); ah_item_results(key)')
        self.assertEqual(self.lua.eval('_got[1].book.levels[1].price'), 1500)   # a stack of 5 at 1500 each
        self.assertEqual(self.lua.eval('_got[1].book.levels[1].units'), 5)

    def test_requests_wait_for_the_throttle(self):
        self.run_('''
          _ah.ready = false
          _ah.commodity[1] = { { unitPrice = 10, quantity = 1 } }
          _ah.commodity[2] = { { unitPrice = 20, quantity = 1 } }
          ask(C_AuctionHouse.MakeItemKey(1), true, "a")
          ask(C_AuctionHouse.MakeItemKey(2), true, "b")
        ''')
        self.assertEqual(self.lua.eval('#_ah.sent'), 0)
        self.run_('ah_ready()')
        self.assertEqual(self.lua.eval('#_ah.sent'), 1)      # one in flight at a time
        self.run_('_ah.ready = false; ah_commodity_results(1)')
        self.assertEqual(self.got(), 1)
        self.assertEqual(self.lua.eval('#_ah.sent'), 1)      # the second waits for the throttle again
        self.run_('ah_ready()')
        self.assertEqual(self.lua.eval('#_ah.sent'), 2)
        self.assertEqual(self.lua.eval('_ah.sent[2].key.itemID'), 2)

    def test_no_request_while_the_full_scan_is_reading(self):
        self.run_('ns.Scan.reading = function() return _reading end; _reading = true; '
                  'ask(C_AuctionHouse.MakeItemKey(1), true, "a")')
        self.assertEqual(self.lua.eval('#_ah.sent'), 0)
        self.run_('run_timers()')                         # still reading: polls again
        self.assertEqual(self.lua.eval('#_ah.sent'), 0)
        self.run_('_reading = false; run_timers()')
        self.assertEqual(self.lua.eval('#_ah.sent'), 1)

    def test_closing_the_auction_house_cancels_pending_requests(self):
        self.run_('ask(C_AuctionHouse.MakeItemKey(1), true, "a"); ask(C_AuctionHouse.MakeItemKey(2), true, "b"); '
                  'fire("AUCTION_HOUSE_CLOSED")')
        self.assertEqual(self.got(), 2)
        self.assertEqual(self.lua.eval('_got[1].err .. "," .. _got[2].err'), 'closed,closed')
        self.assertIsNone(self.lua.eval('_got[1].book'))
        self.run_('ah_commodity_results(1)')              # a late result changes nothing
        self.assertEqual(self.got(), 2)

    def test_a_request_without_results_times_out(self):
        self.run_('ask(C_AuctionHouse.MakeItemKey(1), true, "a"); ask(C_AuctionHouse.MakeItemKey(2), true, "b"); run_timers()')
        self.assertEqual(self.lua.eval('_got[1].err'), 'timeout')
        self.assertEqual(self.lua.eval('#_ah.sent'), 2)      # the queue moved on

    def test_commodity_status_decides_when_the_caller_does_not_say(self):
        self.run_('_ah.status[2770] = 2; _ah.commodity[2770] = { { unitPrice = 5, quantity = 3 } }; '
                  'ask(C_AuctionHouse.MakeItemKey(2770), nil, "a"); ah_commodity_results(2770)')
        self.assertEqual(self.lua.eval('_got[1].book.levels[1].units'), 3)


if __name__ == '__main__':
    unittest.main()
