# 历史 attest 失效点 fail-closed 只读复核（工单 P3-3）

## 〇、六要素署名与口径声明

| 要素 | 值 |
|---|---|
| 席位 | `workbuddy-hy4`（实例 B，会话 `5622ad45-858a-42b6-9795-44485d081c52`） |
| 执笔 | 实际子代理 `p3-3-attest-audit`（受 `workbuddy-hy4` 实例 B 委派执笔本件，不代任何他席署名） |
| 唯一标识符 | `UID-HY4-20261231-03` |
| 件号 | `DF-SEC-20261231-WORKBUDDY-01` |
| 时点 | `2026-12-31T14:26:03+08:00`（落盘前由 Python 实测 `datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=8)))` 换算；本机系统时区为 UTC，故显式以 `+08:00` 偏移计北京时间；离线复算与测试实跑窗口为 `2026-12-31T13:5x` 至 `14:25`（UTC+8）） |
| 指纹（口径 B） | **本文件不写自身 sha256（禁 R-4 自指）**；本件 LF sha256 与字节数由回执交主控台旁证登记。同目录其余三件 LF sha256 见 §五旁证表 |

**只读与安全红线（B-01）遵守声明**：本次复核全程只读，未在共享仓库 `C:/Users/欧阳宏俊/openplanlink-mirror` 内执行 commit/checkout/push/改文件；未修改任何 WPS 在线文档或超链接；未调用 Kimi；未派生子代理；未做反向攻击、未伪造签名、未私造或读取他席私钥文件（审计脚本与校验器均不读取本机 `~/.a2a-hmac-key.bin`；测试用 HMAC 密钥仅为测试进程内临时随机生成的合成夹具密钥，测完即弃，用于自建临时目录夹具，不冒签任何真实席位或重签真实清单）。仓内代码副本与清单均经 `git archive` / `git show` / `git cat-file` 只读导出到独立沙箱 `WS/out/p3_attest_sandbox/` 后分析；测试夹具全部建于系统临时目录并自动清理。

---

## 一、审计范围、固定基准与关键域区分

### 1.1 固定基准与取数时点

- **固定复核基准 commit**：`8503e60a6b78ea2b5fbc57754f37c89baabc55f6`
  - git tree 对象（SHA-1）：`ebb0af3b9a5085e760df732a664cc28ec45bed26`
  - author date：`2026-12-26T23:25:43+08:00`；committer date：`2026-12-26T23:33:01+08:00`（UTC `15:33:01Z`）
  - Git 提交签名状态：`%G? = N`（未签名），`git verify-commit 8503e60a` 退出码 1（实测）。
- 复核开始时该提交即本地 `origin/main` 尖端；**收尾复核时本地 `origin/main` 引用已前进至 `a0d5009ab2c966b1562b9166d313421ffa2a1eba`**（时点 `2026-12-31T14:26:03+08:00`）。按主控台指示，本件所有结论固定针对 `8503e60a` 的不可变 tree/blob 对象（经 commit SHA 寻址，不受分支引用移动影响），**不对新尖端 `a0d5009a` 背书**。
- 沙箱导出说明：`git archive origin/main | tar -x` 导出 5284 个文件；因共享仓库本地配置 `core.autocrlf=true`（`core.eol` 未设），**`git archive` 导出时将文本文件 LF 转为 CRLF**——实测导出快照中有 **4296 个文件的字节与 git blob 原始字节不同**（差异均为 `\n` → `\r\n`）。因此：
  1. 树/内容复算一律以 `git ls-tree -r -z <commit>` + `git cat-file --batch` 取出的**原始 git blob 字节**为准；
  2. 磁盘快照核验（含本件校验器对导出快照目录的核验）严格按磁盘原始字节比对，绝不静默 CRLF 救回；
  3. 这一实测直接证明：在 Windows `autocrlf=true` 机器上读工作树字节建树的脚本（如 `cd_attest.py`）会与基于 git index blob 的 `sha3-tree.mjs` 得到不同根。

### 1.2 仓库中并存的三套「SHA3-512 树 / attest」算法域（严禁混算）

| 域 | 代表文件 / schema | 叶定义 | 父节点定义 | 叶序 | 输入与排除集 |
|---|---|---|---|---|---|
| **A. 规范内容树**（`tools/SHA3_TREE.md`、`tools/sha3-tree.mjs`、`tools/verify_opl_tree.py`，`opl-hmac-sha3-512-tree/1`） | `attest-hmac-sha3-512.json`（本域受管主清单） | `SHA3-512(0x00 ‖ u32be(路径字节长) ‖ path_utf8 ‖ u64be(size) ‖ sha3_512(content))` | `SHA3-512(0x01 ‖ L ‖ R)`，奇数复制右项 | UTF-8 字节字典序（严格递增、禁重复） | git 暂存区/树 blob 原始字节；排除清单自身；跳过 mode `160000` gitlink；拒绝 `120000` 符号链接等非 100644/100755 模式（`sha3-tree.mjs:267-274`） |
| **B. CD 构建器变体**（`tools/cd_attest.py`，同标 `opl-hmac-sha3-512-tree/1`） | 运行期 `attest-cd.json`（不入库）及 `STATUS.md`、`status/index.html` | 叶/父公式同 A | 同 A | **`sorted(root_dir.rglob("*"))` 的 Path 分段排序**（Windows 下大小写不敏感、分段比较与全路径字节序不同，实测非 UTF-8 全路径序） | 工作树 `rglob`（含未跟踪文件、跟随符号链接、受 CRLF 影响）；排除目录 `.git/node_modules/__pycache__/.venv` 与文件名 `attest-cd.json/STATUS.md`——**不排除 `attest-hmac-sha3-512.json`、`attest.json` 和自定义 `--out`/`status/index.html`**（`cd_attest.py:34-35,80-88`） |
| **C. 早期 `opl-attest/1` 树**（`tools/verify.mjs`） | `attest.json`（15 文件，2026-09-28 时间戳，随孤立根提交 `ecb1f315` 于 2026-10-08 并入） | 声明的 `files[path]` 摘要本身（`verify.mjs` **不重算文件内容哈希、不读磁盘/树文件**）；父拼接**无 `0x01` 域分隔符**，叶摘要内不绑路径与长度 | `SHA3-512(bytes.fromhex(left_hex + right_hex))` | JS 字符串 `<` 比较（UTF-16 码元序，非 UTF-8 字节序；对 U+E000 与 U+10000 等非 BMP 边界顺序不同，`verify.mjs:38`） | 签名载荷 `JSON.stringify({ts, merkle_root, file_count})`（`verify.mjs:51`）；`sig_alg` 标称 `ed25519+sha3-512`，但 Ed25519 原生内部预哈希为 SHA-512（`crypto.verify(null, …)` 即纯 Ed25519，标签名不副实） |

另有 `deliverables/20261008/seat-cairn/tools/verify_hub_merkle.py:14-17,52-70` 与 `DF-SHA3-20261008-CAIRN-01.otl` §〇 所述 `merkle.cjs` 口径：`叶 = SHA3-512(CRLF→LF(content))`（不绑路径/长度、无 `0x00` 前缀、父无 `0x01` 前缀）。该 OTL 文档声称此口径「**与仓内 `attest-hmac-sha3-512.json` 同源**」——经字节契约核对，该声称 **REFUTED（不成立）**：`attest-hmac-sha3-512.json` 实际是域 A（`0x00`/`0x01` 域分隔、绑路径与 size、原始 blob 字节），与 `merkle.cjs` 完全不同源。

---

## 二、失效点清单（逐条四态结论 + 行号证据 + 触发条件 + 影响面 + 历史实证）

**四态口径说明**（用于「失效假设」复核）：
- `VERIFIED`：该失效/fail-open 假设经代码与沙箱实测证实成立（或某对象失效状态被证实）；
- `REFUTED`：待证假设被取证推翻（对应分支实际 fail-closed 或声明属实）；
- `UNVERIFIABLE`：离线证据不足，缺外部状态（如密钥、远端 Actions 实时状态）无法闭环；
- `NOT_FOUND`：声明或审计对象引用的文件/钩子在指定位置不存在。

