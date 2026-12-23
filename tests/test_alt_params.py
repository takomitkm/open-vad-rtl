"""Configurability check: a second parameter set (FRAME_LEN=64, one-frame onset, two-frame offset)."""
import cocotb
from vad_utils import CFG, FRAME_LEN, Driver, make_model


@cocotb.test()
async def alt_parameters_behave(dut):
    assert FRAME_LEN == 64 and CFG["onset_frames"] == 1 and CFG["offset_frames"] == 2, \
        "this module expects the alternate build (FRAME_LEN=64, ONSET_FRAMES=1, OFFSET_FRAMES=2)"
    d = Driver(dut); await d.start()
    obs = await d.push_frame(1000)
    assert obs["frame_valid"] and obs["energy"] == 1000 ** 2, "frame length 64 energy wrong"
    assert obs["start"] and obs["active"], "single-frame onset did not trigger"
    obs = await d.push_frame(0)
    assert obs["active"] and not obs["end"], "ended after one quiet frame"
    obs = await d.push_frame(0)
    assert obs["end"] and not obs["active"], "did not end after two quiet frames"
    m = make_model()
    assert m.run([1000] * 64 + [0] * 128)[0].speech_start, "model disagrees on the alternate profile"
