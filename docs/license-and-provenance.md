# License and Provenance Record — Open VAD RTL (Phase 1)

**Purpose and scope.** This record aggregates the licence, attribution and provenance evidence that the Phase-1 audits
found for every artefact they inspected, so that the decision recorded as pending in `docs/license-decision.md` can be
taken against real evidence. It reports what the sources themselves state; it does not choose a licence for the project,
and it is not legal advice.

**Evidence labels.** `[src]` = read from the artefact itself (LICENSE file, SPDX header, repository metadata).
`[doc]` = stated in official documentation. `[inf]` = inference drawn in this phase. `[unres]` = unresolved.
Where a licence could not be established it is written *not established* — never guessed.

**Method.** Five Phase-1 audits each read their own primary sources and recorded file-level evidence; this record only
aggregates them and points to the audit section that carries the underlying file paths, line numbers and revisions.
Nothing here was re-derived independently of those audits.

---

## 1. Project licence: PENDING — deliberately not decided by this record

| Item | Value | Source |
|---|---|---|
| Repository | `takomitkm/open-vad-rtl` | `docs/project-status.md` §1 |
| Licence | **none** — the GitHub API reports no licence object and no `LICENSE` file exists | `docs/license-decision.md` |
| Consequence | Without a licence the repository is "all rights reserved" by default; others cannot legally reuse, modify or fabricate from it | `docs/license-decision.md` |
| Decision record | `Decision: PENDING`, `Decided by: —`, `Chosen license: —` | `docs/license-decision.md` |

No licence was selected, applied or invented in this phase. Candidate families and the constraints to decide against are
listed in `docs/license-decision.md`.

---

## 2. Licence of each inspected artefact

### 2.1 Audited designs and their dependencies

