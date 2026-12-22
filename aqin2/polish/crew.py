"""Local seven-role production. Only the footage worker may ingest media.
All three specialist jobs see the same immutable director decisions, then join in shot order.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import re

from ..storage import canonical, sha, write

ROLES = dict(writer="编导", director="导演", footage="素材师", design="设计师",
             motion="动效师", edit="剪辑师", review="审片师")
PARALLEL = ("footage", "design", "motion")
STAGES = [["writer"], ["director"], list(PARALLEL), ["edit"], ["review"]]


def script(transcript):
    """Extract speech functions without inventing words or modifying the narration clock."""
    from .planner import CAUTION, words
    rows = []
    lines = transcript["lines"]
    for i, cue in enumerate(lines):
        text = cue["text"]
        role = ("开场" if not i else "收束" if i == len(lines)-1 else
                "转折" if re.search("然而|但是|却|反而|其实|很少", text) else
                "问题" if re.search("[？?]|为什么|如何|怎么", text) else
                "依据" if re.search(r"\d|例如|比如|反馈|实测", text) else "陈述")
        rows.append(dict(index=i, text=text, startFrame=cue["startFrame"], endFrame=cue["endFrame"],
                         intent=role, keywords=words(text), verify=bool(CAUTION.search(text))))
    return rows


def direct(lines, frames, layout, faces):
    from ..director import cut
    return cut(lines, frames, layout, faces)


def _footage(index, shots, layout):
    result = []
    for i, original in enumerate(shots):
        shot = deepcopy(original)
        if shot["kind"] == "polish":
            index.resolve(shot, i, layout)
        result.append(shot)
    return result


def _design(shots, lines, layout):
    """Fit by glyph count and leave a fixed gutter on both sides of the caption."""
    wide = layout == "landscape"
    width = round((1920 if wide else 1080)*.89)
    result = []
    for shot in shots:
        captions = []
        for row in lines[shot["first"]:shot["last"]]:
            units = sum(.62 if c.isascii() and not c.isupper() else 1 for c in row["text"])
            size = min(50 if wide else 54, max(30, int((width-16)/(units+.65))))
            captions.append(dict(width=width, fontSize=size))
        result.append(captions)
    return result


def _motion(shots, lines):
    """Propose transitions from the outgoing action, preserving protected motion windows."""
    cuts = []
    for i, shot in enumerate(shots):
        prev = shots[i-1] if i else None
        pivot = lines[shot["first"]].get("intent") == "转折"
        wipe = bool(prev and prev.get("effect") and (pivot or prev["effect"] in ("clock", "receipt", "path", "camera"))
                    and shot.get("effect") and shot["effect"] != prev.get("effect")
                    and min(s["endFrame"]-s["startFrame"] for s in (prev, shot)) >= 112)
        beat = shot.get("params", {}).get("beat")
        duration = shot["endFrame"]-shot["startFrame"]
        if beat is not None and duration >= 47:
            beat = max(16, min(duration-31, beat))
        cuts.append(dict(wipe=wipe, beat=beat))
    return cuts


def join_cut(prev, shot, proposed, assets=None):
    """Reconcile a proposed wipe with the actual footage after the three workers join."""
    left, right = prev.get("camera"), shot.get("camera")
    # Slots still identify the originals even after a mask split. One video may have
    # multiple cutaway IDs, one for each source IN. Compare content, not registry keys.
    def sources(item):
        return {(assets or {}).get(k,{}).get("sha256") or k for k,_ in item.get("slots",())}
    shared = sources(prev) & sources(shot)
    prev.pop("exitWipe",None)
    shot.pop("enterWipe",None)
    # A new mask would break the object match. Different renderers have incompatible wipe geometry.
    if shared or {left, right} == {"order", "product"} or bool(left) != bool(right):
        return
    if proposed and min(s["endFrame"]-s["startFrame"] for s in (prev,shot)) >= 112:
        prev["exitWipe"] = shot["enterWipe"] = True


def compose(index, shots, layout, lines):
    """Barrier before editing. Failed tasks propagate instead of accepting partial boards."""
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="aqin-crew") as team:
        jobs = [team.submit(_footage, index, shots, layout),
                team.submit(_design, shots, lines, layout),
                team.submit(_motion, shots, lines)]
        media, designs, moves = [job.result() for job in jobs]
    if not len(shots) == len(media) == len(designs) == len(moves):
        raise ValueError("三路交付数量与导演分镜不一致")
    for i, (shot, sizes, motion) in enumerate(zip(media, designs, moves, strict=True)):
        if len(sizes) != shot["last"]-shot["first"]:
            raise ValueError("字幕设计与分镜台词数量不一致")
        shot["intents"] = [r["intent"] for r in lines[shot["first"]:shot["last"]] if "intent" in r]
        shot["captionDesign"] = sizes
        shot.pop("enterWipe", None)
        shot.pop("exitWipe", None)
        if i:
            join_cut(media[i-1],shot,motion["wipe"],getattr(getattr(index,"pool",None),"assets",None))
        if shot.get("camera") and motion["beat"] is not None:
            if shot["params"]["beat"] != motion["beat"]:
                index.repairs.append(dict(no=i+1,issue="为动作保留阅读时间",
                                          before=shot["params"]["beat"],after=motion["beat"]))
                shot["params"]["beat"] = motion["beat"]
            shot["directionProps"]["beat"] = motion["beat"]
    shots[:] = media
    index.review(shots, True)
    index.remaining = index.review(shots)


def settings(state):
    return state.get("artDirection", {}).get("director", {}).get("crew")


def artifacts(state, report):
    """Reconstruct the handoff from the actual revision, never stale build-time scene text."""
    plan = state["artDirection"]["director"]
    cfg = settings(state)
    polish = plan["polish"]
    evidence = state["contentEvidence"]["units"]
    voice = state["audioPlan"]["voice"]["sourceAssetId"]
    script_rows = [dict(row, ref=u["id"]) for row, u in zip(cfg["script"], evidence, strict=True)]
    docs = dict(writer=dict(source=state["assets"][voice]["sha256"], lines=script_rows,
                            removed=state["editMap"]["removed"]),
                director=[], footage=dict(subject=polish.get("subject"), sources=polish["selected"],
                    issues=polish["issues"], layers=polish["cinema"]["regions"], shots=[]),
                design=[], motion=[], edit=dict(music=state["audioPlan"]["music"],
                    voice=voice, frames=state["canvas"]["durationFrames"], scenes=[]), review=report)
    for i, sc in enumerate(state["scenes"]):
        sid = sc["sceneId"]
        nodes = sc["nodes"]
        shot = plan["shots"][i]
        style = {n["nodeId"]: n["props"] for n in nodes if n.get("props")}
        subs = [n for n in nodes if n["type"] == "subtitle-layer"]
        cues = {c["cueId"]: c.get("frame") for c in sc["anchors"]}
        hits = [dict(e, frame=cues.get(e.get("boundTrackAnchor"), e.get("outputFrame")))
                for e in state["audioPlan"]["soundEvents"] if e.get("boundSceneId") == sid]
        docs["director"].append(dict(sceneId=sid, refs=sc["ownershipRefs"], intent=sc.get("directionNote"),
            functions=shot.get("intents",[]),
            start=sc["startFrame"], end=sc["endFrame"], kind=shot.get("camera") or shot.get("effect") or shot["kind"],
            text="".join(n["text"] for n in subs)))
        docs["footage"]["shots"].append(dict(sceneId=sid, bindings=[
            dict(assetId=b["assetId"], sourceIn=b.get("trimStartFrame"), sha256=state["assets"][b["assetId"]]["sha256"])
            for n in nodes for b in (n, *n.get("motionBindings", [])) if b.get("assetId")]))
        docs["design"].append(dict(sceneId=sid, components=style,
            captions=[{k:n.get(k) for k in ("x","y","width","height","fontSize","color","stroke")} for n in subs]))
        docs["motion"].append(dict(sceneId=sid, enter=bool(shot.get("enterWipe")), exit=bool(shot.get("exitWipe")),
            anchors=cues, tracks={n["nodeId"]:n["tracks"] for n in nodes if n.get("tracks")}, events=hits))
        docs["edit"]["scenes"].append(dict(sceneId=sid, start=sc["startFrame"], end=sc["endFrame"],
            subtitles=[dict(text=n["text"], start=sc["startFrame"]+n["inFrame"],
                            end=sc["startFrame"]+n["outFrame"]) for n in subs]))
        if "motionReview" in report:
            take = report["motionReview"]["shots"][i]
            docs["director"][-1]["focus"] = take["focus"]
            docs["design"][-1]["space"] = take["space"]
            docs["motion"][-1].update(action=take["action"], beatFrame=take["beat"], controls=take["controls"])
            docs["edit"]["scenes"][-1]["handoff"] = take["handoff"]
    return docs


def save_pack(project, state, report):
    """Content-addressed pack. Commit its manifest last; never overwrite another review."""
    docs = artifacts(state, report)
    payloads = {name:canonical(doc) for name, doc in docs.items()}
    manifest = dict(schema="aqin-crew/1", stages=STAGES, roles=ROLES,
                    files={name+".json":sha(data) for name, data in payloads.items()})
    for _ in range(3):
        key = sha(canonical(manifest))
        folder = project.path/"timeline"/"crew"/key
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in [*payloads.items(), ("manifest",canonical(manifest))]:
            path = folder/(name+".json")
            try:
                write(path, data)
            except FileExistsError:
                if path.read_bytes() != data:
                    # Leave damaged handoffs intact for investigation. Write a fresh pack.
                    manifest["replacesDamaged"] = key
                    break
        else:
            return key
    raise ValueError("角色交付目录内有多次冲突，请检查工程文件")
