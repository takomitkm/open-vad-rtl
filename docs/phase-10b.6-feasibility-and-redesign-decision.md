# Phase 10B.6 — Feasibility & Redesign Decision

Question (spec): is the baseline's 10B.4R failure mainly DATA-1 parameter mis-calibration
(fixable within the frozen FSM), or does the onset/release mechanism itself fail the goals?

## 1. Gate outcomes over the bounded envelope (133 configs, v3-dev, frozen metrics)

| gate (frozen from 10B.3 §5, restored in 10B.6 §1 doc) | configs passing (of 133) |
|---|---:|
| G1 mixed event recall >=0.90 @ every SNR {20,10,5,0} | **0** |
| G2 noise-only event FA/h <= B0x1.25 (<=653.4) | 116 |
| G3 music-only event FA/h <= B0 (<=235.87) | 111 |
| G4 onset latency P95 <=100 ms (clean+mixed) | 24 |
| G5 frame recall >=90% of B0 (relative) | 99 |
| **ALL_PASS** | **0** |

Details (`search-summary.json`):
- Best mixed event recall anywhere in the space: 0.699 (noise20) / 0.758 (noise10/0) / 0.619
  (music0), achieved only by configs whose pooled FA/h explodes to 1,668-2,152/h (G2/G3 fail by
  3-4x). Inside the G2/G3-compliant set, the best mixed recall is 0.615 — B0 itself.
- G1 is additionally capped STRUCTURALLY (10B.5): heuristic GT has ~3.9 events/mixed recording;
  a never-releasing detector counts ~1 TP per merged run (capacity-1), and coverage data show the
  physical event coverage is 0.93-1.00 while counted recall is 0.46-0.62 — the gap is matching
  structure, not missed speech.
- **Every G4 passer is a latch artefact**: the 24 configs passing G2+G3+G4+G5 have music stuck-on
  94-100/100 and satisfy G4 by being active from frame ~0 (negative onset latencies). No genuine
  early-onset point exists; low ONSET_T configs (10k-100k) fire during lead noise, high ONSET_T
  configs (>=1e6) miss weak onsets (36.3% below 1e6) — onset p95 stays >100 ms for every config
  with real release behaviour (B0: 1412.8 ms).
- **No config fixes stuck-on**: minimum music FA/h achieved while still detecting speech is 15.8
  (S2_300000_1000_1_40) — but that config never releases at all (1.01 pred runs/rec, stuck
  100/100); every config with genuine release behaviour leaves FA >=33-236/h and stuck 60-100/100
  because 81-96% of background frames sit above any speech-compatible OFFSET_T (sensitivity §1-2).

## 2. Answers to spec §6

1. Region improving BOTH weak onsets and background false starts? **NO** — monotone trade (ladder:
   <=65k preserves weak speech but false-triggers 3-20% of clean gaps and 87-97% of background;
   >=250k kills weak onsets 20-36%). Frame, temporal and event layers agree.
2. Parameters solve the music/noise latch? **NO** — dips exist in 96/100 files but re-entry within
   2-3 frames (91.6% music frames >= ONSET_T); raising OFFSET_FRAMES only delays, never releases
   sustainably (music stuck 67->100/100 as offset_frames 5->40).
3. Mixed without damaging clean? Partially cosmetic only: low-offset "solutions" all trade real
   release for the never-fire or never-release degenerate regimes (fails G1, or G5, or stuck-on).
4. Stability: B0 sits on a cliff (neighbour dClean-eR up to 0.343); the only stable plateau is
   the never-release state. No robust interior optimum.
5. Structural limits of current FSM: **YES, three**:
   (a) single absolute energy level cannot separate speech from loud background on real audio
   (distributions fully overlap; music p50 24M > speech p75 5.4M);
   (b) release requires E<OFFSET_T sustained, which loud background never provides;
   (c) no background-adaptation, no hangover policy, no feature diversity (10B.5 §6).
6. Evidence supporting modulation/periodicity/adaptivity research: **YES, positive**:
   speech is intermittent (GT gaps p50 17 frames ~272 ms; 377/378 >=3 frames) while loud music
   is quasi-continuous (below-250k fraction 4.55%; dips are rare islands immediately followed by
   re-loud frames). The temporal envelope distinguishes the classes even though the per-frame
   energy level does not — this is an OBSERVED fact; whether a specific modulation/periodicity
   detector exploits it remains a HYPOTHESIS for 10B.7 (no implementation here, per spec).

## 3. Final decision (spec §7)

**C — NO FEASIBLE OPERATING POINT.**
Recommend entering Phase 10B.7 (mechanism research). The parameter answer to the DATA-1 question
is now closed: **the failures are NOT merely DATA-1 mis-calibration** — DATA-1 invalidated the
numbers, but on corrected audio the frozen energy+FSM design has no setting meeting the frozen
gates; the onset/release mechanism itself must change.

Constraints carried into 10B.7 (facts, not suggestions to tinker here):
- research targets: background-adaptive floors; separate onset- vs sustain-criteria; explicit
  release/hangover states; amplitude-modulation / periodicity features;
- do NOT re-introduce high-ZCR music_like (inverted on true audio, 10B.5 §7; ZCR tails:
  music 0.47%>122 vs speech 8.3%>122);
- heldout-v2 stays sealed; any 10B.7 candidate must clear fresh pre-registered gates on v3-dev
  before an acceptance request; report stuck-on/longest-FA/coverage alongside event FA/h to keep
  the latch-gaming mode (G4/G2/G3 passers above) detectable;
- record as known-issues: G4/G2/G3 as written can be satisfied by a never-release detector
  (gate-set limitation; do not silently change — next protocol version should add a release/
  fragmentation criterion; this phase only documents it).

## 4. Reproducibility

    tools/venv/bin/python analysis/benchmark/param10b6_envelope.py --jobs 6     # 133 cfgs
    tools/venv/bin/python analysis/benchmark/param10b6_sensitivity.py
    tools/venv/bin/python analysis/benchmark/param10b6_stability.py

Fast-FSM == frozen model selftest runs inside the envelope script and aborts the search on any
mismatch. All aggregates derive from per-recording rows; gates recomputed against B0 in-run.
