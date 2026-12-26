# Phase 10B.11 — R2 SKY130A / LibreLane Mapping & PPA Evaluation

Status: **COMPLETE (evaluation scope)**. Four full physical runs (20/50/100/125 ns; 125 = Phase 10B.11R) finished
76/76 steps each, through routing + signoff STA + GDS + DRC + LVS. No RTL/algorithm change
(§8). Heldout-v2 SEALED throughout. Every number below traces to a file under the run dir
(`asic/sky130/r2_vad/runs/<RUN>/`), extracted by `scripts/asic/extract-10b11-metrics.py`
into `analysis/asic/phase-10b.11/r2_{20,50,100,125}ns.json` (committed).

Toolchain (identical for all runs, verified via resolved.json diff): LibreLane 3.0.19
(nix-shell pinned), sky130A rev 8afc8346…, SCL sky130_fd_sc_hd, Yosys 0.62 + OpenROAD
dcf36133 inside the shell. RTL top = `r2_vad` verbatim, SHA `260983b1…` (re-verified after
runs). **The ONLY differing configuration key across the four runs is CLOCK_PERIOD**
(flat-diff of resolved.json: 1 key for both 20↔50, 50↔100 and 100↔125; DESIGN_NAME/CLOCK_PORT/PDK/VERILOG_FILES byte-equal;
GP overflow figures identical 0.6846/14 tiles).

## 0. Baseline protection (checked 2026-12-26, all PASS)

| item | expected | observed |
|---|---|---|
| HEAD / remote at start | 273e32a = origin, clean | match (0/0 ahead/behind) |
| heldout-v2 manifest SHA | 25e6dd39… (sealed, never read) | match |
| rtl/pcm_vad.sv | 42b723f2… | match |
| model/pcm_vad_model.py | 65085983… | match |
| analysis/benchmark/event_metrics_v2.py | 3ee959e1… | match |
| model/r2_bitexact.py | 398e7be0… | match |
| r2_vad.sv before/after runs | 260983b1… | match (unmodified) |
| Nix / LibreLane / PDK | 2.35.4 / 3.0.19 / sky130A | live, pinned |

## 1. Design audit summary

- Single clock `clk`, sync active-low `rst_n`; zero inferred latches (Yosys `proc; check`);
  no unconstrained clocks (one clock, constrained via CLOCK_PORT).
- Parameters all at frozen R2 values (FRAME_LEN=256, W=128, k=8, OF/H/RC=3/16/8, R=0,
  k-on/k-sus shifts 2/1, clamps 1e6/250k/16M). MIN_W power-of-two contract holds (128).
- 128×31 window is flops by construction → **expected macros=0** (confirmed in all four runs).
- Generic-synth anchors (Phase 10B.10, apt Yosys 0.52): 13,529 cells / 4,509 FFs, ltp tracker=170.
  nix-shell Yosys 0.62 cross-check (log/phase-10b.11/r2-generic-synth-yosys062.log):
  13,630 cells (+101 tool-version delta), ltp tracker=170 / energy=44 / fsm=25 / thrs=26.

## 2. Runs performed

| scenario | run dir | flow exit | wall (gnu time) | peak RSS |
|---|---|---:|---:|---:|
| CLOCK_PERIOD=20 ns | RUN_2026-12-26_12-15-17 | **2** | 5,716 s | 2,311 MB |
| CLOCK_PERIOD=50 ns | RUN_2026-12-26_13-48-59 | 0 | 5,495 s | 2,405 MB |
| CLOCK_PERIOD=100 ns | RUN_2026-12-26_15-20-33 | 0 | 2,103 s | 2,554 MB |
| CLOCK_PERIOD=125 ns (11R) | RUN_2026-12-26_16-28-44 | **0** | 2,652 s | 2,476 MB |

All four: 76/76 steps, GDS stream-out, Magic DRC, KLayout DRC, netgen LVS executed.
Runner: `scripts/asic/run-10b11-r2-scenarios.sh`; logs `log/phase-10b.11/r2-{20,50,100,125}ns.log`
(repo-ignored scratch; extracted JSONs committed).

### Exit-code semantics (traced, not guessed)
The 20 ns run returns rc=2 because the deferred SetupViolations checker FIRES on its gate
corners; 50/100/125 ns return 0. Gate set comes from the PDK: `TIMING_VIOLATION_CORNERS=["*tt*"]`
(SKY130A config; identical in all four resolved.json). So **rc=0 does NOT by itself mean
"all corners met"** — it means "no setup violation in tt corners"; the 125 ns run is the FIRST
where worst ss ALSO clears (see §3.1). Worst-corner (max_ss_100C_1v60) numbers below tell the
full story. This distinction is load-bearing for §3.

## 3. Per-scenario measured results (routed, signoff)

