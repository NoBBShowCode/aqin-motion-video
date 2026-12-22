from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from aqin2 import brandhouse as bh
from aqin2.catalog import Catalog
from aqin2.designs import lookup
from aqin2.packages import MotionLibrary, unpack
from aqin2.reuse import new_motion
from aqin2.search import search
from aqin2.storage import Workspace


class BrandHouse(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.ws=Workspace(self.root)
        self.lib=MotionLibrary(self.ws)

    def test_contracts(self):
        rows=search(self.lib,intentQuery="#07-A",itemCount=3,durationFrames=182)["results"]
        self.assertEqual(len(rows),10)
        self.assertEqual([r["unitId"] for r in rows if r["mode"]=="direct-reuse"],["07-A:house-3"])
        self.assertFalse(search(self.lib,intentQuery="#07-A",layout="landscape")["total"])
        for sid in bh.SPECS:
            u=bh.describe(sid)
            timing=bh.timing(u)
            cursor=0
            for part in sorted(timing["protectedMotionWindows"]+timing["elasticHoldWindows"],key=lambda s:s["startFrame"]):
                self.assertEqual(part["startFrame"],cursor)
                cursor=part["endFrame"]
            self.assertEqual(cursor,u["frameCount"])
            self.assertLess(timing["minFrames"],cursor)
            self.assertLess(cursor,timing["maxFrames"])
        with self.assertRaises(ValueError):
            bh.lookup("07-A:house-5","portrait")
        with self.assertRaises(ValueError):
            bh.lookup("07-A:story-4","landscape")

    def test_local_voice_and_variable_length(self):
        voice=self.root/"fixture.wav"
        with wave.open(str(voice),"wb") as f:
            f.setparams((2,2,48000,0,"NONE","NONE"))
            f.writeframes(bytes(221*3200))
        d=bh.lookup("07-A:chapter-02","portrait")
        p=self.ws.create("章节绑定")
        s=new_motion(p,dict(layout="portrait",transcript="看看环境\n如何调整",noMusic=True,
                           motionParams={"q20":"体验如何？","blue":"#3355aa"}),dict(voice=voice),d)
        p.draft(s,base=None)
        p.accept()
        state=p.snapshot()
        self.assertEqual(state["canvas"]["durationFrames"],221)
        scene=state["scenes"][0]
        self.assertEqual(scene["protectedMotionWindows"],[dict(startFrame=0,endFrame=65)])
        self.assertEqual(scene["nodes"][0]["props"]["q20"],"体验如何？")
        self.assertEqual(scene["nodes"][-1]["outFrame"],221)
        result=p.audit()
        self.assertTrue(result["ok"],str(result["issues"])[:500])

    def test_sheet_export_keeps_changes_local_to_each_unit(self):
        import json
        path=self.root/"series.motion.md.zip"
        overrides={"story-4":{"brand":"栏目甲"},"house-3":{"brand":"栏目乙"}}
        Catalog(self.lib).export_board("07-A",path,layout="portrait",params={"byUnit":overrides})
        manifest,files,_=unpack(path)
        self.assertEqual(len(manifest["units"]),10)
        units=json.loads(files["units.js"].removeprefix(b"window.catalog=").removesuffix(b";"))
        for unit in units:
            default={p["key"]:p["value"] for p in bh.describe(unit["id"])["params"]}
            default.update(overrides.get(unit["id"],{}))
            self.assertEqual({p["key"]:p["value"] for p in unit["params"]},default)

    def test_portable_guide(self):
        path=self.root/"house.motion.md.zip"
        Catalog(self.lib).export_board("07-A:house-3",path,layout="portrait",params={"brand":"观察室"})
        m,files,_=unpack(path)
        self.assertEqual(len(m["units"]),1)
        self.assertIn("THREE-LICENSE.txt",files)
        for b in files.values():
            self.assertNotIn("金粒门".encode(),b)
        r=self.lib.ingest(path)
        self.assertEqual(r["status"],"imported")
        self.assertEqual(r["card"]["capability"]["level"],"L2")
        key=dict(unitId="07-A:house-3",contentSha256=r["card"]["contentSha256"])
        d=lookup(self.lib,key)
        self.assertEqual(d["defaults"]["brand"],"观察室")
        self.assertEqual(d["ref"]["source"],"builtin")
        self.assertEqual(d["player"]["code"],bh.factory())
