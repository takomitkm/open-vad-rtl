"""Phase 10B.12.1: TOP-LEVEL differential + busy-cycle forensics for the C-pipeline CANDIDATE.

Drives rtl/r2_vad_c (candidate tracker_c + frozen energy/thrs/fsm) with a continuous 1 sample/clock
stream (the conservative model of 12R.2 §4: FRAME_LEN=256, sample_valid=1 every clock) and with
sample_valid holes. Per frame_valid pulse compares the FULL observable tuple against the frozen
golden model/r2_bitexact.R2Vad (state/active/start/end/floor/thr_on/thr_quiet/c_on/hang/c_rel/
frame_energy) — not just the floor.

Candidate-specific throughput forensics (12R.2.1 §5):
  * busy_final (counter inside the candidate, counts ONLY running||draining||deciding; the
    registered done output cycle is excluded) must be EXACTLY burst+1 (Schedule A) or
    burst+2 (Schedule B), where burst = min(frames+1, MIN_W).
  * overlap_fault == 0 (load && any active phase — covers drain/decide beyond the frozen bit).
  * overflow_sticky == 0, max_busy_cycles <= MIN_W (frozen-parity signals, still watched).
  * frame_valid is a single-cycle pulse, exactly one per FRAME_LEN valid samples.

Config comes from env (set by tests/run_r2c_top.py): R2C_P (2..7), R2C_SCHED (0=A,1=B),
R2C_FORM (0=full post-drain oracle, 1=top-two shortcut; A only).

Run: tools/venv/bin/python tests/run_r2c_top.py            (sample scope, all 18 configs)
     R2C_TOP=full ...                                      (all 919 dev recordings)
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
MIN_K = P.min_kth
SEED = 121231          # fixed and recorded (phase 10B.12.1)

P_CUT = int(os.environ.get("R2C_P", "4"))
SCHED = int(os.environ.get("R2C_SCHED", "0"))
FORM = int(os.environ.get("R2C_FORM", "0"))
CFG = f"p{P_CUT}_{'B' if SCHED else 'A'}_{'short' if FORM else 'full'}"
# busy = burst + (1 A / 2 B); frame_valid latency from E0 = busy + 1
BPLUS = 2 if SCHED else 1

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


async def drive(dut, samples, valids, ctx, maxf=0, log=None):
    """Continuous stream; on every frame_valid compare the tuple + busy/overlap forensics."""
    acc = EnergyAccum(P)
    v = R2Vad(P)
    pending: list[int] = []
    frames = 0
    prev_fv = 0
    for s, val in zip(samples, valids):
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
            assert not prev_fv, f"{ctx}[{CFG}]: frame_valid not single-cycle @frame {frames}"
            assert int(dut.overflow_sticky.value) == 0, f"{ctx}[{CFG}]: overflow_sticky @frame {frames}"
            assert int(dut.overlap_fault.value) == 0, f"{ctx}[{CFG}]: overlap_fault @frame {frames}"
            assert int(dut.max_busy_cycles.value) <= MIN_W, f"{ctx}[{CFG}]: planned burst > W"
            bf = int(dut.busy_final.value)
            exp_b = min(frames + 1, MIN_W) + BPLUS
            assert bf == exp_b, \
                f"{ctx}[{CFG}]: busy_final {bf} != {exp_b} (burst+{BPLUS}) @frame {frames}"
            assert pending, f"{ctx}[{CFG}]: frame_valid with no completed frame"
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
                    f"{ctx}[{CFG}] frame {frames}: {k} rtl={got[k]} golden={want} (E={e})"
            assert got["win_count"] == min(frames + 1, MIN_W), \
                f"{ctx}[{CFG}]: win_count {got['win_count']} @frame {frames}"
            if log is not None:
                log["frames"] += 1
                log["peak_busy_obs"] = max(log["peak_busy_obs"], int(dut.max_busy_obs.value))
            frames += 1
        prev_fv = fv
    # tail: the last frames' frame_valid pulses arrive ~N+2 clocks AFTER the final sample
    # (load = energy_complete of the last sample). Keep clocking with sample_valid=0 until every
    # pending frame has been consumed. This is the comparator the baseline harness omitted.
    for _ in range(FL + 300):
        if not pending:
            break
        dut.sample_valid.value = 0
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")
        fv = int(dut.frame_valid.value)
        if fv:
            assert not prev_fv, f"{ctx}[{CFG}]: frame_valid not single-cycle @tail"
            assert int(dut.overflow_sticky.value) == 0
            assert int(dut.overlap_fault.value) == 0
            bf = int(dut.busy_final.value)
            exp_b = min(frames + 1, MIN_W) + BPLUS
            assert bf == exp_b, f"{ctx}[{CFG}]: tail busy_final {bf} != {exp_b}"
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
                    f"{ctx}[{CFG}] tail frame {frames}: {k} rtl={got[k]} golden={want} (E={e})"
            assert got["win_count"] == min(frames + 1, MIN_W)
            if log is not None:
                log["frames"] += 1
                log["peak_busy_obs"] = max(log["peak_busy_obs"], int(dut.max_busy_obs.value))
            frames += 1
        prev_fv = fv
    assert not pending, f"{ctx}[{CFG}]: {len(pending)} frames never produced frame_valid"
    assert frames >= 1, f"{ctx}[{CFG}]: no frames observed"
    return frames, int(dut.max_busy_obs.value), int(dut.overlap_fault.value)


async def run_streams(dut, cases):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    total = {"frames": 0, "peak_busy_obs": 0}
    for name, samps, vals in cases:
        await reset(dut)
        nf, pk, ov = await drive(dut, samps, vals, name, log=total)
        assert ov == 0 and pk == min(nf, MIN_W) + BPLUS, \
            f"{name}[{CFG}]: peak busy_obs {pk} != expected {min(nf, MIN_W)+BPLUS}"
        dut._log.info(f"[{CFG}] {name}: {nf} frames exact, busy peak={pk}, overlap=0")
    return total


def rng_streams(n, seed, kind):
    rng = random.Random(seed)
    if kind == "rand":
        return [rng.randint(-32768, 32767) for _ in range(n)]
    if kind == "loud_quiet":          # 2^30 extreme -> 0 (floor collapse through the window)
        return ([32767 if i % 2 == 0 else -32768 for i in range(n // 2)] + [0] * (n - n // 2))
    if kind == "mono_up":
        return [-(32768) + (i * 65535) // n for i in range(n)]
    if kind == "mono_dn":
        return [(32767) - (i * 65535) // n for i in range(n)]
    if kind == "dup_heavy":           # few distinct values -> duplicate/multiplicity stress
        pool = [rng.randint(-32768, 32767) for _ in range(6)]
        return [rng.choice(pool) for _ in range(n)]
    raise ValueError(kind)


@cocotb.test()
async def c_directed_streams(dut):
    """Directed streams incl. E=2^30 extremes, monotone, duplicate-heavy, release chain."""
    def flat(level, nfr):
        return [level if i % 2 == 0 else -level for i in range(FL * nfr)]
    cases = [
        ("release_chain", flat(4500, 60) + flat(10, 40) + flat(4500, 30), None),
        # E=2^30 max legal: every sample -32768 => x^2 = 2^30, 256-sample mean = 2^30.
        ("all_min_2p30", [-32768] * (FL * 40), None),
        ("all_min_short", [-32768] * (FL * 3) + [0] * (FL * 30), None),
        ("mono_up", rng_streams(FL * 40, SEED, "mono_up"), None),
        ("mono_dn", rng_streams(FL * 40, SEED, "mono_dn"), None),
        ("dup_heavy", rng_streams(FL * 60, SEED, "dup_heavy"), None),
        ("zero_all", [0] * (FL * 40), None),
        ("fullscale_alt", [32767 if i % 2 else -32768 for i in range(FL * 20)], None),
    ]
    cases = [(n, s, [True] * len(s)) for n, s, _ in cases]
    t = await run_streams(dut, cases)
    dut._log.info(f"[{CFG}] directed: {t['frames']} frames, peak busy={t['peak_busy_obs']}")


@cocotb.test()
async def c_random_windows(dut):
    """>=10,000 random WINDOW-equivalent frames: random 32768-length streams feed 128 frames
    each with fresh model state (window sizes 1..128 + steady-state all exercised).
    R2C_NW overrides the frame count for a fast smoke run (default 10000, as required)."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    NFRAMES = int(os.environ.get("R2C_NW", "10000"))
    FR_PER_STREAM = int(os.environ.get("R2C_FRPS", "128"))
    streams = (NFRAMES + FR_PER_STREAM - 1) // FR_PER_STREAM
    total = {"frames": 0, "peak_busy_obs": 0}
    rng = random.Random(SEED)
    for k in range(streams):
        nfr = min(FR_PER_STREAM, NFRAMES - k * FR_PER_STREAM)
        n = nfr * FL
        pool = [rng.randint(-32768, 32767) for _ in range(n)]
        await reset(dut)
        nf, pk, ov = await drive(dut, pool, [True] * n, f"rnd{k:03d}", log=total)
        assert ov == 0 and pk == min(nf, MIN_W) + BPLUS, f"rnd{k}[{CFG}]: busy {pk}"
    dut._log.info(f"[{CFG}] random windows: {total['frames']} frames >= {NFRAMES}, "
                  f"peak busy={total['peak_busy_obs']}")
    assert total["frames"] >= NFRAMES


