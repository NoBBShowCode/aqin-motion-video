"""Versioned, read-only component catalog. The workspace owns only the previews."""
from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
import re

from .core import inputs as timing
from .storage import sha

HOME = Path(__file__).resolve().with_name("motions")
INDEX_SHA = "67105c6ff916b7fca868afc4ac99aa37c08dd572d8db84c060cec94f6a211f14"


def checked(path, expected):
    if path.resolve() != path or not path.is_relative_to(HOME):
        raise ValueError("component outside catalog")
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError("component digest mismatch: " + path.name)
    return data


@lru_cache(maxsize=64)
def decoded(blob):
    return json.loads(blob)


def family(key, selection):
    package = definition(key)
    ref = package["releases"][selection]
    folder = HOME / key / ref["path"]
    model = decoded(checked(folder / "family.json", ref["hash"]))
    if (model["schema"] != "aqin-motion-family/2" or model["styleId"] != key
            or model["selection"] != selection):
        raise ValueError("wrong motion family")
    checked(folder / "LICENSE", model["license"])
    return dict(styleId=key, selection=selection, path=folder, model=model,
                manifest={"version":model["version"]})


def definition(key):
    index = decoded(checked(HOME / "index.json", INDEX_SHA))
    if key not in index:
        raise ValueError("unknown motion family")
    return decoded(checked(HOME / key / "catalog.json", index[key]))


def design(unit):
    return {"intents": unit["intents"], "requiredPhases": unit["requiredPhases"],
            "narrative": unit["role"], "constraints": unit["splitPolicy"]["reason"],
            "effects": unit["effects"]}


