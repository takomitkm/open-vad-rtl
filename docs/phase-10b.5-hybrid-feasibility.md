# Phase 10B.5 — Hybrid (ZCR stuck-on breaker) Feasibility Re-Assessment

Evidence: `results-10b.5-diagnostics/diagnostics.json` (`zcr` block) +
`zcr-tails.json` (raw-frame ZCR tails vs 122). No candidate implemented or tuned (spec forbids).

## 1. True-audio ZCR distributions (per-frame sign-transition count, 256-sample frames)

| population | frames | p10 | p50 | p90 | p99 | max | frac > 122 |
|---|---:|---:|---:|---:|---:|---:|---:|
| GT speech, clean | 29,657 | 6 | **18** | 107 | 198 | 234 | **0.0829** |
| GT speech, mixed | 237,256* | 5 | 21 | 82 | 182 | 232 | 0.0775 |
| baseline false-active, noise-only | 108,506 | 4 | 21 | 88 | — | — | — |
| noise-only, all frames | 137,319 | — | — | — | 159 | 232 | 0.0379 |
| baseline false-active, music-only (stuck) | 1,383,376 | 3 | **16** | **44** | — | — | — |
| music-only, all frames | 1,438,520 | — | — | — | 96 | 229 | **0.0047** |

\*mixed speech-window subset used for central stats; tail row uses the >122 scan set (118,628
noise-mixed speech frames). Numbers from the read-only diagnostics pass on `prepared-v3-dev`.

## 2. The Phase-6 premise is INVERTED on true audio (FACT)

Phase 6 set `music_like = zema_q8 > 122×256 and steady` on the corrupted corpus, where every
class had uniform-like ZCR ≈ 123–127. On real audio:

- **music is the LOW-ZCR class** (harmonic/tonal: p50 16, p90 44, only 0.47% of frames > 122);
- **speech is the HIGH-ZCR-TAIL class** (fricatives/aspiration: p50 18 but p90 107, p99 198,
  8.3% of frames > 122);
- noise sits between (3.8% > 122).

So a >122 "music gate" would fire ~18× more on speech than on music — an **anti-speech** gate.
It was empirically inert only because the EMA+steady conjunction kept it rare (10B.4R: advanced ≡
baseline within 2 events). The old parameter is not merely miscalibrated; its assumed direction
of separation is wrong on true data.

## 3. Spec §7 questions, answered

1. **ZCR per condition:** table above.
2. **Can ZCR distinguish stuck-on from speech?** NO. Central masses overlap almost exactly
   (music-stuck p50 16 vs speech p50 18–21; noise-stuck p50 21). A *low*-ZCR breaker (release when
   ZCR small) would fire on ~50% of voiced speech too; the only asymmetric signal (ZCR > 122)
   points at speech, not music — using it inverted gives 8.3% FN on speech to catch 0.47% of music.
   Per-frame ZCR carries essentially no usable stuck-vs-speech separation on true audio.
3. **Active-state-only breaker sufficient?** No, on two independent grounds: (i) the feature is
   dead (§2–3.2); (ii) even a perfect music releaser would not fix class A (84.8% of mixed events
   already active at onset; music 96–99%) nor the lead-in false starts (B), and mixed recall is
   additionally capped by capacity-1 vs 3.9-segment GT (music: 308/308 covered, 88 tp) — release
   timing between segments is what the counting punishes, not detection.
4. **Weak-speech risk:** guaranteed and quantified — any ZCR threshold in the 16–44 band cuts
   through the voiced-speech core (speech p10–p50).
5. **Mixed event recall:** unsolvable by a ZCR breaker (reasons in #3).
6. **Lead false activation:** untouched by any breaker — onset-time problem (lead energies ≥
   ONSET_T in 76% of frames).
7. **Onset mechanism:** must be researched separately regardless (36.3% of true speech frames
   below ONSET_T; clean onset tail p95 1228 ms).

## 4. What DOES separate on true audio (facts + labelled hypotheses)

FACT (measured): frame **energy level** separates music from speech far better than ZCR —
music-only E p50 24.2M vs clean-speech E p50 2.3M (~10×), noise 4.1M; music frames ≥ OFFSET_T
95.7%, ≥ ONSET_T 91.6%. FACT: speech is intermittent (GT 3.9 segments/utterance; inter-segment
frames 0% above threshold) while music-stuck runs are long and steady.
HYPOTHESES for a future candidate (unproven, must be tested on v3-dev with fresh gates):
release rule from sustained-high-energy + low-modulation state; adaptive noise floor /
level normalisation; syllabic-modulation or periodicity features; onset rule decoupled from an
absolute threshold. Explicitly NOT a claim that any specific threshold works.

## 5. Verdict

**The planned ZCR stuck-on breaker is REJECTED outright** (premise inverted + no central
separation + cannot touch the A/B/recall-ceiling mechanisms). The 10B.4 decision doc's hybrid
plan is superseded by this evidence; research target redefines to release-policy + onset
mechanisms on the energy/modulation axes that actually differ on true audio (phase decision doc).
