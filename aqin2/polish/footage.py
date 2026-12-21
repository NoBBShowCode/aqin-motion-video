"""Episode-local cutaways and a subject-scoped, opt-in workspace footage library."""
import json
import re
import subprocess
from pathlib import Path

from ..storage import canonical, sha

IMAGES = {".webp", ".png", ".jpg", ".jpeg"}
VIDEO = {".mp4", ".mov", ".webm", ".mkv"}
ROLES = {
    "product": "实物|产品|开箱|商品|包装|外观|样品|展示|商品图|product|unbox",
    "part": "部件|零件|拆解|结构|配件|拆开|parts?|detail",
    "operation": "操作|功能|演示|使用|体验|录屏|实测|安装|教程|操作步骤|demo|tutorial",
    "event": "现场|合影|社群|社区|活动|交流|参加|门店|线下|沙龙|分享会|event|community",
    "design": "手稿|设计图|草图|设计|图纸|打磨|共创|研发|迭代|sketch|design",
    "brand": "品牌|标志|商标|logo|brand",
    "camera": "拍摄|出镜|镜头|宣传片|相机|camera",
}
TYPES = {k:re.compile(v,re.I) for k,v in ROLES.items()}


def normal(s):
    return re.sub(r"[\W_]+","",s.casefold())


def subject_in(name, text):
    if not normal(name):
        return False
    if name.isascii():
        return bool(re.search(r"(?<![a-z0-9])"+re.escape(name)+r"(?![a-z0-9])",text,re.I))
    return bool(normal(name)) and normal(name) in normal(text)


def inspect(path, start):
    if path.suffix.lower() not in IMAGES | VIDEO or type(start) is not int or start<0:
        raise ValueError("不支持的素材格式或入点")
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-protocol_whitelist","file,pipe",
        "-select_streams","v:0","-show_entries","stream=width,height,duration:format=duration",
        "-of","json",str(path)],timeout=25,stderr=subprocess.DEVNULL))
    stream=data["streams"][0]
    if not 0 < stream["width"]*stream["height"] <= 50000000:
        raise ValueError("图片或视频尺寸无效")
    if path.suffix.lower() in IMAGES:
        if start:
            raise ValueError("静态图片入点需为零")
        return None
    # Reserve the last partial frame. No looping or frozen tail.
    total=int(float(stream.get("duration") or data["format"]["duration"])*60)
    if total<=start:
        raise ValueError("视频入点超过时长")
    return total


def entries(folder, text, explicit=False):
    if folder.is_dir() and not folder.is_symlink():
        for meta in sorted(folder.glob("*.json"))[:500]:
            if not re.fullmatch(r"[a-f0-9]{64}\.json",meta.name) or meta.is_symlink():
                continue
            try:
                row=json.loads(meta.read_bytes())
                if (row.get("role") not in (*ROLES,"auto") or not isinstance(row.get("label"),str)
                        or not normal(row["subject"]) or not isinstance(row.get("sha256"),str)):
                    continue
                if explicit:
                    if normal(row["subject"])!=normal(text):
                        continue
                elif len(normal(row["subject"]))<2 or not subject_in(row["subject"],text):
                    continue
                path=(folder/row["file"]).resolve()
                if (path.parent==folder.resolve() and path.is_file() and path.name==row["file"]
                        and path.stem==row["sha256"]):
                    yield path,row
            except (ValueError,KeyError,TypeError,AttributeError,OSError):
                continue


def save_entry(folder,path,row):
    from ..storage import write
    import shutil
    folder.mkdir(exist_ok=True,parents=True)
    data={**row,"file":row["sha256"]+path.suffix.lower()}
    meta=folder/(sha(canonical(data))+".json")
    copy=folder/data["file"]
    if not copy.exists():
        with path.open("rb") as src, copy.open("xb") as dst:
            shutil.copyfileobj(src,dst)
    if not meta.exists():
        write(meta,canonical(data))


