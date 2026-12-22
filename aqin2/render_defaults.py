"""Local render preferences. Never read defaults from a project or a portable archive."""
import json
import os
from pathlib import Path
import socket


def local_defaults():
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home()/".config")
    path = base/"Aqin"/"render-defaults.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict) or data.get("schema") != "aqin-render-defaults/1":
        raise ValueError(f"Invalid render preferences in {path}")
    if data.get("hostname") != socket.gethostname():
        return {}
    if (data.get("gpu","auto") not in ("off","auto")
            or data.get("encoder","auto") not in ("cpu","auto")
            or data.get("incremental","auto") not in ("off","auto")
            or not isinstance(data.get("signature",True),bool)):
        raise ValueError(f"Invalid render preferences in {path}")
    return data


def encoder_mode():
    return os.environ.get("AQIN_ENCODER") or local_defaults().get("encoder","auto")


def incremental_enabled():
    return (os.environ.get("AQIN_INCREMENTAL") or local_defaults().get("incremental","auto")) != "off"


def signature_enabled(state):
    defaults = state.get("artDirection", {}).get("safeZones", {}).get("signature", {})
    value = state.get("outputSignature", defaults)
    if "enabled" in value:
        return value["enabled"]
    return local_defaults().get("signature",True)
