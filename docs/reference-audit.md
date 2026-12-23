# Open VAD RTL — Phase 1 Reference Audit
### Landscape survey of open hardware and academic VAD / always-on-audio work

Audit date: 2026-12-21 (Asia/Shanghai). Repositories were inspected via shallow `git clone` plus local file inspection; paper-level facts come from abstracts or bibliographic metadata only, as marked per candidate.

**Status ladder (exactly one level per candidate):** 1 concept/paper only · 2 RTL or source code present · 3 simulated · 4 synthesized · 5 FPGA-verified · 6 fabricated silicon. A design that only simulates is not a chip.
**Evidence labels:** `[src]` verified from source (repo/licence/primary metadata) · `[abs]` abstract or bibliographic record only, full text not read · `[nv]` not verifiable in this session.

---

## 1. Search method (reproducible)

**GitHub repository search** — `https://api.github.com/search/repositories?q=<q>&per_page=6-8` (unauthenticated; IP-shared 60 req/h + 10 req/min search limit). Queries: `voice activity detection Verilog`; `voice activity detection SystemVerilog`; `goertzel filter bank`; `PDM decimation microphone`; `keyword spotting FPGA`; `always-on audio hardware`; `voice activity detection language:Verilog`; `VAD verilog FPGA`; `cochlea FPGA neuromorphic auditory`; `speech detection hardware Verilog`; `wake word FPGA verilog`; `activity detection audio verilog`; `energy detector VAD hardware`; `Tartar keyword spotting`; `multirate state space PDM speech`. **5 of 15 queries returned `API rate limit exceeded`. GitHub *code* search (`/search/code`) requires authentication and was never available** — only repository name/description metadata was searchable. This bounds §5.

**Direct clone + inspection** (primary repository evidence; `find`/`grep`/`wc`/`git rev-parse HEAD`): `vision-agh/NAS-GNN-KWS` (HEAD `83228f6541020cb90bdce86fb0f5f829b9835373`); `saman-fuyal/fpga-audio-filter` (`019e7262921f03c00155d612e8e2113d28248a51`); `hesscharlie/ASIC_Compressor` (`d4fca5c0184a650fe97b4b58b5687d0e23f00f5c`); `BrunoNunesdaSilva427/sub2k-kws` (`faef1ec9d9409214fc623f800ef1631cef609776`); `Xilinx/finn` (`893210c3918371cde59fdb58731393e77e5b6042`); `fastmachinelearning/hls4ml` (`bc89f01991675584e7c9a2163519d2fcd4535ddf`). `RTC-research-group/OpenNAS` **clone failed (network error)**; only repository metadata was obtained (GitHub REST repository endpoint), so its internals remain unverified.

**arXiv API** (open, no key) — `http://export.arxiv.org/api/query?search_query=<q>` and `?id_list=<ids>`. Queries: `all:"voice activity detection" AND all:FPGA`; `… AND all:ASIC`; `all:Goertzel AND all:FPGA`; `all:Goertzel AND all:"filter bank"`; `all:"keyword spotting" AND all:FPGA`; `all:"always-on" AND all:audio AND all:hardware`; `all:"wake word" AND all:hardware`; `all:"PDM" AND all:microphone AND all:"hardware implementation"`; `all:"neural" AND all:"voice activity detection" AND all:accelerator`; `all:"speech activity detection" AND all:hardware`. `id_list`: `2605.09570, 2612.01391, 2611.38733, 2608.28472, 2206.02639, 2303.01356` (one batch returned HTTP 429; retried with delays).

**Web search** (host tool, 5 batches / 23 queries), including: `FPGA implementation voice activity detection Verilog RTL`; `Goertzel filter bank FPGA hardware implementation paper`; `PDM microphone voice activity detection hardware implementation`; `always-on voice activity detection ASIC sub-micro watt low power`; `open source VAD RTL github verilog voice activity detection repository`; `SkyWater open MPW shuttle speech keyword spotting ASIC caravel`; `Tiny Tapeout voice activity detection or Goertzel design sky130 submitted`; `always-on voice activity detection analog front-end ASIC paper micro watt wake-up`; `PULP open source always-on audio keyword spotting RTL pulp-platform`; `ISSCC always-on voice activity detector chip micro watt`; `Meoni Pilato Fanucci low power voice activity detector portable applications IGLOO nano FPGA power consumption`; `EchoChat audio SoC keyword spotting accelerator ultra low latency low power abstract`; `FINN Xilinx open source binarized neural network dataflow license keyword spotting FPGA`; `hls4ml open source license FPGA machine learning codesign MLPerf Tiny keyword spotting`; `Stable Implementation Of Voice Activity Detector using Zero-Phase Zero Frequency Resonator On FPGA authors institution`; `silero-vad github license MIT snakers4 repository`; `webrtcvad … license BSD fixed point`; `openlane sky130 audio or voice activity detection design tapeout open MPW`; `open source voice activity detection IP core RTL Verilog SystemVerilog FPGA github 2026`; `Tiny Tapeout design keyword spotting or audio activity detection sky130 submitted project`; `open hardware always-on audio front-end analog ASIC open source repository`.

