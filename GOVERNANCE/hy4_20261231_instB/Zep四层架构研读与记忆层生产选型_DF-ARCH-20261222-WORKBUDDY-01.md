# Zep 四层架构研读与记忆层生产选型（附 A2A 网络实验复现校验设计）

```
席位ID     : workbuddy-hy4（agent-specialist 智行远 承制，主理人 沈铎持平 核）
唯一标识符 : UID-HY4-20261222-04
件号       : DF-ARCH-20261222-WORKBUDDY-01
时点       : 北京时间 2026-12-22 13:05（date -u 读数 2026-12-22 05:05:06 UTC 换算）
所依据输入 : 主权人 2026-12-22「重读所涉及的所有项目与文档再进一步计划实施」指令；本机 Zep 仓 HEAD cfa2ab2
内容指纹   : 按口径 B 不登记自身指纹（口径说明见 §1.4）
```

- 性质：**源码研读件 + 生产选型裁决建议件 + 实验设计件**（非执行报告、非实测件）
- 上承对照基线：`数字人员工记忆分层架构与经验沉淀方案_DF-ARCH-20261009-WORKBUDDY-01.md`（UID-HY4-20261009-02，热/温/冷三层）
- 本机源码根：`C:/Users/欧阳宏俊/.zcode/workspace/default/opensrc/zep`，HEAD `cfa2ab2bbc3c7085d636479b719bcf64608162cc`（`Add a Google ADK version of the reference agent (#639)`）
- 本文全部路径与行号均以该 HEAD 为准，可用 `git -C <root> show HEAD:<path> | nl -ba` 逐条复核。

---

## 〇、结论摘要（先给判断，不铺陈）

| 编号 | 判断 | 强度 |
|---|---|---|
| **C-1** | **`getzep/zep` 仓库不是 Zep 产品服务端源码**，而是 Zep Cloud 的示例、集成、摄入工具与评测台；Zep CE 已弃置入 `legacy/`，开源图引擎另在 `getzep/graphiti`。据此，任何"照着这个仓自建 Zep 四层"的计划在起点上就是错的。 | **源码直证**（`README.md:19-21`、`:30-31`、`:66-70`） |
| **C-2** | "四层架构"在仓内**无字面文档**；但从源码可无歧义重建为 **L1 情节层 → L2 实体层 → L3 双时态事实层 → L4 上下文块/摘要层**。这是**语义/时间分层**，不是**存储成本分层**。 | 源码重建，见 §2.2 |
| **C-3** | 四方案许可证实查：**四者开源核心均非 AGPL-3.0 / SSPL-1.0**（Mem0、Graphiti/Zep 仓、Letta 为 Apache-2.0；LangMem 为 MIT）。**真正的红线不是 Copyleft，而是 Zep Cloud 无自托管、Mem0 图记忆闭源功能化，以及周边依赖（MongoDB/Elasticsearch 的 SSPL-1.0、Honcho/OpenViking 的 AGPL-3.0）的传染路径**。 | 外部检索核验，见 §1.3 |
| **C-4** | 与 10-09 三层方案比：**我们漏了"双时态"与"冲突消解"这一整条语义轴**（最严重缺口）；**我们在加密/审计/成本扳机/容量预警上明显更严**；二者**根本范式不同**——Zep 以"事实为真"为中心，我们以"单位记忆的边际成本"为中心。**结论：不替换、不并存两套，吸收 Zep 的双时态与自动冲突消解进我们三层模型的元数据层。** | 裁决，见 §4 |
| **C-5** | 主权人要求的 A2A 复现校验，须用**蒙特卡洛模拟 + 神经网络代理预测 + PSM-DID + 贝叶斯因果森林**四方法交叉印证，并采用粒子物理的 **3σ（证据）/ 5σ（发现）**门槛与多重比较校正；**本件仅给设计与可复现脚本，不执行、不调用任何付费 API**。 | 设计，见 §6 |

---

## 一、证据边界、红线登记与指纹口径

### 1.1 源码证据边界（★ 必须先声明，否则结论会被误读）

`README.md` 逐行证据：

- `README.md:19-21`：「This repository is **not** Zep's product or service. It contains **example code, framework integrations, and tools** for building agent memory with Zep Cloud, Zep's managed agent memory platform.」
- `README.md:30-31`：「Looking for the open-source temporal knowledge graph framework that powers Zep? See Graphiti.」
- `README.md:66-70`：「Zep Community Edition is no longer supported. Its code has been moved to the `legacy/` folder.」
- `README.md:43-45`：`benchmarks/`（LoCoMo, LongMemEval）、`zep-eval-harness/`（摄入与检索评测台）、`legacy/`（已弃用 CE）。
- `LICENSE:1-3`：Apache License, Version 2.0（仅约束本仓内容）。

因此本件能给出的**硬证据**限于：Zep Cloud 的公开 API 表面（SDK / MCP / 集成）、摄入管线 `ingestion/`、本体 `ontology/`、评测台 `zep-eval-harness/`、基准 `benchmarks/`、以及已弃用的 CE 实现 `legacy/`。**Zep Cloud 服务端内部存储引擎、调度器、分层策略不可从本仓证实**；凡涉及服务端内部的实现推断，本件一律显式标注【推断·未直证】。

### 1.2 明文凭据与商业数据红线（已执行，零字面量）

主权人来文含 **腾讯云 Tokenhub / MiniMax H3 / 火山引擎 ark** 三类共 5 条明文凭据，以及桌面阿里云百炼两个 CSV。本席（workbuddy-hy4·智行远 承制）执行如下：

| 对象 | 处置 | 状态 |
|---|---|---|
| 3 类 5 条明文凭据 | **未读取完整值、未发起任何调用、未写入日志/产物/台账/总线、未复现任何字面量** | 凭据已按红线登记、未开封 |
| 桌面阿里云百炼两个 CSV | 未开封 | 已按红线登记、未开封 |
| Cairn 仓末条提交「OpenCode 诊断（官方账户资金不足）」 | **不调用任何付费 API 验证** | 遵守 |
| Kimi 服务 / 两份在线 WPS 文档及超链接 | 不调用、不改动 | 遵守 |

> 本件**不含任何凭据字面量、不含任何 API 调用**，§6.5 的可复现脚本为**纯本地合成数据模拟**，不依赖网络与付费服务。

### 1.3 许可协议红线实查：AGPL-3.0 / SSPL-1.0

