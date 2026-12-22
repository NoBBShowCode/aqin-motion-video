"""Flatten catalog styles, retaining version-locked full scenes and their seam contracts."""
from copy import deepcopy
from pathlib import Path
import re

from .core import ROOT
from .packages import bundle
from .storage import canonical, read, sha, write


def frozen(entry):
    from .legacy import adaptation
    path, manifest = entry["path"], entry["manifest"]
    for name, expected in manifest["files"].items():
        source = (path / name).resolve()
        if not source.is_relative_to(path):
            raise ValueError("pack traversal")
        data = source.read_bytes()
        if sha(data) != expected:
            # Git for Windows may check text out as CRLF. Accept only exact LF blob identity.
            if b"\0" in data or sha(data.replace(b"\r\n", b"\n")) != expected:
                raise ValueError("frozen asset changed: " + name)
    return adaptation.validate_profile(entry["profile"], manifest)


def style_rules(entry, layout):
    from .legacy import pack_layout
    m, path = entry["manifest"], entry["path"]
    geometry = pack_layout.resolve_layout(m, {"layout": layout})
    css = (path / "style.css").read_text(encoding="utf-8")
    if geometry.get("stylesheet"):
        css += (path / geometry["stylesheet"]).read_text(encoding="utf-8")
    css = re.sub(r"url\([^)]*\)", "", css)
    fonts = re.findall(r"font-family\s*:\s*([^;{}]+)", css)
    palette = dict(re.findall(r"--([\w-]+)\s*:\s*(#[\da-fA-F]{3,8})", css))
    colors = list(dict.fromkeys(re.findall(r"#[\da-fA-F]{6}\b", css)))
    env = m.get("environment", {})
    safe = [rule for rule in re.findall(r"[^{}]+\{[^{}]*\}", css)
            if re.search(r"\.cam\b|\.tkc\b|subtitle|caption", rule.split("{")[0], re.I)]
    return dict(geometry=geometry, brandPalette=palette, colors=colors[:24],
                material=list(dict.fromkeys(re.findall(r"(?:box-shadow|border-radius|backdrop-filter):([^;}]+)", css)))[:12],
                fontPolicy=dict(mode="preferred", fallback="Noto Sans SC", families=list(dict.fromkeys(fonts)),
                                recommended=env.get("fonts", env.get("systemFonts", []))),
                safeZones=dict(presenter="presenter-face", subtitle="subtitle-safe-zone",
                               css=safe, portraitDefault=dict(bottomRatio=.18, leftRatio=.15, rightRatio=.15)
                               if layout == "portrait" else None),
                readmeSha256=sha((path / "README.md").read_text(encoding="utf-8").encode()))


def variants(entry):
    from .legacy import frame_of
    manifest = entry["manifest"]
    proof = frozen(entry)
    sources = {s["id"]: s for s in manifest["scenes"]}
    if len(sources) != proof["sceneCount"]:
        raise ValueError("incomplete scene profile")
    for contract in entry["profile"]["scenes"]:
        source = sources[contract["sceneId"]]
        original = source["source"]
        length = frame_of(original["end"] - original["start"], 60, "source")
        fields = [{k: v for k, v in slot.items() if k in
                   {"id", "type", "required", "maxChars", "min", "max", "inputPath", "inputTemplate", "mustChange"}}
                  for slot in source["slots"]]
        yield dict(contract, selection=entry["selection"], title=source.get("title", source["role"]),
                   role=source["role"], boundaries=source.get("boundaries"), source=original,
                   cues=source["cues"], fields=fields, motionWindows=source["motionWindows"],
                   minFrames=source["minFrames"], sourceFrames=length,
                   maxFrames=length+source.get("maxHoldFrames", 0), minFollowingFrames=source.get("minFollowingFrames", 0),
                   maturity=manifest["status"], validation=manifest.get("validation"),
                   manifestDigest=proof["manifestDigest"], profileDigest=proof["profileDigest"],
                   level="L2")


def design(unit):
    return {"intents": unit["intents"], "requiredPhases": unit["requiredPhases"],
            "narrative": unit["role"], "constraints": unit["splitPolicy"]["reason"],
            "effects": unit["effects"]}


def payload(units, styles):
    notes = "\n\n".join("# "+u["title"]+"\n"+u["role"]+"\n"+u["splitPolicy"]["reason"] for u in units)
    return {"motion.md": notes.encode(), "style.json": canonical(styles),
            "timeline.json": canonical({"units": [dict(unitId=u["unitId"], motionWindows=u["motionWindows"],
                                                         audio=u["audio"], provenance="authored") for u in units]})}


