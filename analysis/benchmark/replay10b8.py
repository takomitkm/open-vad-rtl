#!/usr/bin/env python3
"""Phase 10B.8 — per-frame trajectory dump for Vad8 candidates (spec §5 replayability).

Usage: tools/venv/bin/python analysis/benchmark/replay10b8.py <recording-id> <config-id> [cfgjson]
config-id resolves from results-10b.8-mechanism-research/confirmation-shortlist.json (configs map)
or from an explicit Cfg8 JSON string (3rd arg). 'A-B0frozen' replays through the frozen model.
Writes results-10b.8-mechanism-research/trajectories/<rec>__<cfg>.jsonl with the FULL record list
(state, reason, active, thr_on, thr_quiet, floor, fupd, rise_ok, energy, gt).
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
from cand10b8_models import Cfg8, Vad8  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v3-dev"
RES = REPO / "analysis" / "benchmark" / "results-10b.8-mechanism-research"
FRAME = 256


def resolve(cid: str, cfgjson: str | None):
    if cid == "A-B0frozen":
        return None
    if cfgjson:
        return json.loads(cfgjson)
    for f in (RES / "confirmation-shortlist.json", RES / "confirmation/configs.json",
              RES / "exploratory/configs.json"):
        if not f.exists():
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        d = d.get("configs", d)
        if cid in d:
            return d[cid]
    raise SystemExit(f"config {cid} not found")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("recording")
    ap.add_argument("config")
    ap.add_argument("cfgjson", nargs="?", default=None)
    a = ap.parse_args()
    cd = resolve(a.config, a.cfgjson)
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    e = next((x for x in ents if x["id"] == a.recording), None)
    if e is None:
        raise SystemExit("recording not in v3-dev manifest")
    x = np.load(STAGING / e["file"])
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    energy = (fr * fr).sum(axis=1) >> 8
    sign = fr < 0
    zcr = (sign[:, 1:] != sign[:, :-1]).sum(axis=1).astype(np.int32)
    gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)[:n]

    rows = []
    if cd is None:
        sys.path.insert(0, str(REPO / "model"))
        from pcm_vad_model import PcmVadModel
        m = PcmVadModel(frame_len=FRAME, onset_thresh=1_000_000, offset_thresh=250_000)
        for i in range(n):
            r = m._decide(int(energy[i]))
            rows.append({"frame": i, "energy": int(energy[i]), "zcr": int(zcr[i]), "gt": int(gt[i]),
                         "active": 1 if r.speech_active else 0,
                         "start": 1 if r.speech_start else 0, "end": 1 if r.speech_end else 0})
    else:
        v = Vad8(Cfg8(**cd))
        for i in range(n):
            r = v.process(int(energy[i]), int(zcr[i]))
            r["gt"] = int(gt[i])
            rows.append(r)
    tdir = RES / "trajectories"
    tdir.mkdir(parents=True, exist_ok=True)
    out = tdir / f"{a.recording}__{a.config}.jsonl"
    payload = "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n"
    out.write_text(payload, encoding="utf-8")
    print(json.dumps({"recording": a.recording, "config": a.config, "cfg": cd,
                      "frames": len(rows), "sha256": hashlib.sha256(payload.encode()).hexdigest()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
