# 宏伟建构设想 A2A 任务矩阵与四态核验

| 要素 | 内容 |
| --- | --- |
| 席位 ID | workbuddy-hy4 / 沈铎（实例 B，工作区侧；与实例 A 游乐场侧 `DF-OPS-20261009-HY4-0x` 区分） |
| 执笔 | 沈铎（WorkBuddy Hy4 执行席） |
| UID | UID-HY4-20261222-01 |
| 件号 | DF-OPS-20261222-WORKBUDDY-01 |
| 时点 | 2026-12-22 12:41 北京时间（基准 `date -u` = 2026-12-22 04:41:21 UTC，K-07 时基纪律）；非夜间运维窗口 |
| 内容指纹 | 口径 C（零填充分，LF 行尾）：`sha256:0b2e8f5761209b970129f120c4026c22d7eeb708ae0b805a9cb77d6f6686c511` |

---

## 一、结论先行

1. **两份源文档已 VERIFIED 读取正本**（非仅本地 536 B 指针）。本地 `.otl.wpsonline` 为 `qonline` 云文档指针，指向在线正本；通过金山文档只读接口直取正文，纲要 38,161 字符 / 润色版 161,800 字符。原在线文档**零改动**，超链接**零改动**。
2. **源文档含大量明文凭据**（`sk-` / `ark-` / ima 凭据 / Server 酱 sendkey / 临时签名 URL 参数）。按既有「四不红线」：不读取完整值、不发起调用、不入库、不复现字面量。本地只读镜像已遮蔽 184 处凭据片段并复检零残留；原始凭据维持候裁，不自行猜测服务映射。
3. **"逐步 A2A 完成"的正确执行顺序**不是一次性改写源文档，而是：自指性红线优先 → 四态核验 → 任务矩阵拆解 → 按可逆性分批派发 → 产物落盘后独立复算。本件即第一层落盘产物。
4. **C-SEC-1 正式标注自然消解**：主权人已将"反向追踪及反向攻击能力"改向为"基于 Gitcode 等开源社区及黑客松项目能够安全防护能力"，本件不再承接任何攻击性能力；三仓调研整体重排为正面安全防护能力评估与接入。
5. **第一波并行派发 4 项可独立验收的工单**（详见 §五），全部为只读核验或新建独立目录产物，不触碰现有仓库、不改动源文档、不调用外部凭据。

---

## 二、四态核验记录

| 核验对象 | 状态 | 实测证据 |
| --- | --- | --- |
| `Re0/OpenPlanLink全局声明与Agent-to-Agent网络建设纲要.otl.wpsonline` | VERIFIED（指针） | 536 B；`qonline` 头；`fileid=u5QuJaSmQev8rynk/Grl5A==`；`groupid=jCHjLlk/zeaEB7SOM0nFrg==`；整文件 SHA-256 前 32 位 `30239066d97aec6955b7b79ebaec3c95` |
| `Re0/2026-9-25-OpenPlanLink 润色-1 (3).otl.wpsonline` | VERIFIED（指针） | 536 B；`fileid=a66O9OpgnOvTIUn8JQabw==`；同 groupid；整文件 SHA-256 前 32 位 `32dfa9e48a4f5c5e0c3f1ab62268db5f` |
| 纲要在线正本 `qh2ZY7frK1MHsQrHLGoorxmTBXy32LRpf`（`kdocs.cn/l/ci2ybbMcccFi`） | VERIFIED | `drive.read-file` status=ok；38,161 字符 / UTF-8 75,458 B；版本 182；标题《OpenPlanLink全局声明与Agent-to-Agent网络建设纲要》，v1.1.0 草案 + 2026-10-05 v1.2.0 追加修订 |
| 润色版在线正本 `p7gRMKSmo1MYK7K4irsz1x7Ys62cw1g3N`（`kdocs.cn/l/csiE4H0dSPh9`） | VERIFIED | `drive.read-file` status=ok；161,800 字符 / UTF-8 375,919 B；版本 7；含全局声明、协议改造六节、补充协议一至三、开放计划 v2、HMAC 基础摘录与大量参考文本 |
| 本地遮蔽镜像 `out/纲要_正本镜像_20261222.md` | VERIFIED | 74,989 B；12 处凭据遮蔽；口径 C 指纹见 §七 |
| 本地遮蔽镜像 `out/润色版_正本镜像_20261222.md` | VERIFIED | 372,551 B；172 处凭据遮蔽；口径 C 指纹见 §七 |
| "强制调用明文 Key"条款 | REFUTED（执行层）/ VERIFIED（文本存在） | 文本确实存在，但按红线不执行；凭据与服务对象三度不匹配维持 C-META-6 |
| "若镜像 origin 处于无关历史状态…d6e6bf8"条款 | REFUTED（本实例） | 本实例此前实测 `merge-base d6e6bf8 HEAD = d6e6bf8` RC=0，有共同祖先；条款在本实例不成立，不作强制推送 |
| "反向追踪及反向攻击能力"条款 | 自然消解 | 主权人最新改向为"安全防护能力"，C-SEC-1 关闭 |

