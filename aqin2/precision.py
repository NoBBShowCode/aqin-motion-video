"""Owner-only studio commands. Preview and commit use the same validation path."""
from contextlib import contextmanager
from copy import copy, deepcopy
import os
import shutil
from pathlib import Path
import json
import math
import re
import subprocess
import tempfile
from uuid import uuid4

from . import audio, studio
from .contracts import convert
from .gateway import require, check_transform, scenes, by_id, validate_value
from .core import color_management
from .media import nodes, prepare, media_windows, font_assets
from .packages import run_audit
from .storage import Timeline


def duration(s):
    return s["endFrame"]-s["startFrame"]


def captions(s):
    return [n for n in nodes(s["nodes"]) if n["type"]=="subtitle-layer"]


def start(s,n):
    return next((a["frame"] for a in s.get("anchors",[]) if a.get("cueId") and
                 a["cueId"]==n.get("startCueId")),s["startFrame"])


def interval(s,n):
    a=start(s,n)
    return a+n.get("inFrame",0),min(s["endFrame"],a+n.get("outFrame",duration(s)))


def caption_decor(s,n):
    i=str(captions(s).index(n))
    ids={"band"+i,"mark"+i,"mark-"+n["nodeId"],"band-"+n["nodeId"]}
    return [x for x in s["nodes"] if x["type"]=="group" and
            (x.get("captionFor")==n["nodeId"] if "captionFor" in x else x["nodeId"] in ids)]


def migrate(s,n):
    for x in caption_decor(s,n):
        if x["nodeId"].startswith("band"):
            n.setdefault("background",x["fill"])
        else:
            from .polish.planner import words
            word=x.get("word") or max(words(n["text"]),key=len,default="")
            if word and n["text"].count(word)==1:
                n.setdefault("highlight",dict(word=word,color=x["fill"],
                    onsetFrame=max(0,x.get("inFrame",0)-n.get("inFrame",0))))
        s["nodes"].remove(x)


def upgrade_colors(state):
    if state.get("runtimeCompat",1)<2:
        for s in state["scenes"]:
            for n in captions(s):
                n["color"]="#FFFFFF"
        state["runtimeCompat"]=2


def number(v,lo,hi):
    require(type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi,f"请输入 {lo} 至 {hi} 之间的数值")
    return v


def style(p,state,d):
    patch=d.get("style",{})
    require(isinstance(patch,dict) and (patch or d.get("inherit")),"未选择要修改的样式")
    scope=d["scope"]
    require(scope in ("one","scene","selection","all"),"字幕范围无效")
    for k,v in patch.items():
        if k in ("color","background"):
            validate_value("color",v,1)
        elif k=="stroke":
            require(re.fullmatch(r"(?:\d|1[0-2])px #[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?",v),"描边格式示例 3px #121316A8")
        elif k=="font":
            require(v in ("Aqin","AqinMono") or v in font_assets(p,dict(state,artDirection=dict(subtitleStyle=patch))),"字体未登记")
        elif k=="fontSize":
            number(v,12,180)
        elif k=="fontWeight":
            number(v,100,900)
        elif k=="y":
            number(v,state["canvas"]["height"]*.05,state["canvas"]["height"]*.92)
        elif k=="highlight":
            require(isinstance(v["word"],str) and len(v["word"])<=120 and type(v["onsetFrame"]) is int and
                    v["onsetFrame"]>=0,"请检查强调词及起始帧")
            validate_value("color",v["color"],1)
        else:
            require(v in {"textAlign":["left","center","right"],"wrap":["auto","none"]}.get(k,[]),"字幕样式无效")
    upgrade_colors(state)
    base=state.setdefault("artDirection",{}).setdefault("subtitleStyle",{})
    result=dict(matched=0,locked=[],exceptions=[],changed=0)
    global_edit=scope=="all" and not d.get("inherit")
    for s in state["scenes"]:
        sid=s["sceneId"]
        for n in captions(s):
            key=sid+"/"+n["nodeId"]
            if not (scope=="all" or scope=="selection" and key in d["selection"] or
                    sid==d["sceneId"] and (scope=="scene" or scope=="one" and n["nodeId"]==d["nodeId"])):
                continue
            result["matched"]+=1
            locked=any(x.get("sceneId") in (None,sid) and x.get("nodeId") in
                       [None,n["nodeId"],*[a["nodeId"] for a in caption_decor(s,n)]] for x in state.get("locks",[]))
            old=n.get("styleOverrides",{})
            if locked or old and scope!="one" and not d.get("overwrite") and not d.get("inherit"):
                result["locked" if locked else "exceptions"].append(key)
                if global_edit:
                    if not base and not old:
                        n["keepLegacyLayout"]=True
                    n["styleOverrides"]={**{k:base.get(k,n.get(k)) for k in patch},**old}
                continue
            n.pop("keepLegacyLayout",None)
            migrate(s,n)
            if d.get("inherit"):
                n.pop("styleOverrides",None)
            elif global_edit:
                for k in patch:
                    old.pop(k,None)
                if not old:
                    n.pop("styleOverrides",None)
            else:
                n["styleOverrides"]={**old,**patch}
            result["changed"]+=1
    require(result["matched"],"没有选中字幕")
    if global_edit and result["changed"]:
        base.update(patch)
    return result


