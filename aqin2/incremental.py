"""Reuse only verified, independently decodable scenes from this project's prior exports."""
from pathlib import Path
import tempfile

from .core import ROOT, color_management, digest, export_project, verify_delivery
from .media import font_assets, media_windows, render_spec
from .packages import run_audit
from .render_defaults import incremental_enabled, signature_enabled
from .storage import canonical, read, sha

run = export_project.run


def environment(project, state, graphics):
    paths = [ROOT/"aqin2"/name for name in (
        "audit.mjs", "render.mjs", "tune.mjs", "encode.mjs", "runtime.mjs", "signal.mjs", "time.mjs", "media.py",
        "incremental.py")]
    paths += [ROOT/"aqin2/core/render_browser.mjs", ROOT/"assets/fonts/NotoSansSC.ttf"]
    if signature_enabled(state):
        paths += [ROOT/"aqin2/core/output-signature.mjs", *sorted((ROOT/"aqin2/brand").glob("*.webm"))]
    return dict(graphics=graphics, ffmpeg=run(["ffmpeg", "-version"]).splitlines()[0],
                files={p.name:digest(p)["sha256"] for p in paths},
                fonts={name:digest(p)["sha256"] for name,p in font_assets(project,state).items()},
                color=color_management.export_plan(), signature=signature_enabled(state))


def segments(state, env):
    spec = render_spec(state)
    scenes = spec.pop("scenes")
    spec.pop("revisionId")
    spec.pop("soundEvents")
    # All components can inspect the shared asset map, even across scene boundaries.
    spec["mediaWindows"] = media_windows(state)
    spec["visualAssets"] = {k:state["assets"][k] for k in spec["mediaWindows"]}
    common = sha(canonical([env, spec]))
    return [dict(index=i, first_frame=s["startFrame"], end_frame_exclusive=s["endFrame"],
                 frames=s["endFrame"]-s["startFrame"], input_sha256=sha(canonical([common, s])))
            for i,s in enumerate(scenes)]


def previous(project, state, plan, env):
    if not incremental_enabled():
        return None
    wanted = {s["input_sha256"] for s in plan}
    best = None
    for path in sorted((project.path/"exports").glob("rev-*/delivery-receipt.json"), reverse=True):
        folder = path.parent
        video, manifest, review = folder/"video.mp4", folder/"video.mp4.manifest.json", folder/"review-report.json"
        try:
            if any(f.resolve()!=f for f in (path, video, manifest, review)):
                continue
            receipt, record = read(path), read(manifest)
            check = receipt["verification"]
            if (receipt["projectId"] != state["projectId"] or check["status"] != "verified"
                    or record["schema"] != verify_delivery.SCENE_EXPORT
                    or check["manifest_sha256"] != digest(manifest)["sha256"]):
                continue
            hits = {s["input_sha256"]:s for s in record["segments"] if s["input_sha256"] in wanted}
            if not hits or best and len(hits) <= len(best["hits"]):
                continue
            if (check["output_sha256"] != record["output_sha256"] or
                    digest(video)["sha256"] != check["output_sha256"] or
                    digest(review)["sha256"] != receipt["auditSha256"] or
                    record["source_sha256"]["review-report.json"] != receipt["auditSha256"] or
                    project.info["revisions"][receipt["revisionId"]] != receipt["revisionSha256"]):
                continue
            source = project.snapshot(receipt["revisionId"])
            expected = segments(source, dict(env, signature=signature_enabled(source)))
            if (sha(canonical(source)) != receipt["revisionSha256"] or receipt["graphics"] != env["graphics"]
                    or signature_enabled(source) != env["signature"]
                    or len(expected) != len(record["segments"])
                    or any(any(actual.get(k)!=v for k,v in item.items())
                           for item,actual in zip(expected,record["segments"]))):
                continue
            best = dict(hits=hits, video=str(video), identity=check["output_sha256"],
                        review=str(review), receipt=receipt)
            if len(hits)==len(plan):
                break
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return best


