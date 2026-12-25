# Phase 10B.3 — Algorithm Adoption Decision (independent held-out evidence)

Evidence: `docs/phase-10b.3-heldout-results.md` (openvad-final-heldout-v1, protocol-10b.3-v1,
thresholds pre-registered in `phase-10b.3-final-test-protocol.md` §5 BEFORE the run) cross-read
against `docs/phase-10b.2-benchmark-results.md` (previously-informed test split).

## 1. Baseline stays the reference implementation — YES

Independent held-out confirms the Phase 3 energy-hysteresis baseline as the reference. Its
weakness (documented, unchanged) is frame-level over-triggering on music/noise (music FPR 0.9922,
noise-only stuck-on 88/99 records) but its event behavior on the final set is strictly better
than the advanced candidate on every gated metric.

## 2. Advanced (candidate-fixed) — real strengths and real regressions (final set)

Strengths (hold across BOTH corpora, direction-consistent):
- Frame-FPR collapse: music-only 0.9922 → 0.1061; noise-only 0.928 → 0.4604.
- Stuck-on suppression: music-only 99 → **0** records; noise-only 88 → 34; mixed noise20 56 → 25.
- Worst-case longest false activation on pure noise: 398 s → 37 s (p95 26.2 s).

Regressions (decisive):
- Event FA/h WORSE everywhere negative: music-only 15.98 → 139.02 (8.7×), noise-only 171.5 → 230.3.
- Mixed event recall collapse: T1 min over SNRs 0.4796 vs baseline 0.8831 (gate clips weak speech).
- Event F1 worse on every condition incl. clean (0.7851 vs 0.9175).
- Onset latency on clean: +417 ms mean vs +2.2 ms (the ZCR gate delays starts).

The gate turns long stuck-on runs into many short false starts — better on the "detector hangs
on" axis, worse on the "user hears phantom speech-starts" axis. On the pre-registered product-
relevant metric set, that trade is a **net loss**: the advanced candidate is REJECTED as a drop-in.

## 3. Consistency check (independence validity)

Final vs previously-informed test split, same direction on every headline (music event FA/h
16.5→84.6 historically vs 16.0→139.0 finally; noise stuck-on 87→40 vs 88→34; noise0 event F1
0.913→0.651 vs 0.857→0.540). Magnitudes differ (different recordings) — conclusions do not flip.
Verdict: historical test-split conclusions were NOT materially biased by prior exposure; the
10B.2 rejection of the advanced candidate stands, now on clean-room evidence.

## 4. WebRTC agg2 on the final set

Tracks the baseline almost exactly on event metrics (music 17.25 vs 16.0 FA/h; noise 226.6 vs 171.5;
clean event F1 0.9163 vs 0.9175) and shares its stuck-on profile (99/88). No independent advantage;
already rejected in Phase 5 on latency/FA grounds — final set does not change that.

## 5. Is a Hybrid candidate warranted? — YES, with strict admission gates

Baseline's stuck-on profile (88/99 noise, 99/100 music records hang; median longest FA 12.8–182.8 s)
is a real product problem the ZCR gate genuinely fixes (music 0 stuck-on). The failed part of the
candidate is start-latency + event fragmentation. A hybrid (baseline hysteresis FSM + gate applied
ONLY as a stuck-on breaker, e.g. require sustained high ZCR to force offset, never to block onset)
targets exactly the demonstrated strength without touching the demonstrated weakness.

Hybrid admission conditions (all on a NEW dev pool; the final set above must never be tuned on):
1. **Primary optimization metric: event-level false activations/hour and stuck-on counts** — never
   frame FPR alone (frame/event rankings differ; see 10B.2 EVAL-1).
2. **Speech recall floor: mixed-condition event recall ≥ 0.90 at every SNR {20,10,5,0}** (advanced's
   0.48 collapse is disqualifying; baseline 0.88 shows the floor is achievable).
3. **Onset latency cap: clean+mixed onset latency P95 ≤ 100 ms** (advanced mean +417 ms on clean is
   disqualifying).
4. **No-regression gates (reuse pre-registered T2/T3):** noise-only event FA/h ≤ baseline × 1.25;
   music-only event FA/h ≤ baseline; AND an activation-rate sanity floor ≥90% of baseline's
   frame-recall (guard against the "never activates" degenerate detector called out in spec §8).
5. **Data budget (new constraint created by consuming held-out-v1):** remaining fresh pool =
   2,623 unused LibriSpeech flac (20 speakers) + 360 music stems + 630 noise stems. Hybrid work
   must split a NEW dev set from these; the FINAL acceptance will then require held-out-v2 from the
   remainder, or fresh data. This ordering must be locked before any hybrid tuning starts.

## 6. Sampling-rate note

All numbers above are 16 kHz evaluation results (frozen reference). Nothing here decides the
product rate; `docs/phase-10b.2-sampling-rate-decision.md` remains the rate analysis, and §4.1 of
the held-out build preserved ORIGINAL 16 kHz sources (no resampling of raw audio; corpus is native
16 kHz from LibriSpeech/MUSAN).

## 7. Recommendation summary

- Keep `pcm-default` as frozen reference (hashes in baseline-freeze doc).
- Reject `candidate-fixed` as drop-in; archive it as evidence that the ZCR gate helps stuck-on and
  hurts event-FA/recall.
- Authorize a Hybrid candidate ONLY under §5 conditions 1–5, starting with a dev split carved from
  the remaining fresh pool (decision point for the user).
- Product sampling rate: still an open user decision.
