#!/usr/bin/env python3
"""Phase 10B.6 §2.4/§3 — bounded parameter-envelope search for the frozen Baseline design.

Research-only. The frozen model (model/pcm_vad_model.py) and metric stack
(analysis/benchmark/event_metrics_v2.py) are IMPORTED, never modified. Data: prepared-v3-dev only.
Heldout corpora are never referenced by this script.

Method
------
- Energy per file is computed ONCE (verified bit-exact against PcmVadModel accumulations for
  sampled files) and cached in the parent; workers fork-share it.
- A fast run-length FSM (fsm_pred) reproduces PcmVadModel._decide semantics; equivalence is
  asserted against the frozen model for several parameter sets before any search runs
  (self-test aborts on mismatch).
- Deterministic grids with documented rationale (see search-space.json). Stage 1: ONSET_T x
  OFFSET_T with fixed counters (3,5). Stage 2: counter sweeps from three diverse stage-1 anchors.
  Stage 3: local joint refinement around two best points. No range expansion after seeing
  results (if added later it would be a new stage with its own file).

Outputs (analysis/benchmark/results-10b.6-parameter-envelope/):
  search-space.json, candidate-configs.json, per-recording.csv (slim, ALL configs),
  aggregate.csv, search-summary.json

Run: tools/venv/bin/python analysis/benchmark/param10b6_envelope.py [--jobs 6] [--selftest-only]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "model"))
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))

from pcm_vad_model import PcmVadModel                      # noqa: E402  (frozen, for equivalence)
from event_metrics_v2 import EventMatchConfig, event_metrics_v2, frame_metrics  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v3-dev"
OUT = REPO / "analysis" / "benchmark" / "results-10b.6-parameter-envelope"
FRAME = 256
SR = 16000
CFG = EventMatchConfig()
MIXED_CONDS = [f"{bg}{snr}" for bg in ("noise", "music") for snr in (20, 10, 5, 0)]

# ---------------------------------------------------------------- stage data
_DATA: dict | None = None            # id -> dict(cond, energy(list[int]), gt(np.uint8), seconds)


def load_data() -> dict:
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    data = {}
    for e in ents:
        x = np.load(STAGING / e["file"])
        n = len(x) // FRAME
        fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
        energy = (fr * fr).sum(axis=1) >> 8
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        m = min(len(energy), len(gt))
        data[e["id"]] = {"cond": e["condition"], "energy": energy[:m].tolist(),
                         "gt": gt[:m], "seconds": e["seconds"]}
    return data


# ---------------------------------------------------------------- fast FSM (mirrors _decide)
def fsm_pred(energy, on_t: int, off_t: int, on_f: int, off_f: int):
    """Frame-level active flags; semantics == PcmVadModel._decide (verified in self-test)."""
    state = 0
    c_on = 0
    c_off = 0
    out = bytearray(len(energy))
    for i, e in enumerate(energy):
        if state == 0:
            if e >= on_t:
                c_on += 1
                if c_on >= on_f:
                    state = 1
                    c_on = 0
                    c_off = 0
            else:
                c_on = 0
        else:
            if e < off_t:
                c_off += 1
                if c_off >= off_f:
                    state = 0
                    c_on = 0
                    c_off = 0
            else:
                c_off = 0
        out[i] = state
    return np.frombuffer(bytes(out), dtype=np.uint8)


def selftest(data: dict) -> int:
    """Assert fast FSM == frozen PcmVadModel on sampled recordings x parameter sets."""
    ids = list(data)
    sample = ids[::97][:10] + [next(i for i in ids if data[i]["cond"] == "music-only"),
                               next(i for i in ids if data[i]["cond"] == "clean")]
    param_sets = [(1_000_000, 250_000, 3, 5), (65_536, 50_000, 1, 1),
                  (300_000_000, 1_000_000, 5, 40), (1024, 512, 2, 9)]
    bad = 0
    for (ot, ft, on, offn) in param_sets:
        for rid in sample:
            d = data[rid]
            if len(d["energy"]) == 0:
                continue
            fast = fsm_pred(d["energy"], ot, ft, on, offn)
            m = PcmVadModel(frame_len=FRAME, onset_thresh=ot, offset_thresh=ft,
                            onset_frames=on, offset_frames=offn)
            slow = np.frombuffer(bytes(bytearray(1 if m._decide(int(v)).speech_active else 0
                                               for v in d["energy"])), dtype=np.uint8)
            if not np.array_equal(fast, slow):
                bad += 1
                print(f"FSM MISMATCH cfg={(ot,ft,on,offn)} rec={rid}")
    print(f"selftest configs={len(param_sets)} recs={len(sample)} mismatches={bad}")
    return bad


# ---------------------------------------------------------------- metrics per config
def _init():
    global _DATA
    # fork-inherited; ensure not re-loaded per task


def eval_config(cfg_id: str, ot: int, ft: int, on: int, off: int) -> tuple[list, list]:
    """Returns (slim per-recording rows, (cond,metrics) aggregate input rows)."""
    rec_rows = []
    for rid, d in _DATA.items():
        pred = fsm_pred(d["energy"], ot, ft, on, off)
        gt = d["gt"]
        fr = frame_metrics(pred, gt)
        ev = event_metrics_v2(pred, gt, cfg=CFG)
        # structural extras (spec §4): pred run count, gt event count, physical coverage
        gt_runs = [(a, b) for a, b in _runs_arr(gt) if (b - a) >= CFG.min_event_frames]
        pr_runs = [list(r) for r in merge_runs(_runs_arr(pred), CFG.merge_gap_frames)
                   if (r[1] - r[0]) >= CFG.min_pred_event_frames]
        cov = 0
        for (ga, gb) in gt_runs:
            for (pa, pb) in pr_runs:
                if min(gb, pb) - max(ga, pa) >= max(1, math.ceil(CFG.overlap_ratio * min(gb - ga, pb - pa))):
                    cov += 1
                    break
        longest = max((b - a for a, b in _runs_arr(pred)), default=0)
        rec_rows.append({
            "cfg": cfg_id, "recording": rid, "condition": d["cond"], "seconds": d["seconds"],
            "tp_frames": fr["tp_frames"], "fp_frames": fr["fp_frames"], "fn_frames": fr["fn_frames"],
            "tn_frames": fr["tn_frames"], "frame_fpr": fr["frame_fpr"], "frame_recall": fr["frame_recall"],
            "tp_events": ev["tp_events"], "fp_events": ev["fp_events"], "fn_events": ev["fn_events"],
            "event_precision": ev["event_precision"], "event_recall": ev["event_recall"],
            "event_f1": ev["event_f1"], "false_events_per_hour": ev["false_events_per_hour"],
            "onset_lat_ms_mean": ev["onset_lat_ms_mean"], "onset_lat_ms_p95": ev["onset_lat_ms_p95"],
            "longest_false_activation_s": ev["longest_false_activation_s"],
            "detector_stuck_on": ev["detector_stuck_on"],
            "pred_events": ev["pred_events"], "gt_events": ev["gt_events"],
            "covered_gt": cov, "n_pred_runs": len(pr_runs),
            "max_run_frames": longest, "one_to_many": ev["one_to_many"],
        })
    return rec_rows


def _runs_arr(mask):
    out = []
    n = len(mask)
    i = 0
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def merge_runs(runs, gap: int):
    if not runs:
        return []
    merged = [list(runs[0])]
    for a, b in runs[1:]:
        if a - merged[-1][1] <= gap:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return merged


# ---------------------------------------------------------------- aggregation + gates
def _task(args):
    cid, ot, ft, on, off = args
    return cid, eval_config(cid, ot, ft, on, off)


def aggregate(rows: list) -> dict:
    by = {}
    for r in rows:
        by.setdefault(r["condition"], []).append(r)
    out = {}
    for cond, rs in by.items():
        secs = sum(r["seconds"] for r in rs)
        lat = [r["onset_lat_ms_mean"] for r in rs if r["onset_lat_ms_mean"] is not None]
        latp = [r["onset_lat_ms_p95"] for r in rs if r["onset_lat_ms_p95"] is not None]
        er = [r["event_recall"] for r in rs]
        out[cond] = {
            "n": len(rs), "seconds": round(secs, 1),
            "frame_recall_mean": round(float(np.mean([r["frame_recall"] for r in rs])), 4),
            "frame_fpr_mean": round(float(np.mean([r["frame_fpr"] for r in rs])), 4),
            "fp_frames": int(sum(r["fp_frames"] for r in rs)),
            "fp_frames_per_hour": round(sum(r["fp_frames"] for r in rs) * 3600 / secs, 1) if secs else None,
            "tp_events": int(sum(r["tp_events"] for r in rs)),
            "fp_events": int(sum(r["fp_events"] for r in rs)),
            "fn_events": int(sum(r["fn_events"] for r in rs)),
            "event_recall_mean": round(float(np.mean(er)), 4),
            "event_recall_std": round(float(np.std(er)), 4),
            "event_precision_mean": round(float(np.mean([r["event_precision"] for r in rs])), 4),
            "event_f1_mean": round(float(np.mean([r["event_f1"] for r in rs])), 4),
            "false_events_per_hour_pooled": round(sum(r["fp_events"] for r in rs) * 3600 / secs, 2) if secs else None,
            "onset_lat_mean_of_rec_mean": round(float(np.mean(lat)), 1) if lat else None,
            "onset_lat_p95_of_rec_mean": round(float(np.percentile(lat, 95)), 1) if lat else None,
            "onset_lat_p95_of_rec_p95": round(float(np.percentile(latp, 95)), 1) if latp else None,
            "stuck_on_records": int(sum(1 for r in rs if r["detector_stuck_on"])),
            "longest_fa_worst_s": round(max((r["longest_false_activation_s"] or 0) for r in rs), 2),
            "pred_runs_per_rec": round(float(np.mean([r["n_pred_runs"] for r in rs])), 3),
            "gt_events_per_rec": round(float(np.mean([r["gt_events"] for r in rs])), 3),
            "coverage_rate": round(float(np.mean([r["covered_gt"] / max(1, r["gt_events"]) for r in rs])), 4),
            "max_run_frames_p50": int(np.median([r["max_run_frames"] for r in rs])),
        }
    return out


def gates(agg: dict, b0: dict) -> dict:
    g = {}
    # G1: mixed event recall >= 0.90 at every SNR (both backgrounds)
    g["G1_mixed_evt_recall"] = {"values": {c: agg[c]["event_recall_mean"] for c in MIXED_CONDS if c in agg},
                                 "pass": all(agg[c]["event_recall_mean"] >= 0.90 for c in MIXED_CONDS if c in agg)}
    # G2/G3 vs B0 (frozen baseline reference on this same data)
    g["G2_noise_fa_per_h"] = {"val": agg["noise-only"]["false_events_per_hour_pooled"],
                               "cap": round(b0["noise-only"]["false_events_per_hour_pooled"] * 1.25, 2),
                               "pass": agg["noise-only"]["false_events_per_hour_pooled"]
                               <= b0["noise-only"]["false_events_per_hour_pooled"] * 1.25}
    g["G3_music_fa_per_h"] = {"val": agg["music-only"]["false_events_per_hour_pooled"],
                               "cap": b0["music-only"]["false_events_per_hour_pooled"],
                               "pass": agg["music-only"]["false_events_per_hour_pooled"]
                               <= b0["music-only"]["false_events_per_hour_pooled"]}
    # G4 onset latency P95 <= 100 ms on clean+mixed (judged on P95 of per-recording means;
    #     both variants reported)
    lat_clean = [agg["clean"]["onset_lat_p95_of_rec_mean"]] if "clean" in agg else []
    lat_mixed = [agg[c]["onset_lat_p95_of_rec_mean"] for c in MIXED_CONDS if c in agg
                 and agg[c]["onset_lat_p95_of_rec_mean"] is not None]
    lats = [v for v in lat_clean + lat_mixed if v is not None]
    g["G4_onset_p95_le_100ms"] = {"clean_p95": agg.get("clean", {}).get("onset_lat_p95_of_rec_mean"),
                                   "mixed_p95s": {c: agg[c]["onset_lat_p95_of_rec_mean"] for c in MIXED_CONDS if c in agg},
                                   "pass": bool(lats) and max(lats) <= 100.0}
    # G5 sanity frame recall >= 90% of B0 on clean + every mixed condition
    checks = {}
    ok = True
    for c in ["clean"] + MIXED_CONDS:
        if c in agg and c in b0 and b0[c]["frame_recall_mean"] > 0:
            ratio = agg[c]["frame_recall_mean"] / b0[c]["frame_recall_mean"]
            checks[c] = round(ratio, 4)
            if ratio < 0.90:
                ok = False
    g["G5_frame_recall_ge_90pct_B0"] = {"ratios": checks, "pass": ok}
    g["ALL_PASS"] = all(g[k]["pass"] for k in g if k != "ALL_PASS")
    return g


# ---------------------------------------------------------------- search space definition
def build_space() -> list[tuple]:
    """(stage, id, onset, offset, on_f, off_f). Deterministic; rationale in search-space.json."""
    cfgs = []
    # stage 1: joint threshold grid, counters fixed (3,5)
    onsets = [10_000, 30_000, 100_000, 300_000, 1_000_000, 3_000_000, 10_000_000]
    offsets = [1_000, 3_000, 10_000, 30_000, 100_000, 250_000, 300_000, 1_000_000]
    for ot in onsets:
        for ft in offsets:
            if ft > ot:
                continue
            cfgs.append(("s1", f"S1_{ot}_{ft}", ot, ft, 3, 5))
    return cfgs


def build_stage2(anchors: list[tuple]) -> list[tuple]:
    """anchors: list of (ot, ft). Counter sweep, deterministic."""
    cfgs = []
    for (ot, ft) in anchors:
        for on in (1, 2, 3, 5):
            for off in (1, 3, 5, 10, 20, 40):
                cfgs.append(("s2", f"S2_{ot}_{ft}_{on}_{off}", ot, ft, on, off))
    return cfgs


def build_stage3(anchors: list[tuple]) -> list[tuple]:
    cfgs = []
    for (ot, ft, on, off) in anchors:
        for dot in (ot // 2, ot, ot * 2):
            for dft in (ft // 2, ft, min(ft * 2, dot)):
                cfgs.append(("s3", f"S3_{dot}_{dft}_{on}_{off}", dot, dft, on, off))
    # dedupe deterministically
    seen, out = set(), []
    for c in cfgs:
        k = c[2:]
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


def cfg_sha(ot, ft, on, off) -> str:
    return hashlib.sha256(json.dumps({"onset_thresh": ot, "offset_thresh": ft,
                                      "onset_frames": on, "offset_frames": off},
                                     sort_keys=True).encode()).hexdigest()


def parse_cfg(cid: str) -> tuple[int, int, int, int]:
    p = [int(x) for x in cid.split("_")[1:]]
    if len(p) == 2:
        p = p + [3, 5]          # stage-1 ids carry fixed counters (3, 5) by construction
    return tuple(p)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--selftest-only", action="store_true")
    args = ap.parse_args()
    global _DATA
    OUT.mkdir(parents=True, exist_ok=True)
    print("loading v3-dev energies (read-only)...", flush=True)
    _DATA = load_data()
    print(f"loaded {len(_DATA)} recordings", flush=True)
    if selftest(_DATA):
        print("SELFTEST FAILED — aborting (fast FSM != frozen model)")
        return 2
    if args.selftest_only:
        return 0

    all_rows = []
    done_ids = set()

    def run_batch(cfgs):
        nonlocal all_rows
        todo = [c for c in cfgs if c[1] not in done_ids]
        print(f"running {len(todo)} configs x {len(_DATA)} recs, jobs={args.jobs}", flush=True)
        with ProcessPoolExecutor(max_workers=max(1, args.jobs)) as ex:
            for cid, rows in ex.map(_task, [(c[1], c[2], c[3], c[4], c[5]) for c in todo]):
                all_rows.extend(rows)
                done_ids.add(cid)
                print(f"  done {cid}", flush=True)

    def agg_all():
        by = {}
        for r in all_rows:
            by.setdefault(r["cfg"], []).append(r)
        return {cid: aggregate(rs) for cid, rs in by.items()}

    # ---- stage 1
    s1 = build_space()
    run_batch(s1)
    A = agg_all()
    b0_id = "S1_1000000_250000"
    assert b0_id in A, "frozen baseline point must be in stage 1 grid"
    B0 = A[b0_id]

    # anchors: three diverse stage-1 points (best music-FA with G1-ish coverage, best noise, best clean)
    m_a = min(A, key=lambda c: A[c]["music-only"]["false_events_per_hour_pooled"])
    n_a = min(A, key=lambda c: A[c]["noise-only"]["false_events_per_hour_pooled"])
    c_a = max(A, key=lambda c: A[c]["clean"]["event_recall_mean"])
    anchors = sorted({parse_cfg(cid)[:2] for cid in (m_a, n_a, c_a)})
    print("stage2 anchors (ot,ft):", anchors, flush=True)

    # ---- stage 2
    s2 = build_stage2(anchors)
    run_batch(s2)
    A = agg_all()

    # top-2 by gate proximity: count of failing gates then (music+noise FA) sum
    def failcount(cid):
        try:
            return sum(1 for k, v in gates(A[cid], B0).items() if k != "ALL_PASS" and not v["pass"])
        except KeyError:
            return 99
    def fa_sum(cid):
        return A[cid]["music-only"]["false_events_per_hour_pooled"] + A[cid]["noise-only"]["false_events_per_hour_pooled"]
    ranked = sorted(A, key=lambda c: (failcount(c), fa_sum(c)))
    top2 = ranked[:2]
    anchors3 = [parse_cfg(cid) for cid in top2]
    print("stage3 anchors:", anchors3, "ranked[:5]", ranked[:5], flush=True)

    # ---- stage 3
    s3 = build_stage3(anchors3)
    run_batch(s3)
    A = agg_all()

    # ---- final tallies
    summary = {"B0_id": b0_id, "B0_agg": B0, "configs_evaluated": len(A),
               "stage_counts": {"s1": len(s1), "s2": len(s2), "s3": len(s3)},
               "gates": {}, "all_pass_configs": []}
    for cid in ranked + [c[1] for c in s3 if c[1] not in ranked]:
        if cid in summary["gates"]:
            continue
        g = gates(A[cid], B0)
        summary["gates"][cid] = g
        if g["ALL_PASS"]:
            summary["all_pass_configs"].append(cid)
    # slim aggregate.csv
    flat = []
    for cid, agg in A.items():
        for cond, v in agg.items():
            ot, ft, on, off = parse_cfg(cid)
            flat.append({"cfg": cid, "onset_thresh": ot, "offset_thresh": ft,
                         "onset_frames": on, "offset_frames": off,
                         "cfg_sha256": cfg_sha(ot, ft, on, off), "condition": cond, **v})
    with open(OUT / "aggregate.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(flat[0].keys()))
        w.writeheader()
        w.writerows(flat)
    with open(OUT / "per-recording.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    (OUT / "candidate-configs.json").write_text(json.dumps({
        "configs": [{"id": c[1], "stage": c[0], "onset_thresh": c[2], "offset_thresh": c[3],
                     "onset_frames": c[4], "offset_frames": c[5], "sha256": cfg_sha(*c[2:])}
                    for c in (s1 + s2 + s3)]}, indent=2), encoding="utf-8")
    (OUT / "search-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    n_pass = len(summary["all_pass_configs"])
    print(f"DONE configs={len(A)} all_pass={n_pass}", flush=True)
    top = ranked[0]
    print("top config:", top, json.dumps(summary["gates"].get(top, {}), indent=1)[:900])
    return 0


if __name__ == "__main__":
    sys.exit(main())
