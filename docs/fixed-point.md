# Fixed-point design — frame energy in `pcm_vad`

## Definition

For a frame of `N = FRAME_LEN` accepted samples `x_i` (signed 16-bit):

```
E = (1/N) * sum_{i=0}^{N-1} x_i^2      (integer, truncated)
```

All arithmetic is integer. No floating point, no scaling by dB, no normalisation.

## Width derivation (independently validated)

| Quantity | Bound | Bits needed | RTL name |
|---|---|---|---|
| Sample | -32768 .. 32767 | 16 signed | `SAMPLE_W = 16` |
| Square | 0 .. 32768^2 = 1073741824 = 2^30 | 31 unsigned | `SQ_W = 2*SAMPLE_W-1 = 31` |
| Sum of 256 squares | 0 .. 256 * 2^30 = 274877906944 = 2^38 | 39 unsigned | `ACC_W = 39` |
| Average (sum >> 8) | 0 .. 2^30 = 1073741824 | 31 unsigned | `ENERGY_W = 31` |

* The 32-bit signed product `pcm_sample * pcm_sample` can never exceed 2^30, so bit 31 of the
  product is always 0 and only bits [30:0] carry information. `square = square_full[30:0]`
  is therefore lossless, not a truncation. The maximum value 2^30 = 1073741824 arises from the
  single most negative sample, -32768 (|−32768| = 2^15), whose square is exactly 2^30.
* `ACC_W = 39` holds the worst case 256 * 2^30 = 2^38 exactly: 2^38 < 2^39. The accumulator can
  never overflow for any legal input stream of one frame, so **no saturation logic is needed**
  and none is implemented. The accumulator is cleared at every frame boundary, so no carry
  across frames is possible either.
* `SHIFT = $clog2(FRAME_LEN) = 8` for the 256-sample profile. `SHIFT` is derived from
  `FRAME_LEN`, not hard-coded, so a power-of-two `FRAME_LEN` keeps the average exact for the
  frame size in use.
* `ENERGY_W = 31` because the truncated average is at most 2^30, which fits in 31 bits.
  `frame_energy` is unsigned; the 31-bit width is a deliberate, documented choice, not an
  arbitrary fixed-width field.

## Rounding, truncation and saturation

* **Truncation**: `energy_next = sum_next[ACC_W-1:SHIFT]`, i.e. the low `SHIFT` bits are
  discarded. No rounding term is added (no `+ (1 << (SHIFT-1))`). The result is therefore
  `floor(E)`; the maximum truncation error per frame is 1 LSB^2, which is far below the
  smallest supported threshold (default `OFFSET_THRESH` = 250000 LSB^2).
* **Saturation**: none, because the maximum sum (2^38) fits `ACC_W = 39` exactly. Adding
  saturation would be dead logic for legal 16-bit input.
* **Sign**: the multiplier is signed (`logic signed [15:0]` operands, `logic signed [31:0]`
  product), so negative samples square correctly. Squares are then treated as unsigned; the
  accumulator is unsigned.

## Implicit conversions removed

* The square is zero-extended to `ACC_W` with an explicit concatenation
  (`{{ACC_W-SQ_W{1'b0}}, square}`) rather than relying on the adder's implicit width rule.
* Threshold parameters are cut to `ENERGY_W` in explicit `localparam`s (`ONSET_T`, `OFFSET_T`)
  so the comparison operands have identical widths and signedness.
* `LAST_IDX`, `ON_LAST`, `OFF_LAST` use explicit size casts (`IDX_W'(...)`), so no
  truncation warning is generated. `verilator --lint-only -Wall` reports 0 warnings.

## Independent validation of the width claims

* Python reference model `model/pcm_vad_model.py` re-derives the same constants and asserts
  them at import/self-check time: `SQ_W = 2*SAMPLE_W-1`, `ACC_W = 39`,
  `SHIFT = log2(FRAME_LEN)`, `ENERGY_W = 31`, `acc_max = 2^38 = 274877906944`,
  `energy_max = 2^30 = 1073741824`. The model is an independent code path (no shared RTL
  logic) and asserts `total <= acc_max` for every frame it processes.
* `tests/test_energy.py` checks the boundaries directly in simulation: digital silence (0),
  constant +1000 and -1000 (both 1000^2 = 1000000), signed boundaries (+32767 and -32768),
  the maximum positive sample 32767^2 = 1073676289, the minimum sample -32768 -> 1073741824,
  alternating +32767/-32768, and the accumulator maximum case. It also checks that
  `frame_energy` equals the model's `mean_square()` for a fixed non-trivial pattern.
* The same numbers were recomputed with the calculation tool during this phase:
  32768^2 = 1073741824 = 2^30; 256 * 2^30 = 274877906944 = 2^38; 2^39 = 549755813888.

## Units

`frame_energy`, `ONSET_THRESH` and `OFFSET_THRESH` are all in LSB^2: the mean of the squared
sample values, referenced to a full-scale sine of amplitude 32767, which would give
32767^2/2 = 536838144.5 LSB^2 (≈ 2^28.999). Threshold values are absolute integers and are
not re-scaled anywhere in the RTL.
