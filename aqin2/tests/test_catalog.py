"""Regression checks for editable catalog performances and uncompressed storage."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aqin2 import designs
from aqin2.audio import mix, wav
from aqin2.catalog import Catalog
from aqin2.gateway import Refusal
from aqin2.media import components
from aqin2.packages import MotionLibrary
from aqin2.reuse import new_motion, player
from aqin2.specimen import SERIES, compile_demo, guide, set_values, source_for
from aqin2.storage import Workspace, read


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp=TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.ws=Workspace(Path(temp.name))
        cls.bridge=Catalog(MotionLibrary(cls.ws))
        cls.bridge.scan()

    def test_every_frozen_variant_has_a_real_player(self):
        totals=dict(portrait=0,landscape=0)
        self.assertEqual(len(SERIES),11)
        for key in SERIES:
            for layout in self.bridge.package(key)[1]:
                with self.subTest(key=key,layout=layout):
                    entry,m,units,variants,_=source_for(self.bridge,key,layout)
                    code,compiled=compile_demo(entry,variants,layout)
                    self.assertEqual(len(m["units"]),len(compiled))
                    for u,v,p in zip(units,variants,compiled,strict=True):
                        self.assertEqual(u["splitPolicy"]["mode"],"atomic")
                        self.assertEqual(p["frameCount"],v["sourceFrames"])
                        self.assertEqual(p["end"]-p["start"],p["frameCount"])
                        self.assertIn('case "'+p["id"]+'":',code)
                        self.assertGreater(len(p["params"]),1)
                        self.assertEqual((p["width"],p["height"]),
                                         (1080,1920) if layout=="portrait" else (1920,1080))
                    totals[layout]+=len(compiled)
        self.assertEqual(totals,dict(portrait=54,landscape=47))
        with self.assertRaisesRegex(ValueError,"unsupported-board-layout"):
            source_for(self.bridge,"06-A","landscape")

    def test_match_cut_identity_and_audio_tail(self):
        b = self.bridge
        for layout in ("landscape", "portrait"):
            v = b.unit("03-A:s03")[2]["variants"][layout]
            before = dict(sceneId="s02", entities={"grid_opus55":"A"})
            b.check_join(v, before, {"opus_hero":{"entityId":"A"}})
            for prev, hero in ((None, "A"), (before, ""), (before, "B")):
                with self.assertRaisesRegex(ValueError, "continuity"):
                    b.check_join(v, prev, {"opus_hero":{"entityId":hero}})
            self.assertIn("requiresPrevious", b.select("03-A:s03", {}, 120, layout=layout)["reasons"])
        uid = "06-A:steps-to-uniformity"
        duration = b.unit(uid)[2]["variants"]["portrait"]["sourceFrames"]
        def reasons(tail):
            return b.select(uid, 4, duration, following="echo-focus", following_frames=tail)["reasons"]
        self.assertEqual(reasons(75), [])
        self.assertEqual(reasons(74), ["insufficient-tail"])

    def test_full_sound_release_and_lazy_covers(self):
        from aqin2.gallery import add_covers
        key = dict(unitId="02-B:cards-to-network", layout="portrait")
        spec = designs.lookup(self.bridge.library, key)["player"]
        self.assertGreater(spec["duration"], spec["units"][-1]["end"])
        add_covers(self.bridge.library, [dict(key, source="builtin", packageId="02-B")])

    def test_cache_chain_and_silent_project(self):
        b=self.bridge
        path,m,files=guide(b,"02-B","portrait")
        self.assertEqual(m,read(path/"manifest.json"))
        self.assertTrue({"motion.md","preview.html","demos/sequence.js"}<=files.keys())
        self.assertEqual(len(m["units"]),2)
        self.assertFalse(list(self.ws.root.rglob("*.zip")))
        spec=player(b,"03-A:s03","portrait")
        self.assertEqual([x["id"] for x in spec["units"]],["s02","s03"])
        with self.assertRaisesRegex(ValueError,"undeclared-prop"):
            set_values(spec["units"],{"arbitrary":"foo"})
        profile=designs.lookup(b.library,dict(unitId="06-A:basic-keyword",layout="portrait"))
        project=self.ws.create("样片")
        state=new_motion(project,dict(silentSample=True,layout="portrait",motionParams=dict(accent="#123456")),
                         {},profile)
        self.assertEqual(state["scenes"][0]["nodes"][0]["props"]["accent"],"#123456")
        self.assertEqual(len(components(state,root=project.path)),1)
        with TemporaryDirectory() as folder:
            self.assertTrue(mix(project,state,[],Path(folder))["metrics"]["silent"])

    def test_real_narration_keeps_full_motion_and_rejects_overflow(self):
        key=dict(unitId="06-A:basic-summary",layout="portrait")
        design=designs.lookup(self.bridge.library,key)
        project=self.ws.create("真实素材")
        voice=self.ws.root/"sample.wav"
        data=dict(layout="portrait",transcript="定义任务\n核对条件",noMusic=True)
        wav(voice,bytes(3200*20))
        with self.assertRaises(Refusal):
            new_motion(project,data,{"voice":voice},design)
        frames=design["player"]["duration"]+30
        wav(voice,b"\x10\x00"*1600*frames)
        state=new_motion(project,data,{"voice":voice},design)
        scene=state["scenes"][0]
        self.assertEqual(scene["endFrame"],frames)
        self.assertEqual(scene["productionMode"],"direct-reuse")
        self.assertEqual(scene["protectedMotionWindows"],design["player"]["protectedMotionWindows"])
        self.assertEqual([n["text"] for n in scene["nodes"][1:]],data["transcript"].splitlines())
        self.assertEqual(state["assets"]["voice"]["sha256"],state["editMap"]["source"]["sha256"])
        self.assertFalse(state["audioPlan"]["silentSample"])
        from aqin2.studio import validate_timing
        sounds = validate_timing(state)
        self.assertTrue(sounds)
        self.assertTrue(all(0 <= e["outputFrame"] < frames for e in sounds))
        with TemporaryDirectory() as folder:
            self.assertTrue(mix(project, state, sounds, Path(folder))["sounds"])
