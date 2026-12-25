# Phase 10B.4 — BLOCKER: audio loader corruption in ALL prepared corpora

Status: **STOP — reported before any Hybrid design, tuning, or held-out evaluation.**
Date: 2026-12-25 · base commit `c4cced0` · branch `cloud/eda-bootstrap`.
Phase verdict: **INCONCLUSIVE — DATA OR GROUND-TRUTH LIMITATION.**

## 1. What was found

While profiling the NEW dev split (`prepared-hybrid-dev`) for the Hybrid design (energy / ZCR
feature statistics), the numbers were implausible: clean-speech frame energy p50 ≈ 3.5e8 and
per-frame ZCR p50 ≈ 123–127 in every condition (clean, noise, music). Both equal the values of
**uniform random 16-bit data** (RMS ≈ 18,900; E ≈ 3.6e8; ZCR ≈ 127.5). That led to finding the
root cause in the corpus builder.

## 2. Root cause

Every corpus builder reads audio with `sf.read(path, dtype="int32")` and then applies a
**wrong normalization**:

    audio, sr = sf.read(path, dtype="int32")        # PCM_16 left-aligned: sample16 << 16
    a = audio.astype(np.float64)
    if np.max(np.abs(a)) > 32768:
        a = a / 256.0                                # WRONG: should be / 65536 (or >> 16)
    return a.astype(np.int16)                        # 2^16 wrap -> only low 8 bits of sample survive

`soundfile` returns 16-bit PCM left-aligned in int32 (`i32 = i16 << 16`, verified:
`i32 >> 16 == sf.read(dtype='int16')` exactly). Dividing by 256 leaves values 256× too large;
`astype(np.int16)` then wraps modulo 2^16. Verified bit-exact on full files:

    stored_npy == ((i16.astype(int64) * 256) % 65536).astype(uint16).view(int16)

i.e. the stored waveform keeps only the **low 8 bits of each sample**, shifted into the high byte.

