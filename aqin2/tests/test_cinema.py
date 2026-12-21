"""Tests for the opt-in director path, independent of downloaded weights."""
import base64
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from aqin2.polish.vision import Vision, pick
from aqin2.polish import screening
from aqin2.polish.direction import Index
from aqin2.storage import Workspace


class Director(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)

    def test_visual_trim(self):
        def sample(frame,value,blank=False):
            return dict(blank=blank,frame=frame,quality=100,change=0,role="design",scores={"design":value})
        rows=[sample(0,.1),sample(60,.15),sample(130,.9),sample(180,.45)]
        self.assertEqual(pick(rows,["design"],0,60,200)["start"],110)
        self.assertEqual(pick(rows,["design"],50,60,200,fixed=True)["start"],50)
        self.assertIsNone(pick(rows,["design"],0,201,200))
        self.assertIsNone(pick([sample(0,.9,True)],["design"],0,100,None))
        self.assertIsNone(pick([sample(0,.8),sample(32,.4,True)],["design"],0,60,180,fixed=True))

    def test_masks_have_independent_bounds(self):
        image=self.root/"parts.png"
        data=np.zeros((200,300,4),np.uint8)
        data[20:85,5:100]=(20,40,255,255)
        data[125:180,50:100]=(255,128,50,255)
        image.write_bytes(cv2.imencode(".png",data)[1].tobytes())
        masks=Vision.__new__(Vision).layers(image)
        self.assertEqual([r["box"] for r,png in masks],[[5,20,95,65],[50,125,50,55]])
        for r,png in masks:
            self.assertEqual(cv2.imdecode(np.frombuffer(png,np.uint8),-1).shape[-1],4)

    def test_safe_repairs(self):
        index=Index(SimpleNamespace(cards=[]))
        shot=dict(kind="host",startFrame=0,endFrame=122,params=dict(beat=116,zoom=8),
                  directionProps=dict(beat=116,cx=28,cy=17,zoom=8))
        index.review([shot],True)
        self.assertEqual(shot["params"],dict(beat=91,zoom=0))
        self.assertFalse(index.review([shot]))
        self.assertEqual(len(index.repairs),2)
        self.assertTrue(index.review([dict(shot,kind="order")]*2))

    def test_frame_warnings(self):
        blank=np.zeros((320,180,3),np.uint8)
        info=screening.inspect_image(blank,(.8,.9))
        self.assertEqual(len(info["issues"]),2)
        self.assertFalse(info["faceDetection"])
        with self.assertRaises(ValueError):
            screening.thumbnail(None,{"scenes":[]},-1)

    def test_episode(self):
        from aqin2.autocut import as_srt, new_episode
        from aqin2.host import schemas
        from aqin2.studio import validate_timing
        video=self.root/"voice.mp4"
        srt=self.root/"voice.srt"
        image=self.root/"product.png"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=180x320:r=30",
                        "-f","lavfi","-i","sine=frequency=360:sample_rate=48000","-t","3",
                        "-c:v","libx264","-pix_fmt","yuv420p","-colorspace","bt709","-color_trc","bt709",
                        "-color_primaries","bt709","-color_range","tv","-c:a","aac",str(video)],check=True)
        srt.write_text(as_srt([dict(startFrame=0,endFrame=170,text="咖啡店收到订单")]),encoding="utf8")
        data=np.zeros((300,240,4),np.uint8)
        data[50:215,95:155]=(20,40,250,255)
        image.write_bytes(cv2.imencode(".png",data)[1].tobytes())
        ws=Workspace(self.root/"workspace")
        opts=dict(cinema=True,noMusic=True,subject="青谷咖啡",footage={"cutaway0":dict(label="咖啡",role="product")})
        p=ws.create("咖啡")
        with patch.object(Vision,"__init__",return_value=None),patch.object(Vision,"scan",return_value=[]):
            state=new_episode(p,opts,dict(voice=video,srt=srt,cutaway0=image))
        p.draft(state,base=None)
        p.accept()
        state=p.snapshot()
        report=state["artDirection"]["director"]["polish"]["cinema"]
        self.assertEqual(report["layers"],1)
        self.assertIn("before",report["preflight"][0],report["preflight"])
        self.assertEqual(report["cards"][0]["kind"],"order")
        self.assertTrue(schemas(p,state))
        self.assertTrue(validate_timing(state))
        result=screening.thumbnail(p,state,0)
        self.assertGreater(len(base64.b64decode(result["image"])),500)
        self.assertTrue(result["frame"]<180)
        other=ws.create("无素材")
        s=new_episode(other,opts,dict(voice=video,srt=srt))
        self.assertEqual(s["artDirection"]["director"]["polish"]["cinema"]["layers"],0)
        self.assertNotIn("cutaway1",s["assets"])

    def test_preflight_reverts_unhelpful_repairs(self):
        for warnings,expected in [([],56),(["字幕区反差偏低"],0)]:
            report=dict(issues=[],repairs=[])
            props=dict(scrim=0)
            plan=dict(shots=[dict(camera="proof",directionProps=props.copy())],polish=dict(cinema=report))
            state=dict(artDirection=dict(director=plan),scenes=[dict(nodes=[dict(nodeId="polish",props=props)])])
            frames=[dict(issues=["字幕区反差偏低"],faces=[]),dict(issues=warnings,faces=[])]
            with patch.object(screening,"thumbnail",side_effect=frames):
                screening.preflight(None,state)
            self.assertEqual(props["scrim"],expected)
            self.assertEqual(len(report["issues"]),len(warnings))

    def test_compare_profiles(self):
        p=dict(interval=.33,median=dict(luma=44,change=11))
        q=dict(interval=.75,median=dict(luma=33,change=3))
        self.assertEqual(screening.compare_profiles(p,q)["delta"],{"luma":11})