def video_info(path):
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))
    v=next((x for x in data["streams"] if x["codec_type"]=="video" and not x.get("disposition",{}).get("attached_pic")),None)
    require(v and 0<v["width"]<=16384 and 0<v["height"]<=16384,"无法读取图片或视频尺寸")
    return v,data["format"]


def visual_asset(p,state,path,source):
    v,info=video_info(path)
    still=path.suffix.lower() in (".jpg",".jpeg",".webp",".png")
    require(still or path.suffix.lower() in (".mov",".mp4",".webm",".mkv"),"仅支持图片和视频")
    if still:
        require(v["codec_name"] in ("png","mjpeg","webp"),"图片类型不符")
    detail=dict(width=v["width"],height=v["height"],alpha=v.get("pix_fmt","").startswith(("rgba","yuva","bgra","gbrap","ya")),
                sourceName=Path(source).name[:200])
    if not still:
        from .autocut import review_sdr
        frames=math.floor(float(v.get("duration") or info["duration"])*60+.0001)
        plan=color_management.image_plan(path)
        require(not plan.get("hdr") and not plan["sourceEvidence"].get("dolbyVisionRecords"),
                "HDR 或杜比视界素材需要人工核对 SDR 映射，请改用已核对的 SDR 文件")
        wide=v.get("color_primaries")=="bt2020" or v.get("color_space","").startswith("bt2020")
        require(not (wide and "color_transfer" in plan["assumptions"]),
                "广色域视频缺少传递函数，请提供色彩标签完整的 SDR 文件")
        evidence=review_sdr(path,frames)
        try:
            color_management.validate_review_evidence(plan,evidence)
        except ValueError as exc:
            raise ValueError("HDR、杜比视界或待复核色彩，尚未确认 SDR 映射，禁止替换") from exc
        if evidence:
            detail["reviewEvidence"]=evidence
        detail.update(frames=frames,colorReview=plan.get("reviewSignals",[]))
    subprocess.run(["ffmpeg","-v","error","-xerror","-nostdin","-i",str(path),"-map","0:v:0","-f","null","-"],
                   capture_output=True,check=True)
    record={**p.ingest(path),**detail}
    key="visual-"+record["sha256"]
    state["assets"][key]=record
    return key,detail


def binding(s,nid,i):
    n=studio.index(s)[nid]
    if i is None:
        require(n["type"]=="media-frame","请选择独立素材")
        return n
    require(n.get("contractVersion")==2 and type(i) is int and 0<=i<len(n["motionBindings"]),"请先预览升级组件")
    b=n["motionBindings"][i]
    require(b["type"]=="media-frame","口播原声和画面绑定不可替换")
    return b


