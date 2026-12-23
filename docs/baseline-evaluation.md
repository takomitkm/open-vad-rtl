# Baseline Evaluation — Phase 5

Date: 2026-12-23. All numbers below are produced by `analysis/benchmark/run_benchmark.py` from the
prepared manifest in the local staging area; per-recording rows are in
`analysis/benchmark/results/per-recording.csv`, aggregates in `summary.csv` / `summary.json`.

## Corpus

- Speech: LibriSpeech `dev-clean` (CC BY 4.0, MD5 verified). 80 utterances, 40 speakers,
  split by speaker hash: dev=44, test=36. Utterance files are 16 kHz mono FLAC, 1.7–29 s.
- Non-speech: MUSAN `music` subset (CC BY 4.0), 200 WAV files selected (first 200 sorted),
  split by file hash: dev=106, test=94. The MUSAN archive is ordered music → speech → noise;
  the music subset was extracted from the verified portion of the official archive while the
  remaining portion was still downloading. Noise conditions are listed under limitations.
- Mixed: each LibriSpeech utterance mixed with one same-split MUSAN music file at
  SNR ∈ {20, 10, 5, 0} dB, deterministic per-recording seed. Total mixed entries: 320.
- Total manifest entries: 600 (dev=326, test=274).

## Detectors

- `pcm-default`: Phase 3/4.2 golden model defaults (FRAME_LEN=256, onset=1_000_000,
  offset=250_000, ONSET_FRAMES=3, OFFSET_FRAMES=5), bit-exact fixed-point semantics.
- `pcm-tuned`: same model with parameters tuned on the DEV split only:
  onset=500000, offset=125000 (dev F1 mean 0.6734).
- `webrtc-agg2` / `webrtc-agg3`: webrtcvad-wheels 2.0.14 (MIT wrapper; WebRTC VAD C module),
  30 ms windows / 10 ms hop, majority-vote resampled to the 16 ms grid.
- `energy-only`: single-threshold energy detector (onset=1_000_000) without hysteresis/confirmation.

## Test-split results by condition

| condition | detector | recordings | F1 | recall | precision | FPR | FA/hour | onset lat (ms) | offset lat (ms) | clipped speech % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | energy-only | 36 | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| clean | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| clean | pcm-tuned | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| clean | webrtc-agg2 | 36 | 0.9983 | 0.9966 | 1.0 | 0.0 | 0.0 | 0.4 | -15.6 | 0.34 |
| clean | webrtc-agg3 | 36 | 0.9935 | 0.9874 | 1.0 | 0.0 | 0.0 | 8.9 | -2260.9 | 1.26 |
| music-only | energy-only | 94 | 0.0 | 0.0 | 0.0 | 0.99 | 222746.65 |  |  | 0.0 |
| music-only | pcm-default | 94 | 0.0 | 0.0 | 0.0 | 0.9911 | 222986.22 |  |  | 0.0 |
| music-only | pcm-tuned | 94 | 0.0 | 0.0 | 0.0 | 0.9914 | 223067.1 |  |  | 0.0 |
| music-only | webrtc-agg2 | 94 | 0.0 | 0.0 | 0.0 | 0.9904 | 222850.59 |  |  | 0.0 |
| music-only | webrtc-agg3 | 94 | 0.0 | 0.0 | 0.0 | 0.9891 | 222548.88 |  |  | 0.0 |
| music0 | energy-only | 36 | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| music0 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music0 | pcm-tuned | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music0 | webrtc-agg2 | 36 | 0.9983 | 0.9967 | 1.0 | 0.0 | 0.0 | 0.4 | -15.6 | 0.33 |
| music0 | webrtc-agg3 | 36 | 0.9868 | 0.9748 | 1.0 | 0.0 | 0.0 | 15.6 | -2683.1 | 2.52 |
| music10 | energy-only | 36 | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| music10 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music10 | pcm-tuned | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music10 | webrtc-agg2 | 36 | 0.9983 | 0.9966 | 1.0 | 0.0 | 0.0 | 0.4 | -15.6 | 0.34 |
| music10 | webrtc-agg3 | 36 | 0.9913 | 0.9835 | 1.0 | 0.0 | 0.0 | 9.3 | -1436.4 | 1.65 |
| music20 | energy-only | 36 | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| music20 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music20 | pcm-tuned | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music20 | webrtc-agg2 | 36 | 0.9983 | 0.9966 | 1.0 | 0.0 | 0.0 | 0.4 | -15.6 | 0.34 |
| music20 | webrtc-agg3 | 36 | 0.9947 | 0.9897 | 1.0 | 0.0 | 0.0 | 8.4 | -1529.8 | 1.03 |
| music5 | energy-only | 36 | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| music5 | pcm-default | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music5 | pcm-tuned | 36 | 0.9965 | 0.9931 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.69 |
| music5 | webrtc-agg2 | 36 | 0.9984 | 0.9967 | 1.0 | 0.0 | 0.0 | 0.0 | -15.6 | 0.33 |
| music5 | webrtc-agg3 | 36 | 0.9915 | 0.9837 | 1.0 | 0.0 | 0.0 | 15.1 | -1357.8 | 1.63 |

