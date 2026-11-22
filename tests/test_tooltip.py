"""8e: the item tooltip in the TSM layout (Tooltip.lua): one "FMI · <source>" header with the units listed and the age
on the right, indented rows under it; a suffix variant priced from the addon's own scan, else the app, else its other
suffixes; "not seen on the AH" for a sellable item without a price. Copper; _t is server time."""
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
GREEN, ORANGE, RED = '|cff4fd27a', '|cffff9a3d', '|cfff07a6a'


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
        return [(l[1], l[2], l[3]) for l in t.values()]

    def lines(self, item_id, link=None, bound=None):
        return [tuple(plain(v) for v in (l, r) if v is not None) for l, r, _ in self.raw(item_id, link, bound)]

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

    # ---------------------------------------------------------------- the layout
    def test_a_plain_commodity_from_the_scan(self):
        self.app_data(at_offset=3 * 3600)
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)})
        self.assertEqual(self.lines(2770), [('FMI · in game', '10 listed · 5 min ago'), ('   Min buyout', '90s'),
                                            ('   Real price', '1g 30s'), ('   Demand', 'sells fast · ~42/day'),
                                            ('   Your last sale (2 h ago)', '1g 19s')])
        kinds = [k for _, _, k in self.raw(2770)]
        self.assertEqual(kinds, ['head', 'row', 'row', 'row', 'row'])

    def test_app_data_under_the_app_house(self):
        self.app_data()
        self.run_('FMITrackerAppData["items"][2770][6] = -6')
        self.assertEqual(self.lines(2770), [('FMI · Horde #113', '300 listed · 1 min ago'), ('   Min buyout', '1g 10s'),
                                            ('   Real price', '1g 25s 50c'), ('   24 h', '-6%'),
                                            ('   Demand', 'sells fast · ~42/day'), ('   Your last sale (2 h ago)', '1g 19s')])
        # a real price within 3% of the min is not repeated
        self.assertEqual(self.lines(2589), [('FMI · Horde #113', '12 listed · 1 min ago'), ('   Min buyout', '49c'),
                                            ('   Demand', 'not selling'), ('   Your last buy (10 min ago)', '45c')])

    def test_no_line_but_the_header_starts_with_fmi(self):
        self.app_data()
        self.run_('FMITrackerAppData["de"] = {[2770] = {20000, 1}}')
        got = self.lines(2770)
        self.assertTrue(got[0][0].startswith('FMI · '))
        self.assertFalse([l for l in got[1:] if not l[0].startswith('   ') or l[0].lstrip().startswith('FMI')])
        self.assertIn(('   Disenchant', '~2g (+90s vs lowest)'), got)

    def test_the_lines_can_be_switched_off(self):
        self.app_data()
        self.run_('SlashCmdList["FMITRACKER"]("tooltip off")')
        self.assertEqual(self.lines(2770), [])
        self.assertEqual(self.lines(999), [])

    # ---------------------------------------------------------------- suffix variants
    def test_a_variant_from_the_scan_comes_first(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2),
                                                        'Lodestone Hoop of the Bear': (8000, 1, 1)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('FMI · in game', '2 listed · 36 min ago'), ('   Min buyout', '1g 80s')])

    def test_a_variant_from_the_app_when_the_scan_has_none_or_is_old_or_elsewhere(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        want = [('FMI · Horde #113', '3 listed · 1 min ago'), ('   Min buyout', '80s'), ('   Real price', '90s')]
        self.assertEqual(self.lines(14121, EAGLE), want)
        gear = {14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}
        self.full_scan(2000000 - 25 * 3600, gear=gear, looked=[14121])            # older than 24 h
        self.assertEqual(self.lines(14121, EAGLE), want)
        self.full_scan(2000000 - 60, gear=gear, looked=[14121], faction='Alliance')  # another house
        self.assertEqual(self.lines(14121, EAGLE), want)

    def test_other_suffixes_from_the_scan(self):
        self.app_data()
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Bear': (8000, 1, 1),
                                                        'Lodestone Hoop of the Owl': (18000, 3, 2)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('FMI · in game', 'not listed · 36 min ago'),
                                                    ('   Other suffixes (2)', '80s – 1g 80s')])
        self.full_scan(2000000 - 36 * 60, looked=[14121])                          # looked for, none listed at all
        self.assertEqual(self.lines(14121, EAGLE), [('FMI · in game', 'not listed · 36 min ago')])

    def test_other_suffixes_from_the_app(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}, '
                  '["Lodestone Hoop of the Owl"] = {20000, 18000, 2}, ["Silver Ring of the Eagle"] = {100, 100, 1}}')
        self.assertEqual(self.lines(14121, EAGLE), [('FMI · Horde #113', 'not listed · 1 min ago'),
                                                    ('   Other suffixes (2)', '80s – 1g 80s')])
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}')
        self.assertEqual(self.lines(14121, EAGLE)[1], ('   Other suffixes (1)', '80s'))

    def test_a_variant_without_any_price_gets_no_price_of_the_plain_item(self):
        self.app_data()
        self.run_('FMITrackerAppData["items"][14121] = {50000, 50000, 9}; FMITrackerAppData["vn"] = {}')
        got = self.lines(14121, EAGLE)
        self.assertEqual(got, [('FMI · not seen on the AH', '1 min ago')])

    # ---------------------------------------------------------------- nothing known
    def test_a_sellable_item_without_a_price_is_not_seen_on_the_ah(self):
        self.app_data(at_offset=2 * 3600)
        self.assertEqual(self.lines(999), [('FMI · not seen on the AH', '2 h ago')])
        self.full_scan(2000000 - 600, {2770: (9000, 10, 13000)})                 # this house's scan: its age
        self.assertEqual(self.lines(999), [('FMI · not seen on the AH', '10 min ago')])
        self.full_scan(2000000 - 3 * 3600, {2770: (9000, 10, 13000)})            # the app looked later
        self.assertEqual(self.lines(999), [('FMI · not seen on the AH', '2 h ago')])
        self.full_scan(2000000 - 600, {2770: (9000, 10, 13000)})
        self.run_('FMITrackerAppData = nil')
        self.assertEqual(self.lines(999), [('FMI · not seen on the AH', '10 min ago')])
        self.run_('FMITrackerAppData = {["items"] = {}}')                         # an old file without a time
        self.assertEqual(self.lines(999), [('FMI · not seen on the AH', '10 min ago')])
        self.run_('FMITrackerDB.scan = nil; fire("ADDON_LOADED", "FMITracker")')
        self.assertEqual(self.lines(999), [('FMI · not seen on the AH',)])
        lua =R.LuaRuntime(unpack_returned_tuples=True)                          # no app data and no scan ever
        lua.execute(R.PRELUDE); lua.execute('FMITrackerDB = nil'); R.load_addon(lua)
        lua.globals().fire('ADDON_LOADED', 'FMITracker'); lua.globals().fire('PLAYER_LOGIN')
        self.assertEqual(len(lua.eval('FMITracker.tooltipLines')(999, None)), 0)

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

    # ---------------------------------------------------------------- 8e fix round 1
    def test_other_suffixes_index_the_app_names_once_not_on_every_hover(self):
        # the app's vn holds thousands of names: a hover must not walk all of them
        self.app_data()
        self.run_('local vn = {} for i = 1, 2000 do vn["Thing " .. i .. " of the Owl"] = {i, i, 1} end; '
                  'vn["Lodestone Hoop of the Bear"] = {9000, 8000, 1}; FMITrackerAppData["vn"] = vn; '
                  '_walks = 0; local p = pairs; pairs = function(t) if t == vn then _walks = _walks + 1 end return p(t) end')
        for _ in range(50):
            self.assertEqual(self.lines(14121, EAGLE)[1], ('   Other suffixes (1)', '80s'))
        self.assertLessEqual(self.ev('_walks'), 1)
        self.run_('FMITrackerAppData = {["at"] = 2000000, ["items"] = {}, ["vn"] = {["Lodestone Hoop of the Owl"] = {20000, 18000, 1}}}')
        self.assertEqual(self.lines(14121, EAGLE)[1], ('   Other suffixes (1)', '1g 80s'))   # a new file: a new index

    def test_other_suffixes_from_the_app_carry_the_app_house_even_when_the_scan_looked(self):
        self.app_data()
        self.run_('FMITrackerAppData["vn"] = {["Lodestone Hoop of the Bear"] = {9000, 8000, 1}}')
        self.full_scan(2000000 - 36 * 60, looked=[14121])                         # looked for it, no lots at all
        self.assertEqual(self.lines(14121, EAGLE), [('FMI · Horde #113', 'not listed · 1 min ago'),
                                                    ('   Other suffixes (1)', '80s')])

    def test_with_auctiondb_loaded_a_variant_still_shows_its_min_buyout(self):
        # AuctionDB's own line is per item id (any suffix), not this suffix: never a header without rows
        self.app_data()
        self.run_('C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        self.full_scan(2000000 - 36 * 60, gear={14121: {'Lodestone Hoop of the Eagle': (18000, 2, 2)}}, looked=[14121])
        self.assertEqual(self.lines(14121, EAGLE), [('FMI · in game', '2 listed · 36 min ago'), ('   Min buyout', '1g 80s')])
        self.run_('FMITrackerDB.scan = nil; FMITrackerAppData["vn"] = {["Lodestone Hoop of the Eagle"] = {9000, 8000, 3}}')
        self.assertEqual(self.lines(14121, EAGLE), [('FMI · Horde #113', '3 listed · 1 min ago'), ('   Min buyout', '80s'),
                                                    ('   Real price', '90s')])

    def test_no_header_without_rows_but_not_seen_and_not_listed(self):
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
        self.assertEqual(self.lines(14121, EAGLE, True), [])                      # no "Other suffixes" / "not listed"
        self.run_('FMITrackerAppData["de"] = {[14121] = {5000, 1}}; FMITrackerAppData["sold"][14121] = {7000, 2000000 - 7200}')
        self.assertEqual(self.lines(14121, EAGLE, True), [('FMI · Horde #113', '1 min ago'), ('   Disenchant', '~50s'),
                                                          ('   Your last sale (2 h ago)', '70s')])
        self.assertEqual(self.lines(2770, None, True)[1:], [('   Your last sale (2 h ago)', '1g 19s')])   # a plain one too

    # ---------------------------------------------------------------- rules kept
    def test_min_buyout_hides_while_auctiondb_is_loaded(self):
        self.app_data()
        self.run_('C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        got = self.lines(2770)
        self.assertEqual(got[:2], [('FMI · Horde #113', '300 listed · 1 min ago'), ('   Real price', '1g 25s 50c')])
        self.assertFalse([l for l in got if l[0] == '   Min buyout'])
        self.assertEqual(self.lines(2589)[1], ('   Real price', '50c'))           # within 3%, but the only price
        self.run_('SlashCmdList["FMITRACKER"]("min on")')
        self.assertEqual(self.lines(2770)[1], ('   Min buyout', '1g 10s'))

    def test_the_age_is_green_under_1_h_orange_to_6_h_red_after(self):
        for offset, colour, text in ((59 * 60, GREEN, '59 min ago'), (2 * 3600, ORANGE, '2 h ago'),
                                     (7 * 3600, RED, '7 h ago')):
            self.app_data(at_offset=offset)
            right = self.raw(2770)[0][1]
            self.assertIn(colour + text + '|r', right, offset)
            self.assertTrue(right.startswith('300 listed · '), right)            # the count stays white

    def test_a_scan_from_another_house_is_never_used(self):
        self.app_data(at_offset=3 * 3600)
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, faction='Alliance')
        self.assertEqual(self.lines(2770)[0], ('FMI · Horde #113', '300 listed · 3 h ago'))
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, faction=None)   # an old scan: house unknown
        self.assertEqual(self.lines(2770)[0], ('FMI · Horde #113', '300 listed · 3 h ago'))
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)})
        self.assertEqual(self.lines(2770)[0], ('FMI · in game', '10 listed · 5 min ago'))

    def test_on_retail_a_scan_from_another_realm_is_never_used(self):
        self.run_('WOW_PROJECT_ID = 1; fire("PLAYER_LOGIN")')
        self.app_data(at_offset=3 * 3600)
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, char='Alt-OtherRealm')
        self.assertEqual(self.lines(2770)[0][0], 'FMI · Horde #113')
        self.full_scan(2000000 - 300, {2770: (9000, 10, 13000)}, char='Alt-Realm')
        self.assertEqual(self.lines(2770)[0][0], 'FMI · in game')

    def test_the_drawn_colours_header_gold_labels_light_blue_values_white(self):
        self.app_data()
        self.run_('_tt = {calls = {}, AddDoubleLine = function(self, ...) table.insert(self.calls, {...}) end, '
                  'AddLine = function(self, ...) table.insert(self.calls, {...}) end}')
        self.ev('FMITracker.addLines')(self.ev('_tt'), 2770, None)
        calls = [list(c.values()) for c in self.ev('_tt.calls').values()]
        head, row = calls[0], calls[1]
        self.assertEqual(plain(head[0]), 'FMI · Horde #113')
        self.assertEqual([round(x, 2) for x in head[2:8]], [1, 0.82, 0, 1, 1, 1])
        self.assertEqual(plain(row[0]), '   Min buyout')
        self.assertEqual([round(x, 2) for x in row[2:8]], [0.6, 0.8, 1, 1, 1, 1])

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
    def test_craft_lines_take_the_header_style(self):
        self.app_data()
        cl = self.ev('FMITracker.craftLines')
        got = [tuple(plain(v) for v in (l[1], l[2]) if v is not None)
               for l in cl(self.ev('{{id = 2589, count = 6, name = "Linen"}}'), 2770, 1).values()]
        self.assertEqual(got, [('FMI craft',), ('   Reagents', '3s'), ('   Sells', '1g 25s 50c'),
                               ('   Profit after 5% cut', '+1g 16s 23c')])
        got = [tuple(plain(v) for v in (l[1], l[2]) if v is not None)
               for l in cl(self.ev('{{id = 2589, count = 6, name = "Linen"}}'), 2770, 2).values()]
        self.assertEqual(got[2], ('   Sells (2 per craft)', '2g 51s'))
        miss = cl(self.ev('{{id = 9999, count = 1, name = "Star Ruby"}}'), 2770, 1)
        self.assertEqual([tuple(plain(v) for v in (l[1], l[2]) if v is not None) for l in miss.values()],
                         [('FMI craft',), ('   No AH price', 'Star Ruby')])

    def test_every_tooltip_text_is_in_the_locale(self):
        src = (R.ROOT / 'Tooltip.lua').read_text(encoding='utf-8')
        code = '\n'.join(l.split('--')[0] for l in src.splitlines())
        # no English words in string literals of the tooltip code (colour codes, icons and the indent aside)
        words = [s for s in re.findall(r'"([^"\n]*)"', code) if re.search(r'[a-z]{3,} [a-z]{2,}', s)]
        self.assertEqual(words, [])


if __name__ == '__main__':
    unittest.main()
