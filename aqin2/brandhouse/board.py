"""Export a portable, inert-by-default 07-A specimen for the 2.0 Motion library."""
from . import HOME, KEY, VERSION, TITLE, RULE, STYLE, SPECS, TRACKS, TAGS, describe, factory, timing
from ..specimen import set_values
from ..storage import canonical, sha


def recognize(lib,card,uid):
    """Recover declarative field values only. Never run a package's scripts in the host."""
    from ..storage import read
    from ..packages import parse
    cap=card["capability"]
    if (cap.get("level")!="L2" or cap.get("viewport")!=dict(width=1080,height=1920)
            or card["version"] not in (VERSION,"0.1.0-candidate") or not isinstance(uid,str) or not uid.startswith(KEY+":")):
        return None
    sids=[x["unitId"] for x in card["units"]]
    if uid not in sids or uid.split(":")[1] not in SPECS or sids not in ([uid],[KEY+":"+k for k in SPECS]):
        return None
    directory=lib.root/card["contentSha256"]
    files=read(directory/"inventory.json")["files"]
    legacy=card["version"]=="0.1.0-candidate"
    source="c5413961d8751a28660ed98470e692445f5b81ec02b7b6b7cdc14e0bb85c633c" if legacy else sha(factory().encode())
    if (files.get("scene.js")!=source or
            files.get("controller.js")!=sha((HOME.parent/"board/performance.js").read_bytes())):
        return None
    # The local library has already checked the inventory. Compare the complete
    # data payload with newly generated units, allowing only declared values.
    import re
    digest=files.get("units.js","")
    if not re.fullmatch("[a-f0-9]{64}",digest):
        return None
    blob=(directory/(digest+".blob")).read_bytes()
    if len(blob)>128000:
        return None
    try:
        data=parse(blob.removeprefix(b"window.catalog=").removesuffix(b";"))
        expected=[describe(k.split(":")[1]) for k in sids]
        for u,entry in zip(expected,data,strict=True):
            if legacy:
                u["params"]=[p for p in u["params"] if p["key"]!="lines"]
            set_values([u],{v["key"]:v["value"] for v in entry["params"]})
        if blob!=b"window.catalog="+canonical(expected)+b";":
            return None
        return "portrait",{p["key"]:p["value"] for p in expected[sids.index(uid)]["params"]}
    except (ValueError,KeyError,TypeError,RecursionError):
        return None


def export_board(lib,selection,path,layout,params=None):
    series,_,sid=selection.partition(":")
    if series!=KEY or layout!="portrait" or selection!=KEY and sid not in SPECS:
        raise ValueError("Unsupported 07-A selection")
    units=[describe(k) for k in ([sid] if sid else SPECS)]
    if params and "byUnit" in params:
        separate=params["byUnit"]
        if sid or set(params)!={"byUnit"} or not isinstance(separate,dict) or not set(separate)<=set(SPECS):
            raise ValueError("invalid unit parameters")
        for u in units:
            set_values([u],separate.get(u["id"],{}))
    elif params:
        set_values(units,params)
    files={
        "scene.js":factory().encode(),
        "controller.js":(HOME.parent/"board/performance.js").read_bytes(),
        "THREE-LICENSE.txt":(HOME/"THREE-LICENSE.txt").read_bytes(),
        "style.json":canonical(STYLE),
        "tracks.json":canonical(dict(fps=28,units="display-px",chapterEntries=TRACKS)),
        "motion.md":(HOME/"motion.md").read_bytes(),
        "units.js":b"window.catalog="+canonical(units)+b";",
        "preview.html":(HOME/"preview.html").read_bytes(),
    }
    demos=[]
    contracts=[]
    from .proof import attach, certified
    verified=certified()
    for u in units:
        key=u["id"]
        frame=timing(u)
        count=u["count"]
        sizeKey="chapters" if u["kind"]=="chapter" else "pillars"
        contracts.append(dict(unitId=KEY+":"+key,title=u["title"],entry={},exit={},audio={},
                              cardinality={sizeKey:dict(min=count,max=count)},intents=[u["kind"]],
                              minFrames=frame["minFrames"],maxFrames=frame["maxFrames"],
                              motionWindows=frame["protectedMotionWindows"]))
        if key in verified:
            attach(contracts[-1],files)
        demo="demos/"+key+".html"
        demos.append(dict(id=key,title=u["title"],src=demo,status="authored",duration=u["end"]/60))
        files[demo]=('''<!doctype html><meta charset="UTF-8"><style>body{margin:0}
          #host{width:100vw;height:100vh;position:relative;overflow:hidden}</style>
          <body><div id="host"></div><script src="../units.js"></script>
          <script>window.motionUnits=[window.catalog.find(u=>u.id==="'''+key+'''")];</script>
          <script src="../scene.js"></script><script src="../controller.js"></script>''').encode()
    first=units[0]
    files["timeline.json"]=canonical(dict(durationFrames=first["end"],fps=60,
        units=[dict(id=u["id"],steps=u["steps"],**timing(u)) for u in units]))
    meta=dict(title=TITLE if not sid else first["title"],packageId=KEY,version=VERSION,
              source="aqin2-brandhouse",purpose="style-guidance",scope="reference",tags=TAGS,
              canvas=dict(width=1080,height=1920),fps=60,durationSeconds=first["end"]/60,
              description=RULE,units=contracts,demos=demos,preview=demos[0]["src"],
              contentSlots=[dict(key=p["key"],default=p["value"]) for p in first["params"]],
              visualGuide=dict(path="preview.html",source="motion.md",layout="specimen-board-v1",demoCount=len(demos)),
              sources=[dict(id="demo",type="authored",sha256=sha(files["scene.js"]))])
    return lib.export(path,meta,files)
