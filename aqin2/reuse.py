"""Pin reviewed Motion performances as editable, project-local Layer B modules."""
from pathlib import Path
import json
import subprocess
import tempfile
import wave

from .audio import pcm
from .gateway import require
from . import captions
from .specimen import BOARD, compile_demo, describe, set_values, source_for
from .storage import Timeline, canonical, sha


def windows(units, selected, variant, tail):
    """Only the selected unit's non-action holds can change length."""
    fixed, holds = [], []
    def span(group, a, b):
        if b > a:
            group.append(dict(startFrame=a, endFrame=b))
    start = selected["start"]
    end = selected["end"]
    span(fixed, 0, start)
    cursor = start
    def at(t):
        return min(end, max(start, start + round(60*(t-variant["source"]["start"]))))
    for w in sorted(variant["motionWindows"], key=lambda w:w["start"]):
        left, right = at(w["start"]), at(w["end"])
        span(holds, cursor, left)
        span(fixed, max(cursor,left), right)
        cursor = max(cursor,right)
    span(holds, cursor, end)
    span(fixed, end, units[-1]["end"]+tail)
    return fixed, holds


def player(bridge, uid, layout):
    key, sid = uid.split(":")
    entry, _, _, variants, _ = source_for(bridge, key, layout)
    available = {v["sceneId"]:v for v in variants}
    v = available[sid]
    previous = v["entry"].get("requiresPrevious", [])[:1]
    following = v["exit"].get("requiresNext", [])
    after = next((x for x in following if x in available and not available[x]["exit"].get("requiresNext")), None)
    chain = [available[x] for x in [*previous,sid,*([after] if after else [])]]
    code, units = compile_demo(entry, chain, layout)
    selected = units[len(previous)]
    tail = chain[-1]["minFollowingFrames"]
    for i, item in enumerate(chain):
        choice = bridge.select(key+":"+item["sceneId"], {k:c["min"] for k,c in item["cardinality"].items()},
            item["sourceFrames"], layout=layout, previous=units[i-1]["id"] if i else None,
            following=units[i+1]["id"] if i+1<len(chain) else None,
            following_frames=units[-1]["end"]-units[i]["end"]+tail)
        require(choice["productionMode"]=="direct-reuse", "invalid-continuity", reasons=choice["reasons"])
    fixed, holds = windows(units,selected,v,tail)
    base = units[-1]["end"]+tail
    extra = base-v["sourceFrames"]
    low = max(extra+v["minFrames"], sum(w["endFrame"]-w["startFrame"] for w in fixed))
    spec = describe(key,v,selected)
    from .catalog_media import slots
    return dict(code=code, mediaSlots=slots(key, layout, units), selected=sid,
                cueOptions=captions.options(chain, units), controller=(BOARD/"performance.js").read_text(encoding="utf8"),
                units=units, focus=selected["start"]+round(60*spec["focus"]), rule=spec["rule"],
                titles=[x["title"] for x in chain], tail=tail, duration=base,
                minFrames=low if holds else base, maxFrames=extra+v["maxFrames"] if holds else base,
                protectedMotionWindows=fixed, elasticHoldWindows=holds)


def compile_node(scene, edits):
    units = scene["units"]
    set_values(units,edits)
    fields = {x["key"]:x for u in units for x in u["params"]}
    schema = {k:dict(label=x["label"], default=x["value"], **(
        dict(type="color") if x["type"]=="color" else dict(type="string",maxChars=x["maxLength"])))
        for k,x in fields.items()}
    meta = dict(componentId="catalog-"+units[0]["id"],version="1",editablePropsSchema=schema)
    from . import brandhouse, commerce
    adapter = (brandhouse.HOME/"component.mjs" if units[0].get("pack")==brandhouse.KEY
               else Path(__file__).with_name("performance-component.mjs"))
    if units[0].get("pack")==commerce.KEY:
        commerce.validate(units[0])
        adapter=commerce.HOME/"component.mjs"
    module = (scene["code"].encode()+b"\nexport const meta="+canonical(meta)+b";\nconst units="+
              canonical(units)+b";\n"+adapter.read_bytes())
    digest = sha(module)
    name = digest+".mjs"
    return module, dict(nodeId="motion",type="component",semanticRole="foreground-card",component=name,
                props={k:x["value"] for k,x in fields.items()},componentSha256=digest, x=0,y=0,
                width=units[0]["width"],height=units[0]["height"])


def pin(p, scene, edits):
    module,node=compile_node(scene,edits)
    path=p.path/"scenes"/node["component"]
    try:
        with path.open("xb") as file:
            file.write(module)
    except FileExistsError:
        if path.read_bytes()!=module:
            raise ValueError("component identity mismatch")
    return node


def sample_voice(p, frames):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)/"silent.wav"
        with wave.open(str(path),"wb") as out:
            out.setparams((2,2,48000,0,"NONE","NONE"))
            out.writeframes(bytes(frames*800*4))
        return p.ingest(path,source=True)


