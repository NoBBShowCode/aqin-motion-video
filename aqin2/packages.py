"""Untrusted Motion archives are data. Never extract names or execute code on the host."""
import base64
import html
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile
import unicodedata
import zipfile
import zlib

from .core import ROOT, digest
from .storage import canonical, read, sha, write, save, verified

SCHEMA = "motion-package-v1"
LIMIT = 64 * 1024**2
ALLOWED = {".md", ".json", ".html", ".js", ".mjs", ".css", ".png", ".jpg", ".jpeg",
           ".webp", ".svg", ".gif", ".ttf", ".otf", ".woff", ".woff2", ".txt", ".wav",
           ".mp3", ".mp4", ".webm"}
RESTRICTED = {".ttf", ".otf", ".woff", ".woff2", ".mp3", ".wav", ".mp4", ".webm"}
DANGER = re.compile(
    r"ignore (?:all |any )?(?:prior|previous)|system prompt|<\s*/?\s*(?:script|system|tool|iframe)|"
    r"\b(?:powershell|cmd\.exe|curl|wget|ssh|bash|shell|exec|subprocess|eval|fetch|invoke|run command)\b|"
    r"(?:https?|file|wss?)://|[a-z]:[\\/]|(?:^|\s)(?:/|\.\.[\\/]|~[\\/]|\\\\)|"
    r"忽略.*(?:指令|规则|要求)|(?:调用|运行|执行|读取|访问|上传|发送|删除).*(?:工具|指令|命令|路径|文件|系统|终端|脚本|密钥)",
    re.I)


def clean(value):
    if isinstance(value, str):
        return "\n".join(line for line in value.splitlines()
                         if not DANGER.search(unicodedata.normalize("NFKC", line))).strip()
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items() if not DANGER.search(k)}
    return value


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def parse(data):
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_fields)


def valid_path(name):
    parts = name.split("/")
    if (len(name) > 240 or re.search(r'[\x00-\x1f\\:*?"<>|%#]', name)
            or any(not p or p.endswith((".", " ")) or
                   re.fullmatch(r"(con|aux|nul|prn|com\d|lpt\d)(\..*)?", p, re.I) for p in parts)):
        raise ValueError("unsafe archive path")


def personal_reference(archive):
    """MotionGit personal-download-v1: public metadata only, no license or executable import."""
    public = parse(archive.read("motion.json"))
    if public.get("format") != "motiongit-template" or public.get("packageProfile") != "personal-download-v1":
        raise ValueError("unsupported MotionGit profile")
    content = public["content"]
    if content["path"] != "content/release.bin" or sha(archive.read(content["path"])) != content["sha256"]:
        raise ValueError("MotionGit release digest mismatch")
    template = parse(archive.read("assistant/guide.json"))["template"]
    metadata = {k: template[k] for k in ("name","id","version","layout","width","height")}
    info = dict(schema="motiongit-template", packageId=metadata["id"], title=metadata["name"],
                version=metadata["version"], scope="public-metadata-only", source="personal-download-v1",
                releaseSha256=content["sha256"], style=metadata)
    return info, {"motion.md": (metadata["name"]+" · "+metadata["layout"]+" · 受保护内容，仅登记公开信息").encode()}, True


def unpack(path):
    path = Path(path)
    is_motion = path.name.lower().endswith(".motion")
    if not (is_motion or path.suffix.lower()==".zip") or path.stat().st_size > LIMIT:
        raise ValueError("unknown or oversized archive")
    files, seen, size = {}, set(), 0
    with zipfile.ZipFile(path) as archive:
        personal = is_motion and "motion.json" in archive.namelist() and "manifest.json" not in archive.namelist()
        if len(archive.infolist()) > 512:
            raise ValueError("too many files")
        for i in archive.infolist():
            name = i.orig_filename.removesuffix("/")
            valid_path(name)
            key = unicodedata.normalize("NFKC", name).casefold()
            mode = stat.S_IFMT(i.external_attr >> 16)
            if key in seen or i.flag_bits & 1 or mode not in (0, stat.S_IFDIR, stat.S_IFREG):
                raise ValueError("duplicate, encrypted or special entry")
            seen.add(key)
            if i.is_dir():
                continue
            size += i.file_size
            release = personal and name == "content/release.bin"
            if (size > LIMIT or i.file_size > (32 if release else 24) * 1024**2 or i.file_size > 300 * max(i.compress_size, 1)
                    or (not release and PurePosixPath(name).suffix.lower() not in ALLOWED)):
                raise ValueError("unsafe archive content")
            if not personal:
                files[name] = archive.read(i)
        if personal:
            return personal_reference(archive)
    if "manifest.json" not in files:
        raise ValueError("missing manifest")
    manifest = parse(files.pop("manifest.json"))
    if not isinstance(manifest, dict):
        raise ValueError("invalid manifest")
    fmt = manifest.get("schema", manifest.get("format"))
    git = is_motion and fmt in ("motiongit", "motiongit-v1", "motiongit/1", "motiongit-motion-v1")
    if fmt != SCHEMA and not git:
        raise ValueError("unsupported manifest")
    expected = manifest.get("files", manifest.get("sha256"))
    if isinstance(expected, list):
        for item in expected:
            if "bytes" in item and item["bytes"] != len(files[item["path"]]):
                raise ValueError("byte count mismatch")
        expected = unique_fields([(item["path"], item["sha256"]) for item in expected])
    if not isinstance(expected, dict) or set(expected) != set(files):
        raise ValueError("incomplete file inventory")
    for name, data in files.items():
        value = expected[name]
        if (value.get("sha256") if isinstance(value, dict) else value) != sha(data):
            raise ValueError("digest mismatch")
    return manifest, files, git


