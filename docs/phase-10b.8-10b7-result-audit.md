# Phase 10B.8 — Audit of Phase 10B.7 Raw Results (pre-experiment gate)

Artifacts: `analysis/benchmark/audit10b8.py` (precheck+ruff clean),
`results-10b.8/audit.json`, follow-up detail pass (`audit2` logic, 0 mismatches — see §3).
Nothing under `results-10b.7-mechanism-research/` was modified.

## 1. Spec §1 checklist outcomes

1. **Config identities / SHAs** — every shortlist id resolves in exploratory `configs.json`
   (38 cfgs) and confirmation `configs.json` (12 cfgs); full Cfg dicts persisted in
   `confirmation-shortlist.json` (`configs` map + `exploratory_scores`). Config JSON SHA-256 per
   shortlist entry recorded in `audit.json:shortlist_shas`.
2. **Exploratory vs confirmation separation** — CONFIRMED: exploratory per-recording.csv = 452
   recordings, ALL with `sha256("10b7split"+id)%100<50` (0 violations); confirmation = full 919
   (452 subset + 467 complement). (My first audit script printed `split_violations: 452` for the
   confirmation stage — that was an AUDIT bug: it required non-half membership for the full-dev
   stage; the corrected pass shows the subset rule holds exactly where it applies. Documented
   here rather than hidden; 10B.7 outputs themselves are correct.)
3. **Denominators** — per condition per stage (uniform across all cfgs; row counts verified
   uniform): clean 80, music-only 100, noise-only **99**, each mixed 80. Rows: exploratory
   452×38 = 17,176; confirmation 919×12 = 11,028 (both exact).
4. **Recomputability** — recomputed stuck / pooled FA/h / mean coverage from per-recording rows
   for every (cfg, condition): **0 mismatches** vs aggregate.csv in both stages (tolerance
   0.05/0.001). The first pass reported 10/2 "mismatches" — same class of audit-script bug
   (`fa_pooled == 0.0` collapsed to `-1` via `or`); corrected comparison = clean.
5. **Same GT/frames/metrics across candidates** — single load path per recording (same
   energy/zcr/gt arrays) and same `EventMatchConfig()`/`ResearchCfg()` for every cfg in one run
   (runner `_eval_file` loops configs inside one file read); shortlist manifest pins
   rm_cfg/v2_cfg dicts + module SHAs (`frozen_files_sha256` in confirmation-shortlist.json).
6. **M1+M3 neighbourhood stability** — real: within the confirmation M1 grid (f2/f3/f4 × shifts ×
   kon), music FA/h spanned 1671–2053, clean pre_active 0.036–0.042, credit 0.880–0.893 — smooth
   drift, no cliff (contrast B0's 10B.6 offset cliff of Δ0.34). Aggregate-level neighbour deltas
   recomputed in `audit.json:m1_grid` (exploratory) / confirmation aggregate.csv.
7. **Reproducibility** — both stages rerun from `run10b7_candidates.py` + saved `configs.json`
   (write-once guards); `E-static` (cand-framework static config) vs `A-B0frozen` (frozen model
   driver) field-by-field equality: **69,844 comparisons, 0 diffs** — the harness itself is
   baseline-exact when switched off.

## 2. The `music stuck-on 25/41` denominator question (spec call-out)

Both numbers are **record-counts of stuck-on recordings, per different conditions**:

- `25` = E-M1M3 stuck-on recordings among **100** music-only recordings (B0: 67/100).
- `41` = E-M1M3 stuck-on recordings among **99** noise-only recordings (B0: 60/99).

They were never a single fraction "25 out of 41". 10B.7's decision doc wrote
"stuck 25/41" as shorthand for "music 25, noise 41" — ambiguous wording, now corrected here; the
underlying counts are valid and verified by recomputation (§1.4).

Why 99, not 100, for noise-only: one fresh noise stem in the v3-dev pool is shorter than 10
frames and was skipped by the builder (declared in `phase-10b.4r-data-rebuild.md` / audit:
`entries 919 = clean 80 + music 100 + noise 99 + mixed 640`). Not an exclusion of invalid
samples — a build-time length filter, identical for every candidate (uniform denominators, §1.3).

## 3. Corrections ledger (old results kept)

| item | was | audit finding | action |
|---|---|---|---|
| audit stage-2 split check | printed 452 violations | audit-script logic bug | fixed in recompute pass; 10B.7 data untouched |
| audit mismatch count | 10/2 | `or -1` falsy-collapse on FA/h == 0.0 rows | fixed → 0/0 |
| "stuck 25/41" phrasing | ambiguous shorthand | per-condition counts 25/100 and 41/99 | this doc + wording fixed in 10B.8 docs |

No metric values in 10B.7 outputs changed; no numbers were re-derived differently — the audit
reproduced them from raw rows.

## 4. Verdict

10B.7 raw results are internally consistent, denominator-clean, and reproducible; the framework
(is integer-FSM == frozen model, same GT/frames, write-once stages) is sound enough to extend for
10B.8. Proceeding with the same runner contract.