def new_motion(p, data, uploads, design, *, section_frames=None):
    from .studio import validate_timing
    require(design and design.get("player") and design["ref"]["source"]=="builtin", "invalid-motion-source")
    scene = design["player"]
    require(not scene.get("seriesView"),"choose-unit-before-reuse")
    first = scene["units"][0]
    require(data["layout"]==first["layout"],"invalid-layout")
    sample = data.get("silentSample") is True
    from . import brandhouse, commerce
    graphics = first.get("pack")==brandhouse.KEY
    commercial = first.get("pack")==commerce.KEY
    require(not (graphics and "screen" in uploads), "品牌屋是全画面动效，不使用额外录屏")
    bindings, assets = [], {}
    if sample:
        frames = scene["duration"]
        source = sample_voice(p,frames)
        lines = [design["ref"]["title"]]
    else:
        require("voice" in uploads,"请选择口播或创建静音样片")
        frames = len(pcm(uploads["voice"]))//3200 if section_frames is None else section_frames
        require(scene["minFrames"]<=frames<=scene["maxFrames"],
                f'口播为 {frames} 帧，完整动作需要 {scene["minFrames"]}–{scene["maxFrames"]} 帧。请调整素材或选择视觉改编。')
        source = p.ingest(uploads["voice"],source=True)
        if not graphics and (not commercial or first["id"]=="quote" and "screen" not in uploads) and json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
                "-show_entries","stream=index","-of","json",str(uploads["voice"])],encoding="utf-8"))["streams"]:
            bindings.append(dict(type="presenter-window",assetId="voice"))
        lines = []
        for key in (("music",) if commercial else ("screen","music")):
            if key in uploads:
                assets[key]=p.ingest(uploads[key])
        if "screen" in assets:
            bindings.append(dict(type="media-frame",assetId="screen",trimStartFrame=0))
        require("music" in assets or data.get("noMusic") is True,"请选择配乐或明确勾选无配乐")
    music = dict(mode="track",assetId="music",assetOffsetSeconds=0) if "music" in assets else dict(mode="none")
    assets["voice"] = source
    ev = captions.transcript(data, uploads, frames, lines[0] if sample else None)
    lines = [x["text"] for x in ev["units"]]
    refs = [e["id"] for e in ev["units"]]
    component = pin(p,scene,{**design.get("defaults",{}),**data.get("motionParams",{})})
    if commercial:
        commerce.bind_media(p,first,uploads,bindings,assets,frames)
    if not sample and scene.get("mediaSlots"):
        from .catalog_media import attach
        attach(p, scene, data, uploads, bindings, assets, frames)
    component["motionBindings"] = bindings
    width,height = first["width"],first["height"]
    items = [component]
    if not sample:
        for i,line in enumerate(lines):
            items.append(dict(nodeId="subtitle" if i==0 else f"subtitle-{i}",type="subtitle-layer",
                semanticRole="subtitle-safe-zone",text=line,x=round(.06*width),y=height-142,
                width=round(.88*width),height=100,fontSize=40,color="#FFFFFF",fill="#111827DB",
                inFrame=ev["units"][i]["startFrame"],outFrame=ev["units"][i]["endFrame"]))
    ref = dict(design["ref"],layout=first["layout"],chain=[x["id"] for x in scene["units"]],
               sample=sample,tailFrames=scene["tail"])
    direction = design["style"]
    direction.setdefault("brandPalette",{})["primary"] = component["props"]["accent"]
    s = dict(sceneId="s1",nodes=items,startFrame=0,endFrame=frames,ownershipRefs=refs,
             supportingRefs={n["nodeId"]+".text":[refs[i]] for i,n in enumerate(items[1:])},
             captionTiming=ev["sourceKind"], cuePins=captions.pins(scene.get("cueOptions", []),
                 data.get("cueFrames", {}) if not sample else {}, ev, frames),
             productionMode="direct-reuse",designRefs=[ref],anchors=[dict(cueId="speech",clock="narration-source",frame=0)],
             protectedMotionWindows=scene["protectedMotionWindows"],elasticHoldWindows=scene["elasticHoldWindows"])
    events = []
    if not (sample or graphics or commercial):
        from .performance import sound_events
        events = sound_events(design["ref"]["packageId"], first["layout"], scene["units"], "s1")
    state=p._validate(dict(runtimeCompat=2,canvas=dict(fps=60,durationFrames=frames,width=width,height=height,layout=first["layout"]),
        assets=assets,contentEvidence=ev,scenes=[s],editMap=Timeline.create(source,frames).data,
        leadingSilenceFrames=0,locks=[],artDirection=direction,designRefs=[ref],
        audioPlan=dict(voice=dict(sourceAssetId="voice"),music=music,soundEvents=events,silentSample=sample)))
    validate_timing(state)
    return state
