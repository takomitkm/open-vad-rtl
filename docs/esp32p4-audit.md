# ESP32-P4 Hardware VAD Peripheral — Documentation and Driver-Source Audit

Independent audit for **Open VAD RTL**, Phase 1. Scope: what public Espressif documentation, the public
datasheet/TRM, and public esp-idf driver source actually state about the ESP32-P4 hardware VAD peripheral —
and what they do not.

| Field | Value |
|---|---|
| Audit date | 2026-12-21 (Asia/Shanghai) |
| esp-idf revision audited (driver + docs source) | branch **`master`**, commit **`910013c2c49e0c1fd10448d788b15ef71490a592`** (short `910013c2`), committer date `2026-12-20T13:49:46Z` |
| Docs build `en/latest` | title "ESP-IDF Programming Guide **latest** documentation"; `RELEASE='latest'`, `LATEST_BRANCH_NAME='master'` — **not pinned** |
| Docs build `en/stable` | title "ESP-IDF Programming Guide **v6.1.1** documentation"; `RELEASE='v6.1.1'` — **pinned** |
| Datasheet | *ESP32-P4 Chip Revision v1.3*, **Datasheet Version 1.2**, 94 pages, created 2026-10-20 |
| TRM | *ESP32-P4 TRM*, footer **"ESP32-P4 TRM (Version 1.0)"**, 3764 pages, created 2026-11-16 |
| Chip revision | ESP32-P4 v1.3 |
| Tools | `curl` (raw.githubusercontent.com / docs.espressif.com / documentation.espressif.com), GitHub REST API v3 (unauthenticated), `pdftotext` (Poppler) |
| No proprietary RTL accessed | confirmed; no EDA tools, no register-level RTL |

---

## 1. Scope, method and evidence taxonomy

- **(D) documented** — prose/API reference in the esp-idf VAD doc page (= `docs/en/api-reference/peripherals/vad.rst`),
  or in the datasheet / TRM.
- **(S) driver-source** — actual esp-idf code at the commit above (file path + line). This includes the SoC
  register-structure header `soc/lp_i2s_struct.h`, which is *public* esp-idf code and the closest publicly available
  proxy for register behaviour. It is **not** RTL.
- **(X) unknown/undocumented** — internal algorithm behaviour (FFT length, band definition, LTSD formula, noise
  estimator internals, fixed-point encodings) that no public source states. Where a register header shows a numeric
  hardware default but no unit/encoding, the *value* is **(S)** and its *meaning* is **(X)**.

Derivations marked "computed" were produced with a calculation tool: arithmetic on sourced values, not sourced facts.

The public surface is small: the esp-idf LP VAD driver exposes **4 functions, 7 configuration fields, 1 handle
type** — no interrupt callback, no reset API, no force-start API, no status-read API.

---

## 2. Version pinning — the `latest` URL is not a version

`https://docs.espressif.com/projects/esp-idf/en/latest/esp32p4/api-reference/peripherals/vad.html` is **not pinned**.
Its HTML contains:

```
DOCUMENTATION_OPTIONS.LATEST_BRANCH_NAME = 'master';
DOCUMENTATION_OPTIONS.RELEASE = 'latest';
<link rel="canonical" href="https://docs.espressif.com/projects/esp-idf/en/stable/esp32p4/api-reference/peripherals/vad.html" />
```

and the title is *"… ESP-IDF Programming Guide **latest** documentation"*. The same page embeds the exact source
revision used for that snapshot, in "Edit on GitHub" links:

```
https://github.com/espressif/esp-idf/blob/910013c2/docs/en/api-reference/peripherals/vad.rst
https://github.com/espressif/esp-idf/blob/910013c2/components/esp_driver_i2s/include/driver/lp_i2s_vad.h
https://github.com/espressif/esp-idf/blob/910013c2/components/ulp/lp_core/shared/include/ulp_lp_core_lp_vad_shared.h
```

`910013c2` resolves (GitHub commits API) to `910013c2c49e0c1fd10448d788b15ef71490a592`. **All `(S)` citations below
refer to that commit.** The `en/stable` snapshot identifies itself as esp-idf **v6.1.1** and is the pinned
alternative. No `en/vX.Y` selector path for this page was found in its HTML (the switcher is driven at runtime from
`https://dl.espressif.com/dl/esp-idf/idf_versions.js`); only `en/latest` and `en/stable` were actually read.

---

## 3. The twelve requested items

### 3.1 Initialization frames
- **(D)** `lp_vad_config_t::init_frame_num` — "number of init frames that are used for VAD to denoise, this helps the
  VAD to decrease the accidental trigger ratio. Note too big values may lead to voice activity miss." (VAD API page)
- **(D)** TRM 45.4.1 p. 2724: on start the module "first enters an initialization phase … it automatically learns noise
  parameters. The duration … depends on the number of initial frames". Recommendation: *"set the number of initial
  frames to 100-200 frames"*; configured via `LP_I2S_PARAM_INIT_FRAME_NUM`.
- **(D)** TRM 45.4.1 Note p. 2725: noise parameters keep being learned/updated during normal operation, so init frames
  can be reduced when early false positives are acceptable.
- **(S)** `lp_i2s_vad_param0_reg_t::param_init_frame_num`, **bitpos [24:16], 9 bits, HW default `200`** —
  `components/soc/esp32p4/register/hw_ver1/soc/lp_i2s_struct.h:63-66`.
- **(S)** Range guard `lp_i2s_vad.c:53` rejects values outside `LP_VAD_LL_INIT_FRAME_MIN..MAX`; constants `100`/`200`
  at `components/esp_hal_i2s/esp32p4/include/hal/lp_i2s_ll.h:754-755` — exactly the TRM recommendation.
- **(S)** Setter `lp_i2s_vad.c:63` → `lp_vad_ll_set_init_frame_num()` → `hw->vad_param0.param_init_frame_num = frame_num;`
  (`lp_i2s_ll.h:763-766`).
- **Cross-check/mismatch:** the doc's own example uses `.init_frame_num = 100`, which is **not** the HW default (`200`)
  and is **not** documented as a default. The driver header (`.../include/driver/lp_i2s_vad.h:78-95`) declares **no
  defaults at all**; treat doc example values as illustrative.

### 3.2 Minimum energy threshold
- **(D)** `min_energy_thresh` — "minimum energy threshold, voice activities with energy higher than this value will be
  detected."
- **(D)** TRM 45.4.1 p. 2725: "It defines the energy value of a speech frame as the mean square of one-frame data.
  The VAD module calculates the sum of squares of one-frame data in real-time. If this sum is less than the energy
  threshold multiplied by 256, subsequent calculations will not be performed." Configured via `LP_I2S_PARAM_MIN_ENERGY`.
