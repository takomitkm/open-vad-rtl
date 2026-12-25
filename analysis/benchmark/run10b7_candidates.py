#!/usr/bin/env python3
"""Phase 10B.7 §5/§6 — unified offline replay + two-phase experiments.

Frozen objects imported, never modified:
  baseline     : model/pcm_vad_model.py (PcmVadModel, exact frozen driver) as B0 anchor
  metrics      : event_metrics_v2 (v2 historical view, emitted unchanged)
                 research_metrics_10b7 (RM view, additive)
Candidate FSM: analysis/benchmark/cand10b7_models.py — its static special case is frame-exact
  equal to PcmVadModel (test_cand10b7_models.py); the runner RE-ASSERTS the equivalence on real
  dev energies before any experiment (guard), then evaluates every model through the same loop.

Two-phase discipline (spec §6):
  EXPLORATORY  subset = sha256("10b7split"+id) % 100 < 50 (~half of v3-dev). Config grids are
               chosen/adjusted ONLY here; outputs under exploratory/.
  CONFIRMATION FULL v3-dev (919), shortlist frozen in confirmation-shortlist.json (written once
               by the explore stage), outputs write-once. heldout-v2 never referenced.

Run: tools/venv/bin/python analysis/benchmark/run10b7_candidates.py --stage explore|confirm [--jobs 6]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
sys.path.insert(0, str(REPO / "model"))

from cand10b7_models import CandCfg, CandVad            # noqa: E402
from event_metrics_v2 import EventMatchConfig, event_metrics_v2, frame_metrics  # noqa: E402
from pcm_vad_model import PcmVadModel                   # noqa: E402
from research_metrics_10b7 import ResearchCfg, research_metrics  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v3-dev"
OUT = REPO / "analysis" / "benchmark" / "results-10b.7-mechanism-research"
FRAME = 256
V2CFG = EventMatchConfig()
RFCFG = ResearchCfg()
BASELINE_CID = "A-B0frozen"
_SHARED_DATA: dict = {}          # populated in parent before fork; workers inherit via COW


def stable_hash(t: str) -> int:
    return int(hashlib.sha256(t.encode()).hexdigest(), 16)


def in_explo(rid: str) -> bool:
    return stable_hash("10b7split" + rid) % 100 < 50


def frame_features(x: np.ndarray):
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    energy = (fr * fr).sum(axis=1) >> 8
    sign = fr < 0
    zcr = (sign[:, 1:] != sign[:, :-1]).sum(axis=1).astype(np.int32)
    return energy, zcr


# --------------------------------------------------------------------- config registry
def C(**kw) -> CandCfg:
    return CandCfg(**kw)


BASE = dict(onset_t_abs=1_000_000, sus_t_abs=250_000)


def exploratory_configs():
    cfgs = [
        # anchors / pure single mechanisms (baseline absolute thresholds, baseline counters)
        ("A-B0frozen", None),                                   # frozen PcmVadModel driver
        ("E-static", C(adaptive_floor=0, hangover_enable=0, offset_frames=5, **BASE)),
        ("E-M1", C(adaptive_floor=1, hangover_enable=0, offset_frames=5, **BASE)),
        ("E-M2static", C(adaptive_floor=0, hangover_enable=0, offset_frames=5,
                         onset_t_abs=1_000_000, sus_t_abs=65_536)),
        ("E-M3", C(adaptive_floor=0, hangover_enable=1, hangover_frames=16, **BASE)),
        ("E-M4", C(adaptive_floor=0, hangover_enable=0, offset_frames=5, mod_gate=1, **BASE)),
        ("E-M1M3", C(adaptive_floor=1, hangover_enable=1, hangover_frames=16,
                     floor_fast_shift=3, floor_slow_shift=9, floor_active_shift=11,
                     k_on_q8=1024, **BASE)),
    ]
    # M1 floor-dynamics grid (counters as baseline, no hangover yet): 12 points
    for ff in (2, 3, 4):
        for fs in (8, 10):
            for fa in (10, 12):
                for kon in (1024, 1536):
                    if (ff, fs, fa, kon) in {(3, 10, 12, 1024), (4, 8, 12, 1024),
                                             (4, 8, 10, 1536), (4, 8, 12, 1536),
                                             (4, 10, 12, 1024), (4, 10, 10, 1536),
                                             (4, 10, 12, 1536)}:
                        continue
                    cfgs.append((f"E-M1-f{ff}{fs}{fa}-k{kon}",
                                 C(adaptive_floor=1, hangover_enable=0, offset_frames=5,
                                   floor_fast_shift=ff, floor_slow_shift=fs,
                                   floor_active_shift=fa, k_on_q8=kon, k_sus_q8=512, **BASE)))
    # hangover sizes on top of M1 (dynamics fixed at default grid centre)
    fixm1 = dict(floor_fast_shift=3, floor_slow_shift=9, floor_active_shift=11, k_on_q8=1024,
                 k_sus_q8=512)
    for h in (8, 16, 32, 64):
        cfgs.append((f"E-M1H{h}", C(adaptive_floor=1, hangover_enable=1, hangover_frames=h,
                                    **fixm1, **BASE)))
    for r in (16, 64, 256):
        cfgs.append((f"E-M1H16R{r}", C(adaptive_floor=1, hangover_enable=1, hangover_frames=16,
                                       refractory_frames=r, **fixm1, **BASE)))
    # lower absolute clamps (weak-onset relief) with M1 (+ hangover variant)
    for oa, sa in ((500_000, 131_072), (250_000, 65_536)):
        cfgs.append((f"E-M1-lo{oa}-{sa}", C(adaptive_floor=1, hangover_enable=1,
                                           hangover_frames=16, onset_t_abs=oa, sus_t_abs=sa,
                                           **fixm1)))
        cfgs.append((f"E-M1nH-lo{oa}-{sa}", C(adaptive_floor=1, hangover_enable=0,
                                             offset_frames=5, onset_t_abs=oa, sus_t_abs=sa,
                                             **fixm1)))
    # quiet ceiling variants (latch bound)
    for sx in (8_000_000, 24_000_000):
        cfgs.append((f"E-M1H16-x{sx}", C(adaptive_floor=1, hangover_enable=1, hangover_frames=16,
                                         **fixm1, **BASE, sus_t_max=sx)))
    # M4 gate with M1+M3
    cfgs.append(("E-M1H16+M4", C(adaptive_floor=1, hangover_enable=1, hangover_frames=16,
                                 mod_gate=1, **fixm1, **BASE)))
    return cfgs


# --------------------------------------------------------------------- per-file evaluation
def _scalar_rm(rm: dict) -> dict:
    lat = rm.pop("onset_lat_frames") or []
    lead = rm.pop("lead_frames") or []
    cov = rm.pop("event_coverage") or []
    ovh = rm.pop("overhang_frames") or []
    rm.pop("gt_frames"); rm.pop("covered_gt_frames")
    out = dict(rm)
    out["rm_onset_lat_p50"] = float(np.median(lat)) if lat else None
    out["rm_onset_lat_p95"] = float(np.percentile(lat, 95)) if lat else None
    out["rm_lead_p50"] = float(np.median(lead)) if lead else None
    out["rm_lead_p95"] = float(np.percentile(lead, 95)) if lead else None
    out["rm_event_cov_mean"] = round(float(np.mean(cov)), 4) if cov else None
    out["rm_overhang_mean"] = round(float(np.mean(ovh)), 2) if ovh else None
    out["rm_overhang_p90"] = float(np.percentile(ovh, 90)) if ovh else None
    return out


def _eval_file(args):
    rid, cids, cfg_dicts = args
    energy, zcr, gt, cond, secs = _SHARED_DATA[rid]
    out = []
    for cid, cd in zip(cids, cfg_dicts):
        if cd is None:                       # frozen baseline driver
            m = PcmVadModel(frame_len=FRAME, onset_thresh=1_000_000, offset_thresh=250_000)
            pred = np.frombuffer(bytes(bytearray(
                1 if m._decide(int(v)).speech_active else 0 for v in energy)), dtype=np.uint8)
        else:
            v = CandVad(CandCfg(**cd))
            pred = np.frombuffer(bytes(bytearray(
                v.process(int(e), int(z))["active"] for e, z in zip(energy, zcr))), dtype=np.uint8)
        row = {"cfg": cid, "recording": rid, "condition": cond, "seconds": secs}
        row.update(frame_metrics(pred, gt))
        row.update(event_metrics_v2(pred, gt, cfg=V2CFG))
        row.update(_scalar_rm(research_metrics(pred, gt, RFCFG)))
        out.append(row)
    return out


def load_all(ids=None):
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    data = {}
    for e in ents:
        if ids is not None and not ids(e["id"]):
            continue
        x = np.load(STAGING / e["file"])
        energy, zcr = frame_features(x)
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        m = min(len(energy), len(gt))
        data[e["id"]] = (energy[:m], zcr[:m], gt[:m], e["condition"], e["seconds"])
    return data


def guard_static_equivalence(data, max_files=6, frames=400):
    cd = dict(adaptive_floor=0, hangover_enable=0, onset_t_abs=1_000_000, sus_t_abs=250_000,
              onset_frames=3, offset_frames=5, mod_gate=0)
    bad = 0
    for i, (rid, (energy, zcr, gt, cond, secs)) in enumerate(data.items()):
        if i >= max_files:
            break
        e2 = energy[:frames]
        v = CandVad(CandCfg(**cd))
        fast = [v.process(int(x))["active"] for x in e2]
        m = PcmVadModel(frame_len=FRAME, onset_thresh=1_000_000, offset_thresh=250_000)
        slow = [1 if m._decide(int(x)).speech_active else 0 for x in e2]
        if fast != slow:
            bad += 1
    return bad


MIX8 = ("noise20", "noise10", "noise5", "noise0", "music20", "music10", "music5", "music0")


def aggregate(rows):
    by = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by[r["cfg"]][r["condition"]].append(r)

    def q(v):
        v = np.asarray(v, dtype=float)
        return [round(float(np.percentile(v, p)), 4) for p in (10, 50, 90)] if len(v) else None

    out = []
    for cid, conds in by.items():
        for cond, rs in conds.items():
            secs = sum(r["seconds_eval"] for r in rs)
            gev = sum(r["gt_events"] for r in rs)
            er = [r["event_recall"] for r in rs]
            onp = [r["onset_lat_ms_p95"] for r in rs if r["onset_lat_ms_p95"] not in (None, "")]
            olp = [r["offset_lat_ms_p95"] for r in rs if r["offset_lat_ms_p95"] not in (None, "")]
            out.append({
                "cfg": cid, "condition": cond, "n": len(rs), "seconds": round(secs, 1),
                "frame_recall_mean": round(float(np.mean([r["frame_recall"] for r in rs])), 4),
                "frame_f1_mean": round(float(np.mean([r["frame_f1"] for r in rs])), 4),
                "frame_fpr_mean": round(float(np.mean([r["frame_fpr"] for r in rs])), 4),
                "fp_frames_per_hour": round(sum(r["fp_frames"] for r in rs) * 3600 / secs, 1),
                "ev_tp": sum(r["tp_events"] for r in rs), "ev_fp": sum(r["fp_events"] for r in rs),
                "ev_fn": sum(r["fn_events"] for r in rs),
                "v2_event_recall_mean": round(float(np.mean(er)), 4),
                "v2_event_recall_p10_p50_p90": q(er),
                "v2_event_precision_mean": round(float(np.mean([r["event_precision"] for r in rs])), 4),
                "v2_event_f1_mean": round(float(np.mean([r["event_f1"] for r in rs])), 4),
                "v2_ev_fa_per_hour": round(sum(r["fp_events"] for r in rs) * 3600 / secs, 2),
                "v2_onset_p95_rec_p95": round(float(np.percentile(onp, 95)), 1) if onp else None,
                "v2_offset_p95_rec_p95": round(float(np.percentile(olp, 95)), 1) if olp else None,
                "v2_stuck_records": sum(1 for r in rs if r["detector_stuck_on"]),
                "rm_pre_active_rate": round(sum(r["pre_active"] for r in rs) / max(1, gev), 4),
                "rm_at_onset_rate": round(sum(r["at_onset"] for r in rs) / max(1, gev), 4),
                "rm_in_window_rate": round(sum(r["in_window"] for r in rs) / max(1, gev), 4),
                "rm_late_or_miss_rate": round(sum(r["late_or_miss"] for r in rs) / max(1, gev), 4),
                "rm_onset_credit_rate": round(sum(r["at_onset"] + r["in_window"] for r in rs)
                                              / max(1, gev), 4),
                "rm_frame_coverage": round(float(np.mean([r["frame_coverage"] for r in rs])), 4),
                "rm_event_cov_mean": round(float(np.mean([r["rm_event_cov_mean"] for r in rs
                                                          if r["rm_event_cov_mean"] is not None])), 4)
                if any(r["rm_event_cov_mean"] is not None for r in rs) else None,
                "rm_uncovered_rate": round(sum(r["uncovered_events"] for r in rs) / max(1, gev), 4),
                "rm_frag_rate": round(sum(r["fragmented_events"] for r in rs) / max(1, gev), 4),
                "rm_multi_event_span_rate": round(sum(r["multi_event_run_events"] for r in rs)
                                                 / max(1, gev), 4),
                "rm_runs_per_gt_mean": round(float(np.mean([r["runs_per_gt_event"] for r in rs
                                                            if r["runs_per_gt_event"] is not None])), 4)
                if any(r["runs_per_gt_event"] is not None for r in rs) else None,
                "rm_overhang_p90": round(float(np.percentile(
                    [r["rm_overhang_p90"] for r in rs if r["rm_overhang_p90"] is not None] or [0], 90)), 2),
                "rm_lead_p50": round(float(np.median([r["rm_lead_p50"] for r in rs
                                                     if r["rm_lead_p50"] is not None] or [0])), 2),
                "rm_lead_p95": round(float(np.percentile([r["rm_lead_p95"] for r in rs
                                                          if r["rm_lead_p95"] is not None] or [0], 95)), 2),
                "rm_stuck_records": sum(1 for r in rs if r["stuck_on"]),
                "rm_false_active_ratio_mean": round(float(np.mean([r["false_active_ratio"] for r in rs])), 4),
                "rm_bg_longest_false_p50_p90_worst": q([r["bg_longest_false_run"] for r in rs]),
                "rm_gaps_released_frac": round(sum(r["gaps_released"] for r in rs)
                                               / max(1, sum(r["gaps_ge_min"] for r in rs)), 4),
                "rm_gaps_reentered_frac": round(sum(r["gaps_reentered"] for r in rs)
                                               / max(1, sum(r["gaps_released"] for r in rs)), 4),
                "rm_reentry_fast_frac": round(sum(r["reentry_fast"] for r in rs)
                                              / max(1, sum(r["reentry_pairs"] for r in rs)), 4),
                "rm_onset_lat_p95_ms": round(float(np.percentile(
                    [r["rm_onset_lat_p95"] for r in rs if r["rm_onset_lat_p95"] is not None] or [0], 95))
                    * FRAME / 16.0, 1),
            })
    out.sort(key=lambda r: (r["cfg"], r["condition"]))
    return out


def run_stage(stage: str, jobs: int) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if stage == "explore":
        cfgs = exploratory_configs()
        data = load_all(ids=lambda rid: in_explo(rid))
        odir = OUT / "exploratory"
    else:
        man_p = OUT / "confirmation-shortlist.json"
        if not man_p.exists():
            print("no frozen shortlist manifest — run --stage explore first")
            return 2
        man = json.loads(man_p.read_text(encoding="utf-8"))
        cfgs = [(cid, (None if cd is None else CandCfg(**cd))) for cid, cd in man["configs"].items()]
        data = load_all()
        odir = OUT / "confirmation"
        if (odir / "per-recording.csv").exists():
            print("REFUSING to overwrite confirmation outputs")
            return 2
    odir.mkdir(parents=True, exist_ok=True)
    print(f"stage={stage} recordings={len(data)} configs={len(cfgs)}", flush=True)

    bad = guard_static_equivalence(data)
    if bad:
        print("GUARD FAILED: static candidate != frozen model on real energies")
        return 2
    print("guard static==frozen model: OK", flush=True)

    global _SHARED_DATA
    _SHARED_DATA = data                      # fork-inherited; tasks pass ids only
    cids = [c for c, _ in cfgs]
    cdicts = [None if cfg is None else asdict(cfg) for _, cfg in cfgs]
    tasks = [(rid, cids, cdicts) for rid in data]
    rows = []
    with ProcessPoolExecutor(max_workers=max(1, jobs)) as ex:
        for part in ex.map(_eval_file, tasks, chunksize=32):
            rows.extend(part)
            if len(rows) % 50000 < len(part):
                print(f"rows {len(rows)}", flush=True)
    fields = list(rows[0].keys())
    with open(odir / "per-recording.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(rows)
    agg = aggregate(rows)
    with open(odir / "aggregate.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(agg[0].keys()))
        w.writeheader(); w.writerows(agg)
    (odir / "configs.json").write_text(json.dumps(
        {cid: (asdict(cfg) if cfg is not None else "FROZEN PcmVadModel 1e6/250k/3/5")
         for cid, cfg in cfgs}, indent=2), encoding="utf-8")
    print(f"stage {stage} done: {len(rows)} rows -> {odir}", flush=True)

    if stage == "explore":
        A = {r["cfg"]: {x["condition"]: x for x in agg if x["cfg"] == r["cfg"]} for r in agg}
        score = {}
        for cid in cids:
            a = A[cid]
            mix = [a[c] for c in MIX8 if c in a]
            mm, nn = a.get("music-only"), a.get("noise-only")
            pre = max([r["rm_pre_active_rate"] for r in mix], default=1.0)
            stuck = (mm["v2_stuck_records"] if mm else 99) + (nn["v2_stuck_records"] if nn else 99)
            recmin = min([r["rm_in_window_rate"] + r["rm_at_onset_rate"] for r in mix], default=0)
            covmin = min([r["rm_frame_coverage"] for r in mix], default=0)
            score[cid] = {"pre_active_worst": pre, "stuck_sum": stuck,
                          "onset_credit_min": recmin, "coverage_min": covmin}
        ranked = sorted(score, key=lambda c: (score[c]["pre_active_worst"] > 0.20,
                                              score[c]["stuck_sum"],
                                              -score[c]["onset_credit_min"]))
        keep = ["A-B0frozen", "E-static", "E-M1", "E-M2static", "E-M3", "E-M4", "E-M1M3"]
        keep += [c for c in ranked[:8] if c not in keep]
        keep = keep[:12]
        manifest = {"shortlist": keep,
                    "configs": {cid: (asdict(cfg) if cfg is not None else None)
                                for cid, cfg in cfgs if cid in keep},
                    "exploratory_scores": score,
                    "split_rule": "sha256('10b7split'+id)%100 < 50 -> exploratory subset",
                    "rm_cfg": asdict(RFCFG), "v2_cfg": asdict(V2CFG),
                    "frozen_files_sha256": {
                        "pcm_vad_model": hashlib.sha256((REPO / "model/pcm_vad_model.py").read_bytes()).hexdigest(),
                        "event_metrics_v2": hashlib.sha256((REPO / "analysis/benchmark/event_metrics_v2.py").read_bytes()).hexdigest(),
                        "cand10b7_models": hashlib.sha256(Path(__file__).with_name("cand10b7_models.py").read_bytes()).hexdigest(),
                        "research_metrics_10b7": hashlib.sha256(Path(__file__).with_name("research_metrics_10b7.py").read_bytes()).hexdigest(),
                    },
                    "stage2_freeze_note": "shortlist + gates frozen here BEFORE full-dev confirmation"}
        (OUT / "confirmation-shortlist.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print("shortlist frozen:", keep, flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["explore", "confirm"], required=True)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    return run_stage(a.stage, a.jobs)


if __name__ == "__main__":
    sys.exit(main())
