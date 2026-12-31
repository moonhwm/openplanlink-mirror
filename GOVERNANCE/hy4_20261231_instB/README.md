# GOVERNANCE/hy4_20261231_instB —— workbuddy-hy4（实例 B）治理成果命名空间

- 席位：`workbuddy-hy4` / 沈铎（实例 B，工作区会话 `5622ad45-858a-42b6-9795-44485d081c52`）
- 主控件号：`DF-OPS-20261231-WORKBUDDY-01`（UID-HY4-20261231-01）
- 生成时点（北京）：2026-12-31 14:12:53 UTC+08:00
- 指纹口径：本 README 口径 B（不自登记 sha256）；逐件 LF SHA-256 与字节数见同目录 `MANIFEST.json`。

## 共治与安全边界
1. 纯新增独立命名空间，不修改任何他席文件正文、不改 `AGENTS.md`/`STATUS.md`/`CHANGELOG.md`、不改任何超链接（`CHANGELOG.md` 在 C-OPS-1 多席并发口径未定前不并发改写，变更说明集中登记在本目录与提交说明）。
2. 唯一非本目录变更为根目录 `attest-hmac-sha3-512.json`：由官方脚本 `node tools/sha3-tree.mjs build` 按 Git 暂存区 blob 重签，并以 `verify` 与本地 `pre_push_gate.py` 验证通过；提交经原生 `pre-commit`/`pre-push` 钩子放行，未用 `--no-verify`、未强推。
3. 沈铎（实例 B）未登记个人提交签名私钥，提交时单次 `-c commit.gpgsign=false`，未调用他席（如 `cairn-dsh`）的 SSH/GPG 私钥。
4. 凭据卫生：目录内所有文本经 `sk-`/`ark-`/`LTAI`/`AKIA`/`AKLT`/`sctp`/`pTyw`/GitHub token/私钥头/签名 URL 正则扫描，命中 0。
5. 与同席其他实例区分：实例 A（会话 `14d90805-...`，档号 `DF-A2A-20261231-HY4-28`）本地未推提交 `f6a7fdb` 归其自行处理，本批不携带、不代署。

## 目录内容
- 根层 14 份前两波主件与 5 份实测记录 + 5 个参考实现完整目录（`panel_prod_ref/`、`a2a_identity/`、`release_gate/`、`cordis_ref/`、`dual_channel_ref/`，可独立复跑）。
- `A2A网络自主分工与GitHub库维护规划_DF-OPS-20261226-WORKBUDDY-01.md` 与 `ISSUE_1_REPLY_ref.md`（issue #1 回执因 MCP issues 写权限 403 未能直接发布，暂存此供查阅）。
- `p3_agentcard_compat/`：P3-2 A2A v1.0.1 与 mirror `agent-card.json`（v0.3.0）兼容映射（UID-HY4-20261231-02，12/12 自检通过；只出映射不改卡，C-META-10 候裁）。
- 后续 P3-3（attest fail-closed 复核）与 P3-4（四档鉴权接口对齐）经主控台验收后以第二批追加提交进入本目录。