def prepare_plan(project, state):
    # Avoid launching a second browser on first export.
    if not incremental_enabled() or not any((project.path/"exports").glob("rev-*/scene-evidence.json")):
        return None, None, None
    graphics = run_audit([dict(project=dict(canvas=state["canvas"]), graphicsOnly=True)], production=True)[0]["graphics"]
    env = environment(project, state, graphics)
    plan = segments(state, env)
    return plan, previous(project, state, plan, env), graphics


def copy_part(source, target, s):
    # Input seek with stream copy starts on the preceding keyframe. Seek just inside
    # the first frame to avoid rounding to the preceding GOP at fractional seconds.
    run(["ffmpeg","-nostdin","-v","error","-xerror","-n","-ss",f"{(s['first_frame']+.1)/60:.9f}",
         "-i",source,"-map","0:v:0","-c:v","copy","-frames:v",s["frames"],"-an",target])
    actual = verify_delivery.packet_hashes(target, [dict(first_frame=0,frames=s["frames"])])[0]
    if actual != s["packets_sha256"]:
        raise ValueError("unexpected keyframe seek")


def capture(project, state, job, output, audited, render):
    plan = [dict(s) for s in audited["plan"]]
    prior = audited["prior"]
    total = state["canvas"]["durationFrames"]
    if segments(state, environment(project,state,audited["graphics"])) != plan:
        raise ValueError("render inputs changed since audit")
    hits = prior["hits"] if prior else {}
    if prior and digest(Path(prior["video"]))["sha256"] != prior["identity"]:
        raise ValueError("previous master changed")
    with tempfile.TemporaryDirectory(dir=job) as tmp:
        root = Path(tmp)
        missing, listing = [], ["ffconcat version 1.0"]
        for s in plan:
            if (job/"cancel").exists():
                raise ValueError("cancelled")
            path = root/f"{s['index']:05d}.mp4"
            listing += [f"file '{path.name}'", f"duration {s['frames']/60:.9f}"]
            old = hits.get(s["input_sha256"])
            if old and len(hits)!=len(plan):
                try:
                    copy_part(prior["video"], path, old)
                except (RuntimeError, ValueError, KeyError):
                    path.unlink(missing_ok=True)
                    old = None
            if old:
                s.update(source_output_sha256=prior["identity"],source_packets_sha256=old["packets_sha256"])
            else:
                missing.append(dict(first=s["first_frame"], last=s["end_frame_exclusive"], output=str(path)))
        if missing:
            record, colors = render(project, state, dict(parts=missing, progress=str(job/"frames"),
                                                        cancel=str(job/"cancel")))
            if record["soundEvents"] != audited["events"] or colors != audited["colors"]:
                raise ValueError("capture diverged from audit")
            if record["graphics"] != audited["graphics"]:
                raise ValueError("render device changed during export")
            signature = record["signature"]
            listing_path = root/"parts.ffconcat"
            listing_path.write_text("\n".join(listing)+"\n",encoding="ascii")
            run(["ffmpeg","-nostdin","-v","error","-xerror","-n","-f","concat","-safe","1",
                 "-auto_convert","0","-i",listing_path,"-map","0:v:0","-c:v","copy",
                 "-bsf:v","setts=pts=N*256:dts=N*256:duration=256","-video_track_timescale","15360",
                 "-movflags","+faststart",output])
        else:
            signature = prior["receipt"]["signature"]
            run(["ffmpeg","-nostdin","-v","error","-xerror","-n","-i",prior["video"],
                 "-map","0:v:0","-c:v","copy","-an",output])
    for s,h in zip(plan,verify_delivery.packet_hashes(output,plan)):
        if s.get("source_packets_sha256",h)!=h:
            raise ValueError("reused scene changed during assembly")
        s["packets_sha256"]=h
    (job/"frames").write_text(str(total),encoding="ascii")
    return dict(path=str(output),sha256=digest(output)["sha256"],signature=signature,
                graphics=audited["graphics"],segments=plan,renderedFrames=sum(p["last"]-p["first"] for p in missing))
