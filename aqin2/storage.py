"""Atomic JSON pointers and insert-only, content-checked snapshots."""
from copy import deepcopy
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from uuid import uuid4

from functools import lru_cache
from .legacy import digest, evidence, narration
from .coordination import transaction


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


@lru_cache(maxsize=512)
def _cached_sha(path, mtime_ns, size):
    return digest(path)["sha256"]


def asset_sha(path, *, interactive=False):
    if not interactive:
        return digest(path)["sha256"]
    st = path.stat()
    return _cached_sha(path.resolve(), st.st_mtime_ns, st.st_size)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data, *, replace=False):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    try:
        if replace:
            os.replace(tmp.name, path)
        else:
            os.link(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def save(path, value, *, replace=False):
    body = canonical(value)
    write(path, canonical({**value, "fingerprint": sha(body)}), replace=replace)


def verified(path):
    try:
        obj = read(path)
        fingerprint = obj.pop("fingerprint", None)
        valid = sha(canonical(obj)) == fingerprint
    except (OSError, ValueError, TypeError, AttributeError):
        valid = False
    if not valid:
        raise ValueError(f"untrusted-external-mutation: {path.name}")
    return obj


def safe_name(value):
    if not re.fullmatch(r"[\w-]{1,100}", value):
        raise ValueError("unsafe identifier")
    return value


def frame(value):
    if type(value) is not int or value < 0:
        raise ValueError("expected non-negative integer frame")
    return value


class Timeline:
    def __init__(self, edit_map):
        self.data = narration.validate_edit_map(deepcopy(edit_map))

    @classmethod
    def create(cls, source, frames, cuts=(), *, mode="off"):
        if mode not in ("off", "basic") or (cuts and mode != "basic"):
            raise ValueError("cuts require explicit basic mode")
        return cls(narration.create_map(source, frames, cuts))

    def convert(self, value, *, inverse=False):
        # Integer half-open intervals avoid seconds rounding at 1/60 and cut seams.
        src, dst = ("edited", "source") if inverse else ("source", "edited")
        for span in self.data["kept"]:
            start = span[src + "StartFrame"]
            if start <= frame(value) < span[src + "EndFrame"]:
                return span[dst + "StartFrame"] + value - start
        raise ValueError("deleted or out-of-range frame")

    def locate(self, anchor):
        a = deepcopy(anchor)
        clock = a["clock"]
        if clock == "asset-source":
            frame(a["trimStartFrame"])
            if "appearance" in a:
                if a["appearance"]["clock"] == "asset-source":
                    raise ValueError("appearance needs narration time")
                a["appearance"] = self.locate(a["appearance"])
            return a
        fp = self.data["fingerprint"]
        if clock == "narration-source":
            identity = self.data["source"]["sha256"]
            if a.get("sourceSha256", identity) != identity or a.get("mapFingerprint"):
                raise ValueError("source mismatch or double mapping")
            a.update(sourceFrame=a["frame"], frame=self.convert(a["frame"]), clock="edited-narration")
        elif clock == "edited-narration":
            if a.get("mapFingerprint", fp) != fp:
                raise ValueError("stale edit map")
            original = self.convert(a["frame"], inverse=True)
            if a.get("sourceFrame", original) != original:
                raise ValueError("inconsistent source frame")
        else:
            raise ValueError("unknown clock")
        return dict(a, mapFingerprint=fp)


class Workspace:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.index = self.root / "workspace.json"
        self.motions = self.root / "library/motions"
        for sub in ("projects", "library/motions", "library/brand-kits", "cache"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)
        if not self.index.exists():
            save(self.index, dict(schema="aqin-workspace/2.0", projects=[], defaultBudget=None))

    @property
    def projects(self):
        return verified(self.index)["projects"]

    def _register(self, entry):
        index = verified(self.index)
        index["projects"].append(entry)
        save(self.index, index, replace=True)

    def register_legacy(self, path):
        path = Path(path).resolve(strict=True)
        if not path.is_dir() or not any((path / f).is_file() for f in
                                        ("macro_plan.json", "index.html", "config.js")):
            raise ValueError("unknown legacy project")
        for item in self.projects:
            if item["readOnly"] and Path(item["path"]) == path:
                return item
        entry = dict(projectId="legacy-" + uuid4().hex, path=str(path), readOnly=True,
                     name=path.name, openWith="scripts/pipeline.py")
        self._register(entry)
        return entry

    def create(self, name):
        slug = re.sub(r"[^\w-]+", "-", name.strip()).strip("-")[:60] or "project"
        stem = f"{date.today():%Y%m%d}-{slug}"
        path = self.root / "projects" / stem
        suffix = 1
        while True:
            try:
                path.mkdir()
                break
            except FileExistsError:
                suffix += 1
                path = path.with_name(f"{stem}-{suffix}")
        for sub in ("source", "assets", "timeline", "scenes", "revisions", "drafts", "audio", "exports"):
            (path / sub).mkdir()
        info = dict(projectId="proj-" + uuid4().hex, name=name)
        save(path / "project.json", dict(**info, schema="aqin-project/2.0", headRevision=None,
                                         activeDrafts=[], revisions={}))
        self._register(dict(**info, readOnly=False, path=path.relative_to(self.root).as_posix()))
        return Project(path)

    def open(self, project_id):
        item = next(p for p in self.projects if p["projectId"] == project_id)
        if item["readOnly"]:
            raise PermissionError("legacy project is read-only")
        path = (self.root / item["path"]).resolve()
        if path.parent != self.root / "projects":
            raise ValueError("invalid project path")
        return Project(path)


class Project:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.pointer = self.path / "project.json"
        if self.info["schema"] != "aqin-project/2.0":
            raise ValueError("not an Aqin 2 project")

    @property
    def info(self):
        return verified(self.pointer)

    def ingest(self, path, *, source=False):
        path = Path(path)
        identity = digest(path)
        directory = "source" if source else "assets"
        relative = directory + "/" + identity["sha256"] + path.suffix.lower()
        target = self.path / relative
        if not target.exists():
            with path.open("rb") as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
        if digest(target) != identity:
            raise ValueError("asset changed")
        return dict(identity, path=relative)

    def _blob(self, name, obj):
        data = canonical(obj)
        path = self.path / "timeline" / (name + ".json")
        if path.exists() and path.read_bytes() != data:
            path = path.with_name(name + "-" + sha(data) + ".json")
        if not path.exists():
            write(path, data)
        if path.read_bytes() != data:
            raise ValueError("untrusted-external-mutation")
        return path.relative_to(self.path).as_posix()

    def _validate(self, state, *, interactive=False):
        state = deepcopy(state)
        timeline = Timeline(state["editMap"])
        edit = timeline.data
        if edit["removed"] and state.get("repairMode", "off") != "basic":
            raise ValueError("cuts require explicit basic mode")
        canvas = state["canvas"]
        if (canvas["fps"] != 60 or frame(canvas["durationFrames"]) != edit["editedFrames"]
                or not frame(canvas["width"]) or not frame(canvas["height"])):
            raise ValueError("canvas clock mismatch")
        seen, cursor = set(), 0
        for scene in state["scenes"]:
            sid = scene["sceneId"]
            if sid in seen or not sid or frame(scene["startFrame"]) != cursor or frame(scene["endFrame"]) <= cursor:
                raise ValueError("duplicate scene or discontinuous timeline")
            seen.add(sid)
            cursor = scene["endFrame"]
            scene["anchors"] = [timeline.locate(a) for a in scene.get("anchors", [])]
            for anchor in scene["anchors"]:
                point = anchor.get("appearance") if anchor["clock"] == "asset-source" else anchor
                if point and not scene["startFrame"] <= point["frame"] < cursor:
                    raise ValueError("anchor outside owning scene")
        if cursor != edit["editedFrames"]:
            raise ValueError("scene coverage mismatch")
        for event in state.get("audioPlan", {}).get("soundEvents", []):
            if event.get("boundTrackAnchor"):
                event.pop("outputFrame", None)
                continue
            event["anchor"] = timeline.locate(event["anchor"])
            event["outputFrame"] = event["anchor"]["frame"]
        ev = state["contentEvidence"]
        if not ev or "scopeRefs" in ev:
            raise ValueError("full narration evidence required")
        evidence.validate_coverage(ev, [dict(s, id=s["sceneId"]) for s in state["scenes"]])
        for item in [edit["source"], *state.get("assets", {}).values()]:
            if "path" in item:
                p = (self.path / item["path"]).resolve()
                if p.parent not in (self.path / "assets", self.path / "source") or asset_sha(p, interactive=interactive) != item["sha256"]:
                    raise ValueError("asset identity mismatch")
        from .media import components
        components(state, root=self.path)
        return state

    def edit(self, change):
        """Manual edits fork the current head once and continue in its working draft."""
        with transaction(self):
            info = self.info
            rid = info["headRevision"]
            if "working" in info["activeDrafts"]:
                draft = self.load_draft()
                if draft["baseRevision"] != rid:
                    raise ValueError("stale-draft")
                state = draft["state"]
            else:
                state = self.snapshot(rid)
            change(state)
            self._draft(state, base=rid, name="working")

    def draft(self, state, *, base, name="working"):
        with transaction(self):
            self._draft(state, base=base, name=name)

    def _draft(self, state, *, base, name):
        info = self.info
        if base is not None and base not in info["revisions"]:
            raise ValueError("unknown base revision")
        path = self.path / "drafts" / (safe_name(name) + ".json")
        save(path, dict(baseRevision=base, state=self._validate(state)), replace=name == "working")
        if name not in info["activeDrafts"]:
            info["activeDrafts"].append(name)
            save(self.pointer, info, replace=True)

    def load_draft(self, name="working"):
        return verified(self.path / "drafts" / (safe_name(name) + ".json"))

    def accept(self, name="working", *, author="user"):
        if name.startswith("draft-"):
            raise ValueError("use Engine.accept for controlled drafts")
        with transaction(self):
            return self._accept(name, author)

    def _accept(self, name, author, *, history=None, consumed=None):
        info, draft = self.info, self.load_draft(name)
        if name not in info["activeDrafts"] or info["headRevision"] != draft["baseRevision"]:
            raise ValueError("stale-draft: compare before applying")
        obj = self._validate(draft["state"])
        edit, ev = obj["editMap"], obj["contentEvidence"]
        # A crash between linking an immutable revision and replacing the head
        # may leave an orphan. Never overwrite it or permanently block commits.
        number = len(info["revisions"]) + 1
        while (self.path / "revisions" / f"rev-{number:04d}.json").exists():
            number += 1
        rid = f'rev-{number:04d}'
        obj.update(schema="aqin-project-revision/2.0", projectId=info["projectId"],
                   revisionId=rid, parentRevisionId=info["headRevision"],
                   createdAt=datetime.now(timezone.utc).isoformat(), author={"actor": author},
                   clocks=dict(narrationEditMapRef=self._blob("narration-edit-map", edit),
                               narrationEditMapFingerprint=edit["fingerprint"],
                               repairMode=obj.get("repairMode", "off")),
                   contentEvidenceRef=dict(path=self._blob("content-evidence", ev),
                                           textSha256=ev["textSha256"], coverageStatus="declared-source-verified"))
        save(self.path / "revisions" / (rid + ".json"), obj)
        info["revisions"][rid] = sha(canonical(obj))
        if history is None:
            history = dict(undo=info.get("undo", [])+([info["headRevision"]] if info["headRevision"] else []),
                           redo=[])
        info.update(history)
        info["headRevision"] = rid
        info["activeDrafts"].remove(name)
        if consumed:
            info["activeDrafts"].remove(consumed)
        save(self.pointer, info, replace=True)
        return rid

    def restore(self, rid=None, *, action="restore"):
        with transaction(self):
            info = self.info
            history = {k:list(info.get(k, [])) for k in ("undo","redo")}
            if action in history:
                if not history[action]:
                    raise ValueError("empty "+action)
                rid = history[action].pop()
                history["redo" if action=="undo" else "undo"].append(info["headRevision"])
            elif action=="restore" and rid:
                history = None
            else:
                raise ValueError("missing restore revision")
            self.snapshot()
            name="restore-"+uuid4().hex
            self._draft(self.snapshot(rid), base=info["headRevision"], name=name)
            return self._accept(name, "user", history=history)

    def undo(self):
        return self.restore(action="undo")

    def redo(self):
        return self.restore(action="redo")

    def snapshot(self, rid=None, *, interactive=False):
        return self._validate(self._record(rid), interactive=interactive)

    def _record(self, rid):
        """Verify the immutable record. Media validation remains mandatory before use."""
        info = self.info
        rid = rid or info["headRevision"]
        expected = info["revisions"][rid]
        obj = verified(self.path / "revisions" / (safe_name(rid) + ".json"))
        if sha(canonical(obj)) != expected or read(self.path / obj["clocks"]["narrationEditMapRef"]) != obj["editMap"] or \
                read(self.path / obj["contentEvidenceRef"]["path"]) != obj["contentEvidence"]:
            raise ValueError("untrusted-external-mutation")
        return obj

    def audit(self, rid=None):
        """Pass a verified snapshot and only the bytes explicitly bound to its media nodes."""
        from .packages import run_audit
        obj = self.snapshot(rid)
        from .media import prepare
        with tempfile.TemporaryDirectory() as tmp:
            render, files, _ = prepare(self, obj, Path(tmp))
            return run_audit([dict(project=render)], files)[0]