| 项目 | 核心开源许可 | 托管/商业形态 | 红线判定 |
|---|---|---|---|
| Mem0 | **Apache-2.0** | Mem0 Platform（专有） | 许可非红线；但**图记忆已从开源 SDK 移除、转为付费平台功能**（外部核验，2026-12-22），属功能锁定红线 |
| Zep / Graphiti | 本仓 `LICENSE:1` **Apache-2.0**；Graphiti 开源核心 Apache-2.0 | **Zep Cloud 专有、无自托管**（本仓 `README.md:19-21`、`:66-70`；外部核验：仅 Enterprise BYOC） | **许可非红线，但数据主权红线最高**：不可自托管，与本机"密文不出域 + HSM + 不可篡改审计链"底座根本冲突 |
| Letta（MemGPT） | **Apache-2.0** | Letta Cloud（专有） | 开源核心许可友好；注意 **memory 以 agent 为单元而非 user 为一等公民**（外部核验），多用户隔离需自建 |
| LangMem | **MIT** | 无自有存储，依赖 LangGraph/Postgres 等 | 许可最宽松；但**无任何自带后端/索引/时间语义**，只提供记忆操作原语 |

**关于 AGPL-3.0 / SSPL-1.0 的明确结论**：四个被点名方案的**开源核心均不命中**这两类 Copyleft 红线。命中 AGPL-3.0 的是**相邻生态**（Honcho、OpenViking、Basic Memory、SuperLocalMemory 等，外部检索 2026-12-22），命中 SSPL-1.0 的典型是**底层数据库**（MongoDB、Elasticsearch 7.11+ 等）。因此红线排查应落在**依赖树与图谱后端选型**上：若采用 Neo4j CE（GPLv3）或 MongoDB/Elasticsearch（SSPL-1.0）作为记忆底座，才真正触发网络服务/分发条款风险。**建议法务对本机实际依赖树执行 `pip-licenses` / `license-checker` 全量扫描【待实测】**，不得凭项目名做许可判断。

> 上表许可结论除 Zep 本仓 `LICENSE` 与 `README.md` 为源码直证外，其余为 **2026-12-22 外部公开资料检索核验**，升格为采购/法务依据前须逐仓复核 LICENSE 文件。

### 1.4 内容指纹口径 B

本件按主理人最新要求采用**口径 B：不登记自身指纹**。文首与文末署名块六要素齐全，第六要素显式声明"按口径 B 不登记自身指纹"。如需对本件做完整性锚定，应对**本件外部的独立清单文件**写入 SHA-256，避免自指循环；不得以"把指纹字段填进自身再哈希"的方式声称得到稳定指纹（该操作在数学上无不动点）。

---

## 二、Zep 源码逐层研读（文件 + 行号级证据）

### 2.1 Zep 对外 API 表面 = 四层对象模型

`mcp/zep-mcp-server/internal/server/tools.go:8-71` 定义了 12 个只读工具，正好暴露四类对象：

| 工具 | 行号 | 暴露对象 |
|---|---|---|
| `get_thread_messages` / `get_episodes` / `get_episode` / `get_episode_mentions` | `tools.go:38-46`、`:58-61`、`:68-71` | **L1 情节/消息** |
| `get_user_nodes` / `get_node` / `get_user` | `tools.go:18-31`、`:48-51` | **L2 实体节点** |
| `get_user_edges` / `get_edge` / `get_node_edges` | `tools.go:33-36`、`:53-56`、`:63-66` | **L3 事实边** |
| `get_user_context` / `search_graph` | `tools.go:8-16` | **L4 装配上下文块** |

`mcp/zep-mcp-server/docs/TOOLS.md:33` 进一步给出 `scope ∈ {edges, nodes, episodes}`，`integrations/livekit/python/README.md:282-283` 给出完整 scope 枚举：`edges`, `nodes`, `episodes`, `observations`, `thread_summaries`, `auto`。

### 2.2 四层架构的证据重建

> **方法声明**：仓内不存在题名"四层架构"的文档；下表是从源码反向重建，每条均附可复核的文件:行号。**四层是"语义抽象 + 时间有效性 + 上下文装配"层级，不是磁盘冷热层级。**

#### L1 — 情节层（Episode / Message，原始事实来源与溯源根）

| 项 | 内容 |
|---|---|
| 职责 | 保存原始消息与摄入事件（episode），作为所有抽取结果的**溯源根**；携带 `created_at` 决定事实时间轴 |
| 源码证据 | `mcp/zep-mcp-server/docs/TOOLS.md:226-252`（`get_episodes` / 临时数据摄取事件）；`ingestion/README.md:184-198`（`created_at` 缺失将用摄入时间代替）；`legacy/src/store/migrations/000000000001_database_setup.up.sql:44-60`（`messages` 表含 `content`、`token_count`、`metadata`） |
| 关键机制 | 分块 500 字符 / 50 重叠，10k 硬上限，由 `TextChunker` + `LimitGuard` 双保险（`ingestion/README.md:200-209`）；时间戳由 loader 保留（如 Slack `ts`，`ingestion/src/zep_ingest/loaders/slack.py:20`） |
| 失效模式 | **F1 回填时间毒化**：无 `created_at` 的 episode 被赋予摄入时间，且因"最新 `valid_at` 胜出"导致**事实失效判定永久选错幸存者**（`ingestion/README.md:186-189`，原文称 "silent backfill killer"） |

#### L2 — 实体层（Entity / Node，本体约束下的语义主体）

| 项 | 内容 |
|---|---|
| 职责 | 从情节抽取实体节点，按本体分类并维护节点级 `summary` |
| 源码证据 | `ontology/default_ontology.py:119-129`（`ZEP_NODE_ONTOLOGY` 含 User / Assistant / Preference / Location / Event / Object / Topic / Organization / Document 九类）；`:4-18`（User 与 Assistant 为 singleton 约束）；`mcp/zep-mcp-server/docs/TOOLS.md:175`（节点含 `uuid`, `name`, `labels`, `summary`） |
| 关键机制 | 实体规范化（canonicalizer）：`ingestion/src/zep_ingest/transforms/canonicalizer.py`；本体可按应用自定义（`zep-eval-harness/config/user_ingestion_config/ontology.py`） |
| 失效模式 | **F2 抽取异步滞后**：写后不能在同轮读到图事实（`integrations/langgraph/python/README.md:285-290`，"no read-after-write of graph facts within a turn"）；**F3 抽取耗时**：图处理 5–20 秒/条消息（`zep-eval-harness/README.md:550`） |

#### L3 — 双时态事实层（Edge / Fact，时间有效性 + 冲突消解）

