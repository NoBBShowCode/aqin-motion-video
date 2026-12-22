"""Build an editable Aqin 2.0 episode from one local recording, then export its frozen revision."""
from datetime import datetime, timezone
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import numpy as np

from . import director
from .audio import pcm
from .core import evidence, color_management, music_policy
from .setup_asr import HOME, PYTHON, FILES, FACE_SHA, valid
from .storage import Workspace, canonical, write
from .studio import validate_timing


def read_srt(s):
    def frame(t):
        h,m,sec,ms = map(int,re.split("[:,.]",t))
        return round(((h*60+m)*60+sec+ms*.001)*60)
    lines=[]
    for block in re.split(r"\n\s*\n",Path(s).read_text(encoding="utf-8-sig").strip()):
        rows=block.splitlines()
        if rows and rows[0].isdigit():
            rows.pop(0)
        a,b=rows[0].split(" --> ")
        lines.append(dict(startFrame=frame(a),endFrame=frame(b),text=" ".join(rows[1:]).strip()))
    return dict(engine="corrected-srt",fps=60,lines=lines)


def as_srt(lines):
    def time(f):
        s,ms=divmod(round(f*1000/60),1000)
        return f"{s//3600:02}:{s//60%60:02}:{s%60:02},{ms:03}"
    return "\n\n".join(str(i+1)+"\n"+time(c["startFrame"])+" --> "+time(c["endFrame"])+"\n"+c["text"]
                       for i,c in enumerate(lines))+"\n"


def speech(path):
    if not PYTHON.exists() or not all(valid(HOME/k,v) for k,v in FILES.items()):
        raise ValueError("需要安装本地识别模型，运行 python -m aqin2.setup_asr")
    worker=Path(__file__).with_name("transcribe.py")
    result=subprocess.run([str(PYTHON),"-I",str(worker),str(path),str(HOME)],capture_output=True)
    if result.returncode:
        raise ValueError("本地语音识别失败 "+result.stderr.decode("utf8","replace")[-400:])
    return json.loads(result.stdout)