class Bridge:
    def __init__(self, library, root=ROOT):
        self.library, self.root = library, Path(root)
        self.path = library.root / "builtin-1.0-bridge"
        self.index = self.path / "index.json"

    def scan(self):
        from .legacy import adaptation, auto_templates
        entries = {layout: {e["styleId"]: e for e in auto_templates.library(self.root, layout)}
                   for layout in ("landscape", "portrait")}
        catalog = read(self.root / "references/template-catalog.json")
        packages = {}
        for template in catalog["templates"]:
            for style in template["styles"]:
                key = style["id"]
                units, styles = {}, {}
                for layout in ("portrait", "landscape"):
                    entry = entries[layout][key]
                    if layout not in entry["manifest"].get("layouts", {"landscape": {}}):
                        continue
                    styles[layout] = style_rules(entry, layout)
                    for item in variants(entry):
                        sid = item["sceneId"]
                        if sid not in units:
                            units[sid] = dict(item, unitId=key+":"+sid, variants={})
                        units[sid]["variants"][layout] = item
                # The catalog now selects newer editorial/kinetic candidates. Bind
                # verified 1.0.0 alternatives by scene id, never by array position.
                family = entry["manifest"]["id"]
                stable = self.root / "packs" / family / "1.0.0" / "manifest.json"
                if stable.exists() and read(stable)["status"] == "stable":
                    old = read(stable)
                    profile = adaptation.load_profile(old, self.root / "adaptation-profiles")
                    for item in variants(dict(path=stable.parent, manifest=old, profile=profile,
                                              selection=family+"@1.0.0")):
                        units[item["sceneId"]]["stableLandscape"] = item
                collection = template["title"]
                short = collection.removesuffix("口播").removesuffix("讲解")
                aliases = sorted({"#"+x for x in [key, template["id"], collection, short]})
                values = list(units.values())
                files = payload(values, styles)
                manifest = bundle(dict(packageId=key, title=style["title"], sourceFormat="aqin-1.0",
                                       version=entries["portrait"][key]["manifest"]["version"],
                                       collections=[collection], tags=[short, style["title"]],
                                       legacyAliases=aliases, units=values), files)
                fingerprint = sha(canonical(manifest))
                folder = self.path / (key+"@"+fingerprint)
                folder.mkdir(parents=True, exist_ok=True)
                for name, data in {**files, "manifest.json": canonical(manifest)}.items():
                    path = folder / name
                    if not path.exists():
                        write(path, data)
                    if path.read_bytes() != data:
                        raise ValueError("bridge fingerprint mismatch")
                packages[key] = fingerprint
        write(self.index, canonical(packages), replace=True)
        return packages

    def package(self, key):
        fingerprint = read(self.index)[key]
        folder = self.path / (key+"@"+fingerprint)
        manifest = read(folder / "manifest.json")
        if sha(canonical(manifest)) != fingerprint:
            raise ValueError("untrusted-external-mutation")
        for name, expected in manifest["files"].items():
            if sha((folder / name).read_bytes()) != expected:
                raise ValueError("bridge asset changed")
        return manifest, read(folder / "style.json")

    def search(self, query="", *, layout=None):
        for key in read(self.index):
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
        from .legacy import adaptation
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
        if v["minFollowingFrames"] and (type(following_frames) is not int or
                adaptation.following_tail_issue(dict(v,id=v["sceneId"]),duration,duration+following_frames,60,60,unit_id)):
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
        return dict(result, level=v["level"], productionMode="direct-reuse", rate=1,
                    binding=deepcopy(v), durationFrames=duration)

    def bind(self, choice, *, inputs, cues, directory, project=None, start=0, slots=None):
        """Resolve real named inputs and retime the complete frozen scene at 1x."""
        from .legacy import adaptation, auto_templates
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
        entry, = auto_templates.library(self.root, choice["layout"], {key: v["selection"]})
        proof = frozen(entry)
        if any(v[k] != proof[k] for k in ("manifestDigest", "profileDigest")):
            raise ValueError("stale profile")
        m = entry["manifest"]
        index, source = next((i, s) for i, s in enumerate(m["scenes"]) if s["id"] == sid)
        target = adaptation.expand_inputs(source, dict(inputs=inputs, cues=cues, slots=slots or {}))
        values, details = adaptation.slot_bindings(source, target, Path(directory), project, m.get("assetDefinitions"))
        plan = adaptation.timed_scene(source, target, index, start, start+duration, 60, 60, [], values, details)
        plan.update(mediaClocks=adaptation.media_clocks(source, plan, 60), selection=v["selection"],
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
