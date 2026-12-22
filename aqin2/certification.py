"""Record two independently delivered and owner-reviewed examples per layout."""
import argparse
import json
from pathlib import Path
from functools import lru_cache

from .core.verify_delivery import verify_delivery
from .gateway import require
from .storage import Project, Workspace, canonical, read, save, sha, verified

HOME = Path(__file__).resolve().parent
RELEVANT = ("catalog.py", "catalog_media.py", "captions.py", "reuse.py", "performance.py",
            "performance-component.mjs", "board/player.js", "media.py", "runtime.mjs", "time.mjs",
            "audit.mjs", "delivery.py", "audio.py", "precision.py", "certification.py", "encode.mjs")


@lru_cache(maxsize=128)
def file_hash(path, size, modified):
    return sha(path.read_bytes())


def engine(variant):
    def identity(p):
        st = p.stat()
        return file_hash(p, st.st_size, st.st_mtime_ns)
    return sha(canonical([variant, [identity(HOME/name) for name in RELEVANT],
                          identity(HOME/"motions/index.json"),identity(HOME/"motions/events.json")]))


def record_path(root, uid, layout):
    return root/"approvals"/(sha(canonical([uid,layout]))+".json")


def validate_pair(examples):
    require(len(examples)==2, "need-two-examples")
    for field in ("revision","narration","text","labels","output"):
        require(examples[0][field]!=examples[1][field], "same-"+field)
    if examples[0]["visual"] or examples[1]["visual"]:
        require(examples[0]["visual"]!=examples[1]["visual"], "same-visuals")
    for ex in examples:
        require(ex["frames"]>0 and ex["replay"]>0 and ex["reviewed"], "missing-review")


def approved(root, uid, layout, variant):
    path = record_path(root, uid, layout)
    if not path.is_file():
        return False
    try:
        r = verified(path)
        validate_pair(r["examples"])
        return (r["unitId"]==uid and r["layout"]==layout and r["engine"]==engine(variant)
                and r["schema"]=="aqin-reviewed-motion/2.1")
    except (ValueError, OSError, KeyError, TypeError, RuntimeError):
        return False


def inspect(lib, uid, layout, directory, review):
    from .catalog_media import validate
    from .designs import lookup
    from .audio import pcm
    from .core import digest
    from .studio import validate_timing
    directory = directory.resolve(strict=True)
    p = Project(directory.parent.parent)
    require(directory.parent==p.path/"exports" and p.path in lib.projects(), "not-a-workspace-export")
    r = read(directory/"delivery-receipt.json")
    if r.get("playback",{}).get("sha256"):
        require(digest(directory/"playback.mp4")["sha256"]==r["playback"]["sha256"], "playback-changed")
    state = p.snapshot(r["revisionId"])
    require(state==read(directory/"snapshot.json") and r["projectId"]==state["projectId"] and
            r["revisionSha256"]==sha(canonical(state)), "changed-export-revision")
    require(state["canvas"]["layout"]==layout and not state["audioPlan"].get("silentSample"), "sample-only")
    validate(state)
    validate_timing(state)
    shots = [s for s in state["scenes"] if any(ref.get("unitId")==uid for ref in s.get("designRefs", []))]
    require(len(shots)==1, "need-one-matching-scene")
    scene = shots[0]
    require(scene.get("captionTiming") in ("asr","corrected-srt","confirmed-frames")
            and scene["productionMode"]=="direct-reuse", "unconfirmed-caption-clock")
    design = lookup(lib,dict(unitId=uid,layout=layout))
    player = design["player"]
    ref = next(ref for ref in scene["designRefs"] if ref.get("unitId")==uid)
    require(ref["contentSha256"]==design["ref"]["contentSha256"] and
            ref["chain"]==[u["id"] for u in player["units"]], "catalog-drift")
    node = next(n for n in scene["nodes"] if n["nodeId"]=="motion")
    code = (p.path/"scenes"/node["component"]).read_bytes()
    require(code.startswith(player["code"].encode()) and
            code.endswith((HOME/"performance-component.mjs").read_bytes()), "wrong-player")
    words = {a["key"]:a["value"] for u in player["units"] for a in u["params"] if a["type"]=="text"}
    props = {k:node["props"][k] for k in words}
    require(any(props[k]!=words[k] for k in words), "unmodified-demo")
    report = read(directory/"review-report.json")
    require(report["ok"] and not report["issues"] and report["geometryFrames"]==r["frames"] and
            r["auditSha256"]==digest(directory/"review-report.json")["sha256"], "audit-mismatch")
    result = verify_delivery(directory,directory/"video.mp4")
    require(result==r["verification"] and result["status"]=="verified" and result["frames"]==r["frames"],
            "delivery-mismatch")
    require(pcm(directory/"video.mp4")==pcm(directory/"audio/mix.wav"), "master-pcm-mismatch")
    visuals = sorted(state["assets"][b["assetId"]]["sha256"] for b in node.get("motionBindings",[]) if b.get("slot"))
    phrase = [e["text"] for e in state["contentEvidence"]["units"] if e["id"] in scene["ownershipRefs"]]
    require(isinstance(review,str) and review.startswith("approved:") and review[9:].strip(), "provide-listening-verdict")
    require(phrase and any(pcm(directory/"audio/voice.wav")), "missing-narration")
    return dict(revision=r["revisionSha256"], narration=state["editMap"]["source"]["sha256"],
                text=sha(canonical(phrase)), labels=sha(canonical(props)), visual=visuals,
                frames=r["frames"], replay=len(report["comparisons"]), output=result["output_sha256"],
                reviewed=sha(review.strip().encode()))


def certify(lib, uid, layout, inputs):
    from .catalog import Catalog
    v = Catalog(lib).unit(uid)[2]["variants"][layout]
    signature = engine(v)
    examples = [inspect(lib, uid, layout, directory, review) for directory,review in inputs]
    validate_pair(examples)
    require(signature==engine(v), "engine-changed")
    path = record_path(lib.root, uid, layout)
    path.parent.mkdir(exist_ok=True)
    save(path, dict(schema="aqin-reviewed-motion/2.1",unitId=uid,layout=layout,
                    engine=signature,examples=examples),replace=True)
    return approved(lib.root,uid,layout,v)


def main():
    from .packages import MotionLibrary
    from .catalog import Catalog
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace",type=Path,required=True)
    parser.add_argument("--unit")
    parser.add_argument("--layout",choices=["portrait","landscape"])
    parser.add_argument("--reviewed",nargs=2,action="append",metavar=("EXPORT","approved:VERDICT"))
    args = parser.parse_args()
    lib = MotionLibrary(Workspace(args.workspace))
    if args.reviewed:
        if not args.unit or not args.layout or len(args.reviewed)!=2:
            parser.error("supply a unit, layout and two approved exports")
        require(certify(lib,args.unit,args.layout,[(Path(d),r) for d,r in args.reviewed]),"certificate-failed")
    results = [dict(unitId=u["unitId"],layout=l,
                    level="L3" if approved(lib.root,u["unitId"],l,v) else "L2")
               for u in Catalog(lib).search() for l,v in u["variants"].items()]
    print(json.dumps(results,ensure_ascii=False))


if __name__ == "__main__":
    main()
