"""0.32.0: the settings (Options.lua): one table of defaults, what the player changed in PriceHeadDB.opt."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None


@unittest.skipIf(R is None, 'lupa is not installed')
class Options(unittest.TestCase):
    def boot(self, saved='nil'):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = ' + saved)
        self.lua.globals().ns = R.load_addon(self.lua)
        self.lua.globals().fire('ADDON_LOADED', 'PriceHead')
        self.lua.globals().fire('PLAYER_LOGIN')

    def ev(self, code):
        return self.lua.eval(code)

    def test_a_new_player_has_everything_on_and_nothing_written(self):
        self.boot()
        for key in ('loot', 'lootAh', 'lootVendor', 'lootDe', 'tooltip', 'tipSells', 'tipCraft', 'tipDe', 'tipTrade',
                    'craft', 'scan', 'scanmsg'):
            self.assertIs(self.ev(f'ns.Options.get("{key}")'), True, key)
            self.assertIsNone(self.ev(f'PriceHeadDB.opt.{key}'), key)
        self.assertEqual((self.ev('ns.Options.get("lootQuality")'), self.ev('ns.Options.get("lootMin")')), (1, 0))

    def test_the_old_scan_switch_becomes_a_switch_like_the_others(self):
        self.boot('{ opt = { scan = "off" } }')
        self.assertIs(self.ev('PriceHeadDB.opt.scan'), False)
        self.assertIs(self.ev('ns.Options.get("scan")'), False)
        self.boot('{ opt = { scan = "on", tooltip = false } }')
        self.assertIs(self.ev('ns.Options.get("scan")'), True)
        self.assertIs(self.ev('ns.Options.get("tooltip")'), False)

    def test_a_damaged_value_counts_as_the_default(self):
        self.boot('{ opt = { lootMin = "x", loot = 3 } }')
        self.assertEqual(self.ev('ns.Options.get("lootMin")'), 0)
        self.assertIs(self.ev('ns.Options.get("loot")'), True)

    def test_an_unknown_key_or_a_wrong_type_is_an_error_not_a_silent_setting(self):
        self.boot()
        for code in ('ns.Options.get("lot")', 'ns.Options.set("lot", true)', 'ns.Options.set("loot", "off")'):
            self.assertIs(self.ev('(pcall(function() return %s end))' % code), False, code)

    def test_reset_brings_the_defaults_back_and_leaves_the_saving_alone(self):
        self.boot('{ opt = { m0144 = true, save = "button", autosync = true, pos = { x = 1 } } }')
        self.lua.execute('_n = 0; ns.Options.onChange(function() _n = _n + 1 end)')
        self.lua.execute('ns.Options.set("loot", false); ns.Options.set("lootMin", 5000); ns.Options.set("scan", false)')
        self.assertEqual(self.ev('_n'), 3)
        self.lua.execute('ns.Options.reset()')
        self.assertEqual(self.ev('_n'), 4)
        self.assertIs(self.ev('ns.Options.get("loot") and ns.Options.get("scan")'), True)
        self.assertEqual(self.ev('ns.Options.get("lootMin")'), 0)
        self.assertEqual(self.ev('PriceHeadDB.opt.save'), 'button')
        self.assertIs(self.ev('PriceHeadDB.opt.autosync'), True)
        self.assertEqual(self.ev('PriceHeadDB.opt.pos.x'), 1)

    def test_the_commands_and_the_settings_are_the_same_switches(self):
        self.boot()
        for word, key in (('tooltip', 'tooltip'), ('craft', 'craft'), ('scan', 'scan'), ('scanmsg', 'scanmsg'), ('loot', 'loot')):
            self.lua.execute(f'SlashCmdList["PRICEHEAD"]("{word} off")')
            self.assertIs(self.ev(f'ns.Options.get("{key}")'), False, word)
            self.lua.execute('_said = {}; SlashCmdList["PRICEHEAD"]("status")')
            self.assertIn(f'/ph {word} on', self.ev('table.concat(_said, "\\n")'))
            self.lua.execute(f'SlashCmdList["PRICEHEAD"]("{word} on")')
            self.assertIs(self.ev(f'ns.Options.get("{key}")'), True, word)


@unittest.skipIf(R is None, 'lupa is not installed')
class TooltipParts(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = nil')
        self.lua.globals().ns = R.load_addon(self.lua)
        self.lua.globals().fire('ADDON_LOADED', 'PriceHead')
        self.lua.globals().fire('PLAYER_LOGIN')
        self.lua.execute('_t = 2000000; PriceHeadAppData = { at = _t, house = "Horde #113", region = "EU", '
                         'items = { [2770] = {12550, 11000, 300, 3, 41.5, 0, 30}, [2589] = {50, 49, 12, 0} }, '
                         'crafts = { [2770] = { { 1, 2589, 2 } } }, de = { [2770] = { 20000, 1 } }, '
                         'sold = { [2770] = { 11900, _t - 7200 } } }')

    def labels(self):
        return [l[1].split(' (')[0] for l in self.lua.eval('PriceHead.tooltipLines')(2770).values()]

    ALL = ['PH Price', 'PH Sells', 'PH Craft cost', 'PH Expected Disenchant Value', 'PH You sold']

    def test_each_part_switched_off_takes_only_its_own_line(self):
        self.assertEqual(self.labels(), self.ALL)
        for key, line in (('tipSells', 'PH Sells'), ('tipCraft', 'PH Craft cost'),
                          ('tipDe', 'PH Expected Disenchant Value'), ('tipTrade', 'PH You sold')):
            self.lua.execute(f'ns.Options.set("{key}", false)')
            self.assertEqual(self.labels(), [x for x in self.ALL if x != line], key)
            self.lua.execute(f'ns.Options.set("{key}", true)')

    def test_the_craft_cost_over_a_recipe_goes_with_its_part(self):
        lines = 'PriceHead.craftLines({ { id = 2589, count = 2 } }, 2770, 1)'
        self.assertEqual(self.lua.eval('#' + lines), 1)
        self.lua.execute('ns.Options.set("tipCraft", false)')
        self.assertEqual(self.lua.eval('#' + lines), 0)


if __name__ == '__main__':
    unittest.main()
