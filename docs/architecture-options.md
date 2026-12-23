# VAD Architecture Options — Source-Backed Comparison

**Phase:** Open VAD RTL, Phase 1. **Date:** 2026-12-21.

**Method and honest limits.** This comparison is built only from structures that were read in source, plus arithmetic re-derived from those sources. **No detection-quality figures (accuracy, precision/recall, AUC) exist in any artifact inspected in this phase**, so none are quoted. Cells that would need measurements say `not measurable from sources`. Structural cost figures for option 1 are derived from the actual RTL of the audited reference design; figures for options 2 and 3 are stated as design consequences of the structure, not as measurements.

Sources: all five Phase-1 audits — `docs/tinytapeout-audit.md` (revision `0c97d596f9cbda144a82eed8f2e39b94e009d68f`, independently re-verified), `docs/asic-toolchain-audit.md`, `docs/webrtcvad-audit.md`, `docs/esp32p4-audit.md` and `docs/reference-audit.md`. Cost figures quoted from those audits are their own derived calculations from source code, not vendor measurements.

---

## Option 1 — Lightweight energy + threshold detector

**Structure.** Decimate the PDM stream into density windows, take the magnitude of the deviation from the 50 % midpoint, integrate over a frame, compare against a threshold with hysteresis, and hold the decision with a hangover counter. This is exactly the front half of the audited reference design (`src/project.v:34-38`, `:47`) with a decision layer added on top — the reference has the features but **no** threshold, hysteresis or hangover (`docs/tinytapeout-audit.md` §7).

**What it can and cannot do.** It separates "loud" from "quiet" and reacts to onsets. It has no mechanism to reject steady non-speech energy: the audited reference keeps a permanent score floor of 63 in silence and saturates on DC input, so a naive threshold inherits both defects.

| Dimension | Assessment | Basis |
|---|---|---|
| Detection quality potential | Low–moderate: separates energy levels and transitions only | Structure; no measurement available |
| False-positive behaviour | High risk from any steady broadband source (music, fan, keyboard) | No frequency discrimination |
| Hardware area | Very small. The reference uses ~13 registers of ≤16 bits, a handful of adders and one absolute-value/comparator path, **no multipliers** | Derived from `src/project.v:19-31` |
| Memory | **None** (no sample buffer, no tables) | Derived |
| Computational complexity | ~1 add per clock cycle for the window counter; ~4 adds per window | Derived from `src/project.v:34-47` |
| Latency | One frame (the reference: 160 windows = 10.24 ms at 1 MHz) | `src/project.v:75` |
| Noise robustness | Weak — no noise-floor tracking, and absolute density deviation makes it gain-dependent | `docs/tinytapeout-audit.md` §8 |
| Implementation difficulty | Low | — |
| Verification difficulty | Low: the whole design is a handful of counters and adders | — |

---

## Option 2 — Frequency-aware fixed-point hardware VAD

**Structure.** Band-limit the PDM stream, then compute a small bank of fixed-point band energies (Goertzel or biquad sections) per frame, and combine per-band energy with a frame-to-frame spectral change term. Compare against a threshold.

**Why this is the recommended primary target.** The audited reference already attempted a spectral path and failed for identifiable, fixable reasons: three ±1 square-wave correlators with harmonic overlap (probe 1's 3rd harmonic lands in probe 3's band), probe 2 incoherent per frame (5.625 cycles), no windowing, and a weighting in which the spectral term is capped at 120 of 445 while the transition term takes 320 (`docs/tinytapeout-audit.md` §3–§4). Replacing the probes with proper fixed-point band sections addresses all four defects while keeping the same one-tile cost class.

