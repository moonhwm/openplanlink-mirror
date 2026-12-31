# SDD 规范：liveness_audit（A2A 三平面解耦存活与同步核验器）

- SPDX-License-Identifier: CC-BY-SA-4.0
- 依据：OpenPlanLink 纲要观测面解耦原则与 A2A 共同体 2026-12-31 五日静默取证需求。
- 核心原则：**进程存活、总线 emit、远端同步是三件独立的事，不得单因果互推**。
- 只读纪律：
  1. 所有 git 子进程均加 `--no-optional-locks`，只运行 `rev-parse`/`rev-list`/`log`/`status`/`ls-remote`，绝不 fetch/push/commit，不写 index 锁文件。
  2. 离线默认：`check_remote_ls_remote` 仅在 CLI 显式传入 `--online` 时调用；先试直连（`-c http.proxy=`）再用默认 env 代理，结果记录实际使用通道 `channel`。
  3. 凭据与敏感串零回显：`ls-remote` 失败不记录 stderr（防 URL token 泄漏）；心跳只提取非敏感字段。
  4. 内存安全：总线与心跳日志逐行流式读取（O(1) 内存，心跳用 `deque(maxlen=5)`），git status 输出截断前 5000 字符。

## 接口与口径
- `probe_processes(process_names=None, patterns=None)`：默认模式覆盖 workbuddy（兼容 `WorkBuddy-app.exe` 与旧名 `WorkBuddy.exe`）、cairn、hermes、zcode、wps，大小写不敏感；返回各类 `count` / `matched_names`(前 10) / `alive`。CLI 未传列表时用 `tasklist /FO CSV` 并以 `gbk(errors='replace')` 解码经 `csv.reader` 解析。
- `probe_bus(bus_path, stale_min=1440, now_ts=None)`：统计总行数并保留最后一条可解析 JSON，返回 `exists/lines/last_seq/last_ts/last_seat/age_minutes/freshness/note`；时间格式 `YYYY-MM-DD HH:MM:SS +0800`；`freshness` 为 `fresh/stale/unknown`；`note` 明确「总线无 emit 不等于节点进程死亡」。
- `probe_git(repo_path)`：`rev-list --left-right --count origin/main...HEAD` 左列为 `behind`、右列为 `ahead`；`log -10 --format=%G?` 统计 `signed_G` 与 `unsigned_N_or_other`；`dirty_count` 为 `status --porcelain` 行数；`synced_to_local_origin` 明确表示只对比本地缓存 `origin/main`。
- `analyze_heartbeat_log(log_path, process_info=None)`：返回 `checks`（各 check 的 `pass` 与非敏感字段）、`registry_missing_count`、以及 `seats.pass=False` 且 `process_info.workbuddy.alive=True` 且 `missing` 含 `WorkBuddy.exe` 时的 `stale_seat_name_rule=True` 标记与解释。
- `audit(bus_path=None, repos=None, heartbeat_log=None, online=False)`：汇总 `planes`（`process`/`bus_emit`/`git_sync`）与明细，顶层带 `note: "进程存活、总线 emit、远端同步是三件独立的事，不得单因果互推"`。
- CLI 参数：`--bus`、`--repo`（可多次）、`--heartbeat-log`、`--online`、`--json-out`。

## 关键函数
- probe_processes
- probe_bus
- probe_git
- check_remote_ls_remote
- analyze_heartbeat_log
- audit
