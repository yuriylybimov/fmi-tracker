"""0.30.0 (owner, 23 Dec 2026): the line "Craft cost: 11g 83s 03c" and under it "AH profit: -4g 70s 54c" (0.30.2) below the reagents of
the profession window, without the "PH" of the tooltips. The window (ProfessionsFrame) is the same on Forever and Retail."""
import unittest

from test_tooltip import R, plain

WINDOW = '''
hooksecurefunc = function(t, k, fn) if not fn then t, k, fn = _G, t, k end; if not t[k] then return end; local old = t[k]; t[k] = function(...) old(...); fn(...) end end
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
  form.UpdateDetailsStats, form.UpdateOutputItem = function() end, function() end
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
        self.run_('_said = {}; SlashCmdList.PRICEHEAD("status")')     # the tooltip keeps its line; the state names the way back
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
                  'PriceHeadDB.live = {[2770] = {4900, 3, 2000050, "here", 5000, 2000050, 3}}; pick(1)')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +44s 50c')
        tip = [plain(l[2]) for l in self.ev('PriceHead.tooltipLines(2770)').values() if plain(l[1]) == 'PH Craft cost']
        self.assertEqual(tip, ['3s (+44s 50c)'])

    # a result of three qualities, as Courtly Shoulders on 23 Dec: the game names the lowest one unless it is told the
    # reagents put in and the quality expected
    QUALITIES = '''
made, focus, noFocus, infos = 2, false, false, {}
ns.Prices.variants = function(_, _, link)
  return ({ q1 = {890000, 890000, 5}, q2 = {2140100, 2140100, 9}, q3 = {24999900, 24999900, 1} })[link], {}
end
C_TradeSkillUI.GetCraftingOperationInfo = function(id, reagents, guid, withFocus)
  asked = { id, reagents == infos, guid }
  if withFocus and noFocus then return nil end
  return { craftingQuality = made + (withFocus and 1 or 0) }
end
C_TradeSkillUI.GetRecipeOutputItemData = function(id, reagents, guid, quality)
  return { hyperlink = "q" .. ((quality or 11) - 10) }
end
WOW_PROJECT_ID = 1; PriceHeadAppData.versions = {}
_recipe = 1; open_window()
form.GetTransaction = function() return {
  CreateCraftingReagentInfoTbl = function() return infos end, GetAllocationItemGUID = function() return "guid" end,
  IsApplyingConcentration = function() return focus end,
  SetApplyConcentration = function() error("the addon never changes the craft") end } end
form.GetRecipeInfo = function() return { recipeID = _recipe, qualityIDs = { 11, 12, 13 } } end
'''

    def test_the_profit_is_of_the_quality_you_would_make(self):
        """Owner, in the game: the tooltip said +199g (the expected quality, 214g), the window +80g (the lowest one, 89g)."""
        self.run_(self.QUALITIES + 'pick(1)')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +203g 27s 95c')
        self.assertEqual(list(self.ev('asked').values()), [1, True, 'guid'])
        self.run_('focus = true; pick(1)')                            # with concentration: one quality higher
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +2374g 96s 05c')
        self.run_('noFocus = true; pick(1)')                          # not enough of it: as without it
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +203g 27s 95c')
        self.run_('C_TradeSkillUI.GetCraftingOperationInfo = function() error("x") end; pick(1)')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +84g 52s')      # the game does not say: its own answer

    def test_a_change_in_the_window_changes_the_profit_without_another_click(self):
        self.run_(self.QUALITIES + '_timers = {}; pick(1); made = 1; form:UpdateDetailsStats(); form:UpdateOutputItem()')
        self.assertEqual(self.ev('#_timers'), 1)                      # once a frame, however often the game redraws
        self.run_('_timers[1]()')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +84g 52s')
        self.run_('form:UpdateDetailsStats()')
        self.assertEqual(self.ev('#_timers'), 2)

    def test_the_cost_is_of_the_reagents_put_in(self):
        """A better quality comes from better reagents: its price never stands beside the cost of the cheapest ones."""
        self.run_(self.QUALITIES + '''
