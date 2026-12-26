"""Phase 10B.10 Layer-2b: TOP-LEVEL continuous sample-stream differential + throughput proof.

Drives rtl/r2_vad with a real PCM sample stream (sample_valid + pcm_sample) — the frozen baseline
handshake, INCLUDING sample_valid=0 holes. This is the throughput evidence the review demanded:
the min-tracker burst runs under the TRUE audio cadence (one load per 256 VALID samples), the
burst overlaps the NEXT frame's accumulation by design, and the design must show a frame_valid
pulse per frame with no lost update. Proven per frame (passively observed each cycle):
  * overflow_sticky == 0 -> a new energy_complete NEVER arrived while the prior burst ran =>
    no lost update / no overwrite of in-flight data (the exact failure the review names).
  * max_busy_cycles <= MIN_W -> the burst fits the frame interval (2x margin, W=128 vs 256).
  * frame_valid is a single-cycle pulse, exactly one per FRAME_LEN valid samples (no merge/split).
  * every output tuple (state/active/pulses/floor/thr/counters) bit-equal to R2Vad; E from
    EnergyAccum (invalid-masked) matches frame_energy.
Run: tools/venv/bin/python tests/run_r2_top.py   (R2_TOP=sample|full|skip, R2_MAXF=n)
"""
from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
from r2_bitexact import EnergyAccum, R2Params, R2Vad  # noqa: E402

MAN = ROOT / "analysis/benchmark/results-10b.8-mechanism-research/confirmation-shortlist.json"
CD = json.loads(MAN.read_text(encoding="utf-8"))["configs"]["M3H16RC8"]
P = R2Params.from_config(CD)
FL = P.frame_len
MIN_W = P.min_window
STAGING = Path.home() / "workspace/_openvad_mig/datasets/prepared-v3-dev"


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


async def drive(dut, samples, valids, ctx, maxf=0):
    """Push a continuous sample stream one/cycle; on each frame_valid pulse compare the tuple."""
    acc = EnergyAccum(P)
    v = R2Vad(P)
    pending: list[int] = []
    frames = 0
    prev_fv = 0
    for i, (s, val) in enumerate(zip(samples, valids)):
        if maxf and frames >= maxf:
            break
        dut.sample_valid.value = 1 if val else 0
        dut.pcm_sample.value = (s & 0xFFFF)
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")
        if val:
            e = acc.push(s, valid=True)
            if e is not None:
                pending.append(int(e))
        fv = int(dut.frame_valid.value)
        if fv:
            assert not prev_fv, f"{ctx}: frame_valid not single-cycle @frame {frames}"
            assert int(dut.overflow_sticky.value) == 0, \
                f"{ctx}: overflow_sticky set (burst overlap/lost update) @frame {frames}"
            assert int(dut.max_busy_cycles.value) <= MIN_W, \
                f"{ctx}: burst {int(dut.max_busy_cycles.value)} > W={MIN_W}"
            assert pending, f"{ctx}: frame_valid with no completed frame (cadence/merge bug)"
            e = pending.pop(0)
            exp = v.process_frame(e)
            got = dict(state=int(dut.state.value), active=int(dut.speech_active.value),
                       speech_start=int(dut.speech_start.value), speech_end=int(dut.speech_end.value),
                       floor=int(dut.floor.value), thr_on=int(dut.thr_on.value),
                       thr_quiet=int(dut.thr_quiet.value), c_on=int(dut.c_on.value),
                       hang_cnt=int(dut.hang_cnt.value), c_rel=int(dut.c_rel.value),
                       win_count=int(dut.win_count.value), energy=int(dut.frame_energy.value))
            for k, want in (("state", exp["state"]), ("active", exp["active"]),
                            ("speech_start", exp["speech_start"]), ("speech_end", exp["speech_end"]),
                            ("floor", exp["floor"]), ("thr_on", exp["thr_on"]),
                            ("thr_quiet", exp["thr_quiet"]), ("c_on", exp["c_on"]),
                            ("hang_cnt", exp["hang_cnt"]), ("c_rel", exp["c_rel"]),
                            ("energy", e)):
                assert got[k] == want, \
                    f"{ctx} frame {frames}: {k} rtl={got[k]} golden={want} (E={e})"
            assert got["win_count"] == min(frames + 1, MIN_W), \
                f"{ctx}: win_count {got['win_count']} @frame {frames}"
            frames += 1
        prev_fv = fv
    assert frames >= 1, f"{ctx}: no frames observed"
    return frames, int(dut.max_busy_cycles.value)


@cocotb.test()
async def top_synth_streams(dut):
    """Synthetic PCM streams: loud->idle->loud release chain, full-scale extremes, alternating."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())

    def flat(level, nfr):
        return [level if i % 2 == 0 else -level for i in range(FL * nfr)]
    cases = {
        "release_chain": flat(4500, 60) + flat(10, 40) + flat(4500, 30),
        "fullscale": [32767 if i % 2 else -32768 for i in range(FL * 10)] + [0] * (FL * 20),
        "all_min": [-32768] * (FL * 3) + [0] * (FL * 30),
    }
    for name, samps in cases.items():
        await reset(dut)
        nf, mb = await drive(dut, samps, [True] * len(samps), name)
        dut._log.info(f"{name}: {nf} frames exact, max_busy={mb}")


@cocotb.test()
async def top_invalid_gaps(dut):
    """sample_valid=0 holes must not accumulate/advance the frame index (baseline E3 semantics)."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)
    rng = random.Random(7)
    samps = [rng.randint(-32768, 32767) for _ in range(FL * 30)]
    vals = [rng.random() > 0.25 for _ in samps]     # 25% invalid
    nf, mb = await drive(dut, samps, vals, "gaps")
    dut._log.info(f"gaps: {nf} frames exact, max_busy={mb}")


@cocotb.test()
async def top_real_audio(dut):
    """Continuous real PCM sample streams through the FULL top (incl energy datapath)."""
    mode = os.environ.get("R2_TOP", "sample")
    if mode == "skip" or not STAGING.exists():
        dut._log.info("top real-audio skipped")
        return
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    import numpy as np
    if mode == "sample":
        ents = ents[::25][:12]
    maxf = int(os.environ.get("R2_MAXF", "0"))
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    peak = 0
    for idx, ent in enumerate(ents):
        x = np.load(STAGING / ent["file"])
        samples = [int(s) for s in (x[:maxf * FL] if maxf else x)]
        await reset(dut)
        nf, mb = await drive(dut, samples, [True] * len(samples), f"top {ent['id']}", maxf=maxf)
        peak = max(peak, mb)
        dut._log.info(f"top real {idx+1}/{len(ents)} {ent['id']}: {nf} frames exact, max_busy={mb}, overflow=0")
    dut._log.info(f"TOP throughput: peak max_busy_cycles={peak} <= W={MIN_W}, all overflow=0")
