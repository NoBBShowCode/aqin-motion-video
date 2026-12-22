"""Mix trusted stems without loading code or recipes from a project directory."""
import subprocess

from . import mix_recipe


def mix_stems(directory, duration, gain_db):
    gain = float(gain_db)
    if not -18 <= gain <= 6:
        raise ValueError("voice gain out of range")
    end = float(duration)
    volume = 1.0
    silence = ["-f", "lavfi", "-t", str(end), "-i", "anullsrc=r=48000:cl=stereo"]
    show = directory / "showaudio.wav"
    show_input = ["-i", show] if show.is_file() else silence
    trim = f",volume={gain}dB" if gain else ""
    filters = (f'[0:a]apad,highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=5:release=120,loudnorm=I=-16:TP=-1.5:LRA=9{trim},asplit=3[v][vsc][vsc2];'
                f'[1:a]volume=1.0[sh0];[sh0][vsc2]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=350[sh];'
                f'[2:a]volume={volume}[b];[b][vsc]sidechaincompress=threshold=0.05:ratio=3:attack=30:release=450[bd];'
                f'[3:a]volume=0.5,highpass=f=60[s];[v][sh][bd][s]amix=inputs=4:normalize=0:duration=longest,atrim=0:{end},alimiter=limit=0.92:level=false,loudnorm=I=-15.5:TP=-1.5:LRA=9,aresample=48000,alimiter=limit=0.84:level=false:latency=true[out]')

    cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", directory / "voice.wav",
           *show_input, "-i", directory / "bgm.wav", "-i", directory / "sfx.wav",
           "-filter_complex_threads", "1", "-filter_complex", filters, "-map", "[out]", "-c:a", "pcm_s16le", directory / "mix.wav"]
    result = subprocess.run(cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                            stdin=subprocess.DEVNULL, encoding="utf-8", capture_output=True, timeout=600)
    if result.returncode:
        raise ValueError("mix failed: " + result.stderr[-400:])
    mix_recipe.save(directory, end, volume, "file", filters)