- **(S)** `param_min_energy`, **bitpos [15:0], 16 bits, HW default `5000`** (`lp_i2s_struct.h:59-62`). Setter
  `lp_i2s_vad.c:64` → `lp_vad_ll_set_init_min_energy()` → `HAL_FORCE_MODIFY_U32_REG_FIELD(hw->vad_param0,
  param_min_energy, min_energy)` (`lp_i2s_ll.h:774-777`). The driver applies **no range check** here (only
  `init_frame_num` is checked).
- **(X)** Scale/units beyond "mean square" unstated. *Computed, not sourced:* `sqrt(5000) ≈ 70.71`.
- **Cross-check/mismatch:** doc example `100` vs HW default `5000` — 50× apart; the example is not a default.

### 3.3 Passband-energy check
- **(D)** `skip_band_energy_thresh` (type **`bool`**) — "the passband energy check determines whether the proportion of
  passband energy within the total frequency domain meets the required threshold. Note in different environments,
  enabling the passband energy check may reduce false trigger rates but could also increase the rate of missed
  detections."
- **(D)** TRM 45.4.1 p. 2725 "Band Energy Check": via `LP_I2S_PARAM_SKIP_BAND_ENERGY`, polarity explicit —
  **`0: Enable band energy check`**, **`1: Disable band energy check`**.
- **(S)** `param_skip_band_energy`, **bitpos [31], 1 bit, HW default `0`** → band-energy check **enabled** out of reset
  (`lp_i2s_struct.h:96-100`). Setter `lp_i2s_vad.c:69` → `lp_vad_ll_skip_band_energy()` →
  `hw->vad_param1.param_skip_band_energy = skip;` (`lp_i2s_ll.h:829-832`).
- **(S)** The doc example **omits** this field → C zero-init `false` = do not skip = check enabled, agreeing with the
  HW default `0`.
- **(X)** Band edges, the proportion denominator and the "required threshold" are **not stated anywhere**; no register
  field holds the threshold value.

### 3.4 Speech-activity thresholds
Four config fields feed four register fields. The esp-idf LL names and the TRM register names are **different
vocabularies**; mapping stated explicitly.

| `lp_vad_config_t` field | LL setter (`lp_i2s_ll.h`) | Register field (`lp_i2s_struct.h`) | bitpos/width | HW default |
|---|---|---|---|---|
| `speak_activity_thresh` | `lp_vad_ll_set_speak_activity_thresh` (l.785-788) | `param_hangover_speech` | [15:11]/5 | **3** |
| `min_speak_activity_thresh` | `lp_vad_ll_set_min_speak_activity_thresh` (l.807-810) | `param_min_speech_count` | [3:0]/4 | **3** |
| `max_speak_activity_thresh` | `lp_vad_ll_set_max_speak_activity_thresh` (l.818-821) | `param_max_speech_count` | [10:4]/7 | **100** |
| `non_speak_activity_thresh` | `lp_vad_ll_set_non_speak_activity_thresh` (l.796-799) | `param_hangover_silent` | [23:16]/8 | **30** |

- **(D)** Semantics from the API page (same wording in header comments `lp_i2s_vad.h:85-94`): `speak_activity_thresh`
  — "when in speak-activity-listening-state, if number of the detected speak activity is higher than this value, VAD
  runs into speak-activity-detected-state"; the other three as quoted in §3.5/§3.6.
- **(D)** TRM 45.4.1 pp. 2725-2726 gives the counter rules under the register names: `speech_count` must exceed
  `LP_I2S_PARAM_HANGOVER_SPEECH` to enter voice-activity status; on exit `speech_count > LP_I2S_PARAM_MIN_SPEECH_COUNT`
  and `silent_count > LP_I2S_PARAM_HANGOVER_SILENT` returns to non-voice status; when `speech_count >`
  `LP_I2S_PARAM_MAX_SPEECH_COUNT` the module resumes noise learning.
- **(S)** Setters called at `lp_i2s_vad.c:65-68`.
- **Cross-check:** doc example `speak=10, min=3, max=100, non=30` → `min`/`max`/`non` coincide with HW defaults;
  `speak_activity_thresh = 10` differs from `param_hangover_speech` default `3`.
- **(X)** No units for the counters beyond "count value … increases by 1" per frame.

### 3.5 Non-speech-activity thresholds
Same register group as §3.4: `non_speak_activity_thresh` → `param_hangover_silent`, **bitpos [23:16], 8 bits, HW
default `30`** (`lp_i2s_struct.h:89-92`). **(D)** "when in speak-activity-detected-state … if the number of the
detected non-speak activity is higher than this value, VAD runs into speak-activity-listening-state; if … lower than
this value, VAD keeps in speak-activity-detected-state."

### 3.6 State transitions
Two **different** state machines exist and must not be conflated.

**(a) Hardware voice-activity state machine (D; duplicated in source comments).** Documented as an ASCII diagram on the
API page, duplicated verbatim in `lp_i2s_vad.h:19-63` and
`components/ulp/lp_core/shared/include/ulp_lp_core_lp_vad_shared.h:23-66`. Two states —
`speak-activity-listening-state`, `speak-activity-detected-state`. Transitions:
- listening → detected: detected speak activity `>= 'speak_activity_thresh'`
- detected → listening: detected speak activity `>= 'max_speak_activity_thresh'`
- detected → listening: detected speak activity `>= 'min_speak_activity_thresh'` **&&** detected non-speak activity
  `< 'non_speak_activity_thresh'`
- detected → detected: same condition as above (self-loop)

Note the diagram uses `>=` while the prose on the same page and TRM 45.4.1 (pp. 2725-2726) use "higher than"/"greater
than" (`>`), with one branch stated as "less than or equal to". **The boundary convention is documented
inconsistently** — see §9.

**(b) The driver's software FSM (S) — a different thing.** `lp_i2s_vad.c:23-26` defines `VAD_FSM_INIT` /
`VAD_FSM_ENABLE`; `lp_i2s_vad_new_unit` sets `VAD_FSM_INIT` (`:70`), `lp_i2s_vad_enable` requires `VAD_FSM_INIT` and
moves to `VAD_FSM_ENABLE` (`:84-87`), `lp_i2s_vad_disable` requires `VAD_FSM_ENABLE` and returns to `VAD_FSM_INIT`
(`:94-97`), `lp_i2s_vad_del_unit` requires `VAD_FSM_INIT` (`:104`). It tracks *driver* enable state only.

