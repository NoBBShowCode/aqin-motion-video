"""Resolve pinned components and media before entering the virtual browser origin."""
from copy import deepcopy
from pathlib import Path
import re
import subprocess

from .legacy import color_management, digest
from .storage import sha, asset_sha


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
                                              "runtimeCompat", "minFontSize", "maxCps", "artDirection") if k in state})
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
                   check=True, capture_output=True, encoding="utf-8",
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for i in range(start, stop):
        frame = directory / f"{i:09d}.png"
        if not frame.is_file():
            raise ValueError("media-exhausted")
        yield i, frame


def media_windows(state, interval=None):
    windows = {}
    for scene in state["scenes"]:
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
            # Clip in edited time before mapping to source frames. Keep the
            # original node start for media that began before the preview.
            node_start = lo
            if interval is not None:
                lo, hi = max(lo, interval[0]), min(hi, interval[1])
                if lo >= hi:
                    continue
            if n["type"] == "presenter-window":
                for k in state["editMap"]["kept"]:
                    a,b = max(lo,k["editedStartFrame"]),min(hi,k["editedEndFrame"])
                    shift = k["sourceStartFrame"]-k["editedStartFrame"]
                    if a < b:
                        ranges.append((a+shift,b+shift))
            else:
                shift = n.get("trimStartFrame",0) - node_start
                ranges.append((lo+shift,hi+shift))
    return windows


def prepare(project, state, tmp, *, delivery=False, still=None, interval=None):
    if still is not None:
        interval = (still, still + 1)
    files = components(state, root=project.path)
    render = render_spec(state)
    render["assets"] = {}
    render["fonts"]={}
    for name,path in font_assets(project,state).items():
        file="font-"+name+".ttf"
        files[file]=path.read_bytes()
        render["fonts"][name]="/"+file
    colors = {}
    windows = media_windows(state, interval)
    for key, ranges in windows.items():
        if not ranges:
            continue
        asset = state["assets"][key]
        path = (project.path / asset["path"]).resolve(strict=True)
        if path.parent not in (project.path/"source",project.path/"assets") or asset_sha(path, interactive=still is not None and not delivery) != asset["sha256"]:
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
        if asset_sha(path, interactive=still is not None and not delivery) != asset["sha256"]:
            raise ValueError("asset changed during extraction")
        render["assets"][key] = dict(frames=frames, video=True)
    return render, files, colors


def font_assets(project,state):
    from .legacy import ROOT
    used={n.get("styleOverrides",{}).get("font") for s in state["scenes"] for n in nodes(s["nodes"])}
    used.add(state.get("artDirection",{}).get("subtitleStyle",{}).get("font"))
    result={}
    if "AqinMono" in used:
        result["AqinMono"]=ROOT/"assets/fonts/NotoSansMono.ttf"
    for key in used:
        if not key or not re.fullmatch(r"font[a-f0-9]{12}",key):
            continue
        item=state["assets"].get(key,{})
        path=(project.path/item.get("path","")).resolve()
        if (item.get("fontLicense")=="OFL" and path.parent==project.path/"assets" and
                path.suffix==".ttf" and path.is_file() and asset_sha(path)==item["sha256"]):
            result[key]=path
    return result
