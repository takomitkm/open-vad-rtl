# ASIC Toolchain Audit — "Open VAD RTL" (Phase 1)

**Auditor:** independent hardware-research seat (`asic_flow_audit`), working from the shared session workspace.
**Date of audit:** 2026-12-21. All URLs were retrieved on this date unless a different date is stated.
**Deliverable:** this document only. No other file was created or modified, nothing was committed or pushed, and no file card was published.
**Method:** documentation audit against primary sources — project/vendor documentation, repository READMEs and file trees, release pages and commits — using web search/fetch and the GitHub REST contents API. **No EDA tool was installed, built or executed.** Every statement below is a documentation finding, not a measurement on this host.

### Evidence labels (used throughout)

| Label | Meaning |
|---|---|
| **[PROJECT]** | Documented by this project's own Phase 0 records (`docs/cloud-environment.md`, `docs/project-status.md`), which were produced by inspecting this sandbox. |
| **[VENDOR]** | Documented by the tool's, PDK's or shuttle operator's own official documentation / README / release page / repository file. The URL is given. |
| **[INFERRED]** | My conclusion drawn from [VENDOR] evidence; not stated verbatim by any source read here. |
| **[UNVERIFIED]** | Plausible, asserted elsewhere, or simply not established by any source read here — including anything I did not execute. |

---

## 1. Headline findings

1. **LibreLane, not OpenLane, is the current flow.** LibreLane's own FAQ states it "Originally started as version 2.0 of OpenLane" and that OpenLane 1.0 "is in maintenance mode, but is not recommended at all for new designs and only exists to enable old designs to be re-taped out" [VENDOR: LibreLane FAQ].
2. **TinyTapeout is a LibreLane flow today.** Its GitHub hardening action and local-hardening guide both drive LibreLane; the FAQ still refers to "the OpenLane ASIC tool flow" in older text, so the FAQ is partly stale [VENDOR].
3. **No SKY130 or GF180 shuttle is open for submission today.** The only shuttle open on 2026-12-21 is **TTIHP27a** (IHP PDK), closing **2027-03-08**. The next SKY130 and GF180 shuttles (TTSKY27a, TTGF27a) are *planned estimates* for May 2027 and April 2027 [VENDOR: tinytapeout.com/runs].
4. **All three open PDKs are explicitly not production-qualified.** sky130 and gf180mcu are both labelled "experimental preview / alpha release"; IHP SG13G2 is "early access" and SG13CMOS5L "preview" — each with an explicit statement that it is *not intended for production use* [VENDOR].
5. **PDK maturity and shuttle availability are independent axes.** All three PDKs are below production qualification, yet all three are being fabricated on commercial shuttles today — the shuttle being open says nothing about PDK qualification.
6. **The OSS CAD Suite is a front-end/verification distribution only.** Its own README tool list contains no OpenROAD, KLayout, Magic, Netgen or OpenSTA, and its "PnR" section is FPGA place-and-route (nextpnr + bitstream projects). The earlier check summarised in the brief is **confirmed correct** [VENDOR].
7. **The back end has no apt route.** Ubuntu 24.04 packages KLayout, Magic and Netgen, but none of **OpenROAD, OpenSTA, LibreLane, ORFS or sby** appears in the host's apt package inventory; OpenROAD is explicitly recorded there as "not packaged at all" [PROJECT], and upstream documents no apt distribution for the others [VENDOR]. OpenROAD must come from ORFS (pre-built binaries, Docker/Bazel, or a source build).
8. **The most load-bearing gap for this sandbox is the absence of a container runtime or Nix.** LibreLane's documented install routes are Nix (recommended) or Docker, with "Python-only installations … presently unsupported and entirely at your own risk"; ORFS documents Docker/Bazel/pre-built binaries/source build [VENDOR].

---

## 2. Tool roles, licences and installation routes

"Front end" = RTL entry, simulation, synthesis, formal/verification; "back end" = physical design, layout, DRC/LVS, timing sign-off. Flow controllers span both. Installation route is stated for this host (Ubuntu 24.04, root without `sudo`, no Docker/Podman/Nix, 2 vCPU / 3.8 GiB RAM, no EDA tools installed).

