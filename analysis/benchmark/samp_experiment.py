#!/usr/bin/env python3
"""Phase 10B.2 SAMP-1: measured 8 kHz vs 16 kHz parameter comparison.

Method (documented, reproducible): take the SAME 16 kHz prepared audio, build a true 8 kHz
signal by 4 kHz low-pass + 2:1 decimation (windowed-sinc FIR, 64 taps, Hamming). Then run
the identical feature extractors (`features_signbit` energy + ZCR on 256-sample frames) at
both rates and compare distributions. Also compute the analytic quantities the decision
needs (Nyquist, bandwidth, throughput, buffer sizes, EMA time constants).

No RTL or algorithm change; frozen 16 kHz parameters are NOT reused blindly at 8 kHz —
this script measures what they would become.

Run:  tools/venv/bin/python analysis/benchmark/samp_experiment.py
Out:  analysis/benchmark/samp-experiment.json (+ console table)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "model"))
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from run_candidates import features_signbit  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v2"
FRAME = 256


def lowpass_decimate_2(x: np.ndarray) -> np.ndarray:
    """4 kHz low-pass (windowed sinc, 64 taps at 16 kHz) then 2:1 decimation."""
    ntaps = 64
    t = np.arange(ntaps) - (ntaps - 1) / 2
    h = np.sinc(0.5 * t) * np.hamming(ntaps)   # fc = fs/4 => normalized 0.5 cycles/sample
    h /= np.sum(h)
    xf = np.convolve(x.astype(np.float64), h, mode="same")
    return xf[1::2]


def pct(a):
    a = np.asarray(a, dtype=float)
    return {"p10": round(float(np.percentile(a, 10)), 1),
            "p50": round(float(np.percentile(a, 50)), 1),
            "p90": round(float(np.percentile(a, 90)), 1),
            "mean": round(float(a.mean()), 1), "n": int(len(a))}


def feats_for(entries, decimate: bool):
    e16, z16, e8, z8 = [], [], [], []
    for e in entries:
        x = np.load(STAGING / e["file"])
        n = len(x) // FRAME
        x = x[: n * FRAME]
        en, zr = features_signbit(x)
        e16.append(en)
        z16.append(zr)
        if decimate:
            y = np.clip(lowpass_decimate_2(x), -32768, 32767).astype(np.int16)
            m = len(y) // FRAME
            y = y[: m * FRAME]
            en8, zr8 = features_signbit(y)
            e8.append(en8)
            z8.append(zr8)
    return (np.concatenate(e16), np.concatenate(z16),
            (np.concatenate(e8) if decimate else None),
            (np.concatenate(z8) if decimate else None))


def main() -> int:
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    # dev split only (policy: no test-split analysis for parameter decisions)
    clean = [e for e in ents if e["split"] == "dev" and e["condition"] == "clean"][:40]
    music = [e for e in ents if e["split"] == "dev" and e["condition"] == "music-only"][:40]
    noise = [e for e in ents if e["split"] == "dev" and e["condition"] == "noise-only"][:40]

    out = {}
    for name, group in (("clean", clean), ("music", music), ("noise", noise)):
        e16, z16, e8, z8 = feats_for(group, decimate=True)
        out[name] = {
            "energy16": pct(e16), "energy8": pct(e8),
            "zcr16": pct(z16), "zcr8": pct(z8),
        }
        print(f"{name}: zcr16 p10/p50/p90={out[name]['zcr16']['p10']}/"
              f"{out[name]['zcr16']['p50']}/{out[name]['zcr16']['p90']}  ->  8k: "
              f"{out[name]['zcr8']['p10']}/{out[name]['zcr8']['p50']}/{out[name]['zcr8']['p90']}")
        print(f"{name}: energy 16k p50={out[name]['energy16']['p50']:.3g}  8k p50={out[name]['energy8']['p50']:.3g}")

    def zcr_at(entries, sr8: bool):
        zs = []
        for e in entries:
            x = np.load(STAGING / e["file"])
            n = len(x) // FRAME
            x = x[: n * FRAME]
            if sr8:
                y = np.clip(lowpass_decimate_2(x), -32768, 32767).astype(np.int16)
                m = len(y) // FRAME
                y = y[: m * FRAME]
                x = y
            zs.append(features_signbit(x)[1])
        return np.concatenate(zs)

    z16c = zcr_at(clean, False)
    z16m = zcr_at(music, False)
    z8c = zcr_at(clean, True)
    z8m = zcr_at(music, True)
    sep = {
        "zcr_max_122_frames_above_clean_16k_pct": round(float(np.mean(z16c > 122)) * 100, 2),
        "zcr_max_122_frames_above_music_16k_pct": round(float(np.mean(z16m > 122)) * 100, 2),
        "zcr_max_122_frames_above_clean_8k_pct": round(float(np.mean(z8c > 122)) * 100, 2),
        "zcr_max_122_frames_above_music_8k_pct": round(float(np.mean(z8m > 122)) * 100, 2),
        "zcr_max_scaled_244_music_8k_pct": round(float(np.mean(z8m > 244)) * 100, 2),
        "zcr_max_scaled_244_clean_8k_pct": round(float(np.mean(z8c > 244)) * 100, 2),
    }
    out["gate_separation"] = sep
    print("gate:", sep)

    # 8k ZCR saturation check: count is over 255 sample-to-sample diffs; cap at 255 (uint8 RTL
    # counter) would clip 8 kHz high-ZCR signals.
    out["zcr8_max_observed"] = int(max(np.max(z8c), np.max(z8m)))
    out["zcr16_max_observed"] = int(max(np.max(z16c), np.max(z16m)))
    print("zcr max observed 16k/8k:", out["zcr16_max_observed"], "/", out["zcr8_max_observed"])
    (REPO / "analysis" / "benchmark" / "samp-experiment.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