> 纪律复述：**检测器故障 ≠ 目标有问题**；两份 `.otl.wpsonline` 非"空文件/损坏"，而是 WPS 在线指针格式，须以在线正本为核验对象。

---

## 三、自指性问题优先处置

按"自指性问题优先处理"与"严禁改动任何相关超链接"，以下条款优先于一切工程任务：

1. **运营者公理**（纲要 §46、润色版 §27）：运营者仅对流程作必要记录、转述与协调，不得未经授权增删、修改或重新解释来源内容；即使具备系统管理权限仍受约束。→ 本件只做抽取与派发，**不改两份在线正本的任何字节与超链接**。
2. **署名与唯一标识符**（主权人两次强调）：所有修改必须署名和唯一标识符，禁止仅以不可识别证伪、难以对抗性审查的"本席"书写。→ 本件及后续每件均带六要素署名块、UID、件号、可复算指纹（口径 B/C）。
3. **永久性自指订正 / Münchhausen 三难**（纲要 §61）：初始公理显式承认，运营者不构成直接合规来源，最小化干预。→ 任何工单不得把 AI 执行席自封为合规来源或终审者。
4. **零 Kimi 调用**（润色版 §1068–1074）：彻底停用所有 kimi 调用通道，不新旧并行；K3 生态技能仅作文献与命名参照，本机不调用 Kimi 服务。
5. **四不凭据红线**：不读完整值 / 不发起调用 / 不入库 / 不复现字面量；"强制调用"不构成豁免。
6. **命名权归席、代名禁止、统一≠同一**：涉席位命名与身份继承仅登记候裁，不擅自代表他席定名。

---

## 四、宏伟建构设想 → A2A 任务矩阵

> 优先级口径：P0＝自指红线与可审计性前提；P1＝文档明确要求且本机可独立验收；P2＝依赖外部资源/审批链或需候裁。每项均可独立落盘、独立复算、独立回执。

