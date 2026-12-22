"""Read-only checks for Aqin 2.0 narration edits, plus same-source A/B intersections."""
import argparse
import json
import re
from pathlib import Path
import sys

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from director_core import pacing


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def timeline(d):
    edit = d["editMap"]
    fps = d["canvas"]["fps"]
    require(fps == edit["fps"] == 60, "需要 Aqin 2.0 的 60fps 时间轴")
    cursor = source_end = 0
    kept = []
    for part in edit["kept"]:
        a, b, x, y = (part[k+"Frame"] for k in ("editedStart", "editedEnd", "sourceStart", "sourceEnd"))
        require(cursor == a < b and source_end <= x < y <= edit["sourceFrames"] and b-a == y-x,
                "保留区间有缺口、重叠、变速或越界")
        kept.append((a, b, x, y))
        cursor, source_end = b, y
    require(cursor == edit["editedFrames"] == d["canvas"]["durationFrames"], "总帧数不一致")
    identity = edit["source"]["sha256"]
    require(identity and identity == d["assets"][d["audioPlan"]["voice"]["sourceAssetId"]]["sha256"],
            "原声与剪辑映射的源不一致")
    return kept, identity


def captions(path):
    def frame(value):
        h, m, s, ms = map(int, re.split("[:,.]", value))
        return round((((h*60+m)*60+s)*1000+ms)*60/1000)
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip()):
        lines = block.splitlines()
        a, b = lines[1].split("-->")
        yield frame(a.strip()), frame(b.strip()), "\n".join(lines[2:])


def intersections(d, before):
    spans, identity = timeline(d)
    old, oldid = timeline(before)
    require(identity == oldid, "两版原声不是同一份文件，不能自动对照")
    for sc in d["scenes"]:
        for a, b, x, y in spans:
            for t, _, u, v in old:
                left = max(x, u, x + sc["startFrame"] - a)
                right = min(y, v, x + sc["endFrame"] - a)
                if left < right:
                    yield dict(scene=sc["sceneId"], source=left, old=t+left-u,
                               new=a+left-x, frames=right-left)


def check(d, srt=None, previous=None):
    kept, identity = timeline(d)
    ev = d["contentEvidence"]["units"]
    refs, subs, alarms = [], [], []
    cursor = 0
    assets = d["assets"]
    anchors = {}
    for sc in d["scenes"]:
        a, b = sc["startFrame"], sc["endFrame"]
        sid = sc["sceneId"]
        require(cursor == a < b, "镜头区间有缺口或重叠 "+sid)
        cursor = b
        refs.extend(sc["ownershipRefs"])
        for anchor in sc.get("anchors", []):
            if anchor["clock"] == "edited-narration":
                anchors[(sid, anchor["cueId"])] = anchor["frame"]
        for n in sc["nodes"]:
            if n["type"] == "subtitle-layer":
                lo, hi = a+n.get("inFrame", 0), a+n.get("outFrame", b-a)
                require(a <= lo < hi <= b, "字幕越界 "+sid)
                subs.append((lo, hi, n["text"]))
            for binding in [n, *n.get("motionBindings", [])]:
                if "assetId" in binding:
                    require(binding["assetId"] in assets, "媒体未登记 "+sid)
        if any(a < l < b for l, _, _, _ in kept):
            alarms.append(sid+" 跨删剪点，复核真人取帧和场景内动作")
    require(cursor == d["canvas"]["durationFrames"], "场景未覆盖全片")
    require(refs == [e["id"] for e in ev] and len(refs) == len(set(refs)), "台词归属错序、重复或缺失")
    expected = [(e["startFrame"], e["endFrame"], e["text"]) for e in ev]
    require(sorted(subs) == expected, "需单层逐句字幕与原文逐帧一致，多层或分行字幕另做核对")
    if srt:
        require(list(captions(srt)) == expected, "交付 SRT 和工程字幕不一致")
    events = d["audioPlan"].get("soundEvents", [])
    for e in events:
        key = e["boundSceneId"], e["boundTrackAnchor"]
        if key not in anchors:
            alarms.append(e["eventId"]+" 需用引擎检查动作时钟")
        else:
            require(0 <= anchors[key] < cursor, "音效锚点越界")
    pace = pacing(d["scenes"], sorted(subs), kept, d["canvas"]["fps"])
    for item in pace["shortCaptions"]:
        alarms.append(f'{item["frame"]/60:.2f}s {item["reason"]}，{item["frames"]} 帧「{item["line"]}」')
    for item in pace["shortScenes"]:
        alarms.append(item["scene"] + " 短镜头，确认信息是否读完")
    for item in pace["denseRuns"]:
        alarms.append("、".join(item["scenes"]) + " 连续三镜不足七秒，复核焦点与转折")
    result = dict(sourceSha256=identity, frames=cursor, scenes=len(d["scenes"]),
                  subtitles=len(subs), events=len(events), review=alarms, pacing=pace)
    if previous:
        result["pairs"] = list(intersections(d, previous))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot", type=Path)
    p.add_argument("--srt", type=Path)
    p.add_argument("--before", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    report = check(read(args.snapshot), args.srt, read(args.before) if args.before else None)
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({**report, "pairs": len(report.get("pairs", []))}, ensure_ascii=False))
