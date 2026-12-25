#!/usr/bin/env python3
"""Phase 10B.8 s4 - second onset-evidence feature study on prepared-v3-dev.

Onset-LOCAL evaluation (not whole-recording AUC): features sampled at GT speech onsets, weak
onsets (energy<1e6 at onset), lead-noise/lead-music frames, and speech/music/noise interiors.

Features (all causal, history-only, zero extra frame delay):
  rise = logE[t] - median(logE[t-4:t])     rising edge vs own 4-frame history
  rel  = logE[t] - p30(logE[t-30:t])       level relative to trailing background percentile
  a1   = |logE[t]-logE[t-1]|               frame log-velocity

Outputs results-10b.8-onset-evidence/onset-features.json
"""
import json
from pathlib import Path

import numpy as np

D = Path.home() / "workspace/_openvad_mig/datasets/prepared-v3-dev"
OUT = Path("/home/takomi/workspace/open-vad-rtl/analysis/benchmark/results-10b.8-onset-evidence")
OUT.mkdir(parents=True, exist_ok=True)
FRAME = 256
KEYS = ("rise", "rel", "a1", "energy_at")


def feats_for(energy):
    le = np.log(np.maximum(energy.astype(np.float64), 1.0))
    n = len(le)
    rise = np.full(n, np.nan)
    rel = np.full(n, np.nan)
    sw = np.lib.stride_tricks.sliding_window_view
    if n > 4:
        rise[4:] = le[4:] - np.median(sw(le, 4)[:n - 4], axis=1)
    if n > 30:
        rel[30:] = le[30:] - np.percentile(sw(le, 30)[:n - 30], 30, axis=1)
    a1 = np.abs(np.diff(le, prepend=le[0]))
    return le, rise, rel, a1


def auc(a, b):
    a = np.asarray([v for v in a if not np.isnan(v)], dtype=float)
    b = np.asarray([v for v in b if not np.isnan(v)], dtype=float)
    if len(a) == 0 or len(b) == 0:
        return None
    rng = np.random.default_rng(7)
    A = a if len(a) <= 200000 else rng.choice(a, 200000, replace=False)
    B = b if len(b) <= 200000 else rng.choice(b, 200000, replace=False)
    comb = np.concatenate([A, B])
    srt = np.sort(comb)
    lo = np.searchsorted(srt, comb, "left")
    hi = np.searchsorted(srt, comb, "right")
    ranks = (lo + hi - 1) / 2.0
    ra = ranks[:len(A)].sum()
    return round(float((ra - len(A) * (len(A) + 1) / 2) / (len(A) * len(B))), 4)


POP = ("onset_clean", "onset_clean_weak", "onset_mixed_noise", "onset_mixed_music",
       "lead_noise_frames", "lead_music_frames", "speech_interior", "music_interior",
       "noise_interior")
pop = {p: {k: [] for k in KEYS} for p in POP}


def add(p, i, rise, rel, a1, energy):
    pop[p]["rise"].append(rise[i])
    pop[p]["rel"].append(rel[i])
    pop[p]["a1"].append(a1[i])
    pop[p]["energy_at"].append(int(energy[i]))


