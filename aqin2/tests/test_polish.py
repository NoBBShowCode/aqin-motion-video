"""End-to-end selection contracts for the built-in real-world editing pass."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic
from unittest import TestCase
from unittest.mock import patch

from aqin2.polish import HOME, UNITS, compile_scene
from aqin2.polish.footage import Pool, save_entry
from aqin2.polish.planner import mark, moment, plan
from aqin2.polish.proof import certified, swatch
from aqin2.polish.public import fetch
from aqin2.storage import Workspace


class Polish(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.project=Workspace(self.root).create("口播测试")

    def photo(self,name,i=1):
        path=self.root/(name+".png")
        path.write_bytes(swatch(i))
        return path

    def shots(self,*texts,uploads=None,**options):
        lines=[dict(startFrame=i*128,endFrame=(i+1)*128,text=t) for i,t in enumerate(texts)]
        section=dict(first=0,last=len(lines),startFrame=0,endFrame=128*len(lines),kind="presenter")
        shots,pool,proofs=plan(self.project,options,uploads or {},dict(lines=lines),[section],[],
                               "portrait",1080,1920)
        self.assertEqual(shots[0]["startFrame"],0)
        self.assertEqual(shots[-1]["endFrame"],128*len(lines))
        for prev,current in zip(shots,shots[1:]):
            self.assertEqual(prev["last"],current["first"])
            self.assertEqual(prev["endFrame"],current["startFrame"])
        for s in shots:
            if "effect" in s:
                self.assertIn(s["effect"],proofs)
                compile_scene(s["effect"],"portrait",s["endFrame"]-s["startFrame"],s["params"],s["slots"])
        return shots,pool

    def test_native_proof_and_source_invalidation(self):
        self.assertEqual(set(certified()),set(UNITS))
        for kind in UNITS:
            self.assertTrue((HOME/"covers"/(kind+".jpg")).read_bytes().startswith(b"\xff\xd8"))
        with patch("aqin2.polish.proof.fingerprint",return_value="different"):
            self.assertFalse(certified())
            self.assertEqual(self.shots("广告带来一笔订单")[0][0]["kind"],"presenter")

    def test_reject_bad_inputs(self):
        for kind,n,props,images in [
            ("album",130,{},[("a",0)]),("proof",130,{},[("a",-2)]),
            ("clock",65,{},[]),("receipt",140,dict(beat=135),[]),
            ("focus",180,dict(before="原料",after="成品"),[("one",0)]),
        ]:
            with self.subTest(kind=kind),self.assertRaises(ValueError):
                compile_scene(kind,"landscape",n,dict(heading="检查",**props),images)

    def test_fresh_topics_do_not_need_original_assets(self):
        for sentence,effect in [
            ("从采摘到烘焙","path"),("冷萃和手冲的区别","focus"),
            ("这段等待时间","clock"),("记录拍摄过程","camera"),
            ("我们的会员社群","badge"),("记住咖啡的香气","recall"),("今天第一笔订单","receipt")
        ]:
            with self.subTest(sentence=sentence):
                self.assertEqual(self.shots(sentence)[0][0]["effect"],effect)
        for sentence in ("如果这个月会有订单","并非每份订单都有利润","大家好","这批零件"):
            self.assertEqual(self.shots(sentence)[0][0]["kind"],"presenter")
        shots,_=self.shots("先看这笔订单。","看看等待时间。","这次拍摄过程。")
        self.assertEqual([s["effect"] for s in shots],["receipt","clock","camera"])
        self.assertTrue(shots[0]["exitWipe"] and shots[1]["enterWipe"])

    def test_footage_and_distinct_roles(self):
        for text,names,kind in [
            ("这台机器的零件",["零件1","零件2"],"parts"),
            ("这次交流活动",["现场","合影"],"album"),
            ("一起来看这张草图",["设计稿","产品"],"sketch"),
            ("我们演示一下操作",["实测"],"proof"),
            ("圆豆和扁豆的区别",["圆豆","扁豆"],"focus")
        ]:
            with self.subTest(text=text):
                files={"cutaway"+str(i):self.photo(name,i) for i,name in enumerate(names)}
                shots,pool=self.shots(text,uploads=files)
                self.assertEqual(shots[0]["effect"],kind)
                self.assertEqual(len(pool.report(shots)["selected"]),len(names))
                self.assertEqual(len(pool.assets),len(names))

    def test_library_requires_unique_subject(self):
        for i,name in enumerate(("海岸","海岸烘焙","Bean")):
            pool=Pool(self.project,dict(rememberFootage=True,subject=name),
                      {"cutaway0":self.photo("产品",i)},name)
            for item in pool.stored:
                save_entry(pool.folder,*item)
        for words in ("只介绍另一品牌","Beanie","海岸烘焙产品","海岸和Bean"):
            self.assertFalse(Pool(self.project,{}, {}, words).cards)
        self.assertEqual(len(Pool(self.project,dict(subject="海岸烘焙"),{},"").cards),1)
        self.assertEqual(len(Pool(self.project,{},{},"介绍一下Bean").cards),1)
        self.assertFalse(Pool(self.project,dict(localLibrary=False),{},"Bean").cards)

    def test_no_loop_and_no_duplicates(self):
        path=self.photo("演示")
        with patch("aqin2.polish.footage.inspect",return_value=145):
            pool=Pool(self.project,dict(footage={"cutaway0":dict(start=20),"cutaway1":dict(start=20)}),
                      {"cutaway0":path,"cutaway1":path},"操作")
        self.assertEqual(pool.rank("操作",125,("operation",)),[0])
        self.assertFalse(pool.rank("操作",126,("operation",)))

    def test_public_page_import_is_opt_in_and_auditable(self):
        page="https://example.org/item"
        image="https://example.org/item.png"
        with patch("aqin2.polish.public.fetch",side_effect=[
            (page,"text/html",b'<meta property="og:image" content="/item.png">'),
            (image,"image/png",swatch(0)+bytes(4096))
        ]) as get:
            shots,pool=self.shots("先看产品外观",sourcePage=page)
            self.addCleanup(pool.temp.cleanup)
            self.assertEqual(get.call_count,2)
            report=pool.report(shots)
            self.assertTrue(report["needsReview"])
            self.assertEqual(report["selected"][0]["source"],image)
        with self.assertRaises(ValueError):
            fetch("https://127.0.0.1/",100,monotonic()+5,{"127.0.0.1"})

    def test_word_cue_and_caution(self):
        row=dict(text="等待时间",startFrame=60,endFrame=150)
        transcript=dict(tokens=[[60,"等待"],[91,"时间"]])
        self.assertEqual(moment(transcript,row,"时间"),91)
        self.assertEqual(moment({},row,"时间"),60)
        sub=dict(nodeId="subtitle",text=row["text"],x=10,y=10,width=940,height=110,fontSize=50,
                 inFrame=10,outFrame=100)
        self.assertEqual(mark(sub,transcript,row)["inFrame"],41)
        self.assertIsNone(mark(dict(sub,text="如果时间不够")))

    def test_edit_sound_and_caption_on_accepted_project(self):
        from aqin2.autocut import as_srt, new_episode
        from aqin2.host import schemas
        from aqin2.studio import change, validate_timing
        video=self.root/"input.mp4"
        srt=self.root/"input.srt"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=320x180:r=30",
                        "-f","lavfi","-i","sine=frequency=360:sample_rate=48000","-t","3",
                        "-c:v","libx264","-pix_fmt","yuv420p","-colorspace","bt709","-color_trc","bt709",
                        "-color_primaries","bt709","-color_range","tv","-c:a","aac",str(video)],check=True)
        srt.write_text(as_srt([dict(startFrame=0,endFrame=170,text="咖啡店收到订单")]),encoding="utf8")
        p=self.project
        state=new_episode(p,dict(polish=True,noMusic=True),dict(voice=video,srt=srt))
        p.draft(state,base=None)
        p.accept()
        state=p.snapshot()
        fields=schemas(p,state)
        self.assertEqual(state["designRefs"][0]["unitId"],"07-P:receipt")
        self.assertFalse(state["editMap"]["removed"])
        def edit(nodeId,kind="set",**data):
            change(p,state,dict(kind=kind,sceneId="s001",nodeId=nodeId,**data),fields)
            p._validate(state)
        def marker():
            return next((n for n in state["scenes"][0]["nodes"] if n["nodeId"]=="mark-subtitle"),None)
        edit("polish",prop="props.beat",value=43)
        self.assertEqual(validate_timing(state)[1]["outputFrame"],43)
        edit("subtitle","captionTiming",first=10,last=162)
        self.assertEqual(marker()["inFrame"],10)
        edit("subtitle",prop="text",value="咖啡店开张了")
        self.assertIsNone(marker())
        edit("subtitle",prop="text",value="咖啡店收到订单")
        self.assertEqual(marker()["outFrame"],162)
