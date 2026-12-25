# Phase 10B.7 — Mechanism Research Decision

**Verdict: B — PARTIAL MECHANISM EVIDENCE**
(Research-only phase; no frozen object modified; heldout-v2 never opened; exploratory and
confirmation outputs separate and write-once.)

## 0. What ran

- Models: `cand10b7_models.py` (M1 adaptive floor / M2 dual criteria / M3 hangover-release +
  refractory / M4 modulation gate; static special case == frozen PcmVadModel **0 mismatches**
  on real energies; tests 16/16 incl. latch-release, pause-absorb, refractory, determinism,
  clamp invariants).
- Metrics: `research_metrics_10b7.py` (RM-10b.7-v1, additive; tests 14/14; latch detector gets
  **zero onset credit** by construction).
- Experiments: exploratory half of v3-dev (452 recs, 38 configs) → shortlist frozen →
  confirmation on full 919 recs, 12 configs (`results-10b.7-mechanism-research/`,
  `confirmation-shortlist.json` with code/RM SHA-256 recorded BEFORE the confirmation run).
  Research gates RG1–RG7 (PROVISIONAL, spec §7) evaluated on both stages
  (`gate_report.json`): **no config passes all gates — in either stage** (exploratory and
  confirmation verdicts agree; phase discipline kept: shortlist frozen before confirmation,
  no post-hoc tuning).

## 1. Which mechanism improved which failure mode (confirmation numbers)

| mechanism | F1 weak onset | F2 background start | F3/F4 latch | F5 fragment | cost |
|---|---|---|---|---|---|
| M2static (dual static 1M/65k) | partial (clean pre 0.17, credit 0.776) | ✗ | ✗ (music stuck 81) | ✓ | none |
| M1 adaptive floor alone | ✗ (onset 1M clamp kept) | ✗ (FA explodes) | **✓ stuck 67→4/60→29** | ✗ frag 0.52 | FA/h 3–7× (1722/1311) |
| M3 hangover alone (static pair 1M/250k) | — | ✓ (clean FA 887→**0**) | ✗ (67→**88/100**) | **✓ 0.31→0.01** | overhang up; never releases |
| M1+M3 (E-M1M3) | ✗ | ✓✓ (clean FA 887→**73.4**, pre 0.40) | partial (67→**25**, 60→41) | ✓✓ (0.31→**0.081**) | FA on pure bg still 494/662 |
| M4 mod gate (static base) | ✗ (credit 0.575) | ✓ (FA 236→**182.7**, 523→**296.6**; stuck unchanged 67/59) | ✗ | ✓ | coverage clean 0.58 |
| M1+M3+M4 (exploratory only, vs E-M1H16 exploratory) | — | clean FA 55.9→83.8, pre 0.399→0.326 | music FA 485→416, noise 667→502, stuck unchanged | frag similar | coverage clean 0.95→0.78 |

