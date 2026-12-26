# Known Issues

## Carried from Phase 3.1 (updated by Phase 4.2)

| ID | Status | Notes |
|---|---|---|
| F1 | **FIXED (4.2)** | `FRAME_LEN` must be power of two >= 2; rejected at elaboration/simulation with `CHECKFAIL_FRAME_LEN` in Verilator, Icarus, Yosys |
| F2 | **FIXED (4.2)** | `ONSET_THRESH` range-checked against `2^31-1` before slicing (`CHECKFAIL_ONSET_THRESH`) |
| F3 | **FIXED (4.2)** | `OFFSET_THRESH <= ONSET_THRESH` enforced (`CHECKFAIL_HYSTERESIS`); equality legal and tested |
| F4 | OPEN | Default FRAME_LEN=256 deep formal proof incomplete; FL=64 harness alignment issue unresolved. Do not claim default-parameter formal proof. |
| F5 | CLOSED (3.1) | Directed edge TB + wide/one cocotb modules preserved and passing |
| F6 | **FIXED (4.2)** | Python model now enforces the same domain as RTL (frame_len >= 2, sample_width 16, thresholds bounded) |
| F7 | PARTIAL | 3 directed Icarus X-propagation checks added (scripts/check-xprop.py); systematic formal X check still absent |
| F8 | **FIXED (4.2)** | `ENERGY_W` demoted to derived localparam; no independent override |

## Local toolchain notes

- Yosys 0.52 does not export edge-triggered `$check` cells to SMT2 directly;
  `scripts/run-formal.sh` inserts `async2sync; chformal -lower` (documented compatibility step).
- Yosys `chparam` chained invocations leave derived localparams stale; parameter tests use a
  single `chparam -set ... -set ...` call per configuration.
- Ubuntu 26.04 apt has no Python 3.12; a shared-libpython 3.12.11 is source-built at
  `~/workspace/_openvad_mig/python312` (outside the repo). cocotb requires
  `LD_LIBRARY_PATH` to include that lib dir.
- Yosys cell count on 0.52 is 2135/2148 (4.1/4.2) vs cloud 2129 (0.33); FFs/warnings/memories
  identical. Not a defect; version difference documented in Phase 4.1/4.2 reports.

## Phase 5 notes

- DEMAND (noise dataset) could not be machine-verified this run (Zenodo API HTTP 403); it was
  not used. MUSAN + LibriSpeech cover the baseline needs under CC BY 4.0.
- LibriSpeech ground truth uses an RMS floor approximation (no word timestamps) — documented
  in docs/evaluation-protocol.md.

## Phase 7 notes

- Advanced RTL `pcm_vad_adv` adds ~1557 generic cells / 74 FFs over baseline (3705 vs 2148
  cells; 161 vs 87 FFs) on local Yosys 0.52, dominated by the 39-bit EMA gate. No memories,
  no new multipliers.
- Advanced formal harness has only a positive bounded proof (no negative control yet).
- Real-audio RTL simulation is limited to a 4-recording × 120-frame subset; full-corpus RTL
  simulation was not run.
- ~~MUSAN noise subset not extracted~~ — RESOLVED in Phase 10B/10B.1: full archive verified
  (gzip -t OK, 2050 entries, no unsafe paths/links) and noise subset (930 wav) extracted;
  full-MUSAN evaluation in `analysis/benchmark/results-full/` and `results-audit/`.

## Phase 10B.1 audit findings (2026-12-23) — statuses updated by Phase 10B.2 (2026-12-25)

- **EVAL-1 (metric bug) — FIXED (10B.2):** `event_metrics_v2.py` exposes canonical
  `false_positive_frames_per_hour` (value identical to the old number, explicitly labeled
  frame-level) and true configurable event metrics (merge gap, short-event rules, 1:1
  overlap matching, `false_events_per_hour`). Legacy alias kept, never re-pointed. 16-case
  regression `test_event_metrics_v2.py` (incl. stuck-on/merge/boundary) — pass. Historical
  `event_metrics.py`/`results-audit/` preserved. See `docs/phase-10b.2-evaluation-methodology.md`.
- **EVAL-2 (dataset limitation) — FIXED (10B.2):** `prepare_corpus_v2.py` rebuilds mixed GT
  with CONSTRUCTED pure-noise lead/tail (exact boundaries, offsets recorded) plus
  utterance-relative activity labels (0.25×median, min-run/gap smoothing, degenerate cases
  flagged not fabricated). v2 label audit shows mixed speech_frac p50≈0.6–0.7 (was 1.000),
  all-one mixed = 0. v1 staging/results untouched. Residual limitation (derived labels, not
  word-level; 57/80 clean files pause-free) documented in `docs/phase-10b.2-ground-truth-audit.md`.
