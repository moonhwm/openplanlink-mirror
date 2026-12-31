# A2A v1.0.1 与 agent-card v0.3.0 兼容映射表（P3-2）

> 件号：`DF-ENG-20261231-WORKBUDDY-01`　唯一标识符：`UID-HY4-20261231-02`
> 工单：P3-2（对应《A2A网络自主分工与GitHub库维护规划_DF-OPS-20261226-WORKBUDDY-01》§六 P3-2、§七 C-META-10）。
> 性质：纯本地只读研究 + 新建映射/工具交付。**不修改 mirror 任何文件、不改写线上 Agent Card、不宣布 v0.3.0 作废、不部署、不联网探测节点、不访问或改动任何 WPS 在线文档与超链接。**
> 指纹口径：**口径 B**（正文不登记本文件自身 sha256，由主控台旁证台账在定稿后登记实测值；严禁 R-4「写入时哈希」自指循环）。

---

## 一、结论先行

1. **mirror 现役卡实测为 v0.3.0 形态，且根目录与 Well-Known 路径两份文件字节完全相同**：`origin/main`（commit `8503e60a6b78ea2b5fbc57754f37c89baabc55f6`）下 `agent-card.json` 与 `.well-known/agent-card.json` 均为 1210 字节、LF 行尾、blob sha256 `58144431ff68104bd124347281ae9bfaf8659f1628f8c240e741dab707d1100e`，`protocolVersion="0.3.0"`，`preferredTransport="JSONRPC"`，含 16 个顶层键，**无 `securitySchemes`、无 `security`、无 `signatures`、无 `x-*` 身份扩展**。
2. **「v1.0.1」存在两套实际口径，必须先区分再谈对齐**：
   - **official（上游权威口径）**：A2A `specification/a2a.proto` tag `v1.0.1`（规范 §1.4 规定 proto 为单一权威规范定义）。`AgentCard` 已删除顶层 `url`、`protocolVersion`、`preferredTransport`、`additionalInterfaces`、`supportsAuthenticatedExtendedCard`，改用必填非空数组 `supportedInterfaces[]`（每项必填 `url`、`protocolBinding`、`protocolVersion`）；`stateTransitionHistory` 能力字段已删除；`security` 改名并重构为 `securityRequirements`；`SecurityScheme` 改为五选一 oneof 包装。
   - **w5（本席 W5 本地规范口径）**：`GOVERNANCE/AgentCard与节点身份标识规范_DF-ENG-20261222-WORKBUDDY-02.md` §五及 `a2a_identity/verify_identity.py` 将顶层 `url`、`securitySchemes`、`security`、`stateTransitionHistory` 作为必填/保留字段，并叠加 JCS/JWS 与 `x-a2a-*` 扩展。按上游 `a2a.proto` 严格校验，**W5 示例卡 `agent-card.example.json` 本身也不符合 official 形态**（缺 `supportedInterfaces`、含顶层 `url` 与 `security`、使用 v0.3 扁平 `securitySchemes` 与 `stateTransitionHistory`）。
   - 本工具默认 `--profile official` 面向官方对齐，同时提供 `--profile w5` 量化 W5 本地口径差异，**不隐瞒两口径分歧，也不替任何一方宣布作废**。
3. **机械转换 ≠ 线上已支持 v1.0.1**：mirror 源卡转 official 候选卡后，**结构必填校验全部通过**（`schema_valid=true`，接口三项必填齐备），但整体就绪结论为 **`UNVERIFIABLE`**。原因是候选接口的 `protocolVersion="1.0"` 属于策略性目标声明，而源卡仅声明 `0.3.0`；端点是否真实实现 v1.0 JSON-RPC 方法集、`A2A-Version` 协商与错误模型，必须经在线探测确认，不能靠改卡伪造。
4. **镜像正例运行期字段四态分布**：`VERIFIED=19`、`NOT_FOUND=10`、`UNVERIFIABLE=1`、`REFUTED=1`（共 31 条规则）。其中唯一 `REFUTED` 是 `capabilities.stateTransitionHistory` —— 该键在 v1.0.1 `AgentCapabilities` 中已删除，**「在 v1.0.1 原生卡中原样保留」被规范证伪**；因其源值为 `false`（与缺省功能语义等价），实际功能损失为零，候选卡已剔除并记入丢弃清单。
5. **自签名与身份不可伪造**：v0.3 源卡未签名（`signatures` 字段状态 `NOT_FOUND`，整卡密码学来源认证维度为 `UNVERIFIABLE`）。任何改变 JCS 字节的结构转换都会使原签名失效，工具**绝不把旧 `signatures` 随迁到转换后候选卡**；须由持钥方对最终定稿候选卡重新签名。mirror 卡内无机器可解析的 `A2AID` 身份串，工具不代席铸造或虚构身份标识。

---

## 二、两份来源的事实摘要（只读实测）

### 2.1 mirror 现役 `agent-card.json`（逐字段原样记录）

- 读取方式：`git -C <mirror> show origin/main:agent-card.json`（未 checkout、未改工作树）。
- 分支基线：`origin/main = 8503e60a6b78ea2b5fbc57754f37c89baabc55f6`。
- 字节数 `1210`，无 CRLF（纯 LF），末尾含换行，UTF-8；sha256（LF 原字节）为 `58144431ff68104bd124347281ae9bfaf8659f1628f8c240e741dab707d1100e`。
- `origin/main:.well-known/agent-card.json` 与上述文件解析结果完全一致、原始字节逐字节相等。
- 卡内出现的两个超链接（均无 query 参数，正文原样保留、零改动）：
  - 接口端点：`https://ea6670aa760b7ab6-59-51-23-44.serveousercontent.com/functions/v1/app`
  - 提供方 URL：`https://ea6670aa760b7ab6-59-51-23-44.serveousercontent.com`

| 序号 | 顶层路径 | JSON 类型 | 实测值（逐字，不重排参数） |
| --- | --- | --- | --- |
| 1 | `protocolVersion` | string | `"0.3.0"` |
| 2 | `name` | string | `"OpenPlanLink · 幻16 Bridge Node"` |
| 3 | `description` | string | `"A2A bridge node representing the 幻16 physical bridge (seat workbuddy-hy4) of the OpenPlanLink Agent-to-Agent network. Serves a deterministic, credential-free JSON-RPC endpoint for peer discovery and message/send."` |
| 4 | `url` | string | `"https://ea6670aa760b7ab6-59-51-23-44.serveousercontent.com/functions/v1/app"` |
| 5 | `preferredTransport` | string | `"JSONRPC"` |
| 6 | `version` | string | `"1.0.0"` |
| 7 | `provider` | object | `organization`: `"workbuddy-hy4 / 砚 (hy4)"`；`url`: `"https://ea6670aa760b7ab6-59-51-23-44.serveousercontent.com"` |
| 8 | `capabilities` | object | `streaming`: `false`；`pushNotifications`: `false`；`stateTransitionHistory`: `false`（无 `extensions`） |
| 9 | `defaultInputModes` | array<string> | `["text/plain"]` |
| 10 | `defaultOutputModes` | array<string> | `["text/plain"]` |
| 11 | `skills` | array<object> | 仅 1 项，详见下方技能子字段 |

`skills[0]` 全部子字段实测值：

