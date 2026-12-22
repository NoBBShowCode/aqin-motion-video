"""Library cards, inert package preview frames and the reviewed native dispatch adapter."""
from pathlib import Path
import re
from uuid import uuid4

from .catalog import Catalog
from .gateway import require
from .core import ROOT
from .packages import run_audit, valid_path
from .search import search
from .reuse import player
from .storage import canonical, read, sha
from .studio import dispatch, index


def matching_guide(lib,card,uid):
    """Recognize our own exports by code identity. Imported JS never runs in the app."""
    from .specimen import BOARD, SERIES, source_for, compile_demo
    key=card["packageId"]
    cap=card["capability"]
    from . import brandhouse,commerce
    if key==commerce.KEY and card.get("source")=="aqin2-commerce":
        from .commerce.board import recognize
        return recognize(lib,card,uid)
    if key==brandhouse.KEY and card.get("source")=="aqin2-brandhouse":
        from .brandhouse.board import recognize
        return recognize(lib,card,uid)
    if (card.get("source")!="aqin-components/2" or key not in SERIES or cap["level"]!="L2"
            or not uid or not uid.startswith(key+":")):
        return None
    size=cap["viewport"]
    layout="portrait" if size["height"]>size["width"] else "landscape"
    bridge=Catalog(lib)
    if not bridge.index.exists():
        return None
    units=[u["unitId"] for u in card["units"]]
    manifest,styles=bridge.package(key)
    if (layout not in styles or uid not in units or uid not in [u["unitId"] for u in manifest["units"]]
            or units not in ([uid],[u["unitId"] for u in manifest["units"]])):
        return None
    source=source_for(bridge,uid if len(units)==1 else key,layout)
    code,examples=compile_demo(source[0],source[3],layout)
    inventory=read(lib.root/card["contentSha256"]/"inventory.json")["files"]
    if (inventory.get("demos/scene.js")!=sha(code.encode())
            or inventory.get("demos/bridge.js")!=sha((BOARD/"performance.js").read_bytes())):
        return None
    from .specimen import set_values
    values=cap["previewProps"]
    try:
        set_values(examples,values)
    except ValueError:
        return None
    return layout,values


# Replace the capacity keys in the human-readable description only. The contract keeps its IDs.
_CAPACITY_LABELS = dict(
    creators="创作者", feedback="反馈", categories="类别", points="要点", opposition="对立项",
    observations="观察项", steps="步骤", artifacts="成果", evidence="证据", invitationSteps="邀请步骤",
    groups="分组", recordings="录屏", competitors="竞品", wallUniqueWorks="作品墙独立作品",
    keywords="关键词", calendar="日历", stages="阶段", inputAlternatives="备选输入", review="审阅项",
    deliverables="交付物", interruptions="干扰项", outputs="输出", capabilities="能力项", executors="执行者",
    inputs="输入", audience="受众", comparison="对比项", parts="组成部分", items="条目", statusPanels="状态面板",
    features="功能", drafts="草稿", receivers="接收方", illustrations="插图", versions="版本",
    planSteps="计划步骤", accountMetrics="账号指标", cards="卡片", checks="检查项")


