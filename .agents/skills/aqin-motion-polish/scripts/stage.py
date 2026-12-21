"""Construct a portrait Aqin 2.0 scene node. Caller owns the new project and content refs."""
import json
import hashlib
import re
from pathlib import Path


def make_stage(project, state, scene, *, mode, title, second="", first="", inputs=(),
               beat=None, accent="#EF263B", push=7, x=50, y=20):
    """inputs: ordered pairs of project asset IDs and absolute IN frames at 60 fps."""
    canvas = state["canvas"]
    if (canvas["width"], canvas["height"], canvas["fps"]) != (1080, 1920, 60):
        raise ValueError("stage 仅为原生 1080×1920 / 60fps 竖屏")
    a, b = scene["startFrame"], scene["endFrame"]
    duration = b-a
    if beat is None:
        beat = duration//2
    if duration < 20 or not 0 <= beat < duration:
        raise ValueError("需要足够的动作与阅读时间，beat 取本镜头内的帧号")
    counts = {"host": (0,), "proof": (1,), "focus": (2,), "album": range(2, 7)}
    if mode not in counts or len(inputs) not in counts[mode]:
        raise ValueError("素材数量与模式不符")
    if not title or (mode == "focus" and not (first and second)):
        raise ValueError("标题或双项标签不全")
    if not re.fullmatch(r"#[a-fA-F0-9]{6}", accent):
        raise ValueError("accent 需要十六进制色值")
    bindings = []
    if mode == "host":
        spans = [z for z in state["editMap"]["kept"] if z["editedStartFrame"] <= a < b <= z["editedEndFrame"]]
        if len(spans) != 1:
            raise ValueError("真人镜头跨越剪切点，请沿映射拆镜")
        part = spans[0]
        key = state["audioPlan"]["voice"]["sourceAssetId"]
        inputs = [(key, part["sourceStartFrame"]+a-part["editedStartFrame"])]
        bindings.append(dict(type="presenter-window", assetId=key))
    for key, start in inputs:
        if key not in state["assets"] or type(start) != int or start < 0:
            raise ValueError("素材未登记或入点无效")
        if mode != "host":
            bindings.append(dict(type="media-frame", assetId=key, clock="asset-source", trimStartFrame=start))
    cfg = dict(mode=mode, inputs=inputs, frames=duration, at=a)
    fields = {}
    def string(k, label, value, limit):
        if not isinstance(value, str) or len(value) > limit or "\n" in value:
            raise ValueError(label+"须为单行短句")
        fields[k] = dict(type="string", label=label, default=value, maxChars=limit)
    def number(k, label, value, high):
        if type(value) != int or not 0 <= value <= high:
            raise ValueError(label+"超出可调范围")
        fields[k] = dict(type="integer", label=label, default=value, min=0, max=high)
    string("title", "判断或问题", title, 18)
    if mode == "focus":
        string("first", "前项", first, 7)
    if second:
        string("second", "后项" if mode == "focus" else "落点", second, 7 if mode == "focus" else 18)
        number("beat", "切换帧", beat, duration-1)
    else:
        cfg["beat"] = beat
    if mode in ("host", "focus"):
        number("x", "横向焦点", x, 100)
        number("y", "纵向焦点", y, 100)
    if mode == "host":
        number("push", "推进百分比", push, 18)
    fields["accent"] = dict(type="color", label="强调色", default=accent)
    meta = dict(componentId="polish-"+mode, version="1", editablePropsSchema=fields)
    src = (Path(__file__).resolve().parents[1]/"assets/stage.mjs").read_text(encoding="utf-8")
    raw = ("export const meta="+json.dumps(meta)+";\nconst cfg="+json.dumps(cfg)+";\n"+src).encode()
    digest = hashlib.sha256(raw).hexdigest()
    name = digest+".mjs"
    file = project.path/"scenes"/name
    if not file.exists():
        with file.open("xb") as f:
            f.write(raw)
    if file.read_bytes() != raw:
        raise ValueError("组件档案与摘要不一致")
    return dict(nodeId="polish", type="component", semanticRole="foreground-card",
                component=name, componentSha256=digest, x=0, y=0, width=1080, height=1920,
                props={k:v["default"] for k,v in fields.items()}, motionBindings=bindings)


def underline(subtitle, word, *, trigger=None, color="#EF263B"):
    """Return an editable group to place immediately below a centered subtitle.
    Use on original scenes with identity clocks. Check the estimate against actual glyph metrics.
    """
    text = subtitle["text"]
    if not word or text.count(word) != 1 or "\n" in text or subtitle.get("textAlign") != "center":
        raise ValueError("要求居中单行字幕，关键词恰好出现一次")
    def width(s):
        return sum(.58 if ch.isascii() else 1 for ch in s)*subtitle["fontSize"]
    before = width(text.partition(word)[0])
    lo, hi = subtitle["inFrame"], subtitle["outFrame"]
    if trigger is None:
        trigger = lo+int(max(0, hi-lo-14)*before/width(text))
    if not lo <= trigger < hi-1:
        raise ValueError("标记时间越界")
    w = round(width(word))+8
    return dict(nodeId="mark-"+subtitle["nodeId"], type="group", semanticRole="background-decor",
                x=round(subtitle["x"]+subtitle["width"]/2-width(text)/2+before-4),
                y=round(subtitle["y"]+subtitle["height"]/2+subtitle["fontSize"]*.12),
                width=w, height=round(subtitle["fontSize"]*.4), fill=color, borderRadius="5px",
                inFrame=trigger, outFrame=hi, tracks={"width":[dict(frame=trigger, value=1),
                dict(frame=min(hi-1, trigger+10), value=w)]})
