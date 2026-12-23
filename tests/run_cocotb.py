#!/usr/bin/env python3
"""Build pcm_vad once per configuration and run the cocotb test modules.
Exit code 0 only if every module passes. Results are parsed from cocotb's results.xml."""
import os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "venv" / "lib" / "python3.12" / "site-packages"))
from cocotb_tools.runner import get_runner          # noqa: E402

RTL = [str(ROOT / "rtl" / "pcm_vad.sv")]
RUNS = ROOT / "runs"
TESTS = ROOT / "tests"

CONFIGS = {
    "default": dict(FRAME_LEN=256, ONSET_THRESH=1000000, OFFSET_THRESH=250000,
                    ONSET_FRAMES=3, OFFSET_FRAMES=5,
                    modules=["test_frame", "test_energy", "test_fsm", "test_random"]),
    "alt": dict(FRAME_LEN=64, ONSET_THRESH=1000000, OFFSET_THRESH=250000,
                ONSET_FRAMES=1, OFFSET_FRAMES=2, modules=["test_alt_params"]),
    "one": dict(FRAME_LEN=8, ONSET_THRESH=1000000, OFFSET_THRESH=250000,
                ONSET_FRAMES=1, OFFSET_FRAMES=1, modules=["test_boundaries_one"]),
    "wide": dict(FRAME_LEN=16, ONSET_THRESH=1000000, OFFSET_THRESH=250000,
                 ONSET_FRAMES=17, OFFSET_FRAMES=9, modules=["test_boundaries_wide"]),
}
ENV_KEYS = {"FRAME_LEN": "VAD_FRAME_LEN", "ONSET_THRESH": "VAD_ONSET_THRESH",
            "OFFSET_THRESH": "VAD_OFFSET_THRESH", "ONSET_FRAMES": "VAD_ONSET_FRAMES",
            "OFFSET_FRAMES": "VAD_OFFSET_FRAMES"}


def find_results_xml(build_dir, since):
    cands = [TESTS / "results.xml", Path(build_dir) / "results.xml", Path.cwd() / "results.xml"]
    newest = None
    for c in cands:
        if c.exists() and c.stat().st_mtime >= since:
            if newest is None or c.stat().st_mtime > newest.stat().st_mtime:
                newest = c
    return newest


def main():
    runner = get_runner("icarus")
    failures = 0
    total = 0
    for name, cfg in CONFIGS.items():
        params = {k: v for k, v in cfg.items() if k != "modules"}
        build_dir = str(RUNS / "sim_build" / name)
        Path(build_dir).mkdir(parents=True, exist_ok=True)
        print(f"== build {name}: {params}")
        runner.build(sources=RTL, hdl_toplevel="pcm_vad", build_dir=build_dir, parameters=params)
        for key, env in ENV_KEYS.items():
            os.environ[env] = str(params[key])
        for module in cfg["modules"]:
            total += 1
            print(f"-- run {module} [{name}]")
            since = time.time() - 1
            try:
                runner.test(hdl_toplevel="pcm_vad", test_module=module,
                            test_dir=str(TESTS), build_dir=build_dir)
            except Exception as exc:                       # noqa: BLE001
                print(f"   {module}: runner reported {type(exc).__name__}: {exc}")
            xml = find_results_xml(build_dir, since)
            nfail = xml.read_text(errors="ignore").count("<failure") if xml else -1
            if nfail != 0:
                failures += 1
                print(f"   {module}: FAIL ({nfail} failure entries in {xml})")
            else:
                print(f"   {module}: PASS")
    print(f"== cocotb summary: modules={total} failing={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
