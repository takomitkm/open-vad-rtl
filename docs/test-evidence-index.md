# Test Evidence Index

## Phase 4.1 (migration)

| Evidence | Path | Exit |
|---|---|---|
| Archive SHA-256 | log/local-archive-sha256.txt | — |
| Git baseline snapshot | log/local-git-state-baseline.txt | — |
| Tool validation | log/local-check-tools.out | 0 |
| Tool versions | log/local-versions.txt | 0 |
| Regression run 1 / 2 | log/local-run-tests-1.out, log/local-run-tests-2.out | 0 / 0 |
| Formal (positive PASSED, negative FAILED) | log/local-run-formal.out | 0 |
| Edge TB | log/local-review-edge-iverilog.log | 0 |
| Model self-check | log/local-model-selfcheck.log | 0 |

## Phase 4.2 (parameter hardening)

| Evidence | Path | Exit |
|---|---|---|
| Tool validation | log/phase-4.2/check-tools.out | 0 |
| Regression 1 / 2 | log/phase-4.2/run-tests-1.out, run-tests-2.out | 0 / 0 |
| Formal | log/phase-4.2/run-formal.out | 0 |
| Parameter suite (8 invalid × 3 tools + 7 legal × 3 tools + 14 model) | log/phase-4.2/test-parameters.out, log/parameter-tests/ | 0 |
| X-propagation checks | log/phase-4.2/xprop-check.log | 0 |
| Edge TB | log/phase-4.2/edge-tb.log | 0 |
| Model self-check | log/phase-4.2/model-selfcheck.log | 0 |
| Default RTL equivalence vs 4.1 baseline | log/phase-4.2/equiv-default.log | 0 (EQUIV_RESULT=PASS cycles=20000) |
| Contract | log/phase-4.2/design-contract.md | — |

## Phase 5 (evaluation; partial — MUSAN conditions pending)

| Evidence | Path | Exit |
|---|---|---|
| Corpus manifest (LibriSpeech clean subset) | staging: ~/workspace/_openvad_mig/datasets/prepared/manifest.jsonl (+.sha256) | — |
| Baseline benchmark (clean conditions) | analysis/benchmark/results/per-recording.csv, summary.csv, summary.json | 0 |
| Dev-only tuning | analysis/benchmark/results/frozen-params.json | 0 |
| Dependency versions + licenses | analysis/benchmark/results/versions.txt | — |

## How to reproduce

```bash
export LD_LIBRARY_PATH=~/workspace/_openvad_mig/python312/lib
cd ~/workspace/open-vad-rtl
bash scripts/check-tools.sh
bash scripts/run-tests.sh
bash scripts/run-formal.sh
python3 scripts/test-parameters.py
python3 scripts/check-xprop.py
tools/venv/bin/python analysis/datasets/prepare_corpus.py
tools/venv/bin/python analysis/benchmark/tune_dev.py
tools/venv/bin/python analysis/benchmark/run_benchmark.py
```

## Phase 6–9 evidence (completed 2026-12-23)

| Evidence | Path | Result |
|---|---|---|
| Candidate tuning/eval | `analysis/benchmark/results/candidate-summary.csv`, `candidate-per-recording.csv`, `candidate-frozen-params.json`, `candidate-run.log` | exit 0 |
| Ablation | `analysis/benchmark/research/ablation-dev.txt` | — |
| Advanced RTL regression | `log/phase-7-run-adv-tests.out`, `log/adv-lint.log`, `log/adv-synth.log`, `log/adv-cocotb.log` | exit 0 (4/4 cocotb) |
| Advanced formal | `log/phase-7-adv/formal-smtbmc.log` | PASSED depth 24 |
| Post-synth smoke | `log/phase-7-adv/post-synth-run.log` | POSTSYN_RESULT=PASS |
| PDM frontend regression | `log/phase-8-run-pdm-tests.out`, `log/pdm-lint.log`, `log/pdm-synth.log`, `log/pdm-cocotb.log` | exit 0 (2/2 cocotb) |
| PDM frequency response | `analysis/pdm/response.txt` | — |
| Endpoint/host tests | `analysis/endpoint/test-endpoint.log` | endpoint_tests failing=0 |
| Phase 10 audit/blocker | `docs/phase-10-asic-flow.md`, `docs/blocker-report.md` | BLOCKED |

## Phase 10B evidence (2026-12-23)

| Evidence | Path | Result |
|---|---|---|
| Phase 10A artifact checksums | `analysis/asic/phase-10a-artifacts-manifest.json` | preserved |
| All PPA/timing runs | `analysis/asic/ppa-runs.csv`, `ppa-runs.json` | 11 runs (10 scenarios + 10A baseline) |
| PPA comparison report | `docs/phase-10b-ppa-comparison.md` | complete |
| Timing analysis | `docs/phase-10b-timing-analysis.md` | complete |
| Clock architecture / PDM audit | `docs/phase-10b-clock-architecture.md` | complete |
| Full-MUSAN addendum | `docs/phase-10b-dataset-addendum.md`, `analysis/benchmark/results-full/` | complete |
| MUSAN verification | gzip -t OK; 2050 entries; 0 unsafe paths/links; noise 930 wav / 687 MB | complete |
| Scenario logs | `log/phase-10b/*.log`, `scenario-exits*.txt` | 10/10 runs done |
