#!/usr/bin/env python3
"""Phase 6 research: compare candidate decision rules on the DEV split using cached features.

Candidates:
  zcr    : energy thresholds gated by zero-crossing-rate maximum
  adapt  : adaptive noise-floor ratio (attack/decay) + optional zcr gate
  mod    : short-term energy modulation ratio + optional zcr gate

Prints per-condition dev metrics; no test-split evaluation here.
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from run_benchmark import metrics  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared"


def fsm(e, zcr, onset, offset, zmax, mode):
    state = 0; oc = 0; qc = 0
    out = np.zeros(len(e), dtype=np.uint8)
    nf = e[0] if len(e) else 0.0
    ema = e[0] if len(e) else 0.0
    for i in range(len(e)):
        ev = float(e[i]); zv = int(zcr[i])
        if mode == "zcr":
            speech_ok = (ev >= onset) and (zv <= zmax)
            quiet_ok = (ev < offset) or (zv > zmax)
        elif mode == "adapt":
            if ev < nf:
                nf -= (nf - ev) / 4.0
            else:
                nf += (ev - nf) / 32.0
            speech_ok = (ev > nf * onset) and (zv <= zmax)
            quiet_ok = (ev < nf * offset) or (zv > zmax)
        elif mode == "mod":
            speech_ok = (ev > ema * onset) and (zv <= zmax)
            quiet_ok = (ev < ema * offset) or (zv > zmax)
            ema += (ev - ema) / 32.0
        else:
            raise ValueError(mode)
        if state == 0:
            if speech_ok:
                if oc == 2:
                    oc = 0; qc = 0; state = 1
                else:
                    oc += 1
            else:
                oc = 0
        else:
            if quiet_ok:
                if qc == 4:
                    oc = 0; qc = 0; state = 0
                else:
                    qc += 1
            else:
                qc = 0
        out[i] = state
    return out


def summarize(data, mode, onset, offset, zmax):
    res = {}
    for group in ("clean", "music-only", "mixed"):
        f1s, recs, fprs, fphs = [], [], [], []
        for d in data:
            if d["split"] != "dev":
                continue
            c = d["cond"]
            if group == "mixed" and not c.startswith("music"):
                continue
            if group != "mixed" and c != group:
                continue
            m = metrics(fsm(d["e"], d["zcr"], onset, offset, zmax, mode), d["gt"])
            f1s.append(m["f1"]); recs.append(m["recall"]); fprs.append(m["fpr"]); fphs.append(m["false_alarms_per_hour"])
        res[group] = (float(np.mean(f1s)), float(np.mean(recs)), float(np.mean(fprs)), float(np.mean(fphs)))
    return res


def main() -> int:
    data = pickle.loads((STAGING / "features.pkl").read_bytes())
    print("dev entries", sum(1 for d in data if d["split"] == "dev"))
    tests = []
    # zcr grid
    for on in (500_000, 1_000_000):
        for ratio in (0.25, 0.5):
            for zmax in (100, 105, 110, 115, 120, 255):
                tests.append(("zcr", on, int(on * ratio), zmax))
    # adapt grid (onset ratio)
    for ratio in (1.5, 2.0, 2.5, 3.0):
        for zmax in (105, 115, 255):
            tests.append(("adapt", ratio, 1.0, zmax))
    # mod grid
    for ratio in (1.02, 1.05, 1.1, 1.2):
        for zmax in (105, 115, 255):
            tests.append(("mod", ratio, 0.8, zmax))

    rows = []
    for mode, on, off, zmax in tests:
        r = summarize(data, mode, on, off, zmax)
        rows.append((mode, on, off, zmax, r))
        c = r["clean"]; m = r["music-only"]; x = r["mixed"]
        print(f"{mode:5s} on={on:<9} off={off:<8} zmax={zmax:<3} "
              f"clean F1={c[0]:.3f} rec={c[1]:.3f} | music FPR={m[2]:.3f} FA/h={m[3]:.0f} | mixed F1={x[0]:.3f} rec={x[1]:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