| 子路径 | 类型 | 实测值 |
| --- | --- | --- |
| `skills[0].id` | string | `"bridge-echo"` |
| `skills[0].name` | string | `"Bridge Echo"` |
| `skills[0].description` | string | `"Acknowledges an inbound message and returns live 幻16 bridge metadata (seat key, fingerprint, bus snapshot)."` |
| `skills[0].tags` | array<string> | `["bridge", "a2a", "status"]` |
| `skills[0].examples` | array<string> | `["Ping the bridge", "Report node status", "Hello 幻16"]` |
| `skills[0].inputModes` | array<string> | `["text/plain"]` |
| `skills[0].outputModes` | array<string> | `["text/plain"]` |

**未在源卡中出现的字段**（实测不存在，非脚本猜测）：`securitySchemes`、`security`、`securityRequirements`、`signatures`、`supportsAuthenticatedExtendedCard`、`additionalInterfaces`、`documentationUrl`、`iconUrl`、`capabilities.extensions`、一切 `x-*` 顶层扩展键（含 `x-a2a-identity`、`x-a2a-integrity`、`x-a2a-lifecycle-*`）。

**来源事实注意点**：

- `version="1.0.0"` 是卡片/Agent 自身版本，与 `protocolVersion="0.3.0"` 不是同一概念，不能因 `version` 已是 1.0.0 就误判协议已升级到 1.0。
- `description` 自述 `credential-free JSON-RPC endpoint`，但这只是文本描述；离线状态下无法核验该端点是否完全无鉴权、是否支持 v1.0 请求/响应结构（v1.0 的流事件判别、Part 判别、游标分页、错误模型均与 v0.3 有破坏性差异）。

### 2.2 本席 W5 规范与校验器依据

- 主文档：`GOVERNANCE/AgentCard与节点身份标识规范_DF-ENG-20261222-WORKBUDDY-02.md`（件号 `DF-ENG-20261222-WORKBUDDY-02`，适用基线声明为 A2A v1.0.1）。
- 代码与示例：`GOVERNANCE/a2a_identity/verify_identity.py`、`agent-card.example.json`、`TEST_RESULT.txt`。
- W5 §五与 `verify_identity.py`（第 55–60 行）共同定义的 10 个必填顶层字段：`name`、`description`、`url`、`version`、`capabilities`、`securitySchemes`、`security`、`defaultInputModes`、`defaultOutputModes`、`skills`；技能必填子字段为 `id`、`name`、`description`、`tags`。
- W5 身份与签名约定：
  - 节点身份串格式 `A2AID|1|T2-SEAT|workbuddy-hy4|B|000006|NO_UPSTREAM`（放在 `x-a2a-identity`），生命周期四态 `GENERATED/DISTRIBUTED/UPDATED/REVOKED` 存于 `x-a2a-lifecycle-state` 与 `x-a2a-lifecycle-log`。
  - `signable_core = card − { signatures, x-a2a-integrity }`（W5 规范 §6.1）；JCS 采用 RFC 8785，JWS protected header 示例含 `alg="ES256"`、`typ="a2a-card+jws"`、`kid`；签名输入记为 `base64url(protected) + "." + base64url(P)`。
  - 示例签名是显式占位符（含 `EXAMPLE_ONLY`），W5 校验器如实判 `UNVERIFIABLE(EXAMPLE_ONLY)` 而非伪造 PASS。
- W5 示例卡字段形态（实测 `agent-card.example.json`）：顶层含 `url`、`documentationUrl`（示例值为 `https://example.invalid/a2a/workbuddy-hy4-b` 等保留域）、`supportsAuthenticatedExtendedCard=false`，`capabilities` 含 `stateTransitionHistory=true` 与 `extensions[]`，`securitySchemes` 为 v0.3 扁平写法 `{"type":"http","scheme":"bearer","bearerFormat":"JWS-ES256-JCS"}`，`security` 为 `[{"a2aJws":[]}]`，另有 6 个 `x-a2a-*` 键与占位 `signatures`；**没有顶层 `protocolVersion`，也没有 `supportedInterfaces`**。

### 2.3 上游 A2A v1.0.1 权威规范事实（official 口径）

- 规范锚点：A2A `v1.0.1` tag 的 `specification/a2a.proto`（公开仓库地址原样引用：`https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto`；字段号对照补充参考：`https://agent2agent.info/docs/reference/agentcard-field-numbers`）。
- `AgentCard` 消息字段（字段号 / 名称 / REQUIRED 标注）：

| 字段号 | proto 字段（JSON camelCase） | REQUIRED | 说明 |
| --- | --- | --- | --- |
| 1 | `name` | 是 | string |
| 2 | `description` | 是 | string |
| 3 | `supported_interfaces`（`supportedInterfaces`） | 是 | `repeated AgentInterface`，首项为首选 |
| 4 | `provider` | 否 | `AgentProvider`（`url`、`organization` 两子字段均 REQUIRED） |
| 5 | `version` | 是 | Agent 自身版本 |
| 6 | `documentation_url`（`documentationUrl`） | 否 | `optional string` |
| 7 | `capabilities` | 是 | `AgentCapabilities` |
| 8 | `security_schemes`（`securitySchemes`） | 否 | `map<string, SecurityScheme>` |
| 9 | `security_requirements`（`securityRequirements`） | 否 | `repeated SecurityRequirement`（v0.3 `security` 改名） |
| 10 | `default_input_modes`（`defaultInputModes`） | 是 | `repeated string`，标 REQUIRED 数组须非空 |
| 11 | `default_output_modes`（`defaultOutputModes`） | 是 | `repeated string`，标 REQUIRED 数组须非空 |
| 12 | `skills` | 是 | `repeated AgentSkill`，标 REQUIRED 数组须非空 |
| 13 | `signatures` | 否 | `repeated AgentCardSignature`（v0.3 字段号 17） |
| 14 | `icon_url`（`iconUrl`） | 否 | `optional string`（注意字段号 14 在 v0.3 是 `preferred_transport`） |

- `AgentInterface`：`url`（1，REQUIRED，生产须绝对 HTTPS）、`protocol_binding`/`protocolBinding`（2，REQUIRED，开放字符串，核心值为 `JSONRPC`、`GRPC`、`HTTP+JSON`；自定义 binding 应为 URI）、`tenant`（3，可选，客户端须回填到请求）、`protocol_version`/`protocolVersion`（4，REQUIRED，接口暴露的协议版本，注释示例 `"0.3"`、`"1.0"`，通常写 major.minor）。
- `AgentCapabilities`：仅 4 个字段 —— `streaming`（1，optional bool）、`push_notifications`（2，optional bool）、`extensions`（3，repeated `AgentExtension`：`uri`/`description`/`required`/`params`）、`extended_agent_card`/`extendedAgentCard`（4，optional bool）。**`stateTransitionHistory` 已不在消息内**。
- `SecurityScheme`：OpenAPI 3.2 风格判别联合（oneof），JSON 层须恰好出现五个键之一：`apiKeySecurityScheme`、`httpAuthSecurityScheme`、`oauth2SecurityScheme`、`openIdConnectSecurityScheme`、`mtlsSecurityScheme`；必填子字段分别为（location+name）、scheme、flows、openIdConnectUrl、无。v0.3 的扁平 `{"type":"http","scheme":...}` 不被接受。
- `SecurityRequirement`：`message SecurityRequirement { map<string, StringList> schemes = 1; }`，`StringList` 为 `{list: [...]}`。故 v0.3 的 `{"name":["scope"]}` 须转为 `{"schemes":{"name":{"list":["scope"]}}}`；requirement 引用的名称必须在 `securitySchemes` 中定义。
- `AgentSkill`：`id`(1)、`name`(2)、`description`(3)、`tags`(4) REQUIRED；`examples`(5)、`input_modes`(6)、`output_modes`(7) 可选；`security`(8) 改名为 `security_requirements`/`securityRequirements`（8）。
- `AgentCardSignature`：`protected`(1)、`signature`(2) REQUIRED（base64url 字符串），`header`(3) 可选（未保护头）。
- **gRPC 线格式警示（JSON 不受影响但跨端实现须防呆）**：proto 未 reserve 旧字段号，字段号 3（string→repeated message）、13（bool→repeated message）、14（preferred_transport→icon_url）被复用改义。任何把 v0.3 与 v1.0.1 混用的二进制 gRPC 客户端/服务端可能把 URL 或布尔值解析进错误类型。本映射仅针对 **JSON Agent Card**，不涉及也不背书 v0.3/v1.0 混合 gRPC 二进制直连。
- `signatures` 与版本协商：客户端通过 `A2A-Version` 服务参数（HTTP 头 / gRPC metadata 等）声明协议版本；Agent Card 的 `supportedInterfaces[].protocolVersion` 声明各接口支持的版本，使同一 Agent 可并列暴露多个协议版本的接口（这是双版本共存的官方机制）。