**Page fetches** — `https://arxiv.org/abs/2605.09570` fetched successfully (abstract, DOI, journal ref). IEEE / ACM / Springer full texts were **not** fetched (paywalled or slow); abstracts and bibliographic records used instead and marked `[abs]`.

---

## 2. Summary table

| # | Candidate | Status | Artifact | Language | License | Relevance |
|---|---|---|---|---|---|---|
| 1 | NAS-GNN-KWS (AGH/Seville) | **5** FPGA-verified | repo + paper | SystemVerilog/VHDL | MIT | High |
| 2 | fpga-audio-filter (Fuyal) | **5** FPGA-verified (+**4** ASIC GDS) | repo + report | Verilog | MIT | High |
| 3 | ASIC_Compressor | **3** simulated | repo, no README/licence | Verilog | no licence file found | Medium |
| 4 | sub2k-kws | **2** code present | firmware + host | Arduino C++, Python | MIT | Medium |
| 5 | OpenNAS | **2** RTL generator | metadata only | C# → VHDL | GPL-3.0 | Medium |
| 6 | FINN (Xilinx/AMD) | **5** FPGA-verified | repo + HDL + tb | HLS/RTL, Python | BSD-3-Clause | Medium |
| 7 | hls4ml (FastML) | **5** FPGA-verified | repo | Python + HLS/C++ | Apache-2.0 | Medium |
| 8 | ZP-ZFR VAD on FPGA (Jabbar 2023) | **5** paper claim | none found | Verilog | n/a (paper) | Medium |
| 9 | ZP-ZFR on FPGA (Jabbar & Sharma 2022) | **5** paper claim | none found | Verilog | n/a (paper) | Low |
| 10 | Meoni PRIME 2018 low-power VAD | **5** paper claim | none found | HDL unnamed | n/a (paper) | High |
| 11 | Meoni 2019 PDM audio front end | **5** paper claim | none found | HDL unnamed | n/a (paper) | Medium |
| 12 | AAD-KWS (Shan et al.) | **6** fabricated silicon | none found | ASIC 28 nm | n/a (paper) | High |
| 13 | PKU ISSCC 2025 161 nW VAD | **6** fabricated silicon | none found | ASIC | n/a (paper) | High |
| 14 | ECNU/Fudan 51 nW VAD AFE | **3** simulated (post-layout) | none found | analog 65 nm | n/a (paper) | High |
| 15 | Fudan dual-mode VAD AFE | **3** simulated | none found | analog 65 nm | n/a (paper) | High |
| 16 | EchoChat audio SoC | **3** simulated (post-layout) | none found | ASIC 40 nm | n/a (paper) | Medium |
| 17 | POLYN NASP NV-VAD 100 | **6** fabricated silicon | none (closed) | ASIC + PDM/I2S | proprietary | Medium |

**Nothing reached level 6 with an open artifact; the only open artifacts are levels 2–5.**

---

## 3. Candidates in detail

### C1 — NAS-GNN-KWS: end-to-end FPGA keyword spotting with a neuromorphic auditory sensor
- **URL/ID:** https://github.com/vision-agh/NAS-GNN-KWS · commit `83228f6541020cb90bdce86fb0f5f829b9835373` · arXiv:2605.09570 · DOI 10.48550/arXiv.2605.09570 · journal ref ARC 2026, LNCS 16514, DOI 10.1007/978-3-032-29365-7_8 `[src]`
- **Authors/institution:** Wiktor Matykiewicz, Piotr Wzorek, Kamil Jeziorek, Tomás Muñoz, Antonio Rios-Navarro, Angel Jiménez-Fernández, Tomasz Kryjak — AGH University of Krakow (PL) and University of Seville (ES); repo copyright "Computer Vision Laboratory" `[src]`
- **License:** MIT (repo `LICENSE`, "Copyright (c) 2026 Computer Vision Laboratory") `[src]`
- **Language:** SystemVerilog + VHDL (78 HDL files) + Python (32 files) for model training; the NAS block is generated by OpenNAS, the FPGA–PC USB interface by `okaertool` `[src]`
- **Status:** **5 FPGA-verified** — README states the hardware part implements the NAS/GCNN system on FPGA and the Tcl flow runs synthesis → implementation → bitstream `[src]`
- **Simulation:** `HW/tb/` holds `kws_ut.sv`, `gcnn_ut.sv`, `gru_tb.sv`, `graph_gen_ut.sv` plus stimulus/expected data (`input_events.txt`, `filtered_events.txt`, `graph_out.txt`) `[src]`
- **Synthesis:** `HW/tcl/build_*.tcl` / `run_*.tcl` launch `synth_1` and `impl_1 -to_step write_bitstream` (Vivado); default part `xc7a200tfbg484-1` (Artix-7 200T); alternate constraint sets for a ZCU (Zynq UltraScale+) board and an Opal Kelly XEM7310 (`ok_constr.xdc`) `[src]`
- **FPGA:** Artix-7 200T / ZCU / XEM7310 wrappers; paper reports **87.43% accuracy after quantization** (Google Speech Commands v2 through the neuromorphic sensor), **latency <35 µs**, **average power 1.12 W** `[abs]`
- **Silicon:** none.
- **Relevance — High.** The only open-source, MIT-licensed, testbench-backed *end-to-end* always-on audio front end (event-based cochlea) plus neural classifier on FPGA; but it is a full GNN pipeline, not a small VAD, and 1.12 W is far above an always-on target.

