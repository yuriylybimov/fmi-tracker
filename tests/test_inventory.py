"""0.32.0: the page "Inventory": what is in the bags and where it brings the most."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_lists import Base  # noqa: E402

# id: name, quality, vendor price, bind type, class
WORLD = '''
_item = { [8153] = { "Wildvine", 2, 1000, 0, 7 }, [2592] = { "Wool Cloth", 1, 133, 0, 7 }, [7073] = { "Broken Fang", 0, 6, 0, 15 },
  [12345] = { "Example Blade", 3, 5000, 2, 2 }, [6948] = { "Hearthstone", 1, 0, 1, 15 }, [14121] = { "Lodestone Hoop", 2, 700, 2, 4 },
  [9775] = { "Rigid Belt", 2, 1100, 2, 4 }, [210] = { "Example Phial", 1, 0, 0, 0 } }
local function idOf(x) return tonumber(x) or tonumber(tostring(x):match("item:(%d+)")) end
C_Item.GetItemInfo = function(x) local v = _item[idOf(x) or 0]; if not v or v.late then return nil end
  local name = type(x) == "string" and x:match("%[(.-)%s*|A") or type(x) == "string" and x:match("%[(.-)%]") or v[1]
  return name, x, v[2], 1, 1, "c", "s", 20, "", 0, v[3], v[5], 0, v[4] end
C_Item.GetItemInfoInstant = function(x) local id = idOf(x); return id, "c", "s", "", 0, _item[id] and _item[id][5] end
C_Item.GetItemNameByID = function(id) return _item[id] and not _item[id].late and _item[id][1] end
C_Item.GetDetailedItemLevelInfo = function(link) return tonumber(link:match("lvl(%d+)")) or 20 end
function L(id, name, body) return "|cffffffff|Hitem:" .. id .. (body or "") .. "|h[" .. (name or _item[id][1]) .. "]|h|r" end
function bag(list) _slots[0] = {}; for i, s in ipairs(list) do s.link = s.link or L(s.id); _slots[0][i] = s end end
C_Container.GetContainerNumSlots = function(b) return _slots[b] and #_slots[b] or 0 end
PriceHeadAppData = { at = _t, house = "H", region = "eu", de = { [9775] = { 8500, 1 }, [14121] = { 9000, 0 } }, items = {
  [8153] = { 16400, 16000, 50, 3, nil, nil, 18.6 }, [2592] = { 130, 130, 900, 3, nil, nil, 40 }, [7073] = { 900, 900, 3, 0, nil, nil, 5 },
  [12345] = { 90000, 90000, 2, 1, nil, nil, 0.5 }, [9775] = { 4000, 4000, 3, 1 }, [210] = { 500, 500, 9, 9 } },
  vn = { ["Lodestone Hoop of the Eagle"] = { 80000, 79000, 2 }, ["Lodestone Hoop of the Bear"] = { 99000, 99000, 1 } } }
'''


class Inventory(Base):
    def open(self, bag):
        self.do(WORLD)
        self.do('bag(%s)' % bag)
        self.do('ns.Window.open("inventory"); _tabs = PriceHeadWindow')
        self.sized()
        self.well()

    def foot(self):
        return self.ev('(_tab.foot.text._text .. " / " .. _tab.foot.label._text .. " " .. _tab.foot.sum._text):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")')[0]

    def test_where_each_thing_brings_the_most(self):
        """The auction after its cut, against the vendor and disenchanting: the choice of the chat (Loot.lua)."""
        self.open('{ { id = 2592, n = 10 }, { id = 8153, n = 2 }, { id = 2592, n = 4 }, { id = 9775 }, { id = 7073, n = 3, q = 0 }, { id = 6948, bound = true }, { id = 12345 } }')
        self.assertEqual(self.shown(), [
            'Example Blade ~ Auction ~ 1 ~ 9g 00s ~ 8g 55s ~ 3+/week', 'Wildvine ~ Auction ~ 2 ~ 1g 64s ~ 3g 11s ~ 18+',
            'Rigid Belt ~ Disenchant ~ 1 ~ 85s 00c ~ 85s 00c ~ —', 'Wool Cloth ~ Vendor ~ 14 ~ 1s 33c ~ 18s 62c ~ —',
            'Broken Fang ~ Vendor ~ 3 ~ 6c ~ 18c ~ —', 'Hearthstone ~ — ~ 1 ~ — ~ — ~ —'])
        self.assertEqual(self.foot(), '6 items in your bags, 1 without a price / If you sell it all 12g 70s')

    def test_a_bound_thing_is_never_for_the_auction_and_has_a_row_of_its_own(self):
        self.open('{ { id = 12345, bound = true }, { id = 12345 } }')
        self.assertEqual(self.shown(), ['Example Blade ~ Auction ~ 1 ~ 9g 00s ~ 8g 55s ~ 3+/week', 'Example Blade bound ~ Vendor ~ 1 ~ 50s 00c ~ 50s 00c ~ —'])

    def test_a_bound_and_a_free_one_say_which_is_which(self):
        self.open('{ { id = 12345, bound = true }, { id = 12345 }, { id = 6948, bound = true } }')
        self.do('_bound = 0; for _, r in ipairs(_tab.rows) do if r:IsShown() and r.cells[1]._text:find("bound", 1, true) then _bound = _bound + 1 end end')
        self.assertEqual(self.ev('_bound'), 1)                                     # the stone has no free twin: nothing to tell

    def test_warbound_until_equipped_is_never_for_the_auction(self):
        """Retail: the game says "not bound, binds when equipped" of such a piece, and the auction house refuses it."""
        self.do('C_Item.IsItemBindToAccountUntilEquip = function(link) return link:find(":warb", 1, true) ~= nil end')
        self.do(WORLD + 'WB = L(12345, nil, ":warb")')
        self.do('bag({ { id = 12345, link = WB }, { id = 12345 } }); ns.Window.open("inventory"); _tabs = PriceHeadWindow')
        self.sized()
        self.assertEqual(self.shown(), ['Example Blade ~ Auction ~ 1 ~ 9g 00s ~ 8g 55s ~ 3+/week', 'Example Blade bound ~ Vendor ~ 1 ~ 50s 00c ~ 50s 00c ~ —'])
        self.assertEqual(self.ev('ns.Loot.best(WB, 1)')[:2], (5000, 'vendor'))          # and in the chat
        self.well()

    def test_what_the_vendor_refuses_has_no_vendor_price(self):
        self.open('{ { id = 2592, n = 2, worthless = true } }')
        self.assertEqual(self.shown(), ['Wool Cloth ~ Auction ~ 2 ~ 1s 30c ~ 2s 47c ~ 40+'])

    def test_a_quest_item_is_not_for_the_auction(self):
        self.do(WORLD + '_item[8153][5] = 12')
        self.do('bag({ { id = 8153 } }); ns.Window.open("inventory"); _tabs = PriceHeadWindow')
        self.sized()
        self.assertEqual(self.shown(), ['Wildvine ~ Vendor ~ 1 ~ 10s 00c ~ 10s 00c ~ —'])

    def test_suffixes_levels_and_ranks_are_not_mixed(self):
        rank = 'Example Phial |A:Professions-ChatIcon-Quality-Tier%d:17:15::1|a'
        self.open('{ { id = 14121, link = L(14121, "Lodestone Hoop of the Eagle", "::::::1002") }, { id = 14121, link = L(14121, "Lodestone Hoop of the Bear", "::::::1003") }, '
                  '{ id = 14121, link = L(14121, "Lodestone Hoop of the Eagle", "::::::1002") }, { id = 210, link = L(210, "%s") }, { id = 210, link = L(210, "%s") }, '
                  '{ id = 9775, link = L(9775, nil, ":lvl30") }, { id = 9775, link = L(9775, nil, ":lvl40") } }' % (rank % 1, rank % 2))
        rows = [tuple(r.split(' ~ ')[:3]) for r in self.shown()]
        self.assertEqual(rows[:2], [('Lodestone Hoop of the Eagle', 'Auction', '2'), ('Lodestone Hoop of the Bear', 'Auction', '1')])
        self.assertEqual({r[0] for r in rows if r[0].startswith('Rigid')}, {'Rigid Belt 30', 'Rigid Belt 40'})
        self.assertEqual(sorted(r[0] for r in rows if r[0].startswith('Example')), [rank % 1, rank % 2])

    def test_the_chats_settings_do_not_count_here(self):
        self.do('ns.Options.set("lootQuality", 3); ns.Options.set("lootMin", 9999999); ns.Options.set("lootAh", false); ns.Options.set("loot", false)')
        self.open('{ { id = 8153, n = 2 } }')
        self.assertEqual(self.shown(), ['Wildvine ~ Auction ~ 2 ~ 1g 64s ~ 3g 11s ~ 18+'])

    def test_the_filters_and_disenchant_only_while_something_is_for_it(self):
        self.open('{ { id = 8153, n = 2 }, { id = 9775 }, { id = 2592 } }')
        self.do('click(button("Disenchant"))')
        self.assertEqual(self.shown(), ['Rigid Belt ~ Disenchant ~ 1 ~ 85s 00c ~ 85s 00c ~ —'])
        self.assertEqual(self.foot(), '1 item / Shown here 85s')                               # not all of the bags
        self.do('bag({ { id = 8153, n = 2 }, { id = 2592 } }); fire("BAG_UPDATE_DELAYED"); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertFalse(self.ev('button("Disenchant"):IsShown()'))
        self.assertEqual(len(self.shown()), 2)                                     # the belt is gone: all of it again, not an empty list
        self.do('click(button("Vendor"))')
        self.assertEqual(self.shown(), ['Wool Cloth ~ Vendor ~ 1 ~ 1s 33c ~ 1s 33c ~ —'])

    def test_a_part_of_the_disenchant_results_says_at_least(self):
        self.open('{ { id = 14121, bound = true } }')
        self.assertEqual(self.shown(), ['Lodestone Hoop ~ Disenchant ~ 1 ~ 90s 00c+ ~ 90s 00c+ ~ —'])
        self.assertEqual(self.foot(), '1 item in your bags / If you sell it all 90s+')

    def test_a_thing_the_client_has_not_loaded_is_in_the_list_and_gets_its_price_when_it_is(self):
        self.do(WORLD + '_item[8153].late = true')
        self.do('WORLD = nil')
        self.do('bag({ { id = 8153, n = 2 } }); _asked = 0; C_Item.RequestLoadItemDataByID = function(id) if id == 8153 then _asked = _asked + 1 end end; '
                'C_Item.GetItemIconByID = function() return 1 end; C_Item.GetItemQualityByID = function() return 2 end; '
                'ns.Window.open("inventory"); _tabs = PriceHeadWindow')
        self.sized()
        self.assertEqual(self.shown(), ['Wildvine ~ — ~ 2 ~ — ~ — ~ —'])
        self.assertEqual(self.ev('_asked'), 1)                                     # asked for, though its icon is known
        self.do('_item[8153].late = nil; fire("ITEM_DATA_LOAD_RESULT", 8153, true); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertEqual(self.shown(), ['Wildvine ~ Auction ~ 2 ~ 1g 64s ~ 3g 11s ~ 18+'])
        self.well()

    def test_a_caged_pet_is_its_species_level_and_quality(self):
        self.do('ns.Prices.pet = function(A, species, level, quality) if species == 39 and level == 25 and quality == 3 then return { 70000, 69000, 1 }, {} end return nil, {} end')
        pet = '|cff0070dd|Hbattlepet:39:%d:3:1546:276:244:0000|h[Example Rabbit]|h|r'
        self.do(WORLD + 'PriceHeadAppData.pets = "x"')
        self.do('bag({ { id = 82800, link = "%s", q = 3 }, { id = 82800, link = "%s", q = 3 } }); ns.Window.open("inventory"); _tabs = PriceHeadWindow' % (pet % 25, pet % 1))
        self.sized()
        self.assertEqual(self.shown(), ['Example Rabbit 25 ~ Auction ~ 1 ~ 7g 00s ~ 6g 65s ~ —', 'Example Rabbit 1 ~ — ~ 1 ~ — ~ — ~ —'])
        self.well()

    def test_the_bags_are_read_only_while_the_page_is_seen(self):
        self.open('{ { id = 8153, n = 2 } }')
        self.do('_n = 0; local real = ns.Holdings.bagSlots; ns.Holdings.bagSlots = function(f) _n = _n + 1; return real(f) end; _tick = function() PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1) end')
        self.do('for i = 1, 5 do fire("BAG_UPDATE_DELAYED") end')
        self.assertEqual(self.ev('_n'), 0)
        self.do('_tick(); _tick()')
        self.assertEqual(self.ev('_n'), 1)
        self.do('SlashCmdList["PRICEHEAD"](""); fire("BAG_UPDATE_DELAYED")')
        self.assertEqual(self.ev('_n'), 1)

    def test_empty_bags_say_so(self):
        self.open('{}')
        self.assertEqual((self.shown(), self.ev('_tab.message._text')), ([], 'Your bags are empty'))


if __name__ == '__main__':
    unittest.main()
