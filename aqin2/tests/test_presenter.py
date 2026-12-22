"""Check native presenter identity and all catalog talk declarations."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from aqin2.catalog import Catalog, family
from aqin2.core import inputs
from aqin2.packages import MotionLibrary
from aqin2.storage import Timeline, Workspace
from aqin2.tests.fixture import build


class NativePresenter(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = Workspace(self.tmp.name)
        self.catalog = Catalog(MotionLibrary(self.ws))
        self.p, _ = build(self)

    def test_requires_real_video(self):
        with self.assertRaisesRegex(ValueError, "video"):
            inputs.presenter(self.p)

    def test_all_presenters_and_catalog_binding(self):
        clip = Path(self.tmp.name) / "talk.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=64x64:rate=60",
                        "-f", "lavfi", "-i", "anullsrc=r=48000", "-t", "20", "-c:v", "libx264",
                        "-preset", "ultrafast", "-c:a", "aac", str(clip)], check=True)
        item = self.p.ingest(clip, source=True)
        state = self.p.snapshot()
        state["assets"]["voice"] = item
        state["editMap"] = Timeline.create(item, 1200).data
        state["canvas"]["durationFrames"] = state["scenes"][-1]["endFrame"] = 1200
        self.p.draft(state, base=state["revisionId"])
        rev = self.p.accept()
        count = 0
        for u in self.catalog.search():
            key, sid = u["unitId"].split(":")
            for layout, variant in u["variants"].items():
                src = family(key, variant["selection"])["model"]["units"][sid]["bindings"]
                slots = [s for s in src["slots"] if s["type"] == "talk"]
                if not slots:
                    continue
                count += 1
                values, _ = inputs.slot_bindings(dict(id=sid, slots=slots), {}, self.ws.root, self.p.path)
                for val in values.values():
                    self.assertEqual((rev, item["sha256"]), (val["revisionId"], val["sha256"]))
                if u["unitId"] == "01-B:claim-into-container":
                    pick = self.catalog.select(u["unitId"], 3, variant["sourceFrames"], layout=layout)
                    cues = {q["id"]: dict(frame=round((q["at"]-src["source"]["start"])*60))
                            for q in src["cues"]}
                    args = dict(inputs=src["inputExample"], cues=cues, directory=self.ws.root, project=self.p)
                    self.assertEqual(self.catalog.bind(pick, **args)["slots"]["presenter"]["assetId"], "voice")
                    with self.assertRaisesRegex(ValueError, "exceeds"):
                        self.catalog.bind(pick, **args, start=1199)
        self.assertEqual(count, 75)
        self.assertFalse((self.p.path/"talkmap.js").exists())
        (self.p.path/item["path"]).write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "asset identity"):
            inputs.presenter(self.p)