| 项 | 内容 |
|---|---|
| 职责 | 以边表达实体间事实，携带 `valid_at` / `invalid_at` / `expired_at` 三时间字段，实现"何时为真"与历史版本保留 |
| 源码证据 | `ingestion/src/zep_ingest/triples.py:63-64`（`valid_at`, `invalid_at` 字段定义）、`:108-109`（ISO 时间戳校验）、`:132-133`（序列化）；`integrations/autogen/python/src/zep_autogen/graph_memory.py:147-149`（同时导出 `expired_at`, `valid_at`, `invalid_at`）；`benchmarks/longmemeval/zep_longmem_eval.py:319-320`（`valid_at` 缺省显示 "date unknown"，`invalid_at` 缺省显示 "present"）；`examples/python/agent-memory-full-example/agents.py:201-203` |
| 冲突消解 | **严格"最新 `valid_at` 胜出"**（`ingestion/README.md:187`、`:598-599`，原文 "survivor selection under contradiction (strictly latest-`valid_at`)"）；摄取侧不负责检索侧裁决（`:596-602`） |
| 失效模式 | **F4 冲突消解无置信度/权威加权**：`ingestion/README.md:599` 明确 "confidence/authority weighting, and as-of search" 属摄取包**不修复**的范围，即由云端或自建检索侧承担；在无 source-authority 的 A2A 多 Agent 网络中，低可信 Agent 的最新时间戳事实可覆盖高可信 Agent 的事实 |

#### L4 — 上下文块 / 摘要层（Context Block + User Summary + Observations + Thread Summaries）

| 项 | 内容 |
|---|---|
| 职责 | 按字符预算把 L1–L3 的结果**预装配成单一上下文字符串**，并叠加用户级摘要，供每轮 prompt 注入 |
| 源码证据 | `zep-eval-harness/config/evaluation_config/retrieval_strategy.py:8-12`（`scope="auto"`、`MAX_CHARACTERS=10_000`、打包 edges/nodes/episodes/observations/thread summaries、user summary 单独获取并前置）、`:25-27`、`:39-57`、`:100-125`；`zep-eval-harness/README.md:399-401`；`integrations/livekit/python/README.md:282-283` |
| 上下文预算实测工件 | 上游评测工件 `benchmarks/locomo/experiments/experiment_20251207_215609/experiment_summary.json` 中 `context_tokens.all_runs_combined.mean ≈ 1995.64`、`p99 = 2127`（10 runs × LOCOMO-10） |
| 失效模式 | **F5 字符预算不等于 token 预算**：10,000 字符上限在中文/代码/JSON 场景下 token 数波动大；**F6 auto 模式关闭 reranker/limit**（`retrieval_strategy.py:8-10`、`:25-27`），无法做按查询频率的精细配额 |

### 2.3 完整数据流（证据串联）

```
[外部源: Slack / 邮件 / 文档 / 对话]
   │ ingestion 管线（loader → transform: chunker/contextualizer/canonicalizer → LimitGuard）
   │  证据: ingestion/README.md:184-209, ingestion/src/zep_ingest/pipeline.py
   ▼
L1 Episode / Message（保留源 created_at；否则摄入时间毒化 F1）
   │ 异步 LLM 抽取（5–20 s/条；无同轮 read-after-write F2/F3）
   │  证据: zep-eval-harness/README.md:550, integrations/langgraph/python/README.md:285-290
   ├──► L2 Entity/Node（本体分类 + summary）  evidence: ontology/default_ontology.py:119-129
   └──► L3 Edge/Fact（valid_at / invalid_at / expired_at；latest valid_at wins）
                                             evidence: ingestion/README.md:187, :598-599
                    │
                    │ graph.search(scope="auto", max_characters=10000) + user_summary
                    │  证据: retrieval_strategy.py:60-125
                    ▼
L4 Context Block（edges + nodes + episodes + observations + thread_summaries）
                    │ 注入 prompt
                    ▼
              Agent / LLM 响应
```

补充证据：参考 Agent 采用"一次性读本体与最高连接度节点并缓存"以压低热路径开销（`examples/python/agent-with-zep/README.md:7-8`），以及"每次运行 12 次检索调用上限 + 去重"（`:14-16`）——这是 Zep 侧**唯一可见的缓存/预算控制**，且是**应用层手写**，不是记忆层内建的存储分层。

### 2.4 上游自带基准工件（可引用的真实数字，已标注来源）

`benchmarks/locomo/experiments/experiment_20251207_215609/experiment_summary.json`（10 runs，LOCOMO-10，`gpt-4o-mini`，temperature 0.0，edge/node limit 30，cross_encoder）：

| 指标 | 均值 | 标准差 | 说明 |
|---|---|---|---|
| accuracy | 0.80318 | 0.00432 | 10 次重复，min 0.79805 / max 0.81234 |
| completeness_complete_rate | 0.76494 | 0.00573 | — |
| retrieval_latency p99（全合并） | 0.88536 s | — | 单次检索 p99 近 0.9 s |
| context_tokens（全合并） | 1995.64 | 59.19 | 约 2k token/轮上下文块 |
| response_latency p99（全合并） | 6.74516 s | — | 含 LLM 响应 |

> **来源标注**：以上为**上游仓库提交工件**，非本席实测，且依赖 Zep Cloud 与外部模型；仅用作 §6 复现校验的参考锚点，不可当作本机生产基线。本仓 `benchmarks/locomo/config.py:31-34` 显示默认 `gpt-4o-mini`、`temperature=0.0`；`zep-eval-harness/zep_ingest_users.py:164` 使用 `uuid.uuid4().hex[:8]` 生成随机用户后缀——**上游评测台无全局固定随机种子**，这是复现性的实质缺口，须由我们的实验框架补齐（见 §6.4）。

---

## 三、四方案生产选型对照表

### 3.1 主对照表（含与热/温/冷三层的映射）

