"""Sell from Watch, the screen: the "FMI" tab at the auction house (Sell/UI.lua) on the widget fake of run_tracker.py.
The screen only shows ns.Queue and forwards clicks and keys to it; these tests read what a player would see.
0.14.4: a TSM-style post list (one row per entry, Post / Skip on the row, inline edits, the lots of one row below)."""
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

ROOT = Path(__file__).resolve().parents[1]
AUCTIONEER = 21


@unittest.skipIf(R is None, 'lupa is not installed')
class SellUI(unittest.TestCase):
    def setUp(self):
        self.lua = R.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(R.PRELUDE)
        self.lua.execute('FMITrackerDB = nil')
        self.ns = R.load_addon(self.lua)
        g = self.lua.globals()
        g.ns = self.ns                                   # a test-only global of this runtime
        g.fire('ADDON_LOADED', 'FMITracker')
        g.fire('PLAYER_LOGIN')
        self.run_('FMITrackerAppData = { v = 2, faction = "Horde", at = _t - 600, watch = {}, items = {}, vn = {} }; '
                  'FMITrackerDB.sell = {}; AuctionHouseFrame = CreateFrame("Frame"); '
                  'GameTooltip = CreateFrame("GameTooltip"); GameTooltip._lines = {}; '
                  'GameTooltip.AddLine = function(self, t) self._lines[#self._lines + 1] = t; _texts[#_texts + 1] = t end; '
                  'GameTooltip.ClearLines = function(self) self._lines = {} end; '
                  'AuctionHouseFrame.CommoditiesSellFrame = CreateFrame("Frame"); '
                  'AuctionHouseFrame.ItemSellFrame = CreateFrame("Frame")')

    def run_(self, code):
        return self.lua.execute(code)

    def ev(self, code):
        return self.lua.eval(code)

    def L(self, key, sub=None):
        t = self.ns['L'][key]
        return t[sub] if sub else t

    def commodity(self, item_id, usual, rows, *stacks, per_day='nil'):
        """A watched commodity with app data (usual, perDay), a book of rows (price, units[, own]) and stacks."""
        lots = ', '.join('{ unitPrice = %d, quantity = %d, containsOwnerItem = %s }'
                         % (r[0], r[1], 'true' if len(r) > 2 and r[2] else 'false') for r in rows)
        self.run_('_ah.status[%d] = 2; FMITrackerAppData.watch[%d] = true; '
                  'FMITrackerAppData.items[%d] = { %d, %d, 100, 1, %s, 0, %d }; _ah.commodity[%d] = { %s }'
                  % (item_id, item_id, item_id, usual, usual, per_day, usual, item_id, lots))
        for bag, slot, n in stacks:
            self.run_('_slots[%d] = _slots[%d] or {}; _slots[%d][%d] = { id = %d, n = %d }'
                      % (bag, bag, bag, slot, item_id, n))

    def open_tab(self):
        self.lua.globals().fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)
        self.run_('click(_ahtabs[1].button)')

    def ui(self):
        return self.ev('FMITracker.sellUI()')

    def scan(self):
        self.run_('click(FMITracker.sellUI().scan); ah_answer_all()')

    def row(self, i):
        return self.ev('FMITracker.sellUI().rows[%d]' % i)

    def cur(self):
        return self.ev('ns.Queue.Current().entry.itemId')

    def coins(self, c):
        return self.ev('ns.coins(%d)' % c)

    def three(self):
        """Three watched commodities, in the queue's order 2770, 2589, 3001."""
        self.commodity(2770, 600, [(600, 100)], (0, 1, 40))
        self.commodity(2589, 500, [(500, 100)], (0, 2, 30))
        self.commodity(3001, 400, [(400, 100)], (0, 3, 20))

    def state(self):
        return self.ev('(ns.Queue.State())')

    def shown(self, w):
        return bool(w._shown)

    # ---------------------------------------------------------------- the tab

    def test_tab_is_created_once_when_the_auction_house_opens(self):
        g = self.lua.globals()
        g.fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', 5)            # a merchant
        self.assertEqual(self.ev('#_ahtabs'), 0)
        g.fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)
        self.assertEqual(self.ev('#_ahtabs'), 1)
        t = self.ev('_ahtabs[1]')
        self.assertEqual((t.id, t.text), ('FMITrackerSell', self.L('tab')))
        self.assertEqual(self.ev('_ahtabs[1].frame:GetParent() == AuctionHouseFrame'), True)
        g.fire('AUCTION_HOUSE_CLOSED')
        g.fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)   # the next visit
        g.fire('AUCTION_HOUSE_SHOW')
        self.assertEqual(self.ev('#_ahtabs'), 1)
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.run_('click(_ahtabs[1].button)')
        self.assertTrue(self.shown(self.ev('_ahtabs[1].frame')))
        self.assertEqual(self.ev('#_ah.sent'), 0)                     # the tab never scans by itself
        self.assertEqual(self.state(), 'idle')
        self.assertEqual(self.ui().scan._text, self.L('scan'))
        self.run_('click(FMITracker.sellUI().scan)')
        self.assertEqual(self.ev('#_ah.sent'), 1)
        self.assertEqual(self.ui().scan._text, self.L('scanning') % (0, 1))
        self.assertFalse(self.ui().scan._enabled)

    def test_auction_house_show_also_creates_the_tab_once(self):
        g = self.lua.globals()
        g.fire('AUCTION_HOUSE_SHOW')
        g.fire('AUCTION_HOUSE_SHOW')
        g.fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)
        self.assertEqual(self.ev('#_ahtabs'), 1)

    def test_no_auction_house_frame_no_tab(self):
        self.run_('AuctionHouseFrame = nil')
        self.lua.globals().fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)
        self.assertEqual(self.ev('#_ahtabs'), 0)
        self.assertEqual(self.ev('#_said'), 0)                         # no error printed
        self.run_('AuctionHouseFrame = CreateFrame("Frame")')
        self.lua.globals().fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)
        self.assertEqual(self.ev('#_ahtabs'), 1)

    def test_the_screen_uses_blizzard_templates(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        u = self.ui()
        for w in (u.scan, u.save, self.row(1).post, self.row(1).skip):
            self.assertEqual(w._template, 'UIPanelButtonTemplate')
        for k in ('qty', 'gold', 'silver', 'copper'):
            self.assertEqual(self.ev('FMITracker.sellUI().edit.%s._template' % k), 'InputBoxTemplate')
        self.assertEqual(u.list._template, 'InsetFrameTemplate')
        self.assertEqual(u.lots._template, 'InsetFrameTemplate')

    # ---------------------------------------------------------------- the rows

    def test_rows_exist_on_open_with_app_prices(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 50, [(50, 100)], (0, 2, 10))
        self.run_('FMITrackerAppData.items[2589][7] = nil; FMITrackerAppData.items[2589][1] = 45')   # market only
        self.run_('C_Item.GetItemIconByID = function(id) return 1000 + id end')
        self.open_tab()
        self.assertEqual(self.ev('#_ah.sent'), 0)                               # no search on open
        u = self.ui()
        self.assertTrue(self.shown(u.scan))
        self.assertTrue(self.shown(u.list))
        r1, r2 = self.row(1), self.row(2)
        self.assertEqual((r1.name._text, r1.qty._text), ('Copper Ore', self.L('qty') % 20))
        self.assertEqual((r2.name._text, r2.qty._text), ('Linen Cloth', self.L('qty') % 10))
        self.assertEqual(r1.price._text, self.L('approx') % self.coins(600))      # the app's usual price
        self.assertEqual(r2.price._text, self.L('approx') % self.coins(45))       # else its market price
        self.assertEqual(self.ev('FMITracker.sellUI().rows[1].icon._tex'), 3770)
        self.assertEqual((r1.pct._text or '', r1.get._text or ''), ('', ''))
        self.assertFalse(self.shown(r1.warn))
        self.assertFalse(self.shown(self.row(3)))
        for r in (r1, r2):                                                       # nothing to post before the scan
            self.assertTrue(self.shown(r.post))
            self.assertFalse(r.post._enabled)
            self.assertFalse(r.skip._enabled)
        self.assertFalse(self.shown(u.save))                                     # nothing unsaved, data fresh
        self.assertFalse(self.shown(u.lots))
        self.scan()                                                              # live prices
        self.assertEqual(r1.price._text, self.coins(600))
        self.assertEqual(r1.pct._text, self.L('pct') % 100)
        c = self.ev('ns.Queue.Current()')
        self.assertEqual(r1.get._text, self.L('youGet') % self.coins(c.net))
        self.assertTrue(r1.post._enabled and r1.skip._enabled)
        self.assertTrue(r2.post._enabled and r2.skip._enabled)
        self.assertEqual(r2.pct._text or '', '')                                 # no usual: no %

    def test_row_post_posts_that_row(self):
        self.three()
        self.open_tab()
        self.scan()
        self.assertEqual(self.cur(), 2770)
        self.run_('click(FMITracker.sellUI().rows[2].post)')                     # the second row, at once
        p = self.ev('_ah.posts[1]')
        self.assertEqual((self.ev('#_ah.posts'), p.qty, p.unitPrice), (1, 30, 500))
        self.assertEqual(self.ev('ns.Queue.Entries()[2].result.state'), 'posted')
        r2 = self.row(2)
        self.assertEqual(r2.get._text, self.L('state', 'posted'))
        self.assertEqual(r2._alpha, 0.5)                                         # dimmed
        self.assertFalse(self.shown(r2.post))
        self.assertEqual(self.cur(), 2770)                                       # the first open row is next
        self.run_('FMITracker.sellPost()')                                        # the key: the first open row
        self.assertEqual(self.ev('_ah.posts[2].unitPrice'), 600)
        self.assertEqual(self.cur(), 3001)

    def test_row_skip_skips_that_row(self):
        self.three()
        self.open_tab()
        self.scan()
        self.run_('click(FMITracker.sellUI().rows[3].skip)')
        self.assertEqual(self.ev('ns.Queue.Entries()[3].result.state'), 'skipped')
        self.assertIsNone(self.ev('ns.Queue.Entries()[1].result'))
        self.assertEqual(self.row(3).get._text, self.L('state', 'skipped'))
        self.assertEqual(self.row(3)._alpha, 0.5)
        self.assertEqual(self.row(3).price._text or '', '')                      # skipped: no price
        self.assertEqual(self.cur(), 2770)
        self.run_('FMITracker.sellSkip()')
        self.assertEqual(self.cur(), 2589)
        self.run_('click(FMITracker.sellUI().rows[2].skip)')
        self.assertEqual(self.state(), 'done')
        self.assertEqual(self.ui().message._text, self.L('summary') % (0, self.L('youGet') % self.coins(0),
                                                                      self.coins(0), 3))
        self.assertTrue(self.shown(self.ui().list))                              # the rows stay, then one line

    def test_row_buttons_wait_for_the_dialog_and_the_refresh(self):
        self.three()
        self.open_tab()
        self.scan()
        self.run_('_ah.needsConfirm = true; click(FMITracker.sellUI().rows[1].post)')
        self.assertEqual(self.state(), 'confirm')
        r1, r2 = self.row(1), self.row(2)
        self.assertEqual(r1.get._text, self.L('state', 'confirm'))
        self.assertFalse(r1.post._enabled)
        self.assertTrue(r1.skip._enabled)
        self.assertFalse(r2.post._enabled or r2.skip._enabled)                  # the game's dialog first
        self.run_('FMITracker.sellUI().rows[2].skip._h.OnClick(FMITracker.sellUI().rows[2].skip)')   # a stray click
        self.assertIsNone(self.ev('ns.Queue.Entries()[1].result'))               # never skips another row
        self.run_('click(FMITracker.sellUI().rows[1].skip); _ah.needsConfirm = false')
        self.assertEqual(self.cur(), 2589)
        self.run_('_t = _t + 61; click(FMITracker.sellUI().rows[2].post)')       # an old book: asked again
        self.assertEqual(self.state(), 'refreshing')
        self.assertEqual(r2.get._text, self.L('state', 'refreshing'))
        self.assertFalse(r2.post._enabled)
        self.run_('ah_answer_all(); _slots[0][2] = nil; click(FMITracker.sellUI().rows[2].post)')
        self.assertEqual(self.state(), 'gone')
        self.assertEqual(r2.get._text, self.L('state', 'gone'))
        self.assertTrue(r2.skip._enabled)

    def test_post_button_says_post_anyway_and_turns_yellow_on_warnings(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 500, [(300, 100)], (0, 2, 10))                    # 40% under the usual: below_min
        self.commodity(3001, 500, [(420, 100)], (0, 3, 10))                    # 16% under: cheap
        self.open_tab()
        self.scan()
        r = [self.row(i) for i in (1, 2, 3)]
        self.assertEqual([x.post._text for x in r], [self.L('post'), self.L('postAnyway'), self.L('post')])
        vertex = lambda i: list(self.ev('FMITracker.sellUI().rows[%d].post:GetNormalTexture()._vertex' % i).values())
        self.assertEqual([vertex(i) for i in (1, 2, 3)], [[1, 1, 1], [1, 0.82, 0], [1, 0.82, 0]])
        self.run_('FMITracker.sellPost()')                                        # 2770 posted
        self.assertEqual(self.cur(), 2589)
        self.run_('FMITracker.sellPost()')
        self.assertEqual(self.ev('#_ah.posts'), 1)                               # the key never posts on below_min
        self.run_('click(FMITracker.sellUI().rows[2].post)')                     # a click on "Post anyway" does
        self.assertEqual(self.ev('#_ah.posts'), 2)

    def test_warning_icon_tooltip_lists_all_warnings(self):
        # our own 50 at 3s are the lowest: proposed 300, under 70% of the usual 600 (below_min), own lots, data 7 h old
        self.commodity(2770, 600, [(300, 50, True), (310, 500)], (0, 1, 20))
        self.commodity(2589, 50, [(50, 100)], (0, 2, 10))
        self.run_('FMITrackerAppData.at = _t - 7 * 3600')
        self.open_tab()
        self.scan()
        r1 = self.row(1)
        self.assertTrue(self.shown(r1.warn))
        self.run_('local w = FMITracker.sellUI().rows[1].warn; w._h.OnEnter(w)')
        lines = list(self.ev('GameTooltip._lines').values())
        self.assertEqual(lines, [self.L('warn', 'below_min') % self.coins(420),
                                 self.L('warn', 'own') % (50, self.coins(300)),
                                 self.L('warn', 'stale') % 7])
        self.assertTrue(self.shown(self.row(2).warn))                            # stale too
        self.run_('FMITrackerAppData.at = _t; _t = _t + 61; click(FMITracker.sellUI().rows[2].post); ah_answer_all()')
        self.assertFalse(self.shown(self.row(2).warn))                          # fresh data: no warning, no icon

    def test_many_rows_scroll_with_the_wheel(self):
        for i in range(12):
            self.commodity(5000 + i, 1000 - i, [(1000 - i, 100)], (0, i + 1, 1))
        self.open_tab()
        self.scan()
        n = len(self.ev('FMITracker.sellUI().rows'))
        self.assertLess(n, 12)
        self.assertEqual(self.row(1).name._text, self.ev('ns.Queue.Entries()[1].name'))
        self.run_('FMITracker.sellUI().list._h.OnMouseWheel(FMITracker.sellUI().list, -1)')
        self.assertEqual(self.row(1).name._text, self.ev('ns.Queue.Entries()[2].name'))
        self.run_('click(FMITracker.sellUI().rows[1].post)')                     # the row's own entry posts
        self.assertEqual(self.ev('_ah.posts[1].unitPrice'), 999)
        self.run_('ns.Queue.Open(12)')
        self.assertEqual(self.ev('FMITracker.sellUI().rows[%d].name._text' % n), self.ev('ns.Queue.Entries()[12].name'))

    # ---------------------------------------------------------------- editing in place

    def boxes(self):
        return tuple(self.ev('FMITracker.sellUI().edit.%s._text' % k) or '' for k in ('gold', 'silver', 'copper'))

    def test_inline_price_edit_applies_on_enter_and_cancels_on_escape(self):
        self.three()
        self.open_tab()
        self.scan()
        e = 'FMITracker.sellUI().edit'
        self.assertFalse(self.shown(self.ev(e + '.gold')))
        self.run_('click(FMITracker.sellUI().rows[1].priceBtn)')
        self.assertTrue(self.shown(self.ev(e + '.gold')))
        self.assertFalse(self.shown(self.row(1).price))                          # the boxes stand in its place
        self.assertEqual(self.boxes(), ('', '6', '0'))                           # what Post would send
        self.assertTrue(self.ev(e + '.gold:HasFocus()'))
        self.run_('type_in(%s.silver, "5")' % e)
        self.assertEqual(self.ev('ns.Queue.Current().price'), 600)               # nothing until Enter
        self.run_('%s.silver._h.OnEnterPressed(%s.silver)' % (e, e))
        self.assertEqual(self.ev('ns.Queue.Current().price'), 500)
        self.assertFalse(self.shown(self.ev(e + '.gold')))
        self.assertEqual(self.row(1).price._text, self.coins(500))
        self.run_('click(FMITracker.sellUI().rows[1].priceBtn); type_in(%s.silver, "9"); '
                  '%s.silver._h.OnEscapePressed(%s.silver)' % (e, e, e))
        self.assertEqual(self.ev('ns.Queue.Current().price'), 500)               # Esc: nothing changes
        self.assertFalse(self.shown(self.ev(e + '.silver')))
        self.run_('click(FMITracker.sellUI().rows[1].priceBtn); type_in(%s.silver, "7"); %s.silver:ClearFocus(); '
                  'run_timers()' % (e, e))
        self.assertEqual(self.ev('ns.Queue.Current().price'), 700)               # focus lost applies too
        self.assertFalse(self.shown(self.ev(e + '.silver')))
        # the quantity, on another row: the row becomes the card; the typed number is clamped to the bags
        self.run_('click(FMITracker.sellUI().rows[2].qtyBtn)')
        self.assertEqual(self.cur(), 2589)
        self.assertTrue(self.shown(self.ev(e + '.qty')))
        self.assertEqual(self.ev(e + '.qty._text'), '30')
        self.run_('type_in(%s.qty, "500"); %s.qty._h.OnEnterPressed(%s.qty)' % (e, e, e))
        self.assertEqual(self.ev('ns.Queue.Current().qty'), 30)
        self.assertEqual(self.row(2).qty._text, self.L('qty') % 30)
        self.run_('click(FMITracker.sellUI().rows[2].qtyBtn); type_in(%s.qty, "12"); %s.qty._h.OnEnterPressed(%s.qty)'
                  % (e, e, e))
        self.assertEqual(self.row(2).qty._text, self.L('qty') % 12)
        self.run_('click(FMITracker.sellUI().rows[2].post)')
        self.assertEqual(self.ev('_ah.posts[1].qty'), 12)

    def test_typing_never_carries_to_another_row_and_post_sends_what_the_box_shows(self):
        self.three()
        self.open_tab()
        self.scan()
        e = 'FMITracker.sellUI().edit'
        self.run_('click(FMITracker.sellUI().rows[1].priceBtn); type_in(%s.silver, "9")' % e)
        self.run_('click(FMITracker.sellUI().rows[2].skip)')                     # ends the typing first: applied
        self.assertEqual(self.ev('ns.Queue.Entries()[1].summary.price'), 900)
        self.assertFalse(self.shown(self.ev(e + '.silver')))
        self.run_('click(FMITracker.sellUI().rows[1].priceBtn); type_in(%s.silver, "8")' % e)
        self.run_('ns.Queue.Open(3)')                                            # the card changes under the boxes
        self.assertFalse(self.shown(self.ev(e + '.silver')))
        self.assertEqual(self.ev('ns.Queue.Current().price'), 400)               # not the typed 8s
        self.assertEqual(self.ev('ns.Queue.Entries()[1].summary.price'), 900)
        self.run_('click(FMITracker.sellUI().rows[1].priceBtn); type_in(%s.silver, "8")' % e)
        self.run_('click(FMITracker.sellUI().rows[1].post)')                     # posts what was typed
        self.assertEqual(self.ev('_ah.posts[1].unitPrice'), 800)
        self.run_('_t = _t + 61; ns.Queue.Post(false); click(FMITracker.sellUI().rows[3].priceBtn)')   # asked again
        self.assertEqual(self.state(), 'refreshing')
        self.assertFalse(self.shown(self.ev(e + '.gold')))

    def test_retail_hides_the_copper_box(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.run_('WOW_PROJECT_ID = 1')
        self.open_tab()
        self.scan()
        e = 'FMITracker.sellUI().edit'
        self.run_('click(FMITracker.sellUI().rows[1].priceBtn)')
        self.assertFalse(self.shown(self.ev(e + '.copper')))
        self.assertFalse(self.shown(self.ev(e + '.coppericon')))
        self.assertEqual(self.ev(e + '.gold._max'), 7)
        self.run_('%s.copper._text = "55"; type_in(%s.silver, "7"); %s.silver._h.OnEnterPressed(%s.silver)'
                  % (e, e, e, e))
        self.assertEqual(self.ev('ns.Queue.Current().price'), 700)               # the hidden copper box counts 0
        self.assertTrue(self.row(1).post._enabled)

    # ---------------------------------------------------------------- the lots under the list

    def test_level_click_prices_the_clicked_row(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 500, [(480, 3, True), (500, 40), (520, 200)], (0, 2, 10))
        self.run_('FMITrackerAppData.watch[4000] = true; FMITrackerAppData.items[4000] = { 900, 900, 1, 1, nil, 0, 900 }; '
                  '_slots[0][3] = { id = 4000, n = 1 }; '
                  '_ah.items["4000:0:0:0"] = { { buyoutAmount = 880, quantity = 1 }, { buyoutAmount = 950, quantity = 1 } }')
        self.open_tab()
        self.scan()
        u = self.ui()
        lots = lambda k: self.ev('FMITracker.sellUI().lots.rows[%d]' % k)
        self.assertTrue(self.shown(u.lots))                                      # the first open row's lots
        self.assertEqual(lots(1).price._text, self.coins(600))
        self.assertFalse(self.shown(lots(2)))
        self.run_('local r = FMITracker.sellUI().rows[2]; r._h.OnEnter(r); r._h.OnMouseDown(r, "LeftButton"); '
                  'r._h.OnLeave(r)')                                              # a clicked row's lots stay
        self.assertEqual([lots(k).price._text for k in (1, 2, 3)], [self.coins(p) for p in (480, 500, 520)])
        self.assertEqual([lots(k).avail._text for k in (1, 2, 3)], ['3', '40', '200'])
        self.assertEqual([lots(k).pct._text for k in (1, 2, 3)], [self.L('pct') % p for p in (96, 100, 104)])
        self.assertEqual([lots(k).own._text or '' for k in (1, 2, 3)], [self.L('yours'), '', ''])
        self.assertTrue(self.shown(self.row(2).pick))                            # whose lots these are
        self.assertTrue(self.shown(self.row(1).sel))                             # the key's row stays marked
        self.run_('click(FMITracker.sellUI().lots.rows[3])')                     # a commodity: the level's price
        self.assertEqual(self.cur(), 2589)
        self.assertEqual(self.ev('ns.Queue.Current().price'), 520)
        self.assertEqual(self.row(2).price._text, self.coins(520))
        self.run_('local r = FMITracker.sellUI().rows[3]; r._h.OnMouseDown(r, "LeftButton"); '
                  'click(FMITracker.sellUI().lots.rows[2])')
        self.assertEqual(self.cur(), 4000)
        self.assertEqual(self.ev('ns.Queue.Current().price'), 949)               # an item: one copper below
        self.run_('click(FMITracker.sellUI().rows[3].skip)')                     # done with it: the key's row's lots
        self.run_('_ah.commodity[2770] = {}; _t = _t + 61; ns.Queue.Open(1); ah_answer_all()')
        self.assertTrue(self.shown(u.lots))
        self.assertEqual((u.lots.empty._text, self.shown(u.lots.empty)), (self.L('noLots'), True))
        self.assertFalse(self.shown(lots(1)))

    def test_lots_are_capped_at_six(self):
        self.commodity(2770, 600, [(600 + i, 10) for i in range(9)], (0, 1, 20))
        self.open_tab()
        self.scan()
        self.assertEqual(len(self.ev('FMITracker.sellUI().lots.rows')), 6)

    # ---------------------------------------------------------------- the top line

    def test_save_button_shows_unsaved_count(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        u = self.ui()
        self.assertFalse(self.shown(u.save))
        self.run_('ns.Noted(); ns.Noted()')
        self.assertTrue(self.shown(u.save))
        self.assertEqual(u.save._text, self.L('saveN') % 2)
        self.assertEqual(u.save._template, 'UIPanelButtonTemplate')
        self.run_('click(FMITracker.sellUI().save)')
        self.assertEqual(self.ev('_reloads'), 1)
        self.assertFalse(self.ev('FMITracker.buttonShown()'))                     # no second button under the window

    def test_save_button_loads_stale_app_prices(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.run_('FMITrackerAppData.written = _t - 7200')
        self.open_tab()
        u = self.ui()
        self.assertTrue(self.shown(u.save))
        self.assertEqual(u.save._text, self.L('loadPrices'))

    def test_duration_setting_fixed_value_is_used(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        slash = lambda m: self.run_('SlashCmdList["FMITRACKER"]("%s")' % m)
        slash('duration 12')                                                     # not a Forever duration
        self.assertIsNone(self.ev('FMITrackerDB.opt.duration'))
        slash('duration 8')
        self.assertEqual(self.ev('FMITrackerDB.opt.duration'), 8)
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Current().duration'), 8)
        self.run_('click(FMITracker.sellUI().rows[1].post)')
        self.assertEqual(self.ev('_ah.posts[1].duration'), 2)                    # 8 h is the second index
        slash('duration auto')
        self.assertIsNone(self.ev('FMITrackerDB.opt.duration'))

    # ---------------------------------------------------------------- one sentence instead of the list

    def test_empty_states_say_what_to_do(self):
        self.run_('FMITrackerAppData = nil')
        self.open_tab()
        u = self.ui()
        self.assertEqual((u.message._text, self.shown(u.message)), (self.L('noData'), True))
        self.assertFalse(self.shown(u.list))
        self.assertFalse(self.shown(u.lots))
        self.assertFalse(self.shown(u.scan))
        self.run_('FMITrackerAppData = { v = 2, faction = "Horde", at = _t, watch = {}, items = {} }; '
                  'FMITracker.sellUI().frame:Hide(); FMITracker.sellUI().frame:Show()')
        self.assertEqual(u.message._text, self.L('watchEmpty'))
        self.assertFalse(self.shown(u.scan))
        self.run_('FMITrackerAppData.watch[2770] = true; fire("BAG_UPDATE_DELAYED")')  # watched, not in the bags
        self.assertEqual(u.message._text, self.L('noneInBags'))
        self.assertTrue(self.shown(u.scan))
        self.run_('click(FMITracker.sellUI().scan)')
        self.assertEqual(self.state(), 'done')
        self.assertEqual(u.message._text, self.L('noneInBags'))
        self.assertFalse(self.shown(u.list))

    def test_stuck_state_says_relog(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 50, [(50, 100)], (0, 2, 20))
        self.open_tab()
        self.run_('click(FMITracker.sellUI().scan); run_timers()')       # the first search times out
        self.assertEqual(self.state(), 'stuck')
        u = self.ui()
        self.assertEqual((u.message._text, self.shown(u.message)), (self.L('stuck'), True))
        self.assertFalse(self.shown(u.list))
        self.assertFalse(self.shown(u.lots))
        self.assertEqual((u.scan._text, u.scan._enabled), (self.L('scan'), True))   # scan again after a relog

    def test_the_app_data_note_is_one_sentence_by_the_scan_button(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.run_('FMITrackerAppData.v = nil; FMITrackerAppData.faction = nil')
        self.open_tab()
        u = self.ui()
        self.assertEqual((u.note._text, self.shown(u.note)), (self.L('oldFormat'), True))
        self.run_('FMITrackerAppData.v = 2; FMITrackerAppData.faction = "Alliance"; fire("BAG_UPDATE_DELAYED")')
        self.assertEqual(u.note._text, self.L('otherHouse'))
        self.assertEqual(self.row(1).price._text or '', '')                      # no app price for this house
        self.run_('FMITrackerAppData.faction = "Horde"; fire("BAG_UPDATE_DELAYED")')
        self.assertFalse(self.shown(u.note))

    def test_a_negative_summary_says_you_lose(self):
        # vendor-priced junk posted anyway: the deposit is more than the sale
        self.commodity(2589, 1, [(1, 100)], (0, 1, 10))
        self.open_tab()
        self.scan()
        self.run_('click(FMITracker.sellUI().rows[1].post)')
        s = self.ev('ns.Queue.Summary()')
        self.assertLess(s.gold, 0)
        self.assertEqual(self.ui().message._text, self.L('summary') % (
            1, self.L('youLose') % self.coins(-s.gold), self.coins(s.deposit), 0))

    def test_scan_cannot_restart_a_running_queue(self):
        self.three()
        self.open_tab()
        scan = self.ui().scan
        self.assertTrue(scan._enabled)
        self.run_('click(FMITracker.sellUI().scan)')
        self.assertFalse(scan._enabled)                                         # scanning
        self.run_('ah_answer_all()')
        self.assertFalse(scan._enabled)                                         # ready
        sent = self.ev('#_ah.sent')
        self.run_('FMITracker.sellUI().scan._h.OnClick(FMITracker.sellUI().scan)')   # even a stray click
        self.assertEqual((self.state(), self.ev('#_ah.sent')), ('ready', sent))
        self.run_('FMITracker.sellSkip(); FMITracker.sellSkip(); FMITracker.sellSkip()')
        self.assertEqual(self.state(), 'done')
        self.assertTrue(scan._enabled)                                          # done: scan again

    # ---------------------------------------------------------------- the rules of the screen

    def test_every_visible_string_comes_from_the_locale_table(self):
        # every text of the locale table is marked; every text the screen shows, without the marked parts, the item
        # names, coins and colour codes, must have no letters left
        self.run_('local function mark(t) for k, v in pairs(t) do '
                  'if type(v) == "table" then mark(v) else t[k] = "\\1" .. v .. "\\2" end end end; mark(ns.L)')
        self.run_('FMITrackerAppData = nil')
        self.open_tab()
        self.run_('FMITrackerAppData = { v = 2, faction = "Horde", at = _t - 7 * 3600, watch = {}, items = {} }; '
                  'FMITracker.sellUI().frame:Hide(); FMITracker.sellUI().frame:Show()')     # Watch empty
        self.run_('FMITrackerAppData.watch[1] = true; fire("BAG_UPDATE_DELAYED")')             # none in bags
        self.run_('FMITrackerAppData.watch[1] = nil')
        self.commodity(2770, 600, [(300, 50, True), (310, 500)], (0, 1, 20), per_day=500)
        self.commodity(2589, 50, [(5, 100)], (0, 2, 10))
        self.run_('FMITrackerDB.sell[2589] = { 13, _t, _t }; FMITrackerDB.sell[2770] = { 1, _t, _t }')
        self.run_('fire("BAG_UPDATE_DELAYED"); ns.Noted()')                                  # rows with "~", Save (1)
        self.run_('click(FMITracker.sellUI().scan); ah_answer_all()')                         # scanning, then rows
        self.run_('local w = FMITracker.sellUI().rows[1].warn; w._h.OnEnter(w)')
        self.run_('ns.Queue.Set("price", 460)')                                                # cheap
        self.run_('ns.Queue.Set("price", 5000)')                                               # high, slow
        self.run_('local w = FMITracker.sellUI().rows[1].warn; w._h.OnEnter(w)')
        self.run_('ns.Queue.Set("price", 1)')                                                  # vendor, below_min
        self.run_('local w = FMITracker.sellUI().rows[1].warn; w._h.OnEnter(w)')
        self.run_('_ah.needsConfirm = true; click(FMITracker.sellUI().rows[1].post)')         # confirm
        self.run_('click(FMITracker.sellUI().rows[1].skip)')                                   # skipped
        self.run_('_ah.needsConfirm = false; _slots[0][2] = nil; click(FMITracker.sellUI().rows[2].post)')   # gone
        self.run_('click(FMITracker.sellUI().rows[2].skip)')                                   # done: the summary
        self.run_('FMITrackerAppData.faction = "Alliance"; click(FMITracker.sellUI().scan); ah_answer_all(); '
                  'FMITracker.sellSkip()')                                                       # other house
        self.run_('_slots[0][2] = { id = 2589, n = 10 }; _ah.commodity[2589] = {}; FMITrackerAppData.faction = "Horde"; '
                  'FMITrackerAppData.items[2589] = nil; '
                  'click(FMITracker.sellUI().scan); ah_answer_all(); FMITracker.sellSkip()')    # no lots, no price
        self.run_('local r = FMITracker.sellUI().rows[2]; r._h.OnMouseDown(r, "LeftButton")')
        self.run_('_ah.commodity[2589] = { { unitPrice = 5, quantity = 2 }, { unitPrice = 50, quantity = 500 } }; '
                  'FMITracker.sellSkip(); '
                  'click(FMITracker.sellUI().scan); ah_answer_all(); FMITracker.sellSkip()')    # bait
        self.run_('local w = FMITracker.sellUI().rows[2].warn; w._h.OnEnter(w)')               # the bait row
        self.run_('FMITrackerAppData.v = 1; fire("BAG_UPDATE_DELAYED")')                       # format 1
        self.run_('_t = _t + 61; click(FMITracker.sellUI().rows[2].post)')                     # refreshing
        self.run_('ah_answer_all(); FMITrackerAppData.v = 2')
        self.run_('click(FMITracker.sellUI().rows[2].post)')                                   # posted
        self.run_('click(FMITracker.sellUI().scan); run_timers()')                             # stuck
        names = ['Copper Ore', 'Linen Cloth']
        texts = list(self.ev('_texts').values())
        self.assertGreater(len(texts), 40)
        left = []
        for t in texts:
            s, n = t, 1
            while n:                                     # a marked text may hold another one (inner first)
                s, n = re.subn('\x01[^\x01\x02]*\x02', '', s)
            s = re.sub(r'\|T.*?\|t', '', s)
            s = re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', s)
            for n in names:
                s = s.replace(n, '')
            if re.search('[A-Za-z]', s):
                left.append(t)
        self.assertEqual(left, [])
        shown = ''.join(texts)
        for key in ('noData', 'watchEmpty', 'noneInBags', 'scanning', 'summary', 'stuck', 'oldFormat', 'otherHouse',
                    'noLots', 'setPrice', 'postAnyway', 'approx', 'saveN', 'colPrice', 'colAvail', 'colPct', 'yours'):
            self.assertIn(self.L(key).split('%')[0], shown, key)
        for st in ('posted', 'skipped', 'gone', 'confirm', 'refreshing'):
            self.assertIn(self.L('state', st), shown, st)
        for code in ('vendor', 'below_min', 'cheap', 'bait', 'slow', 'high', 'own', 'stale'):
            self.assertIn(self.L('warn', code).split('%')[0], shown, code)

    def test_the_old_card_texts_are_gone(self):
        for key in ('title', 'bags', 'position', 'markOk', 'markWarn', 'markFail', 'markPosted', 'markSkipped',
                    'markGone', 'auctionNow', 'level', 'postQty', 'at', 'forHours', 'hours', 'deposit', 'sells',
                    'refreshing', 'confirm', 'gone', 'failed', 'noPrice'):
            self.assertIsNone(self.ns['L'][key], key)
        ui = (ROOT / 'Sell/UI.lua').read_text(encoding='utf-8')
        self.assertNotIn('SetColorTexture', ui)                                  # no colours of our own
        self.assertNotIn('SetBackdrop', ui)

    def test_post_and_skip_are_reached_only_from_clicks_and_keys(self):
        ui = (ROOT / 'Sell/UI.lua').read_text(encoding='utf-8')
        posts = [ln for ln in ui.splitlines() if 'Q.Post' in ln and not ln.lstrip().startswith('--')]
        self.assertEqual(len(posts), 2, posts)                                   # rowPost (OnClick) and the key
        new_globals = set(re.findall(r'^([A-Z][A-Za-z_]+)\s*=', ui, re.M))
        self.assertEqual(new_globals, {'BINDING_HEADER_FMITRACKER', 'BINDING_NAME_FMITRACKER_POST',
                                       'BINDING_NAME_FMITRACKER_SKIP'})

    def test_bindings_call_post_from_key_and_skip(self):
        root = ET.parse(ROOT / 'Bindings.xml').getroot()
        self.assertEqual(root.tag, 'Bindings')
        b = {e.get('name'): e for e in root.findall('Binding')}
        self.assertEqual(set(b), {'FMITRACKER_POST', 'FMITRACKER_SKIP'})
        self.assertEqual(b['FMITRACKER_POST'].get('header'), 'FMITRACKER')
        self.assertEqual(b['FMITRACKER_POST'].text.strip(), 'FMITracker.sellPost()')
        self.assertEqual(b['FMITRACKER_SKIP'].text.strip(), 'FMITracker.sellSkip()')
        self.assertNotIn('default', b['FMITRACKER_POST'].attrib)                       # no keys by default
        g = self.lua.globals()
        self.assertEqual(g.BINDING_HEADER_FMITRACKER, self.L('bindHeader'))
        self.assertEqual(g.BINDING_NAME_FMITRACKER_POST, self.L('bindPost'))
        self.assertEqual(g.BINDING_NAME_FMITRACKER_SKIP, self.L('bindSkip'))
        # a blocking row (the vendor pays more): the key does not post, Skip by key goes on, the next row posts
        self.commodity(2589, 50, [(5, 100)], (0, 1, 10))
        self.run_('FMITrackerDB.sell[2589] = { 13, _t, _t }')
        self.commodity(2770, 1, [(600, 100)], (0, 2, 20))
        self.open_tab()
        self.scan()
        self.assertEqual(self.cur(), 2589)
        self.run_('FMITracker.sellPost()')
        self.assertEqual(self.ev('#_ah.posts'), 0)
        self.run_('FMITracker.sellSkip()')
        self.assertEqual(self.cur(), 2770)
        self.run_('FMITracker.sellUI().frame:Hide(); FMITracker.sellPost()')           # another tab is open
        self.assertEqual(self.ev('#_ah.posts'), 0)
        self.run_('FMITracker.sellUI().frame:Show(); FMITracker.sellPost()')
        self.assertEqual(self.ev('#_ah.posts'), 1)
        self.assertEqual(self.state(), 'done')

    def enter(self, i):
        self.run_('local r = FMITracker.sellUI().rows[%d]; r._h.OnEnter(r)' % i)

    def leave(self, i):
        self.run_('local r = FMITracker.sellUI().rows[%d]; r._h.OnLeave(r)' % i)

    def marked(self):
        return [i for i in (1, 2, 3) if self.shown(self.ev('FMITracker.sellUI().rows[%d].sel' % i))]

    def test_key_posts_the_marked_row_not_the_hovered_one(self):
        self.three()
        self.open_tab()
        self.scan()
        self.enter(2)
        self.assertEqual(self.marked(), [1])                                     # the key's row
        self.assertTrue(self.shown(self.row(2).hov))                            # the mouse's row
        self.assertEqual(self.ev('FMITracker.sellUI().lots.rows[1].price._text'), self.coins(600))   # hover: no lots
        self.run_('FMITracker.sellPost()')
        self.assertEqual(self.ev('_ah.posts[1].unitPrice'), 600)                 # row 1, the marked one
        self.assertEqual(self.marked(), [2])
        # an edit on row 3 does not move the key's row
        e = 'FMITracker.sellUI().edit'
        self.run_('click(FMITracker.sellUI().rows[3].priceBtn); type_in(%s.silver, "3"); '
                  '%s.silver._h.OnEnterPressed(%s.silver)' % (e, e, e))
        self.assertEqual(self.cur(), 3001)
        self.assertEqual(self.marked(), [2])
        self.run_('FMITracker.sellPost()')
        self.assertEqual(self.ev('_ah.posts[2].unitPrice'), 500)
        self.assertEqual(self.marked(), [3])

    def test_hover_highlight_clears_on_leave(self):
        self.three()
        self.open_tab()
        self.scan()
        self.enter(3)
        self.assertTrue(self.shown(self.row(3).hov))
        self.assertEqual(self.ev('FMITracker.sellUI().lots.rows[1].price._text'), self.coins(600))   # the key's row
        self.leave(3)
        self.assertFalse(self.shown(self.row(3).hov))

    def test_row_post_waits_when_the_fresh_card_differs_from_the_row(self):
        self.three()
        self.open_tab()
        self.scan()
        self.assertEqual(self.row(2).post._text, self.L('post'))
        self.run_('FMITrackerAppData.items[2589][7] = 5000')                  # the app's usual changed meanwhile
        self.run_('click(FMITracker.sellUI().rows[2].post)')
        self.assertEqual(self.ev('#_ah.posts'), 0)                               # now below the minimum: not posted
        self.assertEqual(self.cur(), 2589)
        self.assertEqual(self.row(2).post._text, self.L('postAnyway'))           # shown as it is now
        self.run_('click(FMITracker.sellUI().rows[2].post)')                     # a click on what is shown posts
        self.assertEqual(self.ev('#_ah.posts'), 1)
        self.run_('ns.Queue.Entries()[3].book.levels[1].price = 450')            # the row still says 4s
        self.run_('click(FMITracker.sellUI().rows[3].post)')                     # the price changed: not posted
        self.assertEqual(self.ev('#_ah.posts'), 1)
        self.assertEqual(self.row(3).price._text, self.coins(450))

    def test_escape_restores_the_whole_edit(self):
        self.three()
        self.open_tab()
        self.scan()
        e = 'FMITracker.sellUI().edit'
        self.run_('click(FMITracker.sellUI().rows[1].priceBtn); type_in(%s.silver, "5"); type_in(%s.copper, "7")'
                  % (e, e))                                                       # silver lost the focus: applied
        self.assertEqual(self.ev('ns.Queue.Current().price'), 500)
        self.run_('%s.copper._h.OnEscapePressed(%s.copper); run_timers()' % (e, e))
        self.assertEqual(self.ev('ns.Queue.Current().price'), 600)               # all undone
        self.assertIsNone(self.ev('ns.Queue.Current().entry.edits'))
        self.assertEqual(self.row(1).price._text, self.coins(600))

    def test_a_key_while_waiting_for_the_dialog_says_so(self):
        self.three()
        self.open_tab()
        self.scan()
        self.run_('_ah.needsConfirm = true; click(FMITracker.sellUI().rows[3].post)')
        self.assertEqual(self.state(), 'confirm')
        self.run_('FMITracker.sellPost()')
        self.assertEqual(self.ev('#_ah.posts'), 1)                               # nothing more
        u = self.ui()
        self.assertEqual((u.note._text, self.shown(u.note)), (self.L('waitConfirm'), True))
        self.run_('fire("AUCTION_HOUSE_AUCTION_CREATED", 1)')
        self.assertFalse(self.shown(u.note))

    def test_lots_follow_the_clicked_row_and_stay_while_moving_to_the_table(self):
        self.three()
        self.open_tab()
        self.scan()
        price = lambda: self.ev('FMITracker.sellUI().lots.rows[1].price._text')
        picked = lambda: [i for i in (1, 2, 3) if self.shown(self.ev('FMITracker.sellUI().rows[%d].pick' % i))]
        self.assertEqual((price(), picked()), (self.coins(600), []))            # the key's row, no outline
        self.enter(2)
        self.assertEqual(price(), self.coins(600))                               # hovering changes nothing
        self.run_('local r = FMITracker.sellUI().rows[2]; r._h.OnMouseDown(r, "LeftButton")')
        self.assertEqual((price(), picked()), (self.coins(500), [2]))
        self.leave(2); self.enter(3); self.leave(3)                              # on the way to the table
        self.assertEqual((price(), picked()), (self.coins(500), [2]))
        self.assertEqual(self.cur(), 2770)                                       # a row click opens nothing
        self.run_('click(FMITracker.sellUI().rows[2].post)')                     # posted: back to the key's row
        self.assertEqual((price(), picked()), (self.coins(600), []))

    def test_keys_act_on_the_first_open_row(self):
        self.three()
        self.open_tab()
        self.scan()
        self.run_('ns.Queue.Open(3)')                                            # the player looked at row 3
        self.run_('FMITracker.sellPost()')
        self.assertEqual(self.ev('_ah.posts[1].unitPrice'), 600)                 # row 1, top-down
        self.run_('FMITracker.sellSkip()')
        self.assertEqual(self.ev('ns.Queue.Entries()[2].result.state'), 'skipped')

    def test_the_real_libahtab_makes_the_tab(self):
        """Libs/LibStub and Libs/LibAHTab as they ship, on a fake auction house frame: CreateTab and a click on the tab."""
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('LibStub = nil; strmatch = string.match; WOW_PROJECT_MAINLINE = 1; '
                    'function PanelTemplates_TabResize() end; function PanelTemplates_DeselectTab() end; '
                    '_selected = 0; function PanelTemplates_SelectTab() _selected = _selected + 1 end; '
                    'AuctionHouseFrame = CreateFrame("Frame"); AuctionHouseFrame.Tabs = { CreateFrame("Button") }; '
                    'function AuctionHouseFrame:SetDisplayMode(mode) end')
        for name in R.lib_files():
            lua.execute((ROOT / name).read_text(encoding='utf-8'))
        lua.execute('FMITrackerDB = nil')
        ns = R.load_addon(lua)
        g = lua.globals()
        g.ns = ns
        g.fire('ADDON_LOADED', 'FMITracker')
        g.fire('PLAYER_LOGIN')
        g.fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)
        g.fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)
        self.assertEqual(lua.eval('#_said'), 0, lua.eval('_said[1]'))
        lib = lua.eval('LibStub("LibAHTab-1-0")')
        self.assertTrue(lua.eval('LibStub("LibAHTab-1-0"):DoesIDExist("FMITrackerSell")'))
        self.assertEqual(lua.eval('#LibStub("LibAHTab-1-0").internalState.Tabs'), 1)
        btn = lua.eval('LibStub("LibAHTab-1-0"):GetButton("FMITrackerSell")')
        self.assertEqual(btn._text, ns['L']['tab'])
        frame = lua.eval('FMITracker.sellUI().frame')
        self.assertFalse(frame._shown)
        lua.execute('click(LibStub("LibAHTab-1-0"):GetButton("FMITrackerSell"))')
        self.assertTrue(frame._shown)
        self.assertEqual(lua.eval('FMITracker.sellUI().message._text'), ns['L']['noData'])   # no app data here
        self.assertIsNotNone(lib)


class Libs(unittest.TestCase):
    def test_the_libraries_ship_with_their_licences_and_source(self):
        for d in ('Libs/LibStub', 'Libs/LibAHTab'):
            self.assertTrue((ROOT / d / 'LICENSE').is_file(), d)
        self.assertIn('MIT License', (ROOT / 'Libs/LibAHTab/LICENSE').read_text(encoding='utf-8'))
        self.assertIn('Public Domain', (ROOT / 'Libs/LibStub/LICENSE').read_text(encoding='utf-8'))
        readme = (ROOT / 'Libs/README.md').read_text(encoding='utf-8')
        self.assertRegex(readme, r'github\.com/Auctionator/LibAHTab')
        self.assertRegex(readme, r'\b[0-9a-f]{40}\b')
        self.assertNotIn('Bindings.xml', (ROOT / 'FMITracker.toc').read_text(encoding='utf-8'))   # the game loads it itself


if __name__ == '__main__':
    unittest.main()
