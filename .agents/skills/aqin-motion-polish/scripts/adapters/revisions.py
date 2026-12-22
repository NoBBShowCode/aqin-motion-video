"""Preview before any rematch or component upgrade. Apply only an identical, fresh proposal."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from aqin2 import arrange, precision
from aqin2.gateway import require
from aqin2.storage import canonical, save, sha, transaction, verified

from adapters.selection import bind_files, files, select
from director_core import read


def candidate(project, before, index, args):
    scene = before["scenes"][index]
    sid = scene["sceneId"]
    require(not any(lock.get("sceneId") in (None, sid) for lock in before["locks"]), "locked")
    if args["upgrade"]:
        require(not args["asset"], "升级不替换素材")
        proposed = deepcopy(before)
        precision.apply(project, proposed, dict(kind="upgrade", sceneId=sid, nodeId="motion"))
        proposed = arrange.finish(project, proposed)
        info = dict(kind="upgrade")
    else:
        segment = read(args["segment"])
        duration = scene["endFrame"]-scene["startFrame"]
        require(segment.setdefault("frames", duration) == duration, "换镜不能改变段长")
        spoken = "".join(u["text"] for u in before["contentEvidence"]["units"]
                         if u["id"] in scene["ownershipRefs"])
        require(segment.setdefault("text", spoken) == spoken, "换镜台词不一致")
        bind_files([segment], files(args["asset"]))
        lib = SimpleNamespace(root=project.path.parent.parent/"library/motions")
        plan = select(lib, dict(layout=before["canvas"]["layout"], segments=[segment]))
        require(plan["status"] == "review", "请补齐换镜绑定 "+str(plan["requirements"]))
        proposed, delta = arrange.propose(project, lib, sid, segment)
        require(delta["base"] == before["revisionId"], "stale-rematch")
        new = proposed["scenes"][index]
        if "directionNote" in scene:
            new["directionNote"] = scene["directionNote"]
        for old, updated in zip(precision.captions(scene), precision.captions(new), strict=True):
            y = segment.get("subtitleY", old["y"])
            require(type(y) is int and 0 <= y <= before["canvas"]["height"]-updated["height"],
                    "字幕位置越界")
            updated["y"] = y
        proposed = arrange.finish(project, proposed)
        info = dict(kind="rematch", before=delta["before"], after=delta["after"],
                    repeated=delta["repeated"], inputDigest=sha(canonical(segment)))
    return proposed, dict(info, sceneId=sid, shot=index+1, base=before["revisionId"],
                          project=before["projectId"], baseDigest=sha(canonical(before)),
                          digest=sha(canonical(proposed)), humanReview="pending",
                          previous=before["scenes"][index-1]["sceneId"] if index else None,
                          following=before["scenes"][index+1]["sceneId"]
                          if index+1 < len(before["scenes"]) else None)


def change(project, before, args):
    require(not project.info["activeDrafts"], "请先处理未保存草稿")
    saved = verified(Path(args["saved"])) if args.get("saved") else None
    if saved is not None:
        require(saved.get("baseDigest") == sha(canonical(before)), "stale-proposal")
    number = saved["shot"] if saved is not None else args["shot"]
    require(type(number) is int and 1 <= number <= len(before["scenes"]), "镜号越界")
    proposed, delta = candidate(project, before, number-1, args)
    if saved is None:
        folder = Path(args["out"])
        arrange.preview(project, proposed, delta["sceneId"], folder)
        save(folder/"proposal.json", delta)
        return dict(delta, proposal=str(folder/"proposal.json"), comparison=str(folder))
    require(delta == saved, "proposal-changed")
    with transaction(project):
        info = project.info
        require(not info["activeDrafts"] and info["headRevision"] == saved["base"], "stale-proposal")
        name = "polish-"+uuid4().hex
        project._draft(proposed, base=delta["base"], name=name)
        revision = project._accept(name, "user")
    return dict(delta, revision=revision)
