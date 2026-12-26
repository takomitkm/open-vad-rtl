# Roadmap Status

## Current phase: Phase 10B.11R — COMPLETE (125 ns full-corner signoff; 10B.12 plan ready, awaiting review)

- Four full LibreLane 3.0.19 / sky130A (sky130_fd_sc_hd) routed runs of rtl/r2_vad.sv verbatim
  (SHA 260983b1…, unchanged before/after; no wrapper; macros=0 by construction): 20/50/100 ns
  (10B.11) + **125 ns (10B.11R)**, 76/76 steps each, route DRC / magic DRC / klayout DRC /
  LVS / XOR / antenna ALL 0.
- Config-evidence: resolved.json flat-diff across runs shows CLOCK_PERIOD is the ONLY differing
  key (DESIGN_NAME/CLOCK_PORT/PDK/VERILOG_FILES identical; GP overflow 0.6846/14 tiles identical).
- Area (125 ns): 29,853 stdcells (4,505 seq / 10,697 comb / 7,511 repair buffers / 646 clk),
  stdcell area 303,376 µm², die 450,722 µm², util 0.710. Baseline pcm_vad 2,721 / 23,641 µm²
  → R2 ≈11× cells, 12.9× area. 10B.9's "+15–25k µm² (1.4–1.9×)" band is FALSIFIED.
