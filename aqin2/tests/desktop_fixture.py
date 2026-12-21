"""Synthetic, local audio and archives for UI acceptance."""
from pathlib import Path
import sys
import subprocess
import zipfile
import numpy as np

from aqin2.audio import wav
from aqin2.storage import canonical
from aqin2.packages import bundle


def build(folder):
    t=np.arange(96000)
    data=np.repeat(4500*np.sin(2*np.pi*330*t/48000),2).astype("<i2").tobytes()
    wav(folder/"voice.wav",bytes(96000*4)+data)
    wav(folder/"next.wav",data)
    wav(folder/"long.wav",data*6)
    # Two independent, fully tagged picture sources. The speaker has a silent two-second lead-in.
    for kind in ("speaker","screen"):
        args=["ffmpeg","-v","error","-nostdin","-f","lavfi","-i",
              "testsrc2=size=128x96:rate=60:duration=4"]
        if kind=="speaker":
            args+=["-i",str(folder/"voice.wav"),"-c:a","alac"]
        subprocess.run([*args,"-vf",("hflip," if kind=="screen" else "")+
                        "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
                        "-c:v","libx264","-x264-params","colorprim=bt709:transfer=bt709:colormatrix=bt709",
                        "-color_range","tv","-pix_fmt","yuv420p",str(folder/(kind+".mp4"))],
                       encoding="utf-8",check=True)
    (folder/"v1").mkdir()
    (folder/"v1/index.html").write_text("read only",encoding="utf-8")
    for name,title,demo in [
        ("trio.motion","三角色分工","window.setProps=p=>window.n=p.count;window.renderAt=f=>{document.body.textContent='Group '+n+' / '+f}"),
        ("motion.md.zip","纸面指引",""),("broken.zip","演示失败","throw Error('bad')")]:
        files={"motion.md":"分流到不同工作线".encode(),"style.json":b'{"colors":["#385AC2"]}'}
        if demo:
            files["preview.html"]=("<script>"+demo+"</script>").encode()
        manifest=bundle(dict(title=title,packageId=name,previewProps=dict(count=3),canvas=dict(width=360,height=640)),files)
        with zipfile.ZipFile(folder/name,"x") as z:
            z.writestr("manifest.json",canonical(manifest))
            for k,v in files.items():
                z.writestr(k,v)
    (folder/"bad.motion").write_bytes(b"broken")


if __name__=="__main__":
    build(Path(sys.argv[1]))
