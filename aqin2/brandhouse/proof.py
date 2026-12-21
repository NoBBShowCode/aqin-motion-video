"""Independent, content-addressed 07-A replays. Only local authored code is eligible."""
from . import HOME, KEY, VERSION, SPECS, describe, factory, timing
from ..storage import sha, canonical, verified

RECORD = HOME / "verified.json"


def pair(sid):
    kind, n = SPECS[sid]
    other = sid+"-single" if kind=="chapter" else f"{kind}-{2 if n==4 else n+1}"
    return sid, other


def sample(name):
    from ..reuse import compile_node
    sid = name.removesuffix("-single")
    u = describe(sid)
    kind, n = SPECS[sid]
    single = name!=sid
    # No user assets or source text. Each amount has a distinct vocabulary.
    vocab = {2:["自然笔记","植物","观察","叶与花","种类","两阶段","土壤"],
             3:["出行指南","旅途","准备","轻装出发","路线","三件事","预算"],
             4:["创作手册","影像","制作","从脚本到剪辑","主题","四个步骤","素材"]}[max(2,n)]
    fields = dict(zip(["brand","headline","subhead","category","position","pillars","foundation"],vocab))
    if kind=="chapter":
        fields["lines"]="1" if single else "2"
    for i in range(1,5):
        fields[f"q{i}0"]="视角"+str(i) if single else vocab[0]+str(i)
        fields[f"q{i}1"]="未显示" if single else vocab[3]+str(i)
    edits = {p["key"]:fields[p["key"]] for p in u["params"] if p["type"]=="text"}
    code, node = compile_node(dict(units=[u],code=factory()),edits)
    t = timing(u)
    scene = dict(sceneId="proof",startFrame=0,endFrame=u["end"],nodes=[node],
                 protectedMotionWindows=t["protectedMotionWindows"],elasticHoldWindows=t["elasticHoldWindows"])
    doc = dict(revisionId="proof",canvas=dict(width=1080,height=1920,fps=60,durationFrames=u["end"]),scenes=[scene])
    return doc, {"scenes/"+node["component"]:code}


def validate(name, project, result):
    node = project["scenes"][0]["nodes"][0]
    sid = name.removesuffix("-single")
    kind,n = SPECS[sid]
    expected = {v for k,v in node["props"].items() if k not in ("accent","blue","stone","lines") and v!="未显示"}
    parts = [s["number"] for s in describe(sid)["steps"] if s["kind"]=="chapter"]
    expected.update(f"Part.0{i}" for i in parts)
    if (not result["ok"] or not result["comparisons"] or
            result["geometryFrames"]!=project["canvas"]["durationFrames"] or
            result["visiblePillars"]!=(0 if kind=="chapter" else n) or
            set(result["canvasLabels"])!=expected):
        raise ValueError((name,result["issues"][:2],result["visiblePillars"],expected ^ set(result["canvasLabels"])))
    return dict(scene=sha(canonical(project)),frames=result["geometryFrames"],labels=sorted(expected),
                pillars=result["visiblePillars"],comparisons=len(result["comparisons"]),
                count=(int(node["props"]["lines"]) if kind=="chapter" else n))


def fingerprint():
    files = [HOME/"component.mjs", HOME.parent/"runtime.mjs", HOME.parent/"audit.mjs",
             HOME.parent/"time.mjs", HOME.parent/"reuse.py"]
    return sha(canonical([VERSION,sha(factory().encode()),[sha(f.read_bytes()) for f in files],
                          [(describe(k),timing(describe(k))) for k in SPECS]]))


def certified():
    try:
        r = verified(RECORD)
        if r["engine"]!=fingerprint():
            return {}
        output = {}
        for sid in SPECS:
            old,new = [r["runs"][k] for k in pair(sid)]
            if not (all(x["comparisons"]>0 and x["frames"]>0 for x in [old,new])
                    and old["count"]!=new["count"] and old["scene"]!=new["scene"]):
                continue
            left,right = [set(t for t in x["labels"] if not t.startswith("Part.")) for x in (old,new)]
            if not left or not right or any(a in b or b in a for a in left for b in right):
                continue
            output[sid] = dict(level="L3",editable=["component.props","component.position","component.tracks"],
                               verifiedCounts=[old["count"],new["count"]],proof=sha(canonical([r["engine"],old,new])))
        return output
    except (OSError,KeyError,ValueError,TypeError,AttributeError):
        return {}


def attach(unit,files):
    sid = unit["unitId"].split(":")[1]
    for field,key in zip(("sceneIR","validationSample"),pair(sid)):
        scene,modules = sample(key)
        path = "scenes/"+key+".json"
        unit[field] = path
        files[path] = canonical(scene)
        files.update(modules)


def recheck(unit,files):
    # Arbitrary archives cannot supply a self-attested proof or change a byte of the tested IR.
    sid = unit["unitId"].removeprefix(KEY+":")
    if unit["unitId"]!=KEY+":"+sid or sid not in SPECS:
        raise ValueError("unknown series")
    expected = {}
    u = describe(sid)
    size = "chapters" if u["kind"]=="chapter" else "pillars"
    t = timing(u)
    contract = dict(unitId=unit["unitId"],title=u["title"],entry={},exit={},audio={},
                    cardinality={size:dict(min=u["count"],max=u["count"])},intents=[u["kind"]],
                    minFrames=t["minFrames"],maxFrames=t["maxFrames"],motionWindows=t["protectedMotionWindows"])
    attach(contract,expected)
    if (any(unit.get(k)!=v for k,v in contract.items()) or files["scene.js"]!=factory().encode()
            or any(files[k]!=v for k,v in expected.items())):
        raise ValueError("unverified proof content")
    runs = verified(RECORD)["runs"]
    for key in pair(sid):
        if runs[key]["scene"]!=sha(expected["scenes/"+key+".json"]):
            raise ValueError("stale recheck")
    return certified()[sid]


def verify():
    from ..packages import run_audit
    from ..storage import save
    import subprocess
    result = dict(engine=fingerprint(),runs={})
    for name in dict.fromkeys(k for sid in SPECS for k in pair(sid)):
        doc,mods = sample(name)
        try:
            report, = run_audit([dict(project=doc)],{k.split("/")[-1]:v for k,v in mods.items()})
        except subprocess.CalledProcessError as exc:
            print(exc.stderr[-850:],flush=True)
            raise
        result["runs"][name] = validate(name,doc,report)
        print(name,report["geometryFrames"],"PASS",flush=True)
    if result["engine"]!=fingerprint():
        raise ValueError("changed engine during replay")
    save(RECORD,result,replace=True)
    if set(certified())!=set(SPECS):
        raise ValueError("incomplete proof")


if __name__=="__main__":
    verify()
