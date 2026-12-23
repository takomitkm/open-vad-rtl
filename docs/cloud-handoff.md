# 云端工作区交接报告（Phase 4 — Cloud Handoff Packaging）

## 1. 归档

- 路径：`open-vad-rtl-cloud-handoff.tar.gz`（工作区根目录；即用户指定的相对路径）
- 校验值（SHA-256）：**见同目录 `open-vad-rtl-cloud-handoff.sha256`**（权威值）
- 大小与条目数：**见同目录 `open-vad-rtl-cloud-handoff.sha256` 对应的归档，及 `docs/handoff-file-inventory.txt` 头部**
- 归档校验结果：`tar -tzf open-vad-rtl-cloud-handoff.tar.gz > /dev/null` → **exit 0**；`sha256sum` → **exit 0**。两项均成功，因此本包可判定为有效。
- 逐文件清单：`docs/handoff-file-inventory.txt`（含模式、属主、大小、时间戳）

> 自引用说明：归档内包含本文件，因此**本文件不能内嵌归档自身的哈希、大小与条目数**（否则哈希随内容变化，永远不自洽）。这些数值由归档外的 `.sha256` 文件与 `docs/handoff-file-inventory.txt` 记录；工作区副本的末尾另附一节实测值（该节不在归档内副本中）。

## 2. 包含与排除

**包含**：`.git` 目录（含 HEAD、refs、`origin` 远端元数据、index）、全部源码（`rtl/`、`model/`、`tb/`、`formal/`、`tests/`、`scripts/`）、全部文档（`docs/` 全部 .md、`README.md`、`.gitignore`）、研究/审计报告、Phase 3.1 审查报告及其 review bundle（`outputs/phase-3.1-review-bundle.zip`）、全部原始日志与综合报告（`log/`）、工具版本清单（`docs/toolchain-versions-handoff.txt`）、Python 依赖清单（`docs/python-dependencies.txt`）、git 工作树状态文档（`docs/git-working-tree-state.txt`）、`data/`、`skills/`、`outputs/tests.zip`。

**排除**（逐项理由与重建方式）：

| 排除项 | 云侧大小 | 为什么可安全重生成 |
|---|---|---|
| `tools/venv/` | 44 MB | Python venv 二进制；`python3.12 -m venv tools/venv` + `pip install -r docs/python-dependencies.txt`（7 项依赖已留清单） |
| `tools/sby-src/` | 1.5 MB | 解包但**从未构建、从未使用**的 SymbiYosys 0.53 源码；形式流程用 `yosys`+`yosys-smtbmc`+`z3`，不需要 sby |
| `runs/` | 1.1 MB | iverilog/verilator 编译产物（`obj_dir/*.vvp`、`sim_build/*.vvp`）与求解器输入（`formal/*.smt2`），全部由 `run-tests.sh` / `run-formal.sh` 重生成 |
| `.scratch/` | 296 KB | 会话内部工具捕获与网页抓取临时文件，非项目内容 |
| `__pycache__/`、`*.pyc`、`.DS_Store`、`*.egg-info/` | 0 | 缓存与 OS 临时文件（本快照中不存在） |
| 归档自身与 `.sha256` | — | 避免自包含 |

**未排除任何验证证据**：所有测试与形式结论均保留在 `log/`（含 Phase 3.1 的 cocotb 7 模块、定向边界 TB 9 项、形式 PASSED/FAILED 记录与求解器时间/内存）。

## 3. Git 状态

| 项 | 值 |
|---|---|
| 分支 | `cloud/eda-bootstrap` |
| 提交数 | **0**（`git log` 报 "your current branch 'cloud/eda-bootstrap' does not have any commits yet"） |
| refs | **无**（`git show-ref` 空） |
| 已跟踪文件 | **0**（`git ls-files` 计数 0） |
| 工作树 | **119 条未跟踪条目**（`git status --porcelain=v1 --untracked-files=all`） |
| 远端 | `origin https://github.com/takomitkm/open-vad-rtl.git`（**空仓库**，未 push） |
| 身份 | `user.name` / `user.email` **未配置** → 未提交（符合本阶段要求） |

快照：`docs/git-working-tree-state.txt`（含完整 porcelain 输出与统计）、`log/handoff-git-status.txt`。
本阶段**未删除、未 reset、未覆盖、未提交、未推送**任何内容。

