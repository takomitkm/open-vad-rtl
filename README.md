# Open VAD RTL

An independently designed, open-source hardware voice activity detector (VAD), written as synthesizable RTL.

## Status

PCM VAD baseline implemented and verified (Phases 2A–4.2); real-audio evaluation in progress (Phase 5).
Authoritative status: [`docs/project-status.md`](docs/project-status.md) and [`docs/roadmap-status.md`](docs/roadmap-status.md).

Highlights:
- `rtl/pcm_vad.sv` — 16-bit fixed-point frame-energy VAD with hysteresis FSM; legal parameter
  domain enforced at elaboration/simulation in Verilator, Icarus, and Yosys (Phase 4.2).
- `model/pcm_vad_model.py` — independent bit-exact Python golden model with the same domain checks.
- `tests/` — 7 cocotb modules; `tb/` — baseline + directed edge testbenches.
- `formal/` — bounded proofs with negative control (`yosys` + `yosys-smtbmc` + `z3`).
- `analysis/` — Phase 5 evaluation corpus and benchmark scripts (LibriSpeech + MUSAN, CC BY 4.0).

## Objective

Develop a fully self-designed, synthesizable hardware VAD, eventually targeting open-source PDKs and a reproducible
RTL-to-GDS flow.

## Toolchain (verified locally, WSL2 Ubuntu 26.04)

- Simulation/lint: Verilator 5.032, Icarus Verilog 12.0, cocotb 2.0.1 + pytest 8.4.2.
- Synthesis: Yosys 0.52 (generic; PDK-specific flow comes later).
- Formal: `yosys` + `yosys-smtbmc` + `z3` (bounded; no SymbiYosys required).

## Quick start (WSL2/Linux)

```bash
bash scripts/check-tools.sh       # toolchain self-check
bash scripts/run-tests.sh         # lint + Icarus TB + cocotb + Yosys synthesis
bash scripts/run-formal.sh        # bounded formal + negative control
python3 scripts/test-parameters.py  # parameter-domain negative/positive tests (3 tools)
python3 scripts/check-xprop.py      # directed X-propagation simulation checks
```

Python deps live in `tools/venv` built from `docs/python-dependencies.txt`; see
[`docs/local-toolchain.md`](docs/local-toolchain.md) for the exact local recipe (source-built
Python 3.12 with shared libpython on Ubuntu 26.04).

## Repository layout

| Path | Contents |
|---|---|
| `rtl/` | synthesizable VAD RTL |
| `model/` | independent Python golden model |
| `tb/`, `tests/` | testbenches and cocotb suites |
| `formal/` | bounded formal harnesses |
| `scripts/` | regression entry points |
| `analysis/` | real-audio dataset preparation and benchmark scripts |
| `docs/` | phase reports, protocol, audits, decisions, known issues |
| `log/` | verification logs and evidence |

## License

Not yet selected; see [`docs/license-decision.md`](docs/license-decision.md). Third-party data
used during evaluation (LibriSpeech, MUSAN) is CC BY 4.0 and stays outside the repository.
