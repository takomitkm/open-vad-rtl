# 从云沙箱迁移到本地 WSL2（open-vad-rtl）

## 0. 前提与基线

- 归档：`open-vad-rtl-cloud-handoff.tar.gz`；校验值见同目录 `open-vad-rtl-cloud-handoff.sha256`。
- 云侧实测基线：**Ubuntu 24.04.5 LTS x86_64**、Python 3.12.3、cocotb 2.0.1（见 `docs/toolchain-versions-handoff.txt`、`log/versions.txt`、`log/check-tools.log`）。
- 目标环境：**WSL2 中的 Ubuntu**（建议 24.04 "noble"）。不要在 Windows 原生侧安装 EDA 工具。
- 归档**不含** Python venv 二进制与第三方源码解包，须按第 3 节重建。

## 1. 解压到 WSL2

```bash
mkdir -p ~/work && cd ~/work
# 把两个文件从 Windows 侧复制进 WSL2（示例路径按你的实际下载目录替换）
cp /mnt/c/Users/<你的用户名>/Downloads/open-vad-rtl-cloud-handoff.tar.gz .
cp /mnt/c/Users/<你的用户名>/Downloads/open-vad-rtl-cloud-handoff.sha256 .

# 先校验归档，再解压
sha256sum -c open-vad-rtl-cloud-handoff.sha256
tar -tzf open-vad-rtl-cloud-handoff.tar.gz > /dev/null && echo "archive listing OK"
mkdir -p open-vad-rtl && tar -xzf open-vad-rtl-cloud-handoff.tar.gz -C open-vad-rtl
cd open-vad-rtl
```

解压后目录即仓库根（归档顶层为 `./`），所有脚本会自动向上查找 `README.md` 定位根目录，因此**不依赖任何云侧绝对路径**；也可用 `PROJECT_ROOT=` / `WORKSPACE_ROOT=` 显式指定。

## 2. 验证分支与工作树

```bash
git rev-parse --abbrev-ref HEAD                            # 期望: cloud/eda-bootstrap
git log --oneline                                          # 期望: 报 "does not have any commits yet"
git show-ref                                               # 期望: 无输出（不存在任何 ref）
git remote -v                                              # 期望: origin https://github.com/takomitkm/open-vad-rtl.git
git ls-files | wc -l                                       # 期望: 0（尚无任何已跟踪文件）
git status --porcelain=v1 --untracked-files=all | wc -l     # 期望: 119（全部为未跟踪条目）
```

归档保留的是云阶段真实状态：**零提交、全部文件未跟踪**、git 身份未配置（`user.name`/`user.email` 均为空）。完整快照见 `docs/git-working-tree-state.txt` 与 `log/handoff-git-status.txt`。
若之后要在本地提交，先自行配置身份（本阶段未提交、未推送）：

```bash
git config user.name  "<你的名字>"
git config user.email "<你的邮箱>"
```

## 3. 重建 Python venv

`tests/run_cocotb.py` 第 8 行硬编码了 `tools/venv/lib/python3.12/site-packages`，因此**建议使用 Python 3.12**：

```bash
sudo apt-get update && sudo apt-get install -y python3.12 python3.12-venv
python3.12 -m venv tools/venv
./tools/venv/bin/python -m pip install --upgrade pip
./tools/venv/bin/python -m pip install -r docs/python-dependencies.txt
./tools/venv/bin/python -c "import cocotb; print(cocotb.__version__)"     # 期望: 2.0.1
```

依赖清单（7 项，云侧 venv 实测）：`cocotb==2.0.1`、`find_libpython==0.5.1`、`iniconfig==2.3.1`、`packaging==26.4`、`pluggy==1.7.0`、`Pygments==2.21.0`、`pytest==8.4.2`。
若本机只有 3.11/3.13：把 `tests/run_cocotb.py` 第 8 行的 `python3.12` 改成实际版本目录名即可，其余不变。

## 4. 安装前端 EDA 工具链（Linux/WSL2，apt）

```bash
sudo apt-get update
sudo apt-get install -y --no-install-recommends verilator iverilog yosys yosys-abc z3
```

云侧实测版本（Ubuntu 24.04）：verilator **5.020-1**、iverilog **12.0-2build2**、yosys **0.33-5build2**、yosys-abc **0.33-5build2**、z3 **4.8.12-3.1build1**。

