"""Deterministic randomized RTL-vs-model comparison (synthetic streams, not real speech)."""
import random
import cocotb
from vad_utils import CFG, FRAME_LEN, Driver, check_consistency, make_model

SEEDS = [1, 2, 3]


def build_stream(seed, frames=18):
    """Segments of quiet / speech / hysteresis amplitudes plus random invalid-sample gaps."""
    rng = random.Random(seed)
    samples, valids = [], []
    for _ in range(frames):
        kind = rng.choice(["quiet", "quiet", "speech", "speech", "mid"])
        amp = {"quiet": rng.randint(0, 300), "speech": rng.randint(900, 1200), "mid": rng.randint(600, 850)}[kind]
        for i in range(FRAME_LEN):
            if rng.random() < 0.10:                       # random input gap
                samples.append(0); valids.append(False)
                continue
            s = amp if rng.random() < 0.8 else rng.randint(0, 1200)
            samples.append(s * (1 if rng.random() < 0.5 else -1))
            valids.append(True)
    return samples, valids


@cocotb.test()
async def random_stream_matches_model(dut):
    d = Driver(dut); await d.start()
    for seed in SEEDS:
        samples, valids = build_stream(seed)
        await d.assert_reset()                            # RTL must start each stream from reset
        m = make_model()
        expected = m.run(samples, valids)
        got = []
        prev_active = False
        for i, (s, v) in enumerate(zip(samples, valids)):
            obs = await d.push(s, valid=v)
            check_consistency(obs, f"seed {seed} cycle {i}")
            if obs["active"] != prev_active:
                assert obs["start"] or obs["end"], \
                    f"seed {seed} cycle {i}: speech_active changed without an event"
                prev_active = obs["active"]
            if obs["frame_valid"]:
                got.append(obs)
        assert len(got) == len(expected), f"seed {seed}: {len(got)} frames vs model {len(expected)}"
        for k, (g, e) in enumerate(zip(got, expected)):
            assert g["energy"] == e.energy, f"seed {seed} frame {k}: energy {g['energy']} != {e.energy}"
            assert g["start"] == e.speech_start, f"seed {seed} frame {k}: start mismatch"
            assert g["end"] == e.speech_end, f"seed {seed} frame {k}: end mismatch"
            assert g["active"] == e.speech_active, f"seed {seed} frame {k}: active mismatch"
