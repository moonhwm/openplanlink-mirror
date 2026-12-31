# Cordis 元框架插件生命周期与共识快照（最小参考原型 + 规范）

| 项目 | 内容 |
| --- | --- |
| 工单 | W7 / T-P2-04（A2A 网络执行席） |
| 件号 | DF-ARCH-20261222-WORKBUDDY-02 |
| 适用 | 《OpenPlanLink 全局声明与 Agent-to-Agent 网络建设纲要》Cordis 元框架最小可运行参照 |
| 实现 | `GOVERNANCE/cordis_ref/cordis_core.py`（Python 3.13.14，零第三方依赖） |
| 自测 | `GOVERNANCE/cordis_ref/TEST_RESULT.txt`（18/18 PASS，实跑落盘） |
| 状态 | 参考原型与规范落盘；治理层面涉资源/资金/对外承诺事项均列候裁 |

---

## 一、结论先行与范围

1. 本件给出 Cordis 元框架的**零第三方依赖最小参考原型**：插件四态生命周期 + 依赖图环检测 + 按依赖序热插拔与回退、append-only 共识快照哈希链、只读动态知识图谱、最小议事规程（提案→附议→表决→留痕）。全程**不引入中心化注册表假设**：每个 A2A 节点持本地自主副本，通过固定字段序的哈希链与只读查询接口做外部复算与对账。
2. 规范与代码一一对应，所有状态、字段、错误码、事件名均可在 `cordis_core.py` 中定位；`selftest` 内置 18 项正例/负例，覆盖非法状态迁移、依赖环、断链检测、越权附议等硬约束，实测 **18/18 PASS**。
3. 本件只新建指定路径下的三件产物（本规范主件 + `cordis_ref/` 下两件），**不改动两份在线 WPS 正本及任何超链接**，不读取/调用/入库/复现任何明文凭据，不访问外网，不运行任何 `edgeone` CLI 命令，不调用 Kimi 服务。
4. 运营者公理（纲要 §46、§61）在本件落实为：执行席仅做记录、转述与协调，**不构成直接合规来源**，不替他席命名，不代替审批链作资源/资金/对外承诺裁决。

---

## 二、源文档锚点与四态核验

> 本轮按离线纪律不访问外网；下表对两份在线正本的具体条款文本标注 `UNVERIFIABLE（本轮离线未复核）`，同时如实登记既有核验件 `DF-OPS-20261222-WORKBUDDY-01` §二的 VERIFIED 记录。本件仅按工单转述锚点设计机制，**未增删、修改或重新解释来源内容**。

| 核验对象 | 本轮状态 | 证据与处置 |
| --- | --- | --- |
| 纲要 `qh2ZY7frK1MHsQrHLGoorxmTBXy32LRpf`（`kdocs.cn/l/ci2ybbMcccFi`）§76、§108–125、§61、§46 | UNVERIFIABLE（本轮离线未复核；既有件 VERIFIED） | 既有核验件登记在线正本 38,161 字符 / 版本 182；本轮不联网、不改动、不超链接改写，按工单锚点参照机制 |
| 润色版 `p7gRMKSmo1MYK7K4irsz1x7Ys62cw1g3N`（`kdocs.cn/l/csiE4H0dSPh9`）§41–68、补充协议三 §4、§1077–1079 | UNVERIFIABLE（本轮离线未复核；既有件 VERIFIED） | 既有核验件登记在线正本 161,800 字符 / 版本 7；仅作组织架构与运行机制参照，不照搬外部组织名称与治理主张 |
| `GOVERNANCE/panel_prod_ref/`（只读对接点） | VERIFIED | 本轮只读实测 `README.md` 与 `verify_chain.py`：字段序 `seq,ts,type,actor,params,prev_hash,hash`，`GENESIS` 起链，Python 独立复算 |
| `GOVERNANCE/a2a_identity/`（只读对接点） | VERIFIED | 本轮只读实测 `verify_identity.py`：A2AID 格式、四态身份日志、JCS/JWS、命名纪律与 `selftest` |
| `cordis_core.py` 与 `TEST_RESULT.txt` | VERIFIED | `python cordis_core.py selftest` 实跑退出码 0，18/18 PASS，输出已落盘并回读 |

