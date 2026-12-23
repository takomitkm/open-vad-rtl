"""Shared test helpers (clock/reset/drive/observe). No RTL logic is duplicated here:
expectations always come from model/pcm_vad_model.py, which is written independently."""
import os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
from pcm_vad_model import PcmVadModel  # noqa: E402

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

CLK_NS = 10


def env_int(name, default):
    return int(os.environ.get(name, default))


def config():
    return dict(frame_len=env_int("VAD_FRAME_LEN", 256),
                onset_thresh=env_int("VAD_ONSET_THRESH", 1000000),
                offset_thresh=env_int("VAD_OFFSET_THRESH", 250000),
                onset_frames=env_int("VAD_ONSET_FRAMES", 3),
                offset_frames=env_int("VAD_OFFSET_FRAMES", 5))


CFG = config()
FRAME_LEN = CFG["frame_len"]


def make_model():
    return PcmVadModel(**config())


class Driver:
    """Drives one input cycle per push() and returns the values published after that edge."""

    def __init__(self, dut):
        self.dut = dut

    async def start(self, reset_cycles=2):
        cocotb.start_soon(Clock(self.dut.clk, CLK_NS, unit="ns").start())
        self.dut.rst_n.value = 0
        self.dut.sample_valid.value = 0
        self.dut.pcm_sample.value = 0
        for _ in range(reset_cycles):
            await RisingEdge(self.dut.clk)
        self.dut.rst_n.value = 1
        await RisingEdge(self.dut.clk)
        await Timer(1, unit="ns")

    async def assert_reset(self, cycles=2):
        """Hold reset for `cycles`, then release it and settle (rst_n is synchronous)."""
        self.dut.rst_n.value = 0
        self.dut.sample_valid.value = 0
        for _ in range(cycles):
            await RisingEdge(self.dut.clk)
        self.dut.rst_n.value = 1
        await RisingEdge(self.dut.clk)
        await Timer(1, unit="ns")

    async def push(self, sample, valid=True):
        self.dut.sample_valid.value = 1 if valid else 0
        self.dut.pcm_sample.value = sample & 0xFFFF          # signed 16-bit two's complement
        await RisingEdge(self.dut.clk)
        await Timer(1, unit="ns")
        return self.observe()

    def observe(self):
        return dict(frame_valid=bool(self.dut.frame_valid.value),
                    energy=int(self.dut.frame_energy.value),
                    active=bool(self.dut.speech_active.value),
                    start=bool(self.dut.speech_start.value),
                    end=bool(self.dut.speech_end.value),
                    idx=int(self.dut.idx.value),
                    onset_cnt=int(self.dut.onset_cnt.value),
                    quiet_cnt=int(self.dut.quiet_cnt.value))

    async def push_frame(self, sample, valid=True):
        """Push exactly FRAME_LEN samples; returns the observation of the last cycle."""
        obs = None
        for _ in range(FRAME_LEN):
            obs = await self.push(sample, valid)
        return obs


def check_consistency(obs, ctx=""):
    """Output-consistency assertions applied after every observed cycle."""
    assert not (obs["start"] and obs["end"]), f"{ctx}: speech_start and speech_end both high"
    assert obs["idx"] <= FRAME_LEN - 1, f"{ctx}: idx={obs['idx']} outside 0..{FRAME_LEN-1}"
    assert obs["onset_cnt"] <= max(0, CFG["onset_frames"] - 1), f"{ctx}: onset_cnt={obs['onset_cnt']} exceeds limit"
    assert obs["quiet_cnt"] <= max(0, CFG["offset_frames"] - 1), f"{ctx}: quiet_cnt={obs['quiet_cnt']} exceeds limit"
