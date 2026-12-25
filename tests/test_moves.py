"""0.32.0: gold between the player's own characters is an `mv` line, neither income nor an expense; only when it is certain."""
import unittest

import run_tracker as R

ME = 'Torak Gorehowl'
CHARS = {18: ('["Bob Example"] = {}, ["Eve Sample"] = {}', 'Bob Example'),
         1: ('["Bob-Realm"] = {}, ["Eve-Other\'sRealm"] = {}, ["Ann-Far"] = {}', 'Bob')}


class Moves(unittest.TestCase):
    def boot(self, game=18, money=100000):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.g = self.lua.globals()
        chars, self.bob = CHARS[game]
        self.lua.execute('WOW_PROJECT_ID = %d; _money = %d; _bags = { [2589] = 1 }; PriceHeadDB = { chars = { %s } }' % (game, money, chars))
        self.login()

    def login(self):
        self.ns = R.load_addon(self.lua)
        for event in (('ADDON_LOADED', 'PriceHead'), ('PLAYER_LOGIN',), ('PLAYER_ENTERING_WORLD',)):
            self.g.fire(*event)
        self.g.run_timers()

    def moves(self):
        """[(the other side, came, went)]"""
        rows = [line.split('|') for line in R.log(self.lua)]
        return [(r[3], int(r[5]), int(r[6])) for r in rows if r[1] == 'mv']

    def postage(self):
        """[(the kind of the line, what the mail cost)]"""
        rows = [line.split('|') for line in R.log(self.lua)]
        return [(r[1], int(r[7] if r[1] == 'mv' else r[5])) for r in rows if r[1] in ('mv', 'po')]

    def kinds(self):
        return [line.split('|')[1] for line in R.log(self.lua)]

    def notes(self):
        return ' '.join(self.lua.eval('PriceHeadDB.dbg or {}').values())

    def send(self, to, copper, answer=('gold', 'sent'), postage=30):
        self.lua.execute('SetSendMailMoney(%d); SendMail("%s", "", "")' % (copper, to))
        for what in answer:
            if what == 'gold':
                self.g.setmoney(self.g._money - copper - postage)
            else:
                self.g.fire('MAIL_SEND_SUCCESS' if what == 'sent' else 'MAIL_FAILED')

    def box(self, *mails):
        """(sender, copper) of each mail."""
        self.lua.execute('_mail = { %s }; fire("MAIL_SHOW"); fire("MAIL_INBOX_UPDATE")' % ', '.join(
            '{ sender = "%s", subject = "Hi", money = %d, daysLeft = 30 }' % m for m in mails))

    # ------------------------------------------------------------ whose the name is
    def test_a_name_is_an_own_character_only_when_it_is_surely_that_one(self):
        for game, names in ((18, {'Bob Example': 'Bob Example', 'bob example': 'Bob Example', 'Bob-Example': 'Bob Example', ' Eve Sample ': 'Eve Sample',
                                  'Bob': None, 'Bob Other': None, ME: None, '': None}),
                            (1, {'Bob': 'Bob-Realm', 'BOB': 'Bob-Realm', 'Bob-Realm': 'Bob-Realm', "Eve-Other's Realm": "Eve-Other'sRealm",
                                 'Eve': None, 'Bob-Far': None, 'Ann': None, 'Torak': None})):
            self.boot(game)
            for name, want in names.items():
                with self.subTest(game=game, name=name):
                    self.assertEqual(self.ns.Gold.own(name), want)
            self.assertIn('not surely', self.notes())
        self.boot()
        self.lua.execute('PriceHeadDB.chars.Zoe = {}')                     # the game gave no surname at a login
        self.assertIsNone(self.ns.Gold.own('Zoe'))

    # ------------------------------------------------------------ mail sent
    def test_gold_sent_to_an_own_character_is_one_line_in_either_order(self):
        for game in (18, 1):
            for answer in (('gold', 'sent'), ('sent', 'gold')):
                with self.subTest(game=game, answer=answer):
                    self.boot(game)
                    self.send(self.bob, 50000, answer)
                    self.assertEqual(self.moves(), [({18: 'Bob Example', 1: 'Bob-Realm'}[game], 0, 50000)])

    def test_a_refused_mail_and_a_stranger_leave_no_line(self):
        self.boot()
        self.send(self.bob, 50000, ('failed',))
        self.send('Zed Stranger', 50000)                                    # the same sum, to another one
        self.assertEqual(self.moves(), [])
        self.send(self.bob, 50000, ())                                      # said in an error text only, then written again
        self.send('Zed Stranger', 50000, ('sent', 'gold'))
        self.assertEqual(self.moves(), [])

    def test_a_mail_whose_gold_did_not_go_is_not_written(self):
        self.boot()
        self.send(self.bob, 50000, ('sent',))
        self.g.setmoney(self.g._money - 20000)                              # another sum
        self.g._t += 20
        self.g.setmoney(self.g._money - 50030)                              # the sum, much later
        self.assertEqual(self.moves(), [])
        self.assertIn('not confirmed', self.notes())

    def test_mails_sent_one_after_another(self):
        self.boot(money=1000000)
        self.send(self.bob, 50000, ('sent',))
        self.send('Zed Stranger', 70000, ('sent',))
        self.send('Eve Sample', 90000, ('sent',))
        self.g.setmoney(self.g._money - 210090)                             # told as one change
        self.assertEqual(self.moves(), [('Bob Example', 0, 50000), ('Eve Sample', 0, 90000)])

    def test_a_mail_without_gold_to_an_own_character_is_no_move(self):
        self.boot()
        self.send(self.bob, 0)
        self.assertEqual(self.moves(), [])

    def test_the_postage_is_logged_once_and_never_says_to_whom(self):
        """It was in no list and no chart, and while the mailbox was not known in no sum either (owner, 25 Dec 2026)."""
        self.boot(money=1000000)
        self.send(self.bob, 50000)
        self.send('Zed Stranger', 50000, postage=360)
        self.send(self.bob, 0, ('sent', 'gold'), postage=60)
        self.send('Zed Stranger', 0, ('failed',))
        self.assertEqual(self.postage(), [('mv', 30), ('po', 360), ('po', 60)])
        self.assertNotIn('Zed', ' '.join(R.log(self.lua)))
        self.g._t += 5
        self.send('Zed Stranger', 1000, ('sent',))
        self.send(self.bob, 2000, ('sent',))
        self.g.setmoney(self.g._money - 3060)                                # two mails told as one change
        self.assertEqual(self.postage()[3:], [('po', 60), ('mv', 0)])

    def test_a_small_expense_after_a_mail_is_not_its_postage(self):
        """Two mails told as one change left the second one waiting: a repair was logged twice, as postage too."""
        self.boot(money=1000000)
        self.send(self.bob, 0, ('sent',))
        self.send(self.bob, 0, ('sent',))
        self.g.setmoney(self.g._money - 60)
        self.g._t += 5
        self.g.setmoney(self.g._money - 400)
        self.assertEqual(self.postage(), [('po', 60)])

    def test_a_mail_without_gold_does_not_hide_the_gold_of_the_next_one(self):
        self.boot(money=1000000)
        self.send('Zed Stranger', 0, ('sent',))
        self.send(self.bob, 50000, ('sent',))
        self.g.setmoney(self.g._money - 50060)
        self.assertEqual(self.moves(), [('Bob Example', 0, 50000)])
        self.assertEqual(sum(paid for _, paid in self.postage()), 60)

    # ------------------------------------------------------------ mail taken
    def test_gold_taken_from_an_own_characters_mail(self):
        for game in (18, 1):
            for call in ('TakeInboxMoney', 'AutoLootMailItem'):
                with self.subTest(game=game, call=call):
                    self.boot(game)
                    self.box((self.bob, 50000))
                    self.lua.execute('%s(1); _mail[1].money = 0; %s(1)' % (call, call))         # a double click
                    self.g.setmoney(150000)
                    self.lua.execute('%s(1)' % call)
                    self.g.setmoney(200000)                                                     # gold of something else
                    self.assertEqual(self.moves(), [({18: 'Bob Example', 1: 'Bob-Realm'}[game], 50000, 0)])

    def test_of_many_mails_taken_at_once_only_the_own_ones(self):
        for steps in ((50000, 30000, 7000), (87000,), (80000, 7000)):
            with self.subTest(steps):
                self.boot()
                self.box((self.bob, 50000), ('Zed Stranger', 30000), ('Eve Sample', 7000))
                self.lua.execute('TakeInboxMoney(1); TakeInboxMoney(2); TakeInboxMoney(3)')
                for copper in steps:
                    self.g.setmoney(self.g._money + copper)
                self.assertEqual(self.moves(), [('Bob Example', 50000, 0), ('Eve Sample', 7000, 0)])

    def test_a_refused_click_and_a_stranger_leave_no_line(self):
        self.boot()
        self.box((self.bob, 50000), ('Zed Stranger', 50000))
        self.lua.execute('TakeInboxMoney(1); fire("MAIL_FAILED"); TakeInboxMoney(2)')
        self.g.setmoney(150000)
        self.assertEqual(self.moves(), [])

    def test_a_click_refused_or_not_answered_and_made_again(self):
        """The "Open All" of the game takes the same mail again after a refusal."""
        for between in ('fire("MAIL_FAILED")', '_t = _t + 20'):
            with self.subTest(between):
                self.boot()
                self.box((self.bob, 50000))
                self.lua.execute('TakeInboxMoney(1); %s; TakeInboxMoney(1)' % between)
                self.g.setmoney(150000)
                self.assertEqual(self.moves(), [('Bob Example', 50000, 0)])

    def test_of_two_equal_sums_the_owner_is_known_only_when_both_came(self):
        for paid, want in ((1, []), (2, [('Bob Example', 50000, 0)])):
            for mails in (('Bob Example', 'Zed Stranger'), ('Zed Stranger', 'Bob Example')):
                with self.subTest(paid=paid, mails=mails):
                    self.boot()
                    self.box(*((who, 50000) for who in mails))
                    self.lua.execute('TakeInboxMoney(1); TakeInboxMoney(2); fire("MAIL_FAILED")')
                    for _ in range(paid):
                        self.g.setmoney(self.g._money + 50000)
                    self.g._t += 20
                    self.g.setmoney(self.g._money + 1)
                    self.assertEqual(self.moves(), want)

    def test_two_equal_mails_of_one_character(self):
        """The second one comes to the first one's place before the gold does."""
        self.boot()
        self.box((self.bob, 50000), (self.bob, 50000))
        self.lua.execute('_mail[2].daysLeft = 29.5; fire("MAIL_INBOX_UPDATE"); TakeInboxMoney(1); table.remove(_mail, 1); '
                         'fire("MAIL_INBOX_UPDATE"); TakeInboxMoney(1)')
        self.g.setmoney(150000)
        self.g.setmoney(200000)
        self.assertEqual(self.moves(), [('Bob Example', 50000, 0)] * 2)

    def test_a_question_of_the_game_gives_the_player_time(self):
        for inside in (False, True):                                        # the game may tell of it before the hooks run
            with self.subTest(inside):
                self.boot()
                if inside:
                    self.lua.execute('forget_hooks(); function SendMail() fire("SECURE_TRANSFER_CONFIRM_SEND_MAIL") end; '
                                     'function TakeInboxMoney() fire("SECURE_TRANSFER_CONFIRM_TAKE_MAIL_MONEY") end')
                    self.login()
                self.send(self.bob, 40000, ())
                if not inside:
                    self.g.fire('SECURE_TRANSFER_CONFIRM_SEND_MAIL')
                self.g._t += 60
                self.g.setmoney(self.g._money - 40030)
                self.g.fire('MAIL_SEND_SUCCESS')
                self.box((self.bob, 7000))
                self.lua.execute('TakeInboxMoney(1)')
                if not inside:
                    self.g.fire('SECURE_TRANSFER_CONFIRM_TAKE_MAIL_MONEY')
                self.g._t += 60
                self.g.setmoney(self.g._money + 7000)
                self.assertEqual(self.moves(), [('Bob Example', 0, 40000), ('Bob Example', 7000, 0)])

    def test_a_sum_of_several_or_of_another_one_is_not_known(self):
        """A take of 3 was refused; the 5 that came is another mail's, not 3 and 2 together."""
        self.boot()
        self.box((self.bob, 30000), ('Zed Stranger', 20000), ('Auction House', 50000))
        self.lua.execute('TakeInboxMoney(1); fire("MAIL_FAILED"); TakeInboxMoney(2); TakeInboxMoney(3)')
        self.g.setmoney(150000)
        self.g.setmoney(170000)
        self.assertEqual(self.moves(), [])

    # ------------------------------------------------------------ cash on delivery
    def test_cash_on_delivery_between_own_characters_is_no_purchase(self):
        for sender, want in (("Bob Example", "mv"), ('Zed Stranger', 'cb')):
            self.boot()
            self.lua.execute('_mail = { { sender = "%s", subject = "x", money = 0, cod = 4000, daysLeft = 3, att = { 2589, 5 } } }; '
                             'fire("MAIL_SHOW"); fire("MAIL_INBOX_UPDATE"); TakeInboxItem(1, 1)' % sender)
            self.g.setmoney(96000)
            self.assertEqual([k for k in self.kinds() if k in ('mv', 'cb')], [want])
            if want == 'mv':
                self.assertEqual(self.moves(), [("Bob Example", 0, 4000)])

    # ------------------------------------------------------------ the Warband bank
    def test_the_warband_bank_both_ways(self):
        self.boot(1)
        self.lua.execute('C_Bank.DepositMoney(2, 40000)')
        self.g.setmoney(60000)
        self.lua.execute('C_Bank.WithdrawMoney(2, 15000)')
        self.g.setmoney(75000)
        self.lua.execute('C_Bank.DepositMoney(1, 5000)')                    # not the account's
        self.g.setmoney(70000)
        self.lua.execute('C_Bank.DepositMoney(2, 5000)')                    # refused: another sum goes
        self.g.setmoney(69000)
        self.assertEqual(self.moves(), [('warband', 0, 40000), ('warband', 15000, 0)])

    # ------------------------------------------------------------ the gold
    def test_the_days_gold_is_not_older_than_the_move_it_holds(self):
        """The game may confirm a mail a second after its gold went: the next period would count the move again."""
        self.boot()
        self.lua.execute('SetSendMailMoney(50000); SendMail("Bob Example", "", "")')
        self.g.setmoney(49970)
        self.g._t += 1
        self.g.fire('MAIL_SEND_SUCCESS')
        me = self.lua.eval('PriceHeadDB.chars["%s"]' % ME)
        self.assertEqual(list(me.gold.values())[0][2], self.g._t)

    def test_the_window_counts_it_as_neither(self):
        self.boot()
        self.g._t += 100
        self.send(self.bob, 50000)
        p = self.ns.Book.since(None)
        self.assertEqual((p.change, p.moved, p.income, p.expenses, p.postage, p.otherOut), (-50030, -50000, 0, 30, 30, 0))
        flow = self.ns.Book.ledger(7).flow
        self.assertEqual(flow[len(flow)].postage, 30)


if __name__ == '__main__':
    unittest.main()
