"""State-machine tests: onset/offset confirmation, interruption, hysteresis, repeat segments, reset, pulses."""
import cocotb
from vad_utils import CFG, FRAME_LEN, Driver, check_consistency, make_model

HI, LO, MID = 1000, 0, 800          # 1000^2 = 1e6 (>= onset), 0, 800^2 = 640000 (hysteresis band)


@cocotb.test()
async def onset_requires_confirmation(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"] - 1):
        obs = await d.push_frame(HI)
        assert not obs["start"] and not obs["active"], "started before confirmation"
    obs = await d.push_frame(HI)
    assert obs["start"] and obs["active"], "no start on the confirmation frame"
    assert obs["frame_valid"], "start pulse not aligned with frame_valid"


@cocotb.test()
async def short_signal_is_rejected(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"] - 1):
        await d.push_frame(HI)
    for _ in range(2):
        obs = await d.push_frame(LO)
        assert not obs["start"] and not obs["active"], "short signal triggered onset"


@cocotb.test()
async def continuous_speech_has_single_start(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"]):
        await d.push_frame(HI)
    starts = 0
    for _ in range(5):
        obs = await d.push_frame(HI)
        assert obs["active"], "speech ended during continuous speech"
        if obs["start"]:
            starts += 1
    assert starts == 0, f"repeated start events while active: {starts}"


@cocotb.test()
async def brief_interruption_does_not_end_speech(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"]):
        await d.push_frame(HI)
    for i in range(CFG["offset_frames"] - 1):
        obs = await d.push_frame(LO)
        assert not obs["end"] and obs["active"], f"ended after only {i+1} quiet frames"
        assert obs["quiet_cnt"] == i + 1, f"quiet counter {obs['quiet_cnt']} != {i+1}"
    obs = await d.push_frame(HI)                      # loud frame resets the quiet counter
    assert obs["quiet_cnt"] == 0, "quiet counter not reset by an active frame"
    assert obs["active"] and not obs["end"]


@cocotb.test()
async def offset_requires_confirmation(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"]):
        await d.push_frame(HI)
    for i in range(CFG["offset_frames"] - 1):
        await d.push_frame(LO)
    obs = await d.push_frame(LO)
    assert obs["end"] and not obs["active"], "no end on the offset confirmation frame"
    assert obs["frame_valid"], "end pulse not aligned with frame_valid"


@cocotb.test()
async def hysteresis_region_holds_state(dut):
    """MID frames are >= offset but < onset: they must neither start nor end speech."""
    d = Driver(dut); await d.start()
    for _ in range(3):
        obs = await d.push_frame(MID)
        assert obs["onset_cnt"] == 0 and not obs["start"], "hysteresis frame counted as onset"
    for _ in range(CFG["onset_frames"]):
        await d.push_frame(HI)
    assert d.observe()["active"]
    for _ in range(CFG["offset_frames"] + 3):
        obs = await d.push_frame(MID)
        assert obs["quiet_cnt"] == 0 and not obs["end"], "hysteresis frame counted as quiet"


@cocotb.test()
async def repeated_speech_segments(dut):
    d = Driver(dut); await d.start()
    starts = ends = 0
    for _ in range(2):                                 # two identical speech segments
        for _ in range(CFG["onset_frames"]):
            obs = await d.push_frame(HI)
            if obs["start"]:
                starts += 1
        assert d.observe()["active"]
        for _ in range(CFG["offset_frames"]):
            obs = await d.push_frame(LO)
            if obs["end"]:
                ends += 1
        assert not d.observe()["active"]
    assert starts == 2 and ends == 2, f"starts={starts} ends={ends}"


@cocotb.test()
async def reset_while_active(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"]):
        await d.push_frame(HI)
    assert d.observe()["active"]
    await d.assert_reset()
    obs = d.observe()
    assert not obs["active"], "reset did not clear speech_active"
    assert not obs["start"] and not obs["end"], "reset produced a spurious event"
    assert obs["idx"] == 0 and obs["onset_cnt"] == 0 and obs["quiet_cnt"] == 0, "reset did not clear counters"
    # a fresh model must behave identically from here on
    m = make_model()
    for _ in range(2):
        obs = await d.push_frame(LO)
        assert not obs["active"] and not obs["end"]


@cocotb.test()
async def no_end_event_while_idle(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["offset_frames"] + 3):
        obs = await d.push_frame(LO)
        assert not obs["end"] and not obs["active"], "idle detector produced an end event"


@cocotb.test()
async def events_are_single_cycle_pulses(dut):
    d = Driver(dut); await d.start()
    for _ in range(CFG["onset_frames"]):
        await d.push_frame(HI)
    obs = await d.push_frame(HI, valid=False)
    assert not obs["start"], "start pulse lasted longer than one cycle"
    for _ in range(CFG["offset_frames"]):
        await d.push_frame(LO)
    obs = await d.push_frame(LO, valid=False)
    assert not obs["end"], "end pulse lasted longer than one cycle"


@cocotb.test()
async def counters_stay_within_limits(dut):
    d = Driver(dut); await d.start()
    seq = [HI] * 2 + [MID] * 3 + [LO] * 2 + [HI] * (CFG["onset_frames"] + 2) + [LO] * (CFG["offset_frames"] + 2)
    for i, s in enumerate(seq):
        for _ in range(FRAME_LEN):
            obs = await d.push(s)
            check_consistency(obs, f"frame {i}")
