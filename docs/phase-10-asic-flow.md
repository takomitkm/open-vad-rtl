# Phase 10 — Open-PDK ASIC Flow and Physical Implementation (Audit + Blocker)

Date: 2026-12-23. Status: **BLOCKED** — no credible open-PDK flow can be completed in the
currently available local environment without a user decision/authorization.

## Environment audit (verified locally)

| Item | Result |
|---|---|
| `openroad` | MISSING |
| `opensta` | MISSING (apt candidate is a 2019 snapshot `0~20191111gitc018cb2+dfsg-1.1`) |
| `klayout` | MISSING (apt candidate 0.30.0) |
| `magic` | MISSING (apt candidate 8.3.105) |
| `netgen` | MISSING (apt candidate 6.2.2601) |
| OpenLane / LibreLane | MISSING |
| PDK (sky130 / gf180 / sg13g2) | not present under `/home/takomi` or elsewhere in WSL |
| Yosys | 0.52-2 (generic synthesis only; no PDK standard-cell library) |
| Docker/Podman | not used (project rule: do not require them) |
| Nix | not used (project rule) |

`apt-cache policy openroad` returns no candidate. A usable RTL-to-GDS flow therefore requires
either building OpenROAD/OpenSTA/LibreLane from source or downloading a pinned prebuilt
distribution, plus an open PDK with standard-cell libraries, liberty/timing collateral, and
DRC/LVS decks. None of that is installed, and installing multi-GB PDK/toolchain artifacts is a
significant environment change that requires user authorization.

## Official-source audit (accessed 2026-12-23; versions not pinned locally)

| Project | Verified facts | Status / limitation |
|---|---|---|
| OpenROAD | BSD-3-Clause; provides standalone Application and Flow (OpenROAD-flow-scripts); docs describe open-source PDK support | not installed; no release/commit pinned |
| OpenSTA | GPL-3.0; latest GitHub release tag observed `v2.2.0` (2020-09-14) | not installed |
| LibreLane | "free and open source"; Classic and Chip reference flows | not installed; license/version not stated on fetched page |
| SkyWater SKY130 | official docs describe the PDK as "experimental preview" / "alpha release" | PDK not installed; no cells/DRC/LVS decks |
| IHP SG13G2 | Apache 2.0; "early access", not intended for production use | PDK not installed |
| GF180MCU | not independently re-verified this run | not installed |
| TinyTapeout | not independently re-verified this run | no shuttle submission attempted |

These are open design files/PDKs/flows, not a foundry production qualification; no fabrication
pathway is claimed.

## What was not done (and why)

- No PDK was downloaded (project rule: do not download all PDKs; no multi-GB unapproved downloads).
- No OpenROAD/LibreLane/OpenSTA installation was attempted (apt has no OpenROAD; building from
  source or pulling prebuilt releases is a large environment change requiring authorization).
- No technology-mapped synthesis, floorplanning, placement, CTS, routing, timing analysis,
  DRC, LVS, post-layout simulation, or equivalence check was run. No results are claimed.
- No shuttle submission, foundry terms acceptance, payment, or hardware order was made.

## Acceptance status

| Acceptance item | Status |
|---|---|
| One PDK flow pinned and reproducible | NOT MET (blocked) |
| Technology-mapped synthesis completes | NOT MET (blocked) |
| Physical implementation completes | NOT MET (blocked) |
| Timing/physical reports saved | NOT MET (blocked) |
| DRC/LVS status reported | NOT MET (blocked) |
| Violations fixed/documented | NOT MET (blocked) |

## Decision needed from user

1. Authorize downloading/installing a pinned open-source flow (e.g., OpenROAD release or
   LibreLane) and one open PDK (e.g., SkyWater SKY130 via open_pdks) in WSL2, with the
   associated disk/time budget; **or**
2. Provide a prebuilt environment/container/remote host with the flow and PDK; **or**
3. Accept deferring Phase 10 physical implementation.

Until then, the portable RTL (baseline, advanced candidate, PDM frontend) remains independent
of any PDK and no ASIC claims are made.
