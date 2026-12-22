"""Review original footage on the plan clock. No assumptions about an editor's cut map."""
import subprocess
from director_core import check


def scan(video,fps):
    # Normalize timestamps, including variable-rate footage, before matching to plan cues.
    cmd=["ffmpeg","-v","error","-nostdin","-xerror","-protocol_whitelist","file,pipe",
         "-i",str(video),"-map","0:v:0","-vf",f"fps={fps},scale=64:64:flags=area,format=gray",
         "-f","rawvideo","pipe:1"]
    alerts=[]
    frames=0
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as proc:
        while pixels:=proc.stdout.read(4096):
            if len(pixels)!=4096:
                raise ValueError("未能完整读取视频帧")
            mean=sum(pixels)/4096
            code="dark" if mean<6 else "bright" if mean>249 else None
            if code:
                if alerts and alerts[-1]["end"]==frames and alerts[-1]["code"]==code:
                    alerts[-1]["end"]+=1
                else:
                    alerts.append(dict(start=frames,end=frames+1,code=code,
                                       note="画面接近全黑，核对是否有意留黑" if code=="dark"
                                       else "画面接近全白，核对是否有意闪白"))
            frames+=1
    if proc.returncode or not frames:
        raise ValueError("FFmpeg 未能完整解码视频")
    return frames,alerts


def review_plan(plan,video,files):
    analysis=check(plan)
    if plan.get("videoSha256") and files["video"]!=plan["videoSha256"]:
        raise ValueError("请使用计划绑定的原片，重新剪辑后需提供对应时间轴")
    rows=plan["shots"]
    fps=plan["fps"]
    frames,alerts=scan(video,fps)
    if analysis["lastCueEnd"]>frames:
        raise ValueError("最后一句超出视频长度")
    shots,windows=[],[]
    def add(kind,frame,owner,note):
        lo,hi=max(0,frame-fps),min(frames,frame+fps+1)
        windows.append(dict(no=i+1,sceneId=row["id"],kind=kind,frame=frame,start=lo,end=hi,
                            owner=owner,check=note,
                            alerts=[j for j,a in enumerate(alerts) if a["start"]<hi and a["end"]>lo]))
    for i,row in enumerate(rows):
        start=row["startFrame"] if i else 0
        end=rows[i+1]["startFrame"] if i+1<len(rows) else frames
        shots.append(dict(no=i+1,sceneId=row["id"],start=start,end=end,
                          focus=row["intent"]+" · "+row["text"],action=row["motion"],
                          space=row["space"],handoff=dict(check=row["handoff"])))
        add("cut" if i else "open",start,"剪辑师",row["visual"])
        if not i and row["startFrame"]:
            add("view",row["startFrame"],"导演",row["visual"])
        if "actionFrame" in row:
            add("cue",row["actionFrame"],"动效师",row["sound"])
        for alert in alerts:
            if start<=alert["start"]<end:
                add("alert",alert["start"],"审片师",alert["note"])
    add("end",frames-1,"剪辑师","复听尾音和确认末帧")
    windows.sort(key=lambda w:w["frame"])
    return dict(revision="plan-"+files["plan"],fps=fps,frames=frames,
                mode="plan-clock",pacing=analysis["pacing"],
                motionReview=dict(shots=shots,windows=windows,alerts=alerts,framesChecked=frames,
                                  humanReview="pending"))
