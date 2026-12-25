# Phase 10B.5 — Ground-Truth Independent Reasonableness Review (v3-dev)

Scope: heuristic `derived-energy-activity` GT of `prepared-v3-dev` checked against the **correct
raw PCM_16 sources** (loader `audio_io pcm16-direct-v1`). No GT was modified in this phase.
Evidence: `results-10b.5-diagnostics/diagnostics.json` (`gt_structure`, `mechanism`), per-file
timeline dumps in `worst-clean-onset.csv`, plus structural checks already run in 10B.4R
(`audit-prepared-v3-dev.json`: 0 integrity violations, lead/tail all-zero 640/640, GT byte-identical
across the 8 SNR variants of every utterance).

## 1. Structure checks (all conditions)

| check | result | interpretation |
|---|---|---|
| mixed lead/tail (125 frames each) all-zero | 640/640, re-verified | exact by construction — the anchor for lead-noise diagnostics |
| speech_offset placement | manifest `mix.speech_offset` = lead = 32000 samples = 2.000 s, every entry | relative timing correct; SNR variants share the same speech window and byte-identical GT (no misalignment between variants) |
| all-zero clean files | 0 | no empty/invalid audio passed the ≥10-frame filter |
| all-one clean files | 1/80 (flagged `degenerate_all_one`) | tightly-segmented chapter; acceptable, flagged |
| activity segments per clean utterance | p50 3, p90 8, max 15 | matches LibriSpeech chapter structure (pauses between sentences/groups) |
| first GT run position | p10 11, p50 26, p90 36 frames (176–576 ms) | leading silence detected where present; rule never starts speech at frame 0 by accident |
| weak-band (active frames with RMS in [0.25,0.35)×median) | 4.76% of active frames | only ~5% of labelled speech is threshold-marginal → weak-speech erasure is bounded |
| raw-vs-smoothed delta | mean 0.064, max 0.131 | gap-fill/min-run edits a modest fraction near boundaries |

## 2. Spot checks against true audio (representative classes)

- **Clean / weak onset / low-energy start** (`worst-clean-onset.csv`): the 12 worst-latency events
  carry the 10 frame energies preceding GT onset — the GT starts where RMS ≥ 0.25×median and the
  audio audibly ramps from ~20–90k energy units. The GT onset sits at the true beginning of
  phonation; it is EARLY relative to loudness (60/80 recordings' first GT frame is below the
  detector's absolute 1e6 threshold). Effect: inflates apparent onset latency; conservative, not
  wrong — recorded as a bias direction for metric interpretation.
- **Noise-only** (99 files): all-zero labels are category-level (MUSAN noise); no speech content
  expected. Lead-region energies measured (84% of mixed-lead frames ≥ OFFSET_T) confirm the
  material is loud noise, not silence — consistent with the class-A findings in mixed analysis.
- **Music-only** (100 files): all-zero labels assume no speech in jamendo/rfm tracks. **These two
  families are vocal-heavy internet-radio/creative-commons music; sung speech is NOT labelled.**
  The baseline's 235.9 music event FA/h cannot be attributed purely to detector error — part of
  the GT is optimistic. Residual limitation, not a fixable rule; flagged for interpretation.
- **Baseline worst false-activation samples** (music-only, longest FA 962 s): activation windows
  coincide with high-energy sustained music frames (energy p50 357M ≫ OFFSET_T 250k in 95.7% of
  music frames) — the detector never releases on loud steady material; labels are silent.
- **Baseline worst missed samples** (clean, fn 46 events total): mostly the short tail segments
  < 3 frames dropped (`gt_too_short_dropped`) or weak-band segments; consistent with §1 rates.

## 3. Bugs vs limitations

- **No GT construction bug found**: offsets, frame alignment, per-variant sharing, provenance,
  degenerate flags all verify against raw PCM.
- **Limitations (heuristic, must stay in every table):**
  1. energy-based activity ≠ linguistic speech (singing/beatboxing in music unlabelled; whispers
     below 0.25×median under-labelled; loud non-speech transients over-labelled within windows);
  2. boundaries ±1 frame + smoothing; onset conservative-early (systematic, direction known);
  3. event segmentation of the GT (~3.9/utterance) drives the capacity-1 recall ceiling —
     a different "session-level" GT definition would change event metrics by design.
  None may be changed to flatter a detector (spec §5). Fixing 1–3 properly requires external
  alignment or human labels → out of scope, recorded as a standing limitation.

## 4. Verdict

GT is **adequate for comparative, diagnostic dev evaluation** on corrected audio, with the three
limitations above explicitly carried; it is **not** human ground truth and no result in this or
future phases may present it as such. No dataset version bump needed (no build bug found).
