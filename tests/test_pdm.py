"""Cocotb differential test: rtl/pdm_frontend.sv vs model/pdm_cic_model.py."""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
from pdm_cic_model import PdmCicModel, first_order_sdm  # noqa: E402

CLK_NS = 10


async def reset(dut):
    dut.rst_n.value = 0
    dut.pdm_data.value = 0
    await Timer(1, unit="ns")
    await RisingEdge(dut.pdm_clk)
    await Timer(1, unit="ns")
    dut.rst_n.value = 1
    await Timer(1, unit="ns")


async def run_bits(dut, bits, label, model=None):
    m = model or PdmCicModel()
    for i, b in enumerate(bits):
        dut.pdm_data.value = 1 if b else 0
        await RisingEdge(dut.pdm_clk)
        await Timer(1, unit="ns")
        exp_valid, exp_sample = m.push(1 if b else 0)
        obs_valid = bool(dut.pcm_valid.value)
        assert obs_valid == exp_valid, f"{label}: valid mismatch at bit {i}: rtl={obs_valid} model={exp_valid}"
        if exp_valid:
            obs_sample = int(dut.pcm_sample.value.to_signed())
            assert obs_sample == exp_sample, f"{label}: sample mismatch at bit {i}: rtl={obs_sample} model={exp_sample}"


def sine_samples(freq_hz: float, n_samples: int, fs: float = 16000.0, amp: float = 0.8):
    return [amp * math.sin(2 * math.pi * freq_hz * k / fs) for k in range(n_samples)]


@cocotb.test()
async def pdm_cic_matches_model(dut):
    cocotb.start_soon(Clock(dut.pdm_clk, CLK_NS, unit="ns").start())
    await reset(dut)
    rng = random.Random(42)

    cases = {
        "zeros": [0] * (128 * 12),
        "ones": [1] * (128 * 12),
        "alternating": [i % 2 for i in range(128 * 12)],
        "random": [rng.randint(0, 1) for _ in range(128 * 12)],
    }
    for freq in (1000, 4000, 8000, 12000):
        cases[f"sine_{freq}"] = first_order_sdm(sine_samples(freq, 20), bit_rate=128)
    for dc in (0.25, 0.5, 0.75):
        cases[f"dc_{dc}"] = first_order_sdm([dc - 0.5] * 20, bit_rate=128)

    for name, bits in cases.items():
        await reset(dut)
        await run_bits(dut, bits, name)


@cocotb.test()
async def pdm_cic_reset(dut):
    cocotb.start_soon(Clock(dut.pdm_clk, CLK_NS, unit="ns").start())
    await reset(dut)
    await run_bits(dut, [1, 0, 1, 1, 0] * 50, "before_reset")
    await reset(dut)
    await run_bits(dut, [0] * (128 * 8), "after_reset")
