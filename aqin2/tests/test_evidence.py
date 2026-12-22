from base64 import b64decode
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from aqin2.audio import wav
from aqin2.catalog import Catalog
from aqin2.catalog_media import validate, issues
from aqin2.designs import lookup
from aqin2.gateway import Refusal
from aqin2.media import prepare
from aqin2.packages import MotionLibrary, run_audit
from aqin2.reuse import new_motion
from aqin2.storage import Workspace


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ws = Workspace(self.root)
        self.lib = MotionLibrary(self.ws)

    def test_every_slot_has_an_independent_key(self):
        multi = 0
        for unit in Catalog(self.lib).search():
            for layout in unit["variants"]:
                player = lookup(self.lib, dict(layout=layout, unitId=unit["unitId"]))["player"]
                slots = player["mediaSlots"]
                self.assertEqual(len(slots), len({s["slot"] for s in slots}))
                if sum(s["unit"] == player["selected"] for s in slots) > 1:
                    multi += 1
                    self.assertTrue(issues(slots, []))
        self.assertEqual(multi, 32)

    def test_nine_real_tiles_before_and_after_reload(self):
        design = lookup(self.lib, dict(unitId="03-A:s02", layout="landscape"))
        spec = design["player"]
        self.assertEqual(len(spec["mediaSlots"]), 11)
        project = self.ws.create("grid")
        uploads = {"voice": self.root/"voice.wav"}
        wav(uploads["voice"], bytes(3200*spec["duration"]))
        data = dict(layout="landscape", transcript="演示", noMusic=True)
        missing = new_motion(project, data, uploads, design)
        with self.assertRaisesRegex(Refusal, "缺素材"):
            validate(missing)
        data["evidence"] = {}
        palette = []
        for i, s in enumerate(spec["mediaSlots"]):
            color = (25+i*20, 210-i*13, 21+i*8)
            palette.append(color)
            name = "slot_"+str(i)
            uploads[name] = self.root/(name+".png")
            Image.new("RGB", (128, 72), color).save(uploads[name])
            entity = s["previous"] or s["slot"]
            data["evidence"][s["slot"]] = dict(uploads=[name], entityId=entity)
        state = new_motion(project, data, uploads, design)
        validate(state)
        project.draft(state, base=None)
        project.accept()
        restored = self.ws.open(project.info["projectId"]).snapshot()
        validate(restored)
        links = restored["scenes"][0]["nodes"][0]["motionBindings"]
        self.assertEqual(len(links), 11)
        with TemporaryDirectory() as folder:
            doc, files, _ = prepare(project, restored, Path(folder), still=130)
            shot, = run_audit([dict(project=doc, stillFrame=130)], files)
            pixels = Image.open(BytesIO(b64decode(shot["png"]))).convert("RGB")
            colors = {v for n, v in pixels.getcolors(3000000) if n > 100}
            self.assertFalse(set(palette[:9])-colors, "missing real tiles")
        from aqin2.contracts import convert
        from aqin2.precision import replace_asset
        scene=restored["scenes"][0]
        convert(project,scene,scene["nodes"][0])
        new=self.root/"new.png"
        Image.new("RGB",(128,72),(0,0,255)).save(new)
        replace_asset(project,restored,dict(sceneId="s1",nodeId="motion",slot=9,filename=new.name),new)
        self.assertEqual(links[9]["entityId"],restored["assets"][links[9]["assetId"]]["sha256"])
        with self.assertRaisesRegex(Refusal,"主体"):
            validate(restored)
        links[-2]["entityId"] = "unrelated"
        with self.assertRaisesRegex(Refusal, "主体"):
            validate(restored)
