"""Phase 10B.10 Layer-1 unit vectors: r2_thrs direct table walk (verification-plan L1.3).

Drives the combinational r2_thrs module standalone across the floor boundary table incl.
values unreachable through the frame pipeline (0, 2^30) and every clamp edge:
  F=0        -> thr_on=1e6 (clamp lo), thr_quiet=250k (clamp lo)
  F=249999   -> pre=499998 <250k? no: 499,998 >= 250,000 -> thr_quiet=499,998; thr_on=max(999,996,1e6)=1e6
  F=250000   -> thr_quiet=500,000; thr_on=1e6 (8-bit exact edge at 4*250k=1e6: ge picks raw==1e6)
  F=500000   -> thr_on=2e6, thr_quiet=1e6
  F=1e6      -> thr_on=4e6, thr_quiet=2e6          (reset state values, fixed-point spec §4)
  F=8e6      -> thr_on=32e6, thr_quiet=16e6 (== SUS_T_MAX ceiling edge)
  F=8e6+1    -> thr_quiet=16e6 (clamped), thr_on=32e6+4
  F=2^30-1   -> thr_on=(2^30-1)<<2=4,294,967,292, thr_quiet=16e6
  F=2^30     -> thr_on=4,294,967,296 (2^32, 33-bit max case), thr_quiet=16e6
Golden values recomputed in Python with the exact spec formulas (no hand typing).
"""
from __future__ import annotations

import sys
from pathlib import Path

import cocotb
from cocotb.triggers import Timer

ROOT = Path(__file__).resolve().parents[1]

ONSET_T_ABS = 1_000_000
SUS_T_ABS = 250_000
SUS_T_MAX = 16_000_000


def golden(f: int):
    on = max(f << 2, ONSET_T_ABS)
    q = min(max(f << 1, SUS_T_ABS), SUS_T_MAX)
    return on, q


TABLE = [0, 1, 249_999, 250_000, 500_000, 999_999, 1_000_000, 1_000_001,
         4_000_000, 8_000_000, 8_000_001, 16_000_000, (1 << 30) - 1, 1 << 30]


@cocotb.test()
async def thrs_table_walk(dut):
    for f in TABLE:
        dut.floor.value = f
        await Timer(3, unit="ns")            # purely combinational: settle
        on, q = int(dut.thr_on.value), int(dut.thr_quiet.value)
        e_on, e_q = golden(f)
        assert on == e_on, f"F={f}: thr_on rtl={on} golden={e_on}"
        assert q == e_q, f"F={f}: thr_quiet rtl={q} golden={e_q}"
        assert on <= (1 << 33) - 1
        assert q <= SUS_T_MAX
    # invariant spot-check over a dense sweep
    for f in range(0, (1 << 30) + 1, 131_071):
        dut.floor.value = f
        await Timer(3, unit="ns")
        e_on, e_q = golden(f)
        assert int(dut.thr_on.value) == e_on and int(dut.thr_quiet.value) == e_q, f"sweep F={f}"
    dut._log.info("r2_thrs table walk + dense sweep exact")