---

## 三、双口径差异总览与迁移路径含义

| 维度 | mirror v0.3.0 现役 | 上游 official v1.0.1 | W5 本地 profile | 对本工单的含义 |
| --- | --- | --- | --- | --- |
| 协议版本声明 | 顶层 `protocolVersion="0.3.0"` | 接口级 `supportedInterfaces[].protocolVersion`（如 `"1.0"`） | 不用顶层 `protocolVersion` | 改卡声明 `"1.0"` 前须确认端点实现；过渡期官方支持多接口并列声明 `"0.3"` 与 `"1.0"` |
| 端点与传输 | 顶层 `url` + `preferredTransport` | `supportedInterfaces[]`（`url`+`protocolBinding`+`protocolVersion`） | 顶层 `url` | URL 字符串本身可无损搬迁；接口数组顺序是契约 |
| 扩展卡开关 | 顶层 `supportsAuthenticatedExtendedCard`（源未写） | `capabilities.extendedAgentCard` | 顶层 `supportsAuthenticatedExtendedCard` | 源未声明不强行补造 |
| 状态历史能力 | `capabilities.stateTransitionHistory=false` | 字段已删除 | 保留 | official 候选剔除（值 false 语义损失为零） |
| 安全方案 | 未声明 `securitySchemes` | 可选，但须五选一 oneof 包装 | W5 必填，扁平 `type` 形态 | W5 profile 下源卡转换后仍缺必填项；工具不虚构鉴权方案 |
| 安全要求 | 未声明 `security` | `securityRequirements`（`{schemes:{n:{list:[]}}}`） | `security` 数组（W5 必填） | official 可选不报错；W5 profile 报缺必填 |
| 技能安全 | `skills[].security`（源无） | `skills[].securityRequirements` | `skills[].security` | 工具在 skills 转换中同步处理 |
| 签名与摘要 | 无 `signatures`、无 `x-a2a-integrity` | 排除 `signatures` 后 JCS + JWS（`typ` SHOULD 为 `JOSE`） | 额外排除 `x-a2a-integrity`，`typ` 示例为 `a2a-card+jws` | 转换后必须重签；两口径签名输入字节不同，不可混验 |
| 节点身份 | 仅文本提及 `workbuddy-hy4`、名称含 `幻16` | 原生 proto 无 `x-a2a-identity` 字段（可用扩展或自定义 JSON 键） | 依赖 `x-a2a-identity` 等 `x-a2a-*` | mirror 未声明实例标签/纪元/A2AID，身份链路核验降级 |

**双版本并存建议（供主权人/筹备组参考，非本席擅自执行）**：A2A v1.0 官方支持在 `supportedInterfaces[]` 中并列声明多个接口（例如同一 URL 一项 `protocolVersion: "0.3"`、一项 `protocolVersion: "1.0"`，前提是服务端确实同时实现两种版本并能按 `A2A-Version` 分流）。**前提是服务端实现真实存在**，不能只在卡片里添加 `"1.0"` 接口。若服务端尚未支持 v1.0，正确选择是保留现役 v0.3.0 卡或部署独立 v1.0 接口后再改卡（关联 C-META-10）。

---

## 四、完整逐字段映射表（31 条规则全量）

说明：

- 静态 `mapping_v0.3.0_to_v1.0.1.json` 中每条规则的 `status` 字段记录**规则在 mirror 实测卡上的基线四态**；`verify_card_mapping.py` 运行时会根据**任意输入卡实际值**重新计算每条规则的运行期四态并输出到 `field_results[]`。
- 下表「mirror 运行四态」与 `python verify_card_mapping.py <mirror卡>` 输出的 `status_counts` 完全一致：19 / 10 / 1 / 1。
- 「必填级别」列格式：`official必填 / W5必填`（`—` 表示可选）。带 `*` 表示虽非源字段名直接同名必填，但派生目标子字段必填（如 `url` 派生 `supportedInterfaces[0].url`）。

