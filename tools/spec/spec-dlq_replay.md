# spec-dlq_replay

## 目的
死信队列非破坏性重放与指数退避控制（对既有 `event_driven.py` 的补充模块，不修改其既有函数与文件）。

## 输入/输出
死信事件列表(含 key/type/source/payload/tries) + 处理器回调 + 最大重试次数 → 重放统计与剩余死信清单

## 不变量
未获处理器明确成功确认前绝不丢弃死信事件；仅本模块生成的临时目录内文件可被清理；不触碰任何外部凭据

## 失败模式
处理器抛异常或返回非成功 → 该事件保留在死信清单并记录 tries+1；达到上限仍保留并标记 exhausted

## 关键函数
- compute_backoff
- replay_dlq
- write_dlq
- read_dlq

## 验收断言
成功确认的事件从重放结果移除；失败与抛异常事件不丢失且 tries 递增；read_dlq/write_dlq 读写往返一致；compute_backoff 随 tries 单调不减且不超过上限
