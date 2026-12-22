"""Portable editorial plan. No renderer, workspace, model or network dependency."""
import hashlib
import json
import re
from pathlib import Path

from shortlist import match

SCHEMA = "motion-plan/1"
FIELDS = ("intent", "visual", "motion", "space", "handoff", "sound")


def read(path):
    return json.loads(Path(path).read_text("utf-8-sig"))


def digest(path):
    with Path(path).open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def write(path, data):
    path = Path(path)
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as fp:
        fp.write(payload+"\n")


def read_srt(path, fps):
    def stamp(t):
        if not re.fullmatch(r"\d{2,}:[0-5]\d:[0-5]\d[,.]\d{3}", t):
            raise ValueError("SRT 时间码无效 "+t)
        h,m,s,ms = map(int,re.split("[:,.]",t))
        return round((((h*60+m)*60+s)*1000+ms)*fps/1000)
    lines = []
    for i, block in enumerate(re.split(r"\n\s*\n",Path(path).read_text("utf-8-sig").strip()),1):
        rows = block.strip().splitlines()
        if rows and rows[0].isdigit():
            rows.pop(0)
        if len(rows)<2 or rows[0].count("-->")!=1:
            raise ValueError(f"SRT 第 {i} 条缺时间或正文")
        a,b = [stamp(t.strip()) for t in rows[0].split("-->")]
        lines.append(dict(startFrame=a,endFrame=b,text=" ".join(rows[1:]).strip()))
    return lines


def suggest(text, i, count):
    """Reviewable prompts only. Never infer a source, fabricate a spoken timestamp or cut audio."""
    if re.search("但是|然而|反而|其实|相反|却|还是|并非|不是",text):
        intent,visual,action = "转折","比较两端或回到真人判断","听到转折再移焦，保留限定词"
    elif re.search("价格|成本|利润|增长|销量|[0-9%％]",text):
        intent,visual,action = "数量关系","核对原始数字和单位，再安排图解","分步揭示，不提前显示结论"
    elif re.search("工艺|产品|组装|使用|操作|拆|安装|材质",text):
        intent,visual,action = "实物证据","核对主体，找实拍全貌及操作特写","保留接触、受力及动作结果"
    elif not i:
        intent,visual,action = "开场","首帧给出核心对象","第一处真实重音落定主标题"
    elif i==count-1:
        intent,visual,action = "收束","真人或可核实的结果","保留表情和尾音"
    else:
        intent,visual,action = "叙述","优先保留真人，标出需补的实物","跟随手势与语气，避免重复推拉"
    return dict(intent=intent,visual=visual,motion=action,
                space="核对主体、眼线和字幕留白，按景别处理遮挡",
                handoff="首帧检查主体" if not i else "检查上一镜焦点和声尾，按语义决定切点",
                sound="保留原声，实听后确认动作与音效落点")


def validate(plan):
    if not isinstance(plan,dict) or plan.get("schema")!=SCHEMA:
        raise ValueError("未知导演计划版本")
    fps,rows = plan.get("fps"),plan.get("shots")
    if type(fps) is not int or not 1<=fps<=240 or not isinstance(rows,list) or not rows:
        raise ValueError("需要 1–240 的整数 fps 和非空 shots")
    if not isinstance(plan.get("subject",""),str):
        raise ValueError("主体应为文字")
    if "videoSha256" in plan and not re.fullmatch("[0-9a-f]{64}",str(plan["videoSha256"])):
        raise ValueError("视频摘要格式错误")
    last, ids = 0,set()
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict):
            raise ValueError(f"第 {i} 条格式错误")
        a,b = row.get("startFrame"),row.get("endFrame")
        if not (type(a) is type(b) is int and last<=a<b):
            raise ValueError(f"第 {i} 条时间倒序、重叠或越界")
        for k in ("id","text",*FIELDS):
            if not isinstance(row.get(k),str) or not row[k].strip():
                raise ValueError(f"第 {i} 条缺少 {k}")
        if row["id"] in ids:
            raise ValueError("重复的镜头编号 "+row["id"])
        if "actionFrame" in row and not (type(row["actionFrame"]) is int and a<=row["actionFrame"]<b):
            raise ValueError(f"第 {i} 条动作帧超出区间")
        last=b
        ids.add(row["id"])
    return rows


def pacing(scenes, subs, kept, fps):
    """Cue review points, never change the speed, speech or subtitles."""
    captions_at_risk, rapid, clusters = [], [], []
    cuts = {a for a, _, _, _ in kept[1:]}
    for a, b, text in subs:
        duration = b - a
        units = sum(.5 if c.isascii() else 1 for c in text if c.isalnum())
        near = any(min(abs(c-a), abs(c-b)) <= 2 for c in cuts)
        if duration < .45*fps or (units >= 5 and units*fps > 9*duration):
            captions_at_risk.append(dict(frame=a, frames=duration, line=text, atSplice=near,
                                         reason="疑似删剪残留" if near and duration < .45*fps else "复核字幕阅读时长"))
    lengths = [s["endFrame"]-s["startFrame"] for s in scenes]
    for i, (sc, frames) in enumerate(zip(scenes, lengths)):
        if frames < 1.9*fps:
            rapid.append(dict(scene=sc["sceneId"], frame=sc["startFrame"], frames=frames))
        if i >= 2 and sum(lengths[i-2:i+1]) < 7*fps:
            clusters.append(dict(start=scenes[i-2]["startFrame"], end=sc["endFrame"],
                                 scenes=[x["sceneId"] for x in scenes[i-2:i+1]]))
    return dict(shortCaptions=captions_at_risk, shortScenes=rapid, denseRuns=clusters,
                shortestCaptionFrames=min((b-a for a,b,_ in subs), default=None),
                shortestSceneFrames=min(lengths, default=None))


def check(plan):
    rows = validate(plan)
    scenes = [dict(r,sceneId=r["id"]) for r in rows]
    subs = [(r["startFrame"],r["endFrame"],r["text"]) for r in rows]
    return dict(schema=SCHEMA, fps=plan["fps"], shots=len(rows), lastCueEnd=rows[-1]["endFrame"],
                pacing=pacing(scenes,subs,[],plan["fps"]),humanReview="pending")


def build(srt, fps, subject, library=None, video=None):
    if type(fps) is not int or not 1<=fps<=240:
        raise ValueError("需要 1–240 的整数 fps")
    lines=read_srt(srt,fps)
    rows=[dict(id=f"cue-{i+1:04d}",**line,**suggest(line["text"],i,len(lines)))
          for i,line in enumerate(lines)]
    plan=dict(schema=SCHEMA,fps=fps,subject=subject,shots=rows)
    validate(plan)
    if video:
        plan["videoSha256"]=digest(video)
    if library:
        if not subject.strip():
            raise ValueError("匹配素材库需要明确主体")
        for row,result in zip(rows,match(plan,read(library),subject)["shots"],strict=True):
            row["candidates"]=result["candidates"]
    return plan
