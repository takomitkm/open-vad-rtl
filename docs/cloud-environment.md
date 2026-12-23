# Cloud Environment Report — Phase 0

**Project:** Open VAD RTL (`takomitkm/open-vad-rtl`)
**Inspection date:** 2026-12-21 (Asia/Shanghai)
**Method:** read-only inspection of the cloud session sandbox. No tool was installed, no PDK downloaded, no global
configuration changed. Figures marked *(est.)* are planning estimates; everything else was observed directly.

---

## 1. Environment inventory

| Item | Observed value |
|---|---|
| Operating system | Ubuntu 24.04.5 LTS (Noble Numbat), `ID=ubuntu`, `VERSION_ID=24.04` |
| CPU architecture | x86_64 |
| CPU count | **2 vCPU** (AMD vendor) |
| RAM | **3.8 GiB total, 2.9 GiB available**, swap 0 B |
| Disk — session workspace | NFS/CFS volume `financeAgentCfsRelease.uservice-21cnw69q.beijing.baidubce.com:/home/work/2166494169`, reported as 10 PiB size / 10 PiB available (1% used) — a shared tenant volume, per-user quota not exposed |
| Disk — container root | `overlay` 99 GiB, 37 GiB used, **62 GiB free** (ephemeral) |
| Kernel | 5.15.0-151-generic (host kernel shared with the container) |
| Privileges | **uid=0 (root)** inside the container; the `sudo` binary is **not installed**; root operations run directly |
| Docker | **not available** (no binary, no daemon) |
| Podman | **not available** |
| Nix | **not available** |
| Container capability | user namespaces enabled (`max_user_namespaces=15554`; `unshare -Ur` and `unshare -Urm` both succeed), `/dev/fuse` present, cgroup v2 (`0::/`) — a rootless container engine is plausible but **unverified** |
| Git | **2.43.0**; no global config (`/root/.gitconfig` absent) → no commit identity, no credential helper |
| Python | **3.12.3** (`/usr/local/bin/python3`), pip 26.3.1, `venv` + `ensurepip` functional |
| Other runtimes | node / npm present; java, rust/cargo, conda/mamba, pipx absent |
| Package manager | `apt-get` + `dpkg` present; package lists sourced from the Tsinghua mirror (`mirrors.tuna.tsinghua.edu.cn`, lists dated 2026-12-15); `archive.ubuntu.com` reachable (HTTP 200) |
| Network — GitHub | `github.com` HTTP 200 (~1.0 s), `api.github.com` HTTP 200, **git-over-HTTPS works** (verified against a control repository that returned refs) |
| Network — PyPI | `pypi.org/simple` HTTP 200; `pip index versions cocotb` resolves (cocotb 2.1.0) |
| Network — other | `deb.debian.org` HTTP 200; `security.ubuntu.com` returned 403 to a bare `curl` (index/user-agent behaviour, low impact) |
| Sandbox type | E2B-style container (`.E2B_SANDBOX` marker in `/tmp`, `E2B_LOCAL` / `E2B_SANDBOX` environment names present) |

### Build tools present

`gcc` 13.3.0, `g++` 13.3.0, `make` 4.3, `pkg-config`, `perl`, `git`, `node`/`npm`.
Development packages present: `build-essential`, `zlib1g-dev`, `libreadline-dev`, `libffi-dev`.

### Build tools absent

`cmake`, `ninja`, `clang`/`clang++`, `ccache`, `autoconf`, `automake`, `libtool`, `bison`, `flex`, `gperf`, `swig`, `tclsh`.
Development packages absent: `tcl-dev`, `python3-dev`, `libgoogle-perftools-dev`.
All of these are apt-available, so absence is a prerequisite to install rather than a blocker.

### HDL / EDA tools installed

**None.** Verified absent: `verilator`, `iverilog`, `yosys`, `ghdl`, `cocotb`, `verible-verilog-lint`, `slang`, `sv2v`,
`gtkwave`, `openroad`, `klayout`, `magic`, `netgen`, `xschem`, `ngspice`, `kicad`, `quartus`, `vivado`.

### Packages available from apt (Ubuntu 24.04 noble)

