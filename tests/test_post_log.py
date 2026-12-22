"""Every auction the character posts is one `ap` line (Post.lua): written after the game confirms it. Copper."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

SWORD = '|cff1eff00|Hitem:100::::::1001::::::::::|h[Blade of the Bear]|h|r'


@unittest.skipIf(R is None, 'lupa is not installed')
class PostLog(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = nil')
        R.load_addon(self.lua)
        g = self.lua.globals()
        g.fire('ADDON_LOADED', 'PriceHead')
        g.fire('PLAYER_LOGIN')
        # the item calls the hook reads at post time (the fake client has no GetItemID / GetItemName)
        self.lua.execute('''
            PriceHeadDB.log = {}
            C_Item.GetItemID = function(loc) local s = slot_of(loc); return s and s.id end
            C_Item.GetItemName = function(loc) local s = slot_of(loc); return s and s.name end
            _slots[1] = { [1] = { id = 2770, n = 200, name = "Copper Ore" },
                          [2] = { id = 100, n = 1, name = "Blade of the Bear", link = %r } }
        ''' % SWORD.replace("'", ''))

    def loc(self, slot):
        return self.lua.eval('ItemLocation:CreateFromBagAndSlot(1, %d)' % slot)

    def lines(self):
        return [self.lua.eval('PriceHeadDB.log[%d]' % i) for i in range(1, int(self.lua.eval('#PriceHeadDB.log')) + 1)]

    def ap(self):
        return [ln for ln in self.lines() if ln.split('|')[1] == 'ap']

    def leave(self, slot, n):
        """The game took n units of the stack out of the bag (it does so after a post it accepted)."""
        self.lua.execute('_slots[1][%d].n = _slots[1][%d].n - %d' % (slot, slot, n))

    def created(self, auction_id=1):
        self.lua.globals().fire('AUCTION_HOUSE_AUCTION_CREATED', auction_id)
        self.lua.globals().fire('BAG_UPDATE_DELAYED')

    def test_a_confirmed_commodity_post_is_one_ap_line(self):
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 3, 200, 1500)')
        self.leave(1, 200)
        self.assertEqual(self.ap(), [])                          # nothing before the game confirms
        self.created()
        parts = self.ap()[0].split('|')
        self.assertEqual(len(self.ap()), 1)
        # ts|ap|itemId|name|qty|unitPrice|deposit|hours|character ; Forever 3 = 24 h; deposit fake = 10 * duration * qty
        self.assertEqual(parts[1:8], ['ap', '2770', 'Copper Ore', '200', '1500', '6000', '24'])
        self.assertEqual(len(parts), 11)
        self.assertEqual(parts[9], 'Horde')                       # 0.18.0: the auctioneer's side
        self.assertEqual(parts[10], '1')                          # 0.20.0: the auction id the game gave the post
        self.created(2)                                          # a stray second event adds nothing
        self.assertEqual(len(self.ap()), 1)

    def test_a_post_through_the_blizzard_window_is_logged_too(self):
        # the Blizzard window calls the same C_AuctionHouse function; no FMI code is involved
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 1, 20, 90)')
        self.leave(1, 20)
        self.created()
        self.assertEqual(self.ap()[0].split('|')[2:8], ['2770', 'Copper Ore', '20', '90', '200', '2'])

    def test_a_post_at_a_neutral_auction_house_says_neutral(self):
        self.lua.execute('_npc = nil')                           # the auctioneer has no side: the neutral house
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 2, 5, 90)')
        self.leave(1, 5)
        self.created()
        self.assertEqual(self.ap()[0].split('|')[9], 'Neutral')

    def test_a_post_the_game_refused_is_not_logged(self):
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 2, 5, 90)')
        self.lua.execute('_t = _t + 61')                        # no AUCTION_HOUSE_AUCTION_CREATED came
        self.created()                                           # an unrelated later event finds nothing pending
        self.assertEqual(self.ap(), [])
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 2, 7, 80)')
        self.leave(1, 7)
        self.created()                                           # the refused one is gone: this is the new post
        self.assertEqual([p.split('|')[4] for p in self.ap()], ['7'])

    def test_retail_hours_are_12_24_48_and_forever_2_8_24(self):
        hours = {}
        for project, name in ((18, 'forever'), (1, 'retail')):
            self.lua.execute('WOW_PROJECT_ID = %d' % project)
            hours[name] = []
            for d in (1, 2, 3):
                self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), %d, 1, 100)' % d)
                self.leave(1, 1)
                self.created()
                hours[name].append(int(self.ap()[-1].split('|')[7]))
        self.assertEqual(hours, {'forever': [2, 8, 24], 'retail': [12, 24, 48]})

    def test_each_post_carries_the_auction_id_of_its_own_confirmation(self):
        # 0.20.0 (11 Dec 2026): the app finds the owner's own lot in Blizzard's data by this id instead of by its price
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 2, 10, 111)')
        self.leave(1, 10)
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 3, 20, 222)')
        self.leave(1, 20)
        self.lua.globals().fire('AUCTION_HOUSE_AUCTION_CREATED', 567890001)
        self.lua.globals().fire('AUCTION_HOUSE_AUCTION_CREATED', 567890002)
        self.lua.globals().fire('BAG_UPDATE_DELAYED')
        self.assertEqual([(p.split('|')[5], p.split('|')[10]) for p in self.ap()], [('111', '567890001'), ('222', '567890002')])

    def test_a_confirmation_without_an_id_logs_the_post_without_one(self):
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 3, 5, 100)')
        self.leave(1, 5)
        self.lua.globals().fire('AUCTION_HOUSE_AUCTION_CREATED')
        self.lua.globals().fire('BAG_UPDATE_DELAYED')
        self.assertEqual(len(self.ap()[0].split('|')), 10)        # the app reads a 10-field line as before

    def test_two_posts_are_confirmed_in_order(self):
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 2, 10, 111)')
        self.leave(1, 10)
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 3, 20, 222)')
        self.leave(1, 20)
        self.created(1)
        self.assertEqual([p.split('|')[4:6] for p in self.ap()], [['10', '111']])
        self.created(2)
        self.assertEqual([p.split('|')[4:6] for p in self.ap()], [['10', '111'], ['20', '222']])

    def test_the_ap_line_of_an_item_uses_the_buyout_per_unit(self):
        self.lua.execute('C_AuctionHouse.PostItem(ItemLocation:CreateFromBagAndSlot(1, 2), 3, 1, 4000, 5000)')
        self.leave(2, 1)
        self.created()
        parts = self.ap()[0].split('|')
        self.assertEqual(parts[2:8], ['100', 'Blade of the Bear', '1', '5000', '30', '24'])
        d = self.lua.eval('_ah.deposits[#_ah.deposits].kind')
        self.assertEqual(d, 'i')

    def test_a_post_of_two_pieces_makes_two_lots_and_the_next_post_keeps_its_own(self):
        """22 Dec 2026, Retail: 2 x Mark of the Mages' Eye gave the lots ...219 and ...237; the second went to the bookcase
        posted next, and the bookcase's own confirmation matched nothing."""
        self.lua.execute('_slots[1][2].n = 3')
        self.lua.execute('C_AuctionHouse.PostItem(ItemLocation:CreateFromBagAndSlot(1, 2), 3, 2, 4000, 5000)')
        self.leave(2, 2)
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 3, 5, 90)')
        self.leave(1, 5)
        for auction in (219, 237, 300):
            self.lua.globals().fire('AUCTION_HOUSE_AUCTION_CREATED', auction)
            self.lua.globals().fire('BAG_UPDATE_DELAYED')
        got = [p.split('|') for p in self.ap()]
        self.assertEqual([(p[2], p[4], p[10]) for p in got], [('100', '1', '219'), ('100', '1', '237'), (got[2][2], '5', '300')])
        self.assertNotEqual(got[2][2], '100')
        whole = self.lua.eval('_ah.deposit(3, 2)')
        self.assertEqual(int(got[0][6]) + int(got[1][6]), whole)           # the parts are the whole deposit

    THREE = '_slots[1][2].n = 80; C_AuctionHouse.PostItem(ItemLocation:CreateFromBagAndSlot(1, 2), 3, %d, 4000, 5000)'

    def test_pieces_whose_confirmation_never_came_are_logged_when_they_left_the_bags(self):
        for left_bags, want in ((3, ['1', '2']), (1, ['1'])):      # all three went; the series was stopped after one
            for end in ('_t = _t + 61; C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 3, 5, 90)', 'fire("PLAYER_LOGOUT")'):
                with self.subTest((left_bags, end[:8])):
                    self.setUp()
                    self.lua.execute(self.THREE % 3)
                    self.leave(2, left_bags)
                    self.created(1)
                    self.lua.execute(end)
                    self.assertEqual([p.split('|')[4] for p in self.ap()], want)

    def test_a_series_stopped_to_change_the_price(self):
        for flying in (0, 1):                                    # pieces that left the bags and are not confirmed yet
            with self.subTest(flying):
                self.setUp()
                self.lua.execute(self.THREE % 3)
                self.leave(2, 1)
                self.created(1)
                self.leave(2, flying)
                self.lua.execute('C_AuctionHouse.PostItem(ItemLocation:CreateFromBagAndSlot(1, 2), 3, 2, 3000, 4000)')
                if flying:
                    self.created(2)
                for auction in (3, 4):
                    self.leave(2, 1)
                    self.created(auction)
                got = [(p.split('|')[5], p.split('|')[10]) for p in self.ap()]
                self.assertEqual(got, [('5000', '1')] + [('5000', '2')] * flying + [('4000', '3'), ('4000', '4')])

    def test_a_long_series_keeps_its_ids_from_the_next_post(self):
        self.lua.execute(self.THREE % 80)
        for i in range(80):                                      # one a second: longer than a post waits
            self.lua.execute('_t = _t + 1')
            self.leave(2, 1)
            self.created(1000 + i)
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 3, 5, 90)')
        self.leave(1, 5)
        self.created(5000)
        got = [p.split('|') for p in self.ap()]
        self.assertEqual([p[10] for p in got], [str(1000 + i) for i in range(80)] + ['5000'])
        self.assertEqual({p[4] for p in got[:80]}, {'1'})

    def test_a_refused_post_is_not_logged_in_place_of_the_next(self):
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 2, 5, 90)')      # A: refused
        self.lua.execute('C_AuctionHouse.PostItem(ItemLocation:CreateFromBagAndSlot(1, 2), 2, 1, 900, 1000)')   # B: accepted
        self.leave(2, 1)                                         # only B's item left the bag
        self.created()
        self.assertEqual([p.split('|')[2:6] for p in self.ap()], [['100', 'Blade of the Bear', '1', '1000']])
        self.created()                                           # nothing pending is left
        self.assertEqual(len(self.ap()), 1)

    def test_the_event_before_the_bag_update_still_logs_the_post(self):
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 2, 5, 90)')
        self.lua.globals().fire('AUCTION_HOUSE_AUCTION_CREATED', 1)      # the bags have not changed yet
        self.assertEqual(self.ap(), [])
        self.leave(1, 5)
        self.lua.globals().fire('BAG_UPDATE_DELAYED')
        self.assertEqual([p.split('|')[4:6] for p in self.ap()], [['5', '90']])
        self.lua.execute('run_timers()')                                # the timer finds nothing owed
        self.assertEqual(len(self.ap()), 1)

    def test_without_a_bag_event_the_timer_matches_the_post(self):
        self.lua.execute('C_AuctionHouse.PostCommodity(ItemLocation:CreateFromBagAndSlot(1, 1), 2, 5, 90)')
        self.leave(1, 5)
        self.lua.globals().fire('AUCTION_HOUSE_AUCTION_CREATED', 1)
        self.lua.execute('run_timers()')
        self.assertEqual(len(self.ap()), 1)

    def test_a_confirmation_without_any_post_writes_nothing(self):
        self.lua.globals().fire('AUCTION_HOUSE_AUCTION_CREATED', 1)
        self.lua.execute('run_timers()')                                # first try, then the retry
        self.lua.execute('run_timers()')
        self.assertEqual(self.ap(), [])
        self.assertIn('ap: confirmation without a matching post', self.lua.eval('table.concat(PriceHeadDB.dbg, "\\n")'))


if __name__ == '__main__':
    unittest.main()