### F-01 `attest_selfcheck.py`：MAC 声明存在但无密钥时 SKIP-as-PASS，退出码 0
- **四态结论**：`VERIFIED`（已实测复现）。
- **证据锚点**：`tools/attest_selfcheck.py:108-131`（有 MAC 无密钥记 `("SKIP", …)`，行 120；无 MAC 也记 SKIP，行 131），`169-182`：
  ```python
  verdict = "PASS" if not hard and mac_result[0] != "FAIL" else "FAIL"   # SKIP 也满足 != "FAIL"
  if mac_result[0] == "SKIP" and verdict == "PASS":
      verdict = "PASS(未签名件)"
  return 0 if verdict.startswith("PASS") else 1
  ```
  规范 `tools/spec/spec-attest_selfcheck.md:13,21` 明文把「无密钥 MAC SKIP 并输出 PASS(未签名件)」列为不变量，属**制度性 fail-open**。
- **触发条件**：运行 `attest_selfcheck.py <清单>` 且未提供可用 64 字节密钥（无论清单是否含 HMAC）。
- **影响面**：任何凭其退出码或 `VERDICT=PASS` 前缀放行的脚本/人工审查会把「从未验签」当成「验签通过」。实测对真实 `attest-hmac-sha3-512.json`（显式传不存在的 `--key-file` 避免读宿主密钥）输出 `VERDICT=PASS(未签名件)`、退出码 **0**。
- **历史是否已发生**：代码与规范在 `ecb1f315` 起入库即存在；CI（`ci-verify.yml`）当前未调用它（故未在 CI 内触发放行），但其文档用法（文件头 16-19 行）直接面向人工/脚本校验场景。

### F-02 `attest_selfcheck.py`：L4 落盘非默认开启，L1-L3 纯声明自洽被误作「与仓库同批」；CRLF 兜底与路径拼接风险
- **四态结论**：`VERIFIED`。
- **证据锚点**：`tools/attest_selfcheck.py:62`（`--verify-disk` 默认 False），`137-157`（L4 仅在显式开启时运行）；`141` `fp = base / f["path"]`（未做 `normalize_path` 或根目录遏制，`..` 可越界、`exists()`/`read_bytes()` 跟随符号链接）；`148-150` CRLF 归一化兜底把「磁盘被改成 CRLF」判为「CRLF 救回」非失败；`88` `int(f["size"])` 把字符串/布尔强转为整数（`"123"`、`True→1` 均可在 L2 蒙混类型）；`42` `bytes.fromhex` 接受大写 hex（L2 叶计算可过，而 L4 行 146 又按小写字符串比较，两档口径不一致）；`76` `d.get("files") or []` 对非列表类型不设防，`86` 迭代到字符串键时 `90` `f.get("path")` 抛未捕获 `AttributeError`（实测对 `attest.json` 崩溃退出 1——此为**检测器自身异常**，退出码非零但非清洁判定，不能反推目标正常）。
- **触发条件**：仅跑默认 L1-L3 校验并据此声明「证明件与提交一致」；或开启 `--verify-disk` 时遭遇 CRLF/路径/类型边界。
- **影响面**：同路径换内容而清单未重签的提交可通过 L1-L3。实证：历史提交 `976ab7cc` 清单 L1/L2/L3 全 PASS，但与自身提交树相比有 1 个文件内容不符（详见 §三历史复现）。
- **历史是否已发生**：是。`976ab7cc`（2026-10-06）正是 L3 自洽、落盘/提交树内容不符的实例。

### F-03 `ci-verify.yml` 树验证「文件不存在即跳过」+ `verify_opl_tree.py` 不验 HMAC、只查暂存区
- **四态结论**：`VERIFIED`。
- **证据锚点**：
  - `.github/workflows/ci-verify.yml:35-41`：
    ```sh
    if [ -f attest-hmac-sha3-512.json ]; then
      python tools/verify_opl_tree.py attest-hmac-sha3-512.json
    else
      echo "（无 manifest，跳过树验证）"
    fi
    ```
    删除或重命名清单即绿色跳过（行 43-44 随后无条件打印「发布门禁放行」）。
  - `tools/verify_opl_tree.py:86-87,272-280`：读 `git ls-files --stage --cached`（**暂存区 index**，非 `HEAD` 提交树，也不查工作树未暂存改动）；`288-290` 明确输出 `AUTHENTICATION=NOT_VERIFIED` / `VERDICT=MERKLE_ONLY_PASS`（HMAC 从不验证）；完全不检查 `attest.json`。
- **触发条件**：清单被删（CI 跳过）；或本地在暂存区构造一致状态后由他人以 CI 式结论背书提交/工作树；或清单 HMAC 被替换为任意 128 位小写 hex（`verify_opl_tree.py` 只查 HMAC 格式不验真伪，`233-238` 查格式、`284` 只比根）。
- **影响面**：`ci-verify.yml` 绿钩 ≠ 树已认证（HMAC 未验）≠ `attest.json` 有效；若 HMAC 密钥泄露或清单被无钥篡改，`verify_opl_tree.py` 照样 `MERKLE_ONLY_PASS`（它把根重算限制在「无钥」前提，防的是内容意外漂移，不防持写权限者同时改内容+清单——这是**威胁模型边界**而非代码崩溃，必须明示）。
- **历史是否已发生**：清单在 main 上自 `ecb1f315` 起存在，「删除清单跳过」分支未见近期触发记录（离线未查 GitHub Actions 全量历史，标为触发条件存在）；「绿钩但 HMAC 未验」则**每次 CI 运行都在发生**（代码路径必走 `NOT_VERIFIED`）。`976ab7cc` CI 红门（见 F-16）证明内容不一致时 `verify_opl_tree.py` 能拦下，未发生该分支 fail-open。

### F-04 统一 pre-push 钩子的提交签名门为默认 advisory（与头注释「不可绕过」矛盾），且 main 已有未签名提交
- **四态结论**：`VERIFIED`。
- **证据锚点**：`.githooks/pre-push:13` 注释声称「① 不可绕过」，但 `35-59`：
  ```sh
  if [ "$SIG_OK" != "1" ]; then
    audit "SIGNATURE-NOT-VERIFIED" "advisory pending remediation deadline=2026-11-05"
    if [ "${OPL_ENFORCE_LEGACY_GATE:-0}" = "1" ]; then
      exit 1
    fi
  fi
  ```
  未设 `OPL_ENFORCE_LEGACY_GATE=1`（默认 `0`）时，签名校验失败或 `tools/hooks/pre-push` 缺失（`45-48`）仅写本地 `.git/hook-audit.log` 后**继续放行**。且整个 pre-push 链（`.githooks/pre-push` 与 `tools/hooks/pre-push`）**不校验 `attest-hmac-sha3-512.json` 与推送提交是否同批，也不运行 `attest_selfcheck.py` / `prepush_samebatch.py`**（grep 实测 `.github`、`.githooks` 中无任何调用者）。
- **触发条件**：默认环境变量未开启强制即绕过提交签名门；或直接 `git push`（绕过 `push_gate` 的重签）。
- **影响面**：`SIGNING.md:1-8` 宣称的「入库提交须携带提交签名、钩子校验签名者身份」在主推送链上未强制执行。
- **历史是否已发生**：**是，已实证**。`origin/main` 固定基准尖端 `8503e60a` 本身即未签名（`%G? = N`，`verify-commit` 退出 1）；近 25 条内另有 `f956d448`、`cf223b41`、`60ec1aef` 均为 `N`。过渡整改期截止 `2026-11-05` 已过（复核时点 `2026-12-31`），强制开关仍未默认开启。相邻分支对比：`b11cc88d` 签名 `G`（验证通过），说明并非本地验签配置全坏，而是门默认不拦。

### F-05 `tools/hooks/pre-push` 只滤 `%G? == N`，坏签名/缺钥/过期/撤销及非信任签名者均漏检
- **四态结论**：`VERIFIED`（代码逻辑确定；具体绕过效果取决于本机 `gpg` 配置，触发条件明确）。
- **证据锚点**：`tools/hooks/pre-push:13` `ALLOWED=…` 赋值后全文未使用；`17-26`：
  ```sh
  local_head="$(git rev-parse HEAD)"
  remote_head="$(git rev-parse refs/remotes/origin/main 2>/dev/null || echo '')"
  …
  unsigned=$(git log "$range" --format='%H %G?' | grep ' N$' || true)
  ```
  Git `%G?` 除 `N` 外还有 `B`（坏签名）、`E`（无法验签/缺钥）、`U`（签名有效但信任链不足）、`X/Y/R`（过期/密钥过期/撤销）——**全都不匹配 `' N$'`**。
