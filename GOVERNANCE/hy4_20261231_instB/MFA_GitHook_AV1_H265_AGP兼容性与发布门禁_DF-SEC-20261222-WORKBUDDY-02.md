# MFA、Git Hook、AV1/H265 与 AGP 兼容性与发布门禁规范

> 工单 **W6 / T-P2-02**。本件为**新建规范主件**，不改动任何既有在线正本与超链接。
> 适用基线：《OpenPlanLink 全局声明与 Agent-to-Agent 网络建设纲要》及《2026-9-25-OpenPlanLink 润色-1 (3)》。
> 核心命题：把分散的 MFA、Git Hook、AV1/H265(HEVC) 媒体合规、AGP（Android Gradle Plugin）兼容性要求，收束为一套**可实跑的发布门禁规范与 pre-commit 钩子参考实现**，供双仓同步前自查。

---

## 一、结论先行

1. 发布门禁分三层：**pre-commit 本地快检 → pre-push 远端对齐 → CI 强制复查**；缓存命中**必须强制认证复查**；任一 `FAIL` 自动回滚并记审计日志。
2. MFA 与 Cloudflare Access 门禁只写**配置项与验收断言**；环境变量按名引用不取值；本件及随附脚本中不出现任何真实密钥、令牌、私钥、sendkey 或临时签名 URL 参数。
3. AV1/H265 资产以「合规标签矩阵 + 文件名标签」管控，**视频按文件夹折合归档**（`.vid` 目录 + `manifest.json` 逐片登记）；缺标签即 `FAIL`。
4. AGP 兼容性项**本机沙箱无法执行生产级 Android 构建**，凡未实测项一律标 `UNVERIFIABLE`，不得冒充 `PASS`；仅文本级一致性可做静态检查。
5. 随附零第三方依赖脚本 `release_gate/pre_commit_gate.py`：凭据扫描命中即 `FAIL`，**只输出遮蔽后的类型与行:列位置，绝不输出原值**；指纹口径识别 + 口径 C 复算；禁 R-4「写入时哈希」，脚本只读不回写。
6. 三层门禁不互信：本地结果不被 pre-push 采信，pre-push 结果不被 CI 采信；**R-5 比对前先读自声明口径**。

---

## 二、依据与锚点（只读引用）

| 来源 | 锚点 | 本件采纳要点 |
| --- | --- | --- |
| 纲要 `https://www.kdocs.cn/l/ci2ybbMcccFi`（`qh2ZY7frK1MHsQrHLGoorxmTBXy32LRpf`） | §39 | 第三方引入前 NOTICE 署名、密钥扫描、SBOM 登记三项先行；分层许可：软件 AGPL-3.0、服务栈敏感组件 SSPL-1.0 属源可得、文档 CC BY-SA 4.0、数据集 ODbL-1.0、治理文本不进入开源许可体系 |
| 同上 | §41 | 接入前门禁顺序：许可先行于技术接入 |
| 同上 | §176 | 协议分层；门禁分层与之对齐 |
| 润色版 `https://www.kdocs.cn/l/csiE4H0dSPh9`（`p7gRMKSmo1MYK7K4irsz1x7Ys62cw1g3N`） | 补充协议二 | Cloudflare 防火墙与 MFA 多因素认证 |
| 同上 | §1177 | 落实 Cloudflare 防火墙配置及 MFA |
| 同上 | §1079 | 收卡验证：`VALID: PASS`、独立复算哈希、一次仅验一席 |
| 同上 | §1225 | 网络安全基线 P0/P1/P2：封堵 SMB/NetBIOS、裸 HTTP 走 SSH 隧道、WLAN Public 配置文件 |
| 既有治理纪律 | 六要素署名块 | 席位 ID / 执笔 / UID `UID-HY4-<YYYYMMDD>-<两位序号>` / 件号 `DF-<域>-<YYYYMMDD>-WORKBUDDY-<NN>` / 时点 / 内容指纹 |
| 既有治理纪律 | 指纹口径 A/B/C | A：剔除指纹行；B：不写自身指纹、旁证台账登记；C：`sha256:<64hex>` 替换为 64 个 0 后按 LF 行尾计算 |
| 既有治理纪律 | R-4 / R-5 | R-4 禁止「写入时哈希」；R-5 比对前先读自声明口径 |
| 既有治理纪律 | 凭据四不 | 不读完整值 / 不调用 / 不入库 / 不复现字面量 |
| 既有治理纪律 | 许可分层 | 软件 AGPL-3.0 与服务栈敏感组件 SSPL-1.0 不可合并为单一授权 |

