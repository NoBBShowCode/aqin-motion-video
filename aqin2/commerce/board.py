"""Export declarations and proof samples. Imports can never replace trusted executable code."""
from . import HOME,KEY,SPECS,TITLE,VERSION,STYLE,RULE,TAGS,describe,contract,timing,factory,validate
from .proof import attach,certified
from ..storage import canonical,read,sha
from ..specimen import set_values


def checked_units(files):
    from ..packages import parse
    if (files["scene.js"]!=factory().encode() or files["controller.js"]!=(HOME.parent/"board/performance.js").read_bytes()
            or files["style.json"]!=canonical(STYLE)):
        raise ValueError("unreviewed 07-B player")
    source=files["units.js"]
    if len(source)>120000:
        raise ValueError("invalid catalog")
    entries=parse(source.removeprefix(b"window.catalog=").removesuffix(b";"))
    ids=[u["id"] for u in entries]
    if not ((len(ids)==1 and ids[0] in SPECS) or ids==list(SPECS)):
        raise ValueError("invalid unit order")
    result={}
    for sid,item in zip(ids,entries):
        expected=describe(sid)
        set_values([expected],{p["key"]:p["value"] for p in item["params"]})
        validate(expected)
        result[sid]=expected
    if source!=b"window.catalog="+canonical(list(result.values()))+b";":
        raise ValueError("invalid unit metadata")
    return result


def recognize(lib,card,uid):
    if (card.get("version")!=VERSION or card["capability"].get("level")!="L2"
            or not isinstance(uid,str) or not uid.startswith(KEY+":")):
        return None
    root=lib.root/card["contentSha256"]
    try:
        inventory=read(root/"inventory.json")["files"]
        names=("units.js","scene.js","controller.js","style.json")
        import re
        if any(not re.fullmatch("[a-f0-9]{64}",inventory[k]) for k in names):
            return None
        units=checked_units({k:(root/(inventory[k]+".blob")).read_bytes() for k in names})
        sid=uid.split(":")[1]
        if [u["unitId"] for u in card["units"]]!=[KEY+":"+k for k in units]:
            return None
        if uid not in card["capability"].get("units",{}):
            return None
        return "portrait",{p["key"]:p["value"] for p in units[sid]["params"]}
    except (ValueError,KeyError,TypeError,IndexError,RecursionError,OSError):
        return None


def export_board(lib,selection,path,layout,params=None):
    key,sep,sid=selection.partition(":")
    if layout!="portrait" or key!=KEY or sep and sid not in SPECS:
        raise ValueError("unsupported 07-B selection")
    units=[describe(s) for s in ([sid] if sid else SPECS)]
    if params and "byUnit" in params:
        edits=params["byUnit"]
        if sid or set(params)!={"byUnit"} or not isinstance(edits,dict) or not set(edits)<=set(SPECS):
            raise ValueError("invalid per-unit parameters")
    else:
        if params and not sid:
            raise ValueError("use byUnit for 07-B series")
        edits={sid:params or {}}
    for u in units:
        set_values([u],edits.get(u["id"],{}))
        validate(u)
    files={"scene.js":factory().encode(),"controller.js":(HOME.parent/"board/performance.js").read_bytes(),
           "style.json":canonical(STYLE),"motion.md":(HOME/"motion.md").read_bytes(),
           "preview.html":(HOME/"preview.html").read_bytes(),
           "units.js":b"window.catalog="+canonical(units)+b";"}
    verified=certified()
    demos=[]
    contracts=[]
    for u in units:
        name=u["id"]
        demo="demos/"+name+".html"
        files[demo]=('''<!doctype html><meta charset="UTF-8"><style>body{margin:0}
          #host{width:100vw;height:100vh;position:relative;overflow:hidden}</style>
          <body><div id="host"></div><script src="../units.js"></script>
          <script>window.motionUnits=[window.catalog.find(u=>u.id==="'''+name+'''")];</script>
          <script src="../scene.js"></script><script src="../controller.js"></script>''').encode()
        demos.append(dict(id=name,title=u["title"],src=demo,status="authored",duration=u["end"]/60))
        c=contract(name)
        if name in verified:
            attach(c,files)
        contracts.append(c)
    first=units[0]
    windows=[dict(id=u["id"],**timing(u)) for u in units]
    files["timeline.json"]=canonical(dict(fps=60,durationFrames=first["end"],units=windows))
    files["tracks.json"]=canonical(dict(fps=60,units=windows))
    files["slots.json"]=canonical([dict(id=u["id"],params=u["params"]) for u in units])
    meta=dict(title=first["title"] if sid else TITLE,packageId=KEY,version=VERSION,
              source="aqin2-commerce",purpose="style-guidance",scope="reference",tags=TAGS,
              canvas=dict(width=1080,height=1920),fps=60,durationSeconds=first["end"]/60,
              description=RULE,units=contracts,demos=demos,preview=demos[0]["src"],
              contentSlots=[dict(key=p["key"],default=p["value"]) for p in first["params"]],
              visualGuide=dict(path="preview.html",source="motion.md",layout="specimen-board-v1",demoCount=len(demos)),
              sources=[dict(id="demo",type="authored",sha256=sha(files["scene.js"]))])
    return lib.export(path,meta,files)
