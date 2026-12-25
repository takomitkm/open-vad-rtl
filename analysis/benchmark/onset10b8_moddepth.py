#!/usr/bin/env python3
"""s4 addendum: local modulation-depth (std of logE over trailing k frames) onset discrimination."""
import json
from pathlib import Path
import numpy as np

D = Path.home() / "workspace/_openvad_mig/datasets/prepared-v3-dev"
OUT = Path("/home/takomi/workspace/open-vad-rtl/analysis/benchmark/results-10b.8-onset-evidence")
FRAME = 256

def auc(a, b):
    a = np.asarray([v for v in a if not np.isnan(v)], float)
    b = np.asarray([v for v in b if not np.isnan(v)], float)
    if len(a) == 0 or len(b) == 0: return None
    rng = np.random.default_rng(11)
    A = a if len(a) <= 200000 else rng.choice(a, 200000, replace=False)
    B = b if len(b) <= 200000 else rng.choice(b, 200000, replace=False)
    comb = np.concatenate([A, B]); srt = np.sort(comb)
    lo = np.searchsorted(srt, comb, "left"); hi = np.searchsorted(srt, comb, "right")
    ranks = (lo + hi - 1) / 2.0
    return round(float((ranks[:len(A)].sum() - len(A)*(len(A)+1)/2) / (len(A)*len(B))), 4)

POPS = ("onset_clean","onset_clean_weak","onset_mixed_noise","onset_mixed_music",
        "lead_noise_frames","lead_music_frames","speech_interior","music_interior","noise_interior")
pop = {p: {"s16": [], "s64": [], "ratio": []} for p in POPS}

def add(p, i, s16, s64, ratio):
    pop[p]["s16"].append(s16[i]); pop[p]["s64"].append(s64[i]); pop[p]["ratio"].append(ratio[i])

ents = [json.loads(l) for l in (D/"manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
sw = np.lib.stride_tricks.sliding_window_view
for e in ents:
    x = np.load(D / e["file"])
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    energy = (fr * fr).sum(axis=1) >> 8
    gt = np.frombuffer((D / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)[:n]
    le = np.log(np.maximum(energy.astype(np.float64), 1.0))
    s16 = np.full(n, np.nan); s64 = np.full(n, np.nan)
    if n > 17: s16[16:] = np.std(sw(le, 16)[:n-16], axis=1)
    if n > 64: s64[64:] = np.std(sw(le, 64)[:n-64], axis=1) + 1e-9
    ratio = s16 / s64
    cond = e["condition"]
    onsets = [i for i in range(1, n) if gt[i] == 1 and gt[i-1] == 0]
    if cond == "clean":
        for i in onsets:
            add("onset_clean", i, s16, s64, ratio)
            if energy[i] < 1_000_000: add("onset_clean_weak", i, s16, s64, ratio)
        for i in range(1, n):
            if gt[i] == 1 and gt[i-1] == 1: add("speech_interior", i, s16, s64, ratio)
    elif cond == "music-only":
        for i in range(n):
            if energy[i] >= 1_000_000: add("music_interior", i, s16, s64, ratio)
    elif cond == "noise-only":
        for i in range(n):
            if energy[i] >= 1_000_000: add("noise_interior", i, s16, s64, ratio)
    elif cond[-1].isdigit() and cond.startswith(("noise","music")):
        lead = e["mix"]["lead_samples"] // FRAME
        lk = "lead_noise_frames" if cond.startswith("noise") else "lead_music_frames"
        ok = "onset_mixed_noise" if cond.startswith("noise") else "onset_mixed_music"
        for i in range(min(lead, n)):
            if energy[i] >= 1_000_000: add(lk, i, s16, s64, ratio)
        for i in onsets: add(ok, i, s16, s64, ratio)

res = {}
for p in POPS:
    v = pop[p]["ratio"]
    if not v: res[p] = {"n": 0}; continue
    rv = np.asarray([x for x in v if not np.isnan(x)])
    res[p] = {"n": len(rv),
              "ratio_p10_p50_p90": [round(float(np.percentile(rv,q)),3) for q in (10,50,90)],
              "s16_p50": round(float(np.nanmedian(pop[p]["s16"])),3)}
pairs = {
 "clean-onset_vs_lead_noise": ("onset_clean","lead_noise_frames"),
 "WEAK-onset_vs_lead_noise": ("onset_clean_weak","lead_noise_frames"),
 "WEAK-onset_vs_music_int": ("onset_clean_weak","music_interior"),
 "mixednoise-onset_vs_lead_noise": ("onset_mixed_noise","lead_noise_frames"),
 "mixedmusic-onset_vs_music_int": ("onset_mixed_music","music_interior"),
 "speech-int_vs_music-int": ("speech_interior","music_interior"),
 "speech-int_vs_noise-int": ("speech_interior","noise_interior"),
}
aucs = {k: {"auc_mod_ratio": auc(pop[a]["ratio"], pop[b]["ratio"]),
            "auc_s16": auc(pop[a]["s16"], pop[b]["s16"])} for k,(a,b) in pairs.items()}
out = {"modulation_depth": res, "auc": aucs,
       "definitions": {"s16": "std(logE trailing 16 frames) (256 ms, syllabic scale)",
                       "s64": "std(logE trailing 64 frames) (1.02 s)",
                       "ratio": "s16/s64 — local modulation concentration vs slower scale (causal)"}}
(OUT / "modulation-depth.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print(json.dumps(out, indent=1))
