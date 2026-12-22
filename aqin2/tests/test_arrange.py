from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from aqin2.arrange import adopt, compose, propose, preview
from aqin2.autocut import as_srt
from aqin2.gateway import Refusal
from aqin2.packages import MotionLibrary
from aqin2.routing import plan
from aqin2.storage import Workspace


class Arrange(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Workspace(tmp.name)
        self.lib = MotionLibrary(self.ws)
        self.p = self.ws.create("编排")
        self.voice = Path(tmp.name)/"narration.mp4"
        self.srt = Path(tmp.name)/"voice.srt"
        self.brief = dict(layout="portrait", noMusic=True, segments=[
            dict(unitId="01-B:claim-into-container", counts=3, frames=960),
            dict(unitId="02-B:cards-to-network", counts=6, frames=360)])
        self.saved = plan(self.lib,self.brief)

    def test_confirm_and_undo(self):
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=size=72x128:rate=60",
                        "-f","lavfi","-i","anullsrc=r=48000","-t","22","-c:v","libx264",
                        "-preset","ultrafast","-c:a","aac",str(self.voice)],check=True)
        self.srt.write_text(as_srt([dict(startFrame=0,endFrame=920,text="目标方法与验证。"),
                                    dict(startFrame=960,endFrame=1300,text="六个步骤。")]),encoding="utf-8")
        doc = compose(self.p,self.lib,self.brief,self.saved,self.voice,self.srt)
        self.p.draft(doc,base=None)
        rev = self.p.accept()
        p = self.ws.open(self.p.info["projectId"])
        original = p.snapshot()
        self.assertEqual(original["canvas"]["durationFrames"],1320)
        change = dict(unitId="01-A:claim-into-container",counts=3)
        proposal, delta = propose(p,self.lib,"s1",change)
        dest = self.ws.root/"comparison"
        preview(p,proposal,"s1",dest)
        self.assertNotEqual((dest/"before.png").read_bytes(),(dest/"after.png").read_bytes())
        self.assertEqual(rev,p.info["headRevision"])
        with self.assertRaisesRegex(Refusal,"rematch-changed"):
            adopt(p,self.lib,dict(delta,after="other"),change)
        adopt(p,self.lib,delta,change)
        revised = p.snapshot()
        self.assertEqual(revised["scenes"][1], original["scenes"][1])
        self.assertEqual(revised["contentEvidence"], original["contentEvidence"])
        self.assertEqual(revised["editMap"],original["editMap"])
        self.assertNotEqual(revised["scenes"][0],original["scenes"][0])
        with self.assertRaisesRegex(Refusal,"stale"):
            adopt(p,self.lib,delta,change)
        p.undo()
        self.assertEqual(p.snapshot()["scenes"],original["scenes"])
        p.edit(lambda s:s["locks"].append(dict(sceneId="s1",lockId="guard")))
        p.accept()
        with self.assertRaisesRegex(Refusal,"locked"):
            propose(p,self.lib,"s1",change)

    def test_plan_drift(self):
        self.saved["chosen"]["items"][0]["renderer"]="drift"
        with self.assertRaisesRegex(Refusal,"stale"):
            compose(self.p,self.lib,self.brief,self.saved,self.voice,self.srt)