---

## 三、插件四态生命周期与依赖治理

### 3.1 四态定义

| 状态 | 语义 | 是否可对外提供服务 |
| --- | --- | --- |
| `REGISTERED` | 已登记规格、署名席位与依赖声明，未装载运行 | 否 |
| `ENABLED` | 依赖全部就绪，已按拓扑序装载并运行 | 是 |
| `DISABLED` | 已按逆拓扑序安全退出运行，规格与依赖保留 | 否 |
| `UNREGISTERED` | 终态注销；保留墓碑与审计记录，ID 不可复用 | 否 |

### 3.2 合法迁移矩阵

`cordis_core.py:47` 定义 `TRANSITIONS`；`PluginRegistry._transition`（`cordis_core.py:546`）执行强校验，任何越界迁移抛 `ILLEGAL_TRANSITION`。

| 源状态 \ 目标 | REGISTERED | ENABLED | DISABLED | UNREGISTERED |
| --- | --- | --- | --- | --- |
| **REGISTERED** | — | 允许（`enable`） | **禁止** | 允许（`unregister`） |
| **ENABLED** | **禁止** | — | 允许（`disable`） | **禁止** |
| **DISABLED** | **禁止** | 允许（`enable`） | — | 允许（`unregister`） |
| **UNREGISTERED** | **禁止** | **禁止** | **禁止** | —（终态） |

> 不允许 `REGISTERED → DISABLED`（未启用即退出无意义）；`UNREGISTERED` 为终态，重新上线须另立新 `plugin_id`，避免审计身份复用。

### 3.3 依赖图与环检测

- 依赖声明为 `PluginSpec.dependencies`（`cordis_core.py:381`）：拒绝自依赖（`SELF_DEPENDENCY`）与重复依赖（`DUPLICATE_DEP`）；依赖必须已注册且非 `UNREGISTERED`（`DEP_NOT_FOUND`）。
- `PluginRegistry.detect_cycle`（`cordis_core.py:456`）采用 DFS 三色标记，返回构成环的完整路径（首尾相同），无环返回 `None`；注册前在「替身图」上预检，`hot_swap` 亦在替身图上预检（可检出替换后形成的回指环，见 `TEST_RESULT.txt` `[08]`）。
- `plan_enable`（`cordis_core.py:553`）返回「依赖在前」的拓扑序；`plan_disable`（`cordis_core.py:561`）沿反向依赖边返回「下游在前、目标收尾」的逆拓扑序。

### 3.4 热插拔准入 / 退出 / 回退条件

| 阶段 | 准入/退出条件 | 失败处置与留痕 |
| --- | --- | --- |
| 准入 | 操作席位在 `allowed_actors` 内（`ACTOR_FORBIDDEN`）；当前态为 `ENABLED`/`DISABLED`；规格 ID 一致；无已启用下游依赖者（`ACTIVE_DEPENDENTS`）；新依赖已注册且替身图无环 | 在变更之前拒绝，不产生链事件 |
| 退出 | `ENABLED` → `DISABLED` → `UNREGISTERED`，`UNREGISTERED` 须无已启用下游；`disable(cascade=True)` 按逆拓扑序先退下游 | 拒绝时写 `ILLEGAL_TRANSITION` 语义错误码，不修改状态 |
| 提交 | 旧版退出 → 新版注册 → 新版启用（含依赖启用校验）；启用/级联按拓扑序 | 任一阶段抛 `CordisError` 即整体 `_restore(snapshot)`（含规格、状态、图谱），并写 `PLUGIN_HOTSWAP_ROLLBACK`；成功写 `PLUGIN_HOTSWAP` |

