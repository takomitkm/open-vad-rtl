# Blocker Report — Phase 10 Open-PDK ASIC Flow

Date: 2026-12-23

## Exact failure

Phase 10 cannot proceed in the current environment: no open-PDK RTL-to-GDS flow is available.

- `openroad` is not installed and has no apt candidate on Ubuntu 26.04.
- `opensta` is not installed; the apt candidate is a 2019 snapshot
  (`0~20191111gitc018cb2+dfsg-1.1`).
- `klayout`, `magic`, `netgen`, OpenLane/LibreLane are not installed (some have apt candidates,
  but no flow controller or PDK).
- No SkyWater SKY130, GF180MCU, or IHP SG13G2 PDK files are present in the WSL environment.
- Yosys 0.52 is available for generic synthesis only; there is no standard-cell liberty or
  physical collateral.

## Commands and exit codes (evidence)

```text
command -v openroad opensta klayout magic netgen openlane librelane  -> all MISSING
apt-cache policy openroad opensta klayout magic netgen
  openroad: no candidate
  opensta:  candidate 0~20191111gitc018cb2+dfsg-1.1
  klayout:  candidate 0.30.0-1build1
  magic:    candidate 8.3.105+ds.1-1.1
  netgen:   candidate 6.2.2601+dfsg1-3ubuntu1
find /home/takomi -maxdepth 4 -iname '*sky130*' -o -iname '*gf180*' -o -iname '*sg13g2*' -> empty
```

Logs/notes: `docs/phase-10-asic-flow.md`; local checks run in WSL Ubuntu 26.04.

## Workarounds attempted

- Checked apt for OpenROAD/OpenSTA/KLayout/Magic/Netgen; only old/snapshot or missing.
- Searched local WSL home for PDK files; none.
- Audited official project pages for OpenROAD, OpenSTA, LibreLane, SKY130, IHP SG13G2, and
  verified licenses/status where available.
- Did **not** download multi-GB PDK/toolchain artifacts or build OpenROAD from source because
  that is a large environment change with disk/time cost and requires user authorization.

## Why autonomous resolution is inappropriate

- A credible flow requires a pinned PDK (multi-GB) plus OpenROAD/LibreLane/OpenSTA/KLayout/
  Magic/Netgen and compatible DRC/LVS decks. Installing/building these is a substantial
  environment change with network, disk, and time implications.
- Project rules prohibit Docker/Podman/Nix requirements and prohibit downloading all PDKs.
- No PDK license acceptance, foundry terms, shuttle submission, payment, or hardware order
  is authorized; any such action is a user decision.

## Precise decision/access needed from user

Choose one:

1. Authorize downloading/installing a pinned flow (e.g., OpenROAD release or LibreLane) and one
   open PDK (e.g., SkyWater SKY130 via open_pdks) in WSL2, with an explicit disk/time budget;
2. Provide a prebuilt environment/host with the flow and PDK; or
3. Defer Phase 10 physical implementation.

## Safe alternatives

- Continue documentation/release-candidate consolidation (Phase 11) without ASIC flow claims.
- Keep the portable RTL PDK-independent; no area/timing/power/silicon claims are made.
- If authorized, start with a minimal reference design through the chosen flow before the VAD
  top-level (as Phase 10 requires).
