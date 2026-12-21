"""Frozen-revision export and owner-scoped before/after previews."""
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import tempfile
from uuid import uuid4

from .audio import mix, pcm
from .jobs import Step
from .legacy import color_management, digest, export_project, verify_delivery
from .media import prepare
from .packages import run_audit
from .storage import canonical, sha, write


def render(project, state, capture=None):
    with tempfile.TemporaryDirectory() as tmp:
        spec, files, colors = prepare(project, state, Path(tmp), delivery=capture is None)
        job = dict(project=spec)
        if capture:
            defaults = state.get("artDirection", {}).get("safeZones", {}).get("signature", {})
            job["capture"] = dict(capture, filter=color_management.export_plan()["filter"],
                                  signature=state.get("outputSignature", defaults).get("enabled", True))
        try:
            return run_audit([job], files)[0], colors
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(exc.stderr[:1200]) from exc


def mux(video, audio, output, interval=None):
    args = ["ffmpeg", "-nostdin", "-n", "-v", "error", "-xerror", "-i", video, "-i", audio,
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "alac", "-ar", "48000"]
    if interval:
        first, last = interval
        args += ["-af", f"atrim=start_sample={first*800}:end_sample={last*800},asetpts=PTS-STARTPTS"]
    export_project.run([*args, "-movflags", "+faststart", output])


def preview(project, before, after, scene_id, padding):
    scene = next(s for s in after["scenes"] if s["sceneId"] == scene_id)
    first = max(0, scene["startFrame"] - int(padding*60))
    last = min(after["canvas"]["durationFrames"], scene["endFrame"] + int(padding*60))
    mid = (scene["startFrame"] + scene["endFrame"]) // 2
    root = project.path / ".aqin/previews" / uuid4().hex
    root.mkdir(parents=True)
    result = dict(firstFrame=first, endFrameExclusive=last, stillFrame=mid, sceneId=scene_id,
                  headRevisionId=before["revisionId"])
    for name, state in (("before", before), ("after", after)):
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            directory = Path(tmp)
            video, still = root/(name+".mp4"), root/(name+".png")
            audible = bool(state.get("audioPlan", {}).get("music"))
            silent = directory/"silent.mp4" if audible else video
            record, _ = render(project, state, dict(first=first, last=last, output=str(silent),
                                                    still=str(still), stillFrame=mid))
            if audible:
                mix(project, state, record["soundEvents"], directory)
                mux(silent, directory/"mix.wav", video, (first, last))
            result[name] = dict(video=str(video), still=str(still), audio=audible)
    return result


def verify(root, video, state, audio):
    canvas = state["canvas"]
    count, fps = canvas["durationFrames"], canvas["fps"]
    streams = export_project.verify(video, count, fps, canvas["width"], canvas["height"], True)["streams"]
    clock = export_project.verify_frame_clock(video, count, fps)
    export_project.run(["ffmpeg", "-v", "error", "-xerror", "-i", video, "-map", "0:v:0",
                        "-map", "0:a:0", "-f", "null", "-"])
    if pcm(video) != pcm(audio):
        raise ValueError("mux audio mismatch")
    identity = color_management.fingerprint_file(video)
    sources = {str(p.relative_to(root)): digest(p)["sha256"] for p in root.rglob("*")
               if p.is_file() and p != video}
    manifest = dict(schema=export_project.EXPORT_SCHEMA, project=str(root), entry="snapshot.json",
                    created_utc=datetime.now(timezone.utc).isoformat(), source_sha256=sources,
                    frames=count, fps=fps, width=canvas["width"], height=canvas["height"],
                    duration=count/fps, reused_segments=False, audio=str(audio),
                    audio_identity=color_management.fingerprint_file(audio),
                    output_sha256=identity["sha256"], output_size_bytes=identity["sizeBytes"],
                    verification="complete media decode and PCM comparison", frame_clock=clock,
                    color=color_management.export_plan(), streams=streams,
                    segments=[dict(index=0, first_frame=0, frames=count, end_frame_exclusive=count)])
    write(Path(str(video)+".manifest.json"), canonical(manifest))
    return verify_delivery.verify_delivery(root, video)


def submit_export(center, revision_id=None):
    project = center.project
    state = project.snapshot(revision_id)
    if "crew" in state.get("artDirection",{}).get("director",{}):
        from .polish.quality import assert_ready
        assert_ready(project,state)
    rid = state["revisionId"]
    meta = dict(revisionId=rid, revisionSha256=sha(canonical(state)), frames=state["canvas"]["durationFrames"])
    if not state.get("audioPlan", {}).get("music"):
        raise ValueError("explicit music binding required")

    def pinned():
        current = project.snapshot(rid)
        if sha(canonical(current)) != meta["revisionSha256"]:
            raise ValueError("untrusted-external-mutation")
        if "crew" in state.get("artDirection",{}).get("director",{}):
            assert_ready(project,current)
        return current

    def folder(key):
        return center.directory(key.split("/")[0])

    def audit(key, done):
        report, colors = render(project, pinned())
        if not report["ok"]:
            raise ValueError("audit-failed: "+str(report["issues"][:2]))
        path = folder(key)/(uuid4().hex+".json")
        write(path, canonical(report))
        return dict(path=str(path), sha256=digest(path)["sha256"], colors=colors, events=report["soundEvents"])

    def audio(key, done):
        directory = folder(key)/uuid4().hex
        directory.mkdir()
        return dict(path=str(directory), report=mix(project, pinned(), done["audit"]["events"], directory))

    def capture(key, done):
        job = folder(key)
        path = job/(uuid4().hex+".mp4")
        record, colors = render(project, pinned(), dict(output=str(path), progress=str(job/"frames"),
                                                       cancel=str(job/"cancel")))
        if record["soundEvents"] != done["audit"]["events"] or colors != done["audit"]["colors"]:
            raise ValueError("capture diverged from audit")
        return dict(path=str(path), signature=record["signature"], sha256=digest(path)["sha256"])

    def deliver(key, done):
        current = pinned()
        target = project.path/"exports"/(rid+"-"+uuid4().hex)
        target.mkdir()
        try:
            write(target/"snapshot.json", canonical(current))
            review = target/"review-report.json"
            shutil.copyfile(done["audit"]["path"], review)
            shutil.copytree(done["mix"]["path"], target/"audio")
            report = done["mix"]["report"]
            for filename, expected in report["recipe"]["fileSha256"].items():
                if digest(target/"audio"/filename)["sha256"] != expected:
                    raise ValueError("stem changed")
            audio, video = target/"audio/mix.wav", target/"video.mp4"
            silent = Path(done["capture"]["path"])
            mux(silent, audio, video)
            if (digest(silent)["sha256"] != done["capture"]["sha256"]
                    or digest(review)["sha256"] != done["audit"]["sha256"]):
                raise ValueError("job artifacts changed")
            verification = verify(target, video, current, audio)
            receipt = dict(schema="aqin-delivery/2.0", **meta, jobId=key.split("/")[0],
                           projectId=current["projectId"], audio=report, verification=verification,
                           signature=done["capture"]["signature"], inputColors=done["audit"]["colors"],
                           auditSha256=done["audit"]["sha256"], humanReview="pending")
            path = target/"delivery-receipt.json"
            write(path, canonical(receipt))
            return dict(video=str(video), receipt=str(path), sha256=verification["output_sha256"])
        except Exception:
            # Only the freshly-created, uncommitted output belongs to this invocation.
            shutil.rmtree(target)
            raise

    return center.submit([Step("audit", audit), Step("mix", audio), Step("capture", capture),
                          Step("deliver", deliver)], metadata=meta)
