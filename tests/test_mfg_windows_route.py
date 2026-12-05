import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class MfgWindowsRouteTest(unittest.TestCase):
    def test_native_windows_keeps_startup_route_on_resize(self):
        source = (ROOT / 'experiments/providers/mfg_game_bridge.cpp').read_text(encoding='utf-8')
        self.assertIn('bool liveRouteSwitch=GetProcAddress(GetModuleHandleW(L"ntdll.dll"),"wine_get_version")!=nullptr;', source)
        self.assertIn('const bool native=s.applicationHandleIssued||!liveRouteSwitch?s.nativeRoute:s.strategy==0;', source)
        host = (ROOT / 'tests/mfg_game_bridge_host.cpp').read_text(encoding='utf-8')
        self.assertIn('"windows-off-keeps-virtual-route-until-restart"', host)
        self.assertLess(host.index('liveRouteSwitch=false;'), host.index('"off-resize-native-route"'))


if __name__ == '__main__':
    unittest.main()
