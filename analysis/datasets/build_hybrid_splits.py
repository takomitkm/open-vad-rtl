#!/usr/bin/env python3
"""Phase 10B.4 §1 — build TWO fully isolated splits from the remaining fresh pool.

Pool audit (recomputed at build time from disk + all prior manifests):
  - speaker pool: the 20 speakers never used in prepared/ (v1), prepared-v2/ (v2) [20 used]
    and NOT reused as-is: held-out-v1 already consumed 4 utterances per speaker from them;
    its 80 utterance ids are excluded from selection (but speaker-level exposure via ho-v1
    is a documented boundary condition — see data-split doc).
  - remaining LibriSpeech flac after excluding every used utterance = 1,314 (20 speakers)
  - remaining fresh MUSAN music stems = 360 (jamendo/rfm only — documented limitation)
  - remaining fresh MUSAN noise stems = 631

Split rule (deterministic, documented SALT):
  * speakers sorted by sha256(SALT + ':spk:' + id) -> first 10 = dev, other 10 = heldout-v2
  * music stems sorted by sha256(SALT + ':music:' + stem) -> first 100 dev, next 100 hov2
  * noise stems sorted by sha256(SALT + ':noise:' + stem) -> first 100 dev, next 100 hov2
  * per speaker: first 8 remaining flac (sorted chapter/file, skipping any used utterance)
Both splits receive the SAME recipe as v2/ho-v1: clean + music-only + noise-only + mixed
80 x {noise,music} x {20,10,5,0} dB with constructive 2 s lead/tail and derived labels.

heldout-v2 is written with SEALED.json + dataset_version.json and must NOT be evaluated.
This script only builds data; it never runs detectors.

Run: tools/venv/bin/python analysis/datasets/build_hybrid_splits.py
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
from build_final_testset import norm_stem, load_mono16k

D = Path.home() / "workspace" / "_openvad_mig" / "datasets"
LIBRI = D / "librispeech" / "LibriSpeech" / "dev-clean"
MUSAN_MUSIC = D / "musan" / "music"
MUSAN_NOISE = D / "musan-noise-extract" / "musan" / "noise"
OUT_DEV = D / "prepared-hybrid-dev"
OUT_HOV2 = D / "prepared-holdout-v2"

SALT = "open-vad-rtl-phase10b.4"
N_PER_SPLIT_SPK = 10
UTTS_PER_SPK = 8
N_MUSIC = 100
N_NOISE = 100

MANIFESTS_HIST = ("prepared/manifest.jsonl", "prepared-v2/manifest.jsonl")
MANIFEST_HO1 = "prepared-final/manifest.jsonl"


def parse_manifest(path: Path):
    spk, utt, stems = set(), set(), set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        if e.get("speaker"):
            spk.add(str(e["speaker"]))
        c = e["condition"]
        if c == "clean":
            utt.add(e["id"])
        elif c in ("music-only", "noise-only"):
            stems.add(norm_stem(e["id"]))
        else:
            utt.add(e["id"].split("_x")[0])
            ns = (e.get("mix") or {}).get("noise_source") or e.get("noise_source")
            if ns:
                stems.add(norm_stem(ns))
    return spk, utt, stems


def hkey(tag: str, name: str) -> str:
    return hashlib.sha256(f"{SALT}:{tag}:{name}".encode()).hexdigest()


def build_split(name: str, out_dir: Path, speakers: list[str], utt_by_spk: dict,
                music: list[Path], noise: list[Path], seal: bool) -> dict:
    if out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit(f"REFUSING to overwrite {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: list[dict] = []

    # ---- clean ----
    for spk in speakers:
        n_done = 0
        for f in utt_by_spk[spk]:
            if n_done >= UTTS_PER_SPK:
                break
            x = load_mono16k(f)
            if len(x) < FRAME * 10:
                continue
            lab, info = derive_activity(x)
            n = len(x) // FRAME
            x = x[: n * FRAME]
            out_name = f"libri_{f.stem}.npy"
            np.save(out_dir / out_name, x)
            (out_dir / (out_name + ".gt.npy")).write_bytes(lab.tobytes())
            manifest.append({
                "id": f.stem, "source": "librispeech-dev-clean",
                "gt_kind": "derived-energy-activity", "split": name, "speaker": spk,
                "condition": "clean", "file": out_name, "samples": int(n * FRAME),
                "seconds": round(n * FRAME / SR, 3),
                "speech_fraction": round(float(lab.mean()) if len(lab) else 0.0, 4),
                "sha256": sha256_file(out_dir / out_name), "labels": info,
                "label_flags": {"degenerate_all_one": info["degenerate_all_one"],
                                "degenerate_all_zero": info["degenerate_all_zero"]},
            })
            n_done += 1
    n_clean = len(manifest)

    # ---- musan-only ----
    saved: dict[str, list[str]] = {"music": [], "noise": []}
    for category, pool in (("music", music), ("noise", noise)):
        for f in pool:
            x = load_mono16k(f)
            n = len(x) // FRAME
            if n < 10:
                continue
            x = x[: n * FRAME]
            key = f"{category}_{f.stem}"
            out_name = f"musan_{key}.npy"
            np.save(out_dir / out_name, x)
            (out_dir / (out_name + ".gt.npy")).write_bytes(np.zeros(n, dtype=np.uint8).tobytes())
            saved[category].append(out_name)
            manifest.append({
                "id": key, "source": "musan", "gt_kind": "nonspeech-by-dataset",
                "split": name, "speaker": None, "condition": f"{category}-only",
                "file": out_name, "samples": int(n * FRAME),
                "seconds": round(n * FRAME / SR, 3), "speech_fraction": 0.0,
                "sha256": sha256_file(out_dir / out_name),
            })

    # ---- mixed ----
    clean_entries = [m for m in manifest if m["condition"] == "clean"
                     and not m["label_flags"]["degenerate_all_zero"]]
    mixed = 0
    for e in clean_entries:
        x = np.load(out_dir / e["file"])
        speech_lab = np.frombuffer((out_dir / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        lead = (int(MIX_LEAD_S * SR) // FRAME) * FRAME
        tail = (int(MIX_TAIL_S * SR) // FRAME) * FRAME
        for category in ("noise", "music"):
            pool = saved[category]
            if not pool:
                continue
            for snr in SNRS:
                seed = stable_hash(e["id"] + f"_{name}_{category}_{snr}")
                rng = np.random.default_rng(seed)
                nzf = pool[int(rng.integers(0, len(pool)))]
                nz = np.load(out_dir / nzf)
                total_len = lead + len(x) + tail
                if len(nz) < total_len:
                    nz = np.tile(nz, int(np.ceil(total_len / len(nz))))
                start = int(rng.integers(0, len(nz) - total_len + 1))
                seg = nz[start:start + total_len].astype(np.float64)
                sp = x.astype(np.float64)
                p_sig = np.mean(sp ** 2) + 1e-12
                p_noise = np.mean(seg[lead:lead + len(sp)] ** 2) + 1e-12
                gain = np.sqrt(p_sig / p_noise / (10 ** (snr / 10)))
                mx = seg.copy()
                mx[lead:lead + len(sp)] += gain * sp
                clipped = int(np.sum(np.abs(mx) > 32767))
                mx = np.clip(mx, -32768, 32767).astype(np.int16)
                n = len(mx) // FRAME
                gt = np.zeros(n, dtype=np.uint8)
                nl = lead // FRAME
                ns_ = len(x) // FRAME
                gt[nl:nl + ns_] = speech_lab[:ns_]
                key = f"{e['id']}_x{category}_{int(snr)}db"
                out_name = f"mixed_{key}.npy"
                np.save(out_dir / out_name, mx)
                (out_dir / (out_name + ".gt.npy")).write_bytes(gt.tobytes())
                manifest.append({
                    "id": key, "source": "librispeech-dev-clean+musan",
                    "gt_kind": "constructed-boundary+derived-energy-activity",
                    "split": name, "speaker": e["speaker"],
                    "condition": f"{category}{int(snr)}", "file": out_name,
                    "samples": int(n * FRAME), "seconds": round(n * FRAME / SR, 3),
                    "speech_fraction": round(float(gt.mean()), 4),
                    "sha256": sha256_file(out_dir / out_name),
                    "mix": {"snr_db": snr, "noise_start": start, "gain": float(gain),
                            "clipped_samples": clipped, "lead_samples": lead,
                            "tail_samples": tail, "speech_offset": lead,
                            "noise_source": nzf},
                    "non_speech_guaranteed": True,
                })
                mixed += 1

    with open(out_dir / "manifest.jsonl", "w", encoding="utf-8") as fh:
        for m in manifest:
            fh.write(json.dumps(m, sort_keys=True) + "\n")
    man_sha = hashlib.sha256((out_dir / "manifest.jsonl").read_bytes()).hexdigest()
    (out_dir / "manifest.sha256").write_text(man_sha + "  manifest.jsonl\n", encoding="utf-8")
    version = {
        "dataset_version": f"openvad-hybrid-{name}-v1",
        "split_name": name,
        "built_utc": "2026-12-25",
        "builder": "analysis/datasets/build_hybrid_splits.py",
        "builder_sha256": sha256_file(Path(__file__).resolve()),
        "recipe_parent_sha256": sha256_file(Path(__file__).resolve().parent / "prepare_corpus_v2.py"),
        "salt": SALT,
        "constants": {"ACT_REL": ACT_REL, "ACT_MIN_RUN": ACT_MIN_RUN, "FRAME": FRAME,
                      "MIX_LEAD_S": MIX_LEAD_S, "MIX_TAIL_S": MIX_TAIL_S,
                      "SNRS": list(SNRS), "SR": SR, "UTTS_PER_SPK": UTTS_PER_SPK},
        "speakers": sorted(speakers),
        "entries": len(manifest),
        "n_clean": n_clean, "n_music_only": len(saved["music"]),
        "n_noise_only": len(saved["noise"]), "n_mixed": mixed,
        "manifest_sha256": man_sha,
        "sealed": bool(seal),
    }
    (out_dir / "dataset_version.json").write_text(json.dumps(version, indent=2), encoding="utf-8")
    print(f"{name}: clean={n_clean} music={len(saved['music'])} noise={len(saved['noise'])} mixed={mixed} -> {out_dir}")
    return version


def main() -> int:
    hist_spk, hist_utt, hist_stems = set(), set(), set()
    for m in MANIFESTS_HIST:
        s, u, st = parse_manifest(D / m)
        hist_spk |= s; hist_utt |= u; hist_stems |= st
    ho1_spk, ho1_utt, ho1_stems = parse_manifest(D / MANIFEST_HO1)
    used_utt = hist_utt | ho1_utt
    used_stems = hist_stems | ho1_stems

    all_spk = sorted((p for p in LIBRI.iterdir() if p.is_dir()), key=lambda p: int(p.name))
    cand_spk = [p for p in all_spk if p.name not in hist_spk]          # 20 speakers, never in v1/v2
    assert len(cand_spk) == 20, f"expected 20 candidate speakers, got {len(cand_spk)}"

    # per-speaker remaining (unused) flac in sorted chapter/file order
    utt_by_spk: dict[str, list[Path]] = {}
    for p in cand_spk:
        fl = sorted(p.rglob("*.flac"), key=lambda f: str(f))
        utt_by_spk[p.name] = [f for f in fl if f.stem not in used_utt]
    rem = sum(len(v) for v in utt_by_spk.values())
    print(f"remaining isolated flac: {rem} across {len(utt_by_spk)} speakers")

    # deterministic speaker assignment
    spk_sorted = sorted(utt_by_spk, key=lambda s: hkey("spk", s))
    dev_spk = sorted(spk_sorted[:N_PER_SPLIT_SPK], key=int)
    hov2_spk = sorted(spk_sorted[N_PER_SPLIT_SPK:], key=int)
    print("dev speakers:", dev_spk)
    print("ho-v2 speakers:", hov2_spk)

    # stems remaining, hash-sorted split
    mus_rem = sorted((f for f in MUSAN_MUSIC.rglob("*.wav") if f.stem not in used_stems),
                     key=lambda f: hkey("music", f.stem))
    noi_rem = sorted((f for f in MUSAN_NOISE.rglob("*.wav") if f.stem not in used_stems),
                     key=lambda f: hkey("noise", f.stem))
    print(f"remaining stems: music={len(mus_rem)} noise={len(noi_rem)}")
    dev_music = mus_rem[:N_MUSIC]; hov2_music = mus_rem[N_MUSIC:2 * N_MUSIC]
    dev_noise = noi_rem[:N_NOISE]; hov2_noise = noi_rem[N_NOISE:2 * N_NOISE]

    v_dev = build_split("dev", OUT_DEV, dev_spk, utt_by_spk, dev_music, dev_noise, seal=False)
    v_ho2 = build_split("heldout-v2", OUT_HOV2, hov2_spk, utt_by_spk, hov2_music, hov2_noise, seal=True)

    # ---- isolation proof on ACTUAL manifests ----
    dev_s, dev_u, dev_st = parse_manifest(OUT_DEV / "manifest.jsonl")
    ho_s, ho_u, ho_st = parse_manifest(OUT_HOV2 / "manifest.jsonl")
    dev_utts = set(e["id"].split("_x")[0] for e in map(json.loads, (OUT_DEV / "manifest.jsonl").read_text().splitlines()) if e["condition"] != "clean" and ("mixed_" in e["file"]))
    ho_utts = set(e["id"].split("_x")[0] for e in map(json.loads, (OUT_HOV2 / "manifest.jsonl").read_text().splitlines()) if e["condition"] != "clean" and ("mixed_" in e["file"]))
    dev_clean = set(json.loads(l)["id"] for l in (OUT_DEV / "manifest.jsonl").read_text().splitlines() if json.loads(l)["condition"] == "clean")
    ho_clean = set(json.loads(l)["id"] for l in (OUT_HOV2 / "manifest.jsonl").read_text().splitlines() if json.loads(l)["condition"] == "clean")
    checks = {
        "dev_vs_ho2_speakers": sorted(dev_s & ho_s),
        "dev_vs_ho2_utterances": sorted((dev_clean | dev_utts) & (ho_clean | ho_utts)),
        "dev_vs_ho2_stems": sorted(dev_st & ho_st),
        "dev_vs_history_speakers": sorted(dev_s & hist_spk),
        "ho2_vs_history_speakers": sorted(ho_s & hist_spk),
        "dev_vs_history_utterances": sorted((dev_clean | dev_utts) & hist_utt),
        "ho2_vs_history_utterances": sorted((ho_clean | ho_utts) & hist_utt),
        "dev_vs_history_stems": sorted(dev_st & hist_stems),
        "ho2_vs_history_stems": sorted(ho_st & hist_stems),
        "dev_vs_ho1_utterances": sorted((dev_clean | dev_utts) & ho1_utt),
        "ho2_vs_ho1_utterances": sorted((ho_clean | ho_utts) & ho1_utt),
        "dev_vs_ho1_stems": sorted(dev_st & ho1_stems),
        "ho2_vs_ho1_stems": sorted(ho_st & ho1_stems),
        # speaker overlap with ho-v1 is a documented boundary condition (same 20 pool):
        "dev_vs_ho1_speakers": sorted(dev_s & ho1_spk),
        "ho2_vs_ho1_speakers": sorted(ho_s & ho1_spk),
    }
    bad = {k: v for k, v in checks.items() if v and k not in ("dev_vs_ho1_speakers", "ho2_vs_ho1_speakers")}
    for k, v in checks.items():
        print(f"  {k}: {len(v)}")
    if bad:
        print("ISOLATION VIOLATION:", bad)
        return 1

    proof = {k: len(v) for k, v in checks.items()}
    # attach proof to both dataset_version.json files
    for p in (OUT_DEV / "dataset_version.json", OUT_HOV2 / "dataset_version.json"):
        v = json.loads(p.read_text())
        v["isolation_proof"] = proof
        v["historical_used_snapshot"] = {"speakers": len(hist_spk), "utterances": len(hist_utt),
                                         "stems": len(hist_stems)}
        v["ho1_used_snapshot"] = {"speakers": len(ho1_spk), "utterances": len(ho1_utt),
                                  "stems": len(ho1_stems)}
        p.write_text(json.dumps(v, indent=2), encoding="utf-8")

    # ---- seal heldout-v2 ----
    seal = {
        "status": "SEALED",
        "dataset_version": v_ho2["dataset_version"],
        "sealed_utc": "2026-12-25",
        "manifest_sha256": v_ho2["manifest_sha256"],
        "rules": [
            "DO NOT run baseline/advanced/hybrid evaluation on this dataset in Phase 10B.4",
            "DO NOT read/derive any performance metric from it",
            "DO NOT copy its content into dev or tune on it",
            "Unseal only after algorithm+params+protocol are frozen AND user authorizes final acceptance",
        ],
    }
    (OUT_HOV2 / "SEALED.json").write_text(json.dumps(seal, indent=2), encoding="utf-8")
    print("heldout-v2 SEALED.json written; isolation proof:", proof)
    # emit machine-readable record for docs
    rec = {"dev": v_dev, "heldout_v2": v_ho2, "isolation_proof": proof,
           "remaining_pool": {"flac": rem, "music": len(mus_rem), "noise": len(noi_rem)}}
    rdir = Path(__file__).resolve().parents[2] / "analysis" / "benchmark" / "results-hybrid-10b.4"
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "split_build.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
