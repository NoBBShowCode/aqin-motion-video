"""Owner edits run against disposable projects, including rejected operations."""
from copy import deepcopy
from pathlib import Path
import subprocess
import tempfile
import unittest

from aqin2 import audio, studio, precision
from aqin2.legacy import evidence
from aqin2.storage import Workspace, sha
from aqin2.gateway import Refusal
from aqin2.tests.fixture import build


class Precision(unittest.TestCase):
    def setUp(self):
        self.p,_=build(self)
        self.s=self.p.snapshot()
        self.s['locks']=[]
        self.a,self.b=self.s['scenes']
        self.directory=self.p.path.parent

    def apply(self,kind,source=None,**d):
        cmd=dict(sceneId="s1",nodeId="sub",kind=kind)
        cmd.update(d)
        return precision.apply(self.p,self.s,cmd,source)

    def test_caption_scope_exception_lock_restore(self):
        self.s["audioPlan"]["soundEvents"]=[]
        units=evidence.from_text("字"*56,[dict(start=i,end=i+1) for i in range(56)])
        self.s["contentEvidence"]=units
        for i,x in enumerate([self.a,self.b]):
            x["nodes"]=[dict(deepcopy(x["nodes"][-1]),nodeId="c"+str(j),inFrame=2*j,outFrame=2*j+2)
                        for j in range(28)]
            x["ownershipRefs"]=[u["id"] for u in units["units"][28*i:28*(i+1)]]
        self.s["locks"]=[dict(sceneId="s1",nodeId="c"+str(i)) for i in (0,1)]
        self.a["nodes"][2]["styleOverrides"]=dict(color="#AA1122")
        result=self.apply("styleBatch",scope="all",style=dict(color="#FFCC00",font="AqinMono",
                          background="#09090BB0",highlight=dict(word="字",color="#FF2200",onsetFrame=0)))
        self.assertEqual((result["matched"],len(result["locked"]),len(result["exceptions"]),result["changed"]),(56,2,1,53))
        self.assertEqual(self.a["nodes"][0]["styleOverrides"]["color"],"#FFFFFF")
        self.assertEqual(self.a["nodes"][2]["styleOverrides"]["color"],"#AA1122")
        self.assertNotIn("styleOverrides",self.a["nodes"][4])
        self.assertEqual(set(precision.font_assets(self.p,self.s)),{"AqinMono"})
        self.p.draft(self.s,base=self.s["revisionId"])
        self.p.accept()
        self.p.undo()
        self.assertNotIn("subtitleStyle",self.p.snapshot().get("artDirection",{}))

    def test_rejected_caption_and_split(self):
        with self.assertRaisesRegex(ValueError,"单句"):
            self.apply("split",frame=12)
        with self.assertRaisesRegex(ValueError,"越过"):
            self.apply("subtitleTiming",first=0,last=61)
        with self.assertRaisesRegex(ValueError,"字体"):
            self.apply("styleBatch",scope="all",style=dict(font="Arial"))
        self.assertEqual(self.p.info["headRevision"],"rev-0001")

    def test_split_join_ownership_and_events(self):
        self.a["nodes"][-1].update(inFrame=0,outFrame=60)
        self.a["nodes"].append(dict(self.b["nodes"][-1],nodeId="sub2",inFrame=60,outFrame=120))
        self.a["ownershipRefs"]+=self.b["ownershipRefs"]
        self.a.update(endFrame=120,anchors=[],protectedMotionWindows=[dict(startFrame=0,endFrame=35)],
                      elasticHoldWindows=[dict(startFrame=35,endFrame=120)])
        self.s["scenes"]=[self.a]
        self.s["audioPlan"]["soundEvents"].append(dict(eventId="fixed",soundId="tick",
            anchor=dict(clock="edited-narration",frame=8)))
        self.s=self.p._validate(self.s)
        before=deepcopy(self.s)
        self.apply("split",frame=60)
        self.assertEqual([s["startFrame"] for s in self.s["scenes"]],[0,60])
        self.assertEqual([e["outputFrame"] for e in studio.validate_timing(self.s)],[35,8])
        self.apply("join")
        self.assertEqual(self.s["scenes"],before["scenes"])
        self.assertEqual(self.s["editMap"],before["editMap"])

    def test_swap_cues_and_fixed_time(self):
        self.a["anchors"]=[dict(clock="edited-narration",cueId="motionA",frame=13)]
        self.b["anchors"]=[dict(clock="edited-narration",cueId="motionB",frame=68)]
        self.s["audioPlan"]["soundEvents"]=[
            dict(eventId="a",soundId="tick",boundSceneId="s1",boundTrackAnchor="motionA"),
            dict(eventId="b",soundId="tick",boundSceneId="s2",boundTrackAnchor="motionB"),
            dict(eventId="fixed",soundId="tick",anchor=dict(clock="edited-narration",frame=21))]
        self.apply("swap",target="s2")
        self.assertEqual([x["outputFrame"] for x in studio.validate_timing(self.s)],[73,8,21])
        self.assertEqual(self.s["scenes"][0]["ownershipRefs"],self.a["ownershipRefs"])

    def test_move_swap_absorb(self):
        self.s["audioPlan"]["soundEvents"][0]["soundId"]="tick"
        self.a["nodes"][-1]["outFrame"]=53
        self.b["nodes"][-1]["inFrame"]=7
        self.apply("boundary",endFrame=63)
        self.assertEqual(self.s["scenes"][1]["nodes"][-1]["inFrame"],4)
        self.apply("swap",target="s2")
        self.assertTrue(all(s["supportingRefsStatus"]=="needs-review" for s in self.s["scenes"]))
        self.assertEqual(self.s["audioPlan"]["soundEvents"][0]["boundSceneId"],"s2")
        self.s["audioPlan"]["soundEvents"].append(dict(eventId="fixed",soundId="tick",
            anchor=dict(clock="edited-narration",frame=22)))
        change=self.apply("absorb",keep="first")
        self.assertEqual(change["removedEvents"],["land"])
        self.assertEqual([e["outputFrame"] for e in studio.validate_timing(self.s)],[22])
        self.assertEqual(len(self.s["scenes"]),1)
        self.assertEqual(len(precision.captions(self.s["scenes"][0])),2)

    def test_audio_limits(self):
        self.apply("voiceLock")
        for op,fields in [("voice",dict(gainDb=-6.1)),("voice",dict(gainDb=6.1)),
                          ("music",dict(volume=1.01,offset=0)),("effects",dict(gain=1.51))]:
            with self.assertRaises(ValueError):
                self.apply(op,**fields)
        self.apply("voice",gainDb=-6)
        self.apply("effects",gain=1.5)
        self.apply("music",offset=0,volume=1)
        self.assertEqual(self.s["audioPlan"]["music"]["volume"],1)

    def test_tail_gain_and_mix(self):
        self.s["audioPlan"]["soundEvents"][0]["d"]=.8
        with self.assertRaisesRegex(ValueError,"片尾"):
            self.apply("event",eventId="land",frame=108,gain=.3)
        self.apply("event",eventId="land",frame=108,gain=.3,fadeTail=True)
        data=audio.timed_samples(self.s["audioPlan"]["soundEvents"][0],120)
        self.assertEqual(len(data),12*735)
        self.assertEqual(abs(data[-1]).sum(),0)
        results=[]
        for gain in (0,.5):
            self.apply("effects",gain=gain)
            self.apply("music",offset=.2,volume=gain)
            with tempfile.TemporaryDirectory() as d:
                out=audio.mix(self.p,self.s,studio.validate_timing(self.s),Path(d))
                self.assertLessEqual(out["metrics"]["truePeakDb"],-1.2)
                self.assertEqual(out["stemRms"]["music"]==0,gain==0)
                self.assertEqual(any(audio.pcm(Path(d)/"bgm.wav")),gain>0)
                results.append(out["stemRms"]["effects"])
        self.assertEqual(results[0],0)
        self.assertGreater(results[1],0)
        self.s["audioPlan"]["music"]=dict(mode="embedded-in-source-mix")
        with self.assertRaisesRegex(ValueError,"已混音"):
            self.apply("music",offset=0,volume=.5)

    def test_visual_identity_sdr_duration(self):
        def make(name,*args):
            path=self.directory/name
            subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","color=gray:s=96x64:d=0.5:r=60",*args,str(path)],check=True)
            return path
        logo=make("logo.png","-frames:v","1","-pix_fmt","rgba")
        self.apply("overlay",logo,first=0,last=40,filename=logo.name)
        slot=next(n for n in self.s["scenes"][0]["nodes"] if n.get("overlay"))
        self.s["scenes"][1]["nodes"].append(deepcopy(slot))
        old=slot["assetId"]
        clip=make("short.mp4","-c:v","libx264","-pix_fmt","yuv420p")
        prior=deepcopy(self.s)
        with self.assertRaisesRegex(ValueError,"剩余"):
            self.apply("replace",clip,nodeId=slot["nodeId"],filename=clip.name)
        self.s=prior
        self.apply("overlayTiming",nodeId=slot["nodeId"],first=3,last=21)
        changed=self.apply("replace",clip,nodeId=slot["nodeId"],filename=clip.name)
        self.assertIn("reviewEvidence",changed)
        self.assertEqual(self.s["scenes"][1]["nodes"][-1]["assetId"],old)
        wide=make("unknown.mp4","-c:v","libx264","-x264-params","colormatrix=bt2020nc")
        with self.assertRaisesRegex(ValueError,"广色域"):
            self.apply("replace",wide,nodeId=slot["nodeId"],filename=wide.name)
        hdr=make("hdr.mp4","-vf","setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc",
                 "-c:v","libx264","-x264-params","colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc")
        self.assertEqual(precision.video_info(hdr)[0]["color_transfer"],"smpte2084")
        with self.assertRaisesRegex(ValueError,"HDR"):
            self.apply("replace",hdr,nodeId=slot["nodeId"],filename=hdr.name)
        self.assertEqual(self.p.info["headRevision"],"rev-0001")

    def test_polish_upgrade_keeps_original(self):
        from aqin2.polish import compile_scene
        from aqin2.contracts import convert
        for layout in ("portrait","landscape"):
            for kind,count in (("host",0),("receipt",1),("proof",1),("parts",2),("album",2)):
                module,node=compile_scene(kind,layout,150,dict(heading="主标题",after="落点"),[("x",0)]*count)
                src=self.p.path/"scenes"/node["component"]
                src.write_bytes(module)
                info=convert(self.p,dict(startFrame=0,endFrame=150),node)
                self.assertIn("heading",info["objects"])
                self.assertEqual(src.read_bytes(),module)
                self.assertNotEqual(node["componentSha256"],sha(module))
