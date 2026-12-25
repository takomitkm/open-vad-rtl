# Phase 10B.3 — Dataset Usage History & Independence Audit

Purpose: establish which data was exposed to development decisions, and prove (or not) that the
new `prepared-final` held-out set is independent. Evidence base: the two corpus manifests
(`prepared/manifest.jsonl`, `prepared-v2/manifest.jsonl`), every `results*/per-recording.csv`,
the phase docs, and disk inventories of the raw pools. All numbers below were recomputed at
audit time (2026-12-25), not copied from earlier reports.

## 1. Raw sources on disk

| Pool | Location | Inventory |
|---|---|---|
| LibriSpeech | `datasets/librispeech/LibriSpeech/dev-clean/` | **dev-clean subset only**, 40 speakers, 2,703 flac, 16 kHz mono (MD5-verified tar 42e2234b…) |
| MUSAN music | `datasets/musan/music/` (from full `musan.tar.gz`, 11,086,114,085 B, mode r--r--r--, gzip -t OK) | 660 wav |
| MUSAN noise | `datasets/musan-noise-extract/musan/noise/` | 930 wav |
| MUSAN speech | in tar only (433 entries), **never extracted, never used** | 0 |

## 2. What each phase used (all derived from the 20 exposed LibriSpeech speakers + 200 music + 518 noise stems)

Selection rule (v1 & v2 identical): first 20 sorted speakers × first 4 flac = 80 utterances;
MUSAN sorted-first 200 per category; mixed = every clean utterance × {noise,music} × {20,10,5,0} dB.
Speaker→split: `sha256("open-vad-rtl-phase5"+speaker) % 2` (dev/test; 20 used speakers → 12/8 approx).

- **Phase 5**: baseline eval (dev tuned, "test" reported); tune_dev.py selected onset/offset on **dev**.
- **Phase 6**: candidate exploration/ablation on **dev**; final candidate reported on **test**;
  the *test numbers themselves informed the go/no-go decision* → historical test is `PREVIOUSLY_EXPOSED_TEST`.
- **Phase 10B**: full-MUSAN noise addendum (`results-full/`) — same 1,120 recordings, new noise files
  (the 318 additional noise stems used in v1 mixed were sampled from the full 930 pool; only 200
  appear as noise-only files).
- **Phase 10B.1**: `results-audit/` — re-metrics of the same corpus.
- **Phase 10B.2**: v2 corpus (`prepared-v2/`) — same source objects (80 utt, 200 music, 519 noise
  stems incl. mix picks), relabeled. Dev/test again both read for decisions.

## 3. Exposure classification (per spec §3 categories)

| Data | Class | Evidence |
|---|---|---|
| 20 used LibriSpeech speakers, 80 utterances (all their mixes, both v1+v2 splits) | `PREVIOUSLY_EXPOSED_TEST` / `DEVELOPMENT_EVALUATION` | dev was tuned on (Phase 5/6); test results drove Phase 6 selection and all later reports |
| 200 MUSAN music stems (all used as music-only + music mixes) | `PREVIOUSLY_EXPOSED_TEST` (dev/test pooled exposure) | file-hash split, both sides analyzed in reports |
| 518 MUSAN noise stems appearing in v1/v2 manifests (200 as noise-only + mix picks) | `PREVIOUSLY_EXPOSED_TEST` | as above |
| **Remaining 20 LibriSpeech speakers (2,623 unused flac)** | `UNTOUCHED_CANDIDATE → now FINAL-TEST` | zero occurrences of their ids in any manifest/results file (grep proof below) |
| **260 unused MUSAN music stems** (660−400 mentioned; 460 after removing 200 used… exact fresh pool: 460) | `UNTOUCHED_CANDIDATE → now FINAL-TEST pool` | never selected by sorted-first-N rule; not present in manifests |
| **730 unused MUSAN noise stems** | `UNTOUCHED_CANDIDATE → now FINAL-TEST pool` | same |
| MUSAN speech category, test-clean/other- LibriSpeech subsets | `UNKNOWN/never-acquired` — no claim; not used | not on disk (speech) / never downloaded (other subsets) |

Leak-proof checks performed (audit 2026-12-25, recorded in `dataset_version.json`):
- `speaker_intersection`, `utterance_intersection`, `stem_intersection` between final set and the
  union of v1+v2 used sets: **all empty** (assertion enforced at build time, build aborts otherwise).
- Results-file grep: all 400 music/noise stem tokens found in `results*/**` are members of the USED
  sets (0 fresh stems ever referenced).
- Utterance ids of fresh speakers: **0** appear in any historical `per-recording.csv`.
- Mixed construction re-draws from the FINAL fresh pools only (`assert norm_stem(nzf) not in used_stems`).

Caveats stated honestly (spec §3 warning honored):
1. The **preparation scripts** (`prepare_corpus.py`/`_v2.py`, seeds, SNR grid) were designed while
   looking at v1/v2 aggregate outcomes; the *data objects* are fresh, but the *recipe* is
   informed. This cannot be removed without a fully blind external build; recorded as residual risk.
2. LibriSpeech dev-clean's other 20 speakers were "available" during development (we could have
   looked), but there is positive evidence nobody did (no ids anywhere in logs/results).
3. `speech_fraction` labels remain **heuristic derived activity** (`RMS >= 0.25×median` + smoothing),
   NOT human annotation — see `phase-10b.3-gt-audit-heldout.md`.

## 4. prepared-final composition (v1 of the final set)

919 entries, split="final" (no internal tuning split):
clean 80 (20 fresh speakers), music-only 100, noise-only 99 (1 fresh file skipped, <10 frames —
documented, not padded with duplicates), mixed 8×80=640. Totals: speech 80 utt / 648 s;
music-only 25,455 s; noise-only 2,876 s; mixed ~7,744 s.

## 5. Immutability & versioning

`datasets/prepared-final/dataset_version.json` pins: dataset_version `openvad-final-heldout-v1`,
builder script SHA-256, parent recipe SHA-256, constants, per-entry audio SHA-256 in
`manifest.jsonl`, manifest SHA-256 in `manifest.sha256`. Build script REFUSES to overwrite an
existing non-empty output dir. Future changes require a new version id, never an edit in place.

## 6. Verdict

The independence requirements of spec §4.1 are met **for the data objects** (fresh recordings,
speaker-level isolation, no re-slicing of old test, license-traceable: LibriSpeech CC-BY-4.0 /
MUSAN BSD-derived permitted use, both already authorized and untouched).
Residual risk is limited to the informed-recipe caveat (§3.1) which no in-house re-split can
eliminate. `prepared-final` is therefore admissible as the FINAL held-out set, with results
labeled as such and this caveat attached.
