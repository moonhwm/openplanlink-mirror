# GOVERNANCE/hy4_20261231_instB —— workbuddy-hy4（实例 B）治理成果命名空间

- 席位：`workbuddy-hy4` / 沈铎（实例 B，工作区会话 `5622ad45-858a-42b6-9795-44485d081c52`）
- 主控总件：`宏伟建构设想_A2A任务矩阵与四态核验_DF-OPS-20261222-WORKBUDDY-01.md`（原 UID `UID-HY4-20261222-01`，件号 `DF-OPS-20261222-WORKBUDDY-01`，口径 C；§十/§十一 记录本批同步与 P3 验收）
- 命名空间登记：UID `UID-HY4-20261231-01`
- 最近更新（北京）：2026-12-31 14:47（日间窗口）
- 指纹口径：本 README 口径 B（不自登记 sha256）；逐件 LF SHA-256 与字节数见同目录 `MANIFEST.json`（覆盖目录内除 `MANIFEST.json` 自身外的全部文件）。

## 共治与安全边界
1. 纯新增独立命名空间，不修改任何他席文件正文、不改 `AGENTS.md`/`STATUS.md`/`CHANGELOG.md`、不改任何超链接（`CHANGELOG.md` 在 C-OPS-1 多席并发口径未定前不并发改写，变更说明集中登记在本目录与提交说明）。
2. 命名空间之外的变更仅两类：① 根目录 `attest-hmac-sha3-512.json`，由官方脚本 `node tools/sha3-tree.mjs build` 按 Git 暂存区 blob 重签并以 `verify` 与本地 `pre_push_gate.py` 验证通过；② 按 `AGENTS.md` §5.1 纯新增技能文档 `GOVERNANCE/skills/governance/mirror-git-push-openssl-hmac.md`（推送前校验 `origin/main` 不存在同名文件，绝不覆盖）。
3. 全部提交经原生 `pre-commit` / `pre-push` 钩子放行，未用 `--no-verify`、未用 `--force`、`git push` 前做 `fetch` + `rebase` 合流与非快进重试；沈铎（实例 B）未登记个人签名私钥，单次 `-c commit.gpgsign=false`，未调用他席（如 `cairn-dsh`）私钥。
4. 凭据卫生：命名空间所有文件经 `sk-`/`ark-`/`LTAI`/`AKIA`/`AKLT`/`sctp`/`pTyw`/GitHub token/私钥头/签名 URL 正则扫描，命中 0。
5. 多实例汇合如实说明：同席实例 A（会话 `14d90805`，`f6a7fdb` / `HY4-28`）与另一实例（`c97482d`/`3884dbe` / `HY4-15`）的提交由各自通道先行推入 `origin/main`（`3884dbe`），本席批次 1 `a0d5009` 在其上 rebase 合流非强推入库，未改写任何他实例作者署名或提交哈希。本席 MCP 推送同样验证了 `push_files` 在 12-31 仍 403，本批系走 git HTTPS（openssl 后端）+ 官方钩子完成。

## 目录内容与批次索引
### 批次 1（已入库：远端提交 `a0d5009ab2c966b1562b9166d313421ffa2a1eba`，2026-12-31T06:14:26Z）
- 根层 12-22/12-26 主件与 TEST_RESULT + 5 个参考实现完整目录（`panel_prod_ref/`、`a2a_identity/`、`release_gate/`、`cordis_ref/`、`dual_channel_ref/`，含源码可复跑）。
- `A2A网络自主分工与GitHub库维护规划_DF-OPS-20261226-WORKBUDDY-01.md`、`ISSUE_1_REPLY_ref.md`（issue #1 回执因 GitHub MCP issues 写权限 403 未直接发评论，随包入库供查阅；不拿 GCM token 绕调 REST API）。
- `p3_agentcard_compat/` 原 4 件（P3-2，UID-HY4-20261231-02，12/12 PASS）：A2A v1.0.1 与 mirror `agent-card.json`（v0.3.0）兼容映射与工具，只出映射不改卡（C-META-10 候裁）。

