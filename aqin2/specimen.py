"""Build uncompressed, versioned motion.md guides from approved catalog sources."""
import argparse
import base64
import html
import json
from pathlib import Path
import re
import subprocess
import tempfile

from .bridge import Bridge, frozen
from .core import ROOT
from .packages import MotionLibrary, clean, public_package, valid_path
from .performance import SERIES, factory
from .storage import Workspace, canonical, read, sha

BOARD = Path(__file__).with_name("board")
CLAIM, SPLIT = "claim-into-container", "decompose-and-consolidate"
GUIDES = {
    CLAIM: dict(
        title="把三个要点收进同一个容器",
        text="三个标签先跟随标题出现，再一起收拢。展开的笔记盒接住它们，向下分出三条路径。"
             "保留盒子的轮廓，让它接着承载过程和结论，观众就能认出这是同一个对象。",
        rule="三项内容对应三个去向。换题时一起替换标签、盒名和接收方，数量变化时重新设计分支。",
        slots={"title": ("text-01", "主标题", 6), "subtitle": ("text-02", "第二行", 6)},
        alternate=dict(title="读完一本", subtitle="记住什么"),
        stages=[(0, "开场提问"), (2.07, "三项汇集"), (4.65, "容器展开"), (6.08, "分路接力"),
                (8.566, "过程示意"), (12.53, "原位回应")],
        stills=[2.98, 7.7, 10.6], focus=2.98,
        objects={"box": ("笔记盒", ".pack-body"), "host": ("人物窗", ".cam")}),
    SPLIT: dict(
        title="把一段过程拆成三层，再合成方法",
        text="先给观众看一页笔记，随后从同一位置展开三张卡片。每张卡片演示一个步骤，"
             "最后沿弧线汇回中心，折成可以带走的笔记盒。",
        rule="先准备一段真实过程录屏，给三步分别配上动作和结果。换到新主题时，保留展开、汇合、封装的顺序。",
        slots={"question": ("text-03", "引导问题", 10), "concept": ("text-04", "核心词", 3)},
        alternate=dict(question="怎么记得更久？", concept="再回看"),
        stages=[(0, "笔记示意"), (2.233, "提炼概念"), (5.6, "拆成三层"), (10.4, "汇合成规则"),
                (15.25, "折叠封装")],
        stills=[4.5, 9.25, 16.85], focus=9.25,
        objects={"screen": ("示意录屏", ".macwin"), "host": ("人物窗", ".cam"),
                 "point": ("路径标记", ".motion-dot"), "lid": ("盒盖", ".kit-lid")})
}
PALETTE = ["#F7F7F5", "#0A0A0A", "#2462EA", "#78A2FF", "#CCD5E6"]
TYPE = {
    "01-A":"中粗标题按语义分行，先强调结论，补充文字紧随节拍进入。",
    "01-B":"中粗无衬线标题，辅助文字减轻字重。以细线、圆角和淡网格区分层次。",
    "01-C":"标题、前景卡片和背景标签分层，保证焦点切换后仍能读清主要对象。",
    "01-D":"大字号标题与小号页码对齐分栏，保留版心、边注和跨页留白。",
    "01-E":"重音用大字，辅助短句减小字号。让每一拍只落一个重点。",
    "02-A":"纸面保留边距，天平两端的短词保持相近字重，结论居中落定。",
    "02-B":"每张纸片只承载一个信息点，聚拢时让位于核心词和连接关系。",
    "03-A":"暗色背景配高亮标题，屏幕标签与说明分级，保留透视下的远近层次。",
    "04-A":"等宽数值与短标签对齐读数区域，状态色只强调当前触发的动作。",
    "05-A":"人物与贴纸之间留出移动空间，关键词与结论按动作先后出现。",
    "06-A":"按竖屏宽度控制行长，高对比短句分拍进入，说明文字置于次级色块。"
}
NOTICE = "人物、媒体与数字均为示意。正式制作需重新绑定口播和证据，演示静音，音效仅保留时间点。"


def seconds(frame):
    return round(frame / 60, 6)