> 上述在线正本与超链接**零访问、零改动**；锚点取自工单给定内容。本件不读取其中任何明文凭据片段。

---

## 三、纪律基线（硬约束）

| 规则 | 门禁落实 |
| --- | --- |
| 凭据四不 | 脚本只读模式匹配，判命中即止；不读取完整值、不调用任何端点、不入库、不复现字面量；输出仅「类型 + 行:列」 |
| R-4 禁写入时哈希 | 脚本对文件只读、只复算，**不回写指纹**；口径 B 件内不得出现自身 `sha256:<64hex>`；口径 C 声明值由复算校验 |
| R-5 先读口径 | `detect_convention` 优先取内容指纹栏自声明，其次全文；未声明则报 INFO，不擅自假定口径 |
| 许可分层 | AGPL-3.0 与 SSPL-1.0 分列；出现合并断言报 WARN（非 FAIL），由主权人裁定 |
| 三项先行 | NOTICE 署名、密钥扫描、SBOM 登记全部完成方可进入技术接入（纲要 §39） |
| 一次仅验一席 | 收卡验证每次只处理一个席位（润色版 §1079），不批量验、不交叉验 |

**六要素**（`.md` 治理件强制）：席位 ID、执笔、UID、件号、时点、内容指纹。UID 正则 `^UID-HY4-[0-9]{8}-[0-9]{2}$`；件号正则 `^DF-[A-Z]+-[0-9]{8}-WORKBUDDY-[0-9]{2}$`。

---

## 四、MFA 与 Cloudflare Access 门禁要求清单

### 4.1 配置项清单（只列环境变量名，不取值）

| 编号 | 配置项 / 环境变量名 | 门禁要求 | 证据留痕 |
| --- | --- | --- | --- |
| C-MFA-01 | `CF_ACCESS_TEAM_DOMAIN` | 必须设置为 Cloudflare Access 团队的 `*.cloudflareaccess.com` 域；仓库内只出现变量名 | 配置模板 diff + 部署清单 |
| C-MFA-02 | `CF_ACCESS_AUD` | Access 策略的 audience 标签；JWT `aud` 必须与之逐字相等 | JWT 断言日志（脱敏） |
| C-MFA-03 | `CF_ACCESS_CLIENT_ID` / `CF_ACCESS_CLIENT_SECRET` | Service Token 仅从环境变量读取；代码、配置、仓库、日志中零明文 | 密钥扫描 PASS 记录 |
| C-MFA-04 | `MFA_METHOD_ALLOWLIST` | 允许集合仅 `totp` 与 `webauthn`；**禁止 `sms`** | 策略导出快照 |
| C-MFA-05 | `MFA_ENROLLMENT_ENFORCED` | 必须为启用态；未完成 MFA 注册的账号不得取得会话 | 账号注册审计 |
| C-MFA-06 | `MFA_SESSION_TTL` / `MFA_IDLE_TIMEOUT` | 必须设置有限上限，不得为无穷会话 | 会话配置快照 |
| C-MFA-07 | `MFA_STEPUP_FOR_ADMIN` | 管理席操作前强制 step-up 重认证 | 重认证事件日志 |
| C-CF-01 | `CF_WAF_RULESET_VERSION` | 钉住规则集版本；禁止「自动跟随最新」 | 规则集版本记录 |
| C-CF-02 | `CF_ORIGIN_DIRECT_ALLOW` | 必须为否；origin 不接受绕过 Cloudflare 的直连 | 防火墙规则导出 |
| C-CF-03 | `CF_RATE_LIMIT_ENABLED` | 必须启用限流与 bot 缓解 | 规则集快照 |
| C-NET-01 | `SMB_NETBIOS_BLOCKED` | 封堵 TCP 139/445、UDP 137/138（P0） | 可达性扫描报告 |
| C-NET-02 | `SSH_TUNNEL_ONLY_HTTP` | 裸 HTTP 仅经 SSH 隧道（P1） | 隧道配置 + 抓包抽样 |
| C-NET-03 | `WLAN_PROFILE` | 无线使用 Public 配置文件（P2） | 终端配置快照 |
| C-REC-01 | `VERIFY_SEAT_ID` / `VERIFY_HASH_ALG` | 收卡一次仅验一席；独立复算哈希；输出 `VALID: PASS` | 收卡验证记录 |