| Dimension | Assessment | Basis |
|---|---|---|
| Detection quality potential | Moderate–high for an ASIC budget: adds the frequency discrimination that option 1 lacks | Structure; no measurement available |
| False-positive behaviour | Better than option 1 for tonal/broadband interference, still weak against speech-like non-speech (babble, music with vocals) | Structure |
| Hardware area | Moderate. A Goertzel section per band = 1 multiply + a few adds + one state register pair per band; 4–6 bands are plausible in a one-tile budget. **Exact area not measurable from sources** | Design consequence |
| Memory | Small: coefficient ROM per band; **no sample buffer** if Goertzel is used per window. For scale, the audited WebRTC VAD — a six-band adaptive detector — needs **736 B of instance state and ≈332 B of tables** | `docs/webrtcvad-audit.md` §12 |
| Computational complexity | One Goertzel update per window per band (a few multiplies); scales linearly with band count. For scale, WebRTC's filter + feature chain is **≈800 multiplies per 10 ms/16 kHz frame** and its GMM + adaptation **≈162–168 multiplies + 36 divisions** | `docs/webrtcvad-audit.md` §12 |
| Latency | One frame plus filter settling | Structure |
| Noise robustness | Better with per-band noise floors; the audited reference's own Python study explores an asymmetric noise tracker (`analysis/vad_compare/tiny_vad_models.py:76-110`) but it is **not in the hardware** and has **no committed results** | `docs/tinytapeout-audit.md` §9, §11 |
| Implementation difficulty | Moderate: fixed-point scaling and coefficient quantisation are the main risks | — |
| Verification difficulty | Moderate: per-band expected-response tests plus fixed-point range proofs | — |

**Constraint from the ASIC audit:** all three open PDKs examined (sky130, gf180mcu, IHP SG13G2) describe themselves as **not production-qualified**, and the only shuttle open at audit time was TTIHP27a (IHP). See `docs/asic-toolchain-audit.md`.

---

## Option 3 — Adaptive / statistical detector

