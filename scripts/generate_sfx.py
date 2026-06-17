#!/usr/bin/env python3
"""Generate the three impact-sound WAVs procedurally.

Each sound is a short blip (<300ms), 22.05 kHz / 16-bit / mono, packaged
to be loaded by pygame.mixer.Sound. Re-run when the timbres need tuning;
the WAVs ship with the bundle so this script doesn't run at game launch.

  impact.wav        — sharp square-wave tick for any standard enemy hit
  banker_ouch.wav   — descending vowel-y "ow" for banker absorptions
  alien_laser.wav   — ascending sine sweep for Kardashev alien hits
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 22_050
AMPLITUDE = 0.55      # 0..1, clipped to int16 inside the writer


def _write_wav(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = b"".join(
            struct.pack("<h", max(-32768, min(32767,
                                              int(s * AMPLITUDE * 32767))))
            for s in samples)
        wf.writeframes(frames)


def _envelope(n: int, attack: float = 0.005, release: float = 0.08) -> list[float]:
    """Simple AD envelope: quick attack, exponential-ish release."""
    a_samples = max(1, int(attack * SAMPLE_RATE))
    r_samples = max(1, int(release * SAMPLE_RATE))
    env = []
    for i in range(n):
        if i < a_samples:
            env.append(i / a_samples)
        elif i > n - r_samples:
            t = (n - i) / r_samples
            env.append(t)
        else:
            env.append(1.0)
    return env


def _square(freq: float, n: int) -> list[float]:
    t = [i / SAMPLE_RATE for i in range(n)]
    return [1.0 if math.sin(2 * math.pi * freq * x) >= 0 else -1.0 for x in t]


def _sine_sweep(f0: float, f1: float, n: int) -> list[float]:
    """Linear frequency sweep sine wave from f0 to f1 over n samples."""
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Linear ramp
        f = f0 + (f1 - f0) * (i / max(1, n - 1))
        phase += 2 * math.pi * f / SAMPLE_RATE
        out.append(math.sin(phase))
    return out


def make_impact() -> list[float]:
    """Sharp square-wave tick: bright, percussive, 80ms total."""
    n = int(0.08 * SAMPLE_RATE)
    wave_samples = _square(820, n)
    env = _envelope(n, attack=0.002, release=0.06)
    # Add a low body component for thump
    body = [math.sin(2 * math.pi * 140 * (i / SAMPLE_RATE)) * 0.4
            for i in range(n)]
    return [(w + b) * 0.6 * e
            for w, b, e in zip(wave_samples, body, env)]


def make_banker_ouch() -> list[float]:
    """Descending vowel-like blip: a quick downward pitch glide on a saw-ish
    wave, ~220ms. Reads as a comedic 'ow!' more than a real voice."""
    n = int(0.22 * SAMPLE_RATE)
    # Two formant-ish sines stacked for vowel character.
    out = []
    phase1 = phase2 = 0.0
    for i in range(n):
        # Pitch drops 500 -> 200 Hz
        t = i / n
        f1 = 500 - 300 * t
        # Second harmonic-ish band, lower amplitude
        f2 = 1200 - 600 * t
        phase1 += 2 * math.pi * f1 / SAMPLE_RATE
        phase2 += 2 * math.pi * f2 / SAMPLE_RATE
        # Saw-blend for character
        sample = (math.sin(phase1) * 0.8
                  + math.sin(phase2) * 0.25
                  + math.sin(phase1 * 2) * 0.15)
        out.append(sample)
    env = _envelope(n, attack=0.015, release=0.10)
    return [s * 0.6 * e for s, e in zip(out, env)]


def make_alien_laser() -> list[float]:
    """Ascending sine sweep with a fast vibrato: classic sci-fi 'pew',
    ~140ms total. Pitch rises 220 -> 880 Hz."""
    n = int(0.14 * SAMPLE_RATE)
    sweep = _sine_sweep(220, 880, n)
    # Add fast vibrato (light tremolo)
    out = []
    for i, s in enumerate(sweep):
        t = i / SAMPLE_RATE
        trem = 1.0 + 0.20 * math.sin(2 * math.pi * 22 * t)
        out.append(s * trem)
    env = _envelope(n, attack=0.005, release=0.06)
    return [s * 0.55 * e for s, e in zip(out, env)]


def make_asteroid_whoosh() -> list[float]:
    """Descending pitch sweep + noise band — sounds like a heavy rock
    streaking through atmosphere. ~360ms total."""
    n = int(0.36 * SAMPLE_RATE)
    out = []
    phase1 = phase2 = 0.0
    import random as _r
    _r.seed(42)
    for i in range(n):
        t = i / n
        # Pitch glides 600 -> 120 Hz (heavy descent)
        f1 = 600 - 480 * t
        f2 = 300 - 240 * t
        phase1 += 2 * math.pi * f1 / SAMPLE_RATE
        phase2 += 2 * math.pi * f2 / SAMPLE_RATE
        # Mix sine + saw + noise for grit
        sample = (math.sin(phase1) * 0.55
                  + math.sin(phase2) * 0.30
                  + (_r.random() * 2 - 1) * 0.25)
        out.append(sample)
    env = _envelope(n, attack=0.02, release=0.12)
    return [s * 0.55 * e for s, e in zip(out, env)]


def make_ufo_hum() -> list[float]:
    """Ascending sci-fi UFO hum with vibrato — sounds otherworldly.
    ~420ms total."""
    n = int(0.42 * SAMPLE_RATE)
    out = []
    phase1 = phase2 = 0.0
    for i in range(n):
        t = i / n
        # Pitch rises 280 -> 520 Hz with vibrato on top
        f_base = 280 + 240 * t
        # Vibrato at 8 Hz, ±40 Hz depth
        f1 = f_base + 40 * math.sin(2 * math.pi * 8 * t * (n / SAMPLE_RATE))
        f2 = f_base * 1.5
        phase1 += 2 * math.pi * f1 / SAMPLE_RATE
        phase2 += 2 * math.pi * f2 / SAMPLE_RATE
        sample = (math.sin(phase1) * 0.65
                  + math.sin(phase2) * 0.30
                  + math.sin(phase1 * 0.5) * 0.20)
        out.append(sample)
    env = _envelope(n, attack=0.04, release=0.08)
    return [s * 0.50 * e for s, e in zip(out, env)]


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    audio_dir = repo_root / "assets" / "audio"
    builders = {
        "impact.wav": make_impact,
        "banker_ouch.wav": make_banker_ouch,
        "alien_laser.wav": make_alien_laser,
        "asteroid_whoosh.wav": make_asteroid_whoosh,
        "ufo_hum.wav": make_ufo_hum,
    }
    for fname, fn in builders.items():
        samples = fn()
        path = audio_dir / fname
        _write_wav(path, samples)
        print(f"wrote {path}  ({len(samples)} samples, {len(samples)/SAMPLE_RATE:.3f}s)")


if __name__ == "__main__":
    main()
