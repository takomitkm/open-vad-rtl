# TinyTapeout VAD Audit — `antimatter15/ttgf26-vad`

**Audited revision:** `0c97d596f9cbda144a82eed8f2e39b94e009d68f` ("Make VAD test gate-level compatible"), branch `main`.
**Audit date:** 2026-12-21. **Auditor:** Open VAD RTL Phase 1 (independent source review).
**Method:** full clone + source reading + independent re-derivation of every number below + an actual re-run of the repository's own test suite.

```bash
git clone --depth 100 https://github.com/antimatter15/ttgf26-vad /tmp/qa-tt-vad
cd /tmp/qa-tt-vad && git rev-parse HEAD   # 0c97d596f9cbda144a82eed8f2e39b94e009d68f
```

---

## 0. Repository inventory (30 files, `.git` excluded)

| Area | Files (lines) |
|---|---|
| RTL | `src/project.v` (112) — the entire design, one module |
| Config | `src/config.json` (74), `info.yaml` (56) |
| Tests | `test/tb.v` (48), `test/test.py` (79), `test/Makefile` (45), `test/requirements.txt` (2), `test/README.md` (47), `test/tb.gtkw` (39) |
| Analysis | `analysis/vad_compare/` — 13 Python scripts (~2 400 lines): `tiny_vad_models.py`, `search_tiny_vad.py`, `heldout_validate_*.py`, `compare_ava_*.py`, `compare_jfk_vad.py`, `noise_robustness_sweep.py`, `optimize_noisy_tiny_vad.py`, `tune_spectral_steps.py`, `plot_*_pr_curves.py`, `download_ava_subset.py` |
| Docs | `README.md` (48), `docs/info.md` (24) |
| CI | `.github/workflows/test.yaml` (48), `gds.yaml` (47), `fpga.yaml` (19), `docs.yaml` (17) |
| Dev env | `.devcontainer/` (3 files), `.vscode/` (2 files) |
| License | `LICENSE` (201 lines, Apache-2.0) |

Git history (8 commits): `7713e9b` Add PDM microphone energy estimator → `74cad5d` Add TinyTapeout workflows → `9d8cfd6` Rename project → `b86c2a2` Fix gate-level test and rename top module → `ef4ca24` Implement spectral PDM VAD → `b63cb17` Silence VAD feature lint warnings → `0bbf0f0` Set physical flow clock to 1 MHz → `0c97d59` (HEAD) Make VAD test gate-level compatible.

**Nature of the artifact:** a one-tile TinyTapeout *score estimator*, not a speech classifier. `info.yaml` describes it as "A one-tile spectral PDM voice activity score." There is **no threshold, no binary decision output and no state machine** — `uo[7:0]` is an 8-bit activity score (`src/project.v:105`).

---

## 1. How the design converts PDM density into features

Per **64-cycle window**, the PDM bit `ui[0]` is counted into `ones_count` (`src/project.v:34`, `:99`). The window is then expressed as a signed deviation from the 50 % midpoint:

- `density = ones_next - 32`, signed 8-bit, range **−32…+32** (`src/project.v:35`)
- `magnitude = |ones_next − 32|`, range **0…32** (`src/project.v:37`)

Three feature families are accumulated over the window sequence (`src/project.v:38`, `:40-42`):

1. **Energy** — `raw_sum`, the sum of 160 magnitudes (frame magnitude, not energy in the RMS sense).
2. **Frame-to-frame change** — `raw_delta = |raw_sum_next − prev_raw_sum|` (`src/project.v:47`).
3. **Three spectral probes** — signed accumulators that add `±density` according to a square-wave sign (`src/project.v:40-42`).

---

## 2. Exact sampling and frame cadence

| Quantity | Value | Evidence |
|---|---|---|
| PDM bit clock | the module `clk` itself | `src/project.v:15`, `info.yaml` `clock_hz: 1000000` |
| Sampling gate | `sample_enable = ena && ui_in[1]`; must be high on every cycle | `src/project.v:33`, `:71` |
| Density window | **64 clock cycles** (`sample_index` 0…63) | `src/project.v:72`, `:19` |
| Window rate | `clk / 64` | derived |
| Frame | **160 windows** (`frame_index` 0…159) | `src/project.v:75`, `:21` |
| Frame length | **10 240 clock cycles** | derived |
| Hop / overlap | hop = frame length — frames are consecutive, **non-overlapping**, state reset at the boundary | `src/project.v:75-86` |
| Score update | once per frame, at the boundary | `src/project.v:85-86` |

