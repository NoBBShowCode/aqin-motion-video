import unittest

from aqin2.tests.fixture import build, patch
from aqin2.tests.test_edges import STAMP, MODULE
from aqin2.storage import sha


class GatewayEdges(unittest.TestCase):
    def test_context(self):
        p,e=build(self)
        data=MODULE.replace(b"editablePropsSchema:{}",b"editablePropsSchema:{size:{type:'integer',min:1,max:20}}")
        path=p.path/STAMP["component"]
        path.parent.mkdir()
        path.write_bytes(data)
        def change(state):
            s=state["scenes"][0]
            s["supportingRefs"]={"card-0.text":s["ownershipRefs"]}
            s["anchors"]=[dict(clock="narration-source",cueId="start",frame=0)]
            s["nodes"].append(dict(STAMP,componentSha256=sha(data),props={"size":8}))
            for key in ("voice","bgm"):
                s["nodes"].append(dict(nodeId=key,type="media-frame",assetId=key,startCueId="start",
                                       isSchematic=True,trimStartFrame=19))
        p.edit(change)
        p.accept()
        a,b=e.context()["scenes"]
        self.assertNotIn("anchors",b)
        self.assertTrue(a["supportingRefs"])
        self.assertEqual(a["anchors"][0]["cueId"],"start")
        custom,secret,allowed=a["nodes"][-3:]
        self.assertEqual(custom["component"],STAMP["component"])
        self.assertEqual(custom["props"]["size"],8)
        self.assertEqual(custom["editablePropsSchema"]["size"]["max"],20)
        self.assertNotIn("assetId",secret)
        self.assertEqual([allowed[k] for k in ("isSchematic","trimStartFrame","startCueId","assetId")],
                         [True,19,"start","bgm"])

    def test_half_open_and_new_child_lock(self):
        p,e=build(self)
        def suggest(frame):
            return e.call("aqin_propose_draft_patch",patch("tracks.x",[dict(frame=frame,value=1)]))
        self.assertTrue(suggest(59)["ok"])
        self.assertEqual(suggest(60)["error"]["code"],"invalid-keyframe")
        def group(s):
            items=s["scenes"][0]["nodes"]
            items.append(dict(nodeId="parent",type="group",children=[items.pop(1)]))
        p.edit(group)
        base=p.accept()
        p.edit(lambda s:s["locks"].append(dict(sceneId="s1",nodeId="card-1",props=["x"])))
        p.accept()
        for prop,value in [("x",40),("scale",2),("tracks.x",[dict(frame=1,value=8)])]:
            args=dict(patch(prop,value,"parent"),baseRevisionId=base)
            self.assertEqual(e.call("aqin_propose_draft_patch",args)["error"]["code"],"locked")

    def test_brand_lock_across_scenes(self):
        p,e=build(self)
        def branded(state):
            state["scenes"][0]["nodes"][1]["nodeId"]="lane-0"
            state["locks"].append(dict(sceneId="s2",nodeId="brand",props=["*"]))
        p.edit(branded)
        req=dict(patch("color","#f00bad","lane-0"),baseRevisionId=p.accept())
        self.assertEqual(e.call("aqin_propose_draft_patch",req)["error"]["code"],"locked")