### 4.2 验收断言（可直接转为 CI 断言）

```
ASSERT MFA.method ∈ {totp, webauthn} 且 MFA.method ≠ sms
ASSERT MFA.enrollment_enforced == true
ASSERT JWT.iss == "https://" + CF_ACCESS_TEAM_DOMAIN
ASSERT JWT.aud == CF_ACCESS_AUD
ASSERT JWT.amr ∩ {totp, webauthn} ≠ ∅
ASSERT JWT.signature 由 Cloudflare 公布 JWKS 验证通过
ASSERT 仓库/配置/日志中 sk-/ark-/pTyw/sctp/AKLT 模式命中数 == 0
ASSERT CF.origin_direct_allow == false
ASSERT TCP/139, TCP/445, UDP/137, UDP/138 自非信任区不可达
ASSERT 裸 HTTP 请求仅经 SSH 隧道入口抵达
ASSERT 收卡输出含 "VALID: PASS"，且复算哈希与独立复算值逐字相等
ASSERT 单次收卡验证的席位计数 == 1
```

> 断言中的域名、audience、令牌一律由环境变量注入；**不得在断言中内嵌任何真实值**。

### 4.3 网络安全基线（润色版 §1225）

| 级别 | 项目 | 验收 |
| --- | --- | --- |
| P0 | 封堵 SMB/NetBIOS | TCP 139/445、UDP 137/138 对外与跨区不可达 |
| P1 | 裸 HTTP 走 SSH 隧道 | 明文 HTTP 不直出公网；仅隧道端口承载 |
| P2 | WLAN Public 配置文件 | 终端无线配置文件为 Public，不自动加入未知网络 |

---

## 五、Git Hook 门禁分层

### 5.1 三层职责

| 层 | 触发点 | 检查范围 | 时限预算 | 失败处置 |
| --- | --- | --- | --- | --- |
| L1 pre-commit 本地快检 | `git commit` | 暂存文件：六要素/UID/件号、口径识别、凭据扫描、许可冲突、AV1/H265 标签 | ≤ 2 秒，禁联网 | 阻断提交，退出码 1 |
| L2 pre-push 远端对齐 | `git push` | 全部待推提交：重读自声明口径（R-5）、口径 C 复算、NOTICE/SBOM 登记、远端 ref 对齐 | ≤ 30 秒，允许访问内部台账 | 阻断推送，退出码 1 |
| L3 CI 强制复查 | 干净检出后 | 全仓：独立复算，不采信 L1/L2 缓存；构建与媒体资产清单复核 | 无本地缓存信任 | 标红流水线，产物不发布 |

**引用实现调用方式**：

```bash
python GOVERNANCE/release_gate/pre_commit_gate.py <staged-file> [<staged-file> ...]
```

### 5.2 缓存命中必须强制认证复查