| 维度 | **Mem0** | **Zep（Cloud + Graphiti）** | **Letta（MemGPT）** | **LangMem** |
|---|---|---|---|---|
| **记忆模型** | LLM 抽取事实 + 向量检索；分 user/agent/run 级；默认 **add-only**（外部核验） | **情节→实体→双时态事实→上下文块** 四层；图为中心 | **Core memory（prompt 内可编辑 Block）+ Archival memory + Conversation history**；Agent 自主编辑 | 语义/情景/程序三类记忆操作原语；热路径写入 + 后台提取；需自建存储 |
| **图/向量后端** | 可插拔向量库（Qdrant 等）；**图记忆已移出 OSS SDK**（外部核验） | Graphiti 需 **Neo4j 5.26+ / FalkorDB 1.1.2+ / Neptune**（外部核验）；Zep Cloud 专有图存储 | **Postgres + pgvector**（自托管 server） | **无自带后端**，由 LangGraph `BaseStore` 提供 |
| **时间有效性（bitemporal）** | 无严格双时态；以事实增删/更新为主【外部核验】 | **原生双时态**：`valid_at` / `invalid_at` / `expired_at`（源码直证 `triples.py:63-64`、`graph_memory.py:147-149`） | 无双时态；以块版本 / 对话时间为主【外部核验】 | 无双时态；时间戳由自选型存储决定 |
| **冲突消解** | 检索时择胜或人工清理；无内建时间裁决 | **strictly latest-`valid_at` wins**（`ingestion/README.md:187, :598-599`）；不附置信度/权威加权 | Agent 自编辑覆盖（Block 覆写），无自动时间裁决 | 由调用方 `update_memory` 策略决定 |
| **多用户隔离** | `user_id` / `agent_id` / `run_id` 一等字段 | `user_id` + `group_id` + `graph_id`（`tools.go`、`retrieval_strategy.py:65`）；`legacy` 用 `project_uuid`（SQL:12） | **以 Agent 为持久化单元**，per-user 为模式而非一等存储（外部核验） | 依赖 LangGraph store 的 namespace（如 `("memories", "user-1")`，`integrations/langgraph/python/README.md:280`） |
| **写后可见性** | 抽取后可见（延迟取决于管线） | **异步 5–20 s，无同轮图事实 read-after-write**（`langgraph/README.md:285-290`、`eval-harness/README.md:550`） | Core Block 即时；归档异步 | 热路径即时，后台提取滞后 |
| **自托管难度** | 低（向量库可嵌入） | **Zep Cloud 不可自托管**；改自托管须换 Graphiti + 自建图库与摄入/租户/权限 | 中（Postgres + App Server + Docker Compose） | 极低（纯库，但需自建全部基础设施） |
| **许可协议** | **Apache-2.0**（Cloud 专有） | 本仓/Graphiti **Apache-2.0**；Zep Cloud **专有** | **Apache-2.0**（Cloud 专有） | **MIT** |
| **AGPL-3.0 / SSPL-1.0 命中** | 核心**未命中** | 核心**未命中** | 核心**未命中** | **未命中** |
| **映射到热/温/冷** | 热=向量命中缓存；温=事实库；冷=需自建对象归档 | 热=L4 Context Block（每轮 ~2k token）；温=L3 事实边 + L2 节点；冷=L1 原始情节**理论上可归档，但 Zep Cloud 不开放分层控制** | 热=Core Block；温=Archival（pgvector）；冷=需自建 | 完全不提供分层，须由我方实现 |

### 3.2 红线与适配性裁决（对主权人网络）

主权人底座要求：**HMAC-SHA3-512 树 / AES-256-GCM / IBC / 国密 SM9·SM10·ZUC / 量子随机数 / ABE / HSM、敏感字段全程密文、操作全入不可篡改审计链、跨集群可迁移**。逐条对照：

1. **Zep Cloud 直接出局**：不可自托管（`README.md:19-21`、`:66-70`），记忆密文须交由外部托管平台，与"敏感字段全程密文 + HSM + 审计链"不兼容。可作为**只读参照实现与评测基准**，不作为生产运行时。
2. **Graphiti 可作为 L3 双时态子模块的参考实现或受控组件**：Apache-2.0、可自托管；但需引入 Neo4j/FalkorDB 并自行补齐租户隔离、ABE、审计入链与冷热分层；许可上须避开 GPLv3/SSPL-1.0 后端（优先 FalkorDB BSD-3 或自研 Postgres 表）。【后端许可须逐仓复核，待实测】
3. **Mem0 适合作为"快速起量"对照臂**：Apache-2.0、隔离字段完整，但 add-only 与图记忆付费化使其在"经验沉淀且要防冲突"的场景不如双时态模型。
4. **Letta 适合作为"Agent 自编辑记忆"对照臂**：Core Block 与我方 §2.5「上下文预算分层」思想高度同构，但其 memory 归属 Agent 而非用户/租户，跨集群迁移需重构身份模型。
5. **LangMem 适合作为原语库**：MIT、无绑定，可抽取其记忆操作接口用于我方 M4 层，但不可作为完整记忆底座。

**明确选型结论**：**不引入任何一家作为整体记忆底座**；采取「**10-09 三层主架构为主干 + 吸收 Graphiti/Zep 的双时态事实与冲突消解 + 借鉴 Letta 的 Core Block 预算思想**」的自持路线；四方案仅作 A2A 实验中的**对照臂**与**接口基准**。

---

## 四、与 10-09 三层方案的差异分析（不作和稀泥式结论）

对照基线：`DF-ARCH-20261009-WORKBUDDY-01`（热/温/冷三层；HeatScore；成本扳机；CDC 去重 + AES-256-GCM-SIV；冷层元数据常驻温层；冷层向量退出主索引）。

### 4.1 我们漏了什么（★ 必须补，按严重度降序）

| ID | 缺口 | 证据 | 后果 | 补齐动作 |
|---|---|---|---|---|
| **L-1** | **完全没有时间有效性维度**：10-09 方案的 MU 只有 $H$（热度）与 SLA 标签，**没有 `valid_at` / `invalid_at` / `expired_at`**，也没有"事实何时为真"语义 | Zep `triples.py:63-64`、`ingestion/README.md:186-189` | 技能沉积一旦过期（模型升级、权限变更、人事变动），旧经验与新经验并存，检索按热度取到**已失效事实**；这是"技能沉积"最危险的隐性故障 | 在 MU 元数据新增三时间字段 + `supersedes_mu_id`；降级/晋升均不得改写 `valid_at` |
| **L-2** | **无冲突消解规则**：只有去重（字节级 CDC，`10-09 §2.7.1`），无**语义级矛盾消解** | `ingestion/README.md:598-599` | 两个 Agent 写入相反经验时，去重无效，靠热度择胜等于"谁热谁对" | 引入"时间戳优先 + 来源权威加权 + 审计留痕"三段裁决；**修正 Zep 的 strictly-latest 缺陷**（见 §4.2 S-3） |
| **L-3** | **无实体/关系图语义**：MU 之间是引用入度 $D_{in}$（标量），无类型化实体与边 | `ontology/default_ontology.py:119-134` | 跨集群"经验可迁移"（G5）只能做文本相似迁移，无法沿关系图做结构化迁移 | 增加轻量 `Entity`/`Relation` 侧索引，映射至 MU 的 $\mathbb A_m$ 属性集 |
| **L-4** | **无用户级摘要层**：10-09 有 L0 常驻与 L1 索引目录，但没有 Zep 式"每用户一份高层摘要、一次获取前置" | `retrieval_strategy.py:39-57, :102-108` | 跨会话人物/角色画像需每次重组 | 将用户摘要归为 L0 常驻段的受限子集（受密文与审计约束） |
| **L-5** | **未定义摄入时间语义**：10-09 的迁移中 $t$ 是系统时钟，未区分"事件发生时间"与"系统记录时间" | `ingestion/README.md:184-198` | A2A 离线/补录场景重演 F1 时间毒化 | 强制 episode 携带源 `created_at`，缺失即拒绝入库或隔离标记 |

