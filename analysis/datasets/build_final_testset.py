#!/usr/bin/env python3
"""Phase 10B.3 — build the independent FINAL held-out test set (`prepared-final`).

Independence rule: NO source object (LibriSpeech speaker/utterance, MUSAN music stem,
MUSAN noise stem) that appears anywhere in prepared/ (v1) or prepared-v2/ (v2) manifests
may be used here. Used sets are recomputed from those manifests at build time (not
assumed), and the build ABORTS on any intersection.

Construction follows the Phase 10B.2 v2 recipe exactly (same constants, same label
derivation, same constructive mixed boundaries), so the only delta is the data itself:
  - clean speech: 20 fresh LibriSpeech dev-clean speakers x first 4 flac = 80 recordings
  - music-only  : 100 fresh MUSAN music stems (sorted deterministic)
  - noise-only  : 100 fresh MUSAN noise stems
  - mixed       : 80 clean x {noise,music} x {20,10,5,0} dB = 640, constructive 2 s
                  pure-noise lead/tail (labels exact by construction), speech window uses
                  derived energy-activity labels (heuristic GT, flagged).
Everything is split="final" — there is NO tuning split inside this set.

Ground truth kinds are labeled exactly as in v2: derived-energy-activity (heuristic, NOT
human annotation) and nonspeech-by-dataset / constructed boundaries.

Immutability: refuses to overwrite an existing output. Emits manifest.jsonl,
manifest.sha256, dataset_version.json with builder-script SHA-256 and used-set snapshots.

Run: ~/workspace/open-vad-rtl/tools/venv/bin/python analysis/datasets/build_final_testset.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_corpus_v2 import (ACT_MIN_RUN, ACT_REL, FRAME, MIX_LEAD_S, MIX_TAIL_S, SNRS,
                               SR, derive_activity, sha256_file, stable_hash)

REPO = Path(__file__).resolve().parents[2]
STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets"
LIBRI = STAGING / "librispeech" / "LibriSpeech" / "dev-clean"
MUSAN_MUSIC = STAGING / "musan" / "music"
MUSAN_NOISE = STAGING / "musan-noise-extract" / "musan" / "noise"
OUT = STAGING / "prepared-final"

N_SPEAKERS = 20        # fresh speakers
UTTS_PER_SPEAKER = 4
N_MUSIC = 100
N_NOISE = 100

# ---- how historical manifests name stems, normalized to disk stem (basename minus .wav) ----
def norm_stem(tok: str) -> str:
    t = tok
    for pre in ("musan_",):
        if t.startswith(pre):
            t = t[len(pre):]
    t = t.removesuffix(".npy")
    # v2 files were musan_music_<stem>.npy / musan_noise_<stem>.npy with ids music_<stem>/noise_<stem>
    if t.startswith("music_"):
        t = t[len("music_"):]
    if t.startswith("noise_"):
        t = t[len("noise_"):]
    return t


def load_used() -> tuple[set, set, set]:
    """(used speaker ids, used libri utterance ids, used musan stems) from v1+v2 manifests."""
    spk: set[str] = set()
    utt: set[str] = set()
    stems: set[str] = set()
    for man in ("prepared/manifest.jsonl", "prepared-v2/manifest.jsonl"):
        p = STAGING / man
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            if e.get("speaker"):
                spk.add(str(e["speaker"]))
            cond = e["condition"]
            if cond == "clean":
                utt.add(e["id"])
            elif cond in ("music-only", "noise-only"):
                stems.add(norm_stem(e["id"]))
            elif cond in ("music20", "music10", "music5", "music0"):
                utt.add(e["id"].split("_x")[0])
                ns = (e.get("mix") or {}).get("noise_source") or e.get("noise_source")
                if ns:
                    stems.add(norm_stem(ns))
            elif cond.startswith("noise"):
                utt.add(e["id"].split("_x")[0])
                ns = (e.get("mix") or {}).get("noise_source") or e.get("noise_source")
                if ns:
                    stems.add(norm_stem(ns))
    return spk, utt, stems


def load_mono16k(path: Path) -> np.ndarray:
    audio, sr = sf.read(path, dtype="int32")
    assert sr == 16000 and audio.ndim == 1, f"{path}: expected 16 kHz mono, got {sr} ch{audio.ndim}"
    a = audio.astype(np.float64)
    if np.max(np.abs(a)) > 32768:
        a = a / 256.0
    return a.astype(np.int16)


def main() -> int:
    if OUT.exists() and any(OUT.iterdir()):
        print(f"REFUSING to overwrite immutable dataset dir: {OUT}")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)

    used_spk, used_utt, used_stems = load_used()
    print(f"historical used: speakers={len(used_spk)} utterances={len(used_utt)} musan_stems={len(used_stems)}")

    # ---- fresh speaker pool ----
    all_spk = sorted((p for p in LIBRI.iterdir() if p.is_dir()), key=lambda p: int(p.name))
    fresh_spk = [p for p in all_spk if p.name not in used_spk]
    picked: list[tuple[str, Path]] = []
    for spk_dir in fresh_spk[:N_SPEAKERS]:
        got = 0
        for ch in sorted(p for p in spk_dir.iterdir() if p.is_dir()):
            if got >= UTTS_PER_SPEAKER:
                break
            for flac in sorted(ch.glob("*.flac")):
                if got >= UTTS_PER_SPEAKER:
                    break
                if flac.stem in used_utt:
                    continue
                picked.append((spk_dir.name, flac))
                got += 1
    assert not any(s in used_spk for s, _ in picked), "speaker leak"
    assert not any(f.stem in used_utt for _, f in picked), "utterance leak"

    # ---- fresh musan pools ----
    mus_all = sorted(p for p in MUSAN_MUSIC.rglob("*.wav") if p.stem not in used_stems)
    noi_all = sorted(p for p in MUSAN_NOISE.rglob("*.wav") if p.stem not in used_stems)
    mus_pool = mus_all[:N_MUSIC]
    noi_pool = noi_all[:N_NOISE]
    print(f"fresh pool: music {len(mus_all)} noise {len(noi_all)}; taking {len(mus_pool)}/{len(noi_pool)}")
    assert len(mus_pool) == N_MUSIC and len(noi_pool) == N_NOISE, "insufficient fresh musan pool"

    manifest: list[dict] = []

    # ---- clean ----
    used = 0
    for spk, f in picked:
        x = load_mono16k(f)
        if len(x) < FRAME * 10:
            continue
        lab, info = derive_activity(x)
        n = len(x) // FRAME
        x = x[: n * FRAME]
        out_name = f"libri_{f.stem}.npy"
        np.save(OUT / out_name, x)
        (OUT / (out_name + ".gt.npy")).write_bytes(lab.tobytes())
        manifest.append({
            "id": f.stem, "source": "librispeech-dev-clean", "gt_kind": "derived-energy-activity",
            "split": "final", "speaker": spk, "condition": "clean", "file": out_name,
            "samples": int(n * FRAME), "seconds": round(n * FRAME / SR, 3),
            "speech_fraction": round(float(lab.mean()) if len(lab) else 0.0, 4),
            "sha256": sha256_file(OUT / out_name), "labels": info,
            "label_flags": {"degenerate_all_one": info["degenerate_all_one"],
                            "degenerate_all_zero": info["degenerate_all_zero"]},
        })
        used += 1
    print(f"clean utterances: {used}")

    # ---- musan-only (all-zero GT by dataset semantics) ----
    saved = {"music": [], "noise": []}
    for category, pool in (("music", mus_pool), ("noise", noi_pool)):
        n_saved = 0
        for f in pool:
            x = load_mono16k(f)
            n = len(x) // FRAME
            if n < 10:
                continue
            x = x[: n * FRAME]
            key = f"{category}_{f.stem}"
            out_name = f"musan_{key}.npy"
            np.save(OUT / out_name, x)
            (OUT / (out_name + ".gt.npy")).write_bytes(np.zeros(n, dtype=np.uint8).tobytes())
            saved[category].append(out_name)
            manifest.append({
                "id": key, "source": "musan", "gt_kind": "nonspeech-by-dataset",
                "split": "final", "speaker": None, "condition": f"{category}-only",
                "file": out_name, "samples": int(n * FRAME),
                "seconds": round(n * FRAME / SR, 3), "speech_fraction": 0.0,
                "sha256": sha256_file(OUT / out_name),
            })
            n_saved += 1
        print(f"musan {category}-only: {n_saved}")

    # ---- mixed, constructive boundaries (same recipe as v2) ----
    clean_entries = [m for m in manifest if m["condition"] == "clean"
                     and not m["label_flags"]["degenerate_all_zero"]]
    mixed_count = 0
    for e in clean_entries:
        x = np.load(OUT / e["file"])
        speech_lab = np.frombuffer((OUT / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        lead = (int(MIX_LEAD_S * SR) // FRAME) * FRAME
        tail = (int(MIX_TAIL_S * SR) // FRAME) * FRAME
        for category in ("noise", "music"):
            pool = saved[category]
            for snr in SNRS:
                seed = stable_hash(e["id"] + f"_final_{category}_{snr}")
                rng = np.random.default_rng(seed)
                nzf = pool[int(rng.integers(0, len(pool)))]
                assert norm_stem(nzf) not in used_stems, f"stem leak via mix pick {nzf}"
                nz = np.load(OUT / nzf)
                total_len = lead + len(x) + tail
                if len(nz) < total_len:
                    nz = np.tile(nz, int(np.ceil(total_len / len(nz))))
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
                n = len(mixed) // FRAME
                gt = np.zeros(n, dtype=np.uint8)
                nl = lead // FRAME
                ns_ = len(x) // FRAME
                gt[nl:nl + ns_] = speech_lab[:ns_]
                key = f"{e['id']}_x{category}_{int(snr)}db"
                out_name = f"mixed_{key}.npy"
                np.save(OUT / out_name, mixed)
                (OUT / (out_name + ".gt.npy")).write_bytes(gt.tobytes())
                manifest.append({
                    "id": key, "source": "librispeech-dev-clean+musan",
                    "gt_kind": "constructed-boundary+derived-energy-activity",
                    "split": "final", "speaker": e["speaker"],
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

    # ---- independence final proof (fresh selections vs used sets) ----
    final_spk = set(m["speaker"] for m in manifest if m.get("speaker"))
    final_utt = set((m["id"].split("_x")[0]) for m in manifest if "libri" in m["source"])
    final_stems = set(norm_stem(m["id"]) for m in manifest if m["condition"] in ("music-only", "noise-only"))
    for m in manifest:
        ns = (m.get("mix") or {}).get("noise_source")
        if ns:
            final_stems.add(norm_stem(ns))
    proof = {
        "speaker_intersection": sorted(final_spk & used_spk),
        "utterance_intersection": sorted(final_utt & used_utt),
        "stem_intersection": sorted(final_stems & used_stems),
    }
    assert not any(proof.values()), f"INDEPENDENCE VIOLATION: {proof}"

    with open(OUT / "manifest.jsonl", "w", encoding="utf-8") as fh:
        for m in manifest:
            fh.write(json.dumps(m, sort_keys=True) + "\n")
    man_sha = hashlib.sha256((OUT / "manifest.jsonl").read_bytes()).hexdigest()
    with open(OUT / "manifest.sha256", "w", encoding="utf-8") as fh:
        fh.write(man_sha + "  manifest.jsonl\n")
    version = {
        "dataset_version": "openvad-final-heldout-v1",
        "built_utc": "2026-12-25",
        "builder": "analysis/datasets/build_final_testset.py",
        "builder_sha256": sha256_file(REPO / "analysis/datasets/build_final_testset.py"),
        "recipe_parent": "analysis/datasets/prepare_corpus_v2.py",
        "recipe_parent_sha256": sha256_file(REPO / "analysis/datasets/prepare_corpus_v2.py"),
        "constants": {"ACT_REL": ACT_REL, "ACT_MIN_RUN": ACT_MIN_RUN, "FRAME": FRAME,
                      "MIX_LEAD_S": MIX_LEAD_S, "MIX_TAIL_S": MIX_TAIL_S, "SNRS": list(SNRS),
                      "SR": SR},
        "entries": len(manifest),
        "conditions": {c: sum(1 for m in manifest if m["condition"] == c)
                       for c in sorted(set(m["condition"] for m in manifest))},
        "speakers": sorted(final_spk),
        "independence_proof": proof,
        "used_sets_snapshot": {"speakers": len(used_spk), "utterances": len(used_utt),
                               "musan_stems": len(used_stems)},
        "manifest_sha256": man_sha,
    }
    (OUT / "dataset_version.json").write_text(json.dumps(version, indent=2), encoding="utf-8")
    print(f"manifest entries: {len(manifest)} -> {OUT}")
    print("independence proof: all intersections empty")
    return 0


if __name__ == "__main__":
    sys.exit(main())