def private_hashes(projects):
    # Include previous identities even if the active media was subsequently moved.
    result = set()
    for project in projects:
        for directory in ("source", "assets"):
            for path in (Path(project) / directory).rglob("*"):
                if path.is_file():
                    result.add(digest(path)["sha256"])
        for path in (Path(project) / "revisions").glob("rev-*.json"):
            revision = read(path)
            for item in [revision["editMap"]["source"], *revision.get("assets", {}).values()]:
                result.add(item["sha256"])
    return result


def sanitize(files, private, authorized=()):
    safe, removed = {}, []
    for name, data in files.items():
        fingerprint = sha(data)
        if fingerprint in private or (PurePosixPath(name).suffix.lower() in RESTRICTED and fingerprint not in authorized):
            removed.append({"slot": "private-" + str(len(removed)+1), "replace": "请绑定已获授权的本期素材"})
        else:
            safe[name] = data
    return safe, removed


def bundle(manifest, files):
    return dict(manifest, schema=SCHEMA, files={k: sha(v) for k, v in files.items()})


def public_package(manifest, files, *, projects, authorized=()):
    private = private_hashes(projects)
    safe, removed = sanitize(files, private, authorized)
    if "motion.md" not in safe:
        raise ValueError("missing public design notes")
    for name, data in list(safe.items()):
        valid_path(name)
        if name == "manifest.json" or PurePosixPath(name).suffix.lower() not in ALLOWED:
            raise ValueError("invalid export entry")
        if name.endswith(".md"):
            safe[name] = clean(data.decode("utf-8")).encode()
        elif name.endswith(".json"):
            safe[name] = canonical(clean(parse(data)))
    record = bundle(dict(clean(manifest), replacements=removed), safe)
    if record.get("purpose") == "style-guidance":
        if removed and record.get("visualGuide", {}).get("layout") == "specimen-board-v1":
            raise ValueError("样式板包含受限素材，请替换后重新导出")
        record["files"] = [dict(path=k, bytes=len(safe[k]), sha256=v)
                           for k, v in sorted(record["files"].items())]
    return record, safe


def export_motion(path, manifest, files, *, projects, authorized=()):
    record, safe = public_package(manifest, files, projects=projects, authorized=authorized)
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", canonical(record))
        for name, data in safe.items():
            archive.writestr(name, data)
    return record["replacements"]


def run_audit(jobs, files=None, *, production=False):
    request = dict(jobs=jobs, files={k: base64.b64encode(v).decode("ascii") for k, v in (files or {}).items() if isinstance(v, bytes)},
                   paths={k:str(v) for k,v in (files or {}).items() if isinstance(v, Path)})
    # Standalone previews/exports use the production renderer. Mixed proof
    # batches (including a reference still) stay on the fixed CPU worker.
    production = production or all("capture" in j or "stillFrame" in j for j in jobs)
    worker = "render.mjs" if production else "audit.mjs"
    # Allow for memory pressure during full-resolution replay on a busy host.
    # The timeout still bounds each worker. No audit or frame is skipped.
    result = subprocess.run(["node", str(ROOT / "aqin2" / worker)], input=canonical(request).decode(),
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                            encoding="utf-8", capture_output=True, timeout=90 if files and any(j.get("demo") for j in jobs)
                            else max(180, 6 * sum(j["project"]["canvas"]["durationFrames"] for j in jobs)), check=True)
    return json.loads(result.stdout)


