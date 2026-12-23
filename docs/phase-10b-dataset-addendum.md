# Phase 10B — Full-MUSAN Evaluation Addendum

Date: 2026-12-23. Addendum to `docs/baseline-evaluation.md` (Phase 5). Historical
music-only results in `analysis/benchmark/results/` are preserved untouched; this addendum
uses `analysis/benchmark/results-full/` with the same protocol and splits extended by the
MUSAN `noise` subset.

## MUSAN archive verification and extraction

- Archive: `~/workspace/_openvad_mig/datasets/musan.tar.gz`, size 11,086,114,085 bytes
  (matches server Content-Length); made read-only (`chmod 444`).
- `gzip -t`: **OK** (exit 0).
- `tar -tzf` listing: **2050 entries**, all under `musan/`; **0 absolute paths**,
  **0 `..` traversal entries**, **0 symlink/hardlink/device entries** (verbose listing audit).
- Subsets in archive: `musan/music/` 660 wav (678 entries), `musan/speech/` 426 wav
  (433 entries), `musan/noise/` 930 wav (937 entries), plus `musan/README`.
- Extracted only the required noise subset: `~/workspace/_openvad_mig/datasets/musan-noise-extract/musan/noise/`
  → **930 wav, 687 MB**. Existing music subset (660 wav) was preserved and reused; full archive
  was not extracted/duplicated.
- License: MUSAN CC BY 4.0 (verified on OpenSLR SLR17 page; attribution Snyder/Chen/Povey 2015).
- Integrity result: archive and extraction safe; no corruption detected.

## Evaluation update (same protocol, extended splits)

- Corpus manifest: 1120 entries (dev=611, test=509): 80 clean LibriSpeech, 200 music,
  200 noise, 640 mixed (speech + music/noise at 20/10/5/0 dB). Same speaker/file-hash split
  policy as Phase 5; no test-split tuning; frozen Phase 6 parameters unchanged.
- Detectors: `pcm-default` (baseline), `candidate-fixed` (advanced Phase 6/7 candidate),
  `webrtc-agg2` (reference). All evaluated on the identical 16 ms grid and metrics.
- Historical music-only results remain in `analysis/benchmark/results/`; full-MUSAN
  results are in `analysis/benchmark/results-full/`.

## TEST split results — noise conditions

