"""0.31.3: the gold of each day a character was played (chars[...].gold) and the first gold known (goldFrom)."""
import unittest

import run_tracker as R

ME = 'PriceHeadDB.chars["Orakh Gorehowl"]'
CLOCK = 'os.time({ year = 2026, month = 12, day = %d, hour = %d, min = %d, sec = 0 })'      # the computer's own time zone


class Gold(unittest.TestCase):
    def boot(self, saved='nil', day=24, hour=12, minute=0, money=100000):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.g = self.lua.globals()
        self.lua.execute('_bags = { [2589] = 1 }; _money = %d; PriceHeadDB = %s' % (money, saved))
        self.clock(day, hour, minute)
        self.login()

    def login(self):
        self.ns = R.load_addon(self.lua)
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.g.fire('PLAYER_LOGIN')
        self.g.fire('PLAYER_ENTERING_WORLD')
        self.g.run_timers()

    def clock(self, day, hour, minute=0):
        self.lua.execute('_t = ' + CLOCK % (day, hour, minute))

    def at(self, day, hour, minute=0):
        return self.lua.eval(CLOCK % (day, hour, minute))

    def gold(self, who=ME):
        """{day: (copper, moment)} of a character."""
        t = self.lua.eval(who + '.gold')
        return {k: (v[1], v[2]) for k, v in t.items()} if t else {}

    def first(self, who=ME):
        t = self.lua.eval(who + '.goldFrom')
        return t and (t[1], t[2])

    def test_a_day_keeps_its_last_gold_and_when_it_was(self):
        self.boot()
        self.clock(24, 13)
        self.g.setmoney(120000)
        self.assertEqual(self.gold(), {20261224: (120000, self.at(24, 13))})
        self.assertEqual(self.first(), (100000, self.at(24, 12)))

    def test_gold_from_the_mail_is_the_characters_gold_at_once(self):
        """The site reads `money`; it waited for a change of the bags (25 Dec: 818g of sales were missing after a logout)."""
        self.boot()
        bags_at = self.lua.eval(ME + '.bagsAt')
        self.clock(24, 13)
        self.g.setmoney(120000)
        self.lua.execute('_bags = {}; _money = 0; fire("PLAYER_LOGOUT")')
        self.assertEqual(self.lua.eval(ME + '.money'), 120000)
        self.assertEqual(self.lua.eval(ME + '.bagsAt'), bags_at)      # the bags were not read again
        self.login()                                                  # and the next login adds no day or first gold of its own
        self.assertEqual(self.first(), (100000, self.at(24, 12)))
        self.assertEqual(sorted(self.gold()), [20261224])

    def test_midnight_starts_a_new_day_and_leaves_the_old_one(self):
        self.boot(hour=23, minute=0)
        self.clock(24, 23, 59)
        self.g.setmoney(110000)
        self.clock(25, 0, 1)
        self.g.setmoney(90000)
        self.assertEqual(self.gold(), {20261224: (110000, self.at(24, 23, 59)), 20261225: (90000, self.at(25, 0, 1))})

    def test_days_without_the_game_are_not_written(self):
        self.boot()
        self.clock(28, 12)
        self.g.setmoney(130000)
        self.assertEqual(sorted(self.gold()), [20261224, 20261228])

    def test_the_zero_of_a_logout_is_no_gold(self):
        self.boot()
        self.lua.execute('_bags = {}; _money = 0; fire("PLAYER_MONEY"); fire("PLAYER_LOGOUT"); run_timers()')
        self.assertEqual(self.gold(), {20261224: (100000, self.at(24, 12))})

    def test_a_character_who_spent_everything_has_zero(self):
        self.boot()
        self.clock(24, 13)
        self.g.setmoney(0)
        self.assertEqual(self.gold(), {20261224: (0, self.at(24, 13))})

    def test_the_first_gold_comes_from_the_file_an_older_version_wrote(self):
        """Every character of the file, not only the one who logs in."""
        old = ('{ chars = { ["Orakh Gorehowl"] = { money = 50000, bagsAt = %s }, ["Bank Alt"] = { money = 700, bagsAt = %s }, '
               '["Never Read"] = { level = 3 } } }' % (CLOCK % (20, 9, 0), CLOCK % (19, 9, 0)))
        self.boot(saved=old)
        self.assertEqual(self.first(), (50000, self.at(20, 9)))
        self.assertEqual(self.gold(), {20261220: (50000, self.at(20, 9)), 20261224: (100000, self.at(24, 12))})
        self.assertEqual(self.first('PriceHeadDB.chars["Bank Alt"]'), (700, self.at(19, 9)))
        self.assertEqual(self.gold('PriceHeadDB.chars["Bank Alt"]'), {20261219: (700, self.at(19, 9))})
        self.assertIsNone(self.first('PriceHeadDB.chars["Never Read"]'))

    def test_a_reload_keeps_the_first_gold_and_the_days(self):
        self.boot()
        self.g.fire('PLAYER_LOGOUT')
        self.clock(26, 12)
        self.lua.execute('_money = 300000')
        self.login()
        self.assertEqual(self.first(), (100000, self.at(24, 12)))
        self.assertEqual(sorted(self.gold()), [20261224, 20261226])


    def test_a_logout_before_the_first_reading_is_no_first_gold(self):
        """A new install: the client's zero would have been the first gold for good."""
        for money_first in (False, True):
            with self.subTest(money_first):
                self.lua = R.LuaRuntime(unpack_returned_tuples=True)
                self.lua.execute(R.PRELUDE)
                self.g = self.lua.globals()
                self.clock(24, 12)
                self.lua.execute('PriceHeadDB = nil; _bags = { [2589] = 1 }')
                R.load_addon(self.lua)
                for event in (('ADDON_LOADED', 'PriceHead'), ('PLAYER_LOGIN',), ('PLAYER_ENTERING_WORLD',)):
                    self.g.fire(*event)
                if money_first:
                    self.g.fire('PLAYER_MONEY')
                self.lua.execute('_bags = {}; _money = 0; fire("PLAYER_LOGOUT")')
                seen = (100000, self.at(24, 12)) if money_first else None
                self.assertEqual(self.first(), seen)
                self.assertEqual(self.gold(), {20261224: seen} if seen else {})

    def test_a_saved_zero_with_empty_bags_is_no_first_gold(self):
        """0.1.0 could save the zero of a logout (a level 90 with 93,000 gold in the owner's archive)."""
        for bags in ('{}', 'nil'):
            self.boot(saved='{ chars = { ["Bank Alt"] = { money = 0, bags = %s, bagsAt = %s } } }' % (bags, CLOCK % (19, 9, 0)))
            self.assertIsNone(self.first('PriceHeadDB.chars["Bank Alt"]'))
        self.boot(saved='{ chars = { ["New Alt"] = { money = 0, bags = { [6948] = 1 }, bagsAt = %s } } }' % (CLOCK % (19, 9, 0)))
        self.assertEqual(self.first('PriceHeadDB.chars["New Alt"]'), (0, self.at(19, 9)))

    def test_a_night_past_midnight_without_a_change_has_the_new_day(self):
        self.boot(hour=23)
        self.clock(25, 1)
        self.lua.execute('_bags = {}; _money = 0; fire("PLAYER_LOGOUT")')
        self.assertEqual(self.gold(), {20261224: (100000, self.at(24, 23)), 20261225: (100000, self.at(25, 1))})

    def test_a_zero_that_cannot_be_told_from_a_logout_does_not_confirm_the_old_gold(self):
        """Empty bags and the last copper sent away: not known, so the old gold keeps its own moment."""
        self.boot(hour=23)
        self.clock(25, 1)
        self.lua.execute('_bags = {}; setmoney(0); fire("PLAYER_LOGOUT")')
        self.assertEqual(self.gold(), {20261224: (100000, self.at(24, 23))})

    def test_a_damaged_character_does_not_stop_the_others(self):
        t = CLOCK % (19, 9, 0)
        alts = ', '.join('["Alt %d"] = { money = %d, bagsAt = %s }' % (i, i, t) for i in range(1, 9))
        self.boot(saved='{ chars = { %s, bad = 5, huge = { money = 1, bagsAt = 1e300 }, text = { money = 1, bagsAt = %s, gold = "x" }, '
                        'words = { money = "a", bagsAt = "b" } } }' % (alts, t))
        for i in range(1, 9):
            self.assertEqual(self.first('PriceHeadDB.chars["Alt %d"]' % i), (i, self.at(19, 9)))
        self.assertIsNone(self.first('PriceHeadDB.chars.huge'))
        self.assertEqual(self.gold('PriceHeadDB.chars.text'), {20261219: (1, self.at(19, 9))})

    def test_the_days_of_an_older_version_in_between_are_added(self):
        """0.31.3, then an older version, then this one; a newer amount of the day is not replaced by an older one."""
        for kept in (True, False):
            self.boot(saved='{ chars = { Alt = { money = 7, bagsAt = %s, goldFrom = { 1, 2 }, gold = { [20261223] = { 5, %s } } } } }'
                      % (CLOCK % (23, 10, 0), CLOCK % (23, 11 if kept else 9, 0)))
            want = (5, self.at(23, 11)) if kept else (7, self.at(23, 10))
            self.assertEqual((self.gold('PriceHeadDB.chars.Alt'), self.first('PriceHeadDB.chars.Alt')), ({20261223: want}, (1, 2)))

    def test_a_load_in_another_time_zone_changes_no_day(self):
        """The saved reading is already there under the day of the old zone: its day here is another one."""
        t, late = CLOCK % (25, 1, 0), CLOCK % (24, 23, 0)
        for money, gold in ((90, '{ [20261226] = { 90, %s }, [20261225] = { 100, %s } }' % (t, late)),       # the same reading
                            (90, '{ [20261224] = { 120, %s + 60 } }' % t)):                                  # a newer one
            self.boot(saved='{ chars = { Alt = { money = %d, bagsAt = %s, goldFrom = { 1, 2 }, gold = %s } } }' % (money, t, gold))
            self.assertEqual(self.gold('PriceHeadDB.chars.Alt'),
                             {k: (v[1], v[2]) for k, v in self.lua.eval(gold).items()})

    def test_a_damaged_day_does_not_keep_the_saved_gold_out(self):
        t = CLOCK % (19, 9, 0)
        for entry in ('5', 'true', '{}', '{ 5, "x" }'):
            with self.subTest(entry):
                self.boot(saved='{ chars = { Alt = { money = 7, bagsAt = %s, gold = { [20261219] = %s } } } }' % (t, entry))
                self.assertEqual((self.first('PriceHeadDB.chars.Alt'), self.gold('PriceHeadDB.chars.Alt')),
                                 ((7, self.at(19, 9)), {20261219: (7, self.at(19, 9))}))

    def test_the_bags_are_read_without_this_file(self):
        """The game loads a file new to the .toc only after a restart: after an update and a /reload it is not there."""
        self.boot()
        self.ns['Gold'] = None
        self.lua.execute('_bags = { [2770] = 3 }; setmoney(5); fire("PLAYER_LOGOUT")')
        self.assertEqual(self.lua.eval(ME + '.bags[2770]'), 3)
        self.assertIsNone(self.lua.eval('PriceHeadDB.err'))


if __name__ == '__main__':
    unittest.main()