def probe(path):
    blob=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)])
    info=json.loads(blob)
    v=next((s for s in info["streams"] if s["codec_type"]=="video" and not s.get("disposition",{}).get("attached_pic")),None)
    audio=next((s for s in info["streams"] if s["codec_type"]=="audio"),None)
    if not v or not audio:
        raise ValueError("请使用带口播音轨的视频")
    w,h=v["width"],v["height"]
    if any(int(s.get("rotation",0))%180 for s in v.get("side_data_list",[])):
        w,h=h,w
    secs=float(v.get("duration") or info["format"]["duration"])
    if abs(float(v.get("start_time",0))-float(audio.get("start_time",0)))>.08:
        raise ValueError("音画起点相差超过 80ms，需先对齐源文件")
    frames=min(round(secs*60),len(pcm(path))//3200)
    if not 1<=frames<=216000:
        raise ValueError("有效口播时长应在一帧到一小时之间")
    return w,h,frames


def face_samples(path,w,h):
    model=HOME/"yunet.onnx"
    if not valid(model,FACE_SHA):
        return []
    try:
        import cv2
    except ImportError:
        return []
    u,v=(320,round(320*h/w)) if h>=w else (round(320*w/h),320)
    if max(u,v)>1024:
        return []
    detector=cv2.FaceDetectorYN_create(str(model),"",(u,v),.72)
    rows=[]
    with subprocess.Popen(["ffmpeg","-v","error","-nostdin","-i",str(path),"-an","-vf",f"fps=2,scale={u}:{v}",
                           "-pix_fmt","bgr24","-f","rawvideo","-"],stdout=subprocess.PIPE) as proc:
        while buf:=proc.stdout.read(u*v*3):
            img=np.frombuffer(buf,np.uint8).reshape(v,u,3)
            found=detector.detect(img)[1]
            box=None
            if found is not None and len(found):
                x,y,a,b=map(float,max(found,key=lambda r:r[2]*r[3])[:4])
                box=[round(z,4) for z in (x/u,y/v,(x+a)/u,(y+b)/v)]
            rows.append(dict(frame=15+30*len(rows),box=box))
        if proc.wait():
            raise ValueError("视频抽样失败")
    return rows


def review_sdr(path,frames):
    """Record an actual decoder comparison only for untagged 8-bit SDR. Never attest HDR."""
    plan=color_management.image_plan(path)
    codes=[s["code"] for s in plan.get("reviewSignals",[])]
    if codes!=["assumed-sdr-metadata"] or plan["sourceEvidence"].get("bitDepth")!=8:
        return None
    stats=[]
    for f in sorted({0,frames//2,max(0,frames-8)}):
        def sample(filters):
            out=subprocess.check_output(["ffmpeg","-v","error","-ss",str(f/60),"-i",str(path),
                "-frames:v","1","-vf",filters+",scale=160:160:flags=area,format=rgb24","-f","rawvideo","-"])
            return np.frombuffer(out,np.uint8).reshape(-1,3).astype(float)
        src,converted=sample("format=rgb24"),sample(plan["filter"])
        if not src.size or src.shape!=converted.shape:
            return None
        err=np.abs(src-converted)
        stats.append(dict(frame=f,mean=round(float(err.mean()),2),p99=round(float(np.percentile(err,99)),2)))
    if any(x["mean"]>20 or x["p99"]>38 for x in stats):
        return None
    return dict(sourceSha256=plan["source_sha256"],decision="accepted",acceptedSignals=codes,
        reviewer="Aqin AutoCut RGB comparison (automated)",reference="FFmpeg RGB decode vs managed sRGB at 160x160",
        notes="Assumed SDR. No claim about the original camera. 8-bit absolute errors "+json.dumps(stats),
        reviewedAt=datetime.now(timezone.utc).isoformat())


def presenter(w,h,sw,sh,faces,shot):
    # Keep headroom. Fit atypical aspect ratios or off-centre faces with a matte.
    boxes=[f["box"] for f in faces if shot["startFrame"]<=f["frame"]<shot["endFrame"] and f["box"]]
    ratio=(sw/sh)/(w/h)
    cx=max(0,1-1/ratio)/2
    cy=max(0,1-ratio)/2
    fit=(not boxes or not .76<ratio<1.3 or
         any(a<cx+.03 or b<cy+.03 or c>1-cx-.03 or d>1-cy-.03 for a,b,c,d in boxes))
    pw,ph=(round(w*min(1,ratio)),round(h*min(1,1/ratio))) if fit else (w,h)
    if fit:
        cx=cy=0
    bottom=max(((box[3]-cy)/(1-2*cy)*ph+(h-ph)/2 for box in boxes),default=0)
    default=h-(266 if h>w else 192)
    y=default if bottom+18<default else (h-139 if bottom<h-160 else 132)
    return dict(nodeId="presenter",type="presenter-window",semanticRole="presenter-face",assetId="voice",
                borderRadius="0",x=(w-pw)//2,y=(h-ph)//2,width=pw,height=ph,fill="#111318"),y


def bind_music(p,assets,options,uploads,frames):
    if "music" in uploads:
        if options.get("keepMix") or options.get("noMusic"):
            raise ValueError("conflicting music modes")
        track=uploads["music"]
    elif options.get("keepMix"):
        return dict(mode="embedded-in-source-mix")
    elif options.get("noMusic"):
        return dict(mode="none")
    else:
        from .score import score
        track=score(p.path/"audio",frames)
    selection,_=music_policy.selection(dict(mode="track",path=str(Path(track).resolve()),offset=0),p.path,frames/60)
    assets["music"]=p.ingest(selection["path"])
    return dict(mode="track",assetId="music",assetOffsetSeconds=0)


def new_episode(p,options,uploads):
    source=p.ingest(uploads["voice"],source=True)
    path=p.path/source["path"]
    sw,sh,frames=probe(path)
    layout="landscape" if sw>sh else "portrait"
    w,h=(1080,1920) if layout=="portrait" else (1920,1080)
    transcript=read_srt(uploads["srt"]) if "srt" in uploads else speech(path)
    from .intake import repair, subtitle_font
    review=review_sdr(path,frames)
    if review:
        source["reviewEvidence"]=review
    timeline,transcript,faces=repair(p,source,frames,transcript,face_samples(path,sw,sh),
                                     options.get("repairPolicy",{}))
    frames=timeline.data["editedFrames"]
    lines=transcript["lines"]
    if not lines or not any(re.search(r"[\w一-龥]",l["text"]) for l in lines):
        raise ValueError("未识别到有效台词，请检查人声或提供校正 SRT")
    spans=[]
    text=""
    previous=0
    for c in lines:
        if c["endFrame"]<=frames+2:
            c["endFrame"]=min(frames,c["endFrame"])
        if not (previous<=c["startFrame"]<c["endFrame"]<=frames and c["text"].strip()):
            raise ValueError("字幕重叠、为空或超出视频，请核对 "+str(c))
        previous=c["endFrame"]
        spans.append(dict(start=len(text),end=len(text)+len(c["text"]),**c))
        text+=c["text"]
    ev=evidence.from_text(text,spans,source_kind=transcript["engine"])
    cinema=options.get("cinema") is True
    if cinema:
        from .polish import crew, quality
        script=crew.script(transcript)
        shots=crew.direct(script,frames,layout,faces)
        target=quality.target(options.get("qualityTarget",85))
    else:
        shots=director.cut(lines,frames,layout,faces)
    # The desktop and CLI request the real-world pass by default. Preserve the
    # historical contract for direct API clients that supply no editing mode.
    polish=options.get("polish") is True or cinema
    if polish:
        from .polish import planner
        shots,pool,proofs=planner.plan(p,options,uploads,transcript,shots,faces,layout,sw,sh,
                                      script=script if cinema else None)
    scenes,refs,events=[],[],[]
    insert=0
    for i,shot in enumerate(shots):
        sid=f"s{i+1:03}"
        start,end=shot["startFrame"],shot["endFrame"]
        owns=[u["id"] for u in ev["units"][shot["first"]:shot["last"]]]
        s=dict(sceneId=sid,startFrame=start,endFrame=end,ownershipRefs=owns,supportingRefs={},
               productionMode="original",anchors=[dict(cueId="speech",clock="narration-source",frame=timeline.convert(start,inverse=True))],
               nodes=[],directionNote=shot["reason"])
        nodes=s["nodes"]
        y=h-(255 if h>w else 180)
        if shot.get("camera"):
            from .polish.direction import attach
            attach(p,shot,s,events,i,timeline=timeline)
        elif shot["kind"]=="polish":
            refs.append(planner.attach(p,shot,s,layout,proofs,events,i,timeline=timeline))
        elif shot["kind"]=="presenter":
            host,y=presenter(w,h,sw,sh,faces,shot)
            nodes.append(dict(nodeId="matte",type="group",semanticRole="background-decor",x=0,y=0,width=w,height=h,fill="#111318"))
            nodes.append(host)
        else:
            insert+=1
            if shot["kind"] in ("chapter","house","commerce"):
                bind=director.bind_commerce if shot["kind"]=="commerce" else director.bind_3d
                node,ref,windows=bind(p,shot)
                refs.append(ref)
                s.update(productionMode="direct-reuse",designRefs=[ref],**windows)
                nodes.append(node)
                s["supportingRefs"]["motion.props"]=owns
            else:
                nodes.extend(director.graphic(shot,w,h,insert))
                s["supportingRefs"].update({n["nodeId"]+".text":owns for n in nodes if n.get("text")})
            events.append(dict(eventId=sid+"-tick",boundSceneId=sid,boundTrackAnchor="speech",
                          soundId="soft-confirm-tick",gain=.32,generatorSeed=i,preserveTailAcrossCut=True))
        for j,c in enumerate(lines[shot["first"]:shot["last"]]):
            ident=f"subtitle-{j}" if j else "subtitle"
            label=c["text"] if polish else (c["text"].rstrip("，。；,;") or c["text"])
            width=round(.89*w)
            size=min(54 if h>w else 50,max(30,int(width/(len(label)+1))))
            if cinema:
                design=shot["captionDesign"][j]
                width,size=design["width"],design["fontSize"]
            nodes.append(dict(nodeId=ident,type="subtitle-layer",semanticRole="subtitle-safe-zone",text=label,
                         x=(w-width)//2,y=y,width=width,height=118,fontSize=size,fontWeight=700,
                         color="#FFFFFF",stroke="6px #101116",textAlign="center",
                         inFrame=c["startFrame"]-start,outFrame=c["endFrame"]-start))
            if polish and shot["kind"] in ("presenter","polish"):
                marker=planner.mark(nodes[-1],transcript,c)
                if marker:
                    nodes.insert(-1,marker)
            s["supportingRefs"][ident+".text"]=[owns[j]]
        scenes.append(s)
    assets=dict(voice=source)
    if polish:
        assets.update(pool.assets)
    music=bind_music(p,assets,options,uploads,frames)
    plan=dict(schema="aqin-autocut/1",fps=60,sourceSha256=source["sha256"],durationFrames=frames,
              layout=layout,shots=shots,faceDetection="YuNet 2 fps" if faces else "unavailable",
              audio="source mix" if options.get("keepMix") else music["mode"],review="pending")
    if polish:
        report=pool.report(shots)
        if cinema:
            report["cinema"]=pool.lens.report(shots)
            plan["crew"]=dict(schema="aqin-crew/1",script=script,target=target)
        plan["polish"]=dict(version=2 if cinema else 1,certified=sorted(proofs),**report)
    state=p._validate(dict(runtimeCompat=2,canvas=dict(width=w,height=h,layout=layout,fps=60,durationFrames=frames),
        scenes=scenes,assets=assets,editMap=timeline.data,contentEvidence=ev,locks=[],
        repairMode=options.get("repairPolicy",{}).get("mode","off"),
        leadingSilenceFrames=0,designRefs=refs,artDirection=dict(director=plan,
        brandPalette=dict(primary="#ED1015"),fontPolicy=dict(mode="preferred",fallback="Noto Sans SC")),
        audioPlan=dict(voice=dict(sourceAssetId="voice"),music=music,musicVolume=.27,soundEvents=events)))
    if "fontPolicy" in options or "font" in uploads:
        subtitle_font(p,state,options.get("fontPolicy",{}),uploads.get("font"))
    validate_timing(state)
    if cinema:
        quality.run(p,state)
        state=p._validate(state)
        validate_timing(state)
        plan=state["artDirection"]["director"]
        report=plan["polish"]
    for name,data in [("speech.json",transcript),("storyboard.json",plan),("faces.json",faces)]:
        write(p.path/"timeline"/name,canonical(data))
    write(p.path/"timeline"/"speech.srt",as_srt(lines).encode("utf8"))
    if polish:
        from .polish.footage import save_entry
        write(p.path/"timeline"/"sources.json",canonical(report))
        for local,row in pool.stored:
            save_entry(pool.folder,local,row)
        if hasattr(pool,"temp"):
            pool.temp.cleanup()
    return state


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path)
    parser.add_argument("--name")
    parser.add_argument("--workspace",type=Path,required=True)
    parser.add_argument("--srt",type=Path)
    parser.add_argument("--repair-basic",type=Path,help="已确认无内容的窗口和锚点 JSON，仅本次开启")
    parser.add_argument("--ofl-font",type=Path,help="本期允许随工程分发的 OFL TrueType 字体")
    parser.add_argument("--exact-font-sha256",help="必须精确匹配本期 OFL 字体")
    parser.add_argument("--draft-only",action="store_true")
    parser.add_argument("--no-signature",action="store_true",help="本期关闭右上角时间和 Circle Logo")
    parser.add_argument("--cinema",action="store_true",help="导演精修：本机视觉检索、分层、动作编排与审片")
    parser.add_argument("--quality-target", type=int, default=None, help="导演精修规则分门槛，1 到 100，默认 85")
    parser.add_argument("--standard",action="store_true",help="使用精修接入前的选镜")
    parser.add_argument("--cutaway",action="append",default=[],type=Path,help="本期图片或实拍，文件名用于匹配，可重复")
    parser.add_argument("--subject",default="",help="本期品牌或主体，限定共享素材范围")
    parser.add_argument("--source-page",help="从指定的公开 HTTPS 页面匹配本期素材")
    parser.add_argument("--remember-footage",action="store_true",help="按主体保存本期上传素材以供以后匹配")
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--music",type=Path)
    mode.add_argument("--keep-mix",action="store_true")
    mode.add_argument("--no-music",action="store_true")
    opts=parser.parse_args(argv)
    if opts.standard and opts.cinema:
        parser.error("标准剪辑与导演精修不能同时启用")
    if opts.quality_target is not None and (not opts.cinema or not 1<=opts.quality_target<=100):
        parser.error("--quality-target 仅用于 --cinema，范围为 1 到 100")
    from .delivery import submit_export
    from .jobs import JobCenter
    ws=Workspace(opts.workspace.resolve())
    uploads={"voice":opts.video.resolve(strict=True)}
    for key in ["music","srt"]:
        if value:=getattr(opts,key):
            uploads[key]=value.resolve(strict=True)
    if len(opts.cutaway)>32 or (opts.standard and (opts.cutaway or opts.source_page or opts.remember_footage)):
        parser.error("仅精修支持附加素材，每期最多 32 个")
    uploads.update({f"cutaway{i}":path.resolve(strict=True) for i,path in enumerate(opts.cutaway)})
    extra={}
    if opts.repair_basic:
        extra["repairPolicy"]=dict(json.loads(opts.repair_basic.read_bytes()),mode="basic")
    if opts.ofl_font or opts.exact_font_sha256:
        if not opts.ofl_font:
            parser.error("--exact-font-sha256 requires --ofl-font")
        uploads["font"]=opts.ofl_font
        extra["fontPolicy"]=dict(license="OFL",mode="preferred")
        if opts.exact_font_sha256:
            extra["fontPolicy"].update(mode="exact",sha256=opts.exact_font_sha256)
    p=ws.create(opts.name or opts.video.stem)
    print("PROJECT",p.path,flush=True)
    state=new_episode(p,dict(keepMix=opts.keep_mix,noMusic=opts.no_music,polish=not opts.standard,cinema=opts.cinema,
                             qualityTarget=opts.quality_target or 85,
                             subject=opts.subject,sourcePage=opts.source_page,rememberFootage=opts.remember_footage,**extra),uploads)
    if opts.no_signature:
        state["outputSignature"] = dict(enabled=False)
    p.draft(state,base=None)
    p.accept()
    if opts.cinema:
        summary=state["artDirection"]["director"]["crew"]
        print("CREW",summary["status"],summary["score"],"/",summary["target"],p.path/"timeline"/"crew"/summary["pack"])
        if summary["status"]=="blocked" and not opts.draft_only:
            from .polish.crew import ROLES
            for issue in summary["issues"]:
                print(issue["sceneId"],ROLES[issue["owner"]],issue["reason"],issue["action"])
            parser.exit(2,"审片未通过，工程已保留。请在工作台修正后点击「定向修复并复审」。\n")
    print("SHOTS",[s["kind"] for s in state["artDirection"]["director"]["shots"]],flush=True)
    if not opts.draft_only:
        with JobCenter(p) as center:
            result=center.wait(submit_export(center))
            if result["status"]!="completed":
                raise RuntimeError(result["error"])
            print(json.dumps(result["completed"]["deliver"],ensure_ascii=False))


if __name__=="__main__":
    main()
