# Phase 10B.8 — Mechanism Decision

**Verdict: B — PARTIAL IMPROVEMENT** (candidate family identified with measured, stable gains on
the dominant failure axes; the mixed-condition onset conflict remains unresolved; research-only,
DEV evidence, heldout-v2 sealed & never read, nothing frozen touched).

## 0. What ran

- §1 audit of 10B.7 raw results (audit10b8.py; results-10b.8/audit.json): split rule, uniform
  denominators, 0 recompute mismatches (both my initial audit-script bugs found and documented;
  the "25/41" denominator question answered in `docs/phase-10b.8-10b7-result-audit.md` §2:
  per-condition counts 25/100 music, 41/99 noise; 99 = build-time length filter, declared).
- §2 floor refinement (F1 min-tracker / F2 asym EMA / F3 gated) — adaptive-floor doc.
- §3 release refinement (H8/16/32, RC two-stage, EV1, refractory) — release-refinement doc.
- §4 second onset evidence: onset-LOCAL study of causal features (rise/rel/a1/s16/ratio); rise
  0.97–0.99 on clean+WEAK onsets vs loud background; ≈0.50 on mixed-music (construction absence,
  not failure to find) — onset-evidence doc; implemented as integer rise gate in Vad8.
- §5/§7 unified replay (run10b8_candidates.py, guard Vad8-static==PcmVadModel 0 mismatches,
  39 cfgs × 452 exploratory → curated 11 shortlist frozen pre-confirmation [v1 rule degenerate,
  revision logged + preserved] → confirmation 919 full-dev write-once) + trajectories (replay10b8).
- Gates PG-10b.8 (gates10b8.py; history RG1–7/G1–5 kept; PG7 replaces retired hard-RG7 with paired
  per-recording stats; thresholds B0-relative) — frozen with the v2 manifest BEFORE confirmation.
  **Exploratory and confirmation both: PG-all-pass = NONE (0/39, 0/11). No candidate is hidden:
  every config's fail-list is in gate_report_pg.json.**

## 1. Answers to spec §9 (all numbers = confirmation 919 unless stated)

1. **M1 floor ratchet solved?** BOUNDED, yes: F1 min-tracker absorption +179k (vs EMA F2 +992k,
   rejected; gated F3 −18k but no tracking → latch kept, rejected). F1 alone: music stuck 67→4,
   noise 60→24. Churn cost (runs/gt 1.84) fixed by H16 (§2 below).
2. **M3 gains hold on clean AND mixed?** Clean: yes strongly — FA 887→0–12, frag 0.31→0.003,
   coverage 0.84→0.96 (H16 plateau; H8 fragments, H32 over-absorbs, RC8 adds −17% bg FA free,
   EV1 = gaming extreme, documented). Mixed: coverage retained (F1W128k8H16 cov_min 0.78; B0 0.80)
   but ONLY while the rise gate is OFF; adding rise collapses mixed coverage (§3) — the honest
   "both hold" answer is: floor+hangover yes, +rise not yet.
3. **Second onset evidence fixes F2?** PARTIALLY, mechanism-verified: flagship RISE192F1H16 is the
   ONLY full-dev config passing PG1 (bg FA ≤B0: 152/167 vs 236/523), PG2 (stuck 25/12 vs 67/60),
   PG3 (pre_active ≤0.55: worst 0.46 vs B0 0.99) and PG6 — F2 on pure loud backgrounds and weak
   clean onsets is genuinely improved (clean FA 887→12, weak-onset rise AUC 0.97 evidence). BUT
   PG4 fails (mixed credit min 0.0195 ≪ 0.30): in MUSIC-MIXED, by corpus construction, there IS no
   physical speech-jump at onset (rise p50 −0.05, p90 0.98 vs rho 3 nats) → the gate rejects real
   speech starts: mixed coverage 0.80→0.30, PG7 much-worse 43%, PG8 fails. NOISE-mixed is partially
   OK (cov 0.30–0.50, credit 0.05–0.11: soft degradation). Verdict on F2: solved for
   noise-only/music-only/clean-weak; NOT solved (and provably unresolvable by onset-frame evidence)
   for music-mixed under the current GT construction.
