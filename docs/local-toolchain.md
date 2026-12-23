# Local Toolchain

## Host and WSL2

- Windows host: Windows 11 build 10.0.26300
- WSL version: 3.0.5.0 (kernel `6.18.58.1-microsoft-standard-WSL2`)
- Distribution: existing `Ubuntu`, WSL2
- Ubuntu version: **26.04 LTS** (cloud baseline was 24.04.5 LTS)
- Architecture: x86_64
- CPU count: 16
- RAM: 17 GiB
- Disk: 1007 GiB total, 775 GiB available at validation time
- Windows path `S:\Downloads\open-vad-rtl` maps to `/mnt/s/Downloads/open-vad-rtl` (verified with `wslpath -u`)
- Main worktree is on the WSL Linux filesystem: `~/workspace/open-vad-rtl`, not under `/mnt/s`

No new distribution was installed and no WSL configuration was replaced. A local-root shell was available for apt installation.

## EDA tools

Installed with the Ubuntu apt backend initially; no Windows-native EDA tools, no Nix, no Docker/Podman, no proprietary tools, no PDKs, and no OpenROAD.

| Tool | Local version | Cloud baseline | Note |
|---|---|---|---|
| Verilator | 5.032-1 | 5.020-1 | newer; lint still 0 warnings |
| Icarus Verilog | 12.0-3 | 12.0-2build2 | same major/minor |
| Yosys / yosys-abc | 0.52-2 | 0.33-5build2 | newer; changed cell count and formal export behavior |
| Z3 | 4.13.3-1build1 | 4.8.12-3.1build1 | newer |
| yosys-smtbmc | `/usr/bin/yosys-smtbmc` | available | present via apt |
| SymbiYosys (`sby`) | not installed | not installed | not required |

`bash scripts/check-tools.sh` passes with `backend=apt exit=0`; `bash scripts/versions.sh` output is preserved in `log/local-versions.txt`.

## Python environment

Ubuntu 26.04 provides Python 3.14.4 only, and cocotb 2.0.1 refuses Python > 3.13. Python 3.12 is also absent from the configured apt sources. To avoid changing system Python or using unsupported versions:

1. Built Python **3.12.11** from source outside the worktree at `~/workspace/_openvad_mig/python312`, with `--enable-shared` so `libpython3.12.so.1.0` is available for cocotb.
2. Created a fresh project venv at `tools/venv` from that interpreter.
3. Installed the exact pinned dependencies from `docs/python-dependencies.txt`.
4. Verified: Python 3.12.11, cocotb 2.0.1, pytest 8.4.2.

When running cocotb in this environment, set:

```bash
export LD_LIBRARY_PATH=~/workspace/_openvad_mig/python312/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
```

This is outside the repository and is not required for the committed project scripts themselves. No cloud venv binaries were copied.

## Script review and minimal adaptations

- `scripts/bootstrap-apt.sh`, `scripts/check-tools.sh`, `scripts/versions.sh`, `scripts/run-tests.sh`: no changes needed; they locate the project root dynamically and contain no cloud-specific absolute paths.
- `scripts/run-formal.sh`: one minimal compatibility change was applied. Local Yosys 0.52 no longer exports edge-triggered `$check` cells directly into the SMT2 `_a` assertion function; both harnesses therefore appeared to pass and the negative control did not fail. The script now inserts `async2sync; chformal -lower` before `write_smt2`. This only restores explicit assertion metadata for `yosys-smtbmc`; RTL and formal harness sources are unchanged.
- `tests/run_cocotb.py`: no edit was needed. The source-built Python 3.12 places site-packages at the hardcoded `python3.12` path expected by the script.
- No RTL, model, testbench, formal harness, or dependency manifest content was modified.
