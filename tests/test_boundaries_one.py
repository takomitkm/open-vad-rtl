"""Targeted review regression: ONSET_FRAMES=1 / OFFSET_FRAMES=1 (FRAME_LEN=8)."""
import cocotb
from vad_utils import CFG, FRAME_LEN, Driver, check_consistency, make_model


@cocotb.test()
async def one_frame_confirmation(dut):
    assert FRAME_LEN == 8 and CFG["onset_frames"] == 1 and CFG["offset_frames"] == 1, "wrong build"
    d = Driver(dut); await d.start()
    obs = await d.push_frame(1000)
    assert obs["frame_valid"] and obs["energy"] == 1000 ** 2
    assert obs["start"] and obs["active"], "ONSET_FRAMES=1 must start on the first active frame"
    assert obs["onset_cnt"] == 0, "onset counter must stay 0 when ONSET_FRAMES=1"
    obs = await d.push_frame(0)
    assert obs["end"] and not obs["active"], "OFFSET_FRAMES=1 must end on the first quiet frame"
    assert obs["quiet_cnt"] == 0, "quiet counter must stay 0 when OFFSET_FRAMES=1"
    for _ in range(3):
        obs = await d.push_frame(800)                  # 640000: inside the hysteresis band
        assert not obs["start"] and not obs["active"] and obs["onset_cnt"] == 0


@cocotb.test()
async def one_frame_reset_in_both_states(dut):
    d = Driver(dut); await d.start()
    for _ in range(2):
        await d.push_frame(0)
        await d.assert_reset()
        obs = d.observe()
        assert not obs["active"] and not obs["start"] and not obs["end"]
        assert obs["idx"] == 0 and obs["onset_cnt"] == 0 and obs["quiet_cnt"] == 0
        await d.push_frame(1000)
        assert d.observe()["active"], "did not enter speech"
        await d.assert_reset()
        obs = d.observe()
        assert not obs["active"] and not obs["start"] and not obs["end"], "reset while active failed"


@cocotb.test()
async def one_frame_matches_model_with_gaps(dut):
    d = Driver(dut); await d.start()
    seq = [(1000, True)] * 3 + [(0, False)] * 5 + [(0, True)] * 3 + [(1200, True)] * 2 + [(0, True)] * 4
    m = make_model()
    expected = m.run([s for s, _ in seq], [v for _, v in seq])
    got = []
    for i, (s, v) in enumerate(seq):
        obs = await d.push(s, valid=v)
        check_consistency(obs, f"cycle {i}")
        if obs["frame_valid"]:
            got.append(obs)
    assert len(got) == len(expected), f"{len(got)} frames vs model {len(expected)}"
    for k, (g, e) in enumerate(zip(got, expected)):
        assert g["energy"] == e.energy, f"frame {k} energy mismatch"
        assert g["start"] == e.speech_start and g["end"] == e.speech_end
        assert g["active"] == e.speech_active
