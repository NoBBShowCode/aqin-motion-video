"""Frame-boundary visual edits. Narration and its source map never move."""
from copy import deepcopy
from uuid import uuid4

from .gateway import require, scenes
from .media import nodes
from .storage import canonical, sha
from .precision import duration, captions, interval, caption_decor, start

VISUAL=("designRefs","directionNote","productionMode","protectedMotionWindows","elasticHoldWindows","maxFrames","minFrames")


def overlay(n):
    return n.get("overlay") is True


def visual(s):
    skip=[x for n in captions(s) for x in caption_decor(s,n)]
    return [n for n in s["nodes"] if n["type"]!="subtitle-layer" and n not in skip and not overlay(n)]


def presenter(s):
    return any(n["type"]=="presenter-window" or n.get("visualKind")=="host" or
               any(b["type"]=="presenter-window" for b in n.get("motionBindings",[])) for n in nodes(visual(s)))


def adjustable(s):
    return all(n["type"]!="component" or n.get("component")=="signal.mjs" or n.get("contractVersion")==2 for n in nodes(visual(s)))


def fits(s,length):
    require(s.get("minFrames",1)<=length<=s.get("maxFrames",216000),"超出视觉方案允许时长")
    fixed=sum(duration(w) for w in s.get("protectedMotionWindows",[]))
    require(length>=fixed,"时长不足，不能截断动作保护窗")
    if length!=duration(s):
        require(adjustable(s),"请先预览升级冻结组件")
        require(not fixed or s.get("elasticHoldWindows"),"没有可伸缩的停留区")
    for n in nodes(visual(s)):
        require(length<=n.get("maxFrames",216000),"超过对象最大时长")
        if not s.get("protectedMotionWindows"):
            require(all(k["frame"]<length for t in n.get("tracks",{}).values() for k in t),"不能截断关键帧")


def clipped(s,a,b,*,partial=False):
    result=[]
    for n in s["nodes"]:
        lo,hi=interval(s,n)
        if hi<=a or lo>=b:
            continue
        is_caption=n["type"]=="subtitle-layer"
        if is_caption or overlay(n):
            require(a<=lo<hi<=b,"字幕或叠加素材跨越新边界，请先调整时码")
        x=deepcopy(n)
        x.pop("startCueId",None)
        x.update(inFrame=max(a,lo)-a,outFrame=min(b,hi)-a)
        delta=a-start(s,n)
        if x["type"]=="media-frame":
            x["trimStartFrame"]=n.get("trimStartFrame",0)+max(0,a-lo)
        if partial and x["type"] not in ("media-frame","subtitle-layer","presenter-window","component"):
            if delta>0:
                for child in nodes([x]):
                    child["clipInFrame"]=child.get("clipInFrame",0)+delta
                x["inFrame"]+=delta
                x["outFrame"]+=delta
        elif x.get("tracks") and delta:
            for track in x["tracks"].values():
                for key in track:
                    key["frame"]-=delta
        result.append(x)
    return result


def relocate(s,src):
    """Keep target transcript and timed overlays, take just one visual plan."""
    fits(src,duration(s))
    old=visual(s)
    keep=[n for n in s["nodes"] if n not in old]
    art=deepcopy(visual(src))
    for n in nodes(art):
        if n.get("outFrame")==duration(src):
            n["outFrame"]=duration(s)
        if n.get("startCueId"):
            require(any(a.get("cueId")==n["startCueId"] for a in s["anchors"]),"目标镜缺少动作锚点")
    s["nodes"]=art+keep
    for key in VISUAL:
        s.pop(key,None)
        if key in src:
            s[key]=deepcopy(src[key])
    refs={k:v for k,v in s.get("supportingRefs",{}).items() if k.split('.')[0] in {n['nodeId'] for n in keep}}
    refs.update({k:v for k,v in src.get("supportingRefs",{}).items() if k.split('.')[0] in {n['nodeId'] for n in art}})
    s.update(supportingRefs=refs,supportingRefsStatus="needs-review")


def events(state):
    return state["audioPlan"].get("soundEvents",[])


def bound(state,s):
    return [e for e in events(state) if e.get("boundTrackAnchor") and e.get("boundSceneId")==s["sceneId"]]


