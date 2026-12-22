import json
import hashlib
import math
import os
from pathlib import Path
import sys
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave

from aqin2.core.mix_recipe import SCHEMA, effective_voice, effective_volume, graph, initial_settings


class MixRecipeTests(unittest.TestCase):
    def test_chosen_gain_survives_without_author_command_history(self):
        with tempfile.TemporaryDirectory() as temporary:
            p = Path(temporary)
            settings = initial_settings({'mix': {'musicVolume': .42}})
            (p / 'mix_recipe.json').write_text(json.dumps(settings))
            self.assertEqual(effective_volume(p), .42)
            self.assertEqual(effective_volume(p, '0.38'), .38)
            self.assertEqual(effective_voice(p), 'file')

    def test_previous_graph_is_reused_only_for_same_duration_and_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            p = Path(temporary)
            (p / 'mix_recipe.json').write_text(json.dumps({'schema': SCHEMA, 'musicVolume': .42,
                'durationSeconds': 17.05, 'voiceMode': 'file', 'filterComplex': 'original graph'}))
            self.assertEqual(graph(p, 'new graph', 17.05, .42, 'file'), 'original graph')
            self.assertEqual(graph(p, 'new graph', 18, .42, 'file'), 'new graph')
            self.assertEqual(graph(p, 'new graph', 17.05, .42, 'file', explicit=True), 'new graph')

    def test_invalid_values_and_schema_refuse(self):
        for value in [-.1, float('nan'), float('inf'), True, 'loud']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                initial_settings({'mix': {'musicVolume': value}})
        with self.assertRaises(ValueError): initial_settings({'mix': {'volume': .42}})
        with tempfile.TemporaryDirectory() as temporary:
            p = Path(temporary)
            (p / 'mix_recipe.json').write_text('{"schema":"unknown"}')
            with self.assertRaises(ValueError): effective_volume(p)
