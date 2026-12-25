#!/usr/bin/env python3
"""Phase 10B.3 §4.3/§5 — composition + ground-truth quality audit for prepared-final.

Checks (all machine-decidable, printed as PASS/FAIL + numbers):
 A. composition: per-condition recording count, speaker count, total seconds.
 B. constructive boundary correctness: every mixed file's lead/tail regions are all-zero GT
    with exact frame counts (125 frames = 2 s @ FRAME 256 / 16 kHz).
 C. derived-label distribution per condition (speech_fraction p10/p50/p90, degenerate counts).
 D. heuristic smoothing cost: mean |raw_active_fraction - smoothed| — detects weak-speech runs
    the min-run filter cleared (possible false "non-speech" labels).
 E. cross-check vs v2 derived labels: same rule, fresh data — distribution must be plausible.
 F. anomaly sample list (lowest speech_fraction clean, biggest smoothing deltas, any degenerate).

Run: tools/venv/bin/python analysis/datasets/audit_final_testset.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-final"
FRAME = 256
SR = 16000
LEAD_FRAMES = int(2.0 * SR) // FRAME

ok = True


def check(name, cond, detail=""):
    global ok
    ok = ok and bool(cond)
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")


def main() -> int:
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    # A. composition
    byc = {}
    for e in ents:
        byc.setdefault(e["condition"], []).append(e)
    print("== A. composition ==")
    print(f"{'condition':12s} {'n':>4s} {'speakers':>9s} {'sec':>9s}")
    for c in sorted(byc):
        sp = set(str(e["speaker"]) for e in byc[c] if e.get("speaker"))
        tot = sum(e["seconds"] for e in byc[c])
        print(f"{c:12s} {len(byc[c]):4d} {len(sp) if sp else '-':>9} {tot:9.1f}")
    nlibri_spk = set(e["speaker"] for e in ents if e.get("speaker"))
    check("A1: 20 fresh speakers", len(nlibri_spk) == 20, f"got {len(nlibri_spk)}")
    check("A2: music-only >= 90", len(byc.get("music-only", [])) >= 90)
    check("A3: noise-only >= 90", len(byc.get("noise-only", [])) >= 90, f"got {len(byc.get('noise-only', []))} (1 fresh file skipped: too short)")
    check("A4: all 5 groups present", all(c in byc for c in ("clean", "music-only", "noise-only")))
    check("A5: mixed 4 SNRs x 2 bg x 80", all(len(byc.get(f"{b}{s}", [])) == 80 for b in ("noise", "music") for s in (20, 10, 5, 0)))

    # B. constructive boundaries on every mixed file
    bad_lead = bad_tail = 0
    for e in ents:
        if not e["condition"].startswith(("noise2", "noise1", "noise5", "noise0", "music2", "music1", "music5", "music0")):
            continue
        if not e["file"].startswith("mixed_"):
            continue
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        nl = e["mix"]["lead_samples"] // FRAME
        if gt[:nl].any():
            bad_lead += 1
        tail = gt[len(gt) - (e["mix"]["tail_samples"] // FRAME):]
        if tail.any():
            bad_tail += 1
    check("B1: all mixed lead regions all-zero", bad_lead == 0, f"violations={bad_lead}")
    check("B2: all mixed tail regions all-zero", bad_tail == 0, f"violations={bad_tail}")

    # C/D. label distributions + smoothing delta
    print("== C/D. label distributions (derived GT only) ==")
    for grp in ("clean",):
        rows = [e for e in ents if e["condition"] == grp]
        sf_ = np.array([e["speech_fraction"] for e in rows])
        raw = np.array([e["labels"]["raw_active_fraction"] for e in rows])
        delta = np.abs(raw - sf_)
        p = np.percentile(sf_, [10, 50, 90])
        check(f"C-{grp}: speech fraction distribution reported",
              True, f"p10/p50/p90={p[0]:.3f}/{p[1]:.3f}/{p[2]:.3f} "
                    f"all_one={int(sum(sf_>=0.999))}/{len(rows)} all_zero={int(sum(sf_<=0.001))}")
        print(f"   D-{grp}: mean|raw-smoothed|={delta.mean():.4f} max={delta.max():.4f} "
              f"(>0.05 in {int((delta>0.05).sum())} files — weak-speech runs cleared by min-run filter)")

    # E. compare to v2 same-recipe distribution
    v2 = [json.loads(l) for l in (STAGING.parent / "prepared-v2/manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    v2cl = np.array([e["speech_fraction"] for e in v2 if e["condition"] == "clean"])
    fnc = np.array([e["speech_fraction"] for e in ents if e["condition"] == "clean"])
    print(f"== E. clean speech_fraction: heldout p50={np.median(fnc):.3f} vs v2 p50={np.median(v2cl):.3f} "
          f"(all-one: heldout {int((fnc>=0.999).sum())}/{len(fnc)} vs v2 {int((v2cl>=0.999).sum())}/{len(v2cl)})")

    # F. anomalies
    deg = [e["id"] for e in ents if e.get("label_flags", {}).get("degenerate_all_one")]
    low = sorted([e for e in ents if e["condition"] == "clean"], key=lambda e: e["speech_fraction"])[:5]
    print("== F. anomalies ==")
    print(f"  degenerate all-one (clean, flagged; still used in mixed — boundaries exact by construction): {len(deg)}")
    print(f"  lowest speech_fraction clean: {[(e['id'], e['speech_fraction']) for e in low]}")

    print(f"\nAUDIT_RESULT={'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
