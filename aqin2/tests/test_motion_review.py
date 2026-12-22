"""Physical timing, shot handoff and read-only review of rendered frames."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
import unittest

import cv2
import numpy as np

from aqin2.polish import cinema, crew, motion, screening


def episode():
    def scene(i):
        return dict(sceneId=str(i),startFrame=i*90,endFrame=(i+1)*90,
                    nodes=[dict(nodeId="polish",type="component",props=dict(beat=34,pressure=63,travel=0),
                                motionBindings=[dict(type="media-frame",assetId="a"+str(i))])])
    return dict(canvas=dict(fps=60,durationFrames=180,width=96,height=160),
                scenes=[scene(0),scene(1)],assets={k:dict(sha256="same") for k in ("a0","a1")},
                artDirection=dict(director=dict(shots=[dict(camera="order"),dict(camera="proof")])))


class MotionReview(unittest.TestCase):
    def test_seekable_component(self):
        # Run the same functions pinned into the project, without a time-stepped simulation.
        checks = """
          import assert from 'node:assert/strict';
          assert.equal(pressAt(-1,90).ink,false);
          const hit=pressAt(0,90);
          assert.ok(hit.ink && hit.lift===0 && hit.impulse>pressAt(0,20).impulse);
          assert.ok(pressAt(-2,90).lift>pressAt(-1,90).lift && pressAt(1,90).lift>0);
          assert.ok(pressAt(19,90).ink && pressAt(19,90).impulse===0);
          assert.deepEqual(pressAt(0,90),hit);
          const near=dollyAt(42,34,100,.78),far=dollyAt(42,34,100,3);
          assert.ok(near.scale>far.scale && Math.abs(near.dx)>Math.abs(far.dx));
          assert.equal(dollyAt(32,34,0,1).scale,1);
          const wide={naturalWidth:1600,naturalHeight:900},tall={naturalWidth:450,naturalHeight:800};
          for(const items of [[wide,wide],[wide,tall],[wide,wide,tall],[wide,tall,tall,wide,tall]]){
            for(const gap of [6,16]){
              const rects=productGrid(items,gap);
              const {dx,scale}=dollyAt(98,44,100,1.5);
              for(const [i,r] of rects.entries()){
                assert.ok(Math.abs(r.b/r.l-items[i].naturalWidth/items[i].naturalHeight)<1e-6);
                const x=270+dx+(r.x-270)*scale,y=523+(r.y-523)*scale;
                assert.ok(x>=0&&x+r.b*scale<=540&&y>285&&y+r.l*scale<=750);
              }
            }
          }
          assert.equal(productGrid([wide,wide],12)[0].x,productGrid([wide,wide],12)[1].x);
          const x=Array.from({length:29},(_,j)=>j<14?curtainX(76+j,90,false):curtainX(j-14,90,true));
          assert.ok(x.every((v,i)=>!i||v<x[i-1]));
          for(const v of x.slice(13,15))assert.ok(v+20<0 && v+783*Math.cos(.105)-960*Math.sin(.105)>540);
        """
        subprocess.run(["node","--input-type=module"],input=cinema.MODULE.read_bytes()+checks.encode(),check=True)

    def test_component_bounds(self):
        with TemporaryDirectory() as name:
            class Project:
                path = Path(name)
            (Project.path/"scenes").mkdir()
            for field in ("pressure","travel","spread"):
                with self.assertRaisesRegex(ValueError,field):
                    cinema.mount(Project,dict(duration=90,kind="product"),{"a":"标题",field:101},[])

    def test_cut_uses_resolved_media(self):
        def shot(kind,key):
            return dict(camera=kind,startFrame=0,endFrame=160,slots=[(key,0)])
        for prev,cur,expected in [
            (shot("order","a"),shot("proof","b"),True),
            (shot("order","a"),shot("proof","a"),False),
            (shot("order","a"),shot("product","b"),False),
            (shot("order","a"),shot(None,"b"),False),
        ]:
            crew.join_cut(prev,cur,True)
            self.assertEqual(bool(prev.get("exitWipe")),expected)
            self.assertEqual(bool(cur.get("enterWipe")),expected)

    def test_different_source_in_same_video(self):
        a = dict(camera="order",slots=[("cutaway1",0)],startFrame=0,endFrame=180,exitWipe=True)
        b = dict(camera="proof",slots=[("cutaway2",180)],startFrame=180,endFrame=360,enterWipe=True)
        assets = {k:dict(sha256="same") for k in ("cutaway1","cutaway2")}
        crew.join_cut(a,b,True,assets)
        self.assertFalse(a.get("exitWipe") or b.get("enterWipe"))
        assets["cutaway2"]["sha256"]="different"
        crew.join_cut(a,b,True,assets)
        self.assertTrue(a["exitWipe"] and b["enterWipe"])

    def test_plan_uses_live_nodes_and_never_marks_review_complete(self):
        s=episode()
        s["scenes"][1]["nodes"][0]["props"]["beat"]=27
        before=deepcopy(s)
        plan=motion.plan(s)
        self.assertEqual(before,s)
        self.assertEqual(plan["humanReview"],"pending")
        self.assertEqual(plan["shots"][1]["beat"],117)
        self.assertEqual(plan["shots"][1]["handoff"]["mode"],"subject")
        self.assertEqual([w["kind"] for w in plan["windows"]],["open","beat","cut","beat","end"])
        s["artDirection"]["director"]["shots"][0]["exitWipe"]=True
        self.assertEqual(motion.plan(s)["shots"][1]["handoff"]["mode"],"unpaired")
        del s["artDirection"]
        self.assertEqual(motion.plan(s)["shots"][1]["handoff"]["mode"],"subject")

    def test_all_sounds_land_on_review_windows_even_when_simultaneous(self):
        state=episode()
        state["scenes"][1]["anchors"]=[dict(cueId="fx2",frame=102),dict(cueId="fx3",frame=106)]
        state["audioPlan"]=dict(soundEvents=[
            dict(eventId="a",boundSceneId="1",boundTrackAnchor="fx2"),
            dict(eventId="b",outputFrame=102),dict(eventId="c",outputFrame=179)])
        before=deepcopy(state)
        result=motion.plan(state)
        self.assertEqual(state,before)
        self.assertEqual(result["soundEvents"],3)
        windows={w["frame"]:w for w in result["windows"]}
        self.assertEqual([e["eventId"] for e in windows[102]["sounds"]],["a","b"])
        self.assertEqual(windows[106]["anchors"],["fx3"])
        self.assertEqual(windows[179]["sounds"][0]["eventId"],"c")
        self.assertEqual(len(windows),len(result["windows"]))

    def test_scan_off_cue_and_last_frame(self):
        state=episode()
        state["scenes"][-1]["endFrame"]=state["canvas"]["durationFrames"]=400
        scan=screening.MotionScan(state)
        self.assertFalse(any(w["start"]<=270<w["end"] for w in scan.report["windows"]))
        for f in scan.points:
            scan.feed(f,np.full((160,96,3),255 if f in (270,399) else 111,np.uint8))
        result=scan.finish()
        self.assertEqual(result["framesChecked"],400)
        self.assertEqual([r["start"] for r in result["alerts"] if r["code"]=="light"],[270,399])
        self.assertTrue(any(w["kind"]=="alert" and w["frame"]==270 for w in result["windows"]))
        self.assertTrue(any(w["frame"]==399 and w["alerts"] for w in result["windows"]))

    def test_custom_instructions_use_live_subject(self):
        state=episode()
        shots=state["artDirection"]["director"]["shots"]
        shots[0]["camera"]="dial"
        shots[1]["camera"]="ledger"
        state["scenes"][0]["nodes"][0]["props"].update(a="机械表",travel=35)
        a,b=motion.plan(state)["shots"]
        self.assertIn("机械表",a["focus"])
        self.assertNotEqual(a["action"],b["action"])
        self.assertIn("金额",b["action"])

    def test_visible_pulse_versus_ordinary_cut(self):
        s=episode()
        scan=screening.MotionScan(s)
        for f in sorted(scan.points):
            tone = 0 if 87<=f<90 else 227 if f==36 else 55 if f<90 else 153
            scan.feed(f,np.full((160,96,3),tone,np.uint8))
        result=scan.finish()
        self.assertEqual([(r["code"],r["start"],r["end"]) for r in result["alerts"]],
                         [("pulse",36,37),("dark",87,90)])
        self.assertEqual(result["windows"][2]["alerts"],[1])
        self.assertEqual(result["framesChecked"],len(scan.points))
        self.assertTrue(result["framesChecked"]<sum(w["end"]-w["start"] for w in result["windows"]))
        json.dumps(result,allow_nan=False)
        scan.steps.pop(35)
        with self.assertRaisesRegex(ValueError,"缺帧"):
            scan.finish()

    def test_clip_and_bad_dimensions(self):
        s=episode()
        with TemporaryDirectory() as root:
            path=Path(root)/"sample.avi"
            writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*"MJPG"),60,(96,160))
            try:
                for f in range(180):
                    writer.write(np.full((160,96,3),55 if f<90 else 153,np.uint8))
            finally:
                writer.release()
            report=screening.review_cut(s,path)
            self.assertFalse(report["motionReview"]["alerts"])
            self.assertEqual(report["frames"],180)
            s["canvas"]["height"]=192
            with self.assertRaisesRegex(ValueError,"尺寸"):
                screening.review_cut(s,path)

    def test_playback_notes_and_rendered_products(self):
        root=Path(__file__).resolve().parents[2]
        script=runpy.run_path(str(root/".agents/skills/aqin-motion-polish/scripts/screen.py"))
        with TemporaryDirectory() as folder:
            page,clip=Path(folder)/"watch.html",Path(folder)/"clip.mp4"
            subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","testsrc2=s=96x160:r=60",
                            "-frames:v","180","-c:v","libx264","-pix_fmt","yuv420p",str(clip)],check=True)
            report=screening.review_cut(episode(),clip)
            report.update(fps=60,files={"video":script["digest"](clip)})
            script["write_watch"](page,report,clip)
            subprocess.run(["node",str(root/"aqin2/tests/motion-review.mjs"),page.as_uri()],
                           check=True,cwd=root,timeout=90)
