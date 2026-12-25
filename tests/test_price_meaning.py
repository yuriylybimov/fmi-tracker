"""0.32.0 (owner, 25 Dec): "PH Price" always means one thing, the price at 15 % of the units on sale, whether it comes
from a scan, a search or the app; the lowest lot stands in only when nothing better is known."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

NOW = 2000000
ORE = '|cffffffff|Hitem:2770::::::::51:::::|h[Copper Ore]|h|r'


@unittest.skipIf(R is None, 'lupa is not installed')
class OneMeaning(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = nil; LOOT_ITEM_SELF = "You receive loot: %s"')
        self.lua.globals().ns = R.load_addon(self.lua)
        # one lot of bait at 3s 07c, most of the goods at 3s 19c: 15 % of 1,000 units is reached at 3s 19c
        self.do('''fire("ADDON_LOADED", "PriceHead"); fire("PLAYER_LOGIN"); _t = %d; _full = true
          _item = function(x) return "Copper Ore", x, 1, 1, 1, "c", "s", 20, "", 0, 5, 7, 0, 0 end
          C_Item.GetItemInfo, GetItemInfo = _item, _item
          _rows = { { unitPrice = 307, quantity = 100 }, { unitPrice = 319, quantity = 700 }, { unitPrice = 400, quantity = 200 } }
          _lots = {}
          C_AuctionHouse = {
            GetBrowseResults = function() return { { itemKey = { itemID = 2770 }, minPrice = _low, totalQuantity = 1000 } } end,
            GetNumCommoditySearchResults = function() return #_rows end,
            GetCommoditySearchResultInfo = function(_, i) return _rows[i] end,
            HasFullCommoditySearchResults = function() return _full end,
            GetNumItemSearchResults = function() return #_lots end,
            GetItemSearchResultInfo = function(_, i) return _lots[i] end,
            HasFullItemSearchResults = function() return _full end }''' % NOW)

    def do(self, code):
        self.lua.execute(code)

    def app(self, price=350, ago=3600):
        self.do('PriceHeadAppData = { at = %d, house = "Horde #113", items = { [2770] = {%d, 300, 900, 3} } }' % (NOW - ago, price))

    def scan(self, price=319, ago=600):
        self.do('PriceHeadDB.scan = { at = _t - %d, items = { [2770] = { 307, 1000, _t - %d, %d } }, gear = {}, gearIds = {}, '
                'faction = "Horde", char = ns.char() }; fire("ADDON_LOADED", "PriceHead")' % (ago, ago, price))

    def search(self):
        self.do('fire("COMMODITY_SEARCH_RESULTS_UPDATED", 2770)')

    def browse(self, low):
        self.do('_low = %d; fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED")' % low)

    def price(self):
        """The tooltip's price line; the chat and the craft cost must say the same number."""
        copper = self.lua.eval('ns.Tooltip.priceOf(2770)')
        self.assertEqual(self.lua.eval('(ns.Loot.best(%r, 1))' % ORE), copper)
        self.do('PriceHeadAppData = PriceHeadAppData or { at = %d, items = {} }; PriceHeadAppData.crafts = { [9] = { { 1, 2770, 1 } } }' % (NOW - 7200))
        craft = [row[2] for row in self.lua.eval('PriceHead.tooltipLines(9)').values() if 'Craft cost' in row[1]]
        self.assertEqual(craft, [self.lua.eval('PriceHead.tooltipLines(2770)[1][2]')])
        self.assertIsNone(self.lua.eval('PriceHeadDB.err'))
        return copper, self.lua.eval('(PriceHead.tooltipLines(2770)[1][1]:match("%((.-)%)"))')

    def test_a_search_with_every_row_gives_the_scans_price_not_the_lowest_lot(self):
        self.scan()
        self.assertEqual(self.price(), (319, '10 min ago'))
        self.search()
        self.assertEqual(self.price(), (319, '1 min ago'))
        self.do('_rows[2].unitPrice = 325')
        self.search()
        self.assertEqual(self.price(), (325, '1 min ago'))

    def test_a_search_of_single_lots_does_the_same(self):
        self.do('_lots = { { buyoutAmount = 500, quantity = 9 }, { buyoutAmount = 200, quantity = 1 }, { bidAmount = 1, quantity = 5 } }; '
                'fire("ITEM_SEARCH_RESULTS_UPDATED", { itemID = 2770 })')
        self.assertEqual(self.price(), (500, '1 min ago'))

    def test_the_rest_of_the_rows_coming_later_counts(self):
        self.app()
        self.do('_full = false')
        self.search()
        self.assertEqual(self.price(), (350, '1 h ago'))
        self.do('_full = true; fire("COMMODITY_SEARCH_RESULTS_ADDED", 2770)')
        self.assertEqual(self.price(), (319, '1 min ago'))

    def test_a_lowest_lot_under_the_known_price_changes_neither_it_nor_its_age(self):
        self.app()
        self.browse(307)
        self.assertEqual(self.price(), (350, '1 h ago'))
        self.scan()
        self.browse(307)
        self.assertEqual(self.price(), (319, '10 min ago'))

    def test_the_list_after_a_search_does_not_wipe_what_the_search_found(self):
        self.app()
        self.search()
        self.do('_t = _t + 300')
        self.browse(307)
        self.assertEqual(self.price(), (319, '5 min ago'))
        self.do('_full = false')
        self.search()
        self.assertEqual(self.price(), (319, '5 min ago'))

    def test_a_lowest_lot_above_the_known_price_is_the_price_now(self):
        self.app()
        self.browse(420)
        self.assertEqual(self.price(), (420, '1 min ago'))

    def test_a_lowest_lot_is_all_there_is(self):
        self.browse(307)
        self.assertEqual(self.price(), (307, '1 min ago'))

    def test_newer_data_of_the_app_or_a_scan_wins_over_a_search(self):
        self.search()
        self.do('_t = _t + 900')
        self.scan(330, 60)
        self.assertEqual(self.price(), (330, '1 min ago'))

    def test_what_was_searched_at_another_auction_house_is_left_out(self):
        self.app()
        self.search()
        self.do('PriceHeadDB.live[2770][4] = "elsewhere"')
        self.assertEqual(self.price(), (350, '1 h ago'))
        self.browse(300)                                          # seen here: the other house's price is not carried over
        self.assertEqual(self.price(), (350, '1 h ago'))

    def test_gear_in_the_bags_too(self):
        self.app()
        self.do('PriceHeadDB.scan = { at = _t - 600, items = {}, gear = { [2770] = { ["Copper Ore"] = { 100, 50, 9, 360 } } }, '
                'gearIds = {}, faction = "Horde", char = ns.char() }; fire("ADDON_LOADED", "PriceHead")')
        self.assertEqual(self.price(), (360, '10 min ago'))

    def test_a_search_older_than_a_day_is_left_out(self):
        self.app(ago=3 * 86400)
        self.search()
        self.do('_t = _t + 90000')
        self.browse(307)
        self.assertEqual(self.price()[0], 350)


if __name__ == '__main__':
    unittest.main()