class Catalog:
    def __init__(self, library):
        self.library = library
        self.index = HOME / "index.json"
        self.path = library.root / "aqin-motions-2"

    def scan(self):
        index = decoded(checked(self.index, INDEX_SHA))
        for key in index:
            for selection in definition(key)["releases"]:
                family(key, selection)
        return dict(index)

    def package(self, key):
        package = definition(key)
        return deepcopy(package["manifest"]), deepcopy(package["styles"])

    def search(self, query="", *, layout=None):
        for key in decoded(checked(self.index, INDEX_SHA)):
            package, _ = self.package(key)
            if query.startswith("#") and query not in package["legacyAliases"]:
                continue
            for u in package["units"]:
                words = [u["unitId"], u["title"], u["role"], *u["intents"], *u["effects"], *package["tags"]]
                if not query.startswith("#") and query.casefold() not in " ".join(words).casefold():
                    continue
                if layout is None or layout in u["variants"]:
                    yield u

    def art_direction(self, key, layout):
        return self.package(key.removeprefix("#"))[1][layout]

    def unit(self, unit_id):
        key = unit_id.split(":")[0]
        manifest, styles = self.package(key)
        unit = next((u for u in manifest["units"] if u["unitId"] == unit_id), None)
        if not unit:
            raise ValueError("unknown atomic unit")
        return manifest, styles, unit

    def select(self, unit_id, counts, duration, *, layout="portrait", style=None,
               previous=None, following=None, stable=False, following_frames=None):
        _, _, unit = self.unit(unit_id)
        variant = unit["variants"].get(layout)
        if stable and layout == "landscape":
            variant = unit.get("stableLandscape", variant)
        v = variant or unit
        reasons = []
        if not variant:
            reasons.append("layout")
        limits = v["cardinality"]
        if isinstance(counts, int):
            counts = dict.fromkeys(limits, counts) if limits else {"items": counts}
        if set(counts) != set(limits) or any(type(counts[k]) is not int or
                not bounds["min"] <= counts[k] <= bounds["max"] for k, bounds in limits.items()):
            reasons.append("cardinality")
        if type(duration) is not int or not v["minFrames"] <= duration <= v["maxFrames"]:
            reasons.append("duration")
        if v["minFollowingFrames"] and (type(duration) is not int or type(following_frames) is not int or
                timing.following_tail_issue(dict(v,id=v["sceneId"]),duration,duration+following_frames,60,60,unit_id)):
            reasons.append("insufficient-tail")
        for contract, name, neighbor in ((v["entry"], "requiresPrevious", previous),
                                         (v["exit"], "requiresNext", following)):
            if contract.get(name) and neighbor not in contract[name]:
                reasons.append(name)
        direction = self.art_direction(style, layout) if style else self.package(unit_id.split(":")[0])[1].get(layout)
        if not direction:
            direction = self.package(unit_id.split(":")[0])[1]["portrait"]
        result = dict(unitId=unit_id, design=design(v), artDirection=direction, reasons=reasons,
                      layout=layout, counts=counts, previous=previous, following=following, stable=stable,
                      following_frames=following_frames)
        if reasons:
            return dict(result, level="L1", productionMode="ai-adapted")
        from .certification import approved
        level = "L3" if approved(self.library.root, unit_id, layout, v) else v["level"]
        return dict(result, level=level, productionMode="direct-reuse", rate=1,
                    binding=deepcopy(v), durationFrames=duration)

    @staticmethod
    def check_join(variant, previous_plan, slots):
        for link in variant["entry"].get("continuityBindings", []):
            before = previous_plan or {}
            if before.get("sceneId") != link["previousSceneId"]:
                raise ValueError("missing continuity predecessor")
            prior = before.get("entities", {}).get(link["previousSlot"])
            item = slots.get(link["slot"])
            current = item.get("entityId") if isinstance(item, dict) else None
            if not isinstance(current, str) or not current.strip() or current != prior:
                raise ValueError("continuity entity mismatch")

    def bind(self, choice, *, inputs, cues, directory, project=None, start=0, slots=None,
             previous_plan=None):
        """Resolve real named inputs and retime the native unit at 1x."""
        if choice.get("productionMode") != "direct-reuse":
            raise ValueError("L1 is design data only")
        uid = choice["unitId"]
        options = {k: choice[k] for k in ("layout", "previous", "following", "stable", "following_frames")}
        duration = choice["durationFrames"]
        checked = self.select(uid, choice["counts"], duration, **options)
        v = checked.get("binding")
        if not v or choice.get("binding") != v:
            raise ValueError("stale or altered binding")
        key, sid = uid.split(":", 1)
        model = family(key, v["selection"])["model"]
        part = model["units"][sid]
        index, source = part["order"], deepcopy(part["bindings"])
        target = timing.expand_inputs(source, dict(inputs=inputs, cues=cues, slots=slots or {}))
        bound = target["slots"]
        self.check_join(v, previous_plan, bound)
        entities = {k:x["entityId"] for k,x in bound.items() if isinstance(x,dict) and "entityId" in x}
        values, details = timing.slot_bindings(source, target, Path(directory), project, model["assets"])
        for detail in details:
            if detail["type"] == "talk":
                timing.require(type(start) is int and start >= 0 and
                               start + duration <= detail["value"]["editedFrames"],
                               "presenter exceeds edited narration")
        plan = timing.timed_scene(source, target, index, start, start+duration, 60, 60, [], values, details)
        plan.update(entities=entities, mediaClocks=timing.media_clocks(source, plan, 60), selection=v["selection"],
                    audio=v["audio"], unitId=uid, entry=v["entry"], exit=v["exit"],
                    artDirection=choice["artDirection"])
        return plan

    def export(self, unit_id, path, *, layout="portrait"):
        return self.export_board(unit_id, path, layout=layout)

    def export_board(self, selection, path, *, layout="landscape", params=None):
        """Export a reviewed style or one complete unit as a portable design guide."""
        from . import brandhouse, commerce
        if commerce.family(selection):
            from .commerce.board import export_board
            return export_board(self.library,selection,path,layout,params)
        if brandhouse.family(selection):
            from .brandhouse.board import export_board
            return export_board(self.library,selection,path,layout,params)
        from .specimen import export_board
        return export_board(self, selection, path, layout=layout, params=params)
