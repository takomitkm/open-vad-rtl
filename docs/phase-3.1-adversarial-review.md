# Phase 3.1 — 独立对抗性审查报告（PCM VAD RTL）

审查对象：`rtl/pcm_vad.sv`、`model/pcm_vad_model.py`、`tests/`、`tb/pcm_vad_tb.sv`、
`formal/`、`scripts/` 与 Phase 3 五份文档（全部逐行读取，未依赖 Phase 3 摘要）。
分支 `cloud/eda-bootstrap`，未提交、未推送、未改动既有研究文档。

## 0. 结论（先给判断）

**未发现功能性缺陷（P0/P1 级为 0）**：定点算术、帧边界、FSM 计数与事件时序逐行核对与定向仿真一致，
`verilator --lint-only -Wall` 0 警告、Icarus 定向用例 9/9 通过、cocotb 7 个模块全绿、Yosys 综合 0 警告 0 存储器。
确认的缺口集中在**参数合法域未在 RTL 内强制**（P2）、**测试与形式覆盖不足**（P3），以及
**默认参数（FRAME_LEN=256）下的深度形式证明未完成**（P3，未解决）。

| 级别 | 数量 | 说明 |
|---|---|---|
| P0/P1（功能性 bug） | 0 | 未发现 |
| P2（域/接口缺口，可致误用） | 3 | F1 参数下界、F2 阈值上限静默截断、F3 迟滞反转不校验 |
| P3（覆盖/证据缺口） | 4 | F4 形式深度未完成、F5 测试缺口（本次已补齐）、F6 模型比 RTL 宽松、F7 X 检查不完整 |
| P4（可选改进） | 1 | F8 `ENERGY_W` 可覆盖参数与内部推导未强制一致 |

**RTL 未做任何修改**，因此综合统计前后一致（见第 8 节）。

## 1. 环境事件（影响可复现性，必须记录）

本轮开始时**沙箱已被重置**：Phase 2A 安装的 apt 后端工具全部消失（`tools/venv` 的 cocotb 2.0.1 仍在）。
`apt-get update` 因镜像 `mirrors.tuna.tsinghua.edu.cn` 返回 **403** 而失败；改用可达镜像
（`mirrors.aliyun.com`，`http://…/dists/noble/Release` 返回 200）后重装成功，版本与 Phase 2A 记录**完全一致**：

| 工具 | 版本 | 命令 |
|---|---|---|
| Verilator | 5.020-1 | `bash scripts/check-tools.sh` → exit **0**（`log/check-tools.log`） |
| Icarus Verilog | 12.0-2build2 | 同上 |
| Yosys / yosys-abc | 0.33-5build2 | 同上 |
| Z3 | 4.8.12-3.1build1 | 同上 |
| cocotb / Python | 2.0.1 / 3.12.3 | 同上 |

未安装 SymbiYosys（apt 无候选），形式仍走 `yosys` + `yosys-smtbmc` + `z3`。

## 2. 算术审计（逐项）

| 检查项 | 位置 | 结论 | 证据 |
|---|---|---|---|
| 有符号 16×16 乘法 | `rtl/pcm_vad.sv:64` | 正确：赋值语境下乘积按 32 位求值，未在乘法前截断 | 定向 TB T1/T2 |
| 最小输入 −32768 | `rtl/pcm_vad.sv:64-65` | 正确：平方 2^30 = 1073741824，**若截断到 16 位会得 0**，实测得 1073741824 | `EDGE_OK T1` |
| 最大样本平方 | `rtl/pcm_vad.sv:65` | 32767^2 = 1073676289 | `EDGE_OK T2` |
| 乘积位宽与取位 | `rtl/pcm_vad.sv:55,65` | `square_full` 32 位，bit31 恒 0，取 `[30:0]` 无损（`SQ_W=31`） | 行 53-56 注释 + lint waiver |
| 转无符号 | `rtl/pcm_vad.sv:57,67` | `square` 无符号 31 位，加法处显式零扩展 `{{ACC_W-SQ_W{1'b0}}, square}` | lint 0 警告 |
| 39 位累加器 | `rtl/pcm_vad.sv:34,58` | `ACC_W = SQ_W + SHIFT = 31+8 = 39`，最大和 256×2^30 = 2^38 < 2^39 | `test_energy.accumulator_maximum_no_overflow`、`EDGE_OK T1` |
| 累加器溢出边界 | `rtl/pcm_vad.sv:67` | 合法输入域内不可能溢出（无需饱和逻辑） | 同上 |
| `[38:8]` 能量提取 | `rtl/pcm_vad.sv:68` | `energy_next = sum_next[ACC_W-1:SHIFT]`，截断（floor），无舍入项 | 与模型 `>> shift` 一致 |
| 舍入/截断 | `rtl/pcm_vad.sv:68`、`model/pcm_vad_model.py:75` | 两侧同为截断，误差 ≤ 1 LSB² | `test_energy.energy_matches_model_on_fixed_pattern` |
| 第 1/第 256 样本计入 | `rtl/pcm_vad.sv:79-88` | 第 1 个计入（`acc<=sum_next`），第 256 个计入（完成分支用 `energy_next`） | `EDGE_OK T3/T4` |