def check_editable(template, sample, files=None):
    """Audit both variants with only their content-pinned modules available."""
    from .media import components, render_spec
    modules = {}
    def inspect(project):
        if len(project["scenes"]) != 1 or project.get("assets"):
            raise ValueError("one self-contained scene per L3 proof")
        texts, ids, fixed, marker_counts = set(), set(), [], []
        def visit(nodes):
            for n in nodes:
                if n["type"] == "card":
                    if not n.get("text") or n["semanticRole"] != "foreground-card":
                        raise ValueError("missing card label")
                    ids.add(n["nodeId"])
                    texts.add(n["text"])
                else:
                    fixed.append((n["nodeId"], n["type"], n.get("component"), n.get("componentSha256")))
                if n["type"] == "component" and n["component"] == "signal.mjs":
                    marker_counts.append(n["props"]["count"])
                visit(n.get("children", []))
        visit(project["scenes"][0]["nodes"])
        if not ids or len(ids) != len(texts) or any(count != len(ids) for count in marker_counts):
            raise ValueError("ambiguous card identity")
        return ids, texts, fixed

    ids, old, fixed = inspect(template)
    new_ids, new, changed = inspect(sample)
    if len(ids) == len(new_ids) or old & new or fixed != changed or template["canvas"] != sample["canvas"]:
        raise ValueError("heterogeneous recheck required")
    for project in (template, sample):
        modules.update(components(project, files=files or {}))
    reports = run_audit([{"project": render_spec(p)} for p in (template, sample)], modules)
    if (not all(r["ok"] for r in reports) or not old <= set(reports[0]["labels"])
            or not new <= set(reports[1]["labels"])
            or any(t in label for t in reports[0]["labels"] for label in reports[1]["labels"])):
        raise ValueError("geometry or residual text")
    return {"level": "L3", "editable": ["card.text", "card.position", "card.tracks"],
            "verifiedCounts": [len(ids), len(new_ids)], "proof": sha(canonical([template, sample]))}


def viewport(manifest, style):
    for obj in (manifest, style):
        if not isinstance(obj, dict):
            continue
        for size in (obj.get("canvas"), obj.get("geometry"), obj):
            if isinstance(size, dict) and all(type(size.get(k)) is int and 1 <= size[k] <= 4096
                                              for k in ("width","height")):
                return {k:size[k] for k in ("width","height")}
    return dict(width=360, height=640)


def levels(manifest, files, timeline):
    result = dict(level="L1", reasons=[], units={})
    demos = manifest.get("demos") or []
    demo = demos[0] if isinstance(demos, list) and demos and isinstance(demos[0], dict) else {}
    preview = manifest.get("preview", demo.get("src", "preview.html"))
    if not isinstance(preview, str) or preview not in files or not preview.endswith(".html"):
        result["reasons"].append("missing-preview")
        return result
    seconds = demo.get("duration", manifest.get("durationSeconds", 1))
    if type(seconds) not in (float, int) or not 0 < seconds <= 600:
        result["reasons"].append("invalid-demo-duration")
        return result
    duration = timeline.get("durationFrames", round(60*seconds))
    if type(duration) is not int or not 2 <= duration <= 36000:
        result["reasons"].append("invalid-demo-duration")
        return result
    scene = dict(sceneId="preview", startFrame=0, endFrame=duration)
    for key in ("protectedMotionWindows", "elasticHoldWindows"):
        if key in timeline:
            scene[key] = timeline[key]
    size = viewport(manifest, parse(files["style.json"]) if "style.json" in files else manifest.get("style"))
    result["viewport"] = size
    stub = dict(revisionId="preview", canvas=dict(**size, fps=60, durationFrames=duration),
                scenes=[scene])
    try:
        props = {x["key"]: x["default"] for x in manifest.get("contentSlots", []) if "default" in x}
        props.update(manifest.get("previewProps", {}))
        reports = run_audit([dict(project=stub, demo=preview, props=props)], files)
        if not reports[0]["ok"]:
            result["reasons"].extend(issue["kind"] for issue in reports[0]["issues"])
            return result
    except (subprocess.SubprocessError, OSError, ValueError, TypeError, KeyError):
        result["reasons"].append("preview-failed")
        return result
    result["level"] = "L2"
    result["preview"] = preview
    result["previewProps"] = props
    result["durationFrames"] = duration
    result["testedProps"] = list(props)
    for unit in manifest.get("units", []):
        if not isinstance(unit, dict) or not unit.get("sceneIR"):
            continue
        try:
            paths = [unit["sceneIR"], unit["validationSample"]]
            if not all(p.startswith("scenes/") and p.endswith(".json") for p in paths):
                raise ValueError("invalid proof path")
            if manifest.get("source")=="aqin2-commerce":
                from .commerce.proof import recheck
                result["units"][unit["unitId"]] = recheck(unit,files)
            elif manifest.get("source")=="aqin2-brandhouse":
                from .brandhouse.proof import recheck
                result["units"][unit["unitId"]] = recheck(unit,files)
            else:
                result["units"][unit["unitId"]] = check_editable(*(parse(files[p]) for p in paths), files=files)
        except (KeyError, AttributeError, TypeError, ValueError, subprocess.SubprocessError, OSError):
            result["reasons"].append("L3-recheck-failed")
    return result