**(D)** TRM counter rules include "Under the non-voice activity status, the VAD module continuously learns and updates
noise information" and "Under the voice activity status, the VAD module pauses updating noise information" (resumes
when `speech_count > MAX_SPEECH_COUNT`) — TRM 45.4.1 pp. 2725-2726.

**(S)** Status registers exposing the state: `vad_flag` ([0], RO) and `energy_enough` ([1], RO) in
`lp_i2s_vad_result_reg_t` (`lp_i2s_struct.h:39-52`); `speech_count_ob` ([7:0]) and `silent_count_ob` ([15:8]) in
`lp_i2s_vad_ob0_reg_t` (`:242-252`). **(D)** TRM 45.4.1 "Status Registers" p. 2726 names them `LP_I2S_VAD_FLAG`,
`LP_I2S_ENERGY_ENOUGH`, `LP_I2S_SPEECH_COUNT_OB`, `LP_I2S_SILENT_COUNT_OB`. **The driver exposes none of them.**

### 3.7 Interrupts
- **(D)** TRM 45.5 p. 2726: "ESP32-P4's VAD module shares the same interrupt signal `LP_I2S_INTR` with the LP I2S
  module. The following interrupt sources can generate the interrupt signal: `LP_I2S_VAD_DONE_INT` — Triggered when the
  VAD completes processing one frame of data. `LP_I2S_VAD_RESET_DONE_INT` — Triggered when the VAD is reset."
  TRM 45.6.2 step 4 repeats `LP_I2S_VAD_DONE_INT` for manual one-frame operation.
- **(S)** Register bits in the standard banks: `vad_done_int_raw` [3] / `vad_reset_done_int_raw` [4]
  (`lp_i2s_struct.h:602-609`); `…_int_st` [3]/[4] (`:636-643`); `…_int_ena` [3]/[4] (`:670-677`); `…_int_clr` [3]/[4]
  (`:704-711`). All defaults `0`.
- **(S)** LL masks `#define LP_I2S_LL_EVENT_VAD_DONE_INT (1<<3)` and `…_VAD_RESET_DONE_INT (1<<4)`
  (`lp_i2s_ll.h:35-36`) — numerically consistent with the register bit positions. Generic helpers exist:
  `lp_i2s_ll_rx_enable_interrupt` (`:728-737`), `lp_i2s_ll_rx_get_interrupt_status` (`:700-706`),
  `lp_i2s_ll_rx_clear_interrupt_status` (`:746-749`).
- **(S) The driver does not use them.** `components/esp_driver_i2s/lp_i2s_vad.c` never enables, clears or handles a VAD
  interrupt (only the 7 parameter setters + `lp_vad_ll_enable`). The LP I2S ISR `s_i2s_default_isr` in
  `components/esp_driver_i2s/lp_i2s.c` has **no** `vad` reference (case-insensitive grep: no matches), nor does
  `components/esp_driver_i2s/test_apps/lp_i2s/main/test_lp_i2s.c`.
- **Consequence:** with the public driver, VAD completion is **not observable** as a callback/event; the two sources are
  reachable only via the LL/register layer.

### 3.8 Low-power operation
- **(D)** API page "HP Core Wake-up": `esp_sleep_enable_vad_wakeup()` sets VAD as an HP-core wake-up source; "To make
  VAD work during sleep, you should let the system maintain the RTC domain and XTAL power."
- **(D)** TRM 45.4.2 p. 2726: "When the VAD module is in the voice activity status, it triggers the wake-up source
  `LP_I2S_WAKEUP`" (cross-ref TRM ch. 52).
- **(D)** API page "LP Core Wake-up": set `ULP_LP_CORE_WAKEUP_SOURCE_LP_VAD` in `ulp_lp_core_cfg_t`.
- **(S)** `esp_sleep_enable_vad_wakeup()` declared `components/esp_sleep/include/esp_sleep.h:229` (guarded by
  `#if SOC_LP_VAD_SUPPORTED` `:222`), defined `components/esp_sleep/sleep_modes.c:2052-2066`: calls
  `esp_sleep_acquire_lp_use_xtal();` (return value **assigned to `ret` and never checked** — see §6), then
  `esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON)` (failure logged and returned), then
  `s_config.wakeup_triggers |= RTC_LP_VAD_TRIG_EN;` — the concrete implementation of "maintain RTC domain and XTAL power".
- **(S)** Cause plumbing: `ESP_SLEEP_WAKEUP_VAD` at `esp_sleep.h:138`; trigger clear at `sleep_modes.c:1932-1933`;
  decoding `else if (wakeup_cause & RTC_LP_VAD_TRIG_EN) return ESP_SLEEP_WAKEUP_VAD;` at `:2699-2701`;
  `wakeup_cause |= BIT(ESP_SLEEP_WAKEUP_VAD)` at `:2818-2820`.
- **(S)** LP-core wake-up constant `#define ULP_LP_CORE_WAKEUP_SOURCE_LP_VAD BIT(5)`
  (`components/ulp/lp_core/include/ulp_lp_core.h:25`).
- **(S)** Capability gates `SOC_LP_VAD_SUPPORTED 1` (`soc_caps.h:101`), `SOC_LP_I2S_SUPPORTED 1` (`:98`),
  `SOC_LP_I2S_SUPPORT_VAD 1` (`:651`), `SOC_LP_I2S_NUM (1U)` (`:337`).
- **(S)** `vad_cg_force_on` **default `1`** (`lp_i2s_struct.h:858-861`) — VAD clock gate forced on out of reset.
  **(X)** No public source explains the power implication.

### 3.9 PCM format
- **(D)** Datasheet p. 78 and TRM 45.2 p. 2723, identically: "VAD algorithm processes voice data frame by frame, with
  each frame containing 256 data points. The data sampling rate is 8 kHz, and the bit width is 16 bits."
- **(D)** TRM 45.3 p. 2724: "The VAD module reads 8 kHz, 16-bit wide audio data from LP I2S memory. It processes the
  data through three stages: energy detection, FFT, and LTSD. Then the module detects the voice activity status and
  sends the VAD status signal to the LP I2S module, which is used to generate the corresponding interrupt and wake-up
  signal."
- **(D)** TRM 45.6.1 step 3: "Configure the LP I2S to operate in 16-bit receive mode and start receiving data in
  16-bit format. The received data will be stored in the LP I2S memory."
- **(D)** TRM 52.8.2 p. 3185: for ESP32-P4 LP I2S, `LP_I2S_RX_BITS_MOD` "is fixed as 15. The corresponding channel
  storage data width is 16 bit." LP I2S standard-mode slots "support 16-bit-width sample data" (LP I2S API page too).
