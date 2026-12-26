import unittest, tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from lalaweave import project as mod

class DismissTest(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(mod.config,'PROJECTS',Path(folder)):
            source=Path(folder)/'test.pmp'
            source.touch()
            a=NS(component='top',problem_kind='fold',other=None)
            b=NS(component='top',problem_kind='skin',other=None)
            def init(p,*args):
                p.__dict__.update(pack=NS(title='Test',internal=None),pack_path=str(source),
                    dismissed=set(),pos=0,shape_list=['Shini','Middy'],T=NS(part_list=[]),
                    prints={},choice={},setting=[],edits=[],auto=[],part_names={},exports=[],file_path=None,
                    exam={(s,0):([a,b],1) for s in ['Shini','Middy']})
            with patch.object(mod.Project,'__init__',init), patch.object(mod,'_same_variants',return_value={}), patch.object(mod.Project,'convert_all'):
                p=mod.Project()
                p.set_dismissed('Shini',a)
                q=mod.Project.open_project(p.file_path)
                self.assertEqual(q.check('Shini')[0],[b])
                self.assertEqual(q.known('Middy'),[a,b])
                self.assertEqual(mod.Project().known('Shini'),[a,b])
                q.set_dismissed('Shini')
                self.assertEqual(mod.Project.open_project(p.file_path).known('Shini'),[a,b])
