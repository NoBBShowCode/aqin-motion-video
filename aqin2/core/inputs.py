"""Validate timed narration, captions and media metadata before editing."""
from __future__ import annotations

import argparse
import bisect
from copy import deepcopy
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from .semantic_inputs import SemanticInputError, expand_inputs


class AdaptError(ValueError):
    """Actionable input or media error, without a Python traceback."""


VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg"}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AdaptError(message)


def number(value: object, name: str, *, positive: bool = False) -> float:
    require(isinstance(value, (float, int)) and not isinstance(value, bool), f"{name} must be a number")
    x = float(value)
    require(math.isfinite(x), f"{name} must be finite")
    if positive:
        require(x > 0, f"{name} must be positive")
    return x


def integer(value: object, name: str, *, minimum: int = 0) -> int:
    x = number(value, name)
    require(x.is_integer() and x >= minimum, f"{name} must be an integer >= {minimum}")
    return int(x)


def frame_of(seconds: object, fps: int, name: str) -> int:
    return int(math.floor(number(seconds, name) * fps + 0.5))


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AdaptError(f"Cannot read JSON {path}: {exc}") from exc
    require(isinstance(value, dict), f"{path} must contain a JSON object")
    return value


def tidy(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).casefold() if ch.isalnum())


def parse_srt(path: Path) -> list[dict]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise AdaptError(f"Cannot read transcript {path}: {exc}") from exc
    rows = []
    stamp = re.compile(r"(?P<h>\d{2}):(?P<m>\d{2}):(?P<s>\d{2})[,.](?P<ms>\d{3})")
    for chunk in re.split(r"\r?\n\s*\r?\n", raw.strip()):
        lines = chunk.strip().splitlines()
        time_index = next((i for i, line in enumerate(lines) if "-->" in line), -1)
        if time_index < 0:
            continue
        matches = stamp.findall(lines[time_index])
        require(len(matches) >= 2, f"Bad SRT timestamp in {path}: {lines[time_index]}")
        def sec(parts: tuple[str, str, str, str]) -> float:
            h, m, s, ms = map(int, parts)
            return h * 3600 + m * 60 + s + ms / 1000
        start, end = sec(matches[0]), sec(matches[1])
        require(0 <= start < end, f"Bad SRT cue span at {lines[time_index]}")
        text = "\n".join(lines[time_index + 1:])
        require(bool(text), f"Empty SRT cue at {lines[time_index]}")
        cue_id = lines[0].strip() if time_index > 0 else str(len(rows) + 1)
        rows.append({"id": cue_id, "start": start, "end": end, "text": text})
    require(bool(rows), f"No subtitle cues found in {path}")
    return rows


def transcript_rows(value: object, spec_dir: Path) -> list[dict]:
    if value is None:
        return []
    if isinstance(value, str):
        return parse_srt(resolve_path(value, spec_dir))
    require(isinstance(value, list), "transcript must be an SRT path or timed cue array")
    rows = []
    for i, item in enumerate(value):
        require(isinstance(item, dict), f"transcript[{i}] must be an object")
        start = number(item.get("start"), f"transcript[{i}].start")
        end = number(item.get("end"), f"transcript[{i}].end")
        require(0 <= start < end, f"transcript[{i}] has invalid time span")
        text = item.get("text")
        require(isinstance(text, str) and tidy(text), f"transcript[{i}].text is empty")
        words = item.get("words", [])
        require(isinstance(words, list), f"transcript[{i}].words must be an array")
        clean_words = []
        for j, word in enumerate(words):
            require(isinstance(word, dict), f"transcript[{i}].words[{j}] must be an object")
            ws = number(word.get("start"), f"word {i}/{j}.start")
            we = number(word.get("end"), f"word {i}/{j}.end")
            wt = word.get("text")
            require(start <= ws < we <= end + 0.001, f"word {i}/{j} lies outside subtitle")
            require(isinstance(wt, str) and tidy(wt), f"word {i}/{j} has no text")
            clean_words.append({"start": ws, "end": we, "text": wt})
        rows.append({"id": str(item.get("id", i + 1)), "start": start, "end": end, "text": text, "words": clean_words})
    return rows