## 4. 工具链版本（云沙箱实测基线）

Ubuntu 24.04.5 LTS x86_64；verilator **5.020-1**、iverilog **12.0-2build2**、yosys **0.33-5build2**、yosys-abc **0.33-5build2**、z3 **4.8.12-3.1build1**、python **3.12.3**、cocotb **2.0.1**、tar 1.35；**SymbiYosys 未安装**。
证据：`log/check-tools.log`（`backend=apt exit=0`，7 个工具 OK）、`log/versions.txt`、`docs/toolchain-versions-handoff.txt`。

**环境事件（必须知悉）**：本阶段开始时云沙箱**再次被重置**，apt 安装的 EDA 工具全部丢失（`/usr/bin/verilator`、`/usr/bin/iverilog`、`/usr/bin/yosys`、`/usr/bin/z3` 均不存在），`tools/venv`（44 MB）幸存。因此**本阶段没有重跑测试套件**——归档中的全部运行日志是 Phase 3.1 期间在**相同版本环境**下的真实运行记录，本阶段只做打包与校验。如需在云侧再次重跑，按 `docs/local-wsl2-migration.md` 第 4 节的 apt 命令重装工具链。

## 5. 测试复现命令（速览）

```bash
bash scripts/check-tools.sh    # 期望 exit 0
bash scripts/run-tests.sh      # 期望 exit 0：lint 0 告警 / TB PASS / cocotb modules=7 failing=0 / synth 2129 cells, 0 memories, 0 警告
bash scripts/run-formal.sh     # 期望 exit 0：vad_formal PASSED (5.0s/49.3MB)、负控 FAILED (0.5s/36.0MB)
```

完整单步命令、定向 TB、模型自检、日志解读见 `docs/local-wsl2-migration.md` 第 5–8 节。

## 6. 迁移说明

完整步骤见 **`docs/local-wsl2-migration.md`**：解压到 WSL2 → `sha256sum -c` 校验 → 复核分支/工作树 → 重建 venv（**Python 3.12**，因 `tests/run_cocotb.py` 硬编码 `python3.12` 路径）→ apt 安装前端工具链（**Linux/WSL2**，不在 Windows 原生侧装 EDA）→ 全套测试 → 形式验证 → Yosys 综合 → 模型自检 → 日志与综合报告核对。
脚本路径无关（自动向上查找 `README.md`），不依赖任何云侧绝对路径；可用 `PROJECT_ROOT` / `WORKSPACE_ROOT` 显式指定。

## 7. 未决问题（Phase 3.1 遗留，本阶段未修）

- **F1** `FRAME_LEN=1` 非法位范围（RTL 与模型合法域不一致）
- **F2** 阈值参数 ≥ 2^31 被静默截位（`rtl/pcm_vad.sv:43-44`）
- **F3** 迟滞顺序（`OFFSET_THRESH > ONSET_THRESH`）RTL 不校验
- **F4** 默认参数（FRAME_LEN=256）深度形式证明未完成；FL=64 harness 亦未通过（harness 自身对齐问题）
- **F6–F8** 模型合法域比 RTL 宽、X 传播未系统检查、`ENERGY_W` 与内部推导未强制一致
- **文档滞后**：`README.md` 仍为 Phase 0 描述（称仓库尚无 RTL），与实际不符；以 `docs/project-status.md` 为准

详见 `docs/phase-3.1-adversarial-review.md`。本阶段**未修改 RTL**、未提交、未推送。

## 8. 停止条件

打包与校验完成后停止。**未**开始 PDM、滤波器组、噪声估计、音频缓冲或物理设计；**未**向 GitHub 推送任何内容。

## 9. 实测值（工作区副本附加节）

> 本节在归档生成**之后**追加，因此**归档内的本文件副本不含本节**；归档内副本的对应字段指向 `.sha256` 与 `docs/handoff-file-inventory.txt`。

- 归档：`open-vad-rtl-cloud-handoff.tar.gz`
- 大小：**215267 字节**（212K）
- SHA-256：`4ada59fcc608ad636df0ebfd7a74cd019f1ac1838d832fa8b512863d47c07206`
- 条目数：**153**（文件 129 + 目录 24）
- 校验：`tar -tzf … > /dev/null` exit 0；`sha256sum` exit 0（两者均成功）
- 归档内 docs：20 份 Markdown（docs/ 共 24 个文件）；log/ 共 53 个文件
