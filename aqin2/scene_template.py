"""Portable catalog templates. Rebind content, never load executable code from a template."""
import argparse
from pathlib import Path

from .catalog_objects import source
from .catalog_media import validate
from .designs import lookup
from .gateway import require
from .media import components
from .packages import MotionLibrary
from .performance import sound_events
from .reuse import new_motion
from .storage import Workspace, canonical, read, save, sha, verified


def contract(design):
    spec=design["player"]
    ref=design["ref"]
    units=spec["units"]
    layout=units[0]["layout"]
    keys={p["key"]:dict(type=p["type"],label=p["label"],limit=p.get("maxLength"))
          for unit in units for p in unit["params"]}
    return dict(schema="aqin-catalog-template/2.1",unitId=ref["unitId"],version=ref["version"],
                layout=layout,digest=ref["contentSha256"],renderer=sha(spec["code"].encode()),
                adapter=sha(Path(__file__).with_name("performance-component.mjs").read_bytes()),
                chain=[u["id"] for u in units],fields=keys,media=spec["mediaSlots"],
                audio=sound_events(ref["packageId"],layout,units,"s1"),
                action=spec["protectedMotionWindows"],holds=spec["elasticHoldWindows"],
                cueOptions=spec["cueOptions"],capacity=design["dependencies"]["cardinality"])


def extract(project,sid):
    doc=project.snapshot()
    scene=next(s for s in doc["scenes"] if s["sceneId"]==sid)
    node=next(n for n in scene["nodes"] if n["nodeId"]=="motion")
    module,=components(dict(scenes=[dict(nodes=[node])]),root=project.path).values()
    design,_=source(project,scene,module)
    data=contract(design)
    # Do not copy labels, paths, recordings, user code, IDs, or entity metadata.
    return dict(template=data,colors={k:node["props"][k] for k,v in data["fields"].items() if v["type"]=="color"})


def instantiate(lib,project,record,settings,uploads):
    from .studio import validate_timing
    from .precision import validate_media
    require(not project.info["headRevision"],"new-project-required")
    data=record["template"]
    design=lookup(lib,dict(unitId=data["unitId"],layout=data["layout"]))
    require(contract(design)==data,"stale-or-modified-template")
    colors=record["colors"]
    require(set(colors)=={k for k,v in data["fields"].items() if v["type"]=="color"},"wrong-palette")
    params=settings["motionParams"]
    require(set(data["fields"])-set(colors)<=set(params),"missing-copy")
    state=new_motion(project,dict(settings,layout=data["layout"],silentSample=False,
                                  motionParams={**colors,**params}),uploads,design)
    validate(state)
    validate_media(project,state)
    validate_timing(state)
    return state


def resize(lib,uid,count):
    """Pick a real authored variant. Never truncate an atomic 01–06 chain."""
    from . import brandhouse, commerce
    require(type(count) is int and count>0,"invalid-count")
    if brandhouse.family(uid):
        kind,n=brandhouse.SPECS[uid.split(":")[1]]
        require(kind in ("house","story") and count in (2,3,4),"unsupported-size")
        uid=f"{brandhouse.KEY}:{kind}-{count}"
    else:
        require(commerce.family(uid),"fixed-size-use-route-planner")
    design=lookup(lib,dict(unitId=uid,layout="portrait"))
    require(count in design["counts"],"unsupported-size")
    return design


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=("extract","build","resize"))
    p.add_argument("template",help="template path, or 07-A/B unit ID for resize")
    p.add_argument("--count",type=int)
    p.add_argument("--workspace",type=Path,required=True)
    p.add_argument("--project",required=True,help="source ID for extract, new project name for build")
    p.add_argument("--scene",default="s1")
    p.add_argument("--inputs",type=Path,help="JSON with settings and uploads, relative to this file")
    args=p.parse_args()
    ws=Workspace(args.workspace)
    if args.operation=="extract":
        save(Path(args.template),extract(ws.open(args.project),args.scene))
        return
    if not args.inputs:
        p.error("build requires --inputs")
    data=read(args.inputs)
    lib=MotionLibrary(ws)
    uploads={k:args.inputs.parent/v for k,v in data["uploads"].items()}
    settings=data["settings"]
    project=ws.create(args.project)
    if args.operation=="resize":
        from . import commerce
        design=resize(lib,args.template,args.count)
        if commerce.family(args.template):
            rows=commerce.parse(args.template.split(":")[1],settings["motionParams"]["items"])
            require(len(rows)==args.count,"items-count-mismatch")
        state=new_motion(project,dict(settings,layout="portrait"),uploads,design)
        validate(state)
    else:
        state=instantiate(lib,project,verified(Path(args.template)),settings,uploads)
    project.draft(state,base=None)
    print(project.info["projectId"],project.accept())


if __name__=="__main__":
    main()
