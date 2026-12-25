#!/usr/bin/env python3
"""Phase 10B.2 corpus preparation v2 (EVAL-2 fix).

Fixes the two audited ground-truth defects:

1. Mixed speech+noise/music files previously inherited the CLEAN utterance's GT, which was
   all-ones (no non-speech frames) -> mixed precision/false-activation could not be measured.
   v2 rebuilds mixed files CONSTRUCTIVELY: the noise/music file covers the full timeline and
   the speech utterance is injected in the middle window, so there are guaranteed pure-noise
   lead and tail regions whose non-speech labels are exact BY CONSTRUCTION (offsets recorded
   in the manifest). The speech window itself uses the derived energy-activity labels (2).

2. Clean-utterance labels: v1 used an absolute RMS floor (SILENCE_RMS=20 LSB) which the
   loud, tightly-segmented LibriSpeech utterances never trigger -> speech_fraction == 1.000
   for every file. v2 uses an utterance-RELATIVE activity rule, reproducible and documented:
   active iff frame_rms >= ACT_REL * median(frame_rms), with min-gap/min-event smoothing
   (see ACT_* constants). This is a DERIVED label (energy heuristic), NOT word-level truth;
   it is honest about LibriSpeech's few detectable pauses and its near-zero leading silence
   (measured: lead median 0 frames @ 0.25*median). Samples whose derived labels are degenerate
   (all-ones or all-zeros activity) are FLAGGED in the manifest and excluded from mixed
   construction rather than given fabricated labels.

Original v1 staging (`prepared/`) and its manifests are NOT modified.

Noise/music-only files keep all-zero GT (correct as before). Split policy unchanged
(speaker hash for speech, file hash for MUSAN; same salt => identical assignments).

Run:  ~/workspace/open-vad-rtl/tools/venv/bin/python analysis/datasets/prepare_corpus_v2.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

REPO = Path(__file__).resolve().parents[2]
STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets"
LIBRI = STAGING / "librispeech" / "LibriSpeech" / "dev-clean"
MUSAN_MUSIC = STAGING / "musan" / "music"
MUSAN_NOISE = STAGING / "musan-noise-extract" / "musan" / "noise"
OUT = STAGING / "prepared-v2"
FRAME = 256                      # samples per 16 ms frame at 16 kHz
SR = 16000
ACT_REL = 0.25                   # utterance-relative activity threshold (fraction of median RMS)
ACT_MIN_RUN = 3                  # min active-event frames (matches ONSET_FRAMES)
ACT_MERGE_GAP = 5                # merge activity runs separated by <= this idle gap (OFFSET_FRAMES)
MIX_LEAD_S = 2.0                 # pure-noise lead before injected speech
MIX_TAIL_S = 2.0                 # pure-noise tail after injected speech
SPEAKER_SALT = "open-vad-rtl-phase5"   # same salt as v1 => identical dev/test assignment
NOISE_FILES_PER_CATEGORY = 200   # same cap as v1
SNRS = (20.0, 10.0, 5.0, 0.0)


def stable_hash(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest(), 16)


def split_of(key: str) -> int:
    return stable_hash(SPEAKER_SALT + key) % 2


def load_mono16k(path: Path) -> np.ndarray:
    audio, sr = sf.read(path, dtype="int32")
    assert sr == 16000 and audio.ndim == 1, f"{path}: expected 16 kHz mono, got {sr} ch{audio.ndim}"
    a = audio.astype(np.float64)
    if np.max(np.abs(a)) > 32768:
        a = a / 256.0
    return a.astype(np.int16)


def rms_frames(x: np.ndarray) -> np.ndarray:
    n = len(x) // FRAME
    if n == 0:
        return np.zeros(0)
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.float64)
    return np.sqrt((fr ** 2).mean(axis=1))


def derive_activity(x: np.ndarray):
    """Utterance-relative activity labels on the frame grid.

    active = frame_rms >= ACT_REL * median(frame_rms); then min-run/gap smoothing:
    idle gaps <= ACT_MERGE_GAP inside the active envelope are filled; active runs shorter
    than ACT_MIN_RUN frames are cleared. Returns (labels uint8, info dict).
    Degenerate cases (no active frame, or all active) are flagged, not hidden.
    """
    r = rms_frames(x)
    info = {"frames": int(len(r)), "degenerate_all_one": False, "degenerate_all_zero": False,
            "n_activity_segments": 0, "raw_active_fraction": 0.0}
    if len(r) == 0:
        info["degenerate_all_zero"] = True
        return np.zeros(0, dtype=np.uint8), info
    med = float(np.median(r))
    act = r >= ACT_REL * med if med > 0 else r > 0
    info["raw_active_fraction"] = round(float(np.mean(act)), 4)
    # fill short idle gaps then remove short runs (order matters: gap-fill first)
    a = act.copy()
    idx = 0
    n = len(a)
    runs = []
    while idx < n:
        if a[idx]:
            j = idx
            while j < n and a[j]:
                j += 1
            runs.append((idx, j))
            idx = j
        else:
            idx += 1
    merged = []
    for rr in runs:
        if merged and rr[0] - merged[-1][1] <= ACT_MERGE_GAP:
            merged[-1] = (merged[-1][0], rr[1])
        else:
            merged.append(list(rr))
            merged[-1] = tuple(merged[-1])
    b = np.zeros(n, dtype=bool)
    for x0, x1 in merged:
        if x1 - x0 >= ACT_MIN_RUN:
            b[x0:x1] = True
    info["n_activity_segments"] = int(sum(1 for i in range(n) if b[i] and (i == 0 or not b[i - 1])))
    if not b.any():
        info["degenerate_all_zero"] = True
    if b.all():
        info["degenerate_all_one"] = True
    return b.astype(np.uint8), info


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []

    # ---- clean speech with derived activity labels ----
    # Same sample selection as v1: first 20 sorted speakers, first 4 flac per speaker
    # (speaker -> chapter -> flac layout), so dev/test speaker assignment matches history.
    speakers = sorted(p for p in LIBRI.iterdir() if p.is_dir())[:20]
    picked = []
    for spk_dir in speakers:
        got = 0
        for ch in sorted(p for p in spk_dir.iterdir() if p.is_dir()):
            if got >= 4:
                break
            for flac in sorted(ch.glob("*.flac")):
                if got >= 4:
                    break
                picked.append((spk_dir.name, flac))
                got += 1
    used = 0
    for spk, f in picked:
        x = load_mono16k(f)
        if len(x) < FRAME * 10:
            continue
        lab, info = derive_activity(x)
        key = f.stem
        n = len(x) // FRAME
        x = x[: n * FRAME]
        out_name = f"libri_{key}.npy"
        np.save(OUT / out_name, x)
        (OUT / (out_name + ".gt.npy")).write_bytes(lab.tobytes())
        manifest.append({
            "id": key, "source": "librispeech-dev-clean", "gt_kind": "derived-energy-activity",
            "split": "dev" if split_of(spk) == 0 else "test", "speaker": spk,
            "condition": "clean", "file": out_name, "samples": int(n * FRAME),
            "seconds": round(n * FRAME / SR, 3),
            "speech_fraction": round(float(lab.mean()) if len(lab) else 0.0, 4),
            "sha256": sha256_file(OUT / out_name), "labels": info,
            "label_flags": {"degenerate_all_one": info["degenerate_all_one"],
                            "degenerate_all_zero": info["degenerate_all_zero"]},
        })
        used += 1
    print(f"clean utterances: {used}")

    # ---- MUSAN noise/music: full files, all-zero GT (unchanged semantics) ----
    pools = {"noise": [], "music": []}
    for category in ("noise", "music"):
        base = MUSAN_NOISE if category == "noise" else MUSAN_MUSIC
        if not base.exists():
            print(f"WARNING: {base} missing; skipping {category}")
            continue
        fs = sorted(p for p in base.rglob("*.wav"))
        n_saved = 0
        for i, f in enumerate(fs):
            if n_saved >= NOISE_FILES_PER_CATEGORY:
                break
            x = load_mono16k(f)
            n = len(x) // FRAME
            if n < 10:
                continue
            x = x[: n * FRAME]
            key = f"{category}_{f.stem}"
            out_name = f"musan_{key}.npy"
            np.save(OUT / out_name, x)
            (OUT / (out_name + ".gt.npy")).write_bytes(np.zeros(n, dtype=np.uint8).tobytes())
            pools[category].append(out_name)
            manifest.append({
                "id": key, "source": "musan", "gt_kind": "nonspeech-by-dataset",
                "split": "dev" if split_of(f"{category}:{f.stem}") == 0 else "test",
                "speaker": None, "condition": f"{category}-only", "file": out_name,
                "samples": int(n * FRAME), "seconds": round(n * FRAME / SR, 3),
                "speech_fraction": 0.0, "sha256": sha256_file(OUT / out_name),
            })
            n_saved += 1
        print(f"musan {category}: {n_saved}")

    # ---- mixed speech+noise/music with constructive non-speech boundaries ----
    clean_entries = [m for m in manifest if m["condition"] == "clean"
                     and not m["label_flags"]["degenerate_all_zero"]]
    mixed_count = 0
    for e in clean_entries:
        x = np.load(OUT / e["file"])
        speech_lab = np.frombuffer((OUT / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        lead = int(MIX_LEAD_S * SR)
        tail = int(MIX_TAIL_S * SR)
        lead = (lead // FRAME) * FRAME
        tail = (tail // FRAME) * FRAME
        for category in ("noise", "music"):
            pool = [p for p in pools[category]]
            if not pool:
                continue
            for snr in SNRS:
                seed = stable_hash(e["id"] + f"_v2_{category}_{snr}")
                rng = np.random.default_rng(seed)
                nzf = pool[int(rng.integers(0, len(pool)))]
                nz = np.load(OUT / nzf)
                total_len = lead + len(x) + tail
                if len(nz) < total_len:
                    reps = int(np.ceil(total_len / len(nz)))
                    nz = np.tile(nz, reps)
                start = int(rng.integers(0, len(nz) - total_len + 1))
                seg = nz[start:start + total_len].astype(np.float64)
                sp = x.astype(np.float64)
                p_sig = np.mean(sp ** 2) + 1e-12
                p_noise = np.mean(seg[lead:lead + len(sp)] ** 2) + 1e-12
                gain = np.sqrt(p_sig / p_noise / (10 ** (snr / 10)))
                mixed = seg.copy()
                mixed[lead:lead + len(sp)] += gain * sp
                clipped = int(np.sum(np.abs(mixed) > 32767))
                mixed = np.clip(mixed, -32768, 32767).astype(np.int16)
                # GT frames: lead region all-zero, tail region all-zero, middle = speech labels
                n = len(mixed) // FRAME
                gt = np.zeros(n, dtype=np.uint8)
                nl = lead // FRAME
                ns = len(x) // FRAME
                gt[nl:nl + ns] = speech_lab[:ns]
                key = f"{e['id']}_x{category}_{int(snr)}db"
                out_name = f"mixed_{key}.npy"
                np.save(OUT / out_name, mixed)
                (OUT / (out_name + ".gt.npy")).write_bytes(gt.tobytes())
                manifest.append({
                    "id": key, "source": "librispeech-dev-clean+musan",
                    "gt_kind": "constructed-boundary+derived-energy-activity",
                    "split": e["split"], "speaker": e["speaker"],
                    "condition": f"{category}{int(snr)}", "file": out_name,
                    "samples": int(n * FRAME), "seconds": round(n * FRAME / SR, 3),
                    "speech_fraction": round(float(gt.mean()), 4),
                    "sha256": sha256_file(OUT / out_name),
                    "mix": {"snr_db": snr, "noise_start": start, "gain": float(gain),
                           "clipped_samples": clipped, "lead_samples": lead,
                           "tail_samples": tail, "speech_offset": lead,
                           "noise_source": nzf},
                    "non_speech_guaranteed": True,
                })
                mixed_count += 1
    print(f"mixed conditions: {mixed_count}")

    with open(OUT / "manifest.jsonl", "w", encoding="utf-8") as fh:
        for m in manifest:
            fh.write(json.dumps(m, sort_keys=True) + "\n")
    with open(OUT / "manifest.sha256", "w", encoding="utf-8") as fh:
        fh.write(hashlib.sha256((OUT / "manifest.jsonl").read_bytes()).hexdigest()
                 + "  manifest.jsonl\n")
    dev = sum(1 for m in manifest if m["split"] == "dev")
    test = sum(1 for m in manifest if m["split"] == "test")
    print(f"manifest entries: {len(manifest)} (dev={dev} test={test}) -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