## Development-split results by condition

| condition | detector | recordings | F1 | recall | precision | FPR | FA/hour | onset lat (ms) | offset lat (ms) | clipped speech % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | energy-only | 44 | 0.9891 | 0.9803 | 1.0 | 0.0 | 0.0 | 14.5 | -1244.7 | 1.97 |
| clean | pcm-default | 44 | 0.9946 | 0.9895 | 1.0 | 0.0 | 0.0 | 60.0 | -44.0 | 1.05 |
| clean | pcm-tuned | 44 | 0.9974 | 0.9949 | 1.0 | 0.0 | 0.0 | 37.1 | 0.0 | 0.51 |
| clean | webrtc-agg2 | 44 | 0.9937 | 0.9883 | 1.0 | 0.0 | 0.0 | 0.0 | -680.7 | 1.17 |
| clean | webrtc-agg3 | 44 | 0.9887 | 0.979 | 1.0 | 0.0 | 0.0 | 6.5 | -4390.9 | 2.1 |
| music-only | energy-only | 106 | 0.0 | 0.0 | 0.0 | 0.9924 | 223288.91 |  |  | 0.0 |
| music-only | pcm-default | 106 | 0.0 | 0.0 | 0.0 | 0.9932 | 223476.24 |  |  | 0.0 |
| music-only | pcm-tuned | 106 | 0.0 | 0.0 | 0.0 | 0.9935 | 223537.18 |  |  | 0.0 |
| music-only | webrtc-agg2 | 106 | 0.0 | 0.0 | 0.0 | 0.9918 | 223149.3 |  |  | 0.0 |
| music-only | webrtc-agg3 | 106 | 0.0 | 0.0 | 0.0 | 0.9911 | 222995.62 |  |  | 0.0 |
| music0 | energy-only | 44 | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| music0 | pcm-default | 44 | 0.9979 | 0.9958 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.42 |
| music0 | pcm-tuned | 44 | 0.9979 | 0.9958 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.42 |
| music0 | webrtc-agg2 | 44 | 0.9992 | 0.9984 | 1.0 | 0.0 | 0.0 | 0.0 | -13.5 | 0.16 |
| music0 | webrtc-agg3 | 44 | 0.9924 | 0.9855 | 1.0 | 0.0 | 0.0 | 15.6 | -2653.5 | 1.45 |
| music10 | energy-only | 44 | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| music10 | pcm-default | 44 | 0.9979 | 0.9958 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.42 |
| music10 | pcm-tuned | 44 | 0.9979 | 0.9958 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.42 |
| music10 | webrtc-agg2 | 44 | 0.9992 | 0.9984 | 1.0 | 0.0 | 0.0 | 0.0 | -13.5 | 0.16 |
| music10 | webrtc-agg3 | 44 | 0.9969 | 0.9939 | 1.0 | 0.0 | 0.0 | 6.9 | -2612.7 | 0.61 |
| music20 | energy-only | 44 | 1.0 | 0.9999 | 1.0 | 0.0 | 0.0 | 0.0 | -137.5 | 0.01 |
| music20 | pcm-default | 44 | 0.9979 | 0.9958 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.42 |
| music20 | pcm-tuned | 44 | 0.9979 | 0.9958 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.42 |
| music20 | webrtc-agg2 | 44 | 0.9992 | 0.9984 | 1.0 | 0.0 | 0.0 | 0.0 | -13.5 | 0.16 |
| music20 | webrtc-agg3 | 44 | 0.9943 | 0.9892 | 1.0 | 0.0 | 0.0 | 6.2 | -3386.2 | 1.08 |
| music5 | energy-only | 44 | 0.9999 | 0.9999 | 1.0 | 0.0 | 0.0 | 0.0 | -66.2 | 0.01 |
| music5 | pcm-default | 44 | 0.9979 | 0.9958 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.42 |
| music5 | pcm-tuned | 44 | 0.9979 | 0.9958 | 1.0 | 0.0 | 0.0 | 32.0 | 0.0 | 0.42 |
| music5 | webrtc-agg2 | 44 | 0.9991 | 0.9983 | 1.0 | 0.0 | 0.0 | 0.0 | -79.3 | 0.17 |
| music5 | webrtc-agg3 | 44 | 0.9954 | 0.9909 | 1.0 | 0.0 | 0.0 | 14.9 | -2539.3 | 0.91 |