def _field_frames(unit, variant=None):
    """Only seek on input where the template supplies a matching cue or a known still."""
    if variant is None:
        targets = {}
        for step in unit["steps"]:
            target = min(step["end"]-1, step["start"]+124)
            if step["kind"] == "chapter":
                for line in range(2):
                    targets[f'q{step["number"]}{line}'] = target
            elif step["kind"] == "house":
                targets.update(dict.fromkeys(("brand","headline","subhead","position","pillars","category"), target))
            elif step["kind"] == "return":
                targets["foundation"] = target
        return targets
    from .specimen import CLAIM, GUIDES, SPLIT
    if unit["id"] in (CLAIM, SPLIT):
        guide = GUIDES[unit["id"]]
        return dict.fromkeys(guide["slots"], round(guide["stills"][0]*60))
    cues = {c["id"]: round((c["at"]-unit["source"]["start"])*60) for c in variant.get("cues", [])}
    targets = {}
    for p in unit["params"]:
        cue = cues.get(p.get("inputPath", "").split(".")[0])
        if cue is not None and 0 <= cue < unit["frameCount"]:
            # Show the settled text before the next cue.
            end = min([f for f in cues.values() if f > cue]+[unit["frameCount"]])
            targets[p["key"]] = cue+min(50, (end-cue)//2)
    return targets


def template_sheet(lib, key):
    """A whole style for browsing. Creation always reopens one validated reuse contract."""
    from . import brandhouse,commerce
    from .gallery import add_covers
    from .specimen import BOARD, SERIES, TYPE, compile_demo, describe, source_for
    package, layout = key["packageId"], key["layout"]
    if package == commerce.KEY:
        require(layout=="portrait","invalid-layout")
        units=[commerce.describe(sid) for sid in commerce.SPECS]
        cursor=0
        parts=[]
        for u in units:
            u.update(start=cursor,end=cursor+u["frameCount"])
            cursor=u["end"]
            parts.append(dict(title=u["title"],rule=commerce.RULE,focus=u["focus"],
                              fieldFrames={p["key"]:u["focus"] for p in u["params"]}))
        code=commerce.factory()
        style=commerce.STYLE
        intro=commerce.RULE
        typography="短标题配分项标注。名称与附注各可填 1–16 字。"
        layouts=["portrait"]
    elif package == brandhouse.KEY:
        require(layout == "portrait", "invalid-layout")
        units = [brandhouse.describe(sid) for sid in brandhouse.SPECS]
        cursor = 0
        parts = []
        for u in units:
            u.update(start=cursor, end=cursor+u["frameCount"])
            cursor = u["end"]
            parts.append(dict(title=u["title"],rule=brandhouse.RULE,focus=124,fieldFrames=_field_frames(u)))
        code = brandhouse.factory()
        style = brandhouse.STYLE
        intro = brandhouse.RULE
        typography = "立体标题与短问句分层展示，支柱标签和屋顶标题保持简短。"
        layouts = ["portrait"]
    else:
        entry, manifest, _, variants, style = source_for(Catalog(lib), package, layout)
        code, units = compile_demo(entry, variants, layout)
        intro, typography = SERIES[package][1], TYPE[package]
        layouts = list(manifest["units"][0]["variants"])
        parts = []
        for u, v in zip(units, variants, strict=True):
            guide = describe(package, v, u)
            rule = re.sub(r"[a-zA-Z]+(?= \d)", lambda m: _CAPACITY_LABELS.get(m[0],m[0]), guide["rule"])
            parts.append(dict(title=guide["title"],rule=rule,focus=round(guide["focus"]*60),
                              fieldFrames=_field_frames(u, v),
                              entry=v["entry"],exit=v["exit"],tail=v["minFollowingFrames"]))
    for u, part in zip(units, parts, strict=True):
        part.update(source="builtin",packageId=package,layout=layout,unitId=package+":"+u["id"])
    add_covers(lib, parts)
    for part in parts:
        images = part.pop("covers",[])
        if images:
            part["thumb"] = images[0 if package==brandhouse.KEY else len(images)//2]
    spec = dict(units=units, code=code, controller=(BOARD/"performance.js").read_text(encoding="utf8"),
                duration=units[-1]["end"], focus=parts[0]["focus"], seriesView=True, seriesSize=len(units))
    return dict(player=spec, parts=parts, style=style, notes=intro, typography=typography, layouts=layouts)


def lookup(lib,key):
    if key.get("sheet") is True:
        return template_sheet(lib,key)
    if key.get("contentSha256"):
        digest=key["contentSha256"]
        card=lib.get(digest)
        uid=key.get("unitId")
        cap=card["capability"]
        match=matching_guide(lib,card,uid)
        if match:
            layout,values=match
            result=lookup(lib,dict(unitId=uid,layout=layout,seriesView=key.get("seriesView")))
            available={p["key"] for u in result["player"]["units"] for p in u["params"]}
            result["defaults"]={k:v for k,v in values.items() if k in available}
            result["ref"]["importSha256"]=digest
            return result
        proof=cap["units"].get(uid,{})
        style=card["style"] if isinstance(card["style"],dict) else {}
        unit=next((u for u in card["units"] if u["unitId"]==uid),{})
        level=proof.get("level",cap["level"])
        counts=proof.get("verifiedCounts",[])
        native=uid=="native-dispatch" and level=="L3" and card.get("source")=="aqin2-dispatch-v1"
        landing=style.get("landingFrame",42)
        return dict(style=style,native=native,counts=counts,
                    landing=landing if native and type(landing) is int and 1<=landing<=42 else 42,
                    notes=card["notes"].removeprefix("<readonly-data>").removesuffix("</readonly-data>"),
                    props=cap.get("previewProps",{}),duration=cap.get("durationFrames",60),
                    preview=bool(cap.get("preview")),editable=proof.get("editable",[]),
                    dependencies=unit,ref=dict(packageId=card["packageId"],unitId=uid,title=card["title"],
                       version=card["version"],contentSha256=digest,capabilityLevel=level,source=card["source"]))
    from . import brandhouse,commerce
    if commerce.family(key.get("unitId")):
        return commerce.lookup(key["unitId"],key.get("layout","portrait"))
    if brandhouse.family(key.get("unitId")):
        return brandhouse.lookup(key["unitId"],key.get("layout","portrait"))
    b=Catalog(lib)
    manifest,styles,u=b.unit(key["unitId"])
    layout=key.get("layout","portrait")
    v=u["variants"][layout]
    from .performance import reserve_tail
    from .certification import approved
    capability = "L3" if approved(lib.root, key["unitId"], layout, v) else v["level"]
    spec=reserve_tail(player(b,key["unitId"],layout), manifest["packageId"], layout)
    if key.get("seriesView") is True:
        from .specimen import compile_demo, source_for
        source=source_for(b,manifest["packageId"],layout)
        code,units=compile_demo(source[0],source[3],layout)
        focus=next(t for t in units if t["id"]==u["sceneId"])
        spec.update(code=code,units=units,seriesView=True,tail=0,
                    titles=[v["title"] for v in source[3]],focus=focus["start"]+round(focus["frameCount"]*.38))
    spec["seriesSize"]=len(manifest["units"])
    return dict(style=styles[layout],native=False,counts=[],preview=True,player=spec,props={},notes=v["role"],
                dependencies={k:v[k] for k in ("entry","exit","audio","motionWindows","cardinality","requiredPhases")},
                editable=v["fields"],ref=dict(packageId=manifest["packageId"],unitId=u["unitId"],
                    title=v["title"],version=v["selection"],contentSha256=sha(canonical(manifest)),
                    capabilityLevel=capability,source="builtin"))


def demo_packet(lib,key,frame,props):
    digest=key["contentSha256"]
    card=lib.get(digest)
    cap=card["capability"]
    require(cap.get("preview") and set(props)<=set(cap["testedProps"]),"preview-not-authorized")
    directory=lib.root/digest
    files={}
    for name,h in read(directory/"inventory.json")["files"].items():
        valid_path(name)
        require(re.fullmatch("[a-f0-9]{64}",h),"invalid-blob")
        data=(directory/(h+".blob")).read_bytes()
        require(sha(data)==h,"blob-mismatch")
        files[name]=data
    length=cap.get("durationFrames",60)
    project=dict(revisionId="demo",canvas=dict(**cap["viewport"],fps=60,durationFrames=length),
                 scenes=[dict(sceneId="demo",startFrame=0,endFrame=length)])
    return run_audit([dict(project=project,demo=cap["preview"],stillFrame=frame,
                           props={**cap.get("previewProps",{}),**props})],files)[0]


def builtin_video(package):
    require(re.fullmatch(r"\d\d-[A-Z]",package),"invalid-package")
    return ROOT/"assets/demos"/(package+".mp4")


def catalog(lib,query):
    options=dict(query)
    templates=options.pop("templates",False)
    rows=search(lib,**options)["results"]
    # Include imports without a verified orientation in either view; never execute archived markup here.
    for row in rows:
        if row["source"]=="builtin":
            row.pop("dependencies",None)
    from .gallery import add_covers
    if not templates:
        add_covers(lib,rows)
        return rows
    from . import brandhouse,commerce
    bridge=Catalog(lib)
    groups={}
    for r in rows:
        if r["source"]!="builtin":
            continue
        k=r["packageId"]
        if k not in groups:
            if k==commerce.KEY:
                size,layouts=len(commerce.SPECS),["portrait"]
            elif k==brandhouse.KEY:
                size,layouts=len(brandhouse.SPECS),["portrait"]
            else:
                m,s=bridge.package(k)
                size,layouts=len(m["units"]),list(s)
            groups[k]=dict(packageId=k,title=r["series"],layout=r["layout"],layouts=layouts,
                           size=size,matches=[],source="builtin")
        groups[k]["matches"].append({f:r[f] for f in ("unitId","title","level","mode","reasons")})
    # Portrait-only styles have no wide film poster. Use their own reference frames.
    for k,group in groups.items():
        if len(group["layouts"])==1:
            if k==brandhouse.KEY:
                samples=[dict(group,unitId=k+":story-4")]
            else:
                samples=[dict(group,unitId=r["unitId"]) for r in group["matches"][:3]]
            add_covers(lib,samples)
            group["covers"]=([r["covers"][len(r["covers"])//2] for r in samples if r.get("covers")]
                             if len(samples)>1 else samples[0].get("covers",[]))
    return [groups[k] for k in sorted(groups)]+[r for r in rows if r["source"]=="import"]


DEMO = """<!doctype html><meta charset=utf-8><style>body{background:#eef2ff;display:grid;gap:16px;
padding:48px 22px;font:700 26px sans-serif}div{border-radius:18px;padding:24px;background:white}</style>
<script>let count=2;window.setProps=p=>count=Math.max(2,Math.min(4,Number(p.count)||2));
window.renderAt=f=>{document.body.replaceChildren();for(let i=0;i<count;i++){
let n=document.createElement('div');n.textContent='0'+(i+1);
n.style.color='COLOR';n.style.transform='translateY('+((1-Math.min(1,f/LANDING))*(130-i*96))+'px)';
document.body.append(n)}}</script>"""


def extract_design(lib,p,state,sid):
    scene=next(s for s in state["scenes"] if s["sceneId"]==sid)
    group=index(scene).get("lanes",{})
    cards=group.get("children",[])
    require(2<=len(cards)<=4 and all(n["type"]=="card" for n in cards),"仅支持已验证的分流卡片组")
    # Reconstruct only allowlisted numeric timing and a colour. No user text, code, filenames or hashes.
    landing=max(1,min(42,cards[0]["tracks"]["y"][-1]["frame"]))
    color=cards[0]["color"]
    require(re.fullmatch("#[0-9a-fA-F]{6}",color),"invalid-color")
    files={"motion.md":"任务堆积后，卡片分流到独立工作线。仅借用动势与颜色，请绑定本期内容。".encode(),
           "style.json":canonical(dict(colors=[color],landingFrame=landing)),
           "preview.html":DEMO.replace("COLOR",color).replace("LANDING",str(landing)).encode()}
    proofs=dispatch([dict(labels=labels,accent=color,duration=60) for labels in (["甲","乙"],["丙","丁","戊"])])
    for name,s in zip(("scene","sample"),proofs):
        s["nodes"]=[n for n in s["nodes"] if n["nodeId"] in ("lanes","spine","signal")]
        for n in index(s)["lanes"]["children"]:
            for track in n["tracks"].values():
                track[-1]["frame"]=landing
        files["scenes/"+name+".json"]=canonical(dict(revisionId=name,canvas=dict(width=360,height=640,
                                                  fps=60,durationFrames=60),scenes=[s]))
    for i,a in enumerate(state["assets"].values()):
        files["assets/input-"+str(i)+Path(a["path"]).suffix]=(p.path/a["path"]).read_bytes()
    unit=dict(unitId="native-dispatch",title="任务分流",intents=["concept-decomposition","分工"],
              sceneIR="scenes/scene.json",validationSample="scenes/sample.json",
              cardinality={"lanes":{"min":2,"max":3}},minFrames=48,maxFrames=36000,
              entry=dict(state="pile"),exit=dict(state="lanes"),audio=dict(tailPolicy="preserve"))
    manifest=dict(packageId="dispatch-"+uuid4().hex,title="分流动势 · "+str(len(cards))+" 路",
                  version="1.0",source="aqin2-dispatch-v1",units=[unit],tags=["分工","分流"],
                  previewProps=dict(count=2),canvas=dict(width=360,height=640))
    path=p.path/"exports"/(manifest["packageId"]+".motion")
    removed=lib.export(path,manifest,files)
    return dict(filename=path.name,replacements=removed,source=manifest["source"])
