"""Cocotb differential test: rtl/pcm_vad_adv.sv vs model/candidate_vad.py (bit-exact)."""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
from candidate_vad import CandidateVad  # noqa: E402

CLK_NS = 10
FRAME_LEN = 256


async def reset(dut):
    dut.rst_n.value = 0
    dut.sample_valid.value = 0
    dut.pcm_sample.value = 0
    await Timer(1, unit="ns")
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")


async def push_sample(dut, sample, valid=True):
    dut.sample_valid.value = 1 if valid else 0
    dut.pcm_sample.value = sample & 0xFFFF
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")
    return dict(
        frame_valid=bool(dut.frame_valid.value),
        energy=int(dut.frame_energy.value),
        zcr=int(dut.frame_zcr.value),
        active=bool(dut.speech_active.value),
        start=bool(dut.speech_start.value),
        end=bool(dut.speech_end.value),
    )


async def run_sequence(dut, samples, valids, seed):
    m = CandidateVad()
    frame = []
    frame_res = None
    for s, v in zip(samples, valids):
        frame_res = None
        if v:
            frame.append(int(s))
            if len(frame) == FRAME_LEN:
                frame_res = m.process_frame(frame)
                frame = []
        obs = await push_sample(dut, s, v)
        if frame_res is not None:
            assert obs["frame_valid"] == frame_res.frame_valid, f"seed {seed} frame_valid"
            assert obs["energy"] == frame_res.energy, f"seed {seed} energy {obs['energy']} != {frame_res.energy}"
            assert obs["zcr"] == frame_res.zcr, f"seed {seed} zcr {obs['zcr']} != {frame_res.zcr}"
            assert obs["active"] == frame_res.speech_active, f"seed {seed} active"
            assert obs["start"] == frame_res.speech_start, f"seed {seed} start"
            assert obs["end"] == frame_res.speech_end, f"seed {seed} end"
        else:
            assert not obs["frame_valid"], f"seed {seed} unexpected frame_valid"
            assert not obs["start"] and not obs["end"], f"seed {seed} unexpected event"


@cocotb.test()
async def adv_matches_model_random(dut):
    cocotb.start_soon(Clock(dut.clk, CLK_NS, unit="ns").start())
    await reset(dut)
    for seed in (1, 2, 3):
        rng = random.Random(seed)
        samples = [rng.randint(-32768, 32767) for _ in range(FRAME_LEN * 60)]
        valids = [rng.random() > 0.1 for _ in range(len(samples))]
        await run_sequence(dut, samples, valids, seed)
        await reset(dut)


@cocotb.test()
async def adv_silence_and_reset(dut):
    cocotb.start_soon(Clock(dut.clk, CLK_NS, unit="ns").start())
    await reset(dut)
    # quiet frames -> no speech
    await run_sequence(dut, [0] * (FRAME_LEN * 6), [True] * (FRAME_LEN * 6), "quiet")
    await reset(dut)
    # reset mid-frame discards partial state; model new instance after reset
    await push_sample(dut, 1000, True)
    await push_sample(dut, 1000, True)
    await reset(dut)
    await run_sequence(dut, [1000] * (FRAME_LEN * 8), [True] * (FRAME_LEN * 8), "after_reset")


@cocotb.test()
async def adv_directed_patterns(dut):
    cocotb.start_soon(Clock(dut.clk, CLK_NS, unit="ns").start())
    await reset(dut)
    patterns = {
        "silence": [0] * (FRAME_LEN * 6),
        "constant_1000": [1000] * (FRAME_LEN * 8),
        "alternating_fullscale": [32767 if i % 2 == 0 else -32768 for i in range(FRAME_LEN * 6)],
        "bursty": [1000] * (FRAME_LEN * 4) + [0] * (FRAME_LEN * 6) + [1000] * (FRAME_LEN * 4),
    }
    rng = random.Random(123)
    patterns["random_noise"] = [rng.randint(-32768, 32767) for _ in range(FRAME_LEN * 20)]
    for name, samples in patterns.items():
        await reset(dut)
        await run_sequence(dut, samples, [True] * len(samples), name)


@cocotb.test()
async def adv_real_audio_subset(dut):
    cocotb.start_soon(Clock(dut.clk, CLK_NS, unit="ns").start())
    manifest = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared" / "manifest.jsonl"
    if not manifest.exists():
        dut._log.info("real-audio manifest not present; skipping real-audio subset")
        return
    import json
    import numpy as np
    entries = [json.loads(l) for l in manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    picked = []
    for cond in ("clean", "music-only", "music5", "music0"):
        c = [e for e in entries if e["split"] == "test" and e["condition"] == cond]
        if c:
            picked.append(c[0])
    max_frames = 120
    for e in picked:
        x = np.load(Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared" / e["file"])
        n = min(len(x), max_frames * FRAME_LEN)
        samples = [int(s) for s in x[:n]]
        await reset(dut)
        await run_sequence(dut, samples, [True] * len(samples), f"real:{e['id']}")
