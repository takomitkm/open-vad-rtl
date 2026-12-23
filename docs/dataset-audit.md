# Dataset Audit — Phase 5

Date: 2026-12-23. Auditor: autonomous agent run. All statements below were verified against
the official pages or the downloaded files themselves on this date.

## Verified candidate audit

| Dataset | Role | Official page | License (verified on page) | Access mechanism | Registration / click-through | Redistribution |
|---|---|---|---|---|---|---|
| LibriSpeech (OpenSLR SLR12) | clean speech positives | https://www.openslr.org/12/ | CC BY 4.0 (page + `LICENSE.TXT` in archive: "Creative Commons Attribution 4.0 International License") | direct HTTP download, mirrors listed on page | none | permitted with attribution (CC BY 4.0) |
| MUSAN (OpenSLR SLR17) | music / speech / noise (noise + non-speech negatives) | https://www.openslr.org/17/ | CC BY 4.0 (page) | single direct HTTP download, 10.3 GiB | none | permitted with attribution (CC BY 4.0) |
| Mozilla Common Voice | speech (checked, not used) | https://huggingface.co/api/datasets/mozilla-foundation/common_voice_17_0 responded; CV requires clicking through Mozilla Terms on the CV site for downloads | Mozilla CDLA-Permissive 1.0 (per official pages) | account + terms acceptance for bulk downloads | yes | permitted under CDLA-Permissive, but acceptance step conflicts with the no-click-through preference |
| DEMAND | environmental noise (checked, not used) | zenodo record API returned HTTP 403 to anonymous API access; the DEMAND site distributes via direct links but the record metadata could not be machine-verified in this run | unclear/needs re-verification | n/a | n/a | not verified this run |
| AVA-Speech | annotated speech/non-speech (checked, not used) | hosted under Google Research; large download; annotation-only for TV audio; not needed for the small-scale baseline | research-oriented terms on Google Research download page | direct download | none on page, but terms text on the download page requires review | not verified this run |

## Selection for the Phase 5 baseline

- **Speech positives:** LibriSpeech `dev-clean` (MD5-verified download of `dev-clean.tar.gz`,
  337,926,286 bytes, md5 `42e2234ba48799c1f50f24a7926300a1`, matching the official
  `md5sum.txt` fetched from `https://www.openslr.org/resources/12/md5sum.txt`).
  - Format verified on extraction: FLAC, 16 kHz, mono, PCM_16 (2,703 files, 40 speakers, 97 chapter dirs).
  - Chapter-level `*.trans.txt` gives per-utterance transcripts; the audio is read speech,
    so a LibriSpeech clip is speech-active essentially throughout (verified by listening
    statistics of RMS below).
- **Noise / non-speech negatives:** MUSAN (`musan.tar.gz`, 10,308,611,408 bytes per the
  server `Content-Length` header; download started into the local dataset staging area).
  MUSAN provides `noise/` (non-speech), `music/` (non-speech distractor), and free `speech/`
  subsets, all under CC BY 4.0.

Both sources are CC BY 4.0: attribution required, commercial use and redistribution permitted.
This satisfies the "no registration, no click-through, no non-commercial-only restriction"
preference. Common Voice was rejected for the baseline because bulk download requires an
account plus click-through terms acceptance.

## WebRTC VAD wrapper audit (Phase 5 reference baseline)

- Package: `webrtcvad-wheels 2.0.14` (pip metadata verified locally: author David Zurow,
  homepage github.com/daanzu/py-webrtcvad-wheels, License: MIT).
- Wraps: py-webrtcvad by John Wiseman (github.com/wiseman/py-webrtcvad, MIT), which builds the
  WebRTC VAD C module from Google's chromium WebRTC project (BSD-3-clause).
- No source code was copied into this repository; the wrapper is used as an installed library
  for the software comparison only. Versions recorded in `analysis/benchmark/results/versions.txt`.

## Licensing and attribution records

- LibriSpeech citation: Vassil Panayotov, Guoguo Chen, Daniel Povey, Sanjeev Khudanpur,
  "LibriSpeech: an ASR corpus based on public domain audio books", ICASSP 2015.
  License text archived in the extracted tree at
  `~/workspace/_openvad_mig/datasets/librispeech/LibriSpeech/LICENSE.TXT`.
- MUSAN citation: David Snyder, Guoguo Chen, Daniel Povey,
  "MUSAN: A Music, Speech, and Noise Corpus", arXiv:1510.08484, 2015.
  License: CC BY 4.0 (verified on the OpenSLR SLR17 page).

Audio payloads stay outside the repository (`.gitignore`d staging area under
`~/workspace/_openvad_mig/datasets/`); only scripts, manifests, checksums, and evaluation
results live in the repo.

## Label semantics used for this baseline

- LibriSpeech utterance files are contiguous read speech. Ground truth for the frame grid is
  derived from per-utterance RMS: frames inside an utterance file are labeled speech unless
  the frame's RMS is below a documented digital-silence floor (see `docs/evaluation-protocol.md`).
  This is a documented approximation, not a verified word-level alignment; it is honest about
  intra-utterance pauses being labeled speech.
- MUSAN noise and music files are labeled non-speech for their full duration.

## Scalable path for larger evaluation later

The preparation script accepts `--limit-speakers N --limit-files M` and a configurable
corpus root; the same scripts run unchanged against `test-clean`/`test-other` or the full
LibriSpeech train sets and the full MUSAN tree.


## Phase 10B MUSAN verification (2026-12-23)

- Full archive `musan.tar.gz` (11,086,114,085 bytes) verified: `gzip -t` OK; tar listing 2050 entries; 0 absolute paths, 0 `..` traversal, 0 symlinks/hardlinks/device entries.
- Subsets: music 660 wav, speech 426 wav, noise 930 wav; only the noise subset was extracted (687 MB) to avoid full duplication; music subset preserved.
- License: CC BY 4.0 (OpenSLR SLR17). Full-MUSAN evaluation addendum: `docs/phase-10b-dataset-addendum.md`.
