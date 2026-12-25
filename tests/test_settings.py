"""0.32.0: the page "Settings": every control is one setting and works at once, and the sample beside them says what the chat
and the tooltip really will."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

FIND = """
function find(w, test) for _, k in ipairs(w._kids or {}) do if test(k) then return k end; local f = find(k, test); if f then return f end end end
function named(kind, text) return find(PriceHeadWindow, function(k) return rawget(k, "kitKind") == kind and k.label._text == text end) end
function button(text) return find(PriceHeadWindow, function(k) return k._kind == "Button" and type(rawget(k, "label")) == "table" and k.label._text == text end) end
function kinds(kind, w, out) for _, k in ipairs((w or PriceHeadWindow)._kids or {}) do if rawget(k, "kitKind") == kind then out[#out + 1] = k end; kinds(kind, k, out) end return out end
function sample(i) local out = {}; for _, r in ipairs(kinds("Sample", nil, {})[i].rows) do if r.left:IsShown() then out[#out + 1] = (r.left._text .. "  " .. (r.right._text or "")):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "") end end return table.concat(out, "\\n") end
"""


@unittest.skipIf(R is None, 'lupa is not installed')
class Settings(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.do = self.lua.execute
        self.ev = self.lua.eval
        self.do(R.PRELUDE + FIND)
        self.do('PriceHeadDB = nil')
        self.lua.globals().ns = R.load_addon(self.lua)
        self.do('fire("ADDON_LOADED", "PriceHead"); fire("PLAYER_LOGIN"); _said = {}; PriceHeadDB.chars[ns.char()].prof = { [333] = 1 }')

    def open(self, de=True):
        self.do('PriceHeadAppData = { at = ns.now(), house = "H", region = "eu", items = { [1] = { 1 } }, de = { %s } }' % ('[1] = { 5, 1 }' if de else ''))
        self.do('ns.Window.open("settings")')
        self.well()

    def well(self):
        self.assertEqual(self.ev('#_said'), 0, self.ev('_said[1]'))
        self.assertIsNone(self.ev('PriceHeadDB.err'))

    def chat(self):
        return self.ev('sample(1)').split('\n')

    def tip(self):
        return self.ev('sample(2)')

    def test_what_the_sample_says_at_first_is_the_mock_up(self):
        self.open()
        self.assertEqual([line.strip() for line in self.chat()], [
            'You receive loot: [Wildvine]x2 · 3g 28s auction', 'You receive loot: [Runed Copper Belt] · x1 85s disenchant',
            'You receive loot: [Wool Cloth]x2 · 66c vendor', 'You receive loot: [Cracked Bill]x3'])

    def test_each_check_is_its_own_setting_and_changes_the_sample_at_once(self):
        self.open()
        for label, key, which, gone in (('Auction price, before the 5% cut', 'lootAh', 1, '3g 28s auction'), ('Vendor price', 'lootVendor', 1, 'vendor'),
                                        ('Sales a day and how many are listed', 'tipSells', 2, 'PH Sells'), ('Craft cost', 'tipCraft', 2, 'PH Craft cost'),
                                        ('Your last trade', 'tipTrade', 2, 'PH You sold')):
            with self.subTest(label):
                self.assertIn(gone, self.ev('sample(%d)' % which))
                self.do('click(named("Check", "%s"))' % label)
                self.assertIs(self.ev('ns.Options.get("%s")' % key), False)
                self.assertNotIn(gone, self.ev('sample(%d)' % which))
                self.do('click(named("Check", "%s"))' % label)
                self.assertIs(self.ev('ns.Options.get("%s")' % key), True)
        # the two lines named "Disenchant value": the chat's comes first
        self.do('_de = {}; for _, c in ipairs(kinds("Check", nil, {})) do if c.label._text == "Disenchant value" then _de[#_de + 1] = c end end; click(_de[1])')
        self.assertEqual((self.ev('ns.Options.get("lootDe")'), self.ev('ns.Options.get("tipDe")')), (False, True))
        self.assertIn('[Runed Copper Belt] · x1 40s auction', self.chat()[1])
        self.do('click(_de[2])')
        self.assertNotIn('Disenchant', self.tip())
        self.do('click(named("Check", "Say in chat when it is done"))')
        self.assertIs(self.ev('ns.Options.get("scanmsg")'), False)
        self.well()

    def test_a_group_that_is_off_is_dim_and_still_and_keeps_its_choices(self):
        self.open()
        self.do('click(named("Check", "Vendor price")); _s = kinds("Switch", nil, {}); click(_s[1])')
        self.assertIs(self.ev('ns.Options.get("loot")'), False)
        self.assertNotIn('·', self.ev('sample(1)'))
        self.assertEqual(self.ev('named("Check", "Vendor price")._parent:GetAlpha()'), 0.4)
        for control in ('named("Check", "Vendor price")', 'button("Rare+")', 'kinds("Number", nil, {})[1]', 'kinds("Number", nil, {})[1].box'):
            self.assertIs(self.ev(control + ':IsEnabled()'), False, control)
        self.do('click(_s[1])')
        self.assertEqual((self.ev('ns.Options.get("lootVendor")'), self.ev('named("Check", "Vendor price")._parent:GetAlpha()')), (False, 1))
        self.assertIs(self.ev('named("Check", "Vendor price"):IsEnabled()'), True)
        for i, key in ((2, 'tooltip'), (3, 'craft'), (4, 'scan')):
            self.do('click(_s[%d])' % i)
            self.assertIs(self.ev('ns.Options.get("%s")' % key), False)
        self.assertNotIn('PH', self.tip())
        self.assertIn('Waist  Mail', self.tip())

    def test_the_tooltip_is_the_games_own_once_the_client_has_the_item(self):
        self.do("""_asked = {}; C_Item.RequestLoadItemDataByID = function(id) _asked[id] = true end; _there = false
          C_Item.IsItemDataCachedByID = function() return _there end; SELL_PRICE = "Sell Price"
          C_Item.GetItemNameByID = function(id) return _there and "Game name " .. id or nil end
          C_TooltipInfo = { GetItemByID = function(id) return { lines = { { leftText = "Belt " .. id, leftColor = { r = 0, g = 1, b = 0 } },
            { leftText = "Waist", rightText = "Mail" }, { leftText = "80 Armor" }, { leftText = " ", price = 198 } } } end }""")
        self.open()
        self.assertTrue(self.ev('_asked[2857]'))
        self.assertIn('Runed Copper Belt', self.tip())
        self.do('_there = true; fire("ITEM_DATA_LOAD_RESULT", 2857, true); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        lines = [line.strip() for line in self.tip().split('\n')]
        self.assertEqual(lines[:3], ['Belt 2857', 'Waist  Mail', '80 Armor'])
        self.assertTrue(lines[3].startswith('Sell Price: 1'))
        self.assertTrue(lines[4].startswith('PH Price'))
        self.assertIn('[Game name 8153]', self.chat()[0])
        self.do('C_TooltipInfo.GetItemByID = function() error("not today") end; ns.Options.set("tipSells", false)')
        self.assertIn('PH Price', self.tip())                                       # the sample stays whatever the game answers
        self.well()

    def test_the_quality(self):
        self.open()
        self.do('click(button("All"))')
        self.assertEqual(self.ev('ns.Options.get("lootQuality")'), 0)
        self.assertIn('84c vendor', self.chat()[3])
        self.do('click(button("Uncommon+"))')
        self.assertNotIn('·', self.chat()[2])
        self.assertIn('·', self.chat()[1])

    def test_the_least_sum_is_typed_in_gold_and_silver(self):
        self.open()
        self.do('_n = kinds("Number", nil, {}); for i, n in ipairs(_n) do if n.letter._text == "g" then _g = n else _s = n end end')
        self.do('type_in(_g.box, "1")')
        self.assertEqual(self.ev('ns.Options.get("lootMin")'), 10000)
        self.assertEqual([('·' in line) for line in self.chat()], [True, False, False, False])
        self.do('type_in(_g.box, ""); type_in(_s.box, "250")')
        self.assertEqual((self.ev('ns.Options.get("lootMin")'), self.ev('_s.box:GetText()')), (25000, '250'))      # not under the hand
        self.do('ns.Options.set("scanmsg", false)')                                                                # nor by a refresh
        self.assertEqual(self.ev('_s.box:GetText()'), '250')
        self.do('_s.box._over = false; _s.box._h.OnEvent(_s.box, "GLOBAL_MOUSE_DOWN")')                            # a click elsewhere
        self.assertEqual((self.ev('_g.box:GetText()'), self.ev('_s.box:GetText()'), self.ev('ns.Options.get("lootMin")')), ('2', '50', 25000))
        self.assertIsNone(self.ev('_focused'))
        self.do('type_in(_g.box, "9999"); type_in(_s.box, "9999"); _s.box:ClearFocus()')                           # four digits hold no more
        self.assertEqual((self.ev('_g.box:GetText()'), self.ev('_s.box:GetText()')), ('9999', '99'))
        self.well()

    def test_reset_brings_everything_back(self):
        self.open()
        before = self.ev('sample(1) .. sample(2)')
        self.do('for _, s in ipairs(kinds("Switch", nil, {})) do click(s) end; ns.Options.set("lootMin", 12345); ns.Options.set("lootQuality", 3); '
                'ns.Options.set("tipCraft", false); PriceHeadDB.opt.autosync = true; click(button("Reset to defaults"))')
        self.assertEqual(self.ev('sample(1) .. sample(2)'), before)
        self.assertEqual(self.ev('kinds("Number", nil, {})[1].box:GetText()'), '0')
        self.assertIs(self.ev('PriceHeadDB.opt.autosync'), True)                       # not a setting of this page

    def test_without_enchanting_the_chat_offers_no_disenchanting_the_tooltip_still_does(self):
        self.do('PriceHeadDB.chars[ns.char()].prof = { [171] = 5 }')
        self.open()
        self.do('_shown = 0; for _, c in ipairs(kinds("Check", nil, {})) do if c.label._text == "Disenchant value" and c:IsShown() then _shown = _shown + 1 end end')
        self.assertEqual(self.ev('_shown'), 1)
        self.assertIn('40s auction', self.chat()[1])
        self.assertIn('Disenchant', self.tip())

    def test_without_disenchant_data_nothing_promises_it(self):
        self.open(de=False)
        self.do('_shown = 0; for _, c in ipairs(kinds("Check", nil, {})) do if c.label._text == "Disenchant value" and c:IsShown() then _shown = _shown + 1 end end')
        self.assertEqual(self.ev('_shown'), 0)
        self.assertNotIn('isenchant', self.ev('sample(1) .. sample(2)'))
        self.assertIn('[Runed Copper Belt] · x1 40s auction', self.chat()[1])

    def test_a_command_in_the_chat_changes_the_open_page(self):
        self.open()
        self.do('SlashCmdList["PRICEHEAD"]("loot off")')
        self.assertNotIn('·', self.ev('sample(1)'))

    def test_the_sample_of_the_tooltip_is_what_the_tooltip_says(self):
        """Its lines are written apart (there is no belt): a word changed in one place only fails here."""
        self.open()
        self.do("""C_Item.GetItemInfo = function() return "Rigid Belt", "l", 2, 1, 1, "c", "s", 1, "", 0, 0, 4, 0, 0 end
          PriceHeadAppData = { at = ns.now() - 720, house = "H", region = "eu", de = { [7] = { 8500, 1 } }, sold = { [7] = { 3800, ns.now() - 2 * 86400 } },
            items = { [7] = { 4000, 4000, 38, nil, nil, nil, 12 }, [8] = { 3100, 3100, 1 } }, crafts = { [7] = { { 1, 8, 1 } } } }
          function flat(list) local out = {}; for i, l in ipairs(list) do out[i] = l[1] .. "=" .. tostring(l[2]) end return table.concat(out, "\\n") end""")
        self.assertEqual(self.ev('flat(ns.Tooltip.sample())'), self.ev('flat(ns.Tooltip.lines(7, nil, false))'))


if __name__ == '__main__':
    unittest.main()
