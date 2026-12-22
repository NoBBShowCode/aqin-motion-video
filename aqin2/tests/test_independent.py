"""Exercise the whole native path, including a committed edit and a fresh workspace handle."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from aqin2.autocut import as_srt, new_episode
from aqin2.delivery import submit_export
from aqin2.host import Desktop, schemas
from aqin2.jobs import JobCenter
from aqin2.storage import Workspace, read
from aqin2.studio import change


class Independent(unittest.TestCase):
    def test_polish_with_audio(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            clip = root / "source.mp4"
            srt = root / "script.srt"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            "color=s=320x180:r=30", "-f", "lavfi", "-i",
                            "sine=frequency=360:sample_rate=48000", "-t", "3",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
                            "-color_trc", "bt709", "-color_primaries", "bt709", "-color_range",
                            "tv", "-c:a", "aac", str(clip)], check=True)
            srt.write_text(as_srt([dict(startFrame=0, endFrame=170, text="咖啡店收到订单")]), encoding="utf8")
            desktop = Desktop(root)
            try:
                p = desktop.ws.create("原生带声验证")
                state = new_episode(p, dict(polish=True, noMusic=True), dict(voice=clip, srt=srt))
                self.assertEqual(state["designRefs"][0]["unitId"], "07-P:receipt")
                p.draft(state, base=None)
                first = p.accept()
                fields = schemas(p, p.snapshot())
                p.edit(lambda doc: change(p, doc, dict(kind="set", sceneId="s001",
                              nodeId="polish", prop="props.beat", value=43), fields))
                revision = p.accept()
                self.assertNotEqual(first, revision)
                project_id = p.info["projectId"]
            finally:
                desktop.close()
            reopened = Workspace(root).open(project_id)
            self.assertEqual(reopened.info["headRevision"], revision)
            with JobCenter(reopened) as queue:
                result = queue.wait(submit_export(queue), timeout=480)
                self.assertEqual(result["status"], "completed", result.get("error"))
                data = result["completed"]["deliver"]
                receipt = read(Path(data["receipt"]))
                self.assertEqual(receipt["revisionId"], revision)
                self.assertEqual(receipt["verification"]["status"], "verified")
                self.assertGreater(receipt["audio"]["samples"], 0)
                self.assertIn(43, [s["outputFrame"] for s in receipt["audio"]["sounds"]])
                self.assertTrue(Path(data["playback"]).is_file())
