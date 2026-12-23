#!/usr/bin/env python3
"""Measure CIC frequency response (theoretical + SDM empirical) for pdm_frontend."""
from __future__ import annotations
import math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model"))
from pdm_cic_model import PdmCicModel, first_order_sdm

R, N = 128, 3
FS_PDM = 2_048_000.0
FS_PCM = FS_PDM / R

def theory_db(f):
    x = math.pi * f * R / FS_PDM
    y = math.pi * f / FS_PDM
    mag = (abs(math.sin(x) / (R * math.sin(y))) if abs(math.sin(y)) > 1e-15 else 1.0) ** N
    return 20 * math.log10(max(mag, 1e-15))

print("theoretical CIC response (R=128, N=3, f_pdm=2.048MHz, f_pcm=16kHz):")
for f in (0, 500, 1000, 2000, 3400, 4000, 6000, 8000, 10000, 12000, 15000, 16000):
    print(f"  {f:5d} Hz: {theory_db(f):7.2f} dB")

# Empirical: SDM sine at 1 kHz and 4 kHz, measure output RMS relative to DC full-scale
print("empirical SDM output (after settling):")
for f in (1000, 4000, 8000):
    n = 64
    xs = [0.8 * math.sin(2 * math.pi * f * k / FS_PCM) for k in range(n)]
    bits = first_order_sdm(xs, bit_rate=R)
    m = PdmCicModel(R, N)
    out = [s for _, s in m.run(bits)]
    out = out[8:]  # drop settling
    rms = float(np.sqrt(np.mean(np.square(out)))) if out else 0.0
    # theoretical RMS for amplitude 0.8*32767*|H(f)|: full-scale sine amp 0.8
    expected = 0.8 * 32767 * (10 ** (theory_db(f) / 20)) / math.sqrt(2)
    print(f"  {f:5d} Hz: rms={rms:8.1f} expected~{expected:8.1f} ratio={rms/expected if expected else 0:.3f}")
