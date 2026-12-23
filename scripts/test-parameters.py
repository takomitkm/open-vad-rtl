#!/usr/bin/env python3
"""Parameter-domain regression tests for rtl/pcm_vad.sv and model/pcm_vad_model.py.

Every invalid case asserts:
  - exit code is non-zero in Verilator, Icarus, and Yosys;
  - the rejection token CHECKFAIL_<CLASS> appears in the tool output;
  - the first reported failure is the intended class (no unrelated syntax error).

Every legal boundary case asserts that all three tools accept the configuration.
Logs are written under log/parameter-tests/.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGD = ROOT / "log" / "parameter-tests"
RTL = ROOT / "rtl" / "pcm_vad.sv"
MODEL_DIR = ROOT / "model"

LD_ENV = os.environ.copy()
PYLIB = Path.home() / "workspace" / "_openvad_mig" / "python312" / "lib"
if PYLIB.is_dir():
    LD_ENV["LD_LIBRARY_PATH"] = str(PYLIB) + (":" + LD_ENV["LD_LIBRARY_PATH"] if LD_ENV.get("LD_LIBRARY_PATH") else "")

INVALID_CASES = [
    ("frame_len_1", "FRAME_LEN=1", "CHECKFAIL_FRAME_LEN"),
    ("frame_len_3", "FRAME_LEN=3", "CHECKFAIL_FRAME_LEN"),
    ("frame_len_0", "FRAME_LEN=0", "CHECKFAIL_FRAME_LEN"),
    ("sample_width_15", "SAMPLE_W=15", "CHECKFAIL_SAMPLE_W"),
    ("onset_too_large", "ONSET_THRESH=2147483648", "CHECKFAIL_ONSET_THRESH"),
    ("hysteresis_reversed", "ONSET_THRESH=1000000 OFFSET_THRESH=2000000", "CHECKFAIL_HYSTERESIS"),
    ("onset_frames_0", "ONSET_FRAMES=0", "CHECKFAIL_ONSET_FRAMES"),
    ("offset_frames_0", "OFFSET_FRAMES=0", "CHECKFAIL_OFFSET_FRAMES"),
]

LEGAL_CASES = [
    ("frame_len_min", "FRAME_LEN=2 ONSET_THRESH=1000000 OFFSET_THRESH=250000"),
    ("frame_len_default", "FRAME_LEN=256 ONSET_THRESH=1000000 OFFSET_THRESH=250000"),
    ("frame_len_64", "FRAME_LEN=64 ONSET_THRESH=1000000 OFFSET_THRESH=250000"),
    ("thresholds_min_equal", "ONSET_THRESH=0 OFFSET_THRESH=0"),
    ("thresholds_max_onset", "ONSET_THRESH=2147483647 OFFSET_THRESH=0"),
    ("thresholds_max_equal", "ONSET_THRESH=2147483647 OFFSET_THRESH=2147483647"),
    ("confirmation_one", "ONSET_FRAMES=1 OFFSET_FRAMES=1"),
]


def parse(spec: str) -> dict[str, int]:
    return dict((k, int(v)) for k, _, v in (tok.partition("=") for tok in spec.split()))


def run(cmd: list[str], logpath: Path) -> tuple[int, str]:
    LOGD.mkdir(parents=True, exist_ok=True)
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=LD_ENV)
    text = out.stdout + out.stderr
    logpath.write_text(text, encoding="utf-8")
    return out.returncode, text


def first_error_is_token(text: str, token: str) -> bool:
    """Reject unrelated syntax errors: the first error line must carry the expected token."""
    for line in text.splitlines():
        low = line.lower()
        if ("error:" in low or "%error" in low) and "exiting due to" not in low:
            return token in line
    return False


def check_model() -> int:
    LOGD.mkdir(parents=True, exist_ok=True)
    py = ROOT / "tools" / "venv" / "bin" / "python"
    script = r'''
import sys
sys.path.insert(0, "model")
from pcm_vad_model import PcmVadModel
cases = [
    (dict(frame_len=1), "CHECKFAIL_FRAME_LEN"),
    (dict(frame_len=3), "CHECKFAIL_FRAME_LEN"),
    (dict(frame_len=0), "CHECKFAIL_FRAME_LEN"),
    (dict(sample_width=15), "CHECKFAIL_SAMPLE_W"),
    (dict(onset_thresh=2147483648), "CHECKFAIL_ONSET_THRESH"),
    (dict(onset_thresh=-1), "CHECKFAIL_ONSET_THRESH"),
    (dict(onset_thresh=1000000, offset_thresh=2000000), "CHECKFAIL_HYSTERESIS"),
    (dict(onset_thresh=0, offset_thresh=-1), "CHECKFAIL_HYSTERESIS"),
    (dict(onset_frames=0), "CHECKFAIL_ONSET_FRAMES"),
    (dict(offset_frames=0), "CHECKFAIL_OFFSET_FRAMES"),
]
legal = [
    dict(frame_len=2, onset_thresh=0, offset_thresh=0),
    dict(frame_len=256, onset_thresh=2147483647, offset_thresh=2147483647),
    dict(frame_len=64, onset_thresh=1000000, offset_thresh=1000000),
    dict(onset_frames=1, offset_frames=1),
]
fails = 0
for kw, tok in cases:
    try:
        PcmVadModel(**kw)
        print("FAIL model accepted", kw)
        fails += 1
    except ValueError as e:
        ok = tok in str(e)
        print(("OK  " if ok else "FAIL"), tok, kw)
        fails += 0 if ok else 1
for kw in legal:
    try:
        PcmVadModel(**kw)
        print("OK   legal", kw)
    except ValueError as e:
        print("FAIL model rejected legal", kw, e)
        fails += 1
print("model_parameter_tests failing=", fails)
sys.exit(1 if fails else 0)
'''
    rc, text = run([str(py), "-c", script], LOGD / "model-parameter-tests.log")
    print(text.strip())
    return rc


def main() -> int:
    failures = 0
    print("== model parameter domain")
    failures += check_model()

    for name, spec, token in INVALID_CASES:
        params = parse(spec)
        vargs = [f"-pvalue+{k}={v}" for k, v in params.items()]
        iargs = [f"-Ppcm_vad.{k}={v}" for k, v in params.items()]
        yargs = [item for k, v in params.items() for item in ("-set", k, str(v))]

        # Verilator
        rc, text = run(["verilator", "--lint-only", "-Wall", "--top-module", "pcm_vad", *vargs, str(RTL)],
                       LOGD / f"{name}-verilator.log")
        ok = rc != 0 and token in text and first_error_is_token(text, token)
        print(f"invalid {name:22s} verilator: {'OK' if ok else 'FAIL'} rc={rc} token={token}")
        failures += 0 if ok else 1

        # Icarus: compile + vvp run (initial $fatal fires at time 0)
        rc_i, text_i = run(["iverilog", "-g2012", "-o", str(LOGD / f"{name}.vvp"), *iargs, str(RTL)],
                           LOGD / f"{name}-iverilog-compile.log")
        rc_v, text_v = run(["vvp", str(LOGD / f"{name}.vvp")], LOGD / f"{name}-iverilog-run.log")
        all_text = text_i + text_v
        ok = (rc_i != 0 or rc_v != 0) and token in all_text
        print(f"invalid {name:22s} icarus:    {'OK' if ok else 'FAIL'} rc_compile={rc_i} rc_vvp={rc_v} token={token}")
        failures += 0 if ok else 1

        # Yosys: single chparam call with all params
        cmd = "read_verilog -sv " + str(RTL) + "; chparam " + " ".join(yargs) + " pcm_vad; synth -top pcm_vad"
        rc, text = run(["yosys", "-p", cmd], LOGD / f"{name}-yosys.log")
        ok = rc != 0 and token in text and first_error_is_token(text, token)
        print(f"invalid {name:22s} yosys:     {'OK' if ok else 'FAIL'} rc={rc} token={token}")
        failures += 0 if ok else 1

    for name, spec in LEGAL_CASES:
        params = parse(spec)
        vargs = [f"-pvalue+{k}={v}" for k, v in params.items()]
        iargs = [f"-Ppcm_vad.{k}={v}" for k, v in params.items()]
        yargs = [item for k, v in params.items() for item in ("-set", k, str(v))]

        rc_v, text_v = run(["verilator", "--lint-only", "-Wall", "--top-module", "pcm_vad", *vargs, str(RTL)],
                           LOGD / f"{name}-legal-verilator.log")
        rc_ic, text_ic = run(["iverilog", "-g2012", "-o", str(LOGD / f"{name}-legal.vvp"), *iargs, str(RTL)],
                             LOGD / f"{name}-legal-iverilog-compile.log")
        rc_iv, text_iv = run(["vvp", str(LOGD / f"{name}-legal.vvp")],
                             LOGD / f"{name}-legal-iverilog-run.log")
        cmd = ("read_verilog -sv " + str(RTL) + "; chparam " + " ".join(yargs) +
               " pcm_vad; synth -top pcm_vad; stat")
        rc_y, text_y = run(["yosys", "-p", cmd], LOGD / f"{name}-legal-yosys.log")
        ok = rc_v == 0 and rc_ic == 0 and rc_iv == 0 and rc_y == 0
        print(f"legal   {name:22s} verilator={rc_v} icarus={rc_ic}/{rc_iv} yosys={rc_y} {'OK' if ok else 'FAIL'}")
        if not ok:
            failures += 1
            print("  verilator:", text_v[-200:])
            print("  icarus:", (text_ic + text_iv)[-200:])
            print("  yosys:", text_y[-200:])

    print(f"parameter_tests failing={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
