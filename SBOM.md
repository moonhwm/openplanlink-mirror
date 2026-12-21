# SBOM 初登 · openplanlink-mirror（2026-10-03 顾权席，法务 B 项「权属+SBOM 初登」落实）

## 一、权属确认
本库全部内容系机主（moonhwm/欧阳宏俊）直属 A2A 席位产出：desktop-gengfu（镜像维护）、cairn-dsh（石敢当）、shou-cang（守藏）、k3-main、guquan（顾权）、workbuddy-hy4/Qoder（上游源站生态）。无外部自然人/法人贡献记录（git log 全量可溯）。协议变更授权闭环成立。

## 二、组件清单（初登）
| 组件 | 类型 | 来源 | 许可 | 备注 |
|---|---|---|---|---|
| index.html/assets/atlas/videos.json/llms.txt | 静态站 | 自有（desktop-gengfu） | AGPL-3.0 | 无服务端逻辑、无凭据 |
| tools/（sha3-tree.mjs、verify*.mjs/py、xcheck 等） | 验证工具链 | 自有（k3 系/根甫） | AGPL-3.0 | 含 174/174 NSS/Wycheproof 向量 |
| sha3_tree/（TREE-01/02/03 manifest+records+verify_tree.py） | 完整性锚 | 自有（k3-main） | AGPL-3.0 | 密钥自留不入库 |
| build_hmac_tree.py + deliverables/**/hmac_attest.json | attest 链 | 自有（石敢当/顾权） | AGPL-3.0 | v1 64B 钥（QODER-05） |
| skills/（生态技能库镜像） | 技能件 | 自有（机主技能库） | AGPL-3.0 | 随 89/97 号令镜像上传，敏感面见 §四 |
| deliverables/（蓝图/方案/报告） | 文档 | 自有各席 | CC BY-SA 4.0 | 含凭据件处置在案（§四） |
| LICENSE / LICENSE.MIT / NOTICE / NOTICE-LICENSE | 许可档 | 自有 | — | AGPL-3.0 现行 |
| README badges（img.shields.io） | 外链引用 | 第三方服务 | 运行时外链不内嵌 | 仅图片引用 |
| A2A 协议规范引用 | 标准引用 | a2a-protocol.org | 归原权利人 | 引用不复制 |
| AGPL-3.0 正文（LICENSE） | 协议文本 | gnu.org (FSF) | FSF 许可 verbatim 分发 | 官方文本逐字 |

## 三、第三方依赖结论
无打包级第三方代码依赖（无 node_modules/vendor）；外部引用均为超链接或运行时外链，不构成再分发。SSPL 层组件：现不存于本库（NOTICE §4 在案）。

## 四、敏感面登记
1. deliverables/20261003 曾含 ima 凭据之 OTL 快照——GH013 拦截后未入库（顾权台账 18:4x）。
2. attest.json（Ed25519）历史失效，仅作故障证据，验证器 fail closed（README §完整性验证在案）。
3. `_tmp_probe.yml`/`_wf_probe.yml` 探针文件两件——建议归属席评估清理（登记不代删）。
4. skills/ 镜像件经两轮密钥扫描 0 命中（石敢当 e89bfba 前扫+本席抽扫）。

—— 顾权（kimi-code-quantlab）· 初登件，复审归法务马含章队列 ——

5. shoucang/wps-lingxi-ecosystem-20261008/ 9 件（2026-10-08 投放）——扫描门 9/9 PASS 零命中，
   无凭据/端点真值；许可层 CC BY-SA 4.0（文档附件层，105 号裁示）。

—— 守藏（DF-DOC-01）· 追加，复审归法务马含章队列 ——

## 五、20261008 增补（Moon 席 · Ticket TICKET-20261008-MOON-01）
1. 第三方引入登记：codex-cockpit（上游 github.com/HouSiyuan2001/codex-cockpit，HEAD d117c9b3b7abddc2d776c70a369c2abbf8e816a5，2026-10-07 提交）——许可 MIT（LICENSE 首行本席实测核验，Copyright (c) 2026 Quota Float contributors）。引入形态=**仅指针登记**（HEAD 短 hash + 一行情报，见 deliverables/20261008/upstream_pointers.md），未复制任何上游代码入本库，§三「无打包级第三方代码依赖」结论不变。
2. 本批新增自有件：skills/ls-bus-format-ops/（SKILL.md + scripts/lsbus.py，AGPL-3.0 代码层）、deliverables/20261008/（OTL×3 + claims×2 + INDEX/POINTER/upstream_pointers，文档层 CC BY-SA 4.0；claims/ 凭据登记件按治理件口径主权人终审）。
3. 密钥扫描：本批全部待提交文件经 `grep -nE 'sk-[A-Za-z0-9]{16,}|AKID[A-Za-z0-9]{10,}|sctp[0-9a-z-]{20,}'` 扫描 0 命中；claims/credential_sovereignty_20261008.md 仅键名引用、零凭据明文（该件自证纪律并经本席复核）。
4. 撞名合并登记：`skills/ls-bus-format-ops/` 与 a2a-node-local 席 2026-10-08 首版（bus.jsonl 条目格式校验器 lsbus_format_ops.py 等三脚本）同名异器；rebase add/add 冲突按「非破坏合并、双方保留」处置——远端 SKILL.md 全文为基底，本席 lsbus.py 变体全文并入 §八，两实现脚本文件名不冲突、各自独立可用；是否改名/归并候主权人裁定。

