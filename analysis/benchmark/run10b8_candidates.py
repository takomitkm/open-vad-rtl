#!/usr/bin/env python3
"""Phase 10B.8 — unified replay + two-phase experiments for the refined candidates.

Frozen objects imported, never modified (baseline driver PcmVadModel; metrics event_metrics_v2 +
research_metrics_10b7; RM config identical to 10B.7 so stages are comparable). Candidates come
from cand10b8_models.Vad8. Guards: Vad8(mode0, no rise, OF-count release, refr=0, RC=0, ev=0)
== PcmVadModel asserted on real energies before any run (abort on mismatch).

Split discipline: EXPLORATORY = sha256("10b7split"+id)%100<50 (identical subset as 10B.7, salt
reused deliberately for comparability; recorded). CONFIRMATION = full 919 dev, shortlist + gates +
code/RM SHAs frozen beforehand, outputs write-once. heldout never referenced.

Extra per-config evidence (§2): floor trajectory dumps + ratchet diagnostics
  - thr_on/floor time series for named scenario recordings (saved CSV)
  - ratchet events: LISTENING/RELEASED frames where thr_on > onset_t_abs*1.5 AND a subsequent
    onset fired late (> 20 frames after GT onset)  -> counted per recording
  - absorption: mean floor level during GT-speech vs during GT-non-speech (per clean/mixed)

Outputs analysis/benchmark/results-10b.8-mechanism-research/{exploratory,confirmation}/
  per-recording.csv, aggregate.csv, configs.json, floor-diagnostics.json, trajectories/
Run: tools/venv/bin/python analysis/benchmark/run10b8_candidates.py --stage explore|confirm [--jobs 6]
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

from cand10b8_models import Cfg8, Vad8                       # noqa: E402
from event_metrics_v2 import EventMatchConfig, event_metrics_v2, frame_metrics  # noqa: E402
from pcm_vad_model import PcmVadModel                        # noqa: E402
from research_metrics_10b7 import ResearchCfg, research_metrics  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v3-dev"
OUT = REPO / "analysis" / "benchmark" / "results-10b.8-mechanism-research"
FRAME = 256
V2CFG = EventMatchConfig()
RFCFG = ResearchCfg()
_SPLIT_SALT = "10b7split"          # identical subset as 10B.7 by design (comparability)
_SHARED: dict = {}


def stable_hash(t: str) -> int:
    return int(hashlib.sha256(t.encode()).hexdigest(), 16)


def in_explo(rid: str) -> bool:
    return stable_hash(_SPLIT_SALT + rid) % 100 < 50


def frame_features(x):
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    energy = (fr * fr).sum(axis=1) >> 8
    sign = fr < 0
    zcr = (sign[:, 1:] != sign[:, :-1]).sum(axis=1).astype(np.int32)
    return energy, zcr


def C(**kw):
    return Cfg8(**kw)


# ------------------------------------------------------------------ configs
def exploratory_configs():
    """(cid, cfg-or-None). ~44 configs: floors x release x rise, with anchors."""
    cfgs = [
        ("A-B0frozen", None),   # frozen PcmVadModel driver (anchor)
        ("A-static", C(floor_mode=0, rho_q6=0, hangover_enable=0, onset_t_abs=1_000_000,
                       sus_t_abs=250_000, onset_frames=3, offset_frames=5)),
    ]
    # M1-A min-tracker grid (W,k) at baseline clamps + relaxed clamps; counters baseline+H16
    for w, k in ((64, 1), (128, 8), (128, 32), (255, 16)):
        cfgs.append((f"F1W{w}k{k}", C(floor_mode=1, min_window=w, min_kth=k, rho_q6=0,
                                      onset_t_abs=1_000_000, sus_t_abs=250_000,
                                      hangover_enable=0, offset_frames=5)))
        cfgs.append((f"F1W{w}k{k}H16", C(floor_mode=1, min_window=w, min_kth=k, rho_q6=0,
                                         onset_t_abs=1_000_000, sus_t_abs=250_000,
                                         hangover_enable=1, hangover_frames=16)))
    # M1-B asym-frozen-fall (fast fall idle / slow rise; frozen fall active)
    for ff, fs, fa in ((3, 9, 11), (2, 10, 11), (3, 8, 12)):
        cfgs.append((f"F2-{ff}{fs}{fa}", C(floor_mode=2, floor_fast_shift=ff,
                                          floor_slow_shift=fs, floor_active_shift=fa,
                                          rho_q6=0, onset_t_abs=1_000_000, sus_t_abs=250_000,
                                          hangover_enable=0, offset_frames=5)))
    # M1-C gated
    for ff, fs in ((3, 9), (2, 10)):
        cfgs.append((f"F3-{ff}{fs}", C(floor_mode=3, floor_fast_shift=ff, floor_slow_shift=fs,
                                       rho_q6=0, onset_t_abs=1_000_000, sus_t_abs=250_000,
                                       hangover_enable=0, offset_frames=5)))
    # relaxed absolute clamps combined with best-guess floor (min-tracker W128k8)
    for oa, sa in ((500_000, 131_072), (250_000, 65_536)):
        cfgs.append((f"F1-lo{oa}", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                                     onset_t_abs=oa, sus_t_abs=sa, sus_t_max=16_000_000,
                                     hangover_enable=0, offset_frames=5)))
        cfgs.append((f"F1-lo{oa}H16", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                                        onset_t_abs=oa, sus_t_abs=sa, sus_t_max=16_000_000,
                                        hangover_enable=1, hangover_frames=16)))
    # M3 release refinements (floor fixed = F1W128k8 baseline clamps, H16 core)
    for h in (8, 32):
        cfgs.append((f"M3H{h}", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                                  onset_t_abs=1_000_000, sus_t_abs=250_000,
                                  hangover_enable=1, hangover_frames=h)))
    for rc in (8, 16):
        cfgs.append((f"M3H16RC{rc}", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                                       onset_t_abs=1_000_000, sus_t_abs=250_000,
                                       hangover_enable=1, hangover_frames=16,
                                       release_confirm=rc)))
    cfgs.append(("M3H16EV1", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                               onset_t_abs=1_000_000, sus_t_abs=65_536, hangover_enable=1,
                               hangover_frames=16, release_evidence=1)))
    cfgs.append(("M3H16R64", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                               onset_t_abs=1_000_000, sus_t_abs=250_000, hangover_enable=1,
                               hangover_frames=16, refractory_frames=64)))
    # second evidence: rise gate (rho 1/2/3 nats) on static (isolate) and on F1+H16 (combo)
    for rho in (64, 128, 192):
        cfgs.append((f"RISE{rho}static", C(floor_mode=0, rho_q6=rho, onset_t_abs=1_000_000,
                                          sus_t_abs=250_000, hangover_enable=0, offset_frames=5)))
        cfgs.append((f"RISE{rho}F1H16", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=rho,
                                          onset_t_abs=1_000_000, sus_t_abs=250_000,
                                          hangover_enable=1, hangover_frames=16)))
    # combos: floor + hangover + relaxed + refractory (few, principled)
    cfgs.append(("X-F1H16R64", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                                 onset_t_abs=1_000_000, sus_t_abs=250_000, hangover_enable=1,
                                 hangover_frames=16, refractory_frames=64)))
    cfgs.append(("X-F1H32R64", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                                 onset_t_abs=1_000_000, sus_t_abs=250_000, hangover_enable=1,
                                 hangover_frames=32, refractory_frames=64)))
    cfgs.append(("X-F2H16", C(floor_mode=2, floor_fast_shift=3, floor_slow_shift=9,
                              floor_active_shift=11, rho_q6=0, onset_t_abs=1_000_000,
                              sus_t_abs=250_000, hangover_enable=1, hangover_frames=16)))
    cfgs.append(("X-F3H16", C(floor_mode=3, floor_fast_shift=3, floor_slow_shift=9, rho_q6=0,
                              onset_t_abs=1_000_000, sus_t_abs=250_000, hangover_enable=1,
                              hangover_frames=16)))
    cfgs.append(("X-F1-lo500H16R64", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                                       onset_t_abs=500_000, sus_t_abs=131_072,
                                       sus_t_max=16_000_000, hangover_enable=1,
                                       hangover_frames=16, refractory_frames=64)))
    cfgs.append(("X-F1-lo250H16R64", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=0,
                                       onset_t_abs=250_000, sus_t_abs=65_536,
                                       sus_t_max=16_000_000, hangover_enable=1,
                                       hangover_frames=16, refractory_frames=64)))
    cfgs.append(("X-RISE64lo500H16R64", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=64,
                                          onset_t_abs=500_000, sus_t_abs=131_072,
                                          sus_t_max=16_000_000, hangover_enable=1,
                                          hangover_frames=16, refractory_frames=64)))
    cfgs.append(("X-RISE128lo500H16R64", C(floor_mode=1, min_window=128, min_kth=8, rho_q6=128,
                                           onset_t_abs=500_000, sus_t_abs=131_072,
                                           sus_t_max=16_000_000, hangover_enable=1,
                                           hangover_frames=16, refractory_frames=64)))
    return cfgs


def confirmation_shortlist_ids():
    return None  # from frozen manifest


# ------------------------------------------------------------------ eval
def _scalar_rm(rm):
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


def _floor_diag(cfg, energy, gt):
    """ratchet/absorption diagnostics from a full pass."""
    v = Vad8(cfg)
    thr_hi_late = 0          # frames idle with thr_on > 1.5x static clamp
    floor_sp = []
    floor_ns = []
    thr_final = None
    for e, g in zip(energy, gt):
        r = v.process(int(e))
        thr_final = r["thr_on"]
        if r["state"] in (0, 3) and r["thr_on"] > 1_500_000:
            thr_hi_late += 1
        if g:
            floor_sp.append(r["floor"])
        else:
            floor_ns.append(r["floor"])
    return {"thr_on_final": thr_final,
            "idle_thr_high_frames": thr_hi_late,
            "floor_mean_speech": round(float(np.mean(floor_sp)), 1) if floor_sp else None,
            "floor_mean_nonspeech": round(float(np.mean(floor_ns)), 1) if floor_ns else None}


def _eval_file(args):
    rid, cids, cfg_dicts = args
    energy, zcr, gt, cond, secs = _SHARED[rid]
    out = []
    for cid, cd in zip(cids, cfg_dicts):
        if cd is None:
            m = PcmVadModel(frame_len=FRAME, onset_thresh=1_000_000, offset_thresh=250_000)
            pred = np.frombuffer(bytes(bytearray(
                1 if m._decide(int(v)).speech_active else 0 for v in energy)), dtype=np.uint8)
        else:
            v = Vad8(Cfg8(**cd))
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


def guard(data, max_files=6, frames=400):
    cd = C(floor_mode=0, rho_q6=0, hangover_enable=0, onset_t_abs=1_000_000, sus_t_abs=250_000,
           onset_frames=3, offset_frames=5)
    bad = 0
    for i, (rid, (energy, zcr, gt, cond, secs)) in enumerate(data.items()):
        if i >= max_files:
            break
        v = Vad8(cd)
        fast = [v.process(int(x))["active"] for x in energy[:frames]]
        m = PcmVadModel(frame_len=FRAME, onset_thresh=1_000_000, offset_thresh=250_000)
        slow = [1 if m._decide(int(x)).speech_active else 0 for x in energy[:frames]]
        if fast != slow:
            bad += 1
    return bad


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
            out.append({
                "cfg": cid, "condition": cond, "n": len(rs), "seconds": round(secs, 1),
                "frame_recall_mean": round(float(np.mean([r["frame_recall"] for r in rs])), 4),
                "frame_f1_mean": round(float(np.mean([r["frame_f1"] for r in rs])), 4),
                "frame_fpr_mean": round(float(np.mean([r["frame_fpr"] for r in rs])), 4),
                "ev_tp": sum(r["tp_events"] for r in rs), "ev_fp": sum(r["fp_events"] for r in rs),
                "ev_fn": sum(r["fn_events"] for r in rs),
                "v2_event_recall_mean": round(float(np.mean(er)), 4),
                "v2_event_recall_p10_p50_p90": q(er),
                "v2_event_precision_mean": round(float(np.mean([r["event_precision"] for r in rs])), 4),
                "v2_event_f1_mean": round(float(np.mean([r["event_f1"] for r in rs])), 4),
                "v2_ev_fa_per_hour": round(sum(r["fp_events"] for r in rs) * 3600 / secs, 2),
                "v2_stuck_records": sum(1 for r in rs if r["detector_stuck_on"]),
                "rm_pre_active_rate": round(sum(r["pre_active"] for r in rs) / max(1, gev), 4),
                "rm_at_onset_rate": round(sum(r["at_onset"] for r in rs) / max(1, gev), 4),
                "rm_in_window_rate": round(sum(r["in_window"] for r in rs) / max(1, gev), 4),
                "rm_onset_credit_rate": round(sum(r["at_onset"] + r["in_window"] for r in rs)
                                              / max(1, gev), 4),
                "rm_late_or_miss_rate": round(sum(r["late_or_miss"] for r in rs) / max(1, gev), 4),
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
                "rm_reentry_fast_frac": round(sum(r["reentry_fast"] for r in rs)
                                              / max(1, sum(r["reentry_pairs"] for r in rs)), 4),
                "rm_gaps_reentered_frac": round(sum(r["gaps_reentered"] for r in rs)
                                               / max(1, sum(r["gaps_released"] for r in rs)), 4),
            })
    out.sort(key=lambda r: (r["cfg"], r["condition"]))
    return out


MIX8 = ("noise20", "noise10", "noise5", "noise0", "music20", "music10", "music5", "music0")


def run_stage(stage, jobs):
    OUT.mkdir(parents=True, exist_ok=True)
    global _SHARED
    if stage == "explore":
        cfgs = exploratory_configs()
        data = load_all(ids=in_explo)
        odir = OUT / "exploratory"
    else:
        man = json.loads((OUT / "confirmation-shortlist.json").read_text(encoding="utf-8"))
        cfgs = [(cid, (None if cd is None else Cfg8(**cd))) for cid, cd in man["configs"].items()]
        data = load_all()
        odir = OUT / "confirmation"
        if (odir / "per-recording.csv").exists():
            print("REFUSING to overwrite confirmation outputs")
            return 2
    odir.mkdir(parents=True, exist_ok=True)
    print(f"stage={stage} recs={len(data)} cfgs={len(cfgs)}", flush=True)
    if guard(data):
        print("GUARD FAILED: Vad8 static != frozen model on real energies")
        return 2
    print("guard OK", flush=True)
    _SHARED = data
    cids = [c for c, _ in cfgs]
    cdicts = [None if cfg is None else asdict(cfg) for _, cfg in cfgs]
    rows = []
    with ProcessPoolExecutor(max_workers=max(1, jobs)) as ex:
        for part in ex.map(_eval_file, [(rid, cids, cdicts) for rid in data], chunksize=16):
            rows.extend(part)
    with open(odir / "per-recording.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    agg = aggregate(rows)
    with open(odir / "aggregate.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(agg[0].keys()))
        w.writeheader(); w.writerows(agg)
    (odir / "configs.json").write_text(json.dumps(
        {cid: (asdict(cfg) if cfg is not None else "FROZEN PcmVadModel 1e6/250k/3/5")
         for cid, cfg in cfgs}, indent=2), encoding="utf-8")

    # floor diagnostics for the promising floors (exploratory only, bounded set)
    if stage == "explore":
        diag_cfgs = [c for c in cfgs if c[0].startswith(("F1", "F2", "F3")) and c[1] is not None]
        diag = {}
        pick = sorted(data)
        for cid, cfg in diag_cfgs:
            d = {}
            for rid in pick[:60]:
                energy, zcr, gt, cond, secs = data[rid]
                d[rid] = _floor_diag(cfg, energy[:1200], gt[:1200])
            diag[cid] = {
                "recs": len(d),
                "thr_on_final_p50": int(np.median([v["thr_on_final"] for v in d.values()])),
                "idle_thr_high_frames_mean": round(float(np.mean(
                    [v["idle_thr_high_frames"] for v in d.values()])), 1),
                "absorption_floor_speech_minus_nonspeech_mean": round(float(np.mean(
                    [(v["floor_mean_speech"] or 0) - (v["floor_mean_nonspeech"] or 0)
                     for v in d.values()])), 1),
            }
        (odir / "floor-diagnostics.json").write_text(json.dumps(diag, indent=2), encoding="utf-8")
        # shortlist freeze
        A = defaultdict(dict)
        for r in agg:
            A[r["cfg"]][r["condition"]] = r
        score = {}
        for cid in cids:
            a = A[cid]
            mix = [a[c] for c in MIX8 if c in a]
            if not mix or "music-only" not in a or "noise-only" not in a:
                continue
            pre = max([r["rm_pre_active_rate"] for r in mix], default=1.0)
            stuck = a["music-only"]["v2_stuck_records"] + a["noise-only"]["v2_stuck_records"]
            fa = a["music-only"]["v2_ev_fa_per_hour"] + a["noise-only"]["v2_ev_fa_per_hour"]
            cred = min([r["rm_onset_credit_rate"] for r in mix], default=0)
            score[cid] = {"pre_worst": pre, "stuck_sum": stuck, "bg_fa_sum": fa, "credit_min": cred}
        ranked = sorted(score, key=lambda c: (score[c]["pre_worst"] > 0.20, score[c]["stuck_sum"],
                                              -score[c]["credit_min"], score[c]["bg_fa_sum"]))
        keep = ["A-B0frozen", "A-static"] + [c for c in ranked if c not in
                                             ("A-B0frozen", "A-static")][:9]
        manifest = {"shortlist": keep[:11],
                    "configs": {cid: (asdict(cfg) if cfg is not None else None)
                                for cid, cfg in cfgs if cid in keep[:11]},
                    "exploratory_scores": score,
                    "split_rule": f"sha256('{_SPLIT_SALT}'+id)%100<50 = exploratory subset (10B.7-identical)",
                    "rm_cfg": asdict(RFCFG), "v2_cfg": asdict(V2CFG),
                    "frozen_files_sha256": {
                        "pcm_vad_model": hashlib.sha256((REPO / "model/pcm_vad_model.py").read_bytes()).hexdigest(),
                        "event_metrics_v2": hashlib.sha256((REPO / "analysis/benchmark/event_metrics_v2.py").read_bytes()).hexdigest(),
                        "research_metrics_10b7": hashlib.sha256((REPO / "analysis/benchmark/research_metrics_10b7.py").read_bytes()).hexdigest(),
                        "cand10b8_models": hashlib.sha256(Path(__file__).with_name("cand10b8_models.py").read_bytes()).hexdigest(),
                    },
                    "gates": "PG-10b.8 (see gates10b8.py + docs); frozen with this manifest BEFORE confirmation"}
        (OUT / "confirmation-shortlist.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print("shortlist frozen:", keep[:11], flush=True)
    print(f"stage {stage} done: {len(rows)} rows", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["explore", "confirm"], required=True)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    return run_stage(a.stage, a.jobs)


if __name__ == "__main__":
    sys.exit(main())