### C2 — fpga-audio-filter: real-time PDM MEMS microphone filter chain on FPGA and SKY130
- **URL/ID:** https://github.com/saman-fuyal/fpga-audio-filter · commit `019e7262921f03c00155d612e8e2113d28248a51` `[src]`
- **Authors/institution:** Saman Fuyal, Dept. of Electrical and Electronics Engineering, Kathmandu University (single author) `[src]`
- **License:** MIT ("Copyright (c) 2026 Saman Fuyal") `[src]`
- **Language:** Verilog (20 HDL files under `rtl/`), Python reference model (24 files), Tcl/Vivado scripts, plus the author's own report `docs/report/paper.pdf` / `paper.docx` `[src]`
- **Status:** **5 FPGA-verified** for the microphone chain; the ASIC core `rtl/fir_par.v` separately reached **4 synthesized** (SKY130 GDS produced, never fabricated).
- **Simulation:** five testbenches — CIC, FIR, whole chain, top level driven through real pins with a PDM microphone model and a UART host model, plus the ASIC-core testbench; results claimed bit-exact against the Python model, with a GitHub Actions regression on every push `[src]`
- **Synthesis:** Vivado 2018.2 post-route on Nexys A7-50T (`xc7a50ticsg324-1L`): **1948 LUT, 2191 FF, 18 DSP48E1, 10.5 BRAM**, 100 MHz met with WNS **1.462 ns** (≈117 MHz Fmax), **post-route power estimate 0.095 W** (dynamic 0.033 + static 0.062 W) — tool report, *not* a board measurement `[src, results/fpga_results.json]`. ASIC: LibreLane config for SKY130, Yosys 0.70 log using `sky130_fd_sc_hd` cells, chip area **85,839.83 µm²** (11.99% sequential), `asic/results/fir_par.gds` present (≈25.8 MB) `[src]`
- **FPGA:** Nexys A7-50T with measured on-board audio runs saved as JSON/PDF (e.g. 1 kHz run SNR 37.3 dB, THD −14.7 dB, SINAD 14.7 dB) `[src]`
- **Silicon:** none — GDS exists; no shuttle, run, die photo or measurement.
- **Relevance — High.** The best-evidenced open PDM front end found (fixed-point CIC + FIR, bit-exact model, FPGA-verified, SKY130-ready) and a directly reusable decimation stage — but it contains no activity-detection logic.

### C3 — ASIC_Compressor: PDM → CIC decimation → IMA ADPCM encoder
- **URL/ID:** https://github.com/hesscharlie/ASIC_Compressor · commit `d4fca5c0184a650fe97b4b58b5687d0e23f00f5c` (first commit 2024-03-26) `[src]`
- **Authors/institution:** GitHub user `hesscharlie`; no affiliation stated `[nv]`
- **License:** **no licence file found** (no LICENSE/COPYING in the repository) `[src]`
- **Language:** Verilog (3 modules) + one SystemVerilog testbench, 942 lines total `[src]`
- **Status:** **3 simulated** — only a testbench exists; no synthesis script, constraints, README or ASIC evidence despite the repository name `[src]`
- **Simulation:** `tb_CICADPCM_Wrapper.sv` (85 lines) drives `CIC_ADPCM_Wrapper` with a 1-bit PDM input and checks the 4-bit PCM output `[src]`
- **Synthesis / FPGA / Silicon:** none found.
- **Relevance — Medium.** A compact PDM-domain datapath (1-bit in, decimated/compressed out) conceptually close to a PDM activity front end, but it performs compression not detection, and carries no licence — reuse needs the author's permission.

### C4 — sub2k-kws: 8-band Goertzel filter bank wake-word firmware in 2 KB SRAM
- **URL/ID:** https://github.com/BrunoNunesdaSilva427/sub2k-kws · commit `faef1ec9d9409214fc623f800ef1631cef609776` (first commit 2026-07-31) `[src]`
- **Authors/institution:** Bruno Nunes da Silva (repo copyright holder); part of the "DevSoft JARVIS AI" experiment series `[src]`
- **License:** MIT ("Copyright (c) 2026 Bruno Nunes da Silva") `[src]`
- **Language:** Arduino C++ firmware (`firmware/sub2k_kws/sub2k_kws.ino`, 63 lines) + Python host (numpy/scipy, 6 files) `[src]`
- **Status:** **2 source code present, no HDL.** README "Status" lists the v1 serial-fed classifier and the full PC pipeline as done; the **v2 "fully embedded" mode (on-device ADC sampling + energy VAD + on-device Goertzel) is an explicit future target, not implemented** `[src]`
- **Simulation:** none (no testbench); host scripts only, incl. `pc/send_test_vector.py` `[src]`
- **Synthesis / FPGA / Silicon:** none — the target is an ATmega328P MCU, not an FPGA/ASIC.
- **Relevance — Medium.** The closest found thing to a *fixed-point Goertzel filter bank* wake-word design, and a useful reference for the 8-band 300–3000 Hz layout and 205-sample framing (8 kHz) — but the arithmetic is split: the Goertzel sums run in float64 on the PC (`REF_MAX = 90000.0`, `np.clip(... * 255)` → uint8), and only the template-distance decision (`uint32` squared Euclidean distance vs `PROGMEM` template) runs on the MCU. The README's "int8 / no floating point" framing describes intended device-side arithmetic, not the shipped v1 pipeline; the fixed-point claim is **not yet demonstrated in hardware**.