def replace_asset(p,state,d,path):
    index=scenes(state)
    first=binding(index[d["sceneId"]],d["nodeId"],d.get("slot"))
    key=old=first.get("assetId")
    info={}
    if path:
        key,info=visual_asset(p,state,path,d["filename"])
    require(key in state["assets"],"请选择新素材")
    targets=[[d["sceneId"],d["nodeId"],d.get("slot")],*d.get("targets",[])]
    for sid,nid,i in targets:
        check_transform(state,sid,nid,"assetId","slot-"+str(i) if i is not None else None)
        b=binding(index[sid],nid,i)
        require(b.get("assetId")==old,"仅可多选引用相同素材的实例")
        if b.get("contour") and old!=key:
            require(d.get("whole") is True,"须确认停用专属分体轮廓，改用整图入场")
            b.update(whole=True,fitMode="contain")
        if b.get("slotKind") and old!=key:
            replacement=state["assets"][key]
            if b["slotKind"]=="video":
                require("frames" in replacement,"视频槽须用视频替换")
            if b["slotKind"]=="wall-sprites":
                require("frames" not in replacement,"图墙须用图片替换")
            entity=d.get("entityId",replacement["sha256"])
            require(isinstance(entity,str) and 0<len(entity.strip())<=128,"无效主体标识")
            b["entityId"]=entity.strip()
            if "frames" not in replacement:
                b["trimStartFrame"]=0
        b["assetId"]=key
        if "fitMode" in d:
            require(d["fitMode"] in ("contain","cover"),"裁切模式无效")
            b["fitMode"]=d["fitMode"]
        if "focalPoint" in d:
            b["focalPoint"]={a:number(d["focalPoint"][a],0,1) for a in ("x","y")}
        if "trimStartFrame" in d:
            trim=d["trimStartFrame"]
            require(type(trim) is int and trim>=0,"取材入点不能为负数")
            b["trimStartFrame"]=trim
    return dict(info,assetId=key,instances=targets)


def audio_edit(p,state,d,path):
    plan=state["audioPlan"]
    kind=d["kind"]
    if kind=="voice":
        require(not plan.get("voiceLocked",True),"请先解锁口播增益")
        plan.setdefault("voice",{})["gainDb"]=number(d["gainDb"],-6,6)
    elif kind=="voiceLock":
        plan["voiceLocked"]=not plan.get("voiceLocked",True)
    elif kind=="music":
        require(audio.music_mode(state)!="embedded-in-source-mix","原片已混音，无法添加独立配乐")
        m=plan.setdefault("music",{})
        if path:
            record=p.ingest(path)
            key="music-"+record["sha256"]
            state["assets"][key]=record
            m=dict(mode="track",assetId=key)
            plan["music"]=m
        require(m.get("mode")=="track","请先添加配乐")
        m["volume"]=number(d["volume"],0,1)
        m["assetOffsetSeconds"]=number(d["offset"],0,86400)
        plan.pop("musicVolume",None)
        audio.pcm(p.path/state["assets"][m["assetId"]]["path"],round(d["offset"]*48000),state["canvas"]["durationFrames"]*800)
    elif kind=="effects":
        plan["sfxMasterGain"]=number(d["gain"],0,1.5)
    else:
        e=by_id(plan["soundEvents"],"eventId")[d["eventId"]]
        if e.get("boundSceneId"):
            check_transform(state,e["boundSceneId"],None,"sound")
        e.update(gain=number(d["gain"],0,2),mute=d.get("mute") is True,fadeTail=d.get("fadeTail") is True)
        if d.get("binding"):
            check_transform(state,d["sceneId"],None,"sound")
            e.update(mode="bound",boundSceneId=d["sceneId"],boundTrackAnchor=d["binding"])
            e.pop("anchor",None)
        else:
            e.pop("boundSceneId",None)
            e.pop("boundTrackAnchor",None)
            f=d["frame"]
            require(type(f) is int and 0<=f<state["canvas"]["durationFrames"],"音效帧号越界")
            e.update(mode="fixed",anchor=Timeline(state["editMap"]).locate(dict(clock="edited-narration",frame=f)),outputFrame=f)
    return dict(track=kind)