ents = [json.loads(l) for l in (D / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
for e in ents:
    x = np.load(D / e["file"])
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    energy = (fr * fr).sum(axis=1) >> 8
    gt = np.frombuffer((D / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)[:n]
    le, rise, rel, a1 = feats_for(energy)
    cond = e["condition"]
    onsets = [i for i in range(1, n) if gt[i] == 1 and gt[i - 1] == 0]
    if cond == "clean":
        for i in onsets:
            add("onset_clean", i, rise, rel, a1, energy)
            if energy[i] < 1_000_000:
                add("onset_clean_weak", i, rise, rel, a1, energy)
        for i in range(1, n):
            if gt[i] == 1 and gt[i - 1] == 1:
                add("speech_interior", i, rise, rel, a1, energy)
    elif cond == "music-only":
        for i in range(n):
            if energy[i] >= 1_000_000:
                add("music_interior", i, rise, rel, a1, energy)
    elif cond == "noise-only":
        for i in range(n):
            if energy[i] >= 1_000_000:
                add("noise_interior", i, rise, rel, a1, energy)
    elif cond[-1].isdigit() and cond.startswith(("noise", "music")):
        lead = e["mix"]["lead_samples"] // FRAME
        lk = "lead_noise_frames" if cond.startswith("noise") else "lead_music_frames"
        ok = "onset_mixed_noise" if cond.startswith("noise") else "onset_mixed_music"
        for i in range(min(lead, n)):
            if energy[i] >= 1_000_000:
                add(lk, i, rise, rel, a1, energy)
        for i in onsets:
            add(ok, i, rise, rel, a1, energy)

res = {}
for p in POP:
    v = pop[p]
    if not v["rise"]:
        res[p] = {"n": 0}
        continue
    res[p] = {
        "n": len(v["rise"]),
        "rise_p10_p50_p90": [round(float(np.nanpercentile(v["rise"], q)), 3) for q in (10, 50, 90)],
        "rel_p10_p50_p90": [round(float(np.nanpercentile(v["rel"], q)), 3) for q in (10, 50, 90)],
        "a1_p50": round(float(np.nanmedian(v["a1"])), 3),
        "energy_p50": int(np.median(v["energy_at"])),
        "frac_energy_ge_1M": round(float(np.mean([ev >= 1_000_000 for ev in v["energy_at"]])), 4),
    }

pairs = {
    "clean-onset_vs_lead_noise": ("onset_clean", "lead_noise_frames"),
    "clean-onset_vs_music_int": ("onset_clean", "music_interior"),
    "clean-onset_vs_noise_int": ("onset_clean", "noise_interior"),
    "WEAK-onset_vs_lead_noise": ("onset_clean_weak", "lead_noise_frames"),
    "WEAK-onset_vs_music_int": ("onset_clean_weak", "music_interior"),
    "WEAK-onset_vs_noise_int": ("onset_clean_weak", "noise_interior"),
    "mixednoise-onset_vs_lead_noise": ("onset_mixed_noise", "lead_noise_frames"),
    "mixedmusic-onset_vs_lead_music": ("onset_mixed_music", "lead_music_frames"),
    "mixedmusic-onset_vs_music_int": ("onset_mixed_music", "music_interior"),
}
aucs = {}
for name, (pv, nv) in pairs.items():
    aucs[name] = {"auc_rise": auc(pop[pv]["rise"], pop[nv]["rise"]),
                  "auc_rel": auc(pop[pv]["rel"], pop[nv]["rel"]),
                  "auc_absd1": auc(pop[pv]["a1"], pop[nv]["a1"]),
                  "pos_n": len(pop[pv]["rise"]), "neg_n": len(pop[nv]["rise"])}

out = {"populations": res, "auc_onset_local": aucs,
       "definitions": {
           "rise": "logE[t] - median(logE[t-4:t]) (causal, 4-frame history, 0 added delay)",
           "rel": "logE[t] - p30(logE[t-30:t]) (causal, 30-frame history = 480 ms observation for floor)",
           "a1": "|logE[t]-logE[t-1]|",
           "weak_onset": "GT onset frame with energy < 1,000,000 (frozen ONSET_T)"},
       "causality_note": "all features use history only -> implementable streaming; rel floor needs a "
                         "30-frame (480 ms) circular buffer of log-energies, rise a 4-frame window.",
       "gt_caveats": [
           "mixed lead ends exactly at speech window start by construction; onset_mixed_* includes "
           "intra-utterance segment starts whose preceding frame is inside labelled speech",
           "music/noise interiors are energy-gated (E>=1M) so they represent the frames a loudness "
           "onset WOULD fire on",
           "labels heuristic (derived energy activity), not human"]}
(OUT / "onset-features.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print(json.dumps({"populations": res, "auc_onset_local": aucs}, indent=1))
