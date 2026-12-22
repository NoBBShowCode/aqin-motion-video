"""Read-only inspection of real rendered pixels, separate from the native geometry audit."""
import base64
from pathlib import Path
import tempfile
import cv2
import numpy as np
from . import motion


def face_detector():
    from ..setup_asr import HOME, FACE_SHA, valid
    model=HOME/"yunet.onnx"
    if valid(model,FACE_SHA):
        return cv2.FaceDetectorYN_create(str(model),"",(320,320),.75)
    return None


def inspect_image(image,caption=None,detector=None):
    if image is None:
        raise ValueError("无法读入审片帧")
    height,width=image.shape[:2]
    w,h=(320,round(320*height/width)) if width<height else (round(320*width/height),320)
    im=cv2.resize(image,(w,h),interpolation=cv2.INTER_AREA)
    gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    issues=[]
    l,hist=np.percentile(gray,[2,98])
    if hist-l<24:
        issues.append("画面层次偏少，检查空帧或暗场")
    caption_contrast=None
    if caption:
        a,b=caption
        section=gray[max(0,int(a*h)):min(h,round(b*h))]
        if section.size:
            low,high=np.percentile(section,[10,98])
            caption_contrast=round(float(high-low),1)
            if caption_contrast<65:
                issues.append("字幕区反差偏低，复核字色和底图")
    faces=[]
    if detector is not None:
        detector.setInputSize((w,h))
        _,detections=detector.detect(im)
        for row in detections if detections is not None else []:
            x,y,r,d=row[:4]
            if r/w<.085:
                continue
            box=[round(float(v),3) for v in [x/w,y/h,(x+r)/w,(y+d)/h]]
            faces.append(box)
            if caption and max(box[1],caption[0])<min(box[3],caption[1]):
                issues.append("人脸与字幕带相交，检查主讲人位置")
            if box[0]<.01 or box[2]>.99 or box[1]<.01:
                issues.append("有面部贴边，检查取景意图")
    return dict(brightness=round(float(gray.mean()),1),contrast=round(float(hist-l),1),
                captionContrast=caption_contrast,faces=faces,faceDetection=detector is not None,
                issues=list(dict.fromkeys(issues)))


def inspect_at(state,frame,image,detector):
    if not 0<=frame<state["canvas"]["durationFrames"]:
        raise ValueError("审片帧越界")
    s=next(sc for sc in state["scenes"] if sc["startFrame"]<=frame<sc["endFrame"])
    name=s["sceneId"]
    rel=frame-s["startFrame"]
    sub=next((n for n in s["nodes"] if n["type"]=="subtitle-layer" and
              n.get("inFrame",0)<=rel<n.get("outFrame",s["endFrame"]-s["startFrame"])),None)
    height=state["canvas"]["height"]
    band=(sub["y"]/height,(sub["y"]+sub["height"])/height) if sub else None
    return dict(frame=frame,sceneId=name,**inspect_image(image,band,detector))


def thumbnail(project,state,index):
    """One lazy thumbnail of the current revision, never a screenshot from an older project."""
    from ..media import prepare
    from ..packages import run_audit
    if type(index) is not int or not 0<=index<len(state["scenes"]):
        raise ValueError("镜头编号越界")
    sc=state["scenes"][index]
    a,b=sc["startFrame"],sc["endFrame"]
    chosen=next((n for n in sc["nodes"] if n.get("props",{}).get("beat") is not None),None)
    beat=chosen["props"]["beat"] if chosen else int((b-a)*.6)
    f=max(a,min(b-1,a+max(int((b-a)*.57),beat+18)))
    with tempfile.TemporaryDirectory() as scratch:
        spec,files,_=prepare(project,state,Path(scratch),still=f)
        data=run_audit([dict(project=spec,stillFrame=f)],files)[0]
    image=cv2.imdecode(np.frombuffer(base64.b64decode(data["png"]),np.uint8),cv2.IMREAD_COLOR)
    report=inspect_at(state,f,image,face_detector())
    h,w=image.shape[:2]
    scale=432/max(w,h)
    thumb=cv2.resize(image,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA)
    report["image"]=base64.b64encode(cv2.imencode(".jpg",thumb,[cv2.IMWRITE_JPEG_QUALITY,87])[1]).decode()
    return report


