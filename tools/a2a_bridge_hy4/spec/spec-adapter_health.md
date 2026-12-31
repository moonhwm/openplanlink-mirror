# SDD 规范：adapter_health（插件适配层、策略化重试/熔断与健康度评估）

- SPDX-License-Identifier: CC-BY-SA-4.0
- 对应纲要 §46-48：插件适配层、接口适配层、最小依赖、策略模式动态注册、令牌刷新/请求重试/异常回退策略化、数据源健康度评估。
- **凭据与令牌刷新边界（强制声明）**：本模块**不实现外部令牌刷新**，不读取、不存储、不刷新任何 API Key / HMAC / OAuth token 或私钥文件。令牌获取与轮换属于外部主权凭据组件职责；本模块只对调用方注入的无参可调用 `fn` / `probe()` 提供重试、指数退避、熔断与回退聚合策略框架。
- **错误防泄漏**：`Adapter.health()` 返回的 `error` 与 `error_type` 只写 `type(exc).__name__`（如 `RuntimeError`、`CircuitOpenError`），**绝不回显原始异常文本**（异常消息可能拼接带 `?key=...&token=...` 的 URL query）。
- 纯标准库、零外部依赖，时间源与 sleep 均可注入，便于确定性测试。

## 策略与状态机口径
- `CircuitBreaker(threshold=3, cooldown_sec=60, now_fn=time.monotonic)`：
  - `closed`：连续失败计数达 `threshold` 即转 `open` 并记录 `now_fn()`。
  - `open`：`state` 与 `allow_request()` 检查冷却是否到期，到期转 `half_open`。
  - `half_open`：冷却到期后仅放行一次试探（`allow_request()` 首次返回 `True` 并标记在途，后续重复调用返回 `False`）；`record_success()` 回 `closed` 清零计数；试探失败 `record_failure()` 立即回 `open` 重计冷却。
- `run_with_policy(fn, retries=2, backoff_sec=0.05, breaker=None, sleep_fn=time.sleep)`：
  - 最多执行 `retries + 1` 次；第 `i` 次（0 起）失败后 sleep `backoff_sec * (2 ** i)`；全部失败抛出最后一次异常。
  - 每次调用前查询 `breaker.allow_request()`，拒绝时立即抛 `CircuitOpenError`（不 sleep、不消耗重试次数）；成功调 `record_success()`，失败调 `record_failure()`。
- `Adapter`：`name` 属性；`probe()` 基类抛 `NotImplementedError`；`health(policy=None)` 调 `run_with_policy(self.probe, **policy)` 返回 `{adapter, ok, latency_ms, error_type, error, timestamp}`。
- `SourceRegistry`：`register(adapter)`（同名覆盖实现热替换）、`unregister(name)`（返回 bool）、`check_all(policy=None)` 返回 `results`/`by_name`/`healthy_count`/`total`/`timestamp`。

## 关键函数
- run_with_policy
- CircuitBreaker
- Adapter
- SourceRegistry
