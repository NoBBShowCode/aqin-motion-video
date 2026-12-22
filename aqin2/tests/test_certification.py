from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aqin2.catalog import Catalog
from aqin2.certification import validate_pair, approved, engine, record_path
from aqin2.gateway import Refusal
from aqin2.packages import MotionLibrary
from aqin2.storage import Workspace,save


def example(i):
    return dict(revision="rev"+str(i),narration="voice"+str(i),text="t"+str(i),
                labels="titles"+str(i),output="master"+str(i),frames=160,
                replay=12,reviewed="confirmed",visual=["image"+str(i)])


class Approval(unittest.TestCase):
    def test_cross_content_requirements(self):
        a,b = example(0),example(1)
        validate_pair([a,b])
        for key in ("revision","narration","text","labels","output","visual"):
            with self.assertRaises(Refusal):
                validate_pair([a,dict(b,**{key:a[key]})])
        for key in ("replay","frames","reviewed"):
            with self.assertRaises(Refusal):
                validate_pair([a,dict(b,**{key:0})])

    def test_local_layout_scope_and_stale_records(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            lib = MotionLibrary(Workspace(root))
            cat = Catalog(lib)
            uid="01-B:claim-into-container"
            def level(layout):
                return cat.select(uid,3,928,layout=layout)["level"]
            v = cat.unit(uid)[2]["variants"]["portrait"]
            self.assertEqual(level("portrait"),"L2")
            path = record_path(lib.root,uid,"portrait")
            path.parent.mkdir()
            # Synthetic isolated registry for validating cache scope only.
            save(path,dict(schema="aqin-reviewed-motion/2.1", unitId=uid, layout="portrait",
                           engine=engine(v),examples=[example(0),example(1)]))
            self.assertEqual(level("portrait"),"L3")
            self.assertEqual(level("landscape"),"L2")
            self.assertFalse(approved(lib.root, uid, "portrait",dict(v,profileDigest="drift")))
            path.write_bytes(b"bad")
            self.assertEqual(level("portrait"),"L2")