class MotionScan:
    """Scan every output frame. Review windows control playback only, never detection."""
    def __init__(self, state):
        self.report = motion.plan(state)
        self.points = range(state["canvas"]["durationFrames"])
        self.radius = round(.45*state["canvas"]["fps"])
        self.last = self.prior = None
        self.steps = {}
        self.flags = []

    def feed(self, f, image):
        if f!=len(self.steps):
            raise ValueError("动态复核缺帧或顺序错误")
        h, w = image.shape[:2]
        # Avoid the running signature and lower caption band. Never infer mass or depth from this crop.
        crop = image[int(h*.11):int(h*.77),int(w*.04):int(w*.96)]
        thumb = cv2.cvtColor(cv2.resize(crop,(96,96),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        delta = float(cv2.absdiff(self.last,thumb).mean()) if self.last is not None else 0.
        self.steps[f] = round(delta,2)
        if float((thumb<25).mean())>.985:
            self.flags.append((f,"dark"))
        elif float((thumb>238).mean())>.985:
            self.flags.append((f,"light"))
        if self.prior is not None and min(self.steps[f-1],delta)>20:
            if cv2.absdiff(self.prior,thumb).mean()<min(8.,delta*.25):
                self.flags.append((f-1,"pulse"))
        self.prior,self.last = self.last,thumb

    def finish(self):
        if len(self.steps)!=len(self.points):
            raise ValueError("动态复核缺帧")
        notes = {"dark":"近全暗，核对遮罩或黑帧","light":"近全亮，核对闪白或过曝",
                 "pulse":"单帧突变后恢复，逐帧核对闪帧和素材取帧"}
        alerts = []
        for f,code in sorted(self.flags,key=lambda row:(row[1],row[0])):
            if alerts and alerts[-1]["code"]==code and alerts[-1]["end"]==f:
                alerts[-1]["end"] += 1
            else:
                alerts.append(dict(code=code,start=f,end=f+1,note=notes[code]))
        alerts.sort(key=lambda r:r["start"])
        windows = self.report["windows"]
        for alert in alerts:
            f = alert["start"]
            shot = next(s for s in self.report["shots"] if s["start"]<=f<s["end"])
            if any(w["no"]==shot["no"] and w["start"]<=f<w["end"] for w in windows):
                continue
            windows.append(dict(no=shot["no"],sceneId=shot["sceneId"],kind="alert",frame=f,
                                start=max(0,f-self.radius),end=min(len(self.points),alert["end"]+self.radius),
                                owner="edit",check=alert["note"]))
        windows.sort(key=lambda w:w["frame"])
        for row in windows:
            a,b = row["start"],row["end"]
            peak = max(range(a+1,b),key=self.steps.get,default=None)
            row.update(peakFrame=peak, peakChange=self.steps.get(peak),
                       alerts=[i for i,x in enumerate(alerts) if x["start"]<b and x["end"]>a])
        self.report.update(alerts=alerts, framesChecked=len(self.steps),
                           note="逐帧检查中央区域的亮度和相邻帧变化，另列每个音效落点。提示需回看，变化峰值不计分。")
        return self.report


def review_video(state,path):
    """Full decode and temporal scan, plus two detailed stills per shot."""
    detector=face_detector()
    total=state["canvas"]["durationFrames"]
    points=set()
    for sc in state["scenes"]:
        a,b=sc["startFrame"],sc["endFrame"]
        points.update([a+(b-a)//3,a+(b-a)*3//4])
    scan=MotionScan(state)
    src=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    findings=[]
    still=[]
    previous=None
    run=0
    try:
        if not src.isOpened() or abs(src.get(cv2.CAP_PROP_FPS)-state["canvas"]["fps"])>.001:
            raise ValueError("无法读取影片或帧率不符")
        if (src.get(cv2.CAP_PROP_FRAME_WIDTH),src.get(cv2.CAP_PROP_FRAME_HEIGHT)) != (
                state["canvas"]["width"],state["canvas"]["height"]):
            raise ValueError("成片尺寸与工程不符")
        for f in range(total):
            if not src.grab():
                raise ValueError("解码提前结束 "+str(f))
            ok,image=src.retrieve()
            if not ok:
                raise ValueError("画面解码失败 "+str(f))
            if f in points:
                findings.append(inspect_at(state,f,image,detector))
            scan.feed(f,image)
            if not f%10:
                sample=cv2.resize(image,(48,64),interpolation=cv2.INTER_AREA)[5:52]
                if previous is not None and cv2.absdiff(previous,sample).mean()<.42:
                    run+=10
                else:
                    if run>=150:
                        still.append([f-10-run,f-10])
                    run=0
                previous=sample
        if run>=150:
            still.append([total-run-1,total-1])
        if src.grab():
            raise ValueError("成片超过工程时长")
    finally:
        src.release()
    return dict(revision=state.get("revisionId"),frames=total,samples=findings,
                lowMotion=still,issues=sum(len(s["issues"]) for s in findings),humanReview="pending",
                motionReview=scan.finish())


def reference_profile(path, *, limit=600):
    """Distribution only. A different spoken script or duration cannot be matched frame by frame."""
    src=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    values=[]
    last=None
    try:
        fps=src.get(cv2.CAP_PROP_FPS)
        count=int(src.get(cv2.CAP_PROP_FRAME_COUNT))
        if fps<=0 or count<=0 or not src.isOpened():
            raise ValueError("参考片无法读取")
        step=max(1,round(fps/3),-(-count//limit))
        for f in range(count):
            if not src.grab():
                break
            if f%step:
                continue
            ok,im=src.retrieve()
            if not ok:
                raise ValueError(f"参考片取帧失败 {f}")
            small=cv2.resize(im,(144,144),interpolation=cv2.INTER_AREA)
            gray=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
            sat=cv2.cvtColor(small,cv2.COLOR_BGR2HSV)[:,:,1]
            values.append([float(np.mean(gray)),float(np.std(gray)),float(np.median(sat)),
                           float((cv2.Canny(gray,60,160)>0).mean()),float(np.mean(gray<40)),
                           float(cv2.absdiff(gray,last).mean()) if last is not None else 0.])
            last=gray
    finally:
        src.release()
    if not values:
        raise ValueError("未读到参考画面")
    names=["luma","contrast","saturation","edgeDensity","shadowShare","change"]
    median=np.median(values,axis=0)
    return dict(samples=len(values),interval=round(step/fps,4),
                median={k:round(float(v),4) for k,v in zip(names,median)})


def compare_profiles(current,reference):
    diff={k:round(v-reference["median"][k],4) for k,v in current["median"].items()}
    if abs(current["interval"]-reference["interval"])>.04:
        diff.pop("change",None)
    return dict(current=current,reference=reference,delta=diff,
                note="中位数差值只描述风格。采样间隔不同的镜头变化量不参与对比。")


def review_cut(state,video,reference=None):
    result=review_video(state,video)
    if reference is not None:
        result["style"]=compare_profiles(reference_profile(video),reference_profile(reference))
    seen={}
    result["repeatCandidates"]=[]
    for sc in state["scenes"]:
        keys=tuple(sorted(b["assetId"] for node in sc["nodes"] for b in node.get("motionBindings",[])
                          if b["type"]=="media-frame"))
        if keys and keys in seen and sc["startFrame"]-seen[keys][1]<480:
            result["repeatCandidates"].append([seen[keys][0],sc["sceneId"]])
        if keys:
            seen[keys]=(sc["sceneId"],sc["endFrame"])
    return result


def preflight(project,state,limit=4):
    """Test a small risk-ordered set of uncommitted scenes. Keep only proven improvements."""
    plan=state["artDirection"]["director"]
    report=plan["polish"]["cinema"]
    checks=report["preflight"]=[]
    candidates=[]
    for i,(sc,shot) in enumerate(zip(state["scenes"],plan["shots"])):
        if not shot.get("camera"):
            continue
        node=next((n for n in sc["nodes"] if n["nodeId"]=="polish"),None)
        if node and "scrim" in node["props"]:
            candidates.append((shot["camera"]!="host",i,node,shot))
    for _,i,node,shot in sorted(candidates)[:limit]:
        def sample():
            frame=thumbnail(project,state,i)
            frame.pop("image",None)
            return frame
        props=node["props"]
        backup=props.copy()
        check={"no":i+1}
        checks.append(check)
        try:
            first=check["before"]=sample()
            if any("人脸" in m or "面部贴边" in m for m in first["issues"]) and props.get("zoom"):
                props["zoom"]=0
            if any("字幕区反差" in m for m in first["issues"]):
                props["scrim"]=56
            final=first
            if props!=backup:
                retry=check["retry"]=sample()
                if set(retry["issues"])<set(first["issues"]) and len(retry["faces"])>=len(first["faces"]):
                    final=retry
                    changes={k:v for k,v in props.items() if v!=backup[k]}
                    report["repairs"].append(dict(no=i+1,issue="抽帧复查后修正取景或字幕底色",
                                                 before={k:backup[k] for k in changes},after=changes))
                    shot["directionProps"].update(changes)
                    if "zoom" in changes:
                        shot["params"]["zoom"]=changes["zoom"]
                    check["accepted"]=True
                else:
                    props.update(backup)
                    check["accepted"]=False
            for issue in final["issues"]:
                report["issues"].append(dict(no=i+1,issue=issue))
        except Exception as exc:
            props.update(backup)
            check["error"]=type(exc).__name__
            report["issues"].append(dict(no=i+1,issue="未能自动抽帧，需手动复查此镜"))
            break
