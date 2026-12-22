"""Compose the entire route or propose a revision-bound local rematch."""
import argparse
import json
from pathlib import Path
from base64 import b64decode
from tempfile import TemporaryDirectory
from uuid import uuid4

from .audio import pcm
from .autocut import bind_music, read_srt
from .catalog_media import validate
from .core import evidence
from .designs import lookup
from .gateway import require
from .packages import MotionLibrary
from .precision import validate_media
from .reuse import new_motion
from .routing import plan
from .storage import Project, Timeline, Workspace, canonical, sha, transaction
from .studio import validate_timing


def _part(p, lib, item, segment, layout, voice, lines, sid):
    design = lookup(lib, dict(unitId=item["unitId"], layout=layout))
    require(sha(design["player"]["code"].encode()) == item["renderer"]
            and design["ref"]["contentSha256"] == item["digest"], "catalog-changed")
    start, end = item["startFrame"], item["endFrame"]
    require(lines and lines[0]["startFrame"] >= start and lines[-1]["endFrame"] <= end,
            "字幕跨越分镜切点，请调整时间")
    uploads = {"voice": voice}
    media = {}
    for name, config in segment.get("evidence", {}).items():
        files = config["files"]
        require(isinstance(files, list) and files, "missing-evidence")
        keys = []
        for path in files:
            key = "slot_"+str(len(uploads))
            uploads[key] = Path(path)
            keys.append(key)
        media[name] = dict(config, uploads=keys)
    rows = [dict(text=q["text"],startFrame=q["startFrame"]-start,endFrame=q["endFrame"]-start) for q in lines]
    opts = dict(layout=layout,noMusic=True,captions=rows,evidence=media,
                cueFrames=segment.get("cueFrames",{}), motionParams=segment.get("params",{}))
    part = new_motion(p,opts,uploads,design,section_frames=end-start)
    scene, = part["scenes"]
    scene.update(sceneId=sid,startFrame=start,endFrame=end,ownershipRefs=[q["id"] for q in lines],
                 anchors=[dict(cueId="speech",clock="narration-source",frame=start)])
    scene["supportingRefs"] = {n["nodeId"]+".text":[q["id"]]
                               for n,q in zip(scene["nodes"][1:],lines,strict=True)}
    for event in part["audioPlan"]["soundEvents"]:
        event.update(eventId=sid+"-"+event["eventId"],boundSceneId=sid)
    return scene, part


def finish(p, state):
    doc = p._validate(state)
    validate_media(p, doc)
    validate_timing(doc)
    validate(doc)
    return doc


def compose(p, lib, brief, saved, voice, srt, music=None):
    current = plan(lib, brief)
    require(current == saved and current["chosen"], "blocked-or-stale-route")
    require(not p.info["headRevision"], "use a new project")
    frames = len(pcm(voice))//3200
    require(frames == current["durationFrames"], "narration-duration-mismatch")
    text, positions = "", []
    for q in read_srt(srt)["lines"]:
        require(0 <= q["startFrame"] < q["endFrame"] <= frames and q["text"].strip()
                and (not positions or q["startFrame"] >= positions[-1]["endFrame"]), "invalid-srt")
        positions.append(dict(q,start=len(text),end=len(text)+len(q["text"])))
        text += q["text"]
    ev = evidence.from_text(text,positions,source_kind="corrected-srt")
    scenes, assets, events, refs = [], {}, [], []
    for i, (seg, item) in enumerate(zip(brief["segments"], current["chosen"]["items"],strict=True)):
        lines = [q for q in ev["units"] if item["startFrame"] <= q["startFrame"] < item["endFrame"]]
        scene, part = _part(p,lib,item,seg,brief["layout"],voice,lines,"s"+str(i+1))
        scenes.append(scene)
        assets.update(part["assets"])
        events.extend(part["audioPlan"]["soundEvents"])
        refs.extend(scene["designRefs"])
    track = bind_music(p, assets, brief, {"music":music} if music else {}, frames)
    state = dict(runtimeCompat=2,canvas=dict(part["canvas"],durationFrames=frames),
                 editMap=Timeline.create(assets["voice"],frames).data,assets=assets,contentEvidence=ev,
                 scenes=scenes,designRefs=refs,leadingSilenceFrames=0,locks=[],
                 artDirection=dict(route=current["chosen"],briefDigest=current["briefDigest"]),
                 audioPlan=dict(voice=dict(sourceAssetId="voice"),music=track,soundEvents=events))
    return finish(p,state)