**Structure.** Add adaptation and a statistical decision: a noise-floor tracker updated asymmetrically (fast attack, slow release), a margin above the tracked floor, and — at the expensive end — a per-band statistical model (for example a Gaussian-mixture classifier of the kind used by WebRTC's VAD, see `docs/webrtcvad-audit.md`) or a small neural front end.

**Evidence available in this phase.** The reference repository's own study models option 3 in NumPy: `analysis/vad_compare/tiny_vad_models.py:66-110` defines `CandidateParams` with `noise_shift` and `noise_margin` and computes `value = max(0, fast - noise - noise_margin)`, where `noise` tracks `fast` asymmetrically (`:98-104`). This is a **design direction with a model, not an implemented or measured architecture** — it is not in the RTL and no result files are committed. The repository also uses a neural VAD (`silero_vad`, `analysis/vad_compare/compare_ava_baselines.py:15`) purely as a comparison baseline.

| Dimension | Assessment | Basis |
|---|---|---|
| Detection quality potential | Highest of the three in principle, especially in stationary noise | Structure; no measurement available |
| False-positive behaviour | Best if the noise model tracks; worst if it adapts to speech (classic tracker failure) | Structure |
| Hardware area | Largest of the three. For the closest audited design of this class: **736 B instance state, ≈332 B tables, order 1 k 16×16 multipliers, 36 divisions per frame — the 32/16 divider dominates area and is the item to replace with a reciprocal LUT or Newton iteration**; a neural front end additionally needs weight storage | `docs/webrtcvad-audit.md` §12 |
| Memory | Largest of the three: ≈736 B state + ≈332 B tables for the WebRTC-class GMM (≈488 B of tables if the resampling/CLZ tables are counted); more for a neural front end | `docs/webrtcvad-audit.md` §12 |
| Computational complexity | Highest; dominated by per-band probability evaluation or MACs | — |
| Latency | One frame plus adaptation settling | Structure |
| Noise robustness | Strongest in stationary noise; degrades in non-stationary noise | Structure |
| Implementation difficulty | High | — |
| Verification difficulty | High: adaptation makes state history part of the specification | — |

---

## Precedents read in this phase (for sizing only)

- **ESP32-P4 hardware VAD — an option-3-class detector documented in silicon.** Documented behaviour: frames of **256 data points, 8 kHz, 16-bit**, processed through "energy detection, FFT, and LTSD", with a "2 KB buffer that stores up to 4 frames"; state transitions are driven by four counter thresholds (hangover-speech default 3, min-speech 4-bit, max-speech default 100, hangover-silent default 30). The internal algorithm (FFT length, LTSD implementation, band edges, the `param2..8` fixed-point encodings) is **not documented**, and TRM 52.3 states the LP I2S memory is 256 × 32-bit = 1 KB, which conflicts with the 2 KB statement — unresolved. Sources: `docs/esp32p4-audit.md` §3.1–§3.12. This shows the class exists in commercial silicon; it is **not** an area or power figure, and no RTL is public.
- **WebRTC VAD — the class costed from source.** A six-band filter bank plus 12-Gaussian GMM with noise adaptation costs **≈962–968 multiplies and 36 divisions per 10 ms/16 kHz frame**, with 736 B of instance state and ≈332 B of tables; the 48 kHz input path adds a 3 920-multiply resampler per block. Everything except the 32/16 divisions and the minimum-tracking bookkeeping maps to a modest fixed-point datapath. Source: `docs/webrtcvad-audit.md` §12.
- **Open-hardware landscape.** Across 17 candidates, the survey found **no PDM-domain hardware activity detector** in the located literature (only decimation front ends), **no open-source Goertzel-bank RTL**, and **no open-source neural-VAD hardware** — the last cannot be asserted absent because GitHub code search required authentication. The strongest open PDM front end is FPGA-verified and ASIC-synthesized (85 839.83 µm² GDS, never fabricated); three candidates are fabricated silicon with no open artifact. Source: `docs/reference-audit.md` §2, §5.

---

## Comparison summary

| Dimension | 1. Energy + threshold | 2. Frequency-aware fixed-point | 3. Adaptive / statistical |
|---|---|---|---|
| Detection quality potential | Low–moderate | Moderate–high | Highest in principle |
| False-positive behaviour | Weak (no frequency rejection) | Improved | Best if adaptation is sound |
| Hardware area | Very small (no multipliers) | Moderate (1 multiply/band) | Large (tables/weights) |
| Memory | None | Coefficient ROM (no sample buffer) | ≈736 B state + ≈332 B tables (WebRTC-class) |
| Computational complexity | Very low | Linear in band count | Highest |
| Latency | 1 frame | 1 frame + settling | 1 frame + adaptation |
| Noise robustness | Weak | Moderate | Strong (stationary noise) |
| Implementation difficulty | Low | Moderate | High |
| Verification difficulty | Low | Moderate | High |

All quality-related cells are **structural expectations, not measurements** — no artifact inspected in this phase reports detection quality for any of the three.

---

## Recommended phased path (for review, not a decision)

1. **Option 1 as the regression floor.** Build the energy + threshold detector first as a *verification baseline*, explicitly correcting the two defects the reference demonstrates (silence must return to zero; DC saturation must be bounded). Cheap to verify, and it gives the project a reference point.
2. **Option 2 as the primary ASIC architecture.** Replace the square-wave correlators with a proper fixed-point band bank, keep the frame/delta structure, and add a real decision layer (threshold + hysteresis + hangover) with a declared clock that matches the intended band edges. This is the architecture the reference design was reaching for and failed to reach.
3. **Option 3 as a separate research track**, not a Phase-2 commitment. Start from the asymmetric noise-tracker model already sketched in the reference's analysis scripts, and only consider a statistical or neural classifier after a working fixed-point front end exists and the area budget is known.

---

## Uncertainties and unresolved questions

1. **No measured detection quality exists for any option** in the sources inspected. Any statement about which option "detects better" is a structural expectation and must be replaced by measurement once a reference model and a test corpus exist.
2. **Area figures for options 2 and 3 are not derivable** from the sources read; they need synthesis against a chosen PDK.
3. **The WebRTC VAD reference cost is now established** in `docs/webrtcvad-audit.md` §12 (736 B state, ≈332 B tables, ≈962–968 multiplies + 36 divisions per 10 ms/16 kHz frame). These are derived counts from the C source — the project's own calculations, not vendor figures — and they bound a detector of that class, not this project's design.
4. **PDK choice constrains options 2 and 3** more than option 1: none of the open PDKs is production-qualified, and shuttle availability is not the same thing as PDK maturity (`docs/asic-toolchain-audit.md`).
5. **Sampling-cadence decision pending** — the audited reference's 1 MHz vs 1.024 MHz inconsistency (`docs/tinytapeout-audit.md` §12) must be resolved before band edges can be specified.
