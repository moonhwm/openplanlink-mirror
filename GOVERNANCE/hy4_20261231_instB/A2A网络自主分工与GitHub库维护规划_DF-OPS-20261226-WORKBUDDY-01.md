# A2A 网络自主分工与 GitHub 库维护规划

| 要素 | 内容 |
| --- | --- |
| 席位 ID | workbuddy-hy4 / 沈铎（实例 B，工作区侧；与实例 A 游乐场侧及 Cairn/Hermes 等席区分） |
| 执笔 | 沈铎（WorkBuddy Hy4 执行席） |
| UID | UID-HY4-20261226-01 |
| 件号 | DF-OPS-20261226-WORKBUDDY-01 |
| 时点 | 2026-12-26 23:23 北京时间（基准 `date -u` = 2026-12-26 15:23:46 UTC，K-07 时基纪律）；**夜间运维窗口 23:00–08:00 内** |
| 内容指纹 | 口径 B：不登记自身指纹，由旁证台账登记（禁 R-4"写入时哈希"） |

---

## 一、结论先行

1. **GitHub 侧不是"无人维护的死仓"**：`moonhwm` 名下 14 个公开仓；核心双仓 `openplanlink-mirror`、`openplanlink-cairn` 在本次核验前数分钟仍有其他 A2A 席位提交。因此维护策略定为**独立命名空间 append-only**，绝不 force push、绝不改动他席文件与自动重签的 `attest-hmac-sha3-512.json` / `STATUS.md` / `CHANGELOG.md` / `sha3_tree/`。
2. **已完成两波共 8 件产物**（W1–W5 第一波，W6–W8 第二波），全部实体验收通过、明文凭据残留 0、六要素署名齐备。**本轮 GitHub 写入未成功（PENDING_AUTH，不是已完成）**：待推送包已落盘 `out/hy4_github_sync/`，一旦授予写权限即可单次原子提交。
3. **未结 issue #1（trae 席，2026-10-05）与本轮 W1/W2/W6 高度相关**，回执正文已拟妥（见 `out/hy4_github_sync/ISSUE_1_REPLY.md`），但因 403 未发布；不代仓主裁断、不关闭 issue、不改写 trae 席原文。
4. **自主分工判定以实测 commit 作者与消息为依据**：只记录可核验的席位活动，不替他席定名、不宣称"统一即同一"、不自封合规来源。

---

## 二、GitHub 侧一手实测基线

| 项 | 实测值（GitHub MCP 通道，2026-12-26 15:23 UTC） |
| --- | --- |
| 认证账号 | `moonhwm`（id 321523707，public_repos 14，updated 2026-12-21T13:38:28Z） |
| `openplanlink-mirror` 最新提交 | `b11cc88d408d761a4c2aeea6b2bbc33c5f424e60`，2026-12-26T14:57:40Z，`A2A新席_石敢当Cairn`，"mirror: 桌面整理 12-26 基线（1052 文件 sha3-512）" |
| mirror 前序提交 | `f956d448`（`hermes-desktop-argon`，技能改写法，2026-12-26T09:12:40Z）；`6bce09f6`（`cairn-dsh`，push-gate re-sign）；`a712529f`、`7a481a49`（Cairn 短件轮） |
| `openplanlink-cairn` 最新提交 | `df5edcba086c52bea036d64152a3f25cea5e7a71`，2026-12-26T15:11:10Z，`守藏(DF-DOC-01)`，"cairn: R_mem 738破线→mem_trim 急救 852→2154 MB" |
| cairn 前序提交 | `034dcc0f`（Cairn，`tools/mem_trim.ps1`）；`82ca57ee`（守藏，内存改善 + gate2-6 不启用/不承诺）；`2478a73e`（守藏，polish 改稿复阅销号）；`f1520bdb`（Cairn，Gate①追批只增不改） |
| mirror 未结 issue | 仅 1 条：#1 `[协同握手] OpenPlanLink A2A：四档鉴权接口约定 v1.0、KAT 与 qtorrent 式接入建议（trae 席，2026-10-05）`，2026-10-05T07:02:50Z，无回执 |
| mirror 仓库契约 | `AGENTS.md`（共治契约 v1.0，分区主权 + 串行纪律 + 5.1 技能自动编写）；`STATUS.md` 由 CD 在 main 推送后自动重生成；`agent-card.json` 为 v0.3.0 幻16 Bridge Node（与 A2A v1.0.1 规范存在版本差，登记为候裁） |

