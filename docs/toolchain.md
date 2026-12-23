# Front-End Toolchain — Open VAD RTL

**Current backend: Ubuntu native apt packages (`EDA_BACKEND=apt`).** The OSS CAD Suite bundle is an optional
future backend only; it is not required for this phase. Scope is front-end work: simulation, cocotb, lint, synthesis
and bounded formal verification. Physical design (place-and-route) is out of scope on this host.

## 1. Layout

| Item | Path (relative to project root) | Notes |
|---|---|---|
| Toolchain scripts | `scripts/bootstrap-apt.sh`, `scripts/check-tools.sh`, `scripts/versions.sh` | Portable; project root found by walking up to `README.md` |
| Python venv | `tools/venv/` | Project-local venv; cocotb and pytest pinned |
| Smoke tests | `runs/smoke-2a/` | Scratch; not part of tracked source |
| Logs | `log/` | Install, version, smoke-test and formal logs with exit codes |
| Optional suite | `tools/oss-cad-suite/` | **Not installed**; future alternative backend |

## 2. Pinned versions (Ubuntu 24.04.5 LTS, x86_64)

| Component | Debian package | Version |
|---|---|---|
| Verilator | `verilator` | `5.020-1` |
| Icarus Verilog | `iverilog` | `12.0-2build2` |
| Yosys | `yosys` | `0.33-5build2` |
| Yosys ABC | `yosys-abc` | `0.33-5build2` |
| Z3 | `z3` | `4.8.12-3.1build1` |
| cocotb | (venv) | `2.0.1` |
| pytest | (venv) | `8.4.2` |
| Python | (venv) | `3.12.3` |

These are **Ubuntu 24.04 package versions, not upstream's latest releases**: `verilator 5.020-1` is the Debian build of
upstream 5.020, `yosys 0.33-5build2` is the Debian build of upstream 0.33 (git sha1 2584903a060), `z3 4.8.12` is older
than current upstream Z3, and `iverilog 12.0` is the Debian build of Icarus 12.0. Pin the apt versions above to
reproduce this environment; do not describe them as the newest upstream versions.

## 3. Installation

```
scripts/bootstrap-apt.sh                     # update, install, venv, versions, tool check
```
Manual equivalent (the exact commands used in Phase 2A):
```
apt-get update
apt-get install -y --no-install-recommends verilator iverilog yosys z3
python3 -m venv tools/venv                    # only if absent
tools/venv/bin/pip install "cocotb==2.0.1" "pytest==8.4.2"
```
No `source` step is needed for this backend: the apt binaries are on the default `PATH`. Nothing in this phase uses the
OSS CAD Suite `environment` script.

## 4. Backend selection and isolation

| Backend | Selection | Behaviour |
|---|---|---|
| apt (current) | `EDA_BACKEND=apt` (default) | Checks the apt binaries in `/usr/bin`; fails if a tool resolves inside `tools/oss-cad-suite` (mixed backends) |
| oss-cad-suite (optional, not installed) | `EDA_BACKEND=oss-cad-suite` | Sources `tools/oss-cad-suite/environment` and requires the suite's own binaries; exits 2 when the suite is absent |

`scripts/check-tools.sh` exits 0 only when every required tool of the selected backend resolves correctly **and** the
venv imports cocotb. `scripts/versions.sh` writes the manifest (`log/versions.txt` by default with `--out`).

## 5. Resource policy on this host (2 vCPU, 3.8 GiB)

- No ASIC place-and-route, no OpenROAD build, no PDK downloads, no GUI packages.
- Keep parallel build jobs at 1–2 (`verilator -j 2` at most); the smoke tests run single-job.
- Logs stay in the persistent workspace; no large temporary downloads are kept.
- In scope: RTL simulation, cocotb, lint, synthesis, bounded formal verification.

## 6. Portability and WSL2

- Scripts take `PROJECT_ROOT`, `WORKSPACE_ROOT`, `EDA_BACKEND`, `APT_PKGS`, `COCOTB_PIN`, `PYTEST_PIN` from the
  environment and contain no cloud-specific absolute paths.
- Recreate on Ubuntu 24.04 or WSL2: `sudo apt-get update && sudo apt-get install -y --no-install-recommends
  verilator iverilog yosys z3`, then `scripts/bootstrap-apt.sh` for the venv and checks.
- On WSL2 the package versions match if the distribution is Ubuntu 24.04 (noble); on another release the versions
  differ, so re-record them with `scripts/versions.sh`.

## 7. Known limitations

- **No SymbiYosys via apt.** `apt-cache policy symbiyosys` returns no candidate on Ubuntu 24.04. The formal path used
  here is `yosys` + `yosys-smtbmc` + `z3` (bounded BMC), which is documented and tested; `sby` 0.53 source
  (`tools/sby-src/sby-0.53`, fetched from upstream, 163 464 bytes) is kept as a future option — its `make install`
  target expects the python3 share directory of a full Yosys/SymbiYosys distribution, so it is **not installed**.
- No ASIC back end exists here (no OpenROAD, KLayout, Magic, Netgen, OpenSTA).
- Formal verification is bounded only; unbounded proofs are not attempted on this host.
- apt's fetcher was refused with HTTP 403 by the configured mirror while `curl` could read the same `.deb`; the install
  succeeded on retry and `bootstrap-apt.sh` retries once. If it recurs, pre-fetch the `.deb` files with `curl` from
  `apt-get install --print-uris` into `/var/cache/apt/archives/` and rerun the install.
- apt packages do not survive container recycling; re-run `scripts/bootstrap-apt.sh` in a fresh container.
