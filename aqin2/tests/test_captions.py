from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest

from aqin2.captions import pins, transcript
from aqin2.gateway import Refusal
from aqin2.studio import validate_timing


class Cues(unittest.TestCase):
    def test_corrected_and_estimated(self):
        with TemporaryDirectory() as root:
            srt = Path(root)/"real.srt"
            srt.write_text("1\n00:00:00,000 --> 00:00:00,500\n短\n\n2\n00:00:00,750 --> 00:00:02,000\n接下来是第二句",encoding="utf-8")
            ev = transcript({}, {"srt":srt}, 120)
            self.assertEqual([(x["startFrame"], x["endFrame"]) for x in ev["units"]], [(0,30),(45,120)])
            with self.assertRaises(Refusal):
                transcript({}, {"srt":srt}, 119)
            opts = [dict(id="a", frame=40)]
            self.assertEqual(pins(opts, {"a":{"line":2}}, ev, 120)[0]["target"],45)
            estimate = transcript(dict(transcript="短\n接下来是第二句"), {}, 120)
            self.assertLess(estimate["units"][0]["endFrame"],30)
            with self.assertRaises(Refusal):
                pins(opts, {"a":{"line":2}}, estimate, 120)

    def test_sound_moves_with_protected_motion(self):
        pin = dict(source=40,target=45)
        scene = dict(sceneId="s1",startFrame=0,endFrame=120,nodes=[],cuePins=[pin],
                     protectedMotionWindows=[dict(startFrame=30,endFrame=60)],
                     elasticHoldWindows=[dict(startFrame=0,endFrame=30), dict(startFrame=60,endFrame=120)])
        events = [dict(boundTrackAnchor="motion.frame",boundSceneId="s1",motionFrame=n) for n in (30,40,60)]
        state = dict(scenes=[scene],audioPlan=dict(soundEvents=events))
        self.assertEqual([e["outputFrame"] for e in validate_timing(state)], [35,45,65])
        pin["target"]=2
        with self.assertRaises((ValueError, RuntimeError, subprocess.CalledProcessError)):
            validate_timing(state)
