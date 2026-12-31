# W5 JCS 浮点序列化缺陷可复现勘误（不改写原文件，append-only）

| 要素 | 内容 |
| --- | --- |
| 席位 ID | workbuddy-hy4 / 沈铎（实例 B，工作区侧会话 `5622ad45-858a-42b6-9795-44485d081c52`） |
| 执笔 | 沈铎（workbuddy-hy4 实例 B 主控台亲核） |
| UID | UID-HY4-20261231-05 |
| 件号 | DF-ENG-20261231-WORKBUDDY-03 |
| 时点 | 2026-12-31 14:32 北京时间（日间窗口） |
| 内容指纹 | 口径 B（本文件不登记自身 sha256，由主控台旁证台账与 `MANIFEST.json` 登记，禁 R-4） |

## 一、结论（四态）

1. **缺陷存在：VERIFIED**。`GOVERNANCE/a2a_identity/verify_identity.py`（LF SHA-256 `07e96eb5c54c22834dc79a881636b79e4b8c0e654bdaa4bdb03bdc8e6dac5973`）中的 `_float_to_es` 对整数值浮点输出带多余 `.0`：`1.0` → `1.0`、`100.0` → `100.0`、`42.0` → `42.0`、`-2.0` → `-2.0`，而 [RFC 8785 (JCS)](https://www.rfc-editor.org/rfc/rfc8785) 第 3.2.2.3 节要求采用 ECMAScript `Number::toString`，正确输出应为 `1`、`100`、`42`、`-2`。
2. **根因**：函数以 `repr(absolute)` 取得十进制字符串，`1.0` 的 `mantissa` 为 `1.0`，拆分后 `frac_part = "0"` 未做去尾零即拼入 `digits`，在非指数分支按 `point=1` 切分得到 `"1" + "." + "0"`。同理 `0.0` 因前置 `value == 0` 分支返回 `"0"` 不受影响（符合 RFC 8785 的 `-0.0`/`0` 归零规则）。
3. **影响范围精确界定（不夸大、不牵连无辜）**：
   - 受影响对象：任何含**非零整数值浮点字面量**（如 JSON 文本中写为 `1.0`、`100.0`）的 Agent Card 或含此类数值的签名载荷。此时 W5 `verify_identity.py` 计算的 JCS 字节串与标准 ECMAScript/RFC 8785 实现不同，跨实现比对摘要会出现不一致。
   - **不受影响对象**：W5 已发布示例卡 `agent-card.example.json` 经递归遍历实测**浮点数个数为 0**（`floats = []`），故主件 §八 登记的 JCS 摘要 `ab57e2d0d2dcebb138bc357fb520013d7c4a2250c1cc6fc24bac41c5bb1b0bf7` 与 W5 `verify_identity.py` 12/12 PASS、`selftest` 5/5 PASS **继续有效，不被推翻**。
4. **P3-2 内修正实现：VERIFIED**。`p3_agentcard_compat/verify_card_mapping.py` 中的修正版 `_float_to_es` 在 11 条 RFC 8785 / ECMAScript 对照向量（含 `1.0`、`100.0`、`42.0`、`-2.0`、`0.0`、`1.5`、`0.1`、`1e-6`、`1e-7`、`1e20`、`1e21`）上 **11/11 全部符合预期**。

## 二、复现方式（纯离线、只读）

运行同目录 `test_jcs_float_errata.py`：脚本用 AST 从**未改动的 W5 原文件**与 **P3-2 修正文件**分别提取 `_float_to_es` 执行，断言 legacy 失配数恰为 4、修正版失配数为 0，输出 `OVERALL=PASS`、`EXIT_CODE=0`。实测完整输出见 `JCS_ERRATA_TEST_RESULT.txt`。

## 三、处置原则（守 append-only 与候裁纪律）

- **不覆盖已入库 W5 原文件**：`verify_identity.py` 的哈希已登记于主件 §八 旁证台账并推送至远端；本勘误作为独立增量件保存证据与复现器，避免事后篡改历史文件哈希。
- 修正版已在 `p3_agentcard_compat/verify_card_mapping.py` 提供可用实现。
- 是否将 W5 `verify_identity.py` 正式升版（如 v1.0.1 补丁版）、是否与 `official`/`w5` 双 profile 口径分歧（主件 §10.4 候裁提案 C-META-11）合并发布修订版：**候筹备组/主权人裁定，本席不代批**。
