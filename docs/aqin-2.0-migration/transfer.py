"""One-time, source-read-only migration. Destination must be outside the source."""
from pathlib import Path
import argparse
import shutil
import json
import sys
import tempfile
import hashlib
import os
from aqin2.catalog import Catalog, family
from aqin2.storage import Workspace, Project, read, save, sha, canonical, verified
from aqin2.reuse import new_motion
from aqin2.designs import lookup
from aqin2.packages import MotionLibrary, unpack


def checksum(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def safe_files(source):
    for f in source.rglob("*"):
        if f.is_symlink() or getattr(f,"is_junction",lambda:False)() or not f.resolve().is_relative_to(source):
            raise ValueError("external file in project")
        if f.is_file() and f.relative_to(source).parts[0] not in (".aqin","exports","cache"):
            yield f


def inventory(source):
    if source.is_file():
        return {source.name:checksum(source)}
    return {p.relative_to(source).as_posix():checksum(p) for p in sorted(safe_files(source))}


def rebuild_plan(source, dest):
    plan = read(source/"macro_plan.json")
    if plan.get("fps") != 60 or len(plan["scenes"]) != 1:
        raise ValueError("manual rebuild required for compound scenes")
    # The input is data only. An exact match is mandatory for the drawing.
    scene = plan["scenes"][0]
    layout = plan.get("layout", "landscape")
    ws = Workspace(dest)
    lib = MotionLibrary(ws)
    matches = []
    for row in Catalog(lib).search(layout=layout):
        v = row["variants"][layout]
        if v["sceneId"] != scene["sceneId"] or v["selection"] != plan["selection"]:
            continue
        src = family(row["unitId"].split(":")[0], v["selection"])["model"]["units"][v["sceneId"]]
        if src["bindings"]["sourceBlockSha256"] == scene.get("sourceBlockSha256"):
            matches.append((row,src))
    if len(matches) != 1:
        raise ValueError("unmatched motion drawing")
    row,src = matches[0]
    fields = {a["slot"]:a["key"] for a in src["model"]["params"] if "slot" in a}
    params = {fields[k]:text for k,text in scene["texts"].items()}
    if scene.get("slots") or plan.get("music") or plan.get("assets") or plan.get("transcript"):
        raise ValueError("rebind source media and speech before acceptance")
    p = ws.create("原画复核")
    design = lookup(lib,dict(unitId=row["unitId"], layout=layout))
    state = new_motion(p,dict(layout=layout, silentSample=True, motionParams=params),{},design)
    if plan["end_frame"] != state["canvas"]["durationFrames"]:
        raise ValueError("timing changed")
    p.draft(state,base=None)
    return dict(mode="review-only", revision=p.accept(), projectId=p.info["projectId"])


def migrate_design(source, dest):
    m, files, _ = unpack(source)
    if m.get("packageId") not in ("01-B","07-A","07-B"):
        raise ValueError("unrecognized design")
    layout = "portrait" if m["canvas"]["height"] > m["canvas"]["width"] else "landscape"
    lib = MotionLibrary(Workspace(dest))
    path = dest/"copy.motion.md.zip"
    key = m["packageId"]
    if m.get("source") == "aqin-1.0" and key == "01-B":
        values = {f["key"]:f["default"] for f in m["contentSlots"]}
        Catalog(lib).export_board(key,path,layout=layout,params=values)
    elif key == "07-A" and m["version"] == "0.1.0-candidate":
        units = json.loads(files["units.js"].removeprefix(b"window.catalog=").removesuffix(b";"))
        by_unit = {u["id"]:{p["key"]:p["value"] for p in u["params"]} for u in units}
        Catalog(lib).export_board(key,path,layout=layout,params=dict(byUnit=by_unit))
    else:
        shutil.copyfile(source,path)
    new, _, _ = unpack(path)
    ids = [u["unitId"] for u in m["units"]]
    if new["canvas"] != m["canvas"] or ids != [u["unitId"] for u in new["units"]]:
        raise ValueError("design identity mismatch")
    result = lib.ingest(path)
    if result["status"] != "imported" or lib.ingest(path)["status"] != "duplicate":
        raise ValueError("design could not be reimported")
    digest = result["card"]["contentSha256"]
    if not lookup(lib,dict(contentSha256=digest,unitId=ids[0])).get("player"):
        raise ValueError("manual reconstruction required")
    return dict(mode="design", content=digest, output=checksum(path))


def transfer(source, root, apply=False):
    source = source.resolve(strict=True)
    root = root.resolve()
    if root.is_relative_to(source) or source.is_relative_to(root):
        raise ValueError("overlapping roots")
    before = inventory(source)
    key = sha(canonical(before))
    target = root/key
    if target.exists():
        status = verified(target/"transfer.json")
        if status["input"] != key or inventory(target/"result") != status["files"]:
            raise ValueError("destination conflict")
        return status
    if source.is_file():
        unpack(source)
        kind = "design"
    elif "project.json" in before:
        p = Project(source)
        for rid in p.info["revisions"]:
            p.snapshot(rid)
        kind = "native"
    elif "macro_plan.json" in before and not any(p.endswith((".js",".html",".mjs")) for p in before):
        kind = "plan"
    else:
        raise ValueError("manual review required for unknown or hand-edited source")
    if not apply:
        return dict(input=key, mode=kind, ready=False)
    root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as stage:
        tmp = Path(stage)/"candidate"
        result = tmp/"result"
        result.mkdir(parents=True)
        if kind == "native":
            for name in before:
                file = result/name
                file.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(source/name,file)
            for name in ("assets","source","scenes","audio","timeline","drafts","exports"):
                (result/name).mkdir(exist_ok=True)
            clone = Project(result)
            mapping = {}
            for rid in clone.info["revisions"]:
                if clone.snapshot(rid) != p.snapshot(rid):
                    raise ValueError("revision mismatch")
                mapping[rid] = rid
            for draft in clone.info["activeDrafts"]:
                clone.load_draft(draft)
            data = dict(mode=kind,revisions=mapping)
        elif kind == "plan":
            data = rebuild_plan(source,result)
        else:
            data = migrate_design(source,result)
        if inventory(source) != before:
            raise ValueError("source changed")
        save(tmp/"transfer.json",dict(**data,input=key,files=inventory(result)))
        os.rename(tmp,target)
        return verified(target/"transfer.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("root",type=Path)
    parser.add_argument("--apply",action="store_true")
    args = parser.parse_args()
    print(json.dumps(transfer(args.source,args.root,args.apply),ensure_ascii=False))
