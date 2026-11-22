"""Sell from Watch: the queue from Watch items in the character's bags to Post or Skip (Sell/Queue.lua). Copper."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

BEAR = '|cff1eff00|Hitem:100::::::1001::::::::::|h[Blade of the Bear]|h|r'
EAGLE = '|cff1eff00|Hitem:100::::::1002::::::::::|h[Blade of the Eagle]|h|r'


@unittest.skipIf(R is None, 'lupa is not installed')
class SellQueue(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('FMITrackerDB = nil')
        self.ns = R.load_addon(self.lua)
        g = self.lua.globals()
        g.ns = self.ns                                   # a test-only global of this runtime
        g.fire('ADDON_LOADED', 'FMITracker')
        g.fire('PLAYER_LOGIN')
        self.run_('FMITrackerAppData = { v = 2, faction = "Horde", at = _t - 600, watch = {}, items = {}, vn = {} }; '
                  'FMITrackerDB.sell = {}; _changes = 0; ns.Queue.onChange(function() _changes = _changes + 1 end)')

    def run_(self, code):
        return self.lua.execute(code)

    def ev(self, code):
        return self.lua.eval(code)

    def commodity(self, item_id, usual, price, *stacks, per_day='nil', units=1000):
        """A watched commodity with app data (usual, perDay), a book of one level and stacks {bag, slot, n}."""
        self.run_('_ah.status[%d] = 2; FMITrackerAppData.watch[%d] = true; '
                  'FMITrackerAppData.items[%d] = { %d, %d, 100, 1, %s, 0, %d }; '
                  '_ah.commodity[%d] = { { unitPrice = %d, quantity = %d } }'
                  % (item_id, item_id, item_id, usual, usual, per_day, usual, item_id, price, units))
        for bag, slot, n in stacks:
            self.put(bag, slot, 'id = %d, n = %d' % (item_id, n))

    def put(self, bag, slot, fields):
        self.run_('_slots[%d] = _slots[%d] or {}; _slots[%d][%d] = { %s }' % (bag, bag, bag, slot, fields))

    def scan(self):
        self.run_('ns.Queue.Start(); ah_answer_all()')

    def state(self):
        return self.ev('(ns.Queue.State())')

    def posts(self):
        return self.ev('#_ah.posts')

    # ---------------------------------------------------------------- the brief's tests

    def test_queue_is_watch_items_in_bags_ordered_by_what_they_bring(self):
        self.commodity(2770, 100, 1000, (0, 1, 40))                 # 40 x 100 = 4000 before the scan
        self.commodity(2589, 50, 10, (0, 3, 200), per_day=300)      # 200 x 50 = 10000
        self.run_('_ah.status[3001] = 2; FMITrackerAppData.watch[3001] = true; '
                  'FMITrackerAppData.items[3001] = { 20, 20, 5, 1, nil, 0 }; '      # no usual: market counts
                  'FMITrackerAppData.watch[3000] = true')                              # watched, not in the bags
        self.put(0, 2, 'id = 999, n = 5')                                              # in the bags, not watched
        self.put(0, 5, 'id = 3001, n = 1')
        self.assertEqual(self.ev('(function() local o = {} for _, e in ipairs(ns.Queue.Build()) do '
                                 'o[#o + 1] = e.itemId .. "x" .. e.qty .. tostring(e.commodity) end '
                                 'return table.concat(o, " ") end)()'), '2589x200true 2770x40true 3001x1true')
        self.assertEqual(self.ev('ns.Queue.Build()[1].name'), 'Linen Cloth')
        self.run_('ns.Queue.Start()')
        st, progress = self.ev('ns.Queue.State()')
        self.assertEqual((st, progress['done'], progress['total']), ('scanning', 0, 3))
        self.assertIsNone(self.ev('ns.Queue.Current()'))
        self.run_('ah_answer_all()')
        self.assertEqual(self.state(), 'ready')
        # after the scan 2770 brings more (40 x 1000), but the order stays as it was while the player works
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.price, c.qty, c.usual, c.perDay, c.cut, c.state), (10, 200, 50, 300, 0.05, 'ready'))
        self.assertEqual(c.proposal.reason, 'match')
        # (100 units ahead + 200 ours) / 300 a day = 24 h -> the 24 h duration (index 3), deposit 3 x 10 x 200
        self.assertEqual((c.duration, c.durationIndex, c.deposit), (24, 3, 6000))
        self.assertEqual(c.dataAge, 600)
        self.assertEqual(c.net, 10 * 200 * 95 // 100 - 6000)
        self.assertGreater(self.ev('_changes'), 0)

    def test_bound_items_and_bank_are_left_out(self):
        for i in (1, 2, 3, 4, 5):
            self.run_('FMITrackerAppData.watch[%d] = true' % i)
        self.put(0, 1, 'id = 1, n = 1, bound = true')     # soulbound
        self.put(0, 2, 'id = 2, n = 3')
        self.put(1, 4, 'id = 2, n = 2')                   # Bag_1 is a bag too
        self.put(0, 5, 'id = 3, n = 2')
        self.run_('_ah.status[3] = 0')                    # the auction house does not know it
        self.put(6, 1, 'id = 4, n = 10')                  # character bank tab
        self.put(12, 1, 'id = 5, n = 10')                 # account bank tab
        out = self.ev('(function() local o = {} for _, e in ipairs(ns.Queue.Build()) do '
                      'o[#o + 1] = e.itemId .. "x" .. e.qty end return table.concat(o, " ") end)()')
        self.assertEqual(out, '2x3 2x2')                  # not a commodity: one entry per slot

    def test_a_commodity_in_two_stacks_is_one_post_of_the_total(self):
        self.commodity(2770, 600, 600, (0, 1, 20), (1, 3, 15))
        self.assertEqual(self.ev('#ns.Queue.Build()'), 1)
        self.assertEqual(self.ev('ns.Queue.Build()[1].qty'), 35)
        self.assertEqual(self.ev('#ns.Queue.Build()[1].locations'), 2)
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        p = self.ev('_ah.posts[1]')
        self.assertEqual((p.kind, p.qty, p.unitPrice, p.duration), ('c', 35, 600, 3))   # no perDay: the longest
        self.assertEqual(self.ev('table.concat({_ah.posts[1].loc:GetBagAndSlot()}, ",")'), '0,1')
        self.assertEqual(self.state(), 'done')

    def test_each_gear_piece_is_its_own_card_with_its_full_key(self):
        self.run_('FMITrackerAppData.watch[100] = true; '
                  '_names[%r] = "Blade of the Bear"; _names[%r] = "Blade of the Eagle"; '
                  'FMITrackerAppData.vn["Blade of the Bear"] = { 5000, 4000, 2, 9000 }; '
                  'FMITrackerAppData.vn["Blade of the Eagle"] = { 3000, 2000, 1, 4000 }; '
                  'FMITrackerAppData.items[100] = { 1, 1, 1, 1, 50, 0, 1 }; '
                  '_ah.items[ah_key(C_AuctionHouse.MakeItemKey(100, 20, 1001, 0))] = { { buyoutAmount = 8000, quantity = 1 } }; '
                  '_ah.items[ah_key(C_AuctionHouse.MakeItemKey(100, 20, 1002, 0))] = { { buyoutAmount = 1, quantity = 1 } }'
                  % (BEAR, EAGLE))
        self.put(0, 1, 'id = 100, link = %r, ilvl = 20, suffix = 1002' % EAGLE)
        self.put(0, 2, 'id = 100, link = %r, ilvl = 20, suffix = 1001' % BEAR)
        self.assertEqual(self.ev('#ns.Queue.Build()'), 2)
        self.scan()
        self.assertEqual(self.ev('#_ah.sent'), 2)
        self.assertEqual(self.ev('_ah.sent[1].key.itemSuffix .. "," .. _ah.sent[2].key.itemSuffix'), '1001,1002')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.entry.variantName, c.entry.name, c.entry.commodity), ('Blade of the Bear', 'Blade of the Bear', False))
        self.assertEqual((c.entry.itemKey.itemLevel, c.entry.itemKey.itemSuffix), (20, 1001))
        self.assertEqual((c.usual, c.perDay, c.price), (9000, None, 7999))   # the Eagle's 1c lot is another item
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        p = self.ev('_ah.posts[1]')
        self.assertEqual((p.kind, p.qty, p.bid, p.buyout), ('i', 1, None, 7999))   # buyout per unit
        self.assertEqual(self.ev('table.concat({_ah.posts[1].loc:GetBagAndSlot()}, ",")'), '0,2')
        self.assertEqual(self.ev('ns.Queue.Current().entry.variantName'), 'Blade of the Eagle')

    def test_a_variant_whose_name_is_not_loaded_takes_the_name_in_its_link(self):
        self.run_('FMITrackerAppData.watch[100] = true; '                 # no _names entry: GetItemInfo says "n"
                  'C_Item.GetItemInfo = function() return nil end; '
                  'FMITrackerAppData.vn["Blade of the Bear"] = { 5000, 4000, 2, 9000 }; '
                  'FMITrackerAppData.items[100] = { 1, 1, 1, 1, 50, 0, 1 }')
        self.put(0, 1, 'id = 100, link = %r, ilvl = 20, suffix = 1001' % BEAR)
        self.scan()
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.entry.variantName, c.usual, c.perDay), ('Blade of the Bear', 9000, None))

    def test_post_item_buyout_is_per_unit(self):
        self.run_('FMITrackerAppData.watch[7] = true; FMITrackerAppData.items[7] = { 1500, 1500, 1, 1, nil, 0, 1500 }; '
                  '_ah.items[ah_key(C_AuctionHouse.MakeItemKey(7))] = { { buyoutAmount = 1501, quantity = 2 } }')
        self.put(0, 1, 'id = 7, n = 5')                           # not a commodity: a stack of 5 in one slot
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Current().price'), 1500)
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        p = self.ev('_ah.posts[1]')
        self.assertEqual((p.kind, p.qty, p.bid, p.buyout), ('i', 5, None, 1500))
        self.assertEqual(self.ev('_ah.deposits[#_ah.deposits].qty'), 5)   # deposit: quantity, no price

    def test_open_makes_another_entry_current(self):
        self.commodity(11, 300, 300, (0, 1, 10))
        self.commodity(12, 200, 200, (0, 2, 10))
        self.commodity(13, 100, 100, (0, 3, 10))
        self.run_('ns.Queue.Start()')
        self.assertEqual(self.ev('ns.Queue.Open(3)'), False)          # ignored while scanning
        self.run_('ah_answer_all()')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 11)
        n = self.ev('_changes')
        self.assertEqual(self.ev('ns.Queue.Open(3)'), True)
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 13)
        self.assertEqual(self.state(), 'ready')
        self.assertGreater(self.ev('_changes'), n)
        self.assertEqual(self.ev('ns.Queue.Open(9)'), False)          # no such entry
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 13)
        self.run_('_t = _t + 61')
        self.assertEqual(self.ev('ns.Queue.Open(2)'), True)           # the 60 s rule applies
        self.assertEqual(self.state(), 'refreshing')
        self.assertEqual(self.ev('_ah.sent[#_ah.sent].key.itemID'), 12)
        self.run_('ah_answer_all()')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)       # posts 12, then the next after it
        self.assertEqual(self.ev('_ah.posts[1].unitPrice'), 200)
        self.run_('fire("AUCTION_HOUSE_CLOSED")')
        self.assertEqual(self.ev('ns.Queue.Open(1)'), False)          # ignored when closed

    def frames(self):
        """Blizzard's two sell frames with CachePendingPost, recorded in _cached."""
        self.run_('_cached = {}; local function f(kind) return { CachePendingPost = function(self, ...) '
                  '_cached[#_cached + 1] = { kind = kind, n = select("#", ...), ... } end } end; '
                  'AuctionHouseFrame = { CommoditiesSellFrame = f("c"), ItemSellFrame = f("i") }')

    def test_post_needing_confirmation_waits_for_the_auction_created_event(self):
        self.frames()
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.scan()
        self.run_('_ah.needsConfirm = true')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.state(), 'confirm')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2770)         # not advanced
        self.assertEqual(self.ev('ns.Queue.Summary().posted'), 0)                  # not recorded yet
        c = self.ev('_cached[1]')
        self.assertEqual((c.kind, c[2], c[3], c[4]), ('c', 3, 20, 600))           # loc, duration index, qty, unit
        self.assertEqual(self.ev('table.concat({_cached[1][1]:GetBagAndSlot()}, ",")'), '0,1')
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)                 # no second post while it waits
        self.assertEqual(self.posts(), 1)
        self.run_('fire("AUCTION_HOUSE_AUCTION_CREATED", 12345)')                  # the player confirmed in the dialog
        self.assertEqual(self.ev('ns.Queue.Summary().posted'), 1)
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.assertEqual(self.state(), 'ready')
        self.run_('fire("AUCTION_HOUSE_AUCTION_CREATED", 12346)')                  # a later one does not post again
        self.assertEqual(self.ev('ns.Queue.Summary().posted'), 1)
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)

    def test_post_item_needing_confirmation_caches_it_in_the_item_frame(self):
        self.frames()
        self.run_('FMITrackerAppData.watch[7] = true; '
                  '_ah.items[ah_key(C_AuctionHouse.MakeItemKey(7))] = { { buyoutAmount = 1501, quantity = 2 } }')
        self.put(0, 1, 'id = 7, n = 5')
        self.scan()
        self.run_('_ah.needsConfirm = true')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        c = self.ev('_cached[1]')
        self.assertEqual((c.kind, c.n, c[2], c[3], c[4], c[5]), ('i', 5, 3, 5, None, 1500))

    def test_post_needing_confirmation_without_the_frames_still_waits(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.scan()
        self.run_('_ah.needsConfirm = true')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.state(), 'confirm')

    def test_skip_from_confirm(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.scan()
        self.run_('_ah.needsConfirm = true; ns.Queue.Post(false)')
        self.assertEqual(self.state(), 'confirm')
        self.assertEqual(self.ev('ns.Queue.Skip()'), True)
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        s = self.ev('ns.Queue.Summary()')
        self.assertEqual((s.posted, s.skipped), (0, 1))
        self.run_('fire("AUCTION_HOUSE_AUCTION_CREATED", 1)')                     # too late for the skipped card
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.assertEqual(self.ev('ns.Queue.Summary().posted'), 0)

    def test_post_with_an_old_book_refreshes_instead(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.scan()
        self.run_('ns.Queue.Set("price", 650); ns.Queue.Set("qty", 12)')
        self.run_('_t = _t + 61; _ah.commodity[2770] = { { unitPrice = 590, quantity = 5 } }')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), (False, 'refresh'))
        self.assertEqual(self.state(), 'refreshing')
        self.assertEqual(self.ev('_ah.sent[#_ah.sent].key.itemID'), 2770)
        self.assertEqual(self.posts(), 0)
        self.run_('ah_answer_all()')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.state, c.proposal.price, c.price, c.qty), ('ready', 590, 650, 12))   # the player's numbers stay
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)

    def test_post_refuses_a_duration_the_house_does_not_have(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.scan()
        self.run_('ns.Queue.Current().duration = 5')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), (False, 'duration'))
        self.assertEqual(self.posts(), 0)

    def test_open_is_refused_while_confirming(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.scan()
        self.run_('_ah.needsConfirm = true; ns.Queue.Post(false)')
        self.assertEqual(self.state(), 'confirm')
        self.assertEqual(self.ev('ns.Queue.Open(2)'), False)                       # the game's dialog is pending
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2770)
        self.run_('fire("AUCTION_HOUSE_AUCTION_CREATED", 1)')
        self.assertEqual(self.ev('ns.Queue.Summary().posted'), 1)

    def test_open_refuses_an_entry_already_posted(self):
        self.commodity(11, 300, 300, (0, 1, 10))
        self.commodity(12, 200, 200, (0, 2, 10))
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.ev('ns.Queue.Open(1)'), False)
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 12)

    def test_post_by_key_does_nothing_on_a_blocking_warning(self):
        self.commodity(2589, 50, 5, (0, 1, 10))
        self.run_('FMITrackerDB.sell[2589] = { 13, _t, _t }')       # the vendor pays 130 for 10, the house far less
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Current().vendor'), 13)
        self.assertEqual(self.ev('ns.Queue.Current().warnings[1].code'), 'vendor')
        self.assertEqual(self.ev('ns.Queue.Post(true)'), (False, 'blocking'))
        self.assertEqual(self.posts(), 0)
        self.assertEqual(self.state(), 'ready')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.posts(), 1)

    def test_items_gone_from_bags_disable_post(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2770)
        self.run_('_slots[0][1] = nil')                      # sold to a vendor while the card was open
        self.assertEqual(self.ev('ns.Queue.Post(false)'), (False, 'gone'))
        self.assertEqual(self.state(), 'gone')
        self.assertEqual(self.ev('ns.Queue.Current().state'), 'gone')
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.assertEqual(self.posts(), 0)
        self.run_('ns.Queue.Skip()')
        self.run_('_slots[0][2].n = 4')                      # fewer than the card posts
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.assertEqual(self.state(), 'gone')
        self.assertEqual(self.posts(), 0)

    def test_another_thing_in_the_slot_or_a_smaller_stack_is_gone(self):
        self.run_('FMITrackerAppData.watch[100] = true; FMITrackerAppData.watch[7] = true; _names[%r] = "Blade of the Bear"; '
                  'FMITrackerAppData.vn["Blade of the Bear"] = { 5000, 4000, 2, 9000 }; '
                  'FMITrackerAppData.items[7] = { 10, 10, 1, 1, nil, 0, 10 }; '
                  '_ah.items[ah_key(C_AuctionHouse.MakeItemKey(100, 20, 1001, 0))] = { { buyoutAmount = 8000, quantity = 1 } }; '
                  '_ah.items[ah_key(C_AuctionHouse.MakeItemKey(7))] = { { buyoutAmount = 30, quantity = 3 } }' % BEAR)
        self.put(0, 1, 'id = 100, link = %r, ilvl = 20, suffix = 1001' % BEAR)
        self.put(0, 2, 'id = 7, n = 3')                           # not a commodity: a stack of 3 in one slot
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 100)
        self.run_('_slots[0][1].link = %r' % EAGLE)              # the player swapped the piece for another suffix
        self.assertEqual(self.ev('ns.Queue.Post(false)'), (False, 'gone'))
        self.run_('ns.Queue.Skip(); _slots[0][2].n = 2')
        self.assertEqual(self.ev('ns.Queue.Current().qty'), 3)
        self.assertEqual(self.ev('ns.Queue.Post(false)'), (False, 'gone'))
        self.assertEqual(self.posts(), 0)

    def test_closing_the_auction_house_stops_the_queue_without_posting(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.run_('_seen = {}; ns.Queue.onChange(function(s) _seen[#_seen + 1] = s end)')
        self.run_('ns.Queue.Start(); fire("AUCTION_HOUSE_CLOSED")')       # in the middle of the scan
        self.assertEqual(self.state(), 'closed')
        self.assertEqual(self.ev('table.concat(_seen, ",")'), 'scanning,closed')   # no card flashes up on the way
        self.assertIsNone(self.ev('ns.Queue.Current()'))
        self.run_('ah_answer_all()')                                       # late answers change nothing
        self.assertEqual(self.state(), 'closed')
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.assertEqual(self.ev('ns.Queue.Skip()'), False)
        self.run_('ns.Queue.Start(); ah_answer_all()')                    # the next open
        self.assertEqual(self.state(), 'ready')
        self.run_('fire("AUCTION_HOUSE_CLOSED")')
        self.assertEqual(self.state(), 'closed')
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.assertEqual(self.posts(), 0)

    def test_old_book_is_requested_again_when_its_card_opens(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.scan()
        self.assertEqual(self.ev('#_ah.sent'), 2)                # the first card is fresh: no new search
        self.assertEqual(self.state(), 'ready')
        self.run_('_t = _t + 61; _ah.commodity[2589] = { { unitPrice = 45, quantity = 3 } }; ns.Queue.Skip()')
        self.assertEqual(self.ev('#_ah.sent'), 3)
        self.assertEqual(self.ev('_ah.sent[3].key.itemID'), 2589)
        self.assertEqual(self.state(), 'refreshing')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.run_('ah_answer_all()')
        self.assertEqual(self.state(), 'ready')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 45)
        self.assertEqual(self.ev('ns.Queue.Current().book.at'), self.ev('_t'))
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)

    def test_other_house_data_is_not_used(self):
        self.commodity(2770, 700, 600, (0, 1, 20), per_day=100)
        self.run_('FMITrackerAppData.faction = "Alliance"; FMITrackerDB.sell[2770] = { 10, _t, _t }')
        self.scan()                                              # the auctioneer is Horde
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.usual, c.perDay, c.otherHouse, c.cut), (None, None, True, 0.05))
        self.assertEqual((c.price, c.vendor), (600, 10))         # the live book and the vendor still count
        self.run_('_npc = nil'); self.scan()                     # a goblin (neutral) auction house
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.cut, c.otherHouse, c.usual), (0.15, True, None))
        self.run_('_npc = "Horde"; FMITrackerAppData.faction = "Horde"'); self.scan()
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.usual, c.perDay, c.otherHouse), (700, 100, None))
        self.run_('FMITrackerAppData.v = 1; FMITrackerAppData.faction = nil'); self.scan()   # format 1: no usual
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.usual, c.perDay, c.otherHouse), (None, 100, None))

    def test_summary_counts_posted_gold_deposit_and_skipped(self):
        self.commodity(11, 300, 300, (0, 1, 10))
        self.commodity(12, 200, 200, (0, 2, 10))
        self.commodity(13, 100, 100, (0, 3, 10))
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.ev('ns.Queue.Skip()'), True)
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.state(), 'done')
        self.assertIsNone(self.ev('ns.Queue.Current()'))
        s = self.ev('ns.Queue.Summary()')
        deposit = 3 * 10 * 10                                    # the longest duration (no perDay), 10 units
        gold = (300 * 10 * 95 // 100 - deposit) + (100 * 10 * 95 // 100 - deposit)
        self.assertEqual((s.posted, s.gold, s.deposit, s.skipped), (2, gold, 2 * deposit, 1))
        self.assertEqual(self.ev('ns.Queue.Entries()[2].result.state'), 'skipped')

    # ---------------------------------------------------------------- the rulings

    def test_qty_never_grows_past_the_bags(self):
        self.commodity(2770, 600, 600, (0, 1, 20), (0, 2, 15))
        self.scan()
        self.run_('ns.Queue.Set("qty", 100)')
        self.assertEqual(self.ev('ns.Queue.Current().qty'), 35)
        self.run_('ns.Queue.Set("qty", 0)')
        self.assertEqual(self.ev('ns.Queue.Current().qty'), 1)
        self.run_('ns.Queue.Set("qty", 10)')
        self.assertEqual(self.ev('ns.Queue.Current().deposit'), 3 * 10 * 10)
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.ev('_ah.posts[1].qty'), 10)

    def test_a_failed_book_is_skippable(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        # the first item's book fails ("unavailable"; a timeout stops the whole queue, see below)
        self.run_('local request, n = ns.Book.Request, 0; ns.Book.Request = function(key, cb, c) n = n + 1; '
                  'if n == 1 then return cb(nil, "unavailable") end return request(key, cb, c) end')
        self.run_('ns.Queue.Start(); ah_answer_all()')
        self.assertEqual(self.state(), 'error')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.entry.itemId, c.err, c.state), (2770, 'unavailable', 'error'))
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.assertEqual(self.posts(), 0)
        self.assertEqual(self.ev('ns.Queue.Skip()'), True)
        self.assertEqual(self.state(), 'ready')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)

    def test_a_timeout_stops_the_scan_and_says_stuck(self):
        # a search the server does not answer leaves the auction house stuck until relog: no more searches
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.commodity(3001, 10, 10, (0, 3, 10))
        self.run_('_seen = {}; ns.Queue.onChange(function(s) _seen[#_seen + 1] = s end)')
        self.run_('ns.Queue.Start()')
        self.assertEqual(self.ev('#_ah.sent'), 1)
        self.run_('_ah.ready = false; run_timers()')               # the first search times out
        self.assertEqual(self.state(), 'stuck')
        self.assertIsNone(self.ev('ns.Queue.Current()'))
        self.assertEqual(self.ev('_seen[#_seen]'), 'stuck')
        self.run_('ah_ready(); run_timers(); ah_answer_all(); run_timers()')
        self.assertEqual(self.ev('#_ah.sent'), 1)                  # the other two are never asked
        self.assertEqual(self.state(), 'stuck')
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.assertEqual(self.ev('ns.Queue.Skip()'), False)
        self.assertEqual(self.ev('ns.Queue.Open(2)'), False)
        self.assertEqual(self.posts(), 0)
        self.run_('ns.Queue.Start()')                              # after a relog the player scans again
        self.assertEqual(self.state(), 'scanning')
        self.assertEqual(self.ev('#_ah.sent'), 2)
        self.run_('ah_answer_all()')
        self.assertEqual(self.state(), 'ready')

    def test_stuck_survives_closing_and_blocks_a_new_scan_while_not_ready(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.run_('ns.Queue.Start(); _ah.ready = false; run_timers()')
        self.assertEqual(self.state(), 'stuck')
        self.run_('fire("AUCTION_HOUSE_CLOSED")')                  # closing does not clear it: only a relog does
        self.assertEqual(self.state(), 'stuck')
        self.run_('ns.Queue.Start()')                              # the next visit, the game still not ready
        self.assertEqual(self.state(), 'stuck')
        self.assertEqual(self.ev('#_ah.sent'), 1)
        self.run_('_ah.ready = true; ns.Queue.Start()')            # ready again (after a relog): scan as usual
        self.assertEqual(self.state(), 'scanning')
        self.assertEqual(self.ev('#_ah.sent'), 2)
        self.run_('fire("AUCTION_HOUSE_CLOSED")')
        self.assertEqual(self.state(), 'closed')                    # the flag was cleared

    def test_a_timeout_while_refreshing_is_stuck_too(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.scan()
        self.run_('_t = _t + 61; ns.Queue.Skip()')                 # the next card's book is old: asked again
        self.assertEqual(self.state(), 'refreshing')
        self.run_('run_timers()')
        self.assertEqual(self.state(), 'stuck')
        self.assertEqual(self.ev('ns.Queue.Skip()'), False)

    def test_set_price_and_duration_recompute_deposit_and_warnings(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.scan()
        self.assertEqual(self.ev('#ns.Queue.Current().warnings'), 0)
        self.run_('ns.Queue.Set("duration", 2)')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.duration, c.durationIndex, c.deposit), (2, 1, 1 * 10 * 20))
        self.run_('ns.Queue.Set("price", 300)')                 # under 70% of the usual 600
        self.assertEqual(self.ev('ns.Queue.Current().warnings[1].code'), 'below_min')
        self.assertEqual(self.ev('ns.Queue.Current().duration'), 2)   # the player's duration stays
        self.assertEqual(self.ev('ns.Queue.Post(true)'), (False, 'blocking'))
        self.run_('ns.Queue.Set("price", nil)')
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.run_('ns.Queue.Set("price", 12.5)')                # not a whole copper
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.assertEqual(self.posts(), 0)
        self.run_('ns.Queue.Set("price", 610)')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        p = self.ev('_ah.posts[1]')
        self.assertEqual((p.unitPrice, p.duration), (610, 1))

    def test_stacks_moved_in_the_bags_still_post(self):
        self.commodity(2770, 600, 600, (0, 1, 20), (1, 3, 15))
        self.scan()
        self.run_('_slots[0][7] = _slots[1][3]; _slots[1][3] = nil')    # the player sorted the bags
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.ev('_ah.posts[1].qty'), 35)

    def test_no_watch_items_in_bags_is_done_at_once(self):
        self.run_('ns.Queue.Start()')
        self.assertEqual(self.state(), 'done')
        self.assertEqual(self.ev('#_ah.sent'), 0)
        s = self.ev('ns.Queue.Summary()')
        self.assertEqual((s.posted, s.gold, s.deposit, s.skipped), (0, 0, 0, 0))


    # ---------------------------------------------------------------- 0.14.4: the post list

    def test_after_a_post_or_skip_the_first_open_entry_comes_next(self):
        self.commodity(11, 300, 300, (0, 1, 10))
        self.commodity(12, 200, 200, (0, 2, 10))
        self.commodity(13, 100, 100, (0, 3, 10))
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Next()'), 1)
        self.assertEqual(self.ev('ns.Queue.Open(3)'), True)
        self.assertEqual(self.ev('ns.Queue.Skip()'), True)                     # that row is skipped ...
        self.assertEqual(self.ev('ns.Queue.Entries()[3].result.state'), 'skipped')
        self.assertIsNone(self.ev('ns.Queue.Entries()[1].result'))
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 11)        # ... and the first open row is next
        self.assertEqual(self.ev('ns.Queue.Open(2)'), True)
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 11)
        self.assertEqual(self.ev('ns.Queue.Next()'), 1)
        self.assertEqual(self.ev('ns.Queue.Skip()'), True)
        self.assertEqual(self.state(), 'done')
        self.assertIsNone(self.ev('ns.Queue.Next()'))
        s = self.ev('ns.Queue.Summary()')
        self.assertEqual((s.posted, s.skipped), (1, 2))

    def test_entries_carry_the_app_prices_and_the_summary_what_a_row_shows(self):
        self.commodity(2770, 600, 300, (0, 1, 20))                             # 50% of the usual: below_min
        self.run_('FMITrackerAppData.items[2770][1] = 650')                    # the market price
        e = self.ev('ns.Queue.Build()[1]')
        self.assertEqual((e.app.usual, e.app.market), (600, 650))
        self.scan()
        sm = self.ev('ns.Queue.Entries()[1].summary')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((sm.price, sm.qty, sm.net, sm.usual), (300, 20, c.net, 600))
        self.assertIsNone(sm.warn)                                             # the row reads warnings
        self.assertEqual(sm.warnings[1].code, 'below_min')
        self.assertEqual(self.ev('#ns.Queue.Entries()[1].summary.warnings'), self.ev('#ns.Queue.Current().warnings'))
        self.assertEqual(self.ev('ns.Queue.Edition()'), 'forever')

    def test_duration_setting_fixed_value_is_used(self):
        self.commodity(2770, 600, 600, (0, 1, 20))                             # no perDay: the longest (24 h)
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Current().duration'), 24)
        self.run_('FMITrackerDB.opt.duration = 8; _t = _t + 61; ns.Queue.Post(false); ah_answer_all()')
        self.assertEqual(self.ev('ns.Queue.Current().duration'), 8)
        self.run_('FMITrackerDB.opt.duration = 48; _t = _t + 61; ns.Queue.Post(false); ah_answer_all()')
        self.assertEqual(self.ev('ns.Queue.Current().duration'), 24)           # not a Forever duration: auto
        self.run_('FMITrackerDB.opt.duration = 2; _t = _t + 61; ns.Queue.Post(false); ah_answer_all()')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.ev('_ah.posts[1].duration'), 1)                  # the 2 h index


    def test_snapshot_and_restore_undo_edits(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.scan()
        self.run_('__snap = ns.Queue.Snapshot()')
        self.run_('ns.Queue.Set("price", 500); ns.Queue.Set("qty", 7)')
        self.assertEqual(self.ev('ns.Queue.Restore(nil)'), False)   # no snapshot
        self.assertEqual(self.ev('ns.Queue.Restore(__snap)'), True)
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.price, c.qty), (600, 20))
        self.assertIsNone(self.ev('ns.Queue.Current().entry.edits'))           # as before the edit
        self.assertEqual(self.ev('ns.Queue.Entries()[1].summary.price'), 600)
        self.run_('ns.Queue.Open(2)')
        self.assertEqual(self.ev('ns.Queue.Restore(__snap)'), False)            # another card: refused
        self.assertEqual(self.ev('ns.Queue.Current().price'), 50)


if __name__ == '__main__':
    unittest.main()
