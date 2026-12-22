"""Runs the addon (the files of PriceHead.toc) in Lua against a fake of the WoW API: the logic of the addon, not the game."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None


@unittest.skipIf(R is None, 'lupa is not installed')
class Addon(unittest.TestCase):
    def setUp(self):
        self.lua, self.g = R.boot()

    def rows(self):
        return [r.split('|') for r in R.log(self.lua)]

    def test_auction_invoices_are_logged_once_even_when_the_mail_is_looked_at_again(self):
        self.lua.execute('_mail = {{sender="AH", subject="s", money=7600, daysLeft=29.5, invoice={type="seller",name="Copper Ore",player="B",bid=8000,buyout=8000,deposit=300,cut=400,count=20}},'
                         '{sender="AH", subject="w", money=0, daysLeft=29.9, link="|Hitem:2589::|h", invoice={type="buyer",name="Linen Cloth",player="S",bid=5000,buyout=5000,deposit=0,cut=0,count=50}},'
                         '{sender="Friend", subject="hi", money=0, daysLeft=20}}')
        for ev in ('MAIL_SHOW', 'MAIL_INBOX_UPDATE', 'MAIL_SHOW'):
            self.g.fire(ev)
        self.lua.execute('_t = _t + 5; _mail[1].daysLeft = 29.499')
        self.g.fire('MAIL_INBOX_UPDATE')
        rows = self.rows()
        self.assertEqual([(r[1], r[2], r[4], r[5], r[6], r[7]) for r in rows], [('as', '2770', '20', '8000', '400', '300'), ('ab', '2589', '50', '5000', '0', '0')])
        self.assertEqual(rows[0][8], 'Orakh Gorehowl')                       # Forever: the character is "Name Surname"

    def test_vendor_sale_purchase_repair_flight_and_unrelated_money(self):
        self.lua.execute('_bags = {[2770]=30}')
        self.g.fire('MERCHANT_SHOW')
        self.lua.execute('_bags = {[2770]=20}; _money = _money + 100')
        self.g.fire('BAG_UPDATE_DELAYED')
        self.lua.execute('_bags = {[2770]=20,[2589]=5}; _money = _money - 65')
        self.g.fire('BAG_UPDATE_DELAYED')
        self.g.run_timers()
        self.g.fire('MERCHANT_CLOSED')
        self.g.fire('MERCHANT_SHOW')
        self.lua.execute('_repair = 250; RepairAllItems()')
        self.g.setmoney(self.lua.eval('_money - 250'))
        self.g.fire('MERCHANT_CLOSED')
        self.lua.execute('TakeTaxiNode(3)')
        self.g.setmoney(self.lua.eval('_money - 120'))
        self.g.setmoney(self.lua.eval('_money - 999'))                          # not tied to any action: not recorded
        self.assertEqual([(r[1], r[2], r[4], r[5]) for r in self.rows()],
                         [('vs', '2770', '10', '100'), ('vb', '2589', '5', '65'), ('rp', '0', '1', '250'), ('tx', '0', '1', '120')])

    COD = '{sender="Slavon", subject="Lockboxes", money=0, daysLeft=2.5, cod=90000, atts={{4637, 5}, {4637, 3}}}'

    def test_a_cod_mail_is_a_purchase_once_its_gold_is_paid(self):
        self.lua.execute('_mail = {%s}' % self.COD)
        self.g.fire('MAIL_SHOW')
        self.assertEqual(self.rows(), [])                                       # seen is not bought
        self.lua.execute('TakeInboxItem(1, 1)')
        self.lua.execute('TakeInboxItem(1, 2)')                                 # a second click before the server answered
        self.lua.execute('_mail[1].cod = 0; _mail[1].atts = {{4637, 3}}')       # the box answers first, the gold after it
        self.g.fire('MAIL_INBOX_UPDATE')
        self.g.setmoney(self.lua.eval('_money - 90000'))
        self.lua.execute('TakeInboxItem(1, 1)')                                 # the rest of a paid mail is free
        self.g.setmoney(self.lua.eval('_money - 90000'))                        # not tied to the mail: not recorded
        self.assertEqual([(r[1], r[2], r[4], r[5]) for r in self.rows()], [('cb', '4637', '8', '90000')])

    def test_a_cod_mail_that_was_not_paid_records_nothing(self):
        self.lua.execute('_mail = {%s}' % self.COD)
        self.g.fire('MAIL_SHOW')
        self.lua.execute('TakeInboxItem(1, 1)')
        self.g.setmoney(self.lua.eval('_money + 500'))                          # gold of another mail
        self.g.setmoney(self.lua.eval('_money - 30'))                           # postage
        self.lua.execute('_t = _t + 60')
        self.g.setmoney(self.lua.eval('_money - 90000'))                        # a minute later: some other payment
        self.assertEqual(self.rows(), [])

    def test_two_cod_mails_taken_together_are_two_purchases(self):
        self.lua.execute('_mail = {%s, {sender="B", subject="x", money=0, daysLeft=2, cod=700, att={2589, 20}}}' % self.COD)
        self.g.fire('MAIL_SHOW')
        self.lua.execute('AutoLootMailItem(2); TakeInboxItem(1, 1)')
        self.g.setmoney(self.lua.eval('_money - 700'))
        self.g.setmoney(self.lua.eval('_money - 90000'))
        self.assertEqual([(r[1], r[2], r[4], r[5]) for r in self.rows()], [('cb', '2589', '20', '700'), ('cb', '4637', '8', '90000')])

    TWO = ('_mail = {{sender="B", subject="x", money=0, daysLeft=2, cod=700, atts={{2589, 20}, {2589, 3}}},'
           '{sender="B", subject="y", money=0, daysLeft=2, cod=700, att={2770, 5}}}')

    def cod(self, *steps):
        self.lua.execute(self.TWO)
        self.g.fire('MAIL_SHOW')
        for s in steps:
            if s == 'pay':
                self.g.setmoney(self.lua.eval('_money - 700'))
            elif s == 'look':
                self.g.fire('MAIL_INBOX_UPDATE')
            elif s == 'fail':
                self.g.fire('MAIL_FAILED')
            else:
                self.lua.execute(s)
        return [(r[1], r[2], r[4]) for r in self.rows()]

    BOTH = [('cb', '2589', '23'), ('cb', '2770', '5')]

    def test_a_paid_cod_mail_clicked_again_never_takes_the_next_mails_payment(self):
        self.assertEqual(self.cod('TakeInboxItem(1, 1)', 'pay', 'TakeInboxItem(1, 2)', 'TakeInboxItem(2, 1)', 'pay'), self.BOTH)

    def test_a_cod_mail_clicked_again_after_a_look_at_the_box_is_one_purchase(self):
        self.assertEqual(self.cod('TakeInboxItem(1, 1)', 'look', 'TakeInboxItem(1, 2)', 'pay', 'TakeInboxItem(2, 1)', 'pay'), self.BOTH)

    def test_equal_cod_mails_bought_one_after_another_are_each_a_purchase(self):
        self.lua.execute('_mail = {}; for i = 1, 3 do _mail[i] = {sender="B", subject="x", money=0, daysLeft=2, cod=700, att={2589, 20}} end')
        self.g.fire('MAIL_SHOW')
        for _ in range(3):                                                      # the emptied mail goes before its gold does
            self.lua.execute('TakeInboxItem(1, 1); table.remove(_mail, 1)')
            self.g.fire('MAIL_INBOX_UPDATE')
            self.g.setmoney(self.lua.eval('_money - 700'))
        self.assertEqual(len(self.rows()), 3)

    def test_a_refused_cod_mail_never_takes_the_next_mails_payment(self):
        self.assertEqual(self.cod('TakeInboxItem(1, 1)', 'fail', 'TakeInboxItem(2, 1)', 'pay'), self.BOTH[1:])

    def test_a_refused_second_click_keeps_the_first(self):
        self.assertEqual(self.cod('TakeInboxItem(1, 1)', 'TakeInboxItem(1, 2)', 'fail', 'pay'), self.BOTH[:1])

    def test_two_cod_payments_told_as_one_change_are_two_purchases(self):
        self.assertEqual(self.cod('TakeInboxItem(1, 1)', 'TakeInboxItem(2, 1)', '_money = _money - 700', 'pay'), self.BOTH)

    PLAIN = 'table.insert(_mail, {sender="C", subject="z", money=0, daysLeft=2, att={4306, 1}})'

    def test_a_refused_ordinary_mail_keeps_the_cod_mail_waiting_for_its_gold(self):
        self.assertEqual(self.cod(self.PLAIN, 'look', 'TakeInboxItem(1, 1)', 'TakeInboxItem(3, 1)', 'fail', 'pay'), self.BOTH[:1])

    def test_a_cod_mail_clicked_again_after_another_mail_left_is_one_purchase(self):
        self.assertEqual(self.cod(self.PLAIN, 'look', 'TakeInboxItem(1, 1)', 'table.remove(_mail, 3)', 'look', 'TakeInboxItem(1, 2)', 'pay',
                                  'TakeInboxItem(2, 1)', 'pay'), self.BOTH)

    def test_a_paid_cod_mail_still_shown_with_its_price_is_not_bought_again(self):
        self.assertEqual(self.cod('TakeInboxItem(1, 1)', 'pay', 'look', 'TakeInboxItem(1, 2)', 'TakeInboxItem(2, 1)', 'pay'), self.BOTH)

    def test_a_click_nobody_answered_is_forgotten(self):
        self.assertEqual(self.cod('TakeInboxItem(1, 1)', '_t = _t + 60', 'TakeInboxItem(1, 1)', 'fail', 'TakeInboxItem(2, 1)', 'pay'), self.BOTH[1:])

    def test_a_cod_mail_with_different_items_never_puts_its_price_on_one_of_them(self):
        self.lua.execute('_mail = {{sender="B", subject="x", money=0, daysLeft=2, cod=700, atts={{2589, 20}, {2770, 5}}}}')
        self.g.fire('MAIL_SHOW')
        self.lua.execute('TakeInboxItem(1, 1)')
        self.g.setmoney(self.lua.eval('_money - 700'))
        (row,) = self.rows()
        self.assertEqual((row[1], row[2], row[4], row[5]), ('cb', '0', '1', '700'))
        self.assertIn(', ', row[3])                                             # both names, so it is no item's name

    def test_an_unpaid_cod_mail_is_not_the_characters_property(self):
        self.lua.execute('_mail = {%s, {sender="B", subject="x", money=0, daysLeft=2, att={2589, 20}}}' % self.COD)
        self.g.fire('MAIL_SHOW')
        mail = self.lua.eval('PriceHeadDB.chars["Orakh Gorehowl"].mail') or self.lua.eval('PriceHeadDB.chars[next(PriceHeadDB.chars)].mail')
        self.assertEqual(dict(mail), {2589: 20})

    def test_profession_and_class_trainers_are_told_apart(self):
        self.lua.execute('BuyTrainerService(1)')
        self.g.setmoney(self.lua.eval('_money - 500'))
        self.lua.execute('function IsTradeskillTrainer() return true end; BuyTrainerService(2)')
        self.g.setmoney(self.lua.eval('_money - 90'))
        self.assertEqual([(r[1], r[5]) for r in self.rows()], [('tr', '500'), ('tp', '90')])

    def test_holdings_bank_account_bank_mail_and_variants(self):
        self.lua.execute('_bags = {[2770]=30,[19019]=1}; _links[19019] = "|Hitem:19019::::::::60::::2:6652:1472|h"')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.g.run_timers()
        self.lua.execute('_bank = {[6]={[765]=100},[12]={[2447]=40}}')
        self.g.fire('BANKFRAME_OPENED')
        self.g.run_timers()
        self.g.fire('BANKFRAME_CLOSED')
        self.lua.execute('_mail = {{sender="AH", subject="x", money=0, daysLeft=20, att={2589, 7}}}')
        self.g.fire('MAIL_SHOW')
        get = lambda path: self.lua.eval('PriceHeadDB.%s' % path)
        self.assertEqual((get('chars["Orakh Gorehowl"].bags[2770]'), get('chars["Orakh Gorehowl"].bags.v19019'), get('chars["Orakh Gorehowl"].bank[765]'),
                          get('chars["Orakh Gorehowl"].mail[2589]'), get('account[2447]')), (30, 1, 100, 7, 40))


    def test_character_records_its_faction(self):
        self.assertEqual(self.lua.eval('PriceHeadDB.chars["Orakh Gorehowl"].faction'), 'Horde')
        self.lua.execute('function UnitFactionGroup(u) return "Alliance" end')    # a login of another side
        self.g.fire('PLAYER_LOGIN')
        self.assertEqual(self.lua.eval('PriceHeadDB.chars["Orakh Gorehowl"].faction'), 'Alliance')
        self.lua.execute('function UnitFactionGroup(u) return "Neutral" end')     # a Pandaren before choosing
        self.g.fire('PLAYER_LOGIN')
        self.assertIsNone(self.lua.eval('PriceHeadDB.chars["Orakh Gorehowl"].faction'))

    def test_no_faction_when_the_client_has_no_faction_function_or_says_neutral(self):
        self.lua.execute('UnitFactionGroup = nil; PriceHeadDB.chars["Orakh Gorehowl"].faction = "Horde"')
        self.g.fire('PLAYER_LOGIN')                                               # nothing errors, the stale value goes
        self.assertIsNone(self.lua.eval('PriceHeadDB.chars["Orakh Gorehowl"].faction'))
        self.assertEqual(self.lua.eval('PriceHeadDB.chars["Orakh Gorehowl"].level'), 12)
        lua, g = R.boot()                                                         # a fresh state: "Neutral" on the first login
        lua.execute('function UnitFactionGroup(u) return "Neutral" end; PriceHeadDB.chars = {}')
        g.fire('PLAYER_LOGIN')
        self.assertIsNone(lua.eval('PriceHeadDB.chars["Orakh Gorehowl"].faction'))

    def test_file_records_its_region(self):
        self.assertEqual(self.lua.eval('PriceHeadDB.region'), 'eu')
        self.lua.execute('_region = 1')
        self.g.fire('PLAYER_LOGIN')
        self.assertEqual(self.lua.eval('PriceHeadDB.region'), 'us')
        self.lua.execute('_region = 99')
        self.g.fire('PLAYER_LOGIN')
        self.assertIsNone(self.lua.eval('PriceHeadDB.region'))
        self.lua.execute('GetCurrentRegion = nil; PriceHeadDB.region = "eu"')
        self.g.fire('PLAYER_LOGIN')
        self.assertIsNone(self.lua.eval('PriceHeadDB.region'))

    def test_bound_units_are_counted_apart_in_bags_and_bank(self):
        """0.15.0: the app hides what cannot be sold; a piece bound after being worn has an id that is sellable
        elsewhere, so the count of bound units per key is kept beside the holdings (the game's isBound)."""
        self.lua.execute('_bags = {}; _slots[1] = { { id = 15002, bound = true }, { id = 15002 }, { id = 2770, n = 5 },'
                         ' { id = 4306, n = 3, bound = true } }')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.g.run_timers()
        me = 'PriceHeadDB.chars["Orakh Gorehowl"]'
        get = lambda path: self.lua.eval(me + path)
        self.assertEqual((get('.bags[15002]'), get('.boundBags[15002]'), get('.boundBags[4306]'), get('.boundBags[2770]')),
                         (2, 1, 3, None))
        self.lua.execute('_slots[6] = { { id = 765, n = 4, bound = true }, { id = 765, n = 6 } }')
        self.g.fire('BANKFRAME_OPENED')
        self.g.run_timers()
        self.assertEqual((get('.bank[765]'), get('.boundBank[765]')), (10, 4))

    def test_nothing_bound_is_an_empty_table_not_a_missing_one(self):
        """A missing boundBags means "an addon before 0.15.0 wrote this" (the app then knows nothing about binding)."""
        self.lua.execute('_bags = {[2770]=30}')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.g.run_timers()
        self.assertEqual(self.lua.eval('next(PriceHeadDB.chars["Orakh Gorehowl"].boundBags)'), None)
        self.assertIsNotNone(self.lua.eval('PriceHeadDB.chars["Orakh Gorehowl"].boundBags'))

    def test_the_client_vendor_price_of_items_it_sees_is_kept_with_when(self):
        self.lua.execute('_bags = {[2770]=30,[19019]=1}; _links[19019] = "|Hitem:19019::::::::60::::2:6652:1472|h"')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.g.run_timers()
        get = lambda path: self.lua.eval('PriceHeadDB.sell%s' % path)
        self.assertEqual((get('[2770][1]'), get('[2770][2]'), get('[2770][3]')), (10, 1000000, 1000000))
        self.assertIsNone(get('[19019]'))                     # a variant is not a plain item
        self.lua.execute('_t = _t + 60')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.g.run_timers()
        self.assertEqual((get('[2770][1]'), get('[2770][2]'), get('[2770][3]')), (10, 1000000, 1000060))
        # a hotfix: the client now answers another price, which starts a new "since"
        self.lua.execute('local f = C_Item.GetItemInfo; C_Item.GetItemInfo = function(id) if id == 2770 then '
                         'return "n", "l", 1, 1, 1, "c", "s", 20, "", 0, 4 end return f(id) end; _t = _t + 60')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.g.run_timers()
        self.assertEqual((get('[2770][1]'), get('[2770][2]'), get('[2770][3]')), (4, 1000120, 1000120))

    def test_every_kept_vendor_price_is_asked_again_after_a_login(self):
        # 0.19.0 (9 Dec 2026): a hotfix cut Golem Heart's vendor price 2g 50s -> 50s; the price kept on 5 Dec stayed,
        # because a price was only refreshed when the item was seen again. Now each login asks the client again.
        self.lua.execute('PriceHeadDB.sell = {[2770] = {25000, 1, 2}, [2589] = {13, 1, 2}}; _t = _t + 100')
        self.g.fire('PLAYER_LOGIN')
        while self.lua.eval('#_timers') > 0:
            self.g.run_timers()
        get = lambda path: self.lua.eval('PriceHeadDB.sell%s' % path)
        self.assertEqual((get('[2770][1]'), get('[2770][2]'), get('[2770][3]')), (10, 1000100, 1000100))   # new price
        self.assertEqual((get('[2589][1]'), get('[2589][2]'), get('[2589][3]')), (13, 1, 1000100))         # same: checked

    def test_an_unloaded_item_is_asked_for_and_read_when_it_loads(self):
        self.lua.execute('_asked = {}; C_Item.RequestLoadItemDataByID = function(id) _asked[#_asked + 1] = id end; '
                         '_loaded = false; local f = C_Item.GetItemInfo; '
                         'C_Item.GetItemInfo = function(id) if id == 273127 and not _loaded then return nil end '
                         'if id == 273127 then return "n", "l", 1, 1, 1, "c", "s", 20, "", 0, 5000 end return f(id) end; '
                         'PriceHeadDB.sell = {[273127] = {25000, 1, 2}}; _t = _t + 100')
        self.g.fire('PLAYER_LOGIN')
        while self.lua.eval('#_timers') > 0:
            self.g.run_timers()
        self.assertEqual(self.lua.eval('_asked[1]'), 273127)
        self.assertEqual(self.lua.eval('PriceHeadDB.sell[273127][1]'), 25000)        # not loaded yet: kept as it was
        self.lua.execute('_loaded = true')
        self.g.fire('ITEM_DATA_LOAD_RESULT', 2770, True)                              # another item: nothing
        self.assertEqual(self.lua.eval('PriceHeadDB.sell[273127][1]'), 25000)
        self.g.fire('ITEM_DATA_LOAD_RESULT', 273127, True)
        self.assertEqual((self.lua.eval('PriceHeadDB.sell[273127][1]'), self.lua.eval('PriceHeadDB.sell[273127][2]')),
                         (5000, 1000100))

    def test_an_item_the_client_has_not_loaded_gives_no_vendor_price(self):
        self.lua.execute('C_Item.GetItemInfo = function(id) return nil end; _bags = {[2770]=30}')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.g.run_timers()
        self.assertIsNone(self.lua.eval('PriceHeadDB.sell and PriceHeadDB.sell[2770]'))

    def test_empty_reading_at_logout_keeps_the_last_real_holdings(self):
        self.lua.execute('_bags = {[2770]=30}')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.g.run_timers()
        self.lua.execute('_bags = {}; _money = 0')                              # what the client answers during logout / reload
        self.g.fire('PLAYER_LOGOUT')
        get = lambda path: self.lua.eval('PriceHeadDB.%s' % path)
        self.assertEqual((get('chars["Orakh Gorehowl"].bags[2770]'), get('chars["Orakh Gorehowl"].money') > 0), (30, True))

    def test_mail_without_invoice_data_yet_is_looked_at_again(self):
        self.lua.execute('_mail = {{sender="AH", subject="s", money=7600, daysLeft=29.5, invoice=nil, hide=true}}')
        self.g.fire('MAIL_SHOW')
        self.assertEqual(self.rows(), [])
        self.lua.execute('_mail[1].invoice = {type="seller",name="Copper Ore",player="B",bid=8000,buyout=8000,deposit=300,cut=400,count=20}; _mail[1].hide = nil')
        self.g.fire('MAIL_INBOX_UPDATE')
        self.assertEqual([r[1] for r in self.rows()], ['as'])


    def test_invoice_is_read_even_when_the_text_says_it_is_not_one(self):
        self.lua.execute('_mail = {{sender="Auction House", subject="Auction won: Linen Cloth", money=0, daysLeft=29.5, flagfalse=true, link="|Hitem:2589::|h",'
                         ' invoice={type="buyer",name="Linen Cloth",player="S",bid=100,buyout=100,deposit=0,cut=0,count=1}}}')
        self.g.fire('MAIL_SHOW')
        self.assertEqual([(r[1], r[2], r[4], r[5]) for r in self.rows()], [('ab', '2589', '1', '100')])

    def test_mail_subject_is_the_fallback_when_there_is_no_invoice_data(self):
        self.lua.execute('_mail = {{sender="Auction House", subject="Auction won: Linen Cloth", money=0, daysLeft=29.5, att={2589, 5}},'
                         '{sender="Auction House", subject="Auction successful: Copper Ore", money=7600, daysLeft=29.5}}')
        self.g.fire('MAIL_SHOW')
        self.g.fire('MAIL_INBOX_UPDATE')
        self.assertEqual([(r[1], r[2], r[3], r[4], r[5]) for r in self.rows()], [('ab', '2589', 'Linen Cloth', '5', '0'), ('as', '2770', 'Copper Ore', '0', '7600')])

    def test_expired_and_cancelled_auctions_are_logged_with_the_time_the_mail_was_sent(self):
        self.lua.execute('_mail = {{sender="Auction House", subject="Auction expired: Linen Cloth", money=0, daysLeft=29.5, att={2589, 5}},'
                         '{sender="Auction House", subject="Auction cancelled: Copper Ore", money=0, daysLeft=30, att={2770, 20}},'
                         '{sender="Auction House", subject="Auction expired: Copper Ore", money=0, daysLeft=29}}')   # item already taken
        for ev in ('MAIL_SHOW', 'MAIL_INBOX_UPDATE', 'MAIL_INBOX_UPDATE'):
            self.g.fire(ev)
        rows = [(r[1], r[2], r[3], r[4], r[5], int(r[7])) for r in self.rows()]
        t = self.lua.eval('_t')
        self.assertEqual(rows, [('ae', '2589', 'Linen Cloth', '5', '0', t - 43200), ('ac', '2770', 'Copper Ore', '20', '0', t)])

    def test_closing_the_mailbox_logs_how_many_mails_it_showed_and_how_many_wait_on_the_server(self):
        # 0.25.0 (21 Dec, Retail): over 50 mails the game shows 50 and keeps the rest on the server; the app took the box
        # for read and left 28 posts unpaid. The `mb` line says whether the box was shown whole when it was closed.
        self.lua.execute('_mail = {{sender="Auction House", subject="Auction successful: Copper Ore", money=7600, daysLeft=29.5}}; '
                         '_mail_total = 64')
        self.g.fire('MAIL_SHOW')
        self.g.fire('MAIL_INBOX_UPDATE')
        self.lua.execute('_mail_total = 1')
        self.g.fire('MAIL_INBOX_UPDATE')
        self.g.fire('MAIL_CLOSED')
        self.g.fire('MAIL_CLOSED')                                       # a second close without a look logs nothing
        mb = [(r[1], r[2], r[3], r[4], r[5]) for r in self.rows() if r[1] == 'mb']
        self.assertEqual(mb, [('mb', '0', '', '1', '1')])               # shown 1, on the server 1: the box was whole

    def test_a_box_closed_with_mails_still_on_the_server_says_so(self):
        self.lua.execute('_mail = {}; _mail_total = 12')
        self.g.fire('MAIL_SHOW')
        self.g.fire('MAIL_CLOSED')
        self.assertEqual([(r[1], r[4], r[5]) for r in self.rows()], [('mb', '0', '12')])

    def test_the_mailbox_line_is_no_news_to_save(self):
        self.lua.execute('_mail = {}')
        self.g.fire('MAIL_SHOW')
        self.g.fire('MAIL_CLOSED')
        self.assertEqual(self.lua.eval('PriceHead.unsaved()'), 0)

    def test_a_returned_lot_of_several_stacks_counts_every_attachment(self):
        # 25 Stonescale Eel cancelled come back as one mail with 20 + 5 (11 Dec: only the 20 were logged)
        self.lua.execute('_mail = {{sender="Auction House", subject="Auction cancelled: Stonescale Eel (25)", money=0, daysLeft=30,'
                         ' atts={{13422, 20}, {13422, 5}}},'
                         '{sender="Auction House", subject="Auction won: Linen Cloth", money=0, daysLeft=29.5, atts={{2589, 20}, {2589, 3}}}}')
        for ev in ('MAIL_SHOW', 'MAIL_INBOX_UPDATE'):
            self.g.fire(ev)
        self.assertEqual(sorted((r[1], r[2], r[4]) for r in self.rows()), [('ab', '2589', '23'), ('ac', '13422', '25')])

    def test_professions_are_recorded_by_skill_line_and_survive_an_empty_reading(self):
        self.lua.execute('function GetProfessions() return 3, nil, nil, 5, 2 end '
                         'function GetProfessionInfo(i) return "n", "i", i * 10, 300, 0, 0, ({[2]=185,[3]=171,[5]=356})[i] end')
        self.g.fire('PLAYER_ENTERING_WORLD'); self.g.run_timers()
        self.assertEqual(self.lua.eval('PriceHeadDB.chars["Orakh Gorehowl"] and 1 or 0') + self.lua.eval('PriceHeadDB.chars[next(PriceHeadDB.chars)].prof[171]'), 1 + 30)
        self.lua.execute('function GetProfessions() return nil end')
        self.g.fire('PLAYER_LOGOUT')
        self.assertEqual(self.lua.eval('PriceHeadDB.chars[next(PriceHeadDB.chars)].prof[185]'), 20)

    def test_professions_fall_back_to_skill_names(self):
        self.lua.execute('function GetNumSkillLines() return 2 end '
                         'function GetSkillLineInfo(i) if i == 1 then return "Professions", true end return "Cooking", false, 0, 75 end')
        self.g.fire('PLAYER_ENTERING_WORLD'); self.g.run_timers()
        self.assertEqual(self.lua.eval('PriceHeadDB.chars[next(PriceHeadDB.chars)].profNames.Cooking'), 75)

    get = lambda self, path: self.lua.eval('PriceHeadDB.%s' % path)

    def test_bank_tabs_are_asked_from_the_game_like_bagbrother_does(self):
        # Forever / modern client: purchased tabs from C_Bank.FetchPurchasedBankTabData, the tab id is the container id
        self.lua.execute('Enum.BankType = {Character = 0, Account = 2}; '
                         'C_Bank = {FetchPurchasedBankTabData = function(t) if t == 0 then return {{ID = 6}, {ID = 7}} end return {} end}; '
                         '_bank = {[6] = {[2840] = 200}, [7] = {[2835] = 40}}')
        self.g.fire('BANKFRAME_OPENED')
        self.assertEqual((self.get('chars["Orakh Gorehowl"].bank[2840]'), self.get('chars["Orakh Gorehowl"].bank[2835]')), (200, 40))

    def test_bank_survives_closing_the_window_and_a_new_login(self):
        self.lua.execute('_bank = {[6] = {[2840] = 225}}')
        self.g.fire('BANKFRAME_OPENED')
        self.lua.execute('_bank = {}')                       # after closing the client gives no bank answer
        self.g.fire('BANKFRAME_CLOSED')
        self.g.fire('BAG_UPDATE_DELAYED'); self.g.run_timers()
        self.g.fire('PLAYER_LOGIN')                          # /reload or a new login
        self.g.fire('PLAYER_ENTERING_WORLD'); self.g.run_timers()
        self.assertEqual(self.get('chars["Orakh Gorehowl"].bank[2840]'), 225)

    def test_a_deposit_while_the_bank_is_open_is_seen(self):
        self.lua.execute('_bank = {[6] = {[2840] = 200}}')
        self.g.fire('BANKFRAME_OPENED')
        self.lua.execute('_bank = {[6] = {[2840] = 210}}')
        self.g.fire('PLAYERBANKSLOTS_CHANGED'); self.g.run_timers()
        self.assertEqual(self.get('chars["Orakh Gorehowl"].bank[2840]'), 210)

    def reload(self):
        """A /reload: the addon runs again with the saved PriceHeadDB (and a fresh per-session mail cache)."""
        self.ns = R.load_addon(self.lua)
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.g.fire('PLAYER_LOGIN')

    def test_a_mail_read_without_the_buyer_and_again_with_him_is_one_sale(self):
        # 0.11.11: in the game the invoice came first without the buyer's name and, after a reload a second later, with
        # it; the name was part of the key, so the sale was logged twice (21 of 307 Forever trades, 14 Nov 2026)
        self.lua.execute('_mail = {{sender="AH", subject="s", money=760, daysLeft=29.5, invoice={type="seller",name="Copper Ore",player="",bid=800,buyout=800,deposit=100,cut=40,count=1}}}')
        self.g.fire('MAIL_SHOW')
        self.reload()
        self.lua.execute('_t = _t + 2; _mail[1].invoice.player = "Drath"')
        self.g.fire('MAIL_SHOW')
        self.assertEqual([r[1] for r in self.rows()], ['as'])

    def test_a_mail_logged_by_an_older_version_with_the_buyer_is_not_logged_again(self):
        self.lua.execute('_mail = {{sender="AH", subject="s", money=760, daysLeft=29.5, invoice={type="seller",name="Copper Ore",player="Drath",bid=800,buyout=800,deposit=100,cut=40,count=1}}}')
        minute = int(self.lua.eval('math.floor((_t + 29.5 * 86400) / 60)'))
        self.lua.execute('PriceHeadDB.seen["seller:Copper Ore:Drath:800:100:40:1:%d"] = _t - 60' % minute)
        self.g.fire('MAIL_SHOW')
        self.assertEqual(self.rows(), [])

    def test_two_identical_sales_are_two_entries_and_rereading_adds_none(self):
        sale = '{sender="AH", subject="Auction successful: Rough Stone", money=614, daysLeft=29.5, invoice={type="seller",name="Rough Stone",player="",bid=646,buyout=646,deposit=100,cut=32,count=38}}'
        self.lua.execute('_mail = {%s, %s}' % (sale, sale))
        for ev in ('MAIL_SHOW', 'MAIL_INBOX_UPDATE', 'MAIL_SHOW'):
            self.g.fire(ev)
        self.assertEqual([r[1] for r in self.rows()], ['as', 'as'])
        self.lua.execute('table.remove(_mail, 1)')            # the player takes one: still two entries, no new one
        self.g.fire('MAIL_INBOX_UPDATE')
        self.lua.execute('_t = _t + 3')
        self.g.fire('MAIL_SHOW')
        self.assertEqual(len(self.rows()), 2)

    def test_a_third_identical_sale_arriving_later_is_added(self):
        sale = '{sender="AH", subject="Auction successful: Rough Stone", money=614, daysLeft=29.5, invoice={type="seller",name="Rough Stone",player="",bid=646,buyout=646,deposit=100,cut=32,count=38}}'
        self.lua.execute('_mail = {%s}' % sale)
        self.g.fire('MAIL_SHOW')
        self.lua.execute('table.insert(_mail, %s)' % sale)
        self.g.fire('MAIL_INBOX_UPDATE')
        self.assertEqual(len(self.rows()), 2)

    def test_old_dedupe_keys_from_0_1_0_still_count_as_logged(self):
        self.lua.execute('_mail = {{sender="AH", subject="s", money=7600, daysLeft=29.5, invoice={type="seller",name="Copper Ore",player="B",bid=8000,buyout=8000,deposit=300,cut=400,count=20}}}')
        minute = '%d' % ((1000000 + 29.5 * 86400) // 60)
        self.lua.execute('PriceHeadDB.seen["seller:Copper Ore:B:8000:300:400:20:%s"] = _t; PriceHeadDB.seenN = nil' % minute)
        self.g.fire('MAIL_SHOW')
        self.assertEqual(self.rows(), [])


    # ------------------------------------------------------------ the save reminder (0.4.0)
    def sale(self):
        self.lua.execute('_mail = {{sender="AH", subject="s", money=7600, daysLeft=29.5, invoice={type="seller",name="Copper Ore",player="B",bid=8000,buyout=8000,deposit=300,cut=400,count=20}}}')
        self.g.fire('MAIL_SHOW')

    def shown(self):
        return bool(self.lua.eval('PriceHead.promptShown()'))

    def popup(self):
        self.lua.execute('SlashCmdList["PRICEHEAD"]("reminder popup")')

    def test_closing_the_mailbox_with_new_entries_offers_a_save_and_the_button_reloads(self):
        self.popup()
        self.g.fire('MAIL_SHOW')
        self.g.fire('MAIL_CLOSED')
        self.assertFalse(self.shown())                                  # nothing new: no plate
        self.sale()
        self.g.fire('MAIL_CLOSED')
        self.assertTrue(self.shown())
        self.assertEqual(self.lua.eval('PriceHead.unsaved()'), 1)
        self.lua.execute('PriceHead.save()')
        self.assertEqual(self.lua.eval('_reloads'), 1)

    def test_never_in_combat_or_an_instance_it_comes_back_after(self):
        self.popup()
        self.lua.execute('_combat = true')
        self.sale()
        self.g.fire('MAIL_CLOSED')
        self.assertFalse(self.shown())
        self.lua.execute('_combat = false')
        self.g.fire('PLAYER_REGEN_ENABLED')
        self.assertTrue(self.shown())
        self.lua.execute('PriceHead.later(); _instance = true; _t = _t + 1801')
        self.lua.execute('_bags = {[2770]=30}')
        self.g.fire('MERCHANT_SHOW')
        self.lua.execute('_bags = {[2770]=10}')
        self.g.setmoney(self.lua.eval('_money') + 2000)
        self.g.fire('MERCHANT_CLOSED')
        self.assertFalse(self.shown())                                  # in an instance
        self.lua.execute('_instance = false')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.assertTrue(self.shown())

    def test_later_waits_for_something_new_and_the_reminder_can_be_switched_off(self):
        self.popup()
        self.sale()
        self.g.fire('MAIL_CLOSED')
        self.lua.execute('PriceHead.later()')
        self.assertFalse(self.shown())
        self.g.fire('MAIL_CLOSED')
        self.assertFalse(self.shown())                                  # nothing new since "Later"
        self.lua.execute('SlashCmdList["PRICEHEAD"]("prompt off")')
        self.lua.execute('_mail[2] = {sender="AH", subject="s2", money=500, daysLeft=29.4, invoice={type="seller",name="Copper Ore",player="C",bid=600,buyout=600,deposit=10,cut=30,count=1}}')
        self.g.fire('MAIL_SHOW')
        self.g.fire('MAIL_CLOSED')
        self.assertFalse(self.shown())
        self.assertEqual(self.lua.eval('PriceHeadDB.opt.save'), 'off')
        self.lua.execute('SlashCmdList["PRICEHEAD"]("save")')
        self.assertEqual(self.lua.eval('_reloads'), 1)

    def test_the_time_of_the_write_is_kept(self):
        self.lua.execute('_t = 1234567')
        self.g.fire('PLAYER_LOGOUT')
        self.assertEqual(self.lua.eval('PriceHeadDB.savedAt'), 1234567)

    # ------------------------------------------------------------ tooltip lines from the app (0.5.0)
    def lines(self, item_id, link=None):
        """The FMI lines as plain tuples: coin icons read as g/s/c, colour codes dropped."""
        import re
        def plain(v):
            v = re.sub(r'\|TInterface\\MoneyFrame\\UI-(Gold|Silver|Copper)Icon[^|]*\|t', lambda m: m.group(1)[0].lower(), v)
            return re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', v)
        t = self.lua.eval('PriceHead.tooltipLines')(item_id, link)
        return [tuple(plain(v) for v in (l[1], l[2]) if v is not None) for l in t.values()]

    def app_data(self, at_offset=0):
        self.lua.execute('_t = 2000000; PriceHeadAppData = {["v"] = 1, ["house"] = "Horde #113", ["region"] = "EU", ["at"] = %d, '
                         '["items"] = {[2770] = {12550, 11000, 300, 3, 41.5}, [2589] = {50, 49, 12, 0}}, ["watch"] = {[2770] = true}, '
                         '["sold"] = {[2770] = {11900, 2000000 - 7200}}, ["bought"] = {[2589] = {45, 2000000 - 600}}}' % (2000000 - at_offset))

    def test_market_lowest_demand_own_trades_and_the_watch_mark(self):
        self.app_data()
        # 0.15.0: Price with the app's age, your newest trade
        self.assertEqual(self.lines(2770), [('PH Price (1 min ago)', '1g 25s 50c'), ('PH You sold (2 h ago)', '1g 19s')])
        self.assertEqual(self.lines(2589), [('PH Price (1 min ago)', '50c'), ('PH You bought (10 min ago)', '45c')])
        self.assertEqual(self.lines(999), [('PH Not seen on the AH (1 min ago)',)])
        self.lua.execute('PriceHeadAppData["items"][2770][6] = -6; PriceHeadAppData["items"][2589][6] = 1')
        self.assertEqual(self.lines(2770)[0], ('PH Price (1 min ago)', '1g 25s 50c -6%'))
        self.assertEqual(self.lines(2589)[0], ('PH Price (1 min ago)', '50c'))                 # under 1s: no percent

    def test_a_variant_gets_no_price_of_the_plain_item(self):
        self.app_data()
        got = self.lines(2770, '|cffffffff|Hitem:2770::::::1234:::::|h[Copper Ore]|h|r')
        self.assertFalse([l for l in got if l[0].startswith('PH Price')])
        self.assertIn(('PH You sold (2 h ago)', '1g 19s'), got)                     # own trades still shown

    def test_a_suffix_variant_gets_its_own_price_by_name(self):
        self.app_data()
        self.lua.execute('PriceHeadAppData["vn"] = {["Aboriginal Vest of the Eagle"] = {9000, 8000, 3}}; '
                         'C_Item.GetItemInfo = function(x) if type(x) == "string" then return x:match("%[(.-)%]") end return "n" end')
        got = self.lines(14121, '|cff1eff00|Hitem:14121::::::1234:::::|h[Aboriginal Vest of the Eagle]|h|r')
        self.assertEqual(got[0], ('PH Price (1 min ago)', '90s · 3 listed'))     # 0.22.0: its units listed
        # 8e: another suffix the app does not have: the range of the ones it has
        self.assertEqual(self.lines(14121, '|cff1eff00|Hitem:14121::::::1235:::::|h[Aboriginal Vest of the Bear]|h|r'),
                         [('PH Any suffix (1 min ago)', '80s · 3 listed')])   # 0.22.0: was "Similar"

    def test_the_default_bonus_id_is_not_a_variant_a_real_bonus_is(self):
        v = self.lua.eval('PriceHead.isVariant')
        self.assertFalse(v('|cffffffff|Hitem:3577::::::::42:1491:::1:3524::::::|h[Gold Bar]|h|r'))
        self.assertTrue(v('|cffffffff|Hitem:3577::::::::42:1491:::1:6652::::::|h[Gold Bar]|h|r'))
        self.assertTrue(v('|cffffffff|Hitem:3577:15:::::::42|h[Gold Bar]|h|r'))           # an enchant

    def test_a_recipe_tooltip_with_the_link_of_the_made_item_gets_the_recipe_price(self):
        self.app_data()
        self.lua.execute('_tt = {lines = {}, AddDoubleLine = function(self, a, b) table.insert(self.lines, a) end, AddLine = function(self, a) table.insert(self.lines, a) end}')
        self.lua.eval('PriceHead.addLines')(self.lua.eval('_tt'), 2770, '|cffffffff|Hitem:3577::::::::42:1491:::1:6652::::::|h[Gold Bar]|h|r')
        got = list(self.lua.eval('_tt.lines').values())
        self.assertIn('PH Price (1 min ago)', got)                                    # the made item's (variant) link is ignored

    def test_old_prices_say_so_and_the_lines_can_be_switched_off(self):
        self.app_data(at_offset=8 * 3600)
        self.assertEqual(self.lines(2770)[0], ('PH Price (8 h ago)', '1g 25s 50c'))   # the age without colour
        self.assertEqual(self.lua.eval('PriceHead.tooltipLines')(2770, None)[1][1], 'PH Price (8 h ago)')
        self.lua.execute('SlashCmdList["PRICEHEAD"]("tooltip off")')
        self.assertEqual(self.lines(2770), [])

    # ------------------------------------------------------------ 0.13.0: your disenchants
    def de_setup(self, salvager=False):
        # a green leather piece (id 4243, quality 2, item level 20, armour class 4) and a blue sword (id 4000, class 2)
        self.lua.execute('''
          _bags = {[4243] = 1, [4000] = 1}
          _aura = %s
          _targeting = false
          C_UnitAuras = { GetPlayerAuraBySpellID = function(id) if id == 1283701 and _aura then return {} end end }
          function SpellIsTargeting() return _targeting end
          C_Container.UseContainerItem = function(bag, slot) end
          local info = C_Item.GetItemInfo
          C_Item.GetItemInfo = function(id)
            if id == 4243 then return "Fine Leather Gloves", "l", 2, 20, 15, "Armor", "Leather", 1, "", 0, 100, 4 end
            if id == 4000 then return "Sword", "l", 3, 30, 25, "Weapon", "Sword", 1, "", 0, 300, 2 end
            return info(id)
          end
          _loot = {}
          function GetNumLootItems() return #_loot end
          function GetLootSlotLink(i) return _loot[i] and ("|Hitem:" .. _loot[i][1] .. "::|h[x]|h") end
          function GetLootSlotInfo(i) return 0, "x", _loot[i] and _loot[i][2] end
        ''' % ('true' if salvager else 'false'))
        self.g.fire('PLAYER_LOGIN')                               # the addon hooks UseContainerItem at login

    def cast(self, consume=None, loot=((10940, 2),), aura_after=None, guid='G1'):
        g = self.g
        g.fire('UNIT_SPELLCAST_SENT', 'player', '', guid, 13262)
        if consume:
            self.lua.execute('_bags[%d] = nil' % consume)
        if aura_after is not None:
            self.lua.execute('_aura = %s' % ('true' if aura_after else 'false'))
        g.fire('UNIT_SPELLCAST_SUCCEEDED', 'player', guid, 13262)
        self.lua.execute('_loot = {' + ','.join('{%d, %d}' % m for m in loot) + '}')
        g.fire('LOOT_READY')
        g.fire('LOOT_OPENED')                                     # both fire in the game: one record

    def de_rows(self):
        n = int(self.lua.eval('PriceHeadDB.de and #PriceHeadDB.de or 0'))
        return [self.lua.eval('PriceHeadDB.de[%d]' % (i + 1)).split('|') for i in range(n)]

    def test_a_disenchant_of_the_clicked_item_is_recorded_once_with_what_came_out(self):
        self.de_setup()
        self.lua.execute('_targeting = true; C_Container.UseContainerItem(0, 1); _targeting = false')   # the slot of 4243 or 4000
        clicked = int(self.lua.eval('C_Container.GetContainerItemInfo(0, 1).itemID'))
        self.cast(loot=((10940, 2), (10938, 1)))
        rows = self.de_rows()
        self.assertEqual(len(rows), 1)
        ts, item, quality, level, cls, salv, mats, who = rows[0]
        self.assertEqual((int(item), salv, mats, who), (clicked, '0', '10938:1,10940:2', 'Orakh Gorehowl'))
        self.assertEqual((quality, level, cls), ('2', '20', '4') if clicked == 4243 else ('3', '30', '2'))

    def test_loot_before_the_success_event_and_another_spell_id_by_name(self):
        self.de_setup()
        self.lua.execute('C_Spell = { GetSpellName = function(id) if id == 13262 or id == 1300000 then return "Disenchant" end return "Other" end }')
        g = self.g
        g.fire('UNIT_SPELLCAST_SENT', 'player', '', 'G9', 1300000)   # a client with its own id for Disenchant
        self.lua.execute('_bags[4243] = nil; _loot = {{10940, 1}}')
        g.fire('LOOT_READY'); g.fire('LOOT_OPENED')                  # the loot window first
        g.fire('UNIT_SPELLCAST_SUCCEEDED', 'player', 'G9', 1300000)  # then the success: no second record
        self.lua.execute('_loot = {}')
        self.assertEqual([(r[1], r[6]) for r in self.de_rows()], [('4243', '10940:1')])
        g.fire('UNIT_SPELLCAST_SENT', 'player', '', 'G10', 7777)     # another spell: nothing
        self.lua.execute('_loot = {{2589, 1}}'); g.fire('LOOT_READY')
        self.assertEqual(len(self.de_rows()), 1)

    def test_bags_that_update_after_the_loot_still_give_the_item(self):
        self.de_setup()
        self.g.fire('UNIT_SPELLCAST_SENT', 'player', '', 'G1', 13262)
        self.g.fire('UNIT_SPELLCAST_SUCCEEDED', 'player', 'G1', 13262)
        self.lua.execute('_loot = {{10940, 2}}')
        self.g.fire('LOOT_READY')                                    # the gloves are still in the bags
        self.assertEqual(self.de_rows(), [])
        self.lua.execute('_bags[4243] = nil')
        self.g.run_timers()
        self.assertEqual([r[1] for r in self.de_rows()], ['4243'])

    def test_without_a_click_the_item_that_left_the_bags_is_taken(self):
        self.de_setup(salvager=True)
        self.cast(consume=4243)
        self.assertEqual([(r[1], r[5], r[6]) for r in self.de_rows()], [('4243', '1', '10940:2')])

    def test_two_items_gone_or_an_aura_that_changed_mid_cast_teach_nothing_wrong(self):
        self.de_setup()
        self.lua.execute('_bags[4243] = nil; _bags[4000] = nil')  # both gone before the cast was even sent: no candidate
        self.cast()
        self.assertEqual(self.de_rows(), [])
        self.de_setup()
        self.cast(consume=4243, aura_after=True)                  # Salvager came on during the cast
        self.assertEqual([r[5] for r in self.de_rows()], ['?'])

    def test_other_spells_and_loot_without_a_disenchant_are_ignored(self):
        self.de_setup()
        self.g.fire('UNIT_SPELLCAST_SENT', 'player', '', 'G9', 2366)
        self.g.fire('UNIT_SPELLCAST_SUCCEEDED', 'player', 'G9', 2366)
        self.lua.execute('_loot = {{2447, 1}}')
        self.g.fire('LOOT_OPENED')
        self.assertEqual(self.de_rows(), [])

    def test_the_tooltip_says_what_disenchanting_gives_and_how_much_over_the_lowest_lot(self):
        self.app_data()
        self.lua.execute('PriceHeadAppData["items"][4243] = {900, 800, 4, 1}; PriceHeadAppData["de"] = {[4243] = {1250, 1}, [4244] = {300, 0}}')
        self.assertIn(('PH Expected Disenchant Value', '~12s 50c'), self.lines(4243))      # green: beats 9s after the cut
        self.assertIn(('PH Expected Disenchant Value', '3s+'), self.lines(4244))
        self.assertFalse([l for l in self.lines(2770) if l[0] == 'PH Expected Disenchant Value'])

    def test_without_app_data_nothing_is_added(self):
        self.lua.execute('PriceHeadAppData = nil')
        self.assertEqual(self.lines(2770), [])

    # ------------------------------------------------------------ live auction prices you see (0.6.0)
    AH = ('C_AuctionHouse = {'
          ' GetBrowseResults = function() return _browse end,'
          ' GetNumCommoditySearchResults = function(id) return #(_comm[id] or {}) end,'
          ' GetCommoditySearchResultInfo = function(id, i) return _comm[id][i] end,'
          ' GetNumItemSearchResults = function(k) return #(_items[k.itemID] or {}) end,'
          ' GetItemSearchResultInfo = function(k, i) return _items[k.itemID][i] end }')

    def live(self, item_id):
        v = self.lua.eval('PriceHead.live')(item_id)
        return None if v is None else (v[1], v[2], v[3])

    def test_browse_commodity_and_item_results_are_kept_variants_are_not(self):
        self.lua.execute(self.AH)
        self.lua.execute('_t = 3000000; _browse = {{itemKey = {itemID = 2770, itemLevel = 10, itemSuffix = 0, battlePetSpeciesID = 0}, minPrice = 120, totalQuantity = 340},'
                         '{itemKey = {itemID = 15000, itemLevel = 30, itemSuffix = 1234, battlePetSpeciesID = 0}, minPrice = 999, totalQuantity = 1}}')
        self.g.fire('AUCTION_HOUSE_BROWSE_RESULTS_UPDATED')
        self.assertEqual(self.live(2770), (120, 340, 3000000))
        self.assertIsNone(self.live(15000))                                 # a suffix variant
        self.lua.execute('_t = 3000060; _comm = {[2770] = {{unitPrice = 118, quantity = 20}, {unitPrice = 125, quantity = 300}}}')
        self.g.fire('COMMODITY_SEARCH_RESULTS_UPDATED', 2770)
        self.assertEqual(self.live(2770), (118, 320, 3000060))
        self.lua.execute('_items = {[2589] = {{buyoutAmount = 60, quantity = 10}, {buyoutAmount = 55, quantity = 1}, {bidAmount = 1, quantity = 1}}}')
        self.lua.execute('_key = {itemID = 2589, itemLevel = 5, itemSuffix = 0, battlePetSpeciesID = 0}')
        self.g.fire('ITEM_SEARCH_RESULTS_UPDATED', self.lua.eval('_key'))
        self.assertEqual(self.live(2589), (55, 11, 3000060))                 # the lowest buyout (already per unit); a bid-only lot left out

    def test_a_partly_loaded_search_keeps_its_price_but_no_quantity(self):
        # 0.21.0 (review): the tooltip shows the units listed; a search whose rows are not all loaded yet would undercount
        # them, so it keeps 0 (unknown) until the game says the results are complete
        self.lua.execute(self.AH)
        self.lua.execute('_t = 3000000; _full = false; C_AuctionHouse.HasFullItemSearchResults = function() return _full end; '
                         'C_AuctionHouse.HasFullCommoditySearchResults = function() return _full end; '
                         '_items = {[2589] = {{buyoutAmount = 55, quantity = 10}}}; '
                         '_key = {itemID = 2589, itemSuffix = 0, battlePetSpeciesID = 0}; '
                         '_comm = {[2770] = {{unitPrice = 118, quantity = 20}}}')
        self.g.fire('ITEM_SEARCH_RESULTS_UPDATED', self.lua.eval('_key'))
        self.g.fire('COMMODITY_SEARCH_RESULTS_UPDATED', 2770)
        self.assertEqual((self.live(2589), self.live(2770)), ((55, 0, 3000000), (118, 0, 3000000)))
        self.lua.execute('_full = true')
        self.g.fire('ITEM_SEARCH_RESULTS_UPDATED', self.lua.eval('_key'))
        self.g.fire('COMMODITY_SEARCH_RESULTS_UPDATED', 2770)
        self.assertEqual((self.live(2589), self.live(2770)), ((55, 10, 3000000), (118, 20, 3000000)))

    def test_live_item_price_is_the_buyout_per_unit(self):
        # 0.14.3: an item search result's buyoutAmount is already per unit
        self.lua.execute(self.AH)
        self.lua.execute('_t = 3000000; _items = {[2589] = {{buyoutAmount = 1500, quantity = 5}}}; _key = {itemID = 2589, itemSuffix = 0, battlePetSpeciesID = 0}')
        self.g.fire('ITEM_SEARCH_RESULTS_UPDATED', self.lua.eval('_key'))
        self.assertEqual(self.live(2589), (1500, 5, 3000000))

    def test_the_live_price_leads_the_tooltip_and_needs_no_app_data(self):
        self.lua.execute(self.AH)
        self.lua.execute('PriceHeadAppData = nil; _t = 3000000; _browse = {{itemKey = {itemID = 2770, itemSuffix = 0, battlePetSpeciesID = 0}, minPrice = 12550, totalQuantity = 340}}')
        self.g.fire('AUCTION_HOUSE_BROWSE_RESULTS_UPDATED')
        self.lua.execute('_t = 3000120')
        self.assertEqual(self.lines(2770), [('PH Price (2 min ago)', '1g 25s 50c')])
        self.app_data()                                                       # the app's data, older than the search
        self.lua.execute('_t = 3000120; _browse[1].minPrice = 11000'); self.g.fire('AUCTION_HOUSE_BROWSE_RESULTS_UPDATED')
        self.assertEqual(self.lines(2770)[0], ('PH Price (1 min ago)', '1g 10s'))      # what you searched is the freshest
        self.lua.execute('PriceHeadAppData["at"] = 3000120')                 # the app's data newer: its real price
        self.assertEqual(self.lines(2770)[0], ('PH Price (1 min ago)', '1g 25s 50c'))

    def test_live_prices_survive_a_reload_and_old_ones_hide(self):
        self.lua.execute(self.AH)
        self.lua.execute('_t = 3000000; _browse = {{itemKey = {itemID = 2770, itemSuffix = 0, battlePetSpeciesID = 0}, minPrice = 120, totalQuantity = 5}}')
        self.g.fire('AUCTION_HOUSE_BROWSE_RESULTS_UPDATED')
        self.g.fire('ADDON_LOADED', 'PriceHead')                             # the saved table is read again after a reload
        self.assertEqual(self.live(2770), (120, 5, 3000000))
        self.lua.execute('PriceHeadAppData = nil; _t = 3000000 + 7 * 3600')
        self.assertEqual(self.lines(2770), [('PH Price (7 h ago)', '1s 20c')])
        self.lua.execute('_t = 3000000 + 25 * 3600')
        self.assertEqual(self.lines(2770), [])                                # older than a day: hidden

    # ------------------------------------------------------------ the full scan another addon asked for (0.10.0)
    REPL = ('_repl = {}; C_AuctionHouse = C_AuctionHouse or {}; '
            'C_AuctionHouse.GetNumReplicateItems = function() return #_repl end; '
            'C_AuctionHouse.GetReplicateItemInfo = function(i) local r = _repl[i + 1]; '
            '  return "n", 1, r[2], 1, true, 1, 0, 0, 0, r[3], 0, false, nil, "o", "o", 0, r[1], true end; '
            'C_AuctionHouse.GetReplicateItemLink = function(i) return _repl[i + 1][4] end')

    def drain(self):
        for _ in range(200):
            if not len(self.lua.eval('_timers')):
                return
            self.g.run_timers()

    def replicate(self):
        """The auction house opens and the game answers the scan: one data event, then many while item info loads."""
        self.g.fire('AUCTION_HOUSE_SHOW')
        for _ in range(3):
            self.g.fire('REPLICATE_ITEM_LIST_UPDATE')
        self.drain()

    def scan(self, item_id):
        v = self.lua.eval('PriceHead.scan')(item_id)
        return None if v is None else (v[1], v[2], v[3])

    def test_a_finished_scan_draws_the_craft_line_with_the_new_prices(self):
        self.lua.execute(self.REPL)
        self.lua.execute('_t = 3000000; _repl = {{2770, 5, 550}}')
        self.reload()
        seen = []
        self.ns.CraftLine.update = lambda *a: seen.append(self.scan(2770)[0])
        self.replicate()
        self.assertEqual(seen, [110])

    def test_the_full_scan_is_read_once_lowest_per_unit_gear_left_out(self):
        self.lua.execute(self.REPL)
        self.lua.execute('_t = 3000000; _repl = {{2770, 20, 2400}, {2770, 5, 550}, {2589, 10, 0}, {2589, 2, 120},'
                         '{15000, 1, 9000, "|Hitem:15000::::::1234:::::|h"}, {15001, 1, 7000, "|Hitem:15001:::::::::::|h"}}')
        self.lua.execute('C_Item.GetItemInfoInstant = function(x) if x == 15000 or x == 15001 then return x, "Armor", "Mail", "", 0, 4, 3 end return x end')
        self.lua.execute('_reads = 0; local g = C_AuctionHouse.GetNumReplicateItems; C_AuctionHouse.GetNumReplicateItems = function() _reads = _reads + 1; return g() end')
        self.g.fire('REPLICATE_ITEM_LIST_UPDATE'); self.drain()
        self.assertIsNone(self.scan(2770))                              # not after opening the AH: not our answer
        self.g.fire('AUCTION_HOUSE_SHOW')
        for _ in range(50):
            self.g.fire('REPLICATE_ITEM_LIST_UPDATE')                   # once with the data, then while item info loads
        self.drain()
        self.assertEqual(self.lua.eval('_reads'), 1)                    # read once, not fifty times
        self.assertEqual(self.scan(2770), (110, 25, 3000000))           # 550 / 5, all 25 listed
        self.assertEqual(self.scan(2589), (60, 2, 3000000))             # a bid-only lot (buyout 0) left out
        self.assertIsNone(self.scan(15000))                             # weapons and armour are not read at all
        self.assertIsNone(self.scan(15001))
        self.assertEqual(self.lua.eval('PriceHeadDB.scan.faction'), 'Horde')   # 0.11.3: the side, for the app's price check
        self.assertTrue(self.lua.eval('PriceHeadDB.scan.char'))

    def test_gear_in_the_bags_is_read_by_variant_in_the_full_scan(self):
        # 8c: links only for the lots of weapon / armour ids that are in the bags (not bound), priced per variant name
        self.lua.execute(self.REPL)
        bear = '|cff1eff00|Hitem:15000::::::1001:::::|h[Mail Vest of the Bear]|h|r'
        eagle = '|cff1eff00|Hitem:15000::::::1002:::::|h[Mail Vest of the Eagle]|h|r'
        self.lua.execute('_t = 3000000; _repl = {{2770, 20, 2400}, {15000, 1, 9000, %r}, {15000, 1, 8000, %r}, '
                         '{15000, 1, 5000, %r}, {15001, 1, 7000, "|Hitem:15001:::::::::::|h[Plate Helm]|h"}, '
                         '{15002, 1, 6000, "|Hitem:15002:::::::::::|h[Bound Boots]|h"}}' % (bear, bear, eagle))
        self.lua.execute('C_Item.GetItemInfoInstant = function(x) if x == 15000 or x == 15001 or x == 15002 then '
                         'return x, "Armor", "Mail", "", 0, 4, 3 end return x end')
        self.lua.execute('_linked = {}; local g = C_AuctionHouse.GetReplicateItemLink; '
                         'C_AuctionHouse.GetReplicateItemLink = function(i) _linked[#_linked + 1] = i; return g(i) end')
        self.lua.execute('_slots[1] = { { id = 15000, link = %r }, { id = 15002, bound = true }, { id = 2770, n = 5 } }' % eagle)
        self.replicate()
        self.assertEqual(sorted(self.lua.eval('_linked').values()), [1, 2, 3])          # only the bag piece's lots
        self.assertEqual(self.scan(2770), (120, 20, 3000000))                          # plain items as before
        self.assertIsNone(self.scan(15000))                                            # gear is not a plain price
        g = self.lua.eval('PriceHeadDB.scan.gear[15000]')
        self.assertEqual(tuple(g['Mail Vest of the Bear'].values()), (8000, 2, 2))     # lowest, units, lots
        self.assertEqual(tuple(g['Mail Vest of the Eagle'].values()), (5000, 1, 1))
        self.assertIsNone(self.lua.eval('PriceHeadDB.scan.gear[15001]'))              # not in the bags: skipped
        self.assertIsNone(self.lua.eval('PriceHeadDB.scan.gear[15002]'))              # bound: cannot be sold
        self.assertTrue(self.lua.eval('PriceHeadDB.scan.gearIds[15000]'))             # looked for, even with no lots
        self.assertIsNone(self.lua.eval('PriceHeadDB.scan.gearIds[15001]'))
        said = self.lua.eval('_said[#_said]')
        self.assertIn('(1 items)', said)

    def test_a_big_scan_is_spread_over_frames_and_waits_out_combat(self):
        self.lua.execute(self.REPL)
        self.lua.execute('_t = 3000000; for i = 1, 4500 do _repl[i] = {2770, 1, 100 + i} end')
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.g.fire('REPLICATE_ITEM_LIST_UPDATE')                       # the first 1000 in this frame
        self.assertIsNone(self.scan(2770))
        self.lua.execute('_combat = true')
        for _ in range(30):
            self.g.run_timers()
        self.assertIsNone(self.scan(2770))                              # paused in combat
        self.lua.execute('_combat = false')
        self.drain()
        self.assertEqual(self.scan(2770), (101, 4500, 3000000))

    def test_a_line_when_done_and_a_closed_auction_house_cuts_nothing_into_the_saved_scan(self):
        # 0.11.4
        self.lua.execute(self.REPL)
        self.lua.execute('_t = 3000000; for i = 1, 4500 do _repl[i] = {2770, 1, 100 + i} end; '
                         'C_AuctionHouse.ReplicateItems = function() end')
        self.g.fire('AUCTION_HOUSE_SHOW')
        # 0.17.6: a line at once, before the game sends the lots
        said = [self.lua.eval('_said[%d]' % i) for i in range(1, int(self.lua.eval('#_said or 0')) + 1)]
        self.assertTrue(any('scanning. Keep the auction house open' in (x or '') for x in said), said)
        self.g.fire('REPLICATE_ITEM_LIST_UPDATE')
        self.drain()
        self.assertEqual(len([x for x in self.lua.eval('_said').values() if 'scan' in x]), 2)       # 0.29.0: one line at once, one when done
        said = self.lua.eval('_said[#_said]')
        self.assertIn('scan done, you can close the auction house|r (1 items)', said)
        # 0.11.5: closing the window while the game still holds the list: the read goes on and is saved
        self.lua.execute('_t = 3005000; for i = 1, 4500 do _repl[i] = {2589, 1, 50} end; PriceHeadDB.ownScanAt = 0')
        self.g.fire('AUCTION_HOUSE_CLOSED')
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.g.fire('REPLICATE_ITEM_LIST_UPDATE')
        self.g.fire('AUCTION_HOUSE_CLOSED')
        self.drain()
        self.assertEqual(self.scan(2589), (50, 4500, 3005000))
        # ... but when the list goes away with it, nothing of the cut scan is saved
        self.lua.execute('_t = 3010000; for i = 1, 4500 do _repl[i] = {2840, 1, 70} end; PriceHeadDB.ownScanAt = 0')
        self.g.fire('AUCTION_HOUSE_CLOSED')
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.g.fire('REPLICATE_ITEM_LIST_UPDATE')
        self.g.fire('AUCTION_HOUSE_CLOSED')
        self.lua.execute('_repl = {}')
        self.drain()
        self.assertIsNone(self.scan(2840))
        self.assertEqual(self.scan(2589), (50, 4500, 3005000))
        self.assertIn('went away before the scan was read', self.lua.eval('_said[#_said]'))

    def test_in_the_game_a_frame_reads_as_many_lots_as_fit_in_its_time(self):
        # 0.11.5: with debugprofilestop (the game's clock in ms) the read is bound by time, not by 1000 lots
        self.lua.execute(self.REPL)
        self.lua.execute('_t = 3000000; for i = 1, 4500 do _repl[i] = {2770, 1, 100 + i} end')
        self.lua.execute('_ms = 0; debugprofilestop = function() _ms = _ms + 0.01; return _ms end')
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.g.fire('REPLICATE_ITEM_LIST_UPDATE')                       # all 4500 in this one frame (8 ms budget)
        self.assertEqual(self.scan(2770), (101, 4500, 3000000))
        self.lua.execute('_ms = 0; debugprofilestop = function() _ms = _ms + 1; return _ms end')
        self.lua.execute('_t = 3005000; for i = 1, 4500 do _repl[i] = {2589, 1, 50} end; PriceHeadDB.ownScanAt = 0')
        self.g.fire('AUCTION_HOUSE_CLOSED')
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.g.fire('REPLICATE_ITEM_LIST_UPDATE')                       # a slow frame: 1 ms a call, stops after 8 ms
        self.assertIsNone(self.scan(2589))
        self.drain()
        self.assertEqual(self.scan(2589), (50, 4500, 3005000))
        self.lua.execute('debugprofilestop = nil')

    def test_it_scans_on_its_own_also_next_to_auctiondb_and_can_be_switched_off(self):
        self.lua.execute(self.REPL)
        self.lua.execute('_asked = 0; C_AuctionHouse.ReplicateItems = function() _asked = _asked + 1 end')
        self.lua.execute('_t = 3000000; _repl = {{2770, 4, 400}}; C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        self.replicate()
        self.assertEqual(self.lua.eval('_asked'), 1)                    # asks itself, AuctionDB or not
        self.assertEqual(self.scan(2770), (100, 4, 3000000))
        self.lua.execute('SlashCmdList["PRICEHEAD"]("scan off"); _t = 3000000 + 1000; _repl = {{2770, 4, 800}}')
        self.replicate()
        self.assertEqual(self.lua.eval('_asked'), 1)
        self.assertEqual(self.scan(2770), (100, 4, 3000000))            # off: the old scan stays, no new read

    def test_the_scan_leads_the_tooltip_until_the_app_data_is_newer(self):
        self.app_data(at_offset=3 * 3600)                               # the app's data was read 3 h ago
        self.lua.execute(self.REPL)
        # 10 lots: 9000 x1 (bait), 13000 x9: 15% of 10 units is reached at the second lot
        self.lua.execute('_t = 2000000; _repl = {{2770, 1, 9000}, {2770, 9, 117000}}')
        self.replicate()
        self.lua.execute('_t = 2000300')
        self.assertEqual(self.scan(2770), (9000, 10, 2000000))
        got = self.lines(2770)
        self.assertEqual(got[0], ('PH Price (5 min ago)', '1g 30s'))                    # the scan's real price, not the bait
        self.assertEqual(len([l for l in got if l[0].startswith('PH Price')]), 1)
        self.lua.execute('PriceHeadAppData["at"] = 2000200')            # after a reload the app's data is newer again
        self.assertEqual(self.lines(2770)[0], ('PH Price (1 min ago)', '1g 25s 50c'))

    def test_24h_from_the_scan_against_the_app_market_a_day_before(self):
        self.app_data(at_offset=3 * 3600)
        self.lua.execute('PriceHeadAppData["items"][2770][6] = 25')     # app: 12550 now, +25% => 10040 a day before
        self.lua.execute(self.REPL)
        self.lua.execute('_t = 2000000; _repl = {{2770, 10, 110440}}')    # 11044 each = +10% on 10040
        self.replicate()
        self.assertEqual(self.lines(2770)[0], ('PH Price (1 min ago)', '1g 10s 44c +10%'))

    def test_with_auctiondb_loaded_the_price_line_stays(self):
        # 0.15.0: no lowest-lot line at all, so AuctionDB hides nothing; the scan's real price near its min still shows
        self.app_data(at_offset=3 * 3600)
        self.lua.execute('C_AddOns = {IsAddOnLoaded = function(n) return n == "AuctionDB" end}')
        self.lua.execute(self.REPL)
        self.lua.execute('_t = 2000000; _repl = {{2770, 10, 5400}}')
        self.replicate()
        self.lua.execute('_t = 2000300')
        self.assertEqual(self.lines(2770)[0], ('PH Price (5 min ago)', '5s 40c'))
        self.lua.execute('C_AddOns = nil')
        self.assertEqual(self.lines(2770)[0], ('PH Price (5 min ago)', '5s 40c'))
    def test_the_house_is_scanned_on_opening_at_most_every_15_min(self):
        self.lua.execute(self.REPL)
        self.lua.execute('_asked = 0; C_AuctionHouse.ReplicateItems = function() _asked = _asked + 1 end; _t = 3000000')
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertEqual(self.lua.eval('_asked'), 1)
        self.lua.execute('_t = 3000000 + 600'); self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertEqual(self.lua.eval('_asked'), 1)                   # the game allows one every 15 min
        self.lua.execute('_t = 3000000 + 901'); self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertEqual(self.lua.eval('_asked'), 2)

    def test_the_scan_survives_a_reload(self):
        self.lua.execute(self.REPL)
        self.lua.execute('_t = 3000000; _repl = {{2770, 4, 400}}')
        self.replicate()
        self.lua.execute('PriceHeadAppData = nil')
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.assertEqual(self.scan(2770), (100, 4, 3000000))

    def test_craft_lines_cost_sell_and_profit_and_a_missing_price(self):
        self.app_data()                                                   # 2770: 12550 real, 2589: 50
        cl = self.lua.eval('PriceHead.craftLines')
        import re
        plain = lambda v: re.sub(r'\|TInterface\\MoneyFrame\\UI-(Gold|Silver|Copper)Icon[^|]*\|t', lambda m: m.group(1)[0].lower(),
                                 re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', v))
        got = [tuple(plain(v) for v in (l[1], l[2]) if v is not None)
               for l in cl(self.lua.eval('{{id = 2589, count = 6, name = "Linen"}}'), 2770, 1).values()]
        self.assertEqual(got, [('PH Craft cost', '3s (+1g 16s 23c)')])          # 12550 * .95 - 300 = 11622.5
        miss = cl(self.lua.eval('{{id = 9999, count = 1, name = "Star Ruby"}}'), 2770, 1)
        self.assertEqual((miss[1][1], miss[1][2]), ('PH No AH price for Star Ruby', None))

    def test_the_trade_skill_tooltip_gets_the_craft_lines(self):
        self.app_data()
        self.lua.execute('GameTooltip = {n = {}, AddDoubleLine = function(self, a) table.insert(self.n, a) end, '
                         ' AddLine = function(self, a) table.insert(self.n, a) end, Show = function() end, '
                         ' SetTradeSkillItem = function() end}; '
                         'function GetTradeSkillNumReagents() return 1 end; '
                         'function GetTradeSkillReagentInfo() return "Linen Cloth", nil, 6, 0 end; '
                         'function GetTradeSkillReagentItemLink() return "|Hitem:2589::|h" end; '
                         'function GetTradeSkillNumMade() return 1, 1 end; '
                         'function GetTradeSkillItemLink() return 2770 end')
        self.g.fire('PLAYER_LOGIN')
        self.lua.execute('GameTooltip:SetTradeSkillItem(3)')
        self.assertEqual(list(self.lua.eval('GameTooltip.n').values()), ['PH Craft cost'])
        self.lua.execute('GameTooltip.n = {}; GameTooltip:SetTradeSkillItem(3, 1)')                   # a reagent: no craft lines
        self.assertEqual(len(self.lua.eval('GameTooltip.n')), 0)

    def test_the_craft_cost_shows_once_when_the_item_lines_already_have_it(self):
        # 0.19.4 (owner, 9 Dec 2026): in the profession window "PH Craft cost" showed twice: the item's own lines (the
        # app's crafts) and the window's recipe line. The window's line is added only when the item's lines have none.
        self.app_data()
        self.lua.execute('PriceHeadAppData["crafts"] = {[2770] = {{1, 2589, 6}}}; '
                         'GameTooltip = {n = {}, AddDoubleLine = function(self, a) table.insert(self.n, a) end, '
                         ' AddLine = function(self, a) table.insert(self.n, a) end, Show = function() end, '
                         ' SetTradeSkillItem = function(self) PriceHead.addLines(self, 2770, "|Hitem:2770::|h") end}; '
                         'function GetTradeSkillNumReagents() return 1 end; '
                         'function GetTradeSkillReagentInfo() return "Linen Cloth", nil, 6, 0 end; '
                         'function GetTradeSkillReagentItemLink() return "|Hitem:2589::|h" end; '
                         'function GetTradeSkillNumMade() return 1, 1 end; '
                         'function GetTradeSkillItemLink() return 2770 end')
        self.g.fire('PLAYER_LOGIN')
        self.lua.execute('GameTooltip:SetTradeSkillItem(3)')
        crafts = [l for l in self.lua.eval('GameTooltip.n').values() if l == 'PH Craft cost']
        self.assertEqual(len(crafts), 1)
        # another recipe whose item has no app craft: the window's line still comes
        self.lua.execute('PriceHeadAppData["crafts"] = nil; GameTooltip.n = {}; GameTooltip:SetTradeSkillItem(4)')
        self.assertEqual([l for l in self.lua.eval('GameTooltip.n').values() if l == 'PH Craft cost'], ['PH Craft cost'])

    # ------------------------------------------------------------ /ph and /ph help (0.19.3, owner 9 Dec 2026)
    def said(self):
        return [str(self.lua.eval('_said[%d]' % (i + 1))) for i in range(int(self.lua.eval('#_said')))]

    def ph(self, arg=''):
        self.lua.execute('_said = {}; SlashCmdList["PRICEHEAD"]("%s")' % arg)
        return self.said()

    def test_the_bare_command_is_the_state_in_three_lines(self):
        said = self.ph()
        self.assertEqual(len(said), 3)
        self.assertIn('Nothing new to save', said[0])
        self.assertIn('No prices yet', said[1])
        self.assertIn('full scan: ready', said[1])
        self.assertIn('/ph help', said[2])

    def test_what_waits_to_be_saved_comes_first_with_how_to_save_it(self):
        self.lua.execute('_mail = {{sender="AH", subject="s", money=7600, daysLeft=29.5, invoice={type="seller",name="Copper Ore",'
                         'player="B",bid=8000,buyout=8000,deposit=300,cut=400,count=20}}}')
        self.g.fire('MAIL_SHOW')
        self.assertRegex(self.ph()[0], r'1 new since the last save\. /ph save writes')

    def test_old_app_prices_say_what_to_do(self):
        self.lua.execute('PriceHeadAppData = {house = "Twisting Nether", region = "eu", at = _t - 3 * 3600, items = {[2770] = {}}}')
        line = self.ph()[1]
        self.assertIn('Twisting Nether', line)
        self.assertIn('start the app, then /reload', line)
        self.lua.execute('PriceHeadAppData.at = _t - 600')
        self.assertNotIn('start the app', self.ph()[1])

    def test_a_switch_away_from_its_default_is_named_with_the_way_back(self):
        self.ph('tooltip off')
        said = self.ph()
        self.assertEqual(len(said), 4)
        self.assertIn('/ph tooltip on', said[2])
        self.ph('tooltip on')
        self.assertEqual(len(self.ph()), 3)

    def test_help_is_every_command_by_group_with_its_state(self):
        self.ph('autosync on')
        for arg in ('help', '?', 'nonsense'):
            said = self.ph(arg)
            self.assertRegex(said[0], r'PriceHead [\d.]+\|r commands:')
            text = '\n'.join(said)
            for head in (' Saving', ' Tooltips and the profession window', ' Auction house'):
                self.assertIn(head, said)
            for cmd in ('/ph save', '/ph reminder button|popup|off', '/ph autosync on|off', '/ph tooltip on|off', '/ph craft on|off',
                        '/ph why', '/ph scan on|off', '/ph scanmsg on|off', '/ph status'):
                self.assertIn(cmd, text)
            self.assertIn('now: on', next(l for l in said if '/ph autosync' in l))
            self.assertIn('now: off', next(l for l in said if '/ph reminder' in l))

    def test_every_command_the_help_names_is_one_the_addon_answers(self):
        import re
        words = {m.group(1) for l in self.ph('help') for m in [re.search(r'/ph (\w+)', l)] if m}
        self.assertEqual(words, {'save', 'autosync', 'reminder', 'scan', 'scanmsg', 'tooltip', 'craft', 'why', 'status'})
        for w in words - {'save'}:                                  # save reloads the interface
            arg = {'autosync': 'autosync off', 'reminder': 'reminder off', 'scan': 'scan on', 'scanmsg': 'scanmsg on',
                   'tooltip': 'tooltip on', 'craft': 'craft on', 'why': 'why 2770', 'status': 'status'}[w]
            self.assertFalse(any('commands:' in l for l in self.ph(arg)), w)            # not the list again

    def test_status_shows_the_entries(self):
        self.assertTrue(any('entries (written to the file' in l for l in self.ph('status')))

    # ------------------------------------------------------------ sync on its own (0.11.0)
    def test_closing_the_mailbox_syncs_on_its_own_at_most_every_20_min(self):
        self.lua.execute('SlashCmdList["PRICEHEAD"]("autosync on")')     # 0.14.4: off by default
        self.lua.execute('_t = 3000000; PriceHeadAppData = nil')
        self.g.fire('MAIL_SHOW')
        self.sale()
        self.g.fire('MAIL_CLOSED'); self.g.run_timers()
        self.assertEqual(self.lua.eval('_reloads'), 1)
        self.lua.execute('_t = 3000000 + 600')
        self.g.fire('MAIL_SHOW'); self.g.fire('MAIL_CLOSED'); self.g.run_timers()
        self.assertEqual(self.lua.eval('_reloads'), 1)
        self.lua.execute('SlashCmdList["PRICEHEAD"]("autosync off"); _t = 3000000 + 5000')
        self.g.fire('MAIL_SHOW'); self.g.fire('MAIL_CLOSED'); self.g.run_timers()
        self.assertEqual(self.lua.eval('_reloads'), 1)

    def test_the_autosync_waits_for_a_scan_that_is_being_read(self):
        # 0.11.7: closing the auction house right after the list came started a reload 1 s later and cut the Forever read at 45%
        self.lua.execute(self.REPL)
        self.lua.execute('SlashCmdList["PRICEHEAD"]("autosync on")')
        self.lua.execute('_t = 3000000; PriceHeadAppData = {["at"] = 3000000 - 7200, ["written"] = 3000000 - 7200, ["items"] = {}}; '
                         'for i = 1, 4500 do _repl[i] = {2770, 1, 100 + i} end')
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.g.fire('REPLICATE_ITEM_LIST_UPDATE')                       # the read starts and goes on over several frames
        self.g.fire('AUCTION_HOUSE_CLOSED')                             # the owner closes the window: the autosync wants to reload
        self.lua.execute('_combat = true')                              # the read is paused, so it is still running when the reload is due
        for _ in range(5):
            self.g.run_timers()
        self.assertEqual(self.lua.eval('_reloads'), 0)                  # no reload during the read
        self.lua.execute('_combat = false')
        self.drain()
        self.assertEqual(self.scan(2770), (101, 4500, 3000000))         # the whole scan was read
        self.assertEqual(self.lua.eval('_reloads'), 1)                  # and only then the reload

    def test_why_says_what_the_last_tooltip_item_has(self):
        # 0.11.9
        self.app_data()
        self.g.fire('PLAYER_LOGIN')
        self.lua.execute('SlashCmdList["PRICEHEAD"]("why 99999")')
        said = self.lua.eval('table.concat(_said, " ")')
        self.assertIn('item 99999', said)
        self.assertIn('is NOT in it', said)
        self.lua.execute('SlashCmdList["PRICEHEAD"]("why 2770")')
        self.assertIn('this item is in it', self.lua.eval('_said[#_said - 1]'))

    def test_stale_app_prices_show_the_button_at_the_auction_house_once_per_sync(self):
        self.lua.execute('SlashCmdList["PRICEHEAD"]("autosync off"); SlashCmdList["PRICEHEAD"]("reminder button")')
        self.lua.execute('_t = 3000000; PriceHeadAppData = {["at"] = 3000000 - 7200, ["written"] = 3000000 - 7200, ["items"] = {}}')
        self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertTrue(self.btn())
        self.lua.execute('PriceHead.save()')                            # reloads: the game would read the file again
        self.g.fire('AUCTION_HOUSE_CLOSED'); self.g.fire('AUCTION_HOUSE_SHOW')
        self.assertFalse(self.btn())                                     # same file after the reload: the app is not running

    def test_every_item_tooltip_gets_the_lines_but_not_the_comparison_ones(self):
        lua, g = R.LuaRuntime(unpack_returned_tuples=True), None
        lua.execute(R.PRELUDE)
        lua.execute('Enum.TooltipDataType = {Item = 0}; _post = nil; '
                    'TooltipDataProcessor = {AddTooltipPostCall = function(kind, fn) _post = fn end}; '
                    'GameTooltip = {}; ShoppingTooltip1 = {}; '
                    'function tip() local t = {n = 0}; t.AddDoubleLine = function(self) self.n = self.n + 1 end; '
                    '  t.AddLine = t.AddDoubleLine; t.GetItem = function() return "x", nil end; return t end')
        lua.execute('PriceHeadDB = nil')
        R.load_addon(lua)
        g = lua.globals()
        g.fire('ADDON_LOADED', 'PriceHead')
        g.fire('PLAYER_LOGIN')
        lua.execute('PriceHeadAppData = {["at"] = 1000000, ["items"] = {[3840] = {2788, 2788, 85, 1, 12.8, -7}}}')
        self.assertEqual(lua.eval('(function() local t = tip(); _post(t, {id = 3840, type = 0}); return t.n end)()'), 1)   # 0.15.0: Price (the 24 h change in it; no Sells without units_low)
        self.assertEqual(lua.eval('(function() local t = tip(); ShoppingTooltip1 = t; _post(t, {id = 3840, type = 0}); return t.n end)()'), 0)

    # ------------------------------------------------------------ quiet saving (0.7.0)
    def btn(self):
        return bool(self.lua.eval('PriceHead.buttonShown()'))

    def test_the_reminder_button_under_the_open_window_and_no_plate(self):
        self.lua.execute('SlashCmdList["PRICEHEAD"]("reminder button")')
        self.assertEqual(self.lua.eval('PriceHeadDB.opt.save'), 'button')
        self.g.fire('MAIL_SHOW')
        self.assertFalse(self.btn())                                    # nothing unsaved yet
        self.sale()
        self.assertTrue(self.btn())
        self.g.fire('MAIL_CLOSED')
        self.assertFalse(self.btn())
        self.assertFalse(self.shown())                                  # no plate pops up
        self.lua.execute('_bags = {[2770]=30}')
        self.g.fire('MERCHANT_SHOW')
        self.assertTrue(self.btn())                                     # the mail entry is still unsaved
        self.g.fire('MERCHANT_CLOSED')
        self.assertFalse(self.btn())

    def test_the_popup_after_later_waits_30_minutes_and_off_shows_nothing(self):
        self.popup()
        self.sale()
        self.g.fire('MAIL_CLOSED')
        self.assertTrue(self.shown())
        self.lua.execute('PriceHead.later()')
        self.lua.execute('_mail[2] = {sender="AH", subject="s2", money=500, daysLeft=29.4, invoice={type="seller",name="Copper Ore",player="C",bid=600,buyout=600,deposit=10,cut=30,count=1}}')
        self.g.fire('MAIL_SHOW')
        self.g.fire('MAIL_CLOSED')
        self.assertFalse(self.shown())                                  # something new, but within 30 min
        self.lua.execute('_t = _t + 1801')
        self.g.fire('MAIL_SHOW')
        self.g.fire('MAIL_CLOSED')
        self.assertTrue(self.shown())
        self.lua.execute('SlashCmdList["PRICEHEAD"]("reminder off")')
        self.assertFalse(self.shown())
        self.g.fire('MAIL_SHOW')
        self.assertFalse(self.btn())

    # ------------------------------------------------------------ no automatic reloads by default (0.14.4)
    def test_no_autosync_by_default(self):
        self.lua.execute('_t = 3000000; PriceHeadAppData = nil')
        self.g.fire('MAIL_SHOW')
        self.sale()
        self.assertFalse(self.btn())                                    # no button under the window either
        self.g.fire('MAIL_CLOSED'); self.g.run_timers()
        self.g.fire('AUCTION_HOUSE_SHOW'); self.g.fire('AUCTION_HOUSE_CLOSED'); self.g.run_timers()
        self.assertEqual(self.lua.eval('_reloads'), 0)
        self.assertFalse(self.shown())
        self.assertEqual(self.lua.eval('PriceHead.unsaved()'), 1)

    def test_an_old_default_button_turns_off_once_and_a_new_choice_stays(self):
        self.lua.execute('PriceHeadDB.opt = {save = "button"}')        # written by 0.7.0-0.14.3 as the default
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.g.fire('MAIL_SHOW')
        self.sale()
        self.assertFalse(self.btn())
        self.lua.execute('SlashCmdList["PRICEHEAD"]("reminder button")')
        self.g.fire('ADDON_LOADED', 'PriceHead')                       # the next session
        self.assertEqual(self.lua.eval('PriceHeadDB.opt.save'), 'button')
        self.lua.execute('PriceHeadDB.opt = {autosync = true}')        # an explicit autosync on stays
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.assertEqual(self.lua.eval('PriceHeadDB.opt.autosync'), True)

    def test_reminder_button_is_a_child_of_its_window_and_covers_no_tabs(self):
        self.lua.execute('MailFrame = CreateFrame("Frame"); SlashCmdList["PRICEHEAD"]("reminder button")')
        self.g.fire('MAIL_SHOW')
        self.sale()
        self.assertTrue(self.btn())
        b = self.lua.eval('PriceHead.saveButton()')
        self.assertEqual(self.lua.eval('PriceHead.saveButton():GetParent() == MailFrame'), True)
        pts = self.lua.eval('PriceHead.saveButton()._points')
        self.assertEqual(len(pts), 1)
        p = pts[1]
        self.assertEqual((p[1], p[3], p[4], p[5]), ('BOTTOMRIGHT', 'BOTTOMRIGHT', -8, 8))   # inside, above the corner
        self.assertEqual(self.lua.eval('PriceHead.saveButton()._points[1][2] == MailFrame'), True)
        self.assertTrue(b._shown)
        self.lua.execute('MailFrame:Hide()')
        self.g.fire('PLAYER_INTERACTION_MANAGER_FRAME_HIDE', 17)
        self.assertFalse(self.btn())

    def test_an_old_switch_off_stays_off(self):
        self.lua.execute('PriceHeadDB.opt = {prompt = false}; PriceHeadDB.opt.save = nil')
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.assertEqual(self.lua.eval('PriceHeadDB.opt.save'), 'off')


if __name__ == '__main__':
    unittest.main()
