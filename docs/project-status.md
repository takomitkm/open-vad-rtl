# Project Status — Open VAD RTL

**Phase 0 — cloud workspace reconnaissance and repository bootstrap.**
**Status: complete, awaiting review.** Phase 1 has not started.

---

## 1. Repository state

| Item | Value |
|---|---|
| Repository | `takomitkm/open-vad-rtl` |
| Remote URL | https://github.com/takomitkm/open-vad-rtl.git |
| Visibility | public, not a fork, not archived |
| Created | 2026-12-20T23:30:43Z (last updated 2026-12-20T23:30:45Z) |
| Default branch | `main` |
| Branches | none |
| Commits | none — the commits API returns "Git Repository is empty" (HTTP 409) |
| Tags / releases | none |
| CI workflows | none (`total_count: 0`) |
| LICENSE | none — the API reports no license object |
| Description / homepage | empty |
| Issues | enabled |
| Reported repo size | 0 KB |
| Reachability | `git ls-remote` over HTTPS succeeds; a control repository returned refs, the target returned none, consistent with an empty repository |

**Conclusion:** the repository exists and is reachable, but it is **completely empty**. There is no prior RTL,
testbench, script or CI to preserve or reconcile.

---

## 2. Local bootstrap state

- **Project root:** the cloud session workspace `/app/workspace/2166494169/sessions/382505411221221` (persistent CFS
  volume).
- **`git init` performed** at that root with the default branch `main`; **`origin`** set to
  `https://github.com/takomitkm/open-vad-rtl.git`.
- **Local branch:** `main`, currently **unborn** — no commit has been created.
- **Working tree:** the Phase 0 metadata files listed below, all untracked. No commit, no push, no fetch of unrelated
  history.
- **Nothing was discarded or overwritten.** The workspace held no pre-existing project material, and the repository
  itself is empty, so there were no user changes to preserve.

---

## 3. Existing work

None. The repository contains no commits and no files. No reference implementation, testbench, constraint file,
script or workflow exists to build on.

---

## 4. Initial project objective

**Open VAD RTL** — an independently designed, open-source hardware voice activity detector.

- Fully self-designed and synthesizable RTL.
- Eventually targeting open-source PDKs (for example sky130 or gf180mcu).
- A reproducible RTL-to-GDS flow.
- Intended as original design work, not a reimplementation of an existing proprietary VAD.

---

## 5. Current phase

**Phase 0 — cloud workspace reconnaissance and repository bootstrap.**

| Area | State |
|---|---|
| Environment inventory and suitability assessment | Completed — see `docs/cloud-environment.md` |
| Repository inspection | Completed — repository exists, is public and empty |
| Minimal metadata scaffolding | Completed — see the file table below |
| Deployment strategy recommendation | Completed — OSS CAD Suite tarball pinned to tag 2026-12-20, extracted into the workspace |
| Source research | **Not started** (deferred to Phase 1) |
| Tool installation | **Not started** (deferred to Phase 1) |
| Reference-model development | **Not started** |
| RTL scaffolding, simulation, synthesis, verification | **Not started** |

---

## 6. Files created in this phase

| File | Purpose |
|---|---|
| `README.md` | Project identity, objective, current status and layout |
| `docs/cloud-environment.md` | Environment inventory, resource capacity, installation constraints, deployment strategy, disk estimates, known incompatibilities, migration notes |
| `docs/project-status.md` | This file — repository state, phase tracking, outstanding prerequisites |
| `docs/license-decision.md` | License decision record; the decision is explicitly pending and no license was invented |
| `.gitignore` | Ignore rules for HDL/EDA build, simulation, PDK and tooling artifacts |

No implementation files were created: there is no RTL, no testbench, no reference model and no CI workflow in this
phase.

---

## 7. Outstanding prerequisites and blockers

1. **Git push authorization — blocking any remote publish.** No credentials or credential helper are configured, and
   the Phase 0 rules forbid pushing to the default branch. The first publish therefore requires (a) authentication for
   `takomitkm/open-vad-rtl` and (b) a review branch (suggested: `phase-0/cloud-bootstrap`) rather than `main`.
   **No push was attempted and no credentials were requested.**
2. **Git commit identity — blocking the initial commit.** No `user.name` or `user.email` is set (`/root/.gitconfig`
   is absent). No identity was invented; the commit awaits the owner's details.
3. **License decision — open.** The repository has no license. See `docs/license-decision.md`.
4. **Container runtime — unverified.** Docker, Podman and Nix are absent; container-based reproducibility needs an
   engine installed and nested-container support proven first.
5. **Back-end ASIC capability — deferred.** OpenROAD is not apt-packaged and is not in the OSS CAD Suite tool list,
   and the sandbox has 3.8 GiB RAM. Physical design needs a host with more memory.
6. **Review gate — hard stop.** Phase 1 (source research and tool installation) must not begin until the user reviews
   this report and this status file.

---

## 8. Phase boundary

Phase 0 stopped at reconnaissance and metadata preparation. No EDA tool was installed, no PDK downloaded, no RTL or
reference model written, no CI workflow added, and no remote write performed.