def resolve_path(raw: str, base: Path) -> Path:
    require(bool(raw.strip()), "A media path cannot be empty")
    path = Path(raw).expanduser()
    return (path if path.is_absolute() else base / path).resolve()


def phrase_time(binding: dict, transcript: list[dict], start: float, end: float) -> float:
    phrase = binding.get("phrase")
    line_id = binding.get("line")
    require(bool(phrase) != bool(line_id), "Cue binding needs exactly one of phrase or line")
    candidates = []
    if line_id:
        candidates = [row["start"] for row in transcript if str(row["id"]) == str(line_id)
                      and start - 0.5 <= row["start"] < end + 0.5]
    else:
        target = tidy(str(phrase))
        require(bool(target), "Cue phrase is empty after punctuation removal")
        for row in transcript:
            if not start - 0.5 <= row["start"] < end + 0.5:
                continue
            whole = tidy(row["text"])
            if whole == target:
                candidates.append(row["start"])
                continue
            words = row.get("words", [])
            if not words:
                if target in whole:
                    raise AdaptError(f"'{phrase}' is inside subtitle '{row['text']}' but only line timing exists; provide word timings or an explicit at")
                continue
            joined = ""
            starts: dict[int, float] = {}
            for word in words:
                starts[len(joined)] = word["start"]
                joined += tidy(word["text"])
            pos = joined.find(target)
            while pos >= 0:
                if pos in starts:
                    candidates.append(starts[pos])
                pos = joined.find(target, pos + 1)
    occurrence = binding.get("occurrence")
    if occurrence is not None:
        require(isinstance(occurrence, int) and occurrence >= 1, "occurrence must be a 1-based integer")
        require(len(candidates) >= occurrence, f"Phrase/line has only {len(candidates)} timed matches, occurrence={occurrence}")
        return candidates[occurrence - 1]
    require(len(candidates) == 1, f"Phrase/line needs exactly one timed match within scene; found {len(candidates)}. Set occurrence or explicit at")
    return candidates[0]


def probe_media(path: Path, expected: str) -> dict:
    """Cache only the same on-disk revision; callers never receive cache objects."""
    require(expected in {'image', 'video', 'audio'}, f'Unknown media type {expected!r}')
    path = Path(path).expanduser().resolve()
    require(path.is_file(), f"Missing {expected} file: {path}")
    def identity():
        stat = path.stat()
        return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns
    before = identity()
    require(before[2] > 0, f"Empty {expected} file: {path}")
    result = _probe_media_cached(path, expected, before)
    require(identity() == before, f"Media changed while probing: {path}; retry against the current file")
    return deepcopy(result)


