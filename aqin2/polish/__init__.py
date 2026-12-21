"""AutoCut real-world editorial effects. Each project pins its own parameterized module."""
from pathlib import Path
import re

from ..storage import canonical, sha

HOME = Path(__file__).parent
KEY = "07-P"
VERSION = "1.0.0-candidate"
# Display name, use, min/max cutaway count (presenter separate), lead and landing sound.
UNITS = {
    "receipt": ("订单落章", "订单、成交、复购", 0, 1, "card", "stamp"),
    "host": ("真人推近", "观点与结论，按脸部位置取景", 0, 0, "slide", "tick"),
    "focus": ("焦点转移", "对比两个对象", 0, 2, "swipe", "click"),
    "proof": ("实拍展陈", "实物、操作或录屏", 1, 1, "dock", "tick"),
    "clock": ("时间刻度", "耗时与效率", 0, 1, "tick", "tick"),
    "parts": ("部件展开", "独立零件图或产品细节放大", 1, 5, "slide", "land"),
    "album": ("现场相册", "活动与群像", 2, 6, "card", "land"),
    "badge": ("社群聚合", "口碑、用户与反馈", 0, 6, "card", "pop"),
    "path": ("双台传递", "从现状走向结果", 0, 2, "enter", "check"),
    "sketch": ("设计手稿", "草图、改版与共创", 1, 2, "write", "click"),
    "camera": ("相机取景", "出镜、拍摄与记录", 0, 1, "swipe", "click"),
    "recall": ("记忆落字", "名字、标识与收束", 0, 1, "rise_s", "land"),
}
NAMES = {"heading":"主标题","before":"前项","after":"落点","accent":"强调色",
         "beat":"落点帧","zoom":"推进百分比","cx":"横向中心","cy":"纵向中心"}


def contract(kind):
    title, intent, low, high, intro, hit = UNITS[kind]
    return dict(unitId=KEY+":"+kind, title=title, intent=intent, minFrames=72, maxFrames=480,
                cardinality=dict(media=[low, high]), entry=intro, land=hit,
                layouts=["portrait", "landscape"], requiresVoice=kind == "host")


def compile_scene(kind, layout, duration, props, slots, *, transition=False, exit_wipe=False):
    spec = contract(kind)
    if layout not in spec["layouts"] or not spec["minFrames"] <= duration <= spec["maxFrames"]:
        raise ValueError("精修动效画幅或时长不匹配")
    low, high = spec["cardinality"]["media"]
    if not low <= len(slots) <= high or (kind == "focus" and len(slots) == 1):
        raise ValueError("精修动效的素材数量不匹配")
    if any(type(start) is not int or start < 0 for _, start in slots):
        raise ValueError("素材入点必须为非负整数帧")
    props = dict(props)
    props.setdefault("accent", "#F52D40")
    props.setdefault("beat", min(78, duration//2))
    if not props.get("heading") or (kind in ("focus","path") and not (props.get("before") and props.get("after"))):
        raise ValueError("镜头缺少可核对的标题或对比项")
    limits = {"beat": (14,duration-19), "zoom": (0,16), "cx": (0,100), "cy": (0,100)}
    fields = {}
    for k, val in props.items():
        field = dict(label=NAMES[k], default=val)
        if k in limits:
            minimum, maximum = limits[k]
            if type(val) is not int or not minimum <= val <= maximum:
                raise ValueError("动作参数越界 "+k)
            field.update(type="integer", min=minimum, max=maximum)
        elif k == "accent":
            if not re.fullmatch("#[0-9a-fA-F]{6}", val):
                raise ValueError("颜色无效")
            field.update(type="color")
        else:
            maximum = 18 if k == "heading" else 10
            if not isinstance(val, str) or not 0 < len(val) <= maximum or not val.strip():
                raise ValueError("精修文字超出范围")
            field.update(type="string", maxChars=maximum)
        fields[k] = field
    size = (1080,1920) if layout == "portrait" else (1920,1080)
    bindings = [dict(type="media-frame", assetId=key, clock="asset-source", trimStartFrame=start)
                for key, start in slots]
    if kind == "host":
        bindings.append(dict(type="presenter-window", assetId="voice"))
    cfg = dict(kind=kind, size=size, duration=duration, slots=slots, enter=transition, exit=exit_wipe)
    meta = dict(componentId="polish-"+kind, version=VERSION, editablePropsSchema=fields)
    body = (b"export const meta="+canonical(meta)+b";\nconst cfg="+canonical(cfg)+b";\n"
            +(HOME/"component.mjs").read_bytes())
    digest = sha(body)
    node = dict(nodeId="polish", type="component", semanticRole="foreground-card",
                component=digest+".mjs", componentSha256=digest, props=props, motionBindings=bindings,
                x=0, y=0, width=size[0], height=size[1])
    return body, node


def pin(project, shot, layout, proof):
    kind = shot["effect"]
    duration = shot["endFrame"] - shot["startFrame"]
    body, node = compile_scene(kind, layout, duration, shot["params"], shot["slots"],
                               transition=shot.get("enterWipe",False), exit_wipe=shot.get("exitWipe",False))
    path = project.path/"scenes"/node["component"]
    if not path.exists():
        with path.open("xb") as f:
            f.write(body)
    if path.read_bytes() != body:
        raise ValueError("精修组件摘要不一致")
    c = contract(kind)
    ref = dict(packageId=KEY, version=VERSION, unitId=c["unitId"], title=c["title"], layout=layout,
               contentSha256=sha(body), capabilityLevel=proof["level"], source="builtin", proof=proof["proof"])
    return node, ref