def source_for(bridge, selection, layout):
    from .legacy import auto_templates
    key, _, sid = selection.removeprefix("#").partition(":")
    if key not in SERIES or layout not in ("portrait","landscape"):
        raise ValueError("unsupported-board")
    manifest, styles = bridge.package(key)
    units = [u for u in manifest["units"] if not sid or u["sceneId"] == sid]
    if not units or layout not in styles or any(layout not in u["variants"] for u in units):
        raise ValueError("unsupported-board-layout")
    variants = [u["variants"][layout] for u in units]
    entry, = auto_templates.library(bridge.root, layout, {key: variants[0]["selection"]})
    proof = frozen(entry)
    if any(v["selection"] != entry["selection"] or v["manifestDigest"] != proof["manifestDigest"]
           or v["profileDigest"] != proof["profileDigest"] for v in variants):
        raise ValueError("stale specimen source")
    return entry, manifest, units, variants, styles[layout]


def describe(key, variant, unit):
    if key == "01-B":
        return GUIDES[unit["id"]]
    length=unit["frameCount"]/60
    stages=[(0,variant["title"].split("→")[0].strip()[:22])]
    cues=variant.get("cues",[])
    parts=[x.strip() for x in variant["title"].split("→")]
    for i,cue in enumerate(cues):
        at=cue["at"]-unit["source"]["start"]
        if at>stages[-1][0]+.05 and at<length-.05:
            stages.append((at,parts[i+1] if i+1<len(parts) else cue["id"]))
    capacity="、".join(k+" "+str(v["min"])+("–"+str(v["max"]) if v["min"]!=v["max"] else "")
                       for k,v in variant["cardinality"].items())
    rule=f'保留{parts[0]}和{parts[-1]}之间的连续动作。' if len(parts)>1 else "保留完整入场、阅读和出场。"
    if capacity:
        rule+=f"本段支持 {capacity}。增减对象时需要重新编排。"
    if variant.get("minFollowingFrames"):
        rule+=f'后续至少预留 {variant["minFollowingFrames"]} 帧承接声尾。'
    focus=round(length*.38,3)
    return dict(title=variant["title"],text=variant["role"]+"。"+SERIES[key][1],
                rule=rule,stages=stages,stills=[round(length*x,3) for x in (.22,.54,.83)],
                focus=focus,objects={"host":("人物窗",".cam,.tkc"),"screen":("媒体框",".macwin,.vt"),
                    "title":("可见标题",".e:has(>div),.o,.card"),"composition":("画面区域",".sc")})


def compile_demo(entry, variants, layout):
    key=entry["styleId"]
    overrides={sid:{field:(prop,label,limit) for prop,(field,label,limit) in spec["slots"].items()}
               for sid,spec in GUIDES.items()} if key=="01-B" else {}
    return factory(entry,layout,variants,overrides)


def set_values(units, edits):
    known={p["key"] for u in units for p in u["params"]}
    if not isinstance(edits,dict) or not set(edits)<=known:
        raise ValueError("undeclared-prop")
    for u in units:
        for p in u["params"]:
            if p["key"] not in edits:
                continue
            v=edits[p["key"]]
            if not isinstance(v,str) or not v.strip() or v!=clean(v) or any(ord(c)<32 for c in v):
                raise ValueError("invalid text: "+p["label"])
            if (not re.fullmatch(r"#[0-9a-fA-F]{6}",v) if p["type"]=="color" else len(v)>p["maxLength"]):
                raise ValueError("invalid value: "+p["label"])
            p["value"]=v


