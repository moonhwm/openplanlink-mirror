# Agent Card 与节点身份标识规范

> 工单 **W5 / T-P1-07**。本件为**新建规范主件**，不改动任何既有在线正本与超链接。
> 适用基线：《OpenPlanLink 全局声明与 Agent-to-Agent 网络建设纲要》 + A2A 协议 v1.0.1（2026-05-28）。
> 核心命题：**连续可追溯的节点身份标识 + 机器可读 Agent Card + 指纹校验工具**，支撑节点发现与接入。

---

## 一、结论先行

1. 节点身份采用**自描述、可逐段解析、带上游链路指针**的管线式标识 `A2AID|<ver>|<tier>|<node>|<instance>|<epoch>|<chain>`；层级、数据链路、生命周期纪元均内嵌，不依赖任何中心化注册表即可核验来源与完整性。
2. Agent Card 以 A2A v1.0.1 必填字段为骨架，身份与生命周期信息置于 `x-a2a-*` 扩展字段；`signatures[]` 使用 **JWS（RFC 7515）** 对 **JCS（RFC 8785）** 规范化序列登记签名。
3. 规范**不假设中心化策展注册表**（A2A Spec §8.1 留白）：节点发现走「已知端点直取 → Well-Known 路径 → 可信种子 gossip → 本地缓存」四条并行路径，注册表作为可选增强而非前提。
4. 三项先行检查（NOTICE 署名、密钥扫描、SBOM 登记）在**任何第三方节点引入前**完成；分层许可先于技术接入。
5. 命名纪律为硬约束：**命名权归席、代名禁止、统一≠同一**。本件仅为 `workbuddy-hy4 / 沈铎（实例 B，工作区侧）` 自建标识，**不替他席命名、不自封合规来源**。
6. 随附零第三方依赖校验器 `a2a_identity/verify_identity.py`；`selftest` 实跑结果落盘于 `a2a_identity/TEST_RESULT.txt`。

---

## 二、依据与锚点（只读引用）

| 来源 | 锚点 | 本件采纳要点 |
| --- | --- | --- |
| 纲要 `https://www.kdocs.cn/l/ci2ybbMcccFi`（`qh2ZY7frK1MHsQrHLGoorxmTBXy32LRpf`） | §39 | 第三方引入前 NOTICE 署名、密钥扫描、SBOM 登记三项先行；分层许可 |
| 同上 | §43 | 未补全 MCP 服务以 WorkBuddy 生态为基准 |
| 同上 | §61 | 永久性自指订正：**运营者不构成直接合规来源** |
| 同上 | §108–125 | 共识快照、统一身份认证、只读副本、权限访问、动态知识图谱 |
| 同上 | §176 | 协议分层 |
| 润色版 `https://www.kdocs.cn/l/csiE4H0dSPh9`（`p7gRMKSmo1MYK7K4irsz1x7Ys62cw1g3N`） | §112 | 连续可追溯身份标识；反映层级与数据链路；节点信息不全时仍可安全取数并核验来源与完整性；生成/分发/更新/注销全留日志 |
| 同上 | §1077–1079 | 席位卡备案、权限边界、验收规程 |
| A2A 协议 v1.0.1 | Spec §8.1 | Agent Card MUST 可得；**规范不规定策展注册表标准 API** |
| A2A 协议 v1.0.1 | 签名层 | JWS（RFC 7515）+ JCS（RFC 8785）用于卡片签名与规范化序列化 |

> 上述在线正本与超链接**零访问、零改动**；锚点取自工单给定内容。本件不读取其中任何明文凭据片段。

---

## 三、命名纪律与权限边界（硬约束）

| 规则 | 表述 | 在本件中的落实 |
| --- | --- | --- |
| 命名权归席 | 任一节点的名称、代名、别名只能由该席位自身声明 | 示例卡只声明 `workbuddy-hy4` 实例 B；上游链为 `NO_UPSTREAM`，**不虚构父节点** |
| 代名禁止 | 不得以"某席代表/代理/别名"形式替他席命名 | 身份串的 `node` 段即席位自述 ID，无 `alias`/`proxy` 字段 |
| 统一≠同一 | "统一身份认证"指**接口与校验口径统一**，不得偷换为"身份主体同一" | §六明确：口径统一不合并主体；每个 `A2AID` 唯一且不互认 |
| 运营者非合规来源 | §61：运营者不构成直接合规来源 | §七的"三项先行"与分层许可是**独立证据链**，不以运营者身份替代 |
| 不自封合规来源 | 本席不宣称任何全局裁决权 | §九候裁清单保留全部跨席争议，交主权人裁定 |

