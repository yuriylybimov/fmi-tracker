"""0.30.0 (owner, 23 Dec 2026): the line "Craft cost: 11g 83s 03c" and under it "AH profit: -4g 70s 54c" (0.30.2) below the reagents of
the profession window, without the "PH" of the tooltips. The window (ProfessionsFrame) is the same on Forever and Retail."""
import unittest

from test_tooltip import R, plain

WINDOW = '''
hooksecurefunc = function(t, k, fn) local old = t[k]; t[k] = function(...) old(...); fn(...) end end
_recipes = {
  [1] = { outputItemID = 2770, quantityMin = 1, reagentSlotSchematics = {
    { reagentType = 1, quantityRequired = 6, reagents = { { itemID = 2589 } } } } },
  [2] = { outputItemID = 999, quantityMin = 1, reagentSlotSchematics = {
    { reagentType = 1, quantityRequired = 2, reagents = { { itemID = 2589 } } } } },
  [3] = { outputItemID = 2770, quantityMin = 1, reagentSlotSchematics = {
    { reagentType = 1, quantityRequired = 6, reagents = { { itemID = 2589 } } },
    { reagentType = 1, quantityRequired = 5, reagents = { { itemID = 9999 } } } } },
  [4] = { outputItemID = 2770, quantityMin = 1, reagentSlotSchematics = {} },
}
C_TradeSkillUI = { GetRecipeSchematic = function(id) return _recipes[id] end }
function box(left, bottom)
  local b = CreateFrame("Frame"); b.GetLeft = function() return left end; b.GetBottom = function() return bottom end
  return b
end
function open_window()
  form = CreateFrame("Frame")
  form.Reagents, form.OptionalReagents, form.extraSlotFrames = box(100, 300), box(140, 250), {}
  form.OptionalReagents:Hide()
  form.GetRecipeInfo = function() return _recipe and { recipeID = _recipe } end
  form.Init = function() end
  ProfessionsFrame = { CraftingPage = { SchematicForm = form } }
  fire("TRADE_SKILL_SHOW")
end
function pick(id) _recipe = id; form:Init() end
function line() return ns.CraftLine.frame() end
'''