Headline honest reads:
1. **M1 works on the latch axis** (F3): music stuck 67→3–4/100, noise 60→24–29 — floor rise
   under sustained loud background defeats the latch, confirming the 10B.6 temporal hypothesis
   direction (relative level, not absolute). But in LISTENING it *fires more* (FA/h ×3–7): the
   floor ratchets to speech level after real speech and then the k_on multiple isn't enough —
   speech-absorption-in-listening (the spec's named hazard) is exactly what the grid hit.
2. **M3 works on fragmentation and clean FA** (F5/F2-clean): clean event FA/h 887→0–73,
   fragmentation 0.31→0.01–0.08, coverage up 0.84→0.94–0.96 — hangover absorbs the intersegment
   GT dips that B0 was churning through. Alone it worsens music stuck (88): hangover without a
   level-releaser just delays exit. **M1+M3 combined keeps BOTH gains** (clean FA 73, stuck
   music 25/noise 41) while mixed recall stays low (pre_active dominates, §3).
3. **M4 (modulation) helps only on pure backgrounds** (music FA 236→183, noise 523→297) and
   costs clean coverage (0.84→0.58) — per-frame modulation at these thresholds is too weak a
   discriminator (matches 10B.7 feature finding: frame-level d1 AUC 0.63 vs recording-level 0.81).
   It does NOT fix pre-onset activation.
4. **F2 (lead/background false start) remains unsolved by all energy/modulation variants**:
   mixed pre_active rates 0.44–1.0 everywhere; the 2 s lead at 5–20 dB is genuinely loud —
   energy-relative evidence alone cannot reject it; only the refractory/M4 levers move it slightly.

## 2. Why RG1/RG3 still fail for every config (structural, not tuning)

RG1 (pre_active ≤0.20) + RG3 (onset credit ≥0.75) on mixed require *both* hearing speech through
a loud lead *and* starting at/after the GT onset — impossible for ANY energy-monotone criterion
when lead energy ≥ speech energy (10B.6 ladder: music lead frames 94–98% ≥250k; speech p50 1.1M
≈ music p50 24M is *lower*). This is now measured, not assumed: it is a **task-definition**
limitation of the current mixed construction (2 s full-lead + level-overlapping background),
which the decision carries forward as a design input, not a gate to weaken.

## 3. Stability / overfitting checks (spec §4/§6)

- Exploratory→confirmation: ranking structure and every gate outcome identical (no flips);
  improvements are not half-subset artefacts.
- Per-recording std of event recall (recomputed from per-recording.csv): candidates 0.32–0.34,
  B0 0.344 — every config FAILS RG7 (≤0.25); the dispersion is intrinsic to the mixed
  construction (1–6 GT events per recording make per-recording recall discrete), not tuning noise.
  Reported honestly rather than hidden; p10/p50/p90 bands are in aggregate.csv.
- Cross-SNR: M1 variants degrade smoothly with SNR (no cliff); M3 hangover benefits flat.
- Neighbour sensitivity: M1 floor-dynamics grid points (f2/f3/f4 × shifts × k) behave alike
  (±1 grid step changes FA/h ≤25%) — no knife-edge tuning; unlike B0's offset cliff (10B.6).

## 4. GT-limited conclusions (spec §2.5 / §6 Q6)

- music-only FA figures count sung/tonal content as false by category label; M1's big FA
  increases on music-only are partly *real speech-like material* — INDECIDABLE without frame
  labels; do not quote as regression alone (stuck/longest-FA are the decision-safe axes).
- clean "FA" (1005/h B0) is dominated by GT-vs-energy boundary effects (10B.5 weak-band 5%);
  M3's zero is partly hangover absorbing real pauses — coverage rose, so acceptable, but the
  absolute FA drop magnitude is label-flattering.

## 5. Next-phase candidate (what I would take forward) and open risks (spec §6 Q7)

**Candidate for 10B.8 (independent implementation + heldout acceptance later): M1+M3 hybrid**
(`E-M1M3` form: adaptive floor tau 8/32 s + k_on 4x/k_sus 2x + hangover 16) — it is the only
configuration family that simultaneously: halves stuck-on (67→25 music), kills clean event FA
(887→73), removes fragmentation (0.31→0.08), keeps coverage (0.94) and is stable.
**Required changes before it can pass research gates:**
(a) listening-side floor must be a MIN/tracker that speech does NOT ratchet (fix F2-FA explosion:
e.g. floor only rises in non-speech candidate windows, or two-rate floor with a longer listening
tau and a speech-state freeze on rise); (b) onset needs a *second evidence dimension* for loud
leads (periodicity/ac from recording-level AUC 0.98 music fact; or spectral flatness — NOT high
ZCR); (c) mixed pre-onset problem partly belongs to GT/task design (a "speech session" GT or
lead-shortening is a protocol-version question, recorded for user decision, not applied).

Risks: modulation gate as-is hurts weak speech; adaptive floor needs the min-tracker variant or
it self-converts to F2; hangover length trades overhang latency (214-frame p90 on E-M3 —
audio-buffer cost pre/post-roll unchanged, host ring already sized 300 ms).

## 6. Hardware (docs/phase-10b.7-hardware-feasibility.md)

M1+M3(+tuned k) ≈ +~120–170 FFs, 2 constant-k shift-add networks, no DSP/division, same frame
cadence; M4 as-is adds a 32-bit ring + ema (~40 FFs) — all RTL-trivial vs the 2148-cell baseline;
bit-exact ladder (lint→differential→cocotb→formal w/ negative control→synth) required in the
implementation phase; Python floats not used inside the FSM (integer Q8 only).

## 7. Verdicts recap (spec §9)

1. M1 fixes F3/F4 latch (stuck 67→4) but currently at F2 cost; M3 fixes F5 + clean FA; M1+M3
   keeps both gains.
2. Weak-onset vs background-start conflict NOT resolved by energy-family evidence alone (§2:
   level overlap is physical in this mixed construction).
3. Music/noise latch: solved in principle (adaptive floor), demonstrated (stuck→25/41; even
   M1-alone →3–4/24), but FA trade must be fixed with the min-tracker listening floor.
4. New fragmentation/misses: M1 alone fragments (0.52) and misses (credit clean 0.89 kept but
   FA×3); M4 alone costs coverage. M1+M3 introduced no new failure classes.
5. Stable across recordings/SNRs/expl↔conf (§3).
6. GT limits: sung music & clean boundary labels (§4).
7. Candidate: M1+M3 refined → Phase 10B.8 implementation + gate-fix protocol iteration.
8. Hardware: cheap; risks are algorithmic, not structural.

**B — PARTIAL MECHANISM EVIDENCE**: mechanisms demonstrably move the failure axes (first real
movement since 10B.4R), but no configuration passes the full research gate set; a refined M1
(listening min-tracker) + M3 (hangover) + a second onset-evidence dimension is the justified
continuation. No heldout run, no RTL change, no gate relaxation performed here.