- 形式流程**不需要 SymbiYosys**：使用 `yosys` + `yosys-smtbmc` + `z3`（云侧 `sby` 未安装，`scripts/run-formal.sh` 注释已说明）。
- **版本敏感性**：Ubuntu 22.04（jammy）自带版本更旧（Verilator 4.x / iverilog 11 / yosys 0.23），`verilator --lint-only -Wall` 的告警集合与本项目的 0 告警基线**可能不同**；建议使用 24.04，或自行复核 lint 输出。
- 若 apt 源不可达：改 `/etc/apt/sources.list` 中的镜像主机为可达镜像后 `sudo apt-get update`。WSL2 通常直接用官方源即可。
- 验证工具链：

```bash
bash scripts/check-tools.sh          # 期望: backend=apt exit=0
```

不要混用后端：`tools/oss-cad-suite` 与 apt 包混用会被 `check-tools.sh` 判为 FAIL。

## 5. 运行完整测试套件

```bash
bash scripts/run-tests.sh
```

该脚本按 4 步执行（日志写入 `log/`）：

1. Verilator lint：`verilator --lint-only -Wall --top-module pcm_vad rtl/pcm_vad.sv` → 期望 `lint_exit=0 warnings/errors=0`
2. Icarus 仿真：`iverilog -g2012 -o runs/obj_dir/pcm_vad_tb.vvp tb/pcm_vad_tb.sv rtl/pcm_vad.sv` + `vvp` → 期望 `TB_RESULT=PASS frames=7 starts=1 ends=1 errors=0`
3. cocotb：`./tools/venv/bin/python tests/run_cocotb.py` → 期望 `cocotb summary: modules=7 failing=0`（4 个构建配置：default / alt / one / wide）
4. Yosys 综合：`yosys -p "read_verilog -sv rtl/pcm_vad.sv; synth -top pcm_vad; stat"` → 期望 `Number of cells: 2129`、`Number of memories: 0`、`yosys_warnings=0`

整体期望 `run-tests exit=0`。

单步等价命令（调试时逐项跑）：

```bash
verilator --lint-only -Wall --top-module pcm_vad rtl/pcm_vad.sv
iverilog -g2012 -o runs/obj_dir/pcm_vad_tb.vvp tb/pcm_vad_tb.sv rtl/pcm_vad.sv && vvp runs/obj_dir/pcm_vad_tb.vvp
./tools/venv/bin/python tests/run_cocotb.py
yosys -p "read_verilog -sv rtl/pcm_vad.sv; synth -top pcm_vad; stat" > log/synth.log 2>&1
grep -E "Number of cells|Number of memories" log/synth.log
```

定向边界测试台（Phase 3.1 新增，`run-tests.sh` **不**覆盖，需手动跑）：

```bash
iverilog -g2012 -o runs/obj_dir/pcm_vad_edge_tb.vvp tb/pcm_vad_edge_tb.sv rtl/pcm_vad.sv
vvp runs/obj_dir/pcm_vad_edge_tb.vvp | tail -2      # 期望: EDGE_RESULT=PASS frames=9 errors=0
```

## 6. 运行形式验证

```bash
bash scripts/run-formal.sh
```

默认（必须通过）集合：

- `vad_formal`（FRAME_LEN=4，深度 24）→ 期望 **PASSED**（云侧实测 5.0 s / 49.3 MB）
- `vad_formal_bad`（负控，假性质）→ 期望 **FAILED**（云侧实测 0.5 s / 36.0 MB）

两者都符合预期时脚本 `exit=0`。可选（opt-in，**不属于必须通过集合**）：

```bash
FORMAL_ARITH64=1 bash scripts/run-formal.sh   # FL=64 能量归属深证明；Phase 3.1 实测 FAILED（见 F4，harness 自身对齐问题）
FORMAL_ARITH=1   bash scripts/run-formal.sh   # FL=256、深度 270；云侧 600 s 内未完成（约 9m38s 仅到 step 103）
```

深度可覆盖：`FORMAL_DEPTH`（默认 24）、`FORMAL_DEPTH_ARITH64`（默认 72）、`FORMAL_DEPTH_ARITH`（默认 270）。
求解时间与峰值内存由 `scripts/timed_run.py` 记录在 `log/run-formal-*.out`（`wall=` / `max_rss=`）。
**有界证明不等于无界证明**：以上结论仅覆盖所设深度。

## 7. 验证 Python 参考模型（独立于 RTL）

