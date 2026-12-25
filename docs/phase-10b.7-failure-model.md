# Phase 10B.7 — Baseline Failure Model (source-verified)

Base `5a9aa67`. Verified against `rtl/pcm_vad.sv` L157–211 and `model/pcm_vad_model.py`
`_decide()` L107–134 (RTL FSM and Python model are the same two-state machine — cocotb differential
7/7 at the 10B.3 freeze). Quantitative anchors from `results-10b.5-diagnostics/` and
`results-10b.6-parameter-envelope/` on v3-dev (corrected audio, frozen params unless stated).

## 0. Machine as it exists (facts from source)

States: LISTENING(0), SPEECH(1). Inputs per frame: E=(Σx²)>>8 (31-bit unsigned), no other feature.
- **onset**: LISTENING needs ONSET_FRAMES(3) *consecutive* frames with `E ≥ ONSET_T(1e6)` → SPEECH,
  pulse `speech_start`. Any E<ONSET_T resets `onset_cnt`. → detection latency floor 3 frames = 48 ms.
- **sustain**: implicit — in SPEECH, any `E ≥ OFFSET_T(250k)` frame resets `quiet_cnt`. No separate
  sustain criterion exists.
- **offset/release**: SPEECH needs OFFSET_FRAMES(5) consecutive frames `E < OFFSET_T` → LISTENING.
  No timeout, no hangover state, no history window, no adaptation.
- **re-activation after release**: immediate — 3 frames ≥ ONSET_T re-enter SPEECH.
- pre/post-roll: none inside the detector; Phase 9 host ring only (outside metrics).
- Units: thresholds in LSB² energy units; legal ONSET_T ≤ 2³¹−1, OFFSET_T ≤ ONSET_T, counters ≥1.
- Widths: ACC 39-bit, counters 2/3-bit at defaults; no overflow risk (Phase 4.2).

## Failure modes (each = mechanism + measured signature)

### F1 weak-onset miss / long onset tail
Cause: absolute ONSET_T=1e6 vs true speech onset frames below it (fricatives/soft starts).
Evidence (10B.5/10B.6): 36.3% of GT-speech frames E<1e6 (p05 speech = 513); 62.6% of matched
clean events had E < ONSET_T at the GT onset frame; clean onset latency median 48 ms (=confirmation
floor) but P95 1412.8 ms, worst 2736 ms (`worst-clean-onset.csv`).
Consequence: late activation, missed short/weak events.

### F2 background false start (pre-onset activation)
Cause: noise/music frames exceed ONSET_T (68.1% noise, 91.6% music ≥1e6; mixed-lead 61–94% ≥1e6).
Evidence: 84.8% of 2,464 mixed GT events class A (already active across onset; music 96–99%,
79–80/80 recordings); clean event FA 887/h driven by lead noise; negative onset latencies.
Consequence: activation before speech; host ring pre-roll captures pure noise as speech start.

### F3 latch: never releases on loud background
Cause: release requires 5 consecutive frames E<OFFSET_T=250k; loud background provides them rarely
(music below-fraction 4.55%; and ≥1e8 thresholds that would release kill 99.9% of speech).
Evidence: music-only stuck-on 67/100, longest FA median 130.1 s worst 962.1 s; noise-only stuck
60/99, FA 522.7/h.

### F4 release islands + immediate re-latch
Cause: the dips that do exist are isolated: ≥5-frame dips in 96/100 music files, but between dips
the background is above ONSET_T, so 3 frames later the FSM re-enters SPEECH.
Evidence (10B.6): B0 makes ~15 pred runs/rec on music-only yet longest FP run stays 130–962 s —
releases happen and are useless; offset_frames 5→40 raises music stuck-on 67→100/100 (pure delay).

### F5 fragmentation vs merge (event-level noise)
Cause: inside true speech, energy dips below OFFSET_T for ≥5 frames → premature release;
conversely merge_gap=5 frames in metrics merges nearby runs. Both visible in counts: mixed
class D (fragmented) 119 events (noise20 47); noise-only pooled FA 522.7/h from re-latch cycles.
Clean inter-GT gaps p50 17 frames vs OFFSET_FRAMES=5: current release rule does NOT fragment
clean speech at pauses (good), but fragments on noise dips at high SNR (noise20 D=47).

### F6 metric-behaviour mismatch (why single event recall lies)
Cause: capacity-1 matching + never-release detectors: one long run can physically cover 3.9 GT
events yet count ≈1 TP (music0: 308/308 covered, counted tp 88, fn 220); pre-onset activity gives
negative latency and zero fp events for a start that is hours late relative to intent... it is the
wrong kind of right. Documented in 10B.5 metric audit §3 and GATE-1 (all G2+G3+G4+G5 passers were
latch artefacts).
Consequence for this phase: research metrics (docs/phase-10b.7-research-metrics.md) separate
onset-time, coverage, segmentation, release — no aggregate hides a latch.

## Failure-mode → mechanism mapping targeted by 10B.7 candidates

| mode | M1 adaptive background | M2 onset/sustain split | M3 release/hangover FSM | M4 modulation/periodicity |
|---|---|---|---|---|
| F1 weak onset | ✔ (floor tracks level) | ✔ (sustain keeps, onset cheap) | — | partial (speech modulation confirms weak onsets) |
| F2 background start | ✔ (raised floor) | ✔ (stricter onset evidence) | — | ✔ (background modulated/tonal differ) |
| F3 latch | ✔ | — | ✔ (forced release paths) | ✔ |
| F4 re-latch | ✔ | ✔ (re-entry needs onset evidence) | ✔ (hangover vs released) | ✔ |
| F5 fragmentation | — | ✔ | ✔ (hangover absorbs pauses) | ✔ |
| F6 | addressed by the new research metrics themselves | | | |

Data limitation reminder (spec §2.5): music GT is category-level (no sung-speech labels). Metrics
treat music-active frames as false by construction; conclusions about "speech-like content inside
music" are explicitly not decidable on this data (see research-metrics doc §5).