| Tool | Layer | Role | Licence (where seen) | Route to install here | Source |
|---|---|---|---|---|---|
| **Yosys** | Front end (also first step of the back-end flows) | RTL synthesis framework; Verilog-2005, plus SystemVerilog via sv-elab/slang (IEEE 1800-2017/2023 subset) | ISC ("a GPL compatible license … similar … to the MIT license or the 2-clause BSD") — README + repo licence label | **apt** (0.33, a 2023 release) *or* OSS CAD Suite (current) *or* source build | [github.com/YosysHQ/yosys](https://github.com/YosysHQ/yosys) |
| **Verilator** | Front end / verification | Fastest Verilog/SystemVerilog simulator; compiles to C++/SystemC; lint | Dual: "either the GNU Lesser General Public License Version 3 or the Perl Artistic License Version 2.0" — README | **apt** (5.020) or OSS CAD Suite | [github.com/verilator/verilator](https://github.com/verilator/verilator) |
| **Icarus Verilog** | Front end / verification | Interpreted Verilog simulator (four-state / X-propagation reference) | GPL-2.0 — GitHub licence metadata | **apt** (12.0) | [github.com/steveicarus/iverilog](https://github.com/steveicarus/iverilog) |
| **cocotb** | Front end / verification | "framework empowering users to write VHDL and Verilog testbenches in Python" | BSD-3-Clause — README + repo licence label | **pip** (project inventory: cocotb 2.1.0 from PyPI); also bundled in OSS CAD Suite | [github.com/cocotb/cocotb](https://github.com/cocotb/cocotb) |
| **sby (formerly SymbiYosys)** | Front end / verification | "front-end driver program for Yosys-based formal hardware verification flows" | ISC; "the solvers and other components used by SBY come with their own license terms" — README | OSS CAD Suite (bundles sby + solvers); not apt-packaged | [github.com/YosysHQ/sby](https://github.com/YosysHQ/sby) |
| **GHDL / slang (+plugins)** | Front end / verification | VHDL and SystemVerilog front ends (standalone and as Yosys plugins) | not verified here | **apt** (ghdl); slang not packaged; OSS CAD Suite ships both | [github.com/YosysHQ/oss-cad-suite-build](https://github.com/YosysHQ/oss-cad-suite-build) |
| **GTKWave / Surfer** | Verification | Waveform viewers | not verified here | **apt** (gtkwave); both bundled in OSS CAD Suite | [github.com/YosysHQ/oss-cad-suite-build](https://github.com/YosysHQ/oss-cad-suite-build) |
| **OpenROAD** | Back end | "foundational application for semiconductor digital design"; autonomous RTL-GDSII flow engine; **PDK-independent**, validated per flow controller | BSD-3-Clause — README + repo licence label | **Not apt.** Via ORFS (Docker/Bazel/pre-built binaries/source) | [github.com/The-OpenROAD-Project/OpenROAD](https://github.com/The-OpenROAD-Project/OpenROAD) |
| **OpenROAD-flow-scripts (ORFS)** | Back end (flow controller) | "fully autonomous, RTL-GDSII flow"; Yosys for synthesis, KLayout for GDSII generation and DRC/LVS | Scripts BSD 3-Clause; tools/platforms/designs carry their own licences — README | Docker, Bazel, **pre-built binaries (incl. OpenROAD, Yosys, KLayout)**, or source build. No GitHub releases are published for the repo itself [UNVERIFIED bundle URL] | [github.com/The-OpenROAD-Project/OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) |
| **OpenSTA** | Back end (sign-off) | "gate level static timing verifier"; reads Verilog netlist, Liberty, SDC, SDF, SPEF, VCD/SAIF; Tcl interpreter | **GPL-3.0** — README + repo licence label | Not apt-packaged; normally built inside OpenROAD/ORFS or from source | [github.com/parallaxsw/OpenSTA](https://github.com/parallaxsw/OpenSTA) |
| **LibreLane** | Back end (flow controller) | "infrastructure library that enables the construction of digital implementation flows"; reference flows `Classic` and `Chip`; drives OpenROAD, Yosys, KLayout, Magic, Netgen, Verilator | Apache-2.0 (`.nix` files MIT) — README | **Nix (recommended) or Docker**; Python-only "presently unsupported and entirely at your own risk". Not apt-packaged | [github.com/librelane/librelane](https://github.com/librelane/librelane) |
| **OpenLane (1.0)** | Back end (flow controller, legacy) | "automated RTL to GDSII flow … OpenROAD, Yosys, Magic, Netgen and custom methodology scripts" | Apache-2.0 — repo licence metadata | Docker (x86-64, ARM64); maintenance mode only | [github.com/The-OpenROAD-Project/OpenLane](https://github.com/The-OpenROAD-Project/OpenLane) |
| **KLayout** | Back end | Layout viewer/editor; GDSII generation, DRC/LVS in ORFS and LibreLane; PDK ships KLayout tech + DRC/LVS rules | **GPL-3.0** — repo licence label | **apt** (0.28.16); upstream latest release v0.30.14 (2026-11-22) [VENDOR: releases API] | [github.com/KLayout/klayout](https://github.com/KLayout/klayout) |
| **Magic** | Back end | "venerable VLSI layout tool"; layout editing, extraction, DRC; PDK ships magic tech files and DRC/extract rules | UC Regents permissive notice ("Permission to use, copy, modify, and distribute … without fee is hereby granted"); repository licence detector reports no recognised SPDX licence | **apt** (8.3.105) | [github.com/RTimothyEdwards/magic](https://github.com/RTimothyEdwards/magic), [LICENSE](https://github.com/RTimothyEdwards/magic/blob/master/LICENSE) |
| **Netgen** | Back end | LVS: "a tool for comparing netlists"; hierarchical device-property-aware comparison | Repository `Copying` file contains the text of the **GNU General Public License, Version 1 (Feb 1989)**; README states no licence; GitHub detector reports no recognised licence → **scope unresolved** | **apt** (6.2.2401, packaged as `+dfsg1`) | [github.com/RTimothyEdwards/netgen](https://github.com/RTimothyEdwards/netgen), [Copying](https://github.com/RTimothyEdwards/netgen/blob/master/Copying) |
| **OSS CAD Suite** | Distribution | "binary software distribution for a number of open source software used in digital logic design" — RTL synthesis, formal verification, FPGA PnR, programming, simulation/testing | Build repo ISC; bundled tools keep their own licences | Download a release tarball, extract, set PATH (no apt packages, no container needed) | [github.com/YosysHQ/oss-cad-suite-build](https://github.com/YosysHQ/oss-cad-suite-build) |
| **Ciel + open_pdks** | PDK provisioning | "PDK package manager" (Ciel, formerly Volare) and PDK builder (open_pdks) that produce tool-ready views (`libs.ref` / `libs.tech`) for sky130 and gf180mcu | Apache-2.0 | Not apt-packaged; Ciel is the documented download path for LibreLane | [github.com/fossi-foundation/open-pdks](https://github.com/fossi-foundation/open-pdks) |

**Front-end / back-end split [INFERRED from the above sources]:** the front end is Yosys + Verilator/Icarus + cocotb + sby (+ GHDL/slang + wave viewers); the back end is OpenROAD/ORFS/LibreLane + OpenSTA + KLayout + Magic + Netgen. Yosys is the hinge: it is a front-end tool that every back-end flow controller calls first. The OSS CAD Suite covers the front end plus FPGA back end, but **not** the ASIC back end.

---

## 3. TinyTapeout

### 3.1 What it is and the shuttle model [VENDOR: [tinytapeout.com/faq](https://tinytapeout.com/faq/), [tinytapeout.com/runs](https://tinytapeout.com/runs/)]

TinyTapeout is a multi-project shuttle service that puts many small designs on one die so that a single project pays for one tile instead of a whole mask set. The model, as documented by the operator:

- **Tiles, not masks.** A project buys "tiles" of die area; the default project size is **1x1**, and larger sizes (1x2 and up) are purchased as extra tiles. Analog projects occupy **1x2 tiles** and may take at most **two analog slots** (so valid analog sizes are 1x2 or 2x2); analog slot availability per shuttle is shown on the shuttle status page.
- **Coupons and reserved tiles.** Workshop/programme coupons bundle tiles, DevKits and analog pins; redemption is what secures tiles, and "Redeeming secures your tiles; you can submit the design later, up to the shuttle deadline." Unused tiles do not carry over to a later shuttle, but can be transferred to another GitHub user before the deadline (DevKits cannot).
- **Deadline discipline.** "Submit it before the shuttle deadline"; a project can be updated "up to the tapeout deadline"; a failing GDS action blocks submission.
- **Lead time.** "The chips are taking between 6 and 9 months to manufacture. Then we need to do PCBA, test and order fulfillment. So expect up to 1 year's wait time!"

### 3.2 Shuttle availability as of 2026-12-21 [VENDOR: [tinytapeout.com/runs](https://tinytapeout.com/runs/)]

| Status | Run | Launched | Closes | Shuttle (foundry run) | Chips expected | Estimated shipping |
|---|---|---|---|---|---|---|
| **Open for submission** | TTIHP27a | 2026-12-10 | **2027-03-08** | IHP-2703 | 2027-07-12 | 2027-08-23 |
| Planned (estimates, "may change") | TTGF27a | — | April 2027 | — | — | October 2027 |
| Planned | TTSKY27a | — | May 2027 | — | — | November 2027 |
| Planned | TTGF27b | — | July 2027 | — | — | January 2028 |
| Planned | TTSKY27b | — | September 2027 | — | — | April 2028 |
| Planned | TTGF27c | — | October 2027 | — | — | April 2028 |
| Planned | TTSKY27c | — | December 2027 | — | — | June 2028 |
| Planned | TTGF28a | — | January 2028 | — | — | June 2028 |
| Recently closed | TTSKY26e | 2026-11-05 | 2026-11-30 | CI-2612 | 2027-05-25 | 2027-06-25 |
| Recently closed | TTSKY26d | 2026-09-22 | 2026-11-30 | CI-2612 | 2027-05-25 | 2027-06-25 |
| Recently closed | TTGF26g / TTGF26f / TTGF26e | 2026-12-07 / 2026-11-27 / 2026-11-27 | 2026-12-11 / 2026-12-07 / 2026-12-07 | w.s Run #3 | 2027-05-12 | 2027-06-09 |
| Recently closed | TTBOAT26 | 2026-11-02 | 2026-12-07 | w.s Run #3 | 2027-05-12 | 2027-06-09 |
| Recently closed | TTIHP26b | 2026-07-27 | 2026-09-21 | IHP-2609 | 2027-06-30 | 2027-09-20 |
| Recently closed | TTSKY26c | 2026-05-26 | 2026-09-07 | CI-2609 | 2027-03-11 | 2027-04-11 |

Reading of the table [INFERRED]: the **only actionable submission window today is an IHP shuttle**; the next SKY130 window is a *planned* May-2027 deadline, and the next GF180 window a *planned* April-2027 deadline, both explicitly labelled estimates by the operator. A SKY130 project therefore cannot be submitted to a TinyTapeout shuttle today, and a GF180 or IHP project only to a future/current shuttle respectively. TinyTapeout shuttles are organised in three families: SKY130 via ChipFoundry (`CI-…` runs), GF180 via wafer.space (`w.s …` runs), and IHP via IHP (`IHP-…` runs) [VENDOR: run/shuttle names on the same page; [open_pdks README](https://github.com/fossi-foundation/open-pdks) states that shuttle services as of September 2025 use sky130A, sky130B (Cadence, Chip Foundry) and gf180mcuD (Wafer.Space)].

### 3.3 The tool flow TinyTapeout uses [VENDOR]

- **Submission/hardening action:** `TinyTapeout/tt-gds-action` — "GitHub action for hardening your Tiny Tapeout design into a manufacturable GDS file" (Apache-2.0). Its most recent commit (2026-12-08) is `chore: bump LibreLane to 3.1.0rc1 for ihp-sg13cmos5l`, and the action is pinned per shuttle (e.g. tag `ttihp27a`) with a `LIBRELANE_VERSION` value in the workflow.
- **Support tooling:** `TinyTapeout/tt-support-tools` (Apache-2.0) — validates `info.yaml`, creates the datasheet, renders SVG/PNG from GDS, reports routing/utilisation and Yosys warnings, "creates a little TCL shim that tells **LibreLane** where the source is and the name of the top module", and can harden locally.
- **Local hardening guide** [VENDOR: [tinytapeout.com/guides/local-hardening](https://tinytapeout.com/guides/local-hardening/)] documents: Python 3.11+ and "a recent version of Docker"; `pip install librelane==$LIBRELANE_TAG`; and per-PDK settings:

| TinyTapeout PDK selection | `PDK` variable | `LIBRELANE_TAG` in the guide |
|---|---|---|
| SKY130 | `sky130A` | `3.0.17` |
| GF180MCU | `gf180mcuD` | `3.0.14` |
| IHP | `ihp-sg13cmos5l` | `3.1.0.dev8` |

  The guide also instructs using "the LibreLane version that your shuttle's GitHub Action uses", read from `tt-gds-action/action.yml` at the shuttle's tag, and notes that LibreLane itself selects the PDK version. Design inspection after hardening is done via `--open-in-openroad` (OpenROAD GUI) and `--open-in-klayout`, and `--create-png` renders the GDS.
- **Silicon provenance of the flow** [VENDOR: [LibreLane FAQ](https://github.com/librelane/librelane/blob/main/docs/source/faq.md)]: "LibreLane/OpenLane 2.0 has been silicon-proven … having been used for **all Tiny Tapeout shuttles since 3.5**".
- **Staleness note** [INFERRED]: the FAQ still describes `config.tcl` as "config file for the **OpenLane** ASIC tool flow", while the guide and action now use LibreLane — the FAQ text lags the actual flow. The FAQ's clock-constraint example is nevertheless annotated "based on **LibreLane's** default constraints (base.sdc)".

### 3.4 Tile grid and area limits [VENDOR: [tinytapeout.com/faq](https://tinytapeout.com/faq/)]

- "For **TT04 to TT10**, the standard tile size is about **160x100 um**. This is enough for about **1000 digital logic gates**, depending on their size." — the statement is explicitly scoped to TT04–TT10; **no official tile geometry for later shuttles was found** [UNVERIFIED for TT11+/TT26x/TT27x].
- Project size is set in `info.yaml` (`tiles: "1x2"` …); sizes can be experimented with before purchase ("You can experiment with different tile sizes without purchasing them").
- Area pressure is visible in the flow itself: "If the GDS action starts taking 20-25 minutes or more, especially if it later fails during placement or routing, your design may be running out of available tile area"; default placement target density is **60%**, and "Some people have successfully increased the target density to around **62%**".
- Fixed pin interface: `clk`, `nreset` (active-low reset), **8 inputs**, **8 outputs**, **8 bidirectional IOs**.
- Clock: "At least 50MHz"; the demo board's microcontroller generates the main clock, and one `ui_in` pin may be used as an auxiliary clock (a documented two-clock SDC example exists).

### 3.5 What the shuttle delivers [VENDOR: FAQ + runs page]

- A submitted project yields GDS/LEF artefacts from the GDS action, which are "added to the Tiny Tapeout submission"; the operator fabricates the die.
- Purchasers receive a **DevKit** = one **demo board** + one **breakout board** (pre-assembled); the breakout board contains the shuttle's ASIC. "You only get 1 chip"; more chips require ordering more DevKit PCBs.
- **No bare dies are sold**, and the chip cannot be bought separately; the documented options are to desolder from the breakout board or buy an ASIC kit "when one appears in the shop" (not guaranteed per shuttle).
- GF180-based shuttles deliver a **chip-on-board (COB)** part (die bonded directly to the PCB) "and therefore cannot be removed".
- Shipping addresses are collected **after** manufacture, not at submission.

---

## 4. PDK maturity vs shuttle availability (kept deliberately separate)

| PDK | What it is | Maturity statement (verbatim, from the PDK's own README) | Production-qualified? | Shuttle availability for this PDK (operator's statements) | PDK repo activity |
|---|---|---|---|---|---|
| **SkyWater SKY130** (`sky130A`, `sky130B`) | 180nm–130nm hybrid CMOS; 1 local-interconnect, 5 metal, poly resistors, optional MiM, SONOS, HV devices. "mature 180nm-130nm hybrid technology originally developed internally by Cypress Semiconductor" | Heading: "**Current Status -- Experimental Preview**". "Google and SkyWater are currently treating the current content as an **experimental preview/ alpha release**." "the open source PDK **is not intended to be used for production settings at this current time**. It should be usable for doing test chips and initial design verification (but this is not guaranteed)." | **No** — vendor says not for production; production tag promised "when ready to do production design" | sky130A is the TinyTapeout SKY shuttle PDK (FAQ submission error names `sky130A`; `ttsky-verilog-template` = "SKY130 (ChipFoundry) shuttles"). **No SKY shuttle open today**; next is planned TTSKY27a (May 2027, estimate) | `main` branch last commit **2023-05-29** per the repo page; other branches pushed 2026-12-01. Apache-2.0 |
| **GlobalFoundries GF180MCU** (`gf180mcuD`) | 0.18 µm 3.3V/6V MCU process | Heading: "**Current Status -- Experimental Preview**". Identical wording to sky130: "experimental preview / alpha release"; "the open source PDK **is not intended to be used for production settings at this current time**"; "usable for doing test chips and initial design verification (but this is not guaranteed)" | **No** — same vendor statement | gf180mcuD is the wafer.space / TinyTapeout GF shuttle PDK; TTGF26g/f/e/d/c closed 2026-12-07/11. **No GF shuttle open today**; next is planned TTGF27a (April 2027, estimate) | Last push **2023-05-31** → dormant. Apache-2.0 |
| **IHP SG13G2** (and `ihp-sg13cmos5l`) | 0.13 µm SiGe:C BiCMOS; npn-HBT f_T/f_max up to 350/450 GHz; SG13CMOS5L is the CMOS-only variant with a reduced metal stack | Heading: "**Current status -- Early Access (SG13G2) / Preview (SG13CMOS5L)**". "the open-source SG13G2 PDK is currently provided under **early access and is not yet intended for production use**." "The open-source SG13CMOS5L PDK remains in **preview status** and is likewise **not intended for production use** at this time." | **No** — vendor says not for production | IHP-2703 shuttle is the **only shuttle open for submission today** (TTIHP27a, closes 2027-03-08). IHP's own MPW price list describes SG13CMOS5L as "A CMOS technology offered for **open-source education designs**" | Actively maintained (pushed **2026-12-21**); latest release 2026-11-19. Apache-2.0 |
| **open_pdks** (builder) | "Automatic setup of PDKs for open-source tools from foundry sources"; builds sky130A/B and gf180mcuA–D; IHP "already comes pre-built" in the same format | Not a PDK; a builder. "running it is like running a compiler … difficult, time consuming, and resource-intensive" — hence Ciel, the pre-built PDK package manager | n/a | "Existing shuttle services as of this writing (September 2025) use sky130A, sky130B (Cadence, Chip Foundry), and gf180mcuD (Wafer.Space)" | Renamed to `fossi-foundation/open-pdks` (the `RTimothyEdwards/open_pdks` URL redirects); pushed 2026-12-19. Apache-2.0 |

Sources for the table: [google/skywater-pdk](https://github.com/google/skywater-pdk) · [google/gf180mcu-pdk](https://github.com/google/gf180mcu-pdk) · [IHP-GmbH/IHP-Open-PDK](https://github.com/IHP-GmbH/IHP-Open-PDK) · [fossi-foundation/open-pdks](https://github.com/fossi-foundation/open-pdks) · [IHP MPW schedule & price list](https://www.ihp-microelectronics.com/services/research-and-prototyping-service/mpw-prototyping-service/schedule-price-list) · [TinyTapeout runs](https://tinytapeout.com/runs/) · [LibreLane `about_pdks.md`](https://github.com/librelane/librelane/blob/main/docs/source/usage/about_pdks.md).

**Explicitly not conflated:** all three PDKs are *not* production-qualified, while all three are *simultaneously* on commercial shuttles. Shuttle availability is an operator statement about deadlines, tiles and deliverables; PDK maturity is a foundry statement about qualification. Neither implies the other.

Additional PDK facts worth recording: LibreLane treats **`sky130A` as the default sky130 variant** and **`gf180mcuD` as the default (and only supported) gf180mcu variant** — "gf180mcuA/B/C … were never used and are not supported by LibreLane", and "any and all future shuttles based on the Google/GlobalFoundries 180nm process will require gf180mcuD as per GlobalFoundry's recommendation" [VENDOR: `about_pdks.md`]. Each open PDK is Apache-2.0; the PDK *content* is licensed by the PDK authors, and the project's own licence cannot grant rights over PDK material [PROJECT: `docs/license-decision.md`].

---

## 5. Working combinations — what is documented end to end

| # | Combination | Status | Evidence |
|---|---|---|---|
| 1 | **Yosys → OpenROAD (via ORFS) → KLayout** for GDSII + DRC/LVS, on `sky130hd`, `sky130hs`, `nangate45`, `asap7`, `gf180`, `ihp-sg13g2` | **Verified (documented).** ORFS README gives the RTL-GDSII timeline: "Synthesis (Yosys) … Finishing: Metal Fill insertion; Signoff timing report; **Generate GDSII (KLayout)**; **DRC/LVS check (KLayout)**" | [ORFS README](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts); platform list verified from the official repo tree via GitHub contents API (`flow/platforms`: asap7, common, gf180, gt2n, ihp-sg13g2, nangate45, sky130hd, sky130hs, sky130io, sky130ram) |
| 2 | **ORFS ships its own official designs** across those platforms | **Verified (documented).** `flow/designs/src` (API listing): aes, ariane, gcd, ibex_sv, jpeg, riscv32i, picorv32, uart, cva6, tinyRocket, tpu, microwatt, swerv, mempool_group, black_parrot … ; `flow/designs/<platform>`: asap7, gf12, gf55, gf180, gt2n, ihp-sg13g2, nangate45, sky130hd, sky130hs, 3d | [ORFS repo tree](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/master/flow) (read 2026-12-21 via GitHub contents API) |
| 3 | **LibreLane (Classic flow) → OpenROAD + Yosys + KLayout + Magic + Netgen (+ Verilator)** on `sky130`, `gf180mcu`, `ihp-sg13g2` (beta) | **Verified (documented).** LibreLane FAQ comparison table: "Open-Source PDK Support … LibreLane: `sky130`, `gf180mcu`, `ihp-sg13g2` (beta)". The step modules in the repo confirm the tool set: `yosys.py`, `pyosys.py`, `openroad.py`, `klayout.py`, `magic.py`, `netgen.py`, `verilator.py`, `checker.py`, `odb.py` | [LibreLane FAQ](https://github.com/librelane/librelane/blob/main/docs/source/faq.md); step list read from the official repo tree via GitHub contents API (`librelane/steps`) |
| 4 | **TinyTapeout submission flow**: `tt-gds-action` (LibreLane) + `tt-support-tools` + shuttle-pinned PDK | **Verified (documented by the operator).** Action README ("hardening your Tiny Tapeout design into a manufacturable GDS file"); latest commit bumps LibreLane for `ihp-sg13cmos5l`; support tools "tells LibreLane where the source is"; FAQ: LibreLane used for "all Tiny Tapeout shuttles since 3.5" | [tt-gds-action](https://github.com/TinyTapeout/tt-gds-action) · [tt-support-tools](https://github.com/TinyTapeout/tt-support-tools) · [local hardening guide](https://tinytapeout.com/guides/local-hardening/) |
| 5 | **TinyTapeout local hardening on a workstation**: Docker + Python ≥3.11 + `librelane==3.0.17` (sky130A) / `3.0.14` (gf180mcuD) / `3.1.0.dev8` (ihp-sg13cmos5l), then OpenROAD GUI + KLayout for inspection | **Verified (documented).** Explicit `PDK`/`LIBRELANE_TAG` table; `tt_tool.py --harden`, `--open-in-openroad`, `--open-in-klayout`, `--create-png` | [local hardening guide](https://tinytapeout.com/guides/local-hardening/) |
| 6 | **Magic layout + Netgen LVS + KLayout DRC** on sky130/gf180mcu with PDK-supplied tech files | **Partially verified.** The PDK layer is documented: open_pdks produces per-library views "`mag` Magic layout files, `maglef` Magic LEF files, `lib`, `lef`, `gds`, `spice`, `verilog`, `xschem`" and `libs.tech` holds "the EDA tool setups". The **end-to-end run itself was not executed** here | [open_pdks README](https://github.com/fossi-foundation/open-pdks) · [Magic](https://github.com/RTimothyEdwards/magic) · [Netgen](http://opencircuitdesign.com/netgen/welcome.html) |
| 7 | **ORFS → Magic / Netgen sign-off** | **Not documented / [UNVERIFIED].** ORFS's documented finishing steps use **KLayout** for DRC/LVS; Magic and Netgen appear in the *OpenLane* lineage (OpenLane description: "OpenROAD, Yosys, Magic, Netgen and custom methodology scripts"), not in the ORFS README | [ORFS README](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) vs [OpenLane repo](https://github.com/The-OpenROAD-Project/OpenLane) |
| 8 | **apt Yosys 0.33 → OpenROAD (source/pre-built) → apt KLayout/Magic/Netgen**, on this host | **[UNVERIFIED]** — plausible but not documented and not executed. No support matrix found; OpenROAD is not apt-packaged; the host has 3.8 GiB RAM and no container runtime | [PROJECT] `docs/cloud-environment.md`; [VENDOR] ORFS/OpenROAD READMEs |
| 9 | **OSS CAD Suite alone → ASIC back end** | **Does not work as documented.** The suite's own tool list contains no OpenROAD, KLayout, Magic, Netgen or OpenSTA, and its "PnR (Place and Route)" section is FPGA-only (nextpnr + IceStorm/Trellis/Oxide/Apicula/Peppercorn) | [OSS CAD Suite README](https://github.com/YosysHQ/oss-cad-suite-build) |
| 10 | **OpenLane 1.0 → sky130 / gf180mcu** | **Documented, but not recommended for new work.** "It is in maintenance mode, but is not recommended at all for new designs and only exists to enable old designs to be re-taped out" | [LibreLane FAQ](https://github.com/librelane/librelane/blob/main/docs/source/faq.md) |
| 11 | **SiliconCompiler → sky130 / gf180mcu / asap7** | **[UNVERIFIED]** — appears only as a row in LibreLane's comparison table; not audited here | [LibreLane FAQ](https://github.com/librelane/librelane/blob/main/docs/source/faq.md) |

**Reading of the combination table [INFERRED]:** the two flows that are documented as complete RTL-to-GDSII stacks are **ORFS** (Yosys + OpenROAD + KLayout, many platforms including sky130hd/hs, gf180, ihp-sg13g2) and **LibreLane** (Yosys + OpenROAD + KLayout + Magic + Netgen, PDKs sky130, gf180mcu, ihp-sg13g2-beta). TinyTapeout's production path is LibreLane-based and is the only combination here with an explicit silicon-proven claim tied to a shuttle operator. Nothing in the evidence read gives Magic/Netgen a role inside ORFS, so "Yosys → OpenROAD → Magic/Netgen" should not be assumed.

---

## 6. Version-compatibility evidence (and what does not exist)

| Scope | Documented statement | Source |
|---|---|---|
| ORFS ↔ OpenROAD | "Only the latest version of OpenROAD is guaranteed to work with the latest version of ORFS." And: "The versions of OpenROAD, Yosys and Klayout provided by other third-party vendors are not guaranteed to work with ORFS." | [ORFS README](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) |
| LibreLane ↔ PDK | "LibreLane is tested with a specific revision of Open PDKs. By default, LibreLane will attempt to download a build done with that revision using Ciel." "Versions of the PDKs are exactly equal to the `open_pdks` revision they were built with." | [LibreLane `about_pdks.md`](https://github.com/librelane/librelane/blob/main/docs/source/usage/about_pdks.md) |
| TinyTapeout ↔ LibreLane ↔ PDK | Pin `LIBRELANE_TAG` per PDK and "Use the LibreLane version that your shuttle's GitHub Action uses: open `tt-gds-action/action.yml` at the tag from your project's `.github/workflows/gds.yaml` (e.g. `ttihp27a`) and look for `LIBRELANE_VERSION`". "LibreLane also selects the PDK version, so a different LibreLane version may harden your project with a different PDK version." | [local hardening guide](https://tinytapeout.com/guides/local-hardening/) |
| IHP ↔ tool versions | The IHP-Open-PDK README advertises a "Tool versions (tested with)" record in `versions.txt`. **The file could not be retrieved in this environment** (the raw-content host was refused), so its contents are [UNVERIFIED] | [IHP-Open-PDK README](https://github.com/IHP-GmbH/IHP-Open-PDK) |
| OpenROAD ↔ PDK | "The OpenROAD application is **PDK independent**. However, it has been tested and validated with specific PDKs in the context of various flow controllers. **OpenLane supports SkyWater 130nm and GlobalFoundries 180nm.** OpenROAD-flow-scripts supports several public and private PDKs including: GF180 - 180nm, SKY130 - 130nm, Nangate45 - 45nm, ASAP7 - Predictive FinFET 7nm" | [OpenROAD README](https://github.com/The-OpenROAD-Project/OpenROAD) |
| LibreLane ↔ OpenLane | "Originally started as version 2.0 of OpenLane, LibreLane is a piece of software for ASIC implementation … currently maintained under the stewardship of the FOSSi Foundation." "An OpenLane 1-compatible flow named 'Classic' exists, but is **in beta pending further silicon validation**." "LibreLane, having started as OpenLane 2.0, is a complete re-imagining of OpenLane" | [LibreLane FAQ](https://github.com/librelane/librelane/blob/main/docs/source/faq.md); [Migrating from OpenLane](https://github.com/librelane/librelane/blob/main/docs/source/getting_started/migrants/index.md) |
| Cross-tool matrix (Verilator / cocotb / sby / OpenSTA combinations) | **No documented compatibility matrix found.** sby states that "the solvers and other components used by SBY come with their own license terms" but publishes no version matrix; OpenSTA documents its own build toolchain (cmake, clang/gcc, tcl, swig, bison, flex) rather than flow-level compatibility | [sby README](https://github.com/YosysHQ/sby); [OpenSTA README](https://github.com/parallaxsw/OpenSTA) |

**Practical consequence [INFERRED]:** the only reliable version contract in the open ASIC stack is *"take the flow's own bundled tool set"* — ORFS guarantees its own OpenROAD/Yosys/KLayout bundle, LibreLane bundles a verified environment ("same tools, same flow, same configuration; same result"), and TinyTapeout pins LibreLane per shuttle. Mixing an apt-packaged Yosys (0.33) with a flow controller that expects its bundled Yosys has no documented support.

---

## 7. OSS CAD Suite: verified tool list and the resulting back-end gap

**Finding — the earlier observation is confirmed.** Reading the OSS CAD Suite README's own tool list on 2026-12-21, it bundles (by its own categories):

- **RTL Synthesis:** Yosys, Amaranth, Migen, ABC, GHDL, Slang (+ "GHDL plugin", "Slang plugin")
- **Formal Tools:** sby (formerly SymbiYosys), mcy, eqy, sby-gui, aiger, avy, Boolector, Yices 2, Super prove, Pono, Z3, Bitwuzla, rIC3
- **PnR (Place and Route):** nextpnr (generic, ice40, ecp5, nexus, himbaechel: gowin, gatemate, machxo2) plus the FPGA bitstream projects (IceStorm, Trellis, Oxide, Apicula, Peppercorn) and FPGA board programmers (openFPGALoader, dfu-util, ecpprog, ecpdap, fujprog, openocd)
- **Simulation/Testing:** GTKWave, Surfer, Verilator, Icarus Verilog, cocotb
- **Support libraries:** Python 3

**It does not list OpenROAD, KLayout, Magic, Netgen or OpenSTA** [VENDOR: [oss-cad-suite-build README](https://github.com/YosysHQ/oss-cad-suite-build)].

Consequences [INFERRED]: (a) the suite is an excellent **front-end + verification + FPGA** distribution and covers Yosys, ABC, GHDL, slang, sby/mcy/eqy with all four SMT solvers, Verilator, Icarus Verilog, cocotb and wave viewers — matching the project's stated front-end need; (b) its "PnR" section is FPGA place-and-route, so it provides **no ASIC back end**; (c) the ASIC back end therefore requires a **separate installation path** (ORFS or LibreLane, each bringing its own OpenROAD and, for LibreLane, KLayout/Magic/Netgen).

Current release at the time of audit: tag **`2026-12-20`**, published 2026-12-20T05:44:58Z [VENDOR: GitHub releases API]. The README also warns that "Base images for building various releases are updated 2026-07-28" and that Linux builds use "Ubuntu 26.04 distribution development packages … packaged in such a way so it can be used on any Linux distribution". The project's inventory expects the tarball to work on Ubuntu 24.04 but flagged that as expected-to-work rather than verified [PROJECT].

---

## 8. Front end vs back end, and apt vs build/download on Ubuntu 24.04

**Roles** [INFERRED from §2 sources]: front end = RTL simulation, testbench, synthesis and formal (Verilator, Icarus Verilog, cocotb, GTKWave/Surfer, Yosys, GHDL, slang, sby + solvers). Back end = physical design, layout, DRC/LVS and timing sign-off (OpenROAD, ORFS, LibreLane, OpenSTA, KLayout, Magic, Netgen). Flow controllers (ORFS, LibreLane) sit on top of both. Yosys is the shared hinge.

**Availability on this host** — from the project's own Phase 0 apt inspection [PROJECT: `docs/cloud-environment.md`], consistent with the brief for this audit:

| Route | Tools |
|---|---|
| **apt (Ubuntu 24.04 noble)** | `verilator` **5.020-1**, `iverilog` **12.0-2build2**, `yosys` **0.33-5build2**, `klayout` **0.28.16**, `magic` **8.3.105+ds.1-1.1**, `netgen` **6.2.2401+dfsg1-1.1build3**, `ghdl`, `gtkwave`, `xschem`, `ngspice` |
| **pip** | `cocotb` (project inventory: 2.1.0 from PyPI); LibreLane itself (`pip install librelane==$TAG`) is documented but explicitly "unsupported" without a container/Nix environment |
| **Download a release tarball** | OSS CAD Suite (`2026-12-20`); ORFS pre-built binaries ("including OpenROAD, Yosys and Klayout") |
| **Build or container only** | OpenROAD / ORFS (Docker, Bazel, pre-built binaries, or source build), LibreLane (Nix or Docker), OpenSTA, sby (or via the OSS CAD Suite) |
| **Not packaged at all** | `openroad`, `verible`, `slang`, `cocotb` [PROJECT]; OpenSTA, LibreLane, ORFS and sby are likewise absent from the apt inventory [PROJECT], and none of their upstream docs describes an apt package [VENDOR] |

Version-skew observations [INFERRED]: apt KLayout **0.28.16** vs upstream **v0.30.14 (2026-11-22)**; apt Yosys **0.33** (a 2023 release) vs the current Yosys in the suite; apt Netgen is packaged with a `+dfsg1` suffix, which normally indicates repackaging after removing non-free content — a signal consistent with the unresolved licence question for netgen. The project's inventory already warns: "**Do not mix** apt Yosys and suite Yosys inside one flow: version skew changes synthesis results."

---

## 9. Licence and attribution (commercial-use relevance)

| Component | Licence | Where seen | Note for commercial use |
|---|---|---|---|
| Yosys | **ISC** | README text + repository licence label | Permissive, GPL-compatible. Third-party parts (ABC, libs) have their own terms — **not verified here** |
| sby | **ISC** | README ("SBY itself is licensed under the ISC license") | Permissive; solvers bundled by the suite carry their own terms |
| Verilator | **LGPL-3.0 or Artistic-2.0 (dual)** | README | Copyleft-ish LGPL branch; the Artistic-2.0 alternative is the usual permissive choice |
| cocotb | **BSD-3-Clause** | README + repository licence label | Permissive |
| Icarus Verilog | **GPL-2.0** | repository licence metadata | Copyleft; matters if the simulator is redistributed or modified |
| OpenROAD | **BSD-3-Clause** | README + repository licence label | Permissive |
| OpenROAD-flow-scripts | **BSD-3-Clause (build/run scripts)**; tools, platforms and designs each carry their own licence | README | Permissive for the scripts; the per-component licences must be checked before redistribution |
| **OpenSTA** | **GPL-3.0** | README + repository licence label | **Copyleft.** OpenSTA is a component of the OpenROAD/ORFS stack; a commercially redistributed flow that includes it inherits GPL-3.0 obligations |
| **KLayout** | **GPL-3.0** | repository licence label + API metadata | **Copyleft.** Using it as a tool is ordinary use; redistributing a modified binary or linking it is constrained |
| **Magic** | UC Regents permissive notice: "Permission to use, copy, modify, and distribute this software and its documentation for any purpose and without fee is hereby granted, provided that the above copyright notice appear in all copies." The same file adds: "Export of this software outside of the United States of America may require an export license." | `LICENSE` file, read from the repository | **Non-copyleft / permissive**, but the licence text carries an **export-control caveat** and GitHub's detector reports no recognised SPDX licence — obtain legal review before commercial redistribution |
| **Netgen** | Repository `Copying` contains **GNU GPL Version 1** text; README states no licence; GitHub detector reports no recognised licence | `Copying`, read from the repository | **Unresolved.** If GPL-1.0 applies to the code, it is copyleft. Treat as unclear until confirmed |
| LibreLane | **Apache-2.0**, except `.nix` files (MIT); "LibreLane and the LibreLane logo are trademarks of the FOSSi Foundation" | README | Permissive with trademark restrictions |
| OpenLane (1.0) | **Apache-2.0** | repository licence metadata | Permissive; legacy flow |
| open_pdks / Ciel | **Apache-2.0** | README | Permissive |
| SKY130 PDK | **Apache-2.0** ("Copyright 2020 SkyWater PDK Authors") | README licence section | Permissive for the PDK files; Google distributes it "on an 'AS IS' BASIS, WITHOUT WARRANTIES"; the *process* and fabrication are separate |
| GF180MCU PDK | **Apache-2.0** ("Copyright 2022 GlobalFoundries PDK Authors") | README licence section | Same caveats |
| IHP Open PDK | **Apache-2.0** ("Copyright 2025 IHP PDK Authors") | README licence section | Same caveats |
| TinyTapeout tooling (`tt-gds-action`, `tt-support-tools`, `ttsky-verilog-template`) | **Apache-2.0** | repository licence metadata / README | Permissive |
| OSS CAD Suite (build repo) | **ISC** | repository licence metadata | Permissive; the bundled tools keep their own licences (see rows above) |

Attribution obligations worth honouring in the project's own repository: the Apache-2.0 PDK and LibreLane notices; the ISC/BSD/Artistic notices for Yosys, OpenROAD, cocotb, Verilator; the UC Regents notice for Magic; and the GPL-3.0 notices for OpenSTA and KLayout if their binaries are redistributed. The project's own licence decision remains **pending** and no licence was chosen here [PROJECT: `docs/license-decision.md`].

---

## 10. Uncertainties and unresolved questions

1. **IHP `versions.txt` not read.** The IHP-Open-PDK README points to a "Tool versions (tested with)" record, but the raw-content host for that file was refused in this environment. The IHP tool-version matrix is therefore unverified. *(Unresolved; would need a different retrieval path.)*
2. **TinyTapeout IHP PDK naming conflict.** The FAQ's submission-error text refers to a shuttle "using `ihp-sg13g2`", while the local-hardening guide and the `tt-gds-action` commit history use **`ihp-sg13cmos5l`**. Which one current IHP shuttles actually use is not settled by the sources read. *(Unresolved.)*
3. **Tile geometry after TT10.** The only official tile-size statement found is scoped "For TT04 to TT10 … about 160x100 um … about 1000 digital logic gates". No official figure was found for later shuttles, including the currently open IHP shuttle. *(Not stated in sources.)*
4. **No SKY130/GF180 submission window today.** Whether a SKY130 design could be submitted to a TinyTapeout shuttle in this project's timeline depends on planned shuttles whose dates the operator labels as estimates. *(Operator statement; dates may change.)*
5. **Netgen licence scope.** GPL-1 text in `Copying`, no licence statement in the README, and no recognised licence in the repository metadata; the `+dfsg1` packaging suffix suggests downstream repackaging. *(Unresolved.)*
6. **Magic current stable version.** The opencircuitdesign.com page (last updated 2006) names 7.1 as the current released version; the GitHub README's release notes reference 8.x series with 8.1 stable / 8.2 development; Ubuntu 24.04 packages 8.3.105. No single source read here states which 8.x is current. *(Not stated in sources.)*
7. **ORFS pre-built binary bundle location.** The README documents that pre-built binaries exist "including OpenROAD, Yosys and Klayout", and LibreLane's comparison table calls them ".deb (x86-64)", but the ORFS GitHub repository publishes **no releases** (verified via the releases API), so the exact bundle URL was not verified. *(Unverified.)*
8. **TinyTapeout pricing.** The FAQ answers "What is the price?" only with a pointer to a calculator; no price figure is stated in any source read. *(Not stated in sources.)*
9. **No execution verification.** This audit is documentation-based. No tool was installed, no flow was run, no design was hardened, and no DRC/LVS/timing result was produced. Combinations in §5 marked *verified* are verified **as documented by their own project**, not as observed working here.
10. **apt ↔ flow-controller compatibility.** No documented support matrix links apt-packaged Yosys 0.33 / KLayout 0.28.16 / Magic 8.3.105 / Netgen 6.2.2401 to ORFS or LibreLane. LibreLane and ORFS both expect their own bundled tool sets. *(Unverified.)*
11. **Not audited:** SiliconCompiler (only a row in LibreLane's comparison table), the proprietary PDK rows in OpenROAD's README (NDA-restricted, "cannot be provided"), and the analog/mixed-signal PDK flows (xschem/ngspice/OpenEMS) beyond their mere presence in the IHP PDK.
12. **FAQ staleness.** The TinyTapeout FAQ still says "We are using the open source Skywater 130nm PDK" and refers to "the OpenLane ASIC tool flow", although the runs page shows SKY/GF/IHP shuttles and the current action uses LibreLane. Treat the FAQ as authoritative for *policy* (tiles, deadlines, deliverables) and the action/guide as authoritative for the *tool flow*. *(Inferred.)*

---

## 11. Source index (all retrieved 2026-12-21)

Primary documentation and repository sources:

- Tiny Tapeout — [FAQ](https://tinytapeout.com/faq/) · [Chips / shuttle status](https://tinytapeout.com/runs/) · [Tech specs](https://tinytapeout.com/specs/) · [Hardening locally](https://tinytapeout.com/guides/local-hardening/) · [tt-gds-action](https://github.com/TinyTapeout/tt-gds-action) · [tt-support-tools](https://github.com/TinyTapeout/tt-support-tools) · [ttsky-verilog-template](https://github.com/TinyTapeout/ttsky-verilog-template)
- PDKs — [google/skywater-pdk](https://github.com/google/skywater-pdk) · [skywater-pdk docs](https://skywater-pdk.readthedocs.io/) · [google/gf180mcu-pdk](https://github.com/google/gf180mcu-pdk) · [gf180mcu-pdk docs](https://gf180mcu-pdk.readthedocs.io/) · [IHP-Open-PDK](https://github.com/IHP-GmbH/IHP-Open-PDK) · [IHP MPW schedule & price list](https://www.ihp-microelectronics.com/services/research-and-prototyping-service/mpw-prototyping-service/schedule-price-list) · [fossi-foundation/open-pdks](https://github.com/fossi-foundation/open-pdks)
- Flows and tools — [LibreLane](https://github.com/librelane/librelane) · [LibreLane docs](https://librelane.readthedocs.io/en/latest/) · [LibreLane FAQ](https://github.com/librelane/librelane/blob/main/docs/source/faq.md) · [LibreLane `about_pdks.md`](https://github.com/librelane/librelane/blob/main/docs/source/usage/about_pdks.md) · [Migrating from OpenLane](https://github.com/librelane/librelane/blob/main/docs/source/getting_started/migrants/index.md) · [OpenLane 1.0](https://github.com/The-OpenROAD-Project/OpenLane) · [OpenROAD](https://github.com/The-OpenROAD-Project/OpenROAD) · [OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) · [OpenSTA](https://github.com/parallaxsw/OpenSTA) · [Yosys](https://github.com/YosysHQ/yosys) · [sby](https://github.com/YosysHQ/sby) · [Verilator](https://github.com/verilator/verilator) · [cocotb](https://github.com/cocotb/cocotb) · [Icarus Verilog](https://github.com/steveicarus/iverilog) · [KLayout](https://github.com/KLayout/klayout) · [Magic](https://github.com/RTimothyEdwards/magic) · [Magic info page](http://opencircuitdesign.com/magic/magic7.html) · [Netgen](https://github.com/RTimothyEdwards/netgen) · [Netgen info page](http://opencircuitdesign.com/netgen/welcome.html) · [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build) · [OSS CAD Suite release 2026-12-20](https://github.com/YosysHQ/oss-cad-suite-build/releases/tag/2026-12-20)
- Project records — `docs/cloud-environment.md`, `docs/project-status.md`, `docs/license-decision.md` (this workspace)

Repository metadata (licence identifiers, default branches, last-push dates, release tags and file/directory trees) were read on 2026-12-21 through the GitHub REST API for the official repositories listed above.