PriceHeadAppData.items[2590], PriceHeadAppData.items[50] = {1000, 1000, 5}, {20000, 20000, 5}
_recipes[1].reagentSlotSchematics = {
  { reagentType = 1, dataSlotIndex = 1, quantityRequired = 6, reagents = { { itemID = 2589 }, { itemID = 2590 } } },
  { reagentType = 0, dataSlotIndex = 2, quantityRequired = 1, reagents = { { itemID = 50 }, { itemID = 51 } } } }
pick(1)''')
        self.assertEqual(self.shown().split('\n')[0], 'Craft cost: 3s')            # nothing put in: the cheapest rank
        self.run_('infos = {{reagent = {itemID = 2590}, dataSlotIndex = 1, quantity = 4}, '
                  '{reagent = {itemID = 2589}, dataSlotIndex = 1, quantity = 2}}; pick(1)')
        self.assertEqual(self.shown().split('\n')[0], 'Craft cost: 41s')
        self.run_('infos[1].quantity = 1; pick(1)')                                # 3 more to buy: of the cheapest rank
        self.assertEqual(self.shown().split('\n')[0], 'Craft cost: 12s 50c')
        self.run_('infos = {{itemID = 50, dataSlotIndex = 2, quantity = 1}}; pick(1)')       # an optional one costs too
        self.assertEqual(self.shown().split('\n')[0], 'Craft cost: 2g 03s')
        self.run_('infos[1].itemID = 51; pick(1)')
        self.assertEqual(self.shown(), 'No AH price for #51')
        self.run_('C_Item.GetItemInfo = function() return "Spark", "", 1, 1, 1, "", "", 1, "", 0, 0, 0, 0, 1 end; pick(1)')
        self.assertEqual(self.shown().split('\n')[0], 'Craft cost: 3s')            # a Spark: bound, it is never bought

    def test_a_recipe_that_works_on_an_item_has_no_cost_of_the_optional_reagent_alone(self):
        self.run_(self.QUALITIES + 'PriceHeadAppData.items[50] = {20000, 20000, 5}; _recipes[1].reagentSlotSchematics = {'
                  '{reagentType = 2, dataSlotIndex = 2, quantityRequired = 1, reagents = {{itemID = 50}}}}; '
                  'infos = {{reagent = {itemID = 50}, dataSlotIndex = 2, quantity = 1}}; pick(1)')
        self.assertIsNone(self.shown())                               # milling: the herbs are not in the recipe's list

    def test_the_tooltip_of_a_recraft_has_no_craft_cost_as_the_window(self):
        self.run_(self.QUALITIES + '_drawn = 0; GameTooltip = {SetRecipeResultItem = function() end, '
                  'AddDoubleLine = function() _drawn = _drawn + 1 end, AddLine = function() end}; _G.GameTooltip = GameTooltip; '
                  'fire("PLAYER_LOGIN"); GameTooltip:SetRecipeResultItem(1, infos)')
        self.assertEqual(self.ev('_drawn'), 1)
        self.run_('local plain = form.GetTransaction; form.GetTransaction = function() local d = plain(); '
                  'd.IsRecraft = function() return true end; return d end; GameTooltip:SetRecipeResultItem(1, infos, "guid")')
        self.assertEqual(self.ev('_drawn'), 1)

    def test_a_better_quality_that_is_another_item_has_its_own_price(self):
        self.run_(self.QUALITIES + 'PriceHeadAppData.items[2771] = {50000, 50000, 5}; '
                  'ns.Prices.variants = function() return nil, {} end; '
                  'C_TradeSkillUI.GetRecipeOutputItemData = function(_, _, _, q) '
                  'return {hyperlink = "|Hitem:" .. (q == 12 and 2771 or 2770) .. "::::::::70|h[X]|h"} end; pick(1)')
        self.assertEqual(self.shown(), 'Craft cost: 3s\nAH profit: +4g 72s')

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