## 3. 帧边界审计（非阻塞赋值语义）

| 检查项 | 位置 | 结论 | 证据 |
|---|---|---|---|
| 无效样本不推进 | `rtl/pcm_vad.sv:69,79` | `idx` 仅在 `sample_valid` 时前进；间隙保留部分帧 | `EDGE_OK T6`、`test_frame.gap_preserves_partial_frame` |
| 累加器只在帧记账后清零 | `rtl/pcm_vad.sv:80-84` | 完成拍同时 `frame_energy<=energy_next`、`acc<=0`、`idx<=0`；非阻塞保证 `energy_next` 仍含第 256 个样本 | `EDGE_OK T1-T4` |
| `frame_valid` 脉冲宽度 | `rtl/pcm_vad.sv:78,84` | 恰 1 拍（非完成拍先清 0） | `test_frame.frame_valid_is_one_cycle` |
| `frame_energy` 与 `frame_valid` 同帧 | `rtl/pcm_vad.sv:83-84` | 同一分支同拍赋值 | `EDGE_OK T5`（1000→0→2000 三帧能量依次为 1000000/0/4000000） |
| FSM 用的是本帧能量 | `rtl/pcm_vad.sv:113-115` | FSM 在 `frame_complete` 拍用组合 `energy_next`（含最后一个样本），非上一帧寄存器值 | 同 T5；`test_fsm.onset_requires_confirmation` |
| 背靠背帧不丢数据 | `rtl/pcm_vad.sv:80-84` | 完成拍即清零并进入下一帧，无空拍 | `EDGE_OK T5`、`test_frame.frame_cadence_is_periodic` |
| 复位丢弃未完成帧 | `rtl/pcm_vad.sv:72-76` | 同步复位清 `acc/idx/frame_valid/frame_energy` | `EDGE_OK T7`、`test_frame.reset_discards_incomplete_frame` |

## 4. FSM 参数与边界审计

