"""One clock for corrected captions, speech evidence and pinned action beats."""
from .core import evidence
from .gateway import require


def transcript(data, uploads, frames, sample=None):
    if "srt" in uploads and sample is None:
        from .autocut import read_srt
        rows = read_srt(uploads["srt"])["lines"]
        origin = "corrected-srt"
    elif data.get("speechRecognition") is True and sample is None:
        from .autocut import speech
        rows = speech(uploads["voice"])["lines"]
        origin = "asr"
    elif data.get("captions") and sample is None:
        rows = data["captions"]
        origin = "confirmed-frames"
    else:
        lines = [sample] if sample is not None else [
            x.strip() for x in data.get("transcript", "").splitlines() if x.strip()]
        require(0 < len(lines) <= frames, "请选择校正 SRT、转写或提供台词")
        total = sum(map(len, lines))
        cursor, rows = 0, []
        for i, line in enumerate(lines):
            cursor += len(line)
            end = i+1 + round((frames-len(lines))*cursor/total)
            rows.append(dict(startFrame=rows[-1]["endFrame"] if rows else 0, endFrame=end, text=line))
        origin = "silent-sample" if sample is not None else "estimated-review"
    require(isinstance(rows, list) and rows, "没有可用字幕")
    text, spans, last = "", [], 0
    for r in rows:
        a, b, label = r["startFrame"], r["endFrame"], r["text"]
        require(type(a) is int and type(b) is int and last <= a < b <= frames
                and isinstance(label, str) and label.strip(), "字幕重叠、越界或为空")
        spans.append(dict(start=len(text), end=len(text)+len(label), startFrame=a, endFrame=b))
        text += label
        last = b
    return evidence.from_text(text, spans, source_kind=origin)


def options(chain, units):
    return [dict(id=u["id"]+"."+c["id"], frame=u["start"]+round(60*(c["at"]-v["source"]["start"])),
                 required=c.get("required", False))
            for v, u in zip(chain, units, strict=True) for c in v["cues"]]


def pins(available, requested, ev, frames):
    require(isinstance(requested, dict) and not set(requested)-{o["id"] for o in available}, "未知动作点")
    result = []
    for cue in available:
        key = cue["id"]
        if key not in requested:
            continue
        value = requested[key]
        if isinstance(value, dict):
            i = value.get("line")
            require(type(i) is int and 1 <= i <= len(ev["units"]) and ev["sourceKind"] != "estimated-review",
                    "按句绑定需要实际时间码")
            value = ev["units"][i-1]["startFrame"]
        require(type(value) is int and 0 <= value < frames, "关键词帧越界")
        result.append(dict(id=key, source=cue["frame"], target=value))
    return sorted(result, key=lambda x:x["source"])