At the declared 1 MHz clock this gives a **15.625 kHz** window rate and a **10.24 ms** frame. `docs/info.md:12` states "roughly 10 ms frames at a 1.024 MHz PDM clock", i.e. a 16 kHz window rate. The two are inconsistent by 2.4 % — see §12.

---

## 3. How the spectral probes are calculated

**They are not Goertzel filters and not an FFT.** Each probe is a one-bit square-wave correlator: an 8-bit phase accumulator is incremented once per density window, and the sign of `phase[7]` decides whether the window's `density` is added or subtracted into a signed 14-bit accumulator (`src/project.v:40-42`, `:93-95`).

| Probe | Phase step | Frequency at 16 kHz windows | Frequency at 1 MHz clock | Pattern period |
|---|---|---|---|---|
| 1 | 8 | 500.0 Hz | 488.281 Hz | 32 windows |
| 2 | 9 | 562.5 Hz | 549.316 Hz | 256 windows |
| 3 | 24 | 1500.0 Hz | 1464.844 Hz | 32 windows |

`band_*_abs` takes the magnitude of each accumulator (`src/project.v:43-45`) and `band_sum` sums all three (`src/project.v:46`).

Verified structural consequences:

- **Harmonic overlap.** A ±1 square wave has odd harmonics (1, 3, 5 …), so probe 1 (500 Hz) also responds at 1500 Hz — the same band probe 3 targets. The three probes are not orthogonal.
- **Frame coherence.** 160 windows contain 5.0 cycles of probe 1 and 15.0 cycles of probe 3, but **5.625 cycles of probe 2** — probe 2 does not complete an integer number of cycles per frame, so its coherent gain is reduced and it leaks across the frame boundary. All three phases are additionally reset to 0 at each frame start (`src/project.v:82-84`), locking the probes to the frame grid.
- No windowing, no anti-alias filtering before the probe bank.

---

## 4. How energy and frame-to-frame changes are combined

```verilog
combined_feature = {7'd0, raw_sum_next[12:10]}    // raw_sum   >> 10   (weight 1/1024)
                 + {1'd0, raw_delta[12:4]}        // raw_delta >> 4    (weight 1/16)
                 + {3'd0, band_sum[13:7]};        // band_sum  >> 7    (weight 1/128)
frame_feature = |combined_feature[9:8] ? 8'hff : combined_feature[7:0];
```
(`src/project.v:48-51`)

The **maximum contribution of each term** (independently re-derived, see §6):

| Term | Source maximum | After shift | Share of the 445 maximum |
|---|---|---|---|
| Frame magnitude | 5 120 | `>>10` → **5** | 1.1 % |
| Frame-to-frame delta | 5 120 | `>>4` → **320** | 71.9 % |
| Spectral band sum | 15 360 | `>>7` → **120** | 27.0 % |

**Finding:** despite being named the energy estimator, the frame-magnitude term contributes at most 5 of the 445 possible points. The circuit is in practice a **frame-transition detector with a spectral tie-breaker**, not an energy detector. `frame_feature` saturates to 255 whenever the combined feature reaches 256, so the top third of the feature range is clipped.

---

## 5. How the activity score decays

```verilog
decayed_score = score - {6'd0, score[7:6]};          // score - floor(score/64)
score_update  = decayed_score + frame_feature;       // 9-bit
score_next    = score_update[8] ? 8'hff : score_update[7:0];
```
(`src/project.v:52-54`)

- **Law:** `score ← score − floor(score/64) + feature`, once per frame, saturating at **255**.
- **Rate:** the subtraction is 1/64 of the score only while `score ≥ 64`; for `score < 64` the term is **0**.

Independently computed sequence from 255 with `feature = 0`:

```
255, 252, 249, 246, 243, 240, 237, 234, 231, 228, ...
```

**117 frames (≈ 1.20 s at 10.24 ms/frame) are needed to reach a floor of exactly 63, and the score never decays below 63.** In silence the output therefore does not return to 0. This is a derived consequence of the RTL, not a documented behaviour, and it is not exercised by the existing test (the test only observes the initial 0 after reset).

---

## 6. Numeric widths and overflow conditions

