# Phase 10A — LibreLane + SKY130A Toolchain Installation

Date: 2026-12-23. Installed a Nix-managed LibreLane environment for ASIC backend work only;
the existing apt-based frontend toolchain (Verilator/Icarus/Yosys/Z3/Cocotb) was preserved and
is not modified or downgraded.

## Host resources

- WSL2 Ubuntu 26.04 LTS (existing distribution; no new distro installed)
- 16 CPUs, 17 GiB RAM (WSL-visible; the host has more but this is the guest limit), 752 GiB free
  on `/home` after installation
- `/nix` store: ~5.3 GiB; `~/.ciel` PDK cache: ~2.2 GiB

## Installation steps (reproducible)

1. Nix installed via the official installer (`nix-installer v2.35.4`) with the LibreLane
   binary cache:
   - `extra-substituters = https://nix-cache.fossi-foundation.org`
   - `extra-trusted-public-keys = nix-cache.fossi-foundation.org:3+K59iFwXqKsL7BNu6Guy0v+uTlwsxYQxjspXzqLYQs=`
   - `extra-experimental-features = nix-command flakes`
   - Nix version installed: **2.35.4**
2. LibreLane cloned from `https://github.com/librelane/librelane` at commit
   **`2ff4595bd57f4135ae3065e9e1618f717a1894b5`** (version **3.0.19**), `flake.lock` sha256
   `a805d3278c3d6da9661f39219b389b8fe595351cc4b728b9114ae2e7c246537e`.
3. `nix-shell` from the LibreLane repository root builds the pinned environment
   (nix-eda `8f990fb77529c09e540e453cd836af9930ec58db`, ciel
   `afcb23d368614ffa1e7e96584ed33f839c71c576`, nixpkgs
   `b3aad468604d3e488d627c0b43984eb60e75e782`).
4. PDK: **SKY130A**, managed by LibreLane/ciel at revision
   **`8afc8346a57fe1ab7934ba5a6056ea8b43078e71`** (from `librelane/pdk_hashes.yaml`), cached
   under `~/.ciel/ciel/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130A`.

Scripts: `scripts/asic/setup-librelane.sh`, `scripts/asic/run-sky130-smoke.sh`.
Logs: `log/phase-10a/`.

## Pinned versions (in nix-shell)

| Tool | Version / revision |
|---|---|
| LibreLane | v3.0.19 (commit 2ff4595bd57f4135ae3065e9e1618f717a1894b5) |
| OpenROAD | `dcf36133a369abc8f3c5e5738cd4d82e4903c0e0` |
| Yosys (Nix env) | 0.62 (git sha1 7326bb7d6641500ecb285c291a54a662cb1e76cf) |
| Magic | 8.3.623 |
| KLayout | 0.30.7 |
| Netgen | 1.5.316 |
| Python (Nix env) | 3.13.9 |
| SKY130A PDK revision | 8afc8346a57fe1ab7934ba5a6056ea8b43078e71 |
| Nix | 2.35.4 |
| nix-installer | v2.35.4 |

Existing frontend (apt, untouched): Verilator 5.032, Icarus 12.0, Yosys 0.52, Z3 4.13.3,
Python 3.12.11 + cocotb 2.0.1 + pytest 8.4.2.

## Scope and constraints respected

- Nix used only for the ASIC backend; project is not converted into a Nix project.
- No IHP SG13G2 or GF180MCU installed.
- No VAD RTL modified; no full-chip implementation run before the smoke test succeeded.
- No commit, push, payment, fabrication order, or foundry terms acceptance.
