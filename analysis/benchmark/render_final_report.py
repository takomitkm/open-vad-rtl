#!/usr/bin/env python3
"""Render docs/phase-10b.3-heldout-results.md from results-final/summary.csv.

Every figure is read from the evaluation output; nothing is hardcoded. Includes per-condition
frame + event tables (final split), mean/median/P95/worst stats, and the adoption verdict
computed against the pre-registered protocol thresholds (phase-10b.3-final-test-protocol.md §5).
Run: tools/venv/bin/python analysis/benchmark/render_final_report.py
"""
from __future__ import annotations

import csv
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SUMMARY = REPO / "analysis" / "benchmark" / "results-final" / "summary.csv"
OUT = REPO / "docs" / "phase-10b.3-heldout-results.md"

CONDS = ["clean", "music-only", "music20", "music10", "music5", "music0",
         "noise-only", "noise20", "noise10", "noise5", "noise0"]
DETS = ["pcm-default", "candidate-fixed", "webrtc-agg2"]


def main() -> int:
    R = {(r["condition"], r["detector"]): r for r in csv.DictReader(open(SUMMARY, encoding="utf-8"))}
    L = []
    L.append("# Phase 10B.3 — FINAL Held-out Evaluation Results (openvad-final-heldout-v1)\n")
    L.append("Protocol `protocol-10b.3-v1` (frozen BEFORE this run, see `phase-10b.3-final-test-protocol.md`).")
    L.append("Corpus: `datasets/prepared-final` — data objects proven disjoint from every historical")
    L.append("manifest/results set (`phase-10b.3-dataset-independence.md`). Detectors hash-pinned")
    L.append("(freeze doc). split=\"final\"; NO tuning of any kind was performed on this set.")
    L.append("GT note: derived-energy-activity labels are HEURISTIC, not human annotation; mixed")
    L.append("lead/tail boundaries are exact by construction (`phase-10b.3-gt-audit-heldout.md`).\n")

    L.append("## Final split — per condition x detector\n")
    L.append("| Condition | n | Det | FrameF1 | FrameRec | FramePrec | FrameFPR | FP-frame/hr | FP events | FP ev/hr | EvtPrec | EvtRec | EvtF1 | stuck-on | FA ratio med/p95 | longest-FA med/p95/worst | onset ms | offset ms |")
    L.append("|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for c in CONDS:
        for d in DETS:
            r = R.get((c, d))
            if not r:
                continue
            L.append("| {c} | {n} | {d} | {f1} | {rc} | {pc} | {fpr} | {fpfph} | {fpe} | {fevh} | {ep} | {er} | {ef1} | {stuck} | {far}/{farp} | {lfa}/{lfap}/{lfaw} | {on} | {off} |".format(
                c=c, n=r["recordings"], d=d, f1=r["frame_f1_mean"], rc=r["frame_recall_mean"],
                pc=r["frame_precision_mean"], fpr=r["frame_fpr_mean"],
                fpfph=r["false_positive_frames_per_hour"], fpe=r["fp_events_total"],
                fevh=r["false_events_per_hour_pooled"], ep=r["event_precision_mean"],
                er=r["event_recall_mean"], ef1=r["event_f1_mean"], stuck=r["stuck_on_records"],
                far=r["false_active_ratio_median"], farp=r["false_active_ratio_p95"],
                lfa=r["longest_false_activation_s_median"],
                lfap=r["longest_false_activation_s_p95"], lfaw=r["longest_false_activation_s_worst"],
                on=r.get("onset_latency_ms_mean", ""), off=r.get("offset_latency_ms_mean", "")))
    L.append("")

    def g(c, d, k):
        r = R.get((c, d))
        return r[k] if r else None

    L.append("## Adoption verdict vs pre-registered thresholds (protocol §5)\n")
    mixed_er_base = min(float(g(f"noise{s}", "pcm-default", "event_recall_mean") or 0) for s in (20, 10, 5, 0))
    mixed_er_adv = min(float(g(f"noise{s}", "candidate-fixed", "event_recall_mean") or 0) for s in (20, 10, 5, 0))
    noise_fa_base = float(g("noise-only", "pcm-default", "false_events_per_hour_pooled"))
    noise_fa_adv = float(g("noise-only", "candidate-fixed", "false_events_per_hour_pooled"))
    mus_fa_base = float(g("music-only", "pcm-default", "false_events_per_hour_pooled"))
    mus_fa_adv = float(g("music-only", "candidate-fixed", "false_events_per_hour_pooled"))
    t1 = mixed_er_adv >= 0.90
    t2 = noise_fa_adv <= noise_fa_base * 1.25
    t3 = mus_fa_adv <= mus_fa_base
    L.append(f"- T1 mixed(noise) event recall ≥0.90: advanced {mixed_er_adv:.4f} → **{'PASS' if t1 else 'FAIL'}** (baseline min {mixed_er_base:.4f})")
    L.append(f"- T2 noise-only event FA/h ≤ baseline+25%: advanced {noise_fa_adv:.2f} vs {noise_fa_base:.2f} (cap {noise_fa_base*1.25:.2f}) → **{'PASS' if t2 else 'FAIL'}**")
    L.append(f"- T3 music-only event FA/h ≤ baseline: advanced {mus_fa_adv:.2f} vs {mus_fa_base:.2f} → **{'PASS' if t3 else 'FAIL'}**")
    L.append(f"- Overall gate (all three): **{'PASS' if (t1 and t2 and t3) else 'FAIL'}**")
    L.append("")
    L.append("## Headline comparisons (final set)\n")
    L.append(f"- Noise-only event FA/h — baseline {noise_fa_base} vs advanced {noise_fa_adv} vs WebRTC {g('noise-only','webrtc-agg2','false_events_per_hour_pooled')}.")
    L.append(f"- Music-only event FA/h — baseline {mus_fa_base} vs advanced {mus_fa_adv} vs WebRTC {g('music-only','webrtc-agg2','false_events_per_hour_pooled')}.")
    L.append(f"- Noise-only stuck-on — baseline {g('noise-only','pcm-default','stuck_on_records')} vs advanced {g('noise-only','candidate-fixed','stuck_on_records')} vs WebRTC {g('noise-only','webrtc-agg2','stuck_on_records')}.")
    L.append(f"- Music-only stuck-on — baseline {g('music-only','pcm-default','stuck_on_records')} vs advanced {g('music-only','candidate-fixed','stuck_on_records')} vs WebRTC {g('music-only','webrtc-agg2','stuck_on_records')}.")
    L.append(f"- Clean event F1 — baseline {g('clean','pcm-default','event_f1_mean')} vs advanced {g('clean','candidate-fixed','event_f1_mean')} vs WebRTC {g('clean','webrtc-agg2','event_f1_mean')}.")
    L.append(f"- Noise0 event F1 — baseline {g('noise0','pcm-default','event_f1_mean')} vs advanced {g('noise0','candidate-fixed','event_f1_mean')} vs WebRTC {g('noise0','webrtc-agg2','event_f1_mean')}.")
    L.append("")
    L.append("## Consistency with the previously-informed test split (context, not independent)\n")
    L.append("Compare against `docs/phase-10b.2-benchmark-results.md` (test split): if final-set verdicts")
    L.append("match the historical test split, the prior exposure did not materially bias conclusions;")
    L.append("if they diverge, treat historical conclusions as suspect. Numbers are listed side by side")
    L.append("in the algorithm-decision doc.")
    L.append("")
    L.append("Per-recording rows: `analysis/benchmark/results-final/per-recording.csv`.")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