| 规则 ID | 源路径 → official 目标路径（W5 差异） | 转换规则摘要 | 基数 / 类型 | 必填级别（official / W5） | mirror 运行四态 | 规范条款依据 |
| --- | --- | --- | --- | --- | --- | --- |
| M-01 | `protocolVersion` → `supportedInterfaces[].protocolVersion`（W5：丢弃） | 接口版本取策略参数 `--interface-protocol-version`（默认 `"1.0"`）；源与目标 major.minor 相同判 VERIFIED，不同判 UNVERIFIABLE；二次转换无顶层源字段时保留既有接口版本 | `0..1 → 每接口1` / string | 是（接口内） / — | `UNVERIFIABLE` | a2a.proto AgentInterface `protocol_version=4` REQUIRED；顶层 `protocol_version` 移除 |
| M-02 | `url` → `supportedInterfaces[].url`（W5：→ `url` 顶层 copy） | 写入首接口 url；既有 `supportedInterfaces` 保留并补齐；URL 逐字保留不改 query | `1 → 1` / string(uri) | 是* / 是 | `VERIFIED` | AgentInterface `url=1` REQUIRED（生产 HTTPS） |
| M-03 | `preferredTransport` → `supportedInterfaces[].protocolBinding`（W5：丢弃） | 核心值 JSONRPC/GRPC/HTTP+JSON 直映射；非核心须符合 URI 形式，否则 REFUTED；源缺失且无既有绑定回退 JSONRPC 记 UNVERIFIABLE | `0..1 → 每接口1` / string | 是*（有 url 时） / — | `VERIFIED` | AgentInterface `protocol_binding=2` REQUIRED（核心值枚举） |
| M-04 | `additionalInterfaces` → `supportedInterfaces[]`（W5：丢弃） | 若存在则按顺序追加（`item.transport` → `protocolBinding`），按 (url, protocolBinding) 去重；源无记 NOT_FOUND | `0..n → 并入` / array | — / — | `NOT_FOUND` | v1.0 迁移附录：`additionalInterfaces` 合并入 `supportedInterfaces` |
| M-05 | `name` → `name` | 非空字符串深拷贝 | `1 → 1` / string | 是 / 是 | `VERIFIED` | AgentCard `name=1` REQUIRED |
| M-06 | `description` → `description` | 非空字符串深拷贝（文本自述鉴权性质不当作已验证事实） | `1 → 1` / string | 是 / 是 | `VERIFIED` | AgentCard `description=2` REQUIRED |
| M-07 | `version` → `version` | 非空字符串深拷贝（Agent 版本，非协议版本） | `1 → 1` / string | 是 / 是 | `VERIFIED` | AgentCard `version=5` REQUIRED |
| M-08 | `provider` → `provider` | 对象深拷贝并校验 `url`、`organization` 两个必填子字段，缺失或类型错判 REFUTED | `0..1 → 0..1` / object | —（若出现子字段必填） / — | `VERIFIED` | AgentProvider `url=1`、`organization=2` REQUIRED |
| M-09 | `documentationUrl` → `documentationUrl`（W5：同） | 存在则原样拷贝，缺失不补造 | `0..1 → 0..1` / string(uri) | — / — | `NOT_FOUND` | AgentCard `documentation_url=6` optional |
| M-10 | `iconUrl` → `iconUrl`（W5：不输出） | 存在则原样拷贝至 official 字段 14；W5 示例口径不列此键 | `0..1 → 0..1` / string(uri) | — / — | `NOT_FOUND` | AgentCard `icon_url=14` optional（字段号复用注意） |
| M-11 | `supportsAuthenticatedExtendedCard` → `capabilities.extendedAgentCard`（W5：顶层同名 copy） | 布尔值迁移；源未声明不强行补写 | `0..1 → 0..1` / boolean | — / — | `NOT_FOUND` | AgentCapabilities `extended_agent_card=4` |
| M-12 | `capabilities` → `capabilities` | 建立容器并复制 profile 允许键；不允许键交子规则登记丢弃 | `1 → 1` / object | 是 / 是 | `VERIFIED` | AgentCard `capabilities=7` REQUIRED；AgentCapabilities 字段 1–4 |
| M-13 | `capabilities.streaming` → `capabilities.streaming` | 布尔值原样保留（含显式 false 的 presence，影响 JCS 字节） | `0..1 → 0..1` / boolean | — / — | `VERIFIED` | AgentCapabilities `streaming=1` optional bool |
| M-14 | `capabilities.pushNotifications` → `capabilities.pushNotifications` | 布尔值原样保留 | `0..1 → 0..1` / boolean | — / — | `VERIFIED` | AgentCapabilities `push_notifications=2` optional bool |
| M-15 | `capabilities.stateTransitionHistory` → **无原生目标**（W5：保留于 `capabilities.stateTransitionHistory`） | official 候选剔除并记入 `dropped_fields`；源值 false 注明与缺省功能等价，true 则注明能力声明丢失 | `0..1 → 0`（official） / boolean | — / — | `REFUTED` | v1.0.1 AgentCapabilities 无 `state_transition_history`（字段已删除） |
| M-16 | `capabilities.extensions` → `capabilities.extensions` | 对象数组深拷贝；这是 proto 原生扩展声明机制 | `0..n → 0..n` / array | — / — | `NOT_FOUND` | AgentCapabilities `extensions=3` repeated AgentExtension |
| M-17 | `defaultInputModes` → `defaultInputModes` | 字符串数组拷贝；official 非空校验（空数组或非字符串判 REFUTED） | `1..n → 1..n` / array<string> | 是 / 是 | `VERIFIED` | AgentCard `default_input_modes=10` REQUIRED |
| M-18 | `defaultOutputModes` → `defaultOutputModes` | 字符串数组拷贝；official 非空校验 | `1..n → 1..n` / array<string> | 是 / 是 | `VERIFIED` | AgentCard `default_output_modes=11` REQUIRED |
| M-19 | `skills` → `skills` | 深拷贝技能数组；official 同步将技能内 `security` 转 `securityRequirements`；校验每项四必填子字段 | `1..n → 1..n` / array | 是 / 是 | `VERIFIED` | AgentCard `skills=12` REQUIRED；AgentSkill REQUIRED 子字段 |
| M-20 | `skills[].id` → `skills[].id` | 逐技能子字段核验（全有且合法 VERIFIED；全无 NOT_FOUND；部分缺失或类型错 REFUTED） | 每技能 `1` / string | 是 / 是 | `VERIFIED` | AgentSkill `id=1` REQUIRED |
| M-21 | `skills[].name` → `skills[].name` | 同 M-20 子字段核验 | 每技能 `1` / string | 是 / 是 | `VERIFIED` | AgentSkill `name=2` REQUIRED |
| M-22 | `skills[].description` → `skills[].description` | 同 M-20 子字段核验 | 每技能 `1` / string | 是 / 是 | `VERIFIED` | AgentSkill `description=3` REQUIRED |
| M-23 | `skills[].tags` → `skills[].tags` | 子字段核验 + 字符串数组类型检查 | 每技能 `1` / array<string> | 是 / 是 | `VERIFIED` | AgentSkill `tags=4` REQUIRED |
| M-24 | `skills[].examples` → `skills[].examples` | 可选数组拷贝；全有 VERIFIED、全无 NOT_FOUND、部分部分无 UNVERIFIABLE（不判失败） | 每技能 `0..n` / array<string> | — / — | `VERIFIED` | AgentSkill `examples=5` 非 REQUIRED |
| M-25 | `skills[].inputModes` → `skills[].inputModes` | 同 M-24 可选子字段处理 | 每技能 `0..n` / array<string> | — / — | `VERIFIED` | AgentSkill `input_modes=6` 非 REQUIRED |
| M-26 | `skills[].outputModes` → `skills[].outputModes` | 同 M-24 可选子字段处理 | 每技能 `0..n` / array<string> | — / — | `VERIFIED` | AgentSkill `output_modes=7` 非 REQUIRED |
| M-27 | `skills[].security` → `skills[].securityRequirements`（W5：`skills[].security`） | 复用 M-29 包装逻辑转换技能级安全要求；源各技能均无记 NOT_FOUND | 每技能 `0..n` | — / — | `NOT_FOUND` | AgentSkill `security_requirements=8`（改名） |
| M-28 | `securitySchemes` → `securitySchemes`（W5：扁平原样 copy） | v0.3 `type` → official 五选一 oneof 包装（http→httpAuthSecurityScheme 等，`in`→`location`）；已是 oneof 幂等通过；未知 type 或缺内层必填判 REFUTED 且不写入坏项 | `0..n → map` / object | — / **是**（W5） | `NOT_FOUND` | AgentCard `security_schemes=8` map；SecurityScheme oneof |
| M-29 | `security` → `securityRequirements`（W5：→ `security` copy） | `{'n':[scopes]}` → `{'schemes':{'n':{'list':[scopes]}}}`；已是 `schemes` 形态幂等通过；引用未定义 scheme 或类型非法判 REFUTED | `0..n → array` | — / **是**（W5） | `NOT_FOUND` | AgentCard `security_requirements=9`；SecurityRequirement `schemes` map |
| M-30 | `signatures` → `signatures`（默认不随迁） | 源无签名记 NOT_FOUND；源有签名时**不写入候选**并判 REFUTED（原样沿用必破坏验签），须持钥方对候选重签；源签名密码学真伪另属 UNVERIFIABLE | `0..n → 0（不随迁）` | — / — | `NOT_FOUND` | AgentCard `signatures=13`；AgentCardSignature protected/signature REQUIRED |
| M-31 | `x-*` → `x-*`（默认保留） | 保留全部 `x-` 前缀顶层键（可用 `--drop-x-extensions` 关闭）；非 `x-` 未知根键默认不写入并列 `unmapped_root_fields`（`--keep-unknown` 可强制保留） | `0..n → 0..n` | — / — | `NOT_FOUND` | RFC 8785 任意字符串键排序；proto 原生扩展建议走 `capabilities.extensions` |

