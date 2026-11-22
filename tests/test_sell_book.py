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

    def test_item_results_are_read_with_the_full_item_key(self):
        self.run_('''
          local mine = C_AuctionHouse.MakeItemKey(100, 200, 0, 0)
          _ah.items[ah_key(mine)] = {
            { buyoutAmount = 5000, quantity = 1, containsOwnerItem = false },
            { buyoutAmount = 9000, quantity = 2, containsOwnerItem = true },
            { quantity = 1, containsOwnerItem = false },
          }
          ask(mine, false, "i")
          ah_item_results(C_AuctionHouse.MakeItemKey(101, 200, 0, 0))
        ''')
        self.assertEqual(self.got(), 0)          # another item is not the answer
        self.run_('ah_item_results(_ah.sent[1].key)')
        self.assertEqual(self.got(), 1)
        out = self.lua.eval('(function() local b, o = _got[1].book, {} for _, l in ipairs(b.levels) do '
                            'o[#o + 1] = l.price .. "/" .. l.units .. "/" .. tostring(l.own) end '
                            'return b.commodity, table.concat(o, " ") end)()')
        self.assertEqual(out, (False, '5000/1/false 9000/2/true'))      # buyoutAmount is per unit

    def test_an_item_event_whose_key_differs_only_in_level_or_suffix_answers_the_request(self):
        # 8d E2: one search is in flight at a time, so the game's event for the same item id is its answer; the rows are
        # read with the key the event carries
        self.run_('''
          local mine = C_AuctionHouse.MakeItemKey(100, 0, 0, 0)
          local theirs = C_AuctionHouse.MakeItemKey(100, 212, 1001, 0)
          _ah.items[ah_key(theirs)] = { { buyoutAmount = 4000, quantity = 1 } }
          ask(mine, false, "i")
          ah_item_results(theirs)
        ''')
        self.assertEqual(self.got(), 1)
        self.assertEqual(self.lua.eval('_got[1].book.levels[1].price'), 4000)
        ev = self.lua.eval('ns.Book.Events()')
        self.assertEqual([e.kind for e in ev.values()], ['sent', 'answer'])

    def test_a_late_answer_for_an_abandoned_variant_never_answers_another_variant(self):
        # 8d fix round 1 (review): noanswer on variant A, then B of the same item id is asked; A's late results arrive
        self.run_('''
          local A, B = C_AuctionHouse.MakeItemKey(100, 20, 1001, 0), C_AuctionHouse.MakeItemKey(100, 20, 1002, 0)
          _ah.items[ah_key(A)] = { { buyoutAmount = 111, quantity = 1 } }
          _ah.items[ah_key(B)] = { { buyoutAmount = 9999, quantity = 1 } }
          ask(A, false, "a")
          run_timers()                                       -- no answer, the game ready: noanswer
          ask(B, false, "b")
          ah_item_results(A)                                 -- A's results, late
        ''')
        self.assertEqual(self.got(), 1)                      # only A's noanswer: B is not answered by A's lots
        self.assertEqual(self.lua.eval('_got[1].err'), 'noanswer')
        ev = list(self.lua.eval('ns.Book.Events()').values())
        self.assertEqual((ev[-1].kind, ev[-1].itemSuffix, ev[-1].waiting), ('unmatched', 1001, 100))
        self.run_('ah_item_results(_ah.sent[2].key)')       # B's own answer (the exact key)
        self.assertEqual((self.got(), self.lua.eval('_got[2].book.levels[1].price')), (2, 9999))
        # an abandoned exact key answers a request for that same key again (the row opened again)
        self.run_('ask(C_AuctionHouse.MakeItemKey(100, 20, 1001, 0), false, "a2"); '
                  'ah_item_results(C_AuctionHouse.MakeItemKey(100, 20, 1001, 0))')
        self.assertEqual((self.got(), self.lua.eval('_got[3].book.levels[1].price')), (3, 111))
        # a cancelled search in flight counts as abandoned too; after 30 s it no longer blocks
        self.run_('ask(C_AuctionHouse.MakeItemKey(200, 5, 7, 0), false, "c"); ns.Book.Cancel("restart"); '
                  'ask(C_AuctionHouse.MakeItemKey(200, 5, 8, 0), false, "d"); '
                  'ah_item_results(C_AuctionHouse.MakeItemKey(200, 5, 7, 0))')
        self.assertEqual(self.got(), 4)                      # c cancelled; d not answered by c's key
        self.run_('_t = _t + 31; ah_item_results(C_AuctionHouse.MakeItemKey(200, 5, 7, 0))')
        self.assertEqual(self.got(), 5)                      # older than 30 s: a differing key answers again
        self.assertEqual(self.lua.eval('_got[5].tag'), 'd')

    def test_a_battle_pet_answer_must_be_the_same_species(self):
        self.run_('ask(C_AuctionHouse.MakeItemKey(82800, 0, 0, 39), false, "p"); '
                  'ah_item_results(C_AuctionHouse.MakeItemKey(82800, 0, 0, 40))')
        self.assertEqual(self.got(), 0)
        self.run_('ah_item_results(C_AuctionHouse.MakeItemKey(82800, 1, 0, 39))')
        self.assertEqual(self.got(), 1)

    def test_commodity_and_item_events_are_kept_apart(self):
        self.run_('ask(C_AuctionHouse.MakeItemKey(2770), true, "c"); ah_item_results(C_AuctionHouse.MakeItemKey(2770))')
        self.assertEqual(self.got(), 0)
        self.run_('ah_commodity_results(2770)')
        self.assertEqual(self.got(), 1)
        self.run_('ask(C_AuctionHouse.MakeItemKey(7), false, "i"); ah_commodity_results(7)')
        self.assertEqual(self.got(), 1)
        self.run_('ah_item_results(C_AuctionHouse.MakeItemKey(7))')
        self.assertEqual(self.got(), 2)

    def test_the_last_events_are_kept_as_evidence(self):
        # 8d E1: sent, answer, unmatched (with the key the game sent), timeout (with the throttle), cancel; 30 at most
        self.run_('''
          _ah.commodity[2770] = { { unitPrice = 600, quantity = 5 }, { unitPrice = 610, quantity = 5 } }
          ask(C_AuctionHouse.MakeItemKey(2770), true, "a")
          ah_item_results(C_AuctionHouse.MakeItemKey(100, 212, 1001, 0))
          ah_commodity_results(2770)
          ask(C_AuctionHouse.MakeItemKey(7, 20, 0, 0), false, "b")
          _t = _t + 10
          run_timers()
          ask(C_AuctionHouse.MakeItemKey(8), false, "c")
          _ah.ready = false
          run_timers()
          ask(C_AuctionHouse.MakeItemKey(9), false, "d")
          fire("AUCTION_HOUSE_CLOSED")
        ''')
        ev = list(self.lua.eval('ns.Book.Events()').values())
        self.assertEqual([e.kind for e in ev], ['sent', 'unmatched', 'answer', 'sent', 'timeout', 'sent', 'timeout',
                                                'cancel'])
        sent = ev[0]
        self.assertEqual((sent.itemID, sent.commodity, sent.at), (2770, True, 1000000))
        um = ev[1]
        self.assertEqual((um.itemID, um.itemLevel, um.itemSuffix, um.commodity), (100, 212, 1001, False))
        self.assertEqual(um.waiting, 2770)                                      # what was asked at that moment
        self.assertEqual((ev[2].itemID, ev[2].rows), (2770, 2))
        self.assertEqual((ev[3].itemID, ev[3].itemLevel, ev[3].commodity), (7, 20, False))
        self.assertEqual((ev[4].itemID, ev[4].ready), (7, True))
        self.assertEqual((ev[6].itemID, ev[6].ready), (8, False))
        self.assertEqual((ev[7].reason, ev[7].n), ('closed', 1))
        self.assertEqual(self.lua.eval('_got[2].err .. "," .. _got[3].err .. "," .. _got[4].err'),
                         'noanswer,timeout,closed')
        self.run_('_ah.ready = true; for i = 1, 40 do ask(C_AuctionHouse.MakeItemKey(i), true, "x"); '
                  'ah_commodity_results(i) end')
        ev = list(self.lua.eval('ns.Book.Events()').values())
        self.assertEqual(len(ev), 30)
        self.assertEqual((ev[-1].kind, ev[-1].itemID), ('answer', 40))
        self.assertIsNone(self.lua.eval('FMITrackerDB.bookEvents'))              # in memory only

    def test_slash_book_prints_the_events_with_relative_times(self):
        self.run_('_said = {}; SlashCmdList.FMITRACKER("book")')
        said = list(self.lua.eval('_said').values())
        B = self.ns['L']['book']
        self.assertIn(B['none'], said[-1])
        self.run_('''
          ask(C_AuctionHouse.MakeItemKey(100, 212, 1001, 0), false, "a")
          _t = _t + 2
          ah_item_results(C_AuctionHouse.MakeItemKey(101))
          _t = _t + 10
          run_timers()
          _t = _t + 12
          _said = {}
          SlashCmdList.FMITRACKER("book")
        ''')
        said = list(self.lua.eval('_said').values())
        text = '\n'.join(said)
        self.assertIn(B['ago'] % 24, said[1])                                   # the oldest first: -24s
        self.assertIn(B['ago'] % 22, said[2])
        self.assertIn(B['ago'] % 12, said[3])
        self.assertIn('100', said[1])
        self.assertIn(B['variant'] % (212, 1001), said[1])
        self.assertIn('101', said[2])
        self.assertIn(B['yes'], said[3])                                       # the system was ready at the timeout
        self.assertIn(B['states']['idle'], said[0])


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
        # 8d E3: no answer while the system says it is ready: that item only ("noanswer"); not ready: "timeout" (a hang)
        self.run_('ask(C_AuctionHouse.MakeItemKey(1), true, "a"); ask(C_AuctionHouse.MakeItemKey(2), true, "b"); run_timers()')
        self.assertEqual(self.lua.eval('_got[1].err'), 'noanswer')
        self.assertEqual(self.lua.eval('#_ah.sent'), 2)      # the queue moved on
        self.run_('_ah.ready = false; run_timers()')
        self.assertEqual(self.lua.eval('_got[2].err'), 'timeout')

    def test_commodity_status_decides_when_the_caller_does_not_say(self):
        self.run_('_ah.status[2770] = 2; _ah.commodity[2770] = { { unitPrice = 5, quantity = 3 } }; '
                  'ask(C_AuctionHouse.MakeItemKey(2770), nil, "a"); ah_commodity_results(2770)')
        self.assertEqual(self.lua.eval('_got[1].book.levels[1].units'), 3)


if __name__ == '__main__':
    unittest.main()
