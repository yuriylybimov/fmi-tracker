"""Book.lua (0.32.0): the character's trades and what a period brought, by the rules of the site's ledger."""
import json
import random
import unittest
from pathlib import Path

import run_tracker as R

ME = 'Torak Gorehowl'
NOON = 'os.time({ year = 2026, month = 12, day = %d, hour = 12 })'
CONTRACT = Path(__file__).with_name('period_contract.json')
TWICE = Path(__file__).with_name('read_twice_examples.json')       # the same file in the site's repository
DAY = 86400


class Book(unittest.TestCase):
    def boot(self, gold=(), log=(), now=None, who=ME):
        """The addon with these readings of gold [(moment, copper)] and this log, at `now`."""
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('PriceHeadDB = nil')
        # every use of a pattern, to see what is read again
        self.lua.execute('_matches = 0; local match = string.match; string.match = function(...) _matches = _matches + 1; return match(...) end')
        self.ns = R.load_addon(self.lua)
        self.g = self.lua.globals()
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.g.fire('PLAYER_LOGIN')
        self.db = self.g.PriceHeadDB
        first = who.split(' ')
        self.lua.execute('function UnitFullName() return "%s", "%s" end' % tuple(first))
        self.g.fire('PLAYER_LOGIN')
        me = self.db.chars[who]
        me.gold, me.goldFrom = self.lua.table(), None
        for ts, copper in gold:
            me.gold[self.ns.Gold.day(ts)] = self.lua.table(copper, ts)
        if gold:
            me.goldFrom = self.lua.table(gold[0][1], gold[0][0])
        self.db.log = self.lua.table(*log)
        self.g._t = now if now is not None else self.noon(24)

    def noon(self, day):
        return self.lua.eval(NOON % day)

    def clock(self):
        """The noon of a day of December 2026, before any boot."""
        lua = R.LuaRuntime()
        return lambda day, hour=12, minute=0: lua.eval('os.time({ year = 2026, month = 12, day = %d, hour = %d, min = %d })' % (day, hour, minute))

    def line(self, ts, kind, qty=1, a=0, b=0, c=0, item=2589, name='Linen Cloth', who=ME):
        return '%d|%s|%d|%s|%d|%d|%d|%d|%s' % (ts, kind, item, name, qty, a, b, c, who)

    def rows(self):
        return [dict(r.items()) for r in self.ns.Book.rows().values()]

    def period(self, days=None):
        p = dict(self.ns.Book.period(days).items())
        p['bars'] = [tuple(b[k] for k in ('day', 'copper', 'diff')) for b in p['bars'].values()]
        p['best'] = p.get('best') and dict(p['best'].items())
        return p

    def test_a_mail_an_old_addon_wrote_twice_is_read_once(self):
        """The site's rules (tracker.drop_read_twice) on the site's examples: without them sales before 22 Dec count double."""
        for case in json.loads(TWICE.read_text()):
            with self.subTest(case['name']):
                log = ['|'.join(map(str, r)) for r in case['rows']]
                self.boot(log=log)
                drop = set()
                for who in {r[8] for r in case['rows']}:
                    drop |= set(self.ns.Book.readTwice(self.db.log, who).keys())
                self.assertEqual([i for i in range(len(log)) if i + 1 not in drop], case['kept'])
        ts = 1796000000
        self.boot(gold=[(ts - 50, 0)], log=[self.line(at, 'ab', a=a) for at in (ts, ts + 700) for a in (500, 700)], now=ts + 900)
        self.assertEqual([r['total'] for r in self.rows()], [-700, -500])
        self.assertEqual(self.period()['purchases'], 1200)
        self.assertEqual(len(self.db.log), 4)                          # the log itself is not touched

    def test_what_a_vendor_gave_back_is_neither_a_sale_nor_a_purchase(self):
        """The site's rule (tracker.drop_buybacks) on the site's examples."""
        for case in json.loads(Path(__file__).with_name('buyback_examples.json').read_text(encoding='utf-8')):
            with self.subTest(case['name']):
                self.boot(now=1798100000, who='Ann Example')
                got = {}
                for who in ('Ann Example', 'Bob Example'):
                    self.boot(log=case['log'], now=1798100000, who=who)
                    for r in self.rows():
                        got[(int(r['ts']), r['kind'], r['id'], who)] = [r['qty'], abs(r['total'])]
                        self.assertAlmostEqual(r['each'], abs(r['total']) / r['qty'])
                    self.assertEqual(len(self.db.log), len(case['log']))
                lines = [x.split('|') for x in case['log']]
                want = {(int(lines[i][0]), lines[i][1], int(lines[i][2]), lines[i][8]): [qty, copper] for i, qty, copper in case['kept']}
                self.assertEqual(got, want)

    def test_a_buyback_that_comes_later_takes_the_shown_sale_away(self):
        self.boot(log=[self.line(1796000000, 'vs', a=500)], now=1796000900)
        self.assertEqual(len(self.rows()), 1)
        self.db.log[2] = self.line(1796000005, 'vb', a=500)
        self.assertEqual(self.rows(), [])

    def balanced(self, p):
        self.assertEqual(p['income'] - p['expenses'] + p['moved'] + p['unexplained'], p['change'])
        self.assertEqual(p['income'], p['auction'] + p['vendor'] + p['otherIn'])
        self.assertEqual(p['expenses'], p['purchases'] + p['repairs'] + p['flights'] + p['trainers'] + p['postage'] + p['otherOut'])
        self.assertEqual(sum(b[2] for b in p['bars']), p['change'])

    # ------------------------------------------------------------ the rows
    def test_rows_are_the_characters_trades_newest_first(self):
        """A sale before the cut, or a purchase with no minus, would not add up to the gold."""
        self.boot(log=[
            self.line(100, 'as', 4, 1000, 50, 20), self.line(110, 'vb', 2, 30), self.line(120, 'rp', 1, 70, item=0, name=''),
            self.line(125, 'as', 4, 1000, 50, 20, who='Bob Example'), self.line(130, 'ap', 4, 9, 5, 24), self.line(140, 'mb', 0, 0, 0, 1, item=0, name=''),
            self.line(150, 'mv', 1, 500, 0, 0, item=0, name='Bob Example')])
        self.assertEqual(self.rows(), [
            dict(ts=150, kind='mv', name='Bob Example', copper=500, postage=0, total=500),
            dict(ts=120, kind='rp', name='', qty=1, total=-70),
            dict(ts=110, kind='vb', id=2589, name='Linen Cloth', qty=2, each=15, total=-30),
            dict(ts=100, kind='as', id=2589, name='Linen Cloth', qty=4, each=237.5, total=950)])

    def test_a_line_without_units_or_price_is_no_trade(self):
        """The site skips them: a free purchase would be an invention."""
        self.boot(log=[self.line(1, 'as', 0, 100), self.line(2, 'ab', 5, 0), self.line(3, 'vb', 1, 0), self.line(4, 'cb', 1, 0)])
        self.assertEqual(self.rows(), [])

    def test_postage_alone_or_before_the_first_gold_is_counted(self):
        """A character that only sent mail was told it never spent; of a cut log the oldest postage was in no sum."""
        t = self.clock()(20)
        self.boot(gold=[(t, 5000)], log=[self.line(t - DAY, 'po', 1, 60, item=0, name='')], now=t + DAY)
        p = self.ns.Book.ledger(None)
        self.assertEqual((p.postage, p.expenses, p.hasTrades), (60, 60, True))

    def test_a_damaged_line_is_skipped(self):
        """One broken line in the file must not hide the rest or stop the window."""
        good = self.line(100, 'vs', 1, 5)
        bad = ['', '|||', good + '|more', good.replace('|vs|', '|zz|'), good.replace('100', '-1'), good.replace('100', '0'), good.rsplit('|', 1)[0], good.rsplit('|', 1)[0] + '|',
               good.replace('|5|', '|5.5|'), good.replace('|vs|', '|ap|') + '|Nowhere', 7, True]
        self.boot(log=[good, *bad, good.replace('100', '200')])
        self.assertEqual([r['ts'] for r in self.rows()], [200, 100])

    def test_a_sale_mail_without_an_id_is_known_by_its_name_only_when_one_item_has_it(self):
        """A picture and a colour of another item would be wrong."""
        mail = self.line(100, 'as', 1, 10, item=0, name='Example Blade')
        self.boot(log=[mail])
        self.assertIsNone(self.rows()[0].get('id'))
        self.db.log[2] = self.line(110, 'ap', 1, 10, item=501, name='Example Blade', who='Bob Example') + '|Horde|9'
        self.assertEqual(self.rows()[0]['id'], 501)
        self.db.log[3] = self.line(120, 'ab', 1, 10, item=502, name='Example Blade')
        self.assertEqual([r.get('id') for r in self.rows()], [502, None])
        self.db.log[4] = mail
        self.assertEqual([r.get('id') for r in self.rows()], [502, None, None])

    def test_a_cut_log_starts_the_record_at_its_oldest_line(self):
        """The lines of the first months are gone: their sales would turn into "other", and their purchases into nothing."""
        t = 1000000
        self.boot(gold=[(t, 100), (t + 30 * DAY, 900100), (t + 60 * DAY, 900150)],
                  log=[self.line(t + DAY, 'vs', 1, 900000)] + [self.line(t + 40 * DAY + i, 'vs', 1, 1) for i in range(20999)], now=t + 60 * DAY)
        self.ns.Log('rp', 0, '', 1, 5)
        self.assertLess(len(self.db.log), 20001)
        p = self.period()
        self.assertEqual((p['since'], p['change'], p['otherIn']), (t + 60 * DAY, 0, 0))
        self.db.chars[ME].gold[self.ns.Gold.day(t + 41 * DAY)] = self.lua.table(900090, t + 41 * DAY)
        self.assertEqual((self.period()['since'], self.period()['change']), (t + 41 * DAY, 60))
        self.balanced(self.period())

    def test_a_long_log_is_read_once(self):
        """20,000 lines read at every refresh would stop the game for a moment each time."""
        self.boot(gold=[(1000000, 5)], log=[self.line(1000000 + i, 'vs', 1, 1) for i in range(20000)], now=1100000)
        self.g._matches = 0
        self.assertEqual(len(self.ns.Book.rows()), 20000)
        read = self.g._matches
        self.assertGreaterEqual(read, 20000)
        self.ns.Book.rows(), self.ns.Book.period(None), self.ns.Book.period(7)
        self.assertEqual(self.g._matches, read)
        self.db.log[20001] = self.line(1100000, 'vs', 1, 1)
        self.assertEqual(self.ns.Book.rows()[1].ts, 1100000)
        self.assertLessEqual(self.g._matches - read, 5)

    def test_the_log_cut_to_its_newest_lines_is_read_again(self):
        """Core.lua puts a new table in DB.log: the lines written after it went unseen, or were counted twice."""
        self.boot(log=[self.line(1000000 + i, 'vs', 1, 1) for i in range(20999)])
        self.assertEqual(len(self.ns.Book.rows()), 20999)
        self.g._t = 2000000
        for _ in range(3):
            self.ns.Log('vs', 2589, 'Linen Cloth', 1, 7)
        rows, log = self.ns.Book.rows(), self.db.log
        self.assertEqual(len(rows), len(log))
        self.assertLess(len(log), 20000)
        self.assertEqual([rows[i].total for i in (1, 2, 3, 4)], [7, 7, 7, 1])

    def test_another_character_has_a_book_of_its_own(self):
        """The rows are kept in memory: the character of the last call must not show for this one."""
        self.boot(log=[self.line(1, 'vs', 1, 5), self.line(2, 'vs', 1, 9, who='Bob Example')])
        self.assertEqual([r['total'] for r in self.rows()], [5])
        self.lua.execute('function UnitFullName() return "Bob", "Example" end')
        self.g.fire('PLAYER_LOGIN')
        self.assertEqual([r['total'] for r in self.rows()], [9])

    # ------------------------------------------------------------ a period
    def test_income_minus_expenses_is_the_change(self):
        """Whatever the log holds, the parts add up to what the gold did, and an unknown mailbox is no expense."""
        at, seen = self.clock(), set()
        for seed in range(150):
            rnd = random.Random(seed)
            start = at(1)
            gold = sorted((rnd.randrange(start, at(24)), rnd.randrange(0, 10 ** rnd.randrange(2, 8))) for _ in range(rnd.randrange(1, 9)))
            log = []
            for ts in sorted(rnd.randrange(start - 3 * DAY, at(24)) for _ in range(rnd.randrange(0, 40))):
                kind = rnd.choice(('as', 'as', 'mb', 'mb', 'ap', 'vs', 'ab', 'vb', 'cb', 'rp', 'tx', 'tr', 'tp', 'mv', 'po', 'ae'))
                n = [rnd.randrange(0, 5000) for _ in range(3)]
                if kind == 'mb':
                    n = [0, rnd.randrange(0, 5000), rnd.random() < 0.9]
                log.append(self.line(ts, kind, rnd.choice((0, 1, 1, 2, 3)), *n))
            self.boot(gold, log, now=at(24))
            for days in (None, 1, 7, 30):
                with self.subTest(seed=seed, days=days):
                    p = self.period(days)
                    self.balanced(p)
                    self.assertGreaterEqual(min(p['otherIn'], p['otherOut'], -p['unexplained']), 0)
                    if p['mailKnown']:
                        self.assertEqual(p['unexplained'], 0)
                    seen.add((p['mailKnown'], p['unexplained'] < 0))
        self.assertEqual(seen, {(True, False), (False, False), (False, True)})

    def test_an_unknown_mailbox_is_said_and_the_missing_gold_is_no_expense(self):
        at = self.clock()
        self.boot([(at(10), 5000), (at(24, 11), 4900)], [self.line(at(23), 'as', 2, 1000, 50, 20), self.line(at(24, 10), 'rp', 1, 100)])
        p = self.period(7)
        self.assertIs(p['mailKnown'], False)
        self.assertIsNone(p.get('mail'))
        self.assertEqual((p['unexplained'], p['expenses'], p['otherOut'], p['income']), (-950, 100, 0, 950))
        self.balanced(p)

    def test_gold_between_own_characters_is_neither_income_nor_an_expense(self):
        at = self.clock()
        self.boot([(at(10), 5000), (at(24, 11), 5300)], [self.line(at(22), 'mv', 1, 500, 0, item=0, name='Bob Example'),
                                                          self.line(at(23), 'mv', 1, 0, 200, item=0, name='warband')])
        p = self.period(7)
        self.assertEqual((p['moved'], p['income'], p['expenses'], p['change']), (300, 0, 0, 300))

    def test_a_character_with_a_few_silver(self):
        """Whole gold would make all of it 0."""
        at = self.clock()
        self.boot([(at(24, 9), 250), (at(24, 11), 415)], [self.line(at(24, 10), 'vs', 3, 120)])
        p = self.period(7)
        self.assertEqual((p['now'], p['change'], p['vendor'], p['otherIn']), (415, 165, 120, 45))

    def test_a_period_is_calendar_days_and_a_day_off_keeps_the_gold(self):
        """Today and the six days before it, one bar each: a hole would look like a day at 0."""
        at = self.clock()
        self.boot([(at(15), 1000), (at(17, 23, 59), 1500), (at(20), 1200), (at(24, 11), 1900)],
                  [self.line(at(17, 23, 58), 'vs', 1, 500), self.line(at(18, 0, 0), 'rp', 1, 300)])
        p = self.period(7)
        self.assertEqual(p['from'], at(18, 0))
        self.assertIsNone(p.get('since'))
        self.assertEqual((p['change'], p['vendor'], p['repairs']), (400, 0, 300))
        self.assertEqual(p['bars'], [(20261218, 1500, 0), (20261219, 1500, 0), (20261220, 1200, -300), (20261221, 1200, 0),
                                     (20261222, 1200, 0), (20261223, 1200, 0), (20261224, 1900, 700)])

    def test_play_past_midnight_belongs_to_the_day_it_happened(self):
        at = self.clock()
        self.boot([(at(22), 1000), (at(23, 23, 59), 1400), (at(24, 0, 1), 1300)],
                  [self.line(at(23, 23, 59), 'vs', 1, 400), self.line(at(24, 0, 1), 'tx', 1, 100)], now=at(24, 0, 5))
        p = self.period(1)
        self.assertEqual((p['change'], p['vendor'], p['flights'], p['bars']), (-100, 0, 100, [(20261224, 1300, -100)]))
        self.assertEqual(self.period(2)['change'], 300)

    def test_a_record_younger_than_the_period_starts_at_the_first_gold(self):
        """What the character had already is no income; a line of that very second is in the gold."""
        at = self.clock()
        self.boot([(at(22), 700000), (at(24, 11), 700250)], [self.line(at(21), 'vs', 1, 9000), self.line(at(22), 'vs', 1, 800), self.line(at(23), 'vs', 1, 50)])
        for days in (7, 30, None):
            p = self.period(days)
            self.assertEqual((p['since'], p['change'], p['vendor'], p['otherIn']), (at(22), 250, 50, 200), days)
            self.assertEqual([b[0] for b in p['bars']], [20261222, 20261223, 20261224])
        self.assertEqual(self.period()['from'], at(22))
        self.assertEqual(self.period(7)['from'], at(18, 0))

    def test_no_auction_sale_has_no_best_seller(self):
        at = self.clock()
        self.boot([(at(22), 100)], [self.line(at(23), 'vs', 5, 50)])
        p = self.period(7)
        self.assertEqual((p['sold'], p['best']), (0, None))

    def test_the_best_seller_is_the_item_that_brought_the_most(self):
        """Sales of one item with and without its id are one item; one dear sale does not beat many that add up to more."""
        at = self.clock()
        self.boot([(at(10), 100)], [
            self.line(at(20), 'as', 2, 600, 30, item=0), self.line(at(21), 'as', 1, 600, 30),
            self.line(at(22), 'as', 1, 900, 45, item=77, name='Example Blade'), self.line(at(23), 'vs', 9, 9000, item=78, name='Example Bar')])
        p = self.period(7)
        self.assertEqual((p['sold'], p['best']), (4, dict(id=2589, name='Linen Cloth', copper=1140)))

    def test_no_gold_read_yet_has_no_period(self):
        """The seconds after the first login: zeros would say that the character earned nothing."""
        self.boot(log=[self.line(1, 'vs', 1, 5)])
        self.assertIsNone(self.ns.Book.period(7))

    def test_a_broken_moment_of_the_first_gold_does_not_draw_a_bar_for_every_day_since_1970(self):
        self.boot([(5, 100), (self.clock()(23), 300)])
        p = self.period()
        self.assertLessEqual(len(p['bars']), 1100)
        self.assertEqual(p['bars'][-1], (20261224, 300, 0))

    # ------------------------------------------------------------ the page
    def ledger(self, days=None):
        p = dict(self.ns.Book.ledger(days).items())
        groups = ('ahSales', 'vendor', 'purchases', 'repairs', 'flights', 'trainers')
        p['flow'] = [(b.day, *(b[g] or 0 for g in groups)) for b in p['flow'].values()]
        for i, g in enumerate(groups):                                    # the bars of a chart make its number
            self.assertEqual(sum(b[i + 1] for b in p['flow']), p[g], g)
        return p

    def test_the_page_counts_the_log_before_the_first_gold(self):
        """The window said "No auction sales yet" to a character with hundreds of them: the gold is known since yesterday."""
        at = self.clock()
        self.boot([(at(23), 5000), (at(24, 11), 6500)], [
            self.line(at(2), 'as', 9, 9000), self.line(at(20), 'as', 2, 1000, 50), self.line(at(20, 13), 'as', 1, 400, 20),
            self.line(at(21), 'ab', 1, 300), self.line(at(22), 'vs', 1, 70), self.line(at(24, 9), 'as', 1, 800, 40)])
        p = self.ledger(7)
        self.assertEqual((p['ahSales'], p['auction'], p['vendor'], p['purchases'], p['sold']), (2090, 2090, 70, 300, 4))
        self.assertEqual((p['otherIn'], p['otherFrom'], p['income']), (740, at(23), 2900))      # other: only since the gold is known
        self.assertEqual([b[:4] for b in p['flow']], [(20261218, 0, 0, 0), (20261219, 0, 0, 0), (20261220, 1330, 0, 0), (20261221, 0, 0, 300),
                                                      (20261222, 0, 70, 0), (20261223, 0, 0, 0), (20261224, 760, 0, 0)])
        self.assertEqual((p['days'], p['change'], len(p['bars'])), (7, 1500, 2))                 # the balance is never made up
        whole = self.ledger()
        self.assertEqual((whole['days'], whole['sold'], whole['start']), (23, 13, at(2)))

    def test_gold_that_waited_in_the_mailbox_is_counted_once(self):
        """Sold before the first known gold, taken after it: it came once."""
        at = self.clock()
        log = [self.line(at(20), 'as', 1, 1000), self.line(at(20, 12, 1), 'mb', 1, 1, 1000, 1, item=0, name=''),
               self.line(at(24, 9), 'mb', 0, 0, 0, 1, item=0, name='')]
        self.boot([(at(23), 5000), (at(24, 11), 6000)], log)
        p = self.ledger(7)
        self.assertEqual((p['ahSales'], p['auction'], p['income'], p['mail']), (1000, 1000, 1000, 0))
        self.boot([(at(23), 5000), (at(24, 11), 5000)], log[:2])
        p = self.ledger(7)
        self.assertEqual((p['ahSales'], p['auction'], p['mail']), (1000, 0, 1000))

    def test_gold_taken_from_the_box_is_not_said_to_wait_there(self):
        """A sale after the last look makes the box unknown; the gold taken before it still came from the auction."""
        at = self.clock()
        self.boot([(at(23), 5000), (at(24, 9, 1), 6000)],
                  [self.line(at(20), 'as', 1, 1000), self.line(at(20, 12, 1), 'mb', 1, 1, 1000, 1, item=0, name=''),
                   self.line(at(24, 9), 'mb', 0, 0, 0, 1, item=0, name=''), self.line(at(24, 10), 'as', 1, 10)])
        p = self.ledger(30)
        self.assertEqual((p['mailKnown'], p['ahSales'], p['auction'], p['otherIn'], p['income']), (False, 1010, 1000, 0, 1000))
        self.assertEqual(self.ns.GoldPage.view(self.ns.Book.ledger(30), 30, 'income').why, 'Some sale gold may still be in the mailbox')

    def test_a_period_with_its_gold_known_is_the_same_on_the_page(self):
        at = self.clock()
        self.boot([(at(10), 5000), (at(17, 23), 5500), (at(24, 11), 7000)],
                  [self.line(at(17, 22), 'as', 1, 500), self.line(at(17, 23, 30), 'as', 1, 600), self.line(at(20), 'as', 2, 900)])
        p, q = self.period(7), self.ledger(7)
        for key in ('income', 'auction', 'expenses', 'sold', 'change', 'mail'):
            self.assertEqual(p.get(key), q.get(key), key)
        self.assertNotIn('otherFrom', q)
        self.assertEqual(q['flow'][0][:2], (20261218, 600))               # sold after the last gold before the period

    def test_a_box_seen_in_part_does_not_bring_its_gold_twice(self):
        at = self.clock()
        self.boot([(at(23), 5000), (at(24, 11), 6000)],
                  [self.line(at(22), 'as', 1, 1000), self.line(at(22, 12, 1), 'mb', 50, 60, 1000, 1, item=0, name=''),
                   self.line(at(24, 10), 'mb', 0, 0, 0, 1, item=0, name='')])
        p = self.ledger(7)
        self.assertEqual((p['auction'], p['otherIn'], p['income'], p['mailKnown']), (1000, 0, 1000, False))

    def test_a_deposit_paid_before_the_first_trade_is_not_income_when_it_returns(self):
        at = self.clock()
        self.boot([(at(23), 5000)], [self.line(at(20), 'ap', 1, 5000, 100) + '|Horde', self.line(at(21), 'as', 1, 1000, 50, 100)])
        for days in (7, None):
            p = self.ledger(days)
            self.assertEqual((p['auction'], p['income'], p['expenses'], p['start']), (950, 950, 0, at(18, 0) if days == 7 and p['start'] < at(20) else at(20)))

    def test_a_deposit_that_never_returned_is_an_expense_and_one_from_before_the_deposits_were_logged_is_no_income(self):
        at = self.clock()
        self.boot([(at(23), 5000)], [self.line(at(19), 'as', 1, 1000, 50, 70), self.line(at(20), 'ap', 1, 5000, 100) + '|Horde',
                                     self.line(at(21), 'ab', 1, 300)])
        p = self.ledger(7)
        self.assertEqual((p['auction'], p['expenses'], p['otherOut']), (950, 400, 100))

    def test_gold_that_waited_before_the_period_came_in_it(self):
        """The box held 700 when the week began and nothing when the gold was first known."""
        at = self.clock()
        self.boot([(at(23), 5000)], [self.line(at(16), 'as', 1, 700), self.line(at(16, 12, 1), 'mb', 1, 1, 700, 1, item=0, name=''),
                                     self.line(at(19), 'as', 1, 300), self.line(at(19, 12, 1), 'mb', 0, 0, 0, 1, item=0, name='')])
        p = self.ledger(7)
        self.assertEqual((p['ahSales'], p['auction']), (300, 1000))

    def test_other_says_since_when_even_when_the_week_had_no_trades(self):
        at = self.clock()
        self.boot([(at(23), 5000), (at(24, 11), 5400)], [self.line(at(1), 'vs', 1, 9)])
        self.assertEqual(self.ledger(7).get('otherFrom'), at(23))

    def test_a_clock_that_was_wrong_makes_no_endless_chart_and_loses_no_sale(self):
        at = self.clock()
        self.boot([(at(23), 5000)], [self.line(86400 * 3, 'as', 1, 100), self.line(at(20), 'as', 1, 200), self.line(at(24) + 9 * DAY, 'as', 1, 400)])
        p = self.ledger()
        self.assertLessEqual(len(p['flow']), 1100)
        self.assertEqual(p['ahSales'], 700)
        self.assertEqual(p['flow'][-1][:2], (20261224, 400))

    def test_a_crowded_log_is_read_without_a_freeze(self):
        """20,000 mails, each looked at in its own second: every look was compared with all of the day before it."""
        import time
        self.boot([(self.clock()(23), 5000)])
        self.lua.execute("""_log = {}; for i = 1, 20000 do local t = 1780000000 + i * 60
          _log[i] = ("%d|%s|2589|Linen Cloth|1|%d|50|%d|Example Hero"):format(t, i % 3 == 0 and "ab" or i % 3 == 1 and "ae" or "as", 1000 + i % 50, 0) end""")
        began = time.process_time()
        self.lua.eval('function(book) return book.readTwice(_log, "Example Hero") end')(self.ns.Book)
        self.assertLess(time.process_time() - began, 1)

    # ------------------------------------------------------------ the site
    def test_the_same_log_as_the_site(self):
        """The site's tests read the same file: a rule changed on one side only fails here or there."""
        contract = json.loads(CONTRACT.read_text(encoding='utf-8'))
        for case in contract['cases']:
            with self.subTest(case['name']):
                self.boot(case['gold'], case['log'], contract['now'], contract['char'])
                p = dict(self.ns.Book.since(contract['now'] - 7 * DAY if case['period'] == '7d' else None).items())
                want = dict(case['expect'])
                best = want.pop('best', None)
                if best is not None:
                    self.assertEqual(p['best'].copper, best)
                got = {'ah_sales': p['ahSales'], 'deposits': p['deposits'], 'mail_known': p['mailKnown'], 'mail': p.get('mail'), 'moved': p['moved'],
                       'other_in': p['otherIn'], 'other_out': p['otherOut'] - max(-p['deposits'], 0), 'since': p.get('since'),
                       **{k: p[k] for k in ('change', 'vendor', 'purchases', 'repairs', 'flights', 'trainers', 'postage', 'unexplained', 'income', 'expenses', 'sold')}}
                self.assertEqual({k: got[k] for k in want}, want)


if __name__ == '__main__':
    unittest.main()
