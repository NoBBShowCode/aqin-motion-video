"""Opt-in local installation for the director path. No customer input is uploaded."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .vision import HOME

BASE="https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main/"
FILES={
    "onnx/vision_model_quantized.onnx":"583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
    "onnx/text_model_quantized.onnx":"73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a",
    "tokenizer.json":"f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
    "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx":
        "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8",
}


def verify(path,expected):
    if not path.is_file():
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source,"sha256").hexdigest()==expected


def main():
    HOME.mkdir(parents=True,exist_ok=True)
    for name,expected in FILES.items():
        url=name if name.startswith("https://") else BASE+name
        dest=HOME/Path(name).name
        if verify(dest,expected):
            continue
        with tempfile.TemporaryDirectory(dir=HOME) as cache:
            target=Path(cache)/dest.name
            subprocess.run(["curl","-fsSL","--proto","=https","--proto-redir","=https","--max-time","240",
                            "--retry","2","-o",str(target),url],check=True)
            if not verify(target,expected):
                raise ValueError("模型摘要变化，安装中止 "+name)
            os.replace(target,dest)
    dep=HOME/("py%d%d"%sys.version_info[:2])
    if not (dep/"onnxruntime").is_dir():
        subprocess.run([sys.executable,"-m","pip","install","--only-binary=:all:",
                        "--target",str(dep),"--no-deps","onnxruntime>=1.20,<2","flatbuffers","packaging","protobuf"],check=True)
    from .vision import Vision
    Vision()
    print("Aqin director models ready",HOME)


if __name__=="__main__":
    main()