def choreography(entry, variants, canvas, layout, edits=None):
    key=entry["styleId"]
    code,units=compile_demo(entry,variants,layout)
    if edits:
        set_values(units,edits)
    clips=[dict(spec=describe(key,v,u),start=u["start"],end=u["end"],variant=v,info=u)
           for u,v in zip(units,variants)]
    license_path=entry["path"]/"LICENSE"
    files={"demos/scene.js":code.encode(),"demos/bridge.js":(BOARD/"performance.js").read_bytes(),
           "LICENSE.txt":(license_path if license_path.exists() else ROOT/"LICENSE").read_bytes()}
    demos=[]
    for i,clip in enumerate([None,*clips]):
        did=f"clip-{i}" if i else "sequence"
        spec=(clip or clips[0])["spec"]
        title=spec["title"] if clip else "整体编排"
        items=[dict(clip["info"],start=0,end=clip["end"]-clip["start"])] if clip else units
        params=list({p["key"]:p for u in items for p in u["params"]}.values())
        demo=dict(id=did,src="demos/"+did+".html",title=title,duration=seconds(items[-1]["end"]),
                  status="authored",initialTime=spec["focus"],description=spec["text"] if clip else NOTICE,
                  params=params)
        if not clip:
            defaults={p["key"]:p["value"] for p in params}
            alternate=dict(defaults,accent="#8153C8")
            for c in clips:
                alternate.update(c["spec"].get("alternate",{}))
            demo["presets"]=[dict(label="读书手记" if key=="01-B" else "原始配色",values=defaults),
                             dict(label="回顾提问" if key=="01-B" else "紫色强调",values=alternate)]
        demos.append(demo)
        files["demos/"+did+".js"]=b"window.motionUnits="+canonical(items)+b";"
        markup=('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>'+html.escape(title)+'</title>'
                '<style>body{margin:0}#host{width:100vw;height:100vh;overflow:hidden}</style>'
                '<body><div id="host"></div><script src="'+did+'.js"></script><script src="scene.js"></script>'
                '<script src="bridge.js"></script></body></html>')
        files[demo["src"]]=markup.encode()
    return clips,demos,files


def measure(files, canvas, clips):
    selectors, frames = {}, []
    for clip in clips:
        selectors.update(clip["spec"]["objects"])
        frames.extend(clip["start"] + round(t*60) for t in clip["spec"]["stills"])
    req = dict(files={k: base64.b64encode(v).decode() for k, v in files.items()}, canvas=canvas,
               frames=frames, selectors={k: v[1] for k,v in selectors.items()})
    proc = subprocess.run(["node", str(BOARD/"capture.mjs")], input=canonical(req).decode(),
                          encoding="utf-8", capture_output=True, timeout=90)
    if proc.returncode:
        raise ValueError(proc.stderr[-1200:])
    report = json.loads(proc.stdout)
    assets, objects, tracks, intervals = [], [], [], {}
    for i, item in enumerate(report["images"], 1):
        name = f"assets/reference-{i}.jpg"
        files[name] = base64.b64decode(item["jpeg"], validate=True)
        assets.append(dict(path=name, timeSeconds=seconds(item["frame"]), frameId=f'F{item["frame"]:04d}',
                           role="reference-evidence", status="measured"))
    for key, samples in report["samples"].items():
        objects.append(dict(id=key, parent=None, role=selectors[key][0], kind="group", anchor="center",
                            coordinateSpace="canvas", visualGroup=None, replaceable=[],
                            motionMechanism="示意画面中的可见外框中心，逐帧演出由原镜头代码驱动。"))
        spans = []
        for t, _ in samples:
            if not spans or t-spans[-1][1] > .251:
                spans.append([t,t])
            else:
                spans[-1][1] = t
        intervals[key] = spans
        tracks.append(dict(id=key+".center", target=key, property="center", unit="px", space="canvas",
                           status="measured", source="demo", method="DOMRect", interpolation="linear",
                           valid=spans, samples=samples))
    if not tracks or len(assets) != len(frames):
        raise ValueError("incomplete reference measurements")
    return assets, objects, tracks, intervals, report["events"]


