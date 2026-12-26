# results-10b.10-rtl-verification

Phase 10B.10 acceptance artifacts (DEV scope only; heldout-v2 untouched).

## per-recording-recheck.csv

Per-recording metric rows recomputed from the **bit-exact R2 model stream** through the frozen
`event_metrics_v2` + `research_metrics_10b7` pipeline, cross-checked per frame against the 10B.8
research model (`Vad8@M3H16RC8`). Provenance chain to the RTL: `tests/test_r2_core.py` and
`tests/test_r2_top.py` show RTL == R2Vad frame-exact; this file shows R2Vad-stream aggregates ==
the claimed 10B.8 confirmation numbers.

Deterministic regeneration (repo root, WSL):

    export LD_LIBRARY_PATH=/home/takomi/workspace/_openvad_mig/python312/lib
    tools/venv/bin/python analysis/benchmark/recheck_r2_metrics.py \
        --dump-csv analysis/benchmark/results-10b.10-rtl-verification/per-recording-recheck.csv

Last run: 2026-12-26 — `X2-full recheck: 919 recordings, 0 mismatches`;
`compared 66 values, failing=0` against `../results-10b.8-mechanism-research/confirmation/aggregate.csv`
(clean fa_h 0.0 / cov 0.9637 / frag 0.0032; music-only stuck 33, fa_h 243.53; noise-only stuck 49).