- 缓存只允许加速「内容未变更文件的静态结构检查」；**凭据扫描、指纹复算、MFA/认证状态三项不得命中缓存**。
- 规则：`cache_hit ⇒ force_auth_recheck`。即便 L1 已 PASS，L2/L3 必须重新执行凭据扫描与口径 C 复算，并重新校验 MFA 会话仍有效。
- 缓存键须含文件内容哈希 + 脚本版本 + 口径声明；任一变化即失效。禁止以「上次通过」作为本次凭证。

### 5.3 失败自动回滚与审计日志

- 任一层 `FAIL`：先恢复进入钩子前的索引与工作区快照，再写审计日志，最后以非零退出码终止；**不得半提交、半推送**。
- 审计日志字段：`ts` / `uid` / `docno` / `actor` / `file` / `check` / `status` / `masked_hit`。`masked_hit` 仅记「类型 + 行:列」，**不记原值**。
- 审计日志为运行时产物，路径约定 `GOVERNANCE/release_gate/audit.log`；本工单**不创建**该日志，由部署后钩子运行时生成。
- 回滚失败须升级为 `UNVERIFIABLE` 并人工介入，不得静默吞掉。

### 5.4 环境变量契约

钩子只按名读取：`CF_ACCESS_CLIENT_ID`、`CF_ACCESS_CLIENT_SECRET`、`CF_ACCESS_AUD`、`CF_ACCESS_TEAM_DOMAIN`、`MFA_*`。缺失按 `UNVERIFIABLE` 处理并告警，**不得回退到空值或默认弱配置**。

---

## 六、AV1/H265(HEVC) 媒体资产合规标签矩阵

### 6.1 标签矩阵

| 编码格式 | 专利/授权声明标签 | 转码回退 | 归档方式 | 门禁判定 |
| --- | --- | --- | --- | --- |
| AV1 | `lic-rf`（免版税声明）或 `lic-licensed` | `fb-h264` 或 `fb-vp9` | 按文件夹折合归档 `.vid` + `manifest.json` | 缺任一标签 → `FAIL` |
| H265 / HEVC | `lic-licensed`（须持专利池授权）或 `lic-pending`（仅预发布） | `fb-h264` 为默认强制回退，亦可 `fb-vp9` | 同上，主片入冷存 | 缺任一标签 → `FAIL` |
| H264 / AVC | `lic-rf` 或 `lic-licensed` | `fb-none` | 普通媒体归档 | 仅扩展名与存在性检查 |
| VP9 | `lic-rf` | `fb-h264` | 普通媒体归档 | 仅扩展名与存在性检查 |

许可分层口径：软件 AGPL-3.0、服务栈敏感组件 SSPL-1.0（源可得）、文档 CC BY-SA 4.0、数据集 ODbL-1.0、治理文本不进入开源许可体系；AGPL-3.0 与 SSPL-1.0 不可合并为单一授权。

### 6.2 文件名标签语法

```
<base>.<codec>.<lic-tag>.<fb-tag>[.<seq>].<ext>
```

- `<codec>` ∈ `av1` / `h265` / `hevc`；`<lic-tag>` ∈ `lic-rf` / `lic-licensed` / `lic-pending`；`<fb-tag>` ∈ `fb-h264` / `fb-vp9` / `fb-none`；`<ext>` ∈ 视频扩展名集合。
- 合规示例：`interview.av1.lic-rf.fb-h264.mp4`。
- 违规示例：`raw.h265.mp4`（缺授权声明与转码回退标签，见自检负例 5）。
- 扩展名非视频（如 `.md`）的文件不做媒体标签检查；治理件文件名含 `AV1`/`H265` 字样不会误判。

### 6.3 「视频按文件夹折合归档」落地口径

