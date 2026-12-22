"""Opt-in editorial intake for the native timeline, without an intermediate movie."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from .core import ROOT, repair_talk
from .gateway import require
from .storage import Timeline, asset_sha, canonical, write


def repair(p, source, frames, transcript, faces, policy):
    from .autocut import as_srt
    original = Timeline.create(source,frames)
    mode = policy.get("mode","off")
    if mode=="off":
        return original,transcript,faces
    require(mode=="basic","invalid-repair-mode")
    with TemporaryDirectory() as tmp:
        srt=Path(tmp)/"spoken.srt"
        srt.write_text(as_srt(transcript["lines"]),encoding="utf-8")
        result=repair_talk.plan(p.path/source["path"],mode="basic",confirmed_blank=policy.get("windows"),
                                anchors=policy.get("anchors"),srt=srt)
    report={k:v for k,v in result.items() if k in ("status","checks","mode","reason","normalizedAnchors")}
    report.update(sourceSha256=source["sha256"],cutsApplied=False)
    if result["status"]!="ready":
        write(p.path/"timeline/repair.json",canonical(report))
        return original,transcript,faces
    edit=result["editMap"]
    require(edit["source"]["sha256"]==source["sha256"] and edit["sourceFrames"]==frames,
            "repair-clock-mismatch")
    cuts=[(r["startFrame"],r["endFrame"]) for r in edit["removed"]]
    timeline=Timeline.create(source,frames,cuts,mode="basic")
    require(timeline.data["kept"]==edit["kept"],"repair-kept-mismatch")
    mapped=deepcopy(transcript)
    for line in mapped["lines"]:
        first,last=line["startFrame"],line["endFrame"]
        a,b=timeline.convert(first),timeline.convert(last-1)+1
        require(b-a==last-first,"cut-through-caption")
        line.update(startFrame=a,endFrame=b)
    if "tokens" in mapped:
        mapped["tokens"]=[[timeline.convert(t),v] for t,v in mapped["tokens"]]
    mapped_faces=[dict(x,frame=timeline.convert(x["frame"])) for x in faces
                  if any(k["sourceStartFrame"]<=x["frame"]<k["sourceEndFrame"] for k in edit["kept"])]
    report.update(cutsApplied=True,removed=edit["removed"],kept=edit["kept"],
                  mapFingerprint=timeline.data["fingerprint"],playbackRateChanged=False)
    write(p.path/"timeline/original-speech.json",canonical(transcript))
    write(p.path/"timeline/repair.json",canonical(report))
    return timeline,mapped,mapped_faces


def subtitle_font(p,state,policy,path=None):
    """Prefer a supplied licensed TrueType face. Verify actual subtitle coverage."""
    mode=policy.get("mode","preferred")
    require(mode in ("preferred","exact"),"invalid-font-mode")
    fallback=ROOT/"assets/fonts/NotoSansSC.ttf"
    name="Aqin"
    reason=None
    selected=fallback
    chars={ord(c) for scene in state["scenes"] for n in scene["nodes"] if n["type"]=="subtitle-layer"
           for c in n["text"] if not c.isspace()}
    try:
        if path is None:
            raise ValueError("no-file")
        path=Path(path)
        require(policy.get("license")=="OFL" and path.suffix.lower()==".ttf","OFL-TTF-required")
        identity=asset_sha(path)
        require(policy.get("sha256",identity)==identity,"font-digest-mismatch")
        from fontTools.ttLib import TTFont, TTLibError
        try:
            with TTFont(path) as font:
                require(chars<=set(font.getBestCmap() or {}),"missing-glyphs")
        except TTLibError as exc:
            raise ValueError("invalid-font") from exc
        record=p.ingest(path)
        require(record["sha256"]==identity,"font-changed")
        name="font"+identity[:12]
        state["assets"][name]=dict(record,fontLicense="OFL")
        selected=p.path/record["path"]
    except (ValueError,ImportError,OSError) as exc:
        if mode=="exact":
            raise ValueError("exact-font-unavailable") from exc
        reason=str(exc) if isinstance(exc,ValueError) else type(exc).__name__
    direction=state["artDirection"]
    direction.setdefault("subtitleStyle",{})["font"]=name
    direction["fontPolicy"]=dict(mode=mode,selected=name,sha256=asset_sha(selected),
                                 fallback="Noto Sans SC",substituted=bool(reason),reason=reason)
    return name
