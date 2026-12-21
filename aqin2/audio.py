"""Prepare sample-exact stems, keep event lengths, then use the v1 sidechain recipe."""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import wave

import numpy as np

from .legacy import ROOT, audiolib, digest, mix_recipe, music_policy
from .storage import sha

_GENERATOR = threading.Lock()


def pcm(path, start=0, length=None):
    args = ["ffmpeg","-v","error","-nostdin","-xerror","-i",str(path),"-map","0:a:0",
            "-ac","2","-ar","48000"]
    if length is not None:
        args += ["-af",f"aresample=48000,atrim=start_sample={start}:end_sample={start+length}"]
    data = subprocess.run(args+["-f","s16le","pipe:1"],capture_output=True,check=True).stdout
    if length is not None and len(data)!=length*4:
        raise ValueError("audio interval not covered")
    return data


def wav(path,data):
    with wave.open(str(path),"wb") as f:
        f.setparams((2,2,48000,0,"NONE",""))
        f.writeframes(data)


def metrics(path):
    result=subprocess.run(["ffmpeg","-nostdin","-hide_banner","-i",str(path),"-vn","-af",
                           "loudnorm=I=-15.5:TP=-1.2:LRA=9:print_format=json","-f","null","-"],
                          check=True,encoding="utf-8",capture_output=True)
    report=json.loads(re.findall(r'\{[^{}]*"input_i"[^{}]*\}',result.stderr)[-1])
    loud,peak=float(report["input_i"]),float(report["input_tp"])
    if not math.isfinite(loud+peak) or abs(loud+15.5)>1 or peak>-1.2:
        raise ValueError(f"mastering limits: {loud} LUFS, {peak} dBTP")
    return dict(integratedLufs=loud,truePeakDb=peak)


def asset_path(project,asset):
    path=(project.path/asset["path"]).resolve(strict=True)
    if path.parent not in (project.path/"source",project.path/"assets") or digest(path)["sha256"]!=asset["sha256"]:
        raise ValueError("asset identity mismatch")
    return path


def synthesize(events,frames,directory):
    track=np.zeros((frames*735,2))
    ids=set()
    records=[]
    for e in events:
        at=e["outputFrame"]
        if type(at)!=int or not 0<=at<frames or not e.get("eventId") or e["eventId"] in ids:
            raise ValueError("invalid sound event")
        ids.add(e["eventId"])
        kind=e.get("soundId",e.get("type"))
        cue=dict(type={"soft-confirm-tick":"tick"}.get(kind,kind),eventId=e["eventId"]+"/"+str(e.get("generatorSeed",0)),
                 g=e.get("gain",1),p=e.get("pan",0))
        if "d" in e:
            if not 0<e["d"]<=60:
                raise ValueError("invalid generator duration")
            cue["d"]=e["d"]
        with _GENERATOR:
            data=audiolib.render_event(cue,wet=e.get("wet",False))
        start=at*735
        end=start+len(data)
        if end>len(track):
            raise ValueError("insufficient-sfx-tail: "+e["eventId"])
        track[start:end]+=data
        records.append(dict(eventId=e["eventId"],outputFrame=at,startSample=start,endSample=end,
                            sampleRate=audiolib.SR,sha256=sha(data.tobytes()),preserveTailAcrossCut=True))
    audiolib.write_wav(str(directory/"sfx.wav"),track)
    return records


def mix(project,state,events,directory):
    plan=state["audioPlan"]
    edit=state["editMap"]
    frames=edit["editedFrames"]
    duration=frames/60
    samples=frames*800
    source=asset_path(project,edit["source"])
    voice_id=plan.get("voice",{}).get("sourceAssetId")
    if voice_id and state["assets"][voice_id]["sha256"]!=edit["source"]["sha256"]:
        raise ValueError("narration source mismatch")
    raw=pcm(source)
    if len(raw)<edit["sourceFrames"]*3200:
        raise ValueError("voice span underflow")
    voice=b"".join(raw[s["sourceStartSample"]*4:s["sourceEndSample"]*4] for s in edit["kept"])
    if len(voice)!=samples*4:
        raise ValueError("voice duration mismatch")
    wav(directory/"voice.wav",voice)
    music=dict(plan.get("music") or {})
    if music.get("mode")=="track":
        asset=state["assets"][music["assetId"]]
        music.update(path=str(asset_path(project,asset)),sha256=asset["sha256"],
                     offset=music.get("assetOffsetSeconds",music.get("offset")))
    binding,_=music_policy.selection(music,project.path,duration)
    bgm=bytes(samples*4) if binding["mode"]=="none" else pcm(binding["path"],round(binding["offset"]*48000),samples)
    wav(directory/"bgm.wav",bgm)
    if "showAudio" in plan:
        show=plan["showAudio"]
        wav(directory/"showaudio.wav",pcm(asset_path(project,state["assets"][show["assetId"]]),
                                         show["trimStartFrame"]*800,samples))
    records=synthesize(events,frames,directory)
    if plan.get("silentSample") is True:
        if events or binding["mode"]!="none" or "showAudio" in plan or any(voice):
            raise ValueError("silent sample contains audio")
        wav(directory/"mix.wav",voice)
        hashes={p.name:digest(p)["sha256"] for p in directory.glob("*.wav")}
        return dict(sounds=[],music=dict(mode="none"),voiceSha256=sha(voice),samples=samples,
                    recipe=dict(mode="silent-sample",fileSha256=hashes),metrics=dict(silent=True))
    volume=mix_recipe.volume(plan.get("musicVolume",.5))
    # Run v1 in a new private stem directory. Nothing supplied by the project is imported as Python.
    result=subprocess.run([sys.executable,"-X","utf8",str(ROOT/"scripts/pipeline.py"),"mix",str(directory),str(volume)],
                          env=dict(os.environ,END=str(duration),VOICE="file",PYTHONUTF8="1",PYTHONIOENCODING="utf-8"),
                          stdin=subprocess.DEVNULL,encoding="utf-8",capture_output=True,timeout=600)
    if result.returncode:
        raise ValueError("mix failed: "+result.stderr[-400:])
    recipe=mix_recipe.read(directory)
    if recipe["filterComplex"].count("sidechaincompress")!=2:
        raise ValueError("sidechain missing")
    output=directory/"mix.wav"
    with wave.open(str(output),"rb") as f:
        if f.getframerate()!=48000 or f.getnframes()!=samples:
            raise ValueError("mixed PCM clock mismatch")
    return dict(sounds=records,music={k:v for k,v in binding.items() if k!="path"},voiceSha256=sha(voice),
                samples=samples,recipe=recipe,metrics=metrics(output))
