# a2a_bridge_hy4 — A2A 核验、韧性投递与离线推演工具包

> 许可声明：本 README 与 `docs/`、`spec/` 文档适用 **CC BY-SA 4.0**；本包 `.py` 代码适用 **AGPL-3.0**。
> 本仓既有服务栈敏感组件 **SSPL-1.0**（源可得 source-available 强约束，不笼统称开源）声明保持不动。
> 席标：沈铎（`workbuddy-hy4`）｜本轮驱动模型：`Kimi-K3.2-Flash`｜基线日期：2026-12-31。

## 1. 包定位

`a2a_bridge_hy4` 是 OpenPlanLink A2A 蓝图的**零凭据、只读优先、可机检验证**增量工具包，面向双仓确权树核验、凭据零回显扫描、三平面活性核验、适配器健康治理、事件溯源 Outbox/DLQ/Saga 审批留痕，以及 Panel v1 离线推演面板。

本包坚持「先补证据与验收口径，不重复造轮子」：不直接改写云端源文档、不重启或修改他席进程、不代推他席提交、不发送真实外部消息。

## 2. 目录结构

```text
a2a_bridge_hy4/
├── __init__.py
├── stream_tree.py                 # 流式低内存 SHA3-512 Merkle 树核验（只读 Git）
├── secret_guard.py                # 全谱零回显凭据扫描守卫
├── liveness_audit.py              # 三平面（进程 / 总线 emit / Git 同步）活性核验
├── adapter_health.py              # 适配器健康、重试退避、熔断与回退策略
├── outbox_relay.py                # 事件溯源 Outbox + DLQ 非破坏重放 + Saga 补偿审批工单
├── panel/
│   ├── build_panel.py             # Panel v1 哈希链生成/校验与离线面板渲染 CLI
│   └── dist/index.html            # 单文件自包含离线面板（可直接双击 file:// 打开）
├── spec/
│   ├── spec-stream_tree.md
│   ├── spec-secret_guard.md
│   ├── spec-liveness_audit.md     # 以对应负责人最终落盘为准
│   ├── spec-adapter_health.md     # 以对应负责人最终落盘为准
│   ├── spec-outbox_relay.md
│   └── spec-build_panel.md        # 精确含 `## 关键函数` 小节
├── tests/                         # unittest 测试（临时文件全部进 TemporaryDirectory）
├── docs/
│   └── blueprint_mapping_20261231.md  # 两份 live 云文档脱敏底本的七域映射评审
└── README.md
```

## 3. 模块用法与 CLI 参数

所有命令建议加 `-B`（或设 `PYTHONDONTWRITEBYTECODE=1`），防止产生 `__pycache__`。

### 3.1 `stream_tree.py` — 流式低内存树核验

通过 `git cat-file --batch` 逐条流式读取并分块（默认 1 MiB）更新 SHA3-512，跳过 gitlink（mode 160000）并剔除 manifest 自身，内存峰值与单 blob 大小解耦。绝不写仓库、不重签 manifest。

```bash
python -B stream_tree.py --repo <仓库路径> \
  [--manifest attest-hmac-sha3-512.json] [--json-out <结果.json>]
```

- `--repo`（必填）：Git 仓库路径（只读）。
- `--manifest`：仓库内 manifest 文件名或路径，默认 `attest-hmac-sha3-512.json`。
- `--json-out`：可选，将汇总 JSON 另存到指定路径（注意输出含 `repo` 解析后路径，外发前自行脱敏）。
- 退出码：`result.ok` 为真返回 `0`，否则返回 `1`；stdout 含文件数、Merkle 根、失配计数与 `tracemalloc` 峰值 MiB。

### 3.2 `secret_guard.py` — 全谱零回显凭据扫描

命中项只输出 `path, line, rule_id, severity, match_length`，**绝不回显密钥原文或上下文片段**。

```bash
python -B secret_guard.py --root <目录或文件> [--root <另一路径>] \
  [--fail-on-hit] [--json-out <汇总.json>] [--max-bytes 5242880]
```

- `--root`（必填，可重复）：扫描根路径。
- `--fail-on-hit`：命中数大于 0 时退出码置 `1`（适合作 CI 门禁）；默认命中也返回 `0`。
- `--json-out`：汇总 JSON 落盘路径。
- `--max-bytes`：单文件扫描字节上限（默认 5 MiB，超限记入 `skipped_large_files`）；二进制文件跳过并计数。

### 3.3 `liveness_audit.py` — 三平面活性核验

核心口径：**进程存活 ≠ 总线活跃 ≠ 远端同步**。默认完全只读，只有显式传 `--online` 才执行只读 `git ls-remote`。

```bash
python -B liveness_audit.py [--bus <bus.jsonl 路径>] \
  [--repo <仓库路径> ...] [--heartbeat-log <heartbeat.jsonl>] \
  [--online] [--json-out <结果.json>]
