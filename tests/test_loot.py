"""0.32.0: the price of what you loot, at the end of the game's own chat line (Loot.lua)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

# id: name, quality, vendor price, bind type, class
ITEMS = {
    8153: ('Wildvine', 1, 1000, 0, 7), 2592: ('Wool Cloth', 1, 133, 0, 7), 7073: ('Broken Fang', 0, 6, 0, 15),
    12345: ('Bound Blade', 3, 5000, 1, 2), 5555: ('Quest Head', 1, 0, 4, 12), 14121: ('Lodestone Hoop', 2, 700, 2, 4),
    777: ('No Price', 1, 0, 0, 7),
}


def link(item_id, name=None, body=''):
    return '|cffffffff|Hitem:%d%s|h[%s]|h|r' % (item_id, body, name or ITEMS[item_id][0])


EAGLE = link(14121, 'Lodestone Hoop of the Eagle', '::::::1002:::::')


@unittest.skipIf(R is None, 'lupa is not installed')
class LootPrice(unittest.TestCase):
    TEXTS = '''
      LOOT_ITEM_SELF = "You receive loot: %s."
      LOOT_ITEM_SELF_MULTIPLE = "You receive loot: %sx%d."
      LOOT_ITEM_BONUS_ROLL_SELF = "You receive bonus loot: %s."
      LOOT_ITEM_BONUS_ROLL_SELF_MULTIPLE = "You receive bonus loot: %sx%d."
      LOOT_ITEM_PUSHED_SELF = "You receive item: %s."
      LOOT_ITEM_PUSHED_SELF_MULTIPLE = "You receive item: %sx%d."
      LOOT_ITEM_PUSHED = "%s receives item: %s."
      LOOT_ITEM_CREATED_SELF = "You create: %s."
    '''

    def setUp(self):
        self.boot(self.TEXTS)

    def boot(self, texts):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute(texts)
        rows = ', '.join('[%d] = { %r, %d, %d, %d, %d }' % (i, *v) for i, v in ITEMS.items())
        # the game's own filter list, as ChatFrameUtil runs it: the first value drops the line, the others replace it
        self.lua.execute('_item = { ' + rows + ''' }
          PriceHeadDB = nil
          _filters = {}
          ChatFrameUtil = { AddMessageEventFilter = function(event, fn) _filters[#_filters + 1] = { event, fn } end }
          C_Item.GetItemInfo = function(x)
            local id = tonumber(x) or tonumber(tostring(x):match("item:(%d+)"))
            local v = _item[id]
            if not v then return nil end
            local name = type(x) == "string" and x:match("%[(.-)%]") or v[1]
            return name, x, v[2], 1, 1, "c", "s", 20, "", 0, v[3], v[5], 0, v[4]
          end
          C_Item.GetItemInfoInstant = function(x)
            local id = tonumber(x) or tonumber(tostring(x):match("item:(%d+)"))
            return id, "c", "s", "", 0, _item[id] and _item[id][5]
          end
          C_Item.GetItemNameByID = function(id) return _item[id] and _item[id][1] end
        ''')
        self.lua.globals().ns = R.load_addon(self.lua)
        self.lua.globals().fire('ADDON_LOADED', 'PriceHead')
        self.lua.globals().fire('PLAYER_LOGIN')
        self.lua.execute('_t = 2000000; PriceHeadAppData = { at = _t, house = "Horde #113", region = "EU", items = { '
                         '[8153] = {16400, 16000, 50, 3}, [2592] = {130, 130, 900, 3}, [7073] = {900, 900, 3, 0}, '
                         '[12345] = {90000, 90000, 2, 1}, [5555] = {100, 100, 1, 0} }, '
                         'vn = { ["Lodestone Hoop of the Eagle"] = {8000, 7900, 2}, ["Lodestone Hoop of the Bear"] = {99000, 99000, 1} } }')

    def say(self, msg):
        """What the chat shows of a loot line, through the filter the addon gave the game."""
        self.assertEqual(self.lua.eval('#_filters'), 1)
        self.assertEqual(self.lua.eval('_filters[1][1]'), 'CHAT_MSG_LOOT')
        self.lua.globals()._msg = msg
        out = self.lua.eval('(function() local drop, text = _filters[1][2](nil, "CHAT_MSG_LOOT", _msg, "", "", "", "me") '
                            'assert(not drop); return text or _msg end)()')
        self.assertIsNone(self.lua.eval('PriceHeadDB.err'))
        return out

    def loot(self, what, n=None):
        return 'You receive loot: %s%s.' % (what, 'x%d' % n if n else '')

    def assertPriced(self, msg, tail):
        if tail:
            money, source = tail.rsplit(' ', 1)
            one = '' if '|h|rx' in msg or 'Stück' in msg else ' x1'             # the game writes a number only from two on
            tail = ' |cff949494·%s|r |cffeda94b%s|r |cff949494%s|r' % (one, money, source)
        self.assertEqual(self.say(msg), msg + (tail or ''))

    def opt(self, key, value):
        self.lua.execute('ns.Options.set("%s", %s)' % (key, value))

    def test_the_line_of_the_game_stays_and_the_total_follows_it(self):
        self.assertPriced(self.loot(link(8153), 2), '3g 28s auction')
        self.assertPriced(self.loot(link(8153)), '1g 64s auction')
        self.assertPriced('You receive bonus loot: %sx2.' % link(8153), '3g 28s auction')

    def test_one_piece_is_said_and_a_number_of_the_game_is_not_repeated(self):
        for kind in ('loot', 'bonus loot', 'item'):
            line = 'You receive %s: %s' % (kind, link(8153))
            self.assertIn('·%s|r |cffeda94b1g 64s' % ' x1', self.say(line + '.'))
            self.assertNotIn('x1', self.say(line + 'x2.'))

    def test_the_other_values_of_the_line_reach_the_chat_unchanged(self):
        self.lua.globals()._msg = self.loot(link(8153))
        got = self.lua.eval('(function() local r = { _filters[1][2](nil, "CHAT_MSG_LOOT", _msg, "", nil, 7, nil, "guid", nil) } '
                            'return tostring(r[1]) .. tostring(r[3]) .. tostring(r[4]) .. tostring(r[5]) .. tostring(r[7]) end)()')
        self.assertEqual(got, 'falsenil7guid')

    def test_the_vendor_wins_when_the_auction_gives_less_after_the_cut(self):
        self.assertPriced(self.loot(link(2592), 2), '2s 66c vendor')       # 130 after the cut is 123.5, the vendor pays 133
        self.opt('lootVendor', 'false')
        self.assertPriced(self.loot(link(2592), 2), '2s 60c auction')

    def test_a_bound_or_quest_item_has_no_auction_price(self):
        self.assertPriced(self.loot(link(12345)), '50s vendor')
        self.assertPriced(self.loot(link(5555)), None)

    def test_a_suffix_has_its_own_price_and_never_that_of_the_others(self):
        self.assertPriced(self.loot(EAGLE), '80s auction')
        self.assertPriced(self.loot(link(14121, 'Lodestone Hoop of the Owl', '::::::1003:::::')), '7s vendor')

    def test_disenchanting_counts_only_with_its_data(self):
        self.lua.execute('PriceHeadAppData.de = { [14121] = { 9000, 1 }, [12345] = { 9000, 0 } }')
        self.assertPriced(self.loot(EAGLE), '80s auction')                 # a character who cannot disenchant is not told to
        self.lua.execute('PriceHeadDB.chars[ns.char()].prof = { [333] = 1 }')
        self.assertPriced(self.loot(EAGLE), '90s disenchant')
        self.assertPriced(self.loot(link(12345)), '90s+ disenchant')       # only part of the results is known
        self.opt('lootDe', 'false')
        self.assertPriced(self.loot(EAGLE), '80s auction')

    def test_quality_and_the_least_worth_leave_the_line_alone(self):
        self.assertPriced(self.loot(link(7073)), None)
        self.opt('lootQuality', '0')
        self.assertPriced(self.loot(link(7073), 3), '18c vendor')          # grey: the vendor's, never the auction's
        self.opt('lootMin', '32800')
        self.assertPriced(self.loot(link(8153), 2), '3g 28s auction')
        self.opt('lootMin', '32801')
        self.assertPriced(self.loot(link(8153), 2), None)

    def test_lines_that_are_not_your_loot_stay_as_they_were(self):
        for msg in ('Bob receives loot: %s.' % link(8153), 'Bob receives item: %s.' % link(8153),
                    'You create: %s.' % link(8153), 'You create: %sx2.' % link(8153),
                    self.loot(link(777)), self.loot(link(424242, 'Not loaded')), 'You receive loot: nothing.',
                    self.loot('|cffffffff|Hbattlepet:1:25:3:1:1:1:0|h[Cat]|h|r')):
            self.assertPriced(msg, None)

    def item(self, what, n=None):
        return self.loot(what, n).replace('loot', 'item')

    def test_a_box_and_a_quest_reward_are_priced_like_loot(self):
        """They come as "You receive item" with none of the windows below open."""
        for _ in range(3):                                                  # equal things, a line each
            self.assertPriced(self.item(link(8153)), '1g 64s auction')
        self.assertPriced(self.item(link(8153), 2), '3g 28s auction')
        self.assertPriced(self.item(link(12345)), '50s vendor')
        self.opt('lootMin', '32801')
        self.assertPriced(self.item(link(8153), 2), None)
        self.opt('loot', 'false')
        self.assertPriced(self.item(link(8153), 3), None)

    def test_what_comes_from_a_window_is_no_loot_nor_a_moment_after_it(self):
        for game in (18, 1):
            for show, close in (('"MAIL_SHOW"', '"PLAYER_INTERACTION_MANAGER_FRAME_HIDE", 17'), ('"MAIL_SHOW"', '"MAIL_CLOSED"'),
                                ('"MERCHANT_SHOW"', '"MERCHANT_CLOSED"'), ('"TRADE_SHOW"', '"TRADE_CLOSED"'),
                                ('"AUCTION_HOUSE_SHOW"', '"AUCTION_HOUSE_CLOSED"')):
                with self.subTest(game=game, show=show, close=close):
                    self.boot('WOW_PROJECT_ID = %d;' % game + self.TEXTS)
                    self.assertPriced(self.item(link(8153)), '1g 64s auction')
                    self.lua.execute('fire(%s); _t = _t + 60' % show)
                    self.assertPriced(self.item(link(8153)), None)
                    self.assertPriced(self.item(link(8153), 2), None)
                    self.assertPriced(self.loot(link(8153)), '1g 64s auction')
                    self.lua.execute('fire(%s); _t = _t + 2' % close)
                    self.assertPriced(self.item(link(8153)), None)          # the late line
                    self.lua.execute('fire(%s); _t = _t + 2' % close)       # said twice: the wait is not longer
                    self.assertPriced(self.item(link(8153)), '1g 64s auction')

    def test_a_window_closed_beside_an_open_one_leaves_it_open(self):
        self.lua.execute('fire("MAIL_SHOW"); fire("TRADE_SHOW"); fire("TRADE_CLOSED"); _t = _t + 60')
        self.assertPriced(self.item(link(8153)), None)
        self.lua.execute('fire("PLAYER_ENTERING_WORLD"); _t = _t + 60')     # a loading screen closes them all
        self.assertPriced(self.item(link(8153)), '1g 64s auction')

    def test_switched_off_the_chat_is_the_games(self):
        self.lua.execute('SlashCmdList["PRICEHEAD"]("loot off")')
        self.assertPriced(self.loot(link(8153)), None)

    def test_a_line_filtered_twice_is_priced_once(self):
        """Prat runs the game's filters itself, once for every chat window and sometimes over a finished line."""
        self.boot(self.TEXTS.replace('%s."', '%s"').replace('x%d."', 'x%d"'))
        once = self.say('You receive loot: ' + link(8153))
        self.assertIn('1g 64s|r |cff949494auction', once)
        two = self.say('You receive item: %sx2' % link(8153))
        for line in (once, two):                                            # also when another line came between
            self.assertEqual(self.say(line), line)

    def test_other_languages_may_turn_the_order_round(self):
        self.boot('LOOT_ITEM_SELF = "Beute (%1$s)"; LOOT_ITEM_SELF_MULTIPLE = "%2$d Stück von %1$s erhalten."')
        msg = '2 Stück von %s erhalten.' % link(8153)
        self.assertPriced(msg, '3g 28s auction')
        self.assertPriced('Beute (%s)' % link(8153), '1g 64s auction')

    def test_a_line_the_game_keeps_secret_stays_the_games(self):
        """Retail hides chat texts from addons in places (12.0): such a value must not even be compared."""
        self.lua.execute('canaccessvalue = function() return false end; _looked = 0; ns.Tooltip.priceOf = function() _looked = _looked + 1 end')
        self.assertPriced(self.loot(link(8153)), None)
        self.assertEqual(self.lua.eval('select("#", _filters[1][2](nil, "CHAT_MSG_LOOT", "x"))'), 1)      # nothing of ours in its place
        self.assertEqual(self.lua.eval('_looked'), 0)

    def test_one_piece_of_gear_at_two_levels_has_two_prices(self):
        self.lua.execute('ns.Prices.levelOf = function(l) return tonumber(l:match("lvl(%d+)")) end; '
                         'ns.Tooltip.priceOf = function(id, l) return id == 14121 and (l:find("lvl30") and 60000 or 90000) or nil end')
        self.assertPriced(self.loot(link(14121, None, ':lvl30')), '6g auction')
        self.assertPriced(self.loot(link(14121, None, ':lvl40')), '9g auction')

    def test_an_error_leaves_the_line_of_the_game(self):
        self.lua.execute('ns.Tooltip.priceOf = function() error("boom") end')
        msg = self.loot(link(8153))
        self.lua.globals()._msg = msg
        self.assertEqual(self.lua.eval('(select(2, _filters[1][2](nil, "CHAT_MSG_LOOT", _msg)) or _msg)'), msg)
        self.assertIn('boom', self.lua.eval('PriceHeadDB.err[1].text'))

    def test_its_colours_are_the_windows(self):
        tail = self.lua.eval('ns.L.loot.tail')
        for name in ('gold', 'muted'):
            r, g, b = self.lua.eval('{ns.Kit.color("%s")}' % name).values()
            self.assertIn('|cff%02x%02x%02x' % tuple(round(v * 255) for v in (r, g, b)), tail)

    def test_money_in_the_chat(self):
        for copper, text in ((45, '45c'), (800, '8s'), (8500, '85s'), (266, '2s 66c'), (10000, '1g'), (10005, '1g'),
                             (32899, '3g 28s'), (12840000, '1,284g')):
            self.assertEqual(self.lua.eval('ns.Loot.money(%d)' % copper), text)


if __name__ == '__main__':
    unittest.main()