class MotionLibrary:
    def __init__(self, workspace, *, authorized=()):
        self.workspace = workspace
        self.root = workspace.motions
        self.authorized = set(authorized)

    def projects(self):
        return [self.workspace.root / p["path"] for p in self.workspace.projects if not p["readOnly"]]

    def export(self, path, manifest, files):
        return export_motion(path, manifest, files, projects=self.projects(), authorized=self.authorized)

    def get(self, fingerprint):
        if not re.fullmatch("[0-9a-f]{64}", fingerprint):
            raise ValueError("invalid package id")
        directory = self.root / fingerprint
        card = verified(directory / "card.json")
        manifest = verified(directory / "manifest.json")
        if card["contentSha256"] != fingerprint or manifest["contentSha256"] != fingerprint:
            raise ValueError("package identity mismatch")
        for name, expected in manifest["files"].items():
            valid_path(name)
            if sha((directory / name).read_bytes()) != expected:
                raise ValueError("untrusted-external-mutation")
        return card

    def ingest(self, path):
        try:
            return self._ingest(path)
        except (ValueError, TypeError, KeyError, AttributeError, zipfile.BadZipFile, zlib.error, RuntimeError,
                OSError, EOFError, RecursionError, NotImplementedError) as exc:
            return {"status": "quarantined", "reason": str(exc)[:180]}

    def _ingest(self, path):
        manifest, files, git = unpack(path)
        fingerprint = sha(canonical(bundle(manifest, files)))
        private = private_hashes(self.projects())
        safe, removed = sanitize(files, private, self.authorized)
        if removed or manifest.get("releaseSha256") in private:
            raise ValueError("private-or-unlicensed-asset")
        target = self.root / fingerprint
        if target.exists():
            return dict(status="duplicate", card=self.get(fingerprint))
        notes = clean(files.get("motion.md", b"").decode("utf-8-sig"))
        heading = re.search(r"^#\s+(.+)$", notes, re.M)
        title = clean(manifest.get("title") or manifest.get("name") or (heading[1] if heading else ""))
        if git and not notes:
            notes = clean(manifest.get("description", ""))
        if not isinstance(title, str) or not title or not isinstance(notes, str) or not notes:
            raise ValueError("missing design data")
        data = {}
        for key in ("style","timeline","tracks","slots","audio"):
            obj = parse(files[key + ".json"]) if key + ".json" in files else manifest.get(key, {})
            data[key] = clean(obj)
        if not isinstance(data["timeline"], dict):
            raise ValueError("invalid timeline")
        if not data["slots"]:
            data["slots"] = clean(manifest.get("contentSlots", []))
        # Raw instructions never enter the browser or the library's stored notes.
        safe["motion.md"] = notes.encode()
        capability = levels(manifest, safe, data["timeline"])
        card = dict(schema=SCHEMA, contentSha256=fingerprint, title=title, sourceFormat="MotionGit" if git else SCHEMA,
                    packageId=clean(manifest.get("packageId", fingerprint)), version=clean(manifest.get("version","unversioned")),
                    source=clean(manifest.get("source","external")), scope=clean(manifest.get("scope","reference")),
                    notes="<readonly-data>"+html.escape(notes)+"</readonly-data>", capability=capability,
                    tags=clean(manifest.get("tags", [])), modules=[clean(k) for k in safe if k.endswith((".js",".mjs"))],
                    collections=clean(manifest.get("collections",[])),legacyAliases=clean(manifest.get("legacyAliases",[])),
                    units=[clean({k: u[k] for k in ("unitId", "title", "intents", "requiredPhases",
                                                   "cardinality", "entry", "exit", "motionWindows", "audio", "minFrames", "maxFrames")
                                  if k in u}) for u in manifest.get("units", [])],
                    **data)
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            stage = Path(tmp) / "validated"
            stage.mkdir()
            save(stage / "card.json", card)
            normalized = {"style.json": canonical(card["style"]), "timeline.json": canonical(card["timeline"]),
                          "motion.md": card["notes"].encode()}
            for name, data in normalized.items():
                write(stage / name, data)
            index = {k: card[k] for k in ("packageId","version","title","sourceFormat","source","scope",
                                          "contentSha256","capability","units","tags")}
            # Inert blobs only. HTML/JS never has a host preview URL.
            for name, data in safe.items():
                blob = stage / (sha(data)+".blob")
                if not blob.exists():
                    write(blob, data)
                normalized[blob.name] = data
            inventory = canonical(bundle({}, safe))
            write(stage / "inventory.json", inventory)
            normalized["inventory.json"] = inventory
            save(stage / "manifest.json", bundle(index, normalized))
            os.rename(stage, target)
        return dict(status="imported", card=card)
