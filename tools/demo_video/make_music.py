#!/usr/bin/env python3
"""Generate the optional background music bed for assets/demo.mp4.

The track is synthesised from scratch (no samples, no third-party loops) so the
repository stays licence-clean: everything in assets/demo.mp4 is either our own
code or our own audio.

    python tools/demo_video/make_music.py            # -> build/music.wav (68 s)

Musical design
  * 90 BPM, A minor / C major family, chord pad + soft mallet arpeggio.
  * Chord changes are placed on the scene boundaries of the video, so the music
    breathes with the cut (see SCENE marks below).
  * Sections follow the story: intro pad -> pulse -> groove -> lift (the 252x
    verdict) -> resolve and fade.
"""
from __future__ import annotations

import os
import wave

import numpy as np

SR = 48_000
DUR = 68.0
BPM = 90.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
rng = np.random.default_rng(7)          # deterministic render

# ---------------------------------------------------------------- harmony ---
# midi note numbers; chords are (start_seconds, end_seconds, name, [notes])
A2, C3, D3, E3, F3, G3 = 45, 48, 50, 52, 53, 55
A3, B3, C4, D4, E4, F4, G4, A4, B4, C5, D5, E5 = 57, 59, 60, 62, 64, 65, 67, 69, 71, 72, 74, 76

Am9 = ("Am9", [A2, E3, A3, C4, B4])
Fmaj7 = ("Fmaj7", [F3, C4, E4, A4, G4])
Cmaj7 = ("Cmaj7", [C3, G3, E4, B4, D5])
G6 = ("G6", [G3, D4, B4, E5])
Am = ("Am", [A2, E3, A4, C5, E5])
F = ("F", [F3, C4, A4, E5])
C = ("C", [C3, G3, E4, C5, E5])

# Scene boundaries of the video: 0 · 6.5 · 16.5 · 25.5 · 37.5 · 52.5 · 61.5 · 68
SCENE = [0.0, 6.5, 16.5, 25.5, 37.5, 52.5, 61.5, 68.0]
CHORDS = [
    (0.0, 3.25, Am9), (3.25, 6.5, Fmaj7),                       # intro
    (6.5, 9.67, Am9), (9.67, 12.83, Fmaj7), (12.83, 16.5, Cmaj7),  # problem
    (16.5, 19.67, G6), (19.67, 22.83, Am), (22.83, 26.0, F),     # what it does
    (26.0, 29.17, C), (29.17, 32.33, G6), (32.33, 35.5, Am), (35.5, 37.5, F),
    (37.5, 40.67, Am), (40.67, 43.83, F), (43.83, 47.0, C), (47.0, 50.17, G6),
    (50.17, 52.5, Am),                                           # attack report
    (52.5, 55.67, F), (55.67, 58.83, G6), (58.83, 61.5, C),      # verdict lift
    (61.5, 64.5, Fmaj7), (64.5, 68.0, Cmaj7),                    # end card
]


def midi_to_hz(n: float) -> float:
    return 440.0 * 2 ** ((n - 69) / 12)


def env_ad(n: int, attack: float, release: float, curve: float = 3.0) -> np.ndarray:
    """Fast attack, exponential decay, short release, a soft mallet envelope."""
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    d = np.exp(-curve * t / max(release, 1e-4))
    return a * d


def pad(note: int, n: int, gain: float, detune: float = 0.0) -> np.ndarray:
    """Warm sustained tone: three sine partials plus a triangle-ish 3rd harmonic."""
    t = np.arange(n) / SR
    f = midi_to_hz(note) * (1 + detune)
    x = (np.sin(2*np.pi*f*t)
         + 0.45 * np.sin(2*np.pi*f*2*t)
         + 0.20 * np.sin(2*np.pi*f*3*t)
         + 0.07 * np.sin(2*np.pi*f*5*t))
    # slow swell in, long tail out
    a = np.clip(t / 0.9, 0, 1) ** 1.5
    r = np.clip((n / SR - t) / 1.1, 0, 1) ** 1.2
    return gain * x * a * r


def mallet(note: int, n: int, gain: float) -> np.ndarray:
    """Plucked mallet: fast attack, quick decay, a little body noise."""
    t = np.arange(n) / SR
    f = midi_to_hz(note)
    x = (np.sin(2*np.pi*f*t) + 0.55 * np.sin(2*np.pi*f*2.0*t)
         + 0.28 * np.sin(2*np.pi*f*3.01*t) + 0.12 * np.sin(2*np.pi*f*4.02*t)
         ) * np.exp(-7.0 * t)
    click = rng.normal(0, 1, n) * np.exp(-120.0 * t) * 0.10
    return gain * (x + click)


def bass(note: int, n: int, gain: float) -> np.ndarray:
    t = np.arange(n) / SR
    f = midi_to_hz(note - 12)
    x = np.sin(2*np.pi*f*t) + 0.25 * np.sin(2*np.pi*f*2*t)
    a = np.clip(t / 0.02, 0, 1)
    r = np.exp(-1.6 * t)
    return gain * x * a * r


def kick(n: int, gain: float) -> np.ndarray:
    t = np.arange(n) / SR
    f = 95 * np.exp(-26 * t) + 42
    x = np.sin(2*np.pi*np.cumsum(f) / SR) * np.exp(-16 * t)
    return gain * x