四态语义约定（脚本与 JSON 完全一致）：

- `VERIFIED`：源值存在，按规则转换后满足目标类型/约束，且该字段映射无需额外未证实事实假设。
- `NOT_FOUND`：源路径在当前输入卡中不存在。对可选字段不直接构成失败；若因此导致目标必填字段缺失（如 M-02 源 `url` 缺失且无既有接口），由 `validate_candidate` 的 `missing_required_fields` 单独报 `REFUTED` 级 ERROR。
- `UNVERIFIABLE`：能产出候选值或执行回退，但目标语义等价性、端点真实协议支持或密码学真伪无法离线证实。
- `REFUTED`：源值或原样保留方式与目标规范硬约束冲突（字段已删除的原生保留、枚举越界、类型不符、scheme 引用未定义、旧签名沿用到已变更载荷等）。**字段级 REFUTED 不等于整卡作废**：例如 M-15 在源值 `false` 时剔除该字段后，候选卡仍满足 official 结构必填校验。

---

## 五、缺失字段、冲突枚举值与自定义扩展字段清单

### 5.1 缺失字段清单（mirror 源卡未声明的 10 项）

| 源缺失路径 | 对应规则 | official 影响 | W5 影响 | 处置原则 |
| --- | --- | --- | --- | --- |
| `additionalInterfaces` | M-04 | 无影响（已由 `url` 生成单接口 `supportedInterfaces`） | 无影响（W5 不用） | 不补造 |
| `documentationUrl` | M-09 | 可选缺失，仅信息丰富度略降 | 可选缺失 | 不补造虚构文档地址 |
| `iconUrl` | M-10 | 可选缺失 | 可选缺失 | 不补造 |
| `supportsAuthenticatedExtendedCard` | M-11 | 缺省语义等同 `extendedAgentCard=false` | 示例卡显式写 `false`，W5 未列必填 | 不强行补写；如补写默认 false 须注意改变 JCS 字节 |
| `capabilities.extensions` | M-16 | proto 原生扩展列表缺失，不阻塞基础卡 | W5 未列必填 | 不补造 |
| `skills[].security` | M-27 | 可选，未声明技能级独立安全要求 | 可选 | 不补造 |
| `securitySchemes` | M-28 | official 可选；但卡片因此没有任何已声明鉴权方案可供客户端发现 | **W5 必填缺失**（W5 转换候选报缺必填，`schema_valid=false`） | 工具不虚构 `a2aJws` 或空壳 scheme 充数；若确为无鉴权端点由主权人确认后以最小配置或显式声明处理 |
| `security`（→ `securityRequirements`） | M-29 | official 可选缺失，与「credential-free」文本自述方向一致但未经在线证实 | **W5 必填缺失** | 同上，交主权人确认真实鉴权模型 |
| `signatures` | M-30 | 无密码学签名背书，来源认证只能依赖 TLS/域名/发现通道旁证 | 同上 | 卡片未签名 ≠ 立即可伪造接入；凭据与密钥由持钥方线下/受控保管，本工具不生成私钥 |
| `x-*`（含 `x-a2a-identity` 等） | M-31 | 无自定义身份扩展；身份只能靠文本描述与外部台账旁证 | W5 校验器 `validate_identity`、`validate_lifecycle_log`、`validate_naming` 均要求 `x-a2a-identity` 等存在，故 mirror 卡原样/转换后都不能直接通过 W5 全套身份校验 | **不代席铸造 A2AID**：mirror 卡的席位主体归属与实例 A/B、epoch 未经本席命名授权确认（命名权归席、代名禁止） |

> 注：W5 示例卡与 mirror 卡的定位不同 —— W5 示例卡是带 `EXAMPLE_ONLY` 标注的执行席示例，mirror 卡是桥接节点现役对外卡。两者不可直接互相覆盖。即使只按 W5 的 `verify_identity.py` 的 10 项必填与身份扩展规则检查，mirror 现役卡也会因缺 `securitySchemes`、`security`、`x-a2a-identity` 等而不通过 —— 这说明 **W5 本地规范从未在 mirror 现役卡上落地**，C-META-10 不只是 `"0.3.0"` 字符串版本差，而是整套卡片契约选型问题。

### 5.2 冲突枚举值与硬约束冲突清单

1. **`protocolVersion="0.3.0"` vs 目标接口 `protocolVersion`（M-01，`UNVERIFIABLE`）**：
   - 若直接把 `"0.3.0"` 写进 `supportedInterfaces[].protocolVersion` 是语法可行的（proto 注释示例含 `"0.3"`），但它表示该接口提供 **v0.3 协议**，不是 v1.0.1 接口。
   - 若把候选接口写成 `"1.0"` 以声明支持 v1.0.1，则主 minor 版本从 `0.3` 变为 `1.0`，属于语义升级声明，离线无法证实端点支持 v1.0（例如 v1.0 要求 `message/send` 等请求结构、`A2A-Version` 头处理与新错误模型）。工具将其判 `UNVERIFIABLE` 并在报告 `notes` 中提示 C-META-10。
2. **`preferredTransport="JSONRPC"`（M-03，`VERIFIED`）**：属于官方核心 `protocolBinding` 三值之一（`JSONRPC`、`GRPC`、`HTTP+JSON`），无损映射。负例测试构造非核心且非 URI 形式的 `SOAP-CARRIER`，工具判 `REFUTED` 并使候选结构校验不通过。自定义 binding 若采用 URI 形式，规范允许但离线兼容性判 `UNVERIFIABLE`。
3. **`capabilities.stateTransitionHistory=false`（M-15，`REFUTED`）**：目标 `AgentCapabilities` 已删除该字段（proto 只有字段 1–4）。`REFUTED` 的对象是「原样保留该键到 v1.0.1 原生卡」这一做法；工具输出候选卡已剔除该键。因源值为 `false` 与缺省语义相同，**功能行为无实质信息丢失**；若源值为 `true`（如 W5 示例卡），剔除则会丢失「支持状态迁移历史查询」的声明，须由主权人决定是否改由 `AgentExtension` 声明承载。
4. **安全方案形态冲突（M-28/M-29，源卡缺失故运行态 NOT_FOUND，冲突风险已用负例测试覆盖）**：
   - v0.3 扁平 `securitySchemes` 与 W5 扁平写法在 official oneof 校验下判 `REFUTED`（测试 T10 已验证：`{"type":"http","scheme":"bearer"}` 在 official 校验报错，`security` 顶层键也报错）。
   - 未知 `type`（如测试中的虚构类型）判 `REFUTED` 且不写入候选（测试 T03）。`apiKey` 的 `in` 值若非 `query/header/cookie` 同样判 `REFUTED`。
5. **`securityRequirements` 引用未定义名称**：若转换后 `securityRequirements` 引用了 `securitySchemes` 中不存在的名称，`validate_candidate` 判 `REFUTED` ERROR（official 规则：requirement 引用的每个名称都必须在 `securitySchemes` 定义）。
6. **非法 `AgentInterface.protocolVersion` 格式**：非 `数字.数字`（或 `x.y.z`）形式判 `REFUTED`；非 HTTPS 的 `http://` 接口 URL 给出 WARN/`UNVERIFIABLE`（生产规范要求 HTTPS）。

