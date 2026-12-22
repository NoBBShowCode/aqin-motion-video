"""Replay two new, locally generated revisions for each selected component."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from aqin2.audio import wav, sound_samples
from aqin2.catalog import Catalog
from aqin2.designs import lookup
from aqin2.media import components, render_spec
from aqin2.packages import MotionLibrary
from aqin2.reuse import new_motion
from aqin2.storage import Workspace
from aqin2.studio import validate_timing

PILOT = {"01-B:claim-into-container", "03-A:s02", "03-A:s03",
         "06-A:steps-to-uniformity", "06-A:echo-focus"}


def batch(uid):
    if uid in PILOT:
        return "pilot"
    if uid[:4] in {"01-A", "01-B", "01-C", "02-A", "02-B"}:
        return "first"
    return "last" if uid[:4] in {"03-A", "06-A"} else "second"


def exercise(folder, uid, layout, output):
    with TemporaryDirectory(dir=folder) as tmp:
        root = Path(tmp)
        ws = Workspace(root)
        lib = MotionLibrary(ws)
        p = ws.create(uid.replace(":", "-"))
        v = Catalog(lib).unit(uid)[2]["variants"][layout]
        valid = {k:x["min"] for k,x in v["cardinality"].items()}
        for k in valid:
            reject = Catalog(lib).select(uid, dict(valid, **{k:v["cardinality"][k]["max"]+1}),
                                         v["sourceFrames"], layout=layout)
            assert "cardinality" in reject["reasons"]
        rid = None
        stamps = []
        for i, (text, color) in enumerate([("春茶到店", "#186649"), ("航线调整", "#6439BD")]):
            design = lookup(lib, dict(unitId=uid, layout=layout))
            player = design["player"]
            duration = player["duration"]
            if i:
                duration = min(duration+17, player["maxFrames"])
                if duration == player["duration"]:
                    duration = max(duration-9, player["minFrames"])
            edits = {a["key"]:text[:a["maxLength"]] for u in player["units"]
                     for a in u["params"] if a["type"] == "text"}
            edits["accent"] = color
            voice = root / "voice.wav"
            wav(voice, bytes((i+1,0))*1600*duration)
            state = new_motion(p, dict(layout=layout, transcript=text, noMusic=True,
                               motionParams=edits), {"voice":voice}, design)
            p.draft(state, base=rid)
            rid = p.accept()
            p = Workspace(root).open(p.info["projectId"])
            doc = p.snapshot(rid)
            node, sub = doc["scenes"][0]["nodes"]
            assert sub["text"] == text and all(node["props"][k] == val for k,val in edits.items())
            assert doc["canvas"]["durationFrames"] == duration
            events = validate_timing(doc)
            assert events and all(0 <= e["outputFrame"] < duration for e in events)
            for event in events:
                if len(sound_samples(event)) > (duration-event["outputFrame"])*735:
                    raise ValueError("insufficient tail " + event["eventId"])
            files = components(doc, root=p.path)
            assert len(files) == 1
            stamps.append((rid, node["componentSha256"], doc["assets"]["voice"]["sha256"]))
            dest = output / (uid.replace(":", "-")+"-"+layout)
            dest.mkdir(exist_ok=True)
            for name,data in files.items():
                (dest/name).write_bytes(data)
            (dest/f"{i}.json").write_text(json.dumps(render_spec(doc), ensure_ascii=False), encoding="utf8")
        assert all(a != b for a,b in zip(*stamps))
        assert p.snapshot(stamps[0][0])["scenes"][0]["nodes"][0]["componentSha256"] == stamps[0][1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", choices=("pilot","first","second","last","all"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    errors = []
    with TemporaryDirectory() as tmp:
        cat = Catalog(MotionLibrary(Workspace(Path(tmp))))
        for layout in ("landscape","portrait"):
            for u in cat.search(layout=layout):
                uid = u["unitId"]
                if args.batch not in ("all",batch(uid)):
                    continue
                try:
                    exercise(tmp, uid, layout, args.output)
                    print(uid, layout, "PASS", flush=True)
                except Exception as exc:
                    errors.append((uid, layout, str(exc)))
                    print(uid, layout, repr(exc), flush=True)
    if errors:
        raise ValueError(errors)


if __name__ == "__main__":
    main()
