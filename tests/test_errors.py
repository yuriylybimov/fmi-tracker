"""An error of the addon leaves a trace: a chat line and a record in the file (22 Dec 2026: only the first of a session was
shown and none was kept). A mailbox does not push the other notes out."""
import unittest

import run_tracker as R


class Errors(unittest.TestCase):
    def setUp(self):
        self.lua, self.g = R.boot()
        self.lua.execute('ns_safe = nil')
        self.ns = R.load_addon(self.lua)
        self.g.ns = self.ns
        self.g.fire('ADDON_LOADED', 'PriceHead')
        self.g.fire('PLAYER_LOGIN')

    def fail(self, text, times=1):
        for _ in range(times):
            self.lua.execute('ns.safe(function() error("%s", 0) end)' % text)

    def said(self):
        return self.lua.eval('table.concat(_said, "\\n")')

    def test_each_new_error_is_said_once_and_kept_with_its_count(self):
        self.fail('one', 3)
        self.fail('two')
        self.assertEqual([self.said().count(x + ' (shown once') for x in ('one', 'two')], [1, 1])
        self.assertEqual([(e['text'], e['n'], e['version']) for e in self.lua.eval('PriceHeadDB.err').values()],
                         [('one', 3, self.lua.eval('PriceHead.version')), ('two', 1, self.lua.eval('PriceHead.version'))])

    def test_many_errors_do_not_fill_the_chat_or_the_file(self):
        for i in range(60):
            self.fail('error %d' % i)
        self.assertEqual(self.said().count('shown once'), 3)
        self.assertEqual(self.lua.eval('#PriceHeadDB.err'), 20)
        self.assertEqual(self.lua.eval('PriceHeadDB.err[20].text'), 'error 59')

    def test_status_names_the_last_error(self):
        self.fail('one')
        self.lua.execute('_said = {}; SlashCmdList["PRICEHEAD"]("status")')
        self.assertIn('one', self.said())

    def test_a_full_mailbox_keeps_the_other_notes(self):
        self.lua.execute('ns.Dbg("ap: something to explain")')
        self.lua.execute('for i = 1, 120 do _mail[i] = {sender = "F", subject = "s" .. i, money = 0, daysLeft = 20} end')
        self.g.fire('MAIL_SHOW')
        self.assertIn('ap: something to explain', self.lua.eval('table.concat(PriceHeadDB.dbg, "\\n")'))
        self.assertLessEqual(self.lua.eval('#PriceHeadDB.dbgMail'), 80)


if __name__ == '__main__':
    unittest.main()