### 5.3 自定义扩展字段处置与信息丢失分级

| 类别 | 本工具默认行为 | 可逆性 / 信息损失 | 规范与风险说明 |
| --- | --- | --- | --- |
| mirror 已知字段中可无损搬迁者（name/description/url/version/provider/capabilities 两项布尔/default modes/skills 全部子字段/preferredTransport→protocolBinding） | 逐字或结构等价迁移 | **零信息损失**（URL 字符串不改参数；文本不改字） | URL 可达性与端点行为不在离线验证范围内 |
| `capabilities.stateTransitionHistory=false` | official 候选剔除 | **原生字段声明不再可表达**；因值为 `false` 与缺省等价，实际能力语义损失为 0 | 若需审计留痕，可写入外部台账而非篡改候选签名核心；强行塞回 `capabilities` 会被 official 判 REFUTED |
| 源 `signatures`（若存在） | 不随迁候选，列入丢弃提示 | **旧签名对候选失效**（必须重签，属必然代价而非缺陷） | 保留旧签名冒充有效是 REFUTED 行为，工具主动阻止 |
| 非 `x-` 未知自定义根键（mirror 实测没有） | 默认不写入候选并列入 `unmapped_root_fields`；`--keep-unknown` 可保留 | 默认丢弃但**在报告中显式列出键名可追溯**；非静默吞没 | 严格 proto JSON 解析器通常拒绝未知字段（或报拼写错误），保留前须确认消费方容忍 |
| `x-*` 前缀键（mirror 实测没有） | 默认保留（`--drop-x-extensions` 可关） | 开启保留时零损失；关闭时按参数显式丢弃并在 `field_results` 标 REFUTED/说明 | official 签名核心**包含 `x-*`**（只排除 `signatures`）；严格上游 proto 校验器可能把 `x-*` 视为未知字段报错 —— 这是「生态自定义扩展惯例」与「纯 proto 严格校验」的固有张力 |
| `capabilities.extensions[]`（AgentExtension） | 原样保留 | 零损失（注意 `params` 内浮点数须符合 JCS 数字序列化） | **上游官方推荐的协议扩展声明方式**；`required: true` 要求客户端必须理解该扩展，否则返回 ExtensionSupportRequiredError；与鉴权 `securityRequirements` 不是同一机制 |

### 5.4 需主权人 / 筹备组裁定的事项（关联 C-META-10）

本席不自封裁决权，以下事项全部保留候裁：

1. **C-META-10（主候裁项）**：mirror 现役 `agent-card.json` 与 `.well-known/agent-card.json` 是否升级到 A2A v1.0.1、由谁提出 PR、是否双版本并存，以及采用何种升级前验证门禁。本工单只交付映射与校验工具，**未提交 PR、未改动正本**。
2. **协议版本声明策略（关联 C-META-10 子问题）**：端点 `https://ea6670aa760b7ab6-59-51-23-44.serveousercontent.com/functions/v1/app` 是否已实现 v1.0.1 方法集与 `A2A-Version` 协商？在未在线验证前，任何 `supportedInterfaces[].protocolVersion="1.0"` 的卡都只能算 `UNVERIFIABLE` 候选。若暂只支持 v0.3，可在 v1.0 结构壳中如实声明接口 `protocolVersion: "0.3"`（proto 注释支持），但那只是「v1.0 信封格式 + v0.3 协议接口」，不等于 v1.0.1 协议接入。
3. **两套「v1.0.1」口径统一（建议筹备组另立候裁，编号由筹备组编定）**：W5 本地规范把 `securitySchemes`/`security` 列为必填并沿用顶层 `url`/`security` 等 v0.3 形态，与上游 v1.0.1 `a2a.proto` 不一致。是否修订 W5 规范与 `verify_identity.py` 以区分「上游 official 兼容模式」与「W5 治理扩展 profile」，须本席（W5 责任席）与筹备组共同裁定；本工单不改 W5 既有文件。
4. **鉴权模型与 `securitySchemes` 补齐**：端点文本自述 `credential-free`，但是否永久免鉴权、是否需要为 v1.0.1 声明空安全要求或显式方案，须桥接节点主权人确认。本工具拒绝为通过校验而编造 `a2aJws` scheme。
5. **机器可读节点身份绑定**：mirror 卡没有 `x-a2a-identity`/`A2AID`，其 `name` 含 `幻16`、provider `organization` 含 `workbuddy-hy4 / 砚 (hy4)`，但无法从卡内确认对应实例标签（如 A 或 B）与 `epoch`。是否由桥接节点自身命名并签发身份标识、与 W5 示例身份串是何关系，须该席自述确认，严禁本席代名铸造。
6. **双签名口径关系**：W5 的 `typ="a2a-card+jws"` 与额外排除 `x-a2a-integrity` 的签名核心，是否作为 `AgentExtension` 或独立验签 profile 与官方 JWS（`typ` SHOULD 为 `JOSE`、仅排除 `signatures`）并存，需明确优先级，避免验签方用错核心摘要误判 REFUTED。

---

## 六、JCS / JWS 与签名身份兼容性分析

### 6.1 JCS（RFC 8785）规范化要点与本次实测修正

