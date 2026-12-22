"""Exercise the shipped polish CLI from outside the repository, using a fresh local workspace."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

from aqin2.autocut import as_srt
from aqin2.storage import Project, read


ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT/".agents/skills/aqin-motion-polish/scripts/polish.py"


def invoke(cwd, *args, error=None):
    env = dict(os.environ, PYTHONUTF8="1", AQIN2_REPO=str(ROOT))
    result = subprocess.run([sys.executable, "-B", str(TOOL), *map(str, args)], cwd=cwd, env=env,
                            capture_output=True, text=True, encoding="utf8", timeout=240)
    payload = json.loads(result.stdout)
    if result.returncode != (0 if error is None else 2) or payload["ok"] != (error is None):
        raise AssertionError((result.returncode, payload, result.stderr[-500:]))
    if error is not None:
        if error not in payload["error"]:
            raise AssertionError(payload["error"])
        return
    return payload["result"]


class Skill(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix="本期 skill ")
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        cls.voice = cls.folder/"口播.mp4"
        cls.srt = cls.folder/"口播.srt"
        cls.srt.write_text(as_srt([dict(startFrame=0, endFrame=90, text="重点是信任"),
                                   dict(startFrame=90, endFrame=180, text="复购才能留人")]), encoding="utf8")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:s=108x192:r=60",
                        "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000",
                        "-t", "3", "-c:v", "libx264", "-threads", "1", "-c:a", "alac",
                        str(cls.voice)], check=True)

    def setUp(self):
        self.ws = self.folder/self._testMethodName
        self.ws.mkdir()
        self.segment = dict(unitId="06-A:basic-keyword", frames=180,
                            params=dict(u5p1="用户关系", u5p2="信任", u5p3="复购才能留人", accent="#1144CC"),
                            cueFrames={"basic-keyword.keyword":10, "basic-keyword.explanation":33})
        self.brief = dict(layout="portrait", segments=[self.segment])

    def save(self, name, data):
        path = self.ws/name
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
        return path

    def cli(self, *args, **kw):
        return invoke(self.ws, *args, **kw)

    def create(self, *args, **kw):
        return self.cli("create", "--workspace", self.ws, "--video", self.voice, "--keep-mix",
                        "--no-signature", *args, **kw)

    def test_discovery_and_independent(self):
        caps = self.cli("capabilities")
        self.assertEqual(caps["interface"], "2.1")
        self.assertIn("propose", caps["available"])
        self.assertEqual(self.cli("capabilities", "--engine", "standalone")["available"], [])
        self.cli("capabilities", "--repo", self.ws, error="指定目录")
        plan = self.ws/"plan.json"
        self.cli("plan", "--srt", self.srt, "--video", self.voice, "--out", plan)
        self.assertEqual(self.cli("check", "--plan", plan)["shots"], 2)
        self.cli("listen", "--engine", "standalone", "--project", self.ws, "--out", "a", error="需要制作引擎")

    def test_automatic_crew_and_advisory(self):
        plan = self.ws/"original.json"
        self.cli("plan", "--srt", self.srt, "--video", self.voice, "--out", plan)
        result = self.create("--plan", plan, "--ofl-font", self.ws/"missing.ttf")
        self.assertTrue(result["font"]["substituted"])
        self.assertEqual(result["workflow"], "crew")
        self.assertFalse(result["gate"]["stale"])
        self.assertEqual(result["revision"], "rev-0002")
        self.assertEqual(result["humanReview"], "pending")
        self.assertEqual(result["removed"], [])
        self.assertEqual(result["music"], "embedded-in-source-mix")
        self.assertTrue(read(Path(result["selection"]))["route"]["alternatives"][0])
        self.assertNotIn("route", Project(result["project"]).snapshot()["artDirection"])

    def test_insufficient_bindings_and_negation(self):
        def route():
            return self.cli("route", "--workspace", self.ws, "--brief", self.save("brief.json", self.brief))
        del self.segment["params"]
        del self.segment["cueFrames"]
        selection = route()
        self.assertEqual(selection["status"], "needs-binding")
        self.assertIn("u5p2", selection["requirements"][0]["missingCopy"])
        self.assertEqual(len(selection["requirements"][0]["missingCues"]), 2)
        self.create("--brief", self.ws/"brief.json", "--srt", self.srt, error="复核选型")
        self.assertFalse(list((self.ws/"projects").iterdir()))
        self.brief["segments"] = [dict(frames=180, text="如果重点是信任")]
        self.assertEqual(route()["status"], "blocked")
        self.brief["segments"] = [dict(frames=928, counts=3, unitId="01-B:claim-into-container"),
                                  dict(frames=180, unitId="06-A:basic-keyword")]
        mixed = route()["route"]
        self.assertIsNone(mixed["single"])
        self.assertEqual(len(mixed["mixed"]["items"]), 2)

    def test_template_and_data_only_plan(self):
        plan = self.ws/"original.json"
        self.cli("plan", "--srt", self.srt, "--video", self.voice, "--out", plan)
        data = read(plan)
        data["production"] = self.brief
        del self.segment["cueFrames"]["basic-keyword.keyword"]
        data["shots"][0].update(actionFrame=10, cueId="basic-keyword.keyword")
        result = self.create("--plan", self.save("bound.json", data))
        self.assertEqual(result["workflow"], "native")
        self.assertFalse(result["preflight"]["blocked"])
        project = Project(result["project"])
        state = project.snapshot()
        self.assertEqual(state["scenes"][0]["cuePins"][0]["target"], 10)
        self.assertIn("directionNote", state["scenes"][0])
        self.assertFalse(state["outputSignature"]["enabled"])
        path = self.ws/"template.json"
        self.cli("extract", "--project", project.path, "--shot", 1, "--out", path)
        self.assertNotIn("用户关系", path.read_text(encoding="utf8"))
        self.segment["cueFrames"]["basic-keyword.keyword"] = 10
        self.segment["params"]["u5p1"] = "新一期"
        second = self.create("--srt", self.srt, "--template", path, "--brief", self.save("new.json", self.brief))
        self.assertNotEqual(result["project"], second["project"])
        self.assertEqual(Project(second["project"]).snapshot()["scenes"][0]["nodes"][0]["props"]["u5p1"], "新一期")
        self.segment["evidence"] = {"anything":dict(files=[str(self.voice)])}
        self.create("--srt", self.srt, "--brief", self.save("invalid.json", self.brief), error="--asset")
        self.create("--plan", plan, "--exact-font-sha256", "abc", error="--ofl-font")

    def test_count_uses_authored_variant(self):
        seg = dict(unitId="07-A:house-4", counts=2, frames=180,
                   params=dict(brand="本期", headline="信任", subhead="经营", category="消费",
                               position="服务", pillars="双支柱"))
        self.brief["segments"] = [seg]
        path = self.save("brief.json", self.brief)
        chosen = self.cli("route", "--workspace", self.ws, "--brief", path)
        self.assertEqual(chosen["requirements"][0]["unitId"], "07-A:house-2")
        result = self.create("--srt", self.srt, "--brief", path)
        self.assertEqual(Project(result["project"]).snapshot()["designRefs"][0]["unitId"], "07-A:house-2")
        self.brief["segments"] = [dict(unitId="07-B:sku", counts=3, frames=180,
                                       params=dict(heading="本期", items="甲、乙"))]
        self.create("--srt", self.srt, "--brief", self.save("sku.json", self.brief), error="条目数")

        self.brief["segments"][0]["counts"] = 2
        sku = self.create("--srt", self.srt, "--brief", self.save("two.json", self.brief))
        self.assertEqual(sku["rhythm"]["subtitles"], 2)
        self.assertEqual(Project(sku["project"]).snapshot()["designRefs"][0]["unitId"], "07-B:sku")

    def test_confirmed_repair_keeps_source_beats(self):
        src, srt, plan = self.ws/"source.mov", self.ws/"lines.srt", self.ws/"plan.json"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=128x192:r=60:d=1.2",
                        "-f", "lavfi", "-i", "color=lime:s=128x192:r=60:d=2.8",
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=1.2",
                        "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000:duration=2.8",
                        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v];[2:a][3:a]concat=n=2:v=0:a=1[a]",
                        "-map", "[v]", "-map", "[a]", "-threads", "1", "-c:v", "libx264",
                        "-c:a", "pcm_s16le", str(src)], check=True)
        srt.write_text(as_srt([dict(startFrame=72, endFrame=215, text="咖啡店收到订单")]), encoding="utf8")
        self.cli("plan", "--srt", srt, "--video", src, "--out", plan)
        windows = self.save("confirmed.json", dict(windows=[dict(start=0, end=1.2,
                            confirmedNoMeaningfulContent=True, reason="测试空白片头")]))
        result = self.cli("create", "--workspace", self.ws, "--video", src, "--plan", plan,
                          "--repair-basic", windows, "--no-music")
        self.assertEqual(result["frames"], 180)
        state = Project(result["project"]).snapshot()
        self.assertEqual(state["contentEvidence"]["units"][0]["startFrame"], 12)
        cues = state["scenes"][0]["anchors"]
        self.assertGreater(len(cues), 1)
        for anchor in cues:
            self.assertEqual(anchor["sourceFrame"], anchor["frame"]+60)

    def test_named_evidence_and_mixed_production(self):
        from PIL import Image
        asset = self.ws/"头像.png"
        Image.new("RGB", (96, 96), "gold").save(asset)
        src, srt = self.ws/"mixed.mp4", self.ws/"mixed.srt"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=green:s=108x192:r=60",
                        "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000",
                        "-t", "9", "-c:v", "libx264", "-threads", "1", "-c:a", "alac",
                        str(src)], check=True)
        srt.write_text(as_srt([dict(startFrame=0, endFrame=180, text="复购才能留人"),
                               dict(startFrame=180, endFrame=540, text="这是制作方法")]), encoding="utf8")
        self.brief["segments"].append(dict(unitId="03-A:s09", frames=360,
            params={k:"甲" for k in ("u9p3","u9p8","u9p9","u9p11")},
            evidence={"s09.presenter":dict(files=["头像"], entityId="本期")},
            cueFrames={"s09.production":dict(line=1), "s09.prompt":86}))
        result = self.cli("create", "--workspace", self.ws, "--video", src, "--srt", srt,
                          "--brief", self.save("mix.json", self.brief), "--asset", f"头像={asset}", "--no-music")
        self.assertFalse(result["preflight"]["blocked"])
        a, b = Project(result["project"]).snapshot()["scenes"]
        self.assertEqual(a["endFrame"], b["startFrame"])
        self.assertEqual(b["cuePins"][0]["target"], 0)
        self.assertTrue(any(x.get("entityId") == "本期" for x in b["nodes"][0]["motionBindings"]))

    def test_preview_master_and_revision_guards(self):
        result = self.create("--srt", self.srt, "--brief", self.save("brief.json", self.brief))
        p = Project(result["project"])
        preview = self.cli("preview", "--project", p.path, "--shot", 1, "--out", "first.jpg")
        mix = self.cli("listen", "--project", p.path, "--out", "试听.wav")
        self.assertEqual(preview["mix"]["sha256"], mix["sha256"])
        self.assertEqual(mix["samples"], 180*800)
        self.assertEqual(self.cli("rereview", "--project", p.path)["revision"], result["revision"])
        self.segment["params"]["accent"] = "#EE4411"
        path = self.save("segment.json", self.segment)
        for mode, flags in [("rematch", ("--segment", path)), ("upgrade", ("--upgrade",))]:
            old = p.snapshot()
            proposal = self.cli("propose", "--project", p.path, "--shot", 1, *flags, "--out", mode)
            self.assertTrue((self.ws/mode/"before.png").is_file())
            self.assertEqual(old, p.snapshot())
            apply = ("apply", "--project", p.path, "--saved", proposal["proposal"], *flags)
            if mode == "rematch":
                self.save("segment.json", dict(self.segment, params=dict(self.segment["params"], accent="#332211")))
                self.cli(*apply, error="proposal-changed")
                self.assertEqual(old, p.snapshot())
                self.save("segment.json", self.segment)
            rev = self.cli(*apply)
            self.assertNotEqual(rev["revision"], old["revisionId"])
            self.assertEqual(p.snapshot()["editMap"], old["editMap"])
            self.cli(*apply, error="stale-proposal")
        p.draft(p.snapshot(), base=p.info["headRevision"], name="another")
        self.cli("export", "--project", p.path, error="草稿")