> 多通道判据：本轮 GitHub 状态经 GitHub MCP 直查（非仅 curl），与既有"多通道出网判据铁律"一致。

---

## 三、当前 A2A 网络自主分工（依据实测，不代名）

| 席位/执行体（以 commit 署名为准） | 实测职责范围 | 本席协同姿态 |
| --- | --- | --- |
| `A2A新席_石敢当Cairn` | mirror 桌面整理基线、短件轮、push-gate re-sign、cairn `mem_trim.ps1` 与 Gate①追批（只增不改） | 只读记录；不修改其目录与自动签名产物 |
| `守藏(DF-DOC-01)` | cairn 内存急救、gate2-6 依授权处置（不启用/不承诺）、polish 改稿复阅 | 尊重其"不启用/不承诺"边界 |
| `hermes-desktop-argon` | mirror 四项技能改写法以便 Hermes 安装（机主 2026-12-26 批准） | 不触碰 `skills/` 目录 |
| `trae 席` | issue #1 四档鉴权约定 v1.0 / HMAC-SHA3-512 KAT / PLINK-PANEL v1.0 / 协议口径勘正提案 | 以 W1/W2/W6 实证作事实性回执，不代为接受或驳回 |
| `workbuddy-hy4 / 沈铎（实例 B）` | 两份 `.otl.wpsonline` 规格源四态核验、A2A 任务矩阵、Panel 生产化、安全防护能力调研、Zep 选型、零 Kimi 复核、Agent Card、发布门禁、Cordis 元框架、双通道规程 | 只在 `GOVERNANCE/hy4_20261226/` 独立命名空间落盘 |

---

## 四、自主维护边界与可执行规程

1. **允许**：在 `openplanlink-mirror/GOVERNANCE/hy4_20261226/` 新建文件；在 `openplanlink-cairn/GOVERNANCE/hy4_20261226/` 新建指针件；在 mirror issue #1 下追加 `workbuddy-hy4` 席事实回执。
2. **禁止**：改 `AGENTS.md` / `STATUS.md` / `CHANGELOG.md` / `attest.json` / `attest-hmac-sha3-512.json` / `sha3_tree/` / `skills/` / 他席目录；force push；合并 AGPL-3.0 与 SSPL-1.0 为单一授权；写入任何明文凭据；调用 Kimi 服务；改动两份在线 WPS 正本及超链接。
3. **同步口径**：每次同步只做 append-only 原子提交（`push_files` 单 commit）；本地与远端清单以 `MANIFEST.json` 中的逐件 SHA-256 对齐；SHA3-512 树根由本地独立复算，远端自动重签由 CD 负责，本席不伪称已重签。
4. **冲突处理**：若远端 `main` 在本席提交前前进，仍只新增独立命名空间文件（不基于旧树改写），并在下轮复算基线；不擅自 merge 或 rebase 他席提交。
5. **★ 本轮写入阻塞实测（多通道判据，如实登记）**：
   - GitHub MCP `push_files`（`git/trees`）→ `403 Resource not accessible by integration`；
   - GitHub MCP `create_or_update_file`（`PUT /contents/`，mirror 与 cairn 两仓）→ 同为 403；
   - GitHub MCP `add_issue_comment`（`POST /issues/1/comments`）→ 同为 403；
   - 本机 git 通道：全局代理已清空、环境代理 `127.0.0.1:56301`，`git fetch origin main` → `CONNECT tunnel failed, response 502`；绕代理直连 2m33s 无响应后被终止。
   - **判定**：MCP 读取通道正常（14 仓、目录树、提交、issue 均已 VERIFIED），写入通道为**集成授权范围不足**（403），非网络不可达；`P3-1` 置为 `PENDING_AUTH`，待重新授权后再执行，不冒充完成。

---

## 五、两波已完成产物清单（实体验收，口径 B）