- Timing (signoff, per corner): worst max_ss_100C_1v60 WNS −56.09/−26.20/−10.07/**+7.768** @
  20/50/100/125 ns (TNS −47,904/−2,905/−174/**0**; viol 14,347/570/86/**0**). tt ≈40 ns closure;
  **125 ns is the measured ALL-9-CORNER clean point** (ss +7.768, hold +0.109/+0); the exact
  minimum ss period is bracketed only to (100,125] ns — earlier ≈116–120 ns extrapolation
  FALSIFIED by measured arrival growth (112.5→119.58 ns, path shape is constraint-dependent).
  Flow exit codes (2,0,0,0) traced to PDK TIMING_VIOLATION_CORNERS=["*tt*"] gate — 125 ns is
  the first run where worst ss ALSO clears.
- Critical-path census (measured, 1000 paths/run): ~90% of worst-path endpoints terminate INSIDE
  r2_tracker (ring win ≈717–743 + insertion table L ≈156–182) — the rescan network is the mapped
  bottleneck, matching generic ltp 170; FSM/threshold regs are the long tail.
- Product context: at 16 kHz audio cadence (62,500 ns/frame clock) every corner closes with
  >500× margin; mapping constrains integration options, not the intended use.
- Artifacts: config asic/sky130/r2_vad/config.yaml, runner scripts/asic/run-10b11-r2-scenarios.sh
  (append-mode ledgers + .archived-init), extractor scripts/asic/extract-10b11-metrics.py,
  summaries analysis/asic/phase-10b.11/r2_{20,50,100,125}ns.json, report
  docs/phase-10b.11-sky130-results.md.
- **Phase 10B.12 (PLAN ONLY, no implementation, awaiting user review):**
  docs/phase-10b.12-tracker-research-plan.md — A (SRAM macro: measured stock macros 190.7k–
  284.5k µm² > ring FF area, predicted net-negative), B (hierarchical: staging risks k-th
  non-closure), C (pipelined retiming: predicted best effort/benefit, +~100 FF, ~170/S depth).

## Previous phase: Phase 10B.11 — COMPLETE (R2 SKY130A mapping & PPA evaluation; assessment scope)
  docs/phase-10b.11-sky130-results.md (layered evidence: generic-depth / STA closure / routed PPA
  kept strictly separate).
- Open (user decision, NOT started): ss-bracketing run (~120–150 ns) to measure the extrapolated
  closure; SRAM-macro ring option; heldout-v2 acceptance remains SEALED.

## Previous phase: Phase 10B.10 — COMPLETE (A — R2 RTL-verified, DEV scope)

- R2 RTL implemented (rtl/r2_vad.sv: r2_energy / r2_thrs / r2_tracker / r2_fsm / top), baseline
  handshake mirrored; Verilator -Wall 0 warnings; Icarus -g2012 clean.
- Min-tracker = per-frame FULL RESCAN of the ring through a 9-deep insertion network (128-cycle
  burst inside the 256-cycle frame interval, 2x margin); E(t) latched at the load cycle for
  same-frame causality. The 10B.9 estimate text ("9 serial passes fit", "critical path unchanged")
  corrected by evidence — pointer notes added to state-machine §3 and hardware-estimate §2.
- Layer-2 differential: synthetic directed (warm-up/fall-9/rise-120/dups/blips/release/cancel) +
  dense/sparse random (3600 frames) + **all 919 prepared-v3-dev recordings, 2,066,796 frames,
  0 mismatches** (8-shard R2_REAL=full, 8/8 shards failures=0, logs log/r2-full-shard0..7.log);
  top-level continuous PCM stream incl. sample_valid=0 holes: 15 streams exact.
- Throughput proof (review's named risk): peak max_busy_cycles=128<=W, overflow_sticky=0 on every
  frame of every stream => no lost update / no overwrite / no wrong-frame window; frame_valid
  cadence one-per-frame single-cycle.
- Formal: r2_formal (FL=8/MW=4 legal shrunk geometry) PASSED depth 24, P1–P8 + throughput safety +
  P8 exact threshold reconstruction; negative control r2_formal_bad refuted at step 11 (a first
  pick was vacuous within depth — caught and fixed, d2ed51b).
- Synthesis MEASURED vs estimate (docs/phase-10b.10-synthesis-results.md): 13,529 cells final,
  FF 4,509 (ring 3,968 + L 279 exact matches, total +3%), comb 9.0k (est 2.1k, 4.3x LOW), NEW
  critical path r2_tracker 170 cells (est "unchanged" — corrected); audio-rate timing margin >=4 orders.
- X-prop: 5/5 (reset-X, X-on-invalid, warm-up recovery, illegal-enc 5/6/7 next-clock unconditional
  LISTENING guard).
- Metrics: recheck_r2_metrics.py — all 66 claimed aggregate values re-derived exactly through the
  frozen pipeline (clean 0.0/0.9637/0.0032; music stuck 33; noise stuck 49), X2-full 919 = 0 mismatches.
- One-shot regression: scripts/run-r2-tests.sh 8/8 steps exit 0 (measured 2026-12-26).
- Full evidence + reproduction commands: docs/phase-10b.10-verification-results.md (+ synthesis,
  implementation-plan). No semantic change to the frozen spec; heldout-v2 still SEALED.

## Previous phase: Phase 10B.9 — COMPLETE (A — SPEC READY for RTL implementation; R2 only)

- s0 verified: HEAD aad3053, sync, clean, dev/ho-v2 manifests unchanged, heldout SEALED unread,
  10B.4R-10B.8 results intact.
- s1/s2/s3 R2 (M3H16RC8, cfg SHA fa9d6610... read from 10B.8 registry) fully specified:
  algorithm spec + state machine (LISTENING/ACTIVE/HANG/RELEASED/RELEASING, release-cancel path,
  pulse contract: end@RELEASING entry, cancel re-asserts start) + fixed-point widths derived
  (energy 31, F 31, thr_on 33, thr_quiet 24 after clamp; zero runtime multipliers -- k=4/2 are
  shifts; all counters bounded).
- s4/s5 golden model model/r2_bitexact.py (explicit masks, overflow raises, no floats; EnergyAccum
  datapath parity incl. invalid-sample hold + out-of-range reject) + tests/test_r2_bitexact.py
  70/70 PASS; equivalence vs 10B.8 research model: synthetic 12 streams AND all 919 prepared-v3-dev
  recordings -- 0 frame mismatches. Manifest model/r2_spec_manifest.json (params+widths+file SHAs,
  registry cross-check asserted).
- s6 capabilities/limits recorded honestly in the spec: clean FA 887->0, frag->0.003, cov 0.964,
  stuck 33/49, mixed cov held; F2 NOT solved (R1 rise gate excluded from this spec), music FA/h
  243.5 vs B0 235.9 (PG1 miss), music GT category-level; DEV-CANDIDATE only.
- s7 hardware: A1 ring+serial-insert min-tracker NORMATIVE (128/256 cycles/frame, 2x margin,
  ~4.3k FF delta, critical path unchanged); histogram variant = optimization candidate only;
  interface mirrors frozen baseline handshake, zero added latency; verification ladder 5 layers
  defined (docs/phase-10b.9-verification-plan.md), acceptance gate for RTL bit-exact specified.
- s9 answers: all algorithm behaviours pinned; min-tracker exact HW path exists (A1); widths
  derived; reference model done; vectors cover 15/15 classes; F2/R1 limits documented; estimates
  sufficient. NO spec blockers.
- Decision: A -- SPEC READY. Next phase = RTL implementation on this spec (user go required);
  heldout-v2 remains sealed; Phase 10C not started.

## Previous phase: Phase 10B.8 — COMPLETE (B — PARTIAL IMPROVEMENT; dual frontier R1/R2)

- s1 10B.7 audit: recompute 0 mismatches, denominators uniform (music 100 / noise 99 declared),
  static==frozen 69,844 comparisons 0 diffs; "25/41" = 25/100 music + 41/99 noise; audit-script
  bugs logged; 10B.7 data untouched. docs/phase-10b.8-10b7-result-audit.md.
- s2 floors: F1 min-tracker bounded absorption (EMA/gated variants rejected on evidence);
  music stuck 67->4. docs/phase-10b.8-adaptive-floor.md.
- s3 release: H16 plateau (clean FA 887->0, frag->0.003, cov 0.97), RC8 free gain, EV1 gaming
  extreme documented. docs/phase-10b.8-release-refinement.md.
- s4 second onset evidence: rise causal AUC 0.97-0.99 clean/weak, ~0.5 mixed-music = construction
  fact; implemented as integer gate; results-10b.8-onset-evidence/.
  docs/phase-10b.8-onset-evidence.md.
- s5/s6/s7 unified runner (guard 0 mismatch; 39 cfg explore -> 11 frozen shortlist [one logged
  pre-confirmation revision] -> 919 confirm write-once), PG-10b.8 gates (PG7 paired replaces
  retired hard RG7; history RG/G untouched): NONE pass all PGs in either stage.
  R1=RISE192F1H16 (PG1/2/3/6 pass; mixed-coverage fail), R2=M3H16RC8 (coverage+stability keepers).
  candidate-sha256.json + trajectories/ (replay10b8.py). results-10b.8-mechanism-research/.
- s8 hardware: +1.3-1.8x baseline, no multipliers (k=4/2 = shifts), no DSP; min-tracker ring vs
  histogram is the only design item. docs/phase-10b.8-hardware-feasibility.md.
- Decision B — PARTIAL IMPROVEMENT. RTL-spec scope per
  docs/phase-10b.8-mechanism-decision.md; music-mixed onset gap needs user scope decision
  (options a/b/c). No RTL written; heldout sealed & unread; frozen objects intact.

## Previous phase: Phase 10B.7 — COMPLETE (B — PARTIAL MECHANISM EVIDENCE)

- Research-only; frozen baseline/advanced/RTL/metrics/GT untouched (hashes re-verified);
  heldout-v2 SEALED, never opened; exploratory vs confirmation strictly separated (shortlist +
  code/RM SHAs frozen before full-dev run).
- §1 failure model from source + 10B.5/6 evidence (docs/phase-10b.7-failure-model.md).
- §2 additive research metrics RM-10b.7-v1 (research_metrics_10b7.py, 14/14 hand-computed tests;
  latch detector gets zero onset credit) — frozen event_metrics_v2 untouched and emitted in
  parallel; docs/phase-10b.7-research-metrics.md.
- §3 feature analysis: frame-level features do NOT separate (speech-vs-music lpe AUC 0.17,
  d1 0.63, zcr 0.57); recording-level envelope does (mod_sd8 AUC 0.815, run_hi 15.5 vs 4 vs 2,
  ac_peak 0.86 vs 0.98) — docs/phase-10b.7-temporal-feature-analysis.md.
- §4/§5 integer streaming candidates (cand10b7_models.py; static special case == frozen model,
  16/16 behaviour tests incl. release/re-latch/pause-absorb/determinism; unified replay runner
  run10b7_candidates.py with E-static==A-B0frozen 0-mismatch guard; trajectory dumps via
  replay10b7.py under results-10b.7-mechanism-research/trajectories).
- §6/§7 results: exploratory 452x38 -> confirmation 919x12 (frozen): research gates RG1-RG7
  NONE pass (gate_report.json both stages, verdicts agree). Real movement: M1 latch 67->4 stuck
  (FA trade), M3 clean FA 887->0 & frag 0.31->0.01 (stuck trade), M1+M3 keeps both (stuck 25/41,
  coverage 0.94), M4 mild FA gain at coverage cost. F2 mixed pre-onset unsolvable by energy
  monotonics -> RG1+RG3 structural; RG7 unattainable for all configs (intrinsic dispersion).
- §8 hardware: +~120-170 FFs, constant-k shift-adds, no DSP; full ladder required at RTL phase
  (docs/phase-10b.7-hardware-feasibility.md).
- Decision: B — PARTIAL MECHANISM EVIDENCE; recommended next = Phase 10B.8 implementation of
  refined M1(min-tracker)+M3 candidate + second onset-evidence dimension (not high-ZCR) and a
  user decision on mixed-GT/lead construction + RG calibration
  (docs/phase-10b.7-mechanism-decision.md).

## Previous phase: Phase 10B.6 — COMPLETE (C — NO FEASIBLE OPERATING POINT; mechanism research needed)

- §0/§1: state verified at 44ae272; frozen baseline params + acceptance gates restored from repo
  files (docs/phase-10b.6-frozen-baseline-and-gates.md); gate rationale noted as DATA-1-era.
- §2/§3/§4: bounded 3-stage envelope (43+72+18 = 133 configs) on prepared-v3-dev only;
  fast-FSM equivalence selftest vs frozen model 0 mismatches; results in
  analysis/benchmark/results-10b.6-parameter-envelope/ (search-space, candidate-configs,
  per-recording, aggregate, search-summary, sensitivity, stability).
- Findings: 0/133 all-pass (G1 0/133; every G2+G3+G4+G5 passer is a never-release latch artefact:
  music stuck 94-100/100); no threshold/counter/hysteresis region improves weak onsets AND
  suppresses background starts; B0 unstable (neighbour delta up to 0.343).
- Decision: C — recommend Phase 10B.7 (adaptive floor / separate onset-sustain / release-hangover
  / modulation features). Constraints: no high-ZCR music gate; heldout sealed; add release/
  fragmentation criterion to next protocol version; GATE-1 limitation recorded.
- Heldout-v2 SEALED & never read; frozen RTL/model/params/GT/metrics untouched (hashes verified).

## Previous phase: Phase 10B.5 — COMPLETE (PASS — metrics & failure modes understood; diagnostics only)

- §1 re-check: aggregates recomputed from raw per-recording rows (22 groups, 0 mismatches vs
  results-v3-dev/summary.csv) — recheck-aggregates.json.
- §2 metric audit: event_metrics_v2 proven by 18 hand-computed synthetic cases
  (test_metric_semantics_10b5.py 18/18 PASS) — no bug, no version change; spanning→TP-with-
  negative-latency-no-extra-fp and capacity-1-multi-segment-GT effects documented.
- §3 mixed: A–E taxonomy over 2,464 GT events — 84.8% class A (already active at onset; music
  96–99%, 79–80/80 recordings cross-onset); music event recall 0.47–0.49 = never-release +
  capacity-1 (308/308 covered, 0 missed), noise adds real B/C/D. docs/phase-10b.5-mixed-failure-analysis.md.
- §4 clean onset tail: median 48 ms = confirmation floor; p95 1228/worst 2736 ms; 62.6% of events
  have E < ONSET_T at GT onset (weak beginnings); pre-roll irrelevant; worst-12 timelines CSV.
- §5 GT: structural checks vs true PCM all pass; heuristic limitations confirmed (sung speech
  unlabelled, ±1 frame, session-vs-segment). No build bug, no version bump. No GT modified.
- §6 baseline mechanism: thresholds misplaced on TRUE audio (speech 36.3% < ONSET; noise/music
  68/92% ≥ ONSET, 81/96% ≥ OFFSET → latch-in stuck-on). Calibration was on DATA-1 corrupted corpus.
- §7 hybrid feasibility: ZCR stuck-on breaker REJECTED — premise inverted on true audio (music
  LOW ZCR 0.47%>122 vs speech 8.3%>122); energy level separates instead (music E p50 24.2M vs
  speech 2.3M). Research target redefined. results-10b.5-diagnostics/zcr-tails.json.
- Decision: B (dev-only baseline reparameterisation) first, then D (onset/release mechanism
  redesign) if fixed absolute thresholds prove insufficient; A rejected; C not needed.
- Discipline: no RTL/model/param change (hashes re-verified), heldout-v2 NEVER opened (diagnostics
  touch only prepared-v3-dev), 10B.4R outputs untouched; new artifacts in
  analysis/benchmark/results-10b.5-diagnostics/ + 7 docs.

## Previous phase: Phase 10B.4R — COMPLETE (data pipeline repaired & baseline revalidated)

- §1 ingestion audit (docs/phase-10b.4r-ingestion-audit.md): all raw sources PCM_16/16 kHz/mono;
  only corruption path was the shared buggy load_mono16k (4 copies); evaluation reads .npy only.
- §2 loader fixed: analysis/datasets/audio_io.py (pcm16-direct-v1, SHA 3369215e…, direct
  sf.read(dtype="int16"), validates subtype/rate/channels); test_audio_io.py 27 checks PASS
  (docs/phase-10b.4r-loader-validation.md).
- §3 rebuilt all 4 corpora as new versions (legacy untouched, QUARANTINED): prepared-v3
  (openvad-v3-historical-v1, 1120 entries), prepared-v3-dev (openvad-v3-dev-v1, 919),
  prepared-v3-heldout-v1 (919), prepared-v3-heldout-v2 (919, SEALED). Object-set checks vs
  legacy manifests: identical ids + mixed noise_source/noise_start (0 mismatches).
- §4 GT re-audit on true audio: all four PASS (0 integrity/lead/tail violations; GT identical
  across 8 SNR variants; clean speech_fraction p50 0.79–0.81, all-one 0–6/80 vs 52–58/80
  corrupted-era) — docs/phase-10b.4r-ground-truth-audit.md.
- §5 dev/heldout isolation: dev↔heldout-v2 speakers/utts/stems 0/0/0; both vs v3 0/0/0;
  heldout-v2 sealed (docs/phase-10b.4r-heldout-seal.md) — NOT evaluated.
- §8 protocol-10b.4r-v1 frozen before runs (spec SHA b1fbb33a…,
  docs/phase-10b.4r-experiment-protocol.md); §6/§7 dev re-evaluation (results-v3-dev/):
  baseline real performance: clean event F1 0.746 / recall 0.878, mixed event recall 0.47–0.62,
  music-only stuck 67/100 (worst FA 962 s), noise-only stuck 60/99; advanced (frozen) equals
  baseline because zcr_max=122 is inert on real ZCR (p50 4–12). Old results all INVALIDATED
  (DATA-1). Docs: phase-10b.4r-baseline-results.md, -advanced-results.md, -decision.md.
- §9 regression re-check green; frozen baseline/model hashes unchanged; no RTL/model/ASIC edit.
- Verdict: PASS — DATA PIPELINE REPAIRED AND BASELINE REVALIDATED. Heldout-v2 not run; Hybrid
  and Phase 10C not started. Next step awaits user review.

## Previous phase: Phase 10B.4 — STOPPED / BLOCKED (DATA-1: audio loader corruption; verdict: INCONCLUSIVE)

- §0 state verified (`cloud/eda-bootstrap`, HEAD `c4cced0`, origin in sync).
- §1 split design + build done: remaining speaker-isolated pool audited (1,314 flac / 20 speakers,
  360 music, 631 noise — the 10B.3 note's 2,623 included exposed-speaker flac); `prepared-hybrid-dev`
  and `prepared-holdout-v2` built (919 entries each), isolation intersections empty (speaker /
  utterance / stem) vs dev, history, ho-v1 utterances+stems (only ho-v1 speaker identity overlap,
  documented boundary condition). heldout-v2 SEALED (never evaluated).
- **BLOCKER DATA-1 found during dev feature exploration: ALL prepared corpora since Phase 5
  contain distorted audio** (`load_mono16k` divides left-aligned int32 PCM_16 by 256 instead of
  65536 → `int16((sample*256) mod 65536)`; only low 8 bits survive; verified bit-exact in
  prepared/, prepared-v2/, prepared-final/, prepared-hybrid-dev/, prepared-holdout-v2/).
  Details/evidence: `docs/phase-10b.4-blocker-audio-corruption.md`.
- Consequence: all audio-driven evaluation evidence from Phases 5–10B.3 (baseline/advanced/
  WebRTC metrics, candidate tuning, sampling experiment, heldout-v1 results, adoption decision)
  is invalid as detector evidence; the RTL/model freeze and bit-exact/formal/synth checks remain
  valid (content-independent). Phase 10B.3's heldout evaluation verdict is marked
  INVALIDATED-EVIDENCE (artifacts kept, not modified).
- Phase 10B.4 stopped before Hybrid design / tuning / gates. No RTL/algorithm/ASIC changes,
  no heldout-v2 evaluation, no modification of frozen baseline/heldout-v1/protocol/history.
- Deliverables: `docs/phase-10b.4-data-split.md` (QUARANTINED banner),
  `docs/phase-10b.4-heldout-v2-seal.md` (SEALED+QUARANTINED), blocker doc, known-issues DATA-1.
  `build_hybrid_splits.py`, `hybrid_explore.py`, `results-hybrid-10b.4/` kept as pre-fix evidence.
- **Next action requires user decision** (loader fix + rebuild scope, treatment of heldout-v1
  and historical results). Do not resume tuning until resolved.

## Previous phase: Phase 10B.3 — COMPLETE formally; evaluation evidence INVALIDATED by DATA-1

- Baseline formally frozen (docs/phase-10b.3-baseline-freeze.md): RTL/model/params/config all
  extracted from source at commit `5b1b7bd` with SHA-256 + git blob hashes; full freeze regression
  green (run-tests 0, edge tb PASS, params 0-fail, cocotb 7/7 bit-exact, formal vad_formal PASSED /
  vad_formal_bad FAILED-as-required, xprop PASS). Baseline is now a READ-ONLY reference; any future
  improvement must be an independent candidate under the identical protocol.
- Dataset independence audited (docs/phase-10b.3-dataset-independence.md): dev-clean-only source;
  20 speakers / 200 music / 519 noise stems fully exposed to development (tuning + selection);
  classified TRAINING/DEV/PREVIOUSLY_EXPOSED_TEST. Fresh pool proven unused (0 id leaks).
- Independent FINAL held-out set built (openvad-final-heldout-v1): `analysis/datasets/
  build_final_testset.py` -> `~/workspace/_openvad_mig/datasets/prepared-final/` — 20 FRESH speakers,
  460/730 fresh musan pools; 919 entries (clean 80, music-only 100, noise-only 99, mixed 640),
  split="final" (no tuning split). Build-time speaker/utterance/stem disjointness assertions pass;
  immutable (refuses overwrite); versioned with builder+recipe SHA-256 + manifest sha256.
- Held-out GT audited (docs/phase-10b.3-gt-audit-heldout.md): heuristic derived labels declared as
  such (NOT human annotation); constructive mixed boundaries verified all-zero (640/640);
  smoothing edge cost bounded (max Δ 0.0567, 3/80 files).
- Protocol frozen BEFORE the run (docs/phase-10b.3-final-test-protocol.md): detectors hash-pinned,
  EventMatchConfig adopted verbatim from 10B.2, mean/median/P95/worst aggregates, pre-registered
  adoption gates.
- Final held-out evaluation DONE (docs/phase-10b.3-heldout-results.md; results-final/):
  Baseline vs Advanced vs WebRTC on identical audio/labels. Verdict (all 3 gates FAIL for advanced):
  music-only event FA/h 15.98 -> 139.02, noise-only 171.5 -> 230.3, mixed event recall floor
  0.8831 -> 0.4796; advanced's REAL wins (music stuck-on 99 -> 0, noise longest-FA worst 398 -> 37 s,
  frame-FPR collapse) confirmed but insufficient. Advanced REJECTED as drop-in; baseline stays reference.
  Consistency: same direction as previously-informed 10B.2 test split -> prior exposure not biasing.
- Algorithm decision + Hybrid admission gates: docs/phase-10b.3-algorithm-decision.md.
- Sampling rate: 16 kHz is the frozen EVALUATION reference, NOT declared as product spec; held-out
  corpus is native 16 kHz (no resampling of raw audio). Product rate remains a USER decision.
- No RTL / algorithm / ASIC-config change (git diff vs 5b1b7bd on rtl/ model/ asic/ scripts/ empty);
  all historical results + raw archives untouched.

## Previous phase: Phase 10B.2 — COMPLETE (evaluation integrity repair, GT rebuild, re-evaluation, sampling-rate prep)

- EVAL-1 done: `event_metrics_v2.py` (configurable matching rules, stuck-on views, canonical
  `false_positive_frames_per_hour` + deprecated legacy alias preserved). 16 regression tests
  (`test_event_metrics_v2.py`) all pass; legacy `test_event_metrics.py` 8/8 still pass.
- EVAL-2 done: `prepare_corpus_v2.py` -> `prepared-v2/` (1120 entries; mixed GT now has
  constructed pure-noise boundaries + utterance-relative activity labels; degenerate cases
  flagged). v1 staging and all historical results untouched. Label audit in
  `docs/phase-10b.2-ground-truth-audit.md`.
- EVAL-3/4 done: `run_benchmark_v2.py` (single-read, parallel) -> `results-v2/`
  (per-recording.csv 3360 rows = 1120 x 3 detectors, summary.csv/json with mean/median/P95/worst).
  Tables + verdict: `docs/phase-10b.2-benchmark-results.md`.
  Headline honest finding (TEST, event-level): the advanced candidate does NOT beat the baseline
  on event false activations — noise-only 134.13 vs 107.3 /h, music-only 84.62 vs 16.53 /h;
  its frame-FPR win (music 0.0784 vs 0.9911) comes with far more short false events and lower
  mixed-condition event F1 (noise0 0.6511 vs 0.9126). It does cut stuck-on recordings on
  noise-only (40 vs 87). Frame-level vs event-level give opposite rankings on some conditions —
  the reason both are now reported separately.
- SAMP-1 prepared (decision table only, product rate NOT chosen): `samp_experiment.py` measured
  per-frame ZCR is near rate-robust 16k->8k (music p50 127->125), naive x2 threshold scaling
  disproven (244 gates 0% of music), energy p50 halves, frame durations double; `eval_config.py`
  scaffolds SPEC_16K (frozen) + SPEC_8K_START (requires dev revalidation). Full table:
  `docs/phase-10b.2-sampling-rate-decision.md`.
- Methodology doc: `docs/phase-10b.2-evaluation-methodology.md`. Known issues updated
  (EVAL-1/2/3 FIXED, EVAL-4 RE-EVALUATED, SAMP-1 ANALYZED).
- No RTL/algorithm/ASIC-config changes; dataset raw archives untouched.


## Git state

- Phase 10B state was committed and pushed on user request: root commit `1ec38a2`
  ("Initial Open VAD RTL project import: Phase 3 baseline through Phase 10B", 229 files) on
  branch `cloud/eda-bootstrap` → origin (`github.com/takomitkm/open-vad-rtl`).
- Phase 10B.1 audit artifacts (4 docs + event_metrics.py/run_audit_eval.py/test_event_metrics.py
  + results-audit/) and all Phase 10B.2 artifacts (metrics v2 + tests, corpus v2 prep + audit,
  results-v2 benchmark, docs, known-issues/roadmap updates, SAMP-1 experiment + decision table)
  are being committed as one independent commit on `cloud/eda-bootstrap` and pushed to origin,
  per the user's Phase 10B.2 instruction (sections 6-7). (Done: commit `5b1b7bd`, pushed.)
- Phase 10B.3 artifacts (freeze/independence/GT-audit/protocol/held-out-results/decision docs,
  build+audit scripts, results-final/) form their own independent commit per spec §12.

## Phase 10B.1 result (completed 2026-12-23, independent audit, no RTL/algorithm change)

- **Part A (eval integrity):** confirmed a metric bug — historical `false_alarms_per_hour` is
  FP-frame-rate not event-rate (~2000× inflated; noise-only 220,405 frame-FA/h vs 108.47
  event-FA/h). Added correct event metrics (`event_metrics.py`, `run_audit_eval.py`,
  `test_event_metrics.py` 8/8 pass) and separated confusion tables in `results-audit/`. Found
  mixed-condition GT is all-speech (no non-speech intervals) — a dataset limitation, documented.
- **Part B (sampling consistency):** RTL/model/eval internally consistent at 16 kHz; PDM profiles
  2.048 MHz/R128→16 kHz, 1.024 MHz/R128→8 kHz, 1.024 MHz/R64→16 kHz all correct. Flagged the
  8 kHz (documented) vs 16 kHz (evaluated) product-rate mismatch (endpoint durations, zcr_max).
- **Part C (electrical):** 290/585 "slew" = OpenSTA max-transition DRC vs fixed 0.75 ns limit,
  input pins at 1.3–1.4 ns, independent of clock period; cap/fanout ≈0; distinct from physical
  DRC (0) and setup/hold (clean ≥100 ns). Mis-scaled DRT target; correction options listed, none applied.
- **Part D (power):** OpenSTA default-activity estimate in watts, no SAIF/VCD supplied (verified),
  ≈∝ clock freq; NOT measured silicon, NOT representative of ~1/256 audio duty cycle. Relative use only.
- Reports: `docs/phase-10b.1-evaluation-integrity.md`,
  `docs/phase-10b.1-sampling-consistency.md`, `docs/phase-10b.1-electrical-constraints.md`,
  `docs/phase-10b.1-power-assumptions.md`. Known issues updated (EVAL-1..4, SAMP-1, ELEC-1, PWR-1).
- Stop: did NOT start Phase 10C, did NOT modify functional RTL or Phase 6 algorithm, did NOT begin
  a second PDK. Awaiting human review of algorithm evidence and ASIC electrical constraints.

---

## Previous phase: Phase 10B — COMPLETE (PPA comparison, timing analysis, clock architecture, full-MUSAN addendum)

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
