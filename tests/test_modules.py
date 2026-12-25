"""The addon is split into modules (0.14.2): the .toc lists every file, the files share one ns and add no globals."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import run_tracker as R
except ImportError:                                  # lupa is optional (pip install lupa)
    R = None

ROOT = Path(__file__).resolve().parents[1]
MODULES = ['Core.lua', 'Options.lua', 'Prices.lua', 'Locale.lua', 'Holdings.lua', 'Gold.lua', 'Book.lua', 'Ledger.lua', 'Save.lua', 'Scan.lua', 'Disenchant.lua', 'Tooltip.lua', 'Loot.lua', 'Post.lua', 'Slash.lua',
           'UI/Locale.lua', 'UI/Kit.lua', 'UI/Window.lua', 'UI/ListPage.lua', 'UI/GoldPage.lua', 'UI/TradesPage.lua', 'UI/InventoryPage.lua', 'UI/SettingsPage.lua']
ALLOWED_GLOBALS = {'PriceHeadDB', 'PriceHead', 'SLASH_PRICEHEAD1'}   # /ph


def toc_lua():
    lines = (ROOT / 'PriceHead.toc').read_text(encoding='utf-8').splitlines()
    return [ln.strip() for ln in lines if ln.strip().endswith('.lua')]


class Toc(unittest.TestCase):
    def test_toc_lists_every_lua_file_but_the_preview_of_the_kit(self):
        """UI/ is listed as a whole or not at all: until the window is in the .toc its files wait in the repository."""
        on_disk = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*.lua')
                   if p.relative_to(ROOT).parts[0] not in ('tests', 'docs') and '.git' not in p.parts}
        ui = {name for name in on_disk if name.startswith('UI/')}
        listed = toc_lua()
        self.assertEqual(len(listed), len(set(listed)), 'a file is listed twice')
        self.assertEqual({name for name in listed if not name.startswith('UI/')}, on_disk - ui)
        self.assertIn({name for name in listed if name.startswith('UI/')}, (set(), ui - {'UI/KitPreview.lua'}))

    def test_the_package_leaves_out_the_preview_and_nothing_else_of_the_window(self):
        ignored = (ROOT / '.pkgmeta').read_text(encoding='utf-8').splitlines()
        self.assertIn('  - UI/KitPreview.lua', ignored)
        self.assertNotIn('  - UI', ignored)
        self.assertNotIn('  - Media', ignored)

    def test_the_modules_load_in_the_order_the_handlers_rely_on(self):
        self.assertEqual(toc_lua(), MODULES)


class ParkedSellTab(unittest.TestCase):
    """The auction-house sell tab is parked on the git tag parked/sell-tab-2026-11-22: nothing of it is in this version."""

    def test_no_files_of_the_tab_libraries_or_key_bindings(self):
        for name in ('Sell', 'Libs', 'Bindings.xml'):
            self.assertFalse((ROOT / name).exists(), name)
        toc = (ROOT / 'PriceHead.toc').read_text(encoding='utf-8')
        for word in ('Sell/', 'Libs/', 'LibStub', 'LibAHTab', 'Bindings'):
            self.assertNotIn(word, toc, word)


@unittest.skipIf(R is None, 'lupa is not installed')
class NoTab(unittest.TestCase):
    def test_the_auction_house_opens_and_closes_with_no_error_no_tab_and_no_binding_global(self):
        lua, g = R.boot()
        lua.execute('AuctionHouseFrame = CreateFrame("Frame"); _said = {}')
        g.fire('AUCTION_HOUSE_SHOW')
        g.fire('PLAYER_INTERACTION_MANAGER_FRAME_SHOW', 21)
        lua.execute('_t = _t + 5')
        g.fire('AUCTION_HOUSE_CLOSED')
        g.fire('PLAYER_INTERACTION_MANAGER_FRAME_HIDE', 21)
        said = lua.eval('table.concat(_said, "\\n")')
        self.assertNotIn('shown once', said)                       # ns.safe prints an error once: there was none
        self.assertEqual(lua.eval('#_ahtabs'), 0)                  # nothing asked LibAHTab for a tab
        self.assertEqual(lua.eval('AuctionHouseFrame._kids'), None)   # and nothing was built inside the window
        bindings = [k for k in g.keys() if str(k).startswith('BINDING_')]
        self.assertEqual(bindings, [])
        self.assertEqual(lua.eval('PriceHead.sellUI'), None)
        self.assertEqual(lua.eval('PriceHead.sellPost'), None)
        self.assertEqual(lua.eval('PriceHead.sellSkip'), None)


@unittest.skipIf(R is None, 'lupa is not installed')
class Namespace(unittest.TestCase):
    def test_no_new_globals(self):
        base = R.LuaRuntime(unpack_returned_tuples=True)
        base.execute(R.PRELUDE)
        before = set(base.globals().keys())
        lua, g = R.boot()
        self.assertEqual(set(g.keys()) - before, ALLOWED_GLOBALS)

    def test_the_files_share_one_ns_with_the_documented_helpers(self):
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('PriceHeadDB = nil')
        ns = R.load_addon(lua)
        for name in ('On', 'DB', 'now', 'Log', 'safe', 'isVariant', 'appData'):
            self.assertEqual(lua.eval('type')(ns[name]), 'function', name)
        self.assertEqual(lua.eval('type')(ns['Scan']['reading']), 'function')

    def test_handlers_of_one_event_run_in_the_order_they_subscribed(self):
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('PriceHeadDB = nil')
        ns = R.load_addon(lua)
        lua.execute('_order = {}')
        add = lua.eval('function(ns) '
                       'ns.On("PLAYER_REGEN_ENABLED", function() _order[#_order + 1] = "first" end) '
                       'ns.On("PLAYER_REGEN_ENABLED", function() _order[#_order + 1] = "second" end) end')
        add(ns)
        lua.globals().fire('ADDON_LOADED', 'PriceHead')
        lua.globals().fire('PLAYER_LOGIN')
        lua.globals().fire('PLAYER_REGEN_ENABLED')
        self.assertEqual(lua.eval('table.concat(_order, ",")'), 'first,second')

    def test_events_before_the_saved_data_is_loaded_and_of_other_addons_are_ignored(self):
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('PriceHeadDB = nil')
        ns = R.load_addon(lua)
        lua.execute('_n = 0')
        lua.eval('function(ns) ns.On("PLAYER_REGEN_ENABLED", function() _n = _n + 1 end); '
                 'ns.On("ADDON_LOADED", function() _n = _n + 100 end) end')(ns)
        g = lua.globals()
        g.fire('PLAYER_REGEN_ENABLED')                    # no DB yet
        g.fire('ADDON_LOADED', 'SomeOtherAddon')
        self.assertEqual(lua.eval('_n'), 0)
        g.fire('ADDON_LOADED', 'PriceHead')
        g.fire('PLAYER_REGEN_ENABLED')
        self.assertEqual(lua.eval('_n'), 101)


class Version(unittest.TestCase):
    def test_ph_names_the_version_of_the_toc(self):
        """0.31.0 (owner, in the game): the toc was raised, Core.lua was not, and /ph still said 0.30.4."""
        import re
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        toc = re.search(r'^## Version: (.+)$', (root / 'PriceHead.toc').read_text(encoding='utf-8'), re.M)[1].strip()
        self.assertEqual(re.search(r'^local VERSION = "(.+)"$', (root / 'Core.lua').read_text(encoding='utf-8'), re.M)[1], toc)


if __name__ == '__main__':
    unittest.main()
