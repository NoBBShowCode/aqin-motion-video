import json
import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from aqin2.delivery import submit_export
from aqin2.incremental import segments
from aqin2.jobs import JobCenter
from aqin2.playback import make_playback
from aqin2.legacy import verify_delivery, export_project
from aqin2.storage import read, Timeline
from aqin2.tests.fixture import build


class SceneExport(unittest.TestCase):
    @patch.dict(os.environ, AQIN_ENCODER="auto")
    def test_encoder_fallback(self):
        def no_qsv(args):
            if "h264_qsv" in args:
                raise RuntimeError("test driver failure")
            return export_project.run(args)
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/"source.mp4"
            export_project.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i",
                                "testsrc2=size=320x240:rate=60","-frames:v","6","-c:v","libx264",source])
            with patch("aqin2.playback.run",side_effect=no_qsv):
                result=make_playback(source, Path(tmp)/"preview.mp4")
            self.assertEqual(result["encoder"], "libx264")
            self.assertEqual(result["fallback"][0]["encoder"], "h264_qsv")

    def test_keys(self):
        p, _ = build(self)
        state = p.snapshot()
        before = segments(state, {"renderer":"cpu"})
        state["revisionId"] = "another"
        state["audioPlan"]["voice"]["gainDb"] = -2
        self.assertEqual(before, segments(state, {"renderer":"cpu"}))
        state["scenes"][1]["nodes"][-1]["text"] = "改"
        after = segments(state, {"renderer":"cpu"})
        self.assertEqual(before[0], after[0])
        self.assertNotEqual(before[1], after[1])
        self.assertNotEqual(after[0], segments(state, {"renderer":"gpu"})[0])
        state["canvas"]["width"] += 2
        self.assertNotEqual(after[0], segments(state, {"renderer":"cpu"})[0])

    @patch.dict(os.environ, AQIN_INCREMENTAL="auto", AQIN_ENCODER="auto")
    def test_incremental_then_audio_only(self):
        p,_ = build(self)
        def small(s):
            s.update(outputSignature={"enabled":False})
            s["audioPlan"]["soundEvents"]=[]
            s["canvas"]["durationFrames"]=36
            s["editMap"]=Timeline.create(s["editMap"]["source"],36).data
            for i,scene in enumerate(s["scenes"]):
                scene.update(startFrame=i*18,endFrame=(i+1)*18)
                for node in scene["nodes"][:2]:
                    node["tracks"]["x"][-1]["frame"]=12
        p.edit(small)
        p.accept()
        def deliver(frames):
            row = center.wait(submit_export(center),timeout=360)
            self.assertEqual(row["status"], "completed", row["error"])
            done = row["completed"]["deliver"]
            receipt = read(Path(done["receipt"]))
            self.assertFalse(receipt["signature"]["enabled"])
            self.assertEqual(receipt["renderedFrames"], frames)
            self.assertTrue(done["playback"],receipt["playback"])
            print("rendered", frames, receipt["playback"]["encoder"],flush=True)
            return Path(done["video"]),Path(done["playback"]),receipt
        def packet_hash(path):
            return export_project.run(["ffmpeg","-v","error","-i",path,"-map","0:v","-c:v","copy",
                                       "-f","streamhash","-hash","sha256","-"])
        with JobCenter(p) as center:
            first,_,_ = deliver(36)
            p.edit(lambda s:s["scenes"][0]["nodes"][0].update(text="修改"))
            p.accept()
            second,proxy,_ = deliver(18)
            self.assertNotEqual(packet_hash(first),packet_hash(second))
            p.edit(lambda s:s["audioPlan"]["music"].update(volume=.2))
            p.accept()
            with patch("aqin2.delivery.render",side_effect=AssertionError("unexpected visual pass")):
                third,remix,record = deliver(0)
            self.assertEqual(record["playback"]["encoder"],"copy")
            self.assertEqual(packet_hash(second),packet_hash(third))
            self.assertEqual(packet_hash(proxy),packet_hash(remix))
            self.assertNotEqual((second.parent/"audio/mix.wav").read_bytes(),(third.parent/"audio/mix.wav").read_bytes())
            manifest=third.with_name("video.mp4.manifest.json")
            doc=read(manifest)
            doc["segments"][0]["source_packets_sha256"]="0"*64
            manifest.write_text(json.dumps(doc),encoding="utf8")
            with self.assertRaises(ValueError):
                verify_delivery.verify_delivery(third.parent,third)
