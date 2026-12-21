"""Director handoffs, bounded review, real revision/export integration."""
from copy import deepcopy
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from aqin2.autocut import as_srt, new_episode
from aqin2.delivery import submit_export
from aqin2.host import Desktop
from aqin2.jobs import JobCenter
from aqin2.polish import crew, quality, screening
from aqin2.polish.vision import Vision
from aqin2.storage import Workspace, canonical, read


def fixture(root):
    video, srt, image = root/"test.mp4", root/"test.srt", root/"coffee.png"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=180x320:r=30",
        "-f","lavfi","-i","sine=frequency=360:sample_rate=48000","-t","2",
        "-c:v","libx264","-pix_fmt","yuv420p","-colorspace","bt709","-color_trc","bt709",
        "-color_primaries","bt709","-color_range","tv","-c:a","aac",str(video)],check=True)
    subprocess.run(["ffmpeg","-v","error","-i",str(video),"-frames:v","1",str(image)],check=True)
    srt.write_text(as_srt([dict(startFrame=0,endFrame=110,text="咖啡店收到订单")]),encoding="utf8")
    return dict(voice=video,srt=srt,cutaway0=image)


OK = dict(frame=70,faces=[],issues=[])
WARN = dict(OK,issues=["字幕区反差偏低"])


class CrewTest(unittest.TestCase):
    def test_parallel_and_join(self):
        barrier = Barrier(3,timeout=4)
        def worker(fn):
            def execute(*args):
                barrier.wait()
                return fn(*args)
            return execute
        shots = [dict(kind="presenter",first=i,last=i+1,startFrame=120*i,endFrame=120*(i+1))
                 for i in range(2)]
        lines = [dict(text="作品"),dict(text="今天来讲一个很长很长很长很长很长很长的故事")]
        index = SimpleNamespace(review=lambda *args:[])
        with patch.multiple(crew, **{"_"+k:worker(getattr(crew,"_"+k)) for k in crew.PARALLEL}):
            crew.compose(index,shots,"portrait",lines)
        self.assertGreater(shots[0]["captionDesign"][0]["fontSize"],shots[1]["captionDesign"][0]["fontSize"])
        before = deepcopy(shots)
        with patch.object(crew,"_motion",side_effect=RuntimeError("motion failed")):
            with self.assertRaisesRegex(RuntimeError,"motion failed"):
                crew.compose(index,shots,"portrait",lines)
        self.assertEqual(before,shots)

    def test_targets_and_legacy(self):
        for value in [0,101,True,"85",85.1]:
            with self.assertRaises(ValueError):
                quality.target(value)
        quality.assert_ready(None,dict(artDirection={"director":{"polish":{}}}))


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name)
        cls.workspace = root/"workspace"
        cls.p = Workspace(cls.workspace).create("七角色")
        options = dict(cinema=True,noMusic=True,qualityTarget=100,subject="青谷咖啡",
                  footage={"cutaway0":dict(label="咖啡",role="product")})
        with patch.object(Vision,"__init__",return_value=None),patch.object(Vision,"scan",return_value=[]):
            state = new_episode(cls.p, options, fixture(root))
        cls.p.draft(state,base=None)
        cls.rid = cls.p.accept()

    def original(self):
        return self.p.snapshot(self.rid)

    def test_deliver_and_verify(self):
        state = self.original()
        docs = quality.load_pack(self.p,state)
        self.assertEqual(set(docs),set(crew.ROLES))
        self.assertEqual(docs["director"][0]["sceneId"],docs["edit"]["scenes"][0]["sceneId"])
        self.assertEqual(docs["writer"]["lines"][0]["text"],"咖啡店收到订单")
        self.assertEqual(docs["director"][0]["functions"],["开场"])
        self.assertTrue(docs["footage"]["shots"][0]["bindings"])
        self.assertIn("captionContrast",docs["review"]["samples"][0]["before"])
        self.assertFalse(quality.status(self.p,state)["stale"])
        if docs["review"]["status"] != "passed":
            self.fail(str(docs["review"]["issues"]))
        with JobCenter(self.p) as jobs:
            result = jobs.wait(submit_export(jobs,self.rid),timeout=180)
        self.assertEqual(result["status"],"completed",result.get("error"))
        receipt = read(Path(result["completed"]["deliver"]["receipt"]))
        self.assertEqual(receipt["verification"]["status"],"verified")
        self.assertEqual(receipt["verification"]["frames"],120)

    def test_retry_keeps_only_improvements(self):
        for retry, accepted in [(OK,True),(WARN,False),(dict(OK,issues=["面部贴边"]),False)]:
            state = self.original()
            quality.component(state["scenes"][0])["props"]["scrim"] = 0
            with patch.object(screening,"thumbnail",side_effect=[WARN.copy(),retry.copy()]):
                report = quality.run(self.p,state)
            self.assertEqual(report["attempts"][0]["accepted"],accepted)
            self.assertEqual(report["rounds"][0]["assignments"]["design"][0]["code"],"contrast")
            self.assertEqual(quality.component(state["scenes"][0])["props"]["scrim"],56 if accepted else 0)
            self.assertEqual(report["status"],"passed" if accepted else "blocked")
            if accepted:
                self.assertEqual([r["score"] for r in report["rounds"]],[94,100])
            else:
                with self.assertRaisesRegex(ValueError,"未达标"):
                    submit_export(SimpleNamespace(project=SimpleNamespace(path=self.p.path,snapshot=lambda rid:state)))

    def test_locks_loss_of_face_and_hard_gate(self):
        state = self.original()
        sid = state["scenes"][0]["sceneId"]
        state["locks"] = [dict(sceneId=sid)]
        with patch.object(screening,"thumbnail",return_value=WARN.copy()):
            self.assertFalse(quality.run(self.p,state)["attempts"])
        state["locks"] = []
        with patch.object(screening,"thumbnail",side_effect=[dict(WARN,faces=[[0,0,1,1]]),OK.copy()]):
            self.assertFalse(quality.run(self.p,state)["attempts"][0]["accepted"])
        crew.settings(state)["target"] = 1
        with patch.object(screening,"thumbnail",side_effect=RuntimeError("no frame")):
            report = quality.run(self.p,state)
        self.assertGreater(report["score"],1)
        self.assertTrue(quality.status(self.p,state)["blocked"])

    def test_edited_revision_and_desktop(self):
        p = self.p
        state = self.original()
        sc = state["scenes"][0]
        props = quality.component(sc)["props"]
        props["beat"] = 3
        p.draft(state,base=self.rid)
        changed = p.accept()
        desktop = Desktop(self.workspace)
        self.addCleanup(desktop.close)
        d = dict(pid=p.info["projectId"],rid=changed)
        self.assertTrue(desktop.api("open",d)["crewStatus"]["stale"])
        with self.assertRaisesRegex(ValueError,"复审"):
            submit_export(SimpleNamespace(project=p),changed)
        with self.assertRaisesRegex(ValueError,"最新"):
            quality.rereview(p,self.rid)
        result = desktop.api("crewReview",d)
        self.assertFalse(result["crewStatus"]["blocked"])
        d["rid"] = result["state"]["revisionId"]
        self.assertNotEqual(d["rid"],changed)
        docs = desktop.api("crewPack",d)
        self.assertEqual(docs["motion"][0]["anchors"]["dir-land"],16)
        self.assertEqual(docs["design"][0]["components"]["polish"]["beat"],16)
        self.assertTrue(docs["review"]["attempts"][0]["accepted"])
        self.assertEqual(quality.component(p.snapshot(changed)["scenes"][0])["props"]["beat"],3)

    def test_tampered_handoff(self):
        state = self.original()
        with TemporaryDirectory() as folder:
            temp = SimpleNamespace(path=Path(folder))
            with patch.object(screening,"thumbnail",return_value=OK.copy()):
                quality.run(temp,state)
            quality.assert_ready(temp,state)
            path = temp.path/"timeline"/"crew"/crew.settings(state)["pack"]/"edit.json"
            path.write_bytes(canonical({}))
            with self.assertRaisesRegex(ValueError,"复审"):
                quality.assert_ready(temp,state)
            with patch.object(screening,"thumbnail",return_value=OK.copy()):
                quality.run(temp,state)
            quality.assert_ready(temp,state)
            self.assertEqual(path.read_bytes(),canonical({}))
