#!/usr/bin/env python3
"""Unit tests for analysis/datasets/audio_io.py (Phase 10B.4R §2.2).

Every PCM_16 acceptance test compares sample-by-sample against
`sf.read(path, dtype="int16")[0]` — not RMS / correlation.
Rejection tests assert AudioFormatError for unsupported subtype / rate / channels / corrupt files.

Run: tools/venv/bin/python analysis/datasets/test_audio_io.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_io import AudioFormatError, load_mono16k  # noqa: E402

FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global FAIL
    if not cond:
        FAIL += 1
    print(f"{'OK  ' if cond else 'FAIL'} {name} {detail}")


def ref_int16(path):
    return sf.read(str(path), dtype="int16")[0]


def expect_error(fn, exc_types, name):
    try:
        fn()
        check(name, False, "no error raised")
    except exc_types as e:
        check(name, True, f"raised {type(e).__name__}")
    except Exception as e:  # wrong exception type
        check(name, False, f"wrong exception {type(e).__name__}: {e}")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="vad_audio_io_"))
    sr = 16000

    # 1/2/3/4: PCM_16 exact samples (extremes, zero, small, random)
    cases = {
        "extremes": np.array([-32768, -32767, -1, 0, 1, 32766, 32767, -32768, 32767] * 4, dtype=np.int16),
        "zero": np.zeros(256, dtype=np.int16),
        "small": np.array([-3, -2, -1, 0, 1, 2, 3, -5, 5] * 8, dtype=np.int16),
        "random": np.random.default_rng(1234).integers(-32768, 32768, 16000, dtype=np.int16),
    }
    for name, arr in cases.items():
        p = tmp / f"pcm16_{name}.wav"
        sf.write(str(p), arr, sr, subtype="PCM_16")
        got = load_mono16k(p)
        exp = ref_int16(p)
        check(f"1-4 pcm16 {name} exact vs sf.read(int16)", np.array_equal(got, exp),
              f"n={len(got)}")
        check(f"1-4 pcm16 {name} exact vs written input", np.array_equal(got, arr),
              f"first={got[:6].tolist()}")

    # FLAC PCM_16 (LibriSpeech container)
    p = tmp / "pcm16_flac.flac"
    arr = cases["random"][:4000]
    sf.write(str(p), arr, sr, subtype="PCM_16", format="FLAC")
    got = load_mono16k(p)
    check("1-4 pcm16 FLAC exact vs sf.read(int16)", np.array_equal(got, ref_int16(p)) and np.array_equal(got, arr))

    # DATA-1 regression: value 12712 must stay 12712 (old buggy wrap would be -22528)
    p = tmp / "data1_regression.wav"
    sf.write(str(p), np.array([12712, -12712, 78, -78] * 16, dtype=np.int16), sr, subtype="PCM_16")
    got = load_mono16k(p)
    check("regression: no <<8 wrap (12712 stays 12712)",
          int(got[0]) == 12712 and int(got[1]) == -12712 and int(got[0]) != -22528,
          f"got {got[:4].tolist()}")

    # 8: NPY round-trip bit-exact
    arr = cases["random"]
    np.save(tmp / "rt.npy", load_mono16k(tmp / "pcm16_random.wav"))
    back = np.load(tmp / "rt.npy")
    check("8 npy round-trip bit-exact", back.dtype == np.int16 and np.array_equal(back, arr))

    # load_source (single-read + provenance sha) must equal load_mono16k and the file hash
    import hashlib as _hl
    from audio_io import load_source
    p_src = tmp / "pcm16_random.wav"
    xs, meta = load_source(p_src)
    check("load_source == load_mono16k", np.array_equal(xs, load_mono16k(p_src)))
    check("load_source sha256 == file bytes hash",
          meta["source_sha256"] == _hl.sha256(p_src.read_bytes()).hexdigest())
    check("load_source meta subtype/rate/channels",
          meta["source_subtype"] == "PCM_16" and meta["sample_rate"] == 16000 and meta["channels"] == 1)

    # 9: long / short
    for name, n in (("short16", 16), ("long1s", 16000), ("long30s", 480000)):
        arr = np.random.default_rng(n).integers(-32768, 32768, n, dtype=np.int16)
        p = tmp / f"{name}.wav"
        sf.write(str(p), arr, sr, subtype="PCM_16")
        got = load_mono16k(p)
        check(f"9 length {name}", len(got) == n and np.array_equal(got, arr))

    # 5: stereo PCM_16 is rejected (no silent downmix)
    p = tmp / "stereo.wav"
    sf.write(str(p), np.stack([cases["zero"][:100], cases["zero"][:100]], axis=1), sr, subtype="PCM_16")
    expect_error(lambda: load_mono16k(p), AudioFormatError, "5 stereo PCM_16 rejected")

    # 6: other sample rates rejected
    for rate in (8000, 48000):
        p = tmp / f"sr{rate}.wav"
        sf.write(str(p), np.zeros(100, dtype=np.int16), rate, subtype="PCM_16")
        expect_error(lambda p=p: load_mono16k(p), AudioFormatError, f"6 sample rate {rate} rejected")

    # 7: other subtypes rejected (not silently treated as PCM_16)
    sub_cases = {
        "PCM_24": np.zeros(100, dtype=np.int32),
        "PCM_32": np.zeros(100, dtype=np.int32),
        "FLOAT": np.zeros(100, dtype=np.float32),
    }
    for sub, data in sub_cases.items():
        p = tmp / f"sub_{sub}.wav"
        sf.write(str(p), data, sr, subtype=sub)
        expect_error(lambda p=p: load_mono16k(p), AudioFormatError, f"7 subtype {sub} rejected")

    # 10: empty valid file, corrupt file, unsupported container, missing path
    p = tmp / "empty.wav"
    try:
        sf.write(str(p), np.zeros(0, dtype=np.int16), sr, subtype="PCM_16")
        got = load_mono16k(p)
        check("10 empty valid wav -> empty int16", got.dtype == np.int16 and len(got) == 0)
    except Exception as e:
        check("10 empty valid wav -> empty int16", False, f"sf.write/loader raised {type(e).__name__}: {e}")

    p = tmp / "corrupt.wav"
    p.write_bytes(b"RIFX this is not a valid wav file \x00\x01\x02")
    expect_error(lambda: load_mono16k(p), AudioFormatError, "10 corrupt file rejected")

    p = tmp / "unsupported.txt"
    p.write_text("hello", encoding="utf-8")
    expect_error(lambda: load_mono16k(p), AudioFormatError, "10 unsupported container rejected")

    expect_error(lambda: load_mono16k(tmp / "missing.wav"), (FileNotFoundError,), "10 missing path raises")

    print(f"\ntest_audio_io failing= {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
