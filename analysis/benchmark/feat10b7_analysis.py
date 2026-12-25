#!/usr/bin/env python3
"""Phase 10B.7 §3 — temporal/structural feature separability on prepared-v3-dev.

Research-only feature study (float allowed here; the CANDIDATE model stays integer). For each
class/population, frame-wise features and higher-level envelope statistics are computed and their
distributions compared:

Features (per frame, on the frozen 16 ms grid):
  e          : energy (E=(sum x^2)>>8)
  lpe        : log1p(E)
  d1         : |lpe[t]-lpe[t-1]|  (1-frame log-velocity)
  zcr        : sign transitions (recorded, NOT used for gating — 10B.5/6 rejection)
  floor_ref  : reference floor: 20th percentile of lpe over the recording (rec-level normalisation)
Envelope/population stats (per recording, dumped for stability analysis):
  mod_sd{8,16,32} : std of boxcar-smoothed lpe (detrended) at 3 scales  (syllabic vs sustained)
  ac_peak         : max auto-correlation (lag 4..32 frames) of detrended smoothed lpe (quasi-period)
  run_hi          : mean length of runs above floor_ref+1.0 (loud islands)
  frac_hi         : fraction of frames above floor_ref+1.0 (duty of loudness)
  cv_hi           : coefficient of variation of high-run lengths (regularity of modulation)

Populations:
  speech_clean   (GT=1 frames of clean recordings)
  clean_nongt    (GT=0 frames of clean recordings)
  noise_only, music_only   (all frames)
  mixed_lead/bg  (non-speech frames of mixed) and mixed_speech (GT=1 frames), per condition

Separability per feature: Mann-Whitney AUC (speech vs background pairs) computed on subsamples
(deterministic seed), plus per-recording value distributions (p10/p50/p90, std) for stability.

Outputs: results-10b.7-feature-analysis/{features-per-recording.csv, feature-summary.json}
Run: tools/venv/bin/python analysis/benchmark/feat10b7_analysis.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v3-dev"
OUT = Path(__file__).resolve().parents[2] / "analysis" / "benchmark" / "results-10b.7-feature-analysis"
FRAME = 256


def frame_arrays(x):
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    e = (fr * fr).sum(axis=1) >> 8
    sign = fr < 0
    z = (sign[:, 1:] != sign[:, :-1]).sum(axis=1)
    return e, z


def env_stats(lpe):
    """Envelope features from log-energy series (per recording)."""
    out = {}
    t = np.median(lpe)
    d = lpe - t
    for k in (8, 16, 32):
        if len(d) >= 2 * k:
            sm = np.convolve(d, np.ones(k) / k, mode="valid")
            out[f"mod_sd{k}"] = round(float(np.std(sm)), 4)
            # autocorrelation of smoothed (lag 4..32 frames)
            if len(sm) >= 80:
                w = sm[: len(sm) // 2 * 2]
                w = w - w.mean()
                ac = np.correlate(w, w, mode="full")[len(w) - 1:]
                ac = ac / (ac[0] + 1e-9)
                out["ac_peak"] = round(float(np.max(ac[4:33])), 4)
            else:
                out["ac_peak"] = None
        else:
            out[f"mod_sd{k}"] = None
            out["ac_peak"] = None
    fl = float(np.percentile(lpe, 20))
    hi = lpe > fl + 1.0
    out["frac_hi"] = round(float(hi.mean()), 4)
    # run lengths above
    idx = np.flatnonzero(np.diff(np.concatenate(([0], hi.view(np.int8), [0]))))
    runs = idx[1::2] - idx[0::2]
    if len(runs):
        out["run_hi_p50"] = int(np.median(runs))
        out["run_hi_cv"] = round(float(runs.std() / (runs.mean() + 1e-9)), 3)
    else:
        out["run_hi_p50"] = 0
        out["run_hi_cv"] = None
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pop_frames = {}     # pop -> list of (e, lpe arrays) pooled
    per_rec = []

    def add(pop, lpe, z=None, mask=None):
        a = pop_frames.setdefault(pop, [[], [], []])
        d1 = np.abs(np.diff(lpe))
        if mask is None:
            a[0].append(lpe)
            a[1].append(d1)
            if z is not None:
                a[2].append(np.asarray(z))
        else:
            mask = np.asarray(mask)
            keep = mask[1:] & mask[:-1]          # both neighbouring frames inside the population
            a[0].append(lpe[mask])
            a[1].append(d1[keep])
            if z is not None:
                a[2].append(np.asarray(z)[mask])

    for i, en in enumerate(ents):
        x = np.load(STAGING / en["file"])
        e, z = frame_arrays(x)
        gt = np.frombuffer((STAGING / (en["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        m = min(len(e), len(gt))
        e, z, g = e[:m], z[:m], gt[:m].astype(bool)
        lpe = np.log1p(e.astype(np.float64))
        cond = en["condition"]
        if cond == "clean":
            add("speech_clean", lpe, z=z, mask=g)
            add("clean_nongt", lpe, z=z, mask=~g)
        elif cond == "noise-only":
            add("noise_only", lpe, z=z)
        elif cond == "music-only":
            add("music_only", lpe, z=z)
        else:  # mixed
            add("mixed_speech_" + cond[:5], lpe, z=z, mask=g)
            add("mixed_bg_" + cond[:5], lpe, z=z, mask=~g)
        st = env_stats(lpe)
        per_rec.append({"id": en["id"], "condition": cond, **st})
        if i % 200 == 0:
            print(i, flush=True)

    # pooled distributions
    summ = {}
    pooled = {}
    for pop, (arrs, d1arrs, zarrs) in sorted(pop_frames.items()):
        v = np.concatenate(arrs)
        d1 = np.concatenate(d1arrs) if d1arrs else np.zeros(0)
        zv = np.concatenate(zarrs) if zarrs else np.zeros(0, dtype=np.int64)
        pooled[pop] = (v, d1, zv)
        summ[pop] = {
            "n": int(len(v)),
            "lpe_p10_p50_p90": [round(float(np.percentile(v, p)), 3) for p in (10, 50, 90)],
            "d1_p50_p90": [round(float(np.percentile(d1, p)), 3) for p in (50, 90)],
            "zcr_p10_p50_p90": [int(np.percentile(zv, p)) for p in (10, 50, 90)] if len(zv) else None,
        }

    # AUC separability (Mann-Whitney U with tie-corrected midranks, deterministic subsample)
    rng = np.random.default_rng(10)

    def auc(a, b):
        if len(a) == 0 or len(b) == 0:
            return None
        A = a if len(a) <= 400_000 else rng.choice(a, 400_000, replace=False)
        B = b if len(b) <= 400_000 else rng.choice(b, 400_000, replace=False)
        comb = np.concatenate([A, B])
        srt = np.sort(comb)
        # midranks via searchsorted on left/right boundaries (tie-corrected)
        lo = np.searchsorted(srt, comb, side="left")
        hi = np.searchsorted(srt, comb, side="right")
        ranks = (lo + hi - 1) / 2.0
        ra = ranks[: len(A)].sum()
        return round(float((ra - len(A) * (len(A) + 1) / 2) / (len(A) * len(B))), 4)

    pairs = {
        "speech_clean_vs_music": ("speech_clean", "music_only"),
        "speech_clean_vs_noise": ("speech_clean", "noise_only"),
        "mixedspeech_vs_mixedbg_noise20": ("mixed_speech_noise", "mixed_bg_noise"),
    }
    sep = {}
    for name, (pa, pb) in pairs.items():
        if pa not in pooled or pb not in pooled:
            continue
        ea, d1a, za = pooled[pa]
        eb, d1b, zb = pooled[pb]
        sep[name] = {"auc_lpe": auc(ea, eb), "auc_abs_d1": auc(d1a, d1b),
                     "auc_zcr": auc(za.astype(float), zb.astype(float)) if len(za) and len(zb) else None}

    # per-recording stability of envelope features by class
    stab = {}
    byclass = {}
    for r in per_rec:
        byclass.setdefault(r["condition"], []).append(r)
    for cond, rowsl in sorted(byclass.items()):
        def q(k):
            vs = [r[k] for r in rowsl if r.get(k) is not None]
            return None if not vs else [round(float(np.percentile(vs, p)), 3) for p in (10, 50, 90)]
        stab[cond] = {k: q(k) for k in ("mod_sd8", "mod_sd16", "mod_sd32", "ac_peak",
                                        "frac_hi", "run_hi_p50", "run_hi_cv")}
        # SNR-grouped music/noise mixed: split later in doc by prefix

    with open(OUT / "features-per-recording.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(per_rec[0].keys()))
        w.writeheader(); w.writerows(per_rec)
    (OUT / "feature-summary.json").write_text(json.dumps(
        {"populations": summ, "auc": sep, "per_recording_stability": stab}, indent=2), encoding="utf-8")
    print(json.dumps({"populations": summ, "auc": sep}, indent=1)[:2500])
    print("DONE features")
    return 0


if __name__ == "__main__":
    sys.exit(main())