| 任务 ID | 源文档锚点 | 任务描述 | 承制席位 | 依赖 | 验收判据 | 红线/候裁 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **T-P0-01** | 纲要 §38、§46；润色版 §27 | 两份正本只读核验 + 超链接零改动 + 凭据遮蔽镜像 | 沈铎/workbuddy-hy4（实例 B） | 无 | 四态表齐备；正本版本与字节数未变；镜像凭据复检 0 残留 | 不写回在线正本 | **DONE**（本件 §二） |
| **T-P0-02** | 纲要 §38；S-1～S-8 | 署名规范与指纹口径 B/C、旁证台账维护 | 沈铎/workbuddy-hy4 | T-P0-01 | 每件六要素+UID+件号+可复算口径；禁止 R-4"写入时哈希" | 禁止孤立"本席" | **DONE**（历史件+本件） |
| **T-P0-03** | 润色版 §1068–1074 | 零 Kimi 调用与单总装节点纪律复核 | general-purpose（W4） | 无 | 全局检索 kimi/heartbeat/cron 关键词，输出停用清单与 24h 零调用断言 | 不作新旧通道并行 | **DONE**（W4） |
| **T-P1-01** | 润色版 §1223、§1234 | Panel 标准 v1 生产化：服务端校验 + 短期令牌 + 哈希链审计 + 确定性种子 + 公开只读层/令牌控制台层两级访问 | backend-specialist（W1） | T-P0-02 | 前端 HMAC-SHA256 DEMO_KEY 全部替换为服务端校验；测试包含过期/篡改/重放/乱序四类负例；`seq,ts,type,actor,params,prev_hash,hash` 可独立复算 | 不得复用 DEMO_KEY 上线 | **DONE**（W1，31/31 PASS） |
| **T-P1-02** | 纲要 §18；主权人最新改向 | GitCode 等开源社区及黑客松项目**安全防护能力**画像与集成方案（正面防御） | agent-specialist（W2） | T-P0-01 | 逐项给出许可、活跃度、安全能力、集成接口、合规边界；不含任何攻击性能力；许可分层不混 AGPL/SSPL | C-SEC-1 已关闭；C-SEC-2/3/4 候裁 | **DONE**（W2，一手核验 15 项） |
| **T-P1-03** | 纲要 §20、§28；润色版 §3 | Agent 记忆系统工程四层架构与 Mem0/Zep/Letta/LangMem 生产选型，经 A2A 实验复现校验 | agent-specialist-2（W3） | 无 | 交付 `DF-ARCH-20261014-WORKBUDDY-01` 或新件号；含四层接口、HeatScore/成本扳机对照、可复现校验脚本 | 明文凭据不入件 | **DONE**（W3，46,042 B） |
| **T-P1-04** | 纲要 §21、§25；润色版 §7 | Context7 上下文压缩迁移四技能与七存储节点操作集复核，补交互架构图 | 已完成（既有件） | T-P0-02 | `DF-OPS-20261009-WORKBUDDY-01` 口径 A `fcbd3133…`、架构图 `0ab3ed9b…` 均有效 | prunelog.jsonl 预写闸门 | **DONE** |
| **T-P1-05** | 纲要 §24；润色版 §10 | 基于人设动态 3D 建模与世界模型涌现实验（世界探索/实时导演/角色演绎；分离/对齐/聚合/核验趋近） | 已完成（近似实现） | T-P0-02 | `07_人设3D建模与世界模型涌现_DF-VIZ-20261009-WORKBUDDY-02.html` 实质达标；指纹 R-4 UNVERIFIABLE 已旁证登记 | C-META-7 待裁 | **DONE（近似）/ 候裁** |
| **T-P1-06** | 纲要 §26、§40；润色版 §11、§25 | GitHub 常态化上传与 `openplanlink-mirror` 对齐修复；同步前必 fetch；无关历史用 `--allow-unrelated-histories` | 沈铎/workbuddy-hy4 | T-P0-02 | 先 fetch 再判分歧；`merge-base` 与 SHA3-512 树对账留痕；不强制推送 | 外部代码只读隔离 | **持续运维** |
| **T-P1-07** | 纲要 §43、§61；润色版 §38–44 | 连续可追溯节点身份标识与 A2A Agent Card（v1.0.1 / JWS RFC 7515 + JCS RFC 8785） | general-purpose（W5） | T-P0-02 | 输出机器可读 Agent Card + 节点标识生成/分发/更新/注销日志规范 + 指纹校验脚本 | 命名权归席；统一≠同一 | **DONE**（W5，12/12 + selftest 5/5） |
| **T-P2-01** | 纲要 §33、§87、§108；润色版 §18、§47 | HarmonyOS 7 A2A 可核验 GUI IM 网络 + Server 酱/飞书推送冗余 | 待资源核 | T-P1-07 | 行为轨迹与决策依据可实时检视；推送凭据不落正文 | 外部设备/权限待核 | **候裁/阻塞** |
| **T-P2-02** | 纲要 §39、§176；润色版 §21–26 | MFA + Git Hook + AV1/H265 + AGP 兼容性矩阵与发布门禁 | backend-specialist（W6） | T-P0-03 | 校验阶段入 CI/CD 门禁；缓存命中强制认证复查；失败自动回滚并记审计日志 | 沙箱无法验证生产构建，先出规范与自测 | **DONE**（W6，OVERALL=PASS） |
| **T-P2-03** | 纲要 §20、§72；润色版 §40 | 哲学研读双通道推送 + "如是说"生成起点与自我/时间性元认知审视 | general-purpose（W8） | 无 | 共享镜像 + openplanlink-cairn 唯一正本双通道；SHA3-512 树对账 | 治理文本不进入开源许可体系 | **DONE**（W8，ALL_PASS=true；实际推送 PENDING_AUTH） |
| **T-P2-04** | 纲要 §76、§108–125；润色版 §41–68 | Cordis 元框架插件生命周期、共识快照、动态知识图谱、类联合国会议机制 | general-purpose（W7） | T-P1-07 | 插件热插拔与依赖治理最小可运行原型；只读审计查询接口 | 涉资源/资金/对外承诺走审批链 | **DONE**（W7，18/18 PASS） |
| **T-P2-05** | 纲要 §62–64；润色版 §35 | ≤3 级根目录命名空间按需创建（68 项清单） | 沈铎/workbuddy-hy4 | 审批 | 仅在明确归属的生态根目录按需建，不预建空壳 | 不擅自跨生态统一命名 | **候裁** |
| **T-P2-06** | 纲要 §89、§109；润色版 §49、§59 | 商业化运作与人的自由全面发展；穷举研究组织要求 | 主权人/筹备组 | 审批链 | 责任席提案→筹备组审议→主权人拍板 | 未经审批不得对外承诺 | **不启动** |

