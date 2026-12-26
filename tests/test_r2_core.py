"""Phase 10B.10 Layer-2a: frame-level differential test, RTL r2_vad vs golden model/r2_bitexact.

Drives the DUT by pulsing `load` and feeding `load_val` one energy per frame (the r2_tracker
interface at top level is internal; this wrapper mirrors exactly one frame at its natural
1-cycle-per-item cadence). Checks EVERY golden output per frame: state, active, start/end,
floor, thr_on, thr_quiet, c_on, hang_cnt, c_rel, done ordering. Throughput assertions:
busy must be low when a new frame is applied (no overlap/backlog) and burst cycles <= MIN_W.

Run: tools/venv/bin/python tests/run_r2_cocotb.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
from r2_bitexact import R2Params, R2Vad  # noqa: E402

MAN = ROOT / "analysis/benchmark/results-10b.8-mechanism-research/confirmation-shortlist.json"
CD = json.loads(MAN.read_text(encoding="utf-8"))["configs"]["M3H16RC8"]
P = R2Params.from_config(CD)
MIN_W = P.min_window
MIN_K = P.min_kth

LOUD, QUIET = 20_000_000, 10_000


async def apply_reset(dut):
    dut.rst_n.value = 0
    dut.load.value = 0
    dut.load_val.value = 0
    await Timer(1, unit="ns")
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")


async def one_frame(dut, m: R2Vad, e: int, ctx: str):
    """Apply one frame energy, wait for done, compare against the golden model, return burst cycles."""
    assert int(dut.busy.value) == 0, f"{ctx}: tracker still busy when a new frame was applied (backlog)"
    dut.load.value = 1
    dut.load_val.value = e
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")
    dut.load.value = 0
    cycles = 0
    while True:
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")
        cycles += 1
        if int(dut.done.value):
            break
        if cycles > MIN_W + 8:
            raise AssertionError(f"{ctx}: burst exceeded frame budget ({cycles} cycles, busy={int(dut.busy.value)})")
    # done arrives one cycle after the final burst cycle => cycles = burst_len + 1 <= W + 1
    assert cycles <= MIN_W + 1, f"{ctx}: burst {cycles - 1} > W={MIN_W} cycles (throughput violation)"
    exp = m.process_frame(int(e))
    got = dict(state=int(dut.state.value), active=int(dut.speech_active.value),
               speech_start=int(dut.speech_start.value), speech_end=int(dut.speech_end.value),
               floor=int(dut.floor.value), thr_on=int(dut.thr_on.value),
               thr_quiet=int(dut.thr_quiet.value), c_on=int(dut.c_on.value),
               hang_cnt=int(dut.hang_cnt.value), c_rel=int(dut.c_rel.value),
               win_count=int(dut.win_count.value))
    for k in ("state", "active", "speech_start", "speech_end", "floor", "thr_on", "thr_quiet",
              "c_on", "hang_cnt", "c_rel"):
        assert got[k] == exp[k], f"{ctx} frame {exp['frame']}: {k} rtl={got[k]} golden={exp[k]} (E={e})"
    # window size contract: min(frame+1, W)
    exp_wc = min(m.frame_index, MIN_W)   # frame_index already advanced
    assert got["win_count"] == exp_wc, f"{ctx}: win_count {got['win_count']} != {exp_wc}"
    return cycles


async def idle(dut, n):
    dut.load.value = 0
    for _ in range(n):
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")
        assert not dut.done.value, "done without a load"


@cocotb.test()
async def r2_reset_state(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await apply_reset(dut)
    assert int(dut.floor.value) == 1_000_000, "floor init (spec 1b)"
    assert int(dut.state.value) == 0 and not dut.speech_active.value
    assert not dut.speech_start.value and not dut.speech_end.value


@cocotb.test()
async def r2_directed_scenarios(dut):
    """Mirror golden model tests 2a/2b,3d2/3e2,5,7,8,9,11 at the RTL level."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for name, seq in {
        "warmup": [LOUD] * 10,
        "fall-boundary": [LOUD] * 140 + [QUIET] * 10,
        "rise-boundary": [QUIET] * 140 + [LOUD] * 122,
        "burst-release": [LOUD] * 140 + [QUIET] * 40 + [LOUD] * 10,
        "release-cancel": [LOUD] * 140 + [QUIET] * (P.hangover_frames + 3) + [LOUD] * 60,
        "extremes": [0] * 5 + [(1 << 30)] * 10 + [0] * 5,
        "dups": [1_000_000] * 9 + [9_000_000] + [1_000_000] * 8 + [9_000_000],
        "blips": [QUIET, LOUD, QUIET, LOUD, QUIET, LOUD, QUIET] * 30,
    }.items():
        await apply_reset(dut)
        m = R2Vad(P)
        for i, e in enumerate(seq):
            await one_frame(dut, m, e, f"{name}[{i}]")
            await idle(dut, 20 if name != "blips" else 256)  # realistic inter-frame idle gaps


@cocotb.test()
async def r2_random_streams(dut):
    """Fixed-seed pseudo-random energy streams incl. dense (no idle) cadence."""
    import random
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rng = random.Random(2026)
    await apply_reset(dut)
    m = R2Vad(P)
    for i in range(3000):
        r = rng.random()
        if r < 0.4:
            e = rng.randint(0, 3_000_000)
        elif r < 0.8:
            e = rng.randint(10_000_000, 1 << 30)
        else:
            e = rng.choice([0, 1 << 30, 999_999, 1_000_000, 250_000, 16_000_000, 16_000_001])
        await one_frame(dut, m, e, f"rand[{i}]")   # dense: next frame right after done
    # sparse variant with idle gaps
    await apply_reset(dut)
    m = R2Vad(P)
    for i in range(600):
        e = rng.randint(0, 1 << 30)
        await one_frame(dut, m, e, f"sparse[{i}]")
        await idle(dut, rng.randint(0, 200))


@cocotb.test()
async def r2_real_audio(dut):
    """All-or-sample real prepared-v3-dev energies (env R2_REAL=full|sample|skip)."""
    import os
    mode = os.environ.get("R2_REAL", "sample")
    if mode == "skip":
        dut._log.info("real audio skipped by env")
        return
    st = Path.home() / "workspace/_openvad_mig/datasets/prepared-v3-dev"
    if not st.exists():
        dut._log.warning("prepared-v3-dev absent; skipping")
        return
    ents = [json.loads(l) for l in (st / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    import numpy as np
    if mode == "sample":
        ents = ents[::9][:40]
    shard = os.environ.get("R2_SHARD", "")
    if shard and mode == "full":
        si, sn = (int(t) for t in shard.split("/"))
        assert 0 <= si < sn, f"bad R2_SHARD {shard!r}"
        ents = ents[si::sn]
        dut._log.info(f"shard {si}/{sn}: {len(ents)} recordings")
    max_frames = int(os.environ.get("R2_MAXF", "0"))
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for idx, ent in enumerate(ents):
        x = np.load(st / ent["file"])
        n = len(x) // P.frame_len
        if max_frames:
            n = min(n, max_frames)
        fr = x[: n * P.frame_len].reshape(n, P.frame_len).astype(np.int64)
        energy = (fr * fr).sum(axis=1) >> 8
        await apply_reset(dut)
        m = R2Vad(P)
        for i in range(n):
            await one_frame(dut, m, int(energy[i]), f"real {ent['id']}[{i}]")
        dut._log.info(f"real {idx + 1}/{len(ents)} {ent['id']}: {n} frames exact")