### C5 — OpenNAS: open-source NAS (neuromorphic auditory sensor) VHDL generator
- **URL/ID:** https://github.com/RTC-research-group/OpenNAS `[src: GitHub REST metadata]`
- **Authors/institution:** `RTC-research-group` (research group; exact institution not verified) `[nv]`
- **License:** **GPL-3.0** (GitHub API licence field `spdx_id: GPL-3.0`) `[src]`
- **Language:** C# generator emitting VHDL `[src]`
- **Status:** **2 RTL present (as a generator)** — description "OpenN@S: Open-source software to NAS automatic VHDL code generation"; 31 stars, last updated 2026-12-15 `[src]`
- **Simulation / Synthesis:** `[nv]` — clone failed on a network error; internals not inspected.
- **FPGA:** indirect — C1's repo states its NAS implementation was generated with OpenNAS and deployed on FPGA `[src for C1; not verified for OpenNAS itself]`
- **Silicon:** none.
- **Relevance — Medium.** This is the open front end C1 actually uses; if the project wants an event-based always-on auditory front end, this is the upstream generator — but **GPL-3.0** copyleft conflicts with permissive-only reuse.

### C6 — FINN: dataflow QNN compiler for FPGA (Xilinx/AMD)
- **URL/ID:** https://github.com/Xilinx/finn · commit `893210c3918371cde59fdb58731393e77e5b6042` `[src]`
- **Authors/institution:** Xilinx Inc. / Advanced Micro Devices, Inc. (FINN contributors) `[src: LICENSE.txt]`
- **License:** **BSD-3-Clause** (LICENSE.txt carries the three standard clauses incl. "Neither the name of FINN nor the names of its contributors…") `[src]`
- **Language:** 149 HDL files (RTL + HLS templates), 411 Python, 4 C/C++ `[src]`
- **Status:** **5 FPGA-verified** — RTL/HLS templates, testbenches and XDC constraints are in-repo; deployment results are reported in the MLPerf Tiny FPGA-ML paper `[src for repo; abs for deployment]`
- **Simulation:** testbenches present, e.g. `finn-rtllib/skid/skid_tb.sv`, `finn-rtllib/pad/tb/pad_tb.sv`, `finn-rtllib/requant/sim/requant_tb.sv` `[src]`
- **Synthesis:** XDC constraints in `finn-rtllib` (e.g. `thresholding/hdl/thresholding.xdc`); Vitis HLS/Vivado toolchain `[src]`
- **FPGA:** MLPerf Tiny paper reports KWS / anomaly detection / image tasks on **PYNQ-Z2** and **Arty A7-100T**, latencies as low as **20 µs**, energy as low as **30 µJ per inference** `[abs]`
- **Silicon:** none.
- **Relevance — Medium.** A permissively licensed KWS-accelerator generator with a strong low-latency record — a plausible backend for a neural-VAD option, but it targets classifier inference, not PDM/Goertzel activity detection, and needs the full FINN/HLS toolchain.

### C7 — hls4ml: ML→FPGA HLS codesign workflow (FastML)
- **URL/ID:** https://github.com/fastmachinelearning/hls4ml · commit `bc89f01991675584e7c9a2163519d2fcd4535ddf` · Zenodo record 24467770 (v1.3.1, 2026-11-23) `[src]`
- **Authors/institution:** FastML Team (Fast Machine Learning Lab, multi-institution) `[src]`
- **License:** **Apache-2.0** (LICENSE text "Apache License, Version 2.0, January 2004") `[src]`
- **Language:** Python (452 files) + HLS/C++ templates (21) + a small HDL template set (10) `[src]`
- **Status:** **5 FPGA-verified** (deployment evidence in the MLPerf Tiny paper; the repo itself is a compiler).
- **Simulation:** `test/board/vitis_unified_hw_test.py` (hardware board test); `test/pytest/` with `synthesis_helpers.py` and CI templates `[src]`
- **Synthesis:** HLS/XLS constraint templates, e.g. `hls4ml/templates/xls/constraints.xdc` `[src]`
- **FPGA:** via the MLPerf Tiny paper (PYNQ-Z2, Arty A7-100T; ~20 µs latency / ~30 µJ per inference for KWS) `[abs]`
- **Silicon:** none.
- **Relevance — Medium.** A permissive (Apache-2.0) path from a trained small model to FPGA/ASIC HLS if the project picks a learned VAD; no PDM/Goertzel front end and no always-on-specific power work.