---

## 四、节点身份标识格式

### 4.1 语法

```
A2AID|<ver>|<tier>|<node>|<instance>|<epoch>|<chain>
```

正则（校验器采用同一定义，`fullmatch`）：

```
^A2AID\|(?P<ver>[1-9][0-9]*)\|(?P<tier>T[0-9]+-[A-Z][A-Z0-9-]*(?:\.T[0-9]+-[A-Z][A-Z0-9-]*)*)\|(?P<node>[a-z0-9][a-z0-9-]{2,31})\|(?P<instance>[A-Z0-9]{1,8})\|(?P<epoch>[0-9]{6})\|(?P<chain>NO_UPSTREAM|UP:(?:T[0-9]+-[A-Z][A-Z0-9-]*(?:\.T[0-9]+-[A-Z][A-Z0-9-]*)*)/[a-z0-9][a-z0-9-]{2,31}/[A-Z0-9]{1,8}@[0-9]{6})$
```

### 4.2 字段定义

| 段 | 名称 | 约束 | 语义 |
| --- | --- | --- | --- |
| `A2AID` | 方案前缀 | 固定字面量 | 标识族；与 URL scheme、产品名解耦 |
| `<ver>` | 格式版本 | 正整数，无前导零 | 语法版本；本规范为 `1`，变更需新版本 |
| `<tier>` | 节点层级 | `T<层号>-<角色>`，多级以 `.` 连接 | 反映节点在架构中的层级；见 4.3 |
| `<node>` | 席位/节点 ID | `2–32` 位小写字母、数字、`-` | 席位**自述**名称，禁止代名 |
| `<instance>` | 实例标签 | `1–8` 位大写字母/数字 | 同席多实例区分（实例 A / 实例 B） |
| `<epoch>` | 生命周期纪元 | 6 位数字，单调不减 | 每次 UPDATED 加一；REVOKED 后冻结 |
| `<chain>` | 数据链路指针 | `NO_UPSTREAM` 或 `UP:<tier>/<node>/<instance>@<epoch>` | 指向上游节点标识的关键投影；反映数据链路关系 |

**层级字典（本规范基准，允许扩展角色名但不得复用层号语义）**

| 层号 | 角色 | 含义 |
| --- | --- | --- |
| `T0` | `ROOT` | 全局声明 / 协议基线层（**层级**，不是合规权威声明） |
| `T1` | `DOMAIN` | 域 / 生态层（如 WorkBuddy 生态） |
| `T2` | `SEAT` | 席位层（本执行席所属层） |
| `T3` | `AGENT` | Agent 实例层 |
| `T4` | `TOOL` | 工具 / MCP 服务层（对齐纲要 §43） |

**本执行席标识（示例与实测统一）**

```
A2AID|1|T2-SEAT|workbuddy-hy4|B|000006|NO_UPSTREAM
```

> `NO_UPSTREAM` 表示**本席未声明上游节点**，既不虚构父节点（代名禁止），也不宣称自身为根权威（不自封合规来源）。节点信息不全时，取数方应降级为「卡片签名 + 规范摘要 + 生命周期日志」三件套核验，**不得**因 chain 缺失而拒绝安全取数（对齐润色版 §112）。

### 4.3 数据链路关系的可追溯性

- `chain` 为 `UP:...` 时，其投影值必须能在上游 Agent Card 的 `x-a2a-identity` 中逐段匹配（层号、节点、实例、纪元）。
- 链路为**有向无环**：取数方沿 `chain` 回溯，遇 `NO_UPSTREAM` 终止；检测到环即判 `FAIL`。
- 链路深度不计入信任等级；**层级高不等于可信**（纲要 §61）。

### 4.4 四态生命周期与状态机

