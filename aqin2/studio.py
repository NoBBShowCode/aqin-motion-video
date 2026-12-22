"""Trusted desktop edits. State is always read from the project, never a mirror."""
from copy import deepcopy
import json
import re
import subprocess

import numpy as np

from .audio import pcm
from .gateway import (component_contracts, apply_ops, check_transform, module_key, require,
                      scenes, by_id, validate_value)
from .legacy import ROOT, evidence
from .media import nodes
from .storage import Timeline, canonical


def js(source, data):
    result = subprocess.run(["node", "--input-type=module", "-e",
        "import fs from 'node:fs';const data=JSON.parse(fs.readFileSync(0,'utf8'));" + source],
        cwd=ROOT, input=canonical(data).decode(), capture_output=True, encoding="utf-8", timeout=20,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        error = next((line[7:] for line in result.stderr.splitlines() if line.startswith("Error: ")), "invalid-motion")
        raise ValueError(error)
    return json.loads(result.stdout)


def index(scene):
    return by_id(list(nodes(scene["nodes"])), "nodeId")


def dispatch(options):
    return js("import {dispatch} from './aqin2/dispatch.mjs';console.log(JSON.stringify(data.map(dispatch)))", options)


def layout(state, mode):
    require(not state.get("artDirection",{}).get("director"),"自动口播按源片画幅排版")
    require(mode in ("portrait","landscape"), "invalid-layout")
    require(not any(n.get("nodeId")=="motion" for s in state["scenes"] for n in s["nodes"]),
            "请从 Motion 工作室选择另一原生画幅")
    portrait = mode == "portrait"
    state["canvas"].update(layout=mode, width=360 if portrait else 640, height=640 if portrait else 360)
    positions = {
        "heading": ((24,28,214,64),(24,8,300,58)),
        "presenter": ((254,20,86,86),(420,10,86,86)),
        "lanes": ((38,128,302,224),(38,74,302,224)),
        "spine": ((26,148,3,184),(26,94,3,184)),
        "record": ((24,376,312,128),(352,118,266,154)),
        "subtitle": ((18,532,324,60),(40,300,560,54))}
    for scene in state["scenes"]:
        items = index(scene)
        for key, choices in positions.items():
            if key not in items:
                continue
            x,y,w,h = choices[0 if portrait else 1]
            items[key].update(x=x,y=y,width=w,height=h)
        items["signal"]["props"]["offset"] = 0 if portrait else -54


def new_state(p, data, uploads, design=None):
    voice = uploads["voice"]
    samples = np.frombuffer(pcm(voice), dtype="<i2").reshape(-1,2)
    frames = len(samples)//800
    lines = [s.strip() for s in data["transcript"].splitlines() if s.strip()]
    labels = [x.strip() for x in re.split("[,，、\n]",data["labels"]) if x.strip()]
    require(2 <= len(labels) <= 4 and lines and frames >= 48*len(lines), "每句至少需要 0.8 秒，分流支持 2 至 4 类")
    # Only offer a whole-frame leading silence. Never trim by default.
    nonquiet = np.flatnonzero(np.max(np.abs(samples.astype(np.int32)),axis=1)>150)
    lead = min(int(nonquiet[0])//800,frames-48*len(lines)) if len(nonquiet) else 0
    lead = lead if lead>=12 else 0
    source = p.ingest(voice,source=True)
    assets = {"voice":source}
    for key in ("screen","music"):
        if key in uploads:
            assets[key]=p.ingest(uploads[key])
    video = bool(json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
                "-show_entries","stream=index","-of","json",str(voice)],encoding="utf-8",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))["streams"])
    require("music" in assets or data.get("noMusic") is True, "请选择配乐或明确勾选无配乐")
    music = dict(mode="track",assetId="music",assetOffsetSeconds=0) if "music" in assets else dict(mode="none")
    cursor, spans = 0,[]
    for text in lines:
        spans.append(dict(start=cursor,end=cursor+len(text)))
        cursor+=len(text)
    ev=evidence.from_text("".join(lines),spans)
    direction = deepcopy(design["style"]) if design else {}
    colors = direction.get("colors",[])
    accent=next((x for x in colors if isinstance(x,str) and re.fullmatch("#[0-9A-Fa-f]{6}",x)
                 and sum(bytes.fromhex(x[1:]))<540),"#2855CC")
    direction.setdefault("brandPalette",{})["primary"]=accent
    starts=[lead+round((frames-lead)*i/len(lines)) for i in range(len(lines)+1)]
    points=dispatch([dict(title=data["title"],labels=labels,subtitle=text,accent=accent,
                          startFrame=starts[i],duration=starts[i+1]-starts[i],
                          **({"evidence":"screen"} if "screen" in assets else {}),
                          **({"presenter":"voice"} if video else {})) for i,text in enumerate(lines)])
    events=[]
    for i,s in enumerate(points):
        sid="s"+str(i+1)
        ref=ev["units"][i]["id"]
        s.update(sceneId=sid,ownershipRefs=[ref],supportingRefs={"subtitle.text":[ref]},
                 productionMode="original",anchors=[dict(cueId="speech",clock="narration-source",frame=starts[i])])
        if not video:
            s["nodes"]=[n for n in s["nodes"] if n["nodeId"]!="presenter"]
        if i==0:
            s["startFrame"]=0
        for n in nodes(s["nodes"]):
            if n["nodeId"]!="presenter":
                n["startCueId"]="speech"
        items=index(s)
        items["record"]["trimStartFrame"]=starts[i]-lead
        landing=min(42,starts[i+1]-starts[i]-16)
        if design:
            landing=min(landing,design.get("landing",landing))
            s["productionMode"]="direct-reuse" if design.get("native") and len(labels) in design["counts"] else "ai-adapted"
            s["designRefs"]=[design["ref"]]
        for n in items["lanes"]["children"]:
            n["standaloneAction"]=True
            for track in n["tracks"].values():
                track[-1]["frame"]=landing
        events.append(dict(eventId=sid+"-land",boundSceneId=sid,boundTrackAnchor="lane-0.landed",
                           soundId="soft-confirm-tick",generatorSeed=i,preserveTailAcrossCut=True))
    state=dict(runtimeCompat=2,canvas=dict(fps=60,durationFrames=frames),assets=assets,contentEvidence=ev,scenes=points,
               editMap=Timeline.create(source,frames).data,leadingSilenceFrames=lead,locks=[],
               artDirection=direction,designRefs=[design["ref"]] if design else [],
               audioPlan=dict(voice=dict(sourceAssetId="voice"),music=music,soundEvents=events))
    layout(state,data.get("layout","portrait"))
    state=p._validate(state)
    validate_timing(state)
    return state


