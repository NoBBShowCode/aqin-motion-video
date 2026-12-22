"""Read-only inspection of the video, Live Stage samples and revision history."""
import argparse
import json
import subprocess
from pathlib import Path
import cv2
import numpy as np

from aqin2.legacy import color_management
from aqin2.storage import Workspace, read


def compare(root):
    workspace=Workspace(root)
    project=workspace.open(workspace.projects[0]["projectId"])
    state=project.snapshot()
    rid=state["revisionId"]
    folder=next((project.path/"exports").glob(rid+"-*/delivery-receipt.json")).parent
    receipt=read(folder/"delivery-receipt.json")
    assert receipt["verification"]["status"]=="verified"
    video=folder/"video.mp4"
    assert color_management.fingerprint_file(video)["sha256"]==receipt["verification"]["output_sha256"]
    report=read(folder/"review-report.json")
    assert report["ok"] and report["geometryFrames"]==state["canvas"]["durationFrames"]
    data=dict(revision=rid,geometry=report["geometryFrames"],warnings=len(report.get("warnings",[])),
              checks=len(report["comparisons"]),audio=receipt["audio"]["metrics"],
              stems=receipt["audio"].get("stemRms"),frames=[],output=receipt["verification"]["output_sha256"])
    vf=color_management.image_plan(video)["filter"]
    for file in sorted((root/"evidence").glob("live-*.png")):
        f=int(file.stem.split("-")[1])
        live=cv2.imdecode(np.fromfile(file,np.uint8),cv2.IMREAD_COLOR)
        image=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-ss",str(f/60),"-i",str(video),
            "-frames:v","1","-an","-vf",vf,"-f","image2pipe","-vcodec","png","pipe:1"])
        decoded=cv2.imdecode(np.frombuffer(image,np.uint8),cv2.IMREAD_COLOR)
        (file.parent/f"decoded-{f}.png").write_bytes(image)
        delta=cv2.absdiff(live,decoded)
        h,w=live.shape[:2]
        x=w-(256 if w<h else 224)
        y=78 if w<h else 42
        roi=delta[y:y+76,x:x+196]
        def edges(a):
            return cv2.Canny(cv2.cvtColor(a,cv2.COLOR_BGR2GRAY),70,140)>0
        ref,other=edges(live),edges(decoded)
        nearby=cv2.dilate(other.astype("uint8"),np.ones((5,5),np.uint8))
        match=float(nearby[ref].mean()) if ref.any() else 1
        row=dict(frame=f,mean=round(float(delta.mean()),3),p95=int(np.percentile(delta,95)),
                 signatureMAE=round(float(roi.mean()),3),edgeRecall=round(match,4))
        data["frames"].append(row)
    assert len(data["frames"])>=3
    print(json.dumps(data,ensure_ascii=False,indent=2))
    (root/"evidence"/"comparison.json").write_text(json.dumps(data,indent=2),encoding="utf8")
    for row in data["frames"]:
        assert row["mean"]<10 and row["signatureMAE"]<15 and row["edgeRecall"]>.8,row


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("workspace",type=Path)
    compare(parser.parse_args().workspace)
