"""L3 requires two native replays with different text, media, layout and duration per unit."""
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import struct
import zlib

from . import HOME, UNITS, VERSION, compile_scene, contract
from ..storage import sha, canonical, save, verified

RECORD = HOME/"verified.json"
EXAMPLES = {
    "receipt": ("订单从哪里来", "成交"),
    "host": ("顾客会记住什么", "体验"),
    "focus": ("把视线移向谁", "使用者"),
    "proof": ("实际操作", "开箱"),
    "clock": ("时间花在了哪里", "等待"),
    "parts": ("结构细节", "分开看"),
    "album": ("交流现场", "一起参与"),
    "badge": ("社区", "收集反馈"),
    "path": ("经验如何传递", "共创"),
    "sketch": ("从一张草图开始", "改进设计"),
    "camera": ("记录现场", "出镜"),
    "recall": ("最后记住的", "名字"),
}


def fingerprint():
    files = [HOME/"component.mjs", HOME/"__init__.py", Path(__file__),
             *(HOME.parent/f for f in ("audit.mjs", "runtime.mjs", "time.mjs"))]
    return sha(canonical([VERSION, *(sha(f.read_bytes()) for f in files),
                          *(contract(s) for s in UNITS)]))


def swatch(i):
    # Procedural fixture: distinct scenery and palettes, no client photographs.
    def chunk(tag, b):
        return struct.pack(">I",len(b))+tag+b+struct.pack(">I",zlib.crc32(tag+b))
    def color(x,y):
        if (x-42-i*7)**2+(y-48)**2 < 21**2:
            return bytes((255,232,182))
        if y>96+abs(x-115+i*8)//2:
            return bytes((22,51,66))
        if y>59+abs(x-40-i*4)//2:
            return bytes((52+21*i,90,113))
        return bytes((213-y//2,i*14+72+y//4,105+y//2))
    rgb = b"".join(b"\0"+b"".join(color(x,y) for x in range(160)) for y in range(160))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",160,160,8,2,0,0,0))
            +chunk(b"IDAT",zlib.compress(rgb))+chunk(b"IEND",b""))


def sample(kind, case):
    spec = contract(kind)
    duration = [85, 105][case]
    layout = spec["layouts"][case]
    amount = spec["cardinality"]["media"][1-case]
    slots = [("img"+str(i),0) for i in range(amount)]
    title, word = EXAMPLES[kind]
    props = dict(heading=["新的方向", title][1-case], accent=["#F52D40","#347FE0"][case],
                 beat=[39,64][case])
    if not case or kind in ("focus","path"):
        props["after"] = [word,"共同成长"][case]
    if kind in ("focus","path"):
        props["before"] = ["观察者","独自探索"][case]
    if kind == "host":
        props.update(zoom=5+case,cx=52,cy=28)
    raw,node = compile_scene(kind,layout,duration,props,slots,transition=bool(case),exit_wipe=not case)
    keys = [b["assetId"] for b in node["motionBindings"]]
    assets = {k:dict(src=f"/sample{i+case}.png") for i,k in enumerate(keys)}
    scene = dict(sceneId="sample",startFrame=0,endFrame=duration,nodes=[node])
    doc = dict(revisionId="sample",assets=assets,scenes=[scene],
               canvas=dict(width=node["width"],height=node["height"],fps=60,durationFrames=duration))
    return doc,{node["component"]:raw}


def expected(doc):
    node = doc["scenes"][0]["nodes"][0]
    return dict(scene=sha(canonical(doc)), frames=doc["canvas"]["durationFrames"],
                labels=sorted(v for k,v in node["props"].items() if k in ("heading","after","before")),
                slots=len(node["motionBindings"]))


def certified():
    try:
        record = verified(RECORD)
        if record["engine"] != fingerprint():
            return {}
        out = {}
        for kind in UNITS:
            runs = record["runs"].get(kind,[])
            if len(runs)!=2 or set(runs[0]["labels"]) & set(runs[1]["labels"]):
                continue
            if all(r["animated"] and r["comparisons"]>0 and
                   r["sample"] == expected(sample(kind,i)[0]) and r["sample"]["labels"] == r["labels"]
                   for i,r in enumerate(runs)):
                out[kind] = dict(level="L3", proof=sha(canonical([record["engine"],runs])))
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def verify():
    import cv2
    import numpy as np
    from ..packages import run_audit
    record = dict(engine=fingerprint(), runs={})
    base = {f"sample{i}.png": swatch(i) for i in range(7)}
    def replay(kind):
        files = dict(base)
        jobs = []
        for i in range(2):
            doc, modules = sample(kind,i)
            files.update(modules)
            jobs.append(dict(project=doc))
        jobs.append(dict(project=jobs[0]["project"],stillFrame=64))
        try:
            *reports, still = run_audit(jobs,files)
        except Exception as err:
            print(kind,str(getattr(err,"stderr",err))[-850:],flush=True)
            raise
        runs = []
        for job, r in zip(jobs,reports):
            want = expected(job["project"])
            if (not r["ok"] or r["geometryFrames"]!=want["frames"] or not r["animated"]
                    or not r["comparisons"] or sorted(r["canvasLabels"])!=want["labels"]
                    or r["visibleItems"]!=len(want["labels"])):
                raise ValueError((kind,r["issues"][:2],r["canvasLabels"],r["visibleItems"],want))
            runs.append(dict(sample=want, labels=sorted(r["canvasLabels"]), animated=True,
                             comparisons=len(r["comparisons"])))
        image = cv2.imdecode(np.frombuffer(b64decode(still["png"]),np.uint8),cv2.IMREAD_COLOR)
        _, jpg = cv2.imencode(".jpg",cv2.resize(image,(216,384),interpolation=cv2.INTER_AREA))
        print(kind, "PASS",flush=True)
        return kind,runs,jpg.tobytes()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(replay, UNITS))
    if record["engine"] != fingerprint():
        raise ValueError("source changed during proof")
    (HOME/"covers").mkdir(exist_ok=True)
    for kind, runs, cover in results:
        record["runs"][kind]=runs
        (HOME/"covers"/(kind+".jpg")).write_bytes(cover)
    save(RECORD,record,replace=True)
    if set(certified()) != set(UNITS):
        raise ValueError("incomplete L3 proof")


if __name__ == "__main__":
    verify()
