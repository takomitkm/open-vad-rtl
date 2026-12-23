"""Bit-exact Python reference for rtl/pdm_frontend.sv (CIC decimator, Phase 8).

Fixed-point contract:
  - input bit maps 1 -> +1, 0 -> -1 (2-bit signed)
  - CIC_ORDER integrators at pdm_clk rate, signed width CIC_W = 2 + CIC_ORDER*log2(DECIM_RATIO)
  - decimation counter 0..DECIM_RATIO-1; comb section (M=1) runs at decimation instants
    using the post-update integrator value; comb delays store the pre-difference values
  - output scaled by arithmetic right shift SHIFT = CIC_ORDER*log2(R) - (PCM_W-1)
    and saturated to signed PCM_W
  - startup: the first CIC_ORDER decimated outputs are suppressed (pcm_valid low);
    pcm_valid pulses for every later decimated output (one pdm_clk cycle)
"""
from __future__ import annotations


class PdmCicModel:
    def __init__(self, decim_ratio: int = 128, cic_order: int = 3, pcm_w: int = 16) -> None:
        if decim_ratio < 32 or (decim_ratio & (decim_ratio - 1)) != 0:
            raise ValueError("CHECKFAIL_PDM_DECIM_RATIO: decim_ratio must be a power of two >= 32")
        if not (1 <= cic_order <= 4):
            raise ValueError("CHECKFAIL_PDM_CIC_ORDER: cic_order must be 1..4")
        if pcm_w != 16:
            raise ValueError("CHECKFAIL_PDM_PCM_W: pcm_w must be 16")
        self.decim_ratio = decim_ratio
        self.cic_order = cic_order
        self.pcm_w = pcm_w
        self.rlog2 = decim_ratio.bit_length() - 1
        self.cic_w = 2 + cic_order * self.rlog2
        self.shift = cic_order * self.rlog2 - (pcm_w - 1)
        if self.shift < 0:
            raise ValueError("CHECKFAIL_PDM_SHIFT: negative output shift")
        self._integ = [0] * cic_order
        self._comb_delay = [0] * cic_order
        self._cnt = 0
        self._out_count = 0

    def push(self, bit: int) -> tuple[bool, int | None]:
        """Advance one pdm_clk edge. Returns (pcm_valid, pcm_sample or None)."""
        in_s = 1 if bit else -1
        int_next = [0] * self.cic_order
        int_next[0] = self._integ[0] + in_s
        for i in range(1, self.cic_order):
            int_next[i] = self._integ[i] + int_next[i - 1]
        self._integ = int_next
        valid = False
        sample = None
        if self._cnt == self.decim_ratio - 1:
            self._cnt = 0
            comb_in = [0] * self.cic_order
            comb_out = [0] * self.cic_order
            comb_in[0] = int_next[self.cic_order - 1]
            for i in range(self.cic_order):
                comb_out[i] = comb_in[i] - self._comb_delay[i]
                if i < self.cic_order - 1:
                    comb_in[i + 1] = comb_out[i]
            self._comb_delay = comb_in[:]
            if self._out_count >= self.cic_order:
                scaled = comb_out[self.cic_order - 1] >> self.shift
                lo = -(1 << (self.pcm_w - 1))
                hi = (1 << (self.pcm_w - 1)) - 1
                sample = max(lo, min(hi, scaled))
                valid = True
            if self._out_count < 15:
                self._out_count += 1
        else:
            self._cnt += 1
        return valid, sample

    def run(self, bits: list[int]) -> list[tuple[int, int]]:
        """Return (index, sample) for every valid output."""
        out = []
        for i, b in enumerate(bits):
            v, s = self.push(b)
            if v:
                out.append((i, s))
        return out


def first_order_sdm(samples: list[float], bit_rate: int = 128) -> list[int]:
    """First-order sigma-delta modulator for test stimulus (documented, not a mic model).

    Input samples are in -1..+1; each sample is oversampled by bit_rate. Returns 0/1 bits.
    """
    bits: list[int] = []
    acc = 0.0
    for x in samples:
        x = max(-1.0, min(1.0, float(x)))
        for _ in range(bit_rate):
            acc += x
            b = 1 if acc >= 0 else 0
            acc -= 1.0 if b else -1.0
            bits.append(b)
    return bits
