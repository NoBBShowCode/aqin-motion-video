"""Real PCM, frozen project runners and music-independent action-tail checks."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

import numpy as np

from aqin2.core.music_policy import selection, sha, RETIRED
from aqin2.core.audiolib import SR


def tone(path, seconds=6, hz=220):
    # Test signal, never offered as the user's replacement soundtrack.
    t = np.arange(round(seconds * 48000)) / 48000
    raw = np.column_stack((np.sin(t * hz * 2 * np.pi), np.cos(t * hz * 2 * np.pi))) * 4000
    with wave.open(str(path), 'wb') as out:
        out.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
        out.writeframes(raw.astype('<i2').tobytes())


def samples(path):
    with wave.open(str(path), 'rb') as src:
        return np.frombuffer(src.readframes(src.getnframes()), '<i2').reshape(-1, 2)


class MusicTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='adu-music-tests-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.track = self.root / 'replacement.wav'
        tone(self.track)

    def test_retired_identity_all_durations_and_missing_selection_fail(self):
        for config in [dict(mode='synth'), dict(mode='source-synth'),
                       dict(mode='track', id=RETIRED, path=str(self.track), offset=0)]:
            with self.subTest(config=config), self.assertRaisesRegex(ValueError, 'retired'):
                selection(config, self.root, 4)
        config, missing = selection(None, self.root, pending=True)
        self.assertEqual(config['mode'], 'track')
        self.assertEqual(len(missing), 2)
        with self.assertRaisesRegex(ValueError, 'music.path'):
            selection(None, self.root)

    def test_track_offset_duration_and_pinned_bytes(self):
        config = dict(mode='track', path='replacement.wav', offset=1)
        binding, _ = selection(config, self.root, 4)
        self.assertEqual(binding['sha256'], sha(self.track))
        with self.assertRaisesRegex(ValueError, 'shorter'):
            selection(dict(config, offset=3), self.root, 4)
        for offset in [-1, True, float('nan'), float('inf')]:
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, 'offset'):
                selection(dict(config, offset=offset), self.root)
        tone(self.track, hz=440)
        with self.assertRaisesRegex(ValueError, 'bytes changed'):
            selection(binding, self.root)
