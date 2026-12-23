#!/usr/bin/env python3
"""Phase 5 corpus preparation.

Builds the evaluation corpus from LibriSpeech dev-clean (speech) and MUSAN
(noise/music, non-speech), mapping ground truth onto the 16 ms / 256-sample frame grid
and writing a reproducible manifest with SHA-256 of every prepared PCM file.

Audio stays outside the repository (staging area); only this script, the manifest, and
result files are committed. Run inside WSL2 with the project venv:

    ~/workspace/open-vad-rtl/tools/venv/bin/python analysis/datasets/prepare_corpus.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

REPO = Path(__file__).resolve().parents[2]
STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets"
LIBRI = STAGING / "librispeech" / "LibriSpeech" / "dev-clean"
OUT = STAGING / "prepared"
FRAME = 256                     # samples per frame at 16 kHz = 16 ms
SILENCE_RMS = 20                # documented digital-silence floor (LSB)
SPEAKER_SALT = "open-vad-rtl-phase5"


def stable_hash(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest(), 16)


def split_of(key: str, total: int = 2) -> int:
    return stable_hash(SPEAKER_SALT + key) % total


def load_mono16k(path: Path) -> np.ndarray:
    audio, sr = sf.read(path, dtype="int32")
    assert sr == 16000 and audio.ndim == 1, f"{path}: expected 16 kHz mono, got {sr}ch{audio.ndim}"
    # FLAC PCM_16 -> int32 values are the 16-bit samples (soundfile reads as int32 *256? no:
    # soundfile returns int32 with the 16-bit values left-aligned). Normalize to int16 range.
    a = audio.astype(np.float64)
    scale = np.max(np.abs(a))
    if scale > 32768:
        a = a / 256.0
    return a.astype(np.int16)


def rms_frames(x: np.ndarray) -> np.ndarray:
    n = len(x) // FRAME
    if n == 0:
        return np.zeros(0)
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.float64)
    return np.sqrt((fr ** 2).mean(axis=1))


def ground_truth_speech(x: np.ndarray) -> np.ndarray:
    """Frame-level speech mask: RMS above the silence floor => speech."""
    return (rms_frames(x) > SILENCE_RMS).astype(np.uint8)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def mix_at_snr(speech: np.ndarray, noise: np.ndarray, snr_db: float, seed: int) -> tuple[np.ndarray, dict]:
    """Additive mix with deterministic per-recording noise crop. Returns (pcm16, meta)."""
    rng = np.random.default_rng(seed)
    if len(noise) < len(speech):
        reps = int(np.ceil(len(speech) / len(noise)))
        noise = np.tile(noise, reps)
    start = rng.integers(0, len(noise) - len(speech) + 1)
    seg = noise[start : start + len(speech)].astype(np.float64)
    sp = speech.astype(np.float64)
    p_sig = np.mean(sp ** 2) + 1e-12
    p_noise = np.mean(seg ** 2) + 1e-12
    gain = np.sqrt(p_sig / p_noise / (10 ** (snr_db / 10)))
    mixed = sp + gain * seg
    clipped = int(np.sum(np.abs(mixed) > 32767))
    mixed = np.clip(mixed, -32768, 32767).astype(np.int16)
    meta = {"snr_db": snr_db, "noise_start": int(start), "gain": float(gain), "clipped_samples": clipped}
    return mixed, meta


def main() -> int:
    limit_speakers = int(os.environ.get("CORPUS_LIMIT_SPEAKERS", "20"))
    limit_files_per_speaker = int(os.environ.get("CORPUS_LIMIT_FILES", "4"))
    OUT.mkdir(parents=True, exist_ok=True)

    utt_dirs = sorted(p for p in LIBRI.iterdir() if p.is_dir())
    speakers = sorted({p.name for p in utt_dirs})
    if limit_speakers:
        speakers = speakers[:limit_speakers]
    manifest = []
    noise_files = []

    for spk in speakers:
        chs = sorted((LIBRI / spk).iterdir())
        used = 0
        for ch in chs:
            if used >= limit_files_per_speaker:
                break
            trans = list(ch.glob("*.trans.txt"))
            if not trans:
                continue
            for flac in sorted(ch.glob("*.flac")):
                if used >= limit_files_per_speaker:
                    break
                x = load_mono16k(flac)
                if len(x) < FRAME * 10:
                    continue
                gt = ground_truth_speech(x)
                if gt.mean() < 0.5:
                    continue        # mostly silence, not useful as a speech-positive
                key = f"{flac.stem}"
                split = "dev" if split_of(spk) == 0 else "test"
                out_name = f"libri_{key}.npy"
                np.save(OUT / out_name, x)
                (OUT / f"{out_name}.gt.npy").write_bytes(gt.tobytes())
                manifest.append({
                    "id": key, "source": "librispeech-dev-clean", "split": split,
                    "speaker": spk, "condition": "clean", "file": out_name,
                    "samples": len(x), "seconds": round(len(x) / 16000, 3),
                    "speech_fraction": round(float(gt.mean()), 4),
                    "sha256": sha256_file(OUT / out_name),
                })
                used += 1

    print(f"librispeech utterances: {len(manifest)}")

    musan_root = STAGING / "musan"
    if (STAGING / "musan.tar.gz").exists() and not musan_root.exists():
        print("musan.tar.gz present but not extracted; extract it and rerun for noise conditions")
    if musan_root.exists():
        # Prefer the separately-extracted noise subset (Phase 10B) when present.
        noise_src = STAGING / "musan-noise-extract" / "musan" / "noise"
        for category, cond_prefix in (("noise", "noise"), ("music", "music")):
            base = noise_src if (category == "noise" and noise_src.exists()) else (musan_root / category)
            files = sorted(p for p in base.rglob("*.wav"))
            half = len(files) // 2
            for idx, f in enumerate(files):
                if idx >= 200:          # cap negatives at 200 files for the small baseline
                    break
                x = load_mono16k(f)
                if len(x) < FRAME * 10:
                    continue
                split = "dev" if split_of(f"{category}:{f.stem}") == 0 else "test"
                gt = np.zeros(len(x) // FRAME, dtype=np.uint8)
                key = f"{category}_{f.stem}"
                out_name = f"musan_{key}.npy"
                np.save(OUT / out_name, x[: FRAME * (len(x) // FRAME)])
                (OUT / f"{out_name}.gt.npy").write_bytes(gt.tobytes())
                manifest.append({
                    "id": key, "source": "musan", "split": split, "speaker": None,
                    "condition": f"{cond_prefix}-only", "file": out_name,
                    "samples": FRAME * (len(x) // FRAME),
                    "seconds": round(FRAME * (len(x) // FRAME) / 16000, 3),
                    "speech_fraction": 0.0, "sha256": sha256_file(OUT / out_name),
                })
                noise_files.append(out_name)
        print(f"musan negatives: {sum(1 for m in manifest if m['source']=='musan')}")

    # Mixed speech+noise/music conditions at documented SNRs (deterministic per-recording seed)
    if musan_root.exists():
        dev_noises = [m for m in manifest if m["source"] == "musan" and m["split"] == "dev"]
        test_noises = [m for m in manifest if m["source"] == "musan" and m["split"] == "test"]
        SNRS = (20.0, 10.0, 5.0, 0.0)
        mixed_count = 0
        for e in list(manifest):
            if e["source"] != "librispeech-dev-clean":
                continue
            pool = dev_noises if e["split"] == "dev" else test_noises
            if not pool:
                continue
            x = np.load(OUT / e["file"])
            for category in ("noise", "music"):
                cpool = [m for m in pool if m["id"].startswith(category) and m["condition"].startswith(category)]
                if not cpool:
                    continue
                for snr in SNRS:
                    seed = stable_hash(e["id"] + f"_{category}_{snr}")
                    rng = np.random.default_rng(seed)
                    pick = cpool[int(rng.integers(0, len(cpool)))]
                    nz = np.load(OUT / pick["file"])
                    mixed, meta = mix_at_snr(x, nz, snr, seed=seed)
                    key = f"{e['id']}_x{category}_{int(snr)}db"
                    out_name = f"mixed_{key}.npy"
                    gt = ground_truth_speech(x)     # speech ground truth unaffected by added noise
                    np.save(OUT / out_name, mixed)
                    (OUT / f"{out_name}.gt.npy").write_bytes(gt.tobytes())
                    manifest.append({
                        "id": key, "source": "librispeech-dev-clean+musan", "split": e["split"],
                        "speaker": e["speaker"], "condition": f"{category}{int(snr)}",
                        "file": out_name, "samples": len(mixed),
                        "seconds": round(len(mixed) / 16000, 3),
                        "speech_fraction": round(float(gt.mean()), 4),
                        "sha256": sha256_file(OUT / out_name),
                        "mix": meta, "noise_source": pick["id"],
                    })
                    mixed_count += 1
        print(f"mixed conditions: {mixed_count}")


    with open(OUT / "manifest.jsonl", "w", encoding="utf-8") as fh:
        for m in manifest:
            fh.write(json.dumps(m, sort_keys=True) + "\n")
    with open(OUT / "manifest.sha256", "w", encoding="utf-8") as fh:
        fh.write(hashlib.sha256((OUT / "manifest.jsonl").read_bytes()).hexdigest() + "  manifest.jsonl\n")

    dev = sum(1 for m in manifest if m["split"] == "dev")
    test = sum(1 for m in manifest if m["split"] == "test")
    print(f"manifest entries: {len(manifest)} (dev={dev} test={test})")
    print(f"staging: {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
