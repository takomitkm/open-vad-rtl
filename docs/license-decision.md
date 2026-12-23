# License Decision Record — Open VAD RTL

**Status: PENDING — no license has been selected or applied.**

The repository has no license: the GitHub API reports no license object for `takomitkm/open-vad-rtl`, and no `LICENSE`
file exists. This record does not choose a license on the project owner's behalf; it records that the decision is open,
together with the candidates and the constraints to decide against.

## Decision needed

Which license will govern the RTL sources, the verification environment and the generated artifacts?

## Candidates (no recommendation asserted — the project owner decides)

| Candidate | Family | Notes for this project |
|---|---|---|
| Apache-2.0 | Permissive | Includes an explicit patent grant; common in hardware projects with contributor agreements |
| MIT | Permissive | Short and widely understood; no explicit patent grant |
| CERN-OHL-P / -W / -S | Hardware-specific | Purpose-built for open hardware; permissive (P) vs reciprocal (W, S) variants |
| Solderpad Hardware License 0.51 | Hardware-specific | Apache-2.0 adapted for hardware |
| TAPR Open Hardware License | Hardware-specific | Older reciprocal open-hardware license |
| GPL-3.0 / LGPL-3.0 | Copyleft software | Not hardware-specific; if used at all, consider restricting it to tooling |

## Constraints to consider

- **Tool licenses are separate.** The project license does not govern the toolchain. Yosys, Verilator, Icarus Verilog,
  OpenROAD and the OSS CAD Suite build each carry their own open-source terms; commercial use must be checked against
  each tool's own license, not against this project's license.
- **PDK terms.** Open PDKs such as sky130 carry their own license and usage terms. The project license cannot grant
  rights over PDK material, so only PDK *references* (paths, versions, manifests) belong in the repository — never PDK
  content.
- **Patent grant.** For a hardware design intended to be reused and fabricated by others, an explicit patent grant is a
  practical consideration.
- **Originality claim.** "Independently designed" should be supported by provenance notes; a license does not by itself
  establish originality.

## Consequence of remaining undecided

Without a license the repository is "all rights reserved" by default: others cannot legally reuse, modify or fabricate
from it. If the intent is genuinely open source, this must be resolved before the design is publicized.

## Record of decision

| Field | Value |
|---|---|
| Decision | PENDING |
| Decided by | — |
| Date | — |
| Chosen license | — |
| Files affected | `LICENSE` (not yet created), `README.md`, `docs/*` |