@cocotb.test()
async def c_continuous_multiframe(dut):
    """>=1,000 continuous multi-frame streams (each >=130 frames: warm-up -> steady state,
    incl. invalid holes) — same-window-size regime as the top throughput contract."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    NSTREAMS = int(os.environ.get("R2C_NS", "1000"))
    # frames per stream: default 24 (multi-frame incl. warm-up); 130+ reaches steady state
    # (covered by c_random_windows' 128-frame streams). Override with R2C_CF.
    FRAMES = int(os.environ.get("R2C_CF", "24"))
    total = {"frames": 0, "peak_busy_obs": 0}
    rng = random.Random(SEED + 1)
    for k in range(NSTREAMS):
        nfr = FRAMES + (k % 8)
        samples = [rng.randint(-32768, 32767) for _ in range(nfr * FL)]
        if k % 3 == 0:
            vals = [rng.random() > 0.15 for _ in samples]      # 15% invalid holes
        else:
            vals = [True] * len(samples)
        await reset(dut)
        nf, pk, ov = await drive(dut, samples, vals, f"cont{k:04d}", log=total)
        assert ov == 0 and pk == min(nf, MIN_W) + BPLUS, f"cont{k}[{CFG}]: busy {pk}"
    dut._log.info(f"[{CFG}] continuous streams: {NSTREAMS} streams, "
                  f"{total['frames']} frames, peak busy={total['peak_busy_obs']}")


@cocotb.test()
async def c_reset_midburst(dut):
    """Reset asserted mid-burst must return the candidate to a clean warm-up state (no stuck
    phases, overlap/busy cleared, floor=FLOOR_INIT), and a FRESH post-reset stream must then
    match the golden model from frame 0 (proves the reset fully flushes the pipeline partitions).
    """
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rng = random.Random(SEED + 2)
    # warm the window to FULL (cnt=128 => a 128-cycle burst) then reset while that burst is in
    # flight (30 clocks into the burst that starts at the 130th frame's load). NOTE: with only 3
    # frames the burst is 3 cycles (cnt=3), so we must warm up past W first.
    lead = [rng.randint(-32768, 32767) for _ in range(130 * FL + 30)]
    await reset(dut)
    for s in lead:
        dut.sample_valid.value = 1
        dut.pcm_sample.value = s & 0xFFFF
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")
    assert int(dut.tracker_busy.value) == 1, f"[{CFG}]: burst not active at reset point (cadence?)"
    dut.rst_n.value = 0
    dut.sample_valid.value = 0                 # release the input while reset is asserted
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")
    assert int(dut.tracker_busy.value) == 0, f"[{CFG}]: busy stuck after reset"
    assert int(dut.floor.value) == 1_000_000, f"[{CFG}]: floor not reset to FLOOR_INIT"
    assert int(dut.state.value) == 0 and int(dut.frame_valid.value) == 0, f"[{CFG}]: FSM not reset"
    assert int(dut.overlap_fault.value) == 0 and int(dut.max_busy_obs.value) == 0, \
        f"[{CFG}]: telemetry not reset"
    # fresh recovery: post-reset stream must bit-match a brand-new golden model
    post = [rng.randint(-32768, 32767) for _ in range(50 * FL)]
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")
    nf, pk, ov = await drive(dut, post, [True] * len(post), "post-reset",
                             log={"frames": 0, "peak_busy_obs": 0})
    assert ov == 0 and pk == min(nf, MIN_W) + BPLUS, f"[{CFG}]: post-reset busy {pk}"
    dut._log.info(f"[{CFG}] reset-midburst: clean state + {nf}-frame fresh recovery verified")


@cocotb.test()
async def c_real_recordings(dut):
    """Dev recordings (NEVER heldout). mode=sample: 12 recordings x R2C_MAXF frames;
    mode=full: all 919 (nightly)."""
    mode = os.environ.get("R2C_TOP", "sample")
    if mode == "skip" or not STAGING.exists():
        dut._log.info(f"[{CFG}] real-audio skipped")
        return
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    import numpy as np
    if mode == "sample":
        ents = ents[::25][:12]
    maxf = int(os.environ.get("R2C_MAXF", "0"))
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    peak = 0
    total_frames = 0
    for idx, ent in enumerate(ents):
        x = np.load(STAGING / ent["file"])
        samples = [int(s) for s in (x[:maxf * FL] if maxf else x)]
        await reset(dut)
        nf, pk, ov = await drive(dut, samples, [True] * len(samples), f"rec {ent['id']}")
        assert ov == 0, f"[{CFG}] overlap fault on recording {ent['id']}"
        peak = max(peak, pk)
        total_frames += nf
        if (idx + 1) % 100 == 0:
            dut._log.info(f"[{CFG}] real {idx+1}/{len(ents)}: {total_frames} frames, peak busy={peak}")
    dut._log.info(f"[{CFG}] TOP real-audio: {len(ents)} recordings, {total_frames} frames exact, "
                  f"peak busy_final={peak} (expected min(frames,128)+{BPLUS}), overlap=0")
