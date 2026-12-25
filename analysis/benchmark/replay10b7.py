#!/usr/bin/env python3
"""Phase 10B.7 §5 — deterministic state-trajectory replay for research candidates.

Given a recording id + config, reconstructs the FULL per-frame trajectory (energy, zcr, floor,
thr_on, thr_quiet, mod_pct, state, active, transition reason) exactly as the runner produced it,
and writes JSONL. Same code path (cand10b7_models.CandVad), same integer inputs -> bit-stable.

Run:
  tools/venv/bin/python analysis/benchmark/replay10b7.py <recording-id> <config-id> \
      [--outdir results-10b.7-mechanism-research/trajectories]
config-id resolves from confirmation-shortlist.json / exploratory configs.json (by filename or
explicit json).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from cand10b7_models import CandCfg, CandVad  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v3-dev"
RES = REPO / "analysis" / "benchmark" / "results-10b.7-mechanism-research"
FRAME = 256


def find_cfg(cid: str) -> dict | None:
    for f in (RES / "confirmation-shortlist.json", RES / "exploratory/configs.json",
              RES / "confirmation/configs.json"):
        if not f.exists():
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        d = d.get("configs", d)
        if cid in d:
            return d[cid]
    raise SystemExit(f"config {cid} not found in shortlist/configs files")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("recording")
    ap.add_argument("config")
    ap.add_argument("--outdir", default=str(RES / "trajectories"))
    a = ap.parse_args()
    cd = find_cfg(a.config)
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    e = next((x for x in ents if x["id"] == a.recording), None)
    if e is None:
        raise SystemExit(f"recording {a.recording} not in v3-dev manifest")
    x = np.load(STAGING / e["file"])
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    energy = (fr * fr).sum(axis=1) >> 8
    sign = fr < 0
    zcr = (sign[:, 1:] != sign[:, :-1]).sum(axis=1).astype(np.int32)
    gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
    gt = gt[:min(n, len(gt))]

    if cd is None or cd == "FROZEN PcmVadModel 1e6/250k/3/5":
        sys.path.insert(0, str(REPO / "model"))
        from pcm_vad_model import PcmVadModel
        m = PcmVadModel(frame_len=FRAME, onset_thresh=1_000_000, offset_thresh=250_000)
        rows = []
        for i, ev in enumerate(energy):
            r = m._decide(int(ev))
            rows.append({"frame": i, "energy": int(ev), "zcr": int(zcr[i]), "gt": int(gt[i]),
                         "active": 1 if r.speech_active else 0,
                         "start": 1 if r.speech_start else 0, "end": 1 if r.speech_end else 0})
    else:
        v = CandVad(CandCfg(**cd))
        rows = []
        for i, (ev, zv) in enumerate(zip(energy, zcr)):
            rec = v.process(int(ev), int(zv))
            rec["gt"] = int(gt[i])
            rows.append(rec)

    odir = Path(a.outdir)
    odir.mkdir(parents=True, exist_ok=True)
    out = odir / f"{a.recording}__{a.config}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    meta = {"recording": a.recording, "condition": e["condition"], "config": a.config,
            "cfg": cd, "frames": len(rows), "sha256_output": hashlib.sha256(out.read_bytes()).hexdigest()}
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
