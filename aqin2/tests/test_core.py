import copy
import json
import subprocess
from pathlib import Path
import tempfile
import unittest

from aqin2.legacy import ROOT, evidence
from aqin2.storage import Timeline, Workspace


class Core(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ws = Workspace(self.root / "工作 区")
        self.project = self.ws.create("本期 & 1")
        src = self.root / "口播.wav"
        src.write_bytes(b"original")
        self.asset = self.project.ingest(src, source=True)
        self.timeline = Timeline.create(self.asset, 1200, [(0, 120)], mode="basic")
        ev = evidence.from_text("客服库存", [{"start": 0, "end": 2}, {"start": 2, "end": 4}])
        self.refs = [x["id"] for x in ev["units"]]
        cue = dict(clock="narration-source", frame=1080)
        self.state = dict(canvas=dict(width=360, height=640, fps=60, durationFrames=1080),
                          editMap=self.timeline.data, repairMode="basic", contentEvidence=ev,
                          scenes=[dict(sceneId="s1", startFrame=0, endFrame=1080, ownershipRefs=self.refs,
                                       supportingRefs={"title.text": self.refs}, subtitle="原字幕",
                                       anchors=[dict(cue, id=k) for k in ("face", "subtitle", "action")] +
                                       [dict(clock="asset-source", trimStartFrame=2520, appearance=cue)])],
                          audioPlan={"soundEvents": [dict(anchor=cue, duration=45, preserveTailAcrossCut=True)]})

    def test_workspace(self):
        other = self.ws.create("本期 & 1")
        self.assertNotEqual(other.path, self.project.path)
        for x in ("assets", "source", "timeline", "scenes", "exports", "drafts", "audio", "revisions"):
            self.assertTrue((other.path / x).is_dir())
        old = self.root / "legacy"
        old.mkdir()
        (old / "index.html").write_bytes(b"unchanged")
        entry = self.ws.register_legacy(old)
        self.assertEqual(entry, self.ws.register_legacy(old))
        with self.assertRaises(PermissionError):
            self.ws.open(entry["projectId"])
        self.assertEqual([p.read_bytes() for p in old.iterdir()], [b"unchanged"])

    def test_clocks_and_revision(self):
        p = self.project
        p.draft(self.state, base=None)
        self.assertEqual(p.accept(), "rev-0001")
        snap = p.snapshot()
        anchors = snap["scenes"][0]["anchors"]
        self.assertEqual([a["frame"] for a in anchors[:3]], [960]*3)
        self.assertEqual(anchors[3]["appearance"]["frame"], 960)
        self.assertEqual(anchors[3]["trimStartFrame"], 2520)
        self.assertEqual(snap["audioPlan"]["soundEvents"][0]["outputFrame"], 960)
        self.assertEqual(self.timeline.convert(960, inverse=True), 1080)
        self.assertEqual(snap["editMap"]["kept"][0]["sourceStartSample"], 96000)
        p.draft(snap, base="rev-0001", name="ai")
        changed = copy.deepcopy(snap)
        changed["scenes"][0]["subtitle"] = "改字"
        p.draft(changed, base="rev-0001")
        self.assertEqual(p.accept(), "rev-0002")
        with self.assertRaisesRegex(ValueError, "stale-draft"):
            p.accept("ai")
        reopened = Workspace(self.ws.root).open(p.info["projectId"])
        self.assertEqual(reopened.snapshot("rev-0001"), snap)
        self.assertEqual(reopened.snapshot()["scenes"][0]["subtitle"], "改字")
        self.assertEqual(reopened.snapshot()["editMap"], snap["editMap"])
        self.assertEqual(reopened.snapshot()["audioPlan"], snap["audioPlan"])
        self.assertEqual((p.path / self.asset["path"]).read_bytes(), b"original")
        path = p.path / "revisions/rev-0001.json"
        path.write_text('{"changed":true}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "untrusted-external-mutation"):
            reopened.snapshot("rev-0001")

    def test_reject_omission_reorder_repetition_and_unknown_support(self):
        for refs in (self.refs[:1], self.refs[::-1], self.refs*2):
            state = copy.deepcopy(self.state)
            state["scenes"][0]["ownershipRefs"] = refs
            with self.assertRaisesRegex(ValueError, "ownership"):
                self.project.draft(state, base=None)
        self.state["scenes"][0]["supportingRefs"] = {"heading": ["fake"]}
        with self.assertRaisesRegex(ValueError, "unknown supporting"):
            self.project.draft(self.state, base=None)
        self.assertFalse(list((self.project.path / "drafts").iterdir()))

    def test_map_boundaries_and_default_off(self):
        with self.assertRaises(ValueError):
            Timeline.create(self.asset, 200, [(0, 1)])
        t = Timeline.create(self.asset, 200, [(4, 9)], mode="basic")
        self.assertEqual(t.convert(9), 4)
        self.assertEqual(t.convert(4, inverse=True), 9)
        with self.assertRaises(ValueError):
            t.convert(8)
        with self.assertRaises(ValueError):
            t.locate(dict(clock="edited-narration", frame=5, mapFingerprint="stale"))
        with self.assertRaises(ValueError):
            t.locate(dict(frame=5, clock="fake"))

    def test_browser_reads_only_bound_media_in_confirmed_revision(self):
        # Synthetic frames exercise actual decode and post-cut media seeking.
        src = self.root / "演示 & 口播.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=128x96:rate=60:duration=3", "-c:v", "libx264", "-pix_fmt",
                        "yuv420p", "-movflags", "+faststart", str(src)], check=True, encoding="utf-8")
        media = self.project.ingest(src, source=True)
        scene = json.loads(subprocess.check_output([
            "node", "--input-type=module", "-e",
            "import {dispatch} from './aqin2/dispatch.mjs'; console.log(JSON.stringify("
            "dispatch({duration:60,presenter:'raw',evidence:'screen'})))"
        ], cwd=ROOT, encoding="utf-8"))
        scene["ownershipRefs"] = self.refs
        next(n for n in scene["nodes"] if n["type"] == "media-frame")["trimStartFrame"] = 50
        edit = Timeline.create(media, 180, [(0,120)], mode="basic")
        self.state.update(scenes=[scene], editMap=edit.data, assets={"raw":media, "screen":media},
                          audioPlan={}, canvas=dict(fps=60, durationFrames=60, width=360, height=640))
        self.project.draft(self.state, base=None)
        result = self.project.audit(self.project.accept())
        self.assertTrue(result["ok"], result["issues"][:2])
        self.assertEqual(result["geometryFrames"], 60)
        self.assertNotIn("示意", result["labels"])
        self.assertNotIn("真人待补", result["labels"])
