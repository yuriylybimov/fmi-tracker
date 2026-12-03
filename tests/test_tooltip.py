"""8g: the item tooltip in flat lines (Tooltip.lua), like the other auction addons' lines: every line "FMI <what>", the
whole left text light orange, the value white; the age in the first price line's label ("(51 min ago)" for the app,
"(in game, 5 min ago)" for the addon's own scan or a live search). 8e kept: a suffix variant priced from the addon's
own scan, else the app, else its other suffixes; "not seen on the AH" for a sellable item without a price; bound pieces
only disenchant and trades. Copper; _t is server time."""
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
        self.lua.execute('FMITrackerDB = nil')
        self.ns = R.load_addon(self.lua)
        g = self.lua.globals()
        g.ns = self.ns                                   # a test-only global of this runtime
        self.g = g
        g.fire('ADDON_LOADED', 'FMITracker')
        g.fire('PLAYER_LOGIN')
        # the variant's full name comes from GetItemInfo(link); the base item's name from its id
        self.lua.execute('_names[%r] = "Lodestone Hoop of the Eagle"; local byId = C_Item.GetItemNameByID; '
                         'C_Item.GetItemNameByID = function(id) if id == 14121 then return "Lodestone Hoop" end '
                         'return byId(id) end' % EAGLE)

    def run_(self, code):
        return self.lua.execute(code)

    def ev(self, code):
        return self.lua.eval(code)

    def raw(self, item_id, link=None, bound=None):
        t = self.ev('FMITracker.tooltipLines')(item_id, link, bound)
        return [(l[1], l[2]) for l in t.values()]

    def lines(self, item_id, link=None, bound=None):
        return [tuple(plain(v) for v in (l, r) if v is not None) for l, r in self.raw(item_id, link, bound)]

    def assertFlat(self, got):
        """No header, no indent: every line starts with "FMI " (not the 8e "FMI · ")."""
        for l in got:
            self.assertTrue(l[0].startswith('FMI ') and not l[0].startswith('FMI ·'), l)

    def app_data(self, at_offset=0):
        self.run_('_t = 2000000; FMITrackerAppData = {["v"] = 1, ["house"] = "Horde #113", ["region"] = "EU", '
                  '["at"] = %d, ["items"] = {[2770] = {12550, 11000, 300, 3, 41.5}, [2589] = {50, 49, 12, 0}}, '
                  '["sold"] = {[2770] = {11900, 2000000 - 7200}}, ["bought"] = {[2589] = {45, 2000000 - 600}}}'
                  % (2000000 - at_offset))

    def full_scan(self, at, items=None, gear=None, looked=None, faction='Horde', char=None):
        """A saved full scan (FMITrackerDB.scan) of a house and a character, read as after a /reload.
        items: {id: (lowest, units, real)}; gear: {id: {name: (lowest, units, lots)}}."""
        rows = ', '.join('[%d] = { %d, %d, %d, %d }' % (i, lo, n, at, real) for i, (lo, n, real) in (items or {}).items())
        g = ', '.join('[%d] = { %s }' % (i, ', '.join('[%r] = { %d, %d, %d }' % (nm, *v) for nm, v in by.items()))
                      for i, by in (gear or {}).items())
        ids = ', '.join('[%d] = true' % i for i in (looked or []))
        self.run_('FMITrackerDB.scan = { at = %d, items = { %s }, gear = { %s }, gearIds = { %s }, faction = %r, '
                  'char = %s }; fire("ADDON_LOADED", "FMITracker")'
                  % (at, rows, g, ids, faction, repr(char) if char else 'ns.char()'))

    # ---------------------------------------------------------------- the flat layout
    def test_a_plain_commodity_from_the_scan(self):
        self.app_data(at_offset=3 * 3600)
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)})
        got = self.lines(2770)
        self.assertEqual(got, [('FMI min (in game, 5 min ago, 10 listed)', '90s'), ('FMI real price', '1g 30s'),
                               ('FMI demand', 'sells fast · ~42/day'), ('FMI your last sale (2 h ago)', '1g 19s')])
        self.assertFlat(got)

    def test_app_data_with_its_age_only(self):
        self.app_data()
        self.run_('FMITrackerAppData["items"][2770][6] = -6')
        self.assertEqual(self.lines(2770), [('FMI min (1 min ago, 300 listed)', '1g 10s'), ('FMI real price', '1g 25s 50c'),
                                            ('FMI 24h', '-6%'), ('FMI demand', 'sells fast · ~42/day'),
                                            ('FMI your last sale (2 h ago)', '1g 19s')])
        # a real price within 3% of the min is not repeated
        self.assertEqual(self.lines(2589), [('FMI min (1 min ago, 12 listed)', '49c'), ('FMI demand', 'not selling'),
                                            ('FMI your last buy (10 min ago)', '45c')])
        self.assertFalse([l for l in self.lines(2770) if 'Horde' in l[0]])     # no house name: the age says enough

    def test_the_approved_mock_with_auctiondb_loaded(self):
        # owner, 22.11: real price with the age, 24h, demand, your trades; money padded like a column (9s 07c)
        self.run_('_t = 2000000; FMITrackerAppData = {["at"] = 2000000 - 51 * 60, '
                  '["items"] = {[2770] = {1230, 1100, 1532, 2, 750, -19}}, ["sold"] = {[2770] = {907, 2000000 - 42 * 3600}}, '
                  '["bought"] = {[2770] = {1049, 2000000 - 21 * 3600}}}; '
                  'C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        self.assertEqual(self.lines(2770), [('FMI real price (51 min ago)', '12s 30c'), ('FMI 24h', '-19%'),
                                            ('FMI demand', 'sells steadily · ~750/day'),
                                            ('FMI your last sale (42 h ago)', '9s 07c'),
                                            ('FMI your last buy (21 h ago)', '10s 49c')])

    def test_every_line_starts_with_fmi_and_has_no_indent(self):
        self.app_data()
        self.run_('FMITrackerAppData["de"] = {[2770] = {20000, 1}}; FMITrackerAppData["items"][2770][6] = 4')
        got = self.lines(2770)
        self.assertFlat(got)
        self.assertIn(('FMI disenchant', '~2g (+90s vs lowest)'), got)
        self.assertEqual(len(got), 6)

    def test_the_lines_can_be_switched_off(self):
        self.app_data()
        self.run_('SlashCmdList["FMITRACKER"]("tooltip off")')
        self.assertEqual(self.lines(2770), [])
        self.assertEqual(self.lines(999), [])

    def test_a_price_line_of_another_source_names_its_own_age(self):
        # honest source: the live min is "in game"; the app's real price beside it carries the app's age
        self.app_data()
        self.run_('FMITrackerDB.live[2770] = {11000, 340, 2000000 - 120}')
        self.assertEqual(self.lines(2770)[:2], [('FMI min (in game, 2 min ago, 340 listed)', '1g 10s'),
                                                ('FMI real price (1 min ago)', '1g 25s 50c')])
        self.run_('C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        self.assertEqual(self.lines(2770)[0], ('FMI real price (1 min ago)', '1g 25s 50c'))

    # ---------------------------------------------------------------- suffix variants
    def test_a_variant_from_the_scan_comes_first(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2),
                                                        'Lodestone Hoop of the Bear': (8000, 1, 1)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('FMI of the Eagle (in game, 36 min ago, 2 listed)', '1g 80s')])

    def test_a_variant_from_the_app_when_the_scan_has_none_or_is_old_or_elsewhere(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        want = [('FMI of the Eagle (1 min ago, 3 listed)', '80s'), ('FMI real price', '90s')]
        self.assertEqual(self.lines(14121, EAGLE), want)
        gear = {14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}
        self.full_scan(2000000 - 25 * 3600, gear=gear, looked=[14121])            # older than 24 h
        self.assertEqual(self.lines(14121, EAGLE), want)
        self.full_scan(2000000 - 60, gear=gear, looked=[14121], faction='Alliance')  # another house
        self.assertEqual(self.lines(14121, EAGLE), want)

    def test_the_suffix_label_without_the_base_name_or_without_a_suffix(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}, '
                  '["Plain Band"] = {500, 400, 1}}; C_Item.GetItemNameByID = function() return nil end; '
                  '_names["|cff1eff00|Hitem:14122::::::1002:::::|h[Plain Band]|h|r"] = "Plain Band"')
        self.assertEqual(self.lines(14121, EAGLE)[0], ('FMI of the Eagle (1 min ago, 3 listed)', '80s'))   # up to the last " of "
        band = '|cff1eff00|Hitem:14122::::::1002:::::|h[Plain Band]|h|r'                  # a bonus-id piece, no suffix
        self.assertEqual(self.lines(14122, band)[0], ('FMI min (1 min ago, 1 listed)', '4s'))
        kings = '|cff1eff00|Hitem:14123::::::1002:::::|h[Band of Kings]|h|r'          # its base name has " of " itself
        self.run_('_names[%r] = "Band of Kings"; FMITrackerAppData["vn"]["Band of Kings"] = {500, 400, 1}; '
                  'C_Item.GetItemNameByID = function(id) if id == 14123 then return "Band of Kings" end end' % kings)
        self.assertEqual(self.lines(14123, kings)[0], ('FMI min (1 min ago, 1 listed)', '4s'))

    def test_other_suffixes_from_the_scan(self):
        self.app_data()
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Bear': (8000, 1, 1),
                                                        'Lodestone Hoop of the Owl': (18000, 3, 2)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('FMI other suffixes (2, in game, 36 min ago)', '80s – 1g 80s')])
        self.full_scan(2000000 - 36 * 60, looked=[14121])                          # looked for, none listed at all
        self.assertEqual(self.lines(14121, EAGLE), [('FMI not seen on the AH (in game, 36 min ago)',)])

    def test_other_suffixes_from_the_app(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}, '
                  '["Lodestone Hoop of the Owl"] = {20000, 18000, 2}, ["Silver Ring of the Eagle"] = {100, 100, 1}}')
        self.assertEqual(self.lines(14121, EAGLE), [('FMI other suffixes (2, 1 min ago)', '80s – 1g 80s')])
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}')
        self.assertEqual(self.lines(14121, EAGLE)[0], ('FMI other suffixes (1, 1 min ago)', '80s'))

    def test_a_variant_without_any_price_gets_no_price_of_the_plain_item(self):
        self.app_data()
        self.run_('FMITrackerAppData["items"][14121] = {50000, 50000, 9}; FMITrackerAppData["vn"] = {}')
        self.assertEqual(self.lines(14121, EAGLE), [('FMI not seen on the AH (1 min ago)',)])

    # ---------------------------------------------------------------- nothing known
    def test_a_sellable_item_without_a_price_is_not_seen_on_the_ah(self):
        self.app_data(at_offset=2 * 3600)
        self.assertEqual(self.lines(999), [('FMI not seen on the AH (2 h ago)',)])
        self.full_scan(2000000 - 600, {2770: (9000, 10, 13000)})                 # this house's scan: its age
        self.assertEqual(self.lines(999), [('FMI not seen on the AH (in game, 10 min ago)',)])
        self.full_scan(2000000 - 3 * 3600, {2770: (9000, 10, 13000)})            # the app looked later
        self.assertEqual(self.lines(999), [('FMI not seen on the AH (2 h ago)',)])
        self.full_scan(2000000 - 600, {2770: (9000, 10, 13000)})
        self.run_('FMITrackerAppData = nil')
        self.assertEqual(self.lines(999), [('FMI not seen on the AH (in game, 10 min ago)',)])
        self.run_('FMITrackerAppData = {["items"] = {}}')                         # an old file without a time
        self.assertEqual(self.lines(999), [('FMI not seen on the AH (in game, 10 min ago)',)])
        self.run_('FMITrackerDB.scan = nil; fire("ADDON_LOADED", "FMITracker")')
        self.assertEqual(self.lines(999), [('FMI not seen on the AH',)])
        lua = R.LuaRuntime(unpack_returned_tuples=True)                         # no app data and no scan ever
        lua.execute(R.PRELUDE); lua.execute('FMITrackerDB = nil'); R.load_addon(lua)
        lua.globals().fire('ADDON_LOADED', 'FMITracker'); lua.globals().fire('PLAYER_LOGIN')
        self.assertEqual(len(lua.eval('FMITracker.tooltipLines')(999, None)), 0)

    def test_not_seen_comes_first_before_disenchant(self):
        self.app_data()
        self.run_('FMITrackerAppData["de"] = {[999] = {5000, 0}}')
        self.assertEqual(self.lines(999), [('FMI not seen on the AH (1 min ago)',), ('FMI disenchant', 'at least 50s')])

    def test_bound_grey_and_quest_items_get_nothing(self):
        self.app_data()
        self.assertEqual(self.lines(999, None, True), [])
        self.run_('local info = C_Item.GetItemInfo; C_Item.GetItemInfo = function(x) if x == 998 then '
                  'return "Broken Fang", "l", 0 end return info(x) end')
        self.assertEqual(self.lines(998), [])                                     # grey: the vendor's
        self.run_('local inst = C_Item.GetItemInfoInstant; C_Item.GetItemInfoInstant = function(x) if x == 997 then '
                  'return x, "Quest", "Quest", "", 0, 12, 0 end return inst(x) end')
        self.assertEqual(self.lines(997), [])                                     # a quest item

    def test_the_hook_reads_a_bound_line_of_the_tooltip(self):
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('Enum.TooltipDataType = {Item = 0}; _post = nil; ITEM_SOULBOUND = "Soulbound"; '
                    'TooltipDataProcessor = {AddTooltipPostCall = function(kind, fn) _post = fn end}; GameTooltip = {}; '
                    'function tip() local t = {n = 0}; t.AddDoubleLine = function(self) self.n = self.n + 1 end; '
                    '  t.AddLine = t.AddDoubleLine; t.GetItem = function() return "x", nil end; return t end')
        lua.execute('FMITrackerDB = nil')
        R.load_addon(lua)
        lua.globals().fire('ADDON_LOADED', 'FMITracker')
        lua.globals().fire('PLAYER_LOGIN')
        lua.execute('FMITrackerAppData = {["at"] = 1000000, ["items"] = {[3840] = {2788, 2788, 85, 1, 12.8, -7}}}')
        n = '(function() local t = tip(); _post(t, {id = 999, type = 0, lines = %s}); return t.n end)()'
        self.assertEqual(lua.eval(n % '{{leftText = "Shiny Thing"}}'), 1)                    # not seen on the AH
        self.assertEqual(lua.eval(n % '{{leftText = "Shiny Thing"}, {leftText = "Soulbound"}}'), 0)

    # ---------------------------------------------------------------- 8e fix round 1, kept
    def test_other_suffixes_index_the_app_names_once_not_on_every_hover(self):
        # the app's vn holds thousands of names: a hover must not walk all of them
        self.app_data()
        self.run_('local vn = {} for i = 1, 2000 do vn["Thing " .. i .. " of the Owl"] = {i, i, 1} end; '
                  'vn["Lodestone Hoop of the Bear"] = {9000, 8000, 1}; FMITrackerAppData["vn"] = vn; '
                  '_walks = 0; local p = pairs; pairs = function(t) if t == vn then _walks = _walks + 1 end return p(t) end')
        for _ in range(50):
            self.assertEqual(self.lines(14121, EAGLE)[0], ('FMI other suffixes (1, 1 min ago)', '80s'))
        self.assertLessEqual(self.ev('_walks'), 1)
        self.run_('FMITrackerAppData = {["at"] = 2000000, ["items"] = {}, ["vn"] = {["Lodestone Hoop of the Owl"] = {20000, 18000, 1}}}')
        self.assertEqual(self.lines(14121, EAGLE)[0], ('FMI other suffixes (1, 1 min ago)', '1g 80s'))   # a new file: a new index

    def test_other_suffixes_from_the_app_carry_the_app_age_even_when_the_scan_looked(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}')
        self.full_scan(2000000 - 36 * 60, looked=[14121])                         # looked for it, no lots at all
        self.assertEqual(self.lines(14121, EAGLE), [('FMI other suffixes (1, 1 min ago)', '80s')])

    def test_with_auctiondb_loaded_the_suffix_line_still_shows_with_its_count(self):
        # AuctionDB's own line is per item id (any suffix), not this suffix
        self.app_data()
        self.run_('C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('FMI of the Eagle (in game, 36 min ago, 2 listed)', '1g 80s')])
        self.run_('FMITrackerDB.scan = nil; FMITrackerAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        self.assertEqual(self.lines(14121, EAGLE), [('FMI of the Eagle (1 min ago, 3 listed)', '80s'),
                                                    ('FMI real price', '90s')])

    def test_with_auctiondb_loaded_a_variant_without_a_suffix_shows_no_min_and_no_count(self):
        # review 8g: an enchanted, gemmed or bonus-id piece has the lots of its base name: AuctionDB's line already
        # shows that min and count; only a suffix line is an exception
        self.app_data()
        band = '|cff1eff00|Hitem:14122:1883:::::::::::|h[Plain Band]|h|r'                 # enchanted
        bonus = '|cff1eff00|Hitem:14122::::::1002:::::|h[Plain Band]|h|r'                 # bonus ids
        self.run_('_names[%r] = "Plain Band"; _names[%r] = "Plain Band"; local byId = C_Item.GetItemNameByID; '
                  'C_Item.GetItemNameByID = function(id) if id == 14122 then return "Plain Band" end return byId(id) end; '
                  'C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}' % (band, bonus))
        self.full_scan(2000000 - 600, gear={14122: {'Plain Band': (450, 7, 3)}}, looked=[14122])
        self.assertEqual(self.lines(14122, band), [])                           # AuctionDB shows that min and count
        self.run_('FMITrackerDB.scan = nil; FMITrackerAppData["vn"] = {["Plain Band"] = {500, 400, 1}}')
        got = self.lines(14122, bonus)
        self.assertEqual(got, [('FMI real price (1 min ago)', '5s')])           # the real price is what it lacks
        self.assertFalse([l for l in got if l[0].startswith('FMI min') or 'listed' in l[0]])
        self.run_('C_AddOns = nil')
        self.assertEqual(self.lines(14122, bonus)[0], ('FMI min (1 min ago, 1 listed)', '4s'))   # without AuctionDB

    def test_an_enchanted_or_gemmed_piece_is_priced_as_the_plain_item(self):
        # 3 Dec 2026, owner: an enchanted Krol Blade said "FMI not seen on the AH" while the app had 19 listed. An
        # enchant or a gem does not change what the auction house lists (its item key is the item id, level and
        # suffix), so such a piece takes the plain item's prices; only a suffix or a real bonus id makes a variant
        self.app_data()
        self.run_('FMITrackerAppData.items[2244] = {1120067, 1090099, 19, 2, 18.6, -11}')
        krol = '|cffa335ee|Hitem:2244:1900::::::::51:::::|h[Krol Blade]|h|r'                 # enchanted: Crusader
        gemmed = '|cffa335ee|Hitem:2244::3001:::::::51:::::|h[Krol Blade]|h|r'
        got = self.lines(2244, krol)
        self.assertFlat(got)
        self.assertEqual(got[0], ('FMI min (1 min ago, 19 listed)', '109g 99c'))
        self.assertIn(('FMI demand', 'sells steadily · ~19/day'), got)
        self.assertFalse([l for l in got if 'not seen' in l[0]])
        self.assertEqual(self.lines(2244, gemmed), got)
        self.run_('C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        got = self.lines(2244, krol)
        self.assertEqual(got[0], ('FMI real price (1 min ago)', '112g 67c'))           # AuctionDB shows the min
        self.assertFalse([l for l in got if 'not seen' in l[0] or l[0].startswith('FMI min')])
        # the scan's gear by the plain name prices an enchanted piece the app does not have
        self.run_('C_AddOns = nil; FMITrackerAppData.items[2244] = nil; _names[%r] = "Krol Blade"' % krol)
        self.full_scan(2000000 - 600, gear={2244: {'Krol Blade': (1249999, 6, 3)}}, looked=[2244])
        self.assertEqual(self.lines(2244, krol)[0], ('FMI min (in game, 10 min ago, 6 listed)', '124g 99s 99c'))
        v = self.lua.eval('FMITracker.auctionVariant')
        self.assertFalse(v(krol))
        self.assertFalse(v(gemmed))
        self.assertTrue(v('|cff1eff00|Hitem:14121::::::1234:::::|h[Aboriginal Vest of the Eagle]|h|r'))  # a suffix
        self.assertTrue(v('|cffffffff|Hitem:3577::::::::42:1491:::1:6652::::::|h[Gold Bar]|h|r'))      # a bonus id
        self.assertFalse(v('|cffffffff|Hitem:3577::::::::42:1491:::1:3524::::::|h[Gold Bar]|h|r'))     # the default one

    def test_nothing_to_add_while_auctiondb_shows_the_min(self):
        # a plain item seen only live while AuctionDB is loaded: AuctionDB shows its min, FMI has nothing to add
        self.run_('FMITrackerAppData = nil; _t = 3000000; FMITrackerDB.live[2770] = {120, 5, 3000000 - 60}; '
                  'C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        self.assertEqual(self.lines(2770), [])

    def test_warbound_until_equipped_is_bound(self):
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('Enum.TooltipDataType = {Item = 0}; _post = nil; ITEM_ACCOUNTBOUND_UNTIL_EQUIP = "Warbound until equipped"; '
                    'ITEM_BIND_TO_ACCOUNT_UNTIL_EQUIP = "Binds to Warband until equipped"; '
                    'TooltipDataProcessor = {AddTooltipPostCall = function(kind, fn) _post = fn end}; GameTooltip = {}; '
                    'function tip() local t = {n = 0}; t.AddDoubleLine = function(self) self.n = self.n + 1 end; '
                    '  t.AddLine = t.AddDoubleLine; t.GetItem = function() return "x", nil end; return t end')
        lua.execute('FMITrackerDB = nil')
        R.load_addon(lua)
        lua.globals().fire('ADDON_LOADED', 'FMITracker')
        lua.globals().fire('PLAYER_LOGIN')
        lua.execute('FMITrackerAppData = {["at"] = 1000000, ["items"] = {}}')
        n = '(function() local t = tip(); _post(t, {id = 999, type = 0, lines = {{leftText = %r}}}); return t.n end)()'
        self.assertEqual(lua.eval(n % 'Shiny Thing'), 1)
        self.assertEqual(lua.eval(n % 'Warbound until equipped'), 0)
        self.assertEqual(lua.eval(n % 'Binds to Warband until equipped'), 0)
        lua.execute('ITEM_ACCOUNTBOUND_UNTIL_EQUIP = nil; ITEM_BIND_TO_ACCOUNT_UNTIL_EQUIP = nil')   # an older client
        self.assertEqual(lua.eval(n % 'Warbound until equipped'), 1)

    def test_an_equipped_suffix_ring_gets_no_auction_lines_only_disenchant_and_trades(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}, '
                  '["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}')
        self.full_scan(2000000 - 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE, True), [])                      # steps 1-3 say nothing of a bound piece
        self.run_('FMITrackerDB.scan = nil; FMITrackerAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}')
        self.assertEqual(self.lines(14121, EAGLE, True), [])                      # no other suffixes, no "not seen"
        self.run_('FMITrackerAppData["de"] = {[14121] = {5000, 1}}; FMITrackerAppData["sold"][14121] = {7000, 2000000 - 7200}')
        self.assertEqual(self.lines(14121, EAGLE, True), [('FMI disenchant', '~50s'),
                                                          ('FMI your last sale (2 h ago)', '70s')])
        self.assertEqual(self.lines(2770, None, True), [('FMI your last sale (2 h ago)', '1g 19s')])   # a plain one too

    # ---------------------------------------------------------------- rules kept
    def test_min_and_the_listed_count_hide_while_auctiondb_is_loaded(self):
        self.app_data()
        self.run_('C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        got = self.lines(2770)
        self.assertEqual(got[0], ('FMI real price (1 min ago)', '1g 25s 50c'))
        self.assertFalse([l for l in got if l[0].startswith('FMI min') or 'listed' in l[0]])
        self.assertEqual(self.lines(2589)[0], ('FMI real price (1 min ago)', '50c'))   # within 3%, but the only price
        self.app_data(at_offset=3 * 3600)                                        # the scan is newer
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)})
        self.assertEqual(self.lines(2770)[0], ('FMI real price (in game, 5 min ago)', '1g 30s'))
        self.run_('SlashCmdList["FMITRACKER"]("min on")')
        self.assertEqual(self.lines(2770)[0], ('FMI min (in game, 5 min ago, 10 listed)', '90s'))

    def test_the_age_has_no_colour(self):
        for offset, text in ((59 * 60, '59 min ago'), (2 * 3600, '2 h ago'), (7 * 3600, '7 h ago')):
            self.app_data(at_offset=offset)
            left, right = self.raw(2770)[0]
            self.assertEqual(left, 'FMI min (%s, 300 listed)' % text)          # no colour code in the label
            self.assertNotIn('|c', right)

    def test_a_scan_from_another_house_is_never_used(self):
        self.app_data(at_offset=3 * 3600)
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, faction='Alliance')
        self.assertEqual(self.lines(2770)[0], ('FMI min (3 h ago, 300 listed)', '1g 10s'))
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, faction=None)   # an old scan: house unknown
        self.assertEqual(self.lines(2770)[0], ('FMI min (3 h ago, 300 listed)', '1g 10s'))
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)})
        self.assertEqual(self.lines(2770)[0], ('FMI min (in game, 5 min ago, 10 listed)', '90s'))

    def test_on_retail_a_scan_from_another_realm_is_never_used(self):
        self.run_('WOW_PROJECT_ID = 1; fire("PLAYER_LOGIN")')
        self.app_data(at_offset=3 * 3600)
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, char='Alt-OtherRealm')
        self.assertEqual(self.lines(2770)[0][0], 'FMI min (3 h ago, 300 listed)')
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, char='Alt-Realm')
        self.assertEqual(self.lines(2770)[0][0], 'FMI min (in game, 5 min ago, 10 listed)')

    def test_the_drawn_colours_left_light_orange_values_white(self):
        self.app_data()
        self.run_('FMITrackerAppData["items"][2770][6] = -6; '
                  '_tt = {calls = {}, AddDoubleLine = function(self, ...) table.insert(self.calls, {"d", ...}) end, '
                  'AddLine = function(self, ...) table.insert(self.calls, {"l", ...}) end}')
        self.ev('FMITracker.addLines')(self.ev('_tt'), 2770, None)
        calls = [list(c.values()) for c in self.ev('_tt.calls').values()]
        self.assertEqual(len(calls), 5)
        for c in calls:
            self.assertEqual(c[0], 'd')
            self.assertTrue(c[1].startswith('FMI ') and '|c' not in c[1], c[1])   # one colour for the whole left text
            self.assertEqual([round(x, 2) for x in c[3:9]], [*ORANGE, 1, 1, 1])
        self.assertEqual(calls[2][2], '|cfff07a6a-6%|r')                          # red only for the signed change
        self.run_('_tt.calls = {}')
        self.ev('FMITracker.addLines')(self.ev('_tt'), 999, None)                 # one-sided: not seen on the AH
        call = list(self.ev('_tt.calls[1]').values())
        self.assertEqual(call[0], 'l')
        self.assertEqual([round(x, 2) for x in call[2:5]], list(ORANGE))

    def test_why_names_the_step_that_answered_a_variant(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        self.ev('FMITracker.addLines')(self.ev('{AddDoubleLine = function() end, AddLine = function() end}'), 14121, EAGLE)
        self.run_('SlashCmdList["FMITRACKER"]("why")')
        said = self.ev('table.concat(_said, "\\n")')
        self.assertIn("step 2, the app's data", said)
        self.full_scan(2000000 - 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}, looked=[14121])
        self.run_('_said = {}; SlashCmdList["FMITRACKER"]("why")')
        self.assertIn('step 1, the in-game scan', self.ev('table.concat(_said, "\\n")'))
        self.full_scan(2000000 - 60, gear={14121: {'Lodestone Hoop of the Bear': (8000, 1, 1)}}, looked=[14121])
        self.run_('FMITrackerAppData["vn"] = {}; _said = {}; SlashCmdList["FMITRACKER"]("why")')
        self.assertIn('step 3, other suffixes', self.ev('table.concat(_said, "\\n")'))

    # ---------------------------------------------------------------- over a recipe
    def test_craft_lines_are_flat_fmi_craft_lines(self):
        self.app_data()
        cl = self.ev('FMITracker.craftLines')
        def got(reagents, made):
            return [tuple(plain(v) for v in (l[1], l[2]) if v is not None) for l in cl(self.ev(reagents), 2770, made).values()]
        self.assertEqual(got('{{id = 2589, count = 6, name = "Linen"}}', 1),
                         [('FMI craft: reagents', '3s'), ('FMI craft: sells', '1g 25s 50c'),
                          ('FMI craft: profit after 5% cut', '+1g 16s 23c')])
        self.assertEqual(got('{{id = 2589, count = 6, name = "Linen"}}', 2)[1], ('FMI craft: sells (2 per craft)', '2g 51s'))
        self.assertEqual(got('{{id = 9999, count = 1, name = "Star Ruby"}}', 1), [('FMI craft: no AH price for Star Ruby',)])

    def test_the_craft_lines_are_drawn_light_orange(self):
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
        self.assertEqual(plain(calls[0][0]), 'FMI craft: reagents')
        for c in calls:
            self.assertEqual([round(x, 2) for x in c[2:5]], list(ORANGE))

    def test_every_tooltip_text_is_in_the_locale(self):
        src = (R.ROOT / 'Tooltip.lua').read_text(encoding='utf-8')
        code = '\n'.join(l.split('--')[0] for l in src.splitlines())
        # no English words in string literals of the tooltip code (colour codes and icons aside)
        words = [s for s in re.findall(r'"([^"\n]*)"', code) if re.search(r'[a-z]{3,} [a-z]{2,}|FMI', s)]
        self.assertEqual(words, [])


if __name__ == '__main__':
    unittest.main()
