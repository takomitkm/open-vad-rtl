# Phase 10B.1 — Sampling-Rate and Endpoint Consistency Audit (Part B)

Date: 2026-12-23. No parameters were changed. This audit maps the actual sample-rate and
timing semantics of every component and checks they are mutually consistent.

## Reference files audited

- `rtl/pdm_frontend.sv`, `rtl/pcm_vad.sv`, `rtl/pcm_vad_adv.sv`
- `model/pdm_cic_model.py`, `model/pcm_vad_model.py`, `model/candidate_vad.py`
- `analysis/datasets/prepare_corpus.py`, `analysis/benchmark/run_benchmark*.py`,
  `analysis/benchmark/run_candidates.py`

## Per-component sampling-rate facts

| Component | Declared rate | Derivation | Frame | Frame duration |
|---|---|---|---:|---:|
| PDM frontend (`rtl/pdm_frontend.sv`) | output = `pdm_clk/DECIM_RATIO` | external `pdm_clk`, default `R=128` | — | — |
| PDM model (`pdm_cic_model.py`) | same (R default 128) | docstring | — | — |
| Baseline VAD RTL (`pcm_vad.sv`) | `FRAME_LEN=256` samples/frame; sample rate set by input cadence | `sample_valid` handshake | 256 | depends on input rate |
| Advanced VAD RTL (`pcm_vad_adv.sv`) | `FRAME_LEN=256` | same | 256 | same |
| Baseline model (`pcm_vad_model.py`) | `frame_len=256`, `shift=8` | `E=sum(x²)>>8` | 256 | — |
| Candidate model (`candidate_vad.py`) | `FRAME_LEN=256`, `SHIFT=8` | same | 256 | — |
| Evaluation (`run_benchmark*.py`) | **hard `SR = 16000`**, `FRAME=256` | frame = 256/16000 = 16 ms | 256 | **16 ms** |

### Frame/endpoint durations (computed)

| Input rate | Frame | Onset confirm (3 frames) | Offset confirm (5 frames) | EMA time-const (shift 6 ≈ 64 frames) |
|---|---:|---:|---:|---:|
| 16 kHz (eval + PDM 2.048 MHz/R128) | 16.0 ms | 48.0 ms | 80.0 ms | ~1024 ms |
| 8 kHz (master-prompt initial PCM target) | 32.0 ms | 96.0 ms | 160.0 ms | ~2048 ms |

## PDM profile check (the three cases the audit requires)

| Profile | PCM output rate | `pdm_clk` period | Startup settle (4 outputs) |
|---|---:|---:|---:|
| 2.048 MHz / R=128 | **16.0 kHz** | 488.28125 ns | 250 µs |
| 1.024 MHz / R=128 | **8.0 kHz** | 976.5625 ns | 500 µs |
| 1.024 MHz / R=64 | **16.0 kHz** | 976.5625 ns | 250 µs |

All three are arithmetically correct for the default `CIC_ORDER=3`. The RTL `SHIFT =
CIC_ORDER*log2(R) − 15` and `CIC_W = 2 + CIC_ORDER*log2(R)` scale automatically with R, so
`R=64` (SHIFT=3) and `R=128` (SHIFT=6) both saturate 16-bit PCM correctly (verified against
`pdm_cic_model.py` bit-exact in Phase 8).

## Consistency findings

1. **RTL ↔ Python model ↔ evaluation are mutually consistent at 16 kHz.** All use
   `FRAME_LEN=256` and `>>8` energy; the evaluation pins `SR=16000`, matching the PDM 2.048
   MHz/R128 profile (16 kHz PCM). RTL behavior is sample-rate-agnostic (it counts 256 accepted
   samples per frame regardless of the real-time rate), so "16 ms" vs "32 ms" frame duration is
   purely an input-cadence assumption, not an RTL constant.

2. **Documented target vs evaluation rate mismatch (semantic, not a bug).** The master prompt
   states the PCM detector "initially targets 8 kHz sample rate" (32 ms frames), while the
   evaluation and the PDM default profile both run at **16 kHz** (16 ms frames). Consequences:
   - Onset/offset *real-time* latencies are 2× larger at 8 kHz (96/160 ms) than at 16 kHz
     (48/80 ms); the thresholds themselves (energy units) are rate-independent because they
     compare mean-square per sample, not per unit time.
   - The advanced candidate's ZCR feature is **sample-count** based (sign changes per 256-sample
     frame), NOT per-second; a frame at 8 kHz contains the same 256 samples but spans 32 ms, so
     the *number* of zero crossings per frame is unchanged for the same signal, but the
     zcr_max=122 threshold was tuned on 16 kHz data. Re-tuning would be needed for 8 kHz.
   - **No mismatch was corrected** (out of audit scope); flagged for Phase 10C: decide the
     product rate (8 vs 16 kHz) and, if 8 kHz, re-validate thresholds and recompute
     real-time endpoint budgets.

3. **`candidate_vad.py` vs evaluation predictor consistency.** `run_benchmark_full` /
   `run_audit_eval` compute the candidate via `run_candidates.candidate_predict` (vectorized
   int, `>>8`, arithmetic-shift EMA). Phase 6/7 verified bit-exactness against
   `CandidateVad.process_frame` over 2,027 frames and Phase 7 RTL over 4 cocotb tests. The
   `_decide(int(e))` shortcut used for `pcm-default` matches `PcmVadModel.push`'s energy
   (same `>>shift`), but note: `push()` also tracks `_acc`/`_idx` sample cadence — the audit
   calls `_decide` directly per precomputed frame energy, which is equivalent only because
   every prepared file supplies full valid frames (no sample_valid gaps in evaluation). RTL and
   the golden `push()` path handle gaps; evaluation inputs are gap-free, so the shortcut is
   valid there and was flagged in Phase 7 docs.

4. **RTL sample-valid cadence.** Baseline/advanced RTL advance `idx` only on `sample_valid`
   high; evaluation feeds contiguous frames (valid always 1). If a real PDM→VAD integration
   drops samples (`pcm_valid` gaps), frame energy is still over 256 *accepted* samples but real
   frame duration stretches; not exercised in evaluation. Documented for Phase 10C integration.

5. **Hangover/segment duration.** The design has no hangover beyond OFFSET_FRAMES confirmation
   (5 frames = 80 ms @16 kHz). Endpoint pre/post-roll (300/200 ms) lives in the host model
   (`analysis/endpoint/endpoint_model.py`), not the ASIC; durations there are in samples at
   16 kHz (`pre_roll=4800`, `post_roll=3200`), consistent with 16 kHz. At 8 kHz those sample
   counts would be 600/400 ms real-time — another 8-vs-16 kHz scaling dependency to fix at
   product-rate decision time.

## Net conclusion

RTL, Python models, and the evaluation pipeline are **internally consistent at 16 kHz** and
bit-exact where verified. The single systematic issue is the **8 kHz (documented target) vs
16 kHz (evaluated) sample-rate assumption**, which doubles real-time frame/endpoint durations
and makes the energy thresholds rate-safe but the ZCR threshold and endpoint durations
16 kHz-specific. Flagged for the Phase 10C product-rate decision; no changes made here.