@lru_cache(maxsize=8192)
def _probe_media_cached(path: Path, expected: str, file_identity: tuple) -> dict:
    suffix = path.suffix.lower()
    allowed = {"image": IMAGE_EXT, "video": VIDEO_EXT, "audio": AUDIO_EXT}[expected]
    require(suffix in allowed, f"{expected} slot needs {sorted(allowed)}, got: {path}")
    if suffix == ".svg":
        try:
            root = ET.parse(path).getroot()
            vb = root.attrib.get("viewBox", "").replace(",", " ").split()
            width, height = (float(vb[2]), float(vb[3])) if len(vb) == 4 else (0, 0)
        except (ET.ParseError, OSError, ValueError) as exc:
            raise AdaptError(f"Invalid SVG image {path}: {exc}") from exc
        require(math.isfinite(width) and math.isfinite(height) and width > 0 and height > 0,
                f"SVG must have a positive finite viewBox: {path}")
        return {"width": width, "height": height}
    require(bool(shutil.which("ffprobe")), "ffprobe is required to validate media slots; run doctor")
    proc = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                          capture_output=True, text=True, check=False,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    require(proc.returncode == 0, f"Unreadable {expected} media {path}: {proc.stderr.strip()[:280]}")
    try:
        meta = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AdaptError(f"ffprobe returned invalid metadata for {path}") from exc
    want = "audio" if expected == "audio" else "video"
    require(isinstance(meta, dict) and isinstance(meta.get("streams"), list), f"Invalid stream metadata: {path}")
    streams = [s for s in meta["streams"] if isinstance(s, dict) and s.get("codec_type") == want]
    require(bool(streams), f"{path} has no {want} stream")
    stream = streams[0]
    result = {"width": None, "height": None}
    if want == "video":
        width = integer(stream.get("width"), f"{path}.width", minimum=1)
        height = integer(stream.get("height"), f"{path}.height", minimum=1)
        sar = stream.get("sample_aspect_ratio")
        assumptions = []
        if sar in (None, "N/A", "0:1"):
            sar = "1:1"
            assumptions.append("unspecified sample aspect ratio treated as square pixels")
        require(isinstance(sar, str) and re.fullmatch(r"[0-9]+:[0-9]+", sar) is not None,
                f"Invalid sample aspect ratio for {path}: {sar!r}")
        numerator, denominator = map(int, sar.split(":"))
        require(numerator > 0 and denominator > 0, f"Invalid sample aspect ratio for {path}: {sar!r}")
        side_data, tags = stream.get("side_data_list", []), stream.get("tags", {})
        require(isinstance(side_data, list) and isinstance(tags, dict), f"Invalid display metadata for {path}")
        rotation_values = [d["rotation"] for d in side_data
                           if isinstance(d, dict) and "rotation" in d]
        tagged = tags.get("rotate")
        if tagged is not None:
            rotation_values.append(tagged)
        rotations = []
        for value in rotation_values:
            try:
                angle = float(value)
            except (TypeError, ValueError) as exc:
                raise AdaptError(f"Invalid display rotation for {path}: {value!r}") from exc
            require(math.isfinite(angle) and abs(angle / 90 - round(angle / 90)) < 1e-5,
                    f"Unsupported non-orthogonal display rotation for {path}: {value!r}")
            rotations.append(round(angle / 90) * 90 % 360)
        require(len(set(rotations)) <= 1, f"Conflicting display rotations for {path}")
        rotation = rotations[0] if rotations else 0
        displayed = (width * numerator / denominator, float(height))
        if rotation in (90, 270):
            displayed = displayed[::-1]
        result.update(width=displayed[0], height=displayed[1], codedWidth=width, codedHeight=height,
                      sampleAspectRatio=sar, rotation=rotation, aspectAssumptions=assumptions)
    format_meta = meta.get("format", {})
    require(isinstance(format_meta, dict), f"Invalid container metadata for {path}")
    duration = stream.get("duration")
    if duration in (None, "N/A"):
        duration = format_meta.get("duration")
    if duration is not None:
        try:
            result["duration"] = float(duration)
        except (TypeError, ValueError) as exc:
            raise AdaptError(f"Invalid media duration for {path}: {duration!r}") from exc
        require(math.isfinite(result["duration"]) and result["duration"] > 0,
                f"Media duration must be positive and finite: {path}")
    require(expected != "video" or "duration" in result, f"Video duration is missing: {path}")
    return result


def check_aspect(meta: dict, slot: dict, label: str) -> None:
    aspect = slot.get("aspect")
    if aspect is None or aspect == "preserve":
        return
    if isinstance(aspect, str) and ":" in aspect:
        left, right = aspect.split(":", 1)
        try:
            expected = number(float(left), f"{label}.aspect numerator", positive=True) / number(float(right), f"{label}.aspect denominator", positive=True)
        except ValueError as exc:
            raise AdaptError(f"{label}.aspect must be a ratio such as 16:9") from exc
    else:
        expected = number(aspect, f"{label}.aspect", positive=True)
    width, height = meta.get("width"), meta.get("height")
    width = number(width, f"{label}.displayWidth", positive=True)
    height = number(height, f"{label}.displayHeight", positive=True)
    tolerance = number(slot.get("aspectTolerance", 0.12), f"{label}.aspectTolerance")
    require(tolerance >= 0, f"{label}.aspectTolerance must be nonnegative")
    require(abs(width / height / expected - 1) <= tolerance,
            f"{label} aspect {width}:{height} differs from required {aspect} beyond {tolerance:.0%}")