class Pool:
    def __init__(self, project, options, uploads, text):
        self.project=project
        self.folder=project.path.parents[1]/"library"/"footage"
        self.cards=[]
        self.log=[]
        self.used={}
        self.recent=[]
        self.assets={}
        self.subject=str(options.get("subject","")).strip()[:72]
        self.text=text
        self.stored=[]
        self.save=options.get("rememberFootage") is True
        if self.save and not normal(self.subject):
            raise ValueError("保存到共享素材库需要填写本期主体")
        self.seen=set()
        info=options.get("footage",{})
        for key,path in uploads.items():
            if not re.fullmatch(r"cutaway[0-9]{1,2}",key):
                continue
            meta=info.get(key,{})
            label=str(meta.get("label",path.stem)).strip()[:140]
            role=meta.get("role","auto")
            if role not in (*ROLES,"auto"):
                raise ValueError("未知素材类型")
            item=dict(label=label,subject=self.subject,role=role,start=meta.get("start",0),
                      source=str(meta.get("source") or label)[:300],origin="upload")
            self.add(path,item)
        if options.get("localLibrary",True):
            saved=list(entries(self.folder,self.subject or text,explicit=bool(self.subject)))
            names={normal(row["subject"]) for _,row in saved}
            if len(names)>1:
                self.log.append(dict(issue="口播涉及多个已保存主体，请指定本期主体后再选用素材库"))
                saved=[]
            if saved and not self.subject:
                self.subject=saved[0][1]["subject"]
            for path,row in saved:
                if len(self.cards)>=56:
                    break
                self.add(path,dict(row,origin="library"))
        if options.get("sourcePage"):
            from .public import collect
            collect(self,options["sourcePage"])

    def add(self,path,item):
        from ..legacy import digest
        try:
            total=inspect(path,item["start"])
            checksum=digest(path)["sha256"]
            if "sha256" in item and item["sha256"]!=checksum:
                raise ValueError("素材与登记不符")
            fingerprint=(checksum,item["start"])
            if fingerprint in self.seen:
                return
            self.seen.add(fingerprint)
            row=dict(item,total=total,sha256=checksum)
            if row["origin"]=="upload" and self.save:
                self.stored.append((path,row))
            self.cards.append((path,row))
        except (ValueError,KeyError,IndexError,OSError,subprocess.SubprocessError,TypeError) as e:
            self.log.append(dict(label=item["label"],issue="素材未通过检查",reason=type(e).__name__))

    def rank(self,text,duration,roles=(),term=None):
        ranked=[]
        for i,(path,row) in enumerate(self.cards):
            if i in self.recent and not term:
                continue
            total=row["total"]
            if total is not None and row["start"]+duration>total:
                continue
            label=row["label"]
            group=row["role"]
            meanings={group} if group!="auto" else {k for k,r in TYPES.items() if r.search(label)}
            visual=0
            if getattr(self,"lens",None) and roles:
                hit=self.lens.evidence(i,roles,duration)
                if hit is False:
                    continue
                if hit and hit["role"] in roles and hit["similarity"]>=.212:
                    visual=min(4.5,max(0,(hit["similarity"]-.19)*57))
                    if not meanings and group=="auto":
                        meanings.add(hit["role"])
            if roles and not meanings.intersection(roles):
                continue
            exact=bool(term and normal(term) and normal(term) in normal(label))
            if term and not exact:
                continue
            tags=[x for x in re.split(r"[\W_]+",label.casefold()) if len(x)>1 and not x.isdigit()]
            hits=[x for x in tags if x in text.casefold() and x!=row["subject"].casefold()]
            if not (exact or hits or roles):
                continue
            score=15*exact+sum(min(len(x),8) for x in hits)+bool(roles)*4+visual
            if row["origin"]=="upload":
                score+=2
            score-=self.used.get(i,0)*5
            if score>0:
                ranked.append((-score,i))
        return [i for _,i in sorted(ranked)]

    def bind(self,indices):
        slots=[]
        self.recent=list(indices)
        for i in indices:
            path,row=self.cards[i]
            key="cutaway"+str(i+1)
            if key not in self.assets:
                entry=self.project.ingest(path)
                if entry["sha256"]!=row["sha256"]:
                    raise ValueError("素材在匹配后发生变化")
                if row["total"] is not None:
                    from ..autocut import review_sdr
                    review=review_sdr(path,row["total"])
                    if review:
                        entry["reviewEvidence"]=review
                self.assets[key]=entry
            self.used[i]=self.used.get(i,0)+1
            slots.append((key,row["start"]))
        return slots

    def report(self,shots):
        selected=[]
        for shot in shots:
            for key,start in shot.get("slots",[]):
                row=self.cards[int(key[7:])-1][1]
                selected.append(dict(row,assetId=key,sourceIn=start,startFrame=shot["startFrame"],
                                     endFrame=shot["endFrame"],effect=shot["effect"]))
        return dict(subject=self.subject,candidates=len(self.cards),selected=selected,issues=self.log,
                    needsReview=any(r["origin"]=="page" for r in selected))
