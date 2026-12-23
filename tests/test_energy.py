"""Fixed-point energy tests: silence, constants, boundaries, alternation, threshold equality, accumulator max."""
import cocotb
from vad_utils import CFG, FRAME_LEN, Driver, make_model

M = make_model()
SQ_MAX = (1 << 15) ** 2          # 2^30
ACC_MAX = FRAME_LEN * SQ_MAX     # 2^38
ENERGY_MAX = ACC_MAX >> M.shift


async def energy_of(d, sample):
    obs = await d.push_frame(sample)
    assert obs["frame_valid"], f"no frame_valid for sample {sample}"
    return obs["energy"]


@cocotb.test()
async def digital_silence(dut):
    d = Driver(dut); await d.start()
    assert await energy_of(d, 0) == 0


@cocotb.test()
async def constant_positive(dut):
    d = Driver(dut); await d.start()
    assert await energy_of(d, 1000) == 1000 ** 2


@cocotb.test()
async def constant_negative(dut):
    d = Driver(dut); await d.start()
    assert await energy_of(d, -1000) == 1000 ** 2


@cocotb.test()
async def signed_boundaries(dut):
    d = Driver(dut); await d.start()
    assert await energy_of(d, 32767) == 32767 ** 2
    assert await energy_of(d, -32767) == 32767 ** 2


@cocotb.test()
async def maximum_positive_and_minimum_sample(dut):
    d = Driver(dut); await d.start()
    assert await energy_of(d, 32767) == 1073676289, "max positive sample energy wrong"
    assert await energy_of(d, -32768) == 1073741824, "minimum sample energy wrong (accumulator maximum)"


@cocotb.test()
async def alternating_polarity(dut):
    d = Driver(dut); await d.start()
    obs = None
    for i in range(FRAME_LEN):
        obs = await d.push(1000 if i % 2 == 0 else -1000)
    assert obs["frame_valid"] and obs["energy"] == 1000 ** 2, f"alternating energy {obs['energy']}"


@cocotb.test()
async def threshold_equality_is_inclusive_on_onset(dut):
    """E == onset_thresh must count as active (>= comparison)."""
    d = Driver(dut); await d.start()
    onset = CFG["onset_thresh"]
    assert onset == 1000 ** 2, "this test needs an onset threshold that is a perfect square"
    for _ in range(CFG["onset_frames"] - 1):
        obs = await d.push_frame(1000)
        assert obs["active"] is False
    obs = await d.push_frame(1000)                    # energy == onset exactly
    assert obs["start"] and obs["active"], "onset comparison is not inclusive"


@cocotb.test()
async def threshold_just_below_onset_is_quiet(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"] + 2):
        obs = await d.push_frame(999)                 # 999^2 = 998001 < 1000000
        assert not obs["active"] and not obs["start"]


@cocotb.test()
async def offset_equality_is_exclusive(dut):
    """E == offset_thresh must NOT count as quiet (< comparison)."""
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"]):
        await d.push_frame(1000)                      # become active
    assert d.observe()["active"]
    offset = CFG["offset_thresh"]
    assert offset == 500 ** 2, "this test needs an offset threshold that is a perfect square"
    for i in range(CFG["offset_frames"] + 1):
        obs = await d.push_frame(500)                 # energy == offset exactly
        assert not obs["end"] and obs["active"], f"quiet frame {i} accepted at offset equality"
    obs = await d.push_frame(499)                     # 499^2 = 249001 < 250000
    assert not obs["end"] and obs["active"], "single quiet frame must not end speech"


@cocotb.test()
async def accumulator_maximum_no_overflow(dut):
    """All samples at -32768: sum of squares = FRAME_LEN * 2^30 = 2^38 exactly."""
    d = Driver(dut); await d.start()
    obs = await d.push_frame(-32768)
    assert obs["frame_valid"]
    assert obs["energy"] == ENERGY_MAX, f"energy {obs['energy']} != accumulator maximum mean {ENERGY_MAX}"


@cocotb.test()
async def energy_matches_model_on_fixed_pattern(dut):
    d = Driver(dut); await d.start()
    pattern = [((i * 37) % 4001) - 2000 for i in range(FRAME_LEN)]
    for s in pattern:
        await d.push(s)
    obs = d.observe()
    assert obs["frame_valid"]
    assert obs["energy"] == M.mean_square(pattern), f"RTL {obs['energy']} != model {M.mean_square(pattern)}"