- **(S)** Format selection happens in the **LP I2S** driver, not the VAD driver: the VAD unit only takes an LP I2S
  channel handle (`lp_vad_init_config_t::lp_i2s_chan`, `lp_i2s_vad.h:101`). PCM framing macros live in
  `components/esp_driver_i2s/include/driver/lp_i2s_std.h`: `LP_I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG` (`:23-34`),
  `LP_I2S_STD_MSB_SLOT_DEFAULT_CONFIG` (`:41-52`), `LP_I2S_STD_PCM_SHORT_SLOT_DEFAULT_CONFIG` (`:59-70`, which alone
  sets `.ws_width = 1`, `.ws_pol = true`).
- **(S)** The only runnable in-tree VAD code uses PCM-short, 16-bit, stereo:
  `lp_std_cfg.slot_cfg = (lp_i2s_std_slot_config_t)LP_I2S_STD_PCM_SHORT_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT,
  I2S_SLOT_MODE_STEREO);` — `components/ulp/test_apps/lp_core/lp_core_basic_tests/main/test_lp_core_vad.c:69`.
- **(S)/(X) Sample-rate discrepancy, reported not resolved:** the same test clocks the **HP** I2S master at
  `I2S_STD_CLK_DEFAULT_CONFIG(16000)` (`test_lp_core_vad.c:86`) while LP I2S is a slave and the asset is named
  `test_vad_8k.pcm` (`:24`, `:41`). The sources state no reason.
- **(S)** Endianness is `LP_I2S_RX_BIG_ENDIAN` with a documented byte-swap table (TRM 52.8.2 Table 52.8-2 p. 3185);
  **the VAD driver does not configure endianness** — it inherits the LP I2S slot configuration.

### 3.10 Frame size
- **(D)** Frame = **256 data points** (datasheet p. 78; TRM 45.2 p. 2723; TRM 45.3 p. 2724).
- *Computed, not sourced:* 256 samples at 8 kHz = **32 ms** per frame; 4 frames = 128 ms.
- **(S)** The driver exposes **no frame-size field** — `lp_vad_config_t` has no `frame_size`/`frame_num` member; the only
  frame-related control is `init_frame_num` (count of *initialisation* frames, §3.1).
- **(S)** In-tree test values `TEST_I2S_FRAME_SIZE (128)` (HP I2S DMA frame count) and `TEST_I2S_TRANS_SIZE (4096)`
  (`test_lp_core_vad.c:21-22`). *Computed:* 4096 bytes = 2048 16-bit samples = 8.37 VAD frames of 256; 128 × 2 = 256,
  i.e. the HP "frame" of 128 stereo slots carries the same 16-bit word count as one VAD frame — arithmetic, not a
  documented relationship.
- **(S)** LP I2S threshold in that test is `512` bytes (`test_lp_core_vad.c:48`); *computed:* = 256 mono 16-bit samples.
  The driver converts to register units as `threshold / 4` (`components/esp_driver_i2s/lp_i2s.c:113`) and requires
  `threshold % 4 == 0` and `threshold <= LP_I2S_LL_RX_MEM_THRESH_BYTES_MAX` (`lp_i2s.c:55-56`); the max is `1020`
  (`lp_i2s_ll.h:32`). The LP I2S API page documents the field as "When LP I2S received bytes are bigger than this value,
  the `on_thresh_met` callback will be triggered. Must be in multiple of 4".

### 3.11 Buffer capacity
- **(D)** Datasheet p. 78 and TRM 45.2 p. 2723: "**2 KB buffer** that stores up to **4 frames** of data."
- **(D)** TRM 45.6.1 step 5 p. 2727: on wake-up "the LP I2S memory already contains the voice frame that triggered the
  VAD wake-up, along with the previous three voice frames. Users can read these four frames of voice data from the LP
  I2S memory via the LP core for subsequent processing."
- *Computed consistency check, not sourced:* 4 × 256 × 16 bits = **2048 bytes = 2 KB** (matches "2 KB / 4 frames");
  one frame = 512 bytes.
- **(S)/(X) Conflicting structure sizes, reported not resolved:** TRM 52.3 p. 3177 describes the LP I2S module as
  containing a "**64 x 32-bit RX FIFO**" and a "**256 x 32-bit LP I2S Memory**" (computed: 256 × 32 bits = 1024 bytes =
  1 KB, not 2 KB). TRM 52.8.3 p. 3185 independently calls the memory "a 256 x 32-bit circular buffer". The 8-bit
  `rx_mem_threshold` field ([16:9], default `63`, `lp_i2s_struct.h:366-374`) and
  `LP_I2S_LL_RX_MEM_THRESH_BYTES_MAX = 1020` bytes (computed: 255 × 4 bytes) are both consistent with 256 words. The
  VAD chapter's "2 KB" is **not** explained by the LP I2S memory description. See §9.
- **(D)** Reading order: TRM 52.8.3 p. 3186 — "Within the LP I2S internal memory architecture, the system always reads
  the oldest data in the memory."
- **(S)** The VAD driver allocates **no** audio buffer: `lp_i2s_vad_new_unit` allocates only a small context
  (`heap_caps_calloc(1, sizeof(vad_unit_ctx_t), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)`, `lp_i2s_vad.c:19`, `:58`).

### 3.12 LP I2S interaction — how the VAD is fed
- **(D)** TRM 45.3 p. 2724 + Figure 45.3-1: the VAD "reads 8 kHz, 16-bit wide audio data from LP I2S memory"; the LP I2S
  memory sits between LP I2S and VAD; "VAD status signals" flow **from VAD back to LP I2S**, "which is used to generate
  the corresponding interrupt and wake-up signal".
- **(D)** TRM 45.6.1 automatic mode p. 2727: (1) configure VAD params; (2) write 1 to `LP_I2S_VAD_EN`; (3) configure
  LP I2S to 16-bit RX and start receiving; (4) the VAD operates on each frame automatically once LP I2S has received a
  complete frame; (5) the triggering frame plus the previous three are readable from LP I2S memory.
- **(D)** TRM 45.6.2 manual mode p. 2727: store data in LP I2S memory manually, write 1 to `LP_I2S_VAD_FORCE_START`,
  VAD processes one frame, then `LP_I2S_VAD_DONE_INT` fires. **(S)** This mode is **not exposed** by the driver: no
  force-start/reset helper exists in the LL (grep for `force_start`/`vad_reset` over `lp_i2s_ll.h` yields only unrelated
  `LP_I2S_LL_RX_STOP_MODE_*` matches), and `lp_i2s_vad.c` never touches them. The register bits exist: `vad_reset` [1]
  WT, `vad_force_start` [2] WT (`lp_i2s_struct.h:23-30`).
