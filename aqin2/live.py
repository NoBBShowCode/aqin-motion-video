"""Session-scoped preview resources. Only immutable derivatives live in workspace/cache."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import shutil
import struct
import subprocess
import threading
from uuid import uuid4

from . import audio
from .core import ROOT, color_management, audiolib
from .media import components, media_windows, render_spec
from .storage import asset_sha, canonical, sha


@lru_cache(maxsize=64)
def _filter(path, identity):
    return color_management.image_plan(path)["filter"]


def video_span(path, identity, start, stop, target, *, proxy, detail=None):
    # Seek a few frames early, preserving timestamps through the fps filter.
    # The edit map and source trim always index the same normalized 60 Hz grid.
    first = max(0, start - 8)
    vf = f"fps=60,trim=start_pts={start}:end_pts={stop},setpts=PTS-STARTPTS," + _filter(path, identity)
    args = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "3",
            "-filter_complex_threads", "3", "-ss", str(first/60), "-copyts", "-start_at_zero",
            "-i", str(path)]
    count = ["-frames:v", str(stop-start), "-threads", "2"]
    if proxy:
        # GOP 1 lets frozen components use their exact frame-indexed image API.
        # One decode feeds both the small stream and an optional indexed cache
        # for full-size scrubbing. These never enter audit or delivery.
        if detail:
            vf += ",split=2[full][small];[small]"
        else:
            vf += ","
        vf += "scale=540:540:force_original_aspect_ratio=decrease:force_divisible_by=2[low]"
        args += ["-filter_complex", vf, "-map", "[low]"] + count + [
            "-c:v", "mjpeg", "-q:v", "4", "-f", "mjpeg", str(target)]
        if detail:
            args += ["-map", "[full]"] + count + [
                "-c:v", "mjpeg", "-q:v", "1", "-pix_fmt", "yuvj444p", "-f", "mjpeg", str(detail)]
    else:
        args += ["-an", "-vf", vf] + count + [
            "-c:v", "png", "-compression_level", "1", "-f", "image2pipe", str(target)]
    subprocess.run(args, check=True, capture_output=True, creationflags=audio._NO_WINDOW, timeout=300)
    if not target.stat().st_size or (proxy and target.read_bytes().count(b"\xff\xd9") != stop-start):
        raise ValueError("media-exhausted")
    if asset_sha(path, interactive=True) != identity:
        raise ValueError("media changed during preview")


def build_proxy(path, identity, a, b, dst, index):
    detail = dst.with_suffix(".hd")
    try:
        # Under disk pressure omit the optional cache. A seek still works via PNG.
        if shutil.disk_usage(dst.parent).free < 2 * 1024**3:
            video_span(path, identity, a, b, dst, proxy=True)
            return
        video_span(path, identity, a, b, dst, proxy=True, detail=detail)
        data = detail.read_bytes()
        pos = 0
        with detail.open("ab") as stream:
            for _ in range(a, b):
                end = data.index(b"\xff\xd9", pos) + 2
                stream.write(struct.pack("<QQ", pos, end-pos))
                pos = end
        if pos != len(data):
            raise ValueError("invalid detail stream")
        detail.replace(index)
    finally:
        detail.unlink(missing_ok=True)


def read_detail(index, frame, end):
    if not index.is_file() or index.resolve() != index:
        return None
    with index.open("rb") as stream:
        stream.seek(-16*(end-frame), 2)
        start, size = struct.unpack("<QQ", stream.read(16))
        if not 0 < size <= 64*1024**2:
            raise ValueError("invalid detail index")
        stream.seek(start)
        return stream.read(size)


def spans(ranges):
    merged = []
    for a, b in sorted(ranges):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    for a, b in merged:
        for i in range(a, b, 300):
            yield i, min(i+300, b)


class LiveCache:
    def __init__(self, root):
        self.root = root / "cache" / "live"
        self.root.mkdir(exist_ok=True)
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.lock = threading.Lock()
        self.jobs = {}

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)

    def resource(self, key, suffix, generate):
        name = sha(canonical(["live-v1", key])) + suffix
        path = self.root / name

        def produce():
            if not path.is_file():
                tmp = self.root / (uuid4().hex + suffix)
                try:
                    generate(tmp)
                    tmp.replace(path)
                finally:
                    tmp.unlink(missing_ok=True)
            return path

        with self.lock:
            job = self.jobs.get(name)
            if not job or (job.done() and (job.exception() or not path.is_file())):
                self.jobs[name] = self.pool.submit(produce)
        return name

    def resolve(self, name):
        path = self.jobs[name].result(timeout=360)
        if path.resolve() != path:
            raise ValueError("invalid live resource")
        return path

    def master(self,project,state,events):
        # Use the same 48 kHz stereo mix, including ducking, as delivery. The
        # editable stems and their Web Audio gains remain a separate preview.
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(dir=self.root) as tmp:
            report=audio.mix(project,state,events,Path(tmp))
            path=Path(tmp)/"mix.wav"
            digest=asset_sha(path)
            name=self.resource(["master",digest],".wav",lambda dst:shutil.copyfile(path,dst))
            if asset_sha(self.resolve(name))!=digest:
                raise ValueError("master-preview-cache-mismatch")
        return dict(file=name,sha256=digest,samples=report["samples"],revisionId=state["revisionId"])

    def tracks(self, project, state, events):
        edit, plan = state["editMap"], state["audioPlan"]
        samples = edit["editedFrames"] * 800
        source = project.path / edit["source"]["path"]
        voice = self.resource(["voice", edit["source"]["sha256"], edit["kept"]], ".wav",
                              lambda dst: audio.wav(dst, audio.edited_voice(source, edit)))
        tracks = [dict(track="voice",file=voice, at=0, gain=10**(plan.get("voice", {}).get("gainDb", 0)/20))]
        if audio.music_mode(state) == "track":
            music = plan["music"]
            asset = state["assets"][music["assetId"]]
            offset = round(music.get("assetOffsetSeconds", music.get("offset", 0))*48000)
            bgm = self.resource(["music", asset["sha256"], offset, samples], ".wav",
                                lambda dst: audio.wav(dst, audio.pcm(project.path/asset["path"], offset, samples)))
            tracks.append(dict(track="music",file=bgm, at=0, gain=music.get("volume", plan.get("musicVolume", .5))))
        if "showAudio" in plan:
            show = plan["showAudio"]
            clip = state["assets"][show["assetId"]]
            start = show["trimStartFrame"]*800
            file = self.resource(["show", clip["sha256"], start, samples], ".wav",
                                 lambda dst: audio.wav(dst, audio.pcm(project.path/clip["path"], start, samples)))
            tracks.append(dict(track="show",file=file, at=0, gain=1))
        for e in events:
            if e.get("mute"):
                continue
            # The generator also uses eventId and pan. Gain is applied in Web Audio.
            recipe = {k: e[k] for k in ("soundId", "type", "generatorSeed", "eventId", "pan", "d", "wet", "motionSeed", "soundFamily", "n") if k in e}
            recipe.update(fadeTail=e.get("fadeTail"),outputFrame=e["outputFrame"])
            file = self.resource(["sfx", recipe,edit["editedFrames"]], ".wav",
                                 lambda dst, cue=recipe: audiolib.write_wav(str(dst), audio.timed_samples(cue,edit["editedFrames"])))
            tracks.append(dict(track="effects",eventId=e["eventId"],file=file, at=e["outputFrame"], gain=e.get("gain", 1)*plan.get("sfxMasterGain", 1)))
        return tracks

    def subtitle_fonts(self,project,state):
        from .media import font_assets
        choices={"AqinMono":ROOT/"assets/fonts/NotoSansMono.ttf"}
        candidates={key for key,a in state["assets"].items() if a.get("fontLicense")=="OFL"}
        for key in candidates:
            choices.update(font_assets(project,dict(state,artDirection=dict(subtitleStyle=dict(font=key)))))
        return {k:self.resource(["font",asset_sha(p,interactive=True)],".ttf",
                lambda dst,path=p: dst.write_bytes(path.read_bytes())) for k,p in choices.items()}

    def manifest(self, project, state, events):
        here = Path(__file__).parent
        modules = components(state, root=project.path)
        modules["signal.mjs"] = (here/"signal.mjs").read_bytes()
        font = ROOT/"assets/fonts/NotoSansSC.ttf"
        font_id = self.resource(["font", asset_sha(font, interactive=True)], ".ttf",
                                lambda dst: dst.write_bytes(font.read_bytes()))
        from .media import font_assets
        fonts={name:self.resource(["font",asset_sha(path,interactive=True)],".ttf",
                    lambda dst,p=path: dst.write_bytes(p.read_bytes())) for name,path in font_assets(project,state).items()}
        images, videos = {}, {}
        windows = media_windows(state)
        for key in windows:
            asset = state["assets"][key]
            path, identity = project.path/asset["path"], asset["sha256"]
            suffix = path.suffix.lower()
            if suffix in (".jpg", ".jpeg", ".png", ".webp"):
                images[key] = self.resource(["image", identity], suffix,
                                            lambda dst, p=path: dst.write_bytes(p.read_bytes()))
                continue
        tracks = self.tracks(project, state, events)
        for key, ranges in windows.items():
            if key in images:
                continue
            asset = state["assets"][key]
            path, identity = project.path/asset["path"], asset["sha256"]
            videos[key] = []
            for a, b in spans(ranges):
                index = self.detail_path(identity, a, b)
                name = self.resource(["mjpeg540-v2", identity, a, b], ".mjpg",
                                     lambda dst, p=path, i=identity, x=a, y=b, detail=index:
                                     build_proxy(p, i, x, y, dst, detail))
                videos[key].append(dict(first=a, last=b, file=name))
        required = {}
        for scene in state["scenes"]:
            windows = media_windows(dict(state, scenes=[scene]))
            required[scene["sceneId"]] = [part["file"] for key, ranges in windows.items()
                                          for part in videos.get(key, [])
                                          if any(a < part["last"] and b > part["first"] for a, b in ranges)]
        return dict(required=required, fontChoices=self.subtitle_fonts(project,state),project=render_spec(state), modules={k:v.decode("utf-8") for k,v in modules.items()},
                    images=images, videos=videos, tracks=tracks, font=font_id,fonts=fonts,
                    runtime=(here/"runtime.mjs").read_text(encoding="utf-8"),
                    time=(here/"time.mjs").read_text(encoding="utf-8"),
                    stage=(here/"web/stage.mjs").read_text(encoding="utf-8"))

    def detail_path(self, identity, a, b):
        return self.root / (sha(canonical(["detail-v1", identity, a, b])) + ".idx")

    def clear_frames(self, project, state, frame, tmp):
        from base64 import b64encode
        result = []
        if type(frame) is not int or not 0 <= frame < state["canvas"]["durationFrames"]:
            raise ValueError("frame-outside-project")
        windows = media_windows(state)
        for key, ranges in media_windows(state, (frame, frame+1)).items():
            asset = state["assets"][key]
            path = project.path / asset["path"]
            if path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                continue
            for a, b in set(ranges):
                start, end = next((x, y) for x, y in spans(windows[key]) if x <= a < y)
                data = read_detail(self.detail_path(asset["sha256"], start, end), a, end)
                if data:
                    result.append(dict(key=key, index=a, src="data:image/jpeg;base64,"+b64encode(data).decode("ascii")))
                    continue
                target = tmp / (str(len(result)) + ".png")
                video_span(path, asset["sha256"], a, b, target, proxy=False)
                result.append(dict(key=key, index=a, src="data:image/png;base64,"+b64encode(target.read_bytes()).decode("ascii")))
        return result


def signature(width,height,frames):
    import json
    source="""import {createSignature} from './aqin2/core/output-signature.mjs';
    const [width,height,frames]=process.argv.slice(1).map(Number);
    await createSignature({evaluate(fn,data){
      const source=fn.toString().replace('await createImageBitmap(await (await fetch(sample)).blob())','sample');
      if(source.includes('fetch(sample)'))throw Error('unsupported signature sampler');
      process.stdout.write(JSON.stringify({source,data}));
    }},{width,height,duration:frames/60,fps:60,mode:'dom',selector:'#stage'});"""
    return json.loads(subprocess.check_output(["node","--input-type=module","-e",source,str(width),str(height),str(frames)],
                                               cwd=ROOT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)))
