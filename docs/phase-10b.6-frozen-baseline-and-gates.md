# Phase 10B.6 — Frozen Baseline Parameters & Recovery of the Acceptance Gates

Restored from actual repository files (not from the 10B.5 prose). Base commit `44ae272`.
Frozen-file SHA-256 recorded at §0: `rtl/pcm_vad.sv 42b723f2…`, `model/pcm_vad_model.py 65085983…`,
`event_metrics_v2.py 3ee959e1…`, `run_benchmark_v2.py cd3b13ee…`, `protocol-10b.4r-v1.json b1fbb33a…`.

## 1. Baseline tunable parameters (from source, not docs)

`rtl/pcm_vad.sv` L15–20 and `model/pcm_vad_model.py.__init__` (identical domain):

| param | default | unit | role in FSM | legal domain (Phase 4.2) |
|---|---:|---|---|---|
| `FRAME_LEN` | 256 | samples | frame grid, 16 ms @16k; `SHIFT=log2` | power of two ≥2 |
| `SAMPLE_W` | 16 | bits | input width | ==16 |
| `ONSET_THRESH` | 1,000,000 | energy units (=1 LSB², E=(Σx²)>>8) | LISTENING→SPEECH needs E ≥ ONSET_T | 0..2³¹−1 |
| `OFFSET_THRESH` | 250,000 | energy units | SPEECH→LISTENING needs E < OFFSET_T | 0..ONSET_THRESH |
| `ONSET_FRAMES` | 3 | consecutive frames | onset confirmation count | ≥1 |
| `OFFSET_FRAMES` | 5 | consecutive frames | offset confirmation count | ≥1 |

FSM transition conditions (`model/pcm_vad_model.py:_decide`, `rtl` always_ff):
- LISTENING: `E ≥ ONSET_T` increments `onset_cnt`; on the ONSET_FRAMES-th consecutive such frame
  → SPEECH (`speech_start`); any E<ONSET_T resets counter.
- SPEECH: `E < OFFSET_T` increments `quiet_cnt`; on the OFFSET_FRAMES-th consecutive → LISTENING
  (`speech_end`); any E≥OFFSET_T resets `quiet_cnt`.
- `speech_active = (state==SPEECH)`; no timeout, no hangover, no energy tracking, no feature other
  than mean-square energy. **No pre-roll/hangover/release logic exists in the detector.**

Endpoint pre/post-roll (Phase 9, `analysis/endpoint/endpoint_model.py`: pre_roll 4800=300 ms,
post_roll 3200=200 ms @16k) is **host-side, outside the detector grid and outside every metric**;
confirmed in the 10B.5 metric audit (no padding inside metrics). Not a tunable detector parameter.

## 2. Recovery of the acceptance gates (verbatim, `docs/phase-10b.3-final-test-protocol.md` §5 +
`docs/phase-10b.3-algorithm-decision.md` §5)

Pre-registered in 10B.3 for algorithm adoption ("pass requires all"):

- **G1 (mixed recall):** speech event recall ≥ 0.90 at **every** SNR {20,10,5,0} on mixed.
- **G2 (noise FA):** noise-only event FA/h ≤ baseline × 1.25.
- **G3 (music FA):** music-only event FA/h ≤ baseline.
- **G4 (onset latency):** clean+mixed onset latency **P95 ≤ 100 ms**.
- **G5 (activation sanity):** frame recall ≥ 90% of baseline (guard vs "never activates").
- (10B.3 §5) primary metric = event-level FA/h + stuck-on, never frame FPR alone.

### Honest status of these gates — recorded, NOT changed

These numeric gates are **frozen and must be applied as-is** (spec §0/§5 forbid weakening them).
BUT their embedded rationale numbers were measured on the corrupted corpus (DATA-1) and are void:

- "advanced's 0.48 collapse is disqualifying; **baseline 0.88** shows the floor is achievable" —
  that 0.88 was on corrupted audio. On **corrected** v3-dev the frozen baseline itself achieves
  mixed event recall only **0.47–0.61** and music-only FA/h 235.87, noise-only 522.69,
  clean onset P95 1412.8 ms (`results-v3-dev/summary.csv`). So the frozen baseline **already fails
  G1 and G4** on correct audio.
- G2/G3 are relative to "baseline". Interpreted literally as *frozen baseline on v3-dev* (reference
  B0), which this phase computes in-run so it is reproducible.

Because the rationale was invalidated, several gates may be **structurally unreachable by ANY
energy-threshold setting** for reasons unrelated to tuning quality (e.g. G1 ≥0.90 on music, given
10B.5's capacity-1 vs ~3.9-segment-GT cap that limits counted recall to ~1 TP per merged run).
This is reported as **gate-vs-protocol interaction**, NOT used to justify lowering any gate.

## 3. Reference operating point B0 (frozen baseline, recomputed in-run this phase)

| cond | frameRecall | evtRecall | evtFA/h | onset P95 |
|---|---:|---:|---:|---:|
| clean | 0.8423 | 0.8777 | 887.2 | 1412.8 ms |
| music-only | 0.0 | — | 235.87 | — |
| noise-only | 0.0 | — | 522.69 | — |
| noise20/10/5/0 | 0.80/0.86/0.93/0.96 | 0.61/0.62/0.57/0.55 | 828/995/515/464 | see summary |
| music20/10/5/0 | 0.99/1.00/1.00/1.00 | 0.48/0.47/0.49/0.48 | 95/75/87/87 | negative (cross-onset) |

(Values from `analysis/benchmark/results-v3-dev/summary.csv` = `pcm-default`; G2/G3 denominators
and G5 denominators are computed fresh in-run for reproducibility.)

## 4. Gates marked UNDEFINED (not fabricated)

- Absolute clean-quality floor (clean event recall/F1 target): **UNDEFINED** — no numeric clean
  threshold was ever pre-registered (only G4 onset P95 touches clean, and G5 relative floor).
- Per-condition stuck-on ceiling: **UNDEFINED** — stuck-on is a primary *reported* metric (10B.3
  §5) but no numeric pass ceiling was pre-registered.
- Framing of G1/G2/G3 as absolute-vs-relative after DATA-1 invalidation of the embedded
  rationale: this phase keeps them **literal** and additionally reports raw values so no
  interpretation is hidden.

## 5. Reproducibility

All gate evaluation runs through the frozen `event_metrics_v2.py` + `run_benchmark_v2` detectors;
the only variation is the 4 FSM parameters, held as explicit candidate configs with SHA-256
(see `results-10b.6-parameter-envelope/`). B0 reference is recomputed each run, so gates are
self-consistent with this data and code.
