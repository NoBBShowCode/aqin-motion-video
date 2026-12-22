"""Generate an offline receipt scene in a fresh workspace, for desktop acceptance."""
from pathlib import Path
import subprocess
import sys
import numpy as np
from aqin2.audio import wav
from aqin2.legacy import evidence
from aqin2.polish import compile_scene
from aqin2.storage import Workspace, Timeline


def build(root,layout):
    ws=Workspace(root)
    p=ws.create("字幕与音效验收")
    data=np.arange(96000)*2*np.pi/48000
    for name,hz in [("voice",440),("music",220)]:
        wav(root/(name+".wav"),np.repeat(4200*np.sin(data*hz),2).astype("<i2").tobytes())
    voice=p.ingest(root/"voice.wav",source=True)
    music=p.ingest(root/"music.wav")
    assets=dict(voice=voice,music=music)
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=gray:s=240x120:d=2:r=60",
                    "-i",str(root/"voice.wav"),"-c:v","libx264","-c:a","aac",str(root/"demo.mp4")],check=True)
    body,n=compile_scene("receipt",layout,120,dict(heading="订单记录",after="确认"),[])
    (p.path/"scenes"/n["component"]).write_bytes(body)
    lines=["订单核对完成","配乐测试"]
    ev=evidence.from_text("".join(lines),[dict(start=0,end=6),dict(start=6,end=10)])
    refs=[u["id"] for u in ev["units"]]
    width,height=n["width"],n["height"]
    sub=[dict(nodeId="subtitle-"+str(i),type="subtitle-layer",semanticRole="subtitle-safe-zone",
              x=round(width*.20),y=round(height*.81),width=round(width*.60),height=168,fontSize=46,
              fontWeight=700,text=text,inFrame=60*i,outFrame=60*(i+1),color="#102246") for i,text in enumerate(lines)]
    scene=dict(sceneId="s1",startFrame=0,endFrame=120,anchors=[],ownershipRefs=refs,
               supportingRefs={x["nodeId"]+".text":[ref] for x,ref in zip(sub,refs)},nodes=[n,*sub])
    event=dict(eventId="hit",soundId="whoosh",gain=.4,d=.8,anchor=dict(clock="edited-narration",frame=32))
    p.draft(dict(canvas=dict(width=width,height=height,layout=layout,fps=60,durationFrames=120),
                 artDirection={},assets=assets,editMap=Timeline.create(voice,120).data,contentEvidence=ev,
                 scenes=[scene],locks=[],audioPlan=dict(music=dict(mode="track",assetId="music",assetOffsetSeconds=0),
                 soundEvents=[event],voice=dict(sourceAssetId="voice"))),base=None)
    p.accept()


if __name__=="__main__":
    build(Path(sys.argv[1]),sys.argv[2])