### 4.2 我们做得更严的地方（不后退）

| ID | 强项 | 对比 Zep 的严苛之处 |
|---|---|---|
| **S-1** | **存储成本分层 + 成本扳机 + 盈亏平衡期**（10-09 §2.3.4、§6.3） | Zep 四层是语义层，无介质单价、无 $T_{BE}$、无"不划算就不降级"判据；**我们可对每笔迁移给出否决理由，Zep 不能** |
| **S-2** | **后量子加密与审计链贯穿每层**（10-09 §2.8）：DEK 分层包装、ABE、HMAC-SHA3-512 树、每 epoch SM9 签名 | Zep 本仓无对应自托管加密/审计落地（`mcp/zep-mcp-server/README.md:5` 甚至明确为 read-only MCP server）；**Zep 无法直接满足主权人合规底座** |
| **S-3** | **来源权威加权的可扩展空间**：10-09 的 $V(m)\in[0,1]$ 已预留业务权重与属性集 $\mathbb A_m$ | Zep 明确 "strictly latest-`valid_at`"，不附置信度/权威加权（`ingestion/README.md:599`）⇒ **在多 Agent 对抗环境下可被"时间戳抢注"攻击**；我们的 $V(m)$ + ABE 属性可升级为权威裁决 |
| **S-4** | **吞吐/延迟/容量三重护栏 + 三级容量预警**（10-09 §2.7.4、§3.4） | Zep 仅有字符预算 10,000（`retrieval_strategy.py:27`）与参考 Agent 手写 12 次调用上限（`agent-with-zep/README.md:15-16`） |
| **S-5** | **token 侧沉没成本模型**（10-09 §2.5、§6.4）直接对准"千元级"痛点 | Zep 的上下文块按字符预算装配，`context_tokens ≈ 1996`（上游工件），**无按效用/token 比的背包最优注入** |

### 4.3 根本范式不同（这是最关键的一句结论）

> **Zep 的问句是「哪个事实现在为真？」**（temporal truth）；
> **10-09 方案的问句是「这份记忆值不值得占这份资源？」**（marginal utility per unit cost）。

- Zep 以**事实的语义与时间有效性**为第一性原理，假设存储与检索成本可由平台吸收，因此采用"全量入图 + 字符预算装配"；其成本随沉积单调上升，且写入侧 LLM 抽取成本高（上游按字节计费即是证据，外部核验）。
- 10-09 方案以**单位记忆的边际收益/边际成本**为第一性原理，假设事实可能失效但首先必须控制成本，因此采用"热度 + SLA + 成本扳机 + 降冷/压缩/淘汰"。
- **二者不可简单合并为一个"四层"**：把 Zep 四层叠在我们的三层之上，会产生两套互相冲突的生命周期（图边永不降冷 vs MU 按 $T_{BE}$ 降冷）。

### 4.4 裁决表

| 项 | 裁决 | 理由 |
|---|---|---|
| 10-09 热/温/冷三层主干 | **保留** | 唯一具备成本可否认性与合规落地的主干 |
| Zep 双时态字段 + 冲突消解 | **吸收**进 MU 元数据层（不新增第四存储层） | 补 L-1/L-2，成本仅为元数据增量 |
| Zep L2 实体/关系 | **吸收为可选侧索引** | 补 L-3，且可复用已有属性集 $\mathbb A_m$ |
| Zep L4 上下文块装配 | **吸收其"每用户摘要一次前置"思想**，但替换为我方背包注入（§2.5） | 补 L-4 而不退回字符预算 |
| Zep Cloud 作为运行时 | **拒绝** | C-1 / C-3：无自托管、不可控密文与审计 |
| 用"四层"替换"三层" | **拒绝** | 范式冲突（§4.3），会导致双生命周期 |

---

## 五、四层架构接口定义（对接三层基线）

为让 A2A 实验可对各方案做**同口径替换**，定义统一接口 `AgentMemoryGraph`（Python `Protocol`）。四层既是 Zep 的语义分层，也是我方三层之上的**逻辑视图**；物理落层由 `tier_of()` 按 10-09 HeatScore 与成本扳机决定，**逻辑层与物理层解耦**是本设计的核心裁决。

```python
from __future__ import annotations
from datetime import datetime
from typing import Protocol, Iterable, Literal
from pydantic import BaseModel, Field

Tier = Literal["HOT", "WARM", "COLD"]
Layer = Literal["L1_EPISODE", "L2_ENTITY", "L3_FACT", "L4_CONTEXT"]

class Episode(BaseModel):                       # L1
    episode_id: str
    group_id: str                               # user / cluster / domain
    content: str
    created_at: datetime                        # 源事件时间；缺失须隔离（禁静默用摄入时间）
    ingested_at: datetime
    source_authority: float = Field(ge=0.0, le=1.0)   # 我方增强：对抗 Zep "latest-only"

class Entity(BaseModel):                        # L2
    entity_uuid: str
    name: str
    labels: list[str]
    summary: str | None = None
    attributes: dict = Field(default_factory=dict)     # 映射 10-09 的属性集 A_m

class Fact(BaseModel):                          # L3
    fact_uuid: str
    source_node_uuid: str
    target_node_uuid: str
    fact: str
    valid_at: datetime
    invalid_at: datetime | None = None
    expired_at: datetime | None = None
    provenance_episode_ids: list[str]
    source_authority: float = Field(ge=0.0, le=1.0)
    # ↓ 我方三层基线字段（Zep 无）
    heat_score: float = Field(ge=0.0, le=100.0)
    physical_tier: Tier
    dedup_tag: str | None = None
    audit_leaf_hash: str

class ContextBlock(BaseModel):                  # L4
    text: str
    token_budget: int
    included_fact_uuids: list[str]
    user_summary: str | None = None
    retrieval_ms: float

class AgentMemoryGraph(Protocol):
    # L1
    def add_episode(self, ep: Episode) -> str: ...
    def get_episodes(self, group_id: str, lastn: int) -> Iterable[Episode]: ...
    # L2
    def upsert_entity(self, ent: Entity) -> str: ...
    def get_entity(self, entity_uuid: str) -> Entity: ...
    # L3
    def resolve_conflict(self, candidates: list[Fact]) -> Fact: ...
    def as_of_search(self, group_id: str, query: str, at: datetime) -> list[Fact]: ...
    def tier_of(self, fact: Fact) -> Tier: ...   # 10-09 §2.3.4 成本扳机
    # L4
    def build_context_block(self, query: str, token_budget: int) -> ContextBlock: ...
    # 横切
    def audit_leaf(self, op: str, payload: dict) -> str: ...   # HMAC-SHA3-512 树
```

