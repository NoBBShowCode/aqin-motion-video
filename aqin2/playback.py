"""Compatible viewing copies only. The lossless delivery master never enters this encoder."""
import json
from pathlib import Path
from uuid import uuid4

from .legacy import digest, export_project
from .render_defaults import encoder_mode

run = export_project.run
CPU = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p"]
QSV = ["-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "22", "-pix_fmt", "nv12"]


def streams(path):
    return json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", path]))["streams"]


def make_playback(source, output, previous=None):
    mode = encoder_mode()
    if mode not in ("auto", "cpu"):
        raise ValueError("AQIN_ENCODER must be auto or cpu")
    info = streams(source)
    video = next(s for s in info if s["codec_type"] == "video")
    audio = any(s["codec_type"] == "audio" for s in info)
    attempts = []
    fallback = []
    if previous:
        path, record = previous
        if (record.get("profile") == "h264-aac-v1" and record.get("mode") == mode
                and path.is_file() and path.resolve() == path and digest(path)["sha256"] == record.get("sha256")):
            attempts.append(("copy", ["-c:v", "copy"], path))
    if mode == "auto":
        attempts.append(("h264_qsv", QSV, source))
    attempts.append(("libx264", CPU, source))
    output = Path(output)
    for encoder, args, picture in attempts:
        temp = output.with_name(uuid4().hex + ".mp4")
        try:
            if encoder == "h264_qsv":
                # Listing the encoder does not establish driver or size support.
                run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", source,
                     "-frames:v", "3", "-an", *args, "-f", "null", "-"])
            inputs = ["-i", picture]
            if encoder == "copy":
                inputs += ["-i", source]
            run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", *inputs, "-map", "0:v:0",
                 "-map", "1:a:0?" if encoder == "copy" else "0:a:0?", *args,
                 "-c:a", "aac", "-b:a", "224k", "-ar", "48000", "-movflags", "+faststart", temp])
            result = streams(temp)
            v = next(s for s in result if s["codec_type"] == "video")
            if (v["codec_name"] != "h264" or any(v.get(k) != video[k] for k in
                    ("width", "height", "nb_frames", "avg_frame_rate") if k in video)):
                raise ValueError("playback stream mismatch")
            if audio:
                a = next(s for s in result if s["codec_type"] == "audio")
                if a["codec_name"] != "aac" or abs(float(a["duration"])-float(v["duration"])) > 1/60:
                    raise ValueError("playback audio mismatch")
            run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", temp, "-f", "null", "-"])
            temp.replace(output)
            return dict(profile="h264-aac-v1", mode=mode, encoder=encoder, fallback=fallback,
                        sha256=digest(output)["sha256"])
        except (RuntimeError, ValueError, StopIteration, KeyError) as exc:
            if encoder == "libx264":
                raise RuntimeError("playback encode failed") from exc
            fallback.append(dict(encoder=encoder, reason=str(exc)[:300]))
        finally:
            temp.unlink(missing_ok=True)
