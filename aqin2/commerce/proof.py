"""Offline L3 proofs tied to exact source, tested IR and native engine bytes."""
from pathlib import Path
from . import HOME,KEY,VERSION,SPECS,STYLE,describe,timing,validate,factory,contract
from ..storage import canonical,sha,save,verified

RECORD=HOME/"verified.json"


def sample(sid,case):
    from ..reuse import compile_node
    u=describe(sid)
    n=u["minItems" if case==0 else "maxItems"]
    rows=[(f"松林{i+1}|晨光{i+1}" if case==0 else f"海岸{i+1}|暮色{i+1}") for i in range(n)]
    values=dict(heading=["自然观察","城市夜航"][case],items="、".join(rows),accent=["#F4512B","#AE2140"][case])
    module,node=compile_node(dict(code=factory(),units=[u]),values)
    windows=timing(u)
    scene=dict(sceneId="proof",startFrame=0,endFrame=u["frameCount"],nodes=[node],
               protectedMotionWindows=windows["protectedMotionWindows"],elasticHoldWindows=windows["elasticHoldWindows"])
    doc=dict(revisionId="proof",canvas=dict(width=1080,height=1920,fps=60,durationFrames=u["frameCount"]),scenes=[scene])
    return doc,{"scenes/"+node["component"]:module}


def fingerprint():
    files=[HOME/"component.mjs",HOME/"player.js",HOME/"__init__.py",Path(__file__),
           *(HOME.parent/name for name in ("reuse.py","runtime.mjs","audit.mjs","time.mjs"))]
    return sha(canonical([VERSION,STYLE,[sha(path.read_bytes()) for path in files],
                          [contract(s) for s in SPECS]]))


def labels(doc):
    p=doc["scenes"][0]["nodes"][0]["props"]
    return {p["heading"],*(x for pair in p["items"].split("、") for x in pair.split("|"))}


def check(sid,case,doc,report):
    expected=labels(doc)
    n=SPECS[sid][2+case]
    if (not report["ok"] or not report["animated"] or not report["comparisons"]
            or report["geometryFrames"]!=doc["canvas"]["durationFrames"]
            or set(report["canvasLabels"])!=expected or report["visibleItems"]!=n):
        raise ValueError((sid,case,report["issues"][:2],report["animated"],report["visibleItems"],
                          expected ^ set(report["canvasLabels"])))
    return dict(scene=sha(canonical(doc)),frames=report["geometryFrames"],items=n,labels=sorted(expected),
                comparisons=len(report["comparisons"]),animated=True)


def certified():
    try:
        record=verified(RECORD)
        if record["engine"]!=fingerprint():
            return {}
        out={}
        for sid in SPECS:
            a,b=record["runs"][sid]
            if not (a["items"]!=b["items"] and not set(a["labels"])&set(b["labels"])):
                continue
            for case,r in enumerate([a,b]):
                doc,_=sample(sid,case)
                if (sha(canonical(doc))!=r["scene"] or labels(doc)!=set(r["labels"]) or
                        r["items"]!=SPECS[sid][2+case] or r["frames"]!=SPECS[sid][4] or
                        r["comparisons"]<1 or not r["animated"]):
                    break
            else:
                out[sid]=dict(level="L3",verifiedCounts=[a["items"],b["items"]],
                    editable=["heading","items","accent","blue","motionBindings"],
                    proof=sha(canonical([record["engine"],a,b])))
        return out
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return {}


def attach(unit,files):
    sid=unit["unitId"].split(":")[1]
    for case,field in enumerate(["sceneIR","validationSample"]):
        doc,modules=sample(sid,case)
        unit[field]=f"scenes/{sid}-{case}.json"
        files[unit[field]]=canonical(doc)
        files.update(modules)


def recheck(unit,files):
    from .board import checked_units
    sid=unit["unitId"].removeprefix(KEY+":")
    if sid not in SPECS:
        raise ValueError("unknown series")
    expected={}
    ref=contract(sid)
    attach(ref,expected)
    if canonical(unit)!=canonical(ref) or any(files[k]!=v for k,v in expected.items()):
        raise ValueError("07-B proof differs from certified scene")
    if sid not in checked_units(files):
        raise ValueError("missing reviewed player")
    return certified()[sid]


def verify():
    from ..packages import run_audit
    import subprocess
    result=dict(engine=fingerprint(),runs={})
    for sid in SPECS:
        jobs,files=[],{}
        for case in (0,1):
            doc,modules=sample(sid,case)
            jobs.append(dict(project=doc))
            files.update({k.split("/")[-1]:v for k,v in modules.items()})
        try:
            reports=run_audit(jobs,files)
        except subprocess.CalledProcessError as e:
            print(e.stderr[-1000:],flush=True)
            raise
        result["runs"][sid]=[check(sid,i,jobs[i]["project"],reports[i]) for i in (0,1)]
        print(sid,[(x["items"],x["frames"]) for x in result["runs"][sid]],"PASS",flush=True)
    if result["engine"]!=fingerprint():
        raise ValueError("changed player during audit")
    save(RECORD,result,replace=True)
    if set(certified())!=set(SPECS):
        raise ValueError("incomplete recheck")


if __name__=="__main__":
    verify()