- **EVAL-3 (stuck-on edge case) — FIXED (10B.2):** v2 always reports event count AND
  `false_active_ratio`, `fp_event_frame_mass`, `longest_false_activation_s`,
  `detector_stuck_on`; never-turn-off cannot hide behind 1 event.
- **EVAL-4 — RESOLVED (10B.3):** re-evaluation completed on the independent held-out set.
  Tables: `docs/phase-10b.2-benchmark-results.md` (previously-informed splits) and
  `docs/phase-10b.3-heldout-results.md` (final, openvad-final-heldout-v1). Verdict consistent
  across both corpora: advanced candidate rejected as drop-in (event FA/h and event recall
  regressions; stuck-on wins confirmed), baseline retained as frozen reference. Decision and
  hybrid admission gates: `docs/phase-10b.3-algorithm-decision.md`.
- **SAMP-1 (Part B) — ANALYZED (10B.2):** measured 8k-vs-16k features
  (`samp_experiment.json`): per-frame ZCR is nearly rate-robust (music >122 fraction
  71.7%→61.2%), the ×2 scaling model is DISPROVEN (scaled 244 would zero the gate — 0.0%
  music frames above). Energy p50 halves; frame/latency durations double; EMA tau doubles
  unless shift 5. 8k scaffold config in `eval_config.py` (revalidation required; NOT run
  against test split). Decision prep: `docs/phase-10b.2-sampling-rate-decision.md`. Product
  rate remains a USER decision. 10B.3 note: held-out corpus is native 16 kHz from source
  (no resampling); rate neutrality argument unchanged.
- **ELEC-1 (Part C):** 290 (baseline) / 585 (advanced) "max slew" are OpenSTA max-transition
  design-rule hits against a fixed `MAX_TRANSITION_CONSTRAINT=0.75 ns` (absolute, not
  clock-scaled); violators are gate input pins at 1.3–1.4 ns, cap/fanout violations ~0, and the
  count is identical at 100/488 ns. NOT physical DRC (Magic/KLayout = 0) and NOT setup/hold
  (clean ≥100 ns). Mis-scaled DRT target for a low-frequency audio core.
  `docs/phase-10b.1-electrical-constraints.md`.
- **PWR-1 (Part D):** reported power is OpenSTA default-activity estimate (no SAIF/VCD supplied,
  verified empty), in watts, roughly ∝ clock frequency. Not measured silicon and not
  representative of the ~1/256 duty-cycle audio workload. Treat as relative only; supply real
  VCD/SAIF before quoting absolute power. `docs/phase-10b.1-power-assumptions.md`.

## Phase 10B.4 blocker (2026-12-25) — DATA-1 OPEN

- **DATA-1 (audio loader corruption — OPEN, phase blocker):** `load_mono16k` in
  `analysis/datasets/prepare_corpus.py` / `prepare_corpus_v2.py` / `build_final_testset.py`
  reads PCM_16 with `sf.read(dtype="int32")` (left-aligned, i.e. `i16 << 16`) and then divides
  by 256 instead of 65536 before `astype(np.int16)`. The stored `.npy` audio is the 2^16 wrap
  `int16((sample*256) mod 65536)` — only the low 8 bits of each sample survive. Verified
  bit-exact across `prepared/`, `prepared-v2/`, `prepared-final/`, `prepared-hybrid-dev/`,
  `prepared-holdout-v2/` (stored RMS ~17k-19k like uniform noise vs true 2k-13k; envelope
  correlation low). **ALL audio-driven evidence from Phase 5 through 10B.3 (v1/v2 results,
  candidate research, sampling experiment, GT audits, heldout-v1 evaluation and the 10B.3
  adoption decision) was computed on corrupted audio and is INVALID as evidence about the
  detectors; the model/RTL freeze and RTL↔model bit-exact checks are content-independent and
  remain valid.** See `docs/phase-10b.4-blocker-audio-corruption.md`. Fix: `sf.read(dtype="int16")`
  or `i32 >> 16` / `/65536.0`; rebuild corpora as new versions. Awaiting user decision.

## Phase 10B.4R (2026-12-25) — DATA-1 FIXED, legacy audio-driven evidence INVALIDATED