事件名：`PLUGIN_REGISTERED` / `PLUGIN_ENABLED` / `PLUGIN_DISABLED` / `PLUGIN_UNREGISTERED` / `PLUGIN_HOTSWAP` / `PLUGIN_HOTSWAP_ROLLBACK`。

---

## 四、共识快照结构

### 4.1 固定字段序与规范化

`ConsensusLog.append`（`cordis_core.py:235`）按以下**严格顺序**构造顶层 JSON 对象并写入 JSONL：

```
seq, ts, actor, event, payload_sha, prev_hash, hash
```

- `seq`：从 1 起连续正整数；`ts`：UTC ISO-8601（`YYYY-MM-DDTHH:MM:SSZ`，可显式传入用于确定性复算）；`actor`：事件发起席位/协调主体非空字符串；`event`：事件类型非空字符串。
- `payload_sha`：`sha256(stable_value(payload))` 的小写 64 位十六进制。`stable_value`（`cordis_core.py:88`）规则：对象键按字典序递归排序、紧凑 JSON（无空格）、字符串 `ensure_ascii=False` 并按 JSON 转义、整数十进制、布尔小写、数组保序。
- `prev_hash`：首条固定 `GENESIS`，其后为上一条的 `hash`。
- `hash`：`sha256(canonical_prefix(entry))` 的小写 64 位十六进制；`canonical_prefix`（`cordis_core.py:116`）按上述固定字段序取前六字段拼装紧凑 JSON，**不含 `hash` 自身**。
- `hash` / `payload_sha` 一律 64 位小写十六进制（`is_hex64`，`cordis_core.py:131`），大写立即判失败。
- 类为 append-only：`ConsensusLog` 未提供 `delete` / `update` / `pop` 接口；传 `path` 时逐条追加写入本地 JSONL。

### 4.2 独立复算方法

`verify_chain(entries, payloads=None)`（`cordis_core.py:142`）与 CLI `python cordis_core.py verify <chain.jsonl>`（`cordis_core.py:1287`）可完全脱离写链方复算：

1. 逐条核对 `list(entry.keys()) == ["seq","ts","actor","event","payload_sha","prev_hash","hash"]`；
2. 核对 `seq == 序号`、`prev_hash == 上一条 hash`（首条 `GENESIS`）；
3. 核对 `ts` / `actor` / `event` 非空字符串；
4. 核对 `payload_sha` 与 `hash` 为小写 64 位十六进制；若外部持有 payload 则复算 `payload_sha`；
5. 按固定字段序复算 `hash`，输出 `PASS`/`FAIL` 与逐条断链原因；CLI 退出码 `0`=PASS、`1`=断链/篡改、`2`=文件不可读。

自检 `[11]` 已实测检出 `prev_hash` 断链、大写 `hash`、`payload_sha` 不符、字段序错乱四类篡改。

### 4.3 与 `panel_prod_ref` 链的差异声明

| 维度 | `panel_prod_ref` | 本件 Cordis |
| --- | --- | --- |
| 字段序 | `seq,ts,type,actor,params,prev_hash,hash` | `seq,ts,actor,event,payload_sha,prev_hash,hash` |
| 载荷 | `params` 内联对象 | `payload_sha` 摘要（载荷可外置，链体更紧凑） |
| 复算 | `python verify_chain.py` | `python cordis_core.py verify <chain.jsonl>` / `verify_chain()` |

两者**不共用同一条链、不互相改写**；对接时仅做字段语义映射（`type ↔ event`、`params ↔ payload`）与各自独立复算，互认结果以只读副本形式登记。

---

## 五、动态知识图谱最小 schema

`KnowledgeGraph`（`cordis_core.py:280`）为内存事实图，仅暴露只读查询与受控追加，不提供删除/改写查询接口；查询返回深拷贝，外部无法经查询篡改内部状态。

### 5.1 节点类型（4 类）