- **触发条件**：提交带伪造/损坏签名（`B`）、签名者公钥未导入本地 keyring（`E`）、或签名者非 `allowedSignersFile` 授权者；或推送非 `HEAD` 引用（范围固定用 `HEAD` 而非 pre-push stdin 的 `<local_sha>`）；或 `refs/remotes/origin/main` 不存在时 `range="$local_head"` 改为全历史扫描（行 20-21，行为极端反转）。
- **影响面**：「双重校验」中的签名真实性/身份绑定形同虚设（即便开启 F-04 的强制开关仍漏 `B/E/U`）。
- **历史是否已发生**：未见 `B/E` 进入 main 的证据（近期非 `G` 即 `N`）；但 `N` 漏拦已由 F-04 实证发生。

### F-06 `prepush_samebatch.py` 找不到清单即 `return 0`，且读工作树清单比对 HEAD 树、缺 L2 叶重算
- **四态结论**：`VERIFIED`。
- **证据锚点**：`tools/prepush_samebatch.py:70-75`：
  ```python
  if not mp.exists():
      print("★ 未找到 %s（本仓无该证明件，跳过守卫）" % a.manifest)
      return 0
  d = json.loads(mp.read_text(encoding="utf-8"))
  files = {f["path"]: f for f in d.get("files", [])}
  ```
  其余锚点：`77` `git ls-tree -r --name-only <rev>` 默认含 gitlink 路径且未按 blob 类型过滤；`75` 字典推导静默去重重复 path；`116-118` 仅用 `files.values()`（清单书写顺序而非 UTF-8 规范排序）自举根，且**从不由 `(path,size,content_sha3_512)` 重算 `leaf_sha3_512`**（即缺 L2——若攻击者伪造与内容不对应的合法叶集再自举根，可使内容哈希与叶哈希脱钩而两项检查同过）；`38` `IGNORE_EXTRA` 固定常量而 `--manifest` 可另指路径。
- **触发条件**：清单文件在工作树被删/移走 -> 退出 0；或工作树有未提交的已改清单而 HEAD 内清单过期 -> 用工作树清单给 HEAD 背书，随后推的是 HEAD 旧清单。
- **影响面**：预推「同批守卫」可被工作树状态欺骗，且未接入任何钩子/CI（grep 无调用者），只能当手动辅助工具。
- **历史是否已发生**：其文件头 `5-6` 行自陈「轮 21 本席绕过 push_gate 直接推送，致 attest 与所推树不同批，CI 树验证变红」——绕过门禁导致的历史失效已有作者自陈记录（具体提交未在文中列 SHA，记为作者自陈证据，区别于独立复算证据）。

### F-07 `pre_push_gate.py` 镜像树检查以文件存在为前提且字符串匹配，演练闸默认只告警
- **四态结论**：`VERIFIED`（部分条件分支）。
- **证据锚点**：`tools/pre_push_gate.py:42-47`（仅当 `(repo/"tools"/"sha3-tree.mjs").exists()` 才查树；行 45 `ok = rc == 0 and ("VERIFIED" in up or "OK" in up …)` 依赖输出子串——`sha3-tree.mjs:415` 实际输出小写 `verified <name> (<n> files)`，`up` 含 `VERIFIED` 故当前可通过，但工具本身**不检查 HEAD 未推送提交树与清单是否同批**，因为 `sha3-tree.mjs verify` 只比对暂存区）；`93-102` drills 默认告警模式不阻断；且该脚本未被 `.githooks/pre-push` 调用。
- **触发条件**：推送方不安装/不运行 `pre_push_gate.py`，或运行环境里删除/替换 `tools/sha3-tree.mjs`；暂存区签名后又有未暂存改动或新提交未入暂存。
- **影响面**：手工单跑 `pre_push_gate.py` 的用户得到「镜像树签名 ✓」，但该结论只覆盖暂存区与暂存清单，不覆盖最终待推 commit tree。
- **历史是否已发生**：`DF-ATTEST-20261006` 与 `prepush_samebatch.py:5-6` 均证实绕过 `push_gate` 直推导致不同批入库多次发生（见 F-16 实测）。

### F-08 `.githooks/pre-push` 凭据门 `SKIP_CREDENTIAL_GATE=1` 环境变量一键绕过（附带项）
- **四态结论**：`VERIFIED`（设计明示的逃生阀，非秘密后门，但影响「fail-closed」宣称的完备性）。
- **证据锚点**：`.githooks/pre-push:110-120`（`SKIP_CREDENTIAL_GATE=1` -> 打印绕过横幅、写审计日志、`exit 0`）。正面确认：凭据扫描器缺失（`92-95`）与 Python 缺失（`75-78`）为 **fail-closed**（`exit 1`），无凭据可扫（`IDX=0`）在 `163-167` 放行。
- **触发条件 / 影响面**：本地推送环境可设置该环境变量跳过全部 blob 密钥扫描；有留痕但阻断力为 0。
- **历史是否已发生**：本地审计日志 `.git/hook-audit.log` 不入库，离线不可确证是否被触发（`UNVERIFIABLE` 历史触发次数）。

### F-09 `preflight.py` 多项检查缺脚本即 SKIP 且不影响 `allok`，最终仍 `VERDICT=PASS` 退出 0
- **四态结论**：`VERIFIED`（代码实证）。
- **证据锚点**：`tools/preflight.py:154-158`：
  ```python
  if ok is None:
      mark = "SKIP"
  else:
      mark = "PASS" if ok else "FAIL"
      allok = allok and ok      # SKIP 分支不更新 allok
  ```
  SKIP 来源：`73-74`（缺 `cairn_ledger.py`）、`92-94`（缺 `probe_mcp.mjs`）、`122-123`（缺 `eff_report.py`）。另外 `56-68` `check_cd_attest` 只断言 `file_count == len(files)`（连根都不重算、也不与 HEAD 比对）；`84-88` `check_upload` 用 `"一致" in out` 子串判定且不检查 `push_reconcile.py` 退出码（与 F-13 叠加放大）。
- **触发条件**：在缺少上述本机外部脚本的环境（如干净 CI runner 或其他机器）运行 `preflight.py`。
- **影响面**：预检 7 项中 3 项未跑、CD 证明只验数量自洽，仍打出 `VERDICT=PASS` 并退出 0。
- **历史是否已发生**：代码自 `ecb1f315` 起如此；历史执行日志未入库可逐次核对（触发次数 `UNVERIFIABLE`，逻辑缺陷 `VERIFIED`）。

### F-10 `cd_attest.py` 根目录不存在/空集时输出空根清单并退出 0（违反自身 spec）；密钥 hex 非法静默降级未签名
- **四态结论**：`VERIFIED`（沙箱实测）。
- **证据锚点**：`tools/cd_attest.py:48-56`（空叶集 `merkle_root([])` 返回 `""` 而非报错）、`80-97`（`rglob` 对不存在目录产出空迭代）、`103-110`（`env_val` 非 hex 时 `except ValueError: key = None` 并回落本地默认 key-file）、`129,138`（无钥时 `mac_algorithm=None, hmac_sha3_512=None`）、`216-217`（`main()` 无 `sys.exit` 非零路径）。
  - 规范自相矛盾：`tools/spec/spec-cd_attest.md:18` 写「根目录不存在 → 退出码 2」，`:19` 又写「`--key-env` 值非 hex → 回落为「未签名」而非报错」；后者直接违背 `tools/SHA3_TREE.md:28`「密钥缺失…均 fail closed，禁止降级」。
  - 默认密钥文件陷阱：`:73` 默认 `--key-file` 指向个人路径 `C:\Users\欧阳宏俊\.a2a-hmac-key.bin`；沙箱测试只传无效/不存在的 `--key-env` 而未覆盖 `--key-file` 时，`cd_attest.py` **自动读取了宿主该机文件并产出 HMAC**（测试日志中的 MAC 非空即证）。这说明 CI/他人机器上「有钥/无钥」取决于宿主环境残留，不可预期。
- **触发条件**：`--root` 指错目录 -> 空清单 exit 0；`OPL_TREE_KEY` 粘贴多一个换行/非 hex 字符 -> 静默未签名（或意外改用本机残留默认密钥文件签名）。
- **影响面**：空树（根 `""`）或降级未签名的证明被当作正常 CD 交付证明；密钥来源不可预期（信任域混淆）。本件校验器对此类输入分别以退出码 5（`file_count=0`/空根格式）与 11（MAC 为 null）拒绝。
- **历史是否已发生**：空根触发未见生产证据（CI `--root .` 非空），但「依赖默认 key-file 回落」在每次非 CI 本机运行中均为默认路径。