- **(S)** Coupling enforced in code: `lp_vad_init_config_t` **requires** an LP I2S RX channel handle (`lp_i2s_vad.h:100-103`),
  and `lp_i2s_vad_new_unit` rejects `NULL` with "LP I2S not initialised" (`lp_i2s_vad.c:52`); the unit obtains hardware
  via `unit->hw = lp_i2s_get_soc_handle(init_config->lp_i2s_chan);` (`lp_i2s_vad.c:61`). No VAD configuration path
  bypasses LP I2S.
- **(S)** LP I2S side (RX only): `lp_i2s_new_channel` rejects master role ("LP I2S not support master", `lp_i2s.c:48`),
  sets the RX memory threshold (`:113`), sets `LP_I2S_LL_RX_STOP_MODE_START_CLEAR` (`:112`) and clears the
  memory-threshold interrupt (`:114`). It allocates an ISR (`esp_intr_alloc(..., s_i2s_default_isr, ...)`, `:65`) which,
  per §3.7, has no VAD handling.
- **(S)** A second LP-core-side wrapper forwards to the same driver functions and is compiled only for the HP core:
  `components/ulp/lp_core/shared/ulp_lp_core_lp_vad_shared.c` — `lp_core_lp_vad_init/enable/disable/deinit` →
  `lp_i2s_vad_new_unit/enable/disable/del_unit` (`:28`, `:39`, `:50`, `:61`), each returning `ESP_ERR_NOT_SUPPORTED`
  under `#if IS_ULP_COCPU` (`:24-26`, `:35-37`, `:46-48`, `:57-59`). Public alias:
  `typedef lp_vad_init_config_t lp_core_lp_vad_cfg_t;` (`.../ulp_lp_core_lp_vad_shared.h:20`). So the **LP core does not
  configure the VAD** — the HP core does, and the LP core is the wake-up target.
- **(D)** Datasheet p. 65 frames the same relationship: "ESP32-P4 has a built-in LP I2S interface, which provides a data
  reception communication interface for Voice Activity Detection (VAD) and some digital audio applications in low power
  mode."
- **(X)** Whether VAD **consumes** or merely **observes** the LP I2S RX data path is not stated (TRM 45.6.1 step 5
  implies readability; mechanism unspecified).

---

## 4. Register-level map (public esp-idf register header)

Source: `components/soc/esp32p4/register/hw_ver1/soc/lp_i2s_struct.h` @910013c2 — a **public** esp-idf header
(`SPDX-License-Identifier: Apache-2.0 OR MIT`), not RTL.

| Register union (header lines) | TRM address | Fields observed in header |
|---|---|---|
| `lp_i2s_vad_conf_reg_t` (14-34) | `0x0000` | `vad_en` [0] R/W d=0; `vad_reset` [1] WT d=0; `vad_force_start` [2] WT d=0 |
| `lp_i2s_vad_result_reg_t` (36-52) | `0x0004` | `vad_flag` [0] RO; `energy_enough` [1] RO |
| `lp_i2s_vad_param0_reg_t` (54-70) | `0x0080` | `param_min_energy` [15:0] d=5000; `param_init_frame_num` [24:16] d=200 |
| `lp_i2s_vad_param1_reg_t` (72-103) | `0x0084` | `param_min_speech_count` [3:0] d=3; `param_max_speech_count` [10:4] d=100; `param_hangover_speech` [15:11] d=3; `param_hangover_silent` [23:16] d=30; `param_max_offset` [30:24] d=40; `param_skip_band_energy` [31] d=0 |
| `lp_i2s_vad_param2_reg_t` (105-120) | not in TRM summary | `param_noise_amp_down` [15:0] d=26214; `param_noise_amp_up` [31:16] d=32440 |
| `lp_i2s_vad_param3_reg_t` (122-137) | — | `param_noise_spe_up0` d=32735; `param_noise_spe_up1` d=32113 |
| `lp_i2s_vad_param4_reg_t` (139-154) | — | `param_noise_spe_down` d=26214; `param_noise_mean_down` d=31130 |
| `lp_i2s_vad_param5_reg_t` (156-171) | — | `param_noise_mean_up0` d=32113; `param_noise_mean_up1` d=31784 |
| `lp_i2s_vad_param6_reg_t` (173-190) | — | `param_noise_std_fs_thsl` d=32000; `param_noise_std_fs_thsh` d=46080 (comment: "Feature_sum threshold to determine noise_std max value when vad_tag=1/0, equal to ((noise_std_max)>>11)^2*5") |
| `lp_i2s_vad_param7_reg_t` (192-207) | — | `param_thres_upd_base` d=32440; `param_thres_upd_vary` d=328 |
| `lp_i2s_vad_param8_reg_t` (209-228) | — | `param_thres_upd_bdl` [7:0] d=64; `param_thres_upd_bdh` [15:8] d=80; `param_feature_burst` [31:16] d=8192 |
| `lp_i2s_vad_ob0_reg_t` (242-252) | `0x00B0` | `speech_count_ob` [7:0] RO; `silent_count_ob` [15:8] RO; `max_signal0_ob` [31:16] RO |
| `lp_i2s_vad_ob1_reg_t` … `ob8` (254-357) | — | further observe registers (e.g. `max_signal1_ob` …) |
| `int_raw`/`int_st`/`int_ena`/`int_clr` (602-715) | `0x000C`/`0x0010`/`0x0014`/`0x0018` | `vad_done_int_*` [3]; `vad_reset_done_int_*` [4]; `rx_mem_threshold_int_*` [5] |
| clock-gate union (858-865) | `0x00F8` | `vad_cg_force_on` [1] d=1; `rx_mem_cg_force_on` [2] d=0 |
| `rx_mem_conf` (361-378) | `0x0008` | `rx_mem_fifo_cnt` [8:0] RO; `rx_mem_threshold` [16:9] d=63 |

**Structural finding (S):** TRM 45.7 "Register Summary" p. 2728 lists only **five** VAD registers (`VAD_CONF`,
`VAD_RESULT`, `VAD_PARAM0`, `VAD_PARAM1`, `VAD_OB0`), while the esp-idf header defines `vad_param0..param8`
(9 registers) and `vad_ob0..ob8` (9) plus `vad_conf`, `vad_result` and the interrupt bits. The TRM documents only the
subset the driver touches; the rest exist in public code with named fields and defaults but are **undocumented in prose**.

