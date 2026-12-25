"""Phase 10B.4R — canonical audio ingestion (DATA-1 fix).

Background: the previous `load_mono16k` used `sf.read(..., dtype="int32")` (libsndfile
left-aligns PCM_16 as `sample16 << 16`) and divided by 256 when max > 32768, then cast to
int16. That produced `int16((sample*256) mod 65536)` — only the low 8 bits of every sample
survived (DATA-1, see docs/phase-10b.4-blocker-audio-corruption.md).

This module is the ONLY loader allowed for corpus builds. Contract:

  - accepts ONLY PCM_16 (libsndfile subtype), 16 kHz, mono (validated via soundfile.info
    BEFORE reading; no heuristic scaling, no remixing, no resampling, no clipping)
  - returns np.int16 samples EXACTLY equal to `sf.read(path, dtype="int16")[0]`
    (verified sample-by-sample in analysis/datasets/test_audio_io.py)
  - any deviation (subtype / rate / channels / corrupt / unreadable) raises AudioFormatError
    (FileNotFoundError propagates for missing paths)
  - an empty (0-frame) valid PCM_16 file returns an empty int16 array; corpus builders skip it

Version: pcm16-direct-v1
"""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
import soundfile as sf

LOADER_VERSION = "pcm16-direct-v1"
SUPPORTED_SUBTYPE = "PCM_16"
SUPPORTED_RATE = 16000
SUPPORTED_CHANNELS = 1


class AudioFormatError(ValueError):
    """Audio file is not a supported (PCM_16 / 16 kHz / mono) input."""


def load_mono16k(path) -> np.ndarray:
    """Decode an audio file to int16 at 16 kHz mono; sample-exact, no implicit scaling."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(str(p))
    try:
        info = sf.info(str(p))
    except Exception as exc:  # corrupt / unsupported container -> uniform error type
        raise AudioFormatError(f"cannot inspect audio {p.name}: {exc}") from exc
    if info.subtype != SUPPORTED_SUBTYPE:
        raise AudioFormatError(
            f"{p.name}: unsupported subtype {info.subtype!r} (only {SUPPORTED_SUBTYPE})")
    if info.samplerate != SUPPORTED_RATE:
        raise AudioFormatError(
            f"{p.name}: unsupported sample rate {info.samplerate} (only {SUPPORTED_RATE})")
    if info.channels != SUPPORTED_CHANNELS:
        raise AudioFormatError(
            f"{p.name}: unsupported channels {info.channels} (only mono)")
    try:
        data, sr = sf.read(str(p), dtype="int16")
    except Exception as exc:
        raise AudioFormatError(f"cannot decode audio {p.name}: {exc}") from exc
    if sr != SUPPORTED_RATE or data.dtype != np.int16 or data.ndim != 1:
        raise AudioFormatError(f"{p.name}: decoded shape/dtype unexpected ({data.dtype}, {sr}, ndim={data.ndim})")
    return np.ascontiguousarray(data)


def load_source(path):
    """Single-read variant for corpus builders: returns (int16 array, provenance meta).

    The file bytes are read exactly once; the SHA-256 is computed over the same bytes that
    libsndfile decodes (BytesIO), so the recorded source hash describes the decoded input.
    Validation rules and output are identical to load_mono16k (exact sf.read(dtype='int16')).
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(str(p))
    data = p.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    try:
        info = sf.info(io.BytesIO(data))
    except Exception as exc:
        raise AudioFormatError(f"cannot inspect audio {p.name}: {exc}") from exc
    if info.subtype != SUPPORTED_SUBTYPE:
        raise AudioFormatError(f"{p.name}: unsupported subtype {info.subtype!r}")
    if info.samplerate != SUPPORTED_RATE:
        raise AudioFormatError(f"{p.name}: unsupported sample rate {info.samplerate}")
    if info.channels != SUPPORTED_CHANNELS:
        raise AudioFormatError(f"{p.name}: unsupported channels {info.channels}")
    try:
        arr, sr = sf.read(io.BytesIO(data), dtype="int16")
    except Exception as exc:
        raise AudioFormatError(f"cannot decode audio {p.name}: {exc}") from exc
    if sr != SUPPORTED_RATE or arr.dtype != np.int16 or arr.ndim != 1:
        raise AudioFormatError(f"{p.name}: decoded shape/dtype unexpected")
    meta = {"source_sha256": sha, "source_subtype": info.subtype,
            "sample_rate": info.samplerate, "channels": info.channels}
    return np.ascontiguousarray(arr), meta


def loader_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("usage: audio_io.py <file>")
        raise SystemExit(2)
    x = load_mono16k(sys.argv[1])
    print(f"ok: {len(x)} samples int16, rms={float(np.sqrt(np.mean(x.astype(np.float64)**2))):.1f}")
