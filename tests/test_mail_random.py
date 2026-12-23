"""Random mailboxes: whatever the order of looks, clicks, refusals, reloads, old and new lists, every mail is logged once.
Nearly all mails are equal and only 8 are shown, so a mark given to the wrong mail shows here (22 Dec 2026: 0.28.1 was
wrong in 186 of 250 such boxes)."""
import random
import unittest

import run_tracker as R

DAY, SHOWN = 86400, 8
SOLD = '{sender="AH", subject="Auction %s: Ore", money=%d, daysLeft=%r, invoice={type="%s", name="Ore", player="", bid=%d, buyout=646, deposit=0, cut=32, count=3}}'
BACK = '{sender="AH", subject="Auction expired: Linen Cloth (5)", money=0, daysLeft=%r, att={2589, 5}}'


class Box:
    def __init__(self, seed):
        self.rnd, (self.lua, self.g) = random.Random(seed), R.boot()
        self.t = self.lua.eval('_t')
        self.lies = []                                           # gold said to be certain that is not in the box
        self.server, self.client, self.sent = [], [], 0          # [expires, kind]; (mail, its days left as last told)

    def arrive(self, n):
        for _ in range(n):
            self.server.insert(0, [self.t + 30 * DAY - self.rnd.randint(0, 40), self.rnd.choice('sbeS')])
            self.sent += 1

    def answer(self):
        self.client = [(m, (m[0] - self.t) / DAY) for m in self.server[:SHOWN]]

    def look(self, *events, blind=False, taken=None):
        rows = []
        for m, days in self.client:
            price = 746 if m[1] == 'S' else 646
            gold = 0 if m[1] not in 'sS' or m is taken else price - 46
            if blind:
                rows.append('{subject="Retrieving data", money=%d, daysLeft=%r}' % (gold, days))
            elif m[1] == 'e':
                rows.append(BACK % days)
            else:
                rows.append(SOLD % (('won', gold, days, 'buyer', price) if m[1] == 'b' else ('successful', gold, days, 'seller', price)))
        self.lua.execute('_mail = {%s}; _mail_total = %d; _t = %d' % (', '.join(rows), len(self.server), self.t))
        for event in events or ('MAIL_INBOX_UPDATE',):
            self.g.fire(event)

    def click(self, i, refused=False):
        self.lua.execute('_t = %d; TakeInboxItem(%d, 1)' % (self.t, i + 1))
        if refused:
            self.g.fire('MAIL_FAILED')
            return
        if self.rnd.random() < .5:                               # the gold comes first, the mail leaves with the next answer
            self.look(taken=self.client[i][0])
        self.server.remove(self.client.pop(i)[0])
        self.look()

    def visit(self):
        rnd = self.rnd
        if rnd.random() < .6 or not self.client:                 # else the game still has its last list
            self.answer()
        if rnd.random() < .3:                                    # after a login: the mails are there, what they say is not
            self.look('MAIL_SHOW', 'MAIL_INBOX_UPDATE', blind=True)
            if rnd.random() < .3:
                return self.close(blind=True)
        self.look('MAIL_SHOW', 'MAIL_INBOX_UPDATE')
        for _ in range(rnd.randint(0, 12)):
            self.t += rnd.randint(1, 4)
            what = rnd.random()
            if self.client and what < .6:
                self.click(rnd.randrange(len(self.client)) if rnd.random() < .3 else 0, rnd.random() < .15)
            elif what < .8 or not self.client:
                self.t += 60
                self.answer()
                self.look()
            elif what < .9:
                R.load_addon(self.lua)
                self.g.fire('ADDON_LOADED', 'PriceHead')
                self.g.fire('PLAYER_LOGIN')
                self.look('MAIL_SHOW', 'MAIL_INBOX_UPDATE')
        self.close()

    def close(self, blind=False):
        self.g.fire('MAIL_CLOSED')
        said = [r.split('|') for r in R.log(self.lua) if r.split('|')[1] == 'mb'][-1]
        true = sum({'s': 600, 'S': 700}.get(m[1], 0) for m, _ in self.client)
        if said[7] == '1' and int(said[6]) != true or blind and true and said[7] == '1':
            self.lies.append((said[6], true))

    def empty(self):
        while self.server:
            self.t += 60
            self.answer()
            self.look('MAIL_SHOW', 'MAIL_INBOX_UPDATE')
            while self.client:
                self.t += 1
                self.click(0)
            self.close()

    def logged(self):
        return len([r for r in R.log(self.lua) if r.split('|')[1] != 'mb'])


class RandomMail(unittest.TestCase):
    def test_every_mail_is_logged_once(self):
        wrong = {}
        for seed in range(120):
            box = Box(seed)
            box.arrive(box.rnd.randint(3, 14))
            for _ in range(4):
                box.visit()
                box.t += box.rnd.choice([20, 700, 5000])
                box.arrive(box.rnd.randint(0, 5))
            box.empty()
            if box.logged() != box.sent or box.lies:
                wrong[seed] = (box.sent, box.logged(), box.lies)
        self.assertEqual(wrong, {})


if __name__ == '__main__':
    unittest.main()
