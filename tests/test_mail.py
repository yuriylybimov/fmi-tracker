"""Every auction mail is logged exactly once (22 Dec 2026): equal mails in two loads of a full box, a second look, a /reload, "Open
All", full bags, and the days left the game keeps from its last answer."""
import unittest

import run_tracker as R

BACK = '{sender="AH", subject="Auction %s: Linen Cloth (5)", money=0, daysLeft=%s, att={2589, 5}}'
SALE = ('{sender="AH", subject="Auction successful: Rough Stone", money=714, daysLeft=%s, invoice={type="seller",'
        'name="Rough Stone",player="",bid=646,buyout=646,deposit=100,cut=32,count=38}}')
OTHER = '{sender="Friend", subject="hi %d", money=0, daysLeft=20}'


class Mail(unittest.TestCase):
    def setUp(self):
        self.lua, self.g = R.boot()

    def kinds(self):
        return [r.split('|')[1] for r in R.log(self.lua) if r.split('|')[1] != 'mb']

    def box(self, *mails):
        self.lua.execute('_mail = {%s}' % ', '.join(mails))

    def look(self, wait=1):
        self.lua.execute('_t = _t + %d' % wait)
        self.g.fire('MAIL_INBOX_UPDATE')

    def open(self, wait=1):
        self.lua.execute('_t = _t + %d' % wait)
        self.g.fire('MAIL_SHOW')
        self.look(0)

    def take(self, i=1, gone=True, call='TakeInboxItem(%d, 1)'):
        self.lua.execute(call % i)
        if gone:
            self.lua.execute('table.remove(_mail, %d)' % i)
        self.look()

    def reload(self):
        R.load_addon(self.lua)
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.g.fire('PLAYER_LOGIN')

    # ---------------------------------------------------- equal mails, one after the other
    def test_an_equal_mail_of_the_next_load_is_logged(self):
        """Over 50 mails: the first is taken, its twin (one lot more, posted in the same minute) comes with the next 50."""
        for what, kind in (('expired', 'ae'), ('cancelled', 'ac')):
            with self.subTest(what):
                self.setUp()
                self.box(BACK % (what, 29.5), OTHER % 1)
                self.open()
                self.take(1)
                self.lua.execute('table.insert(_mail, %s)' % BACK % (what, '29.5 - 2 / 86400'))
                self.look()
                self.look()
                self.assertEqual(self.kinds(), [kind, kind])

    def test_an_equal_sale_of_the_next_load_is_logged(self):
        self.box(SALE % 29.5, OTHER % 1)
        self.open()
        self.take(1, call='TakeInboxMoney(%d)')
        self.lua.execute('table.insert(_mail, %s)' % SALE % '29.5 - 2 / 86400')
        self.look()
        self.assertEqual(self.kinds(), ['as', 'as'])

    def test_the_last_mail_shown_is_taken_and_the_next_fifty_come(self):
        self.box(BACK % ('expired', 29.5))
        self.open()
        self.take(1)                                            # nothing is shown until the server sends the rest
        self.box(BACK % ('expired', '29.5 - 3 / 86400'))
        self.look()
        self.assertEqual(self.kinds(), ['ae', 'ae'])

    def test_open_all_over_two_loads_of_equal_mails(self):
        self.box(*[BACK % ('expired', 29.5)] * 50)
        self.open()
        for _ in range(50):
            self.take(1, call='AutoLootMailItem(%d)')
        self.box(*[BACK % ('expired', '29.5 - 60 / 86400')] * 14)
        for _ in range(14):
            self.look()
            self.take(1)
        self.assertEqual(len(self.kinds()), 64)

    def test_a_mail_of_two_stacks_taken_with_two_clicks_is_one_mail(self):
        two = '{sender="AH", subject="Auction cancelled: Stonescale Eel (25)", money=0, daysLeft=29.5, atts={{13422, 20}, {13422, 5}}}'
        self.box(two, two)
        self.open()
        self.lua.execute('TakeInboxItem(1, 2); _mail[1].atts[2] = nil')
        self.look()
        self.lua.execute('TakeInboxItem(1, 1); table.remove(_mail, 1)')
        self.look()
        self.look(30)
        self.reload()
        self.open()
        self.assertEqual(self.kinds(), ['ac', 'ac'])            # the twin still in the box is not logged again

    # ---------------------------------------------------- nothing twice
    def test_full_bags_leave_the_mail_in_the_box(self):
        self.box(BACK % ('expired', 29.5), BACK % ('expired', 29.5))
        self.open()
        for _ in range(3):
            self.take(1, gone=False)
            self.g.fire('MAIL_FAILED', 2589)
        self.g.fire('MAIL_CLOSED')
        self.open()
        self.reload()
        self.open()
        self.look(60)
        self.assertEqual(self.kinds(), ['ae', 'ae'])

    def test_a_mail_half_taken_with_full_bags_is_the_same_mail_after_a_reload(self):
        self.box('{sender="AH", subject="Auction expired: Stonescale Eel (25)", money=0, daysLeft=29.5, atts={{13422, 20}, {13422, 5}}}')
        self.open()
        self.lua.execute('TakeInboxItem(1, 1); _mail[1].atts = {{13422, 5}}')
        self.look()
        self.reload()
        self.open()
        self.assertEqual(self.kinds(), ['ae'])

    def test_the_box_not_loaded_yet_takes_nothing_for_gone(self):
        """A click, a /reload before the answer (the bags were full), and an empty box until the server sends it."""
        self.box(BACK % ('expired', 29.5))
        self.open()
        self.lua.execute('TakeInboxItem(1, 1); _was = _mail; _mail = {}')
        self.reload()
        self.open()
        self.lua.execute('_mail = _was')
        self.look()
        self.assertEqual(self.kinds(), ['ae'])

    def test_a_mail_pushed_out_of_the_fifty_shown_and_back_is_the_same_mail(self):
        self.box(OTHER % 1, SALE % 29.5)
        self.open()
        self.box(OTHER % 2, OTHER % 1)
        self.look()
        self.box(OTHER % 1, SALE % 29.5)
        self.look()
        self.assertEqual(self.kinds(), ['as'])

    def test_a_mail_unreadable_for_a_moment_after_a_click_is_the_same_mail(self):
        self.box(SALE % 29.5)
        self.open()
        self.lua.execute('TakeInboxMoney(1); _mail[1].money = 0; _mail[1].hide = true')
        self.look()
        self.lua.execute('_mail[1].hide = nil')
        self.look()
        self.assertEqual(self.kinds(), ['as'])

    def test_the_days_left_of_an_old_answer_do_not_make_a_new_mail(self):
        """9 Dec 2026, Forever: the box opened again 726 s later still had the days left of the first look, so every mail
        seemed 726 s younger and 23 of them were logged again."""
        self.box(BACK % ('expired', 29.5), SALE % 29.4)
        self.open()
        sent = R.log(self.lua)[0].split('|')[7]
        for _ in range(3):
            self.g.fire('MAIL_CLOSED')
            self.open(726)
        self.reload()
        self.open(6082)
        self.lua.execute('for _, m in ipairs(_mail) do m.daysLeft = m.daysLeft - 8261 / 86400 end')   # the fresh answer
        self.look()
        self.assertEqual(self.kinds(), ['ae', 'as'])
        self.assertEqual(R.log(self.lua)[0].split('|')[7], sent)

    def test_an_invoice_without_the_items_name_yet_waits_for_it(self):
        """17 Dec 2026, Forever: after a login the game gave the invoices of three purchases with an empty name, so they were
        logged once more."""
        won = ('{sender="AH", subject="Auction won: %s", money=0, daysLeft=29.5, att={13510, 1}, invoice={type="buyer",name="%s",'
               'player="",bid=339997,buyout=339997,deposit=0,cut=0,count=1}}')
        self.box(won % ('Flask of the Titans', 'Flask of the Titans'))
        self.open()
        self.reload()
        self.box(won % ('', ''))
        for _ in range(5):
            self.open()
        self.box(won % ('Flask of the Titans', 'Flask of the Titans'))
        self.look()
        self.assertEqual(self.kinds(), ['ab'])
        self.box('{sender="AH", subject="Auction expired: ", money=0, daysLeft=29.5, att={2589, 5}}')
        self.look()
        self.assertEqual(self.kinds(), ['ab'])

    def test_mails_of_neighbouring_minutes_stay_themselves_when_the_estimate_moves(self):
        """Three equal lots back within two minutes: the estimate moves by a second or two between looks."""
        self.lua.execute('_t = 1000020')                          # a whole minute, so the seconds below say the minute
        days = lambda s: '29 + %d / 86400' % s
        for shift in (0, 2, -2, 1):
            self.box(*[BACK % ('expired', days(s + shift)) for s in (59, 119, 61)])
            self.g.fire('MAIL_INBOX_UPDATE')
            self.reload()
        self.assertEqual(self.kinds(), ['ae'] * 3)

    def test_an_equal_mail_of_another_character_is_logged(self):
        self.box(SALE % 29.5)
        self.open()
        self.lua.execute('UnitName = function() return "Alt" end; UnitFullName = function() return "Alt", "Example" end')
        self.reload()
        self.box(SALE % 29.5)
        self.open()
        self.assertEqual(self.kinds(), ['as', 'as'])

    def test_marks_of_before_the_rename_and_this_version_still_count(self):
        """`seen` moved to PriceHeadDB with its keys as they were: no character, a count beside them or none."""
        self.box(BACK % ('expired', 29.5), BACK % ('expired', 29.5), SALE % 29.5)
        minute = int(self.lua.eval('math.floor((_t + 29.5 * 86400) / 60)'))
        self.lua.execute('PriceHeadDB.seen = { ["expired:Linen Cloth (5)::0:0:0:5:%d"] = _t, ["seller:Rough Stone::646:100:32:38:%d"] = _t }; '
                         'PriceHeadDB.seenN = { ["expired:Linen Cloth (5)::0:0:0:5:%d"] = 2 }' % (minute, minute, minute))
        self.open()
        self.assertEqual(self.kinds(), [])
        self.take(1)
        self.lua.execute('table.insert(_mail, %s)' % BACK % ('expired', '29.5 - 2 / 86400'))
        self.look()
        self.assertEqual(self.kinds(), ['ae'])                     # and one of them taken makes room for its twin

    # ---------------------------------------------------- found by the review of 22 Dec 2026
    def test_a_refused_click_is_no_taking(self):
        """Full bags, the box closed; an hour later newer mails push the refused one out of the 50 shown, then it is back."""
        for told in (True, False):                              # with the game's MAIL_FAILED, and without
            with self.subTest(told=told):
                self.setUp()
                self.box(SALE % 29.5, OTHER % 1)
                self.open()
                self.lua.execute('TakeInboxItem(1, 1)')
                if told:
                    self.g.fire('MAIL_FAILED')
                self.g.fire('MAIL_CLOSED')
                self.box(OTHER % 2, OTHER % 3)
                self.lua.execute('_mail_total = 3')
                self.open(3600)
                self.box(SALE % '29.5 - 3660 / 86400')
                self.lua.execute('_mail_total = nil')
                self.look(60)
                self.assertEqual(self.kinds(), ['as'])

    def test_a_refusal_is_of_the_mail_that_holds_its_item(self):
        """Two clicks before an answer: the first is refused, the second taken; each one's twin tells them apart."""
        eel = BACK.replace('Linen Cloth', 'Stonescale Eel').replace('2589', '13422')
        self.box(BACK % ('expired', 29.5), eel % ('expired', 29.5))
        self.open()
        self.lua.execute('TakeInboxItem(1, 1); TakeInboxItem(2, 1)')
        self.g.fire('MAIL_FAILED', 2589)
        self.box(BACK % ('expired', 29.5))
        self.look()
        self.box(BACK % ('expired', 29.5), eel % ('expired', 29.5))
        self.look()
        self.assertEqual([r.split('|')[2] for r in R.log(self.lua)], ['2589', '13422', '13422'])

    def test_a_mail_taken_before_its_name_is_known_is_logged(self):
        """"Open All" right after a login: the gold of the sale is logged, only without the name."""
        for name, mail, kind in (('sale', SALE.replace('Rough Stone', ''), 'as'), ('lot back', BACK.replace('Linen Cloth (5)', '') % ('expired', '%s'), 'ae')):
            with self.subTest(name):
                self.setUp()
                self.box(mail % 29.5, OTHER % 1)
                self.open()
                self.assertEqual(self.kinds(), [])
                self.take(1, call='TakeInboxMoney(%d)')
                self.assertEqual(self.kinds(), [kind])
                self.box(mail % 29.5, OTHER % 1)                # its twin, and the click on it
                self.look()
                self.take(1, call='TakeInboxMoney(%d)')
                self.assertEqual(self.kinds(), [kind, kind])

    def test_an_unnamed_mail_refused_and_named_later_is_one(self):
        self.box(SALE.replace('Rough Stone', '') % 29.5)
        self.open()
        self.take(1, gone=False, call='TakeInboxMoney(%d)')
        self.box(SALE % 29.5)
        self.look()
        self.reload()
        self.open()
        self.assertEqual(self.kinds(), ['as'])

    def test_a_lot_cancelled_at_the_same_age_is_another_one(self):
        """The box is opened some 15 s after a cancel, again and again: the same days left is not the same mail."""
        young = '30 - 15 / 86400'
        for first_stays in (True, False):
            with self.subTest(first_stays=first_stays):
                self.setUp()
                self.box(BACK % ('cancelled', young))
                self.open()
                if not first_stays:
                    self.take(1)
                self.g.fire('MAIL_CLOSED')
                old = [BACK % ('cancelled', young + ' - 600 / 86400')] if first_stays else []
                self.box(*old, BACK % ('cancelled', young))
                self.open(600)
                self.box(*[x.replace(young, young + ' - 100 / 86400') for x in (*old, BACK % ('cancelled', young))])
                self.look(100)
                rows = [r.split('|') for r in R.log(self.lua) if '|ac|' in r]
                self.assertEqual(len(rows), 2)
                self.assertGreater(int(rows[1][7]) - int(rows[0][7]), 500)       # each with the time it was sent

    def test_a_name_or_a_sender_that_comes_with_the_old_days_left_is_the_same_mail(self):
        for first in (SALE.replace('Rough Stone', ''), SALE.replace('sender="AH", ', '')):
            with self.subTest(first):
                self.setUp()
                self.box(first % 29.5)
                self.open()
                self.g.fire('MAIL_CLOSED')
                self.box(SALE % 29.5)
                self.open(720)
                self.box(SALE % '29.5 - 780 / 86400')
                self.look(60)
                self.assertEqual(self.kinds(), ['as'])

    def test_an_answer_that_takes_long_still_counts(self):
        self.box(SALE % 29.5, OTHER % 1)
        self.open()
        self.take(1, gone=False)
        self.look(16)
        self.box(OTHER % 1)
        self.look(2)
        self.box(SALE % '29.5 - 20 / 86400', OTHER % 1)
        self.look()
        self.assertEqual(self.kinds(), ['as', 'as'])

    WON = ('{sender="AH", subject="Auction won: %s", money=0, daysLeft=29.5, att={13510, 1}, invoice={type="buyer",name="%s",'
           'player="",bid=339997,buyout=339997,deposit=0,cut=0,count=1}}')

    def test_equal_mails_without_a_name_are_each_logged(self):
        for order in ((1, 1, 1), (3, 2, 1)):                     # one by one, then the last first with no look between
            with self.subTest(order):
                self.setUp()
                self.box(*[self.WON % ('', '')] * 3)
                self.open()
                for i in order:
                    self.lua.execute('TakeInboxItem(%d, 1)' % i)
                    if order[0] == 1:
                        self.lua.execute('table.remove(_mail, 1)')
                        self.look()
                self.box()
                self.look()
                self.assertEqual(self.kinds(), ['ab'] * 3)

    def test_one_taken_without_a_name_and_two_named_later_are_three(self):
        self.box(*[self.WON % ('', '')] * 3)
        self.open()
        self.take(1)
        self.box(*[self.WON % ('Flask of the Titans', 'Flask of the Titans')] * 2)
        self.look()
        self.assertEqual(self.kinds(), ['ab'] * 3)

    def test_a_logged_mail_that_lost_its_name_and_is_taken_is_not_logged_again(self):
        for name in ('Flask of the Titans', 'Recipe: Flask of the Titans'):
            with self.subTest(name):
                self.setUp()
                self.box(self.WON % (name, name))
                self.open()
                self.reload()
                self.box(self.WON % ('', ''))
                self.open()
                self.take(1)
                self.assertEqual(self.kinds(), ['ab'])
                self.box(self.WON % (name, name))                # and its twin is a new one
                self.look()
                self.assertEqual(self.kinds(), ['ab', 'ab'])

    def test_a_refusal_that_names_no_item_is_of_the_newest_click(self):
        self.box(SALE % 29.5, BACK % ('expired', 29.5))
        self.open()
        self.lua.execute('TakeInboxMoney(1); TakeInboxItem(2, 1)')
        self.g.fire('MAIL_FAILED')
        self.box(BACK % ('expired', 29.5))
        self.look()
        self.box(SALE % 29.5, BACK % ('expired', 29.5))
        self.look()
        self.assertEqual(self.kinds(), ['as', 'ae', 'as'])

    def test_a_new_mail_beside_mails_with_their_old_days_left(self):
        """Should the game ever add one mail to its last list, the others keep their time and are not logged again."""
        self.box(SALE % 29.5, SALE % 29.4)
        self.open()
        self.box(BACK % ('expired', 29.9), SALE % 29.5, SALE % 29.4)
        self.look(300)
        self.box(BACK % ('expired', '29.9 - 400 / 86400'), SALE % '29.5 - 700 / 86400', SALE % '29.4 - 700 / 86400')
        self.look(400)
        self.assertEqual(self.kinds(), ['as', 'as', 'ae'])

    def test_a_mail_past_the_fifty_shown_keeps_its_mark_when_its_equal_is_taken(self):
        """Three equal sales in minutes 0, 1 and 2; the oldest is pushed out while the other two are taken."""
        self.lua.execute('_t = 1000020')                          # a whole minute
        sale = lambda s: SALE % ('29 + %d / 86400' % s)
        self.box(sale(130), sale(70), sale(10))
        self.open()
        self.box(OTHER % 1, sale(130 - 1), sale(70 - 1))
        self.lua.execute('_mail_total = 4')
        self.look()
        self.take(2)
        self.take(2)
        self.box(OTHER % 1, sale(10 - 4))
        self.lua.execute('_mail_total = nil')
        self.look()
        self.assertEqual(self.kinds(), ['as'] * 3)