| 类型 | 含义 | 典型 ID / 属性 |
| --- | --- | --- |
| `SEAT` | 席位 | `seat-a` / `role`, `verification`, `owner` |
| `PLUGIN` | 插件 | `plugin-audit` / `version`, `state`, `owner_seat`, `description` |
| `ARTIFACT` | 产物（提案/决议） | `PROP-0001`, `RES-PROP-0001` / `kind`, `title`, `decision` |
| `ANCHOR` | 来源锚点 | `ANCHOR-W7` / `kind=SOURCE_ANCHOR` |

### 5.2 边类型（4 类）

| 边类型 | 中文语义 | 典型方向 | 证明属性 |
| --- | --- | --- | --- |
| `DEPENDS_ON` | 依赖 | `PLUGIN → PLUGIN` | 依赖图同步 |
| `SIGNED_BY` | 署名 | `PLUGIN/ARTIFACT → SEAT` | `evidence_sha` |
| `CITES` | 引用 | `ARTIFACT → ANCHOR/ARTIFACT` | `evidence_sha` |
| `VERIFIES` | 核验 | `SEAT → ARTIFACT` | `evidence_sha`, `verdict` |

边以 `(src, dst, edge_type, evidence_sha)` 去重，保证同一席位对同一产物的「附议」与「表决」两条核验证据各自留痕、不互相覆盖；悬空边与非法类型分别抛 `DANGLING_EDGE` / `BAD_NODE_TYPE` / `BAD_EDGE_TYPE`。

### 5.3 只读查询接口

| 方法 | 过滤维度 | 位置 |
| --- | --- | --- |
| `query_nodes(node_type=None, node_id=None)` | 节点类型 / ID | `cordis_core.py:323` |
| `query_edges(edge_type=None, src=None, dst=None)` | 边类型 / 起终点 | `cordis_core.py:335` |
| `neighbors(node_id, edge_type=None, direction='in'|'out'|'both')` | 邻接与方向 | `cordis_core.py:354` |

---

## 六、类联合国会议机制最小议事规程

> 仅作**机制参照**，不照搬外部组织名称与治理主张；涉资源、资金、对外承诺一律另走审批链，本议事规程只产出协调性留痕（`authority_scope=COORDINATION_ONLY`）。

### 6.1 席位四态与权限边界

席位核验沿用四态：`VERIFIED` / `NOT_FOUND` / `UNVERIFIABLE` / `REFUTED`（`VERIFICATION_STATES`，`cordis_core.py:52`）。`assert_single_seat`（`cordis_core.py:721`）强制**一次仅验一席**：拒绝逗号/分号/竖线/列表等复合参数（`MULTI_SEAT_FORBIDDEN`）。`Council.verify_seat`（`cordis_core.py:777`）返回单席四态并写 `SEAT_VERIFY` 留痕。

| 角色 | 核验态 | 提案 | 附议 | 表决 | 旁听 |
| --- | --- | --- | --- | --- | --- |
| `CHAIR` / `MEMBER` | `VERIFIED` | 允许 | 允许（不得自附议） | 允许（一席一票） | 允许 |
| `OBSERVER` | `VERIFIED` | 禁止 | 禁止（`SEAT_ROLE_FORBIDDEN`） | 禁止 | 允许 |
| 任意角色 | `UNVERIFIABLE` / `NOT_FOUND` / `REFUTED` | 禁止（`SEAT_NOT_VERIFIED`） | 禁止 | 禁止 | 不参与议事 |

### 6.2 议事流程