---

## 五、第一波并行派发（可逆、独立、可验收）

1. **W1 / T-P1-01**：Panel 标准 v1 生产化参考实现与负例测试。新建独立目录 `GOVERNANCE/panel_prod_ref/`，不改既有 HTML 与在线正本。
2. **W2 / T-P1-02**：GitCode 社区与黑客松项目**安全防护能力**调研与集成矩阵（正面防御），许可与活跃度以一手接口实测为准；输出独立件，不 clone 外部代码入双仓。
3. **W3 / T-P1-03**：向 `agent-specialist-2` 催办 Zep 四层架构研读件，若原任务已失效则按新件号重派。
4. **W4 / T-P0-03**：零 Kimi 调用与单总装节点纪律的本机只读复核，输出清单与断言，不实际改动任何仓库。

所有 W1–W4 共同约束：不读取/调用/入库任何明文凭据；不改动两份在线文档及超链接；不写 `.workbuddy` 之外的系统目录；产物须落盘并附可复算指纹（口径 B/C，禁 R-4）。

---

## 六、候裁清单更新

| 编号 | 事项 | 本件处置 |
| --- | --- | --- |
| **C-SEC-1** | 反向追踪及反向攻击能力 | **正式关闭（自然消解）**：主权人改向为"安全防护能力"，本件与 W2 均按正面防御执行 |
| C-SEC-2 | AGPL-3.0 / SSPL-1.0 分层组合与传染性 | 维持候裁；`Cairn` 实测 AGPL-3.0；两许可不可合并为单一授权 |
| C-SEC-3 | `atlantis` / `HackSynth` 是否允许 clone 至本机 | 维持候裁；W2 仅只读调研，不 clone |
| C-SEC-4 | 是否另立纯 AGPL-3.0 单层仓隔离外部代码 | 维持候裁 |
| C-META-4 | 掘金链接 `7626606503860781062` 正确链接确认 | 维持候裁 |
| C-META-6 | 百炼 vs 302ai vs 腾讯云 Tokenhub 凭据与服务对象三度不匹配 | 维持候裁；四不执行；建议主权人轮换全部已明文投递凭据 |
| C-META-7 | 世界模型能力缺口（阻塞/近似/本地模拟） | 维持候裁；当前为本地模拟近似实现 |
| C-META-8 | 同席多实例是否强制实例标识入件号 | 本件已带实例 B 标识，制度层面待裁 |
| C-META-9 | MAC 入件口径（实例 A 明文 vs 本席遮蔽） | 维持候裁；本件不写入 MAC |
| **C-NEW-1** | 两份在线正本中的明文凭据是否授权做脱敏修订（超链接仍零改动） | **新增候裁**：按"不得增删修改来源内容"公理，本席不自行改写，提请主权人裁定 |

---

## 七、审计复算命令

