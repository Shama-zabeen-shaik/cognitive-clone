"""Generate the two small, original instrumental loops bundled with Nori.

The output is deterministic and contains no sampled or copyrighted audio.
Run from the Android root with: python scripts/generate_recovery_audio.py
"""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 22_050
DURATION_SECONDS = 8.0
OUTPUT = Path(__file__).resolve().parents[1] / "feature-intervention" / "src" / "main" / "res" / "raw"


def envelope(position: float, attack: float = 0.05, release: float = 0.12) -> float:
    return min(1.0, position / attack, (1.0 - position) / release)


def calm_sample(t: float) -> float:
    chords = ((220.0, 277.18, 329.63), (196.0, 246.94, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66))
    beat = t % 2.0
    chord = chords[int(t // 2.0) % len(chords)]
    pad = sum(math.sin(2 * math.pi * frequency * t) for frequency in chord) / len(chord)
    bell_frequency = chord[int((t * 2) % len(chord))] * 2
    bell = math.sin(2 * math.pi * bell_frequency * t) * math.exp(-4.2 * (beat % 0.5))
    sway = 0.86 + 0.14 * math.sin(2 * math.pi * 0.125 * t)
    return (0.22 * pad + 0.055 * bell) * sway


def rock_sample(t: float, rng: random.Random) -> float:
    notes = (110.0, 110.0, 146.83, 164.81, 110.0, 196.0, 164.81, 146.83)
    step = int(t / 0.25) % len(notes)
    position = (t % 0.25) / 0.25
    frequency = notes[step]
    guitar = math.tanh(2.7 * (math.sin(2 * math.pi * frequency * t) + 0.35 * math.sin(4 * math.pi * frequency * t)))
    kick_position = t % 0.5
    kick = math.sin(2 * math.pi * (70 - 35 * kick_position) * t) * math.exp(-14 * kick_position)
    snare_position = (t + 0.5) % 1.0
    snare = (rng.random() * 2 - 1) * math.exp(-20 * snare_position)
    return 0.19 * guitar * envelope(position, 0.06, 0.18) + 0.22 * kick + 0.055 * snare


def write_loop(name: str, sampler) -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(7)
    frames = bytearray()
    total = int(SAMPLE_RATE * DURATION_SECONDS)
    for index in range(total):
        t = index / SAMPLE_RATE
        fade = min(1.0, t / 0.08, (DURATION_SECONDS - t) / 0.08)
        value = max(-0.95, min(0.95, sampler(t, rng) if sampler is rock_sample else sampler(t))) * fade
        frames.extend(struct.pack("<h", int(value * 32_767)))
    with wave.open(str(OUTPUT / name), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(frames)


if __name__ == "__main__":
    write_loop("nori_calm_loop.wav", calm_sample)
    write_loop("nori_rock_loop.wav", rock_sample)