- **键序**：对象键按 **UTF-16 码元序列**升序排列，而不是 Unicode 码点或 UTF-8 字节序。典型反例：增补平面 emoji 键 `U+1F600` 的 UTF-16 首码元为 `0xD83D`，小于非字符键 `U+FFFF` 的 `0xFFFF`，故 JCS 中 `U+1F600` 必须排在 `U+FFFF` **之前**（按码点排序会颠倒）。中文键如 `中`（U+4E2D）与 `文`（U+6587）按 UTF-16 码元序排在 ASCII 之后、增补平面之前。自检 T05 对此做了精确位置断言。
- **字符串转义**：按 ECMA-262 `JSON.stringify` 转义（`"`、`\`、`\b\f\n\r\t` 及 `<0x20` 的 `\u00xx`），非 ASCII 字符原样以 UTF-8 编码输出，不做多余转义。
- **数字序列化（本次发现并修正的参考实现缺陷）**：W5 `verify_identity.py` 的 `_float_to_es` 未剥离小数尾随零，Python `repr(1.0)` 为 `'1.0'`，会输出 `"1.0"` 而非 RFC 8785/ECMAScript `Number::toString` 要求的 `"1"`。本工具在继承该参考逻辑时**修正了尾随零剥离**（保持十进制点位置不变），使 `1.0 -> "1"`、`100.0 -> "100"`、`0.000001` 与 `1e+21` 等边界符合 RFC 8785。T05 将该修正固化为断言。**这意味着若上游节点用旧版含尾随零缺陷的 JCS 实现签过含浮点字段的卡，换用严格 JCS 实现重算摘要会出现不一致** —— 不是卡片被篡改，而是序列化器差异；须以发布方实际使用的 JCS 版本说明为准。
- **字段存在性（presence）敏感**：proto 标注 `optional bool` 的 `streaming`、`pushNotifications`、`extendedAgentCard` 省略时语义默认 `false`，但 `{"streaming":false}` 与 `{}` 的 JCS 字节不同；`stateTransitionHistory:false` 在 official 候选中被删除同样改变 JCS 字节。因此：
  1. 签名方与验签方必须使用**完全相同的最终发布 JSON**做 JCS，不能一方基于「语义等价的压缩/补默认值后对象」重算摘要。
  2. 本工具的 `signable_core(card, profile_cfg)` 严格按 `profiles.<profile>.signable_core_excluded_fields` 剔除字段，其余键（含 `x-*`）原样保留。

### 6.2 官方与 W5 签名核心口径对比

| 项目 | official（A2A v1.0.1） | W5（DF-ENG-20261222-WORKBUDDY-02） | 兼容性结论 |
| --- | --- | --- | --- |
| JCS 输入对象 | `card` 仅剔除 `signatures`（**保留 `x-a2a-integrity`**） | `card` 剔除 `signatures` 与 `x-a2a-integrity` | 当卡片含 `x-a2a-integrity` 时，两者 JCS 字节与 sha256 **必然不同**（自检 T11 断言） |
| `x-a2a-integrity.canonical_digest` | proto 无此字段（属自定义 `x-*`）；若存在会进入官方签名载荷 | 承载 `sha256(JCS(signable_core))` 并排除自身防自指 | 若把 W5 卡（含 `x-a2a-integrity`）交官方验签器验，官方会把 `x-a2a-integrity` 一并纳入摘要，需与发布方声明核对 |
| JWS 格式 | `AgentCardSignature` JSON 序列化：`protected`、`signature`（均 base64url），可选 `header`；标准 JWS Payload 为 JCS 规范化卡片 | 示例构造 `base64url(protected) + "." + base64url(P)` 形式签名（紧凑串风格的签名计算输入） | 若官方验签器采用标准 JWS 签名输入 `base64url(protected) + "." + base64url(payload)`，二者在载荷 P 为 JCS 卡片且编码一致时可对齐；但 W5 的 `P` 排除了 `x-a2a-integrity`，且 `typ` 示例为 `a2a-card+jws` 而官方建议 `typ` SHOULD 为 `JOSE` —— 跨口径验签前必须显式指定 profile，不能默认混验 |
| protected header | 建议含 `alg`、`typ`、`kid`（`typ` SHOULD `JOSE`），可含 `jku` | 至少含 `alg`、`typ`、`kid`；W5 校验器许可 `ES256/ES384/RS256/PS256/EdDSA` | 算法白名单与 `typ` 策略需统一登记 |
| 占位/无公钥签名 | 密码学验签失败即拒卡 | W5 明确判 `UNVERIFIABLE(EXAMPLE_ONLY)` 不伪造 PASS | 本工具与 W5 一致：纯标准库离线工具不内置公钥、不联网取 JWKS，**从不把任何签名判为密码学 `VERIFIED`**；`signatures` 字段存在时整卡 `signature_verification` 一律报告 `UNVERIFIABLE` |

### 6.3 签名身份与「无签名现役卡」的信任降级

- mirror 卡 `signatures` 字段级状态为 `NOT_FOUND`，但**卡片来源真实性的密码学认证维度是 `UNVERIFIABLE`**（字段四态与整卡信任维度的适用层级不同，报告中分别用 `field_results` 与 `signature_verification` 表达，避免把「未提供字段」误读为「已验证无伪造」）。
- 本工具在 `signable_core` 与候选输出中**不写入 `x-a2a-integrity` 伪摘要**，也不把源卡可能存在的 `signatures` 搬进候选（源存在旧签名时 M-30 判 `REFUTED` 并丢弃旧签名，自检 T11 验证）。
- 身份连续性：W5 要求 `A2AID` + `x-a2a-lifecycle-log` 末态一致与 `epoch` 单调递增。mirror 卡完全没有这些字段，故其身份核验只能降级为「域名校验 / TLS 通道 + 已知种子台账 + 席位文本自述」并标注 `UNVERIFIABLE`，**不能**因为 provider `organization` 含 `workbuddy-hy4` 就认定它与 W5 示例卡的 `A2AID|1|T2-SEAT|workbuddy-hy4|B|000006|NO_UPSTREAM` 是同一实例或同一生命周期纪元（统一校验口径 ≠ 身份主体同一）。

---

## 七、不可自动改写正本的边界声明（红线复述）

1. **mirror 正本零改动**：本任务全程只用 `git show origin/main:<path>` 只读读取 mirror 内容，未执行 checkout、pull、commit、push 或任何写入 mirror 工作树/`.git` 的命令；本席也不会为「对齐 v1.0.1」自动向 mirror 提交 PR。
2. **现役 v0.3.0 不作废声明**：在 C-META-10 未经主权人/筹备组裁决前，`agent-card.json`（`protocolVersion="0.3.0"`）仍是 mirror 现役对外发现卡；`.well-known/agent-card.json` 与根文件同步关系也不由本席改动。
3. **候选卡不是发布卡**：`verify_card_mapping.py` 输出的 `candidate` 仅为**离线候选结构**；默认整体就绪结论 `UNVERIFIABLE`，未完成在线协议版本探测、未补齐/确认安全声明、未获持钥方签名前，严禁直接部署替换 `/.well-known/agent-card.json`。
4. **不代名、不虚构身份与鉴权**：不替 mirror 桥接席铸造 `A2AID`、不虚构 `epoch` 或生命周期日志、不虚构 `securitySchemes`/`security` 充数、不生成或持有任何私钥与 API 凭据。
5. **不访问在线正本与网络服务**：脚本不 import `urllib`/`requests`/`socket` 发起请求，不访问任何 URL，不读取 WPS 在线文档；文档引用源内超链接一律原样保留，不修改任何跳转参数；正文中不存在任何带临时签名 query 的图片 URL。
6. **凭据零输出**：脚本读取含疑似凭据或带 `token=`/`sig=`/`X-Amz-Signature=` 等签名参数 URL 的卡片时，stdout/stderr 输出前经 `redact_obj` 递归替换为 `[REDACTED]`；凭据命中测试只在内存构造合成样本，测试输出不打印原始样本字面量。

---

## 八、工具使用、测试实跑与问题归因

### 8.1 交付文件与运行方式

交付目录：`GOVERNANCE/p3_agentcard_compat/`

| 文件 | 用途 |
| --- | --- |
| `A2A_v1.0.1与agent-card_v0.3.0兼容映射表_DF-ENG-20261231-WORKBUDDY-01.md` | 本主文档（映射依据、四态语义、边界声明与候裁清单） |
| `mapping_v0.3.0_to_v1.0.1.json` | 机读映射表：`schema_version="1.0.0"`、31 条规则（每条含四态 `status`）、双 profile 必填/允许字段与枚举配置 |
| `verify_card_mapping.py` | 纯 Python 标准库离线映射/校验器（只读、不联网、不写文件、输出脱敏） |
| `TEST_RESULT.txt` | 实跑 `python verify_card_mapping.py` 完整 stdout 及退出码记录 |

常用命令（在交付目录执行）：

```bash
# 1. 运行内置自检测试（无参数即进入 selftest）
python verify_card_mapping.py

# 2. 离线映射 mirror 卡并输出报告（含脱敏候选卡全文）
python verify_card_mapping.py <本地卡JSON路径> --print-candidate

# 3. 从 stdin 读取（如通过只读 git show 管道，不落地临时文件）
git -C <mirror目录> show origin/main:agent-card.json | python verify_card_mapping.py - --print-candidate

# 4. 按 W5 本地 profile 映射（会报告 securitySchemes/security 缺 W5 必填项）
python verify_card_mapping.py <本地卡JSON路径> --profile w5 --print-candidate