class Gold(unittest.TestCase):
    """0.31.2: the gold of the player's sales still in the box, with its time: mb|0||shown|on the server|gold|known."""

    setUp, box, look, open, take = Mail.setUp, Mail.box, Mail.look, Mail.open, Mail.take
    reload, kinds = Mail.reload, Mail.kinds

    def lines(self):
        return [tuple(int(x) for x in r.split('|')[4:8]) for r in R.log(self.lua) if r.split('|')[1] == 'mb']

    def close(self):
        self.g.fire('PLAYER_INTERACTION_MANAGER_FRAME_HIDE', 17)

    def test_the_window_that_closes_is_the_mailbox(self):
        self.box(SALE % 29.5)
        self.open()
        self.g.fire('PLAYER_INTERACTION_MANAGER_FRAME_HIDE', 5)      # a merchant
        self.assertEqual(self.lines(), [])
        self.close()
        self.close()
        self.g.fire('MAIL_CLOSED')                                   # a client that sends both
        self.assertEqual(self.lines(), [(1, 1, 714, 1)])

    def test_the_gold_taken_leaves(self):
        self.box(SALE % 29.5, SALE % 28.5, OTHER % 1)
        self.open()
        self.close()
        self.open()
        self.take(1, call='TakeInboxMoney(%d)')
        self.close()
        self.open()
        self.take(1, call='TakeInboxMoney(%d)')
        self.close()
        self.assertEqual(self.lines(), [(3, 3, 1428, 1), (2, 2, 714, 1), (1, 1, 0, 1)])

    def test_only_the_gold_of_sales_counts(self):
        gift = '{sender="Friend", subject="for you", money=5000, daysLeft=20}'
        outbid = '{sender="AH", subject="Outbid on Linen Cloth", money=700, daysLeft=20}'
        self.box(gift, outbid, SALE % 29.5)
        self.open()
        self.close()
        self.assertEqual(self.lines(), [(3, 3, 714, 1)])

    def test_a_box_the_server_has_not_sent_yet_is_not_known(self):
        self.box()
        self.g.fire('MAIL_SHOW')
        self.close()
        self.assertEqual(self.lines(), [(0, 0, 0, 0)])

    def test_a_click_the_server_has_not_answered_is_not_known(self):
        self.box(SALE % 29.5)
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.close()
        self.assertEqual(self.lines(), [(1, 1, 714, 0)])

    def test_a_sale_the_game_says_nothing_of_is_not_known(self):
        self.box('{sender="AH", subject="Auction successful: Rough Stone", money=714, daysLeft=29, invoice={type="seller",'
                 'name="",player="",bid=646,buyout=646,deposit=100,cut=32,count=38}}')
        self.open()
        self.close()
        self.assertEqual(self.lines(), [(1, 1, 0, 0)])               # it waits for its name: not logged, so not counted

    def test_a_click_on_an_item_leaves_the_gold_known(self):
        self.box(BACK % ('expired', 29.5), SALE % 28.5)
        self.open()
        self.lua.execute('TakeInboxItem(1, 1)')
        self.close()
        self.assertEqual(self.lines(), [(2, 2, 714, 1)])

    def test_a_look_after_the_window_closed_says_nothing(self):
        self.box(SALE % 29.5)
        self.open()
        self.close()
        self.box()
        self.look()
        self.g.fire('PLAYER_LOGOUT')
        self.assertEqual(self.lines(), [(1, 1, 714, 1)])
        self.g.fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', 17)     # open again, also when MAIL_SHOW does not come
        self.look()
        self.close()
        self.assertEqual(self.lines()[1:], [(0, 0, 0, 1)])

    def test_a_reload_at_the_open_box_keeps_the_gold(self):
        self.box(SALE % 29.5)
        self.open()
        self.g.fire('PLAYER_LOGOUT')
        self.assertEqual(self.lines(), [(1, 1, 714, 1)])

    # ---------------------------------------------------- the review of 0.31.2
    BLIND = '{sender=nil, subject="Retrieving data", money=714, daysLeft=%s}'      # as the client shows a mail after a login

    def test_a_mail_the_game_has_not_loaded_is_not_known(self):
        self.box(SALE % 29.5)
        self.open()
        self.close()
        self.reload()
        self.box(self.BLIND % 29.5)
        self.open()
        self.close()
        self.assertEqual(self.lines(), [(1, 1, 714, 1), (1, 1, 0, 0)])

    def test_an_empty_list_before_the_server_answers_is_not_known_later_in_the_session_either(self):
        self.box(SALE % 29.5)
        self.open()
        self.close()
        self.box()
        self.g.fire('MAIL_SHOW')
        self.close()
        self.assertEqual(self.lines()[1:], [(0, 0, 0, 0)])

    def test_a_click_is_not_settled_by_a_box_that_is_not_loaded(self):
        self.box(SALE % 29.5)
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.reload()
        self.box(self.BLIND % 29.5)
        self.open()
        self.box(SALE % 29.5)
        self.look()
        self.assertEqual(self.kinds(), ['as'])

    def test_the_gold_that_comes_after_the_window_closed_corrects_the_line(self):
        self.box(SALE % 29.5, SALE % 28.5)
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.close()
        self.lua.execute('_t = _t + 1; _money = _money + 5')
        self.g.fire('PLAYER_MONEY')
        self.lua.execute('_money = _money + 709')
        self.g.fire('PLAYER_MONEY')
        self.g.fire('PLAYER_MONEY')
        self.assertEqual(self.lines(), [(2, 2, 1428, 0), (2, 2, 714, 1)])

    def test_other_gold_corrects_nothing(self):
        self.box(SALE % 29.5)
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.close()
        self.lua.execute('_money = _money + 715')
        self.g.fire('PLAYER_MONEY')
        self.lua.execute('_money = _money - 1')
        self.g.fire('PLAYER_MONEY')
        self.assertEqual(self.lines(), [(1, 1, 714, 0)])

    def test_a_mail_that_stays_without_its_gold_is_known(self):
        self.box(SALE % 29.5)
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.box((SALE % 29.5).replace('money=714', 'money=0'))
        self.look()
        self.close()
        self.assertEqual(self.lines(), [(1, 1, 0, 1)])

    def test_a_refusal_that_names_nothing_leaves_two_clicks_not_known(self):
        self.box(BACK % ('expired', 29.5), SALE % 28.5)
        self.open()
        self.lua.execute('TakeInboxItem(1, 1); TakeInboxMoney(2)')
        self.g.fire('MAIL_FAILED')
        self.close()
        self.assertEqual(self.lines(), [(2, 2, 714, 0)])

    def test_an_old_click_and_another_characters_are_not_waited_for(self):
        self.box(SALE % 29.5)
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.lua.execute('_t = _t + 61')
        self.close()
        self.assertEqual(self.lines(), [(1, 1, 714, 1)])
        self.lua.execute('PriceHeadDB.takes = {{i=1, key="k", base="seller:Rough Stone::646:100:32:38", at=_t, char="Else"}}')
        self.g.fire('MAIL_SHOW')
        self.close()
        self.assertEqual(self.lines()[1:], [(1, 1, 714, 1)])
    FRIEND = '{sender="Friend", subject="gear", money=0, daysLeft=20, att={2589, 5}}'

    def test_a_click_made_before_the_name_came_is_waited_for(self):
        self.box((SALE % 29.5).replace('name="Rough Stone"', 'name=""'))
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.box(SALE % 29.5)
        self.look()
        self.close()
        self.assertEqual(self.lines(), [(1, 1, 714, 0)])
        self.lua.execute('_t = _t + 1; _money = _money + 714')
        self.g.fire('PLAYER_MONEY')
        self.assertEqual(self.lines()[1:], [(1, 1, 0, 1)])

    def test_a_refused_item_of_a_friend_leaves_the_sale_waited_for(self):
        for said in ((), (2589,)):
            with self.subTest(said):
                self.setUp()
                self.box(self.FRIEND, SALE % 29.5)
                self.open()
                self.lua.execute('TakeInboxMoney(2); TakeInboxItem(1, 1)')
                self.g.fire('MAIL_FAILED', *said)
                self.close()
                self.assertEqual(self.lines(), [(2, 2, 714, 0)])

    def test_a_sale_seen_after_closing_ends_the_wait_for_the_gold(self):
        self.box(SALE % 29.5)
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.close()
        self.box((SALE % 29.9).replace('646', '900').replace('714', '968'))
        self.look()
        self.lua.execute('_t = _t + 1; _money = _money + 714')
        self.g.fire('PLAYER_MONEY')
        self.assertEqual((self.kinds().count('as'), self.lines()), (2, [(1, 1, 714, 0)]))

    def test_a_refusal_is_forgotten_when_every_click_is_answered(self):
        self.box(BACK % ('expired', 29.5), SALE % 28.5)
        self.open()
        self.lua.execute('TakeInboxItem(1, 1); TakeInboxMoney(2)')
        self.g.fire('MAIL_FAILED')
        self.box()
        self.look()
        self.close()
        self.assertEqual(self.lines(), [(0, 0, 0, 1)])

    def test_a_mail_without_a_subject_does_not_stop_the_log(self):
        self.box(SALE % 29.5, '{sender="Friend", subject="", money=0, daysLeft=20}')
        self.open()
        self.take(1, call='TakeInboxMoney(%d)')
        self.lua.execute('table.insert(_mail, %s)' % (SALE % '29.5 - 2 / 86400'))
        self.look()
        self.assertEqual(self.kinds(), ['as', 'as'])

    def test_a_refused_sale_pushed_past_the_mails_shown_is_logged_once(self):
        for first, click, kinds in ((self.FRIEND, 'TakeInboxItem(1, 1)', ['as']), (BACK % ('expired', 28.5), 'TakeInboxItem(1, 1)', ['ae', 'as'])):
            with self.subTest(first):
                self.setUp()
                self.box(first, SALE % 29.5)
                self.open()
                self.lua.execute(click + '; TakeInboxMoney(2)')
                self.g.fire('MAIL_FAILED')
                self.box(first, OTHER % 1)                       # a new mail came: the sale waits on the server
                self.lua.execute('_mail_total = 3')
                self.look()
                self.box(first, SALE % 29.5)
                self.lua.execute('_mail_total = nil')
                self.look()
                self.assertEqual(sorted(self.kinds()), kinds)

    def test_a_sale_taken_before_a_friends_item_was_refused_leaves_the_count(self):
        for said in ((), (2589,)):
            with self.subTest(said):
                self.setUp()
                self.box(self.FRIEND, SALE % 29.5)
                self.lua.execute('_mail_total = 60')
                self.open()
                self.lua.execute('TakeInboxMoney(2); TakeInboxItem(1, 1)')
                self.g.fire('MAIL_FAILED', *said)
                self.box(self.FRIEND)
                self.look()
                self.box(self.FRIEND, SALE % 29.5)               # an equal sale from the next load
                self.look()
                self.assertEqual(self.kinds(), ['as', 'as'])

    def test_two_sales_of_one_item_at_two_prices_taken_one_by_one(self):
        """24 Dec, Retail: a mail whose gold is taken stays a moment without it. The next one looked the same then, passed
        for the first, and the first was logged again (45g that never came)."""
        def bloom(bid, money):
            return ('{sender="AH", subject="Auction successful: Bloom (5)", money=%d, daysLeft=29.5, invoice={type="seller",'
                    'name="Bloom",player="",bid=%d,buyout=5,deposit=10,cut=5,count=5}}' % (money, bid))
        a, b = bloom(1975, 1980), bloom(2160, 2165)
        self.box(a, b)
        self.open()
        for left in ((bloom(1975, 0), b), (b,), (bloom(2160, 0),), ()):
            if len(left) != 1 or left == (b,):
                self.lua.execute('if _mail[1] then TakeInboxMoney(1) end')
            self.box(*left)
            self.look()
        self.close()
        self.assertEqual((self.kinds(), self.lines()), (['as', 'as'], [(0, 0, 0, 1)]))

    BLOOM = ('{sender="AH", subject="Auction %s: Bloom (5)", money=%d, daysLeft=29.5, invoice={type="%s",name="%s",player="",'
             'bid=%d,buyout=5,deposit=%d,cut=%d,count=%d}}')

    def test_what_an_invoice_says_late_is_no_new_mail(self):
        full = ('Bloom', 1975, 10, 5, 5)
        for what, kind in ((('successful', 1980, 'seller'), 'as'), (('won', 0, 'buyer'), 'ab')):
            for late in (('Bloom', 1975, 10, 5, 0), ('Bloom', 0, 10, 5, 5), ('Bloom', 1975, 0, 0, 5)):
                for first, then in ((late, full), (full, late)):
                    with self.subTest(kind=kind, first=first, then=then):
                        self.setUp()
                        self.box(self.BLOOM % (*what, *first))
                        self.open()
                        self.box(self.BLOOM % (*what, *then))
                        self.look()
                        self.assertEqual(self.kinds(), [kind])

    def test_an_empty_mail_that_does_not_say_what_it_was_is_not_the_one_before_it(self):
        a, b = (self.BLOOM % ('successful', bid + 5, 'seller', 'Bloom', bid, 10, 5, 5) for bid in (1975, 2160))
        gone = self.BLOOM % ('successful', 0, 'seller', 'Bloom', 1975, 10, 5, 5)
        silent = self.BLOOM % ('successful', 0, 'seller', '', 2160, 10, 5, 5)
        for empty in (silent, silent.replace('invoice=', 'other=')):
            with self.subTest(empty):
                self.setUp()
                self.box(a, b)
                self.open()
                for box in ((gone, b), (b,)):
                    self.lua.execute('TakeInboxMoney(1)')
                    self.box(*box)
                    self.look()
                self.lua.execute('TakeInboxMoney(1)')
                for box in ((empty,), ()):
                    self.box(*box)
                    self.look()
                self.assertEqual(self.kinds(), ['as', 'as'])

    def test_a_mail_with_neither_subject_nor_sender_is_not_loaded(self):
        self.box(SALE % 29.5)
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.reload()
        self.box('{sender=nil, subject="", money=714, daysLeft=29.5}')
        self.open()
        self.box(SALE % 29.5)
        self.look()
        self.assertEqual(self.kinds(), ['as'])

    def test_a_mail_without_gold_that_is_not_loaded_leaves_the_gold_known(self):
        self.box(SALE % 29.5, OTHER % 1)
        self.open()
        self.lua.execute('TakeInboxMoney(1)')
        self.box('{sender=nil, subject="Retrieving data", money=0, daysLeft=20}')
        self.look()
        self.close()
        self.assertEqual(self.lines(), [(1, 1, 0, 1)])

    def test_a_sale_known_by_its_subject_alone_is_not_known(self):
        self.box('{sender="AH", subject="Auction successful: ", money=714, daysLeft=29}')
        self.open()
        self.close()
        self.assertEqual(self.lines(), [(1, 1, 0, 0)])

    def test_an_update_without_the_window_is_no_look(self):
        self.box(SALE % 29.5)
        self.look()
        self.g.fire('PLAYER_LOGOUT')
        self.assertEqual(self.lines(), [])


if __name__ == '__main__':
    unittest.main()