### 3.1 Timing (setup WNS/TNS ns, per corner; hold; violating endpoints)

| metric | 20 ns | 50 ns | 100 ns | 125 ns (11R) |
|---|---:|---:|---:|---:|
| setup WNS (worst=max_ss) | **−56.093** | **−26.200** | **−10.066** | **+7.768** |
| setup TNS (worst corner) | −47,904.5 | −2,904.8 | −174.4 | **0** |
| setup violating endpoints (worst corner) | 14,347 | 570 | 86 | **0** |
| setup ws nom_tt / max_tt | −19.362 / −19.936 | +10.542 / +9.957 | +46.518 / +45.637 | +68.237 / +67.245 |
| setup ws nom_ss / max_ss | −55.010 / −56.093 | −25.092 / −26.200 | −8.441 / −10.066 | +9.604 / +7.768 |
| hold WNS (all corners) | +0.109 | +0.106 | +0.109 | +0.109 |
| hold violating endpoints | 0 | 0 | 0 | 0 |
| worst path (max_ss max.rpt) | `_26096_→_26155_`, 155 cells, **arrival 78.440 ns** | `_26096_→_26144_`, 152 cells, **arrival 78.781 ns** | `_26090_→_26144_`, 155 cells, **arrival 112.504 ns** | `_26090_→_26144_`, 154 cells, **arrival 119.579 ns** |
| slack at ss (worst corner) | FAIL | FAIL | FAIL | **PASS +7.768** |
| at tt? | no (needs ≥ ~40 ns) | **yes** | **yes** | **yes** |

**125 ns is the measured full-corner signoff point (all 9 corners setup+hold clean).**
Actual ss closure lies between 100 ns (WNS −10.066) and 125 ns (WNS +7.768), i.e. ≤125 ns;
the exact minimum was not bracketed. The earlier 10B.11 extrapolation (≈116–120 ns based on
100 ns arrival 112.5 ns) is FALSIFIED by the measured path change: at 125 ns arrival GREW to
119.579 ns (while repair loosened, adding 25 `clkdlybuf4s25_1` delay cells on the path vs 17
at 100 ns), so linear extrapolation from one constraint is invalid. **Per-run STA max.rpt is the
only trustworthy source; path shape is constraint-dependent.**

Corner spread is physical: ss@100C@1.60V is ~1.55–1.7× slower than tt on this path family.
Note the arrival progression 78.4 (20 ns) → 78.8 (50 ns) → 112.5 (100 ns) → 119.6 (125 ns):
with looser constraints repair stops shortening the path and even inserts clock-delay buffers;
the ss worst path is NOT a constant and closure cannot be extrapolated from one run.

### 3.2 Area & resources (routed netlist incl. insertion buffers/fill)

| metric | 20 ns | 50 ns | 100 ns | 125 ns |
|---|---:|---:|---:|---:|
| stdcell count | 30,068 | 30,069 | 29,869 | 29,853 |
| — sequential | 4,505 | 4,505 | 4,505 | 4,505 |
| — multi-input comb | 10,697 | 10,697 | 10,697 | 10,697 |
| — timing-repair buffers | 7,715 | 7,718 | 7,506 | 7,511 |
| — clock buffers | 646 | 646 | 646 | 646 |
| — inverter / tap | 337 / 6,050 | 337 / 6,050 | 337 / 6,050 | 337 / 6,050 |
| — fill cells (excluded from stdcell count) | 38,063 | 38,163 | 39,019 | 39,027 |
| SRAM macros | **0** | 0 | 0 | 0 |
| stdcell area µm² | 306,999 | 306,628 | 303,375 | 303,376 |
| — sequential area | 95,835.7 | 95,835.7 | 95,823.2 | 95,823.2 |
| — comb (multi-input) area | 119,294 | 118,997 | 117,379 | 117,379 |
| core area µm² | 427,310 | 427,310 | 427,310 | 427,310 |
| die area µm² | 450,722 | 450,722 | 450,722 | 450,722 |
| utilization | 0.718 | 0.718 | 0.710 | 0.710 |
| route wirelength µm | 806,336 | 805,118 | 798,008 | 798,131 |
| power (tt nominal, W) | 0.0531 | 0.0212 | 0.0106 | 0.0085 |

† dominated by fill; sequential/comb/mux counts identical across scenarios as expected
(same netlist structure pre-CTS; post-repair buffer delta only).
Power scales ~5× between 20 and 100 ns — clock-rate dependent, not a design change.

### 3.3 Physical signoff