### F-11 `cd_attest.py` 与 `sha3-tree.mjs` 同 schema 不同树（排序、CRLF、排除集、自包含旧 HTML 混入）
- **四态结论**：`VERIFIED`。
- **证据锚点**：`tools/cd_attest.py:3` 自称与 `SHA3_TREE.md`「字节契约一致」，但 `34-35` 排除集不含 `status/index.html` 与 `attest-hmac-sha3-512.json`；`80` 用 Path 排序；`92` 读工作树字节；`86` 只按固定字符串排除 `attest-cd.json/STATUS.md`（若 `--out` 或 `--status` 改成别的仓库内文件名，下一轮构建会把它自己纳入叶集！）。CI 调用 `.github/workflows/cd-attest.yml:50-53` 固定 `--html status/index.html`，而 `status/index.html` 是被 git 跟踪的（`ci` checkout 自带旧版）且不在排除集中——**每次 CD 构建的叶集都混入上一次提交的旧 `status/index.html`（其中嵌着旧 root）**，故根随构建次数迭代变化，无法从纯源文件独立重现。
- **触发条件**：对同一 git 提交分别用 `cd_attest.py` 与 `sha3-tree.mjs` 建树；或 Windows `autocrlf=true` 工作树上跑 `cd_attest.py`。
- **影响面**：`STATUS.md` 声明的根与 `attest-hmac-sha3-512.json` 声明的根永远对不上（即使文件数碰巧相同），`STATUS.md:11` 指引的核验命令也核的是另一棵树。
- **历史是否已发生**：**是，已实测**。① 在导出快照上实跑 `cd_attest.py` 得 `file_count=5274`、根 `1452f3b3…`，条目序列**非 UTF-8 字节序**；② `8503e60a` 内 `STATUS.md` 声明根 `050d027e…`、文件数 1848，而 `STATUS.md` 自称对应的提交 `854ab1bd` 中 `attest-hmac-sha3-512.json` 的根为 `29da53ca…`、文件数同为 1848——**同一文件数但根不同，且在其自称的源提交上就已不一致**。

### F-12 `STATUS.md` 在 main 上长期陈旧且文案误导，CD 只写 `status` 分支
- **四态结论**：`VERIFIED`。
- **证据锚点**：`STATUS.md:3-11`（生成时刻 `2026-10-05T19:26:50.427Z`、提交 `854ab1bd…`、文件数 1848、文案「本页由 CD 工作流在每次 `main` 推送后自动重生成」「可经 `tools/verify_opl_tree.py` 复算」）；`.github/workflows/cd-attest.yml:128-137`（明确「CD 自本版起只写 `status` 分支，不再回写 `main`」）。历史佐证：`deliverables/20261006/seat-cairn/led_570_cd_status_branch.led` 记录了这一架构切换。
- **影响面**：读者按 main 根目录 `STATUS.md` 会拿到约 3 个月前（1848 文件 vs 当前 5283 内容 blob）的状态，且按其指引运行 `verify_opl_tree.py` 核的是 git 暂存区 `attest-hmac-sha3-512.json` 而非 `STATUS.md` 的数值。
- **历史是否已发生**：是，当前固定基准 `8503e60a` 上即处于陈旧状态（但 `status` 分支上的 CD 状态由独立分支维护，不能把 main 陈旧等同于 `status` 分支当前值——后者未在本次离线快照内，不妄断）。

### F-13 `push_gate.py` 提交失败不检返回码、双推非原子且对 gitcode `--force`、自动 stash 不恢复
- **四态结论**：`VERIFIED`（代码路径实证）。
- **证据锚点**：`tools/push_gate.py:38-40`（脏工作区自动 `git stash push -u`，全文无 `stash pop`）；`56-61`（`git commit -m "push-gate: re-sign tree"` 未检查 `r.returncode`）；`63-67`（`r1 = push origin main`，`push gitcode main --force` 返回值被丢弃，`ok = r1.returncode == 0`）。
- **触发条件**：重签后 `git commit` 因钩子拒绝/无变更/签名配置缺失失败；或 `gitcode` 推送失败而 `origin` 成功；或在非 `main` 分支/detached HEAD 上运行（`git rebase` 作用于当前 HEAD，而 `git push origin main` 推的是本地 `main` 分支引用，两者可能不是同一提交！）。
- **影响面**：漏推重签提交或推送未更新树的分支引用；`gitcode` 被强制推送（违反仓内「禁 force」共识，`cd-attest.yml:9`）且结果不计入成败；开发者未提交工作被藏进 stash 后留在 stash 列表。
- **历史是否已发生**：历史 `push-gate: re-sign tree (auto)` 提交多次出现（`git log` 实测如 `6bce09f6`、`81f53fbc`），说明该路径在役；`push_gate.py` 与 `push_reconcile.py` 的存在本身即源于分叉/部分推送问题（`push_reconcile.py:3-8` 文档自陈「一个成功、另一个被拒→双端不一致」）。

### F-14 `push_reconcile.py --merge --apply` 冲突取远端版后不重新签树即推送，且推送失败最终仍 `return 0`
- **四态结论**：`VERIFIED`（静态代码路径明确）。
- **证据锚点**：`tools/push_reconcile.py:148-155`（`attest-hmac-sha3-512.json` 冲突用 `git checkout --theirs` 取远端版后提交 merge，仅打印「随后应由 push_gate 重签覆盖」）；`161-165`（若传 `--apply`，紧接着在同一进程内 `git push <remote> HEAD:main`，**中间没有任何重签步骤**）；`178-189`（`lagging` 补推失败仅打印「失败」，`186-188` 复核打印「仍不一致」后，行 **189 无条件 `return 0`**）。
- **触发条件**：执行 `python tools/push_reconcile.py --merge --apply` 且 manifest 发生冲突；或 `--apply` 补推因网络/权限/非快进被拒。
- **影响面**：脚本退出码 0 谎报成功；更甚者把远端旧清单直接盖到合并树上推入 main，人为制造「清单与提交树不同批」（正是 CI 树验证失败的标准成因），若 `--apply` 自动推送成功，远端 main 立即变红。`preflight.py:84-88` 又以子串匹配读其输出且不查返回码，形成双重 fail-open。
- **历史是否已发生**：代码在 `origin/main` 现行版本存在；是否以 `--merge --apply` 实际触发过推坏清单无法仅凭本地对象确证（触发历史 `UNVERIFIABLE`，缺陷代码 `VERIFIED`）。类似地，历史 `DF-ATTEST-20261006-CAIRN-01.otl` §〇.4 作者自陈轮 11 曾对生成件冲突「取远端版，随后由本席 push_gate 重签覆盖（`854ab1b`）」——若其中任何一次漏掉「随后重签」，即落入同一失效模式。

### F-15 `sdd_gate.py` 对无「关键函数」规范给 0 函数即 PASS，只查函数名正则不查语义，使错误规范合法化
- **四态结论**：`VERIFIED`。
- **证据锚点**：`tools/sdd_gate.py:41-46`（找不到 `## 关键函数` 节返回 `[]`）、`57-64`（`missing` 空即 `ok=True`，只匹配 `def <name>` 字样存在）、`66-70`（只有硬编码 31 个 `CORE_MODULES` 缺规范才报错，`attest_selfcheck`/`cd_attest` 不在 `CORE_MODULES`）。
- **影响面**：`ci-verify.yml:29-30` 的「SDD 规范门」绿灯只说明列出的几个函数名在 `.py` 中出现，**完全不能保证规范正确或实现符合规范**——例如 F-01 的 SKIP-as-PASS 和 F-10 的 spec/实现矛盾照样绿灯。
- **历史是否已发生**：是，属每次 CI 必走的常设浅校验（结构性事实）。

