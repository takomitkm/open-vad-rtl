# Phase 10B.4R — Decision & Final Status

**Phase verdict: `PASS — DATA PIPELINE REPAIRED AND BASELINE REVALIDATED`**

(Phase 10B.4R only; no Hybrid design, no Phase 10C, final heldout NOT run.)

## Answers to the required questions

1. **Is the loader sample-exact?** YES. `analysis/datasets/audio_io.py` decodes PCM_16 with
   `sf.read(dtype="int16")` directly; 27 unit checks pass, including sample-by-sample equality
   (`np.array_equal`) with `sf.read(dtype="int16")`, extremes −32768/32767, random, FLAC/WAV,
   NPY round-trip, and a DATA-1 regression (12712 stays 12712). `load_source()` single-read SHA
   equals the file hash. See `phase-10b.4r-loader-validation.md`.
2. **Was every audio read path audited?** YES. Raw sources are 100% PCM_16/16 kHz/mono
   (2703 flac + 660 music + 930 noise, 0 errors). The only read/scale path was the four copies
   of the buggy `load_mono16k`; every evaluation script consumes `.npy` only. No other scaling,
   resampling, or stereo conversion exists. See `phase-10b.4r-ingestion-audit.md`.
3. **Which historical corpora were rebuilt?** ALL FOUR roles, into new dirs:
   `prepared-v3` (v1/v2 objects), `prepared-v3-heldout-v1`, `prepared-v3-dev`,
   `prepared-v3-heldout-v2` (sealed). Object-set checks vs legacy manifests: identical ids and
   identical mixed noise_source/noise_start, 0 mismatches. Per-entry source SHA-256 + loader
   version recorded. See `phase-10b.4r-data-rebuild.md`.
4. **Which historical results are invalidated?** Everything audio-driven from Phase 5–10B.3
   (v1/v2 results, candidate research/tuning, sampling experiment, GT audits, heldout-v1
   evaluation, 10B.3 adoption decision) plus the pre-fix `results-hybrid-10b.4` evidence.
   Marked `INVALIDATED_FOR_AUDIO-DRIVEN_PERFORMANCE_EVIDENCE`; kept read-only. RTL/model
   hashes, bit-exact/formal/synth/X-prop/param checks remain valid (content-independent).
5. **Is the ground truth reliable enough for algorithm evaluation?** It is **heuristic**
   (derived energy-activity, not human annotation), now re-derived on corrected audio: clean
   speech_fraction p50 0.79–0.81, all-one 0–6/80 (was 52–58/80 on corrupted audio), 640/640
   mixed lead/tail exact, GT byte-identical across the 8 SNR variants of each utterance,
   0 anomalies below 0.5. Sufficient for comparative dev evaluation with the heuristic caveat
   stated; not sufficient to claim human-grade GT. See `phase-10b.4r-ground-truth-audit.md`.
6. **Baseline's real performance on correct data?** First valid measurement (dev, 919 files):
   clean frame recall 0.8423 / precision 0.9767 / F1 0.8964 / FPR 0.0892; event precision
   0.7059 / recall 0.8777 / F1 0.7460, 887 event FP/h; mixed event recall 0.47–0.62, event F1
   0.52–0.57, event FA 75–995/h; music-only stuck-on 67/100 (longest FA median 130 s, worst
   962 s), noise-only stuck-on 60/99, FPR 0.96/0.71. Much worse than the pre-DATA-1 numbers said
   — those were measured on corrupted audio. Full table: `phase-10b.4r-baseline-results.md`.
   Parameters were frozen and not tuned.
7. **Advanced's real performance on correct data?** On corrected audio the frozen advanced
   candidate is **effectively identical to the baseline** (same TP events 1161 vs 1161;
   FP events 2768 vs 2766; identical clean/music metrics, 1-event-scale noise deltas): the
   ZCR gate (zcr_max 122, chosen on corrupted audio where ZCR≈127) never fires on real audio
   whose clean/music ZCR medians are 4–12 and noise 92. It neither helps nor hurts; its old
   parameter set is an artefact of DATA-1. `phase-10b.4r-advanced-results.md`.
8. **Is there enough independent final heldout data?** YES, with documented caveats:
   `prepared-v3-heldout-v2` (openvad-v3-heldout-v2-v1, manifest `25e6dd39…`, 919 entries, 10
   speakers, 32,457 s) is SEALED and never evaluated; speaker/utterance/stem intersections with
   dev and historical v3 = 0/0/0. Caveats: music stems are only jamendo/rfm (consumed families
   excluded); the speaker identity pool overlaps the consumed/invalidated old heldout-v1 (the
   only remaining 20 speakers), dev and heldout-v2 themselves are disjoint. Seal:
   `phase-10b.4r-heldout-seal.md`.
9. **Is Hybrid research worth starting?** **Yes — but only as fresh work on corrected data.**
   The corrected-audio baseline shows large, real failure modes to target: stuck-on on
   music/noise (longest false activation up to 962 s), very high event FA in mixed noise
   (464–995/h) and pure noise/music (236–523/h), mixed event recall 0.47–0.62, clean event F1
   0.75 / long-tailed onset latency. The old ZCR-gate parameterisation is void (see #7) — a
   Hybrid must re-derive features/thresholds from scratch on v3-dev. No Hybrid work was done
   here; no new gate thresholds were set. Any candidate admission should use fresh
   pre-registered gates on a new dev round, with heldout-v2 untouched.
10. **Unresolved limitations:** heuristic GT (not human annotation); dev-only evidence (no
    final acceptance yet); single music-source family (jamendo/rfm) in the remaining splits;
    old heldout-v1 speaker-identity overlap caveat; historical results remain invalidated
    (not deleted); the old `prepare_corpus*.py`/`build_*.py` scripts still contain the buggy
    loader by design (kept as evidence; must not be reused for builds); no product sampling-rate
    decision (16 kHz = evaluation baseline only); ASIC ELEC-1/PWR-1 unchanged.

## What was done in this phase (summary)

- Fixed loader + 27-check unit tests (PASS) → `loader-validation.md`, `ingestion-audit.md`.
- Rebuilt 4 corpora (new dirs) with correct audio; object-set & provenance checks (PASS);
  legacy dirs untouched, QUARANTINED.
- GT re-audit of all rebuilt corpora (PASS; `audit-*.json`).
- New protocol `protocol-10b.4r-v1`, spec SHA `b1fbb33a…`, frozen before the runs.
- Dev re-evaluation: baseline + advanced (2 × 919 rows), outputs `results-v3-dev/`.
- Sealed final heldout `prepared-v3-heldout-v2`; never evaluated.
- Regression re-check: run-tests.sh exit 0 (lint 0, TB PASS, cocotb 7/7, synth 2148 cells
  0 warnings), formal vad_formal PASSED / vad_formal_bad FAILED (required), parameter tests
  0-fail, xprop PASS; frozen source hashes match the 10B.3 freeze doc; no RTL/model/ASIC change.
- Heldout-v2 not run. Hybrid not started. Phase 10C not started.