def guide_data(clips, demos, assets, objects, title, key, palette):
    stages = []
    for clip in clips:
        points = [(clip["start"] + round(t*60), label) for t,label in clip["spec"]["stages"]]
        for i,(frame, label) in enumerate(points):
            end = points[i+1][0] if i+1 < len(points) else clip["end"]
            stages.append(dict(start=seconds(frame), end=seconds(end), label=label, status="authored",
                               basis=clip["variant"]["sceneId"]))
    board = dict(version=1, brand="Aqin", id=key, palette=palette, typography=TYPE[key],
                 sample=demos[0]["params"][0]["value"],
                 objects=[o["role"] for o in objects], frames=assets, stages=stages,
                 duration=demos[0]["duration"], fontFamily="system-ui, sans-serif")
    intro = SERIES[key][1]
    def fence(name, data):
        return "```motion-" + name + "\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n```"
    notes = ["# " + title, intro, fence("demo", demos[0])]
    for clip, demo in zip(clips,demos[1:]):
        spec = clip["spec"]
        notes.extend(["## " + spec["title"], spec["text"], fence("demo",demo), spec["rule"]])
    table = ["| 时间 | 段落 |", "|---|---|"]
    table += [f'| {s["start"]:.2f}–{s["end"]:.2f}s | {s["label"]} |' for s in stages]
    notes += ["## 编排时间", "\n".join(table), "## 配色与字形", TYPE[key], " · ".join(palette),
              "## 元素与制作规则", " · ".join(board["objects"]),
              SERIES[key][1],
              "## 内容替换", NOTICE, "## 制作参数",
              "[视觉与对象](style.json) · [段落时序](timeline.json) · [位置数据](tracks.json) · [文件清单](manifest.json)",
              "坐标按示范画面的画布像素记录。轨迹取自默认文案的浏览器实测，仅在标明的区间内供参考。",
              fence("board", board)]
    markdown = "\n\n".join(notes)
    if clean(markdown) != markdown:
        raise ValueError("unsafe design notes: "+str([x for x in markdown.splitlines() if not clean(x) and x.strip()][:2]))
    return board, intro, markdown


def build_guide(source, layout, edits=None):
    entry, manifest, units, variants, style = source
    key=entry["styleId"]
    canvas = {k: style["geometry"][k] for k in ("width","height")}
    clips, demos, files = choreography(entry, variants, canvas, layout, edits)
    assets, objects, tracks, intervals, events = measure(files, canvas, clips)
    title = manifest["title"] if len(units)==len(manifest["units"]) else clips[0]["spec"]["title"]
    palette=PALETTE if key=="01-B" else list(dict.fromkeys([*style["colors"][:2],SERIES[key][0],*style["colors"]]))[:5]
    board, intro, notes = guide_data(clips, demos, assets, objects, title, key, palette)
    data = dict(board=board, demos=demos, canvas=canvas, title=title, intro=intro,
                rules=[c["spec"]["rule"] for c in clips], notice=NOTICE)
    preview = (BOARD/"preview.html").read_text(encoding="utf-8")
    preview = preview.replace("@@SERIES@@",key).replace("@@COLLECTION@@",html.escape(manifest["tags"][0]))
    preview = preview.replace("@@DATA@@", canonical(data).decode().replace("<", "\\u003c"))
    preview = preview.replace("@@NOTES@@", html.escape(notes)).replace("@@TITLE@@", html.escape(title))
    preview = preview.replace("@@INTRO@@", html.escape(intro))
    files["preview.html"] = preview.encode()
    for name in ("board.css","board.js","guide.css","guide.js"):
        files["viewer/" + name] = (BOARD/name).read_bytes()
    files["motion.md"] = notes.encode()
    files["style.json"] = canonical(dict(style, objects=objects, palette=palette, typography=TYPE[key],
                                         background=dict(color=palette[0], status="authored")))
    files["timeline.json"] = canonical(dict(objectIntervals=intervals, events=events, states=[],
        visibilityProvenance="Sampled visible DOM boxes at 4 Hz plus reference frames",
        narrativeStages=board["stages"], durationFrames=clips[-1]["end"],
        units=[dict(unitId=u["unitId"], motionWindows=v["motionWindows"], motionWindowClock="source",
                    audio=v["audio"],
                    startFrame=c["start"], endFrame=c["end"], source=v["source"])
               for u,v,c in zip(units,variants,clips)]))
    files["tracks.json"] = canonical(dict(tracks=tracks))
    # The downloadable top-level contract follows the rendered orientation.
    # Preserve other reviewed layouts under variants for cross-layout discovery.
    contracts = [dict(u, **v) for u,v in zip(units,variants)]
    meta = dict(manifest, title=title, units=contracts, sourcePackage=sha(canonical(manifest)),
                source="aqin-1.0", version=entry["manifest"]["version"], purpose="style-guidance",
                canvas=canvas, fps=60, durationSeconds=board["duration"], timebase="seconds",
                coordinates="Absolute canvas pixels, top-left origin", assets=assets,
                sources=[dict(id="demo", type="authored", selection=entry["selection"],
                              sha256=sha(files["demos/scene.js"]))],
                provenance=dict(referenceImplementation="Authored choreography with schematic media",
                                numericalTracks="Visible DOM centers in demo canvas space",
                                layout=layout, statics="Original vector placeholders"),
                unrecovered=[NOTICE], stopReason="completed",
                contentSlots=[dict(key=p["key"], status="authored", default=p["value"]) for p in demos[0]["params"]],
                implementationFiles=sorted(k for k in files if k.endswith((".html",".js",".css"))),
                visualGuide=dict(path="preview.html", source="motion.md", layout="specimen-board-v1",
                                 demoCount=len(demos)),
                demos=[{key:d[key] for key in ("id","src","duration","status")} for d in demos])
    return meta, files