模型不依赖 RTL，也不读取仿真输出，可单独运行：

```bash
./tools/venv/bin/python - <<'PY'
import sys; sys.path.insert(0, "model")
from pcm_vad_model import PcmVadModel
m = PcmVadModel()            # 默认: frame_len=256, onset_thresh=1_000_000, offset_thresh=250_000, 3/5 帧确认
res = None
for _ in range(256):
    res = m.push(1000)       # 256 个 1000 → energy = 1000^2 * 256 >> 8 = 1000000
print("energy", res.energy, "frame_valid", res.frame_valid)    # 期望: energy 1000000 frame_valid True
PY
```

模型的合法参数域由 `__init__` 显式校验（`frame_len` 必须为 2 的幂、确认帧数 ≥ 1、`offset_thresh ≤ onset_thresh`，否则 `raise ValueError`）。
RTL↔模型差分一致性由 cocotb 逐帧比对覆盖：`tests/test_random.py`（种子 1/2/3）、`tests/test_boundaries_one.py`（含无效样本间隙）、`tests/test_boundaries_wide.py`（17/9 帧确认，26 帧）。

## 8. 查看日志与综合报告

```bash
ls -l log/
grep -h "TB_RESULT" log/iverilog.log                        # Icarus 结论
grep -h "cocotb summary" log/cocotb.log                     # cocotb 7 模块结论
grep -E "Number of cells|Number of memories" log/synth.log  # 综合统计
grep -h "Status:" log/formal-*.log                          # PASSED / FAILED
grep -E "wall=|max_rss=" log/run-formal-*.out               # 求解器时间与内存
bash scripts/check-tools.sh | tee log/check-tools.log       # 工具版本复核
```

关键日志与报告：`log/check-tools.log`、`log/lint.log`、`log/iverilog.log`、`log/cocotb.log`、`log/synth.log`、`log/run-tests-*.out`、`log/run-formal-*.out`、`log/formal-*-yosys.log`、`log/formal-*-smtbmc.log`、`log/review-edge-iverilog.log`、`log/versions.txt`、`docs/toolchain-versions-handoff.txt`、`docs/phase-3.1-adversarial-review.md`。

## 9. 归档完整性复核

```bash
sha256sum -c open-vad-rtl-cloud-handoff.sha256       # 期望: OK
tar -tzf open-vad-rtl-cloud-handoff.tar.gz | wc -l    # 条目数（见 docs/handoff-file-inventory.txt 头部）
```

逐文件清单（含模式、属主、大小、时间戳）见 `docs/handoff-file-inventory.txt`。

## 10. 已知问题（迁移时勿"顺手修"）

- **F1** `FRAME_LEN=1` 产生非法位范围 `[-1:0]`（Verilator 报错）；而模型接受 `frame_len=1`，两侧合法域不一致。
- **F2** `ONSET_THRESH`/`OFFSET_THRESH` ≥ 2^31 被 `rtl/pcm_vad.sv:43-44` 静默截位（lint 仅给 `Warning-UNSIGNED`）。
- **F3** `OFFSET_THRESH > ONSET_THRESH`（迟滞反转）时 RTL 不校验、无警告；模型会 `raise ValueError`。
- **F4** 默认参数（FRAME_LEN=256）的深度形式证明未完成；FL=64 harness 亦未通过（harness 自身对齐问题，非 RTL 缺陷）。
- **F6** 模型合法域比 RTL 宽（接受 `frame_len=1`、计数器为无界 Python int）。
- **F7** X/未初始化传播未系统检查（新 TB 使用 `!==` 严格比较，cocotb 经 `int()` 转换）。
- **F8** `ENERGY_W` 为可覆盖参数，与内部推导 `SQ_W+SHIFT` 未强制一致（默认值下无影响）。
- **文档滞后**：`README.md` 仍为 Phase 0 文本（称"尚无 RTL"），与实际仓库状态不符；以 `docs/project-status.md` 为准。

详见 `docs/phase-3.1-adversarial-review.md`。

## 11. 迁移纪律

- 本阶段**未修改 RTL**；迁移期间也不要改动 `rtl/pcm_vad.sv`。
- 仓库仍**无提交、无 push**，`origin` 为空仓库；不要在迁移中意外推送。
- 不要混用 `tools/oss-cad-suite` 与 apt 后端。
- 不要开始 PDM、滤波器组、噪声估计、音频缓冲或物理设计（下一阶段需人工批准）。
