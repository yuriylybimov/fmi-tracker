"""The FMI tab's queue (Sell/Queue.lua): every sellable item in the character's bags, lists as filters, Post or Skip.
Rows are priced from the addon's full scan or the app when the tab opens; only the current item is searched live.
Copper."""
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
        """The tab opens (the rows, the first one searched live) and the game answers."""
        self.run_('ns.Queue.Start(); ah_answer_all()')

    def answer(self):
        self.run_('ah_answer_all()')

    def ids(self, code='ns.Queue.Rows()'):
        return self.ev('(function() local o = {} for _, e in ipairs(%s) do o[#o + 1] = e.itemId end '
                       'return table.concat(o, " ") end)()' % code)

    def sent(self):
        return self.ev('#_ah.sent')

    def state(self):
        return self.ev('(ns.Queue.State())')

    def posts(self):
        return self.ev('#_ah.posts')

    # ---------------------------------------------------------------- the brief's tests

    def test_rows_are_every_sellable_item_in_the_bags_ordered_by_what_you_get(self):
        self.commodity(2770, 100, 1000, (0, 1, 40))                 # 40 x 100 from the app
        self.commodity(2589, 50, 10, (0, 3, 200), per_day=300)      # 200 x 50
        self.run_('_ah.status[3001] = 2; FMITrackerAppData.items[3001] = { 20, 20, 5, 1, nil, 0 }')   # no usual
        self.put(0, 2, 'id = 999, n = 5')                           # not watched, no price anywhere: last
        self.put(0, 5, 'id = 3001, n = 1')
        self.put(0, 6, 'id = 4865, n = 3, q = 0')                   # grey: a vendor's, never the auction house's
        self.assertEqual(self.ev('(function() local o = {} for _, e in ipairs(ns.Queue.Build()) do '
                                 'o[#o + 1] = e.itemId .. "x" .. e.qty .. tostring(e.commodity) end '
                                 'return table.concat(o, " ") end)()'), '2589x200true 2770x40true 3001x1true 999x5false')
        self.assertEqual(self.ev('ns.Queue.Build()[1].name'), 'Linen Cloth')
        self.run_('ns.Queue.Start()')
        self.assertEqual(self.state(), 'checking')                  # no scan of its own: the first row, live
        self.assertEqual(self.sent(), 1)
        self.assertEqual(self.ev('_ah.sent[1].key.itemID'), 2589)
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.entry.itemId, c.price, c.checked), (2589, 50, False))   # the app's price until then
        self.answer()
        self.assertEqual(self.state(), 'ready')
        # live, 2770 brings more (40 x 1000), but the order stays as it was while the player works
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.assertEqual(self.ids(), '2589 2770 3001 999')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.price, c.qty, c.usual, c.perDay, c.cut, c.state, c.checked), (10, 200, 50, 300, 0.05, 'ready', True))
        self.assertEqual(c.proposal.reason, 'match')
        # (100 units ahead + 200 ours) / 300 a day = 24 h -> the 24 h duration (index 3), deposit 3 x 10 x 200
        self.assertEqual((c.duration, c.durationIndex, c.deposit), (24, 3, 6000))
        self.assertEqual(c.dataAge, 600)
        self.assertEqual(c.net, 10 * 200 * 95 // 100 - 6000)
        self.assertGreater(self.ev('_changes'), 0)
        self.assertEqual(self.sent(), 1)                            # the other rows are never searched by themselves

    def test_bound_items_and_bank_are_left_out(self):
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
        self.assertEqual(self.sent(), 1)                                      # the current one only
        self.assertEqual(self.ev('_ah.sent[1].key.itemSuffix'), 1001)
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.entry.variantName, c.entry.name, c.entry.commodity), ('Blade of the Bear', 'Blade of the Bear', False))
        self.assertEqual((c.entry.itemKey.itemLevel, c.entry.itemKey.itemSuffix), (20, 1001))
        self.assertEqual((c.usual, c.perDay, c.price), (9000, None, 7999))   # the Eagle's 1c lot is another item
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        p = self.ev('_ah.posts[1]')
        self.assertEqual((p.kind, p.qty, p.bid, p.buyout), ('i', 1, None, 7999))   # buyout per unit
        self.assertEqual(self.ev('table.concat({_ah.posts[1].loc:GetBagAndSlot()}, ",")'), '0,2')
        self.assertEqual(self.ev('ns.Queue.Current().entry.variantName'), 'Blade of the Eagle')
        self.assertEqual(self.ev('_ah.sent[2].key.itemSuffix'), 1002)          # Post: the next one is searched

    def test_a_gear_card_is_answered_by_the_games_key_for_its_item(self):
        # 8d E2: the game's event may carry another itemLevel / itemSuffix than the key we sent; it still answers the card
        self.run_('_names[%r] = "Blade of the Bear"; FMITrackerAppData.vn["Blade of the Bear"] = { 5000, 4000, 2, 9000 }; '
                  '_ah.items[ah_key(C_AuctionHouse.MakeItemKey(100, 22, 0, 0))] = { { buyoutAmount = 8000, quantity = 1 } }'
                  % BEAR)
        self.put(0, 1, 'id = 100, link = %r, ilvl = 20, suffix = 1001' % BEAR)
        self.run_('ns.Queue.Start(); ah_item_results(C_AuctionHouse.MakeItemKey(100, 22, 0, 0))')
        self.assertEqual(self.state(), 'ready')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 7999)
        self.assertEqual(self.ev('ns.Queue.Current().checked'), True)

    def test_a_late_answer_for_one_variant_never_prices_another(self):
        # 8d fix round 1 (review): Bear gets no answer, Skip searches Eagle (same item id), Bear's late lots arrive
        self.run_('_names[%r] = "Blade of the Bear"; _names[%r] = "Blade of the Eagle"; '
                  'local K = C_AuctionHouse.MakeItemKey; '
                  '_ah.items[ah_key(K(100, 20, 1001, 0))] = { { buyoutAmount = 112, quantity = 1 } }; '
                  '_ah.items[ah_key(K(100, 20, 1002, 0))] = { { buyoutAmount = 9999, quantity = 1 } }'
                  % (BEAR, EAGLE))
        self.put(0, 1, 'id = 100, link = %r, ilvl = 20, suffix = 1001' % BEAR)
        self.put(0, 2, 'id = 100, link = %r, ilvl = 20, suffix = 1002' % EAGLE)
        self.run_('ns.Queue.Start(); run_timers()')
        self.assertEqual((self.state(), self.ev('ns.Queue.Current().err')), ('error', 'noanswer'))
        bear = self.ev('ns.Queue.Current().entry.itemKey.itemSuffix')
        self.run_('ns.Queue.Skip(); ah_item_results(C_AuctionHouse.MakeItemKey(100, 20, %d, 0))' % bear)
        self.assertEqual(self.state(), 'checking')                            # not priced by the other variant
        self.run_('ah_item_results(_ah.sent[2].key)')
        self.assertEqual((self.state(), self.ev('ns.Queue.Current().price')), ('ready', 9998))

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
        self.assertEqual(self.ev('ns.Queue.Open(3)'), True)           # also while the first is checked
        self.assertEqual(self.state(), 'checking')
        self.answer()
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 13)
        self.assertEqual(self.ev('ns.Queue.Entries()[1].book ~= nil'), True)   # the answer of the first still prices its row
        n = self.ev('_changes')
        self.assertEqual(self.ev('ns.Queue.Open(1)'), True)           # fresh (under 60 s): no new search
        self.assertEqual((self.state(), self.sent()), ('ready', 2))
        self.assertGreater(self.ev('_changes'), n)
        self.assertEqual(self.ev('ns.Queue.Open(9)'), False)          # no such entry
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 11)
        self.run_('_t = _t + 61')
        self.assertEqual(self.ev('ns.Queue.Open(3)'), True)           # the 60 s rule applies
        self.assertEqual(self.state(), 'checking')
        self.assertEqual(self.ev('_ah.sent[#_ah.sent].key.itemID'), 13)
        self.answer()
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)       # posts 13, then the first open one
        self.assertEqual(self.ev('_ah.posts[1].unitPrice'), 100)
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
        self.assertEqual(self.state(), 'checking')                                 # the next one is searched
        self.answer()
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
        self.assertEqual(self.state(), 'checking')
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
        self.answer()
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
        self.run_('ns.Queue.Skip()')
        self.answer()
        self.run_('_slots[0][2].n = 2')
        self.assertEqual(self.ev('ns.Queue.Current().qty'), 3)
        self.assertEqual(self.ev('ns.Queue.Post(false)'), (False, 'gone'))
        self.assertEqual(self.posts(), 0)

    def test_closing_the_auction_house_stops_the_queue_without_posting(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.run_('_seen = {}; ns.Queue.onChange(function(s) _seen[#_seen + 1] = s end)')
        self.run_('ns.Queue.Start(); fire("AUCTION_HOUSE_CLOSED")')       # in the middle of the scan
        self.assertEqual(self.state(), 'closed')
        self.assertEqual(self.ev('table.concat(_seen, ",")'), 'checking,closed')   # no card left on the way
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
        self.assertEqual(self.ev('#_ah.sent'), 1)                # the first card only
        self.assertEqual(self.state(), 'ready')
        self.run_('ns.Queue.Open(2); ah_answer_all(); ns.Queue.Open(1)')
        self.assertEqual((self.sent(), self.state()), (2, 'ready'))   # back to a fresh card: no new search
        self.run_('_t = _t + 61; _ah.commodity[2589] = { { unitPrice = 45, quantity = 3 } }; ns.Queue.Skip()')
        self.assertEqual(self.ev('#_ah.sent'), 3)
        self.assertEqual(self.ev('_ah.sent[3].key.itemID'), 2589)
        self.assertEqual(self.state(), 'checking')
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
        self.assertEqual(self.ev('ns.Queue.Skip()'), True)                     # also while it is checked
        self.answer()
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
        self.answer()
        self.assertEqual(self.state(), 'ready')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)

    def three_rows(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.commodity(3001, 10, 10, (0, 3, 10))

    def test_a_timeout_while_not_ready_is_stuck_and_keeps_the_rows(self):
        # the measured hang (22 Nov): a search the server does not answer leaves IsThrottledMessageSystemReady() false
        self.three_rows()
        self.run_('_seen = {}; ns.Queue.onChange(function(s) _seen[#_seen + 1] = s end)')
        self.run_('ns.Queue.Start()')
        self.assertEqual(self.ev('#_ah.sent'), 1)
        self.run_('_ah.ready = false; run_timers()')               # the first search times out, the game not ready
        self.assertEqual(self.state(), 'stuck')
        self.assertEqual(self.ev('_seen[#_seen]'), 'stuck')
        self.assertEqual(self.ids(), '2770 2589 3001')              # the rows stay, with their scan / app prices
        self.assertEqual(self.ev('ns.Queue.Entries()[2].summary.price'), 50)
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2770)   # the card it was searching
        self.assertEqual(self.ev('ns.Queue.Current().state'), 'stuck')
        self.run_('run_timers()')
        self.assertEqual(self.ev('#_ah.sent'), 1)                  # nothing more is sent while stuck
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)
        self.assertEqual(self.ev('ns.Queue.Skip()'), False)
        self.assertEqual(self.ev('ns.Queue.Open(2)'), False)
        self.assertEqual(self.ev('ns.Queue.Set("price", 1)'), False)
        self.run_('ns.Queue.SetView("vendor"); ns.Queue.SetView("bags"); '
                  'ns.Queue.Never(1, true); ns.Queue.Never(1, false); run_timers()')
        self.assertEqual(self.ev('#_ah.sent'), 1)                  # a view or a hidden row sends nothing either
        self.assertEqual(self.state(), 'stuck')
        self.assertEqual(self.posts(), 0)

    def test_stuck_leaves_when_the_game_is_ready_again_and_searches_the_card(self):
        self.three_rows()
        self.run_('ns.Queue.Start(); _ah.ready = false; run_timers()')
        self.assertEqual(self.state(), 'stuck')
        self.run_('ah_ready()')                                     # AUCTION_HOUSE_THROTTLED_SYSTEM_READY, no relog
        self.assertEqual(self.state(), 'checking')
        self.assertEqual((self.sent(), self.ev('_ah.sent[2].key.itemID')), (2, 2770))   # the same card, again
        self.answer()
        self.assertEqual(self.state(), 'ready')
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        # stuck while the auction house was closed: the next Start that sees the game ready leaves it
        self.run_('_ah.ready = false; run_timers()')
        self.assertEqual(self.state(), 'stuck')
        self.run_('fire("AUCTION_HOUSE_CLOSED"); ah_ready()')
        self.assertEqual(self.sent(), 3)                            # closed: nothing sent
        self.run_('ns.Queue.Start()')
        self.assertEqual(self.state(), 'checking')
        self.assertEqual(self.sent(), 4)

    def test_a_timeout_while_the_game_is_ready_is_an_error_of_that_row_only(self):
        self.three_rows()
        self.run_('ns.Queue.Start(); run_timers()')                # no answer, the game ready
        self.assertEqual(self.state(), 'error')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.entry.itemId, c.err, c.state), (2770, 'noanswer', 'error'))
        self.assertEqual(self.ev('ns.Queue.Post(false)'), (False, 'error'))
        self.assertEqual(self.ev('ns.Queue.Skip()'), True)          # Skip moves on
        self.assertEqual(self.state(), 'checking')
        self.assertEqual((self.sent(), self.ev('_ah.sent[2].key.itemID')), (2, 2589))   # searching goes on
        self.answer()
        self.assertEqual(self.state(), 'ready')
        self.assertEqual(self.ev('ns.Queue.Entries()[1].err'), 'noanswer')
        self.assertEqual(self.ev('ns.Queue.Entries()[1].result.state'), 'skipped')
        self.assertEqual(self.ev('ns.Queue.Open(1)'), True)                 # it can be opened again later
        self.assertEqual((self.state(), self.sent(), self.ev('_ah.sent[3].key.itemID')), ('checking', 3, 2770))

    def test_switching_groups_never_searches_the_card_twice(self):
        # the owner (22 Nov): Vendor pays more, back to All bags, and the tab stuck; a row opened again while its search
        # is in flight must wait for that search, not send a second one
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 5, 5, (0, 2, 10))
        self.run_('FMITrackerDB.sell[2589] = { 13, _t, _t }')              # the vendor pays more for 2589
        self.scan()
        flight = lambda: self.sent() - self.ev('_ah.answered')
        self.run_('ns.Queue.SetView("vendor")')
        self.assertEqual((self.sent(), flight()), (2, 1))
        self.run_('ns.Queue.SetView("bags")')
        self.assertEqual(self.state(), 'ready')                          # 2770: its book is fresh
        self.run_('ns.Queue.SetView("vendor")')
        self.assertEqual((self.sent(), flight()), (2, 1))                # waits for the search in flight
        self.assertEqual(self.state(), 'checking')
        self.answer()
        self.assertEqual(self.state(), 'ready')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.assertEqual([self.ev('_ah.sent[%d].key.itemID' % i) for i in (1, 2)], [2770, 2589])
        self.run_('ns.Queue.SetView("bags"); ns.Queue.SetView("vendor"); ns.Queue.SetView("bags"); ah_answer_all()')
        self.assertEqual(self.sent(), 2)                                 # both books fresh: nothing more
        # while the card's own search is still waiting (not sent), the views drop and ask it again: one in flight
        self.run_('_t = _t + 61; _ah.ready = false; ns.Queue.SetView("vendor"); ns.Queue.SetView("bags"); '
                  'ns.Queue.SetView("vendor"); ah_ready(); ah_answer_all()')
        self.assertEqual((self.sent(), self.ev('_ah.sent[3].key.itemID')), (3, 2589))

    def test_stuck_survives_closing_and_blocks_a_new_scan_while_not_ready(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.run_('ns.Queue.Start(); _ah.ready = false; run_timers()')
        self.assertEqual(self.state(), 'stuck')
        self.run_('fire("AUCTION_HOUSE_CLOSED")')                  # closing does not clear it: only a relog does
        self.assertEqual(self.state(), 'stuck')
        self.run_('ns.Queue.Start()')                              # the next visit, the game still not ready
        self.assertEqual(self.state(), 'stuck')
        self.assertEqual(self.ev('#_ah.sent'), 1)
        self.run_('_ah.ready = true; ns.Queue.Start()')            # ready again (after a relog): as usual
        self.assertEqual(self.state(), 'checking')
        self.assertEqual(self.ev('#_ah.sent'), 2)
        self.run_('fire("AUCTION_HOUSE_CLOSED")')
        self.assertEqual(self.state(), 'closed')                    # the flag was cleared

    def test_a_timeout_while_refreshing_is_stuck_too(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.scan()
        self.run_('_t = _t + 61; ns.Queue.Skip()')                 # the next card is searched
        self.assertEqual(self.state(), 'checking')
        self.run_('_ah.ready = false; run_timers()')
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

    def test_nothing_sellable_in_the_bags_is_done_at_once(self):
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
        self.answer()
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

    def test_restore_brings_back_the_duration_too(self):
        # 8d B: the card's Edit chooses a duration; Esc must undo it as well
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.scan()
        self.run_('__snap = ns.Queue.Snapshot(); ns.Queue.Set("duration", 2)')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.duration, c.durationSet, c.deposit), (2, True, 1 * 10 * 20))
        self.assertEqual(self.ev('ns.Queue.Restore(__snap)'), True)
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.duration, bool(c.durationSet), c.deposit), (24, False, 3 * 10 * 20))
        self.assertIsNone(self.ev('ns.Queue.Current().entry.edits'))
        self.run_('ns.Queue.Set("duration", 8); __snap = ns.Queue.Snapshot(); ns.Queue.Set("duration", 24); '
                  'ns.Queue.Restore(__snap)')
        self.assertEqual((self.ev('ns.Queue.Current().duration'), self.ev('ns.Queue.Current().durationSet')), (8, True))

    def test_preview_gives_deposit_and_net_of_typed_numbers_without_changing_the_card(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.scan()
        p = self.ev('ns.Queue.Preview(700, 10)')
        self.assertEqual((p.deposit, p.net, p.duration), (3 * 10 * 10, 700 * 10 * 95 // 100 - 300, 24))
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.price, c.qty, c.deposit), (600, 20, 600))             # the card is as it was
        self.assertEqual(self.ev('ns.Queue.Entries()[1].summary.qty'), 20)
        self.assertEqual(self.ev('ns.Queue.Preview(700, 99).qty'), 20)            # never past the bags
        self.assertIsNone(self.ev('ns.Queue.Preview(nil, 10).net'))               # no price, nothing to get
        self.run_('ns.Queue.Set("duration", 2)')
        self.assertEqual(self.ev('ns.Queue.Preview(700, 10).deposit'), 1 * 10 * 10)
        self.run_('ns.Queue.Skip()')
        self.assertIsNone(self.ev('ns.Queue.Preview(700, 10)'))                   # no ready card

    # ---------------------------------------------------------------- 8c: no scan of its own, groups, lists

    def full_scan(self, at, items, gear=None, looked=None, faction='Horde', char=None):
        """A saved full scan (FMITrackerDB.scan) of a house and a character, read as after a /reload."""
        rows = ', '.join('[%d] = { %d, %d, %d, %d }' % (i, lo, n, at, lo) for i, (lo, n) in items.items())
        g = ', '.join('[%d] = { %s }' % (i, ', '.join('[%r] = { %d, %d, %d }' % (nm, *v) for nm, v in by.items()))
                      for i, by in (gear or {}).items())
        ids = ', '.join('[%d] = true' % i for i in (looked or []))
        self.run_('FMITrackerDB.scan = { at = %d, items = { %s }, gear = { %s }, gearIds = { %s }, faction = %r, '
                  'char = %s }; fire("ADDON_LOADED", "FMITracker")'
                  % (at, rows, g, ids, faction, repr(char) if char else 'ns.char()'))

    def priced_from(self):
        return self.ev('ns.Queue.Entries()[1].summary')['from']

    def test_a_scan_of_another_house_never_prices_the_rows(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.full_scan(self.ev('_t - 60'), {2770: (580, 300)})                # read at the Horde auction house
        self.run_('_ah.ready = false; _npc = nil; FMITrackerAppData.faction = "Neutral"; ns.Queue.Start()')
        # opened at a goblin (neutral) house: the Horde scan prices nothing, the app's data for this house does
        self.assertEqual((self.priced_from(), self.ev('ns.Queue.Entries()[1].summary.price')), ('app', 600))
        self.run_('_npc = "Alliance"; FMITrackerAppData.faction = "Alliance"; ns.Queue.Start()')
        self.assertEqual(self.priced_from(), 'app')
        self.run_('FMITrackerAppData.faction = "Horde"; ns.Queue.Start()')    # neither is of this house: no price
        self.assertIsNone(self.ev('ns.Queue.Entries()[1].summary.price'))
        self.run_('_npc = "Horde"; ns.Queue.Start()')
        self.assertEqual(self.priced_from(), 'scan')
        self.run_('FMITrackerDB.scan.faction = nil; fire("ADDON_LOADED", "FMITracker"); ns.Queue.Start()')
        self.assertEqual(self.priced_from(), 'app')                           # an old scan: its house is unknown

    def test_on_retail_a_scan_from_another_realm_never_prices_the_rows(self):
        self.run_('WOW_PROJECT_ID = 1; fire("PLAYER_LOGIN")')
        self.assertEqual(self.ev('ns.char()'), 'Orakh-Realm')
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.full_scan(self.ev('_t - 60'), {2770: (580, 300)}, char='Alt-OtherRealm')
        self.run_('_ah.ready = false; ns.Queue.Start()')
        self.assertEqual(self.priced_from(), 'app')
        self.full_scan(self.ev('_t - 60'), {2770: (580, 300)}, char='Alt-Realm')   # an alt of the same realm
        self.run_('ns.Queue.Start()')
        self.assertEqual(self.priced_from(), 'scan')

    def test_rows_are_priced_from_the_full_scan_when_it_is_newer_than_the_app(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.put(0, 3, 'id = 3001, n = 4')                                  # the app does not know it
        self.full_scan(self.ev('_t - 60'), {2770: (580, 300), 3001: (900, 2)})
        self.run_('_ah.ready = false; ns.Queue.Start()')                    # nothing answered yet
        self.assertEqual(self.sent(), 0)
        sm = lambda i: self.ev('ns.Queue.Entries()[%d].summary' % i)
        self.assertEqual(self.ids('ns.Queue.Entries()'), '2770 3001 2589')
        self.assertEqual((sm(1).price, sm(1).checked, sm(1)['from'], sm(1).reason), (580, False, 'scan', 'match'))
        self.assertEqual((sm(2).price, sm(2)['from'], sm(2).reason), (899, 'scan', 'undercut'))   # an item: 1c under
        # the scan saw no lot of 2589: no competition, the usual price
        self.assertEqual((sm(3).price, sm(3)['from'], sm(3).reason), (50, 'scan', 'usual'))
        self.run_('FMITrackerAppData.at = _t'); self.run_('ns.Queue.Start()')   # the app is newer: its prices
        self.assertEqual((sm(1).price, sm(1)['from']), (600, 'app'))
        self.assertIsNone(self.ev('ns.Queue.Entries()[3].summary.price'))     # 3001: no price known
        self.run_('FMITrackerAppData.at = nil; _t = _t + 7 * 3600; ns.Queue.Start()')   # a scan 7 h old prices nothing
        self.assertEqual((sm(1).price, sm(1)['from']), (600, 'app'))
        self.run_('ah_ready()')
        self.assertEqual(self.sent(), 1)                                      # and the current one only, live

    def test_a_bait_lowest_never_moves_a_row_to_vendor_pays_more_before_the_live_check(self):
        # 8d F: the estimate is one level; a few units far below the real price must not decide the group
        self.commodity(2592, 50, 50, (0, 1, 10))
        self.run_('FMITrackerDB.sell[2592] = { 13, _t, _t }')                 # the vendor pays 130 for the 10
        e = lambda: self.ev('ns.Queue.Entries()[1]')
        self.run_('FMITrackerDB.scan = { at = _t - 60, items = { [2592] = { 5, 2, _t - 60, 50 } }, faction = "Horde", '
                  'char = ns.char() }; fire("ADDON_LOADED", "FMITracker"); _ah.ready = false; ns.Queue.Start()')
        self.assertEqual((e().summary.price, e().estFrom), (50, 'scan'))      # the scan's real price, not 5
        self.assertIsNone(self.ev('ns.Queue.GroupOf(ns.Queue.Entries()[1])'))  # stays in To sell
        self.assertEqual(self.ids(), '2592')
        # a scan without a real price: the app's market price; the lowest only when neither is known
        self.run_('FMITrackerDB.scan.items[2592] = { 5, 2, _t - 60 }; FMITrackerAppData.items[2592][1] = 60; '
                  'fire("ADDON_LOADED", "FMITracker"); ns.Queue.Start()')
        self.assertEqual((e().summary.price, e().estFrom), (60, 'app'))
        self.run_('FMITrackerAppData.items[2592] = nil; ns.Queue.Start()')
        self.assertEqual(e().summary.price, 5)
        self.assertEqual(self.ev('ns.Queue.GroupOf(ns.Queue.Entries()[1])'), 'vendor')
        # the app alone: its market price before its lowest
        self.run_('FMITrackerDB.scan = nil; fire("ADDON_LOADED", "FMITracker"); '
                  'FMITrackerAppData.items[2592] = { 60, 5, 100, 1, nil, 0, 50 }; ns.Queue.Start()')
        self.assertEqual((e().summary.price, e().estFrom), (60, 'app'))

    def test_only_the_current_item_is_searched_and_post_searches_the_next(self):
        self.commodity(11, 300, 300, (0, 1, 10))
        self.commodity(12, 200, 200, (0, 2, 10))
        self.commodity(13, 100, 100, (0, 3, 10))
        self.run_('_ah.ready = false; ns.Queue.Start()')
        self.run_('ns.Queue.Open(2); ns.Queue.Open(3)')                     # the player looks around first
        self.run_('ah_ready()')
        self.assertEqual(self.sent(), 1)                                      # the waiting searches were dropped
        self.assertEqual(self.ev('_ah.sent[1].key.itemID'), 13)
        self.answer()
        self.assertIsNone(self.ev('ns.Queue.Entries()[1].book'))
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual((self.sent(), self.ev('_ah.sent[2].key.itemID'), self.state()), (2, 11, 'checking'))
        self.assertEqual(self.ev('(ns.Queue.Post(false))'), False)            # not before its prices are live
        self.assertEqual(self.ev('#_ah.posts'), 1)

    def test_better_at_a_vendor_has_its_own_group(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 5, 5, (0, 2, 10))
        self.run_('FMITrackerDB.sell[2589] = { 13, _t, _t }')              # the vendor pays 130 for 10
        self.scan()
        self.assertEqual(self.ev('ns.Queue.GroupOf(ns.Queue.Entries()[2])'), 'vendor')
        self.assertEqual(self.ids(), '2770')                                 # To sell: not the vendor's
        c = self.ev('ns.Queue.Counts()')
        self.assertEqual((c.bags, c.vendor, c.hidden), (1, 1, 0))
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.state(), 'done')                               # the vendor row is not next
        self.run_('ns.Queue.SetView("vendor")')
        self.assertEqual(self.ids(), '2589')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)    # it can still be posted from there
        self.assertEqual(self.ev('ns.Queue.View()'), 'vendor')
        self.answer()
        self.assertEqual(self.ev('ns.Queue.Post(true)'), (False, 'blocking'))  # never by the key

    def test_never_sell_hides_a_row_and_sell_again_brings_it_back(self):
        self.commodity(2770, 600, 600, (0, 1, 20))
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.run_('_names[%r] = "Blade of the Bear"' % BEAR)
        self.put(0, 3, 'id = 100, link = %r, ilvl = 20, suffix = 1001' % BEAR)
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Never(1, true)'), True)           # the current one: the next comes
        self.assertEqual(self.ev('FMITrackerDB.never[2770]'), True)
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.assertEqual(self.ids(), '2589 100')
        self.run_('ns.Queue.Never(3, true)')
        self.assertEqual(self.ev('FMITrackerDB.never["v100:1001:20"]'), True)   # a variant by its own key
        self.assertEqual(self.ev('ns.Queue.Counts().hidden'), 2)
        self.run_('ns.Queue.Start()')                                        # remembered next time
        self.assertEqual(self.ids(), '2589')
        self.run_('ns.Queue.SetView("hidden")')
        self.assertEqual(self.ids(), '2770 100')
        self.assertIsNone(self.ev('ns.Queue.Current()'))                    # nothing is posted from Hidden
        self.assertEqual(self.ev('ns.Queue.Open(1)'), False)
        self.run_('ns.Queue.Never(1, false); ns.Queue.SetView("bags")')       # sell again
        self.assertIsNone(self.ev('FMITrackerDB.never[2770]'))
        self.assertEqual(self.ids(), '2770 2589')

    def test_lists_filter_the_rows(self):
        self.commodity(2770, 600, 600, (0, 1, 20))                          # commodity() puts it on Watch
        self.commodity(2589, 50, 50, (0, 2, 10))
        self.put(0, 3, 'id = 3001, n = 4')
        self.run_('FMITrackerAppData.watch = { [2589] = true }')
        lists = lambda: [(l.id, l.name) for l in self.ev('ns.Queue.Lists()').values()]
        self.assertEqual(lists(), [('list:watch', 'Watch')])                 # format 1: Watch is the only list
        self.run_('FMITrackerAppData.lists = { watch = { name = "Watch", items = { 2589 } }, '
                  'ore = { name = "Ore", items = { [2770] = true, [3001] = true } } }')
        self.scan()
        self.assertEqual(lists(), [('list:watch', 'Watch'), ('list:ore', 'Ore')])
        self.run_('ns.Queue.SetView("list:ore")')
        self.assertEqual(self.ids(), '2770 3001')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2770)
        c = self.ev('ns.Queue.Counts()')
        self.assertEqual((c.bags, c['list:watch'], c['list:ore']), (3, 1, 2))
        self.run_('ns.Queue.SetView("list:watch")')
        self.assertEqual((self.ids(), self.ev('ns.Queue.Current().entry.itemId')), ('2589', 2589))
        self.answer()
        self.assertEqual(self.ev('ns.Queue.Post(false)'), True)
        self.assertEqual(self.state(), 'done')                               # nothing more on Watch
        self.assertEqual(self.ids(), '2589')                                 # done rows stay in their view
        self.run_('ns.Queue.SetView("list:gone")')                           # a list the app no longer has
        self.assertEqual(self.ev('ns.Queue.View()'), 'bags')

    def test_where_the_items_of_a_list_are(self):
        self.run_('FMITrackerAppData.watch = { [2770] = true, [2589] = true }; '
                  'FMITrackerDB.chars["Orakh Gorehowl"].bank = { [2770] = 12, [999] = 4 }; '
                  'FMITrackerDB.chars["Orakh Gorehowl"].mail = { [2589] = 3 }; '
                  'FMITrackerDB.account = { [2589] = 2 }; '
                  'FMITrackerDB.chars["Alt Gorehowl"] = { bags = { [2770] = 5 }, bank = { ["v2589"] = 1 } }; '
                  'FMITrackerDB.chars["Other Gorehowl"] = { bags = { [999] = 5 } }')
        w = self.ev('ns.Queue.Where("list:watch")')
        self.assertEqual((w.bank, w.mail, w.account), (12, 3, 2))
        self.assertEqual([(c.name, c.n) for c in w.chars.values()], [('Alt Gorehowl', 6)])

    def test_posted_today_comes_from_the_log(self):
        me = self.ev('ns.char()')
        self.run_('local d = os.date("*t", _t); _midnight = _t - (d.hour * 3600 + d.min * 60 + d.sec); '
                  'FMITrackerDB.log = { (_midnight - 5) .. "|ap|2770|Copper Ore|20|600|60|24|%s", '
                  '_midnight .. "|ap|2589|Linen Cloth|10|50|30|24|%s", '
                  '_midnight .. "|ap|2589|Linen Cloth|5|50|30|24|Alt Gorehowl", '
                  '(_midnight + 9) .. "|vs|2589|Linen Cloth|5|50|0|0|%s", '
                  '(_midnight + 10) .. "|ap|3001|Thing|1|900|30|8|%s" }' % (me, me, me, me))
        p = list(self.ev('ns.Queue.PostedToday()').values())
        self.assertEqual([(x.itemId, x.qty, x.price, x.deposit, x.hours) for x in p],
                         [(3001, 1, 900, 30, 8), (2589, 10, 50, 30, 24)])      # newest first, mine, today
        self.assertEqual(self.ev('ns.Queue.Counts().posted'), 2)

    def test_gear_rows_use_their_variant_price_else_the_lowest_similar_one(self):
        self.run_('C_Item.GetItemInfoInstant = function(x) if x == 100 or x == 200 then return x, "W", "S", "", 0, 2, 7 end '
                  'return x end; _names[%r] = "Blade of the Bear"; _names[%r] = "Blade of the Eagle"' % (BEAR, EAGLE))
        self.put(0, 1, 'id = 100, link = %r, ilvl = 20, suffix = 1001' % BEAR)
        self.put(0, 2, 'id = 100, link = %r, ilvl = 20, suffix = 1002' % EAGLE)
        self.put(0, 3, 'id = 200')                                          # looked for, none listed
        self.full_scan(self.ev('_t - 60'), {}, {100: {'Blade of the Eagle': (5000, 1, 1), 'Blade of the Monkey': (3000, 2, 3),
                                                     'Blade of the Owl': (4000, 1, 1)}}, looked=[100, 200])
        self.run_('_ah.ready = false; ns.Queue.Start()')
        es = {e.name: e for e in self.ev('ns.Queue.Entries()').values()}
        eagle, bear = es['Blade of the Eagle'].summary, es['Blade of the Bear'].summary
        self.assertEqual((eagle.price, eagle['from'], eagle.reason), (4999, 'scan', 'undercut'))
        self.assertEqual((bear.price, bear['from'], bear.reason, bear.similar), (2999, 'similar', 'similar', 5))
        self.assertEqual(es[''].summary['from'], 'scan')                     # 200 (no name loaded): no competition
        self.assertEqual((es[''].summary.reason, es[''].summary.price), ('none', None))   # no usual: set a price
        # the live search of the Bear finds none of its own, the app has no usual for it: the similar price stays
        self.run_('for i, e in ipairs(ns.Queue.Entries()) do if e.name == "Blade of the Bear" then ns.Queue.Open(i) end end; '
                  'ah_ready(); ah_answer_all()')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.entry.name, c.checked, c.price, c.proposal.reason), ('Blade of the Bear', True, 2999, 'similar'))


if __name__ == '__main__':
    unittest.main()
