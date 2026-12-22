from pathlib import Path
import unittest
from unittest.mock import patch

from aqin2.audio import pcm
from aqin2.delivery import submit_export
from aqin2.jobs import JobCenter
from aqin2.legacy import digest, verify_delivery
from aqin2.storage import read
from aqin2.tests.fixture import build


class Delivery(unittest.TestCase):
    @patch("aqin2.render_defaults.local_defaults", return_value={})
    def test_fixed_snapshot_follow_and_tail(self, _defaults):
        p,_=build(self)
        with JobCenter(p) as jobs:
            a=submit_export(jobs)
            p.edit(lambda state: state["scenes"][0]["nodes"][0]["tracks"]["x"][-1].update(frame=45))
            self.assertEqual(p.load_draft()["baseRevision"],"rev-0001")
            self.assertEqual(p.accept(),"rev-0002")
            def check(job,rev,frame):
                result=jobs.wait(job,timeout=160)
                self.assertEqual(result["status"],"completed",result["error"])
                data=result["completed"]["deliver"]
                path=Path(data["video"])
                receipt=read(Path(data["receipt"]))
                self.assertEqual(receipt["revisionId"],rev)
                self.assertEqual(receipt["verification"]["status"],"verified")
                self.assertEqual(receipt["verification"]["frames"],120)
                self.assertTrue(receipt["signature"]["enabled"])
                self.assertIn(receipt["graphics"]["mode"], ("gpu", "cpu"))
                audio=receipt["audio"]
                self.assertEqual(audio["recipe"]["filterComplex"].count("sidechaincompress"),2)
                self.assertLessEqual(audio["metrics"]["truePeakDb"],-1.2)
                self.assertEqual(len(pcm(path)),96000*4)
                event=audio["sounds"][0]
                self.assertEqual(event["outputFrame"],frame)
                self.assertGreater(event["endSample"],60*735)
                self.assertTrue(any(pcm(path.parent/"audio/sfx.wav")[60*3200:]))
                return path,audio
            original,first=check(a,"rev-0001",35)
            identity=digest(original)
            new,second=check(submit_export(jobs),"rev-0002",45)
            self.assertNotEqual(new,original)
            self.assertEqual(first["voiceSha256"],second["voiceSha256"])
            self.assertEqual(first["sounds"][0]["sha256"],second["sounds"][0]["sha256"])
            self.assertEqual(identity,digest(original))
            self.assertEqual(verify_delivery.verify_delivery(original.parent,original)["status"],"verified")