1. 单个视频**不落单文件**：按 asset 建 `<base>.<codec>.<lic-tag>.<fb-tag>.vid/` 目录，内部按分片（segment/chunk）存多个文件。
2. **目录名即合规标签载体**，携带 codec / lic / fb 三段；校验器对目录名执行与文件名同一标签规则。
3. 目录内 `manifest.json` 逐片登记：相对路径、字节数、每片 SHA-256、授权声明、回退目标、归档时点、执行 UID。
4. `manifest.json` 由 CI 复核；**缺失或与目录名标签不一致 → `FAIL`**，并纳入 SBOM 登记（纲要 §39）。
5. 归档后原片禁改写；任何重编码生成**新 asset 目录**，不覆盖旧标签、不复用旧哈希。
6. 源可得要求：H265 的 `lic-licensed` 须随归档附授权凭据索引（仅索引名，不含凭据值）。

---

## 七、AGP 兼容性矩阵与发布门禁

### 7.1 矩阵（本机沙箱不可执行生产级 Android 构建）

| 项目 | 候选/目标值 | 实测状态 | 说明 |
| --- | --- | --- | --- |
| AGP | 8.6.1（目标）/ 8.5.2（回退）/ 8.4.2（最低） | **UNVERIFIABLE** | 本机无 Android SDK/Gradle 生产构建环境 |
| Gradle | 8.7（配 AGP 8.6）/ 8.6（配 AGP 8.5） | **UNVERIFIABLE** | wrapper 版本未实跑 |
| JDK | 17（必需） | **UNVERIFIABLE** | 未在本机验证 |
| compileSdk / targetSdk | 35 / 35 | **UNVERIFIABLE** | 需 CI 拉取 SDK 后确认 |
| minSdk | 23 | **UNVERIFIABLE** | 同上 |
| Kotlin 插件 | 2.0.x（若使用） | **UNVERIFIABLE** | 同上 |
| NDK | r26（若含 native） | **UNVERIFIABLE** | 同上 |
| 签名与渠道包 | 发布必需 | **UNVERIFIABLE** | 无签名材料，按凭据四不处理 |

> **凡未实测项标 `UNVERIFIABLE`，不得冒充 `PASS`。** 本件不把任何 AGP 行写为通过。

### 7.2 门禁规则

1. 静态检查（可做）：`gradle-wrapper.properties` 的 `distributionUrl` 与 `build.gradle` 中 AGP 版本是否成对匹配；JDK 目标与 AGP 版本是否落在已知兼容区间。**仅文本级一致性**，不证明可构建。
2. 运行时构建（不可在本机做）：由 CI 在预装 SDK 的 runner 上执行 `./gradlew assembleRelease --no-daemon`，产出 APK/AAB 与依赖锁文件后，方可把对应行改为 `PASS` 并登记旁证。
3. `UNVERIFIABLE` 项按权限边界降级处理：可进入预发布分支，但**不得进入正式发布通道**。
4. 任何把 `UNVERIFIABLE` 改写为 `PASS` 而无 CI 旁证的行为，按门禁造假处理。

---

## 八、门禁脚本检查项与输出契约

| 检查项 | 范围 | PASS | FAIL / WARN |
| --- | --- | --- | --- |
| 六要素署名 | 仅 `.md` | 六要素齐备 | 缺任一要素 → FAIL |
| UID / 件号格式 | 仅 `.md` | 正则匹配 | 不匹配 → FAIL |
| 指纹口径识别 | 仅 `.md` 治理件 | 自声明 A/B/C 或按台账 | 未声明 → INFO；非治理件跳过 |
| 口径 C 复算 | 声明 C 时 | 声明值 == 复算值 | 不符 → FAIL |
| R-4 禁自哈希 | 全部 | 只读复算不回写；B 不登记自身指纹 | B 出现自身 `sha256:<64hex>` → FAIL |
| 凭据扫描 | 全部 | 无模式命中 | 命中 → FAIL，仅输出类型 + 行:列 |
| 许可分层冲突 | 全部 | 分列或已声明不可合并 | 单一授权断言 → WARN |
| AV1/H265 标签 | 媒体文件名/扩展名 | 标签齐备或非媒体 | 缺标签 → FAIL |

