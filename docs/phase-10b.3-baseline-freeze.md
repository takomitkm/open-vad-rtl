# Phase 10B.3 — Baseline Formal Freeze

Baseline: Phase 3 energy-hysteresis PCM VAD (RTL + Python golden model).
This document freezes the baseline as a READ-ONLY reference from 2026-12-25 onward.
All values below were extracted from the actual source files at git commit `5b1b7bd`
(branch `cloud/eda-bootstrap`, origin `github.com/takomitkm/open-vad-rtl`), not from prose.

## 1. Frozen objects and hashes

| Item | Path | SHA-256 | git blob @5b1b7bd |
|---|---|---|---|
| Baseline RTL | `rtl/pcm_vad.sv` | `42b723f27c8023843b71d4e156da02121b16d130855bc2aee50f7a3e2f1525a3` | `3617da59` |
| Python golden model | `model/pcm_vad_model.py` | `65085983d2df938abf17dd69545071a0a4726aafbd15299ce03b147f9986624d` | `9251b53f` |
| Directed testbench | `tb/pcm_vad_tb.sv` | (blob `84edf3d3`) | content-addressed |
| Edge testbench | `tb/pcm_vad_edge_tb.sv` | (blob `75d58685`) | content-addressed |
| Metric stack (v2) | `analysis/benchmark/event_metrics_v2.py` | `3ee959e1c45bef1e89cb8fff2f2894a96b86d27ab1818e2db3a0dacf51a55294` (blob `c69629e2`) | content-addressed |
| Benchmark driver | `analysis/benchmark/run_benchmark_v2.py` | `cd3b13eef34e9419f354abf69f79fc42da98619aecb5c67cffd746cc633bcb29` | |
| Corpus builder v2 | `analysis/datasets/prepare_corpus_v2.py` | `0edc571f1f304c1415fedda9c4a47f929627700d9fe074af7414d789fd538ab1` | |
| Test entry scripts | `scripts/run-tests.sh` `scripts/run-formal.sh` `scripts/test-parameters.py` `scripts/check-xprop.py` | `e9881baa…` `96d76315…` `6f442b6e…` `86481c64…` | |
| Advanced candidate model (comparison object, NOT baseline) | `model/candidate_vad.py` | `c365297a47c169762da6d18ab6fef7ba16d9b00445420f85bb23426c0200e6d3` | |
| Candidate feature/predict chain | `analysis/benchmark/run_candidates.py` | `2380fe44d59434ae3369bcac77a5bcac337a8f66b5432b566893831e66974585` | |
| WebRTC adapter | `analysis/benchmark/run_benchmark.py` | `6a020cf200cd321ac39c03ca83972ce387ee270477379a6009d1a0cd3e97860e` | |

Any third party can verify "same baseline" by checking these hashes; a mismatch means the
evaluation did NOT use the frozen baseline.

## 2. Frozen parameters (from `rtl/pcm_vad.sv` lines 15–20 and `model/pcm_vad_model.py` __init__)

| Parameter | Frozen value | Legal domain (Phase 4.2 contract, both RTL & model enforce) |
|---|---|---|
| FRAME_LEN | 256 samples | power of two, ≥ 2 |
| SAMPLE_W | 16 (fixed) | == 16 only |
| ONSET_THRESH | 1,000,000 energy units | 0 .. 2^31−1 |
| OFFSET_THRESH | 250,000 energy units | 0 .. ONSET_THRESH |
| ONSET_FRAMES | 3 consecutive active frames | ≥ 1 |
| OFFSET_FRAMES | 5 consecutive quiet frames | ≥ 1 |

Energy definition (model docstring + RTL identical): `E = (Σ x_i²) >> log2(FRAME_LEN)`,
unsigned, truncating; unit = 1 LSB² of signed 16-bit input.

## 3. Signal / format contract

- Sampling rate: **16 kHz** — the rate the implementation and every evaluation to date use.
  NOT declared as final product spec (product-rate decision remains with the user; 8k analysis
  lives in `docs/phase-10b.2-sampling-rate-decision.md`).
- PCM input: signed 16-bit, little-endian host representation in the model path; the RTL
  consumes one sample/cycle on `pcm_valid` cadence.