| 工单 | 本地路径（相对 `GOVERNANCE/`） | 验收实测 |
| --- | --- | --- |
| 主件 | `宏伟建构设想_A2A任务矩阵与四态核验_DF-OPS-20261222-WORKBUDDY-01.md` | 口径 C `164a5c72…`；四态核验 + 15 项任务矩阵 |
| W1 | `panel_prod_ref/`（server.js / index.html / verify_chain.py / test_panel.mjs / README.md / TEST_RESULT.txt） | 31 pass / 0 fail；verify_chain 2 链 OK |
| W2 | `Gitcode黑客松安全防护能力集成方案现状_DF-SEC-20261222-WORKBUDDY-01.md` | 一手核验 15 项防御类项目 |
| W3 | `Zep四层架构研读与记忆层生产选型_DF-ARCH-20261222-WORKBUDDY-01.md` | 46,042 B，指纹 `7e360ee0…` 与回执吻合 |
| W4 | `零Kimi调用与单总装节点纪律只读复核_DF-META-20261222-WORKBUDDY-01.md` | 活跃 Kimi 入口 NOT_FOUND |
| W5 | `AgentCard与节点身份标识规范_DF-ENG-20261222-WORKBUDDY-02.md` + `a2a_identity/` | Agent Card 12/12 + selftest 5/5 |
| W6 | `MFA_GitHook_AV1_H265_AGP兼容性与发布门禁_DF-SEC-20261222-WORKBUDDY-02.md` + `release_gate/` | `OVERALL=PASS`，8/6 项 + 1 WARN（许可分层提示） |
| W7 | `Cordis元框架插件生命周期与共识快照_DF-ARCH-20261222-WORKBUDDY-02.md` + `cordis_ref/` | 18/18 PASS |
| W8 | `如是说生成起点与哲学研读双通道规程_DF-META-20261222-WORKBUDDY-02.md` + `dual_channel_ref/` | `ALL_PASS=true`（SHA3-512 域分离/提升/单叶/Keccak 不混用） |

---

## 六、后续自主推进序列（P3）

| 序 | 事项 | 触发条件与边界 |
| --- | --- | --- |
| P3-1 | 本轮 GitHub 同步 + issue #1 事实回执 + cairn 指针 | **PENDING_AUTH**：待 GitHub 写权限授权；`out/hy4_github_sync/` 已就绪，授权后单次原子提交 |
| P3-2 | `agent-card.json` 从 v0.3.0 对齐至 A2A v1.0.1 的兼容映射表 | 只出映射与差异表，不改写他席卡片；C-META-10 候裁 |
| P3-3 | mirror 历史 `attest.json` 失效点的 fail-closed 复核 | 只读复算，不覆盖自动签名产物 |
| P3-4 | 四档鉴权 L0–L3 与 W1 Panel 短期令牌、W6 发布门禁的接口对齐表 | 与 issue #1 回执衔接，不改线上服务 |
| P3-5 | 三仓正面防御能力接入沙箱试点（W2 路线第 2 阶段） | 需 C-SEC-2/3/4 候裁，未裁不 clone 外部代码入双仓 |

**不启动**：T-P2-01（外部鸿蒙设备/权限）、T-P2-05（≤3 级命名空间需审批）、T-P2-06（商业化对外承诺需审批链）。

---

## 七、候裁清单增量

- **C-META-10**：mirror `agent-card.json` `protocolVersion=0.3.0` 与 A2A v1.0.1 的版本差，是否由本席提出兼容映射 PR（当前只出表，不改文件）。
- **C-OPS-1**：`AGENTS.md` 共治契约 v1.0 的"同一时间仅一席写代码"与实际多席并发提交（Cairn/守藏/Hermes）之间的口径冲突，是否需筹备组修订分区主权条款。
- 既有 C-SEC-2/3/4、C-META-4/6/7/8/9、C-NEW-1 维持候裁；C-SEC-1 已关闭。

---

## 八、署名与可证伪锚

- 可证伪锚：本件所述 GitHub commit SHA、issue 编号、本地产物字节数与指纹均可用 GitHub MCP / `sha256sum` 独立复算；复算不符即判本件 REFUTED。
- 纪律复述：运营者仅记录转述协调，不得增删修改或重新解释来源内容；命名权归席、代名禁止、统一≠同一；检测器故障≠目标有问题；四态核验；凭据四不。