| Artefact | Licence (as stated by the artefact) | Where seen | Audit section |
|---|---|---|---|
| `antimatter15/ttgf26-vad` RTL | **Apache-2.0** `[src]` | `LICENSE` (201 lines, "Apache License / Version 2.0, January 2004"); `src/project.v:1-4` — `SPDX-License-Identifier: Apache-2.0`, "Copyright (c) 2026 Kevin" | `docs/tinytapeout-audit.md` §13 |
| `ttgf26-vad` test file | **Apache-2.0, © 2024 Tiny Tapeout** `[src]` | `test/test.py:1-2` — `SPDX-FileCopyrightText: © 2024 Tiny Tapeout` | same |
| `ttgf26-vad` template material | Tiny Tapeout template, Apache-2.0 `[doc]` | `README.md:5` ("created from the official `TinyTapeout/ttgf-verilog-template`"); `src/config.json` is that template's default file; workflows call `TinyTapeout/tt-gds-action@ttgf26a` | same |
| `ttgf26-vad` analysis dependencies (**referenced, not vendored**) | `silero_vad` MIT; AVA-Speech labels via an external `VAD_Benchmark` checkout; YouTube clips | `analysis/compare_ava_baselines.py:15` | same |
| ESP-IDF root | **Apache-2.0** `[src]` | root `LICENSE` (11 358 bytes, full Apache-2.0 text, no appended exception) | `docs/esp32p4-audit.md` §8 |
| ESP-IDF VAD-related files | **Apache-2.0** `[src]` | SPDX headers in `components/esp_driver_i2s/{lp_i2s_vad.c,.h,lp_i2s.c,lp_i2s.h,lp_i2s_std.h}`, `components/esp_hal_i2s/**/lp_i2s_ll.h`, `lp_i2s_hal.h`, `components/ulp/lp_core/shared/ulp_lp_core_lp_vad_shared.{c,h}`, `components/esp_sleep/{esp_sleep.h,sleep_modes.c}`, `components/ulp/test_apps/.../test_lp_core_vad.c` | same |
| One dual-licensed file | **Apache-2.0 OR MIT** `[src]` | `components/soc/esp32p4/register/hw_ver1/soc/lp_i2s_struct.h` — the only dual-licensed file found | same |
| ESP-IDF third-party exceptions | BSD / MIT / Apache-2.0 variants (Newlib, Picolibc, Tensilica headers, FreeRTOS-Kernel, lwip, wpa_supplicant, Mbed TLS, SPIFFS, NimBLE, argtable3, BLE Mesh/Audio/ISO …) `[src]` | `docs/en/COPYRIGHT.rst`, each exception naming its own licence file. **None of these applies to the VAD files audited** | same |
| ESP-IDF per-component licences | **not established** — `LICENSE` files for `esp_driver_i2s`, `esp_hal_i2s`, `ulp`, `soc`, `esp_sleep` return HTTP 404 at the audited commit; the root `LICENSE` governs | same |
| Espressif datasheet / TRM | Espressif documents, cited at page level only and not redistributed | `esp32-p4-chip-revision-v1.3_datasheet_en.pdf` p. 78; TRM Ch. 45 pp. 2723–2731 | same |
| `wiseman/py-webrtcvad` wrapper | **MIT**, "Copyright (c) 2016 John Wiseman" `[src]` | `LICENSE` L1–21 (55 lines total); `setup.py` L63 declares `license='MIT'` while the GitHub API reports `Other / NOASSERTION` for the repository — **the file is authoritative, the metadata is inconsistent** | `docs/webrtcvad-audit.md` §13 |
| Vendored WebRTC C sources (`cbits/webrtc/**`) | **BSD 3-clause**, "Copyright (c) 2011, The WebRTC project authors", **plus the patent grant** `[src]` | WebRTC root `LICENSE` (1511 B) and `PATENTS` (1388 B); restated in every source header, e.g. `include/webrtc_vad.h` L1–9 | same |
| `webrtc.googlesource.com/src` upstream | **BSD 3-clause + patent grant** `[src]` (read via a public mirror; the Google host was unreachable from this sandbox) | revisions `a12c42a6b2d9`, `4970670c78ef`, `96315752d249`, `main` HEAD `3710345e71ad` | same |
| `vision-agh/NAS-GNN-KWS` | **MIT** `[src]` | repository `LICENSE`, "Copyright (c) 2026 Computer Vision Laboratory" | `docs/reference-audit.md` C1 |
| `saman-fuyal/fpga-audio-filter` | **MIT** `[src]` | "Copyright (c) 2026 Saman Fuyal" | same, C2 |
| `ASIC_Compressor` | **no licence file found** `[src]` — all rights reserved by default | no `LICENSE`/`COPYING` in the repository | same, C3 |
| `sub2k-kws` | **MIT** `[src]` | "Copyright (c) 2026 Bruno Nunes da Silva" | same, C4 |
| `OpenNAS` | **GPL-3.0** `[src]` | GitHub API licence field `spdx_id: GPL-3.0` | same, C5 |
| `Xilinx/FINN` | **BSD-3-Clause** `[src]` | `LICENSE.txt`, three standard clauses including the no-endorsement clause | same, C6 |
| `fastmachinelearning/hls4ml` | **Apache-2.0** `[src]` | `LICENSE` ("Apache License, Version 2.0, January 2004") | same, C7 |
| Paper-only candidates C8–C16 | **not applicable** `[src]` — no artifact found; several claims are abstract-level only (paywalled full text) | DOI/arXiv records; no code repository | same, C8–C16 |
| POLYN Technology NV-VAD 100 | **proprietary / closed** `[src]` — no open artifact | vendor product page | same, C17 |
| Silero VAD (adjacent, software) | **MIT** `[src]` | `pyproject.toml` classifier "License :: OSI Approved :: MIT License"; PyPI states MIT | same, §4 |

### 2.2 PDKs

| PDK | Licence | Audit section |
|---|---|---|
| SkyWater `sky130A` / `sky130B` | **Apache-2.0** `[src]` | `docs/asic-toolchain-audit.md` §4 |
| GlobalFoundries `gf180mcuD` | **Apache-2.0** `[src]` | same |
| IHP `SG13G2` / `SG13CMOS5L` | **Apache-2.0** `[src]` | same |

PDK licence and PDK qualification are separate questions: all three are open-licensed, and all three are explicitly
**not production-qualified** by their vendors (`docs/asic-toolchain-audit.md` §4).

### 2.3 Tools