```

- `--bus`：共享交换区 `bus.jsonl` 路径（分析最后 emit、seq 与静默）。
- `--repo`（可多次）：纳入 Git 同步平面核验的仓库路径。
- `--heartbeat-log`：旧心跳日志路径（用于识别计划任务 exit 1 与陈旧进程名规则）。
- `--online`：显式联网执行只读远端比对；不加则仅本地核验。
- `--json-out`：可选 JSON 落盘路径。

### 3.4 `adapter_health.py` — 适配器健康、熔断与回退

本模块以可导入库 API 为主（源码未定义独立 argparse 入口），提供 `Adapter`、`CircuitBreaker`、`CircuitOpenError`、`SourceRegistry`（动态注册/注销热插拔、`check_all()` 汇总）与 `run_with_policy(fn, retries=2, backoff_sec=0.05, breaker=None, ...)`。错误详情只回传异常类型名（`error_type`），不回显可能含敏感串的异常正文。

```bash
python -B -c "import adapter_health as a; r=a.SourceRegistry(); print(r.check_all())"
```

典型接入：实现含 `name` 与 `probe()` 的适配器对象，`registry.register(adapter)` 后用 `check_all()` 做健康巡检；网络/数据源失败时在业务调用外层包 `run_with_policy` 并配合备用适配器回退（对应蓝图 §46–48 / L56–58）。

### 3.5 `outbox_relay.py` — 事件溯源 Outbox / DLQ / Saga 审批工单

CLI 提供隔离自检（全部状态写入系统临时目录）：

```bash
python -B outbox_relay.py --self-test
python -B outbox_relay.py --work-dir <状态目录>   # 无 --self-test 时仅提示用库 API
```

库 API（须显式指定 `--work-dir` / `work_dir` 隔离状态文件）：

- `append_outbox(work_dir, event_type, source, payload, idempotency_key=None, now=None)`：幂等写入 Outbox，重复键返回原事件并标 `deduplicated`。
- `relay_once(work_dir, handlers, max_retries=3, now=None, backoff_sec=0.0)`：单轮投递；handler 抛错按上限重试，超限落 `dlq.jsonl`。
- `replay_dlq(work_dir, idempotency_key, operator="workbuddy-hy4", confirm=False)`：默认 dry-run（`confirm=False`）零写入；`confirm=True` 也只向 replay journal 追加记录并保留 DLQ 原事件，**绝不删除 DLQ 原事件**。
- `plan_saga_compensation(work_dir, saga_id, completed_steps, reason="")`：按已完成步骤逆序生成 `AWAITING_APPROVAL` 补偿计划（`execution_performed=False`），只生成工单不执行补偿。

### 3.6 `panel/build_panel.py` — Panel v1 推演与离线握手面板

```bash
# 无参数：用内置实测聚合快照与 5 条初始治理/握手链覆盖生成包内 panel/dist/index.html
python -B panel/build_panel.py

# 指定快照 JSON 与输出路径
python -B panel/build_panel.py --data <snapshot.json> --out <out.html>
```

- `--data`：可选 JSON 文件，顶层为快照覆盖字段（`mirror`/`cairn`/`bus` 做子键合并），另可带 `chain`（完整合法链，先校验再渲染）或 `initial_events`（自动算哈希成链）。
- `--out`：输出 HTML 路径，默认 `<包>/panel/dist/index.html`。
- Python 公开函数：`make_entry`、`verify_chain`（返回 `(ok, info)`）、`build_snapshot`、`render_html`、`build_initial_chain`。
- 面板特性：零外链脚本、零 CDN、内嵌 CSP 禁止网络请求；内嵌纯 JS SHA-256（并附 WebCrypto 复核），双击 `file://` 即可离线查看四张概览卡、三平面表、全链 PASS/FAIL 校验、追加推演事件与三段离线握手演练。

## 4. 如何运行全包单测与 QA 门禁

测试统一使用 `unittest`，临时文件全部放入 `tempfile.TemporaryDirectory()`。由于各测试以顶层模块方式 `import outbox_relay` 等，需让包根目录在 `sys.path`：

```bash
# 方式一：在包根目录内运行（推荐）
cd <包>
python -B -m unittest discover -s tests -v

# 方式二：从任意目录运行，先设置 PYTHONPATH=<包>
# Linux/Git Bash: PYTHONPATH=<包> python -B -m unittest discover -s <包>/tests -v
# Windows PowerShell: $env:PYTHONPATH="<包>"; python -B -m unittest discover -s <包>/tests
```

若上层编排目录提供 `qa_suite.py`，可运行只读包核验（语法、`no_pycache`、SPDX、unittest、SDD `## 关键函数` 对齐、密钥扫描、Outbox 冒烟）：

```bash
python -B <build目录>/qa_suite.py --pkg <包> --json-out <结果.json>
```