def signature(a,b,ev):
    return sha(canonical([{k:v for k,v in s.items() if k!="joinSource"} for s in (a,b)]+[ev]))


def split(state,s,d):
    refs=s["ownershipRefs"]
    require(len(refs)>1,"单句分镜不可拆分，请在叠加素材轨添加 B-roll")
    f=d["frame"]
    caps=captions(s)
    require(type(f) is int and s["startFrame"]<f<s["endFrame"],"拆分帧无效")
    i=next((i for i,n in enumerate(caps) if interval(s,n)[0]==f),None)
    require(i and len(caps)==len(refs) and all(s.get("supportingRefs",{}).get(n["nodeId"]+".text",[ref])==[ref]
            for n,ref in zip(caps,refs)),"仅允许在字幕与原文单元对应的边界拆分")
    cut=f-s["startFrame"]
    component=any(n["type"]=="component" and n.get("component")!="signal.mjs" for n in visual(s))
    for n in nodes(visual(s)):
        for track in n.get("tracks",{}).values():
            require(not (track and track[0]["frame"]<f-start(s,n)<=track[-1]["frame"]),"不可在运动关键帧之间拆分")
    require(adjustable(s),"请先升级组件")
    require(not any(w["startFrame"]<cut<w["endFrame"] for w in s.get("protectedMotionWindows",[])),"不可拆分动作保护窗")
    from .studio import validate_timing
    resolved={e["eventId"]:e["outputFrame"] for e in validate_timing(deepcopy(state))}
    original=deepcopy(s)
    restore=deepcopy(original)
    retired=[]
    for n in captions(original):
        for dec in caption_decor(original,n):
            dec["captionFor"]=n["nodeId"]
    right=deepcopy(s)
    right.update(sceneId="split-"+uuid4().hex[:8],startFrame=f,ownershipRefs=refs[i:])
    s.update(endFrame=f,ownershipRefs=refs[:i])
    for part in (s,right):
        part["nodes"]=clipped(original,part["startFrame"],part["endFrame"],partial=True)
        part["anchors"]=[a for a in original["anchors"] if part["startFrame"]<=a.get("frame",-1)<part["endFrame"]]
        part["supportingRefs"]={k:v for k,v in original.get("supportingRefs",{}).items()
                                if k.split('.')[0] in {n["nodeId"] for n in part["nodes"]}}
        for key in ("protectedMotionWindows","elasticHoldWindows"):
            part.pop(key,None)
    if component:
        fits(original,cut)
        for k in ("protectedMotionWindows","elasticHoldWindows"):
            if k in original:
                s[k]=deepcopy(original[k])
        strategy=d.get("strategy")
        require(strategy in ("presenter","hold","style"),"请选择后半段视觉方案")
        if strategy=="presenter":
            require("voice" in state["assets"],"没有口播视频")
            right["nodes"]=[dict(nodeId="presenter",type="presenter-window",assetId="voice",
                semanticRole="presenter-face",x=0,y=0,width=state["canvas"]["width"],
                height=state["canvas"]["height"],borderRadius="0px")]+[n for n in right["nodes"] if n not in visual(right)]
            for key in VISUAL:
                right.pop(key,None)
            right["productionMode"]="original"
            right["supportingRefs"]={k:v for k,v in right["supportingRefs"].items()
                                     if k.split(".")[0] in {n["nodeId"] for n in right["nodes"]}}
        elif strategy=="hold":
            require(not presenter(original) and all(n.get("assetId") is None or
                    state["assets"][n["assetId"]]["path"].lower().endswith((".jpg",".png",".jpeg",".webp"))
                    for x in visual(s) for n in x.get("motionBindings",[])),"真人或视频不支持静态延续")
            for n in visual(right):
                n.update(holdFrame=cut-1,holdDuration=duration(original))
        else:
            source=scenes(state)[d["target"]]
            require(not presenter(source),"排除真人口播窗")
            relocate(right,source)
    for e in bound(state,s):
        at=resolved[e["eventId"]]
        if at<f:
            continue
        if component:
            # Every available second-half strategy replaces the authored action.
            retired.append(dict(index=events(state).index(e),event=deepcopy(e)))
            events(state).remove(e)
            continue
        e["boundSceneId"]=right["sceneId"]
        if not any(a.get("cueId")==e["boundTrackAnchor"] for a in right["anchors"]):
            # The animation retains its original local time via clipInFrame.
            # Give eventsAt a cue in the edited narration clock for the new shot.
            right["anchors"].append(dict(cueId=e["boundTrackAnchor"],clock="edited-narration",frame=at))
    state["scenes"].insert(state["scenes"].index(s)+1,right)
    s["joinSource"]=dict(scene=restore,retired=retired,hash=signature(s,right,bound(state,s)+bound(state,right)))