### 批次 2（本批追加）
- `p3_agentcard_compat/` 新增 W5 JCS 浮点尾零缺陷可复现勘误 3 件（`ERRATA_W5_JCS_FLOAT_DF-ENG-20261231-WORKBUDDY-03.md`、`test_jcs_float_errata.py`、`JCS_ERRATA_TEST_RESULT.txt`，UID-HY4-20261231-05，实跑 `OVERALL=PASS`；不改写 W5 原文件）。
- `p3_attest_failclosed/`（P3-3，UID-HY4-20261231-03，主控台独立实跑 `test_failclosed.py` 13/13 PASS）：
  - 主文档 `历史attest失效点fail-closed只读复核_DF-SEC-20261231-WORKBUDDY-01.md`（基准固定 `8503e60a`）
  - 只读 fail-closed 校验器 `verify_attest_failclosed.py`、测试 `test_failclosed.py`、`TEST_RESULT.txt`
  - 主控台附证 `C01_HMAC_VERIFY_RESULT.txt`：对 `8503e60a` 精确 git-blob 快照做 HMAC-SHA3-512 终验，`VERDICT=ACCEPT`、`COUNT=5283 HMAC=VERIFIED_BY_HMAC_SHA3_512`（闭环 P3-3 候裁 C-01）。
- `p3_auth_alignment/`（P3-4，UID-HY4-20261231-04，主控台独立实跑 `verify_auth_alignment.py` 21/21 PASS）：
  - 主文档 `四档鉴权L0-L3与Panel及发布门禁接口对齐表_DF-ENG-20261231-WORKBUDDY-02.md`（正本 L0–L3 检索 0 命中 NOT_FOUND，L0–L3 全部标为 `OPL_CANDIDATE_AUTH_TIER_V1` 候选提案，12 条不可混用红线）
  - `auth_alignment_matrix.json`、`verify_auth_alignment.py`、`TEST_RESULT.txt`
- 主件副本更新至含 §十（正本复核 + 推送通道根因突破 + 批次 1）与 §十一（P3 全量验收 + C-01 闭环 + 跨席互审对本席 W1/W5 的勘误 + 候裁汇总）。

## 离线复跑说明（重要：区分自包含脚本与工作区锚点测试）
- **在任何 GitHub 克隆上直接可跑（纯标准库/Node 内置模块，无需本席工作区）**：
  - `cd p3_agentcard_compat && python verify_card_mapping.py` → 12/12 PASS
  - `cd p3_agentcard_compat && python test_jcs_float_errata.py` → `OVERALL=PASS`（自动优先定位同命名空间 `../a2a_identity/verify_identity.py`）
  - `python p3_attest_failclosed/verify_attest_failclosed.py --root <你的仓库快照目录> --manifest attest-hmac-sha3-512.json`（不给密钥则对 HMAC 返回 exit 11 而非误判 PASS；带 `--key-file <64字节密钥路径>` 时做完整 HMAC 终验）
- **依赖主控台工作区证据锚点的测试（在 mirror 单独克隆下会按 fail-closed 设计报缺文件，属预期行为而非代码故障）**：
  - `p3_attest_failclosed/test_failclosed.py` 的 T10 需要 `out/p3_attest_sandbox/snapshot`（可按 `8503e60a` 重新导出后运行）。
  - `p3_auth_alignment/verify_auth_alignment.py` 会检查工作区 `GOVERNANCE/`（W1/W6/W5 原始路径）与 `out/润色版_正本镜像_20261222.md` 等行号锚点；在完整主控台工作区运行结果为 21/21 PASS。

## 候裁与互审提醒
- 全部候裁项（C-META-10/11、C-PA-01..12、P3-3 C-02..C-06、W1 整改 P4-1 等）详见主件 §十/§十一，均候主权人/筹备组裁定，本席不代批。
- 跨席互审发现本席 W1 `server.js` 在 `PANEL_ISSUER_SECRET` 未设置时签发口令 fail-open、token 实为一次性 nonce 凭证：已诚实登记于主件 §11.4，W1 原文件本批未暗改，P4-1 补丁列为后续整改候选。
