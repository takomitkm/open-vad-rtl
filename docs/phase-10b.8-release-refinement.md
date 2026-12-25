# Phase 10B.8 — Release / Hangover Refinement (M3)

Runs: `results-10b.8-mechanism-research/exploratory/aggregate.csv` (M3 family sweep on the F1
floor base), confirmation rows for the shortlisted release variants. Model: `cand10b8_models.Vad8`
(HANG state, optional two-stage RELEASING via `release_confirm`, release evidence selector
`release_evidence`, refractory R). Tests 8b/9a/9b/10/10b verify the state machinery (cancel,
confirm, dual-evidence, refractory) on hand-built streams.

## 1. What the sweep measured (exploratory 452; clean/mixed separation kept explicit per spec)

Base: floor F1W128k8, onset 1M/4x, quiet 250k→floor-relative, no rise gate.

| cfg | release design | clean FA/h | clean frag | clean cov | music stuck / FA/h | noise stuck / FA/h |
|---|---|---:|---:|---:|---|---|
| (F1W128k8 no-H) | 5-consec quiet (baseline rule) | 905.6 | 0.312 | 0.840 | 4 / 1332 | 24 / 1190 |
| M3H8 | hang 8 | 97.8 | 0.101 | 0.935 | 1 / 787 | 9 / 861 |
| M3H16 | hang 16 | 0.0 | 0.000 | 0.968 | 14 / 294 | 12 / 480 |
| M3H32 | hang 32 | 0.0 | 0.000 | 0.978 | 31 / 90 | 22 / 234 |
| M3H16RC8 | hang16 + RELEASING confirm 8 | 0.0 | 0.000 | 0.975 | 14 / 243 | 12 / 362 |
| M3H16RC16 | hang16 + RC16 | 0.0 | 0.000 | 0.977 | 14 / 261 | 12 / 424 |
| M3H16R64 | hang16 + refractory 64 | 41.9 | 0.000 | 0.836 | 14 / 283 | 12 / 427 |
| M3H16EV1 | hang16, quiet = E < thr_ON (dual asymmetry) | 97.8 | 0.087 | 0.942 | **1 / 1001** | **5 / 1054** |

## 2. Findings (facts)

1. **Hangover length is a genuine dial, and 16 frames (256 ms) is its plateau:** H8 still fragments
   (0.101, GT gaps p50 17 frames > 8), H16 zeroes clean fragmentation AND clean FA (887→0) with
   coverage 0.968 — because B0's clean "FA" was churn across GT gaps, absorbed by hangover. H32
   over-absorbs: music stuck 14→31 (background dips ≤32f no longer release) and noise FA/h rises —
   release benefit starts cancelling the anti-latch. H16 chosen (also 10B.7's value — stable across
   stages).
2. **Two-stage RELEASING (RC) is a free refinement:** RC8 reduces background FA/h at equal stuck
   (music 294→243, noise 480→362) without touching clean metrics (0.0/0.000/0.975) — the release
   confirmation absorbs single-frame blips that otherwise re-arm onset quickly; RC16 adds nothing
   beyond RC8 (saturation). PG7 paired stability is the family's best (frac_much_worse 0.097 vs
   0.35–0.43 for rise variants).
3. **EV1 (release judged against thr_on, the spec's "time-structure-adjacent" dual-asymmetry
   variant) is the extreme:** stuck 1/5 with runs/gt 1.40 — it releases constantly and re-arms
   often: FA/h explodes (1001/1054) — exactly the "extreme fragmentation improving release
   metrics" gaming pattern PG6/PG8 were designed to catch. Documented as the failure-mode boundary,
   kept in shortlist for the record, NOT carried forward.
4. **Refractory (R64) hurts clean coverage** (0.968→0.836): after real speech ends, 64 idle frames
   block the next onset — over-strict here; R kept ≤16 in combos.
5. Speech-internal pauses vs true end (spec: evaluate separately): frag=0 + gaps_reentered=0 with
   overhang p90 204 frames (~3.3 s, = sus_t_max ceiling behaviour on music) on H16 — pauses are
   absorbed (no false release inside GT events: intra_speech releases 0), while the true-end release
   latency is bounded by hangover+quiet-detection (clean overhang ≈ hang 16 frames; the large
   numbers are music-tail artifacts of the floor design, not speech-end latency).

## 3. Interaction with the floor (no isolated conclusions)

M3's clean gains are robust alone; its background gains DEPEND on F1 (relative quiet): with the
static pair, H16 worsens stuck (67→88/74 — 10B.7 E-M3). Release refinement must always be quoted
with its floor configuration; the family that holds both is F1+H16(+RC8), optionally +RISE (§floor,
§onset docs).

## 4. Confirmation (919) sanity

Shortlist release variants reproduce the exploratory pattern (no flips): M3H16RC8 clean FA 0 /
frag 0.0032 / cov 0.9637, music stuck 33→(B0 67), PG7 much-worse 0.097 (best in class). The release
mechanism is stable; the mixed-coverage cost belongs to the RISE gate (documented separately), not
to hangover/RC.
