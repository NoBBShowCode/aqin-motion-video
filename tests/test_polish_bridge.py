"""Smoke tests for the portable skill. No Aqin installation needed for director commands."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/".agents"/"skills"/"aqin-motion-polish"


class SkillBridge(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.copy=shutil.copytree(SKILL,self.root/"中文 目录"/SKILL.name,
                                  ignore=shutil.ignore_patterns("__pycache__"))
        self.env={k:v for k,v in os.environ.items() if k!="AQIN2_REPO"}
        (self.root/"take.srt").write_text(
            "1\n00:00:00,000 --> 00:00:00,500\n拆开表壳</script>\n\n"
            "2\n00:00:00,500 --> 00:00:00,900\n但是成本增加10%\n",encoding="utf8")

    def cli(self,*args,ok=True):
        proc=subprocess.run([sys.executable,"-I","-S","-B",str(self.copy/"scripts"/"polish.py"),*args],
            cwd=self.root,env=self.env,encoding="utf8",capture_output=True)
        self.assertEqual(proc.returncode,0 if ok else 2,proc.stderr+proc.stdout)
        result=json.loads(proc.stdout)
        self.assertEqual(result["protocol"],"motion-engine/1")
        self.assertIs(result["ok"],ok)
        return result["result" if ok else "error"]

    def plan(self,*extra):
        self.cli("plan","--srt","take.srt","--fps","30","--out","p.json","--subject","甲",*extra)
        return json.loads((self.root/"p.json").read_text("utf8"))

    def test_no_adapter(self):
        (self.copy/"scripts"/"adapters").rename(self.copy/"disabled")
        self.assertEqual(self.cli("capabilities")["engine"],"standalone")
        rows=self.plan()["shots"]
        self.assertEqual([r["startFrame"] for r in rows],[0,15])
        self.assertEqual(rows[1]["intent"],"转折")
        risks=self.cli("check","--plan","p.json")["pacing"]["shortCaptions"]
        # The literal markup on the first cue is visible text. The second is under 0.45 s.
        self.assertEqual([r["frames"] for r in risks],[15,12])
        self.cli("create","--video","missing.mp4","--workspace","unused",ok=False)
        self.assertFalse((self.root/"unused").exists())

    def test_explicit_engine(self):
        self.assertEqual(self.cli("capabilities")["available"],[])
        self.cli("capabilities","--repo",str(self.root),ok=False)
        self.env["AQIN2_REPO"]=str(self.root)
        self.assertEqual(self.cli("capabilities","--engine","standalone")["engine"],"standalone")
        found=self.cli("capabilities","--repo",str(ROOT),"--engine","aqin2")
        self.assertEqual(set(found["available"]),{"create","status","preview","rereview","export","review"})

    def test_plan_invariants_and_exclusive_write(self):
        data=self.plan()
        original=(self.root/"p.json").read_bytes()
        self.cli("plan","--srt","take.srt","--out","p.json",ok=False)
        self.assertEqual(original,(self.root/"p.json").read_bytes())
        second=data["shots"][1]
        for key,value in [("id",data["shots"][0]["id"]),("startFrame",14),
                          ("actionFrame",27),("space",""),("sound",False)]:
            data["shots"][1]=dict(second,**{key:value})
            (self.root/"bad.json").write_text(json.dumps(data),encoding="utf8")
            self.cli("check","--plan","bad.json",ok=False)

    def test_subject_and_length(self):
        clip=dict(id="one",tags=["表壳"],source="asset.mp4",checked=True,kind="video",
                  inFrame=20,outFrame=35)
        library=dict(entity="甲",fps=30,clips=[clip,dict(clip,id="short",outFrame=34),
                                           dict(clip,id="unknown",checked=False)])
        (self.root/"lib.json").write_text(json.dumps(library),encoding="utf8")
        rows=self.plan("--library","lib.json")["shots"]
        self.assertEqual([c["id"] for c in rows[0]["candidates"]],["one"])
        library["entity"]="乙"
        (self.root/"lib.json").write_text(json.dumps(library),encoding="utf8")
        self.cli("shortlist","--plan","p.json","--library","lib.json","--entity","乙",
                 "--out","bad.json",ok=False)

    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg required for footage test")
    def test_watch_original_only(self):
        video=self.root/"source.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=black:s=96x96:r=24:d=1",
                        "-c:v","mpeg4",str(video)],check=True)
        self.plan("--video",str(video))
        args=["watch","--plan","p.json","--video",str(video),"--out","a.json","--watch","w.html"]
        report=self.cli(*args)
        self.assertEqual(report["framesChecked"],30)
        self.assertEqual(report["alerts"],1)
        self.assertEqual(report["humanReview"],"pending")
        self.assertIn(r"\u003c/script>",(self.root/"w.html").read_text("utf8"))
        video.write_bytes(b"different footage")
        self.assertIn("原片",self.cli(*args[:5],"--out","b.json","--watch","z.html",ok=False))
        self.assertFalse((self.root/"z.html").exists())


if __name__=="__main__":
    unittest.main()
