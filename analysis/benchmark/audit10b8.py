#!/usr/bin/env python3
"""Phase 10B.8 s1 - audit of Phase 10B.7 raw outputs (recompute, denominators, splits)."""
import csv, hashlib, json
from collections import defaultdict
from pathlib import Path

R = Path("/home/takomi/workspace/open-vad-rtl/analysis/benchmark/results-10b.7-mechanism-research")

def sh(t): return int(hashlib.sha256(t.encode()).hexdigest(), 16)

def main():
    out = {}
    sl = json.loads((R/"confirmation-shortlist.json").read_text(encoding="utf-8"))
    out["shortlist"] = {"ids": sl["shortlist"], "n": len(sl["shortlist"])}
    out["rm_cfg"] = sl["rm_cfg"]; out["v2_cfg"] = sl["v2_cfg"]
    out["frozen_shas"] = sl["frozen_files_sha256"]

    def cfgsha(cd):
        return hashlib.sha256(json.dumps(cd, sort_keys=True).encode()).hexdigest()
    cs = {}
    for st in ("exploratory", "confirmation"):
        cs[st] = json.loads((R/st/"configs.json").read_text(encoding="utf-8"))
    out["cfgs_exploratory_n"] = len(cs["exploratory"])
    out["cfgs_confirmation_n"] = len(cs["confirmation"])
    out["shortlist_shas"] = {cid: (cfgsha(cs["exploratory"][cid]) if cid in cs["exploratory"]
                                   and cs["exploratory"][cid] is not None else None)
                             for cid in sl["shortlist"]}

    for st in ("exploratory", "confirmation"):
        rows = list(csv.DictReader(open(R/st/"per-recording.csv", encoding="utf-8")))
        recs = {}
        for r in rows:
            recs[r["recording"]] = r["condition"]
        viol = sum(1 for rid in recs if (st == "exploratory") != (sh("10b7split"+rid) % 100 < 50))
        bycond = defaultdict(int)
        for rid, c in recs.items():
            bycond[c] += 1
        cfgn = defaultdict(int)
        for r in rows: cfgn[r["cfg"]] += 1
        out[st] = {"recordings": len(recs), "rows": len(rows), "split_violations": viol,
                   "cond_counts": dict(sorted(bycond.items())),
                   "cfg_row_counts_uniform": len(set(cfgn.values())) == 1,
                   "distinct_cfgs": len(cfgn)}
        agg = {}
        bycfg = defaultdict(list)
        for r in rows: bycfg[r["cfg"]].append(r)
        for cid, rs in bycfg.items():
            byc = defaultdict(list)
            for r in rs: byc[r["condition"]].append(r)
            d = {}
            for cond, lst in byc.items():
                secs = sum(float(r["seconds_eval"]) for r in lst)
                d[cond] = {
                    "n": len(lst),
                    "stuck": sum(1 for r in lst if r["detector_stuck_on"] == "True"),
                    "fa_pooled": round(sum(int(r["fp_events"]) for r in lst)*3600/secs, 2) if secs else None,
                    "cov_mean": round(sum(float(r["frame_coverage"]) for r in lst)/len(lst), 4),
                }
            agg[cid] = d
        A = {}
        for r in csv.DictReader(open(R/st/"aggregate.csv", encoding="utf-8")):
            A[(r["cfg"], r["condition"])] = r
        mism = 0
        for cid, conds in agg.items():
            for cond, v in conds.items():
                a = A.get((cid, cond))
                if not a: mism += 1; continue
                if int(a["v2_stuck_records"]) != v["stuck"] or \
                   abs(float(a["v2_ev_fa_per_hour"]) - (v["fa_pooled"] or -1)) > 0.05 or \
                   abs(float(a["rm_frame_coverage"]) - v["cov_mean"]) > 0.001:
                    mism += 1
        out[st]["aggregate_mismatches"] = mism
        out[st]["recomputed_focus"] = {cid: agg.get(cid, {}).get("music-only") for cid in
                                       ("A-B0frozen","E-M1","E-M1H16","E-M1M3","E-M3","E-M4")
                                       if cid in agg}

    rows = list(csv.DictReader(open(R/"confirmation/per-recording.csv", encoding="utf-8")))
    byk = defaultdict(dict)
    for r in rows:
        byk[r["recording"]].setdefault(r["cfg"], r)
    diffs = 0; total = 0
    for rid, cfs in byk.items():
        if "E-static" in cfs and "A-B0frozen" in cfs:
            for k in cfs["E-static"]:
                if k == "cfg": continue
                total += 1
                if cfs["E-static"][k] != cfs["A-B0frozen"][k]:
                    diffs += 1
    out["static_vs_frozen"] = {"field_comparisons": total, "diffs": diffs}

    print(json.dumps(out, indent=2))

main()
