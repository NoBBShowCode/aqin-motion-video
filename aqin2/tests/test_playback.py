import unittest
from pathlib import Path
from unittest.mock import patch

from aqin2.delivery import preview_mix
from aqin2.host import Desktop
from aqin2.media import prepare
from aqin2.storage import canonical, sha
from aqin2.tests.fixture import build


class Playback(unittest.TestCase):
    def test_mix_reuse_needs_matching_cues_plan_and_audio_bytes(self):
        project,_=build(self)
        state=project.snapshot()
        root=project.path/"exports"/"rev-0001-demo"
        (root/"audio").mkdir(parents=True)
        audio=root/"audio/mix.wav"
        audio.write_bytes(b"original")
        events=[dict(outputFrame=35)]
        audit=canonical(dict(soundEvents=events))
        (root/"review-report.json").write_bytes(audit)
        receipt=dict(projectId=state["projectId"],verification=dict(status="verified"),
                     revisionId=state["revisionId"],revisionSha256=sha(canonical(state)),auditSha256=sha(audit),
                     audio=dict(recipe=dict(fileSha256={"mix.wav":sha(audio.read_bytes())})))
        (root/"delivery-receipt.json").write_bytes(canonical(receipt))
        self.assertEqual(preview_mix(project,state,events),audio)
        self.assertIsNone(preview_mix(project,state,[dict(outputFrame=36)]))
        self.assertIsNone(preview_mix(project,dict(state,audioPlan={}),events))
        audio.write_bytes(b"changed")
        self.assertIsNone(preview_mix(project,state,events))

    def test_preview_clips_source_ranges_without_restarting_media(self):
        project,_=build(self)
        state=project.snapshot()
        for key in ("clip","speaker"):
            path=project.path/"assets"/(key+".mp4")
            path.write_bytes(key.encode())
            state["assets"][key]=dict(path="assets/"+path.name,sha256=sha(path.read_bytes()))
        state["editMap"]["kept"]=[
            dict(editedStartFrame=0,editedEndFrame=30,sourceStartFrame=5),
            dict(editedStartFrame=30,editedEndFrame=120,sourceStartFrame=80)]
        scene,other=state["scenes"]
        scene["nodes"][0]["motionBindings"]=[
            dict(type="media-frame",assetId="clip",trimStartFrame=100,inFrame=10,outFrame=35),
            dict(type="presenter-window",assetId="speaker")]
        other["nodes"].append(dict(type="media-frame",assetId="unused"))
        def extract(path,directory,start,stop,color):
            return [(i,directory/str(i)) for i in range(start,stop)]
        with patch("aqin2.media.extract",side_effect=extract), patch("aqin2.media.color_management.image_plan"):
            def indices(**kwargs):
                spec,_,_=prepare(project,state,project.path,**kwargs)
                return {k:list(map(int,a["frames"])) for k,a in spec["assets"].items()}
            self.assertEqual(indices(interval=(28,37)),dict(clip=list(range(118,125)),speaker=[33,34,*range(80,87)]))
            self.assertEqual(indices(still=31),dict(clip=[121],speaker=[81]))

    def test_proxy_is_cached_and_never_overwrites_master(self):
        project,_=build(self)
        desktop=Desktop(project.path.parents[1])
        self.addCleanup(desktop.close)
        master=project.path/"exports"/"rev-0001-demo"/"video.mp4"
        master.parent.mkdir(parents=True)
        master.write_bytes(b"master")
        query=dict(pid=project.info["projectId"],id=master.parent.name,file=master.name,play="1")
        def transcode(source,destination):
            self.assertEqual(source,master)
            self.assertNotEqual(destination,master)
            self.assertEqual(destination.parent,Path(desktop.temp.name))
            destination.write_bytes(b"playable")
        with patch("aqin2.host.make_playback",side_effect=transcode) as run:
            self.assertEqual(desktop.media(query).read_bytes(),b"playable")
            self.assertEqual(desktop.media(query).read_bytes(),b"playable")
            run.assert_called_once()
        self.assertEqual(master.read_bytes(),b"master")