def validate_timing(state):
    for s in state["scenes"]:
        if s.get("sceneId") and any(n.get("nodeId")=="lanes" for n in s["nodes"]) and "speech" in {
                a.get("cueId") for a in s.get("anchors",[])}:
            speech=next(a["frame"] for a in s["anchors"] if a["cueId"]=="speech")
            keys=[k["frame"] for n in nodes(s["nodes"]) for track in n.get("tracks",{}).values() for k in track]
            fixed=speech-s["startFrame"]+max(42,*keys,0)
            duration=s["endFrame"]-s["startFrame"]
            require(duration>fixed>=0,"insufficient-action-duration")
            s.update(protectedMotionWindows=[dict(startFrame=0,endFrame=fixed)],
                     elasticHoldWindows=[dict(startFrame=fixed,endFrame=duration)])
    return js("import {timeMap,eventsAt} from './aqin2/time.mjs';data.scenes.forEach(timeMap);"
              "console.log(JSON.stringify(eventsAt(data)))",
              dict(scenes=state["scenes"],soundEvents=state.get("audioPlan",{}).get("soundEvents",[])))


def retime(state, cmd, scene):
    require(not any(l.get("nodeId") is None for l in state.get("locks",[])),"locked")
    timeline=Timeline(state["editMap"])
    if cmd["kind"]=="cut":
        count=cmd["frames"]
        require(type(count) is int and 0<=count<=state.get("leadingSilenceFrames",0),"not-leading-silence")
        old=timeline.data
        mode="basic" if count else "off"
        timeline=Timeline.create(old["source"],old["sourceFrames"],[(0,count)] if count else [],mode=mode)
        delta=timeline.data["editedFrames"]-old["editedFrames"]
        state.update(editMap=timeline.data,repairMode=mode)
        state["canvas"]["durationFrames"]+=delta
        for i,s in enumerate(state["scenes"]):
            if i:
                s["startFrame"]+=delta
            s["endFrame"]+=delta
            for a in s["anchors"]:
                if a["clock"]=="edited-narration":
                    a.update(clock="narration-source",frame=a.pop("sourceFrame"))
                    a.pop("mapFingerprint")
    else:
        pos=state["scenes"].index(scene)
        require(pos+1<len(state["scenes"]),"last-scene")
        following=state["scenes"][pos+1]
        end=cmd["endFrame"]
        require(type(end) is int and scene["startFrame"]<end<following["endFrame"],"invalid-span")
        scene["endFrame"]=following["startFrame"]=end
        following["anchors"]=[dict(cueId="speech",clock="narration-source",frame=timeline.convert(end,inverse=True))
                              if a.get("cueId")=="speech" else a for a in following["anchors"]]
    for s in state["scenes"]:
        s["anchors"]=[timeline.locate(a) for a in s["anchors"]]