| Package | Candidate version | Package | Candidate version |
|---|---|---|---|
| verilator | 5.020-1 | klayout | 0.28.16 |
| iverilog | 12.0-2build2 | magic | 8.3.105+ds.1-1.1 |
| yosys | 0.33-5build2 | netgen | 6.2.2401+dfsg1-1.1build3 |
| ghdl | 4.1.0+dfsg-0ubuntu2.1 | xschem | 3.4.4-1 |
| gtkwave | 3.3.116-1build2 | ngspice | 42+ds-3build1 |

Not packaged at all: `openroad`, `verible`, `slang`, `cocotb`.

### Persistent workspace locations

| Location | Persistence |
|---|---|
| Session workspace `/app/workspace/2166494169/sessions/<id>/` (contains `data/`, `outputs/`, `runs/`, `scripts/`, `skills/`) | On the CFS/NFS volume — persists; sibling directories hold 84 session folders |
| `/root`, `/tmp`, `/` (container overlay) | Ephemeral container filesystem — treat as non-persistent |
| Library (资料库, the platform's cloud storage for published artifacts) | Cloud storage — persists |

**Unverified:** whether apt-installed packages and `/root` state survive recycling of the session container. No
cross-session evidence exists, so the report treats them as non-persistent and recommends keeping toolchains in the
workspace.

---

## 2. Resource capacity

- **Compute:** 2 vCPU. Adequate for compiling small RTL and running short testbenches; not for parallel regression farms.
- **Memory:** 3.8 GiB total, 2.9 GiB available, **no swap**. This is the binding constraint of the whole environment: it
  caps formal BMC depth, maximum netlist size and any physical-design step.
- **Durable storage:** the workspace sits on a very large shared CFS volume (reported 10 PiB size, 1% used), so disk is
  effectively not the constraint — but the per-user quota is not exposed and must be checked before multi-GB PDK
  storage.
- **Volatile storage:** 62 GiB free on the container overlay; fast but disposable, so unsuitable for durable artifacts.

---

## 3. Suitability assessment

| Capability | Verdict | Basis and limits |
|---|---|---|
| 1. RTL simulation | **Suitable for small-to-moderate designs** | Verilator 5.020 and Icarus Verilog 12.0 are apt-available; cocotb 2.1.0 installs from PyPI. Limits: 2 vCPU / 2.9 GiB free RAM with no swap bounds testbench size and regression length; there is no X11 display, so the GTKWave/Surfer GUIs cannot be used — inspect VCD/FST headlessly |
| 2. Logic synthesis | **Suitable for small designs** | Yosys is apt-available but only at **0.33 (a 2023 release)**; the OSS CAD Suite ships a current Yosys with better SystemVerilog support. Netlist size is bounded by RAM |
| 3. Formal verification | **Suitable, bounded** | The OSS CAD Suite tool list includes sby (SymbiYosys), mcy, eqy plus the Z3, Boolector, Yices 2 and Bitwuzla solvers. BMC depth and k-induction are limited by 3.8 GiB RAM and 2 cores |
| 4. ASIC physical design | **Constrained — not sign-off capable here** | OpenROAD is neither apt-packaged nor part of the OSS CAD Suite tool list, so it must be installed separately (OpenROAD-flow-scripts). KLayout, Magic and Netgen are apt-available. 3.8 GiB RAM is below typical OpenROAD place-and-route requirements, so only very small blocks could be attempted, and that is **unverified** |
| 5. One open PDK | **Feasible to download or build** | sky130 via open_pdks/volare, or gf180mcu. Disk is ample and a PDK build is I/O-bound and mostly single-threaded, so RAM is not a problem. Exact size must be measured at install time |

---

## 4. Installation constraints

1. **No container engine and no Nix.** Docker, Podman and Nix are all absent. A container- or Nix-based reproducibility
   story therefore requires installing an engine first, and whether nested containers work here is unverified.
2. **Root without `sudo`.** Commands run as uid 0, so apt works directly, but install scripts that call `sudo` or write
   to `/usr/local` will behave differently.
3. **Ephemeral container filesystem.** Anything installed into `/`, `/usr` or `/root` may not survive container
   recycling. Toolchains, PDKs and virtual environments belong in the persistent workspace, and versions must be pinned
   in repository files rather than in the container image.
4. **Build-from-source prerequisites are missing** (`bison`, `flex`, `gperf`, `autoconf`, `automake`, `libtool`, `swig`,
   `tcl-dev`, `python3-dev`, `cmake`, `ninja`) — all apt-available, so this is a preparation step, not a blocker.
5. **Network is open and fast enough.** The OSS CAD Suite linux-x64 asset for tag 2026-12-20
   (685,800,445 bytes = 654.03 MiB) downloaded end-to-end in **17.95 s at ≈ 36.45 MiB/s**, confirming the release URL is
   fetchable from this environment.
6. **No credentials configured.** There is no git identity and no credential helper; nothing in this phase
   authenticated, fetched private data or pushed.
7. **No paid API, LLM API or token** is present, and none is required by this plan.

---

## 5. Recommended toolchain deployment strategy

### Comparison

| Option | Status in this environment | Reproducibility | Cost and risk |
|---|---|---|---|
| Docker / Dev Containers | Engine not installed | Highest *if* the engine runs | Depends on nested-container support, which is unverified; adds a runtime the local machine must mirror |
| Nix | Not installed | High (declarative pinning) | Requires installing Nix plus the `/nix` store and daemon; largest change footprint of the four |
| Native apt packages | **Works today** (root, no `sudo` needed) | Medium — pinned to noble versions (Yosys 0.33) | Fastest to stand up; versions age, and packages land on the ephemeral layer |
| OSS CAD Suite | Not installed; fetch verified (654.03 MiB at ≈ 36.45 MiB/s) | High — one pinned tarball, no build dependencies | Covers front end only; no ASIC place-and-route back end |

### Recommendation

**Primary — OSS CAD Suite tarball, pinned to tag `2026-12-20`, extracted into the persistent workspace and activated
per session** (`source <extracted>/oss-cad-suite/environment`).

Reasoning: it removes the entire build-from-source dependency chain, gives one version-pinned artifact, and its
documented tool list covers exactly the front-end phases this project needs next (Yosys, ABC, GHDL, slang, sby/mcy/eqy,
Z3/Boolector/Yices2/Bitwuzla, Verilator, Icarus Verilog, cocotb, GTKWave, Surfer). Fetching and extracting it into the
workspace is also the one approach that survives container recycling.

**Supporting layers:**

1. **Python** — a virtual environment inside the workspace (`venv/`) with a pinned `requirements.txt` (cocotb, pytest,
   numpy/scipy). Do not depend on the container's site-packages. Note that the OSS CAD Suite also bundles Python 3 and
   cocotb; use the suite environment for suite tools and keep project Python separate to avoid version conflicts.
2. **Back end (later phase)** — OpenROAD is absent from both apt and the suite tool list, so plan for
   OpenROAD-flow-scripts (prebuilt release or a source build needing cmake/ninja) on a machine with more memory.
   Use apt KLayout/Magic/Netgen for DRC, LVS and layout inspection.
3. **Fast fallback** — apt-install `verilator`, `iverilog`, `yosys`, `gtkwave` for an immediate smoke test, accepting a
   2023-era Yosys. **Do not mix** apt Yosys and suite Yosys inside one flow: version skew changes synthesis results.

**Not recommended in this phase:** Docker and Nix. Both require installing an engine whose nested-container support is
unverified here, and the task's "no unnecessary global changes" rule argues against taking that on before there is
evidence it works.

---

## 6. Expected disk requirements

Planning estimates, not measurements — everything marked *(est.)* must be confirmed when the dependency is actually
installed in Phase 1.

| Component | Download | On disk | Notes |
|---|---|---|---|
| OSS CAD Suite linux-x64, tag 2026-12-20 | **654.03 MiB (measured)** | ~1.5–3 GB *(est.)* | Single tarball, extracts to `oss-cad-suite/`, no build dependencies |
| apt lightweight set (verilator, iverilog, yosys, gtkwave + dependencies) | ~50–100 MB *(est.)* | ~0.3–0.6 GB *(est.)* | Lands on the ephemeral overlay, so it is not durable |
| Build dependencies if compiling from source | ~50–100 MB *(est.)* | ~0.2–0.4 GB *(est.)* | Only needed if a required version is absent from the suite |
| Python venv (cocotb, pytest, numpy, scipy, matplotlib) | ~100–200 MB *(est.)* | ~0.6–1.0 GB *(est.)* | Pin in `requirements.txt` |
| One open PDK (sky130A via open_pdks/volare) | — | ~2–5 GB *(est.)* | gf180mcu is comparable; **measure at install** |
| Back-end stack if added later (OpenROAD build + dependencies) | ~0.5–1 GB *(est.)* | ~2–5 GB *(est.)* | Also needs substantially more RAM than is available here |
| Working space: simulations, VCD/FST dumps, synthesis reports | — | ~1–2 GB *(est.)* | Bound waveform dumps explicitly; VCD grows quickly |

**Planning budget:** roughly **5–10 GB** of persistent workspace for the front-end phases, rising to **~15 GB** if the
PDK and the back end are added. The container overlay has 62 GiB free but is disposable, so nothing large belongs there.

---

## 7. Known incompatibilities and risks

1. **ASIC place-and-route will not fit in 3.8 GiB RAM.** OpenROAD place-and-route on a real block typically needs
   ≥ 8–16 GiB. Expect failures or pathological runtimes; this sandbox is not the physical-design environment. *(Not
   verified at tool level — OpenROAD is not installed.)*
2. **No container runtime.** Docker/Podman/Nix are absent, so container-based reproducibility is unavailable out of the
   box; nested-container support is unverified.
3. **No display.** There is no X11, so GTKWave, Surfer and KLayout GUIs cannot be used interactively; rely on headless
   inspection and file-based checks.
4. **Version skew.** apt Yosys 0.33 (2023) and apt Verilator 5.020 differ from the current versions in the OSS CAD
   Suite. Choose one source per flow.
5. **Suite build base vs container OS.** The OSS CAD Suite README states it is built against Ubuntu 26.04 development
   packages and ships its own shared libraries, while this container is Ubuntu 24.04.5. It is expected to work, but
   first activation must be verified — a glibc/shared-library mismatch is the failure mode to watch for.
6. **Ephemeral container filesystem.** apt installs and `/root` state may not survive container recycling; only
   within-session behaviour was observed.
7. **No git identity or credentials.** Creating a commit requires setting a local `user.name`/`user.email`; pushing
   requires authentication that this phase does not have. Nothing was pushed.
8. **Shared tenant volume.** The 10 PiB figure is the whole tenant volume; a per-user quota is not exposed, so verify
   free space before bulk PDK storage.
9. **`security.ubuntu.com` returned HTTP 403 to a bare `curl`.** apt uses the Tsinghua mirror and works, so the impact
   is low; a future script that fetches from that host directly may need a user agent.

---

## 8. Cloud-to-local migration considerations

- **Keep every path workspace-relative or environment-variable driven** (`$OSS_CAD_SUITE`, `$VIRTUAL_ENV`, `$PDK_ROOT`).
  Absolute sandbox paths in Makefiles, scripts or CI would break the same tree on the local machine.
- **Pin versions inside the repository** — the OSS CAD Suite tag (`2026-12-20`), apt package versions and Python pins.
  Reproducing the environment must not depend on this sandbox image.
- **The local target is Windows.** The practical route is **WSL2 plus the Linux tarball**: a `windows-x64` OSS CAD Suite
  asset exists (544.4 MB), but the ASIC back end and nearly all scripting are Linux-first. Keep Linux compatibility as
  the primary contract and treat Windows-native work as the exception. (The suite also publishes `darwin-arm64` and
  `linux-arm64` builds, so an ARM laptop is a viable alternative host.)
- **PDKs stay out of git.** They are multi-GB and not diff-friendly; install them locally with the same version
  manager at a pinned version and commit only a manifest.
- **Keep artifacts text-based and bounded** (VCD/FST/JSON/logs). Large binaries should be regenerated locally rather
  than migrated.
- **Git.** The remote is empty and has no commits. The first push needs credentials and, per the Phase 0 rules, should
  target a review branch rather than `main`.
- **Nothing here requires cloud-only infrastructure for the front end.** The tarball, the venv and the apt packages
  reproduce on any Ubuntu 22.04/24.04 Linux or WSL2 without a container runtime. The only cloud-specific items are the
  session workspace itself and the Library (资料库).
