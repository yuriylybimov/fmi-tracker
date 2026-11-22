"""The FMI tab at the auction house (Sell/UI.lua) on the widget fake of run_tracker.py, built from the UI kit: the side
list (sources and groups), the item card (Edit: fields), To sell | Lots, the action bar (progress, Skip, Post).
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
                  'AuctionHouseFrame.ItemSellFrame = CreateFrame("Frame"); '
                  'C_Item.GetItemNameByID = function(id) return ({ [2770] = "Copper Ore", [2589] = "Linen Cloth", '
                  '[3001] = "Thing", [7] = "Gadget", [2771] = "Tin Ore", [2592] = "Wool Cloth" })[id] end')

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

    def put(self, bag, slot, fields):
        self.run_('_slots[%d] = _slots[%d] or {}; _slots[%d][%d] = { %s }' % (bag, bag, bag, slot, fields))

    def open_tab(self):
        self.lua.globals().fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)
        self.run_('click(_ahtabs[1].button)')

    def ui(self):
        return self.ev('FMITracker.sellUI()')

    def answer(self):
        self.run_('ah_answer_all()')

    def rows(self, t='queue'):
        """What the table shows: (name, info, state) per row, the "Done" label as ('DONE',)."""
        out = []
        for d in self.ev('FMITracker.sellUI().%s.display' % t).values():
            if d.kitGroup:
                out.append((d.kitGroup.upper(),))
            elif t == 'queue':
                out.append((d.name, d.info, d.state))
            else:
                out.append((d.price, d.avail, d.pct, d.own))
        return out

    def cell(self, i, key, t='queue'):
        return self.ev('FMITracker.sellUI().%s.rows[%d].cells.%s' % (t, i, key))

    def side(self):
        return [(it.id, it.name, it.count) if it.id else (it.section,)
                for it in self.ev('FMITracker.sellUI().side.items').values()]

    def card_fields(self):
        c = self.ev('FMITracker.sellUI().card')
        return {c.cells[i].label._text: c.cells[i] for i in range(1, 7) if c.cells[i]._shown}

    def cur(self):
        return self.ev('ns.Queue.Current().entry.itemId')

    def coins(self, c):
        return self.ev('ns.coins(%d)' % c)

    def three(self):
        """Three commodities in the bags, in the queue's order 2770, 2589, 3001."""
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
        self.commodity(2589, 50, [(50, 100)], (0, 2, 10))
        self.assertEqual(self.state(), 'idle')
        self.run_('click(_ahtabs[1].button)')
        self.assertTrue(self.shown(self.ev('_ahtabs[1].frame')))
        self.assertEqual(self.ev('#_ah.sent'), 1)                     # no scan of its own: the current item only
        self.assertEqual(self.state(), 'checking')
        self.answer()
        self.run_('ns.Queue.Skip(); _ahtabs[1].frame:Hide(); _ahtabs[1].frame:Show()')   # another tab and back
        self.assertEqual(self.ev('ns.Queue.Entries()[1].result.state'), 'skipped')        # the session stays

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

    # ---------------------------------------------------------------- built from the kit

    def test_the_screen_is_built_from_the_kit_only(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        u = self.ui()
        kinds = {k: u[k].kitKind for k in ('side', 'card', 'switch', 'queue', 'lots', 'bar', 'empty', 'save', 'price', 'qty')}
        self.assertEqual(kinds, {'side': 'SideList', 'card': 'ItemCard', 'switch': 'Switch', 'queue': 'Table',
                                 'lots': 'Table', 'bar': 'ActionBar', 'empty': 'EmptyState', 'save': 'Button',
                                 'price': 'MoneyField', 'qty': 'QtyField'})
        self.assertEqual((u.post.buttonKind, u.skip.buttonKind, u.save.buttonKind), ('primary', 'secondary', 'secondary'))
        self.assertTrue(self.ev('FMITracker.sellUI().post == FMITracker.sellUI().bar.buttons[2] and '
                                'FMITracker.sellUI().skip == FMITracker.sellUI().bar.buttons[1]'))   # Post rightmost
        self.assertTrue(self.ev('FMITracker.sellUI().frame:GetParent() == AuctionHouseFrame'))
        src = (ROOT / 'Sell/UI.lua').read_text(encoding='utf-8')
        code = '\n'.join(ln for ln in src.splitlines() if not ln.lstrip().startswith('--'))
        for banned in ('CreateTexture', 'CreateFontString', 'SetTextColor', 'SetVertexColor', 'SetColorTexture',
                       'SetBackdrop', 'Template', 'SetFontObject', 'SetFont('):
            self.assertNotIn(banned, code, banned)                                    # no hand styling
        self.assertEqual(code.count('CreateFrame('), 1)                                # the tab's own frame only
        for used in ('K.BuildOnce(', 'K.ActionBar(', 'K.PlaceBar('):
            self.assertIn(used, code)

    def test_the_action_bar_starts_right_of_the_money_display(self):
        # 8d A: Blizzard's gold display (AuctionHouseFrame.MoneyFrameBorder) sits at the bottom left of the frame
        self.run_('AuctionHouseFrame.MoneyFrameBorder = CreateFrame("Frame", nil, AuctionHouseFrame); '
                  'AuctionHouseFrame.MoneyFrameBorder.GetRight = function() return 180 end')
        self.lua.globals().fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', AUCTIONEER)
        self.run_('FMITracker.sellUI().frame.GetLeft = function() return 20 end; click(_ahtabs[1].button)')
        bar = self.ev('FMITracker.sellUI().bar')
        pts = {p[1]: list(p.values()) for p in bar._points.values()}
        self.assertEqual(set(pts), {'BOTTOMLEFT', 'BOTTOMRIGHT'})                    # one vertical source: the frame
        self.assertTrue(self.ev('FMITracker.sellUI().bar._points[1][2] == FMITracker.sellUI().frame'))
        self.assertEqual(pts['BOTTOMLEFT'][2:], ['BOTTOMLEFT', 180 - 20 + 12, 12])   # 12 px right of the money
        self.assertTrue(self.ev('FMITracker.sellUI().bar._points[2][2] == FMITracker.sellUI().frame'))
        self.assertEqual(pts['BOTTOMRIGHT'][2:], ['BOTTOMRIGHT', -28, 12])           # Skip / Post at the right edge

    def test_without_a_money_display_the_bar_spans_the_bottom(self):
        self.open_tab()
        bar = self.ev('FMITracker.sellUI().bar')
        pts = {p[1]: list(p.values()) for p in bar._points.values()}
        self.assertEqual(set(pts), {'BOTTOMLEFT', 'BOTTOMRIGHT'})
        self.assertEqual(pts['BOTTOMLEFT'][2:], ['BOTTOMLEFT', 8, 12])

    def test_frames_are_built_once_not_per_refresh(self):
        self.three()
        self.open_tab()
        self.answer()
        self.run_('_made = 0; local cf = CreateFrame; CreateFrame = function(...) _made = _made + 1; return cf(...) end')
        self.run_('for i = 1, 5 do fire("BAG_UPDATE_DELAYED") end; ns.Queue.Set("price", 610); '
                  'click(FMITracker.sellUI().switch.words[2]); click(FMITracker.sellUI().switch.words[1]); '
                  'ns.Queue.SetView("vendor"); ns.Queue.SetView("bags"); ah_answer_all(); click(FMITracker.sellUI().post)')
        self.assertEqual(self.ev('_made'), 0)

    def test_a_burst_of_item_info_redraws_once(self):
        # the game sends GET_ITEM_INFO_RECEIVED thousands of times while the full scan loads item info
        self.three()
        self.open_tab()
        self.answer()
        before = self.ev('FMITracker.sellUI().queue.draws')
        self.run_('for i = 1, 200 do fire("GET_ITEM_INFO_RECEIVED", i, true) end')
        self.assertEqual(self.ev('FMITracker.sellUI().queue.draws'), before)
        self.run_('run_timers()')
        self.assertLessEqual(self.ev('FMITracker.sellUI().queue.draws') - before, 2)

    # ---------------------------------------------------------------- the rows

    def test_rows_on_open_are_priced_without_a_search_and_grey_until_checked(self):
        self.three()
        self.run_('_ah.ready = false')
        self.open_tab()
        self.assertEqual(self.ev('#_ah.sent'), 0)
        u = self.ui()
        self.assertEqual([r[0] for r in self.rows()], ['Copper Ore', 'Linen Cloth', 'Thing'])
        self.assertEqual(self.rows()[0][2], 'current')
        self.assertEqual(self.cell(1, 'price').moneyKind, 'muted')                  # the app's price, grey
        self.assertEqual(self.cell(2, 'price').moneyKind, 'muted')
        self.assertEqual(u.card.status.label._text, self.L('status', 'checking'))
        self.assertEqual(u.card.name._text, 'Copper Ore')
        self.assertFalse(u.post._enabled)
        self.assertEqual(u.post.reason, self.L('why', 'checking'))
        self.assertTrue(u.skip._enabled)
        self.assertFalse(u.card.edit._enabled)
        self.run_('ah_ready()')
        self.answer()
        self.assertEqual((self.cell(1, 'price').moneyKind, self.cell(2, 'price').moneyKind), ('plain', 'muted'))
        self.assertEqual(u.card.status.label._text, self.L('status', 'ready'))
        self.assertTrue(u.post._enabled and u.card.edit._enabled)
        f = self.card_fields()
        self.assertEqual(f['Price:'].money.moneyKind, 'plain')
        self.assertEqual(f['Price:'].note._text, self.L('pct') % 100)
        self.assertEqual(f['Quantity:'].value._text, '40')
        self.assertEqual(f['Duration:'].value._text, self.L('hours') % 24)
        self.assertEqual(f['Deposit:'].money.value, 3 * 10 * 40)
        self.assertEqual(u.card.youGet.value, self.ev('ns.Queue.Current().net'))
        self.assertEqual(u.bar.progress.text._text, self.L('progress') % (0, 3))
        self.assertEqual(u.switch.words[1].label._text, self.L('toSell') % 3)

    def test_post_moves_to_the_next_row_and_searches_it(self):
        self.three()
        self.open_tab()
        self.answer()
        self.run_('click(FMITracker.sellUI().post)')
        self.assertEqual(self.ev('_ah.posts[1].unitPrice'), 600)
        self.assertEqual((self.ev('#_ah.sent'), self.ev('_ah.sent[2].key.itemID'), self.cur()), (2, 2589, 2589))
        self.assertEqual(self.rows(), [('Linen Cloth', None, 'current'),           # matching: no mark (8d D)
                                       ('Thing', None, None), ('DONE',),
                                       ('Copper Ore', self.L('info', 'posted'), 'done')])
        u = self.ui()
        self.assertEqual(u.bar.progress.text._text, self.L('progress') % (1, 3))
        self.assertEqual(u.switch.words[1].label._text, self.L('toSell') % 2)
        self.answer()
        self.run_('click(FMITracker.sellUI().skip)')
        self.assertEqual(self.rows()[-1], ('Linen Cloth', self.L('info', 'skipped'), 'done'))
        self.answer()
        self.run_('click(FMITracker.sellUI().post)')
        self.assertEqual(self.state(), 'done')
        self.assertFalse(u.post._enabled)
        self.assertEqual(u.post.reason, self.L('why', 'none'))
        self.assertEqual(u.card.status.label._text, self.L('status', 'posted'))      # the last one, posted
        self.assertEqual(u.bar.progress.text._text, self.L('progress') % (2, 3))

    def test_a_row_click_opens_it_on_the_card_and_the_lots_follow(self):
        self.three()
        self.open_tab()
        self.answer()
        self.run_('local t = FMITracker.sellUI().queue; t.onRowClick(t.display[3], 3, "LeftButton")')
        self.assertEqual(self.cur(), 3001)
        self.answer()
        self.run_('click(FMITracker.sellUI().switch.words[2])')
        u = self.ui()
        self.assertTrue(self.shown(u.lots) and not self.shown(u.queue))
        self.assertEqual(self.rows('lots'), [(400, 100, 100, None)])
        self.assertEqual(self.cell(1, 'pct', 'lots')._text, self.L('pct') % 100)
        self.run_('_ah.commodity[2589] = { { unitPrice = 480, quantity = 7, containsOwnerItem = true }, '
                  '{ unitPrice = 500, quantity = 100 } }; local t = FMITracker.sellUI().queue; '
                  't.onRowClick(t.display[2], 2, "LeftButton"); ah_answer_all()')
        self.assertEqual(self.rows('lots'), [(480, 7, 96, self.L('yours')), (500, 100, 100, None)])
        self.run_('local t = FMITracker.sellUI().lots; t.onRowClick(t.display[2], 2, "LeftButton")')   # beside 500
        self.assertEqual(self.ev('ns.Queue.Current().price'), 500)          # a commodity: the same price
        self.assertEqual(self.ev('#_ah.posts'), 0)                            # a level click never posts

    def test_info_says_why_each_row_has_its_price(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))             # the scan's lowest: matching
        self.commodity(3001, 400, [(400, 100)], (0, 2, 5))              # not in the scan: no competition
        self.commodity(2771, 1000, [(1000, 100)], (0, 3, 5))            # 600 in the scan: 40% below usual
        self.commodity(2589, 50, [(5, 2), (50, 500)], (0, 4, 10))       # live: a bait lot
        self.commodity(2592, 50, [(50, 100)], (0, 6, 10))               # a vendor pays more
        self.run_('FMITrackerDB.sell[2592] = { 100, _t, _t }; FMITrackerAppData.items[7] = { 2000, 2000, 1, 1, nil, 0, 2000 }')
        self.run_('_ah.items[ah_key(C_AuctionHouse.MakeItemKey(7))] = { { buyoutAmount = 900, quantity = 1 } }')
        self.put(0, 5, 'id = 7, n = 1')                                  # an item: one copper under
        self.run_('FMITrackerDB.scan = { at = _t - 60, items = { [2770] = { 580, 300, _t - 60, 580 }, '
                  '[2771] = { 600, 10, _t - 60, 600 }, [2589] = { 50, 500, _t - 60, 50 }, [7] = { 1900, 1, _t - 60, 1900 }, '
                  '[2592] = { 50, 100, _t - 60, 50 } }, faction = "Horde" }; fire("ADDON_LOADED", "FMITracker")')
        self.run_('_ah.ready = false')
        self.open_tab()
        info = {r[0]: r[1] for r in self.rows() if len(r) > 1}
        I = lambda k: self.L('info', k)
        self.assertIsNone(info['Copper Ore'])                            # the plain case: no mark (8d D)
        self.assertEqual(info['Thing'], I('usual'))
        self.assertIsNone(info['Gadget'])                                # an item 1c under: the plain case too
        self.assertIsNone(info['Linen Cloth'])
        self.assertIn(I('below') % 40, info.values())
        self.assertNotIn(I('vendor'), info.values())                     # not in To sell ...
        self.run_('ns.Queue.SetView("vendor")')
        self.assertEqual([r[1] for r in self.rows()], [I('vendor')])     # ... under Better at a vendor
        self.run_('ns.Queue.SetView("bags"); for i, e in ipairs(ns.Queue.Entries()) do '
                  'if e.itemId == 2589 then ns.Queue.Open(i) end end; ah_ready(); ah_answer_all()')
        info = {r[0]: r[1] for r in self.rows() if len(r) > 1}
        self.assertEqual(info['Linen Cloth'], I('bait'))
        self.run_('ns.Queue.Set("price", 49)')
        self.assertEqual({r[0]: r[1] for r in self.rows() if len(r) > 1}['Linen Cloth'], I('manual'))
        self.run_('local t = FMITracker.sellUI().queue; for i, d in ipairs(t.display) do '
                  'if d.name == "Linen Cloth" then t.onRowEnter(d, t.rows[i]) end end')
        tip = list(self.ev('GameTooltip._lines').values())
        self.assertIn(self.L('rowTip', 'never'), tip)

    def test_info_marks_only_what_deserves_attention_and_hides_when_empty(self):
        # 8d D: "Matching lowest" on every row said nothing
        self.three()
        self.open_tab()
        self.answer()
        u = self.ui()
        self.assertEqual([r[1] for r in self.rows()], [None, None, None])
        self.assertFalse(self.ev('FMITracker.sellUI().queue.heads[6]')._shown)       # no INFO text: no column
        self.assertFalse(self.cell(1, 'info')._shown)
        self.assertEqual(u.card.status.label._text, self.L('status', 'ready'))      # the card keeps its status
        self.assertEqual(u.card.status.tip, self.L('tips', 'ready'))
        self.assertIsNone(self.L('info', 'match'))
        # a lot of ours above the lowest, a slow seller, then old app data: each gets its words
        self.run_('_ah.commodity[2589] = { { unitPrice = 500, quantity = 100 }, '
                  '{ unitPrice = 520, quantity = 5, containsOwnerItem = true } }; '
                  'FMITrackerAppData.items[3001][5] = 1')                            # 3001 sells 1 a day
        self.run_('FMITracker.sellUI().frame:Hide(); fire("AUCTION_HOUSE_CLOSED"); FMITracker.sellUI().frame:Show()')
        self.answer()
        self.run_('ns.Queue.Open(2)')
        self.answer()
        I = lambda k: self.L('info', k)
        info = {r[0]: r[1] for r in self.rows() if len(r) > 1}
        self.assertEqual(info, {'Copper Ore': None, 'Linen Cloth': I('ownListed'), 'Thing': I('slow')})
        self.assertTrue(self.ev('FMITracker.sellUI().queue.heads[6]')._shown)
        self.run_('FMITrackerAppData.at = _t - 7 * 3600; FMITracker.sellUI().frame:Hide(); fire("AUCTION_HOUSE_CLOSED"); '
                  'FMITracker.sellUI().frame:Show()')
        self.answer()
        info = {r[0]: r[1] for r in self.rows() if len(r) > 1}
        self.assertEqual(info['Copper Ore'], I('stale'))
        self.assertEqual((I('slow'), I('stale'), I('ownListed')), ('Sells slowly', 'Old app data', 'You have lots up'))

    def test_undercutting_shows_only_below_the_minimum_step(self):
        # 8d fix round 1 (controller ruling): matching (commodities) and 1c under (items) are the plain proposals
        self.three()
        self.run_('FMITrackerAppData.items[7] = { 2000, 2000, 1, 1, nil, 0, 2000 }; '
                  '_ah.items[ah_key(C_AuctionHouse.MakeItemKey(7))] = { { buyoutAmount = 1900, quantity = 1 } }')
        self.put(0, 5, 'id = 7, n = 1')
        self.open_tab()
        self.answer()
        I = lambda k: self.L('info', k)
        info = lambda: {r[0]: r[1] for r in self.rows() if len(r) > 1}
        self.run_('for i, e in ipairs(ns.Queue.Entries()) do if e.itemId == 7 then ns.Queue.Open(i) end end; '
                  'ah_answer_all()')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 1899)
        self.assertIsNone(info()['Gadget'])                                      # 1c under: nothing
        self.run_('ns.Queue.Set("price", 1898)')
        self.assertEqual(info()['Gadget'], I('undercut'))                        # more than the step: says so
        self.run_('ns.Queue.Set("price", 1899)')
        self.assertEqual(info()['Gadget'], I('manual'))                          # typed, but the plain step
        self.run_('for i, e in ipairs(ns.Queue.Entries()) do if e.itemId == 2589 then ns.Queue.Open(i) end end; '
                  'ah_answer_all(); ns.Queue.Set("price", 495)')
        self.assertEqual(info()['Linen Cloth'], I('undercut'))                   # a commodity 5c under the lowest
        self.run_('ns.Queue.Set("price", 500)')
        self.assertEqual(info()['Linen Cloth'], I('manual'))
        self.run_('_ah.commodity[3001] = { { unitPrice = 380, quantity = 5, containsOwnerItem = true }, '
                  '{ unitPrice = 400, quantity = 100 } }; '
                  'for i, e in ipairs(ns.Queue.Entries()) do if e.itemId == 3001 then ns.Queue.Open(i) end end; '
                  'ah_answer_all()')
        self.assertEqual(info()['Thing'], I('own'))                              # our own lot lowest: not undercutting

    def test_the_usual_column_hides_when_no_row_has_a_usual_price(self):
        self.three()
        self.run_('FMITrackerAppData.v = 1')                             # format 1: no usual price
        self.open_tab()
        self.answer()
        u = self.ui()
        self.assertFalse(self.ev('FMITracker.sellUI().queue.heads[4]')._shown)
        self.assertFalse(self.cell(1, 'pct')._shown)
        self.assertFalse(self.ev('FMITracker.sellUI().lots.heads[3]')._shown)
        self.assertIn(self.L('notes', 'oldFormat'), u.card.status.tip)   # said in the status word's tooltip
        self.run_('FMITrackerAppData.v = 2; FMITracker.sellUI().frame:Hide(); fire("AUCTION_HOUSE_CLOSED"); '
                  'FMITracker.sellUI().frame:Show(); ah_answer_all()')
        self.assertTrue(self.ev('FMITracker.sellUI().queue.heads[4]')._shown)
        self.assertEqual(self.cell(1, 'pct')._text, self.L('pct') % 100)

    # ---------------------------------------------------------------- the side list

    def test_side_list_sources_and_groups_with_counts(self):
        self.three()
        self.run_('FMITrackerAppData.watch = { [2589] = true }; FMITrackerDB.sell[3001] = { 1000, _t, _t }')
        me = self.ev('ns.char()')
        self.run_('FMITrackerDB.log = { _t .. "|ap|2771|Tin Ore|5|60|30|24|%s" }' % me)
        self.open_tab()
        S = lambda k: self.L('side', k)
        self.assertEqual(self.side(), [(S('sellFrom'),), ('bags', S('bags'), 2), ('list:watch', S('watch'), 1),
                                       (S('other'),), ('vendor', S('vendor'), 1), ('hidden', S('hidden'), 0),
                                       ('posted', S('posted'), 1)])
        u = self.ui()
        self.assertEqual(u.side.selected, 'bags')
        self.run_('click(FMITracker.sellUI().side.rows[3])')                    # Watch
        self.assertEqual(([r[0] for r in self.rows()], self.cur()), (['Linen Cloth'], 2589))
        self.run_('click(FMITracker.sellUI().side.rows[7])')                    # Posted today
        self.assertEqual(self.rows(), [('DONE',), ('Tin Ore', self.L('info', 'posted'), 'done')])
        self.assertFalse(u.post._enabled)
        self.run_('click(FMITracker.sellUI().side.rows[2])')                    # All bags
        self.answer()
        # right-click: never sell this; in Hidden, right-click: sell it again
        self.run_('local t = FMITracker.sellUI().queue; t.onRowClick(t.display[1], 1, "RightButton")')
        self.assertEqual(self.ev('FMITrackerDB.never[2770]'), True)
        self.assertEqual([r[0] for r in self.rows()], ['Linen Cloth'])
        self.assertEqual(self.side()[5], ('hidden', S('hidden'), 1))
        self.run_('click(FMITracker.sellUI().side.rows[6])')
        self.assertEqual([r[0] for r in self.rows()], ['Copper Ore'])
        self.run_('local t = FMITracker.sellUI().queue; t.onRowEnter(t.display[1], t.rows[1])')
        self.assertIn(self.L('rowTip', 'again'), list(self.ev('GameTooltip._lines').values()))
        self.run_('local t = FMITracker.sellUI().queue; t.onRowClick(t.display[1], 1, "RightButton")')
        self.assertIsNone(self.ev('FMITrackerDB.never[2770]'))
        self.assertTrue(self.shown(u.empty))                                    # Hidden is empty now
        self.assertEqual(u.empty.title._text, self.L('empty', 'hiddenTitle'))

    def test_every_shipped_side_name_fits_and_the_vendor_group_explains_itself(self):
        # 8d C: "Better at a v..." was cut on the screen and unclear
        S = lambda k: self.L('side', k)
        self.assertEqual(S('vendor'), 'Vendor pays more')
        self.three()
        self.open_tab()
        self.run_('local f = FMITracker.sellUI().frame; f:SetSize(800, 560); relayout(f)')
        rows = [r for r in self.ev('FMITracker.sellUI().side.rows').values() if r._shown]
        width = rows[0].label._width
        self.assertGreater(width, 0)
        shipped = [S(k) for k in ('bags', 'watch', 'vendor', 'hidden', 'posted')] + \
                  [S(k).upper() for k in ('sellFrom', 'other')]
        longest = max(shipped, key=len)
        self.assertLessEqual(len(longest) * 7, width, longest)                    # the fake's metrics: 7 px a letter
        for r in rows:
            self.assertLessEqual(r.label.GetStringWidth(r.label), r.label._width, r.label._text)
        side_w = self.ev('FMITracker.sellUI().sideInset._width')
        self.assertEqual(side_w % 8, 0)                                            # widened by the kit's steps
        vendor = [r for r in rows if r.item and r.item.id == 'vendor'][0]
        vendor._h.OnEnter(vendor)
        tip = list(self.ev('GameTooltip._lines').values())
        self.assertEqual(tip, [S('vendor'), self.L('sideTip', 'vendor')])
        self.assertEqual(self.L('sideTip', 'vendor'),
                         'The auction house pays less than a vendor after the cut and deposit.')
        for k, t in self.ns['L']['empty'].items():                                # the texts naming the group
            self.assertNotIn('etter at a vendor', t, k)
        self.assertIn(S('vendor'), self.L('empty', 'restText'))

    def test_a_list_with_none_in_the_bags_says_where_they_are(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.run_('FMITrackerAppData.watch = { [2589] = true }; '
                  'FMITrackerDB.chars["Orakh Gorehowl"].bank = { [2589] = 12 }; '
                  'FMITrackerDB.chars["Alt Gorehowl"] = { bags = { [2589] = 5 } }')
        self.open_tab()
        self.run_('click(FMITracker.sellUI().side.rows[3])')
        u = self.ui()
        self.assertTrue(self.shown(u.empty))
        self.assertFalse(self.shown(u.card) or self.shown(u.list))
        self.assertEqual(u.empty.title._text, self.L('empty', 'listTitle') % 'Watch')
        E = lambda k: self.L('empty', k)
        self.assertEqual(u.empty.text._text, E('where') % ', '.join([E('bank') % 12, E('char') % ('Alt Gorehowl', 5)]))
        self.assertEqual((u.empty.button._text, self.shown(u.empty.button)), (E('showAll'), True))
        self.run_('click(FMITracker.sellUI().empty.button)')
        self.assertEqual(self.ev('ns.Queue.View()'), 'bags')
        self.assertFalse(self.shown(u.empty))
        self.assertTrue(self.shown(u.card))

    def test_all_rows_hidden_or_for_the_vendor_says_where_the_rest_is(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        self.answer()
        self.run_('local t = FMITracker.sellUI().queue; t.onRowClick(t.display[1], 1, "RightButton")')
        u = self.ui()
        self.assertTrue(self.shown(u.empty))
        self.assertEqual((u.empty.title._text, u.empty.text._text), (self.L('empty', 'restTitle'), self.L('empty', 'restText')))

    def test_a_gear_price_from_similar_items_stays_grey(self):
        bear = '|cff1eff00|Hitem:100::::::1001::::::::::|h[Blade of the Bear]|h|r'
        self.run_('C_Item.GetItemInfoInstant = function(x) if x == 100 then return x, "W", "S", "", 0, 2, 7 end return x end; '
                  '_names[%r] = "Blade of the Bear"; FMITrackerDB.scan = { at = _t - 60, items = {}, '
                  'gear = { [100] = { ["Blade of the Owl"] = { 4000, 1, 2 } } }, gearIds = { [100] = true }, faction = "Horde" }; '
                  'fire("ADDON_LOADED", "FMITracker")' % bear)
        self.put(0, 1, 'id = 100, link = %r, ilvl = 20, suffix = 1001' % bear)
        self.open_tab()
        self.answer()                                                           # no lot of its own, live
        self.assertEqual(self.rows(), [('Blade of the Bear', self.L('info', 'similar') % 2, 'current')])
        self.assertEqual(self.cell(1, 'price').moneyKind, 'muted')
        self.assertEqual(self.card_fields()['Price:'].money.moneyKind, 'muted')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 3999)

    def test_empty_states_nothing_to_sell_and_not_answering(self):
        self.open_tab()
        u = self.ui()
        self.assertTrue(self.shown(u.empty))
        self.assertEqual((u.empty.title._text, u.empty.text._text), (self.L('empty', 'noneTitle'), self.L('empty', 'noneText')))
        self.assertFalse(self.shown(u.empty.button))
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.run_('FMITracker.sellUI().frame:Hide(); fire("AUCTION_HOUSE_CLOSED"); _ah.ready = true; '
                  'FMITracker.sellUI().frame:Show()')
        self.assertFalse(self.shown(u.empty))

    def test_stuck_keeps_the_side_list_and_the_table_and_comes_back_when_the_game_is_ready(self):
        # 8d E3: the owner saw only the side list and an empty body; now the rows stay, the card area says why
        self.three()
        self.open_tab()
        self.run_('_ah.ready = false; run_timers()')                          # no answer, the game not ready
        self.assertEqual(self.state(), 'stuck')
        u = self.ui()
        self.assertFalse(self.shown(u.empty))                                  # not an empty body
        self.assertTrue(self.shown(u.list) and self.shown(u.queue))
        self.assertEqual([r[0] for r in self.rows()], ['Copper Ore', 'Linen Cloth', 'Thing'])
        self.assertEqual(self.cell(2, 'price').value, 500)                       # the app / scan prices
        self.assertTrue(self.shown(u.stuck))
        self.assertFalse(self.shown(u.card))
        self.assertEqual(u.stuck.kitKind, 'EmptyState')
        self.assertEqual((u.stuck.title._text, u.stuck.text._text), (self.L('empty', 'stuckTitle'), self.L('empty', 'stuckText')))
        self.assertEqual((u.stuck.status.label._text, self.colour(u.stuck.status.label)), (self.L('status', 'stuck'), 'orange'))
        self.assertFalse(self.shown(u.stuck.button))
        self.assertFalse(u.post._enabled or u.skip._enabled)
        self.assertEqual((u.post.reason, u.skip.reason), (self.L('why', 'stuck'), self.L('why', 'stuck')))
        self.assertEqual(len(self.side()), 7)                                  # the side list stays
        self.run_('ah_ready()')                                                # the game is ready again: no relog
        self.assertEqual(self.state(), 'checking')
        self.assertFalse(self.shown(u.stuck))
        self.assertTrue(self.shown(u.card))
        self.assertEqual(self.ev('#_ah.sent'), 2)
        self.answer()
        self.assertTrue(u.post._enabled)

    def test_no_answer_while_the_game_is_ready_is_that_rows_error(self):
        self.three()
        self.open_tab()
        self.run_('run_timers()')                                              # no answer, the game ready
        u = self.ui()
        self.assertEqual(self.state(), 'error')
        self.assertFalse(self.shown(u.stuck))
        self.assertEqual(self.rows()[0], ('Copper Ore', self.L('info', 'noAnswer'), 'current'))
        self.assertEqual(self.L('info', 'noAnswer'), 'No answer for this item')
        self.assertEqual(u.card.status.label._text, self.L('status', 'noAnswer'))
        self.assertEqual(u.card.status.tip.split(' ' + self.L('tips', 'estimate'))[0], self.L('tips', 'noAnswer'))
        self.assertFalse(u.post._enabled)
        self.assertEqual(u.post.reason, self.L('why', 'noAnswer'))
        self.run_('click(FMITracker.sellUI().skip)')                           # Skip moves on, searching goes on
        self.assertEqual((self.cur(), self.ev('#_ah.sent'), self.state()), (2589, 2, 'checking'))
        self.assertEqual(self.rows()[-1], ('Copper Ore', self.L('info', 'skipped'), 'done'))

    def colour(self, w):
        c = tuple(round(x, 2) for x in w._color.values())
        return {(1.0, 0.5, 0.25): 'orange', (0.5, 0.5, 0.5): 'grey', (1.0, 1.0, 1.0): 'white'}.get(c, c)

    # ---------------------------------------------------------------- the card in edit mode

    def edit(self):
        self.run_('click(FMITracker.sellUI().card.edit)')

    def test_edit_shows_fields_enter_applies_esc_restores(self):
        self.three()
        self.open_tab()
        self.answer()
        u = self.ui()
        self.assertFalse(self.shown(u.price) or self.shown(u.qty))
        self.edit()
        self.assertTrue(self.shown(u.price) and self.shown(u.qty))
        self.assertEqual(self.card_fields(), {})                                # the fields instead of the grid
        self.assertEqual((u.price.GetValue(), u.qty.GetValue()), (600, 40))     # what Post sends
        self.assertEqual(u.qty.maxValue, 40)
        self.run_('local b = FMITracker.sellUI().price.boxes; type_in(b.silver, "5"); type_in(b.copper, "50"); '
                  'type_in(FMITracker.sellUI().qty.box, "12"); '
                  'local q = FMITracker.sellUI().qty.box; q._h.OnEnterPressed(q)')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.price, c.qty), (550, 12))                           # Enter applies both fields
        self.assertFalse(self.shown(u.price))
        self.assertEqual(self.card_fields()['Price:'].money.value, 550)
        self.edit()
        self.run_('local b = FMITracker.sellUI().price.boxes; type_in(b.silver, "1"); b.silver._h.OnEnterPressed(b.silver)')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 150)
        self.edit()
        self.run_('local b = FMITracker.sellUI().price.boxes; type_in(b.silver, "9"); b.silver._h.OnEscapePressed(b.silver)')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 150)              # Esc: nothing typed is applied
        self.edit()
        self.run_('local b = FMITracker.sellUI().price.boxes; type_in(b.silver, "2"); b.silver._h.OnEnterPressed(b.silver)')
        self.edit()
        self.run_('local b = FMITracker.sellUI().price.boxes; b.gold._h.OnEscapePressed(b.gold)')
        self.assertEqual(self.ev('ns.Queue.Current().price'), 250)
        self.assertFalse(self.shown(u.price))

    def test_edit_keeps_duration_and_deposit_and_you_get_follows_the_typing(self):
        # 8d B: the edit form showed only Price, Quantity + Max, You get; Duration and Deposit stay, and change live
        self.three()
        self.open_tab()
        self.answer()
        u = self.ui()
        for w in ('durLabel', 'dur', 'depLabel', 'dep'):
            self.assertFalse(self.shown(u[w]), w)                                      # only in edit mode
        self.edit()
        for w in ('durLabel', 'dur', 'depLabel', 'dep'):
            self.assertTrue(self.shown(u[w]), w)
        self.assertEqual(u.dur.kitKind, 'Switch')
        self.assertEqual(u.dep.kitKind, 'Money')
        self.assertEqual([w.label._text for w in u.dur.words.values()], [self.L('hours') % h for h in (2, 8, 24)])
        self.assertEqual((u.durLabel._text, u.depLabel._text), (self.L('card', 'duration'), self.L('card', 'deposit')))
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((u.dur.selected, u.dep.value, u.card.youGet.value), (24, 3 * 10 * 40, c.net))
        self.run_('type_in(FMITracker.sellUI().qty.box, "10"); type_in(FMITracker.sellUI().price.boxes.silver, "7")')
        self.assertEqual(u.dep.value, 3 * 10 * 10)                                    # follows the typed quantity
        self.assertEqual(u.card.youGet.value, 700 * 10 * 95 // 100 - 300)
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.price, c.qty), (600, 40))                                 # nothing applied before Enter
        self.run_('click(FMITracker.sellUI().dur.words[1])')                          # 2 h
        self.assertEqual(self.ev('ns.Queue.Current().duration'), 2)                    # Queue.Set("duration")
        self.assertTrue(self.shown(u.price))                                           # the form stays open
        self.assertEqual((u.price.GetValue(), u.qty.GetValue()), (700, 10))           # and keeps what was typed
        self.assertEqual((u.dur.selected, u.dep.value), (2, 1 * 10 * 10))
        self.assertEqual(u.card.youGet.value, 700 * 10 * 95 // 100 - 100)
        self.run_('local b = FMITracker.sellUI().price.boxes; b.silver._h.OnEscapePressed(b.silver)')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.price, c.qty, c.duration), (600, 40, 24))                 # Esc restores all three
        self.assertFalse(self.shown(u.dur))
        self.edit()
        self.run_('type_in(FMITracker.sellUI().qty.box, "10"); click(FMITracker.sellUI().dur.words[2]); '
                  'local q = FMITracker.sellUI().qty.box; q._h.OnEnterPressed(q)')
        c = self.ev('ns.Queue.Current()')
        self.assertEqual((c.qty, c.duration, c.deposit), (10, 8, 2 * 10 * 10))       # Enter applies
        self.assertEqual(self.card_fields()['Duration:'].value._text, self.L('hours') % 8)
        self.run_('click(FMITracker.sellUI().post)')
        self.assertEqual((self.ev('_ah.posts[1].duration'), self.ev('_ah.posts[1].qty')), (2, 10))

    def test_retail_edit_offers_the_retail_durations(self):
        self.run_('WOW_PROJECT_ID = 1')
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        self.answer()
        self.edit()
        u = self.ui()
        self.assertEqual([w.label._text for w in u.dur.words.values()], [self.L('hours') % h for h in (12, 24, 48)])
        self.assertEqual(u.dur.selected, 48)

    def test_typing_never_carries_to_another_card(self):
        self.three()
        self.open_tab()
        self.answer()
        self.edit()
        self.run_('type_in(FMITracker.sellUI().price.boxes.silver, "1")')
        self.run_('local t = FMITracker.sellUI().queue; t.onRowClick(t.display[2], 2, "LeftButton")')   # end typing
        self.assertEqual(self.ev('ns.Queue.Entries()[1].edits.price[1]'), 100)  # applied to the card it was typed on
        self.assertEqual(self.cur(), 2589)
        u = self.ui()
        self.assertFalse(self.shown(u.price))
        self.answer()
        self.edit()
        self.assertEqual(u.price.GetValue(), 500)                               # filled from the new card
        self.run_('ns.Queue.Open(3)')                                            # the card changed under the edit
        self.assertFalse(self.shown(u.price))                                    # the fields went with it

    def test_post_and_skip_end_typing_first_and_never_post_into_a_new_warning(self):
        self.three()
        self.open_tab()
        self.answer()
        u = self.ui()
        self.edit()
        self.run_('local b = FMITracker.sellUI().price.boxes; type_in(b.silver, "6"); type_in(b.copper, "10")')
        self.run_('click(FMITracker.sellUI().post)')                             # applies, then posts what it showed
        self.assertEqual(self.ev('_ah.posts[1].unitPrice'), 610)
        self.answer()
        self.edit()
        self.run_('local b = FMITracker.sellUI().price.boxes; type_in(b.silver, "1"); type_in(b.copper, "0")')
        self.run_('click(FMITracker.sellUI().post)')                             # 100 is below the minimum now
        self.assertEqual(self.ev('#_ah.posts'), 1)
        self.assertEqual(self.ev('ns.Queue.Current().price'), 100)
        self.assertEqual(u.post._text, self.L('postAnyway'))
        self.run_('FMITracker.sellPost()')                                       # a key: never through it
        self.assertEqual(self.ev('#_ah.posts'), 1)
        self.run_('click(FMITracker.sellUI().post)')                             # a click on "Post anyway" posts
        self.assertEqual(self.ev('#_ah.posts'), 2)
        self.answer()
        self.edit()
        self.run_('type_in(FMITracker.sellUI().price.boxes.silver, "3"); click(FMITracker.sellUI().skip)')
        self.assertEqual(self.ev('ns.Queue.Entries()[3].result.state'), 'skipped')
        self.assertFalse(self.shown(u.price))

    def test_retail_hides_the_copper_box(self):
        self.run_('WOW_PROJECT_ID = 1')
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        self.answer()
        self.edit()
        u = self.ui()
        self.assertFalse(self.shown(u.price.boxes.copper))
        self.assertEqual(u.price.GetValue(), 600)

    # ---------------------------------------------------------------- the action bar and the keys

    def test_post_says_post_anyway_on_a_blocking_warning_and_the_keys_are_the_buttons(self):
        self.commodity(2589, 50, [(5, 100)], (0, 1, 10))
        self.run_('FMITrackerDB.sell[2589] = { 13, _t, _t }')                   # the vendor pays more, live
        self.commodity(2770, 1, [(600, 100)], (0, 2, 20))
        self.open_tab()
        self.answer()
        u = self.ui()
        self.assertEqual(self.cur(), 2589)
        self.assertEqual(u.post._text, self.L('postAnyway'))
        self.assertEqual(u.post._width, u.post.fixedWidth)                       # the bar does not move
        self.run_('FMITracker.sellPost()')
        self.assertEqual(self.ev('#_ah.posts'), 0)
        self.run_('FMITracker.sellSkip()')
        self.assertEqual(self.cur(), 2770)
        self.run_('FMITracker.sellPost()')                                       # checking: the button is disabled
        self.assertEqual(self.ev('#_ah.posts'), 0)
        self.answer()
        self.run_('FMITracker.sellUI().frame:Hide(); FMITracker.sellPost()')     # another tab is open
        self.assertEqual(self.ev('#_ah.posts'), 0)
        self.run_('FMITracker.sellUI().frame:Show(); FMITracker.sellPost()')
        self.assertEqual(self.ev('#_ah.posts'), 1)
        self.assertEqual(u.post._text, self.L('post'))

    def test_waiting_for_the_game_dialog(self):
        self.three()
        self.open_tab()
        self.answer()
        self.run_('_ah.needsConfirm = true; click(FMITracker.sellUI().post)')
        u = self.ui()
        self.assertEqual(self.state(), 'confirm')
        self.assertEqual(u.card.status.label._text, self.L('status', 'waiting'))
        self.assertEqual(u.post.reason, self.L('why', 'confirm'))
        self.run_('FMITracker.sellPost()')
        self.assertEqual(self.ev('#_ah.posts'), 1)
        self.assertTrue(u.skip._enabled)                                         # Skip is the way out
        self.run_('fire("AUCTION_HOUSE_AUCTION_CREATED", 1)')
        self.assertEqual(self.cur(), 2589)

    def test_save_button_shows_unsaved_count_or_loads_stale_prices(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.open_tab()
        u = self.ui()
        self.assertFalse(self.shown(u.save))                                     # nothing unsaved, data fresh
        self.run_('ns.Noted(); ns.Noted()')
        self.assertTrue(self.shown(u.save))
        self.assertEqual(u.save._text, self.L('saveN') % 2)
        self.assertEqual(u.save.buttonKind, 'secondary')
        self.run_('_saved = 0; ns.Save.now = function() _saved = _saved + 1 end; click(FMITracker.sellUI().save)')
        self.assertEqual(self.ev('_saved'), 1)

    def test_duration_setting_fixed_value_is_used(self):
        self.commodity(2770, 600, [(600, 100)], (0, 1, 20))
        self.run_('FMITrackerDB.opt.duration = 8')
        self.open_tab()
        self.answer()
        self.assertEqual(self.card_fields()['Duration:'].value._text, self.L('hours') % 8)
        self.run_('click(FMITracker.sellUI().post)')
        self.assertEqual(self.ev('_ah.posts[1].duration'), 2)

    # ---------------------------------------------------------------- the rules of the screen

    def test_every_visible_string_comes_from_the_locale_table(self):
        # every text of the locale table is marked; every text the screen shows, without the marked parts, the item
        # and character names, coins and colour codes, must have no letters left
        self.run_('local function mark(t) for k, v in pairs(t) do '
                  'if type(v) == "table" then mark(v) else t[k] = "\\1" .. v .. "\\2" end end end; mark(ns.L)')
        self.run_('FMITrackerAppData = nil')
        self.open_tab()                                                           # nothing in the bags
        self.run_('FMITrackerAppData = { v = 2, faction = "Horde", at = _t - 7 * 3600, watch = {}, items = {}, vn = {} }')
        self.three()
        me = self.ev('ns.char()')
        self.run_('FMITrackerAppData.watch = { [2589] = true }; FMITrackerDB.sell[3001] = { 1000, _t, _t }; '
                  'FMITrackerAppData.de = { [2770] = { 900, 1 } }; FMITrackerDB.sell[2770] = { 1, _t, _t }; '
                  'FMITrackerDB.log = { _t .. "|ap|2771|Tin Ore|5|60|30|24|%s" }; '
                  'FMITrackerDB.chars["Alt Gorehowl"] = { bags = { [2589] = 5 } }; ns.Noted(); '
                  'FMITracker.sellUI().frame:Hide(); fire("AUCTION_HOUSE_CLOSED"); FMITracker.sellUI().frame:Show()' % me)
        u = 'FMITracker.sellUI()'
        self.run_('local t = %s.queue; t.onRowEnter(t.display[1], t.rows[1]); local p = %s.post; p._h.OnEnter(p)'
                  % (u, u))                                                       # checking: why Post waits
        self.answer()
        self.run_('ns.Queue.Set("price", 460); ns.Queue.Set("price", 5000); ns.Queue.Set("price", 1)')
        self.run_('local t = %s.queue; t.onRowEnter(t.display[1], t.rows[1])' % u)
        self.run_('click(%s.card.edit); click(%s.switch.words[2]); click(%s.switch.words[1])' % (u, u, u))
        self.run_('local b = %s.price.boxes.silver; b._h.OnEscapePressed(b)' % u)
        self.run_('local s = %s.card.status; s._h.OnEnter(s)' % u)
        self.run_('_ah.needsConfirm = true; click(%s.post); local s = %s.card.status; s._h.OnEnter(s)' % (u, u))
        self.run_('click(%s.skip); _ah.needsConfirm = false; _slots[0][2] = nil; ah_answer_all(); click(%s.post)' % (u, u))
        self.run_('for i = 1, 7 do click(%s.side.rows[i]) end' % u)
        self.run_('FMITrackerAppData.watch = { [2589] = true }; FMITrackerAppData.faction = "Alliance"; '
                  '%s.frame:Hide(); fire("AUCTION_HOUSE_CLOSED"); %s.frame:Show(); click(%s.side.rows[3])' % (u, u, u))
        self.run_('click(%s.side.rows[2]); local s = %s.card.status; s._h.OnEnter(s); _ah.ready = false; run_timers()'
                  % (u, u))                                                       # stuck
        names = ['Copper Ore', 'Linen Cloth', 'Tin Ore', 'Thing', 'Alt Gorehowl', 'Watch']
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
        for path in (('saveN',), ('postAnyway',), ('toSell',), ('lots',), ('progress',), ('empty', 'noneTitle'),
                     ('empty', 'stuckTitle'), ('empty', 'listTitle'), ('empty', 'where'), ('status', 'waiting'),
                     ('status', 'checking'), ('status', 'ready'), ('notes', 'otherHouse'), ('card', 'vendor'),
                     ('card', 'de'), ('side', 'posted'), ('rowTip', 'never'), ('why', 'checking')):
            t = self.ns['L']
            for k in path:
                t = t[k]
            self.assertIn(t.split('%')[0], shown, path)
        for code in ('vendor', 'below_min', 'high', 'stale'):
            self.assertIn(self.L('warn', code).split('%')[0], shown, code)

    def test_the_old_row_screen_texts_are_gone(self):
        for key in ('scan', 'scanning', 'approx', 'setPrice', 'youGet', 'youLose', 'state', 'noData', 'watchEmpty',
                    'noneInBags', 'stuck', 'otherHouse', 'oldFormat', 'summary', 'waitConfirm', 'noLots', 'qty',
                    'colPrice', 'colAvail', 'colPct'):
            self.assertIsNone(self.ns['L'][key], key)
        ui = (ROOT / 'Sell/UI.lua').read_text(encoding='utf-8')
        for old in ('rowPost', 'rowSkip', 'priceBtn', 'qtyBtn', 'buildRow', 'UIPanelButtonTemplate'):
            self.assertNotIn(old, ui)

    def test_post_and_skip_are_reached_only_from_clicks_and_keys(self):
        ui = (ROOT / 'Sell/UI.lua').read_text(encoding='utf-8')
        posts = [ln for ln in ui.splitlines() if re.search(r'Q\.Post\(', ln) and not ln.lstrip().startswith('--')]
        self.assertEqual(len(posts), 2, posts)                                   # the Post button and the key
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
        u = lua.eval('FMITracker.sellUI()')
        self.assertTrue(u.empty._shown)                                                     # empty bags here
        self.assertEqual(u.empty.title._text, ns['L']['empty']['noneTitle'])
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