| Tool | Licence (where seen) | Audit section |
|---|---|---|
| Yosys | **ISC** `[src]` — README ("a GPL compatible license … similar … to the MIT license or the 2-clause BSD") | `docs/asic-toolchain-audit.md` §2 |
| Verilator | **LGPL-3.0 _or_ Perl Artistic-2.0** (dual) `[src]` | same |
| Icarus Verilog | **GPL-2.0** `[src]` — GitHub licence metadata | same |
| cocotb | **BSD-3-Clause** `[src]` | same |
| sby (SymbiYosys) | **ISC** `[src]`; "the solvers and other components used by SBY come with their own license terms" | same |
| OpenROAD | **BSD-3-Clause** `[src]` | same |
| OpenROAD-flow-scripts (ORFS) | scripts **BSD-3-Clause** `[src]`; "tools/platforms/designs carry their own licences" | same |
| OpenSTA | **GPL-3.0** `[src]` | same |
| LibreLane | **Apache-2.0** `[src]` (`.nix` files MIT) | same |
| OpenLane 1.0 (legacy) | **Apache-2.0** `[src]` | same |
| KLayout | **GPL-3.0** `[src]` | same |
| Magic | **UC Regents permissive notice** `[src]` ("Permission to use, copy, modify, and distribute … without fee is hereby granted"); the repository licence detector reports **no recognised SPDX licence** | same |
| Netgen | **unresolved** `[unres]` — `Copying` contains the text of the **GNU General Public License, Version 1 (Feb 1989)**, the README states no licence, and the licence detector reports none | same |
| OSS CAD Suite (build repo) | **ISC** `[src]`; bundled tools keep their own licences | same |
| Ciel + open_pdks | **Apache-2.0** `[src]` | same |

---

## 3. Obligations that follow if code, tables or structure are reused

Licence conditions, stated as obligations — not as legal advice.

1. **Apache-2.0** (ttgf26-vad RTL, ESP-IDF, hls4ml, LibreLane, OpenLane, all three PDKs, Ciel/open_pdks): retain the
   licence text and all notices; state the changes made; carry any upstream `NOTICE` file forward. Reuse and
   modification are permitted, including commercially.
2. **BSD-3-Clause** (WebRTC C VAD, FINN): source redistribution must retain the copyright notice, the conditions and the
   disclaimer; **binary redistribution — which an RTL/bitstream delivery normally is — must reproduce them "in the
   documentation and/or other materials provided with the distribution"**; neither Google's name nor contributor names
   may endorse derived products without permission. There is **no requirement to publish** derivative source.
3. **Patent grant** (`PATENTS`): Google grants a perpetual, worldwide, non-exclusive, royalty-free, irrevocable (subject
   to its stated termination clause) patent licence for making, using and selling implementations of the WebRTC code
   package. `[inf]` Keeping the WebRTC notices and the `PATENTS` text alongside a hardware port of this algorithm is the
   practical way to stay inside that grant.
4. **MIT** (py-webrtcvad, NAS-GNN-KWS, fpga-audio-filter, sub2k-kws, Silero VAD): the copyright and permission notice must
   be included in all copies or substantial portions.
5. **GPL-3.0 / GPL-2.0** (OpenNAS, OpenSTA, KLayout, Icarus Verilog): copyleft attaches to the licensed work itself.
   `[unres]` **No source read in this phase states whether artefacts produced by a GPL tool inherit the tool's licence**;
   this must be checked before flow scripts or generated files are distributed.
6. **Magic** (UC notice) and **Netgen** (`[unres]`): Magic's notice is permissive but the tool reports no SPDX licence;
   netgen's licence scope is unresolved. Confirm both before relying on them for commercial sign-off.
7. **No licence file** (ASIC_Compressor): all rights reserved by default — reference only; reuse needs the author's
   permission.
8. **Paper-only candidates**: citing a DOI/arXiv record conveys no rights to any code; where no artifact was found, none
   can be reused.
9. **The project's own licence is still open** (§1), so nothing in the repository currently grants anyone rights to
   reuse it.

---

## 4. Provenance notes — what came from where

- **ttgf26-vad is template-derived, not wholly original.** `README.md:5` states it was created from the official
  `TinyTapeout/ttgf-verilog-template`, `src/config.json` is that template's default configuration, the CI workflows call
  `TinyTapeout/tt-gds-action@ttgf26a`, and `test/test.py` carries a Tiny Tapeout copyright line. Any redistribution must
  keep both the project's Apache-2.0 header and the Tiny Tapeout attribution.
- **py-webrtcvad vendors WebRTC code.** The vendored C files are of **mixed vintage** (`vad_sp.c` consistent with
  post-2019-10-17, `webrtc_vad.c` with pre-2019-06-28), so the exact upstream commit the vendored copy corresponds to is
  unresolved (`docs/webrtcvad-audit.md` §13, uncertainties).
