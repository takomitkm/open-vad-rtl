# WebRTC VAD — C implementation audit (Open VAD RTL, Phase 1)
Independent hardware research engineer audit of the **underlying C implementation** of the WebRTC Voice Activity Detector (VAD), not the Python wrapper. Scope: hardware-mapping feasibility (Phase 1), license/attribution exposure, and the "RTCVAD" terminology question.
Evidence labels: `[src]` source-code fact (file+line) · `[doc]` documentation claim (comment/README/API header) · `[calc]` derived calculation (arithmetic shown) · `[inf]` inference · `[unres]` unresolved.
## 1. Sources read, and the revisions they correspond to
Primary source: the **vendored** C tree inside `py-webrtcvad` (self-contained and buildable); upstream used only to date it.
| Source | Path read | Revision |
|---|---|---|
| py-webrtcvad wrapper + vendored WebRTC C | `cbits/webrtc/common_audio/vad/*.c,.h`, `cbits/pywebrtcvad.c`, `webrtcvad.py` | master tip `e283ca41df3a84b0e87fb1f5cb9b21580a286b09` (2021-02-15, "Merge pull request #67 from CAIQT/master"); fetched via `codeload.github.com/wiseman/py-webrtcvad/tar.gz/refs/heads/master` (195176 B) [src] |
| Upstream mirror (`webrtc.googlesource.com` unreachable: curl HTTP timeout) | `github.com/webrtc-mirror/webrtc`, `common_audio/vad/*` | `raw.githubusercontent.com/webrtc-mirror/webrtc/main/...` for current state; `cdn.jsdelivr.net/gh/webrtc-mirror/webrtc@<sha>/common_audio/vad/<file>` for dated snapshots [src] |
Files read (vendored line counts as read): `vad_core.c` 685, `vad_core.h` 114, `vad_filterbank.c` 329, `vad_filterbank.h` 45, `vad_gmm.c` 82, `vad_gmm.h` 39, `vad_sp.c` 176, `vad_sp.h` 54, `include/webrtc_vad.h` 87, `webrtc_vad.c` 115, `cbits/pywebrtcvad.c` 168, `webrtcvad.py` 31 [src].
### 1.1 Which upstream revision is vendored? (token-level triage)
Method `[calc]`: strip block/line comments and `#include` lines, drop the `webrtc/` prefix, collapse whitespace, compare strings (`python3 /tmp/sa-a132e0bd4977-cmp.py`, script retained in `/tmp`).
| Vendored file | 2018-07-25 | 2019-10-17 | 2021-07-27 | mirror `main` |
|---|---|---|---|---|
| `vad_core.c` | EQUAL | EQUAL | EQUAL | DIFF |
| `vad_core.h` | EQUAL | EQUAL | EQUAL | DIFF |
| `vad_filterbank.c` | EQUAL | EQUAL | EQUAL | DIFF |
| `vad_filterbank.h` | EQUAL | EQUAL | EQUAL | EQUAL |
| `vad_gmm.c` | EQUAL | EQUAL | EQUAL | DIFF |
| `vad_gmm.h` | EQUAL | EQUAL | EQUAL | EQUAL |
| `vad_sp.c` | **DIFF** | EQUAL | EQUAL | DIFF |
| `vad_sp.h` | EQUAL | EQUAL | EQUAL | EQUAL |
| `webrtc_vad.c` | EQUAL | **DIFF** | **DIFF** | DIFF |
| `include/webrtc_vad.h` | EQUAL | EQUAL | EQUAL | EQUAL |
Snapshot commits (verified by re-fetch / commits API this turn): `a12c42a6b2d9…` (2018-07-25), `4970670c78ef…` (2019-10-17, "Avoid reading outside of memory in WebRtcVad_FindMinimum"), `96315752d249…` (2021-07-27). Mirror `main` HEAD read earlier: `3710345e71ad…` (2026-01-13); `vad_core.c` last touched by `c940dba16ab8` (2025-01-09, "Format the rest of C files in the repo") [src].
Only two real differences were found, and they date the vendored copy [src]:
* `vad_sp.c` vendored has `for (j = i; j < 15; j++)` (L82) where the 2018-07-25 snapshot has `j < 16` — the vendored file contains the later upstream bounds fix.
* `webrtc_vad.c` vendored still calls `WebRtcSpl_Init();` inside `WebRtcVad_Create()` (L27); upstream removed that call in `225842ced8b6` (2019-06-28, "Initialize signal processing function pointers statically"), so this file is the pre-2019-06-28 state.
`[inf]` The vendored set is a *mixed* vintage: `vad_sp.c` carries a 2019-10-17 fix while `webrtc_vad.c` is still the 2018-07-25 text; the other files were byte-stable upstream across 2018-07-25 → 2021-07-27 and cannot be dated more precisely by content. `[unres]` The exact vendored upstream commit is unresolved; evidence brackets it to "copied at or before the 2021-02-15 py-webrtcvad tip, `vad_sp.c` refreshed after 2019-10-17, `webrtc_vad.c` never refreshed". All line references below are to the vendored copy as read.
## 2. Filtering
### 2.1 Decimation to 8 kHz (the only resampling in the 8/16/32 kHz paths)
`WebRtcVad_Downsampling()` — `vad_sp.c` L25–53 [src]. Two all-pass sections in one loop, `in_length/2` iterations, `kAllPassCoefsQ13[2] = {5243, 1392}` (Q13; 0.64 / 0.17, L19) [src]:
`tmp16_1 = (tmp32_1 >> 1) + ((5243 * in) >> 14); tmp32_1 = in - ((5243 * tmp16_1) >> 12);` then the same pair with 1392 for the lower branch, `out[n] = tmp16_1 + tmp16_2`. Both `int32_t` states live in the instance [src].
`WebRtcVad_CalcVad16khz()` calls it once (`vad_core.c` L655–670); `WebRtcVad_CalcVad32khz()` calls it twice (32→16 into `speechWB[480]`, 16→8 into `speechNB[240]`, L632–653) [src].
### 2.2 48 kHz path — a real 4-stage decimation chain
`WebRtcVad_CalcVad48khz()` (`vad_core.c` L607–630) resamples **per 10 ms block** (480 → `kFrameLen10ms8khz` = 80) through `WebRtcSpl_Resample48khzTo8khz()` (`resample_48khz.c` L103–127) [src]: 48→24 (`DownBy2ShortToInt`), 24→24 low-pass (`LPBy2IntToInt`), 24→16 polyphase (`Resample48khzTo32khz`), 16→8 (`DownBy2IntToShort`). Tables: `kResampleAllpass[2][3] = {{821,6110,12382},{3050,9368,15063}}` (`resample_by_2_internal.c` L21–24), `kCoefficients48To32[2][8]`, `kCoefficients32To24[3][8]` (`resample_fractional.c` L21–31) [src]. Resampler state `WebRtcSpl_State48khzTo8khz` = **160 bytes** (`sizeof`, compiled this turn) = 40 `int32_t` [calc].
### 2.3 Split filter (filter-bank front end)
`SplitFilter()` — `vad_filterbank.c` L118–139 [src]: one all-pass on even samples (high-pass output, `kAllPassCoefsQ15[0]` = 20972 ≈ 0.64 Q15) and one on odd samples (low-pass, `kAllPassCoefsQ15[1]` = 5571 ≈ 0.17 Q15, L26), then `hp -= lp; lp += old_hp` (L134–138) so the pair is a complementary split with decimation by 2. `AllPassFilter()` L81–105 keeps `int32_t` state in Q(-1): `state32 = filter_state << 16; tmp32 = state32 + coef*in; tmp16 = tmp32 >> 16; state32 = (in << 14) - coef*tmp16; state32 <<= 1;` [src].
### 2.4 High-pass filter (removes 0–80 Hz from the lowest band)
`HighPassFilter()` — `vad_filterbank.c` L39–70, applied once per frame at L323 to the 0–250 Hz branch [src]. `kHpZeroCoefs[3] = {6631, -13262, 6631}`, `kHpPoleCoefs[3] = {16384, -7756, 5620}` (Q14, L21–22); per sample 2 numerator + 2 denominator multiplications and one `>>14` on the state [src]. `[doc]` Comment L31–32 states an 80 Hz cut-off "if the data is sampled at 500 Hz"; the lowest-band buffer is indeed at 500 Hz in the 8 kHz core domain.
## 3. Feature extraction
### 3.1 Per-band log energy
`LogOfEnergy()` — `vad_filterbank.c` L152–241 [src]: `WebRtcSpl_Energy()` (sum of squares with a common shift, `energy.c` L20–39) → normalise to 15 bits (`normalizing_rshifts = 17 − NormU32`) → `log2_energy = kLogEnergyIntPart (14336 = 14 in Q10) + ((energy & 0x3FFF) >> 4)` → `log_energy = ((24660 * log2_energy) >> 19) + ((tot_rshifts * 24660) >> 9)` (Q4; `kLogConst = 24660 = 160·log10(2)` in Q9, L17) → clamp at 0 → add the band offset `kOffsetVector[6] = {368,368,272,176,176,176}` (L29) [src]. `[doc]` `vad_filterbank.h` L21–32 describes these as "log10(energy in frequency band)" values.
### 3.2 The "spectral difference feature" — not present
`[src]` No spectral-difference/delta feature, no FFT, no windowing, no zero-crossing rate exists in the vendored VAD tree (grep over the five VAD `.c` files and the used signal-processing files for `float`/`double` also returns nothing). The only cross-band statistic is the **spectrum-weighted sum of per-band log-likelihood ratios** (`kSpectrumWeight[6] = {6,8,10,12,14,16}`, `vad_core.c` L20, applied L239–240) [src]. `[unres]` A brief that expects a "spectral difference feature" would be implementing something other than this revision; third-party descriptions of WebRTC VAD are demonstrably wrong on this (they claim pre-emphasis, a Hamming window, FFT spectral centroid and zero-crossing rate — secondary write-ups, not used as sources for this audit).
### 3.3 Per-frame feature chain (exact order, 10 ms @16 kHz → 80 samples at 8 kHz)
`WebRtcVad_CalculateFeatures()` — `vad_filterbank.c` L243–329 [src]:
| Step (line) | Operation | Buffer length |
|---|---|---|
| L266–267 | split at 2000 Hz | 80 in → 40/40 |
| L274–275 | split at 3000 Hz (upper) | 40 in → 20/20 |
| L280 / L283 | `features[5]` 3000–4000 Hz / `features[4]` 2000–3000 Hz | 20 / 20 |
| L291–292 | split at 1000 Hz (lower) | 40 in → 20/20 |
| L296 | `features[3]` 1000–2000 Hz | 20 |
| L303–304 | split at 500 Hz | 20 in → 10/10 |
| L308 | `features[2]` 500–1000 Hz | 10 |
| L315–316 | split at 250 Hz | 10 in → 5/5 |
| L320 | `features[1]` 250–500 Hz | 5 |
| L323 | high-pass 80 Hz on the lowest branch | 5 |
| L326 | `features[0]` 80–250 Hz | 5 |
`total_energy` (the indicator passed to `GmmProbability`) accumulates across these six calls while it is still `<= kMinEnergy` (L228–240) [src].
## 4. Frequency bands (six bands; per-sample-rate definition)
`[src]` Band edges are fixed in the 8 kHz domain (Nyquist 4 kHz) and identical for all input rates, because every rate is decimated to 8 kHz first:
| Feature | Band | Origin | Offset |
|---|---|---|---|
| `features[0]` | 80–250 Hz | high-pass of the 0–250 Hz branch | 368 |
| `features[1]` | 250–500 Hz | 250 Hz split, upper | 368 |
| `features[2]` | 500–1000 Hz | 500 Hz split, upper | 272 |
| `features[3]` | 1000–2000 Hz | 1000 Hz split, upper | 176 |
| `features[4]` | 2000–3000 Hz | 3000 Hz split, lower | 176 |
| `features[5]` | 3000–4000 Hz | 3000 Hz split, upper | 176 |
`[doc]` `vad_filterbank.h` L21–32 lists exactly these six bands. Per-rate definition [src]: 8 kHz direct; 16 kHz ×1 decimation; 32 kHz ×2 (32→16→8); 48 kHz polyphase chain (48→24→24→16→8). So there is **one** band definition and the rate only changes decimation depth. `[doc]` `include/webrtc_vad.h` L62/L75 documents rates "8000, 16000, or 32000 Hz" only, while the code also accepts 48000 (`kValidRates[] = {8000,16000,32000,48000}`, `webrtc_vad.c` L20; `ValidRateAndFrameLength` L92–115) — an out-of-date API comment [src].
## 5. GMM classification
### 5.1 Structure — 6 channels × 2 Gaussians = 12 model entries (not 32)
`[src]` `vad_core.h` L20–23: `kNumChannels = 6`, `kNumGaussians = 2`, `kTableSize = kNumChannels * kNumGaussians = 12`, `kMinEnergy = 10`. Model tables therefore hold **12 entries each**: `kNoiseDataWeights` (L37–38), `kSpeechDataWeights` (L40–41), `kNoiseDataMeans` (L43–44), `kSpeechDataMeans` (L46–48), `kNoiseDataStds` (L49–50), `kSpeechDataStds` (L53–54), all Q7 [src]. `[unres]` The brief's "32-entry mean/variance tables" / "32-mode structure" do **not** match this revision: no 32-entry table exists (the only 16-element structures are `index_vector[16*6]` and `low_value_vector[16*6]`, `vad_core.h` L38–39, the per-band minimum trackers). Whether "32" refers to another implementation, an older G.729B-style layout, or a misreading is unresolved; it must not be carried into the RTL design as a fact.
### 5.2 Decision rule (`GmmProbability()`, `vad_core.c` L133–488) [src]
1. Per-frame thresholds selected by `frame_length` (80 → index 0, 160 → index 1, else index 2) at L157–173.
2. Gate `if (total_power > kMinEnergy)` (L175): below it, detection **and** model update are skipped.
3. Per channel, per Gaussian (L187–212): evaluate noise and speech densities, multiply by stored weights → Q27 (`noise_probability[k] = kNoiseDataWeights[gaussian] * tmp1_s32`, L201/L210).
4. LLR approximation (L227–235): `shifts_h0 = NormW32(h0_test)`, `shifts_h1 = NormW32(h1_test)`, `log_likelihood_ratio = shifts_h0 - shifts_h1` — a pure exponent difference; the fractional parts `log2(1+b)` are dropped.
5. **Local** decision (L243–245): `if ((log_likelihood_ratio * 4) > individualTest) vadflag = 1;`.
6. **Global** decision (L275): `vadflag |= (sum_log_likelihood_ratios >= totalTest)`, where the sum accumulates `llr * kSpectrumWeight[channel]` (L239–240). `[inf]` The rule is local-OR-global: one strongly speech-like band, or a weighted total, suffices.
### 5.3 "Minimum-probability" logic and guards [src]
| Guard | Line | Effect |
|---|---|---|
| `kMinStd = 384` floor on `ssk`/`nsk` | L61, L375–377, L404–406 | stds can never collapse |
| `kMinimumMean[2] = {640,768}` floor on speech means | L31, L342–344 | speech means cannot drift down |
| `if (h0 > 0) … else ngprvec[channel] = 16384` | L250–261 | if the noise hypothesis has no head-room, the first Gaussian gets all conditional probability |
| `if (h1 > 0) …` (else `sgprvec` stays 0) | L264–271 | mirror case for speech |
| `kMaximumNoise[6]` / `kMaximumSpeech[6]` clamps | L33–34 / L28–29, applied L448–466 | drift ceilings on noise/speech means |
| `kMinimumDifference[6] = {544,544,576,576,576,576}` (Q5) | L25–26, L422–445 | if speech/noise means are too close, push apart by ≈0.8·Δ and ≈0.2·Δ |
| exponent underflow guard `tmp32 < kCompVar (22005)` | `vad_gmm.c` L15, L66–77 | clamps the density exponent path |
| `current_median = 1600` default | `vad_sp.c` L65, L156–160 | default per-band minimum before enough frames are seen |
## 6. Noise adaptation (running mean/variance update)
`[src]` Per channel, once per frame, inside `GmmProbability` (L279–409); an EM-style update driven by the conditional probabilities:
| Quantity | Equation as coded | Line |
|---|---|---|
| noise mean | `delt = (ngprvec[g]*deltaN[g]) >> 11` (Q14); `nmk2 = nmk + ((delt*kNoiseUpdateConst) >> 22)` (Q7) | L305–307 |
| long-term correction | `ndelt = (feature_minimum << 4) - (noise_global_mean >> 6)` (Q8); `nmk3 = nmk2 + ((ndelt*kBackEta) >> 9)` (Q7) | L312–314 |
| noise mean clamp | `[(k+5) << 7, (72 + k - channel) << 7]` | L317–324 |
| speech mean | `delt = (sgprvec[g]*deltaS[g]) >> 11`; `tmp_s16 = (delt*kSpeechUpdateConst) >> 21`; `smk2 = smk + ((tmp_s16+1) >> 1)` | L334–338 |
| speech mean clamp | `[kMinimumMean[k], maxspe + 640]`, `maxspe` initialised 12800 | L341–348 |
| speech std | `ssk += ((DivW32W16(tmp2_s32, ssk*10) + 128) >> 8)` (factor 0.025), floor 384 | L350–378 |
| noise std | `nsk += ((DivW32W16(tmp1_s32, nsk) + 32) >> 6)`, floor 384 | L379–408 |
| feature minimum | `WebRtcVad_FindMinimum()`: 16 smallest values in a 100-frame sliding window per channel, age bookkeeping, smoothing (`kSmoothingDown` = 6553 ≈ 0.2 Q15, `kSmoothingUp` = 32439 ≈ 0.99 Q15); `tmp32 = (alpha+1)*mean_value + (32767-alpha)*current_median + 16384; mean_value = tmp32 >> 15` | `vad_sp.c` L19–21, L58–176 |
Adaptation constants [src]: `kNoiseUpdateConst = 655` (Q15 ≈ 0.02, `vad_core.c` L21), `kSpeechUpdateConst = 6554` (Q15 ≈ 0.2, L22), `kBackEta = 154` (Q8 ≈ 0.6, L23). `[inf]` The noise model adapts ≈10× faster than the speech model, and the long-term correction pulls the noise mean towards the per-band running minimum.
## 7. Fixed-point operations, Q formats, widths
`[src]` All arithmetic is `int16_t`/`int32_t`; no floating point exists in the VAD or the signal-processing files it uses (grep for `float`/`double` returns nothing).
| Element | Q / scale | Line |
|---|---|---|
| spectrum weight | integers 6…16 | `vad_core.c` L20 |
| model means, stds, weights | Q7 | L37–54 |
| `kMinimumDifference` | Q5 | L25–26 |
| `kNoiseUpdateConst` / `kSpeechUpdateConst` | Q15 | L21–22 |
| `kBackEta` | Q8 | L23 |
| feature values | Q4 | `vad_gmm.c` L26 |
| density output; weights product | Q20; Q27 | `vad_gmm.c` L18–20; `vad_core.c` L195–202 |
| conditional probabilities (16384 = 1.0) | Q14 | L255–256, L260, L269–270 |
| `log_energy`; `kLogConst` | Q4; Q9 | `vad_filterbank.c` L205–213; L17 |
| all-pass (split / decimation) | Q15 / Q13 | `vad_filterbank.c` L26; `vad_sp.c` L19 |
| HP coefficients | Q14 | `vad_filterbank.c` L21–22 |
| `inv_std`, `inv_std2`, `delta` | Q10, Q14, Q11 | `vad_gmm.c` L39–56 |
Primitives [src]: `NormW32/NormU32/NormW16` (`spl_inl.h` L129–144), `DivW32W16` (`division_operations.c` L39–49, 32/16 division, `0x7FFFFFFF` guard when the denominator is 0), `WebRtcSpl_Energy` + `GetScalingSquare` (`energy.c` L20–39, `get_scaling_square.c` L20–46). `[doc]` `OverflowingMulS16ByS32ToS32()` (`vad_core.c` L117–120) is documented as an s16×s32→s32 multiply *allowed to overflow* ("It's still undefined behaviour … this just makes UBSan ignore the violation") — an RTL port must decide wrap vs saturate deliberately [inf].
### 7.1 State, stack, ROM (measured / derived)
* Instance: `sizeof(VadInstT)` = **736 bytes** (compiled this turn, gcc 13.3, `-std=c99`, x86-64) [calc]; offsets: `downsampling_filter_states` 4, `state_48_to_8` 20 (160 B), `noise_means` 180, `speech_means` 204, `noise_stds` 228, `speech_stds` 252, `frame_counter` 276, `index_vector` 284 (192 B), `low_value_vector` 476 (192 B), `mean_value` 668, `upper_state` 680, `hp_filter_state` 700 [calc]. `WebRtcVad_Create()` allocates exactly this (`webrtc_vad.c` L25) [src]; padding is compiler-dependent, so 736 B is an upper-bound figure [inf].
* Stack per frame, 48 kHz path (worst case): `tmp_mem[736] int32` 2944 B + `speech_nb[240]` 480 B (`vad_core.c` L611–614) + `hp_120/lp_120/hp_60/lp_60` 720 B (`vad_filterbank.c` L250–251) + `deltaN/deltaS` 48 B → **≈4.2 KB** [calc].
* ROM, VAD-specific `static const` tables: **166 int16 initialisers = 332 bytes** (counted over the five VAD `.c` files) [calc]; adding the used resampling tables (`kResampleAllpass` 6×2 B, `kCoefficients48To32` 16×2 B, `kCoefficients32To24` 24×2 B) plus the 64-byte int8 leading-zero table (`spl_inl.c` L19–24) → **≈488 bytes** (excludes FFT and 44.1 kHz tables the VAD never calls) [calc].
## 8. Aggressiveness modes 0–3
`[src]` `WebRtcVad_set_mode_core()` (`vad_core.c` L548–602) copies **four 3-entry tables** into the instance per mode; nothing else changes (no coefficient, filter or band edge):
| Mode | `over_hang_max_1` | `over_hang_max_2` | `individual` (local) | `total` (global) |
|---|---|---|---|---|
| 0 Quality | {8,4,3} | {14,7,5} | {24,21,24} | {57,48,57} |
| 1 Low bitrate | {8,4,3} | {14,7,5} | {37,32,37} | {100,80,100} |
| 2 Aggressive | {6,3,2} | {9,5,3} | {82,78,82} | {285,260,285} |
| 3 Very aggressive | {6,3,2} | {9,5,3} | {94,94,94} | {1100,1050,1100} |
Lines L73–91; index 0 = 10 ms, 1 = 20 ms, 2 = 30 ms (selected L157–173). `[doc]` `include/webrtc_vad.h` L44–47: a higher mode is more restrictive about reporting speech, raising precision and the missed-detection rate; py-webrtcvad's README (<https://github.com/wiseman/py-webrtcvad>) states 0 = least aggressive, 3 = most aggressive. `[src]` `pywebrtcvad.c` L41–48 rejects mode < 0 and > 3 (>3 raises `ValueError`); mode 3's local thresholds are flat (94,94,94) whereas modes 0–2 vary with frame length; default mode 0 (`kDefaultMode`, L65, applied L538).
Observed mode effect on real speech (`test-audio.raw`, 45 frames of 10 ms @16 kHz, this turn) [calc]:
| Mode | 10 ms | 20 ms | 30 ms |
|---|---|---|---|
| 0 / 1 | 45/45 (100.0%) / 45/45 (100.0%) | 21/22 (95.5%) / 21/22 (95.5%) | 14/15 (93.3%) / 14/15 (93.3%) |
| 2 | 35/45 (77.8%) | 17/22 (77.3%) | 14/15 (93.3%) |
| 3 | 28/45 (62.2%) | 16/22 (72.7%) | 11/15 (73.3%) |
`[inf]` Modes 0 and 1 are identical on this file: only threshold values differ and the higher LBR thresholds do not flip any frame here.
## 9. Frame durations (10 / 20 / 30 ms)
`[src]` `WebRtcVad_ValidRateAndFrameLength()` (`webrtc_vad.c` L92–115) loops 10/20/30 ms and computes `samples = (rate/1000) * ms`; anything else returns −1. `Process()` dispatches by rate (L74–84) and **flattens the result**: `if (vad > 0) vad = 1;` (L86–88), so the internal hangover-encoded value `2 + over_hang` never reaches the caller [src]. Frame length only drives the threshold index (80/160/else, L157–173) and the 48 kHz block loop `num_10ms_frames = frame_length / 480` (L617–624) [src]. Observed wrapper checks this turn [calc]: `valid_rate_and_frame_length` → `(16000,160) True`, `(16000,320) True`, `(8000,240) True`, `(32000,320) True`, `(48000,480) True`, and `(32000,160) False` — the last case is 160 samples at 32 kHz = 5 ms, which is genuinely invalid, so the wrapper agrees with `WebRtcVad_ValidRateAndFrameLength` here; an invalid length also makes `is_speech` raise the wrapper's `Error` ("Error while processing frame"), while 10 ms @32 kHz (320 samples) and 10 ms @48 kHz (480 samples) of digital silence return `False`.
## 10. Hangover — verified to live inside the core VAD
`[src]` The core GMM VAD **does** contain hangover, in `GmmProbability()` at `vad_core.c` L471–486, executed after the decision and **outside** the `total_power > kMinEnergy` gate, so it also runs on frames whose model update was skipped:
`if (!vadflag) { if (self->over_hang > 0) { vadflag = 2 + self->over_hang; self->over_hang--; } self->num_of_speech = 0; } else { self->num_of_speech++; if (self->num_of_speech > kMaxSpeechFrames) { self->num_of_speech = kMaxSpeechFrames; self->over_hang = overhead2; } else { self->over_hang = overhead1; } }` (`kMaxSpeechFrames = 6`, L59) [src].
`[inf]` Hangover is "armed" to `overhead1` after the first speech frame and to `overhead2` once more than 6 consecutive speech frames are counted; the internal `2 + over_hang` code is collapsed to 1 by `webrtc_vad.c` L86–88 [src].
Empirical confirmation (this turn, synthetic 1 kHz sine burst then digital silence, 16 kHz) [calc] — trailing speech frames reported after the signal ends:
| Frame / signal length | Mode 0 | Mode 1 | Mode 2 | Mode 3 | Table value |
|---|---|---|---|---|---|
| 10 ms, ≤6 signal frames | 9 | 9 | 7 | 7 | overhead1 {8,8,6,6} + 1 |
| 10 ms, ≥7 signal frames | 16 | 16 | 10 | 10 | overhead2 {14,14,9,9} + 1..2 |
| 20 ms, ≤6 / ≥7 | 5 / 8 | 5 / 8 | 4 / 6 | 4 / 6 | {4,4,3,3} / {7,7,5,5} + 1 |
| 30 ms, ≤6 / ≥7 | 4 / 6 | 4 / 6 | 3 / 4 | 3 / 4 | {3,3,2,2} / {5,5,3,3} + 1 |
`[calc]` Instrumenting a private copy of the sources (fprintf added to `GmmProbability` and `LogOfEnergy`, extension rebuilt — not part of the deliverable) shows why the counts exceed the table value by one to two frames: the first post-signal frame still carries filter-state energy, passes the `total_power > kMinEnergy` gate and is itself decided speech by the GMM, re-arming the counter before the hangover frames are consumed. Trace excerpt (mode 0, 10 ms, one signal frame): `FRAME 0 total_power=11 gate=1 … -> out=1 oh_after=8`, `FRAME 1 total_power=1791 gate=1 pre_vad=1`, `FRAME 2 total_power=86 gate=1 pre_vad=0 -> out=10`, then `out=9 … out=3` down to `oh_after=0`. `[inf]` Because the all-pass/HP filter states persist, the gate stays open on subsequent digital-silence frames (86 here) — the "energy gate" is not a silence detector once the filters have been excited.
Where hangover is *not*: `[src]` the higher-level WebRTC APM VAD (`modules/audio_processing/vad/voice_activity_detector.cc/.h`, mirror `main`) uses `StandaloneVad` + `PitchBasedVad` and contains no hangover logic (grep for "hang" over the fetched files returns only unrelated identifiers such as `changed`). `StandaloneVad` wraps this same core VAD, so the APM inherits the core's hangover rather than adding its own [inf]. `[unres]` The rest of WebRTC (e.g. `audio_processing_impl.cc`, the voice engine) was not exhaustively searched for smoothing/hangover stages.
## 11. Threshold behaviour (how the global decision is produced)
`[src]` The frame decision is `vadflag = 1` if any band's `4 * llr > individualTest` (local) **or** if `sum(kSpectrumWeight[c] * llr[c]) >= totalTest` (global) (L243–245, L275); `total_power > kMinEnergy (=10)` gates whether any of it is computed (L175). Both test values come from the per-mode/per-frame-length tables in §8 (L157–173) [src]. The energy indicator saturates by construction: once a band has meaningful energy the accumulator is forced above `kMinEnergy` (`*total_energy += kMinEnergy + 1`, `vad_filterbank.c` L228–240) [src].
## 12. Analysis — hardware-suitable vs expensive
Counts below are per frame, derived by enumerating loop multiplicities in the vendored source [calc]; 16 kHz, 10 ms = 160 samples in → 80 at 8 kHz.
| Block | Mults | Divisions | Arithmetic shown |
|---|---|---|---|
| `WebRtcVad_Downsampling` 160→80 | 320 | 0 | 80 iterations × (2 all-passes × 2 mults) = 80 × 4 |
| 5 `SplitFilter` calls (lengths 80,40,40,20,10) | 380 | 0 | 2 × (80+40+40+20+10) = 2 × 190 |
| `HighPassFilter` on 5 samples | 20 | 0 | 4 × 5 |
| 6 `LogOfEnergy` band energies (5+5+10+20+20+20) | 80 | 0 | one square per sample |
| **Subtotal: filtering + features** | **800** | **0** | 320+380+20+80 |
| 12 `GaussianProbability` calls | 60 | 12 | 12 × (1 div + 5 mults) |
| weight products + spectrum weighting + local test | 24 | 0 | 12 + 6 + 6 |
| `ngprvec` / `sgprvec` | 0 | 12 | 2 per channel × 6 |
| 2 `WeightedAverage` per channel | 24 | 0 | 2 per channel × 2 mults × 6 |
| mean update (one branch) | 24 speech / 30 noise | 0 | speech 2 mults/gaussian × 2 × 6; noise adds `kBackEta` |
| std update (one branch) | 36 speech / 24 noise | 12 | speech 3 mults/gaussian × 2 × 6; 1 div per (channel, gaussian) |
| separation step (conditional) | 36 | 0 | 6 per channel × 6 |
| **Subtotal: GMM + adaptation** | **≈162–168** | **36** | speech frame 84+84; noise frame 84+78 |
| **Total per 16 kHz / 10 ms frame** | **≈962–968** | **36** | 800 + 168 / 800 + 162 |
Cross-check [calc]: the GMM body text contains 16 multiplication expressions and 6 `DivW32W16` call sites, each executed 12 or 6 times per frame — consistent with the enumeration.
| Input / frame | Mults per frame | Frames/s | Mults/s |
|---|---|---|---|
| 16 kHz, 10 ms | 968 | 100 | 96,800 |
| 16 kHz, 20 ms | 1,768 | 50 | 88,400 |
| 16 kHz, 30 ms | 2,568 | 33.33 | 85,600 |
| 48 kHz, 10 ms (incl. resampler) | 4,888 | 100 | 488,800 |
Resampler arithmetic (48 kHz, per 10 ms block) [calc]: `240×3×2` (`DownBy2ShortToInt`) + `120×3×2` (`LPBy2IntToInt`) + `80×16` (`Resample48khzTo32khz`) + `80×3×2` (`DownBy2IntToShort`) = 1440 + 720 + 1280 + 480 = **3920** multiplications — the 48 kHz input costs ≈5× the 8 kHz core. `[inf]` The per-frame GMM cost is fixed (12 density evaluations), so shorter frames cost more per second.
| Element | Cost | Verdict |
|---|---|---|
| All filtering (`Downsampling`, `SplitFilter`, `HighPassFilter`) | ≈800 mults/frame (10 ms/16 kHz), `int16 × int16 → int32` with constant coefficients, fixed shift-add structure | **suitable** — constant-coefficient all-pass/FIR network, no divisions, 4–7 states per stage, fully pipelinable |
| `LogOfEnergy` | 1 square per sample + normalisation + constant×log2 (Q9×Q10 >> 19) | **suitable** — one multiplier + shift normaliser, no log table |
| Gaussian density (exp approximation, Q20 out) | 12 evaluations/frame, 5 mults + 1 division each | **suitable except the division** — replace `DivW32W16` by reciprocal-multiply; exp/log2 are multiply+shift only |
| `DivW32W16` sites (36 per frame) | 32/16 integer division with zero-denominator guard | **expensive in naive RTL** — a 32/16 divider dominates area (36 divisions × 100 frames/s = 3.6 k divisions/s at 10 ms frames, independent of sample rate); use a reciprocal LUT or Newton iteration |
| `FindMinimum` (16-value sorted list + age array per channel, 100-frame window) | 6 × (16 comparisons + binary-search insert + occasional 15-element shift), 192 B state | **moderately expensive bookkeeping** — compare/shift only, but the variable-length shift-insert is awkward in a fixed pipeline; small RAM + linear scan is the natural RTL form |
| Model update (weights, means, stds, clamps, separation) | ≈162–168 mults + 36 divisions, many Q shifts, several conditional clamps | **arithmetic suitable, needs control sequencing** — `vadflag`, `diff < kMinimumDifference`, `tmp32 > 0` branches become a small state machine |
| Energy gate `total_power > kMinEnergy` | one comparator | **cheap, but not a silence detector** (§10) — after excitation it stays open, so it cannot serve as a power-down signal |
| Instance state | 736 B total, no dynamic allocation after `Create` | **fits on-chip** — one block RAM, no external memory |
| ROM | ≈332 B VAD tables; ≈488 B with the used resampling/CLZ tables | **trivial** |
| Sample-rate support | 8 kHz direct; 16 kHz ×1; 32 kHz ×2; 48 kHz 4-stage polyphase (+3920 mults/10 ms) | **decide up front** — the 48 kHz chain is 4× the 8 kHz core filter cost and needs 160 B of resampler state |
`[inf]` Overall: a small fixed-point GMM classifier over six filter-bank energies — everything except the 32/16 divisions and the minimum-tracking bookkeeping maps cleanly to a modest datapath (order 1 k 16×16 multipliers and a few kbit of state); no transcendentals, no FFT, no floating point, no dynamic memory.
## 13. License and attribution
`[src]` Two licenses apply, because the C VAD is vendored WebRTC code:
| Component | License | File read |
|---|---|---|
| WebRTC VAD C sources (`cbits/webrtc/**`) | BSD 3-clause, "Copyright (c) 2011, The WebRTC project authors. All rights reserved.", plus the patent grant | `LICENSE` (1511 B) and `PATENTS` (1388 B) in the WebRTC source root; the same grant is summarised in every source header ("Use of this source code is governed by a BSD-style license … an additional intellectual property rights grant can be found in the file PATENTS", e.g. `include/webrtc_vad.h` L1–9) |
| py-webrtcvad wrapper (`webrtcvad.py`, `cbits/pywebrtcvad.c`) | MIT License, "Copyright (c) 2016 John Wiseman" | `LICENSE` L1–21, followed by the restated WebRTC BSD 3-clause for `cbits/webrtc/` (L23–55; 55 lines total) |
`[src]` `setup.py` declares `license='MIT'` (L63) while the GitHub API reports `license: Other / NOASSERTION` for the repository — the repository metadata is inconsistent with the `LICENSE` file, which is the authoritative text. `[doc]` py-webrtcvad's changelog line "2.0.9 … Added WebRTC license" (repository changelog, <https://github.com/wiseman/py-webrtcvad>) records that the WebRTC licence text was added deliberately.
Obligations if code or tables are reused or adapted [src] (licence conditions, not legal advice):
1. **BSD 3-clause (WebRTC):** source redistributions must retain the copyright notice, conditions and disclaimer; binary redistributions (which an RTL/bitstream delivery normally is) must reproduce them "in the documentation and/or other materials provided with the distribution"; neither Google's name nor contributor names may endorse derived products without permission. There is **no requirement to publish** derivative source code.
2. **Patent grant (`PATENTS`):** Google grants a perpetual, worldwide, non-exclusive, royalty-free, irrevocable (subject to its stated termination clause) patent licence to make/use/sell/import implementations of the WebRTC code package — a reason to keep the WebRTC notices and PATENTS text alongside a hardware implementation that ports the algorithm [inf].
3. **MIT (py-webrtcvad):** if the wrapper is copied, the copyright and permission notices must be included in all copies or substantial portions.
4. Practical consequence [inf]: re-deriving the algorithm in RTL is the cleanest path; if coefficient tables or code structure are ported verbatim, keep a NOTICE with the WebRTC BSD 3-clause text, the AUTHORS/PATENTS pointers and the py-webrtcvad MIT notice for any wrapper code used, and state that the port is not endorsed by Google (satisfying clause 3).
## 14. Does "RTCVAD" mean WebRTC VAD?
`[src]` Evidence collected this turn: GitHub repository search for `RTCVAD` → `total_count = 4`, all four WebRTC-VAD-named projects and none named exactly "RTCVAD" (`dbklim/WebRTCVAD_Wrapper`, `leohuang2013/WebRTCVADSegmentation`, `jarnoharno/WebRTCVAD.jl`, `max264h/WebRTCVadDemo`). PyPI `/simple/rtcvad/` → HTTP 404. npm search `text=rtcvad` → `total 0` (the npm package `webrtcvad` exists: WebRTC VAD bindings). crates.io `q=rtcvad` returned `total 0` in an earlier call this session; the re-run returned a non-JSON response [unres]. Web search for `RTCVAD` returns no standalone project of that name: results are WebRTC-VAD documentation and bindings (`docs.rs/wavekat-vad`, "WebRtcVad … backed by Google's WebRTC VAD" (<https://docs.rs/wavekat-vad>); the `pkg.go.dev/.../go-webrtcvad` package page; py-webrtcvad README <https://github.com/wiseman/py-webrtcvad>) plus secondary write-ups that misdescribe the algorithm (not used as sources here).
`[inf]` Conclusion: **"RTCVAD" is not an established separate project**; the most plausible reading is shorthand/typo for "WebRTC VAD" or the `webrtcvad` package (RTC = the RTC in WebRTC), which is what this audit inspected. `[unres]` No authoritative naming source defines "RTCVAD"; if the brief means a different artefact (e.g. an internal module name), that cannot be confirmed publicly and should be checked with the brief's author before Phase 2.
## 15. Reproduction commands and observed results
Environment: cloud sandbox, Ubuntu, gcc 13.3, Python 3.12. Run this turn unless noted.
```
# 1. Fetch wrapper + vendored C (raw.githubusercontent 404s on this repo; codeload works)
curl -s -L -m 60 https://codeload.github.com/wiseman/py-webrtcvad/tar.gz/refs/heads/master -o /tmp/vadsrc/pw.tgz  # 195176 B
# 2. Build/install (compiles the vendored C):  python3 -m pip install --no-build-isolation .   -> webrtcvad-2.0.11.dev0
# 3. Validity matrix (observed): (16000,160)=True  (48000,480)=True  (32000,160)=False
# 4. Mode sweep over test-audio.raw (45 frames 10 ms @16 kHz): mode0/1 45/45; mode2 35/45; mode3 28/45
# 5. Revision triage: python3 /tmp/sa-a132e0bd4977-cmp.py   -> the EQUAL/DIFF matrix in §1.1
# 6. Snapshot identity check: curl -s -m 20 -o /tmp/chk.c \
#      https://cdn.jsdelivr.net/gh/webrtc-mirror/webrtc@a12c42a6b2d979c1bca1c4263354335fa6bd759d/common_audio/vad/vad_sp.c
#      -> 5837 B, token-EQUAL to refs/2018-07-25_vad_sp.c
# 7. Commit dates: api.github.com/repos/webrtc-mirror/webrtc/commits?path=common_audio/vad/webrtc_vad.c
#      -> c940dba16ab8 2025-01-09 | a19f0c7409f1 2022-04-13 | 225842ced8b6 2019-06-28 | a12c42a6b2d9 2018-07-25
# 8. sizeof: sizeof(VadInstT)=736  sizeof(WebRtcSpl_State48khzTo8khz)=160
# 9. Instrumented hangover trace (private source copy, rebuilt extension): per-frame total_power / over_hang
#    / num_of_speech as quoted in §10.
```
Not reproduced this turn: `webrtc.googlesource.com/src/` (unreachable, curl HTTP timeout), a full `git clone` of py-webrtcvad over HTTPS (GnuTLS error; codeload used instead), crates.io `rtcvad` (non-JSON response on re-run).
## 16. Uncertainties and unresolved questions
1. `[unres]` **Exact vendored upstream commit** — the token comparison brackets it, but `webrtc_vad.c` (pre-2019-06-28) and `vad_sp.c` (post-2019-10-17) disagree on vintage; pinning it needs a commit-by-commit walk of py-webrtcvad. Mitigation: all line references are from the vendored copy as read.
2. `[unres]` **"32-entry tables" / "32-mode structure"** from the brief: no such structure exists here (12 entries = 6 bands × 2 Gaussians). Do not design against "32".
3. `[unres]` **"Spectral difference feature"**: absent; the nearest real construct is the spectrum-weighted LLR sum (`kSpectrumWeight`).
4. `[unres]` **Hangover elsewhere in the stack**: only the core VAD and the APM `VoiceActivityDetector` files were searched; no other smoothing/hangover stage was found in those, but the rest of WebRTC was not exhaustively searched.
5. `[inf]` **Hangover length is non-linear**: effective trailing length = `over_hang` plus the number of post-signal frames the GMM itself decides speech (1–2 in the synthetic probe); it depends on filter state and signal content, so the mode-table values are a lower bound.
6. `[unres]` **`OverflowingMulS16ByS32ToS32` overflow behaviour** is documented as intentional UB; the RTL port must choose wrap vs saturate, and the source does not specify which.
7. `[unres]` **Instance size portability**: 736 B measured on x86-64 with default padding; the on-chip figure depends on the packing chosen for the port.