def validate_media(p,state):
    for key,ranges in media_windows(state).items():
        a=state["assets"][key]
        if Path(a["path"]).suffix.lower() in (".jpg",".jpeg",".png",".webp"):
            continue
        if "frames" in a:
            frames=a["frames"]
        else:
            v,fmt=video_info(p.path/a["path"])
            frames=round(float(v.get("duration") or fmt["duration"])*60)
        require(all(0<=lo<hi<=frames for lo,hi in ranges),"视频剩余时长不足，请调整入点或换源")


def apply(p,state,d,path=None):
    kind=d["kind"]
    s=scenes(state)[d["sceneId"]]
    nid=d.get("nodeId")
    if kind=="upgrade":
        check_transform(state,s["sceneId"],nid,"upgrade")
        upgrade_colors(state)
        result=convert(p,s,studio.index(s)[nid])
    elif kind=="styleBatch":
        result=style(p,state,d)
    elif kind=="replace":
        result=replace_asset(p,state,d,path)
    elif kind in ("music","voice","voiceLock","event","effects"):
        result=audio_edit(p,state,d,path)
    elif kind in ("overlay","overlayTiming","subtitleTiming"):
        lo,hi=d["first"],d["last"]
        require(type(lo) is int and type(hi) is int and s["startFrame"]<=lo<hi<=s["endFrame"],"不能越过所属镜头")
        check_transform(state,s["sceneId"],nid,"inFrame")
        check_transform(state,s["sceneId"],nid,"outFrame")
        if kind=="overlay":
            key,meta=visual_asset(p,state,path,d["filename"])
            c=state["canvas"]
            n=dict(nodeId="overlay-"+uuid4().hex[:8],type="media-frame",overlay=True,clock="asset-source",
                   assetId=key,trimStartFrame=0,semanticRole="evidence-media",x=round(c["width"]*.25),
                   y=round(c["height"]*.25),width=c["width"]//2,height=c["height"]//3)
            pos=next((i for i,x in enumerate(s["nodes"]) if x["type"]=="subtitle-layer"),len(s["nodes"]))
            s["nodes"].insert(pos,n)
        else:
            n=studio.index(s)[nid]
            if kind=="subtitleTiming":
                require(n["type"]=="subtitle-layer","请选择字幕")
                for x in caption_decor(s,n):
                    check_transform(state,s["sceneId"],x["nodeId"],"inFrame")
                    delta=lo-interval(s,n)[0]
                    x["inFrame"]=min(hi-s["startFrame"]-1,x["inFrame"]+delta)
                    x["outFrame"]=hi-s["startFrame"]
                    for t in x.get("tracks",{}).values():
                        for k in t:
                            k["frame"]+=delta
            else:
                require(n["type"]=="media-frame" and not n.get("startCueId"),"不是独立素材")
        require(lo>=start(s,n),"不能早于绑定动作")
        n.update(inFrame=lo-start(s,n),outFrame=hi-start(s,n))
        result=dict(first=lo,last=hi)
    else:
        from .story import story
        require(kind in ("swap","reuse","join","absorb","split","boundary","review"),"不支持的操作")
        result=story(state,d)
    for part in state["scenes"]:
        by_id(list(nodes(part["nodes"])),"nodeId")
        end=part["startFrame"]
        for n in captions(part):
            a,b=interval(part,n)
            require(end<=a<b<=part["endFrame"],"字幕重叠或超出分镜，请先调整字幕")
            end=b
    state.update(p._validate(state,interactive=True))
    resolved=studio.validate_timing(state)
    for e in resolved if kind in ("event","split","join","absorb","swap","reuse","boundary") else ():
        if e.get("mute") or e.get("fadeTail"):
            continue
        if state["canvas"]["durationFrames"]-e["outputFrame"]<3600:
            require(len(audio.sound_samples(e))<=(state["canvas"]["durationFrames"]-e["outputFrame"])*735,
                    "音效尾音超过片尾，请前移或选择片尾平滑淡出")
    if kind not in ("styleBatch","voice","music","effects","event","voiceLock"):
        validate_media(p,state)
    return result


@contextmanager
def staging(project,state,directory,missing=()):
    """Preview against an isolated asset tree, without publishing cancelled uploads."""
    with tempfile.TemporaryDirectory(dir=directory) as sandbox:
        root=Path(sandbox)
        staged=copy(project)
        staged.path=root
        for name in ("source","assets","scenes"):
            (root/name).mkdir()
        paths={a["path"] for a in [state["editMap"]["source"],*state["assets"].values()] if "path" in a}
        for s in state["scenes"]:
            for n in nodes(s["nodes"]):
                if n["type"]=="component" and n["component"]!="signal.mjs":
                    path=n.get("componentPath",n["component"])
                    paths.add(path if path.startswith("scenes/") else "scenes/"+path)
        for path in paths-set(missing):
            src=(project.path/path).resolve(strict=True)
            relative=src.relative_to(project.path)
            require(relative.parts[0] in ("source","assets","scenes"),"不支持的素材路径")
            dst=root/relative
            dst.parent.mkdir(exist_ok=True,parents=True)
            try:
                os.link(src,dst)
            except OSError:
                shutil.copyfile(src,dst)
        yield staged


def compare(p,before,after,frame):
    with tempfile.TemporaryDirectory() as tmp:
        files={}
        jobs=[]
        for i,state in enumerate((before,after)):
            spec,resources,_=prepare(p,state,Path(tmp)/str(i),still=frame)
            jobs.append(dict(project=spec,stillFrame=frame))
            for name,value in resources.items():
                if name.startswith("media/"):
                    for asset in spec["assets"].values():
                        for k,src in asset.get("frames",{}).items():
                            if src=="/"+name:
                                asset["frames"][k]="/"+str(i)+name
                        if asset.get("src")=="/"+name:
                            asset["src"]="/"+str(i)+name
                    name=str(i)+name
                files[name]=value
        return [item["png"] for item in run_audit(jobs,files)]


def recover_visual(p,state,missing,path,d):
    """Only explicitly bound replaceable visuals may be recovered without their original."""
    old=missing["key"]
    require(old in state["assets"] and old!="voice" and
            state["assets"][old]["sha256"]!=state["editMap"]["source"]["sha256"] and
            all(state["audioPlan"].get(k,{}).get("assetId")!=old for k in ("music","showAudio")),
            "原声或音轨须重新关联原文件")
    targets=[]
    for s in state["scenes"]:
        for n in nodes(s["nodes"]):
            for i,b in [(None,n),*enumerate(n.get("motionBindings",[]))]:
                if b.get("assetId")==old:
                    targets.append([s["sceneId"],n["nodeId"],i])
    require(targets,"此文件没有可替换的画面引用")
    sid,nid,slot=targets[0]
    result=replace_asset(p,state,dict(sceneId=sid,nodeId=nid,slot=slot,filename=d["filename"],
        whole=d.get("whole"),targets=targets[1:]),path)
    require(result["assetId"]!=old,"如为同一文件，请使用重新关联")
    del state["assets"][old]
    state.update(p._validate(state))
    studio.validate_timing(state)
    validate_media(p,state)
    first=interval(scenes(state)[sid],binding(scenes(state)[sid],nid,slot))[0]
    with tempfile.TemporaryDirectory() as tmp:
        spec,files,_=prepare(p,state,Path(tmp),delivery=True,still=first)
        result["png"]=run_audit([dict(project=spec,stillFrame=first)],files)[0]["png"]
    return result