- **DATA-1 — FIXED (10B.4R):** corrected loader `analysis/datasets/audio_io.py`
  (`pcm16-direct-v1`, SHA `3369215e…`): `sf.read(dtype="int16")` direct, validates
  PCM_16/16 kHz/mono, raises typed `AudioFormatError` otherwise; 27 unit checks pass
  (`analysis/datasets/test_audio_io.py`). Full audio-path audit in
  `docs/phase-10b.4r-ingestion-audit.md` (all raw sources are PCM_16/16 kHz/mono; loader bug
  was the only scaling path). Rebuilt all four corpora as NEW versions with per-entry source
  provenance and object-set checks: `prepared-v3`, `prepared-v3-dev`,
  `prepared-v3-heldout-v1`, `prepared-v3-heldout-v2` (SEALED, never evaluated).
  Root-cause history preserved in `docs/phase-10b.4-blocker-audio-corruption.md`.
- **INVALIDATED_FOR_AUDIO-DRIVEN_PERFORMANCE_EVIDENCE:** legacy corpora (`prepared*` old dirs)
  and all audio-driven results from Phase 5–10B.3 (`results*`, `results-v2`, `results-final`,
  GT audits) remain on disk read-only but are void as detector evidence. Old builder scripts
  kept intentionally (they document the bug; do not reuse them). Content-independent evidence
  (RTL/model hashes, cocotb bit-exact, parameter tests, formal, X-prop, synthesis, identity
  isolation audit) stays valid; no RTL/model/ASIC change in 10B.4R.
- Re-validation on corrected dev (protocol-10b.4r-v1, spec SHA `b1fbb33a…`,
  manifest `e6a76809…`): baseline table `docs/phase-10b.4r-baseline-results.md` (e.g. clean
  event F1 0.746, mixed event recall 0.47–0.62, music-only stuck-on 67/100, longest FA worst
  962 s); advanced (frozen) equals baseline because zcr_max=122 (tuned on corrupted audio,
  ZCR≈127) never fires on real audio (clean/music ZCR p50 4–12) —
  `docs/phase-10b.4r-advanced-results.md`. Old numbers must not be tabulated with these.
- Heldout-v2 sealed (manifest `25e6dd39…`, 919 entries, 10 speakers) and NOT run. No Hybrid
  design/tuning, no Phase 10C. Next: user review; candidate/Hybrid work would be fresh on
  corrected dev with new pre-registered gates.

## Phase 10B.5 (2026-12-25) — failure modes understood (diagnostics only)

- **METRIC-1 — RESOLVED (10B.5):** `event_metrics_v2.py` semantics validated with 18
  hand-computed synthetic cases (all pass; `test_metric_semantics_10b5.py`). No bug; no metric/
  protocol version change. Two behaviours documented for correct reading: (a) activation spanning
  a GT onset => TP with NEGATIVE onset latency and NO extra fp event (false coverage shows in
  false_active_ratio/longest_false/stuck_on); (b) capacity-1 matching => a never-releasing detector
  caps event recall at ~1 tp/recording vs multi-segment heuristic GT (music: 308/308 covered, 88 tp).
- **GT-1 — LIMITATION CONFIRMED (not a bug):** labels are heuristic energy-activity, NOT human.
  Sung speech in music-only unlabelled; boundaries ±1 frame + smoothing; onset conservative-early
  (60/80 recordings' first GT frame below ONSET_T). No dataset version bump (no build bug found).
  docs/phase-10b.5-ground-truth-review.md.
- **BASELINE-1 — mechanism diagnosed:** frozen energy thresholds are misplaced on TRUE audio
  (calibrated on corrupted DATA-1 corpus): 36.3% of speech frames < ONSET_T (weak-onset misses +
  onset tail p95 1228 ms), while 68%/92% of noise/music frames >= ONSET_T and 81%/96% >= OFFSET_T
  (latch-in => music stuck-on 67/100, longest FA 962 s). No parameter changed.
  docs/phase-10b.5-baseline-mechanism-analysis.md, -clean-onset-analysis.md, -mixed-failure-analysis.md.
- **HYBRID-1 — original plan REJECTED:** planned ZCR stuck-on breaker premise is INVERTED on true
  audio (music LOW-ZCR p50 16, only 0.47% frames >122; speech HIGH-ZCR-TAIL, 8.3% >122 => a >122
  gate is anti-speech). Energy level + modulation DO separate (music E p50 24.2M vs speech 2.3M).
  Redefined research target: release-policy + onset mechanism (fresh gates on v3-dev).
  docs/phase-10b.5-hybrid-feasibility.md, results-10b.5-diagnostics/zcr-tails.json.
- Next: baseline reparameterisation (option B) then, if fixed thresholds insufficient, onset/release
  mechanism redesign (option D). heldout-v2 SEALED & never evaluated; Phase 10B.4R results untouched.

## Phase 10B.6 (2026-12-26) — parameter envelope verdict: C (NO FEASIBLE OPERATING POINT)

- **PARAM-1 — CLOSED as C:** bounded envelope over the frozen FSM's 4 parameters (133 configs,
  v3-dev only; fast-FSM == frozen-model selftest 0 mismatches) finds **0 configs passing all
  frozen gates** — G1 mixed event recall >=0.90 @ every SNR passes 0/133 (absolute ceiling
  0.70-0.76 only in configs exploding FA/h to 1668-2152). Weak-onset vs background separation is
  a monotone trade with no sweet spot (<=65k: false-triggers 3-20% clean gaps & 87-97% background;
  >=250k: misses 20-36% speech). The failures are therefore NOT merely DATA-1 mis-calibration:
  the energy+FSM mechanism itself fails the goals => Phase 10B.7 mechanism research recommended.
  docs/phase-10b.6-parameter-sensitivity.md, -feasibility-and-redesign-decision.md.
