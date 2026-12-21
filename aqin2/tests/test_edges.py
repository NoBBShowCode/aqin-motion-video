from pathlib import Path
import os
import subprocess
import tempfile
import unittest
import zipfile

from aqin2.legacy import ROOT, evidence
from aqin2.packages import MotionLibrary, bundle, check_editable, viewport
from aqin2.storage import Workspace, Project, Timeline, canonical, sha
from aqin2.tests.test_packages import sample

MODULE = b"""export const meta={componentId:'stamp',version:'1',editablePropsSchema:{}};
export function mount(el){el.style.backgroundColor='blue'}
export function renderAt(){}
export function getSemanticBounds(){return [{id:'square',semanticRole:'foreground-card',
box:{left:0,top:0,width:40,height:40}}]}"""
STAMP = dict(type="component", nodeId="stamp", semanticRole="foreground-card",
             component="scenes/test/component.mjs", componentSha256=sha(MODULE),
             props={}, x=150,y=410,width=40,height=40)


def state(project, frames=36):
    original = project.path / "source/talk.wav"
    original.write_bytes(b"test")
    obj = sample(["任务甲","任务乙"])
    ev = evidence.from_text("分工", [dict(start=0,end=2)])
    obj["scenes"][0].update(ownershipRefs=[ev["units"][0]["id"]], endFrame=frames)
    obj["canvas"]["durationFrames"] = frames
    obj.update(contentEvidence=ev,editMap=Timeline.create(project.ingest(original,source=True),frames).data)
    return obj


class Edges(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.ws=Workspace(d.name)
        self.project=self.ws.create("验证")
        self.obj=state(self.project)

    def test_link(self):
        alias=self.ws.root/"alias"
        if os.name=="nt":
            subprocess.run(["powershell.exe","-NoProfile","-Command",
                            "New-Item -ItemType Junction -Path $env:AQ_ALIAS -Target $env:AQ_TARGET | Out-Null"],
                           env=dict(os.environ,AQ_ALIAS=str(alias),AQ_TARGET=str(self.project.path)),
                           check=True,encoding="utf-8")
            self.addCleanup(alias.rmdir)
        else:
            alias.symlink_to(self.project.path,target_is_directory=True)
        p=Project(alias)
        p.draft(self.obj,base=None)
        self.assertEqual(p.snapshot(p.accept())["revisionId"],"rev-0001")

    def test_local_module_moved_into_subtitle(self):
        path=self.project.path/STAMP["component"]
        path.parent.mkdir()
        path.write_bytes(MODULE)
        self.obj["scenes"][0]["nodes"].extend([
            dict(nodeId="sub",type="subtitle-layer",text="分工",semanticRole="subtitle-safe-zone",
                 x=100,y=400,width=150,height=60),STAMP])
        self.project.draft(self.obj,base=None)
        rid=self.project.accept()
        report=self.project.audit()
        hits=[i for i in report["issues"] if i["nodeId"]=="square" and i.get("targetId")=="sub"]
        self.assertEqual((len(hits),hits[0]["revisionId"],hits[0]["box"]["left"]),(36,rid,150))
        path.write_bytes(MODULE+b" ")
        with self.assertRaisesRegex(ValueError,"component identity"):
            self.project.audit()

    def test_l3_custom_module(self):
        a,b=sample(["A","B"]),sample(["C","D","E"])
        for obj in (a,b):
            obj["scenes"][0]["nodes"].append(STAMP)
        self.assertEqual(check_editable(a,b,{STAMP["component"]:MODULE})["level"],"L3")
        with self.assertRaisesRegex(ValueError,"component identity"):
            check_editable(a,b,{STAMP["component"]:b"bad"})

    def test_viewport_and_archive(self):
        self.assertEqual(viewport({"width":-1},{"canvas":{"width":400,"height":240}})["width"],400)
        self.assertEqual(viewport({},{"height":9999,"width":640})["width"],360)
        path=self.ws.root/"任意名称.zip"
        files={"motion.md":b"notes","preview.html":b"""<script>window.renderAt=f=>{
          if(innerWidth!==432||innerHeight!==216)throw Error('viewport');
          document.body.textContent=f}</script>"""}
        with zipfile.ZipFile(path,"w") as z:
            z.writestr("manifest.json",canonical(bundle(dict(title="Test",canvas=dict(width=432,height=216)),files)))
            for k,v in files.items():
                z.writestr(k,v)
        self.assertEqual(MotionLibrary(self.ws).ingest(path)["card"]["capability"]["level"],"L2")

    def test_git_hygiene(self):
        if (ROOT/".git").exists():
            ignored = ["aqin2/work/report.log", "aqin2/tmp123/frames", "aqin2/.pytest_cache/v/cache",
                       "projects/example/.aqin/engine.sqlite", "projects/example/.aqin/grant.json"]
            required = ["aqin2/brandhouse/verified.json", "aqin2/commerce/verified.json",
                        "aqin2/commerce/covers/offer.jpg"]
            result = subprocess.run(["git", "check-ignore", "--no-index", *ignored, *required],
                                    cwd=ROOT, check=True, encoding="utf-8", capture_output=True)
            self.assertCountEqual(result.stdout.splitlines(), ignored)