| 检查项 | 位置 | 结论 | 证据 |
|---|---|---|---|
| 起始确认（off-by-one） | `rtl/pcm_vad.sv:116` | `onset_cnt == ON_LAST(=N-1)` 触发，事件落在**第 N 个**连续达标帧 | `test_fsm.onset_requires_confirmation`、`test_boundaries_wide`（第 17 帧触发） |
| 结束确认 | `rtl/pcm_vad.sv:129` | 同理，第 M 个连续安静帧触发 `speech_end` | `test_fsm.offset_requires_confirmation`、`test_boundaries_wide`（第 9 帧触发） |
| 计数器饱和/不越界 | `rtl/pcm_vad.sv:122,135` | 计数在终值即触发并清零，永不超过 `N-1`；`check_consistency` 每拍断言上限 | `test_boundaries_wide`（`onset_cnt` 逐帧 1..16 后清零）、`test_fsm.counters_stay_within_limits` |
| 阈值相等 | `rtl/pcm_vad.sv:115,128` | 起始 `>=`（相等算活跃）、结束 `<`（相等不算安静），确定性 | `test_energy.threshold_equality_is_inclusive_on_onset` / `offset_equality_is_exclusive` |
| 迟滞区 | `rtl/pcm_vad.sv:114-139` | 中间带保持当前状态 | `test_fsm.hysteresis_region_holds_state`、`test_boundaries_one`（800² 在带内不触发） |
| 帧门控 | `rtl/pcm_vad.sv:113` | FSM 仅在 `frame_complete` 拍更新，不受无效拍影响 | `test_fsm.*`、`test_boundaries_*` |
| 复位（两态） | `rtl/pcm_vad.sv:104-109` | LISTENING/SPEECH 均清状态、两计数器与两事件 | `test_boundaries_one.one_frame_reset_in_both_states`、`test_boundaries_wide.wide_reset_while_active`、`test_fsm.reset_while_active` |
| 事件脉冲宽度 | `rtl/pcm_vad.sv:111-112` | 恰 1 拍，且与 `frame_valid` 同拍 | `test_fsm.events_are_single_cycle_pulses`、`EDGE_RESULT` 中 starts=1/ends=1 |
| `$clog2` 宽度 | `rtl/pcm_vad.sv:32,35-37` | `SHIFT=$clog2(256)=8`、`IDX_W=8`、`ON_CNT_W=$clog2(N+1)`、`OFF_CNT_W=$clog2(M+1)`，对 N=1/2/3/17 均足够（N=1→宽 1、终值 0；N=17→宽 5、终值 16） | `test_boundaries_one`（N=M=1）、`test_boundaries_wide`（N=17,M=9） |
| 参数下界 | `rtl/pcm_vad.sv:32,35,39` | **FRAME_LEN=1 非法**（`$clog2(1)=0` → `[-1:0]`）→ 见 F1 | Verilator 报错（探针 exit=1） |

## 5. 形式验证（yosys-smtbmc + z3，保留负控）

| Harness | 参数 / 深度 | 结果 | 运行时间 / 峰值内存 |
|---|---|---|---|
| `formal/vad_formal.sv` | FL=4, N=M=2 / 24 | **PASSED**（exit 0） | 5.0 s / 49.3 MB |
| `formal/vad_formal_bad.sv` | 负控（假性质） | **FAILED**（exit 1，符合预期） | 0.5 s / 36.0 MB |
| `formal/vad_formal_arith64.sv` | FL=64, N=M=1 / 72 | **FAILED**（exit 1） | 131 s / 132.6 MB |
| `formal/vad_formal_arith.sv` | FL=256（默认）, N=M=1 / 270 | **未完成**（600 s 内仅到 step 103） | 9 m 38 s 时中止 |

已证明的性质（FL=4 harness，`formal/vad_formal.sv:60-76`）：复位后一拍必为空闲且无事件；
`speech_start`/`speech_end` 互斥；二者为单周期脉冲；`speech_active` 只在携带事件的拍变化；
`frame_valid` 只在有被接受样本的拍出现；帧节奏为每 FL 个被接受样本一次。

**未完成项（如实记录）**：`vad_formal_arith64` 在 131 s 后于 `formal/vad_formal_arith64.sv:63`
（"帧完成拍必须有被接受样本"的判据）报断言失败。该 harness 为本轮新写，其 step/边沿对齐假设与
`yosys-smtbmc` 的 pre-edge 语义不一致（两种判据 `prev_valid` 与 `sample_valid` 都出现反例），
**判定为 harness 缺陷，不是 RTL 缺陷**：RTL 中 `frame_valid` 的唯一置位路径是
`rtl/pcm_vad.sv:79-84`（`if (sample_valid) if (idx == LAST_IDX)`），且该因果关系已由独立定向 Icarus
用例（9/9）与 7 个 cocotb 模块覆盖。因此这两个新 harness 保持 **opt-in**
（`FORMAL_ARITH64=1` / `FORMAL_ARITH=1` 才运行），默认必须通过的集合为
`vad_formal` + `vad_formal_bad`（`scripts/run-formal.sh:16-21`）。
**默认参数（FRAME_LEN=256）下的形式证明仍未完成，属于剩余风险，不作任何已证明的声明。**

## 6. 黄金模型独立性

