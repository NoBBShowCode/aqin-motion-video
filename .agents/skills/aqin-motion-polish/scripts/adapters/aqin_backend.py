"""Aqin 2.0 adapter. Run in a dedicated interpreter via engine_bridge.call."""
from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

SCRIPTS=Path(__file__).resolve().parents[1]
if __name__=="__main__":
    sys.path.insert(0,str(SCRIPTS))
from director_core import digest, read, validate, write
from engine_bridge import API


def discover(repo):
    """Locate only the selected repository or the enclosing project. No engine imports here."""
    selected=repo or os.environ.get("AQIN2_REPO")
    root=Path(selected).expanduser().resolve() if selected else None
    if root is None and len(SCRIPTS.parents)>3 and SCRIPTS.parents[1].name=="skills" and SCRIPTS.parents[2].name==".agents":
        root=SCRIPTS.parents[3]
    required=("__init__.py","autocut.py","polish/quality.py","polish/screening.py",
              "polish/direction.py","storage.py","jobs.py","delivery.py","studio.py")
    if root and all((root/"aqin2"/f).is_file() for f in required):
        local=root/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
        return dict(repo=str(root),python=str(local) if local.is_file() else sys.executable,
                    available=["create","status","preview","rereview","export","review"])
    if selected:
        raise ValueError(f"指定目录缺少完整的 Aqin 2.0 接口 {root}")
    return None


def describe(project):
    from aqin2.polish import quality
    state=project.snapshot()
    gate=quality.status(project,state)
    cfg=quality.crew.settings(state) or {}
    result=dict(project=str(project.path),revision=state["revisionId"],gate=gate,
                frames=state["canvas"]["durationFrames"],scenes=len(state["scenes"]),
                editable=True,humanReview="pending")
    if gate and not gate["stale"]:
        result.update(score=cfg["score"],crew=str(project.path/"timeline"/"crew"/cfg["pack"]))
    return result


def bind_direction(project,state,plan,rows):
    """Preserve cue ownership even when the native director merges several sentences."""
    from aqin2.polish import quality
    from aqin2.storage import Timeline
    from aqin2.studio import validate_timing
    director=state["artDirection"]["director"]
    timeline=Timeline(state["editMap"])
    mapping=[]
    for shot,scene in zip(director["shots"],state["scenes"],strict=True):
        cues=rows[shot["first"]:shot["last"]]
        if not cues or len(cues)!=len(scene["ownershipRefs"]):
            raise ValueError("导演计划与本次台词归属不符")
        scene["directionNote"]=" / ".join(r["intent"]+" · "+r["visual"] for r in cues)
        refs=[r["id"] for r in cues]
        mapping.append(dict(sceneId=scene["sceneId"],cues=refs))
        actions=[r["actionFrame"] for r in cues if "actionFrame" in r]
        if not actions:
            continue
        a,b=scene["startFrame"],scene["endFrame"]
        beat=actions[0]-a
        props=quality.component(scene).get("props",{})
        anchor=next((p for p in scene["anchors"] if p["cueId"]=="dir-land"),None)
        if (len(actions)!=1 or not shot.get("camera") or "beat" not in props or not anchor
                or not 16<=beat<=b-a-31):
            raise ValueError(f'{scene["sceneId"]} 无法安全绑定指定动作帧，请核对分镜、动作窗或多重落点')
        props["beat"]=beat
        anchor.update(timeline.locate(dict(cueId="dir-land",clock="narration-source",
                                           frame=timeline.convert(actions[0],inverse=True))))
    if [k for entry in mapping for k in entry["cues"]]!=[r["id"] for r in rows]:
        raise ValueError("导演计划出现漏句或错序")
    director["editorial"]=dict(plan=plan,bindings=mapping)
    state=project._validate(state)
    validate_timing(state)
    quality.run(project,state)
    validate_timing(state)
    return state


