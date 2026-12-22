"""Integrity checks shared by repair and delivery."""
import hashlib
import wave
from pathlib import Path
from .color_management import fingerprint_file


def require(ok,message):
    if not ok:raise ValueError(message)


def tree_identity(root):
    h=hashlib.sha256();count=0
    for p in sorted(Path(root).rglob('*.jpg')):
        record=p.relative_to(root).as_posix()+':'+fingerprint_file(p)['sha256']+'\n'
        h.update(record.encode());count+=1
    return dict(sha256=h.hexdigest(),frames=count)


def read_pcm(path):
    import numpy as np
    with wave.open(str(path),'rb') as f:
        require(f.getframerate()==48000 and f.getsampwidth()==2,'Repair PCM must be 48kHz signed 16-bit')
        return np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').reshape(-1,f.getnchannels()).copy()