- **GATE-1 — recorded limitation (gates NOT changed):** G2/G3/G4 as written can be satisfied by
  a never-release detector (all 24 G2+G3+G4+G5 passers have music stuck-on 94-100/100 and negative
  onset latencies). Next protocol version should add an explicit release/fragmentation criterion;
  stuck-on/longest-FA/coverage must be reported alongside event FA/h.
- Stability: B0 sits on a cliff (one-step neighbour delta clean event recall up to 0.343); the
  only stable plateau is the never-release state.
- Positive temporal fact for 10B.7: speech intermittency (GT gaps p50 17 frames, 377/378 >=3) vs
  quasi-continuous loud music (below-250k fraction 4.55%) — envelope differs even where per-frame
  energy levels fully overlap. High-ZCR music gate stays rejected (10B.5 §7).


## Phase 10B.7 (2026-12-26) — mechanism research: B (PARTIAL MECHANISM EVIDENCE)

- **MECH-1 — PARTIAL:** integer streaming candidates (M1 adaptive floor / M2 dual criteria /
  M3 hangover-release+refractory / M4 modulation gate) replayed on prepared-v3-dev through one
  harness with an equivalence guard (static special case == frozen PcmVadModel: 0 field
  mismatches on real energies). First measured movement since 10B.4R: M1 kills the music/noise
  latch (stuck 67/100 -> 4; 60 -> 29) but explodes background FA (floor ratchets with speech —
  listening-side min-tracker needed); M3 zeroes clean event FA (887 -> 0) and fragmentation
  (0.31 -> 0.01) but worsens latch; **M1+M3 keeps both gains** (clean FA 73.4, music stuck 25,
  noise 41, coverage 0.94, frag 0.08) and is stable (neighbour-grid deltas <=25%); M4 helps pure
  backgrounds (FA 236->183, 523->297) at clean-coverage cost (0.84->0.58).
- **F2 OPEN:** mixed pre-onset activation (0.44-1.0 pre_active) is NOT solvable by any
  energy-monotone criterion — lead energies are physically >= speech levels in this construction;
  RG1/RG3 jointly unreachable; recorded as task-design input (GT/lead definition is a future
  PROTOCOL question; gates were NOT changed). RG7 std <=0.25 also unattainable for ALL configs
  (incl. B0: per-rec event-recall std 0.32-0.34, discrete GT structure) — gate calibration is a
  known-issues item for the next protocol version.
- Exploratory (452 recs, 38 cfgs) vs confirmation (full 919, 12 frozen cfgs, manifest + SHAs
  recorded before the run): verdicts identical, no flips. RG report: NONE pass in either stage.
- Next (requires user go): Phase 10B.8 implementation of the M1(min-tracker)+M3 refined candidate
  + second onset-evidence dimension (NOT high-ZCR) -> RTL ladder + fresh gates; mixed-GT question
  routed to user decision.


## Phase 10B.8 (2026-12-26) — refined candidates: B (PARTIAL IMPROVEMENT)

- **FLOOR-1 — RESOLVED bounded:** F1 min-tracker (W128, k-th=8th multiset smallest) bounds floor
  absorption (+179k) vs EMA F2 (+992k, rejected) and gated F3 (no tracking -> latch kept,
  rejected). Music stuck 67->4, noise 60->24 (confirmation 919). docs/phase-10b.8-adaptive-floor.md.
