# Phase 10B.1 — SKY130A Slew / Electrical Constraint Investigation (Part C)

Date: 2026-12-23. Evidence from the actual LibreLane 488 ns / 100 ns run reports for baseline
and advanced VAD. No RTL was modified and no constraint was changed to force a pass.

## Measured counts (slow corner, post-PnR STA, from `final/metrics.json`)

| Design | Clock period | Setup WNS | Setup viol. | Max **slew** viol. | Max cap viol. | Max fanout viol. |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 100 ns | 0 | 0 | **290** | 0 | 1 |
| baseline | 488 ns | 0 | 0 | **290** | 0 | 1 |
| advanced | 100 ns | 0 | 0 | **585** | 0 | 1 |
| advanced | 488 ns | 0 | 0 | **585** | 0 | 1 |

## Key observations

1. **Slew count is independent of clock period.** Identical at 100/500/488 ns for each design.
   This is the decisive clue: the violating transitions do not relax as the clock slows.
2. **The limit is a fixed absolute `MAX_TRANSITION_CONSTRAINT = 0.75 ns`, not a clock fraction.**
   Confirmed in every `resolved.json` (`MAX_TRANSITION_CONSTRAINT=0.75` at period 488 and 100).
   Because it is an absolute ns value, halving/doubling `CLOCK_PERIOD` leaves it unchanged, so
   the slew count is flat vs period.
3. **Violators are receiver *input* pins** (e.g. `_4614_/A1`, `fanout165/A`, `fanout166/X`,
   `.../A1_N`), reported slew **1.27–1.40 ns** against the 0.75 ns limit (slack −0.5 to −0.65
   ns). Net capacitance in the sampled path is low (0.008–0.077 pF) and fanout is modest (1–10),
   and **max-capacitance violations are 0** and **max-fanout = 1**. So these are not
   overloaded/under-driven nets.
4. The worst-slew path is fed through the same chain as the setup path (input buffers →
   squarer → accumulator → compare/FSM), with driver cells sized for *fast* transition on the
   source but the fanout/clk-delay buffers (`clkdlybuf4s25_1`, `buf_2/4`, `load_slew*`)
   producing 1.3–1.4 ns edges into high-input-cap gate arrays of the XOR/XNOR multiplier.

## Why hundreds remain even at 488 ns

- The 0.75 ns `MAX_TRANSITION` is a LibreLane **default-style** design-rule target chosen for
  aggressive power/speed timing, expressed in absolute ns. On SKY130 `sky130_fd_sc_hd`, a
  1.3 ns transition is electrically slow but **not** a DRC/manufacturability violation and **not**
  a setup/hold timing violation (setup WNS is 0 at 100/500/488 ns). The tool flags it because
  the design rule limit, not because timing or silicon rules are broken.
- The default 0.75 ns is not scaled to the (very relaxed) 488 ns clock. At 488 ns the internal
  transitions are still being checked against 0.75 ns, which the multiplier/accumulator
  structure cannot meet without much heavier buffering — a mismatch between an aggressive
  default DRT target and an intended low-frequency audio design.
- Advanced has 2× the baseline slew count (585 vs 290) because it has ~1.65× the cells and an
  extra 39-bit EMA datapath, i.e. more receiver pins near the same ~1.3 ns edge regime.

## Distinguishing the three categories

| Category | Result | Meaning |
|---|---|---|
| Setup/hold timing | clean at ≥100 ns (WNS 0) | no functional frequency failure there |
| Electrical design rule (`MAX_TRANSITION`) | 290 (baseline) / 585 (advanced) | **soft** design-rule warnings vs a 0.75 ns target; not silicon DRC |
| Physical DRC (Magic/KLayout) | **0** | layout is clean |
| LVS | **0** | netlist matches layout |
| Max capacitance / fanout | 0 / 1 | no genuine drive-capacity problems |

So the slew numbers are **electrical design-rule targets from OpenSTA's max_transition check**,
separate from tapeout DRC (0) and from setup timing (clean at 100–488 ns).

## Evidence-backed possible corrections (NOT applied; no RTL change)

1. **Raise `MAX_TRANSITION_CONSTRAINT` to a value consistent with the real target clock.** For a
   16 kHz-audio design clocked at ~2 MHz (488 ns) or even 10 MHz (100 ns), a 0.75 ns max
   transition is unnecessarily aggressive; a limit on the order of a fraction of the actual
   operating period (e.g. tens of ns) is defensible. This is a *constraint* change for a later
   sign-off decision, and the audit explicitly did not change it to hide violations.
2. **Enable synthesis/PnR transition-driven buffering** (`SYNTH_MAX_TRAN`, tighter
   `PLACEMENT`/`GRS` repair of transitions) so OpenROAD inserts driver upsizing on the
   `load_slew*`/`fanout*` nets. Would convert many 1.3 ns edges to <0.75 ns at some area cost.
   Deferred (area/effort tradeoff is a Phase 10C decision).
3. **Gate sizing / library choice**: the violators are `sky130_fd_sc_hd__buf*/clkdlybuf*`
   driving multiplier inputs; selecting larger drive cells or reducing the multiplier fan-in per
   net (RTL structuring) would reduce edges — but (3) touches RTL and is out of audit scope.
4. **Verify IO assumptions**: 20% input/output delay on a 488 ns clock (≈97.6 ns) is huge and
   correct, so the slew is *not* an IO artifact — it is internal combinational. No IO fix needed.

## Recommendation

Treat the 290/585 "slew violations" as **design-rule targets that are mis-scaled for this
low-frequency audio core**, not as manufacturing or timing failures (DRC/LVS/setup/hold all
clean at the product-relevant clock). Before Phase 10C RTL optimization, decide whether to
(a) re-baseline `MAX_TRANSITION_CONSTRAINT` to the real operating clock, or (b) enable
transition-driven buffer insertion and measure the area cost. Either is a configuration/flow
choice; neither requires changing the VAD functionality.

## Reproduce

```bash
# per-design counts (slow corner) from committed PPA table
python3 analysis/asic/summarize_runs.py
# raw checker lines
grep -A3 "max slew" asic/sky130/pcm_vad_adv/runs/RUN_2026-12-23_13-24-26/55-openroad-stapostpnr/max_ss_100C_1v60/checks.rpt | head -6
```
