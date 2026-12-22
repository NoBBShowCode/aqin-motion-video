from pathlib import Path
from tempfile import TemporaryDirectory
import base64
import subprocess
import unittest
from io import BytesIO
from PIL import Image
from aqin2 import commerce, director
from aqin2.autocut import as_srt,new_episode
from aqin2.catalog import Catalog
from aqin2.commerce.match import identify
from aqin2.commerce.proof import certified,recheck
from aqin2.designs import lookup
from aqin2.host import Desktop
from aqin2.packages import unpack
from aqin2.reuse import new_motion
from aqin2.search import search
from aqin2.storage import canonical

examples={
    "offer":"拿铁售价18元。",
    "sku":"产品包括茶叶、香膏和花露。",
    "basket":"小杯12元，大杯18元。",
    "rounds":"三月天使轮，六月A轮。",
    "backers":"甲方资本领投，乙方基金跟投。",
    "margin":"行业预测毛利率为35%到40%。",
    "steps":"流程分为设计、打样和交付。",
    "facade":"这家门店开在市中心。",
    "identity":"品牌色是绿色和紫色。",
    "quote":"他说，先做好产品。",
    "follow":"记得点赞收藏。"
}


class Commerce(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.app=Desktop(self.root)
        self.addCleanup(self.app.close)

    def test_capacity_and_proofs(self):
        self.assertEqual(set(commerce.SPECS),set(certified()))
        rows=search(self.app.library,intentQuery="#07-B",layout="portrait",capabilityMin="L3")["results"]
        self.assertEqual(len(rows),11)
        self.assertEqual(search(self.app.library,intentQuery="#07-B",layout="landscape")["total"],0)
        rejected=search(self.app.library,intentQuery="#07-B",itemCount=13)["results"]
        self.assertTrue(all(x["level"]=="L1" and "cardinality" in x["reasons"] for x in rejected))
        for sid in commerce.SPECS:
            with self.assertRaises(ValueError):
                commerce.parse(sid,"、".join(["水果|2元"]*(commerce.SPECS[sid][3]+1)))
        for invalid in ["茶叶", "茶叶|", "茶叶||5元","橘子|3元、"]:
            with self.assertRaises(ValueError):
                commerce.parse("offer",invalid)

    def test_series_roundtrip_and_mutation(self):
        guide=self.root/"commercial.zip"
        Catalog(self.app.library).export_board("07-B",guide,layout="portrait",params={"byUnit":{
            "offer":{"heading":"午餐菜单","items":"米饭|3元"},"steps":{"items":"选料、拼装"}}})
        manifest,files,_=unpack(guide)
        card=self.app.library.ingest(guide)["card"]
        self.assertEqual(len(card["capability"]["units"]),11)
        self.assertEqual(lookup(self.app.library,dict(contentSha256=card["contentSha256"],
            unitId="07-B:offer"))["defaults"]["items"],"米饭|3元")
        unit=manifest["units"][0]
        for change in ("scene.js","units.js",unit["validationSample"]):
            with self.assertRaises(ValueError):
                recheck(unit,{**files,change:files[change]+b" "})
        with self.assertRaises(ValueError):
            recheck(dict(unit,maxFrames=9999),files)

    def test_matching_and_source_clock(self):
        for sid,t in examples.items():
            with self.subTest(sid=sid):
                picked=identify(t,end=sid=="follow")
                self.assertEqual(picked["unitId"],"07-B:"+sid)
                self.assertIsNone(identify("并非"+t,end=True))
        for risky in ["没有完成融资。","毛利率提升了5%。","假如售价5元。","不是30%的毛利率。","关注我。","毛利率超过30%。","流量增加了60%。"]:
            self.assertIsNone(identify(risky),risky)
        self.assertEqual(identify("行业预测毛利率35%-40%")["params"]["heading"],"行业预测")
        rows=[dict(startFrame=i*40,endFrame=(i+1)*40,text=v) for i,v in enumerate(["大家好","毛利率35%","先不讨论","再见"])]
        self.assertFalse(any(s["kind"]=="commerce" for s in director.cut(rows,160,"portrait")))
        self.assertFalse(any(s["kind"]=="commerce" for s in director.cut(rows,160,"landscape")))

    def test_auto_episode_binds_real_frames(self):
        texts=["现在讲讲我们的新计划。"]
        for sid,t in examples.items():
            texts.append(t)
            if sid!="follow":
                texts.append("我来讲讲其中的细节。")
        lines=[dict(startFrame=i*150,endFrame=i*150+150,text=t) for i,t in enumerate(texts)]
        video=self.root/"test.mp4"
        srt=self.root/"test.srt"
        srt.write_text(as_srt(lines),encoding="utf8")
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=0x42dc56:size=180x320:r=30",
                "-f","lavfi","-i","sine=frequency=360:sample_rate=48000","-t",str(len(lines)*2.5),
                "-c:v","libx264","-pix_fmt","yuv420p","-colorspace","bt709","-color_trc","bt709",
                "-color_primaries","bt709","-color_range","tv","-c:a","aac",str(video)],check=True)
        p=self.app.ws.create("集成测试")
        state=new_episode(p,dict(noMusic=True),dict(voice=video,srt=srt))
        self.assertEqual([r["unitId"] for r in state["designRefs"]],["07-B:"+s for s in examples])
        self.assertTrue(all(r["capabilityLevel"]=="L3" for r in state["designRefs"]))
        self.assertEqual(state["canvas"]["durationFrames"],len(lines)*150)
        self.assertFalse(state["editMap"]["removed"])
        colors=next(s["nodes"][0]["props"] for s in state["scenes"] if s.get("designRefs") and s["designRefs"][0]["unitId"]=="07-B:identity")
        self.assertEqual((colors["items"],colors["accent"],colors["blue"]),("绿色、紫色","#12835F","#884AC9"))
        quote=next(s for s in state["scenes"] if s.get("designRefs") and s["designRefs"][0]["unitId"]=="07-B:quote")
        self.assertEqual(quote["nodes"][0]["motionBindings"][0]["assetId"],"voice")
        self.assertNotIn("在售清单".encode(),canonical(state))
        p.draft(state,base=None)
        p.accept()
        frame=self.app.api("frame",dict(pid=p.info["projectId"],frame=quote["startFrame"]+114))
        rgb=Image.open(BytesIO(base64.b64decode(frame["png"]))).convert("RGB")
        self.assertGreater(rgb.getpixel((540,1060))[1],175)

    def test_colour_and_invitation_context(self):
        for text in ["毛利率为负百分之三十","毛利率-10%","关注我们的成本","关注度很高",
                     "品牌标识是黄金小镇","这个品牌的主色是红黄蓝","记得不要关注我","收藏品价格很高"]:
            self.assertIsNone(identify(text,end=True),text)
        self.assertIsNone(director.classify("毛利率为负30%"))
        self.assertEqual(identify("红蓝配色")["params"]["blue"],"#1460D6")
        self.assertEqual(identify("品牌色是橙色")["params"]["accent"],"#EA681D")
        self.assertEqual(identify("记得关注我们的账号，下期见。",end=True)["unitId"],"07-B:follow")
        cues=["我们今天聊聊。","假如","产品包括可可、牛奶。","大家再见。"]
        lines=[dict(startFrame=i*180,endFrame=(i+1)*180,text=v) for i,v in enumerate(cues)]
        self.assertFalse(any(s["kind"]=="commerce" for s in director.cut(lines,720,"portrait")))

    def test_ordered_uploads(self):
        import wave
        uploads={}
        for i,color in enumerate(["#19f014","#2434e1"]):
            img=self.root/f"t{i}.png"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c="+color+":s=128x128",
                            "-frames:v","1",str(img)],check=True)
            uploads["tile"+str(i+1)]=img
        voice=self.root/"narration.wav"
        with wave.open(str(voice),"wb") as f:
            f.setparams((2,2,48000,0,"NONE","NONE"))
            f.writeframes(bytes(186*3200))
        p=self.app.ws.create("图片绑定")
        state=new_motion(p,dict(layout="portrait",noMusic=True,transcript="两个价位",
            motionParams=dict(heading="测试",items="柠檬|6元、苹果|8元")),dict(voice=voice,**uploads),
            commerce.lookup("07-B:offer","portrait"))
        p.draft(state,base=None)
        p.accept()
        rendered=self.app.api("frame",dict(pid=p.info["projectId"],frame=113))
        rgb=Image.open(BytesIO(base64.b64decode(rendered["png"]))).convert("RGB")
        self.assertGreater(rgb.getpixel((300,730))[1],200)
        self.assertGreater(rgb.getpixel((760,1280))[2],190)