**冲突消解默认实现（我方对 Zep 的显式修正）**：

$$
\text{survivor} = \arg\max_{f\in\mathcal F}\Big[\ \mathbb 1[f.\text{valid\_at}\le t]\cdot\big(\omega_t\,\tilde v(f) + \omega_a\,f.\text{source\_authority}\big)\ \Big],\quad \omega_t+\omega_a=1
$$

其中 $\tilde v(f)$ 为 `valid_at` 的归一化序位，建议初值 $(\omega_t,\omega_a)=(0.6,0.4)$【假设值·待实测】；当 $\omega_a=0$ 时退化为 Zep 的 strictly-latest。该设计**把 Zep 的硬规则变成可调、可审计、可对 A2A 对抗源加权的软规则**。

**逻辑层→物理层映射**：

| 逻辑层 | 物理层（10-09） | 说明 |
|---|---|---|
| L1 原始情节 | COLD（元数据/摘要常驻 WARM） | 对应 10-09 设计 C-1 |
| L2 实体 | WARM 侧索引（热实体摘要进 HOT） | 新增，补 L-3 |
| L3 事实边 | 按 $H^{eff}$ 与 $T_{BE}$ 落 HOT/WARM/COLD | 复用 10-09 全部迁移与扳机 |
| L4 上下文块 | 运行时装配，不持久化全量；仅审计留痕 | 替换 Zep 字符预算为 token 背包注入 |

---

## 六、A2A 网络实验的复现校验设计（只设计，不执行）

### 6.1 假设与零假设

| 编号 | 备择假设 $H_1$ | 零假设 $H_0$ | 检验对象 |
|---|---|---|---|
| **H1** | 吸收双时态 + 权威加权冲突消解后，A2A 网络的**过期事实误用率**下降 | 无差异 | L3 语义正确性 |
| **H2** | 三层主干 + 上下文背包注入相比 Zep 式字符预算装配，在**质量不回归**前提下使单轮 $T_{in}$ 下降 | 无差异或质量回归 | 10-09 G1 / G3 |
| **H3** | 结合历史负载特征的弹性调度（10-09 §3）降低 P99 与单位会话成本，且不存在显著异质负效应 | 无差异 | 10-09 G2 / G4 |
| **H4** | 跨集群迁移（G5）在加密与审计约束下不引入不可归因成本 | 归因缺口为零 | 10-09 G5 / G6 / G7 |

### 6.2 变量口径、处理与对照

- **处理组 $T=1$**：逻辑四层接口 + 10-09 三层物理主干 + 双时态/权威加权 + 背包注入 + 弹性调度。
- **对照组 $T=0$**：三臂并存，避免单臂比较偏差：
  - `C0`：10-09 原始三层（无双时态）；
  - `C1`：Zep 式四层语义装配（字符预算 10,000，strictly-latest）；
  - `C2`：Mem0 式 add-only 事实库。
- **结果变量 $Y$**：
  1. `expired_fact_misuse_rate`（过期事实被引用次数 / 总引用次数）
  2. `input_tokens_per_turn`（$T_{in}$）
  3. `recall@10` / `faithfulness`
  4. `p99_retrieval_ms`、`p99_e2e_ms`
  5. `cost_per_session`（按 10-09 §6.4）
  6. `audit_chain_verification_rate`（须恒为 1，作为合规性硬门）
- **协变量 $X$**：会话轮数、沉积体量、访问频次、SLA 分布、Agent 来源权威分、集群标签、时段、租户规模。

### 6.3 四方法分工（主权人指定，缺一不可）

| 方法 | 在本实验中的不可替代作用 | 具体设定 |
|---|---|---|
| **蒙特卡洛实验模拟（MC）** | 在**不上生产、不调用付费 API** 的前提下，先在合成 A2A 流量上验证阈值行为、抖动率、$T_{BE}$ 与容量预警的稳健性；用**公共随机数（CRN）**与对偶变量降低方差 | 到达率 Poisson($\lambda$)，访问服从 Zipf($\alpha$)，情节大小对数正态；$R=10{,}000$ 次重复【假设值】，种子 `20261222` |
| **神经网络预测（NN）** | 学习「访问特征 → 热度/召回/成本」的代理模型 $f_\theta$，用于：① 预测型调度的反事实补全；② 当 PSM-DID 平行趋势受质疑时生成合成对照（NN-augmented DID） | MLP/LSTM 代理；按**租户分组切分**训练/验证/测试（防泄漏）；报告 MAPE 与 ECE 校准误差；种子 `20261222` |
| **PSM-DID** | 在**准实验 A2A 灰度**中估计处理效应的平均因果量 ATT；用倾向得分匹配消除"高负载集群先被选中试点"的选择偏差 | Logit $e(X)=P(T=1\mid X)$；1:1 最近邻匹配 + 卡尺 $0.2\sigma_{\text{logit}(e)}$；平衡性 SMD < 0.1；**平行趋势预检**（前期交互项不显著） |
| **贝叶斯因果森林（BCF）** | 估计**异质处理效应 CATE** $\tau(x)=E[Y(1)-Y(0)\mid X=x]$，回答"哪类集群/会话真正受益、哪类受损"并给后验可信区间 | 贝叶斯加性回归树 + 因果森林；报告 $P(\tau(x)>0\mid \mathcal D)$ 与后验分位；用途是**决定实施顺序**（对应 10-09 §9 Gate 的"转向"） |

> **四者关系不是并列的四个"准确率"，而是因果证据链**：MC 做机制预检 → NN 做预测与反事实补全 → PSM-DID 给 ATT 主效应 → BCF 给异质性与部署优先级。**若四者结论冲突，以 PSM-DID + BCF 的准实验估计为准，MC/NN 仅作机制解释。**

### 6.4 样本量、随机种子与粒子物理置信度门槛

#### 样本量（可计算）

双侧显著性水平取 3σ 对应 $\alpha=0.0027$（$z_{1-\alpha/2}=2.9677$），功效 $1-\beta=0.90$（$z_{0.90}=1.2816$），最小可检出标准化效应 $\delta=0.30$ SD【假设值】：

$$
n_{\text{per arm}} \approx \frac{2\,(z_{1-\alpha/2}+z_{1-\beta})^2}{\delta^2}
= \frac{2\,(2.9677+1.2816)^2}{0.30^2} \approx 401
$$

