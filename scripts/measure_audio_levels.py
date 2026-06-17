#!/usr/bin/env python3
"""Measure perceived loudness of every audio track and emit per-track gain
multipliers that normalize them to a common target.

Usage (from games/cantillon-crush/):
    python scripts/measure_audio_levels.py

What it does:
    1. Walks assets/audio/*.mp3
    2. For each track, runs ffmpeg's EBU R128 integrated-loudness filter
       (`loudnorm`) which is the modern broadcast-standard loudness measure.
       Falls back to a simple RMS measurement via pygame if ffmpeg is missing.
    3. Picks the LOUDEST track as the reference (its gain = 1.0) and computes
       linear gain multipliers for the others so they all play at the same
       perceived loudness as the reference.
    4. Prints the numbers in a Python dict literal you can paste straight into
       cantillon_crush/audio.py's _TRACK_GAIN table.

Why: pygame.mixer.music.set_volume() takes a linear 0..1 multiplier per
track. Knowing each track's loudness in LUFS, the multiplier to bring it down
to the reference is 10^((ref_lufs - track_lufs) / 20). Tracks louder than the
reference get multipliers < 1; tracks quieter would need multipliers > 1
(which we cap at 1.0 since we can't make pygame play LOUDER than 100%).

Production use: run this once per audio asset change and paste the dict.
The script does NOT modify audio.py itself — it just prints; you review the
numbers and decide.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
AUDIO_DIR = PROJECT_DIR / "assets" / "audio"


def have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def measure_ffmpeg(path: Path) -> float | None:
    """Return integrated loudness in LUFS via ffmpeg loudnorm, or None on error."""
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
        "-af", "loudnorm=print_format=json", "-f", "null", "-",
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None
    # ffmpeg writes loudnorm's JSON block to stderr at the END of its output.
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, flags=re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
        return float(data["input_i"])
    except (ValueError, KeyError):
        return None


def measure_pygame_rms(path: Path) -> float | None:
    """Fallback: load the file via pygame and compute RMS-in-dB.

    Less accurate than EBU R128 but works when ffmpeg isn't installed.
    Result is RMS dB relative to full scale (0 dBFS = max possible), not LUFS,
    so comparing files measured this way IS still meaningful — they're all on
    the same scale.
    """
    try:
        import numpy as np
        import pygame
    except ImportError:
        return None
    if not pygame.mixer.get_init():
        pygame.mixer.pre_init(44100, -16, 2, 1024)
        pygame.mixer.init()
    try:
        snd = pygame.mixer.Sound(str(path))
    except pygame.error:
        return None
    arr = pygame.sndarray.samples(snd).astype("float64") / 32768.0
    if arr.ndim > 1:
        arr = arr.mean(axis=1)
    rms = math.sqrt((arr ** 2).mean()) if len(arr) else 0.0
    return 20 * math.log10(max(rms, 1e-9))


def main() -> int:
    if not AUDIO_DIR.is_dir():
        print(f"audio dir not found: {AUDIO_DIR}", file=sys.stderr)
        return 1

    mp3s = sorted(p for p in AUDIO_DIR.glob("*.mp3"))
    if not mp3s:
        print(f"no mp3s in {AUDIO_DIR}", file=sys.stderr)
        return 1

    use_ffmpeg = have_ffmpeg()
    method = "ffmpeg loudnorm (EBU R128, LUFS)" if use_ffmpeg else "pygame RMS (dBFS)"
    print(f"Measuring {len(mp3s)} tracks via {method}...")
    print()

    results: dict[str, float] = {}
    for p in mp3s:
        if use_ffmpeg:
            level = measure_ffmpeg(p)
        else:
            level = measure_pygame_rms(p)
        if level is None:
            print(f"  {p.name:30}  measurement failed")
            continue
        results[p.stem] = level
        print(f"  {p.name:30}  {level:+7.2f} dB")

    if not results:
        print("\nNo measurements; cannot compute gains.", file=sys.stderr)
        return 1

    # Reference = QUIETEST track. We can only attenuate (pygame.set_volume
    # is bounded above by 1.0), so line everyone DOWN to match the quietest.
    # Previously this used max(), which produced gains > 1.0 that all got
    # clamped to 1.0 — making the script a no-op (code-review #5).
    ref_key, ref_db = min(results.items(), key=lambda kv: kv[1])
    print(f"\nReference (loudest) track: {ref_key}  @  {ref_db:+.2f} dB")
    print("\nPaste this into cantillon_crush/audio.py as _TRACK_GAIN:")
    print()
    print("_TRACK_GAIN: dict[str, float] = {")
    for key, db in sorted(results.items()):
        # gain = 10 ** ((target - measured) / 20). Since ref is the QUIETEST,
        # target <= measured, so every gain <= 1.0 (the ref track itself gets
        # gain = 1.0; everything louder gets attenuated down to match it).
        gain = 10 ** ((ref_db - db) / 20)
        gain = min(1.0, gain)   # safety clamp against measurement noise
        print(f"    {key!r:24}: {gain:.3f},")
    print("}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
