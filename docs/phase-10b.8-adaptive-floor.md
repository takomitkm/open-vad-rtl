# Phase 10B.8 — Adaptive Background Floor Refinement (M1)

Runs: exploratory 452×39 cfgs + floor diagnostics (`results-10b.8-mechanism-research/exploratory/
{aggregate.csv, floor-diagnostics.json}`); confirmation 919×11 for the selected F1 variants.
Model `cand10b8_models.Vad8` floor modes 0/1/2/3 (integer, streaming; tests 1–7 verify semantics
incl. static==frozen guard). Question: can a floor track true background WITHOUT absorbing
continuous speech (the 10B.7 ratchet/churn)?

## 1. Measured floor behaviours (diagnostics on 60 recordings, first 1200 frames each)

| mode cfg | thr_on final p50 | idle frames with thr_on>1.5×clamp | absorption (floor mean speech − nonspeech) |
|---|---:|---:|---:|
| F1W128k8 (min-tracker) | 10.17M | 103.0 | **+179k** |
| F1W64k1 | 8.21M | 132.8 | +358k |
| F2-3911 (asym EMA) | 11.04M | 122.3 | **+992k** ← worst absorption |
| F3-39 (gated EMA) | 1.30M | 22.5 | **−18k** ← no absorption |

Facts:
- **F1 min-tracker bounds the ratchet by construction** (k-th lowest of a ≤255-frame window): it
  can never exceed the window's robust-low; under long continuous speech floor rises only to the
  window's ~6th percentile — the +179k delta shows mild speech-following, NOT runaway.
- **F2 EMA (rise slow during active) still absorbs**: +992k — a 32 s tau is not slow enough
  against minute-scale speech; the 10B.7 failure mode reproduces in EMA form. REJECTED on evidence.
- **F3 gated never absorbs** (−18k: updates only under thr_on) and keeps thr_on low (1.3M), BUT it
  therefore does NOT track loud backgrounds: under continuous music the floor stays at the initial
  quiet value → quiet threshold never rises → **the latch (F3 failure mode) persists** (F3-39 fails
  PG1/PG2; music stuck unchanged ~B0). Gating the update solves absorption by giving up tracking —
  it trades the wrong way.

## 2. What F1 actually buys (full-dev confirmation)

| cfg (F1 family) | music stuck | music FA/h | noise stuck | noise FA/h | clean FA/h | clean cov | mixed runs/gt |
|---|---:|---:|---:|---:|---:|---:|---:|
| A-B0frozen | 67 | 235.9 | 60 | 522.7 | 887.2 | 0.842 | 0.56 |
| F1W128k8 (no H) | **4** | 1332.3 | 24 | 1189.6 | 905.6 | 0.840 | 1.84 |
| F1W64k1H16 | 41 | 267.8 | 54 | 390.0 | 0.0 | **0.958** | 0.61 |
| F1W128k8H16 | 14 | 294.4 | 12 | 480.2 | 0.0 | **0.968** | 0.66 |
| +RISE192 (F1W128k8H16) | **25** | **152.3** | **12** | **167.1** | 12.2 | 0.877 | 0.50 |

Reading (facts):
1. F1 alone DESTROYS the latch (stuck 67→4, 60→24) — the anti-latch mechanism works — but pays with
   **churn** (runs/gt 1.84: floor high→release→fast re-onset) and FA/h ×5 (1332). M1 is a RELEASE
   mechanism, not an onset filter.
2. F1+hangover (H16) kills the churn (runs/gt 0.61–0.66), zeroes clean FA (887→0), lifts coverage
   (0.84→0.96) and still cuts stuck 67→14/12 — but onset evidence is unchanged so background FA/h
   stays high (294/480) and pre-onset activation untouched.
3. Adding the RISE gate (spec §4 feature) is what finally cuts FA/h BELOW B0 (152/167 < 236/523)
   AND pre_active ≤0.55 — the first family passing PG1+PG2+PG3+PG6 on full dev. Its cost: mixed
   onset credit/coverage collapse (see §3 below and release/onset docs).

## 3. The ratchet question answered (spec §2 required question)

> Can the floor track true background while avoiding absorbing continuous speech?

**YES, bounded — with the window min-tracker (F1), measured:** absorption +179k (vs EMA +992k,
gated −18k-but-no-tracking); window-boundedness proven in model test 5a (pure-loud floor cannot
exceed window content and recovers within W frames of quiet, test 5c). But tracking alone does not
make a good VAD: F1's high floor under music suppresses nothing at ONSET (music is above 4× its own
floor for most frames — frac≥ONSET 91.6% from 10B.6), it only enables release; the onset side
requires the independent rise evidence (§onset doc), and their combination currently costs mixed
speech coverage (spec section 4.3): at 0 dB music the physical speech jump is
absent by construction (onset-features.json: mixed-music rise p50 -0.05, p90 0.98 nats vs rho=3) -> the gate physically rejects those onsets.

## 4. Open items (NOT tuned after confirmation)

- Diagnostic gap: hangover ∈ {12} and rho ∈ {160, 224} untested (grid step); F1 window ablation
  (W128k32) kept coverage 0.95→? conf pending doc table — recorded, not exploited.
- F1 + rise on MUSIC-mixed specifically conflicts with the corpus construction (background already
  loud at speech-window start; §onset doc §4.3) — GT/protocol question escalated, not solved here.
