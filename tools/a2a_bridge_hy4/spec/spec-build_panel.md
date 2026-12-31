# spec-build_panel — Panel v1 推演与离线握手面板

- SPDX-License-Identifier: AGPL-3.0（代码）；文档 CC BY-SA 4.0
- 模块：`panel/build_panel.py`（Python 3.10+ 纯标准库）
- 对应蓝图：文档② L1223「实时推演面板规范（Panel 标准 v1）」、L1224 观测站握手边界、文档① L33/L170 行为轨迹可审计要求。
- 安全边界：离线、只读聚合、零网络请求、零凭据；不替代生产服务端鉴权；不向外部站发送握手。

## Panel v1 哈希链契约

1. entry 字段顺序固定：`seq, ts, type, actor, params, prev_hash, hash`。
2. 首条 `prev_hash == "GENESIS"`，`seq == 1`；后续 `seq` 严格递增 1，`prev_hash` 等于上一条 `hash`。
3. `payload` 为 `seq, ts, type, actor, params, prev_hash` 六字段的紧凑 JSON：Python `json.dumps(payload, ensure_ascii=False, separators=(",", ":"))`，前端 `JSON.stringify` 按同序构造对象，二者输出逐字节一致（UTF-8）。
4. `hash = sha256(payload.encode("utf-8")).hexdigest()`（64 位小写十六进制）。

## 关键函数

- make_entry
- verify_chain
- build_snapshot
- render_html
- main

### 签名与返回

- `make_entry(seq: int, ts: str, type_: str, actor: str, params: Any, prev_hash: str = "GENESIS") -> dict`
  - 返回按固定字段序构造的 entry；`seq` 必须为非布尔整数且 `>= 1`，`ts/type_/actor/prev_hash` 为非空字符串，`params` 必须可被 `json.dumps(..., ensure_ascii=False)` 序列化，否则抛 `ValueError` 或 `TypeError`。
- `verify_chain(entries: list[dict]) -> tuple[bool, dict]`
  - 返回 `(ok, info)`。`ok` 为 `bool`；`info` 字段：`ok`（bool）、`checked`（已完整校验通过的条数）、`length`（输入条数）、`head_hash`（全通过时为末条 hash，失败时为 None 或已算值说明见 error）、`error`（None 或中文/英文可读错误说明）、`failed_index`（失败条目下标，成功为 None）。
  - 校验项：非空列表、每项为 dict、七字段齐全、`seq` 从 1 起连续递增、`prev_hash` 首条为 `"GENESIS"` 后续链接前条、`hash` 为 64 位小写 hex 且与重算 SHA-256 相等。
- `build_snapshot(data: dict | None = None) -> dict`
  - 深拷贝默认实测聚合快照；`data` 中的顶层键覆盖默认值，`mirror`/`cairn`/`bus` 子字典做浅合并。保留 `mirror.manifest.file_count = 5283`，并计算 `bus.silence_label`（快照 `generated_at` 与 `bus.last_ts` 的确定性好读静默时长）。
- `render_html(snapshot: dict, chain: list[dict]) -> str`
  - 先调用 `verify_chain`，失败抛 `ValueError`；成功返回单文件自包含 HTML（内联 CSS/JS，零 CDN、零外链脚本、零外发请求）。嵌入 JSON 时将 `<` 转义为 `\u003c`，防止脚本闭合注入。
- `main(argv: list[str] | None = None) -> int`
  - CLI：`python -B panel/build_panel.py [--data snapshot.json] [--out out.html]`。
  - 无参数默认生成内置演示快照与初始治理/握手链并写入包内 `panel/dist/index.html`。
  - `--data` JSON 支持快照字段，并可选 `chain` 数组与 `initial_events` 数组；`--out` 指定输出 HTML 路径（父目录自动创建）。

## 前端契约

1. 标题：`OpenPlanLink A2A 实时推演与离线握手面板 · Panel v1`；醒目提示：`DEMO_KEY 仅用于前端演示，非生产鉴权`。
2. 四张概览卡：双仓同步与 HEAD、Merkle 根与文件数、总线 seq 与静默时长、云文档版本与明文凭据脱敏告警。
3. 三平面状态表：进程 / 总线 emit / Git 同步，显著标注「进程存活 ≠ 总线活跃 ≠ 远端同步」。
4. 审计链浏览器端实时校验：内嵌纯 JS SHA-256（UTF-8 编码，支持 `file://` 与 `http://`），加载时对 `INITIAL_CHAIN` 全链重算并显示 PASS/FAIL、链长与每条 hash 前缀；失败条高亮。
5. 「追加推演事件」：输入 actor / type / params（合法 JSON 原样解析，否则包装为 `{"text": 原文}`），浏览器端计算 hash 追加并重新全链校验。
6. 「离线握手演练」：一键模拟 提案（`handshake.proposal`）→ 核验（`handshake.verify`）→ 回执（`handshake.receipt`）三段并逐条写入演示链；全过程仅修改页面内存，明确标注不外发。
