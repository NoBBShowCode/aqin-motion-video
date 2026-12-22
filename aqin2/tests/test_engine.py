import json
from pathlib import Path
import subprocess
import sys
import unittest

from aqin2.gateway import Engine, Refusal, grant
from aqin2.core import ROOT, digest, export_project
from aqin2.packages import export_motion
from aqin2.storage import canonical, read
from aqin2.tests.fixture import build, patch


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.p,self.engine=build(self)

    def test_scope_locks_evidence_fingerprint(self):
        p,e=self.p,self.engine
        context=e.context()
        self.assertEqual(context["sceneIds"],["s1"])
        self.assertEqual(context["assets"],["bgm"])
        self.assertEqual(context["transcript"][0]["text"],"甲")
        self.assertNotIn("nodes",context["scenes"][1])
        self.assertTrue(context["scenes"][1]["readOnly"])
        for req,code in [(patch(sid="s2"),"out-of-scope"),
                         (patch("tracks.x",[dict(frame=0,value=100)],"sub"),"locked"),
                         (patch("ownershipRefs",[],None),"invalid-evidence"),
                         (patch("assetId","voice"),"asset-not-authorized"),
                         (dict(patch(),fingerprint="wrong"),"fingerprint-mismatch")]:
            self.assertEqual(e.call("aqin_propose_draft_patch",req)["error"]["code"],code)
        self.assertFalse(p.info["activeDrafts"])
        draft=e.patch(**patch(),fingerprint=context["fingerprint"])["draftId"]
        with self.assertRaisesRegex(ValueError,"Engine.accept"):
            p.accept(draft)
        path=p.path/"drafts"/(draft+".json")
        data=read(path)
        data["state"]["locks"]=[]
        path.write_bytes(canonical(data))
        self.assertEqual(e.call("aqin_check_draft",dict(draftId=draft))["error"]["code"],
                         "untrusted-external-mutation")
        (p.path/"revisions/rev-0001.json").write_text("{",encoding="utf-8")
        self.assertEqual(e.call("aqin_propose_draft_patch",patch())["error"]["code"],
                         "untrusted-external-mutation")

    def test_concurrent_human_and_restore(self):
        p,e=self.p,self.engine
        p.edit(lambda s:s["scenes"][0]["nodes"][0].update(text="人工"))
        p.accept()
        draft=e.patch(**patch())
        self.assertTrue(draft["stale"])
        err=e.call("aqin_check_draft",dict(draftId=draft["draftId"]))["error"]
        self.assertEqual((err["code"],err["preferred"]),("scene-conflict","human"))
        change=err["diff"][0]["changes"][0]
        self.assertEqual((change["human"],change["draft"]),("人工","改后"))
        with self.assertRaisesRegex(Refusal,"scene-conflict"):
            e.accept(draft["draftId"])
        def current():
            return p.snapshot()["scenes"][0]["nodes"][0]["text"]
        self.assertEqual(current(),"人工")
        self.assertEqual((p.undo(),current()),("rev-0003","任务甲"))
        self.assertEqual((p.redo(),current()),("rev-0004","人工"))
        self.assertEqual((p.restore("rev-0001"),current()),("rev-0005","任务甲"))

    def test_disjoint_rebase_and_grant_expiry(self):
        p,e=self.p,self.engine
        draft=e.patch(**patch())
        p.edit(lambda s:s["scenes"][1]["nodes"][0].update(text="人工"))
        p.accept()
        self.assertTrue(e.accept(draft["draftId"])["rebased"])
        self.assertEqual([s["nodes"][0]["text"] for s in p.snapshot()["scenes"]],["改后","人工"])
        grant(p,["s2"])
        with self.assertRaisesRegex(Refusal,"out-of-scope"):
            e.patch(**patch())
        grant(p,["s1"])
        did=e.patch(**dict(patch(),baseRevisionId="rev-0003"))["draftId"]
        grant(p,["s2"])
        with self.assertRaisesRegex(Refusal,"grant-expired"):
            e.check(did)

    def test_circuit_breaker_and_location(self):
        p,e=self.p,self.engine
        for request,reason in [(patch("y",495,"sub"),"locked"),(patch("voice","replace"),"original-audio-protected"),
                               (patch(),"budget-limit")]:
            trial=e.try_repair(reason,budget=0 if reason=="budget-limit" else 3,estimatedCost=1,**request)
            self.assertEqual((trial["status"],trial["reason"]),("human-review",reason))
        def attempt(y):
            return Engine(p.path).try_repair("subtitle",budget=10,estimatedCost=1,**patch("y",y))
        one=attempt(490)
        self.assertEqual(one["status"],"retry")
        hit=one["report"]["issues"][0]
        self.assertEqual([hit[k] for k in ("kind","sceneId","nodeId","targetId","frame")],
                         ["occlusion","s1","card-0","sub",0])
        self.assertEqual(attempt(500)["reason"],"round-limit")
        self.assertEqual(attempt(10)["status"],"human-review")
        self.assertEqual(len(p.info["activeDrafts"]),2)
        self.assertEqual(p.info["headRevision"],"rev-0001")

    def test_protected_window(self):
        p,e=self.p,self.engine
        p.edit(lambda s:s["scenes"][0].update(protectedMotionWindows=[dict(startFrame=0,endFrame=70)]))
        draft=e.patch(**dict(patch(),baseRevisionId=p.accept()))
        self.assertEqual(e.call("aqin_check_draft",dict(draftId=draft["draftId"]))["error"]["code"],
                         "insufficient-action-duration")

    def test_search_explanations_capacity_and_import(self):
        e=self.engine
        inventory=e.search()
        self.assertEqual((inventory["total"],len({r["packageId"] for r in inventory["results"]})),(75,13))
        self.assertEqual(len([r for r in inventory["results"] if r["packageId"] not in ("07-A","07-B")]),54)
        self.assertEqual(len([r for r in inventory["results"] if r["packageId"]=="07-B" and r["level"]=="L3"]),11)
        ranked=e.search(intentQuery="任务太多，分工后变得有序")
        self.assertIn("分工",ranked["results"][0]["matched"])
        self.assertIn("entry",ranked["results"][0]["dependencies"])
        pick=e.search(intentQuery="#01-B",durationFrames=928,itemCount=3)["results"][0]
        self.assertEqual(pick["mode"],"direct-reuse")
        for result in e.search(tag="#01-B",durationFrames=928,itemCount=5)["results"]:
            self.assertEqual(result["mode"],"ai-adapted")
            self.assertIn("cardinality",result["reasons"])
        path=self.p.path/"import.zip"
        export_motion(path,dict(title="借用",tags=["演示"],units=[dict(unitId="demo",intents=["堆积"])]),
                      {"motion.md":b"reference"},projects=[self.p.path])
        self.assertEqual(e.library.ingest(path)["status"],"imported")
        self.assertEqual(e.search(tag="演示")["results"][0]["source"],"import")

    def test_cli_mcp_all_tools_and_comparison(self):
        p=self.p
        def command(tool,*args,stdin=""):
            result=subprocess.run([sys.executable,"-X","utf8",str(ROOT/"aqin2"/tool),"--project",str(p.path),*args],
                                  cwd=p.path,encoding="utf-8",input=stdin,capture_output=True,timeout=150)
            self.assertEqual(result.returncode,0,result.stderr or result.stdout)
            return [json.loads(line) for line in result.stdout.splitlines()]
        cli,=command("aqin","context","get")
        self.assertEqual(cli["data"],self.engine.context())
        def rpc(i,method,**params):
            req=dict(jsonrpc="2.0",method=method,params=params)
            if i is not None:
                req["id"]=i
            return json.dumps(req,ensure_ascii=False)+"\n"
        def call(i,name,**args):
            return rpc(i,"tools/call",name="aqin_"+name,arguments=args)
        hello=rpc(1,"initialize",protocolVersion="2025-11-25")+rpc(None,"notifications/initialized")
        responses=command("aqin-engine",stdin=hello+rpc(2,"tools/list")+call(3,"get_selection_context")+
                          call(4,"search_motions",tag="#01-B")+call(5,"propose_draft_patch",**patch(sid="s2"))+
                          call(6,"propose_draft_patch",**patch())+
                          call(7,"plan_motions",brief=dict(layout="portrait",segments=[
                              dict(unitId="01-B:claim-into-container",counts=3,frames=960)])))
        self.assertEqual([r["id"] for r in responses],list(range(1,8)))
        self.assertCountEqual([t["name"] for t in responses[1]["result"]["tools"]],
                              ["aqin_get_selection_context","aqin_search_motions","aqin_plan_motions",
                               "aqin_propose_draft_patch","aqin_check_draft","aqin_render_seam_preview"])
        route=responses[6]["result"]["structuredContent"]["data"]["chosen"]
        self.assertEqual(route["items"][0]["unitId"],"01-B:claim-into-container")
        self.assertEqual(responses[2]["result"]["structuredContent"],cli)
        self.assertEqual(responses[3]["result"]["structuredContent"]["data"]["total"],2)
        self.assertTrue(responses[4]["result"]["isError"])
        did=responses[5]["result"]["structuredContent"]["data"]["draftId"]
        _,check,preview=command("aqin-engine",stdin=hello+call(2,"check_draft",draftId=did)+
                                call(3,"render_seam_preview",draftId=did,sceneId="s1",paddingSeconds=.1))
        report=check["result"]["structuredContent"]["data"]
        self.assertTrue(report["ok"])
        self.assertEqual(report["geometryFrames"],120)
        self.assertTrue(all(not r["changedPixels"] for r in report["comparisons"]))
        outcome=preview["result"]["structuredContent"]
        self.assertTrue(outcome["ok"],outcome)
        pair=outcome["data"]
        self.assertEqual((pair["firstFrame"],pair["endFrameExclusive"]),(0,66))
        self.assertNotEqual(digest(Path(pair["before"]["still"])),digest(Path(pair["after"]["still"])))
        for key in ("before","after"):
            export_project.verify(Path(pair[key]["video"]),66,60,360,640,True)
        self.assertEqual(p.info["headRevision"],"rev-0001")
