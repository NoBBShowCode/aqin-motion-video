from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aqin2 import audio, studio
from aqin2.live import LiveCache
from aqin2.storage import sha
from aqin2.tests.fixture import build


class MasterPreview(unittest.TestCase):
    def test_preview_matches_export_mix(self):
        project,_=build(self)
        state=project.snapshot()
        events=studio.validate_timing(state)
        cache=LiveCache(project.path.parent.parent)
        self.addCleanup(cache.close)
        with TemporaryDirectory() as folder:
            report=audio.mix(project,state,events,Path(folder))
            track=cache.master(project,state,events)
            data=cache.resolve(track["file"]).read_bytes()
            self.assertEqual(track["samples"],report["samples"])
            self.assertEqual(sha(data),sha((Path(folder)/"mix.wav").read_bytes()))
            state["audioPlan"]["voice"]["gainDb"]=-5
            revised=cache.master(project,state,events)
            self.assertNotEqual(revised["file"],track["file"])