### C8 — "Stable Implementation of Voice Activity Detector using Zero-Phase Zero Frequency Resonator on FPGA"
- **URL/ID:** IEEE, DOI **10.1109/rtc58825.2023.10304243** (2023 IEEE RTC at IIT) `[abs]`
- **Authors/institution:** Syed Abdul Jabbar, Purva Barche, Krishna Gurugubelli, Syed Azeemuddin, Anil Kumar Vuppala `[src: IEEE abstract metadata]`; affiliations `[nv]`
- **License:** n/a (paper). No artifact found.
- **Language:** **Verilog** (stated in the abstract) `[abs]`
- **Status:** **5 FPGA-verified** by the paper's claim ("implemented on hardware"); **no artifact is available** — repository search found no matching code.
- **Simulation:** not reported at abstract level; no artifact to inspect.
- **Synthesis:** Vivado 2021.1 `[abs]`
- **FPGA:** Nexys Video Artix-7 board, TIMIT database, Verilog `[abs]`
- **Silicon:** none.
- **Relevance — Medium.** A genuine IIR-based VAD in Verilog on FPGA with low reported complexity — but **semantic caveat**: the abstract defines the task as deciding whether a speech signal contains *voiced or unvoiced segments* (epoch/voicing detection), which is **not** the same target as speech/non-speech VAD. Use with care.