def propose(p, lib, sid, segment):
    """Return a value object. The caller can compare it without moving HEAD."""
    state = p.snapshot()
    require(not state["editMap"]["removed"] and "route" in state["artDirection"],
            "replan with the edited narration first")
    require(not any(lock.get("sceneId") in (None,sid) for lock in state["locks"]), "locked")
    old = next((s for s in state["scenes"] if s["sceneId"]==sid),None)
    require(old and old.get("designRefs"), "unknown-scene")
    duration = old["endFrame"]-old["startFrame"]
    require(segment.get("frames", duration)==duration, "keep-local-duration")
    layout = state["canvas"]["layout"]
    result = plan(lib, dict(layout=layout, segments=[dict(segment,frames=duration,startFrame=0)]))
    require(result["chosen"], "no-eligible-rematch")
    item = dict(result["chosen"]["items"][0], startFrame=old["startFrame"],endFrame=old["endFrame"])
    lines = [u for u in state["contentEvidence"]["units"] if u["id"] in old["ownershipRefs"]]
    voice = p.path/state["editMap"]["source"]["path"]
    new, part = _part(p,lib,item,segment,layout,voice,lines,sid)
    i = state["scenes"].index(old)
    state["scenes"][i] = new
    state["assets"].update(part["assets"])
    state["designRefs"] = [r for s in state["scenes"] for r in s.get("designRefs",[])]
    sounds = state["audioPlan"]["soundEvents"]
    state["audioPlan"]["soundEvents"] = [e for e in sounds if e.get("boundSceneId")!=sid]+part["audioPlan"]["soundEvents"]
    route = state["artDirection"]["route"]
    route["items"][i] = item
    route["repeats"] = [j for j,a in enumerate(route["items"]) if j and a["unitId"]==route["items"][j-1]["unitId"]]
    route.pop("cost",None)
    state["artDirection"].pop("briefDigest",None)
    proposed = finish(p,state)
    delta = dict(base=state["revisionId"], sceneId=sid, before=old["designRefs"][0]["unitId"],
                 after=item["unitId"],frames=duration,previous=state["scenes"][i-1]["sceneId"] if i else None,
                 following=state["scenes"][i+1]["sceneId"] if i+1<len(state["scenes"]) else None,
                 repeated=route["repeats"],motionDigest=sha(canonical(proposed)))
    return proposed, delta


def adopt(p, lib, proposal, segment):
    with transaction(p):
        require(p.info["headRevision"] == proposal["base"] and not p.info["activeDrafts"],"stale-rematch")
        state, checked = propose(p,lib,proposal["sceneId"],segment)
        require(checked == proposal, "rematch-changed")
        name = "rematch-"+uuid4().hex
        p._draft(state,base=proposal["base"],name=name)
        return p._accept(name,"user")


def preview(p, state, sid, output):
    """Compare the same point in the previous and proposed scene; never mutate HEAD."""
    from .media import prepare
    from .packages import run_audit
    seq = next(s for s in state["scenes"] if s["sceneId"] == sid)
    mid = (seq["startFrame"] + seq["endFrame"])//2
    output.mkdir(exist_ok=False, parents=True)
    for name, doc in (("before", p.snapshot(state["revisionId"])), ("after", state)):
        with TemporaryDirectory() as tmp:
            spec, files, _ = prepare(p, doc, Path(tmp), still=mid)
            shot, = run_audit([dict(project=spec, stillFrame=mid)], files)
            (output/(name+".png")).write_bytes(b64decode(shot["png"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["plan","build","propose","apply"])
    parser.add_argument("brief",type=Path)
    parser.add_argument("--workspace",required=True,type=Path)
    parser.add_argument("--project",type=Path)
    parser.add_argument("--name",default="整片编排")
    parser.add_argument("--scene")
    parser.add_argument("--voice",type=Path)
    parser.add_argument("--srt",type=Path)
    parser.add_argument("--music",type=Path)
    parser.add_argument("--saved",type=Path)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--preview",type=Path)
    args = parser.parse_args()
    ws = Workspace(args.workspace)
    lib = MotionLibrary(ws)
    brief = json.loads(args.brief.read_bytes())
    if args.action=="plan":
        result = plan(lib,brief)
    elif args.action=="build":
        if not all([args.saved,args.voice,args.srt]):
            parser.error("build requires --voice --srt --saved")
        saved = json.loads(args.saved.read_bytes())
        p = ws.create(args.name)
        doc = compose(p,lib,brief,saved,args.voice,args.srt,args.music)
        p.draft(doc,base=None)
        result = dict(project=str(p.path),revision=p.accept())
    else:
        if not args.project:
            parser.error("provide --project")
        p = Project(args.project)
        if args.action=="propose":
            state, result = propose(p,lib,args.scene,brief)
            if args.preview:
                preview(p,state,args.scene,args.preview)
        else:
            if not args.saved:
                parser.error("provide --saved for review")
            result = dict(revision=adopt(p,lib,json.loads(args.saved.read_bytes()),brief))
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False))


if __name__ == "__main__":
    main()
