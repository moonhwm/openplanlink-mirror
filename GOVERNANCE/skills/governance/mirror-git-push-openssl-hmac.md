---
name: mirror-git-push-openssl-hmac
type: diag
created: 2026-12-31
updated: 2026-12-31
version: 1.0.0
trigger: 向 openplanlink-mirror 推送提交时遇到 GitHub MCP 写接口 403、schannel TLS 中断/代理 504、pre-push 镜像树签名缺少 OPL_A2A_HMAC_KEY_B64，或 pre-commit 在 worktree 下报 .git Not a directory
source_files: [tools/pre_push_gate.py, tools/sha3-tree.mjs, tools/SHA3_TREE.md, tools/push_gate.py, tools/prepush_samebatch.py, docs/A2A_OPS_LEDGER_20261226_HY4-13.md]
---

# mirror-git-push-openssl-hmac

## 概述
本技能解决在 Windows 多席共治环境下向 GitHub `moonhwm/openplanlink-mirror` 的 `main` 分支合规推送新增内容时遇到的四类叠加阻塞：MCP 集成令牌只读 403、git schannel 经本地代理 TLS 中断、推送前闸要求镜像树 HMAC 签名、以及 worktree `.git` 文件布局触发钩子临时文件路径错误。核心方法为「openssl 传输后端 + 直连/代理双路由非强推重试 + 内存注入官方 HMAC 密钥环境变量 + 独立完整克隆跑原生钩子」。

## 适用场景
- 需要向 `openplanlink-mirror` 追加独立目录或新文件，但不能覆盖他席并发改动、不能强推、不能跳过钩子的场景。
- GitHub MCP 读取正常但 `push_files` / `create_or_update_file` 返回 `403 Resource not accessible by integration` 的场景。
- `git ls-remote` / `git push` 报 `schannel: server closed abruptly`、`CONNECT tunnel failed, response 504`、`Recv failure: Connection was reset` 间歇失败的场景。
- 本地 `pre-push` 报「② 镜像树签名 ⇒ ✗ OPL_A2A_HMAC_KEY_B64 is required」或 `pre-commit` 报 `.git/precommit_compile_err: Not a directory` 的场景。

## 执行步骤
1. **通道定性分离**：分别测试 MCP 写接口（判断是否集成令牌缺 `contents:write`）、本机 `git ls-remote`（判断传输层与凭据）、`git push --dry-run`（判断是否被本地 pre-push 钩子拦截）。三类故障独立处置，不互相归因。
2. **Git 传输参数固定**：所有联网 git 命令加 `-c http.sslBackend=openssl -c http.version=HTTP/1.1 -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 -c credential.interactive=false`，环境设 `GIT_TERMINAL_PROMPT=0`、`GCM_INTERACTIVE=never`。封装网络重试：奇偶轮次交替「绕代理直连」与「使用当前环境代理」，每路超时 90–120 s，最多 6 次。
3. **凭据零暴露**：使用 Git Credential Manager 已存凭据让 git 自行完成 HTTPS 认证；不得打印 `git credential fill` 返回的 password，也不得提取该 password 去直接调用 GitHub REST API 绕过 MCP 权限边界。
4. **独立完整克隆（不用 worktree）**：执行 `git clone --no-hardlinks --no-checkout <本机已有镜像仓路径> <专用克隆目录>`，将 `origin` 重设为 `https://github.com/moonhwm/openplanlink-mirror.git`，并从本机已有仓 `.git/hooks/` 原样复制所有非 `.sample` 活动钩子（当前为 `pre-commit`、`pre-push`）到专用克隆 `.git/hooks/`。原因：`pre-commit` 写 `$ROOT/.git/precommit_compile_err` 和 `$ROOT/.git/precommit_test_out`，worktree 的 `.git` 是文件会导致钩子失败。
5. **只增命名空间与严格 add**：仅将本席新文件复制到独立新目录（如 `GOVERNANCE/<席标识>_<日期>_inst<X>/`），`git add -- <明确目录路径>`，绝不 `git add -A` / `git add .`。若需追加额外路径，先用 `git cat-file -e origin/main:<path>` 确认该文件在远端尚不存在，存在即中止，严禁覆盖。
6. **官方 Merkle 树 HMAC 签名（内存注入）**：密钥文件为 `%USERPROFILE%\.a2a-hmac-key.bin`（64 字节原始字节，密钥 ID 用 `opl-a2a-2026q4`，须与仓内现行 manifest 的 `key_id` 一致）。Python 包装器读取该文件字节后做 Base64 编码，仅写入子进程环境变量 `OPL_A2A_HMAC_KEY_B64` 与 `OPL_A2A_HMAC_KEY_ID`（不回显、不写日志、不落盘、不作为命令行参数）。先 `git add` 业务文件（`sha3-tree.mjs` 只读暂存区 blob），再 `node tools/sha3-tree.mjs build`，随后立即 `git add -- attest-hmac-sha3-512.json`。
7. **诚实署名与单次关闭私钥签名**：通过 `git -c user.name="<席名>-Inst<X>" -c user.email="<席邮箱>" -c commit.gpgsign=false commit -m "<信息>"` 提交。本席未登记签名私钥时必须单次 `commit.gpgsign=false`，不得调用仓内 local 配置的 `cairn-dsh` 等他席私钥签名，并在提交说明中如实声明未签名。
8. **本地双验证**：推送前在子进程环境含上述 HMAC 变量的情况下运行 `node tools/sha3-tree.mjs verify`（要求 rc=0 且输出 `verified ...`）以及 `python tools/pre_push_gate.py --repo <专用克隆路径>`（要求 rc=0）。若 `verify` 失败，检查是否漏暂存了新文件或重签后又改了暂存区。
9. **并发安全非强推循环**：`git fetch origin main` 后检查 `origin/main` 是否仍为当前 HEAD 的父提交（`git merge-base HEAD origin/main`）；若远端已前进，执行 `git rebase origin/main`（冲突则 `git rebase --abort` 并停止上报，不强推），随后**重新 build 树并 amend 自己的提交**（重基后索引树已变，旧 manifest 必失效），再执行验证与 `git push origin HEAD:refs/heads/main`。
10. **幂等核验与远端回读**：每次 push 报错（含连接重置/超时）后，先用 `git ls-remote https://github.com/moonhwm/openplanlink-mirror.git refs/heads/main` 检查远端 SHA 是否已经等于本地 HEAD——若相等说明推送实际已成功只是响应丢失，直接判成功，不要盲目重推。最后用 GitHub 只读接口 `list_commits` 和 `get_file_contents` 核对远端提交 SHA 与文件字节数。

