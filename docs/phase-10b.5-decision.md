# Phase 10B.5 — Decision & Final Status

**Verdict: `PASS — METRICS AND FAILURE MODES UNDERSTOOD`**
(Diagnostics only: frozen baseline/advanced untouched, no tuning, no Hybrid, heldout-v2 still
SEALED and never evaluated, no Phase 10C.)

1. **Re-check (§1):** aggregates recomputed from the raw 1838 per-recording rows — 22 groups,
   0 mismatches vs `results-v3-dev/summary.csv` (`recheck-aggregates.json`).
2. **Metrics (§2):** `event_metrics_v2.py` SHA `3ee959e1…` validated with 18 hand-computed
   synthetic cases (18/18 PASS) covering all 12 audit questions. **No bug; definitions stand.**
   Two load-bearing behaviours documented: spanning a GT event adds no fp event (negative onset
   latency is honest), and capacity-1 matching caps recall on multi-segment GT.
3. **Mixed causes (§3):** per-GT-event A–E taxonomy, 2,464 events: A (already active at onset)
   84.8% overall, 96–99% for music; music recall 0.47–0.49 is NOT missed speech (308/308 covered,
   0 missed-class) but the 1-run-claims-1-event cap + never-release. Negative onset latency ⇒
   yes, lead-period false activation confirmed (76% of lead frames ≥ ONSET_T). Noise adds real
   B/C/D. (`mixed-failure-analysis.md`, `per-mixed-classification.csv`)
4. **Clean onset tail (§4):** median = 48 ms exactly (3-frame confirmation); p95 1228, worst
   2736 ms; cause: 62.6% of matched events have energy < ONSET_T at GT onset (weak onsets 2e4–7e5);
   pre-roll irrelevant; 12 worst timelines in `worst-clean-onset.csv`.
5. **GT (§5):** all structural checks pass vs true PCM; three standing limitations (sung speech
   in music unlabelled, ±1-frame boundaries, session-vs-segment event definition). No bug, no
   version bump, GT untouched. Heuristic ≠ human truth, everywhere.
6. **Mechanism (§6):** thresholds are misplaced on true audio (36.3% speech < ONSET; noise/music
   68/92% ≥ ONSET, 81/96% ≥ OFFSET) → weak-speech misses + latch-in stuck-on; clean gaps release
   fine. Parameters were calibrated on DATA-1-corrupted audio — root cause confirmed.
7. **Hybrid (§7):** ZCR breaker **REJECTED outright**: true-audio premise is INVERTED (music
   p50 16 & 0.47%>122 vs speech 8.3%>122 — gate would be anti-speech), no central separation,
   cannot fix A/B/recall-ceiling/onset. Energy level + modulation DO separate (music p50 E 24.2M
   vs speech 2.3M) — basis for redefined research hypotheses (unproven, next phase).

## Next-phase recommendation

**B first, then D; A rejected; C not needed.** Establish the corrected operating envelope of the
existing energy+FSM via a dev-only reparameterisation study (thresholds/hysteresis/confirmation on
v3-dev, fresh pre-registered gates, heldout-v2 sealed). Its results decide whether fixed absolute
thresholds are viable at all; if not, proceed to onset/release mechanism redesign (D) before any
new hybrid candidate. Metric definitions stay frozen (proved correct); a session-level GT/metric
variant is an optional FUTURE protocol version with its own audit — never an edit of history.

## Carried limitations

Heuristic GT (music singing), dev-only evidence, jamendo/rfm-only music, dev/ho-v2 speaker
overlap with invalidated ho-v1, 16 kHz = research basis only, ELEC-1/PWR-1 unchanged, DATA-1
history preserved; 10B.4R outputs untouched.