- Frame duration: 256 / 16000 = **16 ms**; frame hop = 16 ms (non-overlapping).
- PDM frontend (reference, Phase 8): `rtl/pdm_frontend.sv` CIC order 3, R=128, 2.048 MHz PDM →
  16 kHz PCM; model `model/pdm_cic_model.py` (SHA `240ff487…`).
- Endpoint (Phase 9 host reference): pre-roll 300 ms (4800 samples), post-roll 200 ms (3200
  samples) @16 kHz, `analysis/endpoint/endpoint_model.py`.

## 4. Benchmark configuration frozen with the baseline

- Detector entry: `run_benchmark_v2.pcm_default_predict` → `PcmVadModel(frame_len=256,
  onset_thresh=1_000_000, offset_thresh=250_000)` with defaults onset_frames=3 / offset_frames=5.
  (The Phase 5 dev-tuned variant in `results/frozen-params.json` 500k/125k is a separate,
  documented "baseline-tuned" detector, not the frozen baseline.)
- Metrics: `event_metrics_v2.py` frame + event stacks, `EventMatchConfig()` defaults
  (merge_gap=5, min_event=3, overlap=0.5, onset_tol=320 ms, offset_tol=500 ms,
  stuck_on ≥30 frames and ≥50% of non-speech).
- Test vectors: the cocotb suite (7 modules incl. random, boundaries one/wide, energy, frame,
  fsm, alt-params) generates stimulus from the fixed seeds embedded in `tests/*.py`; the directed
  and edge testbenches are self-contained. Real-audio vectors = prepared corpora (see §6).

## 5. Toolchain (recorded verbatim)

- Ubuntu 26.04 (WSL2); Verilator 5.032 2025-01-01 (Debian 5.032-1); Icarus Verilog 12.0 (stable);
  Yosys 0.52 (sha1 fee39a32); Z3 4.13.3 64-bit; venv Python 3.12.11 (source-built,
  `--enable-shared`), cocotb 2.0.1, numpy 2.2.6, pytest 8.4.2.

## 6. Freeze regression results (2026-12-25, log `/tmp/freeze-regression.log`, repo `log/`)

| Check | Command | Result |
|---|---|---|
| Full suite | `bash scripts/run-tests.sh` | exit 0: lint 0 warnings; iverilog TB_RESULT=PASS frames=7 errors=0; cocotb modules=7 failing=0; synth 2148 cells, yosys_warnings=0 |
| Edge tb | `iverilog -g2012 tb/pcm_vad_edge_tb.sv && vvp` | EDGE_RESULT=PASS frames=9 errors=0 |
| Parameter boundary | `tools/venv/bin/python scripts/test-parameters.py` | failing=0 (24 negative CHECKFAIL_* + 21 positive) |
| RTL↔model differential | `tools/venv/bin/python tests/run_cocotb.py` | 7/7 PASS (bit-exact) |
| Formal (bounded) | `bash scripts/run-formal.sh` | vad_formal PASSED; vad_formal_bad FAILED as required negative control; run-formal exit 0 |
| X-prop | `tools/venv/bin/python scripts/check-xprop.py` | XPROP_RESULT=PASS checks=3 errors=0 |
| Model bit-exact (adv reference, context) | scalar vs vectorized candidate | 2027/2027 frames identical (10B.2) |

## 7. Freeze constraints (binding from this phase on)

1. Baseline RTL/model/params are READ-ONLY for evaluation purposes; never modified to improve
   test results.
2. Any algorithm improvement must be an independent candidate with hashes of its own, evaluated
   against the frozen baseline using byte-identical audio, labels, and protocol.
3. Historical results are never rewritten to reflect a "new baseline"; if the baseline were ever
   formally superseded, that is a NEW freeze document + new commit, not an edit of this one.
4. Functional bugs found in the baseline are filed as known-issues against the frozen object,
   not silently fixed here. (None found this phase.)

## 8. Bug register against the frozen object

- None functional in RTL/model this phase. Known METHODOLOGY issues (EVAL-1..4) were evaluation
  bugs and were fixed in 10B.2 outside the baseline objects; see `docs/known-issues.md`.
