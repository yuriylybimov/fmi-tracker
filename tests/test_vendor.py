"""At a merchant: a sale, a purchase and a repair of one visit are each logged with their own gold (22 Dec 2026: after a repair
the first sale lost the repair's cost or was not logged at all; 13 such lines in the owner's log)."""
import unittest

import run_tracker as R

BAG = 'fire("BAG_UPDATE_DELAYED")'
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
                repair = 'RepairAllItems(); setmoney(_money - %d)' % cost
                self.assertEqual(self.visit(repair, SELL, BAG), [('rp', '0', str(cost)), ('vs', '2589', '500')])
        self.assertEqual(self.visit('RepairAllItems(); setmoney(_money - 5000)', '_bags[4306] = 5; setmoney(_money - 700)', BAG),
                         [('rp', '0', '5000'), ('vb', '4306', '700')])

    def test_the_gold_of_a_sale_that_comes_before_the_repairs_does_not_lessen_it(self):
        self.assertEqual(sorted(self.visit('RepairAllItems()', SELL, 'setmoney(_money - 5000)', BAG)),
                         [('rp', '0', '5000'), ('vs', '2589', '500')])

    def test_a_repair_paid_by_the_guild_is_no_expense(self):
        self.assertEqual(self.visit('RepairAllItems(true)', '_bags[4306] = 5; setmoney(_money - 700)', BAG), [('vb', '4306', '700')])

    def test_the_bags_that_change_before_the_gold_wait_for_it(self):
        self.assertEqual(self.visit('_bags[2589] = nil', BAG, 'setmoney(_money + 500)'), [('vs', '2589', '500')])

    def test_an_item_that_left_without_gold_is_not_added_to_a_later_sale(self):
        got = self.visit('_bags[2770] = nil', BAG, '_t = _t + 5', BAG, SELL, BAG)            # used up or thrown away
        self.assertEqual(got, [('vs', '2589', '500')])


if __name__ == '__main__':
    unittest.main()
