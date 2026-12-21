from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aqin2.autocut import as_srt, read_srt
from aqin2.brandhouse.proof import SPECS, attach, certified, recheck
from aqin2.director import cut, classify, bind_3d
from aqin2.storage import Workspace
from aqin2.transcribe import to_lines


class AutomaticEpisode(unittest.TestCase):
    def test_levels_and_mutation(self):
        self.assertEqual(set(certified()),set(SPECS))
        unit=dict(unitId="07-A:chapter-02")
        from aqin2.brandhouse import factory, describe, timing
        u=describe("chapter-02")
        t=timing(u)
        unit.update(title=u["title"],entry={},exit={},audio={},intents=["chapter"],
                    cardinality=dict(chapters=dict(min=1,max=1)),minFrames=t["minFrames"],
                    maxFrames=t["maxFrames"],motionWindows=t["protectedMotionWindows"])
        files={"scene.js":factory().encode()}
        attach(unit,files)
        self.assertEqual(recheck(unit,files)["verifiedCounts"],[2,1])
        files[unit["sceneIR"]]+=b" "
        with self.assertRaises(ValueError):
            recheck(unit,files)

    def test_quantity_and_polarity(self):
        self.assertEqual(classify("有三个要点。")[:2],("house",3))
        self.assertEqual(classify("有两种方法。")[:2],("house",2))
        self.assertEqual(classify("开200到400平方的大店")[2],"200到400平方")
        for line in ["不是三个阶段。","要四个步骤吗？","超过40万元","评论区聊聊","有五个阶段","一共有13个方面","第三季度"]:
            self.assertIsNone(classify(line),line)

    def test_full_source_and_holds(self):
        lines=[dict(startFrame=i*168,endFrame=(i+1)*168,text=t) for i,t in enumerate(
            ["大家好","有三个步骤","我先说说背景","第一步选择合适的位置","投资20万元","谢谢大家"])]
        shots=cut(lines,1008,"portrait")
        self.assertEqual([s["kind"] for s in shots],["presenter","house","presenter","chapter","metric","presenter"])
        self.assertEqual("".join(s["text"] for s in shots),"".join(c["text"] for c in lines))
        with TemporaryDirectory() as tmp:
            p=Workspace(tmp).create("A")
            for s in [shots[1],shots[3]]:
                node,ref,_=bind_3d(p,s)
                self.assertEqual(ref["capabilityLevel"],"L3")
                self.assertNotIn("产品卖给谁？",node["props"].values())
                self.assertEqual(node,bind_3d(p,s)[0])
        for a,b in zip(shots,shots[1:]):
            self.assertEqual(a["endFrame"],b["startFrame"])
        self.assertTrue(all(s["kind"] not in ("house","chapter") for s in cut(lines,1008,"landscape")))
        short=[dict(c,startFrame=i*30,endFrame=(i+1)*30) for i,c in enumerate(lines)]
        self.assertEqual(len(cut(short,180,"portrait")),1)

    def test_pause_and_srt(self):
        tokens=[(i*6,t) for i,t in enumerate("关键是选位置，开200到400平方的大店")]
        lines=to_lines(tokens+[(166,"。")],177)
        self.assertNotIn("。",[c["text"] for c in lines])
        self.assertTrue(any("200到400平方" in c["text"] for c in lines))
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"text.srt"
            path.write_text(as_srt(lines),encoding="utf8")
            self.assertEqual(read_srt(path)["lines"],lines)

    def test_no_forced_cut(self):
        lines=[dict(startFrame=0,endFrame=145,text="这几个条件还要看具体情况。")]
        self.assertEqual(cut(lines,150,"portrait")[0]["kind"],"presenter")