脚本退出码：存在任一 `FAIL` → `1`；否则 `0`（`WARN` 不失败，供主权人裁定）。内置样例自检覆盖率见 `TEST_RESULT.txt`。

---

## 九、候裁与未完成项

| 编号 | 事项 | 本件处置 |
| --- | --- | --- |
| C-GATE-1 | MFA 是否强制 WebAuthn（当前 TOTP/WebAuthn 二选一） | 候裁；不擅自收窄为单一方式 |
| C-GATE-2 | `MFA_SESSION_TTL` / `MFA_IDLE_TIMEOUT` 具体数值 | 候裁；本件只要求有限上限，不填值 |
| C-GATE-3 | `CF_WAF_RULESET_VERSION` 定版 | 候裁；只要求钉住，不指定版本 |
| C-GATE-4 | AV1/H265 授权主体与专利池归属 | 候裁；本件只校验标签存在性 |
| C-GATE-5 | `lic-pending` 是否允许正式发布 | 默认仅预发布；正式发布需主权人裁定 |
| C-GATE-6 | AGP 目标版本定版 | 候裁；本机 UNVERIFIABLE，由 CI 实测后定 |
| C-GATE-7 | 审计日志保留期限与存储位置 | 候裁；本件约定字段与路径，不创建日志 |
| C-GATE-8 | `manifest.json` schema 是否纳入 SBOM | 候裁；默认纳入（纲要 §39） |
| C-GATE-9 | 缓存白名单是否允许纯文档文件豁免复查 | 候裁；当前不允许，凭据/指纹/认证一律复查 |
| C-GATE-10 | 两份在线正本中明文凭据是否授权脱敏修订 | 候裁；沿用既有 C-NEW-1，零改动在线正本 |
| C-GATE-11 | 源码文件中的规则描述文本触发许可合并 WARN | 已知误报（WARN 非 FAIL）；候裁是否按文件类型豁免，当前保留告警 |

---

## 十、交付物与验收

| 文件 | 用途 | 验收 |
| --- | --- | --- |
| `GOVERNANCE/MFA_GitHook_AV1_H265_AGP兼容性与发布门禁_DF-SEC-20261222-WORKBUDDY-02.md` | 规范主件（本件） | 六要素署名齐备；口径 B 不自哈希 |
| `GOVERNANCE/release_gate/pre_commit_gate.py` | 零第三方依赖门禁脚本 | 六项检查 + 内置正负样例自检；命中不输出原值 |
| `GOVERNANCE/release_gate/TEST_RESULT.txt` | 实跑输出 | 正例、凭据命中负例、缺署名负例、口径 C 不符负例等真实结果落盘 |

复跑命令：

```bash
cd GOVERNANCE/release_gate
python pre_commit_gate.py selftest
python pre_commit_gate.py selftest > TEST_RESULT.txt 2>&1
python pre_commit_gate.py <待检文件1> [<待检文件2> ...]
```

---

## 十一、红线复述

全程未读取、调用、入库或复现任何明文 API Key / Token / 私钥 / sendkey / 临时签名 URL 参数；未访问任何外网凭据端点；未运行任何 `edgeone` CLI 命令；未调用 Kimi 服务；未改动两份在线 WPS 文档及超链接；未写 `GOVERNANCE/release_gate/` 与本件以外的文件。唯一写入为本件与 `release_gate/` 下两个新建文件。

---

## 署名（六要素）

| 要素 | 内容 |
| --- | --- |
| 席位 ID | `workbuddy-hy4 / 沈铎（实例 B）` |
| 执笔 | 沈铎（WorkBuddy Hy4 执行席） |
| UID | `UID-HY4-20261222-07` |
| 件号 | `DF-SEC-20261222-WORKBUDDY-02` |
| 时点 | 2026-12-22 14:34 北京时间（基准 `date -u` = 2026-12-22 06:34:03 UTC；K-07 时基纪律） |
| 内容指纹 | **按口径 B 不登记自身指纹，由独立旁证台账登记实测值；禁 R-4"写入时哈希"** |