4. **New speech misses / fragmentation?** Fragmentation: NO new frag anywhere (clean 0.003–0.087,
   mixed ≤0.097). Misses: YES — the rise gate converts music-mixed misses (PG7) as above; RISE192
   is the mildest usable point (rho 192/64 = 3 nats; rho=2 nats X-variant strictly worse coverage).
   This trade is measured, disclosed, and is now the central open conflict.
5. **Cross-recording / cross-SNR stability:** the F1+H16(+RC8) family: per-SNR credit drop ≤0.08,
   PG7 much-worse 0.097 (best), exploratory→confirmation identical ordering; neighbour grids (W/k,
   H, RC) move smoothly (≤25%). RISE variants: PG7 fail (0.35–0.43 much-worse) — stable on pure
   backgrounds (PG1–PG3/PG6 pass), unstable on mixed (PG4/PG7/PG8) — a conditional mechanism.
6. **Heuristic-GT limits:** music sung content (music FA/stuck quoted as data-defined task); clean
   FA=0 partly label-flattering (hangover absorbs 0.25×median-defined gaps); mixed-music rise
   nullity is CONSTRUCTIVE (SNR-normalized mix window) — a protocol question for the user, not a
   fixable feature gap. All docs label GT as heuristic everywhere used.
7. **Best candidates (full params + SHA in results-10b.8-mechanism-research/candidate-sha256.json):**
   - **R1 (background-control champion): RISE192F1H16** — floor F1 min-tracker W128 k8, k_on 4x /
     k_sus 2x, clamps 1M/250k/16M, rise rho=192/64 nats (hist 4, pre-run median), onset 3, H16,
     RC0, R0. SHA e045c83a… PG passes 4/8 (PG1,PG2,PG3,PG6; fails PG4,PG5,PG7,PG8).
   - **R2 (coverage-preserving, no rise): M3H16RC8** — SHA fa9d6610…; PG passes 2/8 (PG6,PG8);
     clean perfect (FA 0, frag 0.0032, cov 0.9637), mixed coverage held 0.84 (B0 0.80), PG7 best
     (much-worse 0.097), music stuck 33/100 (B0 67) — release-side gains without any onset risk.
   R1+R2 together bracket the frontier; neither alone passes all PGs.
8. **Hardware (§8 doc):** Vad8 adds vs baseline ~+150–200 FFs (floor window 128×16-bit ≈ a small
   LUTRAM/shifter-FIFO with k-th partial selection (insertion-sort net ~8–10 comparators), rise
   buffer 7×16b + median-of-4 (2-stage sort), counters), ONE 32×12 multiply (k_on) + one 32×12
   (k_sus) — replaceable with 2 shifts for k=4/2 exactly (our config!), no division, no tables.
   Risks: min-window sort latency/critical path (mitigate: bucketed hist or decremental tracker),
   >>> vs >> alignment (operands non-negative → equal, guarded by tests), floor init/clamp ordering.
9. **RTL spec phase worth it?** YES — but scoped honestly: SPEC R1 for the background/onset-weak
   problem class AND SPEC R2 for the coverage-first class, with a shared datapath; the music-mixed
   onset gap (3) must be resolved BEFORE any acceptance claim: either (a) protocol/GT revision
   (user decision: event-level "session" GT or lead-construction change, new versions only),
   (b) longer-window periodicity evidence (ac_peak 0.983 fact; new mechanism, new study), or
   (c) accept R1's domain (clean + music/noise-only + noise-mixed ≥20 dB) with documented scope.
   Recommendation: (c) first with (a) as user decision item; (b) as separate research ticket.

## 2. Explicitly NOT done / NOT claimed

No frozen file touched (hashes in audit doc + this commit's checks); no gate relaxed to make a
config pass (the ONE pre-confirmation manifest revision was the exploratory SHORTLIST ranking rule,
logged in confirmation-shortlist.json `revision_log`, preserved as -v1, zero confirmation data
existed then); no heldout use; nothing here is "independent validation" — all DEV-CANDIDATE.

## 3. Next-phase proposal (for user decision)

10B.9 (Python, still no RTL): dual-candidate spec freeze — R1/R2 + the three resolution options
for the music-mixed gap, evaluated with PG-10b.8 + a NEW PG-9 gate set frozen in advance; OR
proceed directly to RTL specification of the shared floor+FSM datapath (R1/R2 variants) with the
full bit-exact ladder, accepting documented scope (c). User gates the choice.
