from pathlib import Path
import subprocess
import tempfile
import unittest

from aqin2.audio import edited_voice, pcm
from aqin2.autocut import new_episode
from aqin2.core import ROOT
from aqin2.intake import subtitle_font
from aqin2.media import extract, font_assets
from aqin2.storage import Workspace, asset_sha, read


def generate(*args):
    subprocess.run(["ffmpeg","-nostdin","-v","error","-filter_threads","1",*args],check=True)


class Intake(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.ws=Workspace(self.root)
        self.p=self.ws.create("intake")

    def test_confirmed_native_repair(self):
        src=self.root/"source.mov"
        srt=self.root/"dialogue.srt"
        srt.write_text("1\n00:00:01,200 --> 00:00:03,500\n出发前检查一下行李\n",encoding="utf8")
        generate("-f","lavfi","-i","color=black:s=128x192:r=60:d=1.2",
                 "-f","lavfi","-i","color=lime:s=128x192:r=60:d=2.8",
                 "-f","lavfi","-i","anullsrc=r=48000:cl=stereo:d=1.2",
                 "-f","lavfi","-i","sine=frequency=330:sample_rate=48000:duration=2.8",
                 "-filter_complex","[0:v][1:v]concat=n=2:v=1:a=0[v];[2:a][3:a]concat=n=2:v=0:a=1[a]",
                 "-map","[v]","-map","[a]","-threads","1","-c:v","libx264","-c:a","pcm_s16le",str(src))
        uploads=dict(voice=src,srt=srt)
        windows=[dict(start=0,end=1.2,confirmedNoMeaningfulContent=True,reason="测试全黑片头")]
        untouched=new_episode(self.ws.create("untouched"),dict(noMusic=True),uploads)
        self.assertEqual(untouched["canvas"]["durationFrames"],240)
        doc=new_episode(self.p,dict(noMusic=True,repairPolicy=dict(mode="basic",windows=windows)),uploads)
        self.p.draft(doc,base=None)
        self.p.accept()
        state=self.p.snapshot()
        self.assertEqual(state["repairMode"],"basic")
        self.assertEqual(state["canvas"]["durationFrames"],180)
        self.assertEqual(state["scenes"][0]["anchors"][0]["sourceFrame"],60)
        self.assertEqual(state["contentEvidence"]["units"][0]["startFrame"],12)
        self.assertEqual(edited_voice(src,state["editMap"]),pcm(src)[60*3200:])
        self.assertFalse(read(self.p.path/"timeline/repair.json")["playbackRateChanged"])
        self.assertFalse((self.p.path/"talkmap.js").exists())

    def test_font_identity_coverage_and_fallback(self):
        doc=dict(scenes=[dict(nodes=[dict(type="subtitle-layer",text="测试")])],assets={},artDirection={})
        cjk=ROOT/"assets/fonts/NotoSansSC.ttf"
        policy=dict(mode="exact",license="OFL",sha256=asset_sha(cjk))
        key=subtitle_font(self.p,doc,policy,cjk)
        self.assertEqual(asset_sha(font_assets(self.p,doc)[key]),policy["sha256"])
        with self.assertRaises(ValueError):
            subtitle_font(self.p,doc,dict(policy,sha256="bad"),cjk)
        for bad in (self.root/"missing.ttf",cjk.with_name("NotoSansMono.ttf")):
            self.assertEqual(subtitle_font(self.p,doc,dict(license="OFL"),bad),"Aqin")
            self.assertTrue(doc["artDirection"]["fontPolicy"]["substituted"])

    def test_long_and_short_media_no_loop(self):
        src=self.root/"evidence.mkv"
        generate("-f","lavfi","-i","testsrc2=size=32x32:rate=1:duration=1200","-c:v","ffv1",
                 "-threads","1",str(src))
        color=dict(filter="format=rgb24")
        rows=list(extract(src,self.root/"tail",71997,72000,color))
        self.assertEqual([x for x,_ in rows],[71997,71998,71999])
        with self.assertRaisesRegex(ValueError,"media-exhausted"):
            list(extract(src,self.root/"beyond",71999,72001,color))
