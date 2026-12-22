import json
import subprocess
import sys
import unittest

from aqin2.catalog import Catalog
from aqin2.host import Desktop
from aqin2.routing import plan
from aqin2.tests.fixture import build


class Routes(unittest.TestCase):
    def setUp(self):
        self.p, self.e = build(self)
        self.lib = self.e.library

    def test_desktop_cli_gateway_match(self):
        brief = dict(layout="portrait", segments=[dict(frames=928, counts=3, text="这种方法已经通过验证")])
        result = plan(self.lib, brief)
        self.assertTrue(result["chosen"])
        self.assertTrue(result["single"])
        self.assertIn("01-B:claim-into-container", [x["unitId"] for x in result["alternatives"][0]])
        desk = Desktop(self.p.path.parent.parent)
        self.addCleanup(desk.close)
        self.assertEqual(result, desk.api("planMotion", dict(brief=brief)))
        self.assertEqual(result, self.e.call("aqin_plan_motions", dict(brief=brief))["data"])
        raw = subprocess.check_output([sys.executable, "-m", "aqin2", "--project", str(self.p.path),
            "motion", "plan", "--json", "-"],input=json.dumps(dict(brief=brief)).encode())
        self.assertEqual(result,json.loads(raw)["data"])

    def test_mixed_and_rejection(self):
        a = dict(frames=928,counts=3,unitId="01-B:claim-into-container")
        b = dict(frames=180,unitId="06-A:basic-keyword")
        brief = dict(layout="portrait",segments=[a,b])
        route = plan(self.lib,brief)
        self.assertIsNone(route["single"])
        self.assertEqual(route["mixed"]["items"][-1]["endFrame"],1108)
        self.assertEqual(plan(self.lib,dict(brief,stylePolicy="single"))["status"],"blocked")
        for change in [dict(counts=4),dict(phases=["other"]),dict(frames=1)]:
            self.assertEqual(plan(self.lib,dict(brief,segments=[dict(a,**change)]))["status"],"blocked")
        self.assertEqual(plan(self.lib,dict(brief,layout="landscape"))["status"],"blocked")
        self.assertEqual(plan(self.lib,dict(brief,segments=[dict(text="如果拆成三份",frames=1000)]))["status"],"blocked")

    def test_all_dependencies(self):
        from aqin2.designs import lookup
        n=0
        for u in Catalog(self.lib).search():
            for layout,v in u["variants"].items():
                if not (v["minFollowingFrames"] or v["entry"].get("requiresPrevious")
                        or v["exit"].get("requiresNext")):
                    continue
                key = dict(unitId=u["unitId"],layout=layout)
                spec = lookup(self.lib,key)["player"]
                segment = dict(unitId=u["unitId"],frames=spec["duration"],
                               counts={k:b["min"] for k,b in v["cardinality"].items()})
                outcome = plan(self.lib,dict(layout=layout,segments=[segment]))
                self.assertEqual(outcome["chosen"]["items"][0]["chain"], [x["id"] for x in spec["units"]])
                n+=1
        self.assertEqual(n,27)