| Signal | Width | Range / maximum | Overflow or truncation |
|---|---|---|---|
| `sample_index` | 6 | 0…63 | none |
| `ones_count` / `ones_next` | 7 | 0…64 | none (64 fits 7 bits) |
| `frame_index` | 8 | 0…159 | none |
| `density` | 8 signed | −32…+32 | none |
| `magnitude` | 7 | 0…32 | none |
| `raw_sum` / `raw_sum_next` | 13 | max 160 × 32 = **5 120** | none (5 120 < 8 191); bits [9:0] discarded when used in `combined_feature` |
| `prev_raw_sum` | 13 | 5 120 | none |
| `raw_delta` | 13 | max 5 120 | none; bits [3:0] discarded |
| `band_*_sum` | 14 signed | max ±5 120 | none (5 120 < 8 191) |
| `band_*_abs` | 14 | max 5 120 | none |
| `band_sum` | 16 | max 3 × 5 120 = **15 360** | none (fits 14 bits); bits [15:14] unused, bits [6:0] discarded |
| `phase_*` | 8 | wraps at 256 by design | intended modulo-256 wrap |
| `combined_feature` | 10 | max **445** | none (445 < 1 023); bits [9:8] used only as a saturation test |
| `score_update` | 9 | max 255 + 255 = 510 | bit [8] drives saturation to 255 |
| `score`, `activity_score` | 8 | 0…255 | saturating, never wraps |

**No accumulator in the design overflows.** All loss is deliberate truncation (shifts) plus the two saturation paths. Unused bits are tied off in an explicit lint-silencing wire (`src/project.v:110`, introduced by commit `b63cb17`).

---

## 7. What the current circuit can actually detect

Conservatively, from the RTL alone:

1. **PDM density bias** away from the 50 % midpoint, integrated over a 10.24 ms frame (the `raw_sum` term, weight ≤ 5).
2. **Abrupt frame-to-frame change in that magnitude** (the `raw_delta` term, weight ≤ 320) — i.e. onsets, offsets and transients.
3. **Square-wave-like periodicity near 500 Hz, 562.5 Hz and 1500 Hz** within a frame (the probe term, weight ≤ 120).

It does **not** output a decision: there is no threshold, no comparison against a noise floor, no hysteresis and no hangover state. `docs/info.md:16` claims "speech-like energy changes and spectral responses drive it higher" — that is an author's claim; the repository contains no measurement that separates speech from non-speech.

---

## 8. Known blind spots (derived from the RTL)