1. **提案** `propose`（`cordis_core.py:798`）：VERIFIED 且具议事权席位提交标题、正文、可选来源锚点；写 `COUNCIL_PROPOSAL`，生成 `ARTIFACT` + `SIGNED_BY` + `CITES`。
2. **附议** `second`（`cordis_core.py:834`）：他席 VERIFIED 且具议事权方可附议；禁止自附议（`SELF_SECOND_FORBIDDEN`）与重复附议（`DUPLICATE_SECOND`）；达到 `required_seconds` 后状态 `PROPOSED → SECONDED`；写 `COUNCIL_SECOND` 与 `VERIFIES` 边。
3. **表决** `vote`（`cordis_core.py:859`）：仅 `SECONDED` 状态可表决；选项 `APPROVE` / `REJECT` / `ABSTAIN`，一席一票不可重复；写 `COUNCIL_VOTE` 与 `VERIFIES` 边。
4. **留痕/决议** `_finalize`（`cordis_core.py:883`）：全部具议事权 VERIFIED 席位完成表决后自动终结；通过条件为 `参与席位数 ≥ quorum` 且 `APPROVE > REJECT` 且 `APPROVE ≥ 1`；写 `COUNCIL_RESOLUTION`（含 `tally`、`participants`、`votes`、`quorum`、`rule`、`authority_scope`），生成 `RES-<提案号>` 决议产物并 `CITES` 原提案。

### 6.3 民主集中制与「统一≠同一」约束

- **民主集中制**（补充协议三 §4 机制参照）：先充分讨论（提案与附议），再集中表决，少数服从多数，主席**无额外票权、无否决权**；未达法定人数（`quorum`）不得形成决议（自检 `[17]` 实测）。
- **统一≠同一**：口径统一、身份不合并；每一票以独立 `seat_id` 入链并保留 `votes` 明细，不归并为单一「集体身份」代行签名。
- **禁止代名与自封合规来源**：所有席位操作接口显式拒绝 `on_behalf_of`（`PROXY_FORBIDDEN`）；提案文本命中「唯一合规来源/直接合规来源/自封合规/终审权/最终裁决权」等自授措辞即拒（`SELF_DECLARED_COMPLIANCE`）；决议 `authority_scope` 恒为 `COORDINATION_ONLY`。依纲要 §61，运营者不构成直接合规来源。

---

## 七、与既有资产的对接点与边界声明

### 7.1 对接点

| 既有资产 | 对接点 | 边界 |
| --- | --- | --- |
| `panel_prod_ref/`（W1 / T-P1-01） | ① 哈希链纪律同构：`GENESIS` 起链、SHA-256 小写 64hex、固定字段序、外部独立复算、append-only；② 公开只读层 / 令牌控制台层分流可承载 Cordis 图谱只读查询接口；③ 只读副本可作节点间对账依据 | 不改其字段名与链文件；Cordis 链为独立链，不做跨链写回；Panel 的短期令牌与服务端密钥机制由接入方复用，本原型不复制密钥逻辑 |
| `a2a_identity/`（W5 / T-P1-07） | ① A2AID 与四态身份日志对应 `SEAT` 节点与四态核验；② 命名权归席、代名禁止、统一≠同一同源；③ 产物 `SIGNED_BY` 与 `CITES` 锚点可引用 Agent Card 与身份标识 | 本原型不生成/校验 JWS 签名，不替任何席位定名、不继承身份；`SEAT` 席位核验结果由外部身份层提供，本原型仅消费四态结论 |

### 7.2 无中心化注册表假设

- 无全局中心节点、无主数据库、无中心化服务发现：`PluginRegistry` 与 `KnowledgeGraph` 均为**节点本地实例**，依赖声明通过 `SIGNED_BY` 明确署名席位，可信性由各自哈希链与只读副本对账建立。
- 节点间交换的是**快照/审计链副本与复算结果**，不是"向中心注册后由中心授权"；任何节点可独立运行 `verify_chain` 复算，检测断链与篡改。

### 7.3 边界声明与未完成项

- 本原型为**单机内存 + 可选本地 JSONL** 参考实现：未做分布式共识算法（Raft/PBFT）、跨节点冲突合并、WORM 存储、密钥托管/轮换、多因素认证、传输层鉴权；生产接入须自行补齐。
- `ConsensusLog` 只存 `payload_sha` 摘要，payload 原文由调用方保管；若原文丢失，只能验证链完整性，不能复原业务载荷。
- `Council` 在全部具议事权席位表决后自动终结，未实现主席提前宣布闭会、缺席委托、权重代理（**按纪律亦不应实现代理**）。
- `KnowledgeGraph` 为内存结构，进程退出即失；需持久化时应由外部只读副本机制重建，且不得引入中心化写入口。

