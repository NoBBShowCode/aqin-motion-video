"""Aqin 2.1 selection. Only caller-supplied file bindings cross the plan boundary."""
from pathlib import Path

from aqin2 import arrange, autocut, commerce, routing, scene_template
from aqin2.designs import lookup
from aqin2.gateway import require
from aqin2.intake import subtitle_font
from aqin2.packages import MotionLibrary
from aqin2.reuse import new_motion
from aqin2.storage import Workspace, verified

from director_core import read, write


def validate_segment(segment):
    allowed = {"frames", "startFrame", "counts", "unitId", "text", "style", "phases", "intent",
               "params", "cueFrames", "evidence", "subtitleY"}
    unknown = set(segment)-allowed
    require(not unknown, "未知分镜字段 "+", ".join(sorted(unknown)))


def files(bindings):
    result = {}
    for entry in bindings:
        name, sep, path = entry.partition("=")
        require(sep and name and name not in result and path, "素材需要唯一的 名称=文件")
        source = Path(path).resolve(strict=True)
        require(source.is_file(), "需要本地文件")
        result[name] = source
    return result


def bind_files(segments, assets):
    used = set()
    for seg in segments:
        for slot, config in seg.get("evidence", {}).items():
            names = config.get("files")
            require(set(config) <= {"files", "offset", "entityId"} and isinstance(names, list)
                    and names and all(name in assets for name in names), "请用 --asset 绑定槽位 "+slot)
            used.update(names)
            config["files"] = [str(assets[name]) for name in names]
    require(used == set(assets), "存在未使用的 --asset")


def fields(design, params):
    player = design["player"]
    keys = {p["key"]: dict(label=p["label"], type=p["type"], limit=p.get("maxLength"))
            for unit in player["units"] for p in unit["params"]}
    missing = [k for k, v in keys.items() if v["type"] != "color"
               and not (isinstance(params.get(k), str) and params[k].strip())]
    return dict(unitId=design["ref"]["unitId"], level=design["ref"]["capabilityLevel"],
                fields=keys, missingCopy=missing, unknownFields=sorted(set(params)-set(keys)),
                cues=player.get("cueOptions", []), media=player.get("mediaSlots", []),
                frames=[player["minFrames"], player["maxFrames"]])


def select(lib, brief):
    """Enrich the native plan separately. compose must revalidate the exact original result."""
    for segment in brief["segments"]:
        validate_segment(segment)
    route = routing.plan(lib, brief)
    needs = []
    if route["chosen"]:
        for seg, item in zip(brief["segments"], route["chosen"]["items"], strict=True):
            d = lookup(lib, dict(unitId=item["unitId"], layout=brief["layout"]))
            spec = fields(d, seg.get("params", {}))
            slots = {m["slot"] for m in spec["media"]}
            unknown = sorted(set(seg.get("evidence", {}))-slots)
            needs.append(dict(spec, missingMedia=item["missing"], unknownMedia=unknown,
                              missingCues=item["pendingCues"]))
    status = route["status"]
    if any(v["missingCopy"] or v["unknownFields"] or v["unknownMedia"] for v in needs):
        status = "needs-binding"
    return dict(status=status, requirements=needs, route=route, humanReview="pending")


def sized(brief):
    parts = brief["segments"]
    return len(parts) == 1 and parts[0].get("unitId", "").startswith(("07-A:", "07-B:"))


def resize(lib, brief):
    seg, = brief["segments"]
    validate_segment(seg)
    require(brief["layout"] == "portrait", "07 数量适配需要竖屏")
    design = scene_template.resize(lib, seg["unitId"], seg["counts"])
    spec = fields(design, seg.get("params", {}))
    lo, hi = spec["frames"]
    status = "needs-binding" if spec["missingCopy"] or spec["unknownFields"] else "review"
    if not lo <= seg["frames"] <= hi:
        status = "blocked"
    return design, dict(status=status, requirements=[spec], humanReview="pending")


def route(args):
    lib = MotionLibrary(Workspace(args["workspace"]))
    brief = read(args["brief"])
    result = resize(lib, brief)[1] if sized(brief) else select(lib, brief)
    if args.get("out"):
        write(args["out"], result)
    return result


def advise(lib, state):
    """Keep the director's actual shot boundaries. Unknown intent never selects a clip."""
    units = {u["id"]: u["text"] for u in state["contentEvidence"]["units"]}
    segments = []
    for scene in state["scenes"]:
        text = "".join(units[k] for k in scene["ownershipRefs"])
        segments.append(dict(frames=scene["endFrame"]-scene["startFrame"], text=text))
    if not any(routing.spoken_intent(seg["text"]) for seg in segments):
        return dict(status="director", reason="no-unambiguous-catalog-intent")
    if len(segments) > 256:
        return dict(status="director", reason="split-for-catalog-review")
    brief = dict(layout=state["canvas"]["layout"], segments=segments)
    return dict(brief=brief, **select(lib, brief))