| metric | 20 ns | 50 ns | 100 ns | 125 ns |
|---|---:|---:|---:|---:|
| route DRC (Tr) | 0 | 0 | 0 | 0 |
| Magic DRC | 0 | 0 | 0 | 0 |
| KLayout DRC | 0 | 0 | 0 | 0 |
| netgen LVS errors | 0 | 0 | 0 | 0 |
| XOR (magic vs klayout) | 0 | 0 | 0 | 0 |
| antenna violating nets / diodes inserted | 0 / 32 | 0 / 34 | 0 / 47 | 0 / 27 |
| max-slew violations (worst ss corner) | 4,780 | 4,673 | 5,398 | 5,390 |
| max-cap violations | 50 | 48 | 52 | 55 |
| GP total overflow / tiles | 0.6846 / 14 (0.15%) | identical | identical | identical |

Placement/routing are CLEAN everywhere; the outstanding issues are purely timing (ss corner)
and max-slew at ss (a known hd-library consequence of long AO/OA chains + fanout; the flow's
slew checker gates only `[""]` corners — no gate hit; recorded honestly regardless).

## 4. Critical-path attribution (endpoint census, 1000 reported worst paths per run)

Method (deterministic, re-runnable): parse every `Endpoint:` line from
`55-openroad-stapostpnr/max_ss_100C_1v60/max.rpt`, map each instance to its `.Q` net in the
synthesis netlist `06-yosys-synthesis/r2_vad.nl.v` (Yosys retained hierarchical names for
registers; abc renamed only pure-combination nets), bucket by register family:

| endpoint family | 20 ns | 100 ns |
|---|---:|---:|
| `u_tracker.win` (ring FFs) | **717** | **743** |
| `u_tracker.L` (insertion-table FFs) | 182 | 156 |
| `floor` / `thr_on` / `thr_quiet` (tracker decision output + threshold regs) | 83 | 83 |
| FSM regs (`hang_cnt`/`c_rel`/`state`/`c_on`/pulses) | 15 | 15 |
| `energy.acc` | 2 | 2 |

**Conclusion (measured, not inferred): ≈90–93% of the reported worst paths terminate INSIDE
r2_tracker** — the rescan ring-write and insertion-table registers. The per-frame full-rescan
network (generic ltp = 170 levels, confirmed at 0.52 and 0.62) IS the mapped timing bottleneck;
the FSM/energy endpoints are long-tail. The absolute single worst path (78.4–112.5 ns arrivals
above) terminates at `hang_cnt`/`speech_start`/`c_rel` — FSM regs fed by the same cone through
`floor_new→thr_on_dec→comparators` — so the "one-cycle decision cone" framing holds, but the
violation POPULATION lives in the tracker itself.

Not provable from these artifacts (stated honestly): startpoint identities — abc flattened the
driver nets of the anonymous startpoint flops (`_26096_`'s D cone nets are `_04035_`-style
internal names). Remedies (pipelining the burst with an MCM/semantic re-derivation, or SRAM-macro
ring) are RTL/algorithm-scope changes — out of scope for this phase.

## 5. Three-way comparison (separate bases, never mixed)

| aspect | 10B.9 estimate (planning) | 10B.10 generic measured (Yosys 0.52/0.62, generic gates) | 10B.11 sky130_hd measured (routed stdcells/µm²) |
|---|---|---|---|
| FFs | ≈4,370 | 4,509 | **4,505 sequential cells** (netlist class count; 4 lost to enable-merge optimization) |
| comb cells | ≈2,100 | ≈9,020 | **10,697 multi-input comb** (+ 7,715 repair + 646 clk buffers post-map) |
| area | "+15k–25k µm² ≈ 1.4–1.9× baseline core 37.7k" | n/a (generic units) | **306,999 µm² stdcell = 12.9× baseline 23,641 µm²**, die 450,722 µm² vs baseline 44,830 µm² (10.1×) |
| critical path | "unchanged (energy)" | tracker 170 ltp (NEW top, corrected) | ss arrival 78.4–119.6 ns (path-constraint dependent; 1000-path census ~90% in r2_tracker) |
| timing verdict | "no risk at audio cadence" | margin ≥4 orders at 16 kHz sample clock | tt closes ~≥40 ns; ss closes ≤125 ns (measured PASS, bracket 100–125 ns); audio rate (62,500 ns) has >500x margin in every corner |

Verdicts per scenario:
- 20 ns: **FAILED** (setup) at tt AND ss (WNS −19.9/−56.1); physical signoff clean. Not a
  candidate operating point.
- 50 ns: **PASS at tt** (+9.96/10.54), FAIL at ss (−26.2, 570 endpoints); signoff clean.
- 100 ns: **PASS at tt** (+45.6/46.5), FAIL at ss (−10.07, 86 endpoints); signoff clean.
- 125 ns: **PASS at tt AND ss** (tt +67.2, ss +7.768, TNS 0, 0 viol endpoints) — measured
  full-corner signoff point; exact minimum ss period is bracketed only to (100, 125] ns.
  The earlier ≈116–120 ns extrapolation from 100 ns arrival was falsified by the measured
  arrival growth to 119.58 ns at 125 ns (§3.1).
