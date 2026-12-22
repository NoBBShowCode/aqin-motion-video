"""Explicit experimental editions and quick sketches, separate from production search."""
import argparse
from pathlib import Path
import json

from .catalog import HOME, checked, decoded
from .performance import BOARD, factory
from .storage import canonical, Workspace
from .specimen import set_values

ROOT = HOME / "editions"
RELEASES = "22a01e2b5e652802fb8ca9afbca2f355cd18f0e9464f334ad87d79678141df11"


def editions():
    for path,digest in decoded(checked(ROOT / "releases.json", RELEASES)).items():
        folder = ROOT / path
        model = decoded(checked(folder / "family.json", digest))
        checked(folder / "LICENSE", model["license"])
        for sid,part in model["units"].items():
            yield path + "/" + sid, dict(path=folder, model=model), part


def drawing(name, props):
    for key,entry,part in editions():
        if name != key:
            continue
        info = part["model"]
        code,units = factory(entry, info["layout"], [dict(sceneId=info["id"], sourceFrames=info["frameCount"])])
        set_values(units, props)
        if info["id"] == "number":
            target = next(p["value"] for p in units[0]["params"] if p["key"] == "target")
            if not target.isascii() or not target.isdecimal():
                raise ValueError("expected decimal digits")
        return code,units
    raise ValueError("unknown edition")


def create(name, root, title, props):
    from .reuse import new_motion
    code,units = drawing(name, props)
    unit = units[0]
    n = unit["frameCount"]
    player = dict(code=code, units=units, duration=n, tail=0, minFrames=n, maxFrames=n,
                  protectedMotionWindows=[dict(startFrame=0,endFrame=n)], elasticHoldWindows=[])
    design = dict(player=player,ref=dict(source="builtin", packageId=name.split("/")[0],
                  unitId=name, title=title, version=name.split("/")[1], capabilityLevel="L2"),
                  style=dict(brandPalette={}))
    p = Workspace(root).create(title)
    state = new_motion(p, dict(layout=unit["layout"],silentSample=True), {}, design)
    p.draft(state, base=None)
    p.accept()
    return p


def main():
    parser = argparse.ArgumentParser(description="独立预设及实验变体，生成可编辑的静音样片")
    parser.add_argument("name", nargs="?")
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--title", default="动效草图")
    parser.add_argument("--params", type=Path)
    args = parser.parse_args()
    if not args.name:
        for key,_,part in editions():
            print(key, part["bindings"].get("title", ""), *[p["key"] for p in part["model"]["params"]])
    elif not args.workspace:
        parser.error("--workspace required")
    else:
        props = json.loads(args.params.read_bytes()) if args.params else {}
        print(create(args.name, args.workspace, args.title, props).path)


if __name__ == "__main__":
    main()