| 状态 | 中文 | 进入条件 | 必留日志 |
| --- | --- | --- | --- |
| `GENERATED` | 生成 | 标识铸造、摘要绑定、格式校验通过 | 是 |
| `DISTRIBUTED` | 分发 | 卡片投递至发现通道（不要求注册表受理） | 是 |
| `UPDATED` | 更新 | 卡片内容变更、`epoch+1`、重签 | 是 |
| `REVOKED` | 注销 | 标识退役、停止发现、缓存标记失效 | 是（终态） |

合法迁移矩阵：

```
GENERATED   -> DISTRIBUTED, REVOKED
DISTRIBUTED -> UPDATED, REVOKED
UPDATED     -> UPDATED, REVOKED
REVOKED     -> (无出边，终态)
```

**非法迁移示例**（selftest 负例）：`REVOKED -> DISTRIBUTED`（复活）、`GENERATED -> UPDATED`（跳过分发）、`REVOKED -> REVOKED`（终态自转）。

### 4.5 生命周期日志字段

每条日志为对象，字段完整性由校验器逐项检查：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `ts` | string | 是 | RFC 3339 UTC 时点，形如 `2026-12-22T05:10:44Z` |
| `identity` | string | 是 | 与卡片 `x-a2a-identity` 逐字一致 |
| `event` | enum | 是 | 四态之一 |
| `from_state` | enum/null | 是（键必须存在） | 前态；首条为 `null` |
| `to_state` | enum | 是 | 后态 |
| `actor` | string | 是 | 执行席位 ID，禁止孤立"本席" |
| `uid` | string | 是 | 执行唯一标识符 |
| `epoch` | integer | 是 | 日志内单调不减；**末条**须与标识 `epoch` 一致 |
| `digest` | string | 是 | `sha256:<64hex>` 或显式 `EXAMPLE_ONLY_*` 占位 |
| `note` | string | 否 | 变更说明 |

日志以数组形式置于 `x-a2a-lifecycle-log`；**首条必须为 `GENERATED` 且 `from_state=null`**，末条 `to_state` 必须等于卡片 `x-a2a-lifecycle-state`。

---

## 五、Agent Card 字段映射（A2A v1.0.1）

示例主件：`a2a_identity/agent-card.example.json`。

| A2A v1.0.1 字段 | 必填 | 本席取值 / 映射来源 |
| --- | --- | --- |
| `name` | 是 | `WorkBuddy Hy4 执行席（实例 B，工作区侧）` ← 席位自述 |
| `description` | 是 | 席位能力描述 |
| `url` | 是 | `https://example.invalid/a2a/workbuddy-hy4-b`（保留域，无真实端点） |
| `version` | 是 | `2026.12.22-01` ← 卡片版本（非协议版本） |
| `provider` | 否 | `{ organization, url }`，本例使用 `example.invalid` |
| `documentationUrl` | 否 | `https://example.invalid/docs/a2a/workbuddy-hy4-b` |
| `capabilities` | 是 | `streaming=false`、`pushNotifications=false`、`stateTransitionHistory=true`、`extensions[]` |
| `securitySchemes` | 是 | `a2aJws`：`type=http`、`scheme=bearer`、`bearerFormat=JWS-ES256-JCS` |
| `security` | 是 | `[{ "a2aJws": [] }]` —— **无凭据值** |
| `defaultInputModes` | 是 | `["text/plain","application/json"]` |
| `defaultOutputModes` | 是 | `["text/plain","application/json"]` |
| `skills` | 是 | 每项 `id`/`name`/`description`/`tags` 必填 |
| `supportsAuthenticatedExtendedCard` | 否 | `false` |
| `signatures` | 否 | JWS 签名数组（见 §六） |

扩展字段（不覆盖 A2A 必填语义）：

| 扩展字段 | 内容 |
| --- | --- |
| `x-a2a-example-only` | `true`，显式标注全卡为示例 |
| `x-a2a-identity` | 4.4 的身份串 |
| `x-a2a-lifecycle-state` | 当前四态 |
| `x-a2a-lifecycle-log` | 日志数组（4.5） |
| `x-a2a-integrity` | 规范化摘要与签名核心定义 |
| `x-a2a-naming-discipline` | 命名纪律机器可读声明 |

**凭据红线**：卡内**不得**出现任何明文 API Key、Token、私钥、sendkey、临时签名 URL 参数。`security`/`securitySchemes` 只声明**方案类型**，不承载值；签名段为占位符并标注 `EXAMPLE_ONLY`。