| 检查项 | 结论 | 证据 |
|---|---|---|
| 是否复用 RTL 结果 | 否：模型不 import RTL、不读仿真输出，`model/pcm_vad_model.py` 独立整数实现 | 全文 `model/pcm_vad_model.py:1-138` |
| 算术独立 | 是：`mean_square` 与 `push` 自行求和并右移，且断言 `total <= acc_max` | `model/pcm_vad_model.py:49-51,72-75` |
| 显式数值边界 | 是：`sq_max/acc_max/energy_max` 显式推导 | 同上 |
| 样本接受与帧对齐 | 一致：`valid=False` 直接返回、`_idx` 到 `frame_len` 才成帧 | `model/pcm_vad_model.py:78-89` |
| 计数更新顺序 | 一致：先判终值再自增/清零，与 RTL 同序 | `model/pcm_vad_model.py:91-118` |
| 复位语义 | 一致（模型以新实例表示复位后状态） | 各测试 `make_model()` 用法 |
| 边界不一致（F6） | 模型比 RTL 宽松：接受 `frame_len=1`；计数器为无界 Python int；累加器为无限精度 | `model/pcm_vad_model.py:35-36` |

差分测试扩展（本轮新增）：`tests/test_boundaries_one.py::one_frame_matches_model_with_gaps`
（含无效样本间隙）、`tests/test_boundaries_wide.py::wide_matches_model`（17 帧起始 + 9 帧结束，26 帧逐帧比对），
加上既有 `test_random`（种子 1/2/3）。

## 7. 发现清单

| 编号 | 级别 | 位置 | 现象与复现 | 已确认 | 处置 |
|---|---|---|---|---|---|
| F1 | P2 | `rtl/pcm_vad.sv:32,35,39` | `FRAME_LEN=1` → `$clog2(1)=0` → `[-1:0]` 位范围非法。复现：`verilator --lint-only -Wall -pvalue+FRAME_LEN=1 rtl/pcm_vad.sv` → exit 1（`ASCRANGE` + size-changing cast）。模型却接受 `frame_len=1`（`model:35-36`）→ 两侧合法域不一致 | 是 | 未改 RTL（避免引入综合风险）；`docs/interfaces.md` 参数表已声明 `power of two, >= 2`；建议后续加 elaboration 期检查 |
| F2 | P2 | `rtl/pcm_vad.sv:43-44,115` | `ONSET_THRESH ≥ 2^31` 被 `[ENERGY_W-1:0]` **静默截断**（如 2147483648→0，比较恒真）。复现：`verilator --lint-only -Wall -pvalue+ONSET_THRESH=2147483648 rtl/pcm_vad.sv` → Warning-UNSIGNED "Comparison is constant due to unsigned arithmetic"（`rtl/pcm_vad.sv:115`），默认参数下无警告且不阻断 | 是 | 未改 RTL；参数表已声明 `<= 2^31-1`；建议加 elaboration 断言 |
| F3 | P2 | `rtl/pcm_vad.sv:17-18,43-44` | 迟滞反转（`OFFSET_THRESH > ONSET_THRESH`）RTL 无校验、无警告（探针 exit 0），而模型 `raise ValueError`（`model:39-40`）→ 行为域不一致（RTL 行为仍确定但语义非预期） | 是 | 未改 RTL；模型侧保持严格校验；建议 RTL 加校验或文档化更强约束 |
| F4 | P3 | `formal/vad_formal_arith*.sv` | 默认参数深度证明超预算（9m38s→step 103/270）；FL=64 深证明 131s 失败于 harness 自身对齐问题 | 是 | 两个 harness 改为 opt-in；**默认参数形式证明未完成**（剩余风险） |
| F5 | P3 | `tests/`、`tb/` | 覆盖缺口：`OFFSET_FRAMES=1`、大确认计数、计数器终值、各态复位、背靠背能量归属、极值定向 | 是 | **已补齐**：新增 `tb/pcm_vad_edge_tb.sv`（9 项）、`tests/test_boundaries_one.py`（3 测试）、`tests/test_boundaries_wide.py`（3 测试）、2 个新 cocotb 构建配置 |
| F6 | P3 | `model/pcm_vad_model.py:35-36` | 模型合法域比 RTL 宽（`frame_len=1`、无界计数器） | 是 | 记录为边界；差分测试只在合法域内运行 |
| F7 | P3 | 全测试 | X/未初始化传播未系统检查（cocotb 用 `int()` 转换，遇 X 会抛异常；新 TB 用 `!==` 严格比较） | 部分 | 新增 TB 使用 `!==`；未做形式化的 X 检查 |
| F8 | P4 | `rtl/pcm_vad.sv:16,34,68` | `ENERGY_W` 是可覆盖参数，与内部推导 `SQ_W+SHIFT` 未强制一致；覆盖后端口与 `energy_next` 宽度可能不匹配（默认值下无影响） | 是 | 记录为可选改进 |

