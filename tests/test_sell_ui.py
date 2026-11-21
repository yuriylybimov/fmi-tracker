"""Sell from Watch, the screen: the "FMI" tab at the auction house (Sell/UI.lua) on the widget fake of run_tracker.py.
The screen only shows ns.Queue and forwards clicks and keys to it; these tests read what a player would see."""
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

    def state(self):
        return self.ev('(ns.Queue.State())')

    def shown(self, w):
        return bool(w._shown)

    # ---------------------------------------------------------------- the brief's tests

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
        self.assertEqual(self.ui().title._text, self.L('title'))
        self.assertEqual(self.ui().bags._text, self.L('bags') % (1, 1))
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

    def test_card_shows_one_warning_and_the_rest_behind_i(self):
        # our own 50 at 3s are the lowest: proposed 300, under 70% of the usual 600 (below_min), own lots, data 7 h old
        self.commodity(2770, 600, [(300, 50, True), (310, 500)], (0, 1, 20))
        self.run_('FMITrackerAppData.at = _t - 7 * 3600')
        self.open_tab()
        self.scan()
        codes = self.ev('(function() local o = {} for _, w in ipairs(ns.Queue.Current().warnings) do '
                        'o[#o + 1] = w.code end return table.concat(o, ",") end)()')
        self.assertEqual(codes, 'below_min,own,stale')
        u = self.ui()
        self.assertTrue(self.shown(u.card))
        self.assertEqual(u.warn._text, self.L('warn', 'below_min') % self.ev('ns.coins(420)'))
        self.assertTrue(self.shown(u.info))
        self.run_('FMITracker.sellUI().info._h.OnEnter(FMITracker.sellUI().info)')
        lines = list(self.ev('GameTooltip._lines').values())
        self.assertEqual(lines, [self.L('warn', 'own') % (50, self.ev('ns.coins(300)')), self.L('warn', 'stale') % 7])
        self.assertNotIn(u.warn._text, lines)
        # the card's other lines: the levels with ours marked, the data line, the numbers
        self.assertEqual(u.levels._text, self.L('auctionNow') + '  ' + '   '.join([
            self.L('level') % (self.ev('ns.coins(300)'), 50) + ' ' + self.L('you'),
            self.L('level') % (self.ev('ns.coins(310)'), 500)]))
        # the vendor price is the one the client knows (GetItemInfo of the fake: 10c for Copper Ore)
        self.assertEqual(u.data._text, self.L('usual') % self.ev('ns.coins(600)') + self.L('sep')
                         + self.L('vendor') % self.ev('ns.coins(10)'))
        self.assertEqual(u.name._text, 'Copper Ore')
        self.assertEqual((u.qty._text, u.gold._text, u.silver._text, u.copper._text), ('20', '', '3', '0'))
        c = self.ev('ns.Queue.Current()')
        self.assertEqual(u.deposit._text, self.L('deposit') % self.ev('ns.coins(%d)' % c.deposit) + self.L('sep')
                         + self.L('youGet') % self.ev('ns.coins(%d)' % c.net))
        # one warning: no "i"; none: no sentence (the data age is the card's: fresh data needs a new card)
        self.run_('FMITrackerAppData.at = _t + 61; _t = _t + 61; ns.Queue.Post(false); ah_answer_all(); '
                  'ns.Queue.Set("price", 600)')
        self.assertEqual(u.warn._text, self.L('warn', 'own') % (50, self.ev('ns.coins(300)')))
        self.assertFalse(self.shown(u.info))
        self.run_('_ah.commodity[2770] = { { unitPrice = 610, quantity = 500 } }; _t = _t + 61; ns.Queue.Post(false); '
                  'ah_answer_all()')                                  # asked again: our lots are gone
        self.assertEqual(self.ev('#ns.Queue.Current().warnings'), 0)
        self.assertFalse(self.shown(u.warn))
        self.assertFalse(self.shown(u.info))

    def test_post_button_states(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        self.scan()
        u = self.ui()
        post = u.post
        self.assertEqual((post._text, post._enabled), (self.L('post'), True))          # normal
        self.assertEqual(self.ev('FMITracker.sellUI().post:GetNormalTexture()._vertex[3]'), 1)
        self.run_('type_in(FMITracker.sellUI().silver, "4"); type_in(FMITracker.sellUI().copper, "80")')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 480)                    # 20% under the usual: cheap
        self.assertEqual(self.ev('ns.Queue.Current().warnings[1].code'), 'cheap')
        self.assertEqual((post._text, post._enabled), (self.L('post'), True))          # yellow
        self.assertEqual(list(self.ev('FMITracker.sellUI().post:GetNormalTexture()._vertex').values()), [1, 0.82, 0])
        self.run_('type_in(FMITracker.sellUI().silver, "3")')                          # 380: below the minimum
        self.assertEqual(self.ev('ns.Queue.Current().warnings[1].code'), 'below_min')
        self.assertEqual((post._text, post._enabled), (self.L('postAnyway'), True))
        self.run_('type_in(FMITracker.sellUI().silver, ""); type_in(FMITracker.sellUI().copper, "")')
        self.assertIsNone(self.ev('ns.Queue.Current().price'))
        self.assertFalse(post._enabled)                                                # no price
        self.assertEqual(post._text, self.L('post'))
        self.run_('type_in(FMITracker.sellUI().silver, "3"); type_in(FMITracker.sellUI().copper, "80")')
        self.run_('click(FMITracker.sellUI().post)')                                   # a click posts anyway
        self.assertEqual(self.ev('#_ah.posts'), 1)
        self.assertEqual(self.ev('_ah.posts[1].unitPrice'), 380)
        self.assertEqual(self.state(), 'done')
        self.assertFalse(self.shown(u.card))

    def test_post_is_disabled_while_refreshing_and_on_a_retail_price_out_of_silver(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 500, [(500, 100)], (0, 2, 20))
        self.open_tab()
        self.scan()
        self.run_('_t = _t + 61; click(FMITracker.sellUI().skip)')
        self.assertEqual(self.state(), 'refreshing')
        u = self.ui()
        self.assertFalse(u.post._enabled)
        self.assertTrue(u.skip._enabled)
        self.assertEqual(u.note._text, self.L('refreshing'))
        self.run_('ah_answer_all(); ns.Queue.Current().edition = "retail"; ns.Queue.Set("price", 550)')
        self.assertFalse(u.post._enabled)                                              # retail takes whole silver

    def test_empty_states_say_what_to_do(self):
        self.run_('FMITrackerAppData = nil')
        self.open_tab()
        u = self.ui()
        self.assertEqual((u.message._text, self.shown(u.message)), (self.L('noData'), True))
        self.assertFalse(self.shown(u.card))
        self.assertFalse(self.shown(u.list))
        self.assertFalse(self.shown(u.scan))
        self.run_('FMITrackerAppData = { v = 2, faction = "Horde", at = _t, watch = {}, items = {} }; '
                  'FMITracker.sellUI().frame:Hide(); FMITracker.sellUI().frame:Show()')
        self.assertEqual(u.message._text, self.L('watchEmpty'))
        self.assertFalse(self.shown(u.scan))
        self.run_('FMITrackerAppData.watch[2770] = true; fire("BAG_UPDATE_DELAYED")')  # watched, not in the bags
        self.assertEqual(u.message._text, self.L('noneInBags'))
        self.assertEqual(u.bags._text, self.L('bags') % (0, 1))
        self.assertTrue(self.shown(u.scan))
        self.run_('click(FMITracker.sellUI().scan)')
        self.assertEqual(self.state(), 'done')
        self.assertEqual(u.message._text, self.L('noneInBags'))
        self.assertFalse(self.shown(u.list))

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
        self.run_('click(FMITracker.sellUI().scan); ah_answer_all()')                         # scanning, then a card
        self.run_('FMITracker.sellUI().info._h.OnEnter(FMITracker.sellUI().info)')
        self.run_('ns.Queue.Set("price", 460)')                                                # cheap
        self.run_('ns.Queue.Set("price", 5000)')                                               # high, slow
        self.run_('FMITracker.sellUI().info._h.OnEnter(FMITracker.sellUI().info)')
        self.run_('ns.Queue.Set("price", 1)')                                                  # vendor, below_min
        self.run_('_ah.needsConfirm = true; click(FMITracker.sellUI().post)')                 # confirm
        self.run_('click(FMITracker.sellUI().skip)')                                           # the next card
        self.run_('_ah.needsConfirm = false; _slots[0][2] = nil; click(FMITracker.sellUI().post)')   # gone
        self.run_('click(FMITracker.sellUI().skip)')                                           # done: the summary
        self.run_('FMITrackerAppData.faction = "Alliance"; click(FMITracker.sellUI().scan); ah_answer_all(); '
                  'click(FMITracker.sellUI().skip)')                                             # other house
        self.run_('_slots[0][2] = { id = 2589, n = 10 }; _ah.commodity[2589] = {}; FMITrackerAppData.faction = "Horde"; '
                  'FMITrackerAppData.items[2589] = nil; '
                  'click(FMITracker.sellUI().scan); ah_answer_all(); click(FMITracker.sellUI().skip)')  # no lots, no price
        self.run_('_ah.commodity[2589] = { { unitPrice = 5, quantity = 2 }, { unitPrice = 50, quantity = 500 } }; '
                  'click(FMITracker.sellUI().skip); '
                  'click(FMITracker.sellUI().scan); ah_answer_all(); click(FMITracker.sellUI().skip)')  # bait
        self.run_('FMITrackerAppData.v = 1')                                                   # format 1
        self.run_('_t = _t + 61; click(FMITracker.sellUI().post); ah_answer_all(); FMITrackerAppData.v = 2')
        self.run_('click(FMITracker.sellUI().post)')                                           # posted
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
        for key in ('noData', 'watchEmpty', 'noneInBags', 'scanning', 'confirm', 'gone', 'summary', 'stuck', 'oldFormat',
                    'otherHouse', 'noLots', 'noPrice', 'postAnyway', 'markPosted', 'markSkipped'):
            self.assertIn(self.L(key).split('%')[0], shown, key)
        for code in ('vendor', 'below_min', 'cheap', 'bait', 'slow', 'high', 'own', 'stale'):
            self.assertIn(self.L('warn', code).split('%')[0], shown, code)

    # ---------------------------------------------------------------- the rulings

    def test_stuck_state_says_relog(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 50, [(50, 100)], (0, 2, 20))
        self.open_tab()
        self.run_('click(FMITracker.sellUI().scan); run_timers()')       # the first search times out
        self.assertEqual(self.state(), 'stuck')
        u = self.ui()
        self.assertEqual((u.message._text, self.shown(u.message)), (self.L('stuck'), True))
        self.assertFalse(self.shown(u.card))
        self.assertEqual((u.scan._text, u.scan._enabled), (self.L('scan'), True))   # scan again after a relog

    def test_confirm_state_shows_skip(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 50, [(50, 100)], (0, 2, 20))
        self.open_tab()
        self.scan()
        self.run_('_ah.needsConfirm = true; click(FMITracker.sellUI().post)')
        self.assertEqual(self.state(), 'confirm')
        u = self.ui()
        self.assertFalse(u.post._enabled)
        self.assertTrue(u.skip._enabled)
        self.assertEqual(u.note._text, self.L('confirm'))
        self.run_('click(FMITracker.sellUI().skip)')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.assertEqual(u.rows[1].mark._text, self.L('markSkipped'))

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
        # a blocking card (the vendor pays more): the key does not post, Skip by key goes on, the next card posts
        self.commodity(2589, 50, [(5, 100)], (0, 1, 10))
        self.run_('FMITrackerDB.sell[2589] = { 13, _t, _t }')
        self.commodity(2770, 1, [(600, 100)], (0, 2, 20))
        self.open_tab()
        self.scan()
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.run_('FMITracker.sellPost()')
        self.assertEqual(self.ev('#_ah.posts'), 0)
        self.run_('FMITracker.sellSkip()')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2770)
        self.run_('FMITracker.sellUI().frame:Hide(); FMITracker.sellPost()')           # another tab is open
        self.assertEqual(self.ev('#_ah.posts'), 0)
        self.run_('FMITracker.sellUI().frame:Show(); FMITracker.sellPost()')
        self.assertEqual(self.ev('#_ah.posts'), 1)
        self.assertEqual(self.state(), 'done')

    def test_every_row_shows_its_price_and_mark_after_the_scan(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))                    # no warning
        self.commodity(2589, 500, [(300, 100)], (0, 2, 10))                    # 40% under the usual: below_min
        self.commodity(3001, 10, [(10, 100)], (0, 3, 10))
        self.open_tab()
        self.scan()
        u = self.ui()
        names = [self.ev('ns.Queue.Entries()[%d].itemId' % i) for i in (1, 2, 3)]
        self.assertEqual(names, [2770, 2589, 3001])
        self.assertEqual([u.rows[i].price._text for i in (1, 2, 3)],
                         [self.ev('ns.coins(%d)' % p) for p in (600, 300, 10)])
        self.assertEqual([u.rows[i].mark._text for i in (1, 2, 3)],
                         [self.L('markOk'), self.L('markWarn'), self.L('markOk')])
        self.assertEqual(self.ev('ns.Queue.Entries()[2].summary.warn'), 'below_min')
        self.run_('ns.Queue.Set("price", 50)')                                 # the card's edit shows in its row
        self.assertEqual(u.rows[1].mark._text, self.L('markWarn'))
        self.run_('click(FMITracker.sellUI().skip)')
        self.assertEqual(u.rows[1].price._text, '')                             # skipped: no price
        self.assertEqual(u.rows[1].mark._text, self.L('markSkipped'))
        self.assertEqual(u.rows[3].price._text, self.ev('ns.coins(10)'))

    def test_scan_cannot_restart_a_running_queue(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 50, [(50, 100)], (0, 2, 10))
        self.commodity(3001, 10, [(10, 100)], (0, 3, 10))
        self.open_tab()
        scan = self.ui().scan
        self.assertTrue(scan._enabled)                                          # idle
        self.run_('click(FMITracker.sellUI().scan)')
        self.assertFalse(scan._enabled)                                         # scanning
        self.run_('ah_answer_all()')
        for setup, st in (('', 'ready'), ('_ah.needsConfirm = true; click(FMITracker.sellUI().post)', 'confirm'),
                          ('click(FMITracker.sellUI().skip); _slots[0][2] = nil; click(FMITracker.sellUI().post)', 'gone')):
            self.run_(setup)
            self.assertEqual(self.state(), st)
            self.assertFalse(scan._enabled, st)
            sent = self.ev('#_ah.sent')
            self.run_('FMITracker.sellUI().scan._h.OnClick(FMITracker.sellUI().scan)')   # even a stray click
            self.assertEqual((self.state(), self.ev('#_ah.sent')), (st, sent))
        self.run_('_t = _t + 61; click(FMITracker.sellUI().skip)')     # the last card's book is old: asked again
        self.assertEqual(self.state(), 'refreshing')
        self.assertFalse(scan._enabled)
        self.run_('ah_answer_all(); click(FMITracker.sellUI().skip)')
        self.assertEqual(self.state(), 'done')
        self.assertTrue(scan._enabled)                                          # done: scan again
        self.run_('click(FMITracker.sellUI().scan); run_timers()')
        self.assertEqual(self.state(), 'stuck')
        self.assertTrue(scan._enabled)

    def test_format_1_data_says_update_the_app(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.run_('FMITrackerAppData.v = nil; FMITrackerAppData.faction = nil')
        self.open_tab()
        self.scan()
        u = self.ui()
        self.assertIsNone(self.ev('ns.Queue.Current().usual'))
        note = '|cff9d9d9d' + self.L('oldFormat') + '|r'
        self.assertTrue(u.data._text.endswith(note), u.data._text)
        self.assertEqual(u.data._text, self.L('vendor') % self.ev('ns.coins(10)') + self.L('sep') + note)
        self.run_('FMITrackerAppData.v = 1; _t = _t + 61; click(FMITracker.sellUI().post); ah_answer_all()')
        self.assertTrue(u.data._text.endswith(note))
        self.run_('FMITrackerAppData.v = 2; FMITrackerAppData.faction = "Horde"; _t = _t + 61; '
                  'click(FMITracker.sellUI().post); ah_answer_all()')
        self.assertNotIn(self.L('oldFormat'), u.data._text)

    def boxes(self):
        u = self.ui()
        return (u.qty._text, u.gold._text, u.silver._text, u.copper._text)

    def card_boxes(self):
        """What the boxes must show for the current card."""
        p, q = self.ev('ns.Queue.Current().price'), self.ev('ns.Queue.Current().qty')
        g, si = p // 10000, p // 100 % 100
        return (str(q), str(g) if g else '', str(si) if g or si else '', str(p % 100))

    def test_typed_price_does_not_carry_to_the_next_card(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 40))                   # the queue's order: 2770, 2589, 3001
        self.commodity(2589, 500, [(500, 100)], (0, 2, 30))
        self.commodity(3001, 400, [(400, 100)], (0, 3, 20))
        self.open_tab()
        self.scan()
        self.run_('type_in(FMITracker.sellUI().silver, "9"); type_in(FMITracker.sellUI().qty, "7")')   # focus stays
        self.assertEqual((self.ev('ns.Queue.Current().price'), self.ev('ns.Queue.Current().qty')), (900, 7))
        self.run_('click(FMITracker.sellUI().skip)')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.assertEqual(self.boxes(), ('30', '', '5', '0'))
        self.assertEqual(self.boxes(), self.card_boxes())
        self.assertFalse(self.ev('FMITracker.sellUI().silver:HasFocus()'))
        self.run_('type_in(FMITracker.sellUI().silver, "8"); type_in(FMITracker.sellUI().qty, "500")')
        self.run_('click(FMITracker.sellUI().post)')                               # sends the clamped 30 at 8s
        p = self.ev('_ah.posts[1]')
        self.assertEqual((p.qty, p.unitPrice), (30, 800))
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 3001)
        self.assertEqual(self.boxes(), ('20', '', '4', '0'))
        self.assertEqual(self.boxes(), self.card_boxes())

    def test_typing_while_refreshing_is_undone_when_ready(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        self.scan()
        self.run_('_t = _t + 61; click(FMITracker.sellUI().post)')                 # an old book: asked again
        self.assertEqual(self.state(), 'refreshing')
        # a box the game still let the player type into: Set refuses it while refreshing
        self.run_('local b = FMITracker.sellUI().silver; b._focus = true; b._text = "9"; '
                  'b._h.OnTextChanged(b, true)')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 600)
        self.run_('ah_answer_all()')
        self.assertEqual(self.state(), 'ready')
        self.assertEqual(self.boxes(), self.card_boxes())
        self.assertEqual(self.boxes(), ('20', '', '6', '0'))

    def test_boxes_disabled_unless_ready(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 50, [(50, 100)], (0, 2, 10))
        self.open_tab()
        self.scan()
        names = ('qty', 'gold', 'silver', 'copper')
        enabled = lambda: [bool(self.ev('FMITracker.sellUI().%s._enabled' % n)) for n in names]
        self.assertEqual(enabled(), [True] * 4)
        self.run_('_ah.needsConfirm = true; click(FMITracker.sellUI().post)')
        self.assertEqual(self.state(), 'confirm')
        self.assertEqual(enabled(), [False] * 4)
        self.run_('_ah.needsConfirm = false; click(FMITracker.sellUI().skip); _t = _t + 61; '
                  'click(FMITracker.sellUI().post)')
        self.assertEqual(self.state(), 'refreshing')
        self.assertEqual(enabled(), [False] * 4)
        self.run_('ah_answer_all()')
        self.assertEqual(enabled(), [True] * 4)
        self.run_('_slots[0][2] = nil; click(FMITracker.sellUI().post)')
        self.assertEqual(self.state(), 'gone')
        self.assertEqual(enabled(), [False] * 4)

    def test_retail_hides_the_copper_box_and_gold_takes_7_digits(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        self.scan()
        u = self.ui()
        self.assertTrue(self.shown(u.copper))
        self.assertEqual(u.gold._max, 7)
        self.run_('WOW_PROJECT_ID = 1; _t = _t + 61; click(FMITracker.sellUI().post); ah_answer_all()')
        self.assertEqual(self.ev('ns.Queue.Current().edition'), 'retail')
        self.assertFalse(self.shown(u.copper))
        self.assertFalse(self.shown(u.coppericon))
        self.run_('FMITracker.sellUI().copper._text = "55"; type_in(FMITracker.sellUI().silver, "7")')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 700)               # the hidden copper box counts 0
        self.assertTrue(u.post._enabled)

    def test_a_negative_summary_says_you_lose(self):
        # vendor-priced junk posted anyway: the deposit is more than the sale
        self.commodity(2589, 1, [(1, 100)], (0, 1, 10))
        self.open_tab()
        self.scan()
        self.run_('click(FMITracker.sellUI().post)')
        s = self.ev('ns.Queue.Summary()')
        self.assertLess(s.gold, 0)
        self.assertEqual(self.ui().message._text, self.L('summary') % (
            1, self.L('youLose') % self.ev('ns.coins(%d)' % -s.gold), self.ev('ns.coins(%d)' % s.deposit), 0))

    # ---------------------------------------------------------------- the rest of the screen

    def test_typing_qty_and_choosing_a_duration_go_to_the_queue(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        self.scan()
        u = self.ui()
        self.assertEqual([self.ev('FMITracker.sellUI().dur[%d]._text' % i) for i in (1, 2, 3)],
                         [self.L('hours') % h for h in (2, 8, 24)])                   # Forever's durations
        self.assertEqual(self.ev('FMITracker.sellUI().dur[3]._locked'), True)          # no perDay: the longest
        self.run_('type_in(FMITracker.sellUI().qty, "12")')
        self.assertEqual(self.ev('ns.Queue.Current().qty'), 12)
        self.run_('type_in(FMITracker.sellUI().qty, "500"); FMITracker.sellUI().qty:ClearFocus()')
        self.assertEqual(u.qty._text, '20')                                            # the bags hold 20
        self.run_('click(FMITracker.sellUI().dur[1])')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.duration, c.deposit), (2, 200))
        self.assertEqual(self.ev('FMITracker.sellUI().dur[1]._locked'), True)
        self.assertEqual(self.ev('FMITracker.sellUI().dur[3]._locked'), False)
        self.assertIn(self.ev('ns.coins(200)'), u.deposit._text)
        self.run_('type_in(FMITracker.sellUI().gold, "1")')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 10600)

    def test_rows_show_the_queue_and_a_click_opens_a_card(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.commodity(2589, 50, [(50, 100)], (0, 2, 10))
        self.open_tab()
        self.run_('click(FMITracker.sellUI().scan)')
        u = self.ui()
        r1, r2 = u.rows[1], u.rows[2]
        self.assertEqual((r1.name._text, r1.qty._text), ('Copper Ore', self.L('qty') % 20))
        self.assertEqual((r2.name._text, r2.qty._text), ('Linen Cloth', self.L('qty') % 10))
        self.assertFalse(self.shown(u.rows[3]))
        self.run_('ah_answer_all()')
        self.assertEqual(r1.price._text, self.ev('ns.coins(600)'))
        self.assertEqual(r1.mark._text, self.L('markOk'))
        self.assertTrue(self.shown(r1.sel))
        self.assertFalse(self.shown(r2.sel))
        self.assertEqual(u.position._text, self.L('position') % (1, 2))
        self.run_('click(FMITracker.sellUI().rows[2])')
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), 2589)
        self.assertTrue(self.shown(r2.sel))
        self.assertEqual(u.name._text, 'Linen Cloth')
        self.run_('click(FMITracker.sellUI().post)')
        self.assertEqual(r2.mark._text, self.L('markPosted'))
        self.assertEqual(r2.price._text, self.ev('ns.coins(50)'))
        self.assertEqual(self.state(), 'done')
        s = self.ev('ns.Queue.Summary()')
        self.assertEqual(u.message._text, self.L('summary') % (1, self.L('youGet') % self.ev('ns.coins(%d)' % s.gold),
                                                              self.ev('ns.coins(%d)' % s.deposit), 0))

    def test_many_rows_scroll_with_the_wheel_and_follow_the_card(self):
        for i in range(12):
            self.commodity(5000 + i, 1000 - i, [(1000 - i, 100)], (0, i + 1, 1))
        self.open_tab()
        self.scan()
        u = self.ui()
        n = len(self.ev('FMITracker.sellUI().rows'))
        self.assertLess(n, 12)
        self.assertEqual(u.rows[1].name._text, self.ev('ns.Queue.Entries()[1].name'))
        self.run_('FMITracker.sellUI().list._h.OnMouseWheel(FMITracker.sellUI().list, -1)')
        self.assertEqual(u.rows[1].name._text, self.ev('ns.Queue.Entries()[2].name'))
        self.run_('ns.Queue.Open(12)')
        self.assertEqual(self.ev('FMITracker.sellUI().rows[%d].name._text' % n), self.ev('ns.Queue.Entries()[12].name'))
        self.assertTrue(self.ev('FMITracker.sellUI().rows[%d].sel._shown' % n))
        self.run_('click(FMITracker.sellUI().rows[1])')                               # the row's own entry opens
        self.assertEqual(self.ev('ns.Queue.Current().entry.itemId'), self.ev('ns.Queue.Entries()[%d].itemId' % (12 - n + 1)))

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
