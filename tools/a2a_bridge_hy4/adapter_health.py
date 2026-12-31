# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""adapter_health.py — 插件适配层 / 数据源健康度评估与策略化重试、熔断、回退框架。

对应纲要 §46-48：插件适配层、接口适配层、最小依赖、策略模式动态注册、
令牌刷新/请求重试/异常回退策略化、数据源健康度评估。

边界声明：
- 本模块**不实现外部令牌刷新**，不读取、不持有、不刷新任何凭据或密钥文件；
  令牌生命周期由外部主权组件负责，本模块仅在调用方注入的 fn 之外提供重试/熔断/回退策略。
- 异常信息防泄漏：health() 仅记录 type(exc).__name__，绝不回显原始异常字符串
  （避免异常消息携带含 key/token 的 URL query）。
"""
from __future__ import annotations

import time
from typing import Any, Callable, Dict, Optional


class CircuitOpenError(RuntimeError):
    """熔断器未闭合（open 或 half_open 试探名额占用中）时抛出的安全异常。"""


class CircuitBreaker:
    """经典三态熔断器：closed -> open -> half_open -> closed。

    - closed：累计连续失败达到 threshold 次后进入 open。
    - open：持续 cooldown_sec 秒；冷却到期后首次查询/请求转入 half_open。
    - half_open：仅放行一次试探请求（并发/重复 allow_request 拒绝），试探成功回 closed，失败立即回 open。
    """

    def __init__(self, threshold: int = 3, cooldown_sec: float = 60, now_fn: Callable[[], float] = time.monotonic):
        if threshold < 1:
            raise ValueError("threshold must be >= 1")
        self.threshold = int(threshold)
        self.cooldown_sec = float(cooldown_sec)
        self.now_fn = now_fn
        self._state = "closed"
        self._failures = 0
        self._opened_at: Optional[float] = None
        self._half_open_in_flight = False

    def _refresh(self) -> None:
        if self._state == "open" and self._opened_at is not None:
            if (self.now_fn() - self._opened_at) >= self.cooldown_sec:
                self._state = "half_open"
                self._half_open_in_flight = False

    @property
    def state(self) -> str:
        self._refresh()
        return self._state

    def allow_request(self) -> bool:
        self._refresh()
        if self._state == "closed":
            return True
        if self._state == "open":
            return False
        # half_open：只允许一次在途试探
        if not self._half_open_in_flight:
            self._half_open_in_flight = True
            return True
        return False

    def record_success(self) -> None:
        self._failures = 0
        self._state = "closed"
        self._opened_at = None
        self._half_open_in_flight = False

    def record_failure(self) -> None:
        now = self.now_fn()
        if self._state == "half_open":
            self._state = "open"
            self._opened_at = now
            self._half_open_in_flight = False
            return
        self._failures += 1
        if self._failures >= self.threshold:
            self._state = "open"
            self._opened_at = now
        self._half_open_in_flight = False


def run_with_policy(fn: Callable[[], Any], retries: int = 2, backoff_sec: float = 0.05,
                    breaker: Optional[CircuitBreaker] = None,
                    sleep_fn: Callable[[float], None] = time.sleep) -> Any:
    """带指数退避重试与熔断策略执行 fn；全部失败抛出最后一次异常。

    第 i 次失败后的退避秒数为 backoff_sec * (2 ** i)（i 从 0 起）。
    breaker 拒绝放行时立即抛出 CircuitOpenError，不消耗重试次数也不 sleep。
    """
    retries = max(0, int(retries))
    for i in range(retries + 1):
        if breaker is not None and not breaker.allow_request():
            raise CircuitOpenError("circuit_open")
        try:
            result = fn()
        except Exception:
            if breaker is not None:
                breaker.record_failure()
            if i >= retries:
                raise
            sleep_fn(backoff_sec * (2 ** i))
        else:
            if breaker is not None:
                breaker.record_success()
            return result
    raise RuntimeError("unreachable")


class Adapter:
    """适配器基类：子类实现 probe() 执行一次数据源探活。"""

    name = "base"

    def __init__(self, name: Optional[str] = None):
        if name is not None:
            self.name = name

    def probe(self) -> Any:
        raise NotImplementedError

    def health(self, policy: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """执行一次带策略的健康检查，返回结构化字典；错误字段只写异常类型名。"""
        policy = dict(policy or {})
        start = time.monotonic()
        try:
            run_with_policy(self.probe, **policy)
        except Exception as exc:
            elapsed_ms = (time.monotonic() - start) * 1000.0
            etype = type(exc).__name__
            return {
                "adapter": self.name,
                "ok": False,
                "latency_ms": round(elapsed_ms, 3),
                "error_type": etype,
                "error": etype,
                "timestamp": time.time(),
            }
        elapsed_ms = (time.monotonic() - start) * 1000.0
        return {
            "adapter": self.name,
            "ok": True,
            "latency_ms": round(elapsed_ms, 3),
            "error_type": None,
            "error": None,
            "timestamp": time.time(),
        }


class SourceRegistry:
    """适配器动态注册表（支持热插拔）与批量健康度汇总。"""

    def __init__(self) -> None:
        self._adapters: Dict[str, Adapter] = {}

    def register(self, adapter: Adapter) -> Adapter:
        name = getattr(adapter, "name", None)
        if not name or not hasattr(adapter, "probe"):
            raise ValueError("adapter must have a non-empty name and probe()")
        self._adapters[name] = adapter
        return adapter

    def unregister(self, name: str) -> bool:
        return self._adapters.pop(name, None) is not None

    def check_all(self, policy: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        results = [ad.health(policy=policy) for ad in self._adapters.values()]
        healthy = sum(1 for r in results if r["ok"])
        return {
            "results": results,
            "by_name": {r["adapter"]: r for r in results},
            "healthy_count": healthy,
            "total": len(results),
            "timestamp": time.time(),
        }