def create(args):
    from aqin2 import autocut
    from aqin2.storage import Workspace
    from aqin2.polish import quality
    video=Path(args["video"]).resolve(strict=True)
    uploads={"voice":video}
    for key in ("srt","music"):
        if args.get(key):
            uploads[key]=Path(args[key]).resolve(strict=True)
    if len(args["cutaway"])>32:
        raise ValueError("最多支持 32 项附加素材")
    for i,path in enumerate(args["cutaway"]):
        uploads[f"cutaway{i}"]=Path(path).resolve(strict=True)
    target=quality.target(args["quality_target"])
    plan=read(args["plan"]) if args.get("plan") else None
    with TemporaryDirectory() as tmp:
        if plan is not None:
            rows=validate(plan)
            if plan["fps"]!=60:
                raise ValueError("Aqin 需要 60fps 源轴计划，请用原 SRT 按 60fps 重新规划")
            if plan.get("videoSha256") and digest(video)!=plan["videoSha256"]:
                raise ValueError("视频与计划绑定的原片不同")
            if args["subject"] and plan.get("subject") and args["subject"]!=plan["subject"]:
                raise ValueError("计划与本次素材主体不一致")
            if rows[-1]["endFrame"]>autocut.probe(video)[2]:
                raise ValueError("导演计划超出原片")
            uploads["srt"]=Path(tmp)/"source.srt"
            uploads["srt"].write_text(autocut.as_srt(rows),encoding="utf8")
            expected=[{k:r[k] for k in ("startFrame","endFrame","text")} for r in rows]
            if autocut.read_srt(uploads["srt"])["lines"]!=expected:
                raise ValueError("时间码或台词无法无损转换成 Aqin 单行字幕")
        opts=dict(cinema=True,polish=True,keepMix=args["keep_mix"],noMusic=args["no_music"],
                  qualityTarget=target,subject=args["subject"] or (plan or {}).get("subject",""),
                  sourcePage=args.get("source_page"),rememberFootage=args["remember_footage"])
        project=Workspace(Path(args["workspace"]).resolve()).create(args["name"] or video.stem)
        try:
            state=autocut.new_episode(project,opts,uploads)
            project.draft(state,base=None)
            project.accept()
            if plan is not None:
                head=project.info["headRevision"]
                bound=bind_direction(project,state,plan,rows)
                write(project.path/"timeline"/"director-plan.json",plan)
                project.draft(bound,base=head)
                project.accept()
            return describe(project)
        except Exception as exc:
            raise RuntimeError(f"新工程保留在 {project.path}。{exc}") from exc


def execute(action,args):
    if action=="review":
        from aqin2.polish.screening import review_cut
        return review_cut(read(args["snapshot"]),args["video"],args.get("reference"))
    if action=="create":
        return create(args)
    from aqin2.storage import Project
    from aqin2.polish import quality
    project=Project(Path(args["project"]).resolve(strict=True))
    head=project.info["headRevision"]
    if action=="status":
        return describe(project)
    if action=="preview":
        from aqin2.polish.screening import thumbnail
        import base64
        report=thumbnail(project,project.snapshot(head),args["shot"]-1)
        with Path(args["out"]).open("xb") as fp:
            fp.write(base64.b64decode(report.pop("image")))
        return dict(report,revision=head,out=args["out"])
    if action=="rereview":
        quality.rereview(project,head)
        return describe(project)
    if action=="export":
        from aqin2.delivery import submit_export
        from aqin2.jobs import JobCenter
        if "working" in project.info["activeDrafts"]:
            raise ValueError("有未保存的工作草稿，请先核对要交付的版本")
        with JobCenter(project) as center:
            result=center.wait(submit_export(center,head))
            if result["status"]!="completed":
                raise RuntimeError(str(result.get("error",result["status"])))
            return dict(result["completed"]["deliver"],revision=head,humanReview="pending")
    raise ValueError("未知引擎动作")


if __name__=="__main__":
    try:
        request=json.load(sys.stdin)
        if request.get("protocol")!=API:
            raise ValueError("不支持的接口版本")
        root=Path(request["repo"]).resolve(strict=True)
        sys.path.insert(0,str(root))
        with redirect_stdout(sys.stderr):
            import aqin2
            if Path(aqin2.__file__).resolve().parent!=root/"aqin2":
                raise ValueError("Aqin 路径不符")
            result=execute(request["action"],request["params"])
        print(json.dumps(dict(protocol=API,ok=True,result=result),ensure_ascii=False,allow_nan=False))
    except Exception as exc:
        print(json.dumps(dict(protocol=API,ok=False,error=str(exc)),ensure_ascii=False))
        raise SystemExit(2)
