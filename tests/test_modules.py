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
LIBS = ['Libs/LibStub/LibStub.lua', 'Libs/LibAHTab/LibAHTab.lua']   # embedded, loaded first
MODULES = LIBS + ['Core.lua', 'Locale.lua', 'Holdings.lua', 'Ledger.lua', 'Save.lua', 'Scan.lua', 'Disenchant.lua', 'Tooltip.lua', 'UI/Kit.lua', 'UI/KitPreview.lua', 'Sell/Price.lua', 'Sell/Book.lua', 'Sell/Queue.lua', 'Sell/UI.lua', 'Post.lua', 'Slash.lua']
ALLOWED_GLOBALS = {'FMITrackerDB', 'FMITracker', 'SLASH_FMITRACKER1',
                   'BINDING_HEADER_FMITRACKER', 'BINDING_NAME_FMITRACKER_POST', 'BINDING_NAME_FMITRACKER_SKIP'}


def toc_lua():
    lines = (ROOT / 'FMITracker.toc').read_text(encoding='utf-8').splitlines()
    return [ln.strip() for ln in lines if ln.strip().endswith('.lua')]


class Toc(unittest.TestCase):
    def test_toc_lists_every_lua_file_in_the_repo(self):
        on_disk = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*.lua')
                   if p.relative_to(ROOT).parts[0] not in ('tests', 'Libs') and '.git' not in p.parts}
        listed = toc_lua()
        self.assertEqual(len(listed), len(set(listed)), 'a file is listed twice')
        self.assertEqual(on_disk, {n for n in listed if not n.startswith('Libs/')})
        self.assertEqual([n for n in listed if n.startswith('Libs/')], LIBS)

    def test_the_modules_load_in_the_order_the_handlers_rely_on(self):
        self.assertEqual(toc_lua(), MODULES)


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
        lua.execute('FMITrackerDB = nil')
        ns = R.load_addon(lua)
        for name in ('On', 'DB', 'now', 'Log', 'safe', 'isVariant', 'appData'):
            self.assertEqual(lua.eval('type')(ns[name]), 'function', name)
        self.assertEqual(lua.eval('type')(ns['Scan']['reading']), 'function')

    def test_handlers_of_one_event_run_in_the_order_they_subscribed(self):
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('FMITrackerDB = nil')
        ns = R.load_addon(lua)
        lua.execute('_order = {}')
        add = lua.eval('function(ns) '
                       'ns.On("PLAYER_REGEN_ENABLED", function() _order[#_order + 1] = "first" end) '
                       'ns.On("PLAYER_REGEN_ENABLED", function() _order[#_order + 1] = "second" end) end')
        add(ns)
        lua.globals().fire('ADDON_LOADED', 'FMITracker')
        lua.globals().fire('PLAYER_LOGIN')
        lua.globals().fire('PLAYER_REGEN_ENABLED')
        self.assertEqual(lua.eval('table.concat(_order, ",")'), 'first,second')

    def test_events_before_the_saved_data_is_loaded_and_of_other_addons_are_ignored(self):
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(R.PRELUDE)
        lua.execute('FMITrackerDB = nil')
        ns = R.load_addon(lua)
        lua.execute('_n = 0')
        lua.eval('function(ns) ns.On("PLAYER_REGEN_ENABLED", function() _n = _n + 1 end); '
                 'ns.On("ADDON_LOADED", function() _n = _n + 100 end) end')(ns)
        g = lua.globals()
        g.fire('PLAYER_REGEN_ENABLED')                    # no DB yet
        g.fire('ADDON_LOADED', 'SomeOtherAddon')
        self.assertEqual(lua.eval('_n'), 0)
        g.fire('ADDON_LOADED', 'FMITracker')
        g.fire('PLAYER_REGEN_ENABLED')
        self.assertEqual(lua.eval('_n'), 101)


if __name__ == '__main__':
    unittest.main()