def guide_path(bridge, source, layout):
    entry, manifest, units, _, _=source
    inputs=[Path(__file__), BOARD.parent/"performance.py", ROOT/"scripts/macro_runtime.js",
            *sorted(f for f in BOARD.iterdir() if f.is_file()),
            *sorted((ROOT/"examples/portrait-catalog").glob("*.svg")),
            *sorted((ROOT/"examples/vivid-sticker-preview").glob("*.svg"))]
    version=sha(canonical([sha(f.read_bytes()) for f in inputs]+[sha(canonical(manifest))]))[:16]
    folder=bridge.path/"boards"/entry["styleId"]/layout/version
    return folder/("series" if len(units)==len(manifest["units"]) else units[0]["sceneId"])


def guide(bridge, selection, layout="portrait"):
    source=source_for(bridge,selection,layout)
    path=guide_path(bridge,source,layout)
    if not path.resolve().is_relative_to(bridge.path.resolve()):
        raise ValueError("board outside library")
    if not path.exists():
        meta,files=build_guide(source,layout)
        record,safe=public_package(meta,files,projects=bridge.library.projects())
        path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            out=Path(tmp)/"guide"
            for name,data in {**safe,"manifest.json":canonical(record)}.items():
                dest=out/name
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(data)
            try:
                out.rename(path)
            except OSError:
                if not path.exists():
                    raise
    record=read(path/"manifest.json")
    if record.get("sourcePackage")!=sha(canonical(source[1])) or record.get("packageId")!=source[0]["styleId"]:
        raise ValueError("guide source mismatch")
    files={}
    for item in record["files"]:
        name=item["path"]
        valid_path(name)
        target=(path/name).resolve(strict=True)
        if not target.is_relative_to(path.resolve()):
            raise ValueError("board file outside library")
        data=target.read_bytes()
        if len(data)!=item["bytes"] or sha(data)!=item["sha256"]:
            raise ValueError("guide asset changed")
        files[name]=data
    return path,record,files


def export_board(bridge, selection, path, layout="landscape",params=None):
    if params:
        meta,files=build_guide(source_for(bridge,selection,layout),layout,params)
    else:
        _,meta,files=guide(bridge,selection,layout)
    return bridge.library.export(path,meta,files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--selection",default="01-B")
    parser.add_argument("--all",action="store_true",help="Prepare every native orientation, without creating ZIPs")
    parser.add_argument("--layout",default="landscape",choices=["landscape","portrait"])
    parser.add_argument("--workspace",type=Path,default=Path.home()/"Aqin")
    args=parser.parse_args()
    if args.output and (args.all or args.output.exists() or args.output.suffix.lower() not in (".motion",".zip")):
        parser.error("Choose a new .motion or .zip file for one selection")
    bridge=Bridge(MotionLibrary(Workspace(args.workspace)))
    if not bridge.index.exists():
        bridge.scan()
    if args.output:
        bridge.export_board(args.selection,args.output,layout=args.layout)
        print(args.output.resolve())
        return
    failures=[]
    prepared=[]
    pairs=([(k,layout) for k in read(bridge.index) for layout in bridge.package(k)[1]]
           if args.all else [(args.selection,args.layout)])
    for key,layout in pairs:
        try:
            path,meta,_=guide(bridge,key,layout)
            prepared.append((key,layout,path,meta))
            print(key,layout,len(meta["units"]),path,flush=True)
        except Exception as exc:
            failures.append((key,layout))
            print(key,layout,type(exc).__name__,str(exc)[-500:],flush=True)
    if failures:
        raise SystemExit("failed: "+str(failures))
    if args.all:
        from .gallery import publish
        print(publish(bridge,prepared))


if __name__ == "__main__":
    main()