@unittest.skipIf(R is None, 'lupa is not installed')
class ProfessionWindow(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = nil')
        self.lua.globals().ns = R.load_addon(self.lua)
        self.run_('fire("ADDON_LOADED", "PriceHead"); fire("PLAYER_LOGIN"); _t = 2000000; '
                  'PriceHeadAppData = {["v"] = 1, ["house"] = "Horde #113", ["region"] = "EU", ["at"] = 2000000, '
                  '["items"] = {[2770] = {12550, 11000, 300, 3, 41.5}, [2589] = {50, 49, 12, 0}}}')
        self.run_(WINDOW)

    def run_(self, code):
        return self.lua.execute(code)

    def ev(self, code):
        return self.lua.eval(code)

    def shown(self):
        """The text of the line, None while it is hidden."""
        return plain(self.ev('line().text:GetText()')) if self.ev('line() and line():IsShown()') else None

    def test_the_line_follows_the_recipe_picked(self):
        self.run_('_recipe = 1; open_window()')                       # the recipe was already there when the window opened
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +1g 16s 23c')
        self.run_('pick(2)')
        self.assertEqual(self.shown(), 'Craft cost: 1s')              # the result has no price: no profit
        self.run_('pick(3)')
        self.assertEqual(self.shown(), 'No AH price for #9999')       # never a sum with a part missing
        self.run_('pick(4)')
        self.assertIsNone(self.shown())                               # no reagents
        self.run_('pick(1); pick(nil)')
        self.assertIsNone(self.shown())

    def test_the_profit_is_green_and_a_loss_red(self):
        self.run_('_recipe = 1; open_window()')
        self.assertIn('AH profit: |cff4fd27a+', self.ev('line().text:GetText()'))
        self.run_('PriceHeadAppData.items[2589] = {5000, 5000, 5}; pick(1)')
        self.assertIn('AH profit: |cfff07a6a-', self.ev('line().text:GetText()'))

    def test_the_letters_are_those_of_the_reagents_names(self):       # also when another addon changes the game's fonts
        self.run_('name = {GetFont = function() return "Friz.ttf", 17, "" end}; _recipe = 1; open_window(); '
                  'line().text.SetFont = function(_, ...) font = {...} end; pick(1)')
        self.assertIsNone(self.ev('font'))                            # no reagent row found: the game's usual size stays
        self.run_('form.reagentSlotPool = {EnumerateActive = function() return pairs({[{Name = name}] = true}) end}; pick(1)')
        self.assertEqual(list(self.ev('font').values()), ['Friz.ttf', 17, ''])

    def test_opening_the_window_again_does_not_add_a_second_line(self):
        self.run_('_recipe = 1; open_window(); first = line(); fire("TRADE_SKILL_SHOW")')
        self.assertTrue(self.ev('first == line()'))

    def test_a_client_without_the_window_has_no_line_and_no_error(self):
        self.run_('fire("TRADE_SKILL_SHOW")')
        self.assertIsNone(self.ev('line()'))
        self.assertIsNone(self.ev('PriceHeadDB.err'))

    def test_its_own_switch_hides_and_shows_it_at_once(self):
        self.run_('_recipe = 1; open_window(); SlashCmdList.PRICEHEAD("craft off")')
        self.assertIsNone(self.shown())
        self.run_('pick(2); pick(1)')
        self.assertIsNone(self.shown())
        self.assertEqual(len(list(self.ev('PriceHead.craftLines')(self.ev('{{id = 2589, count = 6}}'), 2770, 1).values())), 1)
        self.run_('_said = {}; SlashCmdList.PRICEHEAD("")')           # the tooltip keeps its line; /ph names the way back
        self.assertIn('/ph craft on', self.ev('table.concat(_said, " ")'))
        self.run_('SlashCmdList.PRICEHEAD("craft on"); SlashCmdList.PRICEHEAD("tooltip off")')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +1g 16s 23c')     # the tooltips have a switch of their own

    def test_new_prices_show_without_another_click(self):
        self.run_('_recipe = 1; open_window(); PriceHeadAppData.items[2589] = {100, 100, 5}; ns.CraftLine.update()')
        self.assertEqual(self.shown(), 'Craft cost: 6s\nAH profit: +1g 13s 23c')

    def test_a_recraft_has_no_line(self):                             # Retail: it takes other reagents than the craft
        self.run_('_recipe = 1; open_window(); form.GetTransaction = function() return {IsRecraft = function() return true end} end; pick(1)')
        self.assertIsNone(self.shown())

    def test_it_stands_under_the_lowest_block_and_under_auctionators(self):
        self.run_('_recipe = 1; open_window(); line().SetPoint = function(_, ...) at = {...} end; pick(1)')
        self.assertTrue(self.ev('at[2] == form.Reagents and at[4] == 0'))
        self.run_('form.OptionalReagents:Show(); pick(1)')            # still in line with the reagents
        self.assertTrue(self.ev('at[2] == form.OptionalReagents and at[4] == -40'))
        self.run_('AuctionatorCraftingInfoProfessionsFrame = box(100, 200); pick(1)')
        self.assertTrue(self.ev('at[2] == AuctionatorCraftingInfoProfessionsFrame'))
        self.run_('AuctionatorCraftingInfoProfessionsFrame:Hide(); pick(1)')
        self.assertTrue(self.ev('at[2] == form.OptionalReagents'))

    def test_what_the_app_leaves_out_of_the_cost_is_left_out_here_too(self):
        # Lumber and Sparks are gathered, never bought (owner, 20 Dec): the app's recipe has no such row, and the window
        # must give the tooltip's sum
        self.run_('PriceHeadAppData.crafts = {[2770] = {{1, 2589, 6}}}; _recipe = 3; open_window()')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +1g 16s 23c')
        self.run_('PriceHeadAppData.crafts = {[2770] = {{1, 2589, 6, 9999, 5}}}; pick(3)')
        self.assertEqual(self.shown(), 'No AH price for #9999')       # the app counts it: a price is missing
        self.run_('PriceHeadAppData.crafts = {[2770] = {{1, 2770, 6}}}; pick(3)')
        self.assertEqual(self.shown(), 'No AH price for #9999')       # another recipe of the item says nothing of this one

    def test_a_reagent_another_recipe_of_the_item_counts_is_never_left_out(self):
        self.run_('PriceHeadAppData.crafts = {[2770] = {{1, 2589, 6}, {1, 2589, 6, 9999, 5}}}; _recipe = 3; open_window()')
        self.assertEqual(self.shown(), 'No AH price for #9999')
        self.run_('PriceHeadAppData.crafts = {[2770] = {{1, 2589, 6}}}; '
                  'PriceHeadAppData.craftsr = {[2770] = {{1, {2589, 6}, {9998, 5, 9999, 5}}}}; pick(3)')
        self.assertEqual(self.shown(), 'No AH price for #9999')

    def test_the_profit_uses_the_price_you_just_searched_like_the_tooltip(self):
        self.run_('_recipe = 1; open_window(); ns.Scan.isHere = function() return true end; '
                  'PriceHeadAppData.crafts = {[2770] = {{1, 2589, 6}}}; _t = 2000100; '
                  'PriceHeadDB.live = {[2770] = {5000, 3, 2000050, "here"}}; pick(1)')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +44s 50c')
        tip = [plain(l[2]) for l in self.ev('PriceHead.tooltipLines(2770)').values() if plain(l[1]) == 'PH Craft cost']
        self.assertEqual(tip, ['3s (+44s 50c)'])

    def test_one_craft_of_several_is_the_whole_craft(self):           # the window lists the reagents of one craft
        self.run_('_recipes[1].quantityMin = 5; _recipe = 1; open_window()')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +5g 93s 13c')

    def test_an_error_leaves_no_sum_of_the_recipe_before(self):
        self.run_('_recipe = 1; open_window(); C_TradeSkillUI.GetRecipeSchematic = function() error("x") end; pick(2)')
        self.assertIsNone(self.shown())

    def test_retail_gear_has_a_profit_only_at_its_own_version(self):
        self.run_('WOW_PROJECT_ID = 1; PriceHeadAppData.versions = {}; '
                  'ns.Prices.variants = function(_, _, link) if link == "mine" then return {20000, 19000, 2}, {} end '
                  'return nil, {{90000, 90000, 1}} end; _recipe = 1; open_window()')
        self.assertEqual(self.shown(), 'Craft cost: 3s')
        self.run_('C_TradeSkillUI.GetRecipeOutputItemData = function() return {hyperlink = "mine"} end; pick(1)')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +1g 87s')
        self.run_('ns.Prices.variants = function() return nil, {} end; C_TradeSkillUI.GetRecipeOutputItemData = function() '
                  'return {hyperlink = "|Hitem:2770::::::::70::::1:99999|h[X]|h"} end; pick(1)')
        self.assertEqual(self.shown(), 'Craft cost: 3s')              # its own version is not on sale: no plain item's price


if __name__ == '__main__':
    unittest.main()
