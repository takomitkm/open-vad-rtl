#!/usr/bin/env python3
"""Phase 10B.4R §3 — rebuild ALL affected corpora with the corrected loader (audio_io).

New directories only (legacy QUARANTINED corpora are never modified or deleted):
  prepared-v3            = historical v1/v2 objects (20 exposed speakers x4 utt, 200 music,
                           200 noise, 640 mixed), v2 GT recipe, dev/test splits
  prepared-v3-heldout-v1 = historical heldout-v1 objects (20 fresh speakers, 100 music,
                           100 noise, 640 mixed)
  prepared-v3-dev        = Phase 10B.4 dev split (10 speakers, 100 music, 100 noise, 640 mixed)
  prepared-v3-heldout-v2 = Phase 10B.4 heldout split (10 speakers, ...), written SEALED

Every entry records provenance: source file (relative to datasets root), source SHA-256,
source subtype, sample rate, channels, output dtype, loader version. The loader is
analysis/datasets/audio_io.py (PCM_16 / 16 kHz / mono, sample-exact sf.read(dtype='int16')).
No resampling, no remixing of source rates/channels, single-read hash + decode.

After each build the new manifest's id set is checked against the legacy manifest (the set of
source objects must be identical; the mixed noise_source/noise_start must also match — only
sample values/gain change).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audio_io import load_source, LOADER_VERSION, loader_sha256  # noqa: E402

D = Path.home() / "workspace" / "_openvad_mig" / "datasets"
LIBRI = D / "librispeech" / "LibriSpeech" / "dev-clean"
MUSAN_MUSIC = D / "musan" / "music"
MUSAN_NOISE = D / "musan-noise-extract" / "musan" / "noise"

FRAME = 256
SR = 16000
ACT_REL = 0.25
ACT_MIN_RUN = 3
ACT_MERGE_GAP = 5
MIX_LEAD_S = 2.0
MIX_TAIL_S = 2.0
SNRS = (20.0, 10.0, 5.0, 0.0)
SALT5 = "open-vad-rtl-phase5"
SALT104 = "open-vad-rtl-phase10b.4"


def stable_hash(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest(), 16)


def split_of5(key: str) -> int:
    return stable_hash(SALT5 + key) % 2


def hkey(tag: str, name: str) -> str:
    return hashlib.sha256(f"{SALT104}:{tag}:{name}".encode()).hexdigest()


def norm_stem(tok: str) -> str:
    t = tok
    if t.startswith("musan_"):
        t = t[len("musan_"):]
    t = t.removesuffix(".npy")
    if t.startswith("music_"):
        t = t[len("music_"):]
    if t.startswith("noise_"):
        t = t[len("noise_"):]
    return t


def derive_activity(x: np.ndarray):
    """Utterance-relative activity labels (NOTE: a corrected copy run directly on true audio;
    the old derivation operated on corrupted samples)."""
    n = len(x) // FRAME
    r = np.sqrt((x[: n * FRAME].reshape(n, FRAME).astype(np.float64) ** 2).mean(axis=1)) if n else np.zeros(0)
    info = {"frames": int(len(r)), "degenerate_all_one": False, "degenerate_all_zero": False,
            "n_activity_segments": 0, "raw_active_fraction": 0.0}
    if len(r) == 0:
        info["degenerate_all_zero"] = True
        return np.zeros(0, dtype=np.uint8), info
    med = float(np.median(r))
    act = r >= ACT_REL * med if med > 0 else r > 0
    info["raw_active_fraction"] = round(float(np.mean(act)), 4)
    a = act.copy()
    idx, nn = 0, len(a)
    runs = []
    while idx < nn:
        if a[idx]:
            j = idx
            while j < nn and a[j]:
                j += 1
            runs.append((idx, j)); idx = j
        else:
            idx += 1
    merged = []
    for rr in runs:
        if merged and rr[0] - merged[-1][1] <= ACT_MERGE_GAP:
            merged[-1] = (merged[-1][0], rr[1])
        else:
            merged.append(list(rr))
    b = np.zeros(nn, dtype=bool)
    for x0, x1 in merged:
        if x1 - x0 >= ACT_MIN_RUN:
            b[x0:x1] = True
    info["n_activity_segments"] = int(sum(1 for i in range(nn) if b[i] and (i == 0 or not b[i - 1])))
    if not b.any():
        info["degenerate_all_zero"] = True
    if b.all():
        info["degenerate_all_one"] = True
    return b.astype(np.uint8), info


def rel(p: Path) -> str:
    return str(p.relative_to(D))


def save_npy_sha(path: Path, arr: np.ndarray) -> str:
    buf = io.BytesIO()
    np.save(buf, arr)
    data = buf.getvalue()
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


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


def build_corpus(name: str, out_dir: Path, version_id: str,
                 speech: list, music_files: list, noise_files: list,
                 split_clean, split_musan, seed_tag: str, seal: bool) -> dict:
    if out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit(f"REFUSING to overwrite {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: list[dict] = []

    # ---- clean ----
    clean_entries = []
    src_cache = {}
    for spk, f in speech:
        x, sm = load_source(f)
        src_cache[str(f)] = sm
        if len(x) < FRAME * 10:
            continue
        lab, info = derive_activity(x)
        n = len(x) // FRAME
        x = x[: n * FRAME]
        out_name = f"libri_{f.stem}.npy"
        osha = save_npy_sha(out_dir / out_name, x)
        (out_dir / (out_name + ".gt.npy")).write_bytes(lab.tobytes())
        e = {
            "id": f.stem, "source": "librispeech-dev-clean", "gt_kind": "derived-energy-activity",
            "split": split_clean(spk, f), "speaker": spk, "condition": "clean",
            "file": out_name, "samples": int(n * FRAME), "seconds": round(n * FRAME / SR, 3),
            "speech_fraction": round(float(lab.mean()) if len(lab) else 0.0, 4),
            "sha256": osha, "labels": info,
            "label_flags": {"degenerate_all_one": info["degenerate_all_one"],
                            "degenerate_all_zero": info["degenerate_all_zero"]},
            "provenance": {"source_file": rel(f), **sm, "output_dtype": "int16",
                           "loader_version": LOADER_VERSION},
        }
        manifest.append(e)
        clean_entries.append(e)
    print(f"  [{name}] clean: {len(clean_entries)}", flush=True)

    # ---- musan-only ----
    saved: dict[str, list[str]] = {"music": [], "noise": []}
    saved_prov: dict[str, dict] = {}
    for category, files in (("music", music_files), ("noise", noise_files)):
        for f in files:
            x, sm = load_source(f)
            src_cache[str(f)] = sm
            n = len(x) // FRAME
            if n < 10:
                continue
            x = x[: n * FRAME]
            key = f"{category}_{f.stem}"
            out_name = f"musan_{key}.npy"
            osha = save_npy_sha(out_dir / out_name, x)
            (out_dir / (out_name + ".gt.npy")).write_bytes(np.zeros(n, dtype=np.uint8).tobytes())
            saved[category].append(out_name)
            saved_prov[out_name] = {"source_file": rel(f), **sm, "output_dtype": "int16",
                                    "loader_version": LOADER_VERSION}
            manifest.append({
                "id": key, "source": "musan", "gt_kind": "nonspeech-by-dataset",
                "split": split_musan(category, f.stem), "speaker": None,
                "condition": f"{category}-only", "file": out_name,
                "samples": int(n * FRAME), "seconds": round(n * FRAME / SR, 3),
                "speech_fraction": 0.0, "sha256": osha,
                "provenance": saved_prov[out_name],
            })
    print(f"  [{name}] music-only {len(saved['music'])} noise-only {len(saved['noise'])}", flush=True)

    # ---- mixed (constructive 2 s lead/tail, same pool/seed logic as legacy builders) ----
    nondeg = [e for e in clean_entries if not e["label_flags"]["degenerate_all_zero"]]
    mixed = 0
    for e in nondeg:
        x = np.load(out_dir / e["file"])
        speech_lab = np.frombuffer((out_dir / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        lead = (int(MIX_LEAD_S * SR) // FRAME) * FRAME
        tail = (int(MIX_TAIL_S * SR) // FRAME) * FRAME
        for category in ("noise", "music"):
            pool = saved[category]
            for snr in SNRS:
                seed = stable_hash(e["id"] + f"_{seed_tag}_{category}_{snr}")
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
                osha = save_npy_sha(out_dir / out_name, mx)
                (out_dir / (out_name + ".gt.npy")).write_bytes(gt.tobytes())
                manifest.append({
                    "id": key, "source": "librispeech-dev-clean+musan",
                    "gt_kind": "constructed-boundary+derived-energy-activity",
                    "split": e["split"], "speaker": e["speaker"],
                    "condition": f"{category}{int(snr)}", "file": out_name,
                    "samples": int(n * FRAME), "seconds": round(n * FRAME / SR, 3),
                    "speech_fraction": round(float(gt.mean()), 4),
                    "sha256": osha,
                    "mix": {"snr_db": snr, "noise_start": start, "gain": float(gain),
                            "clipped_samples": clipped, "lead_samples": lead,
                            "tail_samples": tail, "speech_offset": lead,
                            "noise_source": nzf},
                    "non_speech_guaranteed": True,
                    "provenance": {"source_file": e["provenance"]["source_file"],
                                   **{k: e["provenance"][k] for k in ("source_sha256", "source_subtype", "sample_rate", "channels")},
                                   "output_dtype": "int16", "loader_version": LOADER_VERSION,
                                   "noise_source_provenance": saved_prov[nzf]},
                })
                mixed += 1
        if mixed % 80 == 0:
            print(f"  [{name}] mixed {mixed}", flush=True)
    print(f"  [{name}] mixed: {mixed}", flush=True)

    with open(out_dir / "manifest.jsonl", "w", encoding="utf-8") as fh:
        for m in manifest:
            fh.write(json.dumps(m, sort_keys=True) + "\n")
    man_sha = hashlib.sha256((out_dir / "manifest.jsonl").read_bytes()).hexdigest()
    (out_dir / "manifest.sha256").write_text(man_sha + "  manifest.jsonl\n", encoding="utf-8")
    version = {
        "dataset_version": version_id,
        "built_utc": "2026-12-25",
        "builder": "analysis/datasets/rebuild_corpora_v3.py",
        "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "loader": {"module": "analysis/datasets/audio_io.py", "version": LOADER_VERSION,
                   "sha256": loader_sha256()},
        "recipe": "v2 recipe (derive_activity + constructive mixed boundaries); recipe parent "
                  "analysis/datasets/prepare_corpus_v2.py (constants identical; loader replaced)",
        "resampler": "none (all sources are native 16 kHz PCM_16 mono)",
        "output_dtype": "int16",
        "constants": {"FRAME": FRAME, "SR": SR, "ACT_REL": ACT_REL, "ACT_MIN_RUN": ACT_MIN_RUN,
                      "ACT_MERGE_GAP": ACT_MERGE_GAP, "MIX_LEAD_S": MIX_LEAD_S,
                      "MIX_TAIL_S": MIX_TAIL_S, "SNRS": list(SNRS), "seed_tag": seed_tag},
        "speakers": sorted(set(e["speaker"] for e in manifest if e.get("speaker"))),
        "entries": len(manifest),
        "n_clean": len(clean_entries),
        "n_music_only": len(saved["music"]), "n_noise_only": len(saved["noise"]),
        "n_mixed": mixed,
        "manifest_sha256": man_sha,
        "sealed": bool(seal),
    }
    (out_dir / "dataset_version.json").write_text(json.dumps(version, indent=2), encoding="utf-8")
    print(f"  [{name}] manifest entries: {len(manifest)} -> {out_dir}  sha={man_sha[:16]}…", flush=True)
    return version, manifest


def verify_objects(name: str, manifest: list, legacy_manifest: Path) -> bool:
    old = [json.loads(l) for l in legacy_manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    oid = {(e["condition"], e["id"]): e for e in old}
    nid = {(e["condition"], e["id"]): e for e in manifest}
    ok = set(oid) == set(nid)
    if not ok:
        print(f"  [{name}] OBJECT SET MISMATCH: missing={len(set(oid)-set(nid))} extra={len(set(nid)-set(oid))}")
    else:
        # mixed: same noise_source / noise_start (same RNG picks), gain may differ (true powers)
        mism = 0
        for k, oe in oid.items():
            if k[0] in ("clean",) or k[0].endswith("-only"):
                continue
            om, nm = oe.get("mix") or {}, nid[k].get("mix") or {}
            if om.get("noise_source") != nm.get("noise_source") or om.get("noise_start") != nm.get("noise_start"):
                mism += 1
        ok = (mism == 0)
        print(f"  [{name}] legacy object-set match: {len(oid)} entries, mixed RNG pick/offset mismatches={mism}")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["v3", "heldout-v1", "dev", "heldout-v2"], default=None)
    args = ap.parse_args()

    all_spk = sorted((p for p in LIBRI.iterdir() if p.is_dir()), key=lambda p: int(p.name))
    flac_by_stem = {f.stem: f for f in LIBRI.rglob("*.flac")}
    music_all = sorted(MUSAN_MUSIC.rglob("*.wav"))
    noise_all = sorted(MUSAN_NOISE.rglob("*.wav"))
    wav_by_stem = {f.stem: f for f in music_all}
    wav_by_stem.update({f.stem: f for f in noise_all})

    # historical used sets from the legacy manifests (identity only; audio is quarantined)
    hist_spk, hist_utt, hist_stems = set(), set(), set()
    for mn in ("prepared/manifest.jsonl", "prepared-v2/manifest.jsonl"):
        s, u, st = parse_manifest(D / mn)
        hist_spk |= s; hist_utt |= u; hist_stems |= st
    ho1_spk, ho1_utt, ho1_stems = parse_manifest(D / "prepared-final/manifest.jsonl")
    used_stems_all = hist_stems | ho1_stems
    used_utt_all = hist_utt | ho1_utt

    results = {}
    ran = []

    if args.only in (None, "v3"):
        # v1/v2 sorted speaker DIRECTORIES by string (Path order), first 20
        speakers = sorted((p for p in LIBRI.iterdir() if p.is_dir()))[:20]
        speech = []
        for sp in speakers:
            got = 0
            for ch in sorted(p for p in sp.iterdir() if p.is_dir()):
                if got >= 4:
                    break
                for flac in sorted(ch.glob("*.flac")):
                    if got >= 4:
                        break
                    speech.append((sp.name, flac)); got += 1
        music_sel = music_all[:200]
        noise_sel = noise_all[:200]
        v, man = build_corpus(
            "v3", D / "prepared-v3", "openvad-v3-historical-v1", speech, music_sel, noise_sel,
            split_clean=lambda spk, f: "dev" if split_of5(spk) == 0 else "test",
            split_musan=lambda cat, stem: "dev" if split_of5(f"{cat}:{stem}") == 0 else "test",
            seed_tag="v2", seal=False)
        results["v3"] = verify_objects("v3", man, D / "prepared-v2/manifest.jsonl")
        ran.append("v3")

    if args.only in (None, "heldout-v1"):
        fresh = [p.name for p in all_spk if p.name not in hist_spk]
        flac_sorted = sorted(LIBRI.rglob("*.flac"), key=lambda x: str(x))
        flac_by_spk_dir: dict[str, list] = {}
        for f in flac_sorted:
            flac_by_spk_dir.setdefault(f.parent.parent.name, []).append(f)
        speech = []
        for spk in fresh:
            got = 0
            for f in flac_by_spk_dir.get(spk, []):
                if f.stem in hist_utt:
                    continue
                speech.append((spk, f)); got += 1
                if got >= 4:
                    break
        mus_rem = [f for f in music_all if f.stem not in hist_stems]
        noi_rem = [f for f in noise_all if f.stem not in hist_stems]
        v, man = build_corpus(
            "heldout-v1", D / "prepared-v3-heldout-v1", "openvad-v3-heldout-v1", speech,
            mus_rem[:100], noi_rem[:100],
            split_clean=lambda spk, f: "heldout-v1",
            split_musan=lambda cat, stem: "heldout-v1",
            seed_tag="final", seal=False)
        results["heldout-v1"] = verify_objects("heldout-v1", man, D / "prepared-final/manifest.jsonl")
        ran.append("heldout-v1")

    if args.only in (None, "dev", "heldout-v2"):
        cand = [p for p in all_spk if p.name not in hist_spk]  # 20 speakers
        utt_by_spk = {}
        for p in cand:
            fl = sorted(p.rglob("*.flac"), key=lambda f: str(f))
            utt_by_spk[p.name] = [f for f in fl if f.stem not in used_utt_all]
        spk_sorted = sorted(utt_by_spk, key=lambda s: hkey("spk", s))
        dev_spk = sorted(spk_sorted[:10], key=int)
        hov2_spk = sorted(spk_sorted[10:], key=int)
        mus_rem = sorted((f for f in music_all if f.stem not in used_stems_all),
                         key=lambda f: hkey("music", f.stem))
        noi_rem = sorted((f for f in noise_all if f.stem not in used_stems_all),
                         key=lambda f: hkey("noise", f.stem))
        dev_music, hov2_music = mus_rem[:100], mus_rem[100:200]
        dev_noise, hov2_noise = noi_rem[:100], noi_rem[100:200]

        def speech_for(spks):
            out = []
            for s in spks:
                out.extend((s, f) for f in utt_by_spk[s][:8])
            return out

        if args.only in (None, "dev"):
            v, man = build_corpus(
                "dev", D / "prepared-v3-dev", "openvad-v3-dev-v1", speech_for(dev_spk),
                dev_music, dev_noise,
                split_clean=lambda spk, f: "dev", split_musan=lambda cat, stem: "dev",
                seed_tag="dev", seal=False)
            results["dev"] = verify_objects("dev", man, D / "prepared-hybrid-dev/manifest.jsonl")
            ran.append("dev")
        if args.only in (None, "heldout-v2"):
            v, man = build_corpus(
                "heldout-v2", D / "prepared-v3-heldout-v2", "openvad-v3-heldout-v2-v1",
                speech_for(hov2_spk), hov2_music, hov2_noise,
                split_clean=lambda spk, f: "heldout-v2", split_musan=lambda cat, stem: "heldout-v2",
                seed_tag="heldout-v2", seal=True)
            results["heldout-v2"] = verify_objects("heldout-v2", man, D / "prepared-holdout-v2/manifest.jsonl")
            seal_doc = {
                "status": "SEALED",
                "dataset_version": "openvad-v3-heldout-v2-v1",
                "sealed_utc": "2026-12-25",
                "manifest_sha256": v["manifest_sha256"],
                "loader": v["loader"],
                "rules": [
                    "DO NOT run baseline/advanced/hybrid evaluation on this dataset in Phase 10B.4R",
                    "DO NOT read/derive any performance metric from it",
                    "DO NOT copy its content into dev or tune on it",
                    "Unseal only after algorithm+params+protocol are frozen AND user authorizes final acceptance",
                ],
            }
            (D / "prepared-v3-heldout-v2" / "SEALED.json").write_text(json.dumps(seal_doc, indent=2), encoding="utf-8")
            ran.append("heldout-v2")

    out = {"built": ran, "object_set_checks": results}
    print("OBJECT_SET_CHECKS:", json.dumps(results))
    if not all(results.values()):
        print("OBJECT_SET_MISMATCH — investigate before trusting rebuilt corpora")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
