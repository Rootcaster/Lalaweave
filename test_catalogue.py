import unittest
from pathlib import Path
from unittest.mock import patch
from lalaweave import bodies


class PartialCatalogue(unittest.TestCase):
    def setUp(self):
        self.cat = bodies.Catalogue()
        self.cat.f = [Path('top_Bibo+_test.npz')]

    def test_unused_hands_use_game_mesh_only_in_memory(self):
        mesh = {'P': object()}
        with patch.object(bodies.sqpack, 'ROOT', 'game/'), \
             patch.object(bodies.sqpack, 'read', return_value=b'model') as read, \
             patch.object(bodies, 'read_skin', return_value=mesh):
            ref, score = self.cat.choose('glv', unused=True)
            self.assertIsNone(score)
            self.assertIs(self.cat.read_data(ref), mesh)
            self.assertNotIn(ref, self.cat.f)
            self.assertEqual(ref, self.cat.choose('glv', unused=True)[0])
            read.assert_called_once_with('chara/equipment/e0000/model/c0201e0000_glv.mdl')

    def test_missing_required_reference(self):
        with patch.object(self.cat, '_game_reference') as game:
            for skin in (None, {'P': []}):
                with self.assertRaisesRegex(ValueError, 'sho'):
                    self.cat.choose('sho', skin)
            self.cat.f = []
            with self.assertRaisesRegex(ValueError, 'top'):
                self.cat.choose('top', unused=True)
            game.assert_not_called()

    def test_missing_game_data(self):
        with patch.object(bodies.sqpack, 'ROOT', 'game/'), \
             patch.object(bodies.sqpack, 'read', side_effect=OSError):
            with self.assertRaisesRegex(ValueError, 'dwn'):
                self.cat.choose('dwn', unused=True)

    def test_existing_reference_has_priority(self):
        with patch.object(self.cat, 'title', return_value='Medium'), \
             patch.object(self.cat, '_game_reference') as game:
            self.assertEqual(self.cat.choose('top', unused=True), (self.cat.f[0], None))
            game.assert_not_called()
