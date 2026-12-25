"""0.32.0: the page "Inventory": what is in the bags and where it brings the most."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_lists import Base, R  # noqa: E402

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


class Pages(Base):
    ENCHANTER = 'PriceHeadDB.chars[ns.char()].prof = { [333] = 1 }'

    def open(self, bag, more=ENCHANTER):
        self.do(WORLD + more)
        self.do('bag(%s)' % bag)
        self.do('ns.Window.open("inventory"); _tabs = PriceHeadWindow')
        self.sized()
        self.well()

    def foot(self):
        return self.ev('(_tab.foot.text._text .. " / " .. _tab.foot.label._text .. " " .. _tab.foot.sum._text):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")')[0]


class Inventory(Pages):
    def test_where_each_thing_brings_the_most(self):
        """The auction after its cut, against the vendor and disenchanting: the choice of the chat (Loot.lua)."""
        self.open('{ { id = 2592, n = 10 }, { id = 8153, n = 2 }, { id = 2592, n = 4 }, { id = 9775 }, { id = 7073, n = 3, q = 0 }, { id = 6948, bound = true }, { id = 12345 } }')
        self.assertEqual(self.shown(), [
            'Example Blade ~ Auction ~ 1 ~ 9g 00s ~ 8g 55s ~ 3+/week', 'Wildvine ~ Auction ~ 2 ~ 1g 64s ~ 3g 11s ~ 18+',
            'Rigid Belt ~ Disenchant ~ 1 ~ 85s 00c ~ 85s 00c ~ —', 'Wool Cloth ~ Vendor ~ 14 ~ 1s 33c ~ 18s 62c ~ —',
            'Broken Fang ~ Vendor ~ 3 ~ 6c ~ 18c ~ —'])
        self.assertEqual(self.foot(), '5 items you can sell / If you sell it all 12g 70s')

    def test_what_nobody_takes_is_not_there_and_what_has_no_known_price_is(self):
        """Owner, 25 Dec 2026: a quest thing, the hearthstone and conjured water are not for sale; a tradable thing without a price may be."""
        self.do('ITEM_CONJURED = "Conjured Item"; C_TooltipInfo = { GetBagItem = function(bag, slot) return { lines = { { leftText = "x" }, { leftText = _slots[bag][slot].magic and ITEM_CONJURED or "y" } } } end }')
        self.open('{ { id = 5, bound = false }, { id = 6948, bound = true }, { id = 7 }, { id = 8, worthless = true, magic = true }, { id = 9, q = 0 }, { id = 2592 } }',
                  '_item[5] = { "Quest Head", 1, 0, 4, 12 }; _item[7] = { "Rare Reagent", 2, 0, 0, 7 }; _item[8] = { "Example Water", 1, 0, 0, 0 }; _item[9] = { "Grey Stick", 0, 0, 0, 15 }')
        self.assertEqual(self.shown(), ['Wool Cloth ~ Vendor ~ 1 ~ 1s 33c ~ 1s 33c ~ —', 'Rare Reagent ~ — ~ 1 ~ — ~ — ~ —'])
        self.assertEqual(self.foot(), '2 items you can sell, 1 without a price / If you sell it all 1s 33c')

    def test_disenchanting_is_for_a_character_with_enchanting(self):
        self.open('{ { id = 9775 } }', '')
        self.assertEqual(self.shown(), ['Rigid Belt ~ Auction ~ 1 ~ 40s 00c ~ 38s 00c ~ —'])
        self.do('PriceHeadDB.chars[ns.char()].profNames = { Enchanting = 20 }; ns.Window.open("inventory")')      # a client without skill lines
        self.assertEqual(self.shown(), ['Rigid Belt ~ Disenchant ~ 1 ~ 85s 00c ~ 85s 00c ~ —'])

    def test_a_sum_says_how_it_came(self):
        self.open('{ { id = 210, n = 10 }, { id = 2592, n = 14 }, { id = 14121, n = 1 }, { id = 7 } }',
                  self.ENCHANTER + '; _item[7] = { "Rare Reagent", 2, 0, 0, 7 }; PriceHeadAppData.items[210] = { 3519, 3519, 9, 9 }')
        self.do('''_say = {}; for _, r in ipairs(_tab.rows) do local z = r.zones[5]
          if r:IsShown() and z and z:IsShown() then z._h.OnEnter(z); _say[#_say + 1] = find(PriceHeadWindow, function(k) return k._kind == "FontString" and k:IsVisible() and (k._text or ""):find("=") end)._text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""); z._h.OnLeave(z) end end''')
        self.assertEqual(list(self.ev('_say').values()), ['10 × 35s 19c − 5% = 3g 34s', '1 × 90s+ = 90s+', '14 × 1s 33c = 18s 62c'])
        self.open('{ { id = 210, n = 200 } }', 'PriceHeadAppData.items[210] = { 12599, 12599, 9, 9 }')
        self.do('_z = _tab.rows[1].zones[5]; _z._h.OnEnter(_z)')
        said = self.ev('find(PriceHeadWindow, function(k) return k._kind == "FontString" and k:IsVisible() and (k._text or ""):find("=") end)._text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")')
        self.assertEqual(said[0] if isinstance(said, tuple) else said, '200 × 1g 25s 99c − 5% = 239g 38s')          # the copper too: else they do not make the sum
        self.do('_z._h.OnLeave(_z)')
        self.assertFalse(self.ev('find(PriceHeadWindow, function(k) return k._kind == "FontString" and k:IsVisible() and (k._text or ""):find("=") end)'))

    TIP = '''_tip = {}; GameTooltip = CreateFrame("Frame"); GameTooltip:Hide(); GameTooltip._width, GameTooltip._height = 300, 200
      GameTooltip.SetOwner = function(self, a) _owner, _tip = a, {}; self:ClearAllPoints() end
      GameTooltip.SetBagItem = function(_, b, s) _tip = { "bag", b, s } end; GameTooltip.SetHyperlink = function(_, l) _tip = { "link", l } end
      function over(i, on) local z = _tab.rows[i].zones[1]; z.GetLeft = function() return _left or 400 end; z.GetBottom = function() return _low or 500 end; z._h[on and "OnEnter" or "OnLeave"](z); return z end'''

    def test_the_games_tooltip_is_of_that_very_piece(self):
        self.open('{ { id = 2592 }, { id = 14121, link = L(14121, "Lodestone Hoop of the Eagle", "::::::1002") } }')
        self.do(self.TIP + ' over(1, true)')
        self.assertEqual(list(self.ev('_tip').values()), ['bag', 0, 2])
        self.assertTrue(self.ev('_tab.rows[1].strip:IsShown()'))                    # the row stays lit
        self.do('over(1, false)')
        self.assertFalse(self.ev('GameTooltip:IsShown()'))
        self.do('_slots[0][2] = { id = 2592 }; over(1, true)')                       # it was moved a moment ago: still the same item
        self.assertEqual(self.ev('_tip[2]'), 'item:14121::::::1002')
        self.well()

    def test_a_pets_tooltip_goes_when_an_item_takes_its_row(self):
        self.open('{ { id = 2592 } }', '')
        self.do(self.TIP + '; BattlePetTooltip = CreateFrame("Frame"); BattlePetTooltip:Hide(); BattlePetToolTip_Show = function() BattlePetTooltip:Show() end; '
                'ns.Window.tip(_tab, { link = "|Hbattlepet:39:1:3:150:12:11:0|h[Mechanical Squirrel]|h" }); _pet = BattlePetTooltip:IsShown(); ns.Window.tip(_tab, { id = 2592 })')
        self.assertEqual((self.ev('_pet'), self.ev('BattlePetTooltip:IsShown()'), self.ev('GameTooltip:IsShown()')), (True, False, True))

    def test_the_tooltip_leaves_the_numbers_of_the_row_in_sight(self):
        self.open('{ { id = 2592 } }')
        self.do(self.TIP)
        for left, low, point, to in ((400, 500, 'TOPRIGHT', 'TOPLEFT'), (200, 500, 'TOPLEFT', 'BOTTOMLEFT'), (200, 100, 'BOTTOMLEFT', 'TOPLEFT')):
            self.do('_left, _low = %d, %d; over(1, true)' % (left, low))
            self.assertEqual((self.ev('GameTooltip._points[1][1]'), self.ev('GameTooltip._points[1][3]')), (point, to))
        self.do('PriceHeadWindow:Hide(); _tab.body._h.OnHide(_tab.body)')
        self.assertFalse(self.ev('GameTooltip:IsShown()'))

    def test_a_bound_thing_goes_to_the_vendor_with_the_rest_and_says_it_is_bound(self):
        """Owner, 25 Dec 2026: no filter of its own; sold to a vendor like anything else."""
        self.open('{ { id = 12345, bound = true }, { id = 12345 }, { id = 9775, bound = true } }', '')
        self.assertEqual(self.shown(), ['Example Blade ~ Auction ~ 1 ~ 9g 00s ~ 8g 55s ~ 3+/week', 'Example Blade soulbound ~ Vendor ~ 1 ~ 50s 00c ~ 50s 00c ~ —',
                                        'Rigid Belt soulbound ~ Vendor ~ 1 ~ 11s 00c ~ 11s 00c ~ —'])
        self.assertEqual(self.foot(), '3 items you can sell / If you sell it all 9g 16s')
        self.assertIsNone(self.ev('button("Soulbound")'))
        self.do('click(button("Vendor"))')
        self.assertEqual(len(self.shown()), 2)
        self.do('click(button("All")); ' + self.ENCHANTER + '; ns.Window.open("inventory")')
        self.assertIn('Rigid Belt soulbound ~ Disenchant ~ 1 ~ 85s 00c ~ 85s 00c ~ —', self.shown())

    def test_on_retail_what_the_account_shares_is_warbound(self):
        self.do('WOW_PROJECT_ID = 1')
        self.open('{ { id = 12345, bound = true }, { id = 9775, bound = true } }', '_item[9775][4] = 8')
        self.assertEqual([r.split(' ~ ')[0] for r in self.shown()], ['Example Blade soulbound', 'Rigid Belt warbound'])

    def test_warbound_until_equipped_is_never_for_the_auction(self):
        """Retail: the game says "not bound, binds when equipped" of such a piece, and the auction house refuses it."""
        self.do('C_Item.IsItemBindToAccountUntilEquip = function(link) return link:find(":warb", 1, true) ~= nil end')
        self.do(WORLD + 'WB = L(12345, nil, ":warb")')
        self.do('bag({ { id = 12345, link = WB }, { id = 12345 } }); ns.Window.open("inventory"); _tabs = PriceHeadWindow')
        self.sized()
        self.assertEqual(self.shown(), ['Example Blade ~ Auction ~ 1 ~ 9g 00s ~ 8g 55s ~ 3+/week', 'Example Blade warbound ~ Vendor ~ 1 ~ 50s 00c ~ 50s 00c ~ —'])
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
        self.open('{ { id = 14121 } }')
        self.assertEqual(self.shown(), ['Lodestone Hoop ~ Disenchant ~ 1 ~ 90s 00c+ ~ 90s 00c+ ~ —'])
        self.assertEqual(self.foot(), '1 item you can sell / If you sell it all 90s+')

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
        self.assertEqual((self.shown(), self.ev('_tab.message._text')), ([], 'Nothing in your bags to sell'))


class Bank(Pages):
    """Bags / Bank / Warband (owner, 25 Dec 2026): each on its own; a closed bank is what it was when it was last open."""
    OPEN = '''function lay(tab, list) _slots[tab] = {}; for i, s in ipairs(list) do s.link = s.link or L(s.id); _slots[tab][i] = s end end
      C_Container.GetContainerNumSlots = function(b) return _slots[b] and 40 or 0 end
      function visit() fire("BANKFRAME_OPENED"); run_timers() end
      function leave() fire("BANKFRAME_CLOSED"); _slots[6], _slots[7], _slots[12] = nil, nil, nil end
      function look(place) ns.Window.open("inventory"); click(button(place)) end '''

    def start(self, retail=False, more=''):
        self.do('WOW_PROJECT_ID = %d' % (1 if retail else 18))
        self.do(WORLD + self.OPEN + more)
        self.do('bag({ { id = 8153, n = 2 } }); ns.Window.open("inventory"); _tabs = PriceHeadWindow')
        self.sized()

    def message(self):
        return self.ev('_tab.message._text')

    def test_a_bank_nobody_opened_is_not_an_empty_one(self):
        self.start()
        self.assertIsNone(self.ev('button("Warband") and button("Warband"):IsShown() or nil'))          # WoW Forever has none
        self.do('look("Bank")')
        self.assertEqual((self.shown(), self.message(), self.ev('_tab.foot.text._text')), ([], 'Open your bank once to see it here', ''))
        self.do('PriceHeadDB.chars[ns.char()].bank = { [2592] = 4 }; PriceHeadDB.chars[ns.char()].bankAt = _t; look("Bank")')      # an older addon saw it, by number alone
        self.assertEqual(self.message(), 'Open your bank once to see it here')
        self.do('lay(6, {}); PriceHeadDB.chars[ns.char()].bank = nil; visit(); leave(); look("Bank")')
        self.assertEqual((self.shown(), self.message(), self.foot()), ([], 'Your bank is empty', '0 items you can sell · Bank seen 1 min ago /  '))
        self.do('lay(6, { { id = 6948, bound = true } }); visit(); leave(); look("Bank")')
        self.assertEqual(self.message(), 'Nothing in your bank to sell')
        self.do('ns.Window.open(); PriceHeadWindow:Hide(); ns.Window.open("inventory")')
        self.assertEqual(self.shown(), ['Wildvine ~ Auction ~ 2 ~ 1g 64s ~ 3g 11s ~ 18+'])               # it opens with the bags
        self.well()

    def test_a_closed_bank_keeps_suffixes_levels_ranks_and_binding_and_says_when_it_was_seen(self):
        self.start()
        self.do('''lay(6, { { id = 14121, link = L(14121, "Lodestone Hoop of the Eagle", "::::::1002") }, { id = 14121, link = L(14121, "Lodestone Hoop of the Bear", "::::::1003") },
          { id = 9775, link = L(9775, nil, ":lvl30") }, { id = 2592, n = 20 } })
          lay(7, { { id = 2592, n = 5 }, { id = 9775, link = L(9775, nil, ":lvl40"), bound = true }, { id = 7073, q = 0, worthless = true } }); visit(); look("Bank")''')
        rows = ['Lodestone Hoop of the Bear ~ Auction ~ 1 ~ 9g 90s ~ 9g 40s ~ —', 'Lodestone Hoop of the Eagle ~ Auction ~ 1 ~ 8g 00s ~ 7g 60s ~ —',
                'Rigid Belt 30 ~ Auction ~ 1 ~ 40s 00c ~ 38s 00c ~ —', 'Wool Cloth ~ Vendor ~ 25 ~ 1s 33c ~ 33s 25c ~ —', 'Rigid Belt 40 soulbound ~ Vendor ~ 1 ~ 11s 00c ~ 11s 00c ~ —']
        self.assertEqual(self.shown(), rows)
        self.assertEqual(self.foot(), '5 items you can sell / If you sell it all 17g 82s')               # open: no time
        self.do('leave(); _t = _t + 2 * 3600; ns.Window.open("inventory")')
        self.assertEqual(self.shown(), rows)
        self.assertEqual(self.foot(), '5 items you can sell · Bank seen 2 h ago / If you sell it all 17g 82s')
        self.do('_t = _t + 5 * 86400; ns.Window.open("inventory")')
        self.assertIn('Bank seen 5 d', self.foot())
        self.do('look("Bags")')
        self.assertEqual(self.foot(), '1 item you can sell / If you sell it all 3g 11s')                 # never one sum
        self.well()

    def sums(self):
        self.do('_out = {}; for _, b in ipairs(kinds("Tabs", PriceHeadWindow, {})[1].buttons) do if b:IsShown() then _out[#_out + 1] = b.label._text .. " " .. (b.sum._text or "") end end')
        return list(self.ev('_out').values())

    def test_each_tab_says_what_all_of_it_brings_and_the_search_and_filter_stay(self):
        """Owner, 25 Dec 2026: the highest coin of the place's own sum, whatever is looked for; never seen is a dash, empty a 0."""
        self.start(retail=True, more=self.ENCHANTER)
        self.assertEqual(self.sums(), ['Bags 3g', 'Bank —', 'Warband —'])
        self.assertEqual([p[1] for p in self.ev('kinds("Tabs", PriceHeadWindow, {})[1]._points').values()], ['TOPLEFT', 'TOPRIGHT'])      # a row, not the height of the page
        self.do('lay(6, { { id = 2592, n = 4 } }); lay(12, {}); visit(); leave(); ns.Window.open("inventory")')
        self.assertEqual(self.sums(), ['Bags 3g', 'Bank 5s', 'Warband 0'])
        self.do('lay(6, { { id = 2592, n = 4 }, { id = 9775 } }); lay(12, { { id = 210, link = L(210) } }); _item[210][4] = 0; PriceHeadAppData.items[210] = nil; visit(); leave(); ns.Window.open("inventory")')
        self.assertEqual(self.sums(), ['Bags 3g', 'Bank 90s', 'Warband —'])                              # a thing with no known price
        self.do('click(button("Disenchant"))')                                                           # offered while any place has such
        self.assertEqual((self.shown(), self.message()), ([], 'Nothing found'))
        self.do('click(button("Bank"))')
        self.assertEqual([r.split(' ~ ')[0] for r in self.shown()], ['Rigid Belt'])
        self.assertEqual(self.sums(), ['Bags 3g', 'Bank 90s', 'Warband —'])
        self.do('ns.Window.open("gold"); ns.Window.open("inventory")')
        self.assertEqual([r.split(' ~ ')[0] for r in self.shown()], ['Rigid Belt'])                       # another page changes nothing
        self.do('PriceHeadWindow:Hide(); ns.Window.open("inventory")')
        self.assertEqual([r.split(' ~ ')[0] for r in self.shown()], ['Wildvine'])
        self.well()

    def test_prices_are_looked_up_only_after_a_change(self):
        self.start()
        self.do('lay(6, { { id = 2592, n = 4 } }); visit(); leave(); ns.Window.open("inventory"); _n = 0; local real = ns.Loot.prices; ns.Loot.prices = function(...) _n = _n + 1; return real(...) end')
        self.do('for i = 1, 5 do fire("PLAYER_MONEY"); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1) end; look("Bank"); look("Bags"); fire("ITEM_DATA_LOAD_RESULT", 777, true); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertEqual(self.ev('_n'), 0)
        self.do('PriceHeadAppData.at = PriceHeadAppData.at + 1; ns.Window.open("inventory")')
        self.assertEqual(self.ev('_n'), 2)                                                               # one thing in the bags, one in the bank
        self.do('''_t = _t + 60; C_AuctionHouse = C_AuctionHouse or {}; C_AuctionHouse.GetNumCommoditySearchResults = function() return 1 end; C_AuctionHouse.HasFullCommoditySearchResults = function() return true end
          C_AuctionHouse.GetCommoditySearchResultInfo = function() return { unitPrice = 90000, quantity = 50 } end; fire("COMMODITY_SEARCH_RESULTS_UPDATED", 8153)''')
        self.do('PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertEqual(self.shown(), ['Wildvine ~ Auction ~ 2 ~ 9g 00s ~ 17g 10s ~ 18+'])              # just seen at the auction house

    def test_a_warband_tab_bought_while_the_page_is_open(self):
        self.start(retail=True, more='''Enum.BankType = { Character = 0, Account = 2 }; _tabsOf = {}
          C_Bank = { FetchPurchasedBankTabData = function(t) return t == 0 and { { ID = 6 } } or _tabsOf end, CanViewBank = function() return true end }''')
        self.do('lay(6, {}); visit(); look("Warband")')
        self.assertEqual(self.message(), 'You have no Warband bank tabs yet')
        self.do('_tick = function() PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1) end; _tabsOf = { { ID = 12 } }; lay(12, { { id = 8153 } }); fire("BANK_TABS_CHANGED"); _tick(); run_timers(); _tick()')
        self.assertEqual(len(self.shown()), 1)

    def test_an_open_bank_is_followed_at_once(self):
        self.start()
        self.do('lay(6, { { id = 2592, n = 4 } }); visit(); look("Bank"); lay(6, { { id = 2592, n = 4 }, { id = 8153 } }); fire("BAG_UPDATE_DELAYED"); PriceHeadWindow._h.OnUpdate(PriceHeadWindow, 1.1)')
        self.assertEqual(len(self.shown()), 2)
        self.do('leave(); ns.Window.open("inventory")')                                                  # closed before the second was over: nothing is lost
        self.assertEqual(len(self.shown()), 2)

    def test_a_logout_and_a_reload_do_not_wipe_it(self):
        self.start()
        self.do('lay(6, { { id = 2592, n = 4 } }); visit(); _slots[6] = {}; fire("PLAYER_LOGOUT")')      # the slots answer, the things are gone already
        self.assertEqual(list(self.ev('PriceHeadDB.chars[ns.char()].bankItems.items').values()), ['2592|4||' + self.ev('L(2592)')])
        self.assertEqual(self.ev('PriceHeadDB.chars[ns.char()].bank[2592]'), 4)
        self.do('lay(6, { { id = 2592, n = 4 } }); visit(); lay(6, { { id = 2592, n = 2 } }); bag({ { id = 2592, n = 2 } }); fire("BAG_UPDATE_DELAYED"); _slots[6] = {}; fire("PLAYER_LOGOUT")')
        self.assertEqual(self.ev('PriceHeadDB.chars[ns.char()].bank[2592]'), 2)                          # what was taken before does not explain the rest
        self.do('leave(); fire("BANKFRAME_OPENED"); fire("BANKFRAME_CLOSED"); lay(6, {}); fire("BANKFRAME_OPENED"); fire("BANKFRAME_CLOSED")')     # no slots; slots before their things came
        self.assertEqual(self.ev('#PriceHeadDB.chars[ns.char()].bankItems.items'), 1)
        self.do('visit()')                                                                               # a second later it is empty still: so it is
        self.assertEqual(self.ev('#PriceHeadDB.chars[ns.char()].bankItems.items'), 0)

    def test_things_that_come_after_the_window_are_not_lost(self):
        """The game sends a bank tab by tab after BANKFRAME_OPENED: closed before that, it is what it was."""
        self.start()
        early = 'fire("BANKFRAME_OPENED"); fire("BAG_UPDATE_DELAYED"); leave(); run_timers()'
        for tabs in ('lay(6, {})', 'lay(6, { { id = 2592, n = 4 } }); lay(7, {})'):                      # nobody has seen it: not "empty", and not a part of it
            self.do('%s; %s; look("Bank")' % (tabs, early))
            self.assertEqual(self.message(), 'Open your bank once to see it here')
            self.assertIsNone(self.ev('PriceHeadDB.chars[ns.char()].bank'))
        self.do('lay(6, { { id = 2592, n = 4 } }); lay(7, { { id = 8153, n = 2 } }); visit(); leave()')
        for tabs in ('lay(6, {}); lay(7, {})', 'lay(6, { { id = 2592, n = 4 } }); lay(7, {})'):          # none came, one of two came
            self.do('%s; %s; look("Bank")' % (tabs, early))
            self.assertEqual(len(self.shown()), 2, tabs)
            self.assertEqual(self.ev('PriceHeadDB.chars[ns.char()].bank[8153]'), 2)
        self.do('lay(6, { { id = 2592, n = 4 } }); lay(7, {}); fire("BANKFRAME_OPENED"); bag({ { id = 8153, n = 4 } }); fire("BAG_UPDATE_DELAYED"); leave(); look("Bank")')
        self.assertEqual(len(self.shown()), 1)                                                           # taken into the bags at once: believed
        self.well()

    def test_the_bank_is_the_characters_the_warband_bank_the_accounts(self):
        self.start(retail=True)
        self.do('look("Warband")')
        self.assertEqual(self.message(), 'Open your Warband bank once to see it here')
        self.do('lay(6, { { id = 2592, n = 4 } }); lay(12, { { id = 9775, bound = true } }); visit(); leave(); UnitFullName = function() return "Bob", "Elsewhere" end; UnitName = function() return "Bob" end')
        self.lua.globals().ns = R.load_addon(self.lua)
        self.do('fire("ADDON_LOADED", "PriceHead"); fire("PLAYER_LOGIN"); PriceHeadWindow = nil; ns.Window.open("inventory"); _tabs = PriceHeadWindow')
        self.sized()
        self.do('look("Bank")')
        self.assertEqual(self.message(), 'Open your bank once to see it here')
        self.do('look("Warband")')
        self.assertEqual(self.shown(), ['Rigid Belt warbound ~ Vendor ~ 1 ~ 11s 00c ~ 11s 00c ~ —'])
        self.assertIn('Warband bank seen', self.foot())

    def test_a_bank_the_game_does_not_show_now_is_not_read(self):
        """A Warband bank opened from afar shows no bank of the character: its slots are there, with nothing in them."""
        self.start(retail=True, more='''Enum.BankType = { Character = 0, Account = 2 }; _see = { [0] = true, [2] = true }
          C_Bank = { FetchPurchasedBankTabData = function(t) return t == 0 and { { ID = 6 } } or _tabsOf or { { ID = 12 } } end, CanViewBank = function(t) return _see[t] end, FetchBankLockedReason = function() return _locked end }''')
        self.do('lay(6, { { id = 2592, n = 4 } }); lay(12, { { id = 8153, n = 3 } }); visit(); leave()')
        self.do('_see[0] = false; lay(6, {}); lay(12, { { id = 8153, n = 5 } }); visit(); look("Bank")')
        self.assertEqual([r.split(' ~ ')[:3] for r in self.shown()], [['Wool Cloth', 'Vendor', '4']])
        self.assertIn('Bank seen', self.foot())
        self.do('look("Warband")')
        self.assertEqual([r.split(' ~ ')[:3] for r in self.shown()], [['Wildvine', 'Auction', '5']])
        self.do('leave(); _see[0], _see[2] = false, false; lay(6, {}); lay(12, {}); visit(); leave(); look("Bank")')      # neither is shown
        self.assertEqual((len(self.shown()), self.ev('#PriceHeadDB.accountItems.items')), (1, 1))
        self.do('look("Warband"); _see[2] = true')
        self.do('_see[0], _locked = true, 1; lay(6, { { id = 2592 } }); lay(12, {}); visit(); ns.Window.open("inventory")')      # another character has it open
        self.assertEqual(len(self.shown()), 1)
        self.do('leave(); _locked, _tabsOf, PriceHeadDB.account, PriceHeadDB.accountItems = nil, {}, nil, nil; lay(6, {}); visit(); leave(); ns.Window.open("inventory")')
        self.assertEqual(self.message(), 'You have no Warband bank tabs yet')

    def test_a_pet_and_conjured_water_in_a_closed_bank(self):
        self.do('ns.Prices.pet = function(A, species, level, quality) if species == 39 and level == 25 and quality == 3 then return { 70000, 69000, 1 }, {} end return nil, {} end')
        self.do('ITEM_CONJURED = "Conjured Item"; C_TooltipInfo = { GetBagItem = function(b, s) return { lines = { { leftText = _slots[b][s].magic and ITEM_CONJURED or "y" } } } end }')
        self.start(more='PriceHeadAppData.pets = "x"; _item[8] = { "Example Water", 1, 0, 0, 0 }')
        self.do('lay(6, { { id = 82800, link = "|cff0070dd|Hbattlepet:39:25:3:1546:276:244:0000|h[Example Rabbit]|h|r", q = 3 }, { id = 8, worthless = true, magic = true } }); visit(); leave(); look("Bank")')
        self.assertEqual(self.shown(), ['Example Rabbit ~ Auction ~ 1 ~ 7g 00s ~ 6g 65s ~ —'])
        self.well()


if __name__ == '__main__':
    unittest.main()
