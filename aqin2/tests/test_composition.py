from copy import deepcopy
from pathlib import Path
import unittest
from aqin2.catalog import Catalog
from aqin2.audio import wav
from aqin2.composition import borrow_action
from aqin2.gateway import grant
from aqin2.core import evidence,export_project
from aqin2.storage import Timeline
from aqin2.tests.fixture import build


class Composition(unittest.TestCase):
    def test_five_second_action_cross_style_and_both_seams(self):
        p,e=build(self)
        bridge=Catalog(e.library)
        bridge.scan()
        style=bridge.art_direction("#02-B","portrait")
        state=p.snapshot()
        state.pop("audioPlan")
        state["outputSignature"]=dict(enabled=False)
        state["canvas"]["durationFrames"]=348
        state["contentEvidence"]=evidence.from_text("甲乙丙",[dict(start=i,end=i+1) for i in range(3)])
        state["scenes"].insert(1,deepcopy(state["scenes"][0]))
        source=p.path/"source"/"test.wav"
        wav(source,bytes(348*3200))
        state["editMap"]=Timeline.create(p.ingest(source,source=True),348).data
        for i,(s,lo,hi) in enumerate(zip(state["scenes"],[0,12,336],[12,336,348])):
            s.update(sceneId=f"s{i}",startFrame=lo,endFrame=hi,ownershipRefs=[state["contentEvidence"]["units"][i]["id"]])
            if i!=1:
                s["nodes"]=s["nodes"][-1:]
        p.draft(state,base="rev-0001")
        rid=p.accept()
        grant(p,["s1"])
        target=p.snapshot()["scenes"][1]
        action=dict(type="card",nodeId="native",outFrame=360,standaloneAction=True,
                    tracks=dict(x=[dict(frame=0,value=0),dict(frame=180,value=130),dict(frame=359,value=0)]))
        def take(node):
            return borrow_action(node,target,"card-0",first=30,length=300,direction=style)
        with self.assertRaisesRegex(ValueError,"atomic"):
            take(dict(action,splitPolicy={"mode":"atomic"}))
        plan=take(action)
        self.assertEqual(plan["dependencies"]["sourceRange"],[30,330])
        draft=e.patch(rid,["s1"],plan["operations"])
        card=p.load_draft(draft["draftId"])["state"]["scenes"][1]["nodes"][0]
        self.assertEqual(card["fill"],style["colors"][0])
        self.assertEqual([k["value"] for k in card["tracks"]["opacity"]],[0,1,1,0])
        self.assertTrue(e.check(draft["draftId"])["ok"])
        preview=e.preview(draft["draftId"],"s1",paddingSeconds=.1)
        self.assertEqual((preview["firstFrame"],preview["endFrameExclusive"]),(6,342))
        for name in ("before","after"):
            path=Path(preview[name]["video"])
            export_project.verify(path,336,60,360,640)
            self.assertEqual(export_project.verify_frame_clock(path,336,60)["frames"],336)
