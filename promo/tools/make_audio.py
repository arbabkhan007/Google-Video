#!/usr/bin/env python3
"""Soundtrack for the 60 s cricket promo.

Builds an original cinematic sports score (120 BPM, D minor), cricket foley,
crowd beds, transition impacts and the voice-over placement, then masters the
whole thing to a 48 kHz stereo WAV that is exactly 60.000 s.

Everything is synthesised from scratch with NumPy/SciPy -- no sample libraries.
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np
import scipy.signal as sig
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
VO_DIR = ASSETS / "vo_processed"
BUILD = ROOT / "build"
SR = 48000
DUR = 60.0
N = int(SR * DUR)
TAIL = int(SR * 2.0)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
rng = np.random.default_rng(2026)

BPM = 120.0
BEAT = 60.0 / BPM           # 0.5 s
BAR = 4 * BEAT              # 2.0 s

# scene map (seconds)
S = dict(open=(0.0, 7.0), announce=(7.0, 14.0), falcon=(14.0, 24.0),
         lion=(24.0, 34.0), dolphin=(34.0, 44.0), battle=(44.0, 53.0), finale=(53.0, 60.0))

# ------------------------------------------------------------------ harmony --
NOTE = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12.0)


def nm(name: str, octave: int) -> float:
    return hz(12 * (octave + 1) + NOTE[name])


CHORDS = [
    dict(root="D", third="F", fifth="A", oct_=2, quality="min"),
    dict(root="A#", third="D", fifth="F", oct_=1, quality="maj"),
    dict(root="F", third="A", fifth="C", oct_=2, quality="maj"),
    dict(root="C", third="E", fifth="G", oct_=2, quality="maj"),
]


def chord_freqs(bar_index: int) -> list[float]:
    ch = CHORDS[bar_index % 4]
    return [nm(ch["root"], ch["oct_"] + 1), nm(ch["third"], ch["oct_"] + 1), nm(ch["fifth"], ch["oct_"] + 1)]


# ------------------------------------------------------------------- synth ---
def npad(n: int) -> int:
    return max(int(n), 1)


def env_ad(n: int, attack: float, decay: float, curve: float = 1.0) -> np.ndarray:
    n = npad(n)
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1) ** 0.6
    d = np.exp(-np.maximum(t - attack, 0) * decay / max(attack, 1e-4) * 0.0 - np.maximum(t - attack, 0) / max(decay, 1e-4))
    e = a * d
    return e ** curve


def sine(freq: float, n: int, phase: float = 0.0) -> np.ndarray:
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * freq * t + phase)


def saw(freq: float, n: int, phase: float = 0.0) -> np.ndarray:
    t = np.arange(n) / SR
    return 2.0 * ((freq * t + phase) % 1.0) - 1.0


def lp(x, fc, order=2):
    fc = min(fc, SR / 2 - 200)
    return sig.sosfilt(sig.butter(order, fc, "lowpass", fs=SR, output="sos"), x)


def hp(x, fc, order=2):
    return sig.sosfilt(sig.butter(order, fc, "highpass", fs=SR, output="sos"), x)


def bp(x, f0, width=1.0):
    w = max(width, 1.06)
    lo, hi = max(f0 / w, 20.0), min(f0 * w, SR / 2 - 200)
    return sig.sosfilt(sig.butter(2, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def noise(n: int) -> np.ndarray:
    return rng.standard_normal(n)


# ------------------------------------------------------------------- drums ---
def kick(vel: float = 1.0) -> np.ndarray:
    n = npad(0.45 * SR)
    t = np.arange(n) / SR
    f = 118 * np.exp(-t * 22) + 46
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 7.5)
    click = hp(noise(n), 2200) * np.exp(-t * 210) * 0.5
    sub = np.sin(2 * np.pi * 44 * t) * np.exp(-t * 5.0) * 0.45
    return vel * np.tanh(1.6 * (body + click + sub))


def snare(vel: float = 1.0) -> np.ndarray:
    n = npad(0.28 * SR)
    t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * 186 * t) * np.exp(-t * 26) * 0.45
    tone += np.sin(2 * np.pi * 296 * t) * np.exp(-t * 34) * 0.22
    nz = bp(noise(n), 2100, 0.8) * np.exp(-t * 24) * 0.85
    return vel * np.tanh(1.2 * (tone + nz))


def clap(vel: float = 1.0) -> np.ndarray:
    n = npad(0.3 * SR)
    t = np.arange(n) / SR
    e = np.exp(-t * 26)
    for offset, g in ((0.0, 1.0), (0.011, 0.8), (0.023, 0.6)):
        e = e + g * np.exp(-np.maximum(t - offset, 0) * 120) * (t >= offset)
    return vel * bp(noise(n) * e, 1800, 1.1) * 0.7


def hat(open_: bool = False, vel: float = 1.0) -> np.ndarray:
    n = npad((0.32 if open_ else 0.07) * SR)
    t = np.arange(n) / SR
    decay = 11 if open_ else 90
    return vel * hp(noise(n), 7800, 3) * np.exp(-t * decay) * 0.30


def tom(freq: float = 150.0, vel: float = 1.0) -> np.ndarray:
    n = npad(0.5 * SR)
    t = np.arange(n) / SR
    f = freq * np.exp(-t * 3.5) + freq * 0.62
    ph = 2 * np.pi * np.cumsum(f) / SR
    return vel * np.tanh(1.4 * (np.sin(ph) * np.exp(-t * 7.0) + 0.2 * bp(noise(n), 900, 1.2) * np.exp(-t * 30)))


def taiko(vel: float = 1.0) -> np.ndarray:
    n = npad(1.4 * SR)
    t = np.arange(n) / SR
    f = 74 * np.exp(-t * 2.2) + 52
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 3.4)
    skin = bp(noise(n), 320, 0.7) * np.exp(-t * 16) * 0.55
    return vel * np.tanh(1.3 * (body + skin))


def impact(vel: float = 1.0) -> np.ndarray:
    n = npad(2.4 * SR)
    t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * np.cumsum(62 * np.exp(-t * 2.6) + 33) / SR) * np.exp(-t * 2.2)
    hit = bp(noise(n), 1400, 0.6) * np.exp(-t * 7) * 0.5
    metal = (np.sin(2 * np.pi * 880 * t) + 0.6 * np.sin(2 * np.pi * 1320 * t)) * np.exp(-t * 5.5) * 0.10
    return vel * np.tanh(1.5 * (boom + hit + metal))


# ----------------------------------------------------------------- melodic ---
def brass(freqs, dur: float, vel: float = 1.0) -> np.ndarray:
    n = npad(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f in freqs:
        for det in (-0.06, 0.0, 0.07):
            out += saw(f * (1 + det / 100), n, phase=rng.random())
        out += 0.6 * saw(f * 2, n, phase=rng.random())
    out /= (len(freqs) * 3.6)
    bright = lp(out, 3200) * np.exp(-t * 3.0) + lp(out, 1400) * 0.6 * np.exp(-t * 1.2)
    e = np.minimum(t / 0.012, 1) * np.exp(-t * 2.2)
    return vel * np.tanh(1.3 * bright * e)


def strings(freqs, dur: float, vel: float = 1.0, attack: float = 0.35) -> np.ndarray:
    n = npad(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f in freqs:
        for det in (-0.10, 0.0, 0.11, 0.22):
            vib = 1 + 0.0025 * np.sin(2 * np.pi * 5.1 * t + rng.random() * 6)
            out += saw(f * (1 + det / 100) * vib, n, phase=rng.random())
    out /= (len(freqs) * 4 * 1.6)
    out = lp(out, 2400) + 0.35 * lp(hp(out, 2200), 5200)
    e = np.minimum(t / attack, 1) ** 1.4 * np.minimum((dur - t) / 0.5, 1).clip(0, 1) ** 0.9
    return vel * out * e


def choir(freqs, dur: float, vel: float = 1.0) -> np.ndarray:
    n = npad(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f in freqs:
        for det in (-0.15, 0.0, 0.18):
            vib = 1 + 0.006 * np.sin(2 * np.pi * 4.6 * t + rng.random() * 6)
            base = saw(f * (1 + det / 100) * vib, n, phase=rng.random())
            out += bp(base, 800, 2.2) * 1.0 + bp(base, 1150, 2.6) * 0.7 + bp(base, 2900, 3.0) * 0.25
    out /= (len(freqs) * 1.95)
    e = np.minimum(t / 0.9, 1) ** 1.3 * np.minimum((dur - t) / 0.9, 1).clip(0, 1) ** 0.8
    return vel * out * e


def pluck(freq: float, vel: float = 1.0, decay: float = 7.5) -> np.ndarray:
    n = npad(0.55 * SR)
    t = np.arange(n) / SR
    s = sine(freq, n) * 0.8 + saw(freq, n) * 0.3 + sine(freq * 2, n) * 0.15
    s = bp(s, 2200, 1.6) * 0.8 + lp(s, 1200) * 0.5
    return vel * s * np.exp(-t * decay) * np.minimum(t / 0.004, 1)


def sub_note(freq: float, dur: float, vel: float = 1.0) -> np.ndarray:
    n = npad(dur * SR)
    t = np.arange(n) / SR
    e = np.minimum(t / 0.02, 1) * np.minimum((dur - t) / 0.08, 1).clip(0, 1)
    return vel * (np.sin(2 * np.pi * freq * t) * 0.85 + np.sin(2 * np.pi * freq * 2 * t) * 0.15) * e


def riser(dur: float = 1.8, vel: float = 1.0) -> np.ndarray:
    n = npad(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    out = np.zeros(n)
    bands = [400, 800, 1600, 3200, 6400, 9000]
    for i, fc in enumerate(bands):
        seg = bp(noise(n), fc, 0.9)
        w = np.exp(-((u - (i / len(bands))) ** 2) / 0.045)
        out += seg * w
    sweep = sine(180, n) * 0 + np.sin(2 * np.pi * np.cumsum(220 * 2 ** (u * 2.4)) / SR)
    e = u ** 2.0
    return vel * np.tanh(1.2 * (lp(out, 9000) * 0.9 + sweep * 0.22) * e)


def whoosh(dur: float = 0.7, vel: float = 1.0) -> np.ndarray:
    n = npad(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    out = bp(noise(n), 1200, 0.8) * (1 - u) + bp(noise(n), 3200, 0.9) * u
    e = np.sin(np.pi * np.clip(u, 0, 1)) ** 1.5
    return vel * out * e


# ------------------------------------------------------------------ foley ----
def bat_crack(vel: float = 1.0) -> np.ndarray:
    n = npad(0.5 * SR)
    t = np.arange(n) / SR
    crack = hp(noise(n), 3000) * np.exp(-t * 240) * 1.0
    wood = np.sin(2 * np.pi * 1240 * t) * np.exp(-t * 70) * 0.5
    wood += np.sin(2 * np.pi * 1960 * t) * np.exp(-t * 95) * 0.35
    body = bp(noise(n), 500, 0.8) * np.exp(-t * 40) * 0.5
    return vel * np.tanh(1.6 * (crack + wood + body))


def stumps(vel: float = 1.0) -> np.ndarray:
    n = npad(0.9 * SR)
    out = np.zeros(n)
    for _ in range(6):
        off = int(rng.uniform(0, 0.22) * SR)
        m = n - off
        c = np.pad(stumps_one(), (off, 0))[:m]
        out[:len(c)] += c * rng.uniform(0.4, 1.0)
    return vel * out * 0.8


def stumps_one() -> np.ndarray:
    n = npad(int(rng.uniform(0.08, 0.2) * SR))
    t = np.arange(n) / SR
    f = rng.uniform(420, 1300)
    s = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.7 * t)) * np.exp(-t * rng.uniform(25, 45))
    s += hp(noise(n), 2500) * np.exp(-t * 120) * 0.6
    return np.tanh(1.3 * s)


def firework(vel: float = 1.0) -> np.ndarray:
    n = npad(1.9 * SR)
    t = np.arange(n) / SR
    launch = np.sin(2 * np.pi * np.cumsum(900 * np.exp(-t * 12) + 200) / SR) * np.exp(-t * 14) * 0.12
    burst_t = 0.45
    crackle = hp(noise(n), 1800) * np.exp(-np.maximum(t - burst_t, 0) * 5.0) * (t >= burst_t) * 0.55
    pops = np.zeros(n)
    k = np.random.default_rng(int(rng.integers(0, 10 ** 6)))
    for _ in range(28):
        p = int((burst_t + k.uniform(0.05, 1.35)) * SR)
        if p < n - 400:
            pops[p:p + 300] += hp(noise(300), 3000) * np.exp(-np.arange(300) / 60) * 0.5
    boom = np.sin(2 * np.pi * np.cumsum(78 * np.exp(-t * 6) + 40) / SR) * np.exp(-np.maximum(t - burst_t, 0) * 3.2) * (t >= burst_t) * 0.5
    return vel * np.tanh(1.4 * (launch + crackle + pops + boom))


def crowd(dur: float, level: float = 1.0) -> np.ndarray:
    n = npad(dur * SR)
    t = np.arange(n) / SR
    src = noise(n)
    body = bp(src, 700, 1.6) * 0.8 + lp(src, 1800) * 0.5 + hp(src, 3500) * 0.15
    slow = 1 + 0.18 * np.sin(2 * np.pi * 0.23 * t + 1.1) + 0.10 * np.sin(2 * np.pi * 0.07 * t)
    e = np.minimum(t / 1.2, 1) * np.minimum((dur - t) / 1.5, 1).clip(0, 1)
    return level * body * slow * e * 0.5


# -------------------------------------------------------- level discipline ---
def _peak_norm(x: np.ndarray, peak: float = 0.85) -> np.ndarray:
    m = float(np.max(np.abs(x)))
    return x * (peak / m) if m > 1e-9 else x


def _wrap_instruments() -> None:
    for name in ("kick", "snare", "clap", "hat", "tom", "taiko", "impact", "brass", "strings",
                 "choir", "pluck", "sub_note", "riser", "whoosh", "bat_crack", "stumps",
                 "stumps_one", "firework", "crowd", "bass_eighth"):
        fn = globals()[name]
        if getattr(fn, "_levelled", False):
            continue

        def make(f):
            def wrapper(*a, **k):
                return _peak_norm(f(*a, **k))
            wrapper._levelled = True
            return wrapper

        globals()[name] = make(fn)


# ------------------------------------------------------------- master EQ ----
def rb_shelf(x: np.ndarray, fc: float, gain_db: float, high: bool, slope: float = 0.9):
    """RBJ cookbook shelving filter (mono)."""
    A = 10 ** (gain_db / 40.0)
    w0 = 2 * math.pi * fc / SR
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / 2 * math.sqrt((A + 1 / A) * (1 / slope - 1) + 2)
    beta = 2 * math.sqrt(A) * alpha
    if high:
        b = [A * ((A + 1) + (A - 1) * cw + beta), -2 * A * ((A - 1) + (A + 1) * cw),
             A * ((A + 1) + (A - 1) * cw - beta)]
        a = [(A + 1) - (A - 1) * cw + beta, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - beta]
    else:
        b = [A * ((A + 1) - (A - 1) * cw + beta), 2 * A * ((A - 1) - (A + 1) * cw),
             A * ((A + 1) - (A - 1) * cw - beta)]
        a = [(A + 1) + (A - 1) * cw + beta, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - beta]
    return sig.lfilter(np.array(b) / a[0], np.array(a) / a[0], x)


# ------------------------------------------------------------------ mixing ---
class Bus:
    """Stereo buffer with add helpers."""

    def __init__(self, seconds: float = DUR + 2.0):
        self.data = np.zeros((int(seconds * SR), 2), dtype=np.float64)

    def add(self, start: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0):
        i = int(round(start * SR))
        if i < 0 or i >= len(self.data):
            return
        n = min(len(sig), len(self.data) - i)
        if n <= 0:
            return
        s = sig[:n]
        if s.ndim == 1:
            l = math.sqrt((1 - pan) / 2 + 0.5 * 0)
            lg = math.cos((pan + 1) * math.pi / 4)
            rg = math.sin((pan + 1) * math.pi / 4)
            self.data[i:i + n, 0] += s * gain * lg
            self.data[i:i + n, 1] += s * gain * rg
        else:
            self.data[i:i + n] += s[:n] * gain


def make_reverb(seconds: float = 2.6) -> tuple[np.ndarray, np.ndarray]:
    n = int(seconds * SR)
    t = np.arange(n) / SR
    irs = []
    for seed in (7, 13):
        r = np.random.default_rng(seed)
        ir = r.standard_normal(n) * np.exp(-t / 1.05)
        ir = lp(ir, 5200)
        ir[: int(0.008 * SR)] *= np.linspace(0, 1, int(0.008 * SR))
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12   # energy-normalised IR
        irs.append(ir)
    return irs[0], irs[1]


def apply_reverb(bus: Bus, send: Bus, wet: float = 0.5) -> None:
    ir_l, ir_r = make_reverb()
    for ch, ir in ((0, ir_l), (1, ir_r)):
        wetsig = sig.fftconvolve(send.data[:, ch], ir, mode="full")[: len(bus.data)]
        bus.data[:, ch] += wet * wetsig


# --------------------------------------------------------------- arrangement -
def build() -> tuple[Bus, Bus]:
    music = Bus()
    sends = Bus()
    fx = Bus()
    fx_sends = Bus()

    # ---------------------------------------------------------------- harmony
    for bar in range(30):
        t0 = bar * BAR
        freqs = chord_freqs(bar)
        section = scene_at(t0 + 0.01)

        # bass / sub -- drives the whole spot
        root = freqs[0] / 2
        if bar >= 1:
            for b in range(4):
                g = 0.30 if section in ("open", "announce") else 0.42
                music.add(t0 + b * BEAT, sub_note(root, BEAT * 0.92, 1.0), g)
            if section in ("falcon", "lion", "dolphin", "battle"):
                for b in range(0, 4):
                    music.add(t0 + b * BEAT + BEAT / 2, bass_eighth(freqs[0]), 0.16, pan=0.0)

        # pad / strings
        if bar >= 2:
            pad_dur = BAR * 0.98
            level = dict(open=0.12, announce=0.15, falcon=0.17, lion=0.18, dolphin=0.17, battle=0.18, finale=0.20)[section]
            music.add(t0, strings(freqs, pad_dur, 1.0, attack=0.30), level)
            if section in ("lion", "battle", "finale"):
                music.add(t0, strings([f * 2 for f in freqs], pad_dur, 1.0, attack=0.45), level * 0.35)

        # brass stabs
        if section in ("announce", "falcon", "lion", "dolphin", "battle") and bar >= 3:
            pattern = [0.0, 1.5] if section in ("falcon", "dolphin") else [0.0, 2.0] if section == "announce" else [0.0, 1.0, 2.5]
            for p in pattern:
                music.add(t0 + p * BEAT, brass(freqs, BEAT * 1.3, 1.0), 0.20)
                sends.add(t0 + p * BEAT, brass(freqs, BEAT * 1.3, 1.0), 0.10)

        # dolphin pluck arpeggio
        if section == "dolphin":
            seq = [0, 1, 2, 0, 2, 1, 0, 1] * 2
            for i in range(8):
                f = freqs[seq[i]] * 2 * (2 if i % 5 == 0 else 1)
                music.add(t0 + i * BEAT / 2, pluck(f, 1.0, 9.0), 0.115, pan=(-0.5 if i % 2 else 0.5))
                sends.add(t0 + i * BEAT / 2, pluck(f, 1.0, 9.0), 0.08)

        # finale choir
        if section == "finale":
            music.add(t0, choir(freqs, BAR * 1.02, 1.0), 0.19)
            sends.add(t0, choir(freqs, BAR * 1.02, 1.0), 0.22)

    # ------------------------------------------------------------------ drums
    for bar in range(30):
        t0 = bar * BAR
        section = scene_at(t0 + 0.01)
        if section == "open" and bar < 2:
            # heartbeat-ish intro pulses
            for b in (0.0, 1.5, 2.0, 3.5):
                music.add(t0 + b * BEAT, kick(0.9), 0.42)
            continue
        if section in ("open", "announce"):
            for b in (0.0, 2.0):
                music.add(t0 + b * BEAT, kick(1.0), 0.55)
            if bar % 2 == 1:
                for b in (1.0, 3.0):
                    music.add(t0 + b * BEAT, snare(0.9), 0.20)
                    sends.add(t0 + b * BEAT, snare(0.9), 0.10)
            for i in range(4):
                music.add(t0 + i * BEAT + BEAT / 2, hat(), 0.115, pan=0.25)
        elif section in ("falcon", "dolphin"):
            for b in (0.0, 1.0, 2.0, 3.0):
                music.add(t0 + b * BEAT, kick(1.0), 0.62)
            for b in (1.0, 3.0):
                music.add(t0 + b * BEAT, snare(1.0), 0.24)
                sends.add(t0 + b * BEAT, snare(1.0), 0.11)
            for i in range(8):
                music.add(t0 + i * BEAT / 2, hat(open_=(i == 7)), 0.115 if i % 2 else 0.085, pan=0.3)
            if section == "falcon":
                music.add(t0 + 3.5 * BEAT, tom(160), 0.26)
                music.add(t0 + 3.75 * BEAT, tom(130), 0.26)
        elif section == "lion":
            for b in (0.0, 1.5, 2.0, 3.0):
                music.add(t0 + b * BEAT, kick(1.0), 0.68)
            for b in (1.0, 3.0):
                music.add(t0 + b * BEAT, snare(1.0), 0.27)
                music.add(t0 + b * BEAT, clap(0.8), 0.16)
                sends.add(t0 + b * BEAT, snare(1.0), 0.12)
            for i in range(8):
                music.add(t0 + i * BEAT / 2, hat(), 0.10, pan=0.35)
            music.add(t0 + 3.5 * BEAT, tom(110), 0.34)
            music.add(t0 + 3.75 * BEAT, tom(90), 0.34)
        elif section == "battle":
            for b in (0.0, 1.0, 2.0, 3.0):
                music.add(t0 + b * BEAT, kick(1.0), 0.72)
            for b in (0.5, 2.5):
                music.add(t0 + b * BEAT, kick(0.85), 0.40)
            for b in (1.0, 3.0):
                music.add(t0 + b * BEAT, snare(1.0), 0.28)
                music.add(t0 + b * BEAT, clap(0.9), 0.17)
                sends.add(t0 + b * BEAT, snare(1.0), 0.13)
            for i in range(16):
                music.add(t0 + i * BEAT / 4, hat(open_=(i % 8 == 7)), 0.095 if i % 2 else 0.065, pan=0.3)
            if bar % 2 == 1:
                for k in range(4):
                    music.add(t0 + (3 + k * 0.25) * BEAT, snare(0.5 + 0.12 * k), 0.18)
        elif section == "finale":
            for b in (0.0, 2.0):
                music.add(t0 + b * BEAT, kick(1.0), 0.62)
            if bar < 29:
                for b in (1.0, 3.0):
                    music.add(t0 + b * BEAT, snare(0.85), 0.21)
                    sends.add(t0 + b * BEAT, snare(0.85), 0.10)
            for i in range(4):
                music.add(t0 + i * BEAT / 2, hat(), 0.085, pan=0.3)

    # --------------------------------------------------------- impacts / risers
    for t in (7.0, 14.0, 24.0, 34.0, 44.0, 48.1, 53.0, 57.0):
        gain = {7.0: 0.34, 14.0: 0.42, 24.0: 0.45, 34.0: 0.45, 44.0: 0.52, 48.1: 0.36, 53.0: 0.58, 57.0: 0.50}[t]
        hit = impact(1.0)
        music.add(t, hit, gain)
        sends.add(t, hit, gain * 0.8)
        fx.add(t, taiko(1.0), gain * 0.22, pan=-0.1)
    for t, dur in ((5.4, 1.6), (12.2, 1.6), (22.2, 1.6), (32.2, 1.6), (42.3, 1.6), (51.2, 1.7), (55.6, 1.4)):
        r = riser(dur, 1.0)
        music.add(t, r, 0.20)
        sends.add(t, r, 0.16)
    # reverse-ish swooshes into cuts
    for t in (13.75, 23.75, 33.75, 43.75, 52.75, 6.75, 47.95):
        w = whoosh(0.6, 1.0)[::-1]
        fx.add(t - 0.55, w, 0.24, pan=0.2 if int(t) % 2 else -0.2)

    # --------------------------------------------------------------- cricket fx
    for t in (11.4, 44.05, 50.15):
        fx.add(t, bat_crack(1.0), 0.34, pan=0.15)
        sends.add(t, bat_crack(1.0), 0.12)
    for t in (46.25, 48.15):
        fx.add(t, stumps(1.0), 0.30, pan=-0.25)
        sends.add(t, stumps(1.0), 0.10)
    for t in (17.2, 27.2, 37.2, 45.0, 49.3, 52.4):
        fx.add(t, whoosh(0.55, 1.0), 0.12, pan=(-0.3 if t % 2 < 1 else 0.3))

    # fireworks in the finale
    for t in (53.15, 53.9, 54.8, 55.9, 56.8, 57.15, 58.4):
        fx.add(t, firework(1.0), 0.15, pan=rng.uniform(-0.5, 0.5))
        sends.add(t, firework(1.0), 0.07)

    # ------------------------------------------------------------------ crowd
    stadium = crowd(60.5, 1.0)
    music.add(0.0, stadium, 0.055, pan=0.0)
    # cheers on the big title moments
    for t, lvl in ((0.2, 0.35), (7.0, 0.55), (17.9, 0.5), (27.8, 0.55), (37.8, 0.55),
                   (44.0, 0.6), (53.0, 0.75), (57.05, 0.9)):
        swell = crowd(4.2, 1.0) * np.exp(-np.linspace(0, 3.0, int(4.2 * SR)))[: int(4.2 * SR)]
        music.add(t, swell, lvl * 0.10, pan=0.0)
        sends.add(t, swell, lvl * 0.06)
    return music, fx, sends, fx_sends


def bass_eighth(freq: float) -> np.ndarray:
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    s = saw(freq, n) * 0.5 + sine(freq, n) * 0.6
    s = lp(s, 420)
    e = np.minimum(t / 0.006, 1) * np.exp(-t * 12)
    return np.tanh(1.5 * s * e)


def scene_at(t: float) -> str:
    for name, (a, b) in S.items():
        if a <= t < b:
            return name
    return "finale"


# ------------------------------------------------------------------- the mix -
# (clip, start, latest acceptable end) -- tempo is derived so every line lands
# inside its scene, whatever the length of the generated take.
VO_SLOTS = [
    ("vo1a", 0.30, 3.85),
    ("vo1b", 3.98, 9.10),
    ("vo2", 9.20, 14.00),
    ("vo3", 14.40, 23.70),
    ("vo4", 24.40, 33.50),
    ("vo5", 34.40, 43.50),
    ("vo6", 44.40, 52.60),
    ("vo7", 53.30, 59.30),
]


def vo_cues(manifest: dict) -> list[tuple[str, float, float]]:
    cues = []
    for name, start, latest_end in VO_SLOTS:
        dur = float(manifest.get(name, 0.0))
        if dur <= 0:
            continue
        tempo = min(1.5, max(1.0, dur / max(latest_end - start, 0.2)))
        cues.append((name, start, round(tempo, 3)))
    return cues


def load_vo(name: str, tempo: float) -> np.ndarray:
    src = VO_DIR / f"{name}.wav"
    tmp = BUILD / f"tmp_{name}_{tempo:.2f}.wav"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    if not tmp.exists():
        subprocess.run([FFMPEG, "-y", "-v", "error", "-i", str(src),
                        "-filter:a", f"atempo={tempo:.4f}", "-ar", str(SR), "-ac", "1",
                        "-c:a", "pcm_s16le", str(tmp)], check=True)
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(tmp), "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype="<f4").astype(np.float64)


def smooth(x: np.ndarray, ms: float) -> np.ndarray:
    n = max(int(SR * ms / 1000), 1)
    k = np.ones(n) / n
    return np.convolve(x, k, mode="same")


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    _wrap_instruments()
    music, fx, sends, fx_sends = build()
    apply_reverb(music, sends, wet=0.55)
    apply_reverb(fx, fx_sends, wet=0.35)

    # ------------------------------------------------------------ voice-over
    vo = np.zeros((len(music.data), 2))
    vo_env = np.zeros(len(music.data))
    report = {}
    cues = vo_cues(json.loads((VO_DIR / "manifest.json").read_text()))
    for name, start, tempo in cues:
        sig_vo = load_vo(name, tempo)
        i = int(start * SR)
        n = min(len(sig_vo), len(vo) - i)
        if n <= 0:
            continue
        # gentle stereo spread: tiny delay on the right channel for depth
        d = int(0.006 * SR)
        vo[i:i + n, 0] += sig_vo[:n]
        vo[i + d:i + d + n - d, 1] += sig_vo[:n - d] * 0.96
        env = np.abs(sig_vo[:n])
        vo_env[i:i + n] = np.maximum(vo_env[i:i + n], env)
        report[name] = dict(start=start, end=round(start + len(sig_vo) / SR, 3), tempo=tempo)

    # ducking: music/fx dip under speech
    duck_env = smooth(smooth(vo_env, 60), 260)
    duck_env = np.clip(duck_env / (np.max(duck_env) + 1e-9) * 2.6, 0, 1)
    duck = 1.0 - 0.66 * duck_env

    mix = music.data.copy()
    mix[:, 0] *= duck
    mix[:, 1] *= duck
    fx_data = fx.data.copy()
    fx_data[:, 0] *= (1 - 0.30 * duck_env)
    fx_data[:, 1] *= (1 - 0.30 * duck_env)
    mix += fx_data * 0.9
    mix += vo * 1.78          # voice sits clearly above the bed

    # stems for level checks
    def write_wav(path, data):
        pcm = (np.clip(data[:N], -1, 1) * 32767).astype("<i2")
        subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "s16le", "-ac", "2", "-ar", str(SR),
                        "-i", "-", "-c:a", "pcm_s16le", str(path)], input=pcm.tobytes(), check=True)

    write_wav(BUILD / "stem_vo.wav", vo)
    write_wav(BUILD / "stem_music.wav", music.data * duck[:, None] + fx_data * 0.9)

    # master: DC/rumble cut, air lift, glue, limiter, trim to exactly 60 s
    sos_hp = sig.butter(2, 30, "highpass", fs=SR, output="sos")
    for ch in range(2):
        ch_data = sig.sosfilt(sos_hp, mix[:, ch])
        ch_data = rb_shelf(ch_data, 110.0, -1.8, high=False)   # tame the boom
        ch_data = rb_shelf(ch_data, 320.0, -1.0, high=False)   # clear the mud
        ch_data = rb_shelf(ch_data, 3200.0, 1.4, high=True)    # VO / brass presence
        ch_data = rb_shelf(ch_data, 9500.0, 2.6, high=True)    # air
        mix[:, ch] = ch_data
    rms = np.sqrt(np.mean(mix ** 2))
    mix *= 10 ** (-15.0 / 20) / (rms + 1e-9)
    mix = np.tanh(mix * 1.06)          # soft clip, no boost
    peak = float(np.max(np.abs(mix)))
    if peak > 0.95:
        mix *= 0.95 / peak

    mix = mix[:N]
    # tiny fade at the very end so the last frame and the last sample land together
    fade = int(0.35 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 0.6
    # 40 ms fade-in
    fi = int(0.04 * SR)
    mix[:fi] *= np.linspace(0, 1, fi)[:, None]

    out = BUILD / "mix.wav"
    pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "s16le", "-ac", "2", "-ar", str(SR),
                    "-i", "-", "-c:a", "pcm_s16le", str(out)],
                   input=pcm.tobytes(), check=True)

    # ------------------------------------------------------------- reporting
    seg = []
    for name, (a, b) in S.items():
        chunk = mix[int(a * SR):int(b * SR)]
        seg.append(dict(scene=name, rms_db=round(float(20 * np.log10(np.sqrt(np.mean(chunk ** 2)) + 1e-9)), 1),
                        peak_db=round(float(20 * np.log10(np.max(np.abs(chunk)) + 1e-9)), 1)))
    summary = dict(vo=report, sections=seg, samples=len(mix), seconds=len(mix) / SR)
    (BUILD / "audio_report.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