def merge(state,a,b,d):
    linked=a.get("joinSource")
    join=d["kind"]=="join"
    if join and linked:
        require(signature(a,b,bound(state,a)+bound(state,b))==linked["hash"],"拆分后已修改，请使用视觉覆盖合并")
        for e in bound(state,b):
            e["boundSceneId"]=a["sceneId"]
        for item in reversed(linked.get("retired",[])):
            require(not any(e["eventId"]==item["event"]["eventId"] for e in events(state)),"音效标识冲突")
            events(state).insert(item["index"],item["event"])
        a.clear()
        a.update(linked["scene"])
    else:
        if join:
            va,vb=visual(a),visual(b)
            require(len(va)==len(vb)==1 and va[0]["type"]==vb[0]["type"]=="presenter-window"
                    and all(va[0].get(k)==vb[0].get(k) for k in (va[0].keys()|vb[0].keys())-{"nodeId","inFrame","outFrame","trimStartFrame"})
                    and interval(a,va[0])[1]==interval(b,vb[0])[0],"仅同源连续段可无损合并")
        require(join or d.get("keep") in ("first","last"),"请明确保留前镜或后镜")
        source=deepcopy(b if d.get("keep")=="last" else a)
        fits(source,b["endFrame"]-a["startFrame"])
        if not join:
            removed=bound(state,a if d["keep"]=="last" else b)
            events(state)[:]=[e for e in events(state) if e not in removed]
        keep=[]
        refs={}
        for part in (a,b):
            ids={x["nodeId"] for x in keep}
            names={x["nodeId"]:x["nodeId"]+("-"+b["sceneId"] if x["nodeId"] in ids else "")
                   for x in part["nodes"]}
            owners={x["nodeId"]:names[n["nodeId"]] for n in captions(part) for x in caption_decor(part,n)}
            for n in part["nodes"]:
                if n in visual(part):
                    continue
                x=clipped(dict(part,nodes=[n]),a["startFrame"],b["endFrame"])[0]
                name=x["nodeId"]
                x["nodeId"]=names[name]
                if name in owners:
                    x["captionFor"]=owners[name]
                keep.append(x)
                for k,v in part.get("supportingRefs",{}).items():
                    if k.startswith(name+"."):
                        refs[x["nodeId"]+k[len(name):]]=v
        a["nodes"]=visual(a)+keep
        a.update(endFrame=b["endFrame"],ownershipRefs=a["ownershipRefs"]+b["ownershipRefs"],supportingRefs=refs)
        for anchor in b["anchors"]:
            old=anchor.get("cueId")
            if old:
                new=b["sceneId"]+"-"+old
                anchor["cueId"]=new
                for e in bound(state,b):
                    if e["boundTrackAnchor"]==old:
                        e["boundTrackAnchor"]=new
            a["anchors"].append(anchor)
        for e in bound(state,b):
            e["boundSceneId"]=a["sceneId"]
        relocate(a,source)
        if join:
            a.pop("supportingRefsStatus",None)
        a.pop("joinSource",None)
    state["scenes"].remove(b)


