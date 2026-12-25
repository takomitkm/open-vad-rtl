# Phase 10B.2 — Ground-Truth Reconstruction & Audit (EVAL-2 fix)

Date: 2026-12-25. New corpus generator `analysis/datasets/prepare_corpus_v2.py` writes a
separate staging tree `~/workspace/_openvad_mig/datasets/prepared-v2/` (2,240 npy + manifest).
The v1 staging (`prepared/`) and all historical results are untouched.

## 1. Root-cause trace (facts, measured 2026-12-25)

Why were all mixed ground-truth labels 1?

1. v1 `prepare_corpus.py` computed mixed GT as `ground_truth_speech(x)` of the CLEAN utterance
   before mixing (mixing only changes audio, not labels), and that function labels a frame
   speech iff `frame_rms > SILENCE_RMS = 20` LSB (absolute).
2. Measured on the 80 dev/test clean utterances: minimum frame RMS across ALL utterances =
   **182.4 LSB** (≫ 20). Frames below 100 LSB: 0%; below 8% of the utterance median: 0%.
   The absolute floor therefore NEVER fires → `speech_fraction = 1.000` for every clean and
   every mixed entry (v1 manifest confirms exactly that).
3. Cause is corpus construction, not a code slip alone: LibriSpeech dev-clean is tightly
   segmented read speech; per-utterance RMS variation is small (median/p10 spread 1.2–31.8 dB,
   median 4.0 dB) and leading/trailing silence was removed at segmentation time (lead median 0
   frames even at generous relative thresholds).

## 2. v2 labeling method (reproducible; no fabricated boundaries)

Per utterance (frame grid 256 samples @16 kHz):

1. `active0 = frame_rms >= 0.25 * median(frame_rms)` (utterance-RELATIVE; constant
   `ACT_REL = 0.25`).
2. Fill idle gaps ≤ `ACT_MERGE_GAP = 5` frames (OFFSET_FRAMES; jitter tolerance).
3. Remove active runs < `ACT_MIN_RUN = 3` frames (ONSET_FRAMES; sub-confirmation events are
   not labelable targets).
4. Degenerate results are FLAGGED in the manifest (`label_flags.degenerate_all_one /
   degenerate_all_zero`), never silently relabeled. All-zero-label utterances are excluded
   from mixed construction; all-one ones are kept for frame metrics but counted as
   "pause-free" in this audit.
5. Mixed files are built CONSTRUCTIVELY: full noise/music track covers the timeline; speech is
   injected at a recorded offset (`mix.speech_offset`, lead/tail 2.0 s each, 250 frames). The
   lead and tail regions are **pure non-speech by construction** (noise only; speech gain is
   zero there) — an exact boundary, independent of any detector or heuristic.

Selection policy (speakers/files), SNR set {20,10,5,0} dB, mixing math (per-frame power SNR,
clipping counter), and split hashes are IDENTICAL to v1 (verified: clean ids/splits match v1
exactly, dev=611/test=509). The 0.25×median threshold was chosen from dev-split diagnostics
only; it is a labeling method, not an algorithm parameter, and was not tuned against any
detector score.

## 3. Label-quality audit (results-v2 manifest, measured)

| Split | Condition | n | speech_frac p10/p50/p90 | segments/rec (median) | seg len frames min/med/max | all-one | all-zero | guaranteed non-speech frames/rec (median) |
|---|---|---:|---|---:|---|---:|---:|---:|
| dev | clean | 44 | 0.78/1.00/1.00 | 1 | 3/157/1749 | 26 | 0 | 0 (median) |
| test | clean | 36 | 0.97/1.00/1.00 | 1 | 9/253/972 | 31 | 0 | 0 (median) |
| dev/test | noise-only | 109/91 | 0/0/0 | 0 | — | 0 | all | 524/702 |
| dev/test | music-only | 106/94 | 0/0/0 | 0 | — | 0 | all | 14429/13775 |
| dev | noise20/10/5/0, music0 | 44 each | 0.43/0.69/0.83 | 1 | 3/157/1749 | 0 | 0 | ≥250 (constructed) |
| test | noise20/10/5/0, music0 | 36 each | 0.36/0.59/0.76 | 1 | 9/253/972 | 0 | 0 | ≥250 (constructed) |

Checks performed (not just "script exit 0"):

- Clean ids and dev/test split assignments identical to v1: **match** (44/36, same ids).
- Mixed: 640/640 entries carry `non_speech_guaranteed`, recorded `speech_offset`, lead=tail=2.0 s;
  evaluated non-speech frames per mixed recording ≥ 240 in 640/640 (median 250 = 125+125
  boundary frames + detected pauses). all-one mixed: 0.
- No label-anomaly samples beyond the flagged pause-free clean set (57/80 all-one; documented
  corpus property, visible in `label_flags`).
- File tails: frames use floor(len/256); the remainder (<256 samples) is dropped consistently
  for audio and labels (no partial-frame labels).

## 4. Honest limitations that remain

1. **The activity labels are still a derived heuristic**, not word-level truth. The 0.25×
   median threshold defines "pause" only when intra-utterance energy drops ≥ 12 dB below the
   utterance median; soft pauses are missed. 71% of clean files (57/80) contain no detectable
   pause at all — precision on the CLEAN condition therefore remains structurally easy and is
   NOT the place to judge false alarms.
2. Mixed-condition non-speech is concentrated in the 2×2 s lead/tail (plus detected pauses):
   precision/FPR measured there is valid but bounded (~250 non-speech frames/rec); the
   speech-window interior has noise mixed in and cannot yield pure FP samples at 0 dB.
3. Noise/music-only (pure FP territory) remains the main false-activation evidence, now with
   correct event accounting + stuck-on views (see methodology doc).
4. For a decisive algorithm comparison, a corpus with real utterance boundaries (e.g.
   continuous conversations with timestamped segments) should be added later — recorded as a
   gap, not assumed away here.

## 5. Reproduce

```bash
export LD_LIBRARY_PATH=~/workspace/_openvad_mig/python312/lib
cd ~/workspace/open-vad-rtl
tools/venv/bin/python analysis/datasets/prepare_corpus_v2.py
# audit tables above were produced from prepared-v2/manifest.jsonl + per-file label stats
```

Artifacts: `prepared-v2/manifest.jsonl` (+ sha256), `analysis/datasets/prepare_corpus_v2.py`.
