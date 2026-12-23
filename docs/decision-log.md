# Decision Log

## D-4.2-1: Portable elaboration/simulation parameter checks (2026-12-23)

- Decision: dual guard per invalid parameter class — generate-branch `$error("CHECKFAIL_<CLASS>")`
  (Verilator + Yosys elaboration abort) plus `` `ifndef SYNTHESIS `` initial `$display`+`$fatal(1)`
  (Icarus runtime abort). Constant tokens, no format args, because Yosys does not expand `%0d`.
- Alternatives rejected: single `$fatal` initial block (Verilator lint-only would not fire it);
  generate-only `$error` (Icarus never fires it); `translate_off` comments (Yosys 0.52 emits a
  legacy-comment warning; `ifndef SYNTHESIS` is cleaner).
- Evidence: probes 12–24 in log/phase-4.2/probes/, final behavior verified for all 8 invalid
  classes in all three tools (scripts/test-parameters.py, exit 0).

## D-4.2-2: ENERGY_W demoted from parameter to localparam (2026-12-23)

- Decision: `ENERGY_W` becomes a derived localparam (`2*SAMPLE_W-1`), `frame_energy` port uses
  the derived width. Closes F8 (two independent parameter sources that could disagree).
- Trade-off: callers can no longer widen `frame_energy` via override; acceptable because the
  16-bit fixed-point profile is fixed by the spec, and the Phase 3.1 review classified the
  override as a misuse hazard, not a feature.

## D-4.2-3: Hysteresis equality semantics kept legal (2026-12-23)

- Decision: `OFFSET_THRESH == ONSET_THRESH` remains legal (documented no-hysteresis band);
  only strict reversal is rejected. Matches `docs/interfaces.md` and the Python model.

## D-5-1: Dataset selection (2026-12-23)

- Decision: LibriSpeech dev-clean (CC BY 4.0, MD5-verified) as speech positives; MUSAN
  (CC BY 4.0) as noise/music negatives and free-speech extra positives. Common Voice deferred
  (account + click-through terms); DEMAND left unverified (Zenodo API 403 this run).
- Rationale: no registration, no click-through, attribution-compatible, direct download.

## D-5-2: Ground truth approximation for LibriSpeech (2026-12-23)

- Decision: RMS floor `SILENCE_RMS=20` LSB on the 16 ms frame grid defines speech vs silence
  within LibriSpeech utterances; documented as an approximation (no word timestamps).
- Risk: intra-utterance pauses below the floor are labeled silence; leading/trailing silence
  handled correctly. MUSAN noise/music is all-negative ground truth.

## D-5-3: Common evaluation grid (2026-12-23)

- Decision: 16 ms grid (the hardware frame at 16 kHz). WebRTC VAD runs 30 ms windows with
  10 ms hop; decisions are majority-vote resampled onto the 16 ms grid. Documented adapter;
  no claim of frame-identical comparison; hardware profile unchanged.

## D-6-1: Selected candidate architecture (2026-12-23)

- Decision: smoothed-ZCR + energy-modulation-gated energy VAD (zcr_max=122, ema_shift=6,
  mod_shift=3, onset=1,000,000, offset=250,000, 3/5 confirmation).
- Evidence: dev ablation and held-out test evaluation (`analysis/benchmark/results/candidate-*`).
- Trade-off: music-only FA/h 223k -> 17.6k, clean F1 0.9965 -> 0.9912, 0 dB mixed F1 0.8705.
- Caveat: small corpus, music-only non-speech; re-evaluate with MUSAN noise before RTL sign-off.