def hat(n: int, gain: float) -> np.ndarray:
    t = np.arange(n) / SR
    x = rng.normal(0, 1, n) * np.exp(-90 * t)
    # cheap high-pass: first difference
    x = np.diff(np.concatenate([[0.0], x]))
    return gain * x


def add(buf: np.ndarray, x: np.ndarray, at: float, pan: float = 0.0) -> None:
    """Mix mono x into stereo buf at `at` seconds; pan in [-1, 1]."""
    i = int(round(at * SR))
    if i >= buf.shape[0]:
        return
    seg = x[: buf.shape[0] - i]
    l = np.sqrt(0.5 * (1 - pan))
    r = np.sqrt(0.5 * (1 + pan))
    buf[i:i + len(seg), 0] += seg * l
    buf[i:i + len(seg), 1] += seg * r


# ------------------------------------------------------------------ build ---
def build() -> np.ndarray:
    n = int(DUR * SR)
    buf = np.zeros((n, 2))

    # 1. pad bed, carries the whole track
    for start, end, (name, notes) in CHORDS:
        dur = end - start
        seg_n = int(dur * SR)
        for k, note in enumerate(notes):
            g = 0.032 if note < 48 else 0.024
            add(buf, pad(note, seg_n, g, detune=-0.0015), start, pan=-0.35)
            add(buf, pad(note, seg_n, g, detune=+0.0015), start, pan=+0.35)

    # 2. mallet arpeggio, from the "problem" scene on, 8th notes
    for start, end, (name, notes) in CHORDS:
        if end <= 6.5:
            continue
        steps = int((end - start) / (BEAT / 2))
        for s in range(steps):
            at = start + s * BEAT / 2
            note = notes[2 + (s % 2)] + (12 if s % 4 in (1, 3) else 0)
            seg_n = int(1.7 * SR)
            g = 0.135 if at >= 16.5 else 0.090
            add(buf, mallet(note, seg_n, g), at, pan=(-0.30 if s % 2 else 0.30))

    # 3. bass pulse on beats 1 and 3, from the dashboard scene on
    for start, end, (name, notes) in CHORDS:
        if end <= 16.5:
            continue
        beat = 0
        while start + beat * BEAT < end - 0.15:
            at = start + beat * BEAT
            if beat % 4 in (0, 2):
                add(buf, bass(notes[0], int(1.1 * SR), 0.135), at, pan=0.0)
            beat += 1

    # 4. kick + shaker, groove lands with the dashboard, lifts at the verdict
    for start, end, _ in CHORDS:
        if end <= 25.5:
            continue
        beat = 0
        while start + beat * BEAT < end - 0.1:
            at = start + beat * BEAT
            loud = 1.35 if at >= 52.5 else 1.0
            if at >= 25.5 and beat % 4 in (0, 2):
                add(buf, kick(int(0.35 * SR), 0.10 * loud), at)
            if at >= 25.5:
                add(buf, hat(int(0.09 * SR), 0.055 * loud), at + BEAT / 2, pan=0.25)
            if at >= 37.5:                       # sixteenth-note air on the drive
                add(buf, hat(int(0.05 * SR), 0.018 * loud), at + BEAT / 4, pan=-0.3)
                add(buf, hat(int(0.05 * SR), 0.014 * loud), at + 3*BEAT/4, pan=-0.3)
            beat += 1

    # 5. finale swell, a held chord under the end card
    add(buf, pad(C5, int(6.0 * SR), 0.05), 61.5, pan=-0.2)
    add(buf, pad(G4, int(6.0 * SR), 0.045), 61.5, pan=+0.2)
    add(buf, pad(E5, int(6.0 * SR), 0.035), 61.5, pan=0.0)

    # 6. space, three short delays, low-passed, mixed low
    wet = np.zeros_like(buf)
    for delay, g in ((0.037, 0.30), (0.061, 0.22), (0.089, 0.16)):
        d = int(delay * SR)
        wet[d:] += buf[:-d] * g
    kernel = np.ones(9) / 9.0                     # gentle low-pass on the tail
    for ch in range(2):
        wet[:, ch] = np.convolve(wet[:, ch], kernel, mode="same")
    buf = buf + 0.42 * wet

    # 7. shape, fade in, fade out, soft clip, peak normalise
    t = np.arange(n) / SR
    fade_in = np.clip(t / 1.6, 0, 1)[:, None]
    fade_out = np.clip((DUR - t) / 5.0, 0, 1)[:, None] ** 1.4
    buf *= fade_in * fade_out
    buf = np.tanh(buf * 1.25) / 1.25
    peak = np.max(np.abs(buf)) or 1.0
    buf *= 0.72 / peak                              # ~ -3 dBFS peak
    return buf


def write_wav(path: str, buf: np.ndarray) -> None:
    data = np.clip(buf, -1.0, 1.0)
    pcm = (data * 32767).astype("<i2")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    out = os.path.join(root, "build", "music.wav")
    track = build()
    write_wav(out, track)
    rms = 20 * np.log10(np.sqrt(np.mean(track ** 2)) + 1e-12)
    print(f"wrote {out}  {DUR:.0f}s  peak {20*np.log10(np.max(np.abs(track))):.1f} dBFS  "
          f"rms {rms:.1f} dBFS")