def prepare(args, lib, brief, uploads, plan, tmp):
    """Resolve single/mixed/template/count from data, without creating a project on refusal."""
    require(not (args["cutaway"] or args.get("repair_basic") or args["remember_footage"]
                 or args.get("source_page") or args["quality_target"] != 85),
            "目录路线请用槽位绑定本期素材，修剪、补镜检索与规则分仅用于七角色路线")
    require(set(brief) <= {"segments", "layout", "durationFrames", "stylePolicy"}, "未知编排字段")
    w, h, frames = autocut.probe(uploads["voice"])
    brief.setdefault("layout", "landscape" if w > h else "portrait")
    segments = brief["segments"]
    if len(segments) == 1:
        segments[0].setdefault("frames", frames)
    require(sum(x["frames"] for x in segments) == frames == brief.get("durationFrames", frames),
            "分镜总帧数与口播不符")
    transcript = None
    if "srt" not in uploads:
        transcript = autocut.speech(uploads["voice"])
        uploads["srt"] = Path(tmp)/"transcribed.srt"
        uploads["srt"].write_text(autocut.as_srt(transcript["lines"]), encoding="utf8")
    lines = autocut.read_srt(uploads["srt"])["lines"]
    cursor = 0
    for seg in segments:
        validate_segment(seg)
        end = cursor + seg["frames"]
        rows = [x for x in lines if cursor <= x["startFrame"] < end]
        require(rows and rows[-1]["endFrame"] <= end and seg.get("startFrame", cursor) == cursor,
                "分镜无台词或跨越字幕，请复核接缝")
        text = "".join(x["text"] for x in rows)
        require(seg.get("text", text) == text, "分段文案与本期字幕不一致")
        seg["text"] = text
        if plan:
            for row in plan["shots"]:
                if cursor <= row["startFrame"] < end and "actionFrame" in row:
                    cue = row.get("cueId")
                    pins = seg.setdefault("cueFrames", {})
                    target = row["actionFrame"]-cursor
                    require(cue and pins.get(cue, target) == target, "目录动作需要唯一对应的 cueId 和落点")
                    pins[cue] = target
        cursor = end
    assets = files(args["asset"])
    template = None
    if args.get("template"):
        template = verified(Path(args["template"]))
        contract = template["template"]
        require(len(segments) == 1 and brief["layout"] == contract["layout"], "模板画幅或段数不符")
        seg = segments[0]
        require(seg.setdefault("unitId", contract["unitId"]) == contract["unitId"], "模板镜头不符")
    design = None
    if sized(brief):
        require(not template and not seg.get("evidence") and not seg.get("cueFrames"),
                "07 数量适配不使用目录模板、证据槽或目录动作")
        design, report = resize(lib, brief)
        if commerce.family(seg["unitId"]):
            if report["status"] == "review":
                items = commerce.parse(seg["unitId"].split(":")[1], seg["params"]["items"])
                require(len(items) == seg["counts"], "条目数与声明不符")
            require(all(k == "screen" or k.startswith("tile") for k in assets), "请按商品槽名绑定")
        else:
            require(not assets, "品牌屋不接收额外素材")
    else:
        bind_files(segments, assets)
        brief.update(noMusic=args["no_music"], keepMix=args["keep_mix"])
        report = select(lib, brief)
    require(report["status"] == "review", "不能套用样例，请复核选型及本期字段 "+str(
        report["requirements"] or report["route"]["rejected"])[:2000])
    return brief, report, design, template, assets, transcript


def compose(project, lib, prepared, uploads, opts, plan):
    brief, report, design, template, assets, transcript = prepared
    if design or template:
        seg, = brief["segments"]
        settings = dict(layout=brief["layout"], motionParams=seg["params"], noMusic=True,
                        cueFrames=seg.get("cueFrames", {}), evidence={})
        media = dict(voice=uploads["voice"], srt=uploads["srt"])
        if template:
            for slot, config in seg.get("evidence", {}).items():
                names = []
                for path in config["files"]:
                    key = "slot_"+str(len(media))
                    names.append(key)
                    media[key] = Path(path)
                settings["evidence"][slot] = dict(config, uploads=names)
            state = scene_template.instantiate(lib, project, template, settings, media)
        else:
            # Commerce consumes every non-voice upload as a product tile.
            if commerce.family(seg["unitId"]):
                settings["captions"] = autocut.read_srt(media.pop("srt"))["lines"]
            state = new_motion(project, settings, {**media, **assets}, design)
        state["audioPlan"]["music"] = autocut.bind_music(
            project, state["assets"], opts, uploads, state["canvas"]["durationFrames"])
    else:
        state = arrange.compose(project, lib, brief, report["route"], uploads["voice"],
                                uploads["srt"], uploads.get("music"))
    if "fontPolicy" in opts:
        subtitle_font(project, state, opts["fontPolicy"], uploads.get("font"))
    if plan:
        state["artDirection"]["editorial"] = dict(plan=plan)
        for scene in state["scenes"]:
            lines = [r for r in plan["shots"] if scene["startFrame"] <= r["startFrame"] < scene["endFrame"]]
            scene["directionNote"] = " / ".join(r["intent"]+" · "+r["visual"] for r in lines)
        write(project.path/"timeline/director-plan.json", plan)
    for scene, part in zip(state["scenes"], brief["segments"], strict=True):
        if "subtitleY" in part:
            y = part["subtitleY"]
            for n in scene["nodes"]:
                if n["type"] == "subtitle-layer":
                    require(type(y) is int and 0 <= y <= state["canvas"]["height"]-n["height"],
                            "字幕位置越界")
                    n["y"] = y
    timeline = project.path/"timeline"
    if transcript is not None:
        state["contentEvidence"]["sourceKind"] = "asr"
        for scene in state["scenes"]:
            scene["captionTiming"] = "asr"
    write(timeline/"speech.json", transcript or autocut.read_srt(uploads["srt"]))
    with (timeline/"speech.srt").open("x", encoding="utf8") as stream:
        stream.write(uploads["srt"].read_text(encoding="utf-8-sig"))
    return arrange.finish(project, state)
