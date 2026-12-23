"""Frame-boundary tests: frame length, invalid samples, gaps, cadence, reset mid-frame, pulse width."""
import cocotb
from cocotb.triggers import RisingEdge, Timer
from vad_utils import CFG, FRAME_LEN, Driver, check_consistency, make_model


@cocotb.test()
async def exact_frame_length(dut):
    d = Driver(dut); await d.start()
    frames = 0
    for i in range(FRAME_LEN):
        obs = await d.push(0)
        check_consistency(obs, f"sample {i}")
        if obs["frame_valid"]:
            frames += 1
            assert i == FRAME_LEN - 1, f"frame_valid too early at sample {i}"
    assert frames == 1, f"expected 1 frame_valid in {FRAME_LEN} samples, got {frames}"


@cocotb.test()
async def invalid_samples_do_not_advance(dut):
    d = Driver(dut); await d.start()
    for _ in range(FRAME_LEN - 1):
        await d.push(0)
    for _ in range(10):
        obs = await d.push(0, valid=False)
        assert not obs["frame_valid"], "frame completed without the last valid sample"
    obs = await d.push(0)
    assert obs["frame_valid"], "frame did not complete on the last valid sample"


@cocotb.test()
async def gap_preserves_partial_frame(dut):
    d = Driver(dut); await d.start()
    m = make_model()
    half = FRAME_LEN // 2
    for _ in range(half):
        await d.push(1000)
    for _ in range(50):
        await d.push(0, valid=False)                 # gap: frame state must be preserved
    for _ in range(half - 1):
        await d.push(1000)
    obs = await d.push(1000)
    assert obs["frame_valid"], "frame lost its pre-gap samples"
    assert obs["energy"] == m.mean_square([1000] * FRAME_LEN), \
        f"energy {obs['energy']} != {m.mean_square([1000]*FRAME_LEN)}"


@cocotb.test()
async def frame_cadence_is_periodic(dut):
    d = Driver(dut); await d.start()
    pulses = []
    n = 3 * FRAME_LEN
    for i in range(n):
        obs = await d.push(0)
        if obs["frame_valid"]:
            pulses.append(i)
    assert pulses == [FRAME_LEN - 1, 2 * FRAME_LEN - 1, 3 * FRAME_LEN - 1], f"cadence wrong: {pulses}"


@cocotb.test()
async def frame_valid_is_one_cycle(dut):
    d = Driver(dut); await d.start()
    for _ in range(FRAME_LEN - 1):
        await d.push(0)
    obs = await d.push(0)
    assert obs["frame_valid"], "expected the pulse on the last sample"
    for _ in range(3):
        obs = await d.push(0, valid=False)
        assert not obs["frame_valid"], "frame_valid lasted more than one cycle"


@cocotb.test()
async def reset_discards_incomplete_frame(dut):
    d = Driver(dut); await d.start()
    for _ in range(FRAME_LEN // 2):
        await d.push(1000)                            # half a frame, then reset
    await d.assert_reset()
    m = make_model()                                  # fresh model = post-reset state
    for i in range(FRAME_LEN):
        obs = await d.push(0)
        if obs["frame_valid"]:
            assert i == FRAME_LEN - 1, "frame counted pre-reset samples"
            assert obs["energy"] == m.mean_square([0] * FRAME_LEN)
    assert not obs["active"], "reset did not clear the idle state"