- Product context: at 16 kHz sampling the design consumes 1 sample/clock ⇒ 62,500 ns period;
  even the ss corner closes with >500× margin at that rate. The mapped numbers matter for
  multi-channel/oversampled integration, not for the audio-rate use case.

Baseline/advanced comparison anchors (historical runs, same toolchain, extracted same way):
pcm_vad 20 ns: 2,721 stdcells / 23,641 µm² / WNS −1.855; pcm_vad_adv 50 ns: 4,351 / 36,563 /
−2.294. R2 ≈ 11× baseline stdcell count and ≈ 7× advanced — the window memory + decision cone.

## 6. Conclusions — three evidence layers kept distinct (per task book §10)

LAYER A — logic-depth / theoretical (tool-shape, library-free): Yosys generic ltp on the same
RTL: r2_tracker 170 levels ≫ energy 44–45, thrs 26, fsm 25 (identical verdict at 0.52 & 0.62).
Explains WHY mapped paths are long; is NOT a time.
LAYER B — STA closure at this PDK+SCL: measured at 4 constraints (20/50/100/125 ns);
tt-corner setup closes ≈40 ns (two independent estimates: 20+19.936=39.94, 50−9.957=40.04;
125 ns tt margin +67.2 consistent); ss-corner FAIL at 100 ns (−10.066) and **PASS at 125 ns
(+7.768, TNS 0, 0 endpoints)** — the exact minimum ss period is bracketed only to (100, 125] ns;
the earlier ≈116–120 ns extrapolation was falsified by path-shape change. Hold clean in all runs.
LAYER C — complete physical implementation (routed signoff): four full 76-step runs,
GDSII/DRC/LVS/XOR/antenna CLEAN; 29.9–30.1k stdcells, 306,999/306,628/303,375 µm² stdcell area,
die 450,722 µm², utilization 0.71–0.72, wirelength ≈0.80 Mµm, power 0.053/0.021/0.011 W (tt).
The PPA claims live ONLY in layer C; timing claims ONLY in layer B; layer A is diagnostic.

1. R2 maps cleanly to SKY130A: all four runs completed P&R + GDS + 0 DRC/LVS/XOR/antenna
   errors; the design is manufacturable as-is (slew/cap counts reported, gated corners pass).
2. Area cost of the adaptive floor is real and large in the FF-dominated regime:
   12.9× baseline stdcell area (95.8k µm² is the 4,505-FF register file alone). The 10B.9
   area band (1.4–1.9×) is FALSIFIED by measurement — corrected understanding: register-file
   →SRAM substitution remains the only semantics-free area lever of that magnitude.
3. Timing: the per-frame rescan cone inside r2_tracker dominates the mapped violation
   population (≈90% of worst-path endpoints, §4). tt closure ≈40 ns; full-corner signoff
   measured PASS at 125 ns (ss +7.768; exact minimum in (100,125] ns). Audio-rate use
   (256 clk/frame ⇒ 62,500 ns period) closes in every corner with >500× margin.
4. rc=0 at 50/100 ns reflects the PDK's tt-only setup gate; the ss violations are recorded
   above and must be quoted together with any "timing met" statement. Only the 125 ns run
   passes ALL 9 corners.

## 7. Open items / suggested next (NOT started — user decision)

- Exact ss closure bracketing inside (100, 125] ns (e.g. 110/115 ns) — optional;
  125 ns is already a measured full-corner clean operating point. ~35–90 min/run.
- Max-slew violation follow-up (informational; gate corners empty; could add
  `QUIT_ON_*`=false documented runs if a sign-off-grade claim is ever needed).
- Area options if product target demands: 128×31 register file → SRAM macro (LibreLane flow
  supports macro compilers; semantics-free but a new phase), clock-gating the ring shift.
- sky130_hd is the only corner library assessed; no IHP/GF180 (out of scope).

## 8. Compliance with this phase's rules

- No RTL edit (SHA re-verified identical after runs); no algorithm/threshold/FSM change.
- No heldout access (SHA re-verified; never read).
- No unlatched-clock, no inferred latch, no unconstrained clock (audit §1; flow lint clean).
- Synthesis-only numbers NEVER presented as routed PPA (all tables are routed signoff runs;
  generic counts kept in their own column).
- Every number traceable: run dirs + metrics.json + max.rpt paths above; commit chain
  da6c9ad → ccbe116 → b473a39 → a7f41e7 → 563b31f → 3388fe9 → 7387eb3 → 3ea975c → 63f3f07 (11R JSON; this report adds one more).
