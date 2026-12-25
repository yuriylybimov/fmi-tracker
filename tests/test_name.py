"""0.32.0: a character is written only with its whole name. "Torak" of a login that came before the surname (or the realm) would be
a second character beside "Torak Gorehowl"."""
import unittest

import run_tracker as R

SALE = '{ sender = "AH", subject = "Auction successful: Linen Cloth", money = 95, daysLeft = 29.5, invoice = { type = "seller", name = "Linen Cloth", player = "Bob", bid = 100, buyout = 100, deposit = 0, cut = 5, count = 2 } }'
GAMES = {18: ('UnitFullName = function() return "Torak", %s end', "Torak Gorehowl"),
         1: ('UnitFullName = function() return "Torak", %s end; GetNormalizedRealmName = function() return nil end', "Torak-Gorehowl")}


class Name(unittest.TestCase):
    def boot(self, game, second, before='nil'):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.g = self.lua.globals()
        self.lua.execute('WOW_PROJECT_ID = %d; PriceHeadDB = %s; _bags = { [2589] = 1 }' % (game, before))
        self.lua.execute(GAMES[game][0] % second)
        self.g.ns = R.load_addon(self.lua)
        for event in (('ADDON_LOADED', 'PriceHead'), ('PLAYER_LOGIN',), ('PLAYER_ENTERING_WORLD',)):
            self.g.fire(*event)
        self.g.run_timers()

    def chars(self):
        return sorted(self.lua.eval('PriceHeadDB.chars'))

    def file(self):
        """Every text and key of the saved file."""
        self.lua.execute('''function all(t, out) for k, v in pairs(t) do for _, x in ipairs({ k, v }) do
          if type(x) == "table" then all(x, out) else out[#out + 1] = tostring(x) end end end return out end''')
        return list(self.lua.eval('all(PriceHeadDB, {})').values())

    def test_what_happens_before_the_whole_name_is_written_with_it(self):
        for game, (names, whole) in GAMES.items():
            for missing in ('nil', '""'):
                with self.subTest(game=game, missing=missing):
                    self.boot(game, missing)
                    self.lua.execute('_mail = { %s }; fire("MAIL_SHOW"); fire("MAIL_INBOX_UPDATE"); ns.Log("rp", 0, "", 1, 300)' % SALE)
                    self.g.setmoney(100500)
                    self.assertEqual((self.chars(), R.log(self.lua)), ([], []))
                    self.lua.execute(names % '"Gorehowl"')
                    for _ in range(3):
                        self.g.run_timers()
                    self.assertEqual(self.chars(), [whole])
                    self.assertEqual([(x.split('|')[1], x.split('|')[8]) for x in R.log(self.lua)], [('rp', whole), ('as', whole)])
                    self.assertEqual(self.lua.eval('PriceHeadDB.chars["%s"].money' % whole), 100500)
                    self.g.fire('MAIL_INBOX_UPDATE')                      # the same mail is not a second sale
                    self.assertEqual(len(R.log(self.lua)), 2)
                    self.assertEqual([x for x in self.file() if x.endswith('@?') or x in ('?', 'Torak', 'Torak-')], [])

    def test_a_character_of_the_file_goes_on_with_what_it_has(self):
        self.boot(18, 'nil', '{ chars = { ["Torak Gorehowl"] = { bank = { [2589] = 7 } } } }')
        self.lua.execute(GAMES[18][0] % '"Gorehowl"')
        self.g.run_timers()
        self.assertEqual(self.chars(), ['Torak Gorehowl'])
        self.assertEqual(self.lua.eval('PriceHeadDB.chars["Torak Gorehowl"].bank[2589]'), 7)

    def test_the_name_is_asked_for_once_more_when_the_game_closes(self):
        self.boot(18, 'nil')
        self.lua.execute('ns.Log("rp", 0, "", 1, 300); ' + GAMES[18][0] % '"Gorehowl"')
        self.g.fire('PLAYER_LOGOUT')
        self.assertEqual((self.chars(), len(R.log(self.lua))), (['Torak Gorehowl'], 1))

    def test_at_a_logout_the_game_answers_with_a_part_and_what_was_known_stays(self):
        self.boot(18, 'nil', '{ chars = { ["Torak Gorehowl"] = { mail = { [2770] = 3 }, bags = { [2589] = 5 } } } }')
        self.lua.execute('_mail = {}; _bags = {}; _money = 0; fire("MAIL_SHOW"); ' + GAMES[18][0] % '"Gorehowl"')
        self.g.fire('PLAYER_LOGOUT')
        self.assertEqual(self.lua.eval('PriceHeadDB.chars["Torak Gorehowl"].mail[2770]'), 3)
        self.assertEqual(self.lua.eval('PriceHeadDB.chars["Torak Gorehowl"].bags[2589]'), 5)

    def test_gold_sent_and_a_price_seen_before_the_realm_are_of_this_realm(self):
        self.boot(1, 'nil', '{ chars = { ["Bob-Gorehowl"] = {} } }')
        self.lua.execute('GetRealmName = function() return "Gore Howl" end; SetSendMailMoney(10000); SendMail("Bob", "", "")')
        self.g.setmoney(100000 - 10030)
        self.g.fire('MAIL_SEND_SUCCESS')
        self.lua.execute("""C_AuctionHouse = { GetBrowseResults = function() return { { itemKey = { itemID = 6948 }, minPrice = 500, totalQuantity = 1 } } end }
          fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED")""")
        self.assertIsNone(self.lua.eval('PriceHeadDB.live[6948]'))
        self.lua.execute(GAMES[1][0] % '"Gorehowl"')
        self.g.run_timers()
        self.assertEqual([x.split('|')[1:4] for x in R.log(self.lua)], [['mv', '0', 'Bob-Gorehowl']])
        self.assertEqual(self.lua.eval('PriceHeadDB.live[6948][4]'), 'Gorehowl')

    def test_a_name_that_never_comes_leaves_no_character_and_no_error(self):
        self.boot(18, 'nil')
        self.lua.execute('SlashCmdList["PRICEHEAD"](""); SlashCmdList["PRICEHEAD"]("status"); ns.Log("rp", 0, "", 1, 300)')
        for _ in range(5):
            self.g.run_timers()
        self.lua.execute('fire("PLAYER_LOGOUT")')
        self.assertEqual((self.chars(), R.log(self.lua)), ([], []))
        self.assertIsNone(self.lua.eval('PriceHeadDB.err'))


if __name__ == '__main__':
    unittest.main()
