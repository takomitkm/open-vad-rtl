# Phase 10B.4R — Loader Validation Report

Loader under test: `analysis/datasets/audio_io.py` (LOADER_VERSION `pcm16-direct-v1`), SHA-256
recorded in `analysis/datasets/audio_io.py` file hash (`sha256sum` at commit time; also embedded
in every rebuilt dataset_version.json as `loader.sha256`).
Test program: `analysis/datasets/test_audio_io.py` — run 2026-12-25, result
**`test_audio_io failing= 0`** (27 checks passed).

## 1. What the loader does

```
info = sf.info(path)              # must be subtype PCM_16, samplerate 16000, channels 1
data, sr = sf.read(path, dtype="int16")
```
No heuristic scaling based on max sample value, no `int32` intermediate, no resampling, no
channel conversion, no clipping. Anything else raises `AudioFormatError` (missing path raises
FileNotFoundError). `load_source(path)` is a single-read variant: reads the file bytes once,
SHA-256 over the same bytes, validates and decodes through `BytesIO`, returns
`(int16 array, provenance meta)`; equality with `load_mono16k` is tested.

## 2. Why this is correct (bit-level fact)

For a PCM_16 file, `sf.read(dtype="int32")` returns the 16-bit sample left-aligned
(`i32 = sample16 << 16`). Verified on a dev-clean flac:
`np.array_equal(i32.astype(int64) >> 16, i16)` = True; `i32 / 65536 -> int16` == `sf.read(
dtype="int16")` = True. The old loader used `/ 256`, producing `int16((sample*256) mod 65536)`.
The new loader bypasses all of this and reads `dtype="int16"` directly, which libsndfile returns
as the exact PCM_16 sample values (same convention the RTL/model expect).

## 3. Test matrix and results (all PASS)

Acceptance criterion for every PCM_16 test: `decoded == sf.read(path, dtype="int16")[0]`
sample-by-sample (np.array_equal) — also `decoded == written input` where the input is known.

| # | Case | Input / setup | Expected | Result |
|---|---|---|---|---|
| 1 | PCM_16 extremes | samples -32768, -32767, -1, 0, 1, 32766, 32767 (WAV PCM_16) | exact equal to sf.read(int16) and to input | PASS (n=36, first=[-32768,-32767,-1,0,1,32766]) |
| 2 | PCM_16 zero | 256 zeros | exact zeros | PASS (n=256) |
| 3 | PCM_16 small ± | -3..3, ±5 | exact | PASS (n=72) |
| 4 | PCM_16 random | 16000 samples, RNG seed 1234 full int16 range | exact | PASS (n=16000, first=[15290,31414,32499,31240,11393,31977]) |
| 4b | PCM_16 FLAC (LibriSpeech container) | 4000 random samples, subtype PCM_16 FLAC | exact | PASS |
| reg | DATA-1 regression | [12712, -12712, 78, -78]; old buggy wrap would give -22528 for 12712 | 12712 stays 12712 | PASS (got [12712,-12712,78,-78]) |
| 8 | NPY round-trip | save loaded array to .npy, load back | dtype int16, array_equal | PASS (bit-exact) |
| 8b | load_source | single-read+sha equals load_mono16k | equal; sha == sha256(file bytes); meta subtype/rate/channels = PCM_16/16000/1 | PASS |
| 9 | Short audio | 16 samples | length 16 exact | PASS |
| 9 | Long audio | 1 s (16000) and 30 s (480000) | exact | PASS |
| 5 | Stereo PCM_16 | 2-channel WAV | AudioFormatError (no silent downmix) | PASS (raised AudioFormatError) |
| 6 | Other sample rates | 8000 Hz, 48000 Hz PCM_16 | AudioFormatError | PASS (both rejected) |
| 7 | Other subtypes | PCM_24, PCM_32, FLOAT | AudioFormatError (no silent PCM_16 assumption) | PASS (all rejected) |
| 10 | Empty valid wav | 0-frame PCM_16 wav | empty int16 array (documented: callers skip by length) | PASS |
| 10 | Corrupt file | garbage bytes named .wav | AudioFormatError | PASS |
| 10 | Unsupported container | text file .txt | AudioFormatError | PASS |
| 10 | Missing path | nonexistent.wav | FileNotFoundError | PASS |

No implicit wraparound / overflow / truncation occurred in any PCM_16 case (extreme values
-32768 and 32767 round-trip exactly). The DATA-1 regression shows the old transform is gone.

## 4. Subtype coverage decision

Raw inventory (see `phase-10b.4r-ingestion-audit.md`): 100% of source files are PCM_16 / 16 kHz /
mono (2703 flac + 660 music + 930 noise). The loader deliberately rejects PCM_24 / PCM_32 / FLOAT /
stereo / non-16 kHz instead of applying unverified conversions — tested above. If a future source
needs another subtype, a documented rule + test must be added first.

## 5. Reproduce

    tools/venv/bin/python analysis/datasets/test_audio_io.py    # expect: test_audio_io failing= 0
