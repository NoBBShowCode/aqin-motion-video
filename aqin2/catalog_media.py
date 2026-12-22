"""Evidence requirements shared by design preview, native composition and delivery."""
from pathlib import Path

from .catalog import family
from .gateway import require


def slots(key, layout, units):
    """Use unit-qualified names so a transition can bind two copies of the same role."""
    from .catalog import definition
    manifest = definition(key)["manifest"]
    result = []
    for unit in units:
        sid = unit["id"]
        item = next(u for u in manifest["units"] if u["sceneId"] == sid)
        v = item["variants"][layout]
        model = family(key, v["selection"])["model"]["units"][sid]["bindings"]
        for s in model["slots"]:
            kind = s["type"]
            if kind not in ("image", "video", "sequence", "wall-sprites", "talk"):
                continue
            source = s.get("sourceAsset", "")
            if kind == "talk":
                continue
            link = next((c for c in v["entry"].get("continuityBindings", [])
                         if c["slot"] == s["id"]), None)
            result.append(dict(slot=sid+"."+s["id"], unit=sid, role=s.get("label", s["id"]),
                               source=source, kind=kind, start=unit["start"], end=unit["end"],
                               minimum=max(27, s.get("minFiles", 0)) if kind == "wall-sprites" else 1,
                               previous=(link["previousSceneId"]+"."+link["previousSlot"]) if link else None,
                               required=source != "assets/noise.png" and s.get("required", True)))
    return result


def attach(p, scene, data, uploads, bindings, assets, duration):
    from .precision import visual_asset
    requirements = scene.get("mediaSlots", [])
    settings = data.get("evidence", {})
    require(isinstance(settings, dict) and set(settings) <= {s["slot"] for s in requirements},
            "未声明的素材槽")
    # Only the selected unit can change duration. Neighbours and sound tails stay fixed.
    delta = duration - scene["duration"]
    focus = next(u for u in scene["units"] if u["id"] == scene["selected"])
    consumed = set()
    for slot in requirements:
        name = slot["slot"]
        opts = settings.get(name, {})
        keys = opts.get("uploads", [])
        require(isinstance(keys, list) and all(isinstance(k, str) and k.startswith("slot_")
                and k in uploads for k in keys), "无效素材引用 "+name)
        if not keys:
            continue
        wall = slot["kind"] == "wall-sprites"
        require(slot["minimum"] <= len(keys) <= (389 if wall else 1), "素材数量错误 "+name)
        require(len(set(keys)) == len(keys) and not consumed.intersection(keys), "素材重复绑定")
        consumed.update(keys)
        start = slot["start"] + (delta if slot["start"] >= focus["end"] else 0)
        end = slot["end"] + (delta if slot["end"] >= focus["end"] else 0)
        offset = opts.get("offset", 0)
        require(type(offset) is int and offset >= 0, "素材入点须为非负整数帧")
        entity = opts.get("entityId", "")
        require(isinstance(entity, str) and len(entity) <= 128, "无效主体标识")
        for order, k in enumerate(keys):
            path = Path(uploads[k])
            aid, meta = visual_asset(p, dict(assets=assets), path, path.name)
            video = "frames" in meta
            require(not wall or not video, "图墙只接收图片")
            require(slot["kind"] != "video" or video, "需要视频 "+name)
            require(video or not offset, "静态图不接受时间偏移")
            require(not video or offset+end-start <= meta["frames"], "证据视频剩余时长不足 "+name)
            bindings.append(dict(type="media-frame", assetId=aid, slot=name, part=slot["unit"],
                                 order=order, source=slot["source"], wall=wall,
                                 entityId=entity.strip() or assets[aid]["sha256"],
                                 inFrame=start, outFrame=end, trimStartFrame=offset))
    require({k for k in uploads if k.startswith("slot_")} == consumed, "存在未使用的素材")


def issues(requirements, bindings):
    found = {}
    errors = []
    for b in bindings:
        if b.get("slot"):
            found.setdefault(b["slot"], []).append(b)
    for slot in requirements:
        name = slot["slot"]
        items = found.get(name, [])
        if not items and not slot["required"]:
            continue
        if len(items) < slot["minimum"]:
            errors.append("缺素材 "+name)
            continue
        if (slot["kind"] != "wall-sprites" and len(items) != 1) or any(
                b.get("part") != slot["unit"] or b.get("source") != slot["source"]
                or not b.get("entityId") for b in items):
            errors.append("槽位不匹配 "+name)
        before = found.get(slot["previous"], [])
        if slot["previous"] and (not before or before[0]["entityId"] != items[0]["entityId"]):
            errors.append("跨镜主体不一致 "+name)
    return errors


def validate(state):
    """Resolve requirements afresh. A saved UI label cannot authorize a master."""
    from .performance import SERIES
    from .media import nodes
    if state["audioPlan"].get("silentSample"):
        return
    for s in state["scenes"]:
        for ref in s.get("designRefs", []):
            key = ref.get("packageId")
            if key not in SERIES or s.get("productionMode") != "direct-reuse":
                continue
            chain = ref.get("chain") or [ref["unitId"].split(":")[-1]]
            requirements = slots(key, state["canvas"]["layout"],
                                 [dict(id=sid, start=0, end=0) for sid in chain])
            items = [b for n in nodes(s["nodes"]) for b in n.get("motionBindings", [])]
            errors = issues(requirements, items)
            from .catalog import definition
            units = definition(key)["manifest"]["units"]
            talk = any(f["type"] == "talk" for u in units if u["sceneId"] in chain
                       for f in u["variants"][state["canvas"]["layout"]]["fields"])
            if talk and not any(b.get("type") == "presenter-window" for b in items):
                errors.append("缺真人画面")
            require(not errors, "仅可试稿，请补齐真实素材 " + "、".join(errors))
