"""A revision-bound, explainable pre-export review for opt-in director projects."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from ..coordination import transaction
from ..storage import Timeline, canonical, sha
from ..studio import validate_timing
from . import crew, cinema, screening, motion

AXES = ("叙事", "素材", "构图", "动作", "剪辑")
MAX_RETRIES = 2
DEFAULT_TARGET = 85


def target(value):
    if type(value) is not int or not 1 <= value <= 100:
        raise ValueError("导演精修审片门槛必须是 1 到 100 之间的整数")
    return value


def fingerprint(state):
    # The revision envelope and the report itself are written after this check.
    payload = {k:state.get(k) for k in ("canvas", "scenes", "assets", "editMap", "contentEvidence",
               "audioPlan", "designRefs", "leadingSilenceFrames", "artDirection", "repairMode")}
    art = dict(state["artDirection"])
    art["director"] = {k:v for k,v in art["director"].items() if k != "crew"}
    payload.update(artDirection=art, script=crew.settings(state)["script"])
    return sha(canonical(payload))


def component(scene):
    return next((n for n in scene["nodes"] if n["nodeId"] == "polish"), {})


def sample(project, state, i):
    try:
        data = screening.thumbnail(project, state, i)
        data.pop("image", None)
        return data
    except Exception as exc:
        return dict(error=type(exc).__name__, issues=[], faces=[])


def inspect(state, frames):
    plan = state["artDirection"]["director"]
    issues = []
    previous = None
    used = {}
    width, height = state["canvas"]["width"], state["canvas"]["height"]
    for i, (scene, shot) in enumerate(zip(state["scenes"], plan["shots"], strict=True)):
        sid, start = scene["sceneId"], scene["startFrame"]
        length = scene["endFrame"] - start
        props = component(scene).get("props", {})
        kind = shot.get("camera") or shot.get("effect") or shot["kind"]

        def flag(owner, axis, code, reason, action, cost, hard=False, frame=None):
            issues.append(dict(no=i+1, sceneId=sid, frame=start if frame is None else frame,
                owner=owner, axis=axis, code=code, reason=reason, action=action, cost=cost, blocking=hard))

        if length > 420:
            flag("writer", "叙事", "long", "单镜超过 7 秒", "按原话检查是否需要拆分论点", 3)
        if kind == previous and kind not in ("host", "presenter", "chapter"):
            flag("director", "叙事", "repeat", "连续使用同类构图", "改用真人或另一种有依据的镜头", 5)
        previous = kind
        for node in scene["nodes"]:
            if node["type"] != "subtitle-layer":
                continue
            at = start + node["inFrame"]
            duration = node["outFrame"] - node["inFrame"]
            if duration <= 0 or at < start or at+duration > scene["endFrame"]:
                flag("edit", "剪辑", "timing", "字幕时间越界", "校正字幕入出点", 10, True, at)
            elif len(node["text"].strip())*60 > 12*duration:
                flag("edit", "剪辑", "speed", "字幕超过每秒 12 字", "按原声调整断句和停留", 3, frame=at)
            if (node["x"] < 0 or node["x"]+node["width"] > width or
                    node["y"] < 0 or node["y"]+node["height"] > height):
                flag("design", "构图", "bounds", "字幕框超出画面", "把字幕和关键词标记一起移回安全区", 10, True, at)
        media = tuple(sorted((state["assets"][b["assetId"]]["sha256"], b.get("trimStartFrame",0))
                      for node in scene["nodes"] for b in (node, *node.get("motionBindings", []))
                      if b["type"] == "media-frame" and b.get("assetId")))
        if media:
            if media in used and start-used[media] < 480:
                flag("footage", "素材", "reuse", "8 秒内复用同一组素材和起点", "换用另一段已核实的实拍", 6)
            used[media] = scene["endFrame"]
        if shot.get("camera") and "beat" in props:
            beat = props["beat"]
            if beat < 16 or length-beat < 31:
                flag("motion", "动作", "beat", "重音前后没有足够阅读时间", "调整动作落点并联动音效", 7)
            anchor = next((a for a in scene["anchors"] if a["cueId"] == "dir-land"), None)
            if not anchor or anchor["frame"] != start+beat:
                flag("edit", "剪辑", "sync", "动作和落点音效错位", "按当前重音帧对齐音效锚点", 12, True)
            if kind == "host" and props.get("zoom") and (abs(props.get("cx",50)-50)>17 or props.get("cy",25)<16):
                flag("motion", "动作", "edge", "靠边人脸仍在推近", "收回推近并复查人脸", 5)
        if i not in frames:
            continue
        data = frames[i]
        if data.get("error"):
            flag("review", "剪辑", "sample", "抽帧失败 "+data["error"], "检查渲染依赖和素材后复审", 10, True)
        for reason in data["issues"]:
            code, owner, action = "tone", "design", "检查明暗层次和画面内容"
            if "人脸" in reason or "面部贴边" in reason:
                code, owner, action = "face", "motion", "收回推近或重排字幕区"
            elif "字幕区反差" in reason:
                code, action = "contrast", "加深字幕衬底并重新抽帧"
            flag(owner, "构图", code, reason, action, 6, frame=data.get("frame", start))
    points = {k:max(0,20-sum(x["cost"] for x in issues if x["axis"] == k)) for k in AXES}
    score = sum(points.values())
    gate = target(crew.settings(state)["target"])
    passed = score >= gate and not any(x["blocking"] for x in issues)
    assignments = {}
    for issue in issues:
        assignments.setdefault(issue["owner"], []).append(
            dict(sceneId=issue["sceneId"], frame=issue["frame"], code=issue["code"], action=issue["action"]))
    return dict(status="passed" if passed else "blocked", score=score, target=gate,
                axes=points, issues=issues, assignments=assignments)


def propose(state, i, codes):
    """Edit actual nodes and coupled anchors only. No changes to speech, evidence or locked scenes."""
    scene = state["scenes"][i]
    if any(lock.get("sceneId") in (None, "*", scene["sceneId"]) for lock in state.get("locks", [])):
        return False
    shot = state["artDirection"]["director"]["shots"][i]
    start = scene["startFrame"]
    length = scene["endFrame"] - start
    props = component(scene).get("props", {})
    changed = False
    if "bounds" in codes:
        for n in scene["nodes"]:
            if n["type"] != "subtitle-layer":
                continue
            marker = next((m for m in scene["nodes"] if m["nodeId"] == "mark-"+n["nodeId"]), None)
            for dim, pos in (("width","x"), ("height","y")):
                limit = state["canvas"][dim]-n[dim]
                if limit < 0 or 0 <= n[pos] <= limit:
                    continue
                delta = max(0,min(limit,n[pos]))-n[pos]
                n[pos] += delta
                if marker:
                    marker[pos] += delta
                changed = True
    if not shot.get("camera"):
        return changed
    before = props.copy()
    if "contrast" in codes and "scrim" in props:
        props["scrim"] = min(75, max(56, props["scrim"]+19))
    if codes & {"face","edge"} and props.get("zoom"):
        props["zoom"] = 0
    if "beat" in codes and length >= 47:
        props["beat"] = max(16,min(length-31,props["beat"]))
    if codes & {"beat","sync"}:
        for anchor in scene["anchors"]:
            if anchor["cueId"] == "dir-land" and anchor["frame"] != start+props["beat"]:
                clock = Timeline(state["editMap"])
                source = clock.convert(start+props["beat"], inverse=True)
                anchor.update(clock.locate(dict(cueId="dir-land", clock="narration-source", frame=source)))
                changed = True
    return changed or props != before


def _snapshot(scene):
    return dict(props=component(scene).get("props",{}), anchors=scene["anchors"],
                subtitles=[[n["nodeId"],n["x"],n["y"]] for n in scene["nodes"] if n["type"]=="subtitle-layer"])


def _improved(before, after, no):
    def problems(report):
        return {(x["code"],x["reason"],x["frame"]) for x in report["issues"] if x["no"] == no}
    return problems(after) < problems(before)


def run(project, state):
    plan = state["artDirection"]["director"]
    cfg = crew.settings(state)
    film = plan["polish"]["cinema"]
    # Check every cut structurally, then render up to four high-risk scenes.
    def priority(i):
        shot = plan["shots"][i]
        camera = shot.get("camera")
        return (0 if camera=="host" else 1 if camera in ("order","product") else
                2 if camera else 3, i)
    risks = sorted(range(len(state["scenes"])), key=priority)
    # Reserve a preview for a physical action when four or more hosts would crowd it out.
    action = next((i for i in risks if priority(i)[0]==1),None)
    if action is not None and action not in risks[:4]:
        risks.remove(action)
        risks.insert(3,action)
    frames = {i:sample(project,state,i) for i in risks[:4]}
    checks = {i:dict(no=i+1, before=data) for i,data in frames.items()}
    result = inspect(state,frames)
    history = [result]
    attempts = []
    for stage in range(1,MAX_RETRIES+1):
        accepted = False
        for i in sorted({issue["no"]-1 for issue in result["issues"]}):
            problems = [x for x in result["issues"] if x["no"] == i+1]
            trial = deepcopy(state)
            if not propose(trial, i, {x["code"] for x in problems}):
                continue
            entry = dict(no=i+1, stage=stage, owners=sorted({x["owner"] for x in problems}),
                         before=_snapshot(state["scenes"][i]), after=_snapshot(trial["scenes"][i]),
                         accepted=False)
            attempts.append(entry)
            try:
                trial = project._validate(trial)
                validate_timing(trial)
            except ValueError as exc:
                entry["error"] = str(exc)
                continue
            prior = frames.get(i)
            if prior is None:
                prior = sample(project,state,i)
                checks[i] = dict(no=i+1,before=prior)
                frames[i] = prior
                result = inspect(state,frames)
            retry = sample(project,trial,i)
            checks[i]["retry"] = retry
            updated = inspect(trial,frames | {i:retry})
            entry["remaining"] = [x["code"] for x in updated["issues"] if x["no"] == i+1]
            if (retry.get("error") or prior.get("error") or len(retry["faces"]) < len(prior["faces"])
                    or not _improved(result,updated,i+1)):
                continue
            entry["accepted"] = checks[i]["accepted"] = accepted = True
            state["scenes"][i] = trial["scenes"][i]
            frames[i] = retry
            result = updated
            film["repairs"].append(dict(no=i+1, issue="定向返工后复审通过该项",
                                        before=entry["before"], after=entry["after"]))
        if not accepted:
            break
        history.append(result)
    for shot, sc in zip(plan["shots"], state["scenes"], strict=True):
        shot.update(startFrame=sc["startFrame"], endFrame=sc["endFrame"])
        if shot.get("camera"):
            props = component(sc)["props"]
            shot["directionProps"] = props.copy()
            shot["params"].update({k:props[k] for k in ("beat","zoom") if k in props})
    film.update(cards=cinema.board(plan["shots"]), preflight=list(checks.values()),
                issues=[dict(no=x["no"],issue=x["reason"]) for x in result["issues"]])
    if history[-1] != result:
        history.append(result)
    # Descriptive timing and review prompts are separate from the five technical scores.
    watch = motion.plan(state)
    for card, take in zip(film["cards"],watch["shots"],strict=True):
        card["review"] = take
    report = dict(result, schema="aqin-review/1", fingerprint=fingerprint(state), motionReview=watch,
                  rounds=history, attempts=attempts, samples=list(checks.values()))
    cfg.update(result, pack=crew.save_pack(project,state,report), rounds=len(history))
    return report


def load_pack(project, state):
    cfg = crew.settings(state)
    key = cfg["pack"]
    if not isinstance(key,str) or not re.fullmatch("[0-9a-f]{64}",key):
        raise ValueError("无效的审片编号")
    root = project.path/"timeline"/"crew"/key
    def verified(name, expected):
        raw = (root/(name+".json")).read_bytes()
        if sha(raw) != expected:
            raise ValueError("角色交付文件校验失败 "+name)
        return json.loads(raw)
    manifest = verified("manifest",key)
    return {role:verified(role,manifest["files"][role+".json"]) for role in crew.ROLES}


def status(project, state):
    cfg = crew.settings(state)
    if "crew" not in state.get("artDirection",{}).get("director",{}):
        return None
    try:
        review = load_pack(project,state)["review"]
        if (review["fingerprint"] != fingerprint(state) or review["target"] != target(cfg["target"])
                or any(cfg[k] != review[k] for k in ("score","status","issues","axes"))):
            raise ValueError("审片结果不适用于当前版本")
    except (OSError, KeyError, TypeError, ValueError):
        return dict(blocked=True, stale=True, reason="工程有修改或交付记录不完整，请点击「定向修复并复审」")
    blocked = (review["status"] != "passed" or review["score"] < review["target"]
               or any(x["blocking"] for x in review["issues"]))
    return dict(blocked=blocked, stale=False, reason="存在阻断项或规则分未达标，请按提示返工并复审" if blocked else "")


def assert_ready(project, state):
    gate = status(project,state)
    if gate and gate["blocked"]:
        raise ValueError(gate["reason"])


def rereview(project, rid):
    state = project.snapshot(rid)
    if not crew.settings(state):
        raise ValueError("该工程未启用七角色审片")
    def current():
        info = project.info
        if rid != info["headRevision"] or "working" in info["activeDrafts"]:
            raise ValueError("请先保存编辑并打开最新工程版本")
    current()
    before = canonical(state)
    run(project,state)
    with transaction(project):
        current()
        if canonical(state) == before:
            return rid
        project._draft(state,base=rid,name="working")
        return project._accept("working","user")


def main():
    parser = argparse.ArgumentParser(description="复审当前导演精修工程，保留原版本")
    parser.add_argument("project", type=Path, help="工程目录")
    args = parser.parse_args()
    from ..storage import Project
    project = Project(args.project.resolve(strict=True))
    rid = rereview(project,project.info["headRevision"])
    state = project.snapshot(rid)
    cfg = crew.settings(state)
    print(rid, cfg["status"], cfg["score"], "/", cfg["target"], project.path/"timeline"/"crew"/cfg["pack"])
    if cfg["status"] != "passed":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