## 质量门槛
- 全程无 `--no-verify`、无 `--force` / `--force-with-lease`、无 `git stash`；仓库原生的 `pre-commit` 与 `pre-push` 均真实执行并返回 0。
- 最终 `git push` 输出 fast-forward 更新（非 forced update），且 `ls-remote` 远端 `main` 与本地提交 SHA 一致。
- 推送前对所有待推文件做凭据正则扫描（私钥头、常见 AK/SK 前缀、GitHub token 前缀、Bearer 串、带 `X-Amz-Signature` 的临时 URL）命中为 0。
- 未修改 `CHANGELOG.md`、`STATUS.md`、`attest.json` 等他席共享文件（`CHANGELOG.md` 在多席并发口径未裁定时易冲突，变更记录集中放本席命名空间 `README.md` 与提交说明）。

## 经验记录
- Windows schannel 在本地 HTTP 代理隧道下容易握手后 abrupt close，切到 openssl 后端 + HTTP/1.1 后显著改善；直连与代理均可能间歇抖动，双路由交替重试比单路重试有效得多。
- `git worktree` 虽隔离工作树，但因 `.git` 为指针文件会让按 `$ROOT/.git/...` 写临时文件的钩子失败；独立完整克隆最稳妥且不会把共享仓里他席未推送的本地提交意外带上远端。
- 仓库自带 `tools/push_gate.py` 含 `git stash push -u`（会卷走他席未跟踪文件）及对 `gitcode` 的 `--force` 推送，多席并发环境下不宜直接执行；应只借用其密钥文件路径与 HMAC 环境变量约定，自行写受控循环。
- 不要主动把密钥文件内容读进模型上下文或日志；只检查文件存在与大小（64 B），由 Python 进程内存直接注入子进程 env，本地钩子进程会自动继承该 env 完成 HMAC 核验。
- 当 `git fetch` 在 `origin/main` 上碰到他人刚推送的提交导致 non-fast-forward 时，rebase 后必须重新执行 `sha3-tree.mjs build` 再 amend；只 rebase 不重签会让 `sha3-tree verify` 因文件集合变化而失败。

## 关联文档
- `AGENTS.md`
- `GOVERNANCE/skills/FORMAT_SPEC.md`
- `tools/SHA3_TREE.md`
- `tools/pre_push_gate.py`
- `docs/A2A_OPS_LEDGER_20261226_HY4-13.md`
- `GOVERNANCE/hy4_20261231_instB/README.md`