The wrong comment in `analysis/datasets/prepare_corpus.py:44` even acknowledges the
left-alignment but still divides by 256 ("Normalize to int16 range"), and the Phase 10B.1 audit
repeated the same assumption in `docs/phase-10b.1-evaluation-integrity.md` ("soundfile int32
left-alignment normalized (÷256 if max>32768)") — so the earlier audit did not catch it.

## 3. Scope — EVERY prepared corpus since Phase 5 is affected

All source files are PCM_16 16 kHz (LibriSpeech flac, MUSAN music/noise wav — checked with
`soundfile.info().subtype`), and the same loader is used by every builder:

| Builder | Output corpus | affected |
|---|---|---|
| `analysis/datasets/prepare_corpus.py` (Phase 5, v1) | `prepared/` | YES |
| `analysis/datasets/prepare_corpus_v2.py` (10B.2) | `prepared-v2/` | YES |
| `analysis/datasets/build_final_testset.py` (10B.3) | `prepared-final/` (heldout-v1) | YES |
| `analysis/datasets/build_hybrid_splits.py` (10B.4, imports loader above) | `prepared-hybrid-dev/`, `prepared-holdout-v2/` | YES |

Verification (exact source file for each id; `wrap_match` means stored == wrap(i16*256) over the
entire array):

| corpus | cond | stored len | wrap_match | stored RMS | true RMS | frame-RMS env corr |
|---|---|---:|---|---:|---:|---:|
| prepared | clean | 93680 | True | 17148.8 | 2029.6 | +0.566 |
| prepared | music-only | 4767488 | True | 18795.8 | 6256.3 | +0.351 |
| prepared | noise-only | 282368 | True | 18819.4 | 10295.6 | +0.201 |
| prepared-v2 | clean | 93440 | True | 17166.1 | 2029.6 | +0.566 |
| prepared-final | clean | 33280 | True | 13692.3 | 2834.9 | +0.609 |
| prepared-final | music-only | 2618368 | True | 18602.9 | 1224.5 | +0.156 |
| prepared-final | noise-only | 140032 | True | 17217.2 | 1886.9 | +0.196 |
| prepared-hybrid-dev | clean | 70400 | True | 17627.5 | 2318.4 | +0.515 |
| prepared-hybrid-dev | music-only | 3178496 | True | 18918.9 | 13147.8 | +0.003 |
| prepared-holdout-v2 | clean | 111616 | True | (same pattern) | — | — |

Derived ground-truth labels also inherit the distortion (they are computed from this audio):
on 8 random clean files of heldout-v1, `derive_activity` on the stored audio agrees with
`derive_activity` on the TRUE audio only **0.828** of frames on average (0.74–0.90); the
"all-one" label rate, `speech_fraction` distributions, lead/tail boundaries (mixed) and every
metric computed in Phases 5–10B.3 are properties of this corrupted signal.

## 4. What this does and does not invalidate

**Invalidated (audio-driven evidence):**
- All Phase 5/6/10B/10B.1/10B.2/10B.3 evaluation results, tuning, threshold selection
  (`frozen-params.json`), research (ZCR features, candidate parameters), sampling-rate
  experiment, ground-truth audits, heldout-v1 evaluation, the 10B.3 baseline/advanced/WebRTC
  numbers and the algorithm adoption decision derived from them.
- The Phase 10B.4 dev feature exploration done minutes before this report
  (`explore-features.json` / `explore-baseline.json`; kept as evidence, marked QUARANTINED).

**NOT invalidated:**
- RTL / Python model sources and their SHA-256 freeze; model↔RTL bit-exactness (cocotb
  differential), parameter boundary tests, formal proofs, X-prop, synthesis — these are
  content-independent properties of the fixed-point design (verified on synthetic patterns
  and on whatever audio was fed).
- Raw source archives (dev-clean.tar.gz md5 42e2234b…, musan.tar.gz intact) — the source data is
  fine and needs no re-download.
- File identity / speaker / utterance / stem isolation audit and the split assignment itself
  (identity-level, independent of sample values). The split definition in
  `docs/phase-10b.4-data-split.md` and `build_hybrid_splits.py` can be reused after fixing the
  loader; the built `.npy` corpora are **QUARANTINED** and must be rebuilt with a new version
  id (see §6).
- The 10B.3 heldout-v1 was NOT modified (frozen). Its evaluation evidence is invalid though.

## 5. Why the stop conditions apply

- Spec §6: "如果标签质量不足以支持可靠的验收判断，停止并报告" — labels were derived from
  corrupted audio; the gate evaluation would be meaningless.
- Continuing to design/tune a Hybrid on this audio would build on a false foundation (thresholds
  1e6 / 250k, ZCR 122, stuck-on counts etc. all describe detector behavior on a scrambled signal,
  not on speech/noise/music).
- Remediation requires decisions that belong to the user (which corpora to rebuild, how to treat
  the "frozen" heldout-v1 and all historical results, whether the 10B.3 freeze/decisions stand).
  Per the phase spec I did not modify heldout-v1, the frozen baseline, the protocol, the gates,
  or historical results, and did not unseal/run heldout-v2.

## 6. Remediation options (user decision required)

**Fix (one-line, verified equivalent):** read `sf.read(path, dtype="int16")`, or `(i32 >> 16)`
/ `i32 / 65536.0` then `astype(int16)`. (No resampling / source change involved.)

- **Option A (recommended, full redo):** fix the loader in a NEW builder version, rebuild ALL
  corpora as NEW version ids (prepared-v3 / ho-v1-v2-equivalent etc. — never in place), re-derive
  labels and re-audit, then re-run the baselines and all evaluations. This invalidates Phase
  10B.3's heldout results; a fresh "final" evaluation on true audio would be needed.
- **Option B (limited):** fix + rebuild only the new dev split (and rebuild the sealed
  heldout-v2 from its pool before any use). heldout-v1 and history stay as-is but remain
  invalid as evidence; gates would be assessed on the rebuilt dev only.
- **Option C:** user supplies a different audio ingestion path/format (e.g. pre-normalized 16-bit
  PCM corpora with provenance). No new dataset/license was introduced here.

## 7. What was done in this phase before the stop

- §0 state verified: branch `cloud/eda-bootstrap`, HEAD `c4cced0`, origin in sync, worktree clean,
  baseline hashes match the freeze doc.
- §1 pool audit: usable speaker-isolated remaining flac = **1,314** (not 2,623 — the 2,623 figure
  included 1,309 flac of the 20 already-exposed speakers); remaining fresh music 360, noise 631.
  dev / heldout-v2 splits built with documented salt + isolation proof (all cross-sets empty;
  only speaker-identity overlap with the consumed heldout-v1, documented).
- §1.2: heldout-v2 marked SEALED (never evaluated).
- §3: NOT started — blocked by this finding. No Hybrid candidate, no parameter search, no RTL.
- Docs written: `phase-10b.4-data-split.md` (amended QUARANTINED banner),
  `phase-10b.4-heldout-v2-seal.md` (amended QUARANTINED), this blocker report.
- New code: `analysis/datasets/build_hybrid_splits.py`, `analysis/benchmark/hybrid_explore.py`
  (the exploration that exposed the issue; its outputs are marked pre-fix evidence only).

## 8. Reproduce the check

    tools/venv/bin/python - <<'PY'
    import soundfile as sf, numpy as np
    p = ".../LibriSpeech/dev-clean/84/121123/84-121123-0000.flac"
    i32, _ = sf.read(p, dtype="int32"); i16, _ = sf.read(p, dtype="int16")
    assert np.array_equal(i32.astype(np.int64) >> 16, i16.astype(np.int64))   # left-aligned <<16
    stored = np.load(".../prepared-final/libri_84-121123-0000.npy")
    wrap = ((i16.astype(np.int64) * 256) % 65536).astype(np.uint16).view(np.int16)
    assert np.array_equal(stored, wrap[:len(stored)])                         # the bug, bit exact
    print("RMS stored", np.sqrt((stored.astype(float) ** 2).mean()), "true",
          np.sqrt((i16.astype(float) ** 2).mean()))
    PY