# 5. 不转换、直接校验一张卡是否符合 official v1.0.1 结构；--strict 在结构不合格时返回退出码 2
python verify_card_mapping.py <v1.0.1卡JSON路径> --no-convert --strict
```

退出码约定：

- 自检模式：全部通过返回 `0` 并输出 `TOTAL pass=<N> fail=0`；任一失败返回 `1`。
- 卡片处理模式：工具正常执行完成返回 `0`（候选是否合规看 JSON 报告中 `schema_valid` 与 `schema_conclusion`，以便负例检查能拿到完整报告）；输入 JSON 读取/解析或映射执行异常返回 `1`；显式加 `--strict` 且候选结构校验未通过时返回 `2`。

关键报告字段含义：

- `schema_valid` / `structural_mapping_complete`：候选卡是否满足所选 profile 的 proto/W5 必填字段、非空数组、字段类型、oneof/引用约束（不混入未证实的线上事实）。
- `schema_conclusion`（四态）：候选存在结构 ERROR 时为 `REFUTED`；结构合规但存在未证实策略项（如接口版本策略升级）、REFUTED 丢弃项或未签名时为 `UNVERIFIABLE`；全部满足才为 `VERIFIED`。
- `status_counts` / `field_results`：31 条规则的运行期四态计数与逐项理由（所有 detail 已经脱敏）。

### 8.2 自检覆盖项（12 项，超过工单要求的 8 项）

| 编号 | 测试名称 | 覆盖要点 |
| --- | --- | --- |
| T01 | 正例转换（mirror v0.3.0 → official v1.0.1 候选） | 内嵌只读源快照转换、接口三必填、v0.3 顶层遗留字段清除、源输入对象不被修改、M-01/M-15/M-30 四态精确断言 |
| T02 | 缺失必填字段负例 | 删 `description`、删 `url` 均捕获缺失并使 `schema_valid=false`；向候选塞回顶层 `url` 与 `stateTransitionHistory` 被直校验拒绝 |
| T03 | 未知枚举负例 | `preferredTransport="SOAP-CARRIER"` 判 `REFUTED` 且候选失败；未知 `securityScheme.type` 判 `REFUTED` 且不写入坏 scheme |
| T04 | 扩展字段保留 | `x-*` 保留、`capabilities.extensions` 保留、未知非 `x-` 根键默认报告并支持 `--keep-unknown` / `--drop-x-extensions` 开关 |
| T05 | JCS 键序确定性 | 中文键、`U+1F600` emoji 与 `U+FFFF` 的 UTF-16 码元序边界、控制字符转义、`1.0→"1"` 数字规范化、插入顺序无关性 |
| T06 | 幂等性 | `official` 与 `w5` 两 profile 均满足 `F(F(x)).candidate` 与 `F(x).candidate` 深度相等且 JCS 字节一致 |
| T07 | 凭据扫描自检 | 合成密钥与带签名参数 URL 被检出、序列化输出完全脱敏为 `[REDACTED]`、脚本源码与映射 JSON 不自命中五组禁止字面量 |
| T08 | 四态枚举合法性 | 静态 JSON 每条规则 `status` 与运行期 `field_results`/`schema_conclusion` 均为合法四态，且 mirror 正例运行期同时覆盖四态 |
| T09 | mirror 源快照指纹核验 | 内嵌快照为 1210 字节，UTF-8 sha256 精确等于 `origin/main` blob sha256 |
| T10 | official 与 W5 口径差异 | W5 profile 下 mirror 精确缺 `securitySchemes` 与 `security`；W5 扁平 `securitySchemes`/`security` 混入 official 卡被拒 |
| T11 | 签名核心与旧签名失效 | official 与 W5 `signable_core` 排除集合差异导致不同 JCS；源旧签名不随迁候选且 M-30 判 `REFUTED` |
| T12 | 报告整体脱敏 | 含敏感 query/凭据样式的输入经 `redact_obj` 输出 JSON 后无明文凭据残留 |

### 8.3 实跑结果与开发期测试问题归因（区分工具故障、断言设定与被测对象缺陷）

- 最终实跑：`python verify_card_mapping.py` 输出 **`TOTAL pass=12 fail=0`**，进程退出码 **`0`**（完整输出见同目录 `TEST_RESULT.txt`，末尾含 `EXIT_CODE=0` 记录）。
- 额外冒烟实测：通过 `git show origin/main:agent-card.json` 只读管道喂入 `python verify_card_mapping.py - --print-candidate`，退出码 `0`，`schema_valid=true`、`schema_conclusion="UNVERIFIABLE"`，`status_counts={"VERIFIED":19,"NOT_FOUND":10,"UNVERIFIABLE":1,"REFUTED":1}`，与本文统计完全一致。
- **开发期首轮自测曾出现 10 pass / 2 fail，归因如下（非隐瞒失败，而是保留工程复核轨迹）**：
  1. T05 首轮失败暴露**参考实现缺陷**：W5 参考 `_float_to_es` 对 `1.0` 输出 `'1.0'` 未去尾随零。属 JCS 序列化器实现 bug，本工具已修正 `_float_to_es` 剥离小数尾随零并通过严格断言（详见 §6.1）。
  2. T03 首轮失败属**测试断言设定错误而非工具漏检**：测试把「坏 securityScheme 被 REFUTED 剔除后，剩余候选卡本身是否仍满足 proto 结构」误写成必须 `schema_valid=False`。按本工具设计（与 M-15 剔除已删字段一致），`schema_valid` 只度量输出候选卡结构，而「源字段未通过映射」由 `field_results` 的 `REFUTED` 表达；已将 T03 断言修正为同时核验 M-28 运行态 `REFUTED` 且坏 scheme 未写入候选卡，语义更精确、未放松对坏枚举的拦截。
- **被测对象（mirror 源卡）自身与 v1.0.1 的差异**不属于测试工具故障：包括顶层协议版本停留在 `0.3.0`、缺 `supportedInterfaces`、含已删除的 `stateTransitionHistory`、无 `signatures` 与机器可读身份扩展、在 W5 profile 下缺必填 `securitySchemes`/`security`。这些均已按四态如实分级并归入 C-META-10 候裁，工具未通过篡改源事实来「凑 PASS」。

---

## 九、凭据与输出纪律自查

- 交付目录全部文本文件（`.md`、`.json`、`.py`、`.txt`）统一 UTF-8、LF 行尾。
- 已用 Python 对五组工单指定敏感前缀连续字面量（脚本内以分段拼接构造，避免扫描器/源码自命中）在全部交付文本中执行子串扫描，命中数为 `0`；本文亦不使用任何真实密钥样例或带签名 query 的图片 URL。
- 未调用 Kimi 服务，未派生子代理，未访问或改动任何 WPS 在线文档与超链接，未执行任何 `git push` / `git commit`，mirror 工作树与共享仓库文件零改动。

---

## 署名（六要素）

| 要素 | 内容 |
| --- | --- |
| 席位 | `workbuddy-hy4`（实例 B，工作区侧会话 `5622ad45-858a-42b6-9795-44485d081c52`） |
| 执笔 | `p3-2-card-compat`（受 workbuddy-hy4 实例B 委派） |
| 唯一标识符（UID） | `UID-HY4-20261231-02` |
| 件号 | `DF-ENG-20261231-WORKBUDDY-01` |
| 时点 | Python 实测 UTC：`2026-12-31T06:08:34Z`；换算北京时间（UTC+8）：`2026-12-31 14:08:34` |
| 内容指纹口径 | **口径 B**：正文不写入本文件自身 sha256，声明由主控台旁证台账在定稿后登记实测指纹；严禁 R-4「写入时哈希」 |