---

## 六、JWS + JCS 签名与验签流程

### 6.1 签名核心（signable core）

```
signable_core = card − { signatures, x-a2a-integrity }
```

即：签名覆盖除 `signatures[]` 与 `x-a2a-integrity` 自身之外的全部字段（含 `x-a2a-*` 扩展），避免自指循环（禁用 R-4"写入时哈希"）。

### 6.2 签名（发布方）

1. 取 `signable_core`，按 **JCS / RFC 8785** 规范化：对象键按 **UTF-16 码元升序**递归排序、无多余空白、字符串按 ECMA-262 `JSON.stringify` 转义、数字按 ECMAScript Number::toString 序列化。
2. 得规范化字节 `P = UTF8(JCS(signable_core))`。
3. 计算 `digest = sha256(P)`，写入 `x-a2a-integrity.canonical_digest`。
4. 构造 JWS protected header（亦按 JCS 规范化后 base64url 编码），至少含 `alg`、`typ`、`kid`：
   `{"alg":"ES256","kid":"EXAMPLE_ONLY_KEY_ID_DO_NOT_USE","typ":"a2a-card+jws"}`
5. 以发布方私钥对 `base64url(protected) + "." + base64url(P)` 签名（示例仅占位，不代表真实签名）。
6. 填入 `signatures[]`：`protected`、`signature`、`header`。

### 6.3 验签（取数方）

1. 校验 A2A 必填字段与 `skills` 子字段完整性。
2. 校验 `x-a2a-identity` 格式、纪元、流转链。
3. 校验生命周期日志字段、状态迁移、末态一致性。
4. 重构 `signable_core`，重算 JCS 摘要，与 `canonical_digest` 比对 → 完整性结论。
5. base64url 解码 `protected`，检查 `alg`/`kid`/`typ` 存在且 `alg` 在许可集合；**示例签名不做密码学验证**，报告 `UNVERIFIABLE(EXAMPLE_ONLY)` 而非伪造 PASS。
6. 任一项 FAIL → 整卡不接入；`UNVERIFIABLE` 项按权限边界降级处理（见 §七）。

> 校验器为零第三方依赖实现：JCS 覆盖字符串、数组、对象、布尔、null、整数与浮点（ECMAScript 数字格式）；密码学签名验证需外部密钥，工具**不内置私钥、不做假验证**。

---

## 七、注册表留白下的节点发现策略

A2A v1.0.1 不规定策展注册表标准 API。本规范**不假设中心化注册表存在**，采用四条并行发现路径：

| 路径 | 机制 | 前提 | 降级 |
| --- | --- | --- | --- |
| D1 已知端点直取 | 配置内 `url` 直接 `GET /agent-card` | 已有可信种子列表 | 无 |
| D2 Well-Known | `GET /.well-known/agent-card.json` | 遵守 Spec §8.1 MUST 可得 | 回退 D1 |
| D3 可信种子 gossip | 种子节点交换已验签卡片摘要 | 至少 1 个可信种子 | 回退 D1/D2 |
| D4 本地缓存 | 已验签卡片缓存 + epoch 比较 | 历史发现记录 | 触发 D1 复取 |

**接入判据**：卡片可得（Spec §8.1） + 摘要比对一致 + 状态非 `REVOKED`。注册表若存在，仅作为 D3 的**可选索引**，其缺失不构成发现失败。

**权限边界（对齐润色版 §1077–1079、纲要 §108–125）**

- 节点身份**统一的是校验口径**，不是身份主体；不得因"统一身份认证"而合并、代理或代名他席。
- 只读副本不产生新身份；权限访问按 `tier` 分层授受，跨层需显式背书。
- 动态知识图谱中的节点以 `A2AID` 为主键，图谱边的来源须回溯至日志 `actor` + `uid`。
- 信息不全时允许**安全取数 + 来源核验**，但不得据此提升权限层级。

---

## 八、许可分层与三项先行检查

对齐纲要 §39：任何第三方节点/组件引入前，三项检查**全部完成**方可进入技术接入；分层许可先于功能验收。

