"""At a merchant: a sale, a purchase and a repair of one visit are each logged with their own gold (22 Dec 2026: after a repair
the first sale lost the repair's cost or was not logged at all; 13 such lines in the owner's log)."""
import unittest

import run_tracker as R

BAG = 'fire("BAG_UPDATE_DELAYED")'
PAY = '_money = _money - %d; fire("PLAYER_MONEY"); _t = _t + 0.6; run_timers()'        # the look 0.6 s after the gold moved
SELL = '_bags[2589] = nil; setmoney(_money + 500)'


class Vendor(unittest.TestCase):
    def visit(self, *steps, close=True):
        self.lua, self.g = R.boot()
        self.lua.execute('_money = 100000; _bags = {[2589] = 20, [2770] = 20}')
        self.g.fire('MERCHANT_SHOW')
        for step in steps:
            self.lua.execute(step)
        if close:
            self.g.fire('MERCHANT_CLOSED')
        return [(r[1], r[2], r[5]) for r in (x.split('|') for x in R.log(self.lua))]

    def test_a_repair_before_a_sale_or_a_purchase_is_its_own_line(self):
        for cost in (100, 5000):                                 # less than the sale, and more: then no sale was logged
            with self.subTest(cost):
                repair = '_repair = %d; RepairAllItems(); setmoney(_money - _repair)' % cost
                self.assertEqual(self.visit(repair, SELL, BAG), [('rp', '0', str(cost)), ('vs', '2589', '500')])
        self.assertEqual(self.visit('_repair = 5000; RepairAllItems(); setmoney(_money - 5000)', '_bags[4306] = 5; setmoney(_money - 700)', BAG),
                         [('rp', '0', '5000'), ('vb', '4306', '700')])

    def test_the_gold_of_a_sale_that_comes_before_the_repairs_does_not_lessen_it(self):
        self.assertEqual(sorted(self.visit('_repair = 5000; RepairAllItems()', SELL, 'setmoney(_money - 5000)', BAG)),
                         [('rp', '0', '5000'), ('vs', '2589', '500')])

    def test_a_repair_paid_by_the_guild_is_no_expense(self):
        self.assertEqual(self.visit('_repair = 3000; RepairAllItems(true)', '_bags[4306] = 5; setmoney(_money - 700)', BAG), [('vb', '4306', '700')])

    def test_the_bags_that_change_before_the_gold_wait_for_it(self):
        self.assertEqual(self.visit('_bags[2589] = nil', BAG, 'setmoney(_money + 500)'), [('vs', '2589', '500')])

    def test_two_things_bought_back_at_once_each_cost_what_the_vendor_paid(self):
        """Shared by units, neither price would be the sale's, and a buyback would count as a purchase."""
        back = '_bags[2770] = 25; _bags[2589] = 30; setmoney(_money - %d)'
        self.assertEqual(sorted(self.visit(back % 180, BAG)), [('vb', '2589', '130'), ('vb', '2770', '50')])
        self.assertEqual(sorted(self.visit(back % 600, BAG)), [('vb', '2589', '400'), ('vb', '2770', '200')])      # a vendor's own goods

    def test_a_repair_that_took_nothing_does_not_take_the_next_purchase(self):
        buy = '_bags[4306] = 5; setmoney(_money - 700)'
        for cost in (0, 200000):                                 # nothing broken; more than the character has
            with self.subTest(cost):
                got = self.visit('_repair = %d' % cost, 'fire("MERCHANT_SHOW"); RepairAllItems()', buy, BAG)
                self.assertEqual(got, [('vb', '4306', '700')])
        # the gold of a purchase comes before the repair's
        got = self.visit('_repair = 3000', 'RepairAllItems()', buy, BAG, 'setmoney(_money - 3000)', BAG)
        self.assertEqual(got, [('vb', '4306', '700'), ('rp', '0', '3000')])

    def test_a_repair_the_client_counts_as_done_at_the_click_is_still_logged(self):
        got = self.visit('_repair = 3000; fire("MERCHANT_SHOW"); _repair = 0; RepairAllItems()',
                         'setmoney(_money - 3000)', SELL, BAG)
        self.assertEqual(got, [('rp', '0', '3000'), ('vs', '2589', '500')])

    def test_a_repair_that_cost_other_than_the_game_said(self):
        got = self.visit('_repair = 3000', 'RepairAllItems()', PAY % 2000,
                         '_t = _t + 3; run_timers()', SELL, BAG)
        self.assertEqual(got, [('rp', '0', '2000'), ('vs', '2589', '500')])

    def test_one_piece_repaired_with_the_hammer(self):
        for cost in (300, 5000):
            with self.subTest(cost):
                got = self.visit('InRepairMode = function() return true end; setmoney(_money - %d); InRepairMode = nil' % cost, SELL, BAG)
                self.assertEqual(got, [('rp', '0', str(cost)), ('vs', '2589', '500')])

    def test_a_purchase_with_the_hammer_on_is_a_purchase(self):
        got = self.visit('InRepairMode = function() return true end; BuyMerchantItem(1); setmoney(_money - 700)', '_t = _t + 0.1; _bags[4306] = 5', BAG)
        self.assertEqual(got, [('vb', '4306', '700')])

    def test_a_repair_after_a_purchase_whose_window_closed(self):
        got = self.visit('_repair = 3000; _bags[4306] = 5', BAG, 'RepairAllItems()', 'fire("MERCHANT_CLOSED")', 'setmoney(_money - 3000)', close=False)
        self.assertEqual(got, [('rp', '0', '3000')])

    def test_a_repair_clicked_before_the_addon_knew_of_the_merchant(self):
        got = self.visit('fire("MERCHANT_CLOSED"); RepairAllItems(); fire("MERCHANT_SHOW")', PAY % 3000, '_t = _t + 3; run_timers(); ' + BAG, SELL, BAG)
        self.assertEqual(got, [('rp', '0', '3000'), ('vs', '2589', '500')])

    def test_an_item_used_or_put_on_is_no_part_of_the_next_trade(self):
        buy = '_bags[4306] = 5; setmoney(_money - 700)'
        eaten, worn = '_bags[2770] = 19', '_bags[2770] = 19; _bags[999] = 1'
        for first in (eaten, worn):
            for trade, line in ((SELL, ('vs', '2589', '500')), (buy, ('vb', '4306', '700'))):
                with self.subTest((first, trade)):
                    self.assertEqual(self.visit(first, BAG, '_t = _t + 1', trade, BAG), [line])

    def test_the_gold_of_the_last_sale_may_come_after_the_window_closed(self):
        self.assertEqual(self.visit('_bags[2589] = nil', 'fire("MERCHANT_CLOSED")', 'setmoney(_money + 500)', close=False), [('vs', '2589', '500')])
        self.assertEqual(self.visit('_bags[2589] = nil', 'fire("MERCHANT_CLOSED")', '_t = _t + 5; setmoney(_money + 500)', close=False), [])

    def test_an_item_that_left_without_gold_is_not_added_to_a_later_sale(self):
        got = self.visit('_bags[2770] = nil', BAG, '_t = _t + 5', BAG, SELL, BAG)            # used up or thrown away
        self.assertEqual(got, [('vs', '2589', '500')])


if __name__ == '__main__':
    unittest.main()
