"""Provision and verify the optional local ASR runtime without changing the editor's Python."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import venv

HOME = Path(os.environ.get("AQIN_ASR_HOME",Path(os.environ.get("LOCALAPPDATA",Path.home()/".local/share"))/"Aqin/asr"))
PYTHON = HOME/("venv/Scripts/python.exe" if os.name=="nt" else "venv/bin/python")
BASE = ("https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/"
        "resolve/2365baeacb507f821a0c8120fcee3d484dba7a07/")
FACE_URL = ("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
            "face_detection_yunet/face_detection_yunet_2023mar.onnx")
FACE_SHA = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
FILES = {"model.int8.onnx":"c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51",
         "tokens.txt":"f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc",
         "LICENSE":"221c6df10b0931a5629adad671ea48fb7747e034c414b6d2bfa275bc3dd4ea17"}


def valid(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()==expected


def setup(local=None):
    HOME.mkdir(exist_ok=True,parents=True)
    if not PYTHON.exists():
        venv.create(HOME/"venv",with_pip=True)
    subprocess.run([str(PYTHON),"-m","pip","install","sherpa-onnx==1.12.39","numpy==2.4.2"],check=True)
    for name,digest in {**FILES,"yunet.onnx":FACE_SHA}.items():
        target=HOME/name
        if valid(target,digest):
            continue
        with tempfile.TemporaryDirectory(dir=HOME) as tmp:
            new=Path(tmp)/name
            if local:
                shutil.copyfile(Path(local)/name,new)
            else:
                url=FACE_URL if name=="yunet.onnx" else BASE+name
                with urllib.request.urlopen(url,timeout=120) as src,new.open("wb") as dest:
                    shutil.copyfileobj(src,dest)
            if not valid(new,digest):
                raise ValueError("模型文件校验失败 "+name)
            new.replace(target)
    print(HOME)


if __name__=="__main__":
    setup(sys.argv[1] if len(sys.argv)>1 else None)