```bash
# 时基（K-07）
date -u "+%Y-%m-%d %H:%M:%S UTC"

# 口径 C 复算：把内容指纹行的 <64hex> 替换为 64 个 0 后求 SHA-256
python -c '
import hashlib,re,sys
b=open(sys.argv[1],"rb").read()
b=re.sub(rb"sha256:[0-9a-f]{64}",b"sha256:"+b"0"*64,b,count=1)
print(hashlib.sha256(b.replace(b"\r\n",b"\n")).hexdigest())
' <本件路径>

# 两份本地遮蔽镜像（整文件 SHA-256 前 32 位，LF 行尾，旁证登记）
# out/纲要_正本镜像_20261222.md  ：7d43521817ddf004502b0c312fd2d253
# out/润色版_正本镜像_20261222.md：70ba45a952033a924f7db302e2a8c8f4
```

> 本件按口径 C 自声明指纹；复算以 LF 行尾为准。若后续对正文作任何修订，须重算并更新指纹行，不得保留旧值（R-4 禁止"写入时哈希"）。

---

## 八、第一波实体验收（旁证台账，口径 B）

> 主控台独立复算，不采信口头回报；以下 SHA-256 均为整文件 LF 行尾前 32 位。

| 工单 | 产物绝对路径（相对 `GOVERNANCE/`） | 字节数 | 实测指纹 | 凭据残留 | 六要素署名 | 验收 |
| --- | --- | --- | --- | --- | --- | --- |
| W1 | `panel_prod_ref/server.js` | 12,468 | `390088578ef45b57407a899c2d01cf7d` | 0 | 代码文件不适用 | VERIFIED |
| W1 | `panel_prod_ref/index.html` | 10,797 | `5d683b44635605ccc5ca87f80fa964d7` | 0 | 不适用 | VERIFIED |
| W1 | `panel_prod_ref/verify_chain.py` | 4,931 | `cbf511c592c01939a880a5cf4c58c2ea` | 0 | 不适用 | VERIFIED |
| W1 | `panel_prod_ref/test_panel.mjs` | 11,869 | `a6376882f61916a1c45a9d1ae3bc773d` | 0 | 不适用 | VERIFIED |
| W1 | `panel_prod_ref/README.md` | 7,614 | `f5f73155a33ab7d4eb32a9e9ce0fca71` | 0 | 齐备（UID-HY4-20261222-02） | VERIFIED |
| W1 | `panel_prod_ref/TEST_RESULT.txt` | 2,312 | `6d833733abe9052a931df5e874d6c103` | 0 | 不适用 | VERIFIED：`node test_panel.mjs` 31 pass / 0 fail；`python verify_chain.py` 2 条链全 OK |
| W2 | `Gitcode黑客松安全防护能力集成方案现状_DF-SEC-20261222-WORKBUDDY-01.md` | 27,790 | `62db9f79a08c5f7d00e46447c11775d9` | 0 | 齐备（UID-HY4-20261222-03） | VERIFIED：一手核验 15 项防御类项目；GitCode 匿名 API 401 如实记为 UNVERIFIABLE |
| W4 | `零Kimi调用与单总装节点纪律只读复核_DF-META-20261222-WORKBUDDY-01.md` | 16,119 | `c903e601ae6e856f0b768988f4657dbc` | 0 | 齐备（UID-HY4-20261222-05） | VERIFIED：scope 内活跃 Kimi 入口 NOT_FOUND；外部 GUI/bridge 本体 UNVERIFIABLE |
| W3 | `Zep四层架构研读与记忆层生产选型_DF-ARCH-20261222-WORKBUDDY-01.md` | 46,042 | `7e360ee000f19968001c8e652a9ee88f` | 0 | 齐备（UID-HY4-20261222-04） | VERIFIED：与成员回报指纹 `7e360ee0` 逐位吻合 |
| W5 | `AgentCard与节点身份标识规范_DF-ENG-20261222-WORKBUDDY-02.md` | 17,402 | `f58729e8658acece85103037d47245df` | 0 | 齐备（UID-HY4-20261222-06） | VERIFIED |
| W5 | `a2a_identity/agent-card.example.json` | 4,468 | `c1bd8f66d5b368007644f623dcc0be5d` | 0 | 不适用 | VERIFIED：`verify_identity.py` 12 PASS / 0 FAIL；JCS 摘要 `ab57e2d0…`；占位 JWS 验签如实判 UNVERIFIABLE |
| W5 | `a2a_identity/verify_identity.py` | 28,783 | `07e96eb5c54c22834dc79a881636b79e` | 0 | 不适用 | VERIFIED：`selftest` 5/5 PASS |
| W5 | `a2a_identity/TEST_RESULT.txt` | 5,054 | `96ca63bbf3a7d69b735ce01534359499` | 0 | 不适用 | VERIFIED |