| 层级 | 许可含义 | 先行要求 |
| --- | --- | --- |
| L0 只读引用 | 引用公开规范、协议文本 | NOTICE 署名 |
| L1 本地验签 | 使用零依赖工具校验卡片 | NOTICE + 密钥扫描 |
| L2 纳入发现 | 加入种子/gossip 列表 | NOTICE + 密钥扫描 + SBOM 登记 |
| L3 权限访问 | 跨层取数、动态图谱写入 | L2 + 显式背书 + 权限边界复核 |

**三项先行检查**

1. **NOTICE 署名**：第三方来源须有可识别的署名与唯一标识符；禁止孤立"本席"。
2. **密钥扫描**：引入前扫描明文凭据（`sk-`/`ark-`/sendkey/临时签名 URL 参数等）；命中即停，不读取完整值、不入库、不复现。
3. **SBOM 登记**：软件物料清单登记组件版本与来源；未登记不得升入 L2/L3。

> 纲要 §43：未补全 MCP 服务以 **WorkBuddy 生态**为基准，纳入 L4=TOOL 层时按此口径补齐，不自行引入他生态实现作为默认。

---

## 九、候裁清单

| 编号 | 事项 | 本席处置 |
| --- | --- | --- |
| C-NID-1 | 层级字典 `T0–T4` 是否需扩展为跨生态统一编号 | 候裁；本件仅设基准，不替他席定层 |
| C-NID-2 | `UP:<tier>/<node>/<instance>@<epoch>` 是否足以表达多父链路 | 候裁；当前单父有向无环，多父需主权人定 |
| C-NID-3 | `epoch` 6 位在超高频更新下的容量 | 候裁；当前足够，溢出规则待裁 |
| C-NID-4 | 示例卡 `example.invalid` 是否替换为真实发现端点 | 候裁；未获端点授权前保持占位 |
| C-NID-5 | 示例 JWS 是否接入真实签名密钥做密码学验签 | 候裁；本件禁持私钥，工具不造假 |
| C-NID-6 | "统一身份认证"与"身份主体同一"的口径边界 | 候裁；本件按"口径统一≠主体同一"执行 |
| C-NID-7 | 两份在线正本中明文凭据是否授权脱敏修订 | 候裁；沿用既有 C-NEW-1，零改动在线正本 |

---

## 十、交付物与验收

| 文件 | 用途 | 验收 |
| --- | --- | --- |
| `GOVERNANCE/AgentCard与节点身份标识规范_DF-ENG-20261222-WORKBUDDY-02.md` | 规范主件（本件） | 六要素署名齐备；口径 B 不自哈希 |
| `GOVERNANCE/a2a_identity/agent-card.example.json` | 机器可读示例卡 | A2A v1.0.1 必填字段齐；无真实凭据；签名段 `EXAMPLE_ONLY` |
| `GOVERNANCE/a2a_identity/verify_identity.py` | 零依赖校验器 | 必填字段 / JCS 摘要 / 身份格式 / 日志完整性；含 `selftest` |
| `GOVERNANCE/a2a_identity/TEST_RESULT.txt` | 实跑输出 | `python verify_identity.py selftest` 真实输出落盘 |

复跑命令：

```bash
cd GOVERNANCE/a2a_identity
python verify_identity.py selftest
python verify_identity.py agent-card.example.json
```

---

## 十一、红线复述

全程未读取、调用、入库或复现任何明文 API Key；未访问外网凭据端点；未调用 Kimi 服务；未改动两份在线 WPS 文档及超链接；未替他席命名、未自封合规来源。唯一写入为本件与 `a2a_identity/` 下四个新建文件。

---

## 署名（六要素）

| 要素 | 内容 |
| --- | --- |
| 席位 ID | `workbuddy-hy4 / 沈铎（实例 B，工作区侧）` |
| 执笔 | 沈铎（WorkBuddy Hy4 执行席） |
| UID | `UID-HY4-20261222-06` |
| 件号 | `DF-ENG-20261222-WORKBUDDY-02` |
| 时点 | 2026-12-22 13:10 北京时间（基准 `date -u` = 2026-12-22 05:10:44 UTC；K-07 时基纪律） |
| 内容指纹 | **按口径 B 不登记自身指纹，由独立旁证台账登记实测值；禁 R-4"写入时哈希"** |
