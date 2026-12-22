"""Assemble project-local components from authenticated drawings and typed controls."""
from copy import deepcopy
from pathlib import Path

from .catalog import HOME, checked, decoded
from .storage import canonical

BOARD = Path(__file__).resolve().with_name("board")

SERIES = {
    "01-A": ("#2462EA","从主张进入三项证据，再归纳方法。让每个标题在动作完成后留出阅读时间。"),
    "01-B": ("#2462EA","让同一个容器承接要点、展示过程，再把三个步骤收回盒子。"),
    "01-C": ("#2462EA","把需要比较的内容摆在同一个舞台。用前后距离突出正在讲的对象。"),
    "01-D": ("#2462EA","用标题、页码和留白建立阅读顺序。保留跨页物件的身份，先看材料再下结论。"),
    "01-E": ("#2462EA","让关键词跟着重音出现。每次冲击只强调一层意思，落稳后再切到下一句。"),
    "02-A": ("#159C84","把表面矛盾放到纸面天平两端，先比较轻重，再展开可执行的步骤。"),
    "02-B": ("#1C9A82","从散开的纸片到聚拢的网络。保留纸片来源，让每一项都能追溯到交付物。"),
    "03-A": ("#6D9BFF","先交代多屏之间的关系，再将选中的成果推近。比较结论要有可以回看的依据。"),
    "04-A": ("#7CC8FF","用轨迹把输入、执行者和结果连起来。每次状态切换对应一次明确的操作。"),
    "05-A": ("#FF8A1F","角色先准备，再交接。让同一件物品留在画面里，给接收与确认动作留足时间。"),
    "06-A": ("#E8231E","让竖屏大字承担叙述，配合划线、回声和色块揭示结论。优先用短句。"),
}

def factory(entry, layout, variants):
    model = entry["model"]
    folder = entry["path"]
    if model["layout"] != layout or not variants:
        raise ValueError("missing component layout")
    def resource(name):
        return checked(folder / name, model[name]).decode()
    cases, units = [], []
    frame = 0
    for contract in variants:
        sid = contract["sceneId"]
        item = model["units"][sid]
        unit = deepcopy(item["model"])
        if unit["frameCount"] != contract["sourceFrames"] or unit["id"] != sid:
            raise ValueError("motion duration or identity mismatch")
        drawing = checked(folder / (sid + ".js"), item["code"]).decode()
        cases.append("case " + canonical(sid).decode() + ":{\n" + drawing + "\nbreak;\n}")
        unit["start"] = frame
        frame += unit["frameCount"]
        unit["end"] = frame
        units.append(unit)
    code = (BOARD / "player.js").read_text(encoding="utf8")
    for marker, value in {
        "__PICTURES__":resource("illustrations.json").strip(),
        "__STYLESHEET__":canonical(resource("theme.css").rstrip()).decode(),
        "/*ART*/":resource("art.js"),
        "/*UNITS*/":"switch(id){\n" + "\n".join(cases) + "\n}",
        "/*LAYOUT*/":resource("layout.js")
    }.items():
        if code.count(marker) != 1:
            raise ValueError("invalid renderer marker " + marker)
        code = code.replace(marker, value)
    code = code.replace("e.firstChild.appendChild(d); cells.push(d);",
                        "if(inputs.wall?.[i]){d.style.backgroundImage='url('+inputs.wall[i]+')';"
                        "d.style.backgroundSize='cover';d.style.backgroundRepeat='no-repeat';}"
                        "e.firstChild.appendChild(d); cells.push(d);")
    code = code.replace("c.style.backgroundPosition =", "if(!inputs.wall?.length)c.style.backgroundPosition =")
    return code, units


EVENTS_SHA = "77fec498b53d39351169e3f33d8719ccd4a87a25045177c19005e4c721f180c2"


def sound_events(key, layout, units, scene_id):
    """Bind the same generator seed to the retimed motion, preserving its full tail."""
    tracks = decoded(checked(HOME / "events.json", EVENTS_SHA))
    events = []
    for unit in units:
        for cue in tracks[f"{key}-{layout}-{unit['id']}"]:
            at = unit["start"] + round(cue["t"] * 60)
            if not unit["start"] <= at < unit["end"]:
                raise ValueError("motion cue outside drawing")
            events.append(dict(eventId=f"{scene_id}-motion-{len(events)}",
                               boundSceneId=scene_id, boundTrackAnchor="motion.frame",
                               motionFrame=at, motionSeed=cue["eventId"], wet=True,
                               soundFamily=cue["soundFamily"], soundId=cue["type"],
                               gain=cue["g"], pan=cue["p"], preserveTailAcrossCut=True,
                               **{k:cue[k] for k in ("d", "n") if k in cue}))
    return events


def reserve_tail(spec, key, layout):
    """Reserve any missing release time after the last drawing, at native speed."""
    tracks = decoded(checked(HOME / "events.json", EVENTS_SHA))
    end = spec["duration"]
    cues = [(unit["start"] + round(c["t"] * 60), c["lengthFrames"])
            for unit in spec["units"] for c in tracks[f"{key}-{layout}-{unit['id']}"]]
    extra = max([0] + [at + length - end for at,length in cues])
    if extra:
        spec["protectedMotionWindows"].append(dict(startFrame=end, endFrame=end+extra))
        for field in ("duration", "minFrames", "maxFrames", "tail"):
            spec[field] += extra
    # Removing one hold frame can cost at most one frame of release time.
    # At the exact boundary, only holds preceding the cue may be collapsed.
    for at,length in cues:
        if any(w["endFrame"] > at for w in spec["elasticHoldWindows"]):
            spec["minFrames"] = max(spec["minFrames"], at+length)
    return spec
