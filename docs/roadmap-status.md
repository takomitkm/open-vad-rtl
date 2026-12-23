# Roadmap Status

## Current phase: Phase 10B — COMPLETE (PPA comparison, timing analysis, clock architecture, full-MUSAN addendum); stopped per Phase 10B stop condition

- Phase 4.2 Parameter Safety and Verification Hardening: **COMPLETE, acceptance passed**
  (docs/phase-4.2-parameter-hardening.md; F1–F3 fixed with tool-portable checks; Python↔RTL
  domain aligned; full regression + formal + 24 negative / 21 positive parameter checks green).
- Phase 5 result: docs/dataset-audit.md, docs/evaluation-protocol.md, docs/baseline-evaluation.md
  complete; 600-recording manifest (80 LibriSpeech utterances, 200 MUSAN music files, 320 mixed
  conditions; dev=326/test=274); 5 detectors evaluated; frozen dev-only parameters in
  analysis/benchmark/results/frozen-params.json. MUSAN noise subset remains pending because the
  10.3 GiB archive is ordered music→speech→noise and the download was still in progress; this is
  documented as a limitation, not a blocker.
- Phase 5 state:
  - Dataset audit: docs/dataset-audit.md complete. LibriSpeech dev-clean downloaded,
    MD5-verified (42e2234ba48799c1f50f24a7926300a1), extracted (2703 FLAC, 16 kHz mono).
  - MUSAN: download in progress (10.3 GiB single archive, ~808 MiB done at time of writing).
  - Corpus preparation: analysis/datasets/prepare_corpus.py covers LibriSpeech positives,
    MUSAN negatives, and mixed SNR conditions (waits for MUSAN extraction).
  - Benchmark: analysis/benchmark/run_benchmark.py runs pcm-default / webrtc-agg2 /
    webrtc-agg3 / energy-only with per-recording + per-condition metrics including onset/
    offset latency and clipped speech. Clean-condition baseline already evaluated.
  - Dev-only threshold tuning: analysis/benchmark/tune_dev.py ready (frozen params JSON).
- Pipeline validated end-to-end with a synthetic MUSAN stand-in (8 negative files → 640 mixed
  conditions → full benchmark run); the synthetic data and prepared corpus were then removed.
  The real run rebuilds everything from the downloaded MUSAN archive.
- Next actions once MUSAN is downloaded: verify size/extract → rerun prepare_corpus (mixed conditions)
  → tune on dev split → freeze → run test-split evaluation → write docs/baseline-evaluation.md.

## Completed phases (summary)

- Phase 4.1: local WSL2 migration, baseline reproduction — PASS with documented deviations
  (docs/local-wsl2-validation.md, docs/local-migration-review.md, docs/local-toolchain.md,
  docs/local-restoration-inventory.md).
- Phase 4.2: parameter hardening — PASS (docs/phase-4.2-parameter-hardening.md).

## Environment facts (local WSL2)

- Ubuntu 26.04 LTS, Python 3.12.11 (source-built, shared libpython), cocotb 2.0.1, pytest 8.4.2,
  Verilator 5.032, Icarus 12.0, Yosys 0.52, Z3 4.13.3.
- Regression entry points: scripts/run-tests.sh, scripts/run-formal.sh, scripts/test-parameters.py,
  scripts/check-xprop.py.
- Yosys 0.52 formal note: run-formal.sh includes async2sync; chformal -lower before write_smt2
  (documented compatibility step).

## Phase 6 result (completed 2026-12-23)

- Feature analysis, candidate prototyping and ablation in `analysis/benchmark/research/`
  (explore-dev.txt, ablation-dev.txt).
- Selected candidate: smoothed-ZCR (EMA shift 6, zcr_max=122) + energy-modulation gate
  (mod_shift=3) + Phase 3 hysteresis FSM; fixed-point bit-exact model in `model/candidate_vad.py`
  (2,027 frames verified bit-exact against vectorized predictor).
- Held-out TEST: clean F1 0.9912 vs baseline 0.9965; music-only FPR 0.0784 vs 0.9911
  (FA/h 17,637 vs 222,986); mixed 20/10/5/0 dB F1 0.9912/0.9881/0.9773/0.8705.
- Docs: `docs/algorithm-research.md`, `docs/algorithm-decision.md`.
- No RTL was modified in Phase 6; Phase 3 baseline RTL remains the reference.

## Phase 7 result (completed 2026-12-23)

- Advanced RTL in `rtl/pcm_vad_adv.sv` (energy, zcr, gate/EMA, fsm modules + top); baseline
  `rtl/pcm_vad.sv` unchanged.
- Verification: Verilator lint 0 warnings; Icarus compile 0; Yosys synthesis 3705 cells /
  161 FFs / 0 memories / 0 warnings; cocotb differential 4/4 tests pass (random, silence/reset,
  directed patterns, 4-recording real-audio subset) bit-exact vs `model/candidate_vad.py`;
  bounded formal `formal/vad_adv_formal.sv` depth 24 PASSED; post-synthesis smoke sim PASS.
- Report: `docs/phase-7-advanced-rtl.md`.

## Phase 8 result (completed 2026-12-23)

