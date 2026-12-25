#!/usr/bin/env python3
"""Phase 10B.4R §4 — ground-truth / integrity audit for a rebuilt v3 corpus.

Checks (single read per file; sha256 + np.load over the same bytes):
  A composition: per condition n / speakers / seconds
  B integrity: samples % 256 == 0; gt len == samples//256; sha256(npy) == manifest;
    npy dtype int16 and length == samples.
  C clean label distribution: speech_fraction p10/p50/p90, all-one/all-zero counts, smoothing
    delta, weak-margin band (active frames with RMS in [0.25, 0.35)*median).
  D mixed: lead/tail 125-frame regions all-zero; GT identical across the 8 SNR variants of the
    same utterance; speech_fraction distribution.
  E anomalies: lowest clean speech_fraction, clean < 0.5, mixed < 0.2.

Run: tools/venv/bin/python analysis/datasets/audit_v3_corpora.py <corpus_dir> [--out json] [--skip-sha]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

FRAME = 256
SR = 16000
LEAD_FRAMES = int(2.0 * SR) // FRAME   # 125


def load_jsonl(p: Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--out", default=None)
    ap.add_argument("--skip-sha", action="store_true")
    args = ap.parse_args()
    d = Path(args.corpus).expanduser()
    ents = load_jsonl(d / "manifest.jsonl")
    res: dict = {"corpus": str(d), "entries": len(ents)}
    fails = []
    bad = {"len": 0, "gt_len": 0, "sha": 0, "dtype": 0, "samples_mod": 0}
    bands = []
    for e in ents:
        if e["samples"] % FRAME != 0:
            bad["samples_mod"] += 1
        data = (d / e["file"]).read_bytes()
        if not args.skip_sha and hashlib.sha256(data).hexdigest() != e["sha256"]:
            bad["sha"] += 1
        x = np.load(io.BytesIO(data))
        if x.dtype != np.int16:
            bad["dtype"] += 1
        if len(x) != e["samples"]:
            bad["len"] += 1
        gt = np.frombuffer((d / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        if len(gt) != e["samples"] // FRAME:
            bad["gt_len"] += 1
        if e["condition"] == "clean" and (gt == 1).any():
            n = len(x) // FRAME
            r = np.sqrt((x[: n * FRAME].reshape(n, FRAME).astype(np.float64) ** 2).mean(axis=1))
            med = float(np.median(r)) if len(r) else 0.0
            if med > 0:
                band = (gt == 1) & (r >= 0.25 * med) & (r < 0.35 * med)
                bands.append(float(band.sum()) / float((gt == 1).sum()))
    res["integrity"] = {"violations": bad, "checked": len(ents), "sha_checked": not args.skip_sha}
    if any(bad.values()):
        fails.append(f"integrity violations: {bad}")

    comp = {}
    for e in ents:
        c = comp.setdefault(e["condition"], {"n": 0, "speakers": set(), "seconds": 0.0})
        c["n"] += 1; c["speakers"].add(e.get("speaker")); c["seconds"] += e["seconds"]
    res["composition"] = {k: {"n": v["n"], "speakers": len([s for s in v["speakers"] if s]),
                              "seconds": round(v["seconds"], 1)} for k, v in sorted(comp.items())}

    cl = [e for e in ents if e["condition"] == "clean"]
    sf_ = np.array([e["speech_fraction"] for e in cl])
    raw = np.array([e["labels"]["raw_active_fraction"] for e in cl])
    res["clean_labels"] = {
        "n": len(cl),
        "speech_fraction_p10_p50_p90": [round(float(np.percentile(sf_, p)), 4) for p in (10, 50, 90)],
        "min": round(float(sf_.min()), 4), "max": round(float(sf_.max()), 4),
        "all_one": int((sf_ >= 0.999).sum()), "all_zero": int((sf_ <= 0.001).sum()),
        "raw_vs_smoothed_mean_abs_delta": round(float(np.mean(np.abs(raw - sf_))), 4),
        "raw_vs_smoothed_max_delta": round(float(np.max(np.abs(raw - sf_))), 4),
        "n_segments_p50_p90_max": [int(np.percentile([e["labels"]["n_activity_segments"] for e in cl], p)) for p in (50, 90)]
                                  + [int(max(e["labels"]["n_activity_segments"] for e in cl))],
        "weak_margin_band_fraction_mean": round(float(np.mean(bands)), 4) if bands else None,
    }

    mixed = [e for e in ents if e["file"].startswith("mixed_")]
    lead_bad = tail_bad = 0
    gt_by_utt = defaultdict(list)
    for e in mixed:
        gt = np.frombuffer((d / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        nl = e["mix"]["lead_samples"] // FRAME
        nt = e["mix"]["tail_samples"] // FRAME
        if gt[:nl].any():
            lead_bad += 1
        if gt[len(gt) - nt:].any():
            tail_bad += 1
        gt_by_utt[e["id"].split("_x")[0]].append(gt)
    across_ok = all(all(np.array_equal(gs[0], g) for g in gs) for gs in gt_by_utt.values())
    msf = np.array([e["speech_fraction"] for e in mixed]) if mixed else np.zeros(0)
    res["mixed"] = {
        "n": len(mixed),
        "lead_label_violations": lead_bad, "tail_label_violations": tail_bad,
        "gt_identical_across_snr_variants": bool(across_ok),
        "speech_fraction_p10_p50_p90": [round(float(np.percentile(msf, p)), 4) for p in (10, 50, 90)] if len(msf) else None,
        "speech_fraction_min_max": [round(float(msf.min()), 4), round(float(msf.max()), 4)] if len(msf) else None,
        "all_one": int((msf >= 0.999).sum()), "all_zero": int((msf <= 0.001).sum()),
    }
    if lead_bad or tail_bad or not across_ok:
        fails.append("mixed boundary/consistency check failed")

    low = sorted(cl, key=lambda e: e["speech_fraction"])[:5]
    res["anomalies"] = {
        "lowest_clean": [(e["id"], e["speech_fraction"]) for e in low],
        "clean_below_0.5": [(e["id"], e["speech_fraction"]) for e in cl if e["speech_fraction"] < 0.5],
        "mixed_below_0.2": len([e for e in mixed if e["speech_fraction"] < 0.2]),
    }
    res["result"] = "PASS" if not fails else "FAIL"
    res["failures"] = fails
    print(json.dumps(res, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