**(S)** `param_max_offset` ([30:24], d=40) exists in the header but has **no** corresponding `lp_vad_config_t` field and
**no** LL setter — the driver cannot configure it.

**(X) Encoding:** `param2..param8` defaults look like 15-bit fixed-point coefficients. *Computed, not sourced:*
`26214/32768 ≈ 0.8000`, `32440/32768 ≈ 0.9900`, `8192/32768 = 0.2500`, `328/32768 ≈ 0.0100`. **No public source states
the encoding, the sample rate assumed, or the meaning of "noise_amp_up/down", "noise_spe_*", "noise_mean_*",
"thres_upd_*" or "feature_burst".** These are the main blockers for RTL-level reimplementation.

---

## 5. Documentation-vs-driver cross-check

| Item | Documented | Driver-source | Result |
|---|---|---|---|
| `init_frame_num` | yes (field + TRM 100-200) | range-checked 100..200 (`lp_i2s_ll.h:754-755`) | **Match**; doc example 100 ≠ HW default 200 |
| `min_energy_thresh` | yes (field + TRM mean-square) | no range check; 16-bit field | **Doc example 100 ≠ HW default 5000** |
| `skip_band_energy_thresh` | yes (field + TRM 0/1 polarity) | bool; omitted in doc example | **Match** (both = check enabled) |
| `speak_activity_thresh` | yes | `param_hangover_speech` d=3 | **Doc example 10 ≠ HW default 3** |
| `min_speak_activity_thresh` | yes | `param_min_speech_count` d=3 | **Match** (example 3) |
| `max_speak_activity_thresh` | yes | `param_max_speech_count` d=100 | **Match** (example 100) |
| `non_speak_activity_thresh` | yes | `param_hangover_silent` d=30 | **Match** (example 30) |
| Status registers | yes (TRM 45.4.1) | present in header; **no driver API** | **Driver-only gap** |
| `VAD_DONE_INT`/`VAD_RESET_DONE_INT` | yes (TRM 45.5) | bits + LL masks; **never enabled by driver** | **Driver-only gap** |
| Manual mode (`VAD_FORCE_START`, `VAD_RESET`) | yes (TRM 45.6.2) | bits present; **no LL/driver API** | **Driver-only gap** |
| Frame 256 / 8 kHz / 16-bit | yes (datasheet, TRM) | not configurable by driver | **Match** (hard-coded in HW) |
| Buffer 2 KB / 4 frames | yes (datasheet, TRM 45.2) | LP I2S memory 256×32-bit = 1 KB (TRM 52.3) | **Unresolved conflict** |

---

## 6. Driver-source observations (possible defects; source facts, not confirmed bugs)

1. `lp_i2s_vad.c:34` — `static atomic_bool s_vad_id_claimed[SOC_ADC_PERIPH_NUM]`: the VAD-id claim table is sized with
   the **ADC** peripheral count (`SOC_ADC_PERIPH_NUM = 2`, `soc_caps.h:148`); no `SOC_LP_VAD_NUM`-style macro exists.
   With the only valid LP I2S id being 0 (`SOC_LP_I2S_NUM = 1U`), the array is oversized, but the coupling is clearly
   unintentional.
2. `lp_i2s_vad_new_unit` never assigns `unit->vad_id` (`:58-71`), yet `lp_i2s_vad_del_unit` releases the claim using
   `unit->vad_id` (`:106`). Because the context is `heap_caps_calloc`-zeroed, `vad_id` is always `0`, so `s_vad_free(0)`
   runs regardless of the id requested.
3. `lp_i2s_vad.c:56` returns `ESP_ERR_NOT_FOUND` when the id is already claimed, but the API reference documents only
   `ESP_OK`/`ESP_ERR_INVALID_ARG`/`ESP_ERR_INVALID_STATE` for `lp_i2s_vad_new_unit` (`lp_i2s_vad.h:111-114`).
4. `sleep_modes.c:2053-2054` — in `esp_sleep_enable_vad_wakeup`, the result of `esp_sleep_acquire_lp_use_xtal()` is stored
   in `ret` and immediately overwritten; XTAL-acquisition failure is not reported to the caller.
5. `components/esp_driver_i2s/CMakeLists.txt:61-63` compiles `lp_i2s_vad.c` only when `CONFIG_SOC_LP_I2S_SUPPORT_VAD` is
   set, and the file body is additionally wrapped in `#if SOC_LP_VAD_SUPPORTED` (`lp_i2s_vad.c:10`, `:112`) — two
   independent gates for the same code.
6. `components/ulp/lp_core/shared/ulp_lp_core_lp_vad_shared.c:20` uses a **single global** `vad_unit_handle_t s_vad_handle`
   ("make this available for multi vad id in future"), while the public `lp_core_lp_vad_*` signatures still take an
   `lp_vad_t vad_id` that is **ignored** inside (`:22-64`). Multi-VAD-id is not actually supported.

---

## 7. Reproduction commands and observed results

**(1) Pin the documentation revision.**
```
$ curl -s ".../en/latest/esp32p4/api-reference/peripherals/vad.html" -o vad_latest.html
$ grep -oE 'esp-idf/blob/[0-9a-f]+/[^"]+' vad_latest.html | sort -u
esp-idf/blob/910013c2/components/esp_driver_i2s/include/driver/lp_i2s_vad.h
esp-idf/blob/910013c2/components/ulp/lp_core/shared/include/ulp_lp_core_lp_vad_shared.h
esp-idf/blob/910013c2/docs/en/api-reference/peripherals/vad.rst
$ curl -s "https://api.github.com/repos/espressif/esp-idf/commits/910013c2"
full_sha: 910013c2c49e0c1fd10448d788b15ef71490a592   date: 2026-12-20T13:49:46Z
```
Same page also showed `LATEST_BRANCH_NAME='master'`, `RELEASE='latest'`, `canonical -> .../en/stable/...`;
on `en/stable`: `RELEASE='v6.1.1'`.

