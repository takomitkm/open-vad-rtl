"""Targeted review regression: large confirmation counts (ONSET_FRAMES=17, OFFSET_FRAMES=9, FRAME_LEN=16)."""
import cocotb
from vad_utils import CFG, FRAME_LEN, Driver, check_consistency, make_model


@cocotb.test()
async def wide_confirmation_and_counter_terminal_value(dut):
    assert FRAME_LEN == 16 and CFG["onset_frames"] == 17 and CFG["offset_frames"] == 9, "wrong build"
    d = Driver(dut); await d.start()
    for i in range(16):
        obs = await d.push_frame(1000)
        check_consistency(obs, f"onset frame {i + 1}")
        assert not obs["start"], f"started after only {i + 1} of 17 frames"
        assert obs["onset_cnt"] == i + 1, f"onset_cnt {obs['onset_cnt']} != {i + 1}"
    obs = await d.push_frame(1000)                       # 17th consecutive active frame
    assert obs["start"] and obs["active"] and obs["onset_cnt"] == 0, "no start on the 17th frame"
    for i in range(8):
        obs = await d.push_frame(0)
        assert not obs["end"] and obs["quiet_cnt"] == i + 1, f"quiet_cnt {obs['quiet_cnt']} != {i + 1}"
    obs = await d.push_frame(0)                          # 9th consecutive quiet frame
    assert obs["end"] and not obs["active"], "no end on the 9th quiet frame"


@cocotb.test()
async def wide_reset_while_active(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"]):
        await d.push_frame(1000)
    assert d.observe()["active"]
    await d.assert_reset()
    obs = d.observe()
    assert not obs["active"] and obs["onset_cnt"] == 0 and obs["quiet_cnt"] == 0 and obs["idx"] == 0


@cocotb.test()
async def wide_matches_model(dut):
    d = Driver(dut); await d.start()
    seq = [1000] * (FRAME_LEN * 17) + [0] * (FRAME_LEN * 9)
    m = make_model()
    expected = m.run(seq)
    got = []
    for s in seq:
        obs = await d.push(s)
        if obs["frame_valid"]:
            got.append(obs)
    assert len(got) == len(expected) == 26, f"{len(got)} frames vs model {len(expected)}"
    for k, (g, e) in enumerate(zip(got, expected)):
        assert g["energy"] == e.energy, f"frame {k} energy mismatch"
        assert g["start"] == e.speech_start and g["end"] == e.speech_end
        assert g["active"] == e.speech_active
