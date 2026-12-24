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
        R.load_addon(self.lua)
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


if __name__ == '__main__':
    unittest.main()