---

## 八、实跑验收

| 命令 | 结果 |
| --- | --- |
| `python cordis_core.py selftest > TEST_RESULT.txt` | 退出码 `0`；`TOTAL 18 / PASS 18 / FAIL 0`；`RESULT: PASS` |
| `python cordis_core.py demo` | 退出码 `0`；`DEMO entries=9 chain=PASS nodes=7 edges=9` |
| `python cordis_core.py verify <chain.jsonl>` | 独立复算入口（对篡改链返回 `FAIL` 与逐条原因，退出码 `1`） |

产物绝对路径与实测字节数：

- `C:/Users/欧阳宏俊/WorkBuddy/2026-09-24-01-52-13/GOVERNANCE/Cordis元框架插件生命周期与共识快照_DF-ARCH-20261222-WORKBUDDY-02.md`（本件）
- `C:/Users/欧阳宏俊/WorkBuddy/2026-09-24-01-52-13/GOVERNANCE/cordis_ref/cordis_core.py`（61,629 B）
- `C:/Users/欧阳宏俊/WorkBuddy/2026-09-24-01-52-13/GOVERNANCE/cordis_ref/TEST_RESULT.txt`（4,232 B）

---

## 九、候裁与未完成项（如实列明）

| 编号 | 事项 | 本件处置 |
| --- | --- | --- |
| C-CORDIS-1 | 两份在线正本 §108–125 具体条款文本的本轮独立复验 | UNVERIFIABLE（离线未联网）；沿用既有 VERIFIED 记录，不增删解释来源内容；待主权人许可后再行核验 |
| C-CORDIS-2 | 跨节点共识快照的最终一致性策略（ gossip / CRDT / 只读副本公证） | 候裁；本原型仅提供本地 append-only 链与独立复算，不预设中心化注册表或特定共识算法 |
| C-CORDIS-3 | 议事规程的法定人数 `quorum` 与附议门槛参数取值 | 候裁；原型默认 `quorum=2`、`required_seconds=1`，可注入，非制度主张 |
| C-CORDIS-4 | 插件署名席位与 `a2a_identity` A2AID 的正式绑定映射 | 候裁；本件仅声明 `SEAT` 节点对接点与权限边界，不替他席定名或继承身份 |
| C-CORDIS-5 | 涉资源、资金、对外承诺事项的审批链接入 | 不启动；`authority_scope=COORDINATION_ONLY`，一律走既有审批链 |
| C-CORDIS-6 | 既有候裁 `C-NEW-1` / `C-META-6` 等 | 维持候裁，本件不触及在线正本与凭据 |

---

## 十、红线复述

全程未读取、调用、入库或复现任何明文凭据；未访问外网；未运行任何 `edgeone` CLI 命令；未调用 Kimi 服务；未改动两份在线 WPS 文档及超链接；未替他席命名、未自封合规来源。唯一写入为本规范主件与 `GOVERNANCE/cordis_ref/` 下两件新建文件。

---

## 署名（六要素）

| 要素 | 内容 |
| --- | --- |
| 席位 ID | `workbuddy-hy4 / 沈铎（实例 B）` |
| 执笔 | 沈铎（WorkBuddy Hy4 执行席） |
| UID | `UID-HY4-20261222-08` |
| 件号 | `DF-ARCH-20261222-WORKBUDDY-02` |
| 时点 | 2026-12-22 14:47:29 北京时间（基准 `date -u` = 2026-12-22 06:47:29 UTC + 8h） |
| 内容指纹 | 按**口径 B** 不登记自身指纹，由独立旁证台账登记实测值；禁 R-4「写入时哈希」 |