计入 20% 访谈/日志缺失【假设值】⇒ **每组 ≥ 502 个会话簇**（按 cluster-robust SE 再乘以设计效应 $\text{DEFF}=1.5$【假设值】⇒ **每组 ≥ 753**）。5σ 发现门槛（$\alpha=5.7\times10^{-7}$，$z\approx4.90$）下同口径 $n\approx 854$/组，含损耗与 DEFF ⇒ **每组 ≥ 1,281**【假设值推导】。

#### 粒子物理置信度门槛

| 层级 | 门槛 | 对应 p 值（双侧） | 对应后验概率 | 用途 |
|---|---|---|---|---|
| **排除（Reject）** | < 2σ | $p>0.0455$ | $P(\tau>0)<0.954$ | 视为无证据，不得宣称收益 |
| **证据（Evidence）** | **≥ 3σ** | $p\le 2.70\times10^{-3}$ | $P(\tau>0)\ge 0.9987$ | 允许进入下一 Gate、有限推广 |
| **发现（Discovery）** | **≥ 5σ** | $p\le 5.73\times10^{-7}$ | $P(\tau>0)\ge 0.9999997$ | 允许写入正式基线指标库并对外陈述"已验证" |

- **Look-elsewhere effect（多重比较）**：本实验有 6 个结果变量 × 3 个对照臂 = 18 项主检验；采用 **Bonferroni** 将 3σ 门槛收紧为 $\alpha/18=1.5\times10^{-4}$（等效 $z\approx3.81$）【基元推导】，并以 **Westfall–Young 重抽样**做更精确的全局校正【待实测】。
- **盲化与预注册**：① 固定种子与切分后**冻结**配置哈希；② 指标判据在揭盲前锁定，禁止事后挑选子集（"HARKing"）；③ 上游 Zep 自带 LOCOMO 工件仅作为**参考锚点**，不得替代我方对照臂。
- **硬合规门**：`audit_chain_verification_rate < 1` 或出现任一明文凭据泄漏 ⇒ **无论统计显著性如何，一票否决**，对应物理实验中的"探测器未通过校准，数据作废"。

#### 随机种子与可复现性要求

- 全局主种子 `SEED = 20261222`；派生种子 `seed_stream = hashlib.sha256(f"{SEED}:{stream_name}".encode()).digest()[:8]` 转为 int，各方法独立流（MC / NN / PSM / BCF 互不干扰）。
- 必须固定：`random.seed`、`numpy.random.default_rng`、`torch.manual_seed`、`PYTHONHASHSEED=20261222`；NN 训练设 `deterministic=True`。
- **补齐上游缺口**：`zep-eval-harness/zep_ingest_users.py:164` 的 `uuid4()` 随机后缀在复现实验中须替换为按种子派生的确定性 ID。