| Condition | Detector | Recordings | F1 | Recall | Precision | FPR | FA/hour | Onset ms | Offset ms | Clipped % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| clean | candidate-fixed | 36 | 0.9912 | 0.9841 | 1.0 | 0.0 | 0.0 | 36.4 | -476.9 | 1.59 |
| clean | webrtc-agg2 | 36 | 0.9983 | 0.9966 | 1.0 | 0.0 | 0.0 | 0.4 | -15.6 | 0.34 |
| noise-only | pcm-default | 91 | 0.0 | 0.0 | 0.0 | 0.9617 | 216381.18 |  |  | 0.0 |
| noise-only | candidate-fixed | 91 | 0.0 | 0.0 | 0.0 | 0.5119 | 115188.55 |  |  | 0.0 |
| noise-only | webrtc-agg2 | 91 | 0.0 | 0.0 | 0.0 | 0.9631 | 216689.49 |  |  | 0.0 |
| noise20 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| noise20 | candidate-fixed | 36 | 0.9907 | 0.9832 | 1.0 | 0.0 | 0.0 | 36.4 | -478.2 | 1.68 |
| noise20 | webrtc-agg2 | 36 | 0.9984 | 0.9967 | 1.0 | 0.0 | 0.0 | 0.0 | -15.6 | 0.33 |
| noise10 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| noise10 | candidate-fixed | 36 | 0.9911 | 0.984 | 1.0 | 0.0 | 0.0 | 37.8 | -274.7 | 1.6 |
| noise10 | webrtc-agg2 | 36 | 0.9984 | 0.9967 | 1.0 | 0.0 | 0.0 | 0.0 | -15.6 | 0.33 |
| noise5 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| noise5 | candidate-fixed | 36 | 0.9827 | 0.9693 | 1.0 | 0.0 | 0.0 | 63.6 | -673.3 | 3.07 |
| noise5 | webrtc-agg2 | 36 | 0.9984 | 0.9967 | 1.0 | 0.0 | 0.0 | 0.0 | -15.6 | 0.33 |
| noise0 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| noise0 | candidate-fixed | 36 | 0.9466 | 0.9178 | 1.0 | 0.0 | 0.0 | 162.2 | -1765.3 | 8.22 |
| noise0 | webrtc-agg2 | 36 | 0.9983 | 0.9966 | 1.0 | 0.0 | 0.0 | 0.4 | -15.6 | 0.34 |
| music-only | pcm-default | 94 | 0.0 | 0.0 | 0.0 | 0.9911 | 222986.22 |  |  | 0.0 |
| music-only | candidate-fixed | 94 | 0.0 | 0.0 | 0.0 | 0.0784 | 17636.56 |  |  | 0.0 |
| music-only | webrtc-agg2 | 94 | 0.0 | 0.0 | 0.0 | 0.9904 | 222850.59 |  |  | 0.0 |
| music20 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music20 | candidate-fixed | 36 | 0.9912 | 0.9842 | 1.0 | 0.0 | 0.0 | 36.4 | -476.9 | 1.58 |
| music20 | webrtc-agg2 | 36 | 0.9983 | 0.9966 | 1.0 | 0.0 | 0.0 | 0.4 | -15.6 | 0.34 |
| music10 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music10 | candidate-fixed | 36 | 0.9881 | 0.9789 | 1.0 | 0.0 | 0.0 | 46.7 | -480.4 | 2.11 |
| music10 | webrtc-agg2 | 36 | 0.9983 | 0.9966 | 1.0 | 0.0 | 0.0 | 0.4 | -15.6 | 0.34 |
| music5 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music5 | candidate-fixed | 36 | 0.9773 | 0.9619 | 1.0 | 0.0 | 0.0 | 52.0 | -1045.8 | 3.81 |
| music5 | webrtc-agg2 | 36 | 0.9984 | 0.9967 | 1.0 | 0.0 | 0.0 | 0.0 | -15.6 | 0.33 |
| music0 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music0 | candidate-fixed | 36 | 0.8705 | 0.8101 | 1.0 | 0.0 | 0.0 | 172.4 | -3999.1 | 18.99 |
| music0 | webrtc-agg2 | 36 | 0.9983 | 0.9967 | 1.0 | 0.0 | 0.0 | 0.4 | -15.6 | 0.33 |

## Key observations (measured, test split)

- **Noise-only false positives**: baseline PCM FPR 0.9617 (216,381 FA/h); advanced candidate
  FPR 0.5119 (115,189 FA/h, ~47% relative reduction); WebRTC agg2 FPR 0.9631 (216,689 FA/h).
- **Mixed speech+noise**: baseline F1 0.9965 at 20/10/5/0 dB (recall 0.9931, precision 1.0);
  advanced candidate F1 0.9907 / 0.9911 / 0.9827 / 0.9466 at 20/10/5/0 dB; WebRTC 0.9984.
- **Music-only** (historical, same protocol): baseline FPR 0.9911 vs candidate 0.0784;
  preserved in `analysis/benchmark/results/` and unchanged.
- Precision is 1.0 on clean/mixed conditions because LibriSpeech utterances are nearly all
  speech frames; false-positive behavior is measured by noise-only/music-only rows.
- Conclusion: advanced candidate is not declared the final algorithm from music-only results;
  with noise data it still reduces false alarms on noise-only at the cost of low-SNR recall.
  Small subset (200 files/category) remains a limitation.

## Artifacts

- `analysis/benchmark/run_benchmark_full.py` (evaluation addendum script)
- `analysis/benchmark/results-full/summary.csv`, `summary.json`, `per-recording.csv`
- `analysis/datasets/manifests/manifest-full.jsonl`, `manifest-full.sha256`
- `log/phase-10b/full-benchmark.log`
