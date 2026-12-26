#!/usr/bin/env python3
"""Phase 10B.9 — build model/r2_spec_manifest.json: params, widths, config + file SHAs.

Deterministic; run from repo root. Verifies the manifest's R2 cfg SHA equals the 10B.8 registry
value (guard against hand drift) and records widths actually USED by the golden model.
"""
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "model"))
from r2_bitexact import R2Params  # noqa: E402

MAN = REPO / "analysis/benchmark/results-10b.8-mechanism-research/confirmation-shortlist.json"
REG = REPO / "analysis/benchmark/results-10b.8-mechanism-research/candidate-sha256.json"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    cd = json.loads(MAN.read_text(encoding="utf-8"))["configs"]["M3H16RC8"]
    reg = json.loads(REG.read_text(encoding="utf-8"))
    cfg_sha = hashlib.sha256(json.dumps(cd, sort_keys=True).encode()).hexdigest()
    assert cfg_sha == reg["candidates"]["M3H16RC8"], "R2 cfg drift vs 10B.8 registry!"
    p = R2Params.from_config(cd)
    widths = {
        "sample": {"bits": 16, "signed": True},
        "square": {"bits": 31}, "acc": {"bits": 39}, "energy": {"bits": 31},
        "window_slot": {"bits": 31}, "floor": {"bits": 31},
        "thr_on": {"bits": 33}, "thr_quiet_raw": {"bits": 32},
        "thr_quiet": {"bits": 24, "clamp": [p.sus_t_abs, p.sus_t_max]},
        "c_on": {"bits": 2, "max_load": p.onset_frames - 1},
        "hang_cnt": {"bits": 5, "load": p.hangover_frames},
        "c_rel": {"bits": 4, "load": p.release_confirm},
        "refr": {"bits": 0, "load": p.refractory_frames, "note": "tied 0 for R2"},
        "state": {"bits": 3, "encoding": {"LISTENING": 0, "ACTIVE": 1, "HANG": 2,
                                          "RELEASED": 3, "RELEASING": 4}},
        "frame_index": {"bits": 32, "role": "diagnostic"},
    }
    out = {
        "spec": "phase-10b.9-r2",
        "candidate": "M3H16RC8 (R2)",
        "cfg_sha256": cfg_sha,
        "params": {k: getattr(p, k) for k in p.__dataclass_fields__},
        "cfg88_raw": cd,
        "widths": widths,
        "files_sha256": {
            "model/r2_bitexact.py": sha(REPO / "model/r2_bitexact.py"),
            "tests/test_r2_bitexact.py": sha(REPO / "tests/test_r2_bitexact.py"),
            "analysis/benchmark/cand10b8_models.py": sha(
                REPO / "analysis/benchmark/cand10b8_models.py"),
            "model/pcm_vad_model.py": sha(REPO / "model/pcm_vad_model.py"),
            "analysis/benchmark/event_metrics_v2.py": sha(
                REPO / "analysis/benchmark/event_metrics_v2.py"),
            "analysis/benchmark/research_metrics_10b7.py": sha(
                REPO / "analysis/benchmark/research_metrics_10b7.py"),
            "rtl/pcm_vad.sv": sha(REPO / "rtl/pcm_vad.sv"),
        },
        "registry_links": {
            "shortlist": "analysis/benchmark/results-10b.8-mechanism-research/"
                         "confirmation-shortlist.json",
            "sha_registry": "analysis/benchmark/results-10b.8-mechanism-research/"
                            "candidate-sha256.json",
            "dev_manifest_sha256": "e6a768096d3256ec382d00929fafefe59b623d6aae8e65700a579c5308ba5b9b",
            "heldout_v2_status": "SEALED 25e6dd39fd612f4c3e07ee0a672133c0bb1a3022a3174c7ac78609ed803148e6 (never read)",
        },
        "equivalence": "tests/test_r2_bitexact.py X1 (synthetic) + X2 (real v3-dev); full-919 "
                       "pass recorded in session log 2026-12-26: 0 frame mismatches",
    }
    dst = REPO / "model/r2_spec_manifest.json"
    dst.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("wrote", dst, "cfg sha", cfg_sha[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
