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
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def pcm(path, start=0, length=None):
    args = ["ffmpeg","-v","error","-nostdin","-xerror","-i",str(path),"-map","0:a:0",
            "-ac","2","-ar","48000"]
    if length is not None:
        args += ["-af",f"aresample=48000,atrim=start_sample={start}:end_sample={start+length}"]
    data = subprocess.run(args+["-f","s16le","pipe:1"],capture_output=True,check=True,creationflags=_NO_WINDOW).stdout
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
                          check=True,encoding="utf-8",capture_output=True,creationflags=_NO_WINDOW)
    report=json.loads(re.findall(r'\{[^{}]*"input_i"[^{}]*\}',result.stderr)[-1])
    loud,peak=float(report["input_i"]),float(report["input_tp"])
    if not math.isfinite(loud+peak) or peak>-1.2:
        raise ValueError(f"mastering limits: {loud} LUFS, {peak} dBTP")
    return dict(integratedLufs=loud,truePeakDb=peak,**({"warning":"响度偏离目标区间"} if abs(loud+15.5)>1 else {}))


def asset_path(project,asset):
    path=(project.path/asset["path"]).resolve(strict=True)
    if path.parent not in (project.path/"source",project.path/"assets") or digest(path)["sha256"]!=asset["sha256"]:
        raise ValueError("asset identity mismatch")
    return path


def music_mode(state):
    mode = (state.get("audioPlan", {}).get("music") or {}).get("mode")
    # The original keepMix writer emitted "none" plus this director flag.
    if mode in (None, "none") and state.get("artDirection", {}).get("director", {}).get("audio") == "source mix":
        return "embedded-in-source-mix"
    if mode not in (None, "track", "none", "embedded-in-source-mix"):
        raise ValueError("invalid music mode")
    return mode or "none"


def sound_samples(e):
    kind=e.get("soundId",e.get("type"))
    cue=dict(type={"soft-confirm-tick":"tick"}.get(kind,kind),eventId=e["eventId"]+"/"+str(e.get("generatorSeed",0)),
             g=e.get("gain",1),p=e.get("pan",0))
    if "d" in e:
        if not 0<e["d"]<=60:
            raise ValueError("invalid generator duration")
        cue["d"]=e["d"]
    with _GENERATOR:
        data=audiolib.render_event(cue,wet=e.get("wet",False))
    return data


def edited_voice(source, edit):
    samples=edit["editedFrames"]*800
    raw=pcm(source)
    if len(raw)<edit["sourceFrames"]*3200:
        raise ValueError("voice span underflow")
    voice=b"".join(raw[s["sourceStartSample"]*4:s["sourceEndSample"]*4] for s in edit["kept"])
    if len(voice)!=samples*4:
        raise ValueError("voice duration mismatch")
    return voice


def timed_samples(e,frames):
    data=sound_samples(e)
    remaining=(frames-e["outputFrame"])*735
    if e.get("mute"):
        return np.zeros_like(data[:remaining])
    if len(data)>remaining and e.get("fadeTail"):
        data=data[:remaining].copy()
        length=min(remaining,4410)
        data[-length:]*=np.linspace(1,0,length)[:,None]
    return data


def rms(samples):
    return round(float(np.sqrt(np.mean(np.square(samples.astype(float))))),8)


def synthesize(events,frames,directory,master=1):
    track=np.zeros((frames*735,2))
    ids=set()
    records=[]
    for e in events:
        at=e["outputFrame"]
        if type(at)!=int or not 0<=at<frames or not e.get("eventId") or e["eventId"] in ids:
            raise ValueError("invalid sound event")
        ids.add(e["eventId"])
        data=timed_samples(e,frames)*master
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
    voice=edited_voice(source,edit)
    wav(directory/"voice.wav",voice)
    music=dict(plan.get("music") or {})
    mode=music_mode(state)
    if mode=="embedded-in-source-mix":
        music=dict(mode="none")
    if mode=="track":
        asset=state["assets"][music["assetId"]]
        music.update(path=str(asset_path(project,asset)),sha256=asset["sha256"],
                     offset=music.get("assetOffsetSeconds",music.get("offset")))
    volume=mix_recipe.volume(music.pop("volume",plan.get("musicVolume",.5)))
    binding,_=music_policy.selection(music,project.path,duration)
    bgm=bytes(samples*4) if binding["mode"]=="none" else pcm(binding["path"],round(binding["offset"]*48000),samples)
    # Deliver the actual pre-ducking stem. The graph reads it at unity gain.
    bgm=np.clip(np.rint(np.frombuffer(bgm,"<i2")*volume),-32768,32767).astype("<i2").tobytes()
    wav(directory/"bgm.wav",bgm)
    if "showAudio" in plan:
        show=plan["showAudio"]
        wav(directory/"showaudio.wav",pcm(asset_path(project,state["assets"][show["assetId"]]),
                                         show["trimStartFrame"]*800,samples))
    records=synthesize(events,frames,directory,plan.get("sfxMasterGain",1))
    if plan.get("silentSample") is True:
        if events or binding["mode"]!="none" or "showAudio" in plan or any(voice):
            raise ValueError("silent sample contains audio")
        wav(directory/"mix.wav",voice)
        hashes={p.name:digest(p)["sha256"] for p in directory.glob("*.wav")}
        return dict(sounds=[],music=dict(mode="none"),voiceSha256=sha(voice),samples=samples,
                    recipe=dict(mode="silent-sample",fileSha256=hashes),metrics=dict(silent=True))
    db=plan.get("voice",{}).get("gainDb",0)
    levels=dict(voice=rms(np.frombuffer(voice,"<i2")/32768*10**(db/20)),
                music=rms(np.frombuffer(bgm,"<i2")/32768),
                effects=rms(np.frombuffer(pcm(directory/"sfx.wav"),"<i2")/32768))
    # Run v1 in a new private stem directory. Nothing supplied by the project is imported as Python.
    # Give the mix worker a hidden console that its own FFmpeg children inherit.
    python=Path(sys.executable)
    if python.name.lower()=="pythonw.exe":
        python=python.with_name("python.exe")
    result=subprocess.run([str(python),"-X","utf8",str(ROOT/"scripts/pipeline.py"),"mix",str(directory),"1"],
                          creationflags=_NO_WINDOW,
                          env=dict(os.environ,END=str(duration),AQIN_VOICE_DB=str(db),VOICE="file",PYTHONUTF8="1",PYTHONIOENCODING="utf-8"),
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
    return dict(sounds=records,music={**{k:v for k,v in binding.items() if k!="path"},"mode":mode,"volume":volume},voiceSha256=sha(voice),
                samples=samples,recipe=recipe,stemRms=levels,metrics=metrics(output))
