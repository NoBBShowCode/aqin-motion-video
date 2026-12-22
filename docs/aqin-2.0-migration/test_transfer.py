from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import json

from aqin2.catalog import family,definition
from aqin2.storage import Project,read
from transfer import transfer


class Transition(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.plan = self.root/"plan"
        self.plan.mkdir()
        self.dest = self.root/"result"
        v = definition("01-B")["manifest"]["units"][0]["variants"]["portrait"]
        spec = family("01-B",v["selection"])["model"]["units"][v["sceneId"]]
        self.data = dict(fps=60, layout="portrait", selection=v["selection"],
                         end_frame=v["sourceFrames"], scenes=[dict(sceneId=v["sceneId"],
                         sourceBlockSha256=spec["bindings"]["sourceBlockSha256"],
                         texts={"text-01":"春茶到店"})])
        self.file = self.plan/"macro_plan.json"
        self.file.write_text(json.dumps(self.data),encoding="utf8")

    def test_review_only_and_repeated_native_copy(self):
        plan = transfer(self.plan,self.dest)
        self.assertFalse(self.dest.exists())
        result = transfer(self.plan,self.dest,True)
        self.assertEqual(result["mode"],"review-only")
        self.assertEqual(result["input"],plan["input"])
        self.assertEqual(result,transfer(self.plan,self.dest,True))
        directory = self.dest/result["input"]/"result"/"projects"
        p = Project(next(directory.iterdir()))
        self.assertEqual(p.snapshot()["scenes"][0]["nodes"][0]["props"]["title"],"春茶到店")
        dest = self.root/"copy"
        copied = transfer(p.path,dest,True)
        self.assertEqual(copied,transfer(p.path,dest,True))
        self.assertEqual(copied["revisions"],{"rev-0001":"rev-0001"})
        item = dest/copied["input"]/"result"/"project.json"
        item.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"conflict"):
            transfer(p.path,dest,True)
        with self.assertRaisesRegex(ValueError,"overlapping"):
            transfer(p.path,p.path/"copy",True)
        source = p.path/p.snapshot()["editMap"]["source"]["path"]
        source.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError,"identity"):
            transfer(p.path,dest,True)

    def test_refuses_foreign_javascript_or_unknown_drawing(self):
        self.data["scenes"][0]["sourceBlockSha256"] = "0"*64
        self.file.write_text(json.dumps(self.data),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"unmatched"):
            transfer(self.plan,self.dest,True)
        js = self.plan/"extra.js"
        js.write_bytes(b"throw Error('must remain data')")
        with self.assertRaisesRegex(ValueError,"manual review"):
            transfer(self.plan,self.dest,True)
        self.assertFalse(list(self.dest.iterdir()))


if __name__ == "__main__":
    unittest.main()