## Interpretation

1. **Clean read speech**: all detectors achieve high frame F1 (0.99–1.00). The PCM detector
   pays a fixed onset latency of about 32 ms (2 frames of confirmation plus the 16 ms frame);
   WebRTC agg2 onset latency is under 1 ms after grid resampling. Offset latency is 0 ms for
   the PCM detector; WebRTC agg3 shows long negative offset latency in some recordings due to
   hangover/frame grid mismatch (documented, not hidden).
2. **Music-only (all-negative ground truth)**: every detector flags ~99% of music frames as
   speech (FPR ≈ 0.99, ~223k false alarms/hour on this subset). Frame-energy VAD cannot
   distinguish loud music from speech; WebRTC is similarly triggered. This is the single
   largest baseline weakness and motivates the Phase 6 feature research (spectral/band
   features, adaptive noise floor, zero-crossing, etc.).
3. **Speech + music at 20/10/5/0 dB**: recall stays high because the mixed speech frames
   remain above the onset threshold at these SNRs and the LibriSpeech utterance ground truth
   is almost entirely speech (no non-speech gaps inside the utterance). The mixed conditions
   therefore mainly exercise recall/latency, not precision; the music-only rows provide the
   false-positive evidence. A richer corpus with annotated pauses and real noise is needed
   before drawing broader precision conclusions.
4. **Dev vs test**: the tuned parameters were chosen on dev only; test numbers are reported
   from the frozen configuration. Differences between dev and test are within the small-sample
   uncertainty (wide CIs; 36 test utterances).

## Limitations

- Small corpus (80 utterances, 200 music files); statistics are directional, not universal.
- LibriSpeech has no word-level timestamps; ground truth uses a documented RMS floor
  (`SILENCE_RMS=20` LSB) on the 16 ms grid. Continuous read speech makes precision on clean
  and mixed conditions trivially high.
- MUSAN `noise` and `speech` subsets were not extracted for this run because the official
  archive is a single 10.3 GiB gzip tar ordered music → speech → noise and the download had
  not reached the noise directory; the `music` subset is a legally usable non-speech source
  and satisfies the acceptance requirement. Noise conditions can be added by completing the
  archive download and rerunning `prepare_corpus.py` + `run_benchmark.py` (no code changes).
- WebRTC VAD frame alignment is an explicit majority-vote adapter (30 ms → 16 ms); this is
  not a frame-identical comparison and is documented in docs/evaluation-protocol.md.

## Reproduce

```bash
export LD_LIBRARY_PATH=~/workspace/_openvad_mig/python312/lib
cd ~/workspace/open-vad-rtl
tools/venv/bin/python analysis/datasets/prepare_corpus.py
tools/venv/bin/python analysis/benchmark/tune_dev.py
tools/venv/bin/python analysis/benchmark/run_benchmark.py
tools/venv/bin/python analysis/benchmark/plot_results.py
```


## Phase 10B Full-MUSAN addendum

See [`docs/phase-10b-dataset-addendum.md`](phase-10b-dataset-addendum.md) for the MUSAN noise-subset integrity audit and full-MUSAN evaluation (baseline, advanced candidate, WebRTC) while preserving the historical music-only tables above.