**(2) Driver source.** A blobless/sparse clone failed on TLS:
```
$ git clone --filter=blob:none --sparse https://github.com/espressif/esp-idf.git
fatal: unable to access '...': GnuTLS recv error (-110): The TLS connection was non-properly terminated.
```
Fallback used for every file:
```
$ curl -sS --http1.1 "https://raw.githubusercontent.com/espressif/esp-idf/910013c2c49e0c1fd10448d788b15ef71490a592/<path>"
```
Retrieved (bytes): `lp_i2s_vad.h` 8954, `lp_i2s_vad.c` 4203, `lp_i2s.h` 4506, `lp_i2s.c` 14523, `lp_i2s_std.h` 4400,
`i2s_types.h` 6748, `CMakeLists.txt` 2189, `ulp_lp_core_lp_vad_shared.h` 6372, `ulp_lp_core_lp_vad_shared.c` 1432,
`lp_i2s_ll.h` 24046, `lp_i2s_hal.h` 1200, `lp_i2s_struct.h` 30663, `soc_caps.h` 39145, `esp_sleep.h` 41283,
`sleep_modes.c` 124058, `ulp_lp_core.h` 3569, `test_lp_core_vad.c` 5312, `test_main_vad.c` 262,
`sdkconfig.ci.lp_vad` 33, `LICENSE` 11358, `COPYRIGHT.rst` 13038.
Note: plain `curl` intermittently timed out (exit 124) on `raw.githubusercontent.com`; `--http1.1` + retry fixed it.
A GitHub API contents call with `Accept: application/vnd.github.raw` recovered `lp_i2s_struct.h` after a stale 404 body
had overwritten the good download.

**(3) Directory discovery (GitHub REST API v3, unauthenticated).**
```
components/esp_driver_i2s/{include/driver/{lp_i2s_vad.h,lp_i2s.h,lp_i2s_std.h,i2s_types.h},lp_i2s.c,lp_i2s_vad.c}
components/esp_hal_i2s/esp32p4/include/hal/lp_i2s_ll.h
components/soc/esp32p4/register/hw_ver1/soc/lp_i2s_struct.h
components/esp_sleep/{include/esp_sleep.h,sleep_modes.c}
components/ulp/lp_core/shared/{ulp_lp_core_lp_vad_shared.c,include/ulp_lp_core_lp_vad_shared.h}
components/ulp/test_apps/lp_core/lp_core_basic_tests/main/{test_lp_core_vad.c,test_vad_8k.pcm,lp_core/test_main_vad.c}
examples/peripherals/            -> 33 groups, no VAD directory
examples/system/ulp/lp_core/    -> 14 LP-core groups, no VAD directory
components/esp_driver_i2s/test_apps/lp_i2s/main/test_lp_i2s.c -> no VAD reference
test_vad_8k.pcm size = 34272 bytes
```
The unauthenticated API rate limit (60 req/h) was exhausted part-way through discovery; later lookups used raw URLs only.

**(4) Datasheet.**
```
$ curl -sSL -o ds.pdf "https://documentation.espressif.com/esp32-p4-chip-revision-v1.3_datasheet_en.pdf"
http=200 size=1602399
$ pdfinfo ds.pdf   ->  Pages: 94   CreationDate: Tue Oct 20 11:49:38 2026 CST
$ pdftotext -layout ds.pdf ds.txt && grep -n -C3 'Voice Activity Detection' ds.txt
p.4   feature list "– Voice Activity Detection (VAD)"
p.8   TOC entry "Voice Activity Detection (VAD)  78"
p.65  LP I2S: "...data reception communication interface for Voice Activity Detection (VAD)..."
p.78  "ESP32-P4 integrates a Voice Activity Detection (VAD) module..." + feature list
      (256 points/frame, 8 kHz, 16 bit, 2 KB / 4 frames, wake-up source, interrupts, configurable params)
```
Header of the extracted text: `ESP32-P4 Chip Revision v1.3` / `Datasheet Version 1.2`.

**(5) TRM.**
```
$ curl -sSL -o trm.pdf "https://documentation.espressif.com/esp32-p4_technical_reference_manual_en.pdf"
http=200 size=24205763 type=application/pdf
$ pdfinfo trm.pdf   ->  Pages: 3764   CreationDate: Mon Nov 16 15:02:24 2026 CST
$ pdftotext -f 2723 -l 2731 -layout trm.pdf trm_ch45.txt   # ch.45 Voice Activity Detection
$ pdftotext -f 3176 -l 3196 -layout trm.pdf trm_ch52.txt   # ch.52 LP I2S Controller
```
Chapter 45 occupies PDF pages **2723-2731** (printed page numbers match PDF page indices in this build); chapter 52
starts at printed page **3176**. Footer on every extracted page: `ESP32-P4 TRM (Version 1.0)`. TOC entries:
"45 Voice Activity Detection (VAD) … 2723", "52 LP I2S Controller … 3176". Extraction artifacts: `pdftotext` renders TRM
register bit-field labels as rotated/vertical text, and the LP I2S architecture figure text is scrambled — register
field names/positions here were therefore taken from the esp-idf register header, the TRM used for prose and register
**names/addresses**.

**(6) Negative checks (absence is evidence).**
```
$ grep -rn 'vad' components/esp_driver_i2s/lp_i2s.c                              -> no matches
$ grep -rn 'vad' components/esp_driver_i2s/test_apps/lp_i2s/main/test_lp_i2s.c   -> no matches
$ grep -nE 'force_start|vad_reset' components/esp_hal_i2s/esp32p4/include/hal/lp_i2s_ll.h
64:    LP_I2S_LL_RX_STOP_MODE_START_CLEAR,          # unrelated match only
65:    LP_I2S_LL_RX_STOP_MODE_START_CLEAR_EOF_NUM,
```

---

## 8. License and attribution

| Artefact | License (verified from the artefact itself) |
|---|---|
| esp-idf root `LICENSE` (11358 bytes) | **Apache License 2.0**, full text; no appended exception clause in the file |
| `docs/en/COPYRIGHT.rst` | "All original source code in this repository is Copyright (C) 2015-2023 Espressif Systems. This source code is licensed under the **Apache License 2.0** as described in the file LICENSE." |
| `components/esp_driver_i2s/{lp_i2s_vad.c,lp_i2s_vad.h,lp_i2s.c,lp_i2s.h,lp_i2s_std.h}` | `SPDX-License-Identifier: Apache-2.0` |
| `components/esp_hal_i2s/esp32p4/include/hal/lp_i2s_ll.h`, `components/esp_hal_i2s/include/hal/lp_i2s_hal.h` | `SPDX-License-Identifier: Apache-2.0` |
| `components/soc/esp32p4/register/hw_ver1/soc/lp_i2s_struct.h` | **`SPDX-License-Identifier: Apache-2.0 OR MIT`** — the only dual-licensed file in this audit |
| `components/ulp/lp_core/shared/ulp_lp_core_lp_vad_shared.{c,h}` | `SPDX-License-Identifier: Apache-2.0` |
| `components/esp_sleep/include/esp_sleep.h`, `components/esp_sleep/sleep_modes.c` | `SPDX-License-Identifier: Apache-2.0` |
| `components/ulp/test_apps/lp_core/lp_core_basic_tests/main/test_lp_core_vad.c` | `SPDX-License-Identifier: Apache-2.0` |
| `docs/en/api-reference/peripherals/vad.rst` | no `SPDX-License-Identifier` header (Sphinx doc source; covered by the repository COPYRIGHT statement) |