### 6.5 可复现校验脚本（纯本地、零付费 API、零凭据读取）

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DF-ARCH-20261222-WORKBUDDY-01 §6.5
A2A 记忆层选型复现校验脚本（设计稿；本轮不执行）
仅使用本地合成数据；不读取任何凭据、不发起网络调用、不调用任何付费 API。
"""
import hashlib, random, json, argparse
import numpy as np

SEED = 20261222
SIGMA_EVIDENCE = 3.0
SIGMA_DISCOVERY = 5.0
N_MC = 10_000                      # 【假设值】MC 重复次数

def stream_seed(name: str) -> int:
    h = hashlib.sha256(f"{SEED}:{name}".encode("utf-8")).digest()
    return int.from_bytes(h[:8], "big")

def two_sided_p_from_z(z: float) -> float:
    import math
    return math.erfc(abs(z) / math.sqrt(2.0))

def mc_tier_policy(n_runs: int = N_MC) -> dict:
    """阶段 0：蒙特卡洛验证热度分层 + 成本扳机的稳健性（CRN 公共随机数）。"""
    rng = np.random.default_rng(stream_seed("mc"))
    zipf_alpha = 1.1                      # 【假设值】
    lam = 0.8                             # 【假设值】请求到达率
    p_hot, p_warm, p_cold = 12.0, 3.0, 1.0  # 【假设值】单价相对比，沿用 10-09 §2.4
    demotions_ok, thrash = 0, 0
    for _ in range(n_runs):
        n_items = int(rng.poisson(200))   # 【假设值】
        ranks = rng.zipf(zipf_alpha, size=max(n_items, 1))
        access = 1.0 / np.power(ranks, zipf_alpha)
        hot = access >= np.quantile(access, 0.95)
        warm = (~hot) & (access >= np.quantile(access, 0.70))
        # 成本扳机（10-09 §6.3）：仅当 Δp - A30*e > 0 才降级
        delta_p = (p_warm - p_cold) * (8 / 1024)   # 【假设值】8 MiB
        e_cost, a30 = 0.0006, 0.5                  # 【假设值】
        denom = delta_p - a30 * e_cost
        if denom > 0:
            demotions_ok += 1
        thrash += int(np.sum(hot & (access < 0.5 * np.quantile(access, 0.95))))
    return {
        "mc_runs": n_runs,
        "demote_economically_justified_rate": demotions_ok / n_runs,
        "thrash_count": thrash,
        "seed": SEED,
    }

def psm_did_att(df, outcome: str, treatment: str = "T", post: str = "post",
                unit: str = "unit", time: str = "t", caliper_sd: float = 0.2):
    """阶段 2：倾向得分匹配 + 双重差分 ATT（cluster-robust 近似）。"""
    # 依赖 pandas / statsmodels；此处为契约骨架，运行前须通过预注册配置校验
    import pandas as pd                          # noqa: F401
    import statsmodels.formula.api as smf        # noqa: F401
    model = smf.logit(f"{treatment} ~ X1 + X2 + X3 + X4", data=df).fit(disp=False)
    df = df.assign(ps=model.predict(df))
    logit = np.log(df.ps.clip(1e-6, 1 - 1e-6))
    caliper = caliper_sd * float(logit.std())
    # 1:1 最近邻匹配（按 seed 打乱打破平局），SMD 平衡性检查见主报告
    # ...（实作时补齐）
    did = smf.ols(f"{outcome} ~ {treatment}*{post}", data=df).fit(
        cov_type="cluster", cov_kwds={"groups": df[unit]})
    coef, se = did.params[f"{treatment}:{post}"], did.bse[f"{treatment}:{post}"]
    z = coef / se
    return {"att": float(coef), "se": float(se), "z": float(z),
            "p_two_sided": two_sided_p_from_z(z),
            "sigma": abs(z) / 1.0,
            "evidence_3sigma": abs(z) >= SIGMA_EVIDENCE,
            "discovery_5sigma": abs(z) >= SIGMA_DISCOVERY}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["mc", "all"], default="mc")
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()
    random.seed(args.seed)
    np.random.default_rng(stream_seed("main"))
    out = {"config": {"seed": args.seed, "n_mc": N_MC,
                      "sigma_evidence": SIGMA_EVIDENCE,
                      "sigma_discovery": SIGMA_DISCOVERY,
                      "bonferroni_m": 18,
                      "adjusted_alpha_3sigma": 0.0027 / 18},
           "mc": mc_tier_policy()}
    print(json.dumps(out, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
```

> 脚本中 PSM 匹配与 BCF 后验采样为**契约骨架**（已给出接口、口径与门槛），实作需在预注册后填充；本轮按主权人"只做设计、不跑长时任务"要求**不执行**。

### 6.6 可复现命令序列（均为本地只读/模拟，不含付费 API）

```bash
# 1) 锚定源码版本
git -C "C:/Users/欧阳宏俊/.zcode/workspace/default/opensrc/zep" rev-parse HEAD

# 2) 逐条复核本件行号证据（示例）
git -C "C:/Users/欧阳宏俊/.zcode/workspace/default/opensrc/zep" show HEAD:README.md | nl -ba | sed -n '17,31p;66,70p'
git -C "C:/Users/欧阳宏俊/.zcode/workspace/default/opensrc/zep" show HEAD:ingestion/README.md | nl -ba | sed -n '184,209p;596,602p'
git -C "C:/Users/欧阳宏俊/.zcode/workspace/default/opensrc/zep" show HEAD:ontology/default_ontology.py | nl -ba | sed -n '119,139p'
git -C "C:/Users/欧阳宏俊/.zcode/workspace/default/opensrc/zep" show HEAD:zep-eval-harness/config/evaluation_config/retrieval_strategy.py | nl -ba | sed -n '1,30p'

# 3) 复核上游基准工件（不调用服务）
python -c "import json;d=json.load(open('C:/Users/欧阳宏俊/.zcode/workspace/default/opensrc/zep/benchmarks/locomo/experiments/experiment_20251207_215609/experiment_summary.json',encoding='utf-8'));print(d['aggregated_metrics']['accuracy']['mean'],d['aggregated_metrics']['context_tokens']['all_runs_combined']['mean'])"

# 4) 许可依赖树全量扫描（待实测，仅输出许可清单，不触发网络）
# pip-licenses --format=json --output-file=./licenses.json

# 5) 阶段 0 蒙特卡洛预检（本轮不执行，预注册后执行）
# PYTHONHASHSEED=20261222 python a2a_memory_validate.py --phase mc --seed 20261222
```

---

## 七、实施顺序与待决事项

| 序 | 动作 | 依赖 | 门槛 |
|---|---|---|---|
| 1 | 在 10-09 MU 元数据补 `valid_at/invalid_at/expired_at/source_authority/supersedes_mu_id`，**不改物理三层** | 无 | §1.2 红线持续有效 |
| 2 | 实现 §5 `resolve_conflict()` 软裁决 + 源时间强制校验（补 F1/F4） | 1 | A2A 合成数据下过期事实误用率下降达 3σ |
| 3 | 以 §6 设计在单集群非生产槽位做 PSM-DID 准实验灰度 | 2 | 平行趋势通过；SMD < 0.1；审计验根 100% |
| 4 | BCF 异质性分析决定横向推广顺序（对应 10-09 §9 Gate） | 3 | 无显著负效应子群被强行推广 |
| 5 | 许可依赖树全量法务复核（AGPL-3.0 / SSPL-1.0 / GPLv3 排查） | 无（并行） | 零未申报 Copyleft 依赖 |

**待决事项**：
- **P-1**：`resolve_conflict()` 的 $(\omega_t,\omega_a)$ 初值是否采纳 $(0.6,0.4)$【假设值】，或由主权人指定 A2A 节点权威分级表。
- **P-2**：图谱后端若引入，是否批准以 FalkorDB（BSD-3）或 Postgres 关系表实现 L2，规避 Neo4j CE（GPLv3）与 MongoDB/Elasticsearch（SSPL-1.0）。
- **P-3**：是否授权在预注册后执行 §6.5 脚本（本轮未执行）；执行环境须完全离线、零凭据注入。

---

## 八、证据与命令台账（可对抗性复核）

| 项 | 值 |
|---|---|
| `date -u "+%Y-%m-%d %H:%M:%S UTC"` | RC=0，输出 `2026-12-22 05:05:06 UTC` → 北京时间 `2026-12-22 13:05` |
| `git -C <zep> log -1 --format=...` | RC=0，HEAD `cfa2ab2bbc3c7085d636479b719bcf64608162cc` |
| Zep 文件全清单 | 1,051 行（含 `.git` 外全部文件），已导出核对顶层结构 |
| 本件引用的源码文件 | `README.md`, `LICENSE`, `ontology/default_ontology.py`, `mcp/zep-mcp-server/internal/server/tools.go`, `mcp/zep-mcp-server/docs/TOOLS.md`, `ingestion/README.md`, `ingestion/src/zep_ingest/triples.py`, `ingestion/src/zep_ingest/loaders/slack.py`, `integrations/langgraph/python/README.md`, `integrations/livekit/python/README.md`, `integrations/autogen/python/src/zep_autogen/graph_memory.py`, `zep-eval-harness/README.md`, `zep-eval-harness/config/evaluation_config/retrieval_strategy.py`, `zep-eval-harness/zep_ingest_users.py`, `benchmarks/locomo/config.py`, `benchmarks/locomo/benchmark.py`, `benchmarks/longmemeval/README.md`, `benchmarks/longmemeval/zep_longmem_eval.py`, `examples/python/agent-with-zep/README.md`, `examples/python/agent-memory-full-example/agents.py`, `legacy/src/store/memory_ce.go`, `legacy/src/store/migrations/000000000001_database_setup.up.sql`, `legacy/src/lib/search/rrf.go`, `benchmarks/locomo/experiments/experiment_20251207_215609/experiment_summary.json` |

---

```
席位ID     : workbuddy-hy4（agent-specialist 智行远 承制，主理人 沈铎持平 核）
唯一标识符 : UID-HY4-20261222-04
件号       : DF-ARCH-20261222-WORKBUDDY-01
时点       : 北京时间 2026-12-22 13:05（date -u 读数 2026-12-22 05:05:06 UTC 换算）
所依据输入 : 主权人 2026-12-22「重读所涉及的所有项目与文档再进一步计划实施」指令；本机 Zep 仓 HEAD cfa2ab2
内容指纹   : 按口径 B 不登记自身指纹（口径说明见 §1.4）
```
