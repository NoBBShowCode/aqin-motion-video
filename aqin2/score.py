"""Write a finite original instrumental track before binding it to the project."""
import math
import wave
import numpy as np


def score(directory,frames):
    # A quiet 4/4 electric piano and muted bass arrangement, 96 bpm.
    path=directory/"NightNotes.wav"
    rate=24000
    beat=rate*5//8
    total=math.ceil((frames/60+.5)*rate)
    chords=[(38,53,57,60,64),(34,53,57,62,65),(41,53,57,60,67),(36,52,55,60,62),
            (38,53,57,60,64),(31,53,58,62,65),(34,53,57,60,62),(36,52,55,58,62)]
    rng=np.random.default_rng(1807)
    out=np.zeros(beat*8)
    def strike(start,note,gain,decay):
        first=round(start*beat)
        target=out[first:first+round(beat*3.95)]
        t=np.arange(len(target))/rate
        phase=2*np.pi*440*2**((note-69)/12)*t
        env=(1-np.exp(-t*90))*np.exp(-decay*t)*np.minimum(1,(len(t)/rate-t)*8)
        target+=gain*env*(np.sin(phase+.31*np.sin(phase*2)*np.exp(-t*5))+.13*np.sin(phase*2.002))
    with wave.open(str(path),"wb") as f:
        f.setparams((1,2,rate,0,"NONE","NONE"))
        for bar,start in enumerate(range(0,total,beat*4)):
            root,*chord=chords[bar%8]
            for j,n in enumerate(chord):
                strike(j*.035,n,.105,1.6)
            strike(0,root,.21,2)
            if bar%8!=7:
                strike(2.55,root+12,.095,3.1)
                strike(1.55,chord[(bar//2)%4]+12,.055,4.4)
                strike(3.25,chord[bar%3]+12,.042,4.8)
            for j in range(4):
                t=np.arange(rate//8)/rate
                offset=round((j+.52)*beat)
                out[offset:offset+len(t)]+=.018*np.diff(rng.normal(size=len(t)+1))*np.exp(-48*t)
            count=min(total-start,4*beat)
            fade=np.minimum(1,np.maximum(0,(frames/60-.05-(start+np.arange(count))/rate)/1.2))
            f.writeframes((np.clip(out[:count]*fade,-1,1)*32767).astype("<i2").tobytes())
            out[:4*beat]=out[4*beat:]
            out[4*beat:]=0
    return path