- **RELEASE-1 — H16 plateau + RC8 free gain:** hangover 16 frames zeroes clean event FA (887->0),
  fragmentation (0.31->0.003), coverage 0.84->0.97; two-stage RELEASING confirm 8 cuts bg FA/h
  ~17% at equal stuck; EV1 (release-vs-thr_on) is the fragmentation-gaming extreme (stuck 1 but
  FA 1001/1054) -- documented, not adopted. docs/phase-10b.8-release-refinement.md.
- **ONSET-EVIDENCE-1:** rise (E vs median pre-run history, causal 0-delay) onset-local AUC
  0.97-0.99 clean/WEAK onsets vs loud background; ~0.50 mixed-music because the corpus has NO
  physical jump at music-mixed onsets (construction fact, onset-features.json). RISE192F1H16 =
  only full-dev family passing PG1+PG2+PG3+PG6 (bg FA 152/167<=B0, stuck 25/12<=0.6/0.8*B0,
  pre_active<=0.55) BUT fails PG4/7/8 (mixed coverage 0.80->0.30; much-worse 43%): the onset
  evidence trades music-mixed speech. R2=M3H16RC8 keeps coverage (0.84) without rise (PG6/PG8).
  Frontier R1/R2 documented; NO config passes all PG gates (both stages, none hidden).
  docs/phase-10b.8-onset-evidence.md, docs/phase-10b.8-mechanism-decision.md.
- **AUDIT-1:** 10B.7 raw results re-verified (0 recompute mismatches; uniform denominators; subset
  rule exact; static==frozen 69,844/0). "music stuck 25/41" clarified = per-condition 25/100 music,
  41/99 noise (99 = declared build length filter). Two audit-script bugs found+documented in
  docs/phase-10b.8-10b7-result-audit.md (10B.7 data untouched).
- **PROCESS-LOG:** confirmation shortlist manifest revised once BEFORE any confirmation run
  (v1 auto-ranking degenerate); original preserved as confirmation-shortlist-v1.json, revision
  logged in the manifest. No gate relaxed after seeing results.
- Hardware (s8): +~1.3-1.8x baseline est., zero multipliers for k=4/2 (shifts), no DSP/division;
  sole design item = min-tracker representation (ring vs histogram), spec'd.
  docs/phase-10b.8-hardware-feasibility.md.
- Heldout-v2 SEALED untouched; frozen baseline/metrics/GT/protocols unchanged (hashes verified);
  10B.4R-10B.7 outputs unmodified. Next = user scope decision (decision doc s3).

## Phase 10B.9 (2026-12-26) — R2 spec frozen (SPEC READY for RTL implementation)

- R2 (M3H16RC8, cfg SHA fa9d6610… verified vs 10B.8 registry) specified normatively:
  docs/phase-10b.9-{r2-algorithm-spec,fixed-point-spec,state-machine,hardware-estimate,
  verification-plan}.md + golden model model/r2_bitexact.py (explicit bit-width masks, no floats)
  + tests/test_r2_bitexact.py (70 checks incl. multiset-kth duplicates, 8/9-fall & 119/120-rise
  floor boundaries, HANG 16 / RELEASING 8 frame pinning, release-cancel extra start pulse,
  counter bounds, EMAX/E0, 60k-frame long run) + manifest model/r2_spec_manifest.json.
- Golden == 10B.8 research model: 0 frame mismatches on synthetic streams AND on ALL 919
  prepared-v3-dev recordings (full run) — spec fidelity to the measured DEV-CANDIDATE proven,
  including the metric claims quoted in the spec (clean FA 887->0, frag 0.31->0.003, cov 0.964,
  stuck 33/49, mixed coverage held 0.84).
- Key normative choices documented: same-frame floor causality (E(t) inside thresholds used for
  t), RELEASED==LISTENING for R=0 (merge allowed only with R tied off), min-tracker option A1
  (ring+serial insert, 128 of 256 cycles/frame) as the bit-exact reference; histogram variant is
  optimization-candidate only until re-verified. No runtime multipliers (k=4/2 are shifts).
- Scope limits restated in the spec: F2 background false-starts NOT solved by R2 (R1 differentiator,
  rise gate excluded), music FA/h marginally above B0 (243.5 vs 235.9, PG1), music GT category-level.
  Heldout-v2 untouched (SEALED, sha unchanged); nothing here is independent validation.
- Next: RTL implementation phase on this spec (user go required); verification ladder defined.
