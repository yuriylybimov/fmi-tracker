"""0.15.0 (PriceHead, owner 7.12): the item tooltip in flat lines (Tooltip.lua), every line "PH <what>", the whole left
text light orange, the value white, in this order: Price (or Any suffix, or Not seen on the AH) with the age of its data,
Sells (the sure buys only), Disenchant avg, your newest trade. No lowest-lot line. A suffix variant is priced by its
own name from the addon's own scan, else the app; else "Any suffix" with its other suffixes. Bound pieces: only
disenchant and trades. Copper; _t is server time."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

EAGLE = '|cff1eff00|Hitem:14121::::::1002:::::|h[Lodestone Hoop of the Eagle]|h|r'
ORANGE = (0.86, 0.62, 0.36)                          # the left text of every FMI line


def plain(v):
    """Coin icons read as g/s/c, colour codes dropped."""
    v = re.sub(r'\|TInterface\\MoneyFrame\\UI-(Gold|Silver|Copper)Icon[^|]*\|t', lambda m: m.group(1)[0].lower(), v)
    return re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', v)


@unittest.skipIf(R is None, 'lupa is not installed')
class ItemTooltip(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = nil')
        self.ns = R.load_addon(self.lua)
        g = self.lua.globals()
        g.ns = self.ns                                   # a test-only global of this runtime
        self.g = g
        g.fire('ADDON_LOADED', 'PriceHead')
        g.fire('PLAYER_LOGIN')
        # the variant's full name comes from GetItemInfo(link); the base item's name from its id
        self.lua.execute('_names[%r] = "Lodestone Hoop of the Eagle"; local byId = C_Item.GetItemNameByID; '
                         'C_Item.GetItemNameByID = function(id) if id == 14121 then return "Lodestone Hoop" end '
                         'return byId(id) end' % EAGLE)

    def run_(self, code):
        return self.lua.execute(code)

    def ev(self, code):
        return self.lua.eval(code)

    def raw(self, item_id, link=None, bound=None, stack=None, shift=False):
        t = self.ev('PriceHead.tooltipLines')(item_id, link, bound, stack, shift)
        return [(l[1], l[2]) for l in t.values()]

    def lines(self, item_id, link=None, bound=None, stack=None, shift=False):
        return [tuple(plain(v) for v in (l, r) if v is not None) for l, r in self.raw(item_id, link, bound, stack, shift)]

    def assertFlat(self, got):
        """No header, no indent: every line starts with "PH "."""
        for l in got:
            self.assertTrue(l[0].startswith('PH '), l)

    def adb(self):
        self.run_('C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')

    def app_data(self, at_offset=0):
        self.run_('_t = 2000000; PriceHeadAppData = {["v"] = 1, ["house"] = "Horde #113", ["region"] = "EU", '
                  '["at"] = %d, ["items"] = {[2770] = {12550, 11000, 300, 3, 41.5}, [2589] = {50, 49, 12, 0}}, '
                  '["sold"] = {[2770] = {11900, 2000000 - 7200}}, ["bought"] = {[2589] = {45, 2000000 - 600}}}'
                  % (2000000 - at_offset))

    def full_scan(self, at, items=None, gear=None, looked=None, faction='Horde', char=None):
        """A saved full scan (PriceHeadDB.scan) of a house and a character, read as after a /reload.
        items: {id: (lowest, units, real)}; gear: {id: {name: (lowest, units, lots)}}, None as nil."""
        rows = ', '.join('[%d] = { %d, %d, %d, %d }' % (i, lo, n, at, real) for i, (lo, n, real) in (items or {}).items())
        g = ', '.join('[%d] = { %s }' % (i, ', '.join('[%r] = { %s }' % (nm, ', '.join('nil' if x is None else '%d' % x for x in v))
                                                     for nm, v in by.items()))
                      for i, by in (gear or {}).items())
        ids = ', '.join('[%d] = true' % i for i in (looked or []))
        self.run_('PriceHeadDB.scan = { at = %d, items = { %s }, gear = { %s }, gearIds = { %s }, faction = %r, '
                  'char = %s }; fire("ADDON_LOADED", "PriceHead")'
                  % (at, rows, g, ids, faction, repr(char) if char else 'ns.char()'))

    # ---------------------------------------------------------------- the lines and their order
    def test_a_plain_commodity_from_the_scan(self):
        self.app_data(at_offset=3 * 3600)
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)})
        got = self.lines(2770)
        self.assertEqual(got, [('PH Price (5 min ago)', '1g 30s'), ('PH You sold (2 h ago)', '1g 19s')])
        self.assertFlat(got)

    def test_the_app_data_with_its_age_and_the_24h_change_from_1s(self):
        self.app_data()
        self.run_('PriceHeadAppData["items"][2770][6] = -6; PriceHeadAppData["items"][2589][6] = -10')
        self.assertEqual(self.lines(2770), [('PH Price (1 min ago)', '1g 25s 50c -6%'), ('PH You sold (2 h ago)', '1g 19s')])
        # 50c that moved 10%: a few copper is noise, no percent
        self.assertEqual(self.lines(2589), [('PH Price (1 min ago)', '50c'), ('PH You bought (10 min ago)', '45c')])
        self.assertFalse([l for l in self.lines(2770) if 'Horde' in l[0]])      # no house name: the age says enough

    def test_the_change_is_coloured_by_its_sign(self):
        self.app_data()
        self.run_('PriceHeadAppData["items"][2770][6] = 2')
        self.assertEqual(self.raw(2770)[0][1].split(' ')[-1], '|cff4fd27a+2%|r')
        self.run_('PriceHeadAppData["items"][2770][6] = -2')
        self.assertEqual(self.raw(2770)[0][1].split(' ')[-1], '|cfff07a6a-2%|r')
        self.run_('PriceHeadAppData["items"][2770][6] = 0')
        self.assertNotIn('%', self.raw(2770)[0][1])

    def test_sells_shows_only_the_sure_buys(self):
        self.app_data()
        cases = (('8500', '8,500+/day · 300 listed'), ('41.5', '41+/day · 300 listed'), ('0.5', '3+/week · 300 listed'),
                 ('0.1', None), ('0', None))
        for low, want in cases:
            self.run_('PriceHeadAppData["items"][2770][7] = %s' % low)
            got = [l for l in self.lines(2770) if l[0] == 'PH Sells']
            self.assertEqual(got, [('PH Sells', want)] if want else [], low)
        self.run_('PriceHeadAppData["items"][2770][7] = nil')                    # an older app file: no line
        self.assertFalse([l for l in self.lines(2770) if l[0] == 'PH Sells'])

    def test_sells_says_how_many_are_listed_from_the_price_source(self):
        # 0.21.0 (owner, 12.12): "42+/day · 214 listed": the units on the AH beside the sure buys, from the same data as
        # the price (the scan, a newer search, else the app); never a "days of supply" (owner, 11.12)
        self.app_data()
        self.run_('PriceHeadAppData["items"][2770][7] = 30')
        self.assertIn(('PH Sells', '30+/day · 300 listed'), self.lines(2770))            # the app's units
        self.run_('PriceHeadDB.live[2770] = {10000, 1340, 2000000 - 30, PriceHead.houseKey(), 11000, 2000000 - 30, 1340}; PriceHeadAppData["at"] = 2000000 - 60')
        self.assertIn(('PH Sells', '30+/day · 1,340 listed'), self.lines(2770))          # a newer search
        self.run_('PriceHeadAppData["at"] = 2000000 - 10')
        self.assertIn(('PH Sells', '30+/day · 300 listed'), self.lines(2770))            # the app is newer again
        self.run_('PriceHeadDB.live[2770] = nil')
        self.full_scan(2000000 - 5, {2770: (9000, 10, 13000)})
        self.assertIn(('PH Sells', '30+/day · 10 listed'), self.lines(2770))             # the addon's own scan
        self.assertIn(('PH Sells', '30+/day · 10 listed'), self.lines(2770, None, None, 20, True))   # not ×20

    def test_listed_follows_the_newer_of_the_scan_and_a_search(self):
        self.app_data(at_offset=3600)
        self.run_('PriceHeadAppData["items"][2770][7] = 30')
        self.full_scan(2000000 - 600, {2770: (9000, 10, 13000)})
        self.run_('PriceHeadDB.live[2770] = {10000, 1340, 2000000 - 60, PriceHead.houseKey(), 11000, 2000000 - 60, 1340}')          # searched after the scan
        self.assertIn(('PH Sells', '30+/day · 1,340 listed'), self.lines(2770))
        self.run_('PriceHeadDB.live[2770] = {10000, 1340, 2000000 - 900, PriceHead.houseKey(), 11000, 2000000 - 900, 1340}')         # searched before the scan
        self.assertIn(('PH Sells', '30+/day · 10 listed'), self.lines(2770))
        self.run_('PriceHeadDB.live[2770] = {14000, 0, 2000000 - 60, PriceHead.houseKey()}')             # a partly loaded search, dearer: units unknown
        self.assertIn(('PH Sells', '30+/day'), self.lines(2770))

    def test_listed_of_bag_gear_comes_from_its_scan(self):
        # gear with no plain scan price: its own name in the scan's gear, newer than the app's data
        self.app_data(at_offset=3600)
        krol = '|cffa335ee|Hitem:2244::::::::51:::::|h[Krol Blade]|h|r'
        self.run_('PriceHeadAppData.items[2244] = {1120067, 1090099, 19, 2, 18.6, nil, 12}; '
                  '_names[%r] = "Krol Blade"' % krol)
        self.full_scan(2000000 - 600, gear={2244: {'Krol Blade': (1000000, 4, 3)}}, looked=[2244])
        got = self.lines(2244, krol)
        self.assertEqual(got[0], ('PH Price (10 min ago)', '100g'))                  # the scan's gear, not the app
        self.assertIn(('PH Sells', '12+/day · 4 listed'), got)

    def test_sells_without_a_listed_count_stays_as_it_was(self):
        self.app_data()
        for units in ('0', 'nil'):
            self.run_('PriceHeadAppData["items"][2770][7] = 30; PriceHeadAppData["items"][2770][3] = %s' % units)
            self.assertIn(('PH Sells', '30+/day'), self.lines(2770), units)

    def test_the_order_price_sells_disenchant_trade(self):
        self.app_data()
        self.run_('PriceHeadAppData["items"][2770][7] = 30; PriceHeadAppData["de"] = {[2770] = {20000, 1}}')
        got = self.lines(2770)
        self.assertEqual([l[0] for l in got], ['PH Price (1 min ago)', 'PH Sells', 'PH Expected Disenchant Value', 'PH You sold (2 h ago)'])
        self.assertFlat(got)

    def test_only_the_newest_trade(self):
        self.app_data()
        self.run_('PriceHeadAppData["bought"][2770] = {11000, 2000000 - 600}')
        self.assertEqual(self.lines(2770)[-1], ('PH You bought (10 min ago)', '1g 10s'))
        self.run_('PriceHeadAppData["bought"][2770] = {11000, 2000000 - 3 * 86400}')
        self.assertEqual(self.lines(2770)[-1], ('PH You sold (2 h ago)', '1g 19s'))
        self.assertEqual(len([l for l in self.lines(2770) if 'You ' in l[0]]), 1)

    def test_disenchant_is_green_when_it_beats_selling(self):
        self.app_data()                                                          # price 1g 25s 50c, after the cut 1g 19s 22c
        self.run_('PriceHeadAppData["de"] = {[2770] = {20000, 1}}')
        de = [r for l, r in self.raw(2770) if l == 'PH Expected Disenchant Value'][0]
        self.assertTrue(de.startswith('|cff4fd27a') and plain(de) == '~2g', de)
        self.run_('PriceHeadAppData["de"] = {[2770] = {5000, 0}}')
        self.assertIn(('PH Expected Disenchant Value', '50s+'), self.lines(2770))
        self.assertNotIn('|c', [r for l, r in self.raw(2770) if l == 'PH Expected Disenchant Value'][0])

    def test_no_lowest_lot_line_and_auctiondb_hides_nothing(self):
        self.app_data()
        want = self.lines(2770)
        self.assertFalse([l for l in want if 'listed' in l[0] or 'Lowest' in l[0] or l[0].startswith('PH min')])
        self.adb()
        self.assertEqual(self.lines(2770), want)

    def test_the_lines_can_be_switched_off(self):
        self.app_data()
        self.run_('SlashCmdList["PRICEHEAD"]("tooltip off")')
        self.assertEqual(self.lines(2770), [])
        self.assertEqual(self.lines(999), [])

    def test_a_live_search_alone_is_the_price_the_app_real_price_wins(self):
        self.run_('PriceHeadAppData = nil; _t = 3000000; PriceHeadDB.live[2770] = {120, 5, 3000000 - 120, PriceHead.houseKey()}')
        self.assertEqual(self.lines(2770), [('PH Price (2 min ago)', '1s 20c')])       # no app data: the lowest lot it saw
        self.adb()
        self.assertEqual(self.lines(2770), [('PH Price (2 min ago)', '1s 20c')])
        self.app_data()
        self.run_('PriceHeadDB.live[2770] = {11000, 340, 2000000 - 120, PriceHead.houseKey()}')
        self.assertEqual(self.lines(2770)[0], ('PH Price (1 min ago)', '1g 25s 50c'))

    def test_a_searched_price_gets_its_24h_change_too(self):
        # 0.15.3 (owner, 7.12): what you searched is the price; its change against the app's price a day before
        self.app_data()
        self.run_('PriceHeadAppData["items"][2770][6] = 25; PriceHeadDB.live[2770] = {11000, 340, 2000000 - 30, PriceHead.houseKey(), 11044, 2000000 - 30, 340}; '
                  'PriceHeadAppData["at"] = 2000000 - 60')                    # app: 12550 now, 10040 a day before
        self.assertEqual(self.lines(2770)[0], ('PH Price (1 min ago)', '1g 10s 44c +10%'))

    # ---------------------------------------------------------------- 0.16.0: craft cost and vendor
    def test_craft_cost_with_the_profit_in_brackets_after_sells(self):
        self.app_data()
        self.run_('PriceHeadAppData["items"][2770][7] = 30; PriceHeadAppData["crafts"] = {[2770] = {{1, 2589, 6}}}')
        got = self.lines(2770)
        self.assertEqual([l[0] for l in got], ['PH Price (1 min ago)', 'PH Sells', 'PH Craft cost', 'PH You sold (2 h ago)'])
        self.assertIn(('PH Craft cost', '3s (+1g 16s 23c)'), got)              # 12550 * .95 - 300

    def test_the_cheapest_priced_recipe_per_item_made(self):
        self.app_data()
        self.run_('PriceHeadAppData["crafts"] = {[2770] = {{1, 9999, 1}, {1, 2589, 10}, {2, 2589, 6}}}')
        self.assertIn(('PH Craft cost', '1s 50c (+1g 17s 73c)'), self.lines(2770))   # 300 for two: 150 each
        self.run_('PriceHeadAppData["crafts"] = {[2770] = {{1, 9999, 1}}}')         # a reagent without a price
        self.assertFalse([l for l in self.lines(2770) if l[0] == 'PH Craft cost'])

    # 0.24.0: craftsr[id] = {{made, {plain id, n, ...}, {rank id, n, rank id, n ...of slot 1}, {slot 2...}}, ...}
    def craft_line(self, item=2770):
        return [l[1] for l in self.lines(item) if l[0] == 'PH Craft cost']

    def test_a_slot_takes_the_ranked_alternative_that_has_a_price(self):
        self.app_data()
        # slot of two ranks: 9999 has no price, 2589 does (50 * 6 = 300); the plain 2589 x2 adds 100
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = {{1, {2589, 2}, {9999, 6, 2589, 6}}}}')
        self.assertEqual(self.craft_line(), ['4s (+1g 15s 23c)'])

    def test_a_slot_takes_the_cheaper_of_two_priced_ranks(self):
        self.app_data()
        # rank 1 = 2770 (12550 each), rank 2 = 2589 (50 each): the cheaper wins; no plain reagents
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = {{1, {}, {2770, 1, 2589, 6}}}}')
        self.assertEqual(self.craft_line(), ['3s (+1g 16s 23c)'])

    def test_a_slot_without_any_priced_rank_leaves_the_recipe_unpriced(self):
        self.app_data()
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = {{1, {2589, 2}, {9999, 6, 9998, 1}}}}')
        self.assertEqual(self.craft_line(), [])                                   # not the plain part alone

    def test_two_slots_add_up_and_made_divides(self):
        self.app_data()
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = {{2, {}, {9999, 1, 2589, 6}, {2589, 4}}}}')
        self.assertEqual(self.craft_line(), ['2s 50c (+1g 16s 73c)'])             # (300 + 200) / 2

    def test_without_craftsr_it_is_as_before(self):
        self.app_data()
        self.run_('PriceHeadAppData["crafts"] = {[2770] = {{1, 2589, 6}}}')
        self.assertEqual(self.craft_line(), ['3s (+1g 16s 23c)'])

    def test_crafts_and_craftsr_for_one_item_give_the_lower_cost(self):
        self.app_data()
        self.run_('PriceHeadAppData["crafts"] = {[2770] = {{1, 2589, 10}}}; '    # 500
                  'PriceHeadAppData["craftsr"] = {[2770] = {{1, {}, {2589, 6}}}}')   # 300
        self.assertEqual(self.craft_line(), ['3s (+1g 16s 23c)'])
        self.run_('PriceHeadAppData["crafts"] = {[2770] = {{1, 2589, 2}}}')       # 100 now the cheaper
        self.assertEqual(self.craft_line(), ['1s (+1g 18s 23c)'])

    def test_malformed_recipes_are_skipped_without_an_error(self):
        self.app_data()
        for bad in ('5', '"x"', '{1}', '{1, 7}', '{1, {}, 5}', '{1, {}, "x"}'):
            self.run_('PriceHeadAppData["craftsr"] = {[2770] = {%s}}; PriceHeadAppData["crafts"] = {[2770] = {%s}}' % (bad, bad))
            self.assertEqual(self.craft_line(), [], bad)
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = 5}; PriceHeadAppData["crafts"] = {[2770] = "x"}')
        self.assertEqual(self.craft_line(), [])
        # a good recipe next to the bad ones still prices
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = {5, "x", {1, {}, {2589, 6}}}}; PriceHeadAppData["crafts"] = {[2770] = {7}}')
        self.assertEqual(self.craft_line(), ['3s (+1g 16s 23c)'])

    def test_a_slot_rank_without_a_count_is_never_priced_from_half_a_pair(self):
        self.app_data()
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = {{1, {}, {2589}}}}')              # odd tail only: unpriced
        self.assertEqual(self.craft_line(), [])
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = {{1, {}, {2589, "x"}}}}')         # n not a number
        self.assertEqual(self.craft_line(), [])
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = {{1, {}, {2589, 6, 2770}}}}')     # the whole pair still counts
        self.assertEqual(self.craft_line(), ['3s (+1g 16s 23c)'])

    def test_the_crafts_pairs_are_read_the_same_with_craftsr_beside_them(self):
        # the app writes plain recipes to crafts only: pairs, no nested table, so the 0.23.0 loop reads the same numbers
        self.app_data()
        self.run_('PriceHeadAppData["crafts"] = {[2770] = {{1, 2589, 6}}}; '
                  'PriceHeadAppData["craftsr"] = {[2770] = {{1, {}, {2589, 60}}}}')
        self.assertEqual(self.ev('type(PriceHeadAppData.crafts[2770][1][2]) .. type(PriceHeadAppData.crafts[2770][1][3])'),
                         'numbernumber')
        self.assertEqual(self.craft_line(), ['3s (+1g 16s 23c)'])                             # crafts' 300, not craftsr's 3000

    def test_a_craftsr_recipe_of_the_taught_item(self):
        self.app_data()
        self.run_('PriceHeadAppData["craftsr"] = {[2770] = {{1, {}, {2589, 6}}}}; PriceHeadAppData["taught"] = {[6068] = 2770}; '
                  'PriceHeadAppData["items"][6068] = {9000, 8000, 4, 1}')
        self.assertEqual(self.lines(6068), [('PH Price (1 min ago)', '90s'), ('PH Craft cost', '3s (+1g 16s 23c)')])

    def test_a_loss_is_red_and_a_bound_piece_gets_the_cost_alone(self):
        self.app_data()
        self.run_('PriceHeadAppData["crafts"] = {[2589] = {{1, 2770, 1}}}')
        raw = [r for l, r in self.raw(2589) if l == 'PH Craft cost'][0]
        self.assertIn('|cfff07a6a-', raw)
        self.assertEqual(plain(raw), '1g 25s 50c (-1g 25s 03c)')
        self.assertIn(('PH Craft cost', '1g 25s 50c (-1g 25s 03c)'), self.lines(2589, None, True))   # 0.16.1: a new one can be sold

    def test_a_recipe_item_shows_the_cost_of_what_it_teaches(self):
        self.app_data()
        self.run_('PriceHeadAppData["crafts"] = {[2770] = {{1, 2589, 6}}}; PriceHeadAppData["taught"] = {[6068] = 2770}; '
                  'PriceHeadAppData["items"][6068] = {9000, 8000, 4, 1}')
        self.assertEqual(self.lines(6068), [('PH Price (1 min ago)', '90s'), ('PH Craft cost', '3s (+1g 16s 23c)')])

    def test_the_vendor_line_only_when_it_pays_more(self):
        self.app_data()
        names = ('PH Vendor beats the AH', 'PH Vendor beats disenchant')
        self.assertFalse([l for l in self.lines(2589) if l[0] in names])   # 13c < 50c after the cut
        self.run_('local info = C_Item.GetItemInfo; C_Item.GetItemInfo = function(x) if x == 2589 then '
                  'return "n", "l", 1, 1, 1, "c", "s", 20, "", 0, 100 end return info(x) end')
        got = self.lines(2589)
        # 0.24.1 (owner, 21 Dec 2026): the line names what the vendor beats, so it never reads as a bare "pays more"
        self.assertEqual([l[0] for l in got], ['PH Price (1 min ago)', 'PH Vendor beats the AH', 'PH You bought (10 min ago)'])
        self.assertIn(('PH Vendor beats the AH', '1s'), got)
        # bound: it cannot go to the AH, so it is weighed against disenchanting it
        self.run_('PriceHeadAppData["de"] = {[2589] = {80, 1}}')
        bound = self.lines(2589, None, True)
        self.assertIn(('PH Vendor beats disenchant', '1s'), bound)
        self.assertFalse([l for l in bound if l[0] == 'PH Vendor beats the AH'])
        self.run_('PriceHeadAppData["de"] = {[2589] = {500, 1}}')
        self.assertFalse([l for l in self.lines(2589, None, True) if l[0] in names])

    # ---------------------------------------------------------------- 0.17.0: Shift
    def test_shift_over_a_stack_shows_the_totals_with_a_blue_times(self):
        self.app_data()
        self.run_('PriceHeadAppData["items"][2770][7] = 30; PriceHeadAppData["crafts"] = {[2770] = {{1, 2589, 6}}}')
        plain_lines = self.lines(2770, None, None, 20, False)
        self.assertEqual(plain_lines, self.lines(2770))                          # without Shift: one unit
        got = self.lines(2770, None, None, 20, True)
        self.assertEqual(got[0], ('PH Price ×20 (1 min ago)', '25g 10s'))
        self.assertIn(('PH Sells', '30+/day · 300 listed'), got)                 # not multiplied
        self.assertIn(('PH Craft cost ×20', '60s (+23g 24s 50c)'), got)
        self.assertIn(('PH You sold (2 h ago)', '1g 19s'), got)                  # your trade: per unit as it was
        self.assertIn('|cff66b3ff×20|r', self.raw(2770, None, None, 20, True)[0][0])
        self.assertEqual(self.lines(2770, None, None, 1, True), self.lines(2770))   # a single unit: no ×1

    def test_shift_over_one_piece_lists_the_disenchant_results(self):
        self.app_data()
        self.run_('PriceHeadAppData["de"] = {[4243] = {1250, 1, 1}}; '
                  'PriceHeadAppData["deo"] = {{10940, 0.75, 1, 2, 10938, 0.2, 1, 2, 10978, 0.005, 1, 1}}; '
                  'PriceHeadAppData["items"][10940] = {1200, 1100, 50}; '
                  'local byId = C_Item.GetItemNameByID; C_Item.GetItemNameByID = function(id) '
                  'if id == 10940 then return "Strange Dust" end if id == 10938 then return "Lesser Magic Essence" end '
                  'return byId(id) end')
        self.assertEqual([l[0] for l in self.lines(4243)], ['PH Not seen on the AH (1 min ago)', 'PH Expected Disenchant Value'])
        got = self.lines(4243, None, None, None, True)
        # Strange Dust at the app's lowest lot (11s), the price the value was counted with
        self.assertEqual(got[2:], [('PH    Strange Dust', '1–2x 75%  11s'), ('PH    Lesser Magic Essence', '1–2x 20%'),
                                   ('PH    #10978', '1x 0.5%')])   # 95% known: no line for the rest (0.17.4), the value's "+" says it
        # 0.17.3: the icon and the quality colour where the client knows them
        self.run_('C_Item.GetItemIconByID = function(id) if id == 10940 then return 132857 end end; '
                  'C_Item.GetItemQualityByID = function(id) if id == 10938 then return 2 end end; '
                  'GetItemQualityColor = function(q) return 0, 1, 0, "ff1eff00" end')
        lefts = [l for l, _ in self.raw(4243, None, None, None, True)]
        dust = [l for l in lefts if 'Strange Dust' in l][0]
        essence = [l for l in lefts if 'Lesser Magic Essence' in l][0]
        self.assertTrue(dust.startswith('PH    |T132857:0|t '), dust)
        self.assertIn('|cff1eff00Lesser Magic Essence|r', essence)
        self.assertNotIn('|T', essence)                                          # no icon known: none drawn
        # 0.17.5: Forever's client has no global GetItemQualityColor: the quality table's hex
        self.run_('GetItemQualityColor = nil; ITEM_QUALITY_COLORS = {[2] = {hex = "|cff1eff00"}}')
        essence = [l for l, _ in self.raw(4243, None, None, None, True) if 'Lesser Magic Essence' in l][0]
        self.assertIn('|cff1eff00Lesser Magic Essence|r', essence)
        self.run_('ITEM_QUALITY_COLORS = nil; C_Item.GetItemQualityColor = function(q) return 0, 1, 0, "ff1eff00" end')
        essence = [l for l, _ in self.raw(4243, None, None, None, True) if 'Lesser Magic Essence' in l][0]
        self.assertIn('|cff1eff00Lesser Magic Essence|r', essence)


    def test_the_hook_reads_the_stack_from_the_button_and_shift_rebuilds(self):
        self.app_data()
        self.run_('_shift = true; IsShiftKeyDown = function() return _shift end; _btn = {count = 5}; '
                  '_tt = {lines = {}, AddDoubleLine = function(self, a) table.insert(self.lines, a) end, '
                  'AddLine = function(self, a) table.insert(self.lines, a) end, GetOwner = function() return _btn end}')
        self.ev('PriceHead.addLines')(self.ev('_tt'), 2770, None)
        self.assertTrue(self.ev('_tt.lines[1]').startswith('PH Price |cff66b3ff×5|r'))
        # Shift pressed over a button: its OnEnter runs again
        self.run_('_entered = 0; _btn.IsMouseOver = function() return true end; '
                  '_btn.GetScript = function(self, w) return function() _entered = _entered + 1 end end; '
                  '_link = "|Hitem:2770|h[Copper Ore]|h"; '
                  'GameTooltip = {IsShown = function() return true end, GetOwner = function() return _btn end, '
                  'GetItem = function() return "Copper Ore", _link end}')
        self.run_('fire("MODIFIER_STATE_CHANGED", "LSHIFT", 1); fire("MODIFIER_STATE_CHANGED", "LCTRL", 1)')
        self.assertEqual(self.ev('_entered'), 1)
        # 0.21.1: in combat nothing runs (a cooldown there is a secret value and our call is tainted execution)
        self.run_('_combat = true; fire("MODIFIER_STATE_CHANGED", "LSHIFT", 0); _combat = false')
        self.assertEqual(self.ev('_entered'), 1)
        # 0.21.1: a secure button (an action bar slot) never gets its OnEnter run by the addon, even out of combat
        self.run_('_btn.IsProtected = function() return true end; fire("MODIFIER_STATE_CHANGED", "LSHIFT", 1)')
        self.assertEqual(self.ev('_entered'), 1)
        self.run_('_btn.IsProtected = function() return false end; fire("MODIFIER_STATE_CHANGED", "LSHIFT", 0)')
        self.assertEqual(self.ev('_entered'), 2)
        # 0.21.1 (review): a tooltip that shows no item (an aura, a spell, the cooldown manager) is never rebuilt
        self.run_('_link = nil; fire("MODIFIER_STATE_CHANGED", "LSHIFT", 1)')
        self.assertEqual(self.ev('_entered'), 2)

    # ---------------------------------------------------------------- suffix variants
    def test_a_variant_from_the_scan_comes_first(self):
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2),
                                                        'Lodestone Hoop of the Bear': (8000, 1, 1)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('PH Price (36 min ago)', '1g 80s · 2 listed')])   # no suffix in the label

    def test_a_variant_from_the_app_when_the_scan_has_none_or_is_old_or_elsewhere(self):
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        want = [('PH Price (1 min ago)', '90s · 3 listed')]
        self.assertEqual(self.lines(14121, EAGLE), want)
        gear = {14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}
        self.full_scan(2000000 - 25 * 3600, gear=gear, looked=[14121])            # older than 24 h
        self.assertEqual(self.lines(14121, EAGLE), want)
        self.full_scan(2000000 - 60, gear=gear, looked=[14121], faction='Alliance')  # another house
        self.assertEqual(self.lines(14121, EAGLE), want)
        self.adb()                                                               # AuctionDB changes nothing
        self.assertEqual(self.lines(14121, EAGLE), want)

    def test_any_suffix_from_the_scan(self):
        self.app_data()
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Bear': (8000, 1, 1),
                                                        'Lodestone Hoop of the Owl': (18000, 3, 2)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('PH Any suffix (36 min ago)', '80s – 1g 80s · 4 listed')])
        self.full_scan(2000000 - 36 * 60, looked=[14121])                          # looked for, none listed at all
        self.assertEqual(self.lines(14121, EAGLE), [('PH Not seen on the AH (36 min ago)',)])

    def test_any_suffix_from_the_app(self):
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}, '
                  '["Lodestone Hoop of the Owl"] = {20000, 18000, 2}, ["Silver Ring of the Eagle"] = {100, 100, 1}}')
        self.assertEqual(self.lines(14121, EAGLE), [('PH Any suffix (1 min ago)', '80s – 1g 80s · 3 listed')])
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}')
        self.assertEqual(self.lines(14121, EAGLE)[0], ('PH Any suffix (1 min ago)', '80s · 1 listed'))

    def test_any_suffix_from_the_app_carries_the_app_age_even_when_the_scan_looked(self):
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}')
        self.full_scan(2000000 - 36 * 60, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('PH Any suffix (1 min ago)', '80s · 1 listed')])

    def test_any_suffix_indexes_the_app_names_once_not_on_every_hover(self):
        self.app_data()
        self.run_('local vn = {} for i = 1, 2000 do vn["Thing " .. i .. " of the Owl"] = {i, i, 1} end; '
                  'vn["Lodestone Hoop of the Bear"] = {9000, 8000, 1}; PriceHeadAppData["vn"] = vn; '
                  '_walks = 0; local p = pairs; pairs = function(t) if t == vn then _walks = _walks + 1 end return p(t) end')
        for _ in range(50):
            self.assertEqual(self.lines(14121, EAGLE)[0], ('PH Any suffix (1 min ago)', '80s · 1 listed'))
        self.assertLessEqual(self.ev('_walks'), 1)
        self.run_('PriceHeadAppData = {["at"] = 2000000, ["items"] = {}, ["vn"] = {["Lodestone Hoop of the Owl"] = {20000, 18000, 1}}}')
        self.assertEqual(self.lines(14121, EAGLE)[0], ('PH Any suffix (1 min ago)', '1g 80s · 1 listed'))

    def test_shift_over_a_priced_variant_shows_any_suffix(self):
        # 0.22.0 (owner, 15.12): the price of this suffix stays the line; Shift adds the range of every suffix of the
        # item (this one too) with the units listed, so a seller sees whether the suffix is a cheap or a dear one
        self.app_data()
        gear = {14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2), 'Lodestone Hoop of the Bear': (8000, 1, 1),
                        'Lodestone Hoop of the Owl': (30000, 3, 2)}}
        self.full_scan(2000000 - 36 * 60, gear=gear, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('PH Price (36 min ago)', '1g 80s · 2 listed')])   # no Shift: one line
        self.assertEqual(self.lines(14121, EAGLE, None, None, True),
                         [('PH Price (36 min ago)', '1g 80s · 2 listed'), ('PH Any suffix', '80s – 3g · 6 listed')])

    def test_shift_any_suffix_names_its_age_when_its_source_differs(self):
        # the price from the app, the other suffixes from the app too: one age, on the price line only
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}, '
                  '["Lodestone Hoop of the Bear"] = {5000, 5000, 2}}')
        self.assertEqual(self.lines(14121, EAGLE, None, None, True),
                         [('PH Price (1 min ago)', '90s · 3 listed'), ('PH Any suffix', '50s – 90s · 5 listed')])
        # the price from this house's scan, the other suffixes only in the app: the line says how old the app's are
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE, None, None, True),
                         [('PH Price (36 min ago)', '1g 80s · 2 listed'), ('PH Any suffix (1 min ago)', '50s – 1g 80s · 4 listed')])

    def test_shift_any_suffix_across_sources(self):
        # review 0.22.0: the price from the app, the scan saw only another suffix: the line shows, this suffix inside
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Bear': (5000, 2, 1)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE, None, None, True),
                         [('PH Price (1 min ago)', '90s · 3 listed'), ('PH Any suffix (36 min ago)', '50s – 90s · 5 listed')])

    def test_any_suffix_units_unknown_are_not_shown_as_a_count(self):
        # app data before 0.22.0 has no units in vn, a scan entry may lack them: no "listed" rather than too few
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000}, '
                  '["Lodestone Hoop of the Bear"] = {5000, 5000, 2}}')
        self.assertEqual(self.lines(14121, EAGLE, None, None, True),
                         [('PH Price (1 min ago)', '90s'), ('PH Any suffix', '50s – 90s')])
        self.run_('PriceHeadAppData["vn"] = {}')                                  # this suffix not listed anywhere
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Bear': (5000, None, 1)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE)[0], ('PH Any suffix (36 min ago)', '50s'))

    def test_shift_any_suffix_not_on_a_bound_piece(self):
        # it helps a seller; a bound piece cannot be sold
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}, '
                  '["Lodestone Hoop of the Bear"] = {5000, 5000, 2}}')
        self.assertEqual(self.lines(14121, EAGLE, True, None, True), [('PH Price (1 min ago)', '90s · 3 listed')])

    def test_shift_any_suffix_comes_before_the_disenchant_results(self):
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}, '
                  '["Lodestone Hoop of the Bear"] = {5000, 5000, 2}}; PriceHeadAppData["de"] = {[14121] = {50000, 1}}')
        got = [l[0] for l in self.lines(14121, EAGLE, None, None, True)]
        self.assertEqual(got[:3], ['PH Price (1 min ago)', 'PH Any suffix', 'PH Expected Disenchant Value'])

    def test_a_plain_item_never_has_listed_on_its_price_line(self):
        self.app_data()
        for shift in (False, True):
            price = [r for l, r in self.lines(2770, None, None, 20, shift) if l.startswith('PH Price')]
            self.assertTrue(price and 'listed' not in price[0], price)

    def test_shift_any_suffix_needs_another_suffix(self):
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        self.assertEqual(self.lines(14121, EAGLE, None, None, True), [('PH Price (1 min ago)', '90s · 3 listed')])

    def test_a_bonus_id_piece_without_a_suffix_has_its_own_price(self):
        self.app_data()
        band = '|cff1eff00|Hitem:14122::::::1002:::::|h[Plain Band]|h|r'
        self.run_('PriceHeadAppData["vn"] = {["Plain Band"] = {500, 400, 1}}; _names[%r] = "Plain Band"; '
                  'local byId = C_Item.GetItemNameByID; C_Item.GetItemNameByID = function(id) '
                  'if id == 14122 then return "Plain Band" end return byId(id) end' % band)
        self.assertEqual(self.lines(14122, band), [('PH Price (1 min ago)', '5s · 1 listed')])

    def test_a_variant_without_any_price_gets_no_price_of_the_plain_item(self):
        self.app_data()
        self.run_('PriceHeadAppData["items"][14121] = {50000, 50000, 9}; PriceHeadAppData["vn"] = {}')
        self.assertEqual(self.lines(14121, EAGLE), [('PH Not seen on the AH (1 min ago)',)])

    def test_an_enchanted_or_gemmed_piece_is_priced_as_the_plain_item(self):
        # 3 Dec 2026: an enchant or a gem does not change what the auction house lists
        self.app_data()
        self.run_('PriceHeadAppData.items[2244] = {1120067, 1090099, 19, 2, 18.6, -11, 12}')
        krol = '|cffa335ee|Hitem:2244:1900::::::::51:::::|h[Krol Blade]|h|r'                 # enchanted: Crusader
        gemmed = '|cffa335ee|Hitem:2244::3001:::::::51:::::|h[Krol Blade]|h|r'
        got = self.lines(2244, krol)
        self.assertEqual(got, [('PH Price (1 min ago)', '112g 67c -11%'), ('PH Sells', '12+/day · 19 listed')])
        self.assertEqual(self.lines(2244, gemmed), got)
        # the scan's gear by the plain name prices an enchanted piece the app does not have
        self.run_('PriceHeadAppData.items[2244] = nil; _names[%r] = "Krol Blade"' % krol)
        self.full_scan(2000000 - 600, gear={2244: {'Krol Blade': (1249999, 6, 3)}}, looked=[2244])
        self.assertEqual(self.lines(2244, krol)[0], ('PH Price (10 min ago)', '124g 99s 99c'))
        v = self.lua.eval('PriceHead.auctionVariant')
        self.assertFalse(v(krol))
        self.assertFalse(v(gemmed))
        self.assertTrue(v('|cff1eff00|Hitem:14121::::::1234:::::|h[Aboriginal Vest of the Eagle]|h|r'))  # a suffix
        self.assertTrue(v('|cffffffff|Hitem:3577::::::::42:1491:::1:6652::::::|h[Gold Bar]|h|r'))      # a bonus id
        self.assertFalse(v('|cffffffff|Hitem:3577::::::::42:1491:::1:3524::::::|h[Gold Bar]|h|r'))     # the default one

    # ---------------------------------------------------------------- nothing known, bound
    def test_a_sellable_item_without_a_price_is_not_seen_on_the_ah(self):
        self.app_data(at_offset=2 * 3600)
        self.assertEqual(self.lines(999), [('PH Not seen on the AH (2 h ago)',)])
        self.full_scan(2000000 - 600, {2770: (9000, 10, 13000)})                 # this house's scan: its age
        self.assertEqual(self.lines(999), [('PH Not seen on the AH (10 min ago)',)])
        self.full_scan(2000000 - 3 * 3600, {2770: (9000, 10, 13000)})            # the app looked later
        self.assertEqual(self.lines(999), [('PH Not seen on the AH (2 h ago)',)])
        self.full_scan(2000000 - 600, {2770: (9000, 10, 13000)})
        self.run_('PriceHeadAppData = {["items"] = {}}')                         # an old file without a time
        self.assertEqual(self.lines(999), [('PH Not seen on the AH (10 min ago)',)])
        self.run_('PriceHeadDB.scan = nil; fire("ADDON_LOADED", "PriceHead")')
        self.assertEqual(self.lines(999), [('PH Not seen on the AH',)])
        lua = R.LuaRuntime(unpack_returned_tuples=True)                         # no app data and no scan ever
        lua.execute(R.PRELUDE); lua.execute('PriceHeadDB = nil'); R.load_addon(lua)
        lua.globals().fire('ADDON_LOADED', 'PriceHead'); lua.globals().fire('PLAYER_LOGIN')
        self.assertEqual(len(lua.eval('PriceHead.tooltipLines')(999, None)), 0)

    def test_not_seen_comes_first_before_disenchant(self):
        self.app_data()
        self.run_('PriceHeadAppData["de"] = {[999] = {5000, 0}}')
        self.assertEqual(self.lines(999), [('PH Not seen on the AH (1 min ago)',), ('PH Expected Disenchant Value', '50s+')])

    def test_bound_grey_and_quest_items_get_nothing(self):
        self.app_data()
        self.assertEqual(self.lines(999, None, True), [])
        self.run_('local info = C_Item.GetItemInfo; C_Item.GetItemInfo = function(x) if x == 998 then '
                  'return "Broken Fang", "l", 0 end return info(x) end')
        self.assertEqual(self.lines(998), [])                                     # grey: the vendor's
        self.run_('local inst = C_Item.GetItemInfoInstant; C_Item.GetItemInfoInstant = function(x) if x == 997 then '
                  'return x, "Quest", "Quest", "", 0, 12, 0 end return inst(x) end')
        self.assertEqual(self.lines(997), [])                                     # a quest item

    def test_a_bound_piece_shows_its_price_but_no_sells_and_no_green(self):
        # 0.15.1 (owner, 7.12): a worn crafted piece still shows what it is worth; it cannot be sold, so no Sells line,
        # no "not seen", and disenchanting is not compared with a sale
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}, '
                  '["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}; PriceHeadAppData["items"][2770][7] = 30')
        self.full_scan(2000000 - 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE, True), [('PH Price (1 min ago)', '1g 80s · 2 listed')])
        self.run_('PriceHeadDB.scan = nil; PriceHeadAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}')
        self.assertEqual(self.lines(14121, EAGLE, True), [('PH Any suffix (1 min ago)', '80s · 1 listed')])
        self.run_('PriceHeadAppData["de"] = {[14121] = {50000, 1}}; PriceHeadAppData["sold"][14121] = {7000, 2000000 - 7200}')
        got = self.raw(14121, EAGLE, True)
        self.assertEqual([l for l, _ in got], ['PH Any suffix (1 min ago)', 'PH Expected Disenchant Value', 'PH You sold (2 h ago)'])
        self.assertNotIn('|c', got[1][1])                                         # never green for a bound piece
        self.assertEqual(self.lines(2770, None, True), [('PH Price (1 min ago)', '1g 25s 50c'), ('PH You sold (2 h ago)', '1g 19s')])
        self.assertEqual(self.lines(999, None, True), [])                         # no price: nothing, not "not seen"

    def test_the_hook_reads_a_bound_line_of_the_tooltip(self):
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('Enum.TooltipDataType = {Item = 0}; _post = nil; ITEM_SOULBOUND = "Soulbound"; '
                    'TooltipDataProcessor = {AddTooltipPostCall = function(kind, fn) _post = fn end}; GameTooltip = {}; '
                    'function tip() local t = {n = 0}; t.AddDoubleLine = function(self) self.n = self.n + 1 end; '
                    '  t.AddLine = t.AddDoubleLine; t.GetItem = function() return "x", nil end; return t end')
        lua.execute('PriceHeadDB = nil')
        R.load_addon(lua)
        lua.globals().fire('ADDON_LOADED', 'PriceHead')
        lua.globals().fire('PLAYER_LOGIN')
        lua.execute('PriceHeadAppData = {["at"] = 1000000, ["items"] = {[3840] = {2788, 2788, 85, 1, 12.8, -7}}}')
        n = '(function() local t = tip(); _post(t, {id = 999, type = 0, lines = %s}); return t.n end)()'
        self.assertEqual(lua.eval(n % '{{leftText = "Shiny Thing"}}'), 1)                    # not seen on the AH
        self.assertEqual(lua.eval(n % '{{leftText = "Shiny Thing"}, {leftText = "Soulbound"}}'), 0)

    def test_warbound_until_equipped_is_bound(self):
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('Enum.TooltipDataType = {Item = 0}; _post = nil; ITEM_ACCOUNTBOUND_UNTIL_EQUIP = "Warbound until equipped"; '
                    'ITEM_BIND_TO_ACCOUNT_UNTIL_EQUIP = "Binds to Warband until equipped"; '
                    'TooltipDataProcessor = {AddTooltipPostCall = function(kind, fn) _post = fn end}; GameTooltip = {}; '
                    'function tip() local t = {n = 0}; t.AddDoubleLine = function(self) self.n = self.n + 1 end; '
                    '  t.AddLine = t.AddDoubleLine; t.GetItem = function() return "x", nil end; return t end')
        lua.execute('PriceHeadDB = nil')
        R.load_addon(lua)
        lua.globals().fire('ADDON_LOADED', 'PriceHead')
        lua.globals().fire('PLAYER_LOGIN')
        lua.execute('PriceHeadAppData = {["at"] = 1000000, ["items"] = {}}')
        n = '(function() local t = tip(); _post(t, {id = 999, type = 0, lines = {{leftText = %r}}}); return t.n end)()'
        self.assertEqual(lua.eval(n % 'Shiny Thing'), 1)
        self.assertEqual(lua.eval(n % 'Warbound until equipped'), 0)
        self.assertEqual(lua.eval(n % 'Binds to Warband until equipped'), 0)
        lua.execute('ITEM_ACCOUNTBOUND_UNTIL_EQUIP = nil; ITEM_BIND_TO_ACCOUNT_UNTIL_EQUIP = nil')   # an older client
        self.assertEqual(lua.eval(n % 'Warbound until equipped'), 1)

    # ---------------------------------------------------------------- rules kept
    def test_the_age_has_no_colour(self):
        for offset, text in ((59 * 60, '59 min ago'), (2 * 3600, '2 h ago'), (7 * 3600, '7 h ago'), (3 * 86400, '3 d ago')):
            self.app_data(at_offset=offset)
            left, right = self.raw(2770)[0]
            self.assertEqual(left, 'PH Price (%s)' % text)
            self.assertNotIn('|c', right)

    def test_a_scan_from_another_house_is_never_used(self):
        self.app_data(at_offset=3 * 3600)
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, faction='Alliance')
        self.assertEqual(self.lines(2770)[0], ('PH Price (3 h ago)', '1g 25s 50c'))
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, faction=None)   # an old scan: house unknown
        self.assertEqual(self.lines(2770)[0], ('PH Price (3 h ago)', '1g 25s 50c'))
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)})
        self.assertEqual(self.lines(2770)[0], ('PH Price (5 min ago)', '1g 30s'))

    def test_on_retail_a_scan_from_another_realm_is_never_used(self):
        self.run_('WOW_PROJECT_ID = 1; fire("PLAYER_LOGIN")')
        self.app_data(at_offset=3 * 3600)
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, char='Alt-OtherRealm')
        self.assertEqual(self.lines(2770)[0][0], 'PH Price (3 h ago)')
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, char='Alt-Realm')
        self.assertEqual(self.lines(2770)[0][0], 'PH Price (5 min ago)')

    def test_the_drawn_colours_left_light_orange_values_white(self):
        self.app_data()
        self.run_('PriceHeadAppData["items"][2770][6] = -6; '
                  '_tt = {calls = {}, AddDoubleLine = function(self, ...) table.insert(self.calls, {"d", ...}) end, '
                  'AddLine = function(self, ...) table.insert(self.calls, {"l", ...}) end}')
        self.ev('PriceHead.addLines')(self.ev('_tt'), 2770, None)
        calls = [list(c.values()) for c in self.ev('_tt.calls').values()]
        self.assertEqual(len(calls), 2)
        for c in calls:
            self.assertEqual(c[0], 'd')
            self.assertTrue(c[1].startswith('PH ') and '|c' not in c[1], c[1])   # one colour for the whole left text
            self.assertEqual([round(x, 2) for x in c[3:9]], [*ORANGE, 1, 1, 1])
        self.assertTrue(calls[0][2].endswith('|cfff07a6a-6%|r'))                   # red only for the signed change
        self.run_('_tt.calls = {}')
        self.ev('PriceHead.addLines')(self.ev('_tt'), 999, None)                 # one-sided: not seen on the AH
        call = list(self.ev('_tt.calls[1]').values())
        self.assertEqual(call[0], 'l')
        self.assertEqual([round(x, 2) for x in call[2:5]], list(ORANGE))

    def test_why_names_the_step_that_answered_a_variant(self):
        self.app_data()
        self.run_('PriceHeadAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        self.ev('PriceHead.addLines')(self.ev('{AddDoubleLine = function() end, AddLine = function() end}'), 14121, EAGLE)
        self.run_('SlashCmdList["PRICEHEAD"]("why")')
        said = self.ev('table.concat(_said, "\\n")')
        self.assertIn("step 2, the app's data", said)
        self.full_scan(2000000 - 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}, looked=[14121])
        self.run_('_said = {}; SlashCmdList["PRICEHEAD"]("why")')
        self.assertIn('step 1, the in-game scan', self.ev('table.concat(_said, "\\n")'))
        self.full_scan(2000000 - 60, gear={14121: {'Lodestone Hoop of the Bear': (8000, 1, 1)}}, looked=[14121])
        self.run_('PriceHeadAppData["vn"] = {}; _said = {}; SlashCmdList["PRICEHEAD"]("why")')
        self.assertIn('step 4, any suffix', self.ev('table.concat(_said, "\\n")'))

    def test_the_command_is_ph_only(self):
        self.assertEqual(self.ev('SLASH_PRICEHEAD1'), '/ph')
        self.assertIsNone(self.ev('SLASH_PRICEHEAD2'))

    # ---------------------------------------------------------------- over a recipe
    def test_one_craft_cost_line_with_the_signed_profit(self):
        self.app_data()
        cl = self.ev('PriceHead.craftLines')
        def got(reagents, made, out=2770):
            return [tuple(plain(v) for v in (l[1], l[2]) if v is not None) for l in cl(self.ev(reagents), out, made).values()]
        self.assertEqual(got('{{id = 2589, count = 6, name = "Linen"}}', 1), [('PH Craft cost', '3s (+1g 16s 23c)')])
        self.assertEqual(got('{{id = 2589, count = 6, name = "Linen"}}', 2), [('PH Craft cost', '3s (+2g 35s 45c)')])
        self.assertEqual(got('{{id = 2770, count = 3, name = "Copper Ore"}}', 1), [('PH Craft cost', '3g 76s 50c (-2g 57s 28c)')])
        self.assertEqual(got('{{id = 2589, count = 6, name = "Linen"}}', 1, 999), [('PH Craft cost', '3s')])   # no price to sell
        self.assertEqual(got('{{id = 9999, count = 1, name = "Star Ruby"}}', 1), [('PH No AH price for Star Ruby',)])
        raw = cl(self.ev('{{id = 2770, count = 3}}'), 2770, 1)[1][2]
        self.assertIn('|cfff07a6a-', raw)                                         # a loss in red

    def test_the_craft_line_is_drawn_light_orange(self):
        self.app_data()
        self.run_('_tt = {calls = {}, AddDoubleLine = function(self, ...) table.insert(self.calls, {...}) end, '
                  'AddLine = function(self, ...) table.insert(self.calls, {...}) end}; '
                  'GameTooltip = {SetRecipeResultItem = function() end}; _G.GameTooltip = GameTooltip; '
                  'C_TradeSkillUI = {GetRecipeSchematic = function() return {outputItemID = 2770, quantityMin = 1, '
                  'reagentSlotSchematics = {{reagentType = 1, quantityRequired = 6, reagents = {{itemID = 2589}}}}} end}; '
                  'fire("PLAYER_LOGIN")')
        self.run_('GameTooltip.AddDoubleLine, GameTooltip.AddLine, GameTooltip.calls = _tt.AddDoubleLine, _tt.AddLine, {}; '
                  'GameTooltip:SetRecipeResultItem(1)')
        calls = [list(c.values()) for c in self.ev('GameTooltip.calls').values()]
        self.assertEqual([plain(c[0]) for c in calls], ['PH Craft cost'])
        for c in calls:
            self.assertEqual([round(x, 2) for x in c[2:5]], list(ORANGE))

    def test_the_result_is_asked_for_as_the_game_asks_for_its_tooltip(self):
        """0.31.1: with the reagents and the quality expected, else the game names the lowest quality."""
        self.app_data()
        self.run_('GameTooltip = {SetRecipeResultItem = function() end, AddDoubleLine = function() end, AddLine = function() end}; '
                  '_G.GameTooltip = GameTooltip; C_TradeSkillUI = {GetRecipeSchematic = function(_, _, level) _level = level; '
                  'return {outputItemID = 2770, quantityMin = 1, reagentSlotSchematics = {}} end, '
                  'GetRecipeOutputItemData = function(...) _asked = {...} end}; fire("PLAYER_LOGIN"); _infos = {}; '
                  'GameTooltip:SetRecipeResultItem(1, _infos, "guid", 3, 12)')
        self.assertTrue(self.ev('_asked[1] == 1 and _asked[2] == _infos and _asked[3] == "guid" and _asked[4] == 12 and _level == 3'))

    def test_the_profession_window_takes_the_cheapest_rank_of_a_slot(self):
        self.app_data()                                          # the item's own craft line does so since 0.24.0
        got = [(plain(a), plain(b)) for a, b in (l.values() for l in self.ev('PriceHead.craftLines')(
            self.ev('{{id = 2770, ranks = {2770, 2589, 9999}, count = 6, name = "Ore"}}'), None, 1).values())]
        self.assertEqual(got, [('PH Craft cost', '3s')])

    def test_every_tooltip_text_is_in_the_locale(self):
        src = (R.ROOT / 'Tooltip.lua').read_text(encoding='utf-8')
        code = '\n'.join(l.split('--')[0] for l in src.splitlines())
        words = [s for s in re.findall(r'"([^"\n]*)"', code) if re.search(r'[a-z]{3,} [a-z]{2,}|FMI|PH ', s)]
        self.assertEqual(words, [])


if __name__ == '__main__':
    unittest.main()
