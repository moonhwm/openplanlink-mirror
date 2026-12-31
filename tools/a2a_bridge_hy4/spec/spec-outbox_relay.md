# SDD 规范：outbox_relay（Transactional Outbox + DLQ 非破坏重放 + Saga 补偿工单）

- SPDX-License-Identifier: CC-BY-SA-4.0
- 依据：OpenPlanLink 纲要事件驱动分区（死信队列与重试策略、异常回滚审计、Saga 与 Transactional Outbox 方法论）及审批链纪律（责任席提案、筹备组审议、主权人拍板）。
- 设计原则：
  1. **事件溯源与只追加**：`outbox.jsonl` 与 `outbox_state.jsonl` 均为 append-only；当前状态由最新状态记录推导，绝不覆写历史行。
  2. **幂等消费/投递**：`append_outbox` 对相同 `idempotency_key` 去重，不重复生成独立待投递事件。
  3. **非破坏重放**：`replay_dlq(confirm=False)` 仅 dry-run，零文件写入；`confirm=True` 时新增一条带 `replay_of` 指针的新投递记录，绝不删除或改写 `dlq.jsonl` 原记录。
  4. **补偿不自动执行**：`plan_saga_compensation` 只产出逆序补偿计划，状态恒为 `AWAITING_APPROVAL`；未经审批不执行任何外部命令、推送、扣费或网络写操作。
  5. **错误类型留痕不回显消息**：异常只记录 `type(exc).__name__`，不记录可能携带敏感参数的异常文本；payload 哈希用 SHA3-512 留证。
  6. **落盘位置受控**：所有状态文件仅写入调用方显式给出的 `work_dir`，绝不写模块所在目录。

## 数据文件（均位于 work_dir）
- `outbox.jsonl`：不可变事件主记录（`outbox_id, seq, ts, type, source, payload, payload_sha3_512, idempotency_key, replay_of`）。
- `outbox_state.jsonl`：状态迁移流（`outbox_id, ts, state, attempts, next_attempt_ts, error_type`）。
- `dlq.jsonl`：死信追加记录（永不删除）。
- `replay_journal.jsonl`：重放审计流水。
- `compensation_plans.jsonl`：Saga 补偿审批工单流水（状态恒为 `AWAITING_APPROVAL`）。

## 关键函数
- append_outbox
- load_events
- load_states
- relay_once
- replay_dlq
- plan_saga_compensation
- self_test