- `rtl/pdm_frontend.sv` CIC decimator (order 3, R=128 default, 23-bit signed accumulator,
  shift 6, saturating 16-bit PCM), external pdm_clk input, rising-edge sampling, pcm_valid
  cadence; `model/pdm_cic_model.py` bit-exact reference.
- Verification: Verilator lint 0; Icarus compile 0; Yosys 1344 cells / 0 memories (6 benign
  memory-to-register warnings); cocotb 2/2 tests pass bit-exact; frequency response measured
  (0 dB DC, −1.97 dB @3.4 kHz, −2.74 dB @4 kHz, −11.77 dB @8 kHz, null @16 kHz).
- Report: `docs/phase-8-pdm-frontend.md`.

## Phase 9 result (completed 2026-12-23)

- Option A (host-side ring buffer) selected; Option B (on-chip/external segment buffer)
  deferred with memory trade-off documented.
- Endpoint semantics defined (pre-roll 300 ms, post-roll 200 ms, event boundary index,
  wrap/overrun/underrun/simultaneous read-write, exact sample reconstruction).
- Host reference `analysis/endpoint/endpoint_model.py`; tests `analysis/endpoint/test_endpoint.py`
  10/10 checks pass (basic timing, wrap, overflow, zero post-roll, real-audio segment exact).
- Report: `docs/phase-9-endpoint-host.md`.

## Phase 10 status (2026-12-23): BLOCKED

- No OpenROAD/OpenSTA/KLayout/Magic/Netgen/LibreLane installed; no open PDK present; apt lacks
  openroad and offers only a 2019 OpenSTA snapshot. Audit and blocker report:
  `docs/phase-10-asic-flow.md`, `docs/blocker-report.md`.
- No technology-mapped synthesis, physical implementation, timing, DRC/LVS, or tapeout claims
  were made. User decision needed to authorize a pinned flow + PDK download or provide an
  environment.
- Phase 11 (release candidate consolidation) was not started because the master prompt says to
  stop at the Phase 10 blocker and wait for user input.

## Phase 10A result (completed 2026-12-23)

- Nix 2.35.4 installed via official nix-installer (fossi cache); LibreLane 3.0.19 at commit
  2ff4595bd57f4135ae3065e9e1618f717a1894b5; SKY130A PDK revision
  8afc8346a57fe1ab7934ba5a6056ea8b43078e71 (~/.ciel 2.2 GiB; /nix ~5.3 GiB).
- Official smoke test passed (exit 0, full Classic flow incl. Magic/KLayout DRC + Netgen LVS).
- Persistent spm example completed: 222 mapped cells, core 7214.42 um^2, 0 DRC/LVS/antenna
  errors, setup WNS 0, hold WNS 0.
- VAD mapping (pcm_vad_top wrapper, 20 ns assumption): flow completed exit 0; 1844 mapped cells,
  87 FFs, core 37666.1 um^2, die 44830.5 um^2, utilization 0.6277; DRC/LVS/antenna 0 errors;
  setup WNS -1.8546 ns / TNS -18.96 ns / 56 violating endpoints (ss corner), hold clean.
  Baseline PCM VAD does not meet the 20 ns assessment target; reported honestly, not forced.
- Docs: docs/phase-10a-toolchain.md, docs/phase-10a-sky130-smoke-test.md,
  docs/phase-10a-vad-mapping.md, analysis/asic/pinned-manifest.json.
- Stopped after smoke test + initial VAD mapping per Phase 10A stop condition; no IHP/GF180,
  no fabrication order, no commit/push.

## Phase 10B result (completed 2026-12-23)

- Baseline and advanced VAD mapped with identical LibreLane 3.0.19 / SKY130A flow at 20, 50, 100,
  500, 488 ns (10 scenarios + Phase 10A baseline-20 preserved; 10B baseline-20 reproduced
  identical metrics). All runs DRC/LVS 0.
- Baseline: 1844 mapped cells, 19090.81 um^2, 87 FFs; closes at 50 ns (WNS 0) but fails 20 ns
  (WNS -1.8546 ns, 56 violations); 20 ns critical path pcm_sample[6] -> quiet_cnt[2], 43 nets
  (squarer -> accumulator -> compare -> FSM).
- Advanced: 3040 cells, 30773.26 um^2, 161 FFs; closes at 100/500/488 ns; fails 50 ns
  (WNS -2.2944 ns, 23 violations) and 20 ns (WNS -16.3194 ns, 155 violations); 20/50 ns path
  73-75 nets to quiet_cnt; flow at 20 ns exited 2 at deferred tt setup checker but final
  metrics written; 100/500/488 exit 0.
- Reports: docs/phase-10b-ppa-comparison.md, docs/phase-10b-timing-analysis.md,
  docs/phase-10b-clock-architecture.md, docs/phase-10b-dataset-addendum.md.
- Full MUSAN verified (gzip -t OK, 2050 entries, no unsafe paths/links); noise subset 930 wav
  extracted (687 MB); full-MUSAN evaluation: noise-only FPR baseline 0.9617 vs advanced 0.5119
  vs WebRTC 0.9631; mixed noise F1 baseline 0.9965 all SNRs, advanced 0.9907/0.9911/0.9827/0.9466,
  WebRTC 0.9984. Historical music-only results preserved.
- No RTL/algorithm/ASIC-config changes; no commit/push; stopped after PPA/timing/clock review.