def change(p,state,cmd,schemas,design=None):
    sid=cmd["sceneId"]
    scene=scenes(state)[sid]
    kind=cmd["kind"]
    items=index(scene)
    nid=cmd.get("nodeId")
    sub=cmd.get("subObjectId")
    if kind=="upgradeRuntime":
        require(state.get("runtimeCompat",1)==1,"already-upgraded")
        for part in state["scenes"]:
            for n in nodes(part["nodes"]):
                if n["type"]=="subtitle-layer":
                    n["color"]="#FFFFFF"
        state["runtimeCompat"]=2
        return
    if kind=="lock":
        key=sid+"-"+(nid or "scene")
        if sub is not None:
            require(isinstance(sub,str) and nid in items and items[nid]["type"]=="component","invalid-sub-object")
            contract=component_contracts(p,state,[sid])[module_key(items[nid])]
            require(sub in contract["objects"],"unknown-sub-object")
            key+=":"+sub
        locks=state.setdefault("locks",[])
        if any(l["lockId"]==key for l in locks):
            locks[:]=[l for l in locks if l["lockId"]!=key]
        else:
            locks.append(dict(lockId=key,sceneId=sid,nodeId=nid,props=["*"],lockedBy="user",
                              **({"subObjectId":sub} if sub is not None else {})))
        return
    check_transform(state,sid,nid,kind,sub)
    if kind=="set":
        prop,value=cmd["prop"],cmd["value"]
        node=items[nid]
        if node["type"]=="component" and prop.startswith("props.") and prop.count(".")==1:
            if prop=="props.items" and (scene.get("designRefs") or [{}])[0].get("packageId")=="07-B":
                from .commerce import parse
                entries=parse(scene["designRefs"][0]["unitId"].split(":")[1],value)
                require(all(not b["assetId"].startswith("tile") or int(b["assetId"][4:])<=len(entries)
                            for b in node.get("motionBindings",[])),"请先调整绑定素材，不能丢弃已绑定的条目")
            require(prop.startswith("props.") and prop[6:] in schemas[module_key(node)],"undeclared-prop")
            spec=schemas[module_key(node)][prop[6:]]
            if spec["type"]=="integer":
                require(type(value) is int and spec.get("min",value)<=value<=spec.get("max",value),"invalid-component-prop")
            if spec["type"]=="string":
                if prop=="props.lines" and scene.get("designRefs",[{}])[0].get("packageId")=="07-A":
                    require(value in ("1","2"),"标题行数应为 1 或 2")
                require(isinstance(value,str) and value.strip() and len(value)<=spec.get("maxChars",16384),
                        "invalid-component-prop")
            if spec["type"]=="color":
                validate_value("color",value,1)
        if prop in ("trimStartFrame","isSchematic"):
            check_transform(state,sid,nid,prop)
            require(node["type"]=="media-frame","invalid-media")
            if prop=="trimStartFrame":
                require(type(value) is int and value>=0,"invalid-offset")
            else:
                require(isinstance(value,bool) and (value or node.get("assetId")),"evidence-required")
            node[prop]=value
        else:
            op=dict(op="set",sceneId=sid,nodeId=nid,subObjectId=sub,prop=prop,value=value)
            result=apply_ops(p,state,dict(sceneIds=[sid],assetIds=list(state["assets"])),[sid],[op])
            state.update(result)
            if nid=="polish" and prop=="props.beat":
                current=scenes(state)[sid]
                if node.get("contractVersion")==2:
                    end=current["endFrame"]-current["startFrame"]
                    fixed=current.get("protectedMotionWindows",[])
                    tail=fixed[-1]["endFrame"]-fixed[-1]["startFrame"] if len(fixed)>1 else 0
                    lead=max(54,value+12)
                    require(lead+tail<=end,"动作落点超出保护窗")
                    current["protectedMotionWindows"]=[dict(startFrame=0,endFrame=lead)]
                    if tail:
                        current["protectedMotionWindows"].append(dict(startFrame=end-tail,endFrame=end))
                    current["elasticHoldWindows"]=[dict(startFrame=lead,endFrame=end-tail)] if lead<end-tail else []
                for anchor in current["anchors"]:
                    if anchor["cueId"] in ("polish-land","dir-land"):
                        timeline=Timeline(state["editMap"])
                        source=timeline.convert(current["startFrame"]+value,inverse=True)
                        point=dict(cueId=anchor["cueId"],clock="narration-source",frame=source)
                        anchor.update(timeline.locate(point))
    elif kind=="captionTiming":
        node=items[nid]
        require(node["type"]=="subtitle-layer","请选择字幕")
        a,b=cmd["first"],cmd["last"]
        require(type(a) is int and type(b) is int and scene["startFrame"]<=a<b<=scene["endFrame"],
                "字幕须位于当前镜头内，结束帧不包含在内")
        a-=scene["startFrame"]
        b-=scene["startFrame"]
        for prop in ("inFrame","outFrame"):
            check_transform(state,sid,nid,prop)
        before=True
        for item in items.values():
            if item is node:
                before=False
            elif item["type"]=="subtitle-layer":
                require(item["outFrame"]<=a if before else b<=item["inFrame"],"请保留字幕顺序并避免重叠")
        node.update(inFrame=a,outFrame=b)
    elif kind in ("cut","boundary"):
        retime(state,cmd,scene)
    elif kind=="layout":
        require(not any(l["nodeId"]!="brand" for l in state["locks"]),"locked")
        layout(state,cmd["layout"])
    elif kind=="borrow":
        from .composition import borrow_action
        source=deepcopy(items[nid])
        source.setdefault("outFrame",scene["endFrame"]-scene["startFrame"])
        palette=state["artDirection"].get("colors",[])
        require(palette,"请先借用一套含配色的视觉规则")
        fills=[c for c in palette if isinstance(c,str) and re.fullmatch("#[0-9a-fA-F]{6}",c)
               and sum(bytes.fromhex(c[1:]))>540]
        plan=borrow_action(source,scene,nid,first=cmd["first"],length=300,
                           direction={"colors":fills or ["#FFFFFF"]})
        state.update(apply_ops(p,state,dict(sceneIds=[sid],assetIds=list(state["assets"])),[sid],plan["operations"]))
        scenes(state)[sid]["actionDependencies"]=plan["dependencies"]
    elif kind=="sound":
        event=next(e for e in state["audioPlan"]["soundEvents"] if e.get("boundSceneId")==sid)
        require(items[cmd["target"]]["type"]=="card","invalid-anchor")
        event["boundTrackAnchor"]=cmd["target"]+"."+("start" if cmd["edge"]=="start" else "landed")
    elif kind=="style":
        require(design,"missing-design")
        require(not any(l.get("nodeId") is None for l in state["locks"]),"locked")
        locked=any(l.get("nodeId")=="brand" for l in state["locks"])
        style=deepcopy(design["style"])
        primary=state["artDirection"]["brandPalette"]["primary"]
        if not locked:
            primary=next((c for c in style.get("colors",[]) if re.fullmatch("#[a-fA-F0-9]{6}",c)
                          and sum(bytes.fromhex(c[1:]))<540),primary)
        style.setdefault("brandPalette",{})["primary"]=primary
        state["artDirection"]=style
        state.setdefault("designRefs",[]).append(design["ref"])
        for s in ([] if locked else state["scenes"]):
            for n in nodes(s["nodes"]):
                if n["type"]=="card" or (n["type"]=="component" and "accent" in n.get("props",{})):
                    check_transform(state,s["sceneId"],n["nodeId"],"color" if n["type"]=="card" else "props.accent")
                    if n["type"]=="card":
                        n["color"]=primary
                    else:
                        n["props"]["accent"]=primary
    else:
        raise ValueError("unknown edit")
    if (kind=="captionTiming" or (kind=="set" and cmd.get("prop")=="text")) and nid:
        current=scenes(state)[sid]
        mark_id="mark-"+nid
        actual=index(current)
        if (not actual.get(nid,{}).get("styleOverrides") and not state.get("artDirection",{}).get("subtitleStyle") and actual.get(nid,{}).get("type")=="subtitle-layer" and
                state.get("artDirection",{}).get("director",{}).get("polish") and
                ("polish" in actual or "matte" in actual)):
            from .polish.planner import mark
            marker=mark(actual[nid])
            layers=current["nodes"]
            old=actual.get(mark_id)
            if old:
                check_transform(state,sid,mark_id,"captionTiming")
                layers.remove(old)
            if marker:
                layers.insert(layers.index(actual[nid]),marker)
    validate_timing(state)
