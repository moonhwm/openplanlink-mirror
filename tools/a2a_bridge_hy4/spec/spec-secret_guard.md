# spec-secret_guard — 零回显凭据守卫规范

- 模块：`tools/a2a_bridge_hy4/secret_guard.py`（Python 3.10+ 纯标准库，UTF-8 无 BOM，AGPL-3.0）
- 设计目标：替代 mirror 旧推送闸⑤与 `tools/secretscan/scan.py` 的三类缺陷——扫描范围截断/漏后缀、正则族过窄且 `_KEY` 变量名降级、命中打印凭据首尾片段回显。

## 关键函数

- `scan_text(text, rel_path="<text>") -> list[dict]`：扫描内存文本，逐行扫描（每行截断至 200,000 字符），返回命中字典列表，`line` 从 1 起算。
- `scan_file(path, max_bytes=5*1024*1024) -> list[dict]`：扫描单个文件；含 NUL（`\x00`）判定为二进制返回 `[]`，超过 `max_bytes` 返回 `[]`。
- `scan_paths(roots, max_bytes=5*1024*1024, exclude_fixture_dirs=False) -> dict`：扫描文件或目录列表，返回 `{"hits", "files_scanned", "skipped_large_files", "skipped_binary_files"}`。
- `is_exempt(token, path=None) -> bool`：窄豁免判定（仅看 token 自身特征，`path` 参数保留但不作为豁免依据）。
- `shannon_entropy(text) -> float`：Shannon 熵计算（bits/char），供上下文规则门槛使用。

## 输出契约与零回显

- 每条命中严格且仅含 5 个键：`path`、`line`、`rule_id`、`severity`、`match_length`。
- **绝不包含** `value` / `match` 字段，不输出凭据前缀或尾缀片段；`match_length` 为命中凭据子串长度（上下文规则取捕获值长度，强规则取整体匹配长度，PEM 取头部长度）。
- `path` 在 `scan_paths`/`scan_file` 中为 POSIX 风格文件路径，在 `scan_text` 中为传入的 `rel_path`。

## 规则分类

### 强规则（`severity="high"`，绝不因变量名含 `_KEY`/`_TOKEN` 降级）

| rule_id | 形态描述（源码正则拆写防止自匹配） |
|---|---|
| `strong_sk` | 前缀 `sk-`（含 `sk-cp-`）后接 ≥20 位 `[A-Za-z0-9_-]` |
| `strong_ark` | 前缀 `ark-` 后接 ≥20 位 `[A-Za-z0-9_-]` |
| `strong_akia` | 前缀 `AKIA` 后接 16 位 `[0-9A-Z]` |
| `strong_ltai` | 前缀 `LTAI` 后接 ≥12 位字母数字 |
| `strong_ms_uuid` | 前缀 `ms-` 后接标准 8-4-4-4-12 十六进制 UUID |
| `strong_sctp` | 前缀 `sctp` 后接 ≥20 位 `[a-z0-9]`（Server酱 SendKey） |
| `strong_pem` | 头部 `-----BEGIN ` 与 `PRIVATE KEY-----` 之间为 `[A-Z ]*` |

### 上下文规则（`severity="medium"`，配合长度/熵门槛与窄豁免）

| rule_id | 口径 |
|---|---|
| `ctx_var_assign` | 变量名含 `KEY`/`TOKEN`/`SECRET`/`PASSWORD`/`SENDKEY`（大小写不敏感，兼容引号键名与 `export`），以 `=` 或 `:` 赋值右侧引号字符串（可带 `r` 前缀）；值长度 ≥24 且 Shannon 熵 ≥3.5 bits/char，且不被 `is_exempt` 豁免 |
| `ctx_cred_label` | 关键字「密码」、`passwd`、`password`（大小写不敏感）后接 `:`、`：` 或 `=`，再取 `[^\s，。；）)】]{8,}` 串；剥除首尾引号后长度 ≥8 且不被 `is_exempt` 豁免（按给定 8 位长度门槛执行，不额外抬高熵门槛以免漏报真实弱口令） |
| `ctx_gitcode_token` | 关键字 `access_token` / `personal_token` / `gitcode_token`（大小写不敏感）后 1–6 位分隔符（引号/空白/`:`/`=`）内紧跟 ≥20 位字母数字，且 Shannon 熵 ≥3.5、不被 `is_exempt` 豁免 |

- 同一行内若上下文命中区间被强规则命中区间覆盖，仅保留强规则命中，避免同一凭据重复计数。

## 窄豁免口径（`is_exempt`）

默认**不按路径豁免**（`scan_paths(..., exclude_fixture_dirs=False)`，即使 `tests`/`fixtures` 目录内的合成串也照常扫描；只有调用方显式传 `True` 时才在遍历阶段跳过 `test`/`tests`/`fixtures`/`examples` 目录）。token 自身满足以下任一条件才豁免：

1. 去空白与首尾引号后，`len(set(token)) <= 4`（区分字符数过少）；
2. 含明确占位字样（大小写不敏感）：`YOUR_`、`PLACEHOLDER`、`REDACTED`、`EXAMPLE`、`xxxx`（连续 4 个 x）；
3. 纯顺序串：剥除 `sk-cp-`/`sk-`/`ark-`/`ms-`/`sctp`/`AKIA`/`LTAI` 前缀后，字母数字主体整串构成同类（纯字母或纯数字）连续 ±1 升/降序且长度 ≥6（如 `abcdefg...`、`123456...`），或主体含 ≥10 位连续同类 ±1 升降序片段。

## 扫描范围与流式约束

- 支持扩展名（小写归一）：`.py .md .bat .cmd .ps1 .sh .js .mjs .cjs .json .yaml .yml .txt .ini .cfg .toml`。
- 目录遍历恒跳过 `.git`，并对路径去重防止多 root 重叠重复扫描；遍历顺序排序保证可复现。
- 先用 `os.path.getsize` 判大小、再读首 8192 字节查 NUL；随后文本流按 `readline(200001)` 分片读取，超长单行只扫描首个 200,000 字符并丢弃行尾余量，杜绝单行 base64/minified 爆内存。

## CLI

```
python -B secret_guard.py --root <路径> [--root ...] [--fail-on-hit] [--json-out <路径>]
```

- stdout 输出汇总 JSON：`files_scanned`、`skipped_large_files`、`skipped_binary_files`、`hit_count`、`by_rule`、`hits`（全部无凭据值，可安全打印）。
- `--json-out` 额外把同一汇总写入文件（UTF-8）。
- 退出码：指定 `--fail-on-hit` 且 `hit_count > 0` 时为 1，否则为 0。
