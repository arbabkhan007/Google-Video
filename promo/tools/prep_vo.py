#!/usr/bin/env python3
"""Prepare generated voice-over clips for the promo mix.

Steps per clip:
  * decode to 48 kHz mono float32 (via the ffmpeg bundled with imageio-ffmpeg)
  * splice out dead air (pause shortening) with short cross-fades
  * broadcast-style tonal shaping (HPF, presence lift), gentle compression, soft clip
  * loudness match across clips, peak-safe (-3 dBFS)
Also splits the long Scene 1 read at its strongest sentence pause so the two
sentences can sit over Scene 1 and Scene 2 respectively.

Writes promo/assets/vo_processed/*.wav plus a JSON manifest of durations.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import scipy.signal as sig
import imageio_ffmpeg

SR = 48000
HOP = 480  # 10 ms
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
OUT = ASSETS / "vo_processed"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def decode(path: Path) -> np.ndarray:
    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        check=True, capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype="<f4").astype(np.float64)


def save(path: Path, x: np.ndarray) -> None:
    x = np.clip(x, -1.0, 1.0)
    pcm = (x * 32767.0).astype("<i2")
    subprocess.run(
        [FFMPEG, "-y", "-v", "error", "-f", "s16le", "-ac", "1", "-ar", str(SR),
         "-i", "-", str(path)],
        input=pcm.tobytes(), check=True,
    )


def frame_rms(x: np.ndarray) -> np.ndarray:
    n = len(x) // HOP
    if n == 0:
        return np.zeros(0)
    return np.sqrt(np.mean(x[: n * HOP].reshape(n, HOP) ** 2, axis=1) + 1e-12)


def silence_runs(x: np.ndarray, thresh: float, min_run: float = 0.06):
    """Return list of (start_s, end_s) silent runs."""
    r = frame_rms(x)
    loud = r > thresh
    runs = []
    i = 0
    while i < len(loud):
        if not loud[i]:
            j = i
            while j < len(loud) and not loud[j]:
                j += 1
            if (j - i) * HOP / SR >= min_run:
                runs.append((i * HOP / SR, j * HOP / SR))
            i = j
        else:
            i += 1
    return runs


def splice(x: np.ndarray, keep: list[tuple[float, float]]) -> np.ndarray:
    """Concatenate keep-windows with 8 ms raised-cosine cross-fades."""
    out = np.zeros(0)
    fade = int(0.008 * SR)
    for a, b in keep:
        seg = x[int(a * SR): int(b * SR)].copy()
        if len(seg) < 2 * fade:
            continue
        win = np.hanning(2 * fade)
        seg[:fade] *= win[:fade]
        seg[-fade:] *= win[fade:]
        out = np.concatenate([out, seg])
    return out


def trim_pauses(x: np.ndarray, thresh: float, keep_gap: float = 0.10,
                keep_lead: float = 0.04, sentence_gap: float | None = None) -> np.ndarray:
    """Shorten every silent run to keep_gap seconds (optionally crowd by sentence_gap)."""
    peak = np.max(np.abs(x)) + 1e-9
    runs = silence_runs(x, thresh)
    keep = []
    cursor = 0.0
    total = len(x) / SR
    for a, b in runs:
        if a <= 0.001:  # leading silence
            cursor = min(b, keep_lead)
            continue
        if b >= total - 0.001:  # trailing silence
            keep.append((cursor, a))
            cursor = None
            break
        keep.append((cursor, a))
        gap = keep_gap
        if sentence_gap is not None and (b - a) >= sentence_gap:
            gap = 0.24
        cursor = max(a, b - gap)
    if cursor is not None:
        keep.append((cursor, min(total, a if runs else total)))
    keep = [(a, b) for a, b in keep if b - a > 0.02]
    if not keep:
        return x
    return splice(x, keep)


def shape(x: np.ndarray) -> np.ndarray:
    """Announcer tone: HPF 85 Hz, presence lift, gentle compression, soft clip."""
    sos = sig.butter(2, 85, "highpass", fs=SR, output="sos")
    y = sig.sosfilt(sos, x)
    # presence: +3.5 dB around 3.2 kHz, +1.5 dB air at 8 kHz
    for f0, gain_db, q in ((3200.0, 3.5, 0.9), (8000.0, 1.5, 0.7)):
        b, a = sig.iirpeak(f0, q, fs=SR)
        y = y + (10 ** (gain_db / 20) - 1) * sig.lfilter(b, a, y)
    # low-mid control
    b, a = sig.iirpeak(300.0, 1.0, fs=SR)
    y = y - 0.18 * sig.lfilter(b, a, y)

    # compression (soft knee, 3:1 above -26 dBFS)
    lvl = 20 * np.log10(np.abs(sig.hilbert(y)) + 1e-9)
    gate = np.clip((lvl + 26.0) / 6.0, 0.0, 1.0)
    gr_db = -(1.0 - 1.0 / 3.0) * np.maximum(lvl + 26.0, 0.0) * gate
    gain = 10 ** (gr_db / 20.0)
    gain = sig.lfilter(*sig.butter(1, 60, "lowpass", fs=SR), gain)
    y = y * gain
    y = y + 0.22 * sig.lfilter(*sig.butter(2, 2400, "lowpass", fs=SR), y)  # body
    y = np.tanh(1.25 * y) / np.tanh(1.25)
    return y


def normalize(x: np.ndarray, target_rms_db: float = -19.0) -> np.ndarray:
    rms = np.sqrt(np.mean(x ** 2) + 1e-12)
    x = x * (10 ** (target_rms_db / 20) / rms)
    peak = np.max(np.abs(x))
    if peak > 10 ** (-3 / 20):
        x = x * (10 ** (-3 / 20) / peak)
    return x


def split_at_pause(x: np.ndarray, thresh: float, min_gap: float = 0.35) -> tuple[np.ndarray, np.ndarray] | None:
    """Split at the longest internal silence of at least min_gap seconds."""
    runs = [r for r in silence_runs(x, thresh) if r[1] - r[0] >= min_gap
            and r[0] > 0.3 and r[1] < len(x) / SR - 0.3]
    if not runs:
        return None
    a, b = max(runs, key=lambda r: r[1] - r[0])
    cut = int(((a + b) / 2) * SR)
    left, right = x[:cut].copy(), x[cut:].copy()
    # tiny fades to avoid clicks
    f = int(0.006 * SR)
    for seg in (left, right):
        seg[:f] *= np.hanning(2 * f)[:f]
        seg[-f:] *= np.hanning(2 * f)[f:]
    return left, right


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, float] = {}
    raw = {}
    for i in range(1, 8):
        src = ASSETS / f"vo_scene{i}.mp3"
        if not src.exists():
            print(f"missing {src}", file=sys.stderr)
            return 1
        x = decode(src)
        peak = np.max(np.abs(x))
        thresh = max(0.006, peak * 0.02)
        parts = split_at_pause(x, thresh) if i == 1 else None
        if parts:
            for tag, part in zip(("vo1a", "vo1b"), parts):
                raw[tag] = normalize(shape(trim_pauses(part, thresh)))
        raw[f"vo{i}"] = normalize(shape(trim_pauses(x, thresh)))

    for name, x in raw.items():
        save(OUT / f"{name}.wav", x)
        manifest[name] = round(len(x) / SR, 3)
        print(f"{name:8s} {manifest[name]:6.2f}s")

    total = sum(manifest[n] for n in ("vo1", "vo2", "vo3", "vo4", "vo5", "vo6", "vo7"))
    manifest["total_full"] = round(total, 3)
    print(f"total (with splits kept whole): {total:.2f}s")
    if "vo1a" in manifest:
        split_total = sum(manifest[n] for n in ("vo1a", "vo1b", "vo2", "vo3", "vo4", "vo5", "vo6", "vo7"))
        manifest["total_split"] = round(split_total, 3)
        print(f"total (split opening): {split_total:.2f}s")
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