### C9 — "Implementation of Zero-Phase Zero Frequency Resonator Algorithm on FPGA"
- **URL/ID:** ACM, DOI **10.1145/3549206.3549217**, IC3-2022, pp. 49–53 `[src: ACM bibliographic record]`
- **Authors/institution:** Syed Abdul Jabbar, Purva Sharma `[src]`; affiliations `[nv]`
- **License:** n/a (paper). No artifact found.
- **Language:** Verilog (per the paper's stated implementation) `[abs]`
- **Status:** **5 FPGA-verified** by paper claim; no artifact.
- **Simulation / Synthesis / FPGA / Silicon:** abstract-level only; the board model is not stated in the metadata read. Full text not read (paywalled).
- **Relevance — Low.** Same ZP-ZFR lineage and the same voiced/unvoiced (not speech/non-speech) task definition as C8; included for completeness of the lineage.

### C10 — "A low power Voice Activity Detector for portable applications" (Meoni et al., PRIME 2018)
- **URL/ID:** DOI **10.1109/PRIME.2018.8430328**, PRIME 2018, Prague `[abs]`
- **Authors/institution:** Gabriele Meoni, Luca Pilato, Luca Fanucci; affiliation `[nv]`
- **License:** n/a (paper). No artifact found.
- **Language:** HDL not named in the abstract (FPGA implementation on IGLOO nano) `[abs]`
- **Status:** **5 FPGA-verified** by paper claim; no artifact.
- **Simulation / Synthesis:** not reported at abstract level.
- **FPGA:** Microsemi **IGLOO nano FPGA**, power **0.559 mW**; features are frame energy, maximum absolute signal finite difference and maximum absolute squared signal finite difference, classified by a low-power/low-area **serial logistic regression** classifier `[abs]`
- **Silicon:** none.
- **Relevance — High.** The closest published match to a tiny *feature + linear classifier* always-on VAD on FPGA with a sub-mW figure — exactly this project's regime. With no artifact, the design must be re-derived from the paper.

### C11 — "Fully Digital Low-Power Implementation of an Audio Front-End for Portable Applications"
- **URL/ID:** Springer, DOI **10.1007/978-3-030-11973-7_52**, LNEE vol. 573 (first online 2019-05-11) `[abs]`
- **Authors/institution:** Gabriele Meoni, Luca Pilato, Gabriele Ciarpi, Alessandro Palla, Luca Fanucci; affiliation `[nv]`
- **License:** n/a (paper). No artifact found.
- **Language:** fully digital implementation; HDL not named at abstract level.
- **Status:** **5 FPGA-verified** by paper claim; no artifact.
- **FPGA:** Microsemi **IGLOO nano FPGA**, **2.264 mW**; acquires audio from a **four PDM-microphone array** and implements two-channel processing (beamforming), with VAD among the listed keywords `[abs]`
- **Silicon:** none.
- **Relevance — Medium.** Shows a PDM-mic-array digital front end with VAD at 2.3 mW on a very small FPGA — relevant to the PDM + multi-mic architecture question, but the paper is the only artifact.

### C12 — AAD-KWS: sub-µW keyword-spotting chip with an embedded acoustic activity detector
- **URL/ID:** NSTL bibliographic record (hsgx.nstl.gov.cn, paper id `bd9c001d78b59ee82085f1c3b9f928c0`): *"AAD-KWS: A Sub-μW Keyword Spotting Chip With an Acoustic Activity Detector Embedded in MFCC and a Tunable Detection Window in 28-nm CMOS"* `[abs]`
- **Authors/institution:** Weiwei Shan, Junyi Qian, Lixuan Zhu, Jun Yang, Cheng Huang, Hao Cai `[src: NSTL record]`; institution line truncated in the record `[nv]`
- **License:** n/a (paper). No artifact found.
- **Language:** ASIC, 28 nm CMOS `[abs]`
- **Status:** **6 fabricated silicon** — inferred from "…Chip … in 28-nm CMOS" in the title and the journal-paper record; **full text not read**, so measured-silicon claims are not confirmed here.
- **Simulation / Synthesis / FPGA:** not reported at the level read.
- **Silicon:** 28-nm CMOS chip; exact venue, die photo and measurement table `[nv]`.
- **Relevance — High.** A production-style ASIC that literally co-integrates an *acoustic activity detector* with MFCC-based KWS under a sub-µW budget — the closest published analogue of the project's target function, but closed.

### C13 — PKU ISSCC 2025: 161 nW noise-robust voice-activity detection
- **URL/ID:** ISSCC 2025 paper as listed by Peking University: *"A 0.22mm² 161nW Noise-Robust Voice-Activity Detection Using Information-Aware Data Compression and Neuromorphic Spatial-Temporal Feature Extraction"* `[abs]`
- **Authors/institution:** Liu Ying, Li Jie, Zhang Qining — Peking University, School of Integrated Circuits and Beijing Advanced Innovation Center for Integrated Circuits `[src: PKU news listing]`
- **License:** n/a (paper). No artifact found.
- **Language:** ASIC (mixed-signal / neuromorphic feature extraction) `[src: listing]`
- **Status:** **6 fabricated silicon** (ISSCC papers of this class report measured chips); the listing gives no measurement detail and no die photo was verified.
- **Silicon:** ISSCC 2025, **0.22 mm²**, **161 nW** `[abs]`
- **Relevance — High.** A state-of-the-art always-on VAD power point (≈0.16 µW) using information-aware compression plus neuromorphic spatio-temporal features — a useful power/area benchmark, and closed.

### C14 — ECNU/Fudan: 51 nW feature-extraction analog front end for VAD
- **URL/ID:** ISCAS 2026, DOI **10.1109/ISCAS66217.2026.11562989**; ECNU research-output page `[src: institutional record]`
- **Authors/institution:** Xuhaohan Wang, Zirui Dong, Xing Wu, Liangjian Lyu — Fudan University and East China Normal University (School of Integrated Circuit Science and Engineering) `[src]`
- **License:** n/a (paper). No artifact found.
- **Language:** analog AFE in **65 nm CMOS** (envelope detector + zero-crossing detector) `[src]`
- **Status:** **3 simulated (post-layout)** — the record says **"Post-simulation results indicate…"**; no silicon measurement is claimed. Explicitly *not* a fabricated chip.
- **Simulation:** post-layout simulation; the digital backend consumes the envelope and zero-crossing-rate features `[src]`
- **Synthesis / FPGA:** not applicable (analog) / none.
- **Silicon:** 65 nm CMOS, **0.14 mm²** active area, **51 nW from 1 V**, NEF 4.6; VAD hit rates **95.1% / 91.9%** speech/non-speech at 10 dB SNR with babble noise `[src]`
- **Relevance — High.** Directly attacks the hardest part of an always-on front end: reducing feature bandwidth from **4 kHz to 200 Hz** (envelope) so the ADC and digital backend can run far slower — a strong precedent for a PDM/envelope-domain VAD.

### C15 — Fudan: dual-mode analog front end for a VAD system
- **URL/ID:** IEEE ASICON 2025, DOI **10.1109/asicon66040.2025.11326280** `[abs]`
- **Authors/institution:** Zirui Dong, Xuhaohan Wang, Fan Ye — Fudan University, College of Integrated Circuits & Micro-Nano Electronics `[src: IEEE abstract metadata]`
- **License:** n/a (paper). No artifact found.
- **Language:** analog AFE in **65 nm CMOS** `[abs]`
- **Status:** **3 simulated.** The abstract says "Implemented in 65-nm CMOS … consumes 55 nW", but the only validation described is **"co-simulation with real voice signals"**; no silicon measurement is stated. The wording is **ambiguous** and treated conservatively as simulated.
- **FPGA / Silicon:** none reported. ULP mode **55 nW**, gain 32–50 dB, NEF 4.6; HP mode gain 36–56 dB, 7.03 µV input-referred noise, NEF 3.1 `[abs]`
- **Relevance — High.** The dual-mode always-on (event detection) → high-performance (on voice onset) structure is a reusable architectural pattern for a two-stage VAD front end.

### C16 — EchoChat: intelligent audio SoC with an ultra-low-latency KWS accelerator
- **URL/ID:** arXiv:2612.01391 (2026-12-01) `[src: arXiv API]`
- **Authors/institution:** Huihong Liang, Longtao Huang, Zhiyi Zeng, Youquan Wang, Dongxuan Jia, Shida Zhong, Luping Xiang, Kun Yang, Tao Yuan `[src]`; affiliations `[nv]`
- **License:** n/a (arXiv paper). No artifact found.
- **Language:** ASIC SoC, **40 nm CMOS** `[src: arXiv abstract]`
- **Status:** **3 simulated (post-layout)** — "Post-layout simulations in a 40 nm CMOS process show…"; no tape-out or measurement claimed.
- **Simulation:** post-layout; model-level optimizations claim 98.3% memory reduction and 98.2% computation-speed improvement `[src]`
- **Synthesis / FPGA:** none reported.
- **Silicon:** 40 nm CMOS post-layout: **2.98 ms latency**, **28.33 µW power**, **0.28 mm²** area `[src]`
- **Relevance — Medium.** A current (Dec 2026) KWS-accelerator power/latency point and a reference for pipelined/diagonal computation, but it is a classifier accelerator rather than an activity detector, and no artifact exists.

### C17 — POLYN Technology NASP NeuroVoice VAD (NV-VAD 100)
- **URL/ID:** product coverage, cnx-software.com, 2025-12-18 `[commercial news source]`
- **Authors/institution:** POLYN Technology (vendor) `[commercial news source]`
- **License:** proprietary / closed — no open artifact.
- **Language:** ASIC ("Neuromorphic Analog Signal Processor"), analog + digital cores.
- **Status:** **6 fabricated silicon** (shipping commercial part per the specification listing); no independent measurement verified.
- **Silicon/FPGA:** **30–35 µW** power, **1.2 mm²** die, PDM/I2S audio interfaces, 8 ms VAD frames, 25 ms voice-detection delay, SPI/I2C configuration, JTAG debug, standby/sleep/low-power/active modes `[commercial news source]`
- **Relevance — Medium.** The only found *shipping* always-on VAD ASIC with a PDM input — the most direct commercial benchmark for the project's interface and power target — but entirely closed.

---

## 4. Adjacent references (non-hardware, or not activity detection)

- **Silero VAD** — https://github.com/snakers4/silero-vad, MIT ("License :: OSI Approved :: MIT License" in `pyproject.toml`; PyPI states "Published under permissive license (MIT)"). Software neural VAD (PyTorch/ONNX); algorithm and accuracy reference, no RTL. `[src]`
- **WebRTC VAD** — the C implementation inside WebRTC (BSD-style licence per WebRTC's own terms) and the `webrtcvad` Python wrapper (MIT per PyPI). The upstream C source's exact licence text was **not verified** from its primary repository here. The classic fixed-point GMM VAD reference algorithm.
- **"Compressed, Real-Time Voice Activity Detection with Open Source Implementation for Small Devices"** — iWOAR 2023, DOI 10.1145/3615834.3615835; author tags include "open source VAD" and "model compression"; software CNN for small devices. `[abs]`
- **Tartar** — arXiv:2611.38733 (2026-11-28), Charalampos Bezaitis, Magnus Själander, Di Liu, Yaman Umuroglu. Raw-waveform KWS (no FFT front end), 95.93% on Google Speech Commands v2; the abstract claims "a lossless compression technique and its hardware implementation". **No repository found** for that hardware implementation → recorded as paper/model only.
- **Multirate state-space models for PDM speech** — arXiv:2608.28472 (2026-08-28), Ludovic Boulanger, Sean U. N. Wood. Processes single-bit PDM directly, explicitly to avoid PDM→PCM low-pass filtering and decimation overhead on resource-constrained hardware. Highly relevant to a PDM-domain front end, but **no artifact found**.
- **Goertzel filter bank channelizer** — arXiv:2303.01356 (2023-03-02), Ferreyro et al. (incl. O. Sander, N. Karcher; institution `[nv]`). FPGA implementation of a bank of many Goertzel filters, described as resource-efficient and scalable to thousands of channels; domain is cryogenic sensor read-out, not audio; **no repository found**. The strongest located evidence on Goertzel-bank hardware cost and scaling.
- **Continuous-Time Analog Filters for Audio Edge Intelligence: Review on Circuit Designs** — arXiv:2206.02639 (2022-06-06), Kwantae Kim, Shih-Chii Liu. Review of continuous-time analog filter feature extractors for always-on edge audio ICs; a bibliography entry point for the analog option, not an implementation.
- **LibriVAD** — arXiv:2512.17281 (2025-12-19), Ioannis Stylianou, Achintya kr. Sarkar, Nauman Dawalatabad, James Glass. Open dataset plus deep-learning VAD benchmarks; evaluation corpus, not hardware.

---

## 5. Coverage gaps

1. **PDM hardware activity detection — no credible result.** Every PDM-related hardware hit is a *front end* (decimation/compression: C2, C3, C11) or PDM-domain *neural* processing (arXiv:2608.28472). No design was found that performs activity detection *in the PDM domain*. The searches executed; the gap is in the located literature, not in the search.
2. **Fixed-point VAD (as hardware) — thin.** The only fixed-point-adjacent artifact is C4, and its claim is only partly realised (host-side Goertzel is float64; the on-device path is a future target). Most fixed-point evidence sits inside KWS work (C6, C7, C16) rather than in a standalone fixed-point VAD design.
3. **Goertzel filter banks, hardware — one paper, one non-audio software artifact.** Found: arXiv:2303.01356 (FPGA Goertzel bank, cryogenic read-out, no repo) and C4 (software audio Goertzel bank, no HDL). **No open-source Goertzel-bank RTL was found.**
4. **Low-power voice wake-up hardware / KWS front ends — well covered** (C1, C6, C7, C12, C16, C17).
5. **Open-source neural VAD hardware — no credible result.** No open repository implementing a neural VAD in RTL/HLS was found. **Important limitation:** GitHub *code* search requires an authenticated token and was unavailable, so only repository name/description metadata was searchable; absence therefore **cannot be asserted** — an authenticated code search or a local grep over a curated clone set is the next step.
6. **Always-on audio front ends (analog or digital) — covered for analog** (C14, C15, ETH review) **and for digital PDM** (C2, C3, C11); the analog designs are post-simulation (level 3), not silicon.
7. **ASIC implementations of speech detection — covered but closed** (C12, C13, C17 fabricated; C14, C15, C16 simulated). **No open-source VAD ASIC was found**, and no open-PDK (SKY130/GF180/IHP) VAD design was located.
8. **Open-PDK / shuttle designs (Tiny Tapeout, Open MPW, ChipFoundry) — no VAD, Goertzel or KWS design found** in the searched submissions. A structural reason is recorded in a Tiny Tapeout overview: a single tile is ≈160×100 µm with roughly 1000–1500 standard cells, 8 in / 8 out pins, **no SRAM macro and no analog devices** — a multi-band Goertzel bank plus decision logic and buffering is a poor fit for one tile. This is a *reason* derived from the source's resource description, **not** a claim that no such submission ever existed.
9. **IEEE/ACM/Springer full texts — not read** (paywalled or slow): C8, C9, C10, C11, C12, C15 and the C13 ISSCC listing are abstract/metadata-level only, so their measured-silicon claims are *claims*, not independently confirmed facts.
10. **Google-hosted assets** — C1's dataset link points at Google Drive and was not exercised; whether those datasets remain reachable is unknown.

---

## 6. Uncertainties and unresolved questions

1. **C1 power figure.** "Average power consumption of 1.12 W" does not say whether it is a board measurement or a Vivado estimate, nor which of the three board variants (Artix-7 200T / ZCU / XEM7310) the numbers come from.
2. **C2 power figure.** 0.095 W is explicitly a Vivado post-route report (dynamic 0.033 + static 0.062 W), **not** measured. Board measurements exist for audio quality (SNR/THD/SINAD), not power.
3. **C12.** Venue, institution, die photo and measurement table were not verified; the level-6 label rests on "…Chip … in 28-nm CMOS" in the title. Full text not read.
4. **C15.** "Implemented in 65-nm CMOS" versus "co-simulation" cannot be resolved without the full text; level 3 may under- or over-state maturity.
5. **C13.** ISSCC-paper status rests on a university news listing, not on the paper itself.
6. **C5 (OpenNAS).** The clone failed on a network error, so simulation/synthesis/testbench content is unverified; only repository metadata (including GPL-3.0) is confirmed. Re-clone before relying on internals.
7. **C4 semantics.** The README says "int8" while the code quantizes to **uint8 0–255**; the "no floating point" claim covers the device decision stage only. Any reuse must re-derive the intended fixed-point Goertzel datapath rather than copy the Python.
8. **C8/C9 task definition.** These implement *voiced/unvoiced* (epoch) detection, a different task from speech/non-speech VAD; they should not be counted as VAD accuracy baselines without re-scoping.
9. **Maintenance status.** Commit dates are recorded per candidate (2024-03 to 2026-12); active maintenance was not established beyond last-update timestamps.
10. **Unsearched ground.** GitHub code search (auth required), Hugging Face hubs, OpenCores, and the full efabless Open MPW project list were not searched and could each contain a VAD-adjacent artifact. No absence claim is made for those sources.
11. **No open artifact at level 6.** Every fabricated design found (C12, C13, C17) is closed and every open artifact is level ≤5. The "open VAD RTL" target therefore has **no directly reusable upstream to fork**; the realistic inputs are C2 (PDM decimation + SKY130 flow), C10/C14/C15 (architecture), and C12/C13/C17 (power/area benchmarks).

---

## 7. Source list

**Repositories (locally inspected unless noted):** github.com/vision-agh/NAS-GNN-KWS · github.com/saman-fuyal/fpga-audio-filter · github.com/hesscharlie/ASIC_Compressor · github.com/BrunoNunesdaSilva427/sub2k-kws · github.com/Xilinx/finn · github.com/fastmachinelearning/hls4ml · github.com/RTC-research-group/OpenNAS *(metadata only; clone failed)* · github.com/snakers4/silero-vad *(metadata only)*

**Papers / records:** arXiv:2605.09570 (DOI 10.48550/arXiv.2605.09570; journal-ref DOI 10.1007/978-3-032-29365-7_8) · arXiv:2612.01391 · arXiv:2611.38733 · arXiv:2608.28472 · arXiv:2303.01356 · arXiv:2206.02639 · arXiv:2512.17281 · arXiv:2206.11791 · IEEE DOI 10.1109/rtc58825.2023.10304243 · ACM DOI 10.1145/3549206.3549217 · ACM DOI 10.1145/3615834.3615835 · DOI 10.1109/PRIME.2018.8430328 · DOI 10.1007/978-3-030-11973-7_52 · DOI 10.1109/ISCAS66217.2026.11562989 · DOI 10.1109/asicon66040.2025.11326280 · NSTL record for AAD-KWS (28 nm CMOS) · Peking University news listing of ISSCC 2025 papers · cnx-software.com, 2025-12-18 (POLYN NASP NeuroVoice VAD NV-VAD 100)
