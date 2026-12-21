"""Build draft operations for borrowing a native motion track, never a v1 fragment."""
from .gateway import require
from .media import nodes


def sample(track, frame):
    if frame <= track[0]["frame"]:
        return track[0]["value"]
    for left, right in zip(track, track[1:]):
        if frame <= right["frame"]:
            t = (frame-left["frame"])/(right["frame"]-left["frame"])
            return left["value"] + t*(right["value"]-left["value"])
    return track[-1]["value"]


def borrow_action(source, target, node_id, *, first, length, direction, handle=12):
    """Take a frame interval of a self-contained native card. Leave target text and identity intact."""
    require(source.get("type")=="card" and source.get("standaloneAction") is True
            and not source.get("splitPolicy") and not source.get("unitId"), "atomic-or-dependent-action")
    require(all(type(n) is int and n>0 for n in (handle,length)) and type(first) is int and first>=0
            and first+length<=source["outFrame"] and first>=source.get("inFrame",0), "invalid-range")
    duration = target["endFrame"]-target["startFrame"]
    windows=target.get("protectedMotionWindows",[])+target.get("elasticHoldWindows",[])
    require(duration >= length+2*handle and (not windows or max(w["endFrame"] for w in windows)==duration),
            "needs-retiming")
    card = next((n for n in nodes(target["nodes"]) if n["nodeId"]==node_id), None)
    require(card and card["type"]=="card" and (not card.get("startCueId") or any(
            a.get("cueId")==card["startCueId"] and a["frame"]==target["startFrame"] for a in target["anchors"]))
            and not card.get("inFrame") and card.get("outFrame",duration)>=duration, "invalid-target")
    ops = []
    def op(prop,value):
        ops.append(dict(op="set",sceneId=target["sceneId"],nodeId=node_id,prop=prop,value=value))
    axes = {k:v for k,v in source["tracks"].items() if k in ("x","y","scale")}
    require(axes and set(card.get("tracks",{}))<=set(axes)|{"opacity"}, "incompatible-tracks")
    for key, track in axes.items():
        end = first+length-1
        points = sorted({first,end,*(k["frame"] for k in track if first<k["frame"]<end)})
        op("tracks."+key,[dict(frame=handle+t-first,value=sample(track,t)) for t in points])
    op("tracks.opacity",[dict(frame=f,value=v) for f,v in
                         [(0,0),(handle,1),(handle+length-1,1),(length+2*handle-1,0)]])
    op("fill",direction["colors"][0])
    return dict(operations=ops,dependencies=dict(sourceNodeId=source["nodeId"],targetNodeId=node_id,
                sourceRange=[first,first+length],entry=dict(kind="fade-in",frames=handle),
                exit=dict(kind="fade-out",frames=handle),audio="retain-target-bindings"))