- **ESP-IDF's licence is the root `LICENSE`.** Per-component `LICENSE` files do not exist at the audited commit; the
  third-party exceptions in `docs/en/COPYRIGHT.rst` do not touch the VAD files. Espressif documents (datasheet, TRM) are
  cited by page number and are not redistributed.
- **Reference survey.** Of 17 candidates, 8 are FPGA-verified and 3 are fabricated silicon **with no open artifact**, so
  their licences are not applicable and only their papers may be cited. Six candidates carry an explicit open licence
  (MIT ×3, GPL-3.0, BSD-3-Clause, Apache-2.0) and one carries **no licence file at all**.
- **PDKs are referenced, never vendored.** Only names, versions and manifest references belong in this repository.
- **`RTCVAD` is not an established project.** `docs/webrtcvad-audit.md` §14 found no standalone project by that name
  (GitHub `total_count = 4`, all WebRTC-VAD-named; PyPI 404; npm and crates.io zero). The audit's conclusion is that it
  is most plausibly shorthand for WebRTC VAD or the `webrtcvad` package; the naming source itself remains `[unres]`.

---

## 5. Rules applied to this workspace in Phase 1

- **No third-party code was copied into the project.** The project's own files are `README.md`, `.gitignore` and the
  reports under `docs/`; nothing was vendored, and no other project's licence header appears in a project file.
- **Audited sources were read outside the project tree**, in `/tmp` scratch directories and in the session's `.scratch/`
  area. A temporary copy of the vendored WebRTC C sources (184 KB under `.scratch/`) was deleted after the audit; the
  remaining session directories (`data/`, `outputs/`, `runs/`, `scripts/`, `skills/`, `.scratch/`) are platform-owned
  scaffolding covered by `.gitignore`, not project content.
- **No PDK content is present**, only references (names and versions) in the audit text.
- **No commit and no push**: the project repository is still unborn on `main` with zero commits; the audits published no
  file cards of their own.
- **Read-only treatment.** The inspected repositories were treated as read-only reference material; this phase proposes
  no copying of their code.

---

## 6. Uncertainties and unresolved questions

1. **Exact vendored upstream commit** of the WebRTC C sources inside py-webrtcvad (mixed vintages) — unresolved.
2. **Netgen licence scope** — `Copying` holds GPL-v1 text, README states none, detector reports none.
3. **Do GPL tools taint their output?** Not stated in any source read; unresolved and material to how the flow scripts
   are distributed.
4. **Project licence is PENDING** — until decided, the repository grants no rights.
5. **`RTCVAD` naming source** — no authoritative definition found publicly.
6. **Paper-only candidates**: licences are `n/a` because no artifact exists; several measured-silicon claims are
   abstract-level only and were not verified.
7. **Metadata vs file conflicts** worth recording: py-webrtcvad's `setup.py` says MIT while the GitHub API says
   `NOASSERTION`; Magic's licence detector output conflicts with its `LICENSE` text; `test/test.py` is © Tiny Tapeout
   inside an otherwise Apache-2.0 © 2026 Kevin repository.
8. **Datasheet/TRM copyright terms** for redistribution were not read in full — only page-level citation was performed.

---

## 7. Source index (primary artefacts behind this record)

- ttgf26-vad — <https://github.com/antimatter15/ttgf26-vad> (`LICENSE`, `src/project.v`, `test/test.py`, `README.md`,
  `src/config.json`, `gds.yaml`; revision `0c97d596f9cbda144a82eed8f2e39b94e009d68f`)
- ESP-IDF — <https://github.com/espressif/esp-idf> (root `LICENSE`, `docs/en/COPYRIGHT.rst`, `components/**`; commit
  `910013c2c49e0c1fd10448d788b15ef71490a592`)
- py-webrtcvad — <https://github.com/wiseman/py-webrtcvad> (`LICENSE`, `setup.py`; tip `e283ca41df3a84b0e87fb1f5cb9b21580a286b09`)
- WebRTC — <https://webrtc.googlesource.com/src/> (read via a public mirror; `LICENSE`, `PATENTS`, `common_audio/vad/**`)
- ESP32-P4 documents — <https://documentation.espressif.com/esp32-p4-chip-revision-v1.3_datasheet_en.pdf>;
  ESP32-P4 TRM (Ver 1.0), Ch. 45 pp. 2723–2731, Ch. 52 from p. 3176
- Open hardware candidates — repository URLs listed per candidate in `docs/reference-audit.md` §2–§3
- Tool and PDK licences — as cited in `docs/asic-toolchain-audit.md` §2, §4, §9