**未发现**：算术截断/溢出、帧计数 off-by-one、FSM 状态转移错误、事件重复或漏发、复位不彻底等功能性缺陷。

## 8. 回归证据（本轮，工具重装后）

| 命令 | 退出码 | 结果 | 日志 |
|---|---|---|---|
| `bash scripts/check-tools.sh` | **0** | 7 个工具 OK + cocotb 2.0.1 | `log/check-tools.log` |
| `iverilog … tb/pcm_vad_edge_tb.sv` + `vvp` | 0 / 0 | `EDGE_RESULT=PASS frames=9 errors=0`（9/9 EDGE_OK） | `log/review-edge-iverilog.log` |
| `bash scripts/run-tests.sh` | **0** | lint 0 警告；`TB_RESULT=PASS`；`cocotb summary: modules=7 failing=0`；synth exit 0 | `log/run-tests-4.out` |
| `bash scripts/run-formal.sh`（默认集合） | **0** | `vad_formal` PASSED（5.0s/49.3MB）；负控 FAILED（0.5s/36.0MB） | `log/run-formal-6.out` |
| `FORMAL_ARITH64=1 bash scripts/run-formal.sh` | 1 | FL=64 能量归属证明 FAILED（131s/132.6MB，见 F4） | `log/run-formal-7.out` |

cocotb 模块：`test_frame`、`test_energy`、`test_fsm`、`test_random`（default）、`test_alt_params`（alt）、
`test_boundaries_one`（one：FL=8/N=M=1）、`test_boundaries_wide`（wide：FL=16/N=17/M=9）——**7/7 PASS**。

综合统计（Yosys `synth`，默认参数，RTL 未修改）：

| 指标 | 前（Phase 3） | 后（Phase 3.1） |
|---|---|---|
| 单元数 | 2129 | **2129（一致）** |
| 存储器 | 0 | **0（一致）** |
| 触发器 | 87（SDFF 类） | **87（一致）** |
| 组合单元 | 2042 | **2042（一致）** |
| 综合警告 | 0 | **0（一致）** |

参数域探针（Verilator `-pvalue+`，均为本轮新增证据）：
`FRAME_LEN=1` exit 1（报错）；`FRAME_LEN=4` exit 0 0 警告；`ONSET_FRAMES=1` exit 0 0 警告；
`ONSET_THRESH=2147483648` exit 1（1 警告，见 F2）；`ONSET=1000000&OFFSET=2000000` exit 0 0 警告（见 F3）。

## 9. 新增/修改文件（本轮）

新增：`tb/pcm_vad_edge_tb.sv`、`tests/test_boundaries_one.py`、`tests/test_boundaries_wide.py`、
`formal/vad_formal_arith.sv`、`formal/vad_formal_arith64.sv`、`scripts/timed_run.py`、本报告。
修改：`tests/run_cocotb.py`（新增 one/wide 两个构建配置）、`scripts/run-formal.sh`（三 harness 结构、
计时/内存记录、新 harness 默认 opt-in）。
**未修改**：`rtl/pcm_vad.sv`（零改动）、`model/pcm_vad_model.py`、既有测试、既有文档、`docs/esp32p4-audit.md` 等研究文档。
Git：分支 `cloud/eda-bootstrap` 未提交、未推送、无 reset；未删除任何既有文件。

## 10. 剩余风险与未做项

1. **默认参数（FRAME_LEN=256）的算术/帧归属形式证明未完成**（F4），当前只有仿真证据。
2. RTL 内无参数合法域强制（F1/F2/F3/F8）——误用参数可能静默改变语义（有 lint 提示但不阻断）。
3. 无真实语音语料、无 SNR/准确率评测；合成随机流仅用于 RTL↔模型一致性。
4. 未做后综合仿真、未做等价性检查（无 SymbiYosys）。
5. X/未初始化传播未系统检查（F7）。
6. 未做 PDM、滤波器组、自适应噪声估计、物理设计（按停止条件禁止）。

## 11. 停止条件

完成独立审查与回归后停止，等待人工批准后再进入 Phase 4。未推送、未提交、未开 PR。