### F-16 历史「提交树与 attest 声明不一致 / 文档更新快于签名」——已发生且本次离线独立复算证实
- **四态结论**：`VERIFIED`（历史上真实发生；当前固定基准 `8503e60a` 的 HMAC 清单则**不同批失效未发生**，详见 §三）。
- **证据锚点与独立复算**：
  - 台账记录：`deliverables/20261006/seat-cairn/exchange/CI树验证失败观察与建议_DF-ATTEST-20261006-CAIRN-01.otl` 记录提交 `976ab7cc` 在 GitHub Actions 工作流「CI 校验阶段（发布门禁）」（运行 id `37364782135`）于步「树验证（无钥，如 manifest 存在）」结论 `failure`。该 OTL 当时把成因 a/b/c 标为「假定」；本次我们用本地 git 对象把它升级为**实证**：
  - 本次离线对 `976ab7cc`（父提交 `306f9a22`，提交时间 `2026-10-06T03:39:07+08:00`，提交说明 `seats: 幻16Kimi席人设种子 v0.1→v0.2…`）独立复算：
    - 其自带清单 `generated_at = 2026-10-05T19:38:42.790Z`（比提交时间早约 8 小时，与父提交 `306f9a22` 的清单生成时间完全相同，即未重签直接继承父清单）；
    - `file_count = 1852`，树非清单 blob 数 = 1852（路径集合 0 漏 0 多），L2 叶自洽 0 坏、L3 声明根自洽 True，**但逐文件 blob 内容哈希有 1 处不符**：`seats/huan16-kimi-seat/persona_seed_v0.md`（清单声明 size `4082`、content sha3 前缀 `2b63690d40cccc8b`；提交内实际 blob size `5517`、content sha3 前缀 `43338b828e7bd9ba`）。这与该提交把 `persona_seed_v0.md` 从 v0.1 改为 v0.2 而未重签完全吻合（**证实成因 a「未重签直推」，排除本轮对 `976ab7cc` 的随机损坏猜测**；成因 b 并发冲突未在该提交上发生）。
  - 同法离线复算的其他历史提交：`854ab1bd`、`306f9a22`、`60ec1aef`、`cf223b41`、`f956d448`、`b11cc88d`、`6bce09f6` 的内容 blob 与各自清单均 0 内容不符（即就 `attest-hmac-sha3-512.json` 树而言这些提交各自同批；其中 `f956d448` 同时存在未签名提交问题，归入 F-04，不能混同于「树与清单不同批」）。
- **历史「文档更新快于签名」补充证据**：`STATUS.md` 在 `854ab1bd` 自身即与清单根不同（F-11），在 `8503e60a` 已落后约 3 个月（F-12）——**文档/状态页与签名不同步是持续存在的事实**；`attest.json` 自 2026-09-28 生成后从未随 main 更新（F-18）亦是铁证。

### F-17 `attest_sweep.py` 及历史扫描报告把「覆盖不符」洗成「健康 12 / 真异常 0」，且完全不核内容哈希
- **四态结论**：`VERIFIED`。
- **证据锚点**：`deliverables/20261006/seat-cairn/tools/attest_sweep.py:88-97`（只查 `file_count`、由声明叶自举根、路径集 `missing/extra`，**不比对 blob 内容 sha3**）；`100-109`（只要某子提交说明含 `"push-gate: re-sign tree"` 就把 `DIFFERENT_BATCH` 改判 `PAIRED_OK`，注释称「实际无风险」）；`deliverables/20261006/seat-cairn/audit/attest_sweep_report.md:5`（宣称「健康 12（其中内容提交配对 4）｜真异常：0」），但同报告表格第 9、11、13、15 行（`8a39c6c2/4597de46/15ce41ce/12f9bbbd`）明明显示 `L3 ✓` 而「树覆盖 ✗」「漏声明 4/3/2/1」。
- **影响面**：① 同路径换内容（如 `976ab7cc` 这种）在该扫描器下必判 `SAME_BATCH`（`976ab7cc` 路径集 0 漏 0 多、L1/L3 全过，但内容 1 处不符——实锤其漏检）；② 内容提交本身的 CI 若被单独触发/作为 PR 检查点/被 cherry-pick 或 rebase 拆开推送，「后面跟了重签提交」并不能保证每个提交绿；③ 报告「健康 12」的标题与表内 4 行 `✗` 自相矛盾，误导治理判断。
- **历史是否已发生**：是，`attest_sweep_report.md` 即为已落盘的历史失真统计产物（2026-10-06 时点快照，仅 12 个 rev，不能外推全历史）。

### F-18 `attest.json`（`opl-attest/1`）编码畸形、根与签名不成立、引用不存在文件且无任何 CI/钩子核验
- **四态结论**：`REFUTED`（指「`attest.json` 是有效 attest」这一命题被推翻；整体证明**无效**）。子项：`favicon.ico` 为 `NOT_FOUND`；原始外部生成器及精确历史签名输入**`UNVERIFIABLE`**（仓内只有校验器 `verify.mjs`，`ecb1f315` 与现行 `tools/` 中均无 `opl-attest/1` 生成器源码）。
- **独立取证（详见 §三.2）**：3 个摘要字段仅 126 hex 字符；官方校验器 `node tools/verify.mjs attest.json` 退出 1；`verify.mjs` 算法下根复算不符；Ed25519 签名用 Node `crypto.verify` 与纯 Python RFC8032 双实现验证均 `false`；15 个声明文件中 `favicon.ico` 在 `ecb1f315` 和 `8503e60a` 树中均不存在（全分支历史也从未存在过根路径 `favicon.ico`），`8503e60a` 另有 3 个文件内容已变。即便在其出生孤立提交 `ecb1f315` 上，也已有 2 个文件摘要与 git blob 不符、`favicon.ico` 缺失——它**从并入本仓第一天起就没有对应过本分支的任何提交树**。
- **核验缺位证据**：`ci-verify.yml`、`cd-attest.yml`、`.githooks/`、`tools/hooks/` 均未调用 `verify.mjs` 或检查 `attest.json`（grep 实测 0 命中）。
- **设计缺陷（即便未来有格式合法的 `opl-attest/1`）**：`tools/verify.mjs:38-47` 父哈希无 `0x01` 域分隔且叶就是 `files` 里的裸摘要，导致「N 叶树的根 R」可被直接当作某个「1 叶清单的叶摘要与根」（`files={"x": R}` 时归约结果仍为 R）——存在跨树形/叶与内部节点混淆的结构弱点（虽签名载荷含 `file_count` 使重放签名会失败，但说明该树域设计不规范）；`verify.mjs` 从不读文件内容，不证明任何磁盘/仓库文件未被改；`verify.mjs:19-21` 不校验路径安全性；`verify.mjs:50-52` 对畸形 base64/DER 抛异常靠 Node 默认退出 1（非清洁错误码但非零）。

### F-19 `build_opl_tree.py` 与 `verify_chain.py` 邻接链路的密钥覆写与空链 PASS 隐患（附带发现）
- **四态结论**：`VERIFIED`（静态代码确认，本次未执行这两个脚本以免触碰本机文件）。
- **证据锚点**：
  - `tools/build_opl_tree.py:23-37`：顶层模块代码直接硬编码操作共享仓 `C:\Users\欧阳宏俊\openplanlink-mirror` 的 `deliverables/20261003`，且若 `KEY_FILE` 不存在**或长度 != 64** 就 `secrets.token_bytes(64)` 并 `KEY_FILE.write_bytes(key)`——**一个名为 build_tree 的脚本 import 即覆写本机 HMAC 密钥文件**（长度异常时销毁原密钥），还会静默换掉信任域密钥使旧 HMAC 无法验证。其清单 `path` 是相对 `DELIV` 的路径（行 57），与仓根相对路径口径不同。
  - `tools/verify_chain.py:33-39`（读末行异常 `except Exception: pass` 后把 `prev_hash` 重置为 `"GENESIS"`，在损坏链尾后接一条新创世块）；`50-62`（空链文件 `lines=[]` 返回 `(True, "0条链内自洽")`——空链 PASS）；`65-74`（`__main__` 只跑 demo 且不根据 `ok` 调用 `sys.exit`，永远退出 0）。
- **影响面**：误运行脚本即造成密钥轮换/旧 MAC 失效、链断裂被掩盖。与本任务 attest 审计同属「完整性工具 fail-open/副作用越界」问题族。
- **历史是否已发生**：未执行、未取证本机密钥文件，历史触发记 `UNVERIFIABLE`。

### F-20 反向核验：哪些待证「fail-open」假设经取证 **REFUTED（不成立，实际 fail-closed）**
为避免「把未核实假设写成事实」，以下疑似点经代码逐行核验后判 `REFUTED`：