def move_cues(source,target,group):
    """Relocate action cue times while leaving speech cues and fixed events alone."""
    from .studio import js
    anchors={a["cueId"]:a for a in source.get("anchors",[]) if a.get("cueId")}
    keys=({e["boundTrackAnchor"] for e in group} & anchors.keys())-{"speech"}
    if not keys:
        return
    require(all(anchors[key]["clock"]=="edited-narration" for key in keys),"素材锚点不可跨镜重绑")
    ids=sorted(keys)
    mapped=js("""import {timeMap,sourceAt,outputAt} from './aqin2/time.mjs';
      const a=timeMap(data.source),b=timeMap(data.target);
      console.log(JSON.stringify(data.points.map(f=>outputAt(b,sourceAt(a,f)))))""",
      dict(source=source,target=target,points=[anchors[k]["frame"] for k in ids]))
    target["anchors"]=[a for a in target.get("anchors",[]) if a.get("cueId") not in keys]
    for key,frame in zip(ids,mapped):
        require(target["startFrame"]<=frame<target["endFrame"],"目标时长不足以保留动作锚点")
        target["anchors"].append(dict(cueId=key,frame=frame,clock="edited-narration"))


def swap(state,s,b,reuse):
    first,second=deepcopy(s),deepcopy(b)
    left,right=bound(state,s),bound(state,b)
    relocate(s,second)
    move_cues(second,s,right)
    if reuse:
        # A visual copy carries its cues. Replacing the old visual retires only
        # its action sounds. Fixed sounds are owned by the narration clock.
        events(state)[:]=[e for e in events(state) if e not in left]
        for e in right:
            events(state).append(dict(e,eventId=uuid4().hex,boundSceneId=s["sceneId"]))
    else:
        relocate(b,first)
        move_cues(first,b,left)
        for group,target in ((left,b),(right,s)):
            for e in group:
                e["boundSceneId"]=target["sceneId"]


def story(state,d):
    s=scenes(state)[d["sceneId"]]
    i=state["scenes"].index(s)
    kind=d["kind"]
    if kind in ("swap","reuse"):
        b=scenes(state)[d["target"]]
        require(b is not s and not presenter(s) and not presenter(b),"不允许交换口播窗或自身")
        require(adjustable(s) and adjustable(b),"旧冻结组件暂不支持视觉交换")
    elif kind in ("split","review"):
        b=s
    else:
        require(i+1<len(state["scenes"]),"只能操作相邻镜头")
        b=state["scenes"][i+1]
    require(not any(l.get("sceneId") in (None,s["sceneId"],b["sceneId"]) for l in state.get("locks",[])),"分镜含锁定项")
    old_ids=[e["eventId"] for e in events(state)]
    if kind=="split":
        split(state,s,d)
    elif kind=="review":
        s["supportingRefsStatus"]="reviewed"
    elif kind in ("join","absorb"):
        merge(state,s,b,d)
    elif kind=="boundary":
        f=d["endFrame"]
        require(type(f) is int and s["startFrame"]<f<b["endFrame"],"无效的分镜边界")
        for x,lo,hi in ((s,s["startFrame"],f),(b,f,b["endFrame"])):
            fits(x,hi-lo)
            for n in x["nodes"]:
                if n not in visual(x):
                    if n["type"]=="subtitle-layer" and "inFrame" not in n and "outFrame" not in n:
                        continue
                    first,last=interval(x,n)
                    require(lo<=first<last<=hi,"请先调整字幕或叠加素材，不能越过分镜边界")
                    n.pop("startCueId",None)
                    n.update(inFrame=first-lo,outFrame=last-lo)
                elif n.get("outFrame")==duration(x):
                    n["outFrame"]=hi-lo
        for x,lo,hi in ((s,s["startFrame"],f),(b,f,b["endFrame"])):
            target=dict(x,startFrame=lo,endFrame=hi)
            move_cues(x,target,bound(state,x))
            x["anchors"]=target["anchors"]
        studio_retime(state,d,s)
    else:
        swap(state,s,b,kind=="reuse")
    retained={e["eventId"] for e in events(state)}
    return dict(removedEvents=[eid for eid in old_ids if eid not in retained],
                scenes=[dict(sceneId=x["sceneId"],start=x["startFrame"],end=x["endFrame"],
                text=[n["text"] for n in captions(x)],review=x.get("supportingRefsStatus"))
                for x in state["scenes"] if x in (s,b) or kind=="split" and x==state["scenes"][i+1]])


def studio_retime(state,d,s):
    from .studio import retime
    retime(state,d,s)
