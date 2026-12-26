import unittest
from types import SimpleNamespace
from lalaweave import toggles


class OptionsTest(unittest.TestCase):
    def test_required_attributes(self):
        def option(value):
            attr = dict(Id='570', Slot='Body', Attribute='atrx_panel', Entry=value)
            return dict(Name='Panel', Manipulations=[dict(Type='Atr', Manipulation=attr)])
        groups = [dict(Type='Single', Options=[option(False)]),
                  dict(Type='Multi', DefaultSettings=1, Options=[option(True)])]
        pack = SimpleNamespace(problem={}, groups=groups, options={'top':[dict(eq='e0570')]})
        mesh = SimpleNamespace(tris=[0,1], subs=[(0,1,['atrx_panel'])])
        part = SimpleNamespace(place='top', T=mesh.tris, ms=[mesh])
        switches, start = toggles.read(pack, {'top':0})
        for state in (True, False, True):
            switches[0].on = state
            self.assertEqual(toggles.visible(part, switches, start).tolist(), [state, True])