| 待证假设 | 结论 | 反证（代码锚点） |
|---|---|---|
| `sha3-tree.mjs` 在密钥缺失、base64 非规范、路径越界、重复路径、git 未合并项或清单篡改时会放行 | `REFUTED` | `sha3-tree.mjs:120-129` 严格 64 字节规范 base64；`53-62` 拒绝对路径/空段/`.`/`..`/NUL；`88-100` 拒空树并归约根；`147-152` 拒重复 path；`176-198` 严校 schema/编码串/`key_id`/规范 ISO 时间/hex；`200-210` 用 `timingSafeEqual` 比 HMAC 并比全量文件数组；`266-274` 拒非 stage 0、拒非 100644/100755/160000 模式；`418-424` 异常 `exitCode = 1`。`sha3-tree.mjs` 本体是仓内最严谨的校验实现，其短板只在**调用链**（CI 不调它、pre-push 查的是暂存区而非推送树） |
| `verify_opl_tree.py` 遇到重复 JSON 键、大写 hex、126 位 hex、未排序路径、非 `opl-hmac-sha3-512-tree/1` schema、空 `file_count` 会放行 | `REFUTED` | `verify_opl_tree.py:145-166` 拒重复键与 `NaN` 等常量；`205-264` 严格字段集、严格小写 `[0-9a-f]{128}`、严格 UTF-8 字节递增无重复、拒 bool/非 int `size` 与 `file_count`、`294-299` 异常捕获退出 1。它的 fail-open 不在格式校验，而在 CI 外层 `if [ -f … ]` 跳过、只查暂存区和不验 HMAC（F-03） |
| 当前固定基准 `8503e60a` 的 `attest-hmac-sha3-512.json` 与提交树不同批、存在漏声明或内容漂移 | `REFUTED` | 本次独立复算：5283/5283 文件路径、size、content_sha3_512、leaf_sha3_512、Merkle 根全部一致（§三.1）。`8503e60a` 改动 4 文件（新增 3 件 + 修改清单本身），清单 `generated_at` 比 committer 时间早约 9.2 秒，属先重签后提交的同批产物 |
| `cd-attest.yml` 发布步在三次推送全失败时会以成功退出 | `REFUTED` | `cd-attest.yml:88-126` 跟踪 `ok` 标志，行 `123-126` 三次失败后 `exit 1`（发布结果本身是 fail-closed 的；其残余风险是 `set -u` 无 `set -e` 及 `|| true` 较多、actor 为 bot 时整 job 跳过、一致性复核只比数量） |

---

## 三、固定基准 `8503e60a` 的离线独立复算结果

### 3.1 `attest-hmac-sha3-512.json`（`opl-hmac-sha3-512-tree/1`）

复算输入：直接从 `git -C <mirror> ls-tree -r -z 8503e60a…` 与 `git cat-file --batch` 读取的原始 blob 字节；独立 Python 脚本实现 `tools/SHA3_TREE.md` 字节契约（未调用仓内生成/校验代码，不用 git tree SHA-1 冒充 Merkle 根）。结果：

| 核验项 | 结果 | 证据 |
|---|---|---|
| schema / 算法 / 三段 encoding 契约串 / `key_id` / `generated_at` | `VERIFIED`（格式合规） | schema=`opl-hmac-sha3-512-tree/1`，`tree_algorithm=sha3-512`，`mac_algorithm=hmac-sha3-512`，`key_id=opl-a2a-2026q4`，`generated_at=2026-12-26T15:32:51.834Z`（canonical ISO-8601 毫秒 UTC） |
| L1 结构与严格编码 | `VERIFIED` | `file_count=5283 == len(files)=5283`；全部摘要字段均为严格 128 位小写 hex；`key_id` 合规 |
| 排序与唯一性 | `VERIFIED` | 5283 个 path 按 UTF-8 字节严格递增（0 逆序、0 重复） |
| L2 叶自洽（由声明 `path,size,content_sha3_512` 重算叶） | `VERIFIED` | 5283/5283 `leaf_sha3_512` 复算一致（0 不符） |
| L3 根自洽（由声明叶自举） | `VERIFIED` | 复算根 = 声明 `merkle_root_sha3_512` = `f90673ca2a9c97c4d0b7f0173ff53f0df6b6a5ccf3a9d117954eb70caa2ad0d0d12bf1d1e29cc4ad3dae2bf84cbb80393bbda138103bfbb4824adc4f31b96fda` |
| 对提交 `8503e60a` 实际 blob 的内容绑定与同批性 | `VERIFIED` | 提交含 5284 个 blob 与 3 个 gitlink（mode `160000`：`GOVERNANCE/external/graphiti`、`GOVERNANCE/external/qoder-skills-hub`、`GOVERNANCE/external/zep`；按现行 `sha3-tree.mjs` 规则 gitlink 不入内容树）。扣除清单自身后恰 5283 个内容 blob：漏声明 0、声明多余 0、size 不符 0、content_sha3_512 不符 0；由全部实算 blob 重算的根同为 `f90673ca…` |
| 根 HMAC（`hmac_sha3_512` = `6df9be68…9540`） | `UNVERIFIABLE`（本次审计不持钥） | 缺 `key_id=opl-a2a-2026q4` 对应的受控 64 字节 HMAC 密钥（本审计遵守最小权限，未读取本机 `~/.a2a-hmac-key.bin` 私钥文件，亦未联网请求 KMS）。需密钥保管方在受控环境运行 `verify_attest_failclosed.py --key-env …` 闭环 |
| 配套 Git 提交签名 | `REFUTED`（针对「`8503e60a` 满足签名提交政策」命题） | `8503e60a` `%G? = N`，`git verify-commit` 退出 1；属 F-04 实证，不影响上述 Merkle 数学结论本身 |

**总判（域 A 内容树）**：对「`8503e60a` 树内容与 `attest-hmac-sha3-512.json` 声明是否自洽、是否同批」——**`VERIFIED`**；对「该清单的根 MAC 是否由合法持有 64 字节密钥方签发」——**`UNVERIFIABLE`（离线无钥）**。按「检测器故障≠目标有问题」原则，本报告明确区分二者，绝不把未验 MAC 写成 PASS，也不把未验 MAC 写成树损坏。

本件 fail-closed 校验器对该清单的黑盒实测（见 T10，独立测试进程退出码）：
- 对 `8503e60a` 精确 git-blob 字节快照（5283 个内容文件 + 清单，临时目录）：树/文件/根阶段全部 OK 后，**未给密钥 -> 退出 11（拒绝 SKIP-as-PASS）**；**给错误 64 字节密钥 -> 退出 10（HMAC 不符）**。两个退出码共同证明：5283 个文件的内容、叶与根已被本校验器独立复算通过，唯一未过环节是 HMAC 真伪。
- 对 `git archive` 导出的 CRLF 快照目录（`WS/out/p3_attest_sandbox/snapshot`）：**退出 9（内容哈希不符）**，证明校验器不做 CRLF 静默兜底、忠于声明字节。

### 3.2 `attest.json`（`opl-attest/1`）——整体 `REFUTED`

| 核验项 | 四态结论 | 证据与数值 |
|---|---|---|
| 官方配套校验器核验 | `REFUTED` | 在沙箱运行 `node tools/verify.mjs attest.json` -> stderr `invalid attestation structure { countOk: true, leafFormatOk: false, rootFormatOk: false }`，退出码 **1** |
| 摘要 hex 编码规范 | `REFUTED` | `merkle_root`（声明值 `dc3c4eff…30c83`）、`files["atlas/data/shelf.json"]` 与 `files["data/shelf.json"]`（均为 `982a6c75…4d60`）**长度仅 126 hex 字符**（其余 12 项为 128 位）。3 个独立字段同时恰好 126 位，不吻合正常 SHA3-512 输出分布（疑似手工截断/非规范序列化；确切成因缺生成器源码，列为 `UNVERIFIABLE` 子项，不影响畸形事实） |
| Merkle 根内部自洽（按 `verify.mjs:38-47` 口径） | `REFUTED` | 直接按声明 126 位 hex 解码复算根 = `55a44c56ab1dda0c779844b0926d5c2cf996fbfd8401519d6fff48a4e1cc82460622dfa65d5eae4925f77faa5b4470828ea4faa17ffec7d8a9ba1841e988e5bd`，≠ 声明 `merkle_root`；即便把 126 位值左侧补 `00` 成 128 位后再算，根为 `7cb98f5f243bdaba1a6381a55287da8b566e15ef0df03ab8ba7f649842ef25c8b3b5110e1602aff5ae99153e461b28e1082a3276b2822353a3ed12135285c000`，仍 ≠ 声明补零值 `00dc3c4e…` |
| Ed25519 签名有效性 | `REFUTED` | 按 `verify.mjs:51-52` 载荷 `{"ts":…,"merkle_root":…,"file_count":15}`（compact JSON）：Node `crypto.verify(null, payload, pub, sig)` 返回 `false`；独立纯 Python RFC 8032 验签实现返回 `False`（声明根、补零根、SHA3 预哈希变体均试过为 False）。故在官方校验器签名规则下签名无效 |
| 声明文件在当前基准 `8503e60a` 树中的存在与内容 | 混合：`favicon.ico` **`NOT_FOUND`**；3 件内容漂移（`REFUTED`）；11 件摘要相符（`VERIFIED`） | `favicon.ico` 不在 `8503e60a` 树、不在出生提交 `ecb1f315` 树，且 `git log --full-history origin/main -- favicon.ico` 为空（本分支历史从未有根级 `favicon.ico`）；`atlas/data/shelf.json`、`data/shelf.json`、`videos.json` 当前 blob sha3 与声明不同（`videos.json` 当前 `238e65442eb3cfa8…`，声明 `dbe2b69db4824e89…`）；其余 11 件与当前 blob sha3 一致。即便在出生提交 `ecb1f315` 上，`atlas/data/shelf.json`、`data/shelf.json` 的声明摘要（含补零、含 LF/CRLF 变体）也均不等于实际 blob 哈希，`favicon.ico` 也不存在 |
| `attest.json` 是否被 CI / 推送钩子在役核验 | `NOT_FOUND`（核验覆盖不存在） | `.github/workflows/`、`.githooks/`、`tools/hooks/` 中无任何 `verify.mjs` / `attest.json` 调用 |

