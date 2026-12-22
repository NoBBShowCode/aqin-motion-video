"""Revision-bound checks, preview and handoff for the local Aqin 2.1 engine."""
import shutil
from pathlib import Path
from types import SimpleNamespace

from aqin2 import catalog_media, precision, studio
from aqin2.designs import lookup
from aqin2.gateway import require
from aqin2.live import LiveCache
from aqin2.polish import screening
from aqin2.storage import save

import cutcheck
from director_core import digest, read, write
from screen import write_watch


def intake(args, uploads, options, plan):
    if args.get("repair_basic"):
        policy = read(args["repair_basic"])
        require(isinstance(policy.get("windows"), list) and policy["windows"], "需要本次已确认的空白区间")
        anchors = policy.setdefault("anchors", [])
        for row in (plan or {}).get("shots", []):
            if "actionFrame" in row:
                anchors.append(dict(id="director-"+row["id"], clock="narration-source",
                                    sourceSha256=digest(uploads["voice"]), point=row["actionFrame"]/60))
        options["repairPolicy"] = dict(policy, mode="basic")
    exact = args.get("exact_font_sha256")
    if exact and not args.get("ofl_font"):
        raise ValueError("精确字体需要 --ofl-font")
    if args.get("ofl_font"):
        uploads["font"] = Path(args["ofl_font"]).resolve()
        options["fontPolicy"] = dict(mode="preferred", license="OFL")
        if exact:
            options["fontPolicy"].update(mode="exact", sha256=exact)


def selection_path(project, state):
    return project.path/"timeline"/("selection-"+state["revisionId"]+".json")


def check(project, state):
    catalog_media.validate(state)
    precision.validate_media(project, state)
    studio.validate_timing(state)
    require(not any(s.get("supportingRefsStatus") == "needs-review" for s in state["scenes"]),
            "请确认交换镜头的图文事实")
    require(not any(s.get("captionTiming") == "estimated-review" for s in state["scenes"]),
            "估时台词需要按原声重新对齐")


def pacing(state):
    try:
        return cutcheck.check(state)
    except (ValueError, KeyError, TypeError) as exc:
        # The standalone cut checker only covers single-layer, verbatim subtitles.
        return dict(status="manual-check", reason=str(exc))


def status(project, state):
    direction = state["artDirection"]
    report = selection_path(project, state)
    result = dict(workflow="crew" if "crew" in direction.get("director", {}) else "native",
                  font=direction.get("fontPolicy"), music=state["audioPlan"]["music"]["mode"],
                  removed=state["editMap"]["removed"], drafts=project.info["activeDrafts"],
                  selection=str(report) if report.is_file() else None, rhythm=pacing(state),
                  route=direction.get("route"), levels={})
    if report.is_file():
        result["selectionStatus"] = read(report)["status"]
    if (project.path/"timeline/repair.json").is_file():
        result["repair"] = str(project.path/"timeline/repair.json")
    try:
        check(project, state)
        result["preflight"] = dict(blocked=False)
    except (ValueError, KeyError, TypeError, RuntimeError) as exc:
        result["preflight"] = dict(blocked=True, reason=str(exc))
    lib = SimpleNamespace(root=project.path.parent.parent/"library/motions")
    for ref in state.get("designRefs", []):
        uid = ref.get("unitId", "")
        if ref.get("chain") and uid and uid not in result["levels"]:
            current = lookup(lib, dict(unitId=uid, layout=state["canvas"]["layout"]))
            same = current and current["ref"]["contentSha256"] == ref["contentSha256"]
            result["levels"][uid] = current["ref"]["capabilityLevel"] if same else "unverified"
    return result


def listen(project, state, output=None):
    cache = LiveCache(project.path.parent.parent)
    try:
        report = cache.master(project, state, studio.validate_timing(state))
        path = cache.resolve(report.pop("file"))
        if output:
            with path.open("rb") as src, Path(output).open("xb") as dst:
                shutil.copyfileobj(src, dst)
        return dict(report, out=str(output or path))
    finally:
        cache.close()


def review(delivered, reference):
    """Only review the immutable export pair. Never follow HEAD after starting the job."""
    folder = Path(delivered["receipt"]).parent
    snapshot = folder/"snapshot.json"
    video = Path(delivered["video"])
    try:
        state = read(snapshot)
        require(state["revisionId"] == delivered["revision"], "交付修订不一致")
        report = screening.review_cut(state, str(video), reference)
        paths = dict(snapshot=snapshot, video=video)
        if reference:
            reference = Path(reference)
            paths["reference"] = reference
        report.update(files={k:digest(v) for k,v in paths.items()}, fps=state["canvas"]["fps"],
                      snapshot=snapshot.name, video=video.name, rhythm=pacing(state))
        out, watch = folder/"director-review.json", folder/"director-watch.html"
        write(out, report)
        write_watch(watch, report, video, reference)
        delivered.update(snapshot=str(snapshot), review=str(out), watch=str(watch),
                         framesChecked=report["motionReview"]["framesChecked"],
                         alerts=len(report["motionReview"]["alerts"]))
    except Exception as exc:
        raise RuntimeError(f"导出已完成，保留回执 {delivered['receipt']}，动态复核未完成。{exc}") from exc


def edit(action, project, args):
    state = project.snapshot()
    if action == "listen":
        return listen(project, state, args["out"])
    if action in ("extract", "propose"):
        require(1 <= args["shot"] <= len(state["scenes"]), "镜号越界")
        scene = state["scenes"][args["shot"]-1]
        if action == "extract":
            from aqin2.scene_template import extract
            record = extract(project, scene["sceneId"])
            require(project.info["headRevision"] == state["revisionId"], "修订已变更")
            save(Path(args["out"]), record)
            return dict(out=args["out"], revision=state["revisionId"], template=record["template"])
    from adapters.revisions import change
    return change(project, state, args)