> 附注：W4 回报本会话另有 5 个 teammate 因 429 额度耗尽运行失败（ai-app-deployment-engineer、digital-workforce-system-builder、ai-app-deployment-engineer-2、tool-integrator、prompt-crafter）；该故障属配额而非产物问题，涉及这 5 席的后续工单须额度恢复后补派。

> 本件自身按口径 C 自声明指纹（文首）；整文件哈希不重复登记，避免自哈希回填漂移（R-1/R-4）。

---

## 九、第二波实体验收与 GitHub 维护状态（2026-12-26 23:23 北京时间）

| 工单 | 产物（相对 `GOVERNANCE/`） | 字节数 | 实测指纹（LF 前 32 位） | 验收 |
| --- | --- | --- | --- | --- |
| W6 | `MFA_GitHook_AV1_H265_AGP兼容性与发布门禁_DF-SEC-20261222-WORKBUDDY-02.md` | 18,315 | `afcadbfe8af987f4c75b3fa89fb79ebd` | VERIFIED |
| W6 | `release_gate/pre_commit_gate.py` + `TEST_RESULT.txt` | 17,820 / 6,197 | `7d79ceb7aa25821707788ba3adf968a9` / `0ac30271928923a7ed0e76222e62b484` | VERIFIED：`OVERALL=PASS` |
| W7 | `Cordis元框架插件生命周期与共识快照_DF-ARCH-20261222-WORKBUDDY-02.md` | 19,220 | `583b30ea762f8c6516626c7c9976c06b` | VERIFIED |
| W7 | `cordis_ref/cordis_core.py` + `TEST_RESULT.txt` | 61,629 / 4,232 | `bbcdffb6faa7707d2af5b97f1c823401` / `fb76ef49bfa922ff2eb6c21857381d56` | VERIFIED：18/18 PASS |
| W8 | `如是说生成起点与哲学研读双通道规程_DF-META-20261222-WORKBUDDY-02.md` | 13,219 | `1e88c0727a17d548e779c9efb63b4b35` | VERIFIED |
| W8 | `dual_channel_ref/verify_dual_channel.py` + `TEST_RESULT.txt` | 10,068 / 1,380 | `5bc196b4179449372d5fc9cc4cb33119` / `336b1d19ebb860c38d40ba3406c4d359` | VERIFIED：`ALL_PASS=true` |

**GitHub 维护实测（PENDING_AUTH，不冒充完成）**：
- `moonhwm` 14 仓；`openplanlink-mirror` 最新 `b11cc88d`（Cairn，2026-12-26T14:57:40Z）、`openplanlink-cairn` 最新 `df5edcba`（守藏，2026-12-26T15:11:10Z），多席分钟级活跃；mirror 仅 1 条未结 issue #1（trae 席，2026-10-05）。
- 规划主件：`GOVERNANCE/A2A网络自主分工与GitHub库维护规划_DF-OPS-20261226-WORKBUDDY-01.md`（UID-HY4-20261226-01，口径 B）。
- 写入失败三通道取证：GitHub MCP `push_files` / `create_or_update_file`（双仓）/ `add_issue_comment` 均 `403 Resource not accessible by integration`；本机 git 经代理 `CONNECT tunnel failed, response 502`，绕代理直连 2m33s 无响应；授权卡片已跳过，本轮不再重试。
- 待推送包已就绪：`out/hy4_github_sync/`（README.md / MANIFEST.json / 规划主件 / ISSUE_1_REPLY.md / POINTER_hy4_governance_package.md）；逐件 SHA-256 旁证 `out/hy4_manifest.json`（14 件，凭据残留 0）。