---

## 四、独立只读 fail-closed 校验器：状态机与判定表

本体：`GOVERNANCE/p3_attest_failclosed/verify_attest_failclosed.py`（纯标准库、不联网、不调用子进程、不写任何文件；LF sha256 见 §五）。

### 4.1 托管范围（scope）与执行顺序

- **默认 scope**：`--root` 目录内全部常规文件（递归、含隐藏文件，**不静默忽略 `.git`**），仅排除 ① manifest 自身的根内相对路径、② 调用方显式传入的 `--exclude-glob`（POSIX fnmatch，逐次在报告中披露）。scope 内符号链接目录/文件或非普通文件直接拒绝（退出 7）。被排除路径同时也不参与声明缺失判定。
- **manifest 边界**：必须在 `--root` 内部（按解析后真实路径判定）、非符号链接的普通文件；大小 1 B–256 MiB；拒绝 UTF-8 BOM、非严格 UTF-8、重复 JSON 键、`NaN/Infinity`、非对象顶层。
- **检查顺序（短路，首错即非零退出；已完成阶段以 `STAGE … = OK` 留痕，但最终结论恒为 `VERDICT=REJECT`）**：
  1. CLI / root / manifest 位置与普通文件检查（码 2、3）；
  2. JSON 解析与重复键检查（码 3）；
  3. `schema` 先行域隔离（`opl-attest/1` 或其他非 `opl-hmac-sha3-512-tree/1` 直接码 4）-> 必填键/未知键/算法/三段编码串/`key_id`（码 4）-> `generated_at`、`file_count>=1`、`files` 长度、`entry` 精确键集、`size` 严格 int（拒 bool/str）（码 5）；
  4. 路径安全、UTF-8 严格递增、大小写折叠去重（码 7）；
  5. 全部摘要字段严格 `[0-9a-f]{128}`（码 6，**先于**哈希比对，保证 126 位/大写 hex 不被误判成普通哈希漂移）及 `prev` 规则（码 5/6）；
  6. 磁盘 scope 全集比对（缺失/多余 -> 码 8）-> 逐文件 size/content/leaf 与 Merkle 根（码 9）；
  7. MAC 非 null 且已给有效 64 字节密钥才进入 HMAC 计算：`compare_digest` 不等 -> 码 10，相等 -> 码 0；MAC 为 null/空或未给有效密钥 -> 码 11。
- **防误读输出约定**：非零退出的全部 stdout 中**绝不包含子串 `PASS` 或 `VERIFIED`**（T13 专项断言），即使下游粗心地用 `'PASS' in stdout` 判断也不会把失败误判为通过。`--json` 仅在 stdout 追加一行 `JSON_RESULT={…}`，不写磁盘文件。

### 4.2 退出码判定表（状态映射）

| 退出码 | 常量名 | 语义（任一触发即非零，绝不默认通过） | 对应测试 |
|---|---|---|---|
| `0` | `ACCEPT` | schema/算法/编码契约/结构/hex/排序去重/scope 全集/逐文件 size+content+leaf/Merkle 根/HMAC 全部通过 | T01、T04（显式排除后） |
| `2` | `E_USAGE` | `--root` 不存在或非目录；manifest 不在 `--root` 内；argparse 用法错误 | CLI 层规则 |
| `3` | `E_JSON` | manifest 缺失/符号链接/空文件/超大、BOM、非 UTF-8、JSON 语法错误、重复 JSON 键、非标准常量、顶层非 dict | T07 |
| `4` | `E_SCHEMA_ALG` | `schema` 非 `opl-hmac-sha3-512-tree/1`（含 `opl-attest/1` 跨域）；`tree_algorithm`/`mac_algorithm` 非白名单值（注意 MAC 为 null 的纯未签名单独走 11）；三段 encoding 串不符；`key_id` 非法 | T06、T08（null `key_id` 子项）、T10a |
| `5` | `E_STRUCTURE` | 必填字段缺失（含 root 字段缺失）；多余未知顶层字段；entry 缺/多字段；`file_count` 非 int（含 bool）、为 0 或超安全整数；`len(files) != file_count`；`size` 非 int/负数；`generated_at` 非规范 UTC 毫秒或非法日历日期；`--require-prev`/`--expect-prev` 下 `prev` 缺失、与当前根自环或不符 | T05、T08（空声明） |
| `6` | `E_HEX_ENCODING` | `merkle_root_sha3_512` / `hmac_sha3_512` / `content_sha3_512` / `leaf_sha3_512` / `prev` 非严格 128 位小写 hex（含大写、`0x`、126 位缺前导零、非字符串） | T09 |
| `7` | `E_PATH_ORDER` | 绝对路径、`..`、反斜杠、NUL/换行、盘符或 ADS 冒号、空段/`.`/`..` 段、尾点/尾空格、Windows 保留设备名、非规范 UTF-8；未按 UTF-8 字节严格递增（乱序或重复 path）；大小写折叠冲突；scope 内符号链接/非普通文件或路径解析越界 | T11 |
| `8` | `E_FILE_SET` | 声明文件在快照中不存在（`NOT_FOUND`）或不可读；scope 内存在未声明多余受管文件 | T03、T04、T13 |
| `9` | `E_HASH_MISMATCH` | 单字节篡改、CRLF 字节差异、size 不符、`content_sha3_512` 不符、`leaf_sha3_512` 不符或 Merkle 根复算不符 | T02、T10b |
| `10` | `E_MAC_MISMATCH` | 已给有效 64 字节密钥，但重算 HMAC-SHA3-512 ≠ 声明值（密钥错误或 MAC 被改） | T10c（错钥）、T12 |
| `11` | `E_AUTH_UNVERIFIED` | 清单 `mac_algorithm`/`hmac_sha3_512` 为 null 或空（未签名件）；或调用方未给密钥；或 `--key-env` 未设/非 128 hex；或 `--key-file` 非 64 字节原始文件；或两者同传/都不传 | T08、T10c（无钥）、T12 |
| `12` | `E_INTERNAL` | 任何未预期内部异常兜底（`except Exception` 强制返回 12，绝不漏成 0） | 兜底设计 |

---

## 五、测试实跑、交付指纹与凭据自查

### 5.1 测试结论

- 测试脚本：`test_failclosed.py`（13 个测试函数、覆盖题目要求的 10 类并增补 3 类对抗测试；每个用例通过 `subprocess` 独立进程断言真实退出码，合成夹具密钥仅测试内存随机生成）。
- 最终实跑结果（完整原文已落盘 `TEST_RESULT.txt`）：
  - **`TOTAL pass=13 fail=0`**
  - **`OVERALL=PASS`**（测试脚本自身进程退出码 `0`；负例测试断言的是被测校验器非零退出码，负例被正确拒绝即计测试 PASS）
  - 运行时间戳：`2026-12-31T14:23:46.030+08:00`；记录的被测器 LF sha256 = `ce1a75168fea54d8d38d0156521487ceaf607574cf05fb6d517dbee1268fc1d7`，与当前交付的 `verify_attest_failclosed.py` 字节哈希完全一致（测试后未再改动校验器）。
- T10 真实样本只读核验摘要（亦见 `TEST_RESULT.txt`）：
  - `attest.json` 域隔离拒绝 -> `exit=4`；
  - CRLF 导出快照目录（无密钥）-> `exit=9`（内容字节不符，不做 CRLF 救回）；
  - 精确 git-blob 快照（5283 文件、3 gitlinks 跳过、声明根 `f90673ca2a9c97c4…`）-> 无密钥 `exit=11`（树/根阶段 OK，HMAC 未验）且错误密钥 `exit=10`（树/根阶段 OK，HMAC 不符）。该测试只对仓库执行只读 `ls-tree`/`cat-file`，临时提取目录用后自动删除。