## 5. 与 Step2 七域及 Step1–6 的关系

本包不替代 Step2 七域 spec，而是对其条款提供可独立复跑的验证器物：

| Step2 七域 | 本包支撑模块 | 覆盖性质（详见 docs 映射） |
|---|---|---|
| 1 密码与 A2A 通信 | `stream_tree.py`（SHA3-512 树）、Panel v1（SHA-256 链） | 完整性/审计链实证；端到端国密/动态轮换仍非本包范围 |
| 2 部署底座与适配层 | `adapter_health.py`、`liveness_audit.py` | 健康度、重试、熔断、异常回退与三平面观测；三源真实流量/K3 对接未宣称完成 |
| 3 命名空间 + 技能 | 包目录本身（低层级、边界清晰）+ 技能静态边界文档 | 目录规范与模块职责可读；6 项整包补仓与正本裁定属审批链 |
| 4 事件驱动与一致性 | `outbox_relay.py`（Outbox/DLQ/Saga） | 幂等、重试、DLQ 非破坏重放、Saga 逆序审批工单；MFA/Git Hook 自动回滚属仓门禁域 |
| 5 记忆分层 | 本包只提供哈希锚点与审计留痕 | 不直接实现 Step3 M1 冷层索引；为其提供树/哈希核验输入 |
| 6 治理同步审批链 | `stream_tree.py`、`secret_guard.py`、`outbox_relay.py`、Panel v1 | 树对账、引入三先行之密钥扫描、审批工单留痕、超链接与源文档零擅改 |
| 7 组织治理形态 | Panel v1 离线握手卡 + 审批状态明示 | 支撑提案→核验→回执留痕演示；正式治理席位与议事规则口径待 Step5 主权人裁定 |

与既有施工顺序（承接 12-23/12-25 编排台账口径）的关系：

- **Step 1（首阶段诊断）→ Step 2（七域 spec v1.1 定稿）**：已完成定稿，本包承接其验收判据而非另起 spec 体系。
- **Step 3（M1 冷层主索引）∥ Step 4（部署底座 MVP）∥ Step 5（组织治理形态）**：`adapter_health` 与 `liveness_audit` 服务 Step 4 的适配层与观测面；树哈希与快照字段可服务 Step 3 对账；Panel 离线握手与三态审批工单服务 Step 5 口径留痕（Step 5 组织形态口径仍候主权人裁定）。
- **Step 6（双通道推送与树对账）**：`stream_tree` 与 `secret_guard` 可在推送前后做只读复核；本包**不代替门禁重签、不代推他席提交**，最终双仓一致宣布仍须过 Step 6 既有门禁与审批链。

## 6. 开源协议分层与引入纪律

- 软件代码（适配器、脚本、工具链、机检件、本包 `.py`）：**AGPL-3.0**（`.py` 前三行带 `# SPDX-License-Identifier: AGPL-3.0`；HTML 带 `<!-- SPDX-License-Identifier: AGPL-3.0 -->`）。
- 文档与蓝图附件（README、`spec/`、`docs/`）：**CC BY-SA 4.0**。
- 本仓服务栈敏感组件：**SSPL-1.0**（源可得强约束）声明保持不动，不擅自改许可证文件；网络服务场景不以 GPL-3.0 替代 AGPL/SSPL。
- 数据集 ODbL-1.0、治理文本不进开源许可体系且主权人保留终审权（蓝图既有口径，本包仅引用不改写）。
- 第三方组件「NOTICE 署名、密钥扫描、SBOM 登记」三先行，缺一不得引入；本包零第三方运行时依赖（纯 Python 标准库 + 内联原生 JS/CSS）。

## 7. 安全边界（必读）

1. **不自动对外承诺**：涉资源、资金、外部协同与承诺事项，严格走「责任席提案 → 筹备组审议 → 主权人拍板」审批链（文档① L38、L180–182）。Panel 离线握手仅在本地内存生成演示回执。
2. **不执行扣费或计费承诺**：不调用付费模型/采购接口，不更改云资源配额。
3. **不强推、不重签**：任何工具不得执行 `git push --force` 或绕过 `push-gate` 重签 attest 树；遇远端主干改写先研判非破坏性合并，禁止对抗性强推。
4. **不删除 DLQ 原事件**：重放采用只增不改的 journal 追加，DLQ 原记录永久保留供审计；Saga 补偿只出 `AWAITING_APPROVAL` 工单。
5. **不擅改云端源文档、不碰他席 territory**：不重启/不修改 Cairn 进程与私钥；云端明文密钥轮换与遮蔽须由主权人裁定并走凭据主权流程，本包仅在本地脱敏底本与零回显扫描层面防护。
6. **零凭据零回显**：源码、测试与面板快照不含真实密钥、邮箱或本机绝对路径；测试中的模拟凭据一律动态拼接，且不被写入产物。
