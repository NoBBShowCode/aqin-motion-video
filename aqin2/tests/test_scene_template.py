from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aqin2 import brandhouse, commerce
from aqin2.audio import wav
from aqin2.catalog_objects import NUMBERS
from aqin2.contracts import convert
from aqin2.designs import lookup
from aqin2.gateway import component_contracts, validate_component
from aqin2.packages import MotionLibrary
from aqin2.precision import compare
from aqin2.reuse import new_motion
from aqin2.scene_template import extract, instantiate, resize
from aqin2.storage import Workspace, canonical


class SceneTools(unittest.TestCase):
    def setUp(self):
        root=TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.ws=Workspace(Path(root.name))
        self.p=self.ws.create("proof")
        self.lib=MotionLibrary(self.ws)

    def create(self,uid="06-A:basic-keyword",layout="portrait",params=None):
        design=lookup(self.lib,dict(unitId=uid,layout=layout))
        return new_motion(self.p,dict(layout=layout,silentSample=True,
                                      motionParams=params or {}),{},design)

    def upgrade(self,state):
        scene=state["scenes"][0]
        node=scene["nodes"][0]
        convert(self.p,scene,node)
        return node

    def test_precision_upgrade_and_motion(self):
        before=self.create()
        after=deepcopy(before)
        node=self.upgrade(after)
        fields=component_contracts(self.p,after,{"s1"})[node["component"]]
        self.assertIn("u5p2",fields["objects"])
        frame=80
        a,b=compare(self.p,before,after,frame)
        self.assertTrue(a==b,"upgrade changed appearance")
        node["subObjectOverrides"]={"u5p2":dict(transformOverride=dict(dx=30,dy=10))}
        a,b=compare(self.p,before,after,frame)
        self.assertTrue(a!=b,"keyword did not move")
        modified=deepcopy(before)
        modified["scenes"][0]["designRefs"][0]["contentSha256"]="0"*64
        with self.assertRaises(ValueError):
            self.upgrade(modified)

    def test_counter_contracts_both_layouts(self):
        for uid,values in NUMBERS.items():
            for layout in ("portrait","landscape"):
                with self.subTest(uid=uid,layout=layout):
                    state=self.create(uid,layout)
                    node=self.upgrade(state)
                    fields=component_contracts(self.p,state,{"s1"})[node["component"]]["fields"]
                    for key,_,value,lo,hi,*rest in values:
                        self.assertEqual(node["props"][key],value)
                        validate_component(fields[key],hi,{})
                        with self.assertRaises(ValueError):
                            validate_component(fields[key],lo-1,{})

    def test_redaction_round_trip_and_stale(self):
        state=self.create(params={"u5p2":"保密","accent":"#010203"})
        self.p.draft(state,base=None)
        self.p.accept()
        record=extract(self.p,"s1")
        self.assertNotIn("保密",canonical(record).decode())
        self.assertNotIn(str(self.p.path),canonical(record).decode())
        self.assertTrue(record["template"]["audio"])
        dst=self.ws.create("fresh")
        settings=dict(noMusic=True,transcript="春茶",motionParams={
            k:"茶" for k,v in record["template"]["fields"].items() if v["type"]=="text"})
        path=self.ws.root/"narration.wav"
        wav(path,bytes(3200*state["canvas"]["durationFrames"]))
        # A talk slot needs real video. The template cannot authorize an audio-only substitution.
        with self.assertRaises(ValueError):
            instantiate(self.lib,dst,record,settings,{"voice":path})
        import subprocess
        video=path.with_suffix(".mp4")
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=blue:s=160x256:r=60",
                        "-i",str(path),"-shortest","-c:a","alac","-c:v","libx264","-threads","1",str(video)],check=True)
        fresh=instantiate(self.lib,dst,record,settings,{"voice":video})
        self.assertEqual(fresh["scenes"][0]["nodes"][0]["props"]["accent"],"#010203")
        self.assertNotIn("保密",canonical(fresh).decode())
        record["template"]["audio"]=[]
        with self.assertRaises(ValueError):
            instantiate(self.lib,dst,record,settings,{"voice":video})

    def test_size_chooses_authored_motion(self):
        for n in (2,3,4):
            d=resize(self.lib,brandhouse.KEY+":story-4",n)
            self.assertEqual(d["player"]["units"][0]["count"],n)
        self.assertIn(12,resize(self.lib,commerce.KEY+":sku",12)["counts"])
        for uid,n in [(commerce.KEY+":sku",13),(brandhouse.KEY+":house-2",5),("06-A:basic-keyword",2)]:
            with self.assertRaises(ValueError):
                resize(self.lib,uid,n)