### 5.2 同目录交付件旁证指纹（口径 B：本表不含主文档自身 sha256；主文档指纹由回执旁证）

| 文件 | 字节数 | LF sha256 |
|---|---|---|
| `verify_attest_failclosed.py` | 22235 | `ce1a75168fea54d8d38d0156521487ceaf607574cf05fb6d517dbee1268fc1d7` |
| `test_failclosed.py` | 24192 | `8185befa4105777bdf204aaeefa14d8729c4c1a5ef6b901ead5597039f3e4917` |
| `TEST_RESULT.txt` | 2227 | `682a53b7cf81d145ef24d69eb1d40a46cc82412a24ff1d69cb94ab3030880df7` |

（以上字节数与 LF sha256 在写本表前实测；全部文件为纯 LF 换行、UTF-8 无 BOM，交付目录无 `__pycache__`/`.pyc` 残留。）

### 5.3 凭据残留自查

用正则对交付目录全部文本文件做扫描（覆盖 API key 常见前缀形态、云 AK 形态、GitHub token 形态、PEM 私钥块头、Bearer 串；为避免自命中，扫描正则只在一次性检查脚本内存中构造，不以完整字面量写入交付正文），**命中数 = 0**。正文出现的 `key_id`、密钥环境变量名、公开 `pubkey` 是否写入正文：正文未复制 `attest.json` 的 `pubkey` 或 `sig` 字面量，也未复制任何私钥/令牌；出现的 HMAC 字段值为公开仓库已入库的清单 MAC 前缀引用，不是密钥。

---

## 六、整改建议（仅提案：不代批、不修改仓库 CI、不改动他席签名流程）

以下均为技术提案，**本席与子代理不执行任何仓库或 CI 改动**。

### P0（阻断持续失效，优先提案）
1. **消除「SKIP-as-PASS」语义**（针对 F-01/F-02/F-09）：将 MAC 未验证从无差别 `PASS` 改为独立非零状态码；CI 与门禁只认退出码 0 且要求显式 `--verify-disk` 或 `--git-rev` 树比对；`preflight.py` 的 `SKIP` 必须使 `allok=False`。
2. **CI 树验证去条件跳过、补 HMAC 认证路径**（针对 F-03）：`ci-verify.yml` 删除 `if [ -f … ] else 跳过` 分支，manifest 缺失直接 `exit 1`；在受控 CI 环境中用密钥托管（KMS/OIDC 短期注入而非长期明文 secret 落盘）运行完整 HMAC 验证，无钥时检查结论必须显式标注 `MERKLE_ONLY_UNAUTHENTICATED` 而不得称「发布门禁放行」。
3. **关闭 pre-push 签名 advisory 期并修正过滤器**（针对 F-04/F-05）：将 `OPL_ENFORCE_LEGACY_GATE` 默认改为 `1`（设截止日硬生效）；`tools/hooks/pre-push` 把 `%G?` 判定改为只接受 `G`（并按治理决定 `U` 是否可接受），使用 `gpg.ssh.allowedSignersFile` 核对签名者身份，改用 pre-push stdin 的 `<local_sha> <remote_sha>` 计算待推范围。**涉及他席现有签名习惯与未签名提交历史（含 `8503e60a` 等）迁移，列为候裁 C-02。**

### P1（统一树域与推送原子性）
4. **收敛为单一树域、单一 schema**（针对 F-11/F-18）：仓库只保留域 A（`SHA3_TREE.md` / `sha3-tree.mjs`）作为内容树证明；停用或隔离 `attest.json`（移入历史档案目录并加 `ARCHIVED_INVALID.md` 说明，或仅作历史陈列不再称 attest）；修正 `DF-SHA3-20261008-CAIRN-01` 中「`merkle.cjs` 与 `attest-hmac` 同源」的错误表述（只增不改发勘误件，不改历史件）。**`attest.json` 原外部签名密钥归属与处置涉及他席资产，列为候裁 C-03。**
5. **CD 状态页与验证命令对齐**（针对 F-10/F-11/F-12）：要么 `cd_attest.py` 严格改为从 git tree/index blob 读取、按 UTF-8 字节排序、排除自身与全部产物（含 `status/index.html`）并对非存在 root 返回非零，要么直接复用 `sha3-tree.mjs` 产出根；`STATUS.md` 明确写「仅 `status` 分支更新，main 上本文件为历史快照」，删除「`verify_opl_tree.py` 可复算 STATUS」的错误指引；`--key-env` 非 hex 必须 fail-closed 而非降级。
6. **修复推送脚本返回码与重签顺序**（针对 F-13/F-14）：`push_reconcile.py` 任何推送失败或复核不一致必须 `sys.exit(非零)`；禁止 `--merge --apply` 在未重签树的情况下直接推合并提交（或合并后强制执行 `sha3-tree.mjs build` 并重跑 `verify_opl_tree.py` + HMAC 校验再推）；`push_gate.py` 检查 `git commit` 返回码、去掉对 `gitcode` 的 `--force`、检查双端推送结果并明确 `HEAD:refs/heads/main` refspec、提供 stash 恢复保护。同步修订 `attest_sweep.py` 去掉 `PAIRED_OK` 洗白逻辑并补内容哈希比对、gitlink 过滤。**涉及 `push_gate` 与 `push_reconcile` 各席共用流程改造，列为候裁 C-04。**
7. **门禁前移只核「待推 commit tree blob」**：推送钩子必须读取待推 commit（stdin `<local_sha>`）内的 `<commit>:attest-hmac-sha3-512.json` blob 与该 commit 的 tree blob 比对（不可读工作树清单、不可在清单缺失时 `return 0`），并在重签后阻断「推送后又本地改文件未重签」的窗口。

### P2（长期机制）
8. **共享生成件与源码解耦**（承 `DF-ATTEST-20261006` 选项丙）：评估把 `attest-hmac-sha3-512.json` 从 main 分支移出，改由受保护制品位/`status` 分支或发布 tag 生成并附带可验证 HMAC/签名，消除「每改一个文件就必须重签共享生成件」导致的结构性并发竞态。
9. **密钥生命周期治理**：禁止任何脚本在 import/顶层逻辑中覆写 `~/.a2a-hmac-key.bin`（针对 `build_opl_tree.py:34-37`）；密钥轮换采用显式 `key_id` + 公钥指纹登记，验签端禁止回落读取来源不明的本机默认密钥文件。
10. **SDD 门从「函数名正则」升级为契约测试**：`sdd_gate.py` 要求非空不变量声明，并把 F-20 的 fail-closed 测试（异常输入必须非零退出）纳入 `ci-verify.yml` 必跑集。

### 候裁项汇总（须主权人/主控台及相关他席裁定，本件不代批）

| 编号 | 候裁事项 | 涉及他席/信任域原因 |
|---|---|---|
| C-01 | 由谁、在何种受控环境为 `opl-a2a-2026q4` 提供 64 字节 HMAC 密钥以完成 `8503e60a` 根 MAC 的最终闭环验证（或决定采用 KMS 重签） | 密钥属共享信任域秘密，本代理无权读取本机私钥文件 |
| C-02 | 是否立即启用 `OPL_ENFORCE_LEGACY_GATE=1`、收紧 `%G?` 白名单至 `G`，以及如何处理已在 main 上的未签名历史提交（`8503e60a` 等）与未装钩子的直推通道 | 影响全部坐席推送权限与历史解释，不能单方阻断他席 |
| C-03 | `attest.json`（`opl-attest/1`）的退役/归档方式、其原 `ed25519` 公钥所属席确认、以及 `DF-SHA3-20261008` 跨席「同源」表述的勘误发布 | 涉及原外部签名席与文档署名席的声誉/口径，只增不改需协调 |
| C-04 | `push_gate.py` / `push_reconcile.py` / `.githooks/pre-push` 修改权归属与并发迁移窗口（含 gitcode `--force` 禁用） | 共享推送链为他席共建，擅改会与他席本地副本冲突 |
| C-05 | 是否将 `attest-hmac-sha3-512.json` 从 main 移出（治理迁移方案甲/丙取舍）及新 CI 密钥注入方案预算 | 改变全仓「每提交自带清单」架构与密钥托管成本 |
| C-06 | 基准 `8503e60a` 之后 origin/main 新推进提交（本地引用已达 `a0d5009a…`）是否另派一轮增量 attest 复核 | 超出工单 P3-3 指定 `8503e60a` 基线范围 |
