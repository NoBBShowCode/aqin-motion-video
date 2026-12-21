"""Isolated CPU worker. Only stdout is the UTF-8 JSON response."""
from pathlib import Path
import json
import re
import subprocess
import sys

RATE = 16000
PAUSE = re.compile(r"[，。!！?？、；,;…]$")


def windows(audio):
    import numpy as np
    offset = 0
    while len(audio)-offset > RATE*21:
        # Cut at the quietest 160ms valley near the end of the window.
        left = offset+RATE*12
        x = audio[left:offset+RATE*20].reshape(-1,320)
        energy = np.mean(x*x,axis=1)
        middle = int(np.argmin(np.convolve(energy,np.ones(8),mode="valid")))+4
        end = left+middle*320
        yield offset,end
        offset = end
    if offset<len(audio):
        yield offset,len(audio)


def to_lines(tokens, end):
    lines = []
    start, text, last = 0,"",0
    def emit(stop):
        nonlocal text
        if text.strip() and stop>start:
            lines.append(dict(startFrame=start,endFrame=stop,text=text.strip()))
        text = ""
    for i,(at,part) in enumerate(tokens):
        at = max(last,at)
        if at>=end:
            at=end-1
        # Group a short introductory word with the following phrase.
        if text and at>start and not PAUSE.fullmatch(part) and (at-last>26 or
                (part=="第" and at-start>=42) or
                (re.search(r"\d+个$",text) and len(text)>=12 and part not in ("至","到")) or
                (at-last>=21 and len(text)>=7 and not text.endswith(("是","到","至"))) or
                (PAUSE.search(text) and len(text.strip())>=4 and at-start>=34)
                or ((len(text+part)>15 or at-start>210 or (len(text)>=10 and part.isdigit()))
                    and at-start>=44 and not re.search(r"\d[个家]?[.到至-]?$",text))):
            emit(min(at,last+21) if at-last>26 else at)
        if not text:
            start = at
        text+=part
        last=at
    emit(min(end,last+25))
    return lines


def recognize(path, home):
    import numpy as np
    import sherpa_onnx
    rec=sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(home/"model.int8.onnx"),tokens=str(home/"tokens.txt"),
        num_threads=4,use_itn=True,language="auto")
    samples=np.frombuffer(subprocess.check_output(["ffmpeg","-nostdin","-loglevel","error","-i",str(path),
        "-map","0:a:0","-ac","1","-ar",str(RATE),"-f","f32le","-"]),np.float32)
    stamps=[]
    raw=[]
    for a,b in windows(samples):
        if np.max(np.abs(samples[a:b]))<.0005:
            continue
        stream=rec.create_stream()
        stream.accept_waveform(RATE,samples[a:b])
        rec.decode_stream(stream)
        result=stream.result
        raw.append(dict(startSample=a,endSample=b,text=result.text))
        if len(result.timestamps)!=len(result.tokens) or (result.text and not result.timestamps):
            raise ValueError("ASR 未返回有效时间戳，请提供带时码 SRT")
        for word,t in zip(result.tokens,result.timestamps):
            if word.startswith("<|") or not word:
                continue
            stamps.append((round(60*(a/RATE+t)),word.replace("▁"," ")))
    return dict(engine="SenseVoice-int8",version=sherpa_onnx.__version__,fps=60,sampleRate=RATE,
                tokens=stamps,raw=raw,lines=to_lines(stamps,len(samples)*60//RATE))


if __name__=="__main__":
    print(json.dumps(recognize(Path(sys.argv[1]), Path(sys.argv[2])),ensure_ascii=True))
