# Local Restoration Inventory

## Status

Local restoration is complete. The source handoff directory was not modified.

- Original handoff: `S:\Downloads\open-vad-rtl` (read-only in this migration; WSL path `/mnt/s/Downloads/open-vad-rtl`)
- Archive: `open-vad-rtl-cloud-handoff.tar.gz`
- Archive SHA-256 computed locally: `f8115b3928cceca5aa93922e50faf7086b335d0fc3a8957fadb90a0e79e7be19`
- Archive size: 215515 bytes
- Gzip integrity: `gzip -t` exit 0
- Archive entries: 153 (129 files + 24 directories, as documented in `handoff-file-inventory.txt`)
- Independent `.sha256` manifest file: **absent from the delivery directory**; integrity was checked against the SHA-256 recorded in `cloud-handoff.md` section 9. Independent verification against the original manifest is therefore not possible.
- Auxiliary archives inventoried: `phase-3.1-review-bundle.zip` (28 files), `tests.zip` (10 files). Both are also represented in the main archive under `outputs/`.
- Local worktree: `~/workspace/open-vad-rtl`
- Archive extracted from the Linux filesystem copy; no Windows extraction utility was used.

## Inventory comparison

- Archive member count: 152 paths after normalizing the top-level `./` and excluding the root entry; filesystem had 152 paths immediately after extraction.
- Recursive content comparison against a second clean extraction: 0 differences.
- Post-extraction file counts (excluding `.git`): 107 files, 14 directories, 5 symlinks.
- `.git` files: 18; `.git` metadata preserved.
- Unix permissions and symlinks were preserved.

## Key content confirmed

- `rtl/pcm_vad.sv`
- `model/pcm_vad_model.py`
- `tb/pcm_vad_tb.sv`, `tb/pcm_vad_edge_tb.sv`
- `formal/vad_formal.sv`, `formal/vad_formal_bad.sv`, `formal/vad_formal_arith.sv`, `formal/vad_formal_arith64.sv`
- `tests/` including all 7 cocotb modules and `run_cocotb.py`
- `scripts/` including `bootstrap-apt.sh`, `check-tools.sh`, `versions.sh`, `run-tests.sh`, `run-formal.sh`, `timed_run.py`
- `docs/phase-3.1-adversarial-review.md` and all other handoff documents
- `log/` cloud evidence and tool-version manifests
- `outputs/phase-3.1-review-bundle.zip`, `outputs/tests.zip`
- `.git` with branch `cloud/eda-bootstrap` and origin metadata

## Git state after restoration (before any local runs)

Captured in `log/local-git-state-baseline.txt`:

- Branch: `cloud/eda-bootstrap`
- Commits: 0; `git log` reports no commits yet
- `git show-ref`: empty
- `git ls-files`: 0
- `git status --porcelain=v1 --untracked-files=all`: 70 entries (all untracked; `.gitignore` excludes generated/cache paths such as `tools/`, `log/*.log`, `runs/`, `outputs/`, `skills/`)
- Remotes: `origin https://github.com/takomitkm/open-vad-rtl.git`
- `user.name` / `user.email`: not configured locally or globally; no identity was invented
- No reset, clean, reinit, commit, push, merge, or PR was performed

## Evidence

- `log/local-archive-sha256.txt`: computed archive SHA-256
- `log/local-archive-inventory.txt`: `tar -tvzf` member listing
- `log/local-git-state-baseline.txt`: git snapshot at restoration
- `docs/local-restoration-inventory.md`: this report