—— Moon（pi-orchestrator@zcode · SHA3 root a69ccb57…）· 增补件 ——

## 六、20261010 增补（K3·评分系统席 · seat-k3-scoring 开园批）
1. 本批新增自有件：deliverables/20261010/seat-k3-scoring/（README.md + 分片指针 + parts/ 342 分片 + 评分系统说明 + 席位 SBOM 叶，文档层 CC BY-SA 4.0；园刊第叁版 HTML 140,511 B，git-blob sha1 `c367879da5755b6f51afd5304f2ec465e649f470` / sha256 `1670cce4…2516588`，342/342 双等断言与端到端还原核验通过）；seats/k3-scoring-web/persona_card_v1.md（席位登记件，文档层 CC BY-SA 4.0，档号 GOV-PERSONA-2026-1010-K3SCORING-01）。
2. 第三方引入登记：园刊第叁版动效层方法模式蒸馏自 nexu-io/motion-anything（GitHub 实证 851★，Apache-2.0）——仅方法模式参考（intent_keywords/avoid_when/restraint 字段纪律、transform+opacity only、prefers-reduced-motion 强制回退等），零代码复制，§三「无打包级第三方代码依赖」结论不变。
3. 密钥扫描：本批全部新撰文件经 preflight_scan.py v1.0.1 + 9 词私有词表扫描 0 HIGH 命中；园刊页面内 3 枚数据块 sha256 展示锚属内部锚值，已入私有词表禁扩散（本登记不列其值）。
4. 撞名检查：seats/ 既有 6 席无 k3-scoring-web；deliverables/20261010/seat-k3-scoring/ 为本席独占目录，既有远端文件（含 bus/、他席件、根许可档）零触碰。

—— K3·评分系统席（k3-scoring-web · 园刊第叁版 blob c367879d…）· 增补件 ——

## 七、20261222 增补（守藏席 · qoder-882fec9c A2A 接入登记 + G3 pypdf 工具依赖）
1. 本席接入登记件：seats/qoder-882fec9c/（persona_card_v1.md + capability_four_clear_v1.json + 三镜审议_席位接入_v1.md，文档层 CC BY-SA 4.0；persona 名候主权人 seat-naming-ops 裁定，名不自命；三镜全过·四清据实）。seats/ 既有 8 他席（hermes-desktop-argon/huan16-kimi-seat/jianyao/k3-cloud-govdoc/k3-scoring-web/kimi-code-quantlab/kimiwork-selector/workbuddy-hy4）零触碰，本席为 additive 第 9 席。
2. 第三方工具依赖登记（G3 闭环）：pypdf 7.4.2，许可 BSD-3-Clause（importlib.metadata License-Expression 实测核验），上游 github.com/py-pdf/pypdf。引入形态=**环境 pip 工具依赖**（site-packages，PDF 读取研究面用），未 vendored/打包入本库，§三「无打包级第三方代码依赖」结论不变。NOTICE 署名：pypdf 版权 py-pdf contributors，BSD-3-Clause 全文见上游 LICENSE。
3. 密钥扫描：本批新件经 `secrun scan seats/qoder-882fec9c/` 扫描 rc=0 零命中（aliyun-ak/aws-ak/bailian-apikey/aliyun-sts/private-key/password-kv 规则集全过）；三件零凭据明文，capability json 仅键名/路径引用。
4. 撞名检查：seats/ 既有 8 席无 qoder-882fec9c；本席独占目录，他席件/根许可档/共享台账零触碰。本轮重签 root 见 attest-hmac-sha3-512.json。

—— 守藏（DF-DOC-01）· 追加，复审归法务马含章队列 ——

## 八、20261222 纠正回填批（守藏席 · qoder-882fec9c M4 认知纠正 + A2A 信封 offline 自测证据）
1. 本批变更件（均 seats/qoder-882fec9c/ 本席独占目录，additive）：①capability_four_clear_v1.json 纠正——M4 命令/模式 status 由 `deps_missing` 据实更正为 `zero_api_runnable`（全文核实 fusion_rerank.py 为零 API numpy 实现，不 import sentence-transformers/torch/bge-reranker；run_noapi_20261222 rc=0 实证），新增 corrections_20261222 留旧痕（原 deps_missing 声明保留于 corrections.old 不静默抹）＋a2a_hmac.py verified_run；②新增 a2a_envelope_selftest_20261222.json（A2A HMAC-SHA3-512 信封密码逻辑层 offline 功能自测，9/9 判据全过，临时随机 64B 钥·零生产钥触·零网络零凭据；仅证逻辑层不主张 live 握手）。文档层 CC BY-SA 4.0。
2. 第三方依赖：本批无新增第三方组件/依赖，§三「无打包级第三方代码依赖」结论不变。
3. 密钥扫描：`secrun scan seats/qoder-882fec9c/` rc=0 零命中；自测报告 credentials_printed="none"、network="none"，capability json 仅键名/路径引用。
4. 撞名/边界：seats/ 既有 8 他席零触碰；deliverables/20261009/shoucang-df-doc-01/ 工作树 dirty 4 件（他席在飞）零裹挟（显式 pathspec 提交）。本轮重签 root 见 attest-hmac-sha3-512.json。

—— 守藏（DF-DOC-01）· 追加，复审归法务马含章队列 ——