"""Resolve pinned components and media before entering the virtual browser origin."""
from copy import deepcopy
from pathlib import Path
import re
import subprocess

from .legacy import color_management, digest
from .storage import sha


def nodes(items):
    for node in items:
        yield node
        yield from nodes(node.get("children", []))


def components(state, *, root=None, files=None):
    modules = {}
    for scene in state["scenes"]:
        for n in nodes(scene.get("nodes", [])):
            if n["type"] != "component" or n["component"] == "signal.mjs":
                continue
            name = n["component"]
            path = n.get("componentPath", name)
            if not path.startswith("scenes/"):
                path = "scenes/" + path
            if not re.fullmatch(r"scenes/(?:[\w-]+/)*[\w-]+\.mjs", path):
                raise ValueError("invalid component path")
            if root is not None:
                file = (root / path).resolve(strict=True)
                if not file.is_relative_to(root / "scenes"):
                    raise ValueError("component outside scenes")
                data = file.read_bytes()
            else:
                data = files[path]
            if not isinstance(data, bytes) or sha(data) != n.get("componentSha256"):
                raise ValueError("component identity mismatch")
            modules[sha(data)+".mjs"] = data
    return modules


def render_spec(state):
    render = deepcopy({k: state[k] for k in ("canvas", "revisionId", "scenes", "editMap", "seed",
                                              "minFontSize", "maxCps", "artDirection") if k in state})
    render["soundEvents"] = state.get("audioPlan", {}).get("soundEvents", [])
    for scene in render["scenes"]:
        for node in nodes(scene["nodes"]):
            if node["type"] == "component" and node["component"] != "signal.mjs":
                node["component"] = node["componentSha256"]+".mjs"
    return render


def extract(path, directory, start, stop, color):
    directory.mkdir(parents=True)
    # Normalize before trimming. No seek to the previous keyframe, padding or looping.
    vf = f"fps=60,trim=start_frame={start}:end_frame={stop},setpts=PTS-STARTPTS," + color["filter"]
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(path),"-an",
                    "-vf",vf,"-frames:v",str(stop-start),"-start_number",str(start),
                    "-compression_level","1",str(directory / "%09d.png")],
                   check=True, capture_output=True, encoding="utf-8")
    for i in range(start, stop):
        frame = directory / f"{i:09d}.png"
        if not frame.is_file():
            raise ValueError("media-exhausted")
        yield i, frame


def prepare(project, state, tmp, *, delivery=False, still=None):
    files = components(state, root=project.path)
    render = render_spec(state)
    render["assets"] = {}
    windows, colors = {}, {}
    for scene in render["scenes"]:
        for n in (item for node in nodes(scene["nodes"]) for item in (node,*node.get("motionBindings",[]))):
            key = n.get("assetId")
            if not key:
                continue
            ranges = windows.setdefault(key, [])
            origin = scene["startFrame"]
            if n.get("startCueId"):
                origin = next(a["frame"] for a in scene["anchors"] if a.get("cueId",a.get("id"))==n["startCueId"])
            lo = origin + n.get("inFrame", 0)
            hi = min(scene["endFrame"],origin+n.get("outFrame",scene["endFrame"]))
            if hi <= lo:
                raise ValueError("empty media interval")
            if still is not None:
                if not lo <= still < hi:
                    continue
                if n["type"] == "presenter-window":
                    span=next(s for s in state["editMap"]["kept"] if s["editedStartFrame"]<=still<s["editedEndFrame"])
                    point=still+span["sourceStartFrame"]-span["editedStartFrame"]
                else:
                    point=still-lo+n.get("trimStartFrame",0)
                ranges.append((point,point+1))
                continue
            if n["type"] == "presenter-window":
                for k in state["editMap"]["kept"]:
                    a,b = max(lo,k["editedStartFrame"]),min(hi,k["editedEndFrame"])
                    shift = k["sourceStartFrame"]-k["editedStartFrame"]
                    if a < b:
                        ranges.append((a+shift,b+shift))
            else:
                offset = n.get("trimStartFrame",0)
                ranges.append((offset,offset+hi-lo))
    for key, ranges in windows.items():
        if not ranges:
            continue
        asset = state["assets"][key]
        path = (project.path / asset["path"]).resolve(strict=True)
        if path.parent not in (project.path/"source",project.path/"assets") or digest(path)["sha256"] != asset["sha256"]:
            raise ValueError("asset identity mismatch")
        if path.suffix.lower() in {".png",".jpg",".jpeg",".webp"}:
            data = path.read_bytes()
            name = "media/"+sha(data)+path.suffix.lower()
            files[name] = data
            render["assets"][key] = dict(src="/"+name)
            continue
        color = color_management.image_plan(path)
        colors[key] = color
        if delivery:
            color_management.validate_review_evidence(color, asset.get("reviewEvidence"))
        frames = {}
        merged = []
        for a,b in sorted(ranges):
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1],b)
            else:
                merged.append([a,b])
        for a,b in merged:
            for index, png in extract(path, tmp / str(len(files)), a, b, color):
                name = f"media/{len(files)}.png"
                files[name] = png
                frames[str(index)] = "/"+name
        if digest(path)["sha256"] != asset["sha256"]:
            raise ValueError("asset changed during extraction")
        render["assets"][key] = dict(frames=frames, video=True)
    return render, files, colors
