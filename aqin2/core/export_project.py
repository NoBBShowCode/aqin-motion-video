"""Probe and validate a rendered stream and its presentation clock."""
from fractions import Fraction
import os
from pathlib import Path
import subprocess
import json
import math

from .color_management import verify_color

EXPORT_SCHEMA = 'aqin-motion-video-export/v1'


def run(args):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise RuntimeError(f"{Path(str(args[0])).name} failed ({result.returncode}):\n{result.stderr[-6000:]}")
    return result.stdout


def probe(file):
    return json.loads(run(['ffprobe', '-v', 'error', '-count_frames', '-show_streams',
                           '-show_format', '-of', 'json', file]))


def verify(file, count, fps, width, height, audio=False):
    data = probe(file)
    video = next((s for s in data.get('streams', []) if s['codec_type'] == 'video'), {})
    expected = {'frames': count, 'fps': fps, 'width': width, 'height': height,
                'duration': count / fps, 'audio_required': audio}
    actual = {key: video.get(key) for key in ('nb_read_frames', 'width', 'height',
              'avg_frame_rate', 'r_frame_rate', 'time_base', 'start_pts', 'start_time',
              'duration_ts', 'duration')}
    actual['format'] = {key: data.get('format', {}).get(key) for key in ('start_time', 'duration')}
    actual['audio_present'] = any(s['codec_type'] == 'audio' for s in data.get('streams', []))
    errors = []
    try:
        if int(video.get('nb_read_frames', -1)) != count:
            errors.append('frame_count')
    except (TypeError, ValueError):
        errors.append('frame_count')
    if video.get('width') != width or video.get('height') != height:
        errors.append('dimensions')
    try:
        if abs(float(Fraction(video.get('avg_frame_rate', '0/1'))) - fps) > 1e-6:
            errors.append('frame_rate')
    except (TypeError, ValueError, ZeroDivisionError):
        errors.append('frame_rate')
    try:
        duration = float(video.get('duration', 0))
        if not math.isfinite(duration) or abs(duration - count / fps) > 1 / fps + .001:
            errors.append('duration')
    except (TypeError, ValueError):
        errors.append('duration')
    if audio and not actual['audio_present']:
        errors.append('audio_missing')
    if errors:
        raise RuntimeError(f'Media verification mismatch: {file}\n' + json.dumps(
            {'mismatches': errors, 'expected': expected, 'actual': actual}, ensure_ascii=False))
    return data


def verify_frame_clock(file, count, fps):
    """Check every decoded display timestamp, not only average FPS/endpoints."""
    data = json.loads(run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                          '-show_frames', '-show_entries', 'frame=best_effort_timestamp_time',
                          '-of', 'json', file]))
    frames = data.get('frames', [])
    if len(frames) != count:
        raise RuntimeError(f'Frame clock count mismatch: expected {count}, got {len(frames)}')
    maximum = 0.0
    for i, frame in enumerate(frames):
        try:
            actual = float(frame['best_effort_timestamp_time'])
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeError(f'Missing/invalid display timestamp at frame {i}') from exc
        error = abs(actual - i / fps)
        # ffprobe prints microseconds; 2us tolerates decimal formatting without
        # accepting a missing/repeated frame or a half-frame timing jump.
        if not math.isfinite(actual) or error > 2e-6:
            raise RuntimeError(f'Frame clock discontinuity at frame {i}: got {actual}, expected {i / fps}')
        maximum = max(maximum, error)
    return {'frames': count, 'fps': fps, 'max_error_seconds': maximum,
            'verification': 'every decoded display timestamp matches frame / fps'}
