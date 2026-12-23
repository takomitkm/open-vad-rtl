#!/usr/bin/env python3
"""Phase 9 endpoint/host ring-buffer tests (standalone, no pytest dependency)."""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "analysis" / "endpoint"))
sys.path.insert(0, str(REPO / "model"))
from endpoint_model import HostEndpoint  # noqa: E402
from candidate_vad import CandidateVad, FRAME_LEN  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared"
fails = 0

def check(name, cond):
    global fails
    print(("OK  " if cond else "FAIL"), name)
    if not cond:
        fails += 1

# 1. basic pre/post-roll timing
h = HostEndpoint(capacity=1000, pre_roll=10, post_roll=5)
for i in range(50):
    h.write(i)
h.on_speech_start()
for i in range(50, 150):
    h.write(i)
h.on_speech_end()
for i in range(150, 156):
    h.write(i)
check("basic one segment", len(h.segments) == 1)
s = h.segments[0]
check("basic start=40", s.start == 40 and s.end == 155 and not s.clipped_start)
check("basic samples exact", s.samples == list(range(40, 155)))

# 2. ring wrap (capacity 64, segment 45 samples)
h = HostEndpoint(capacity=64, pre_roll=10, post_roll=5)
for i in range(150):
    h.write(i)
h.on_speech_start()          # start=140
for i in range(150, 180):
    h.write(i)
h.on_speech_end()            # end=185
for i in range(180, 186):
    h.write(i)
s = h.segments[0]
check("wrap segment", s.start == 140 and s.end == 185 and s.samples == list(range(140, 185)))
check("wrap occurred", h.wraps > 0)

# 3. overflow / clipping
h = HostEndpoint(capacity=32, pre_roll=10, post_roll=5)
for i in range(50):
    h.write(i)
h.on_speech_start()          # start=40
for i in range(50, 100):
    h.write(i)
h.on_speech_end()            # end=105
for i in range(100, 106):
    h.write(i)
s = h.segments[0]
check("overflow clipped", s.clipped_start and s.dropped_samples == 33 and s.start == 73 and len(s.samples) == 32)
check("overrun counted", h.overruns == 1)

# 4. zero post-roll emits immediately
h = HostEndpoint(capacity=64, pre_roll=4, post_roll=0)
for i in range(10):
    h.write(i)
h.on_speech_start(); h.on_speech_end()
check("zero post-roll immediate", len(h.segments) == 1 and h.segments[0].end == 10)

# 5. real audio: candidate VAD events -> host segments
manifest = STAGING / "manifest.jsonl"
if manifest.exists():
    entries = [json.loads(l) for l in manifest.read_text().splitlines() if l.strip()]
    clean = [e for e in entries if e["split"] == "test" and e["condition"] == "clean"]
    if clean:
        e = clean[0]
        x = np.load(STAGING / e["file"])
        x = np.concatenate([x, np.zeros(16000, dtype=x.dtype)])  # trailing silence to trigger offset
        h = HostEndpoint(capacity=1000000, pre_roll=4800, post_roll=3200)
        m = CandidateVad()
        n_frames = len(x) // FRAME_LEN
        for fi in range(n_frames):
            frame = [int(v) for v in x[fi * FRAME_LEN:(fi + 1) * FRAME_LEN]]
            for v in frame:
                h.write(v)
            r = m.process_frame(frame)
            if r.speech_start:
                h.on_speech_start()
            if r.speech_end:
                h.on_speech_end()
        check("real audio produced segment", len(h.segments) >= 1)
        if h.segments:
            seg = h.segments[0]
            # verify emitted samples equal source slice
            expected = [int(v) for v in x[seg.start:seg.end]]
            check("real audio segment exact slice", seg.samples == expected)
            print(f"  segment: {seg.start}..{seg.end} samples ({len(seg.samples)/16000:.3f}s) clipped={seg.clipped_start}")

print("endpoint_tests failing=", fails)
sys.exit(1 if fails else 0)