**Exceptions stated by `docs/en/COPYRIGHT.rst`** (each claim points at its own file): "Where source code headers specify
Copyright & License information, this information takes precedence over the summaries made here"; "Some examples use
external components which are not Apache licensed, please check the copyright description in each example source code".
The named exceptions and their licence files: Newlib/Picolibc (`esp_libc/COPYING.NEWLIB`, `COPYING.picolibc`) BSD;
Xtensa headers (`xtensa/include/xtensa`) MIT, © 2013 Tensilica Inc; FreeRTOS original parts
(`freertos/FreeRTOS-Kernel/LICENSE.md`) MIT, © 2017 Amazon.com; lwip (`lwip/lwip/COPYING`) BSD; wpa_supplicant, FreeBSD
net80211, `linenoise`, `micro-ecc`, FatFS, SD/MMC driver, TLSF, openthread, UBSAN runtime (BSD/MIT variants as listed);
`argtable3` (`console/argtable3/LICENSE`) 3-clause BSD plus C Hash Table, Better String library (3-clause BSD) and
TCL/TK License; Mbed TLS (`mbedtls/mbedtls/LICENSE`) Apache-2.0, © 2006-2018 ARM Limited; SPIFFS
(`spiffs/spiffs/LICENSE`) MIT, © 2013-2017 Peter Andersson; BLE Mesh / BLE Audio / BLE ISO (`bt/esp_ble_mesh`,
`bt/esp_ble_audio`, `bt/esp_ble_iso`) Apache-2.0, adapted from Zephyr, © 2017-2018 Intel; `mynewt-nimble`
(`bt/host/nimble/nimble/LICENSE`) Apache-2.0, © 2015-2018 The Apache Software Foundation.

**None of these exceptions applies to the VAD-related files audited here**: every file cited in §3-§7 is Apache-2.0
(`lp_i2s_struct.h` additionally offering MIT). Per-component `LICENSE` files for `esp_driver_i2s`, `esp_hal_i2s`, `ulp`,
`soc` and `esp_sleep` **do not exist** at this commit (HTTP 404); their licence is the root `LICENSE`.

Attribution: Espressif Systems (Shanghai) CO LTD. The datasheet and TRM are Espressif documents, cited here at page
level only and not redistributed.

---

## 9. Uncertainties and unresolved questions

1. **Buffer capacity conflict (D vs S).** Datasheet p. 78 and TRM 45.2 p. 2723 say the VAD has a "2 KB buffer that stores
   up to 4 frames"; TRM 52.3 p. 3177 says the LP I2S internal memory is "256 x 32-bit" (= 1 KB, computed). Whether the
   VAD has a separate 2 KB buffer, whether "2 KB" counts audio bytes while LP I2S memory is counted in 32-bit words, or
   whether one statement is stale, **cannot be determined from public sources**.
2. **Sample-rate discrepancy in the in-tree reference test.** `test_lp_core_vad.c:86` clocks the HP I2S master at
   **16000 Hz** while the asset is `test_vad_8k.pcm` and the TRM specifies 8 kHz for the VAD. No public source explains
   whether the hardware tolerates 16 kHz, whether the asset is misnamed, or whether the test exercises a non-spec
   condition.
3. **`>=` vs `>` boundary convention.** The documented state-machine diagram uses `>=` for `speak_activity_thresh`,
   `min_speak_activity_thresh` and `max_speak_activity_thresh`, while the prose on the same page and TRM 45.4.1 use
   "higher than"/"greater than" (`>`), with one branch stated as "less than or equal to". Boundary-inclusive behaviour
   for RTL reimplementation is **undetermined**.
4. **Encoding and semantics of `vad_param2`…`vad_param8` (undocumented).** `param_noise_amp_up/down`,
   `param_noise_spe_up0/up1/down`, `param_noise_mean_up0/up1/down`, `param_thres_upd_base/vary/bdl/bdh`,
   `param_feature_burst`, `param_noise_std_fs_thsl/thsh` have numeric defaults but are **absent from the TRM and from
   the driver API**. The fixed-point scale (values are consistent with 32768 = 1.0, computed, but **not stated**), the
   sample rate they assume, and their algorithmic role are all **unknown**. Largest single blocker for Open VAD RTL.
5. **Passband definition.** Band edges, the energy-proportion denominator and the passband "required threshold" behind
   `skip_band_energy_thresh` are not stated, and no register field holds the threshold value.
6. **Algorithm internals.** TRM 45.3 names three stages (energy threshold check, FFT, LTSD) but gives **no** FFT length,
   no window, no frame overlap, no LTSD formula, no noise-estimator structure and no numeric precision. The TRM register
   summary lists only 5 of the ≥20 VAD registers that exist in public code, so even register *prose* is incomplete.
7. **`param_max_offset`** ([30:24], default 40) has no driver field and no TRM description.
8. **Data-path ownership.** Whether VAD processing *consumes* LP I2S memory contents or merely observes them is not
   stated (TRM 45.6.1 step 5 implies readability; mechanism unspecified).
9. **Interrupt behaviour under the driver.** Because the driver never enables `VAD_DONE_INT`/`VAD_RESET_DONE_INT`, their
   observable behaviour (rate, ordering vs wake-up, clear semantics) is **not demonstrated by any in-tree example or
   test**; only the register contract and the TRM sentence exist.
10. **`vad_cg_force_on` default 1** (clock gate forced on out of reset) has no documented power consequence.
11. **Which doc version to cite.** `en/latest` is unpinned and pointed at `master` @ `910013c2` on 2026-12-20 (one day
    before this audit); `en/stable` is pinned at **v6.1.1**. Any statement sourced to `en/latest` should be re-verified
    against `en/stable` or a specific tag before being frozen into an RTL specification.
12. **No official VAD example exists** in `examples/` at this commit (checked `examples/peripherals` and
    `examples/system/ulp/lp_core`). The only runnable in-tree VAD code is a component test app gated by
    `CONFIG_TEST_LP_CORE_VAD_ENABLE` (`sdkconfig.ci.lp_vad`), plus a 3-line LP-core stub
    (`lp_core/test_main_vad.c`). Reproducing documented behaviour from an official example is therefore **not possible**.
