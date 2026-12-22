"""Studio Gate 0: isolated synthetic projects, never the author's workspace."""
from copy import deepcopy
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
import wave

from aqin2 import audio, studio
from aqin2.autocut import bind_music
from aqin2.gateway import Refusal, apply_ops
from aqin2.live import LiveCache, build_proxy, read_detail, spans
from aqin2.media import render_spec
from aqin2.storage import asset_sha, canonical, sha
from aqin2.tests.fixture import build
from aqin2.tests.test_edges import STAMP, MODULE


class StudioContract(unittest.TestCase):
    def setUp(self):
        self.p,self.engine=build(self)
        self.scope=self.engine.scope()

    def test_cached_read_is_never_delivery_authority(self):
        original=self.p.snapshot(interactive=True)
        asset=self.p.path/original["assets"]["voice"]["path"]
        stat=asset.stat()
        data=bytearray(asset.read_bytes())
        data[-1]^=1
        asset.write_bytes(data)
        os.utime(asset,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        self.assertNotEqual(asset_sha(asset),original["assets"]["voice"]["sha256"])
        with self.assertRaisesRegex(ValueError,"asset identity"):
            self.p.snapshot()

    def test_subtitle_upgrade_is_explicit_and_reversible(self):
        self.p.edit(lambda s:s["scenes"][0]["nodes"][-1].update(color="#102246"))
        rid=self.p.accept()
        state=self.p.snapshot()
        self.assertNotIn("runtimeCompat",render_spec(state))
        studio.change(self.p,state,dict(kind="upgradeRuntime",sceneId="s1"),{})
        self.assertEqual(render_spec(state)["runtimeCompat"],2)
        self.assertEqual(state["scenes"][0]["nodes"][-1]["color"],"#FFFFFF")
        changed=apply_ops(self.p,state,self.scope,["s1"],[
            dict(op="set",nodeId="sub",sceneId="s1",prop="color",value="#FFFF00FF")])
        self.assertEqual(changed["scenes"][0]["nodes"][-1]["color"],"#FFFF00FF")
        self.assertEqual(self.p.snapshot(rid)["scenes"][0]["nodes"][-1]["color"],"#102246")

    def test_transform_cannot_bypass_a_position_lock(self):
        with self.assertRaisesRegex(Refusal,"locked"):
            apply_ops(self.p,self.p.snapshot(),self.scope,["s1"],[
                dict(op="set",nodeId="sub",sceneId="s1",prop="transformOverride.dy",value=40)])

    def test_nested_props_child_locks_and_reset(self):
        gradient=dict(angle=90,stops=[dict(offset=0,color="#000000"),dict(offset=1,color="#FFFFFF")])
        meta=dict(componentId="stamp",version="2",editablePropsSchema=dict(ink=dict(type="gradient")),
                  subObjects=[dict(id=k,kind="shape",label=k,groupParent=None,
                                   editableProps=["ink"] if k=="left" else [],
                                   capabilities=dict(move=True,scale=True,rotate=False,replaceAsset=False),
                                   auditPolicy="allow-bleed") for k in ("left","right")])
        module=b"export const meta="+canonical(meta)+b";\n"+MODULE.split(b"\n",1)[1]+b"\nexport function getInteractiveBounds(){return []}"
        path=self.p.path/STAMP["component"]
        path.parent.mkdir()
        path.write_bytes(module)
        self.p.edit(lambda state:state["scenes"][0]["nodes"].append(
            dict(STAMP,componentSha256=sha(module),props=dict(ink=gradient))))
        rid=self.p.accept()
        state=self.p.snapshot()
        def operation(sub,prop,value):
            return dict(op="set",sceneId="s1",nodeId="stamp",subObjectId=sub,prop=prop,value=value)
        def commit(*ops):
            return apply_ops(self.p,state,self.scope,["s1"],list(ops))["scenes"][0]["nodes"][-1]
        path="props.ink.stops.0.color"
        color=operation("left",path,"#0123AB80")
        self.assertEqual(commit(color)["props"]["ink"]["stops"][0]["color"],"#0123AB80")
        for invalid in (operation("right",path,"#112233"),operation("left","props.ink.angle",False),
                        operation("right","transformOverride.rotationDeg",5),operation("right","hidden",1),
                        operation("left","props.ink.__proto__.color","red")):
            with self.assertRaises(Refusal):
                commit(invalid)
        lock=dict(kind="lock",sceneId="s1",nodeId="stamp",subObjectId="left")
        self.p.edit(lambda s:studio.change(self.p,s,lock,{}))
        rid=self.p.accept()
        state=self.p.snapshot()
        for op in [color,operation(None,path,"#ABCDEF"),operation("left","hidden",True),
                   operation(None,"transformOverride",dict(dx=2))]:
            with self.assertRaisesRegex(Refusal,"locked"):
                self.engine.patch(rid,["s1"],[op])
        right=operation("right","transformOverride.dy",40)
        self.engine.patch(rid,["s1"],[right])
        self.assertEqual(commit(right)["subObjectOverrides"]["right"]["transformOverride"],dict(dy=40))
        self.assertNotIn("transformOverride",commit(right,operation("right","transformOverride",None))["subObjectOverrides"]["right"])
        self.assertIn("subObjects",self.engine.context()["scenes"][0]["nodes"][-1])

    def test_track_modes_and_source_slice(self):
        self.assertEqual(bind_music(self.p,{},dict(keepMix=True),{},120)["mode"],"embedded-in-source-mix")
        self.assertEqual(bind_music(self.p,{},dict(noMusic=True),{},120)["mode"],"none")
        state=self.p.snapshot()
        self.assertEqual(audio.music_mode(state),"track")
        state["audioPlan"]["music"]=dict(mode="none")
        state["artDirection"]=dict(director=dict(audio="source mix"))
        old=deepcopy(state)
        self.assertEqual(audio.music_mode(state),"embedded-in-source-mix")
        self.assertEqual(old,state)
        edit=state["editMap"]
        edit.update(editedFrames=59,kept=[
            dict(sourceStartSample=800,sourceEndSample=16000),
            dict(sourceStartSample=48000,sourceEndSample=80000)])
        cache=LiveCache(self.p.path.parents[1])
        self.addCleanup(cache.close)
        tracks=cache.tracks(self.p,state,[])
        self.assertEqual(len(tracks),1)
        raw=audio.pcm(self.p.path/edit["source"]["path"])
        with wave.open(str(cache.resolve(tracks[0]["file"]))) as f:
            self.assertEqual(f.readframes(48000),raw[3200:64000]+raw[192000:320000])

    def test_short_gop_index_and_real_decode(self):
        self.assertEqual(list(spans([(400,410),(2,310),(300,400)])),[(2,302),(302,410)])
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            source=folder/"source.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=120x90:r=30",
                            "-t","2","-c:v","libx264","-colorspace","bt709","-color_trc","bt709",
                            "-color_primaries","bt709","-color_range","tv",str(source)],check=True)
            low,hd=folder/"low.mjpg",folder/"full.idx"
            build_proxy(source,asset_sha(source),61,70,low,hd)
            self.assertEqual(low.read_bytes().count(b"\xff\xd9"),9)
            for frame in range(61,70):
                self.assertTrue(read_detail(hd,frame,70).startswith(b"\xff\xd8"))
            self.assertEqual(read_detail(hd,62,70),read_detail(hd,63,70))
            self.assertNotEqual(read_detail(hd,61,70),read_detail(hd,62,70))

    def test_edit_reopen_and_verified_delivery(self):
        import numpy as np
        from aqin2.host import Desktop
        from aqin2.storage import read
        ws=self.p.path.parents[1]
        pid=self.p.info["projectId"]
        d=Desktop(ws)
        try:
            rid="rev-0001"
            def change(kind,**fields):
                nonlocal rid
                result=d.api("edit",dict(pid=pid,rid=rid,kind=kind,sceneId="s1",**fields))
                rid=result["state"]["revisionId"]
            change("upgradeRuntime")
            change("set",nodeId="sub",prop="color",value="#FFFF00")
            change("set",nodeId="card-0",prop="transformOverride",value=dict(dy=40))
            self.assertEqual(rid,"rev-0004")
            d.api("undo",dict(pid=pid,rid=rid))
            d.api("redo",dict(pid=pid,rid=self.p.info["headRevision"]))
        finally:
            d.close()
        d=Desktop(ws)
        self.addCleanup(d.close)
        state=d.api("open",dict(pid=pid))["state"]
        nodes=state["scenes"][0]["nodes"]
        self.assertEqual(nodes[-1]["color"],"#FFFF00")
        self.assertEqual(nodes[0]["transformOverride"],dict(dy=40))
        self.assertEqual(nodes[0]["tracks"],self.p.snapshot("rev-0001")["scenes"][0]["nodes"][0]["tracks"])
        job=d.api("export",dict(pid=pid,rid=state["revisionId"]))["job"]
        result=d.center(pid).wait(job,timeout=180)
        self.assertEqual(result["status"],"completed",result["error"])
        delivered=result["completed"]["deliver"]
        receipt=read(Path(delivered["receipt"]))
        self.assertEqual(receipt["verification"]["status"],"verified")
        self.assertEqual(receipt["revisionId"],state["revisionId"])
        raw=subprocess.check_output(["ffmpeg","-v","error","-xerror","-i",delivered["video"],
                    "-an","-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
        frames=np.frombuffer(raw,dtype=np.uint8).reshape(120,640,360,3)
        def yellow(frame):
            r,g,b=frames[frame,490:570,50:260,:].transpose(2,0,1)
            return np.count_nonzero((r>190)&(g>190)&(b<125))
        self.assertGreater(yellow(45),5)
        self.assertEqual(yellow(105),0)
        # The first card moves down 40 px only in s1, revealing the background.
        self.assertGreater(int(frames[45,35,100,2]),int(frames[105,35,100,2])+10)
