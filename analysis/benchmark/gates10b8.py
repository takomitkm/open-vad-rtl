#!/usr/bin/env python3
"""Phase 10B.8 §6 — provisional research gates PG-10b.8 (frozen before confirmation).

History kept: G1-G5 (10B.3) and RG1-RG7 (10B.7) results are NOT overwritten; gates10b7.py stays
as the historical evaluator. PG-10b.8 refines ONLY what 10B.5-10B.7 evidence showed to be
structurally miscalibrated, and every threshold is RELATIVE to the B0 anchor measured in-run
(no absolute value reverse-fitted to 10B.8 results):

PG1 background no-regression : music-only ev FA/h <= B0 ; noise-only ev FA/h <= B0
PG2 stuck improvement        : music stuck <= 0.60*B0 ; noise stuck <= 0.80*B0   (real movement)
PG3 onset honesty            : max pre_active over 8 mixed <= 0.55
                               (10B.5/7 fact: B0 0.65-1.00; 0.20 (old RG1) unattainable by ANY
                                energy-monotone mechanism -> raised to the improvement bar
                                justified by 10B.7 E-M1M3 pre_active 0.40-0.71 spread)
PG4 onset credit gain        : min mixed credit >= 0.30 AND >= B0_min + 0.15
PG5 clean retention          : clean frame coverage >= 0.90*B0 ; clean event FA/h <= 0.50*B0 ;
                               clean credit >= 0.90*B0
PG6 no fragmentation gaming  : mixed frag <= 1.15*B0 ; clean frag <= B0 ; reentry_fast <= 0.50
PG7 stability (paired)       : per-recording paired event-recall deltas on mixed:
                               frac_better >= 0.50 ; frac_much_worse(delta<=-0.30) <= 0.20 ;
                               per-SNR min mixed credit drop vs B0 <= 0.15 (no cliff)
PG8 no latch coverage        : mixed coverage >= 0.90*B0 AND min runs_per_gt >= 0.50
                               (the 10B.7 never-release mode scored coverage 1.0 with ~1 run)

RG7 (std <= 0.25 hard) retired as elimination gate per user spec — replaced by PG7 paired stats;
old RG7 numbers remain in 10B.7 outputs untouched. Gate pass counts are reported honestly; a
config must pass PG1-PG8 all to be a CANDIDATE; NONE => say so.

Run: tools/venv/bin/python analysis/benchmark/gates10b8.py <stage-dir>
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

MIX8 = ("noise20", "noise10", "noise5", "noise0", "music20", "music10", "music5", "music0")
B0 = "A-B0frozen"


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main() -> int:
    sd = Path(sys.argv[1])
    A = defaultdict(dict)
    for r in csv.DictReader(open(sd / "aggregate.csv", encoding="utf-8")):
        A[r["cfg"]][r["condition"]] = r
    if B0 not in A:
        raise SystemExit("B0 anchor missing")
    b0 = A[B0]

    # per-recording paired stats
    pr = defaultdict(dict)
    for r in csv.DictReader(open(sd / "per-recording.csv", encoding="utf-8")):
        pr[r["recording"]][r["cfg"]] = r

    def mix(cid, k):
        return [f(A[cid][c][k]) for c in MIX8 if c in A.get(cid, {}) and f(A[cid][c].get(k, "")) is not None]

    report = {"reference": B0, "gates": {}}
    for cid, conds in A.items():
        g = {}
        mu, no = conds.get("music-only"), conds.get("noise-only")
        bmu, bno = b0.get("music-only"), b0.get("noise-only")
        g["PG1_bg_fa<=B0"] = {
            "music": f(mu["v2_ev_fa_per_hour"]) if mu else None,
            "music_B0": f(bmu["v2_ev_fa_per_hour"]),
            "noise": f(no["v2_ev_fa_per_hour"]) if no else None,
            "noise_B0": f(bno["v2_ev_fa_per_hour"]),
            "pass": bool(mu and no) and f(mu["v2_ev_fa_per_hour"]) <= f(bmu["v2_ev_fa_per_hour"])
            and f(no["v2_ev_fa_per_hour"]) <= f(bno["v2_ev_fa_per_hour"])}
        g["PG2_stuck<=0.6/0.8*B0"] = {
            "music": int(mu["v2_stuck_records"]) if mu else None,
            "music_cap": round(0.60 * int(bmu["v2_stuck_records"]), 1),
            "noise": int(no["v2_stuck_records"]) if no else None,
            "noise_cap": round(0.80 * int(bno["v2_stuck_records"]), 1),
            "pass": bool(mu and no) and int(mu["v2_stuck_records"]) <= 0.60 * int(bmu["v2_stuck_records"])
            and int(no["v2_stuck_records"]) <= 0.80 * int(bno["v2_stuck_records"])}
        pre = mix(cid, "rm_pre_active_rate")
        g["PG3_pre_active<=0.55"] = {"val": max(pre) if pre else None,
                                     "pass": bool(pre) and max(pre) <= 0.55}
        cred, bcred = mix(cid, "rm_onset_credit_rate"), mix(B0, "rm_onset_credit_rate")
        g["PG4_credit>=0.30&B0+0.15"] = {
            "min_credit": min(cred) if cred else None, "B0_min": min(bcred) if bcred else None,
            "pass": bool(cred and bcred) and min(cred) >= 0.30 and min(cred) >= min(bcred) + 0.15}
        cl, bcl = conds.get("clean"), b0.get("clean")
        ok5 = cl and bcl
        g["PG5_clean_retention"] = {
            "cov": f(cl["rm_frame_coverage"]) if cl else None,
            "cov_B0": f(bcl["rm_frame_coverage"]),
            "fa": f(cl["v2_ev_fa_per_hour"]) if cl else None,
            "fa_B0": f(bcl["v2_ev_fa_per_hour"]),
            "credit": f(cl["rm_onset_credit_rate"]) if cl else None,
            "credit_B0": f(bcl["rm_onset_credit_rate"]),
            "pass": bool(ok5) and f(cl["rm_frame_coverage"]) >= 0.90 * f(bcl["rm_frame_coverage"])
            and f(cl["v2_ev_fa_per_hour"]) <= 0.50 * f(bcl["v2_ev_fa_per_hour"])
            and f(cl["rm_onset_credit_rate"]) >= 0.90 * f(bcl["rm_onset_credit_rate"])}
        fr, bfr = mix(cid, "rm_frag_rate"), mix(B0, "rm_frag_rate")
        clf, bclf = f(cl["rm_frag_rate"]) if cl else None, f(bcl["rm_frag_rate"])
        re = mix(cid, "rm_reentry_fast_frac")
        g["PG6_no_frag_gaming"] = {
            "frag_max": max(fr) if fr else None, "B0_max": max(bfr) if bfr else None,
            "clean_frag": clf, "reentry_fast_max": max(re) if re else None,
            "pass": bool(fr and bfr and clf is not None and bclf is not None and re)
            and max(fr) <= 1.15 * max(bfr) and clf <= bclf and max(re) <= 0.50}
        # PG7 paired per-recording
        dbet = dworse = n = 0
        snr_drop = 0.0
        for rid, cfs in pr.items():
            if cid not in cfs or B0 not in cfs:
                continue
            cond = cfs[cid]["condition"]
            if cond not in MIX8:
                continue
            x, y = f(cfs[cid]["event_recall"]), f(cfs[B0]["event_recall"])
            if x is None or y is None:
                continue
            n += 1
            if x > y + 1e-9:
                dbet += 1
            if x <= y - 0.30:
                dworse += 1
        bysnr = {c: (f(A[cid][c]["rm_onset_credit_rate"]) if c in A[cid] else None) for c in MIX8}
        for c in MIX8:
            if bysnr[c] is not None and c in b0 and f(b0[c]["rm_onset_credit_rate"]) is not None:
                snr_drop = max(snr_drop, f(b0[c]["rm_onset_credit_rate"]) - bysnr[c])
        g["PG7_paired_stability"] = {
            "n_mixed": n, "frac_better": round(dbet / n, 4) if n else None,
            "frac_much_worse": round(dworse / n, 4) if n else None,
            "max_snr_credit_drop": round(snr_drop, 4),
            "pass": bool(n) and dbet / n >= 0.50 and dworse / n <= 0.20 and snr_drop <= 0.15}
        cov, bcov = mix(cid, "rm_frame_coverage"), mix(B0, "rm_frame_coverage")
        rpg = mix(cid, "rm_runs_per_gt_mean")
        g["PG8_no_latch_coverage"] = {
            "min_cov": min(cov) if cov else None, "B0_min": min(bcov) if bcov else None,
            "min_runs_per_gt": min(rpg) if rpg else None,
            "pass": bool(cov and bcov and rpg) and min(cov) >= 0.90 * min(bcov)
            and min(rpg) >= 0.50}
        g["ALL"] = all(v["pass"] for k, v in g.items() if k != "ALL")
        report["gates"][cid] = g

    (sd / "gate_report_pg.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    ok = [c for c, gg in report["gates"].items() if gg["ALL"]]
    print("PG-all-pass configs:", ok or "NONE")
    for cid in list(report["gates"]):
        if cid == B0:
            continue
        gg = report["gates"][cid]
        fails = [k for k, v in gg.items() if k != "ALL" and not v["pass"]]
        print(f"  {cid:26s} pass={gg['ALL']!s:5s} fails={','.join(x.split('_')[0] for x in fails) or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
