"""PriceHead Data (Prices.lua): the public price addon's houses, the one that is the player's, and what the tooltip and /ph
make of it. The files here are written as fmi/player/price_addon.py of the app writes them."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

NOW = 2000000
GERMAN = '|cff1eff00|Hitem:14121::::::::6:1489::1:1:12718:1:28:5237:::::|h[Reif des Adlers]|h|r'
OTHER = '|cff1eff00|Hitem:14121::::::::6:1489::1:1:12690:1:28:5237:::::|h[Reif der Ausdauer]|h|r'

SHARED = ('if not PriceHead.addShared then return end\nPriceHead.addShared{ ["v"] = 1, ["edition"] = "forever", ["written"] = %d, '
          '["bonus"] = {[12688] = 1, [12690] = 2, [12718] = 3, }, ["crafts"] = {[3928] = {{2, 2770, 4}}}, ["craftsr"] = {}, ["taught"] = {} }')


def prices(edition, where, name, items, faction=None, suffixes='\n', at=NOW - 7200, region='eu'):
    side = ' faction = "%s",' % faction if faction else ''
    return ('if not (PriceHead.wants and PriceHead.wants("%s", "%s", %s)) then return end\n'
            'PriceHead.addPrices{ house = "%s",%s region = "EU", at = %d,\nitems = [=[\n%s]=],\nsuffixes = [=[\n%s]=] }'
            % (edition, region, where, name, side, at, items, suffixes))


HORDE = prices('forever', '"pvp"', 'Horde #113', '\n2589,50,,12,1,,\n2770,125,120,300,3,-4,12.5\n', 'Horde', '\n14121,2:90:90:1;3:450:400:3\n')
ALLIANCE = prices('forever', '"pvp"', 'Alliance #110', '\n2770,999,990,1,,,\n', 'Alliance')
NORMAL = prices('forever', '"pve"', 'Horde #114', '\n2770,777,770,1,,,\n', 'Horde')


@unittest.skipIf(R is None, 'lupa is not installed')
class Prices(unittest.TestCase):
    def boot(self, *files, before='', after=''):
        """The game's order: PriceHead's files, its ADDON_LOADED, PriceHead_Data's files, the login."""
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('_t = %d; _rules = { PvPRuleset = true }; Enum.GameRule = { PvPRuleset = "PvPRuleset", RPRuleset = "RPRuleset", '
                         'HardcoreRuleset = "HardcoreRuleset" }; C_GameRules = { IsGameRuleActive = function(r) return _rules[r] or false end }; '
                         '_said = {}; print = function(s) _said[#_said + 1] = tostring(s) end' % NOW)
        self.lua.execute(before)
        ns = R.load_addon(self.lua)
        g = self.g = self.lua.globals()
        g.ns = ns
        g.fire('ADDON_LOADED', 'PriceHead')
        for text in files:
            self.lua.execute(text)
        self.lua.execute(after)
        g.fire('PLAYER_LOGIN')

    def price(self, item_id, field=1):
        return self.lua.eval('((ns.appData().items or {})[%d] or {})[%d]' % (item_id, field))

    def lines(self, item_id, link=None):
        g = self.g
        g._id, g._link = item_id, link
        got = self.lua.eval('ns.Tooltip.lines(_id, _link)')
        import test_tooltip
        return [tuple(test_tooltip.plain(v) for v in line.values()) for line in got.values()]

    def ph(self):
        self.lua.execute('_said = {}; SlashCmdList["PRICEHEAD"]("status")')
        return self.lua.eval('_said[2]')

    def test_the_players_own_house_and_never_another(self):
        self.boot(SHARED % NOW, ALLIANCE, NORMAL, HORDE)
        self.assertEqual([self.price(2770, i) for i in (1, 2, 3, 4, 6, 7)], [125, 120, 300, 3, -4, 12.5])
        self.assertIsNone(self.price(770))                                       # a part of an id is no id
        self.assertEqual(self.price(2589), 50)
        self.assertIsNone(self.price(2589, 2))                                   # unknown is not 0
        self.assertEqual(self.lines(2770), [('PH Price (2 h ago)', '1s 25c'), ('PH Sells', '12+/day · 300 listed')])
        self.assertEqual(self.lines(3928)[-1], ('PH Craft cost', '2s 50c'))

    def test_the_other_faction_has_its_own_prices(self):
        self.boot(SHARED % NOW, ALLIANCE, HORDE, before='UnitFactionGroup = function() return "Alliance", "Alliance" end')
        self.assertEqual(self.price(2770), 999)

    def test_rules_the_game_tells_only_at_the_login(self):
        self.boot(SHARED % NOW, NORMAL, HORDE, before='_rules = {}')
        self.lua.execute('_rules = { PvPRuleset = true }')                     # later than the login
        self.assertEqual(self.price(2770), 125)

    def test_a_server_type_without_prices_says_so(self):
        for rules in ('{}', '{ RPRuleset = true }', '{ RPRuleset = true, PvPRuleset = true }', '{ HardcoreRuleset = true }'):
            self.boot(SHARED % NOW, HORDE, before='_rules = ' + rules)
            self.assertIsNone(self.price(2770), rules)
            self.assertEqual(self.lines(2770), [], rules)
            self.assertIn('no prices for your auction house', self.ph())

    def test_a_client_that_does_not_tell_its_rules_gets_nothing(self):
        self.boot(SHARED % NOW, HORDE, before='C_GameRules = nil')
        self.assertIsNone(self.price(2770))

    def test_another_region_gets_nothing(self):
        self.boot(SHARED % NOW, HORDE, before='_region = 1')
        self.assertIsNone(self.price(2770))
        self.assertIn('no prices for your auction house', self.ph())

    def test_a_realm_without_prices_still_has_the_recipes(self):
        """A player whose auction house is not in the download (here another region) prices a craft from what his own
        game saw of the reagents."""
        self.boot(SHARED % NOW, HORDE, before='_region = 1')
        self.assertEqual(self.lines(3928), [])                                   # nothing seen yet: no line, no zero
        self.lua.execute('PriceHeadDB.scan = { at = _t - 60, items = { [2770] = { 100, 5, _t - 60, 100 } }, gear = {}, '
                         'gearIds = {}, faction = "Horde", char = ns.char() }; fire("ADDON_LOADED", "PriceHead")')
        self.assertIn(('PH Craft cost', '2s'), self.lines(3928))
        self.assertEqual(self.lines(2770)[0][1], '1s')
        self.assertIn('open the auction house', self.ph())
        self.lua.execute('PriceHeadDB.opt.scan = false')                         # no promise of a scan that will not come
        self.assertNotIn('open the auction house', self.ph())

    RETAIL = 'WOW_PROJECT_ID = 1; GetRealmID = function() return %s end'

    def test_retail_by_the_realms_number_with_the_regions_goods(self):
        files = (SHARED.replace('"forever"', '"retail"') % NOW, prices('retail', '{512, 525}', 'Agamaggan', '\n2770,1,1,1,,,\n'),
                 prices('retail', '{625}', 'Twisting Nether', '\n2770,125,120,300,,,\n'),
                 prices('retail', 'true', 'Commodities', '\n210930,77,70,5,,,\n'))
        self.boot(*files, before=self.RETAIL % 625)
        self.assertEqual((self.price(2770), self.price(210930)), (125, 77))
        self.boot(*files, before=self.RETAIL % 9)                                # a realm without a file: no goods alone either
        self.assertEqual((self.price(2770), self.price(210930)), (None, None))

    LEVELS = 'C_Item = C_Item or {}; C_Item.GetDetailedItemLevelInfo = function(link) return _level end; _level = %d; '
    GEAR = '\n14121,0:50:50:1;639:90000:90000:2;642:450000:400000:3;3642:450000:400000:3;3639:90000:90000:2\n'

    def retail(self, level, levels=GEAR, data=''):
        text = prices('retail', '{625}', 'Twisting Nether', '\n2770,125,120,300,,,\n', suffixes=levels).replace('suffixes =', 'versions =')
        self.boot(SHARED.replace('"forever"', '"retail"') % NOW, text, before=self.LEVELS % level + self.RETAIL % 625 + ';' + data)

    def test_retail_gear_is_priced_at_its_own_item_level(self):
        self.retail(642)
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Price (2 h ago)', '45g · 3 listed'))
        plain = '|Hitem:14121::::::::80:|h[Reif]|h'                                    # without bonus ids too
        self.assertEqual(self.lines(14121, plain)[0], ('PH Price (2 h ago)', '45g · 3 listed'))

    def test_retail_gear_of_another_level_gets_the_range_not_a_price(self):
        """A drop whose level the auction does not tell (0), or a level nobody sells: the range of every lot."""
        self.retail(600)
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Any version (2 h ago)', '50c – 40g · 11 listed'))
        self.retail(0)
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Any version (2 h ago)', '50c – 40g · 11 listed'))

    def test_another_suffix_of_the_same_level_is_not_this_pieces_price(self):
        """The owner's screenshot of 22 Dec: Retail sells "of the Aurora (74)"; every suffix is its own AH product."""
        self.retail(642, levels='\n14121,642:9000:9000:5;2642:450000:400000:3;3642:80000:70000:1\n')
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Price (2 h ago)', '8g · 1 listed'))
        self.assertEqual(self.lines(14121, OTHER)[0], ('PH Price (2 h ago)', '45g · 3 listed'))
        self.retail(642, levels='\n14121,2642:450000:400000:3\n')
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Any version (2 h ago)', '40g · 3 listed'))
        self.retail(642, levels='\n14121,642:9000:9000:5\n')
        old = '|Hitem:14121::::::1799::80:|h[Reif]|h'                                  # a suffix in the link's own field
        self.assertEqual(self.lines(14121, old)[0], ('PH Any version (2 h ago)', '90s · 5 listed'))

    def test_the_levels_of_1297_are_not_read(self):
        """The review of 22 Dec: they have every suffix in one price; its Shared.lua had an empty bonus table."""
        app = 'PriceHeadAppData = { items = {}, vn = {}, at = %d, levels = "%s" }' % (NOW, '\\n14121,642:9000:9000:5\\n')
        self.boot(before=self.LEVELS % 642 + self.RETAIL % 625 + '; ' + app)
        self.assertEqual(self.lines(14121, GERMAN), [])
        public = prices('retail', '{625}', 'Twisting Nether', '\n2770,1,1,1,,,\n', suffixes='\n14121,642:9000:9000:5\n')
        self.boot(SHARED.replace('"forever"', '"retail"') % NOW, public.replace('suffixes =', 'levels ='), before=self.LEVELS % 642 + self.RETAIL % 625)
        self.assertEqual(self.lines(14121, GERMAN), [])

    def test_of_two_suffixes_the_lower_bonus_id_counts(self):
        """As item_levels.suffix_of of the app, whatever the order in the link."""
        self.retail(642, levels='\n14121,2642:450000:400000:3;3642:80000:70000:1\n')
        both = '|Hitem:14121::::::::80::::2:12718:12690:|h[Reif]|h'
        self.assertEqual(self.lines(14121, both)[0], ('PH Price (2 h ago)', '45g · 3 listed'))

    PETS = '\n1922,301:2262000:2262000:14;325:3000000:2900000:2\n'
    WINDOW = """
      _drawn = {}
      local function text() return { SetText = function(s, t) s.t = t end, Show = function(s) s.on = true end, Hide = function(s) s.on = false end,
        ClearAllPoints = function() end, SetPoint = function() end, GetStringWidth = function(s) return 8 * #(s.t or "") end } end
      _made = {}
      BattlePetTooltip = { w = 260, IsShown = function() return true end, GetWidth = function(s) return s.w end,
        SetWidth = function(s, w) s.w = w end,
        CreateFontString = function() local t = text(); _made[#_made + 1] = t; return t end,
        Name = { SetPoint = function(_, side) _side = side end },
        AddLine = function(s, t) s.textLineAnchor = text(); s.textLineAnchor.t = t; _drawn[#_drawn + 1] = t end }
      function BattlePetToolTip_Show() _drawn = {} end
      hooksecurefunc = hooksecurefunc or function() end
      local plain = hooksecurefunc
      hooksecurefunc = function(t, name, f)
        if type(t) ~= "string" then return plain(t, name, f) end
        local old = _G[t]; if not old then return end
        _G[t] = function(...) old(...); name(...) end
      end
    """

    def pets(self, data=''):
        text = prices('retail', '{625}', 'Twisting Nether', '\n2770,1,1,1,,,\n').replace('suffixes = [=[\n\n]=]', 'pets = [=[\n%s]=]' % self.PETS)
        self.boot(SHARED.replace('"forever"', '"retail"') % NOW, text, before=self.RETAIL % 625 + ';' + data)

    def pet(self, species, level, quality):
        import test_tooltip
        got = self.lua.eval('ns.Tooltip.petLines')(species, level, quality)
        return [tuple(test_tooltip.plain(v) for v in line.values()) for line in got.values()]

    def test_a_battle_pet_has_its_price(self):
        self.pets()
        self.assertEqual(self.pet(1922, 1, 3), [('PH Price (2 h ago)', '226g 20s · 14 listed')])
        self.assertEqual(self.pet(1922, 25, 3), [('PH Price (2 h ago)', '300g · 2 listed')])
        self.assertEqual(self.pet(1922, 7, 3), [('PH Any version (2 h ago)', '226g 20s – 290g · 16 listed')])
        self.assertEqual(self.pet(192, 1, 3), [('PH Not seen on the AH (2 h ago)',)])
        self.lua.execute('C_PetJournal = { GetPetInfoBySpeciesID = function() return 1, 2, 3, 4, 5, 6, true, true, false end }')
        self.assertEqual(self.pet(192, 1, 3), [])                                # a pet that cannot be sold
        self.boot(SHARED % NOW, HORDE)
        self.assertEqual(self.pet(1922, 1, 3), [])                               # no pets in the data: nothing claimed

    def test_pets_of_the_apps_data_and_the_switch(self):
        app = 'PriceHeadAppData = { items = {}, vn = {}, at = %d, pets = "%s" }' % (NOW, self.PETS.replace('\n', '\\n'))
        self.boot(before=self.RETAIL % 625 + '; ' + app)
        self.assertEqual(self.pet(1922, 1, 3)[0][1], '226g 20s · 14 listed')
        self.lua.execute('PriceHeadDB.opt = { tooltip = false }')
        self.lua.execute('fire("ADDON_LOADED", "PriceHead")')
        self.assertEqual(self.pet(1922, 1, 3), [])

    def test_the_pets_window_gets_the_line_once_per_look(self):
        self.pets(self.WINDOW)
        self.lua.execute('BattlePetToolTip_Show(1922, 1, 3); BattlePetToolTip_Show(1922, 7, 3)')
        shown = self.lua.eval('(function() local n, t = 0 for _, x in ipairs(_made) do if x.on then n = n + 1; t = x.t end end return n .. " " .. #_drawn .. " " .. t end)()')
        import test_tooltip
        self.assertEqual(test_tooltip.plain(shown), '1 1 226g 20s – 290g · 16 listed')
        self.assertGreater(self.lua.eval('BattlePetTooltip.w'), 260)
        self.assertEqual(self.lua.eval('_side'), 'LEFT')                         # else the wider window's texts overlap
        self.assertEqual(self.lua.eval('#_said'), 0)

    def test_gear_on_sale_only_without_bonus_ids_is_seen(self):
        """The review of 22 Dec: such lots are in `items`, and a piece with bonus ids said "Not seen on the AH"."""
        self.retail(642, levels='\n')
        self.lua.execute('ns.appData().items[14121] = { 26000, 25000, 2 }')
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Any version (2 h ago)', '2g 50s · 2 listed'))

    def test_an_older_apps_price_stays_over_the_bag_scan(self):
        self.boot(before=self.RETAIL % 625 + '; PriceHeadAppData = { items = { [14121] = { 900, 900, 4, 2, nil, nil, 5 } }, vn = {}, at = %d }' % NOW,
                  after='PriceHeadDB.scan = { at = %d, items = {}, gear = { [14121] = { ["Reif"] = { 700, 2, 1 } } }, '
                  'gearIds = { [14121] = true }, faction = "Horde", char = "Torak-Realm" }; fire("ADDON_LOADED", "PriceHead")' % (NOW - 7200))
        self.assertEqual(self.lines(14121, '|Hitem:14121::::::::80:|h[Reif]|h')[0], ('PH Price (1 min ago)', '9s'))

    def test_retail_gear_that_is_not_on_sale_is_not_seen(self):
        self.retail(642, levels='\n')
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Not seen on the AH (2 h ago)',))

    def test_the_apps_data_has_the_levels_too(self):
        app = 'PriceHeadAppData = { items = {}, vn = {}, bonus = {}, at = %d, versions = "%s" }' % (NOW, self.GEAR.replace('\n', '\\n'))
        self.retail(639, data=app)
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Price (1 min ago)', '9g · 2 listed'))

    def test_an_older_apps_file_does_not_call_retail_gear_unseen(self):
        self.retail(642, data='PriceHeadAppData = { items = {}, vn = {}, at = %d }' % NOW)
        self.assertEqual(self.lines(14121, GERMAN), [])

    def test_a_name_in_the_scan_is_no_price_of_a_level(self):
        """Every level of a Retail piece has one name: the scan's lowest lot of the name may be of any of them."""
        self.boot(before=self.RETAIL % 625, after='PriceHeadDB.scan = { at = %d, items = {}, gear = { [14121] = { ["Reif"] = { 700, 2, 1 } } }, '
                  'gearIds = { [14121] = true }, faction = "Horde", char = "Torak-Realm" }; fire("ADDON_LOADED", "PriceHead"); _names[%r] = "Reif"' % (NOW - 7200, GERMAN))
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Any version (2 h ago)', '7s · 2 listed'))

    SCAN = ('PriceHeadDB.scan = { at = %d, items = {}, gear = { [14121] = { ["Reif"] = { 700, 2, 1 } } }, '
            'gearIds = { [14121] = true }, faction = "Horde", char = "Torak-Realm" }; fire("ADDON_LOADED", "PriceHead")' % (NOW - 3600))
    PLAIN = '|Hitem:14121::::::::80:|h[Reif]|h'

    def test_a_newer_bag_scan_gives_retail_gear_no_price_by_name(self):
        """The third review of 22 Dec: the scan's 7s may be of any item level, the app's price is of plain lots."""
        self.retail(642, levels='\n')
        self.lua.execute(self.SCAN)
        self.assertEqual(self.lines(14121, self.PLAIN)[0], ('PH Any version (1 h ago)', '7s · 2 listed'))     # not in the file
        self.lua.execute('ns.appData().items[14121] = { 900, 900, 4 }')
        self.assertEqual(self.lines(14121, self.PLAIN)[0], ('PH Price (2 h ago)', '9s'))

    def test_shift_counts_the_plain_lots_once(self):
        self.retail(17, levels='\n14121,17:900:900:6\n')
        self.lua.execute('ns.appData().items[14121] = { 900, 900, 4 }')
        import test_tooltip
        got = self.lua.eval('ns.Tooltip.lines')(14121, GERMAN, None, None, True)
        self.assertEqual([test_tooltip.plain(l[2]) for l in got.values() if l[2]], ['9s · 6 listed'])

    def test_an_app_that_is_no_longer_run_gives_way(self):
        app = 'PriceHeadAppData = { items = { [2770] = {55, 50, 1} }, at = %d, sold = { [2770] = {70, %d} } }'
        self.boot(SHARED % NOW, HORDE, before=app % (NOW - 90 * 86400, NOW - 91 * 86400))
        self.assertEqual(self.price(2770), 125)
        self.assertIn('PriceHead Data: Horde', self.ph())
        self.assertIn('PH You sold', str(self.lines(2770)))                      # the player's own trades stay
        self.boot(before=app % (NOW - 90 * 86400, NOW))
        self.assertEqual(self.price(2770), 55)                                   # nothing newer: as before, with its age

    def test_the_other_games_file_is_named(self):
        self.boot(SHARED.replace('"forever"', '"retail"') % NOW, prices('retail', '{625}', 'Twisting Nether', '\n2770,1,1,1,,,\n'))
        self.assertIn('for the other game', self.ph())

    def test_the_apps_own_prices_come_first(self):
        self.boot(SHARED % NOW, HORDE, before='PriceHeadAppData = { items = { [2770] = {55, 50, 1} }, at = %d, house = "X", region = "EU" }' % NOW)
        self.assertEqual(self.price(2770), 55)
        self.assertIsNone(self.price(2589))

    def test_a_suffix_is_found_in_any_language(self):
        self.boot(SHARED % NOW, HORDE)
        self.assertEqual(self.lines(14121, GERMAN)[0], ('PH Price (2 h ago)', '4s 50c · 3 listed'))
        lone = HORDE.replace('2:90:90:1;', '')
        self.boot(SHARED % NOW, lone)
        self.assertEqual(self.lines(14121, OTHER)[0], ('PH Any suffix (2 h ago)', '4s · 3 listed'))

    def gone(self, minutes, shift=False, bound=None, link=None, **scan):
        """Forever: this suffix (3) is not on sale, the file has its last price; suffix 2 is on sale."""
        house = HORDE.replace(';3:450:400:3', '').replace(' }', ',\ngone = [=[\n\n14121,3:470:%d\n]=] }' % minutes)
        self.boot(SHARED % NOW, house, **scan)
        import test_tooltip
        got = self.lua.eval('ns.Tooltip.lines')(14121, link or GERMAN, bound, None, shift)
        return [tuple(test_tooltip.plain(v) for v in line.values()) for line in got.values()]

    def test_a_suffix_that_was_on_sale_within_a_day_shows_its_last_price(self):
        """Owner, 23.12: 'Arachnidian Cape of the Bear', sold out that morning, showed only the range of the others."""
        self.assertEqual(self.gone(240), [('PH Last price (6 h ago)', '4s 70c')])
        self.assertEqual(self.gone(240, shift=True), [('PH Last price (6 h ago)', '4s 70c'), ('PH Any suffix (2 h ago)', '90c · 1 listed')])
        self.assertEqual(self.gone(240, shift=True, bound=True), [('PH Last price (6 h ago)', '4s 70c')])
        self.assertEqual(self.gone(240, link=OTHER), [('PH Price (2 h ago)', '90c · 1 listed')])

    def test_the_last_price_is_measured_from_the_newest_look(self):
        """A day before the look that did not find it (the scan's, when it is newer), not before now: the file is of once a day."""
        scan = ('PriceHeadDB.scan = { at = %d, items = {}, gear = {}, gearIds = { [14121] = true }, faction = "Horde", '
                'char = "Torak-Realm" }; fire("ADDON_LOADED", "PriceHead")' % (NOW - 60))
        self.assertEqual(self.gone(1430)[0][0], 'PH Last price (25 h ago)')
        self.assertEqual(self.gone(1430, after=scan), [('PH Any suffix (2 h ago)', '90c · 1 listed')])
        self.assertEqual(self.gone(240, after=scan)[0][0], 'PH Last price (6 h ago)')

    def test_the_last_price_of_the_apps_own_data(self):
        app = ('PriceHeadAppData = { items = {}, at = %d, bonus = { [12718] = 3 }, vn = { ["Reif der Ausdauer"] = { 90, 90, 1 } }, '
               'gone = "\\n14121,3:470:240\\n" }' % (NOW - 7200))
        self.boot(before=app)
        self.assertEqual(self.lines(14121, GERMAN), [('PH Last price (6 h ago)', '4s 70c')])
        self.assertEqual(self.lua.eval('ns.Tooltip.step()'), 'last')
        self.assertIsNotNone(self.lua.eval('ns.L.tip.why.last'))

    def test_the_last_price_of_a_retail_level(self):
        """Another level's last price is not this one's; it also answers where nothing of the item is on sale."""
        for level, want in ((642, ('PH Last price (6 h ago)', '4s 70c')), (639, ('PH Not seen on the AH (2 h ago)',))):
            self.retail(level, levels='\n]=],\ngone = [=[\n\n14121,3642:470:240\n')
            self.assertEqual(self.lines(14121, GERMAN)[0], want)

    def test_old_prices_are_not_shown(self):
        self.boot(SHARED % NOW, prices('forever', '"pvp"', 'Horde #113', '\n2770,125,120,300,,,\n', 'Horde', at=NOW - 3 * 86400))
        self.assertEqual(self.lines(2770), [('PH Price (3 d ago)', '1s 25c')])
        self.assertIn('update PriceHead Data', self.ph())
        self.boot(SHARED % NOW, prices('forever', '"pvp"', 'Horde #113', '\n2770,125,120,300,,,\n', 'Horde', at=NOW - 15 * 86400))
        self.assertEqual(self.lines(2770), [])
        self.assertIn('update PriceHead Data', self.ph())

    def test_ph_says_where_the_prices_are_from_or_what_to_install(self):
        self.boot(SHARED % NOW, HORDE)
        self.assertIn('PriceHead Data: Horde #113 EU, prices 2 h ago', self.ph())
        self.assertNotIn('start the app', self.ph())
        self.boot()
        self.assertIn('install the addon PriceHead Data', self.ph())

    def test_only_what_was_asked_is_unpacked(self):
        many = '\n' + ''.join('%d,5,5,1,,,\n' % i for i in range(1, 5001))
        self.boot(SHARED % NOW, prices('forever', '"pvp"', 'Horde #113', many, 'Horde'))
        self.lua.execute('for i = 1, 100 do assert(ns.appData().items[i][1] == 5) end')
        self.assertEqual(self.lua.eval('(function() local n = 0 for _ in pairs(ns.appData().items) do n = n + 1 end return n end)()'), 100)


if __name__ == '__main__':
    unittest.main()