1. **Permanent floor of 63** — silence never returns the score to 0 (§5). Any downstream threshold below 63 is unreachable after activity.
2. **DC / strongly biased input saturates instantly.** A full-ones frame (`[1]*64` windows) gives `raw_sum = 5 120`, `band_sum` large, so the feature saturates to 255 in one frame (the repository's own test asserts exactly this).
3. **A constant loud tone stays pinned high** — `raw_sum` and the band response persist; only the delta term falls away.
4. **The transition term dominates the magnitude term 320 : 5**, so steady voiced speech is weighted far below onsets/offsets.
5. **Probe cross-talk** — probe 1's third harmonic sits in probe 3's band (§3).
6. **Probe 2 is not frame-coherent** (5.625 cycles per frame) (§3).
7. **No noise-floor adaptation and no normalisation** — the absolute density deviation makes the score dependent on microphone gain and PDM density convention.
8. **Only three probes**, square-wave shaped (strong sidelobes), with no windowing: this is not a spectral analysis.
9. **No band-limiting or anti-alias filtering** ahead of the probe bank; the 64-cycle boxcar is the only low-pass.
10. **Score latency is one full frame** — output changes only at frame boundaries.
11. **`feature` clipping at 256** removes resolution exactly where activity is strong.

---

## 9. Do the existing tests represent realistic speech?

**No — the hardware test uses synthetic bit patterns only.** `test/test.py:31-43` feeds literal windows: `[0,1]*32` (50 % density "silence", `:46`), `[1]*64` (DC high, `:50`), a repeated biased frame (`:54`), an 80-cycle `sample_enable` hold (`:57-62`), quiet frames (`:65-70`) and alternating `[1]*64`/`[0]*64` windows (`:74`). There is **no recorded speech, no noise, no real microphone PDM stream and no assertion of a speech/silence decision** — the assertions are exact score values (0, 255, 252).

**The AVA-Speech analysis does use real speech, but it does not evaluate the RTL.** Evidence:

- `analysis/vad_compare/tiny_vad_models.py:34-59` (`rtl_frame_score_from_density`) is a NumPy re-implementation of the score, and `:13-16` (`pcm_to_density`) maps **one 16 kHz PCM sample to one 64-cycle window density** — i.e. it assumes a 1.024 MHz PDM bit clock, not the 1 MHz clock in `info.yaml`.
- A repository-wide grep for `iverilog|verilator|cocotb|project.v` across `analysis/` and `.github/` finds **no simulator invocation** in the analysis path. There is no co-simulation, no RTL-vs-model equivalence check.
- `analysis/vad_compare/tiny_vad_models.py:19-27` (`rtl_energy_from_density`) is labelled "Current RTL-equivalent energy estimator" but uses `state - (state >> 2)` — a **leak shift of 2**, whereas the current RTL uses `score - (score >> 6)` (`src/project.v:52`). This function is stale relative to `ef4ca24`/`0c97d59`.
- The evaluation is not self-contained: `compare_ava_baselines.py:15` imports `silero_vad` (a neural VAD used as a baseline), `compare_ava_baselines.py` pulls labels from an external checkout `external/VAD_Benchmark/dataset/ava_speech_labels_v1.csv`, and `download_ava_subset.py` downloads YouTube clips resampled to 16 kHz (`:69`). None of that is vendored in the repository.
- **No result files (CSV/JSON/PNG) are committed**, so the repository contains **no detection-quality numbers at all** — neither precision/recall nor a comparison against the baselines.

Conclusion: the repository demonstrates *simulation* of a score generator on synthetic patterns, plus an offline Python study of variants. It does **not** demonstrate speech detection, and it must not be treated as an established speech classifier.

---

## 10. Existing synthesis and area constraint

| Item | Value | Source |
|---|---|---|
| Shuttle / process | GF180MCU — `pdk: gf180mcuD`, action tag `ttgf26a` | `.github/workflows/gds.yaml:17-19` |
| Tiles | `1x1` | `info.yaml` (`tiles: "1x1"`) |
| Tile size (template comment) | "A single tile is about 340x160 uM" | `info.yaml` comment |
| Target clock | `clock_hz: 1000000` (1 MHz); physical flow `CLOCK_PERIOD: 1000` ns | `info.yaml`; `src/config.json:20` |
| Top module | `tt_um_antimatter15_pdm_vad` | `info.yaml`; `src/project.v:8` |
| Flow | LibreLane (README:26) via `TinyTapeout/tt-gds-action@ttgf26a`, plus `precheck`, `gl_test` and a `viewer` job | `.github/workflows/gds.yaml` |
| Placement density target | `PL_TARGET_DENSITY_PCT: 60` | `src/config.json:16` |
| Linter | enabled (`RUN_LINTER: 1`) | `src/config.json:27` |
| Gate-level test | needs `$(PDK_ROOT)/gf180mcuD/...` cell libraries and a `gate_level_netlist.v` copied in by the GDS action | `test/Makefile:26-30` |

**No synthesized area or utilisation figure is committed anywhere in the repository** (no generated GDS/report artifacts are tracked). Any area claim for this design must be measured, not assumed. Note the label inconsistency: `README.md:5` says "current GF26b open shuttle" while `gds.yaml:17` pins `ttgf26a`.

---

## 11. Which modules should be replaced, retained, or independently redesigned

The design is a single module, so this is expressed at the block level.

| Block | Disposition | Reason (evidence) |
|---|---|---|
| 64-cycle density-window decimator (`:72-74`, `:97-100`) | **Retain as a concept, re-implement independently** | Correct and cheap first stage; it is the only sound part of the front end |
| Signed deviation-from-midpoint representation (`:35`, `:37`) | **Retain as a concept** | Simple, but needs a defined density convention and normalisation |
| Frame magnitude + frame delta (`:38`, `:47`) | **Replace** | Fixed weights make the magnitude term nearly irrelevant (5 vs 320); needs rebalancing or a proper energy measure |
| Three square-wave probes (`:40-42`, `:43-46`) | **Replace** | Non-orthogonal (harmonic overlap), probe 2 frame-incoherent, square-wave sidelobes |
| Fixed feature weighting (`:48-51`) | **Replace** | Hand-picked shifts, not derived from any stated criterion |
| Decay law (`:52`) | **Replace** | Produces a permanent floor of 63 and a ≈1.2 s settling time |
| Saturating 8-bit score (`:54`, `:85-86`) | **Replace** | Clipping destroys resolution; no decision layer exists |
| Decision layer (threshold, hysteresis, hangover) | **Independently redesign** | Absent from the design; must be specified, verified and made testable |
| Noise-floor adaptation | **Independently redesign** | Absent from the RTL. `tiny_vad_models.py:76-110` explores an asymmetric noise tracker with `noise_shift`/`noise_margin` and a margin threshold — a direction worth studying, but it is **not in the hardware and has no committed results** |
| Clocking / cadence specification | **Independently redesign** | The declared 1 MHz clock and the documented 1.024 MHz/16 kHz assumption disagree |

**Reuse caution:** the repository is Apache-2.0, so adaptation with attribution is legally possible, but the project objective is an *independently designed* VAD. This design should be used as a **reference and negative-result source only** — see `docs/license-and-provenance.md`.

---

## 12. Reproduction commands and observed results

Run in the cloud sandbox (Ubuntu 24.04.5, root, 2 vCPU / 3.8 GiB RAM, Icarus Verilog 12.0 from apt, Python 3.12 venv).

```bash
git clone --depth 100 https://github.com/antimatter15/ttgf26-vad /tmp/qa-tt-vad
cd /tmp/qa-tt-vad && git rev-parse HEAD
# -> 0c97d596f9cbda144a82eed8f2e39b94e009d68f

apt-get install -y -qq iverilog                      # -> Icarus Verilog version 12.0 (stable)
python3 -m venv /tmp/venv-cocotb
/tmp/venv-cocotb/bin/pip install -q cocotb==2.0.1 pytest==8.4.2
/tmp/venv-cocotb/bin/cocotb-config --version         # -> 2.0.1

cd /tmp/qa-tt-vad/test
PATH=/tmp/venv-cocotb/bin:$PATH make clean
PATH=/tmp/venv-cocotb/bin:$PATH make
```

Observed result (verbatim, trimmed):

```
** test.test_project              PASS    61529001.00           6.38
** TESTS=1 PASS=1 FAIL=0 SKIP=0           61529001.00           6.38
```

`test/results.xml` contains **0** occurrences of `failure`. The repository's own test suite therefore **passes on the audited revision**, reproducing the RTL flow (Icarus Verilog + cocotb 2.0.1) end to end in 6.4 s of wall time. This confirms the *simulation* evidence; it says nothing about speech-detection quality.

**Not reproduced (and why):**
- The **gate-level test** (`GATES=yes`) requires `$PDK_ROOT` with the gf180mcuD cell libraries plus a `gate_level_netlist.v` produced by the TinyTapeout GDS action (`test/Makefile:26-30`). Neither is available here and no PDK was downloaded in Phase 1.
- The **LibreLane GDS flow** (`.github/workflows/gds.yaml`) was not executed: it requires the TinyTapeout action, the GF180MCU PDK and far more RAM than 3.8 GiB.
- The **AVA-Speech analysis** was not executed: it needs YouTube downloads, an external `VAD_Benchmark` label checkout and the `silero_vad` model, and it evaluates a Python model rather than the RTL.

---

## 13. License and attribution

| Item | Value |
|---|---|
| Repository license | **Apache License 2.0** — `LICENSE` (201 lines, "Apache License / Version 2.0, January 2004") |
| RTL header | `src/project.v:1-4` — `Copyright (c) 2026 Kevin`, `SPDX-License-Identifier: Apache-2.0` |
| Test file origin | `test/test.py:1-2` — `SPDX-FileCopyrightText: © 2024 Tiny Tapeout`, `SPDX-License-Identifier: Apache-2.0` → the cocotb test file comes from the Tiny Tapeout template |
| Other template material | `README.md:5` states the project was "created from the official `TinyTapeout/ttgf-verilog-template`"; `src/config.json` is that template's default configuration file (its own comments say "DO NOT EDIT"); the workflows call `TinyTapeout/tt-gds-action@ttgf26a` |
| Third-party code used by the analysis (not vendored) | `silero_vad` (`compare_ava_baselines.py:15`), AVA-Speech labels via an external `VAD_Benchmark` checkout, YouTube clips |
| Obligation if reused | Apache-2.0 permits reuse and modification provided the license text and notices are retained and changes are stated. The project's own rule is stronger: this design is treated as **reference-only**, and no code is to be copied into `open-vad-rtl`. |

---

## 14. Uncertainties and unresolved questions

1. **Intended PDM clock.** `info.yaml` declares 1 MHz; `docs/info.md:12` and the Python model assume 1.024 MHz/16 kHz. Which is authoritative is unresolved, and it moves the probe frequencies by 2.4 %.
2. **Shuttle identity.** `README.md:5` says GF26b; `gds.yaml:17` pins the action tag `ttgf26a`. Whether the design was ever submitted, hardened and fabricated is **not verifiable from the repository** — no GDS artifact, no shuttle confirmation, no die data. Silicon evidence: **none found**.
3. **No measurement of detection quality exists** in the repository (§9). The Python study's outputs were never committed.
4. **The Python model's fidelity to the RTL is unverified** — no co-simulation, no equivalence check, and one model function is demonstrably stale (`>>2` leak).
5. **`fpga.yaml` and `docs.yaml`** workflows exist but were not analysed in depth in this audit; they are template CI (FPGA bitstream build and datasheet page generation).
6. **The score floor of 63 and the 320:5 weighting ratio** are derived by me from the RTL; they are not stated anywhere in the repository and should be confirmed by simulation before being treated as design requirements.
