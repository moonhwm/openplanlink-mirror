#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Local task-state candidate with bounded retries and idempotency.

This module is deliberately process-local. It does not persist state, start a
worker, or claim distributed exactly-once delivery. A production adapter must
back the registry with a transactional store and a durable timeout reaper.
"""
from __future__ import annotations

import math
import threading
import time

STATES = ("queued", "running", "succeeded", "failed", "cancelled")
TERMINAL_STATES = frozenset(("succeeded", "cancelled"))
MAX_RETRY = 3
TIMEOUT_S = 120.0
DEFAULT_RETENTION_S = 86_400.0
DEFAULT_MAX_ENTRIES = 10_000
MAX_TASK_ID_BYTES = 128
MAX_IDEMPOTENCY_KEY_BYTES = 256


def _validate_identifier(value, name, max_bytes):
    if not isinstance(value, str) or not value:
        raise ValueError("%s must be a non-empty string" % name)
    encoded = value.encode("utf-8", "strict")
    if len(encoded) > max_bytes:
        raise ValueError("%s exceeds byte limit" % name)
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("%s contains a control character" % name)


class TaskState:
    def __init__(self, task_id, idem_key, clock=time.monotonic,
                 timeout_s=TIMEOUT_S, on_cancel=None):
        _validate_identifier(task_id, "task_id", MAX_TASK_ID_BYTES)
        _validate_identifier(idem_key, "idem_key", MAX_IDEMPOTENCY_KEY_BYTES)
        if isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)):
            raise TypeError("timeout_s must be numeric")
        if not math.isfinite(float(timeout_s)) or float(timeout_s) <= 0:
            raise ValueError("timeout_s must be finite and positive")
        if on_cancel is not None and not callable(on_cancel):
            raise TypeError("on_cancel must be callable")

        self.task_id = task_id
        self.idem_key = idem_key
        self.state = "queued"
        self.retries = 0
        self._clock = clock
        self._timeout_s = float(timeout_s)
        self.ts = self._now()
        self.terminal_reason = None
        self.cancel_callback_failed = False
        self._on_cancel = on_cancel
        self._lock = threading.RLock()

    def _now(self):
        value = self._clock()
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("clock must return a numeric timestamp")
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("clock must return a finite timestamp")
        return value

    def _mark_timed_out_locked(self, now):
        retry_wait = self.state == "failed" and self.retries < MAX_RETRY
        if self.state not in ("queued", "running") and not retry_wait:
            return False, None
        if now - self.ts < self._timeout_s:
            return False, None
        self.state = "cancelled"
        self.ts = now
        self.terminal_reason = "timeout"
        return True, self._on_cancel

    def _run_cancel_callback(self, callback, reason):
        if callback is None:
            return
        try:
            callback(self.task_id, reason)
        except Exception:
            # Cancellation state stays terminal even if a local adapter fails.
            with self._lock:
                self.cancel_callback_failed = True

    def transition(self, to):
        """Apply a legal transition, enforcing the deadline before it."""
        legal = {
            "queued": ("running", "cancelled"),
            "running": ("succeeded", "failed", "cancelled"),
            "failed": ("cancelled",),
            "succeeded": (),
            "cancelled": (),
        }
        callback = None
        callback_reason = None
        with self._lock:
            now = self._now()
            expired, callback = self._mark_timed_out_locked(now)
            if expired:
                result = (False, "timeout")
                callback_reason = "timeout"
            elif (to not in legal.get(self.state, ()) or
                  self.state == "failed" and self.retries >= MAX_RETRY):
                result = (False, "非法转移 %s→%s" % (self.state, to))
            else:
                self.state = to
                self.ts = now
                if to == "cancelled":
                    self.terminal_reason = "cancelled"
                    callback = self._on_cancel
                    callback_reason = "cancelled"
                elif to == "failed" and self.retries >= MAX_RETRY:
                    self.terminal_reason = "retry_exhausted"
                elif to in ("running", "succeeded", "failed"):
                    self.terminal_reason = None
                result = (True, "ok")
        self._run_cancel_callback(callback, callback_reason)
        return result

    def fail_retry(self):
        """Count one retry and refresh its timeout window; max is three."""
        callback = None
        with self._lock:
            now = self._now()
            expired, callback = self._mark_timed_out_locked(now)
            if expired:
                result = (False, "timeout")
            elif self.state != "failed":
                result = (False, "非 failed 态不可重试")
            elif self.retries >= MAX_RETRY:
                result = (False, "已达重试上限 %d" % MAX_RETRY)
            else:
                self.retries += 1
                self.state = "running"
                self.ts = now
                self.terminal_reason = None
                result = (True, "重试 %d/%d" % (self.retries, MAX_RETRY))
        self._run_cancel_callback(callback, "timeout" if callback else None)
        return result

    def timed_out(self):
        """Cancel expired queued/running work and signal its adapter once."""
        with self._lock:
            expired, callback = self._mark_timed_out_locked(self._now())
        if expired:
            self._run_cancel_callback(callback, "timeout")
        return expired

    def is_prunable(self, now, retention_s):
        with self._lock:
            retry_exhausted = self.state == "failed" and self.retries >= MAX_RETRY
            terminal = self.state in TERMINAL_STATES or retry_exhausted
            return terminal and now - self.ts >= retention_s


class TaskRegistry:
    """Thread-safe process-local idempotency registry with bounded retention."""
    def __init__(self, clock=time.monotonic, retention_s=DEFAULT_RETENTION_S,
                 max_entries=DEFAULT_MAX_ENTRIES):
        if isinstance(retention_s, bool) or not isinstance(retention_s, (int, float)):
            raise TypeError("retention_s must be numeric")
        if not math.isfinite(float(retention_s)) or float(retention_s) <= 0:
            raise ValueError("retention_s must be finite and positive")
        if isinstance(max_entries, bool) or not isinstance(max_entries, int) or max_entries < 1:
            raise ValueError("max_entries must be a positive integer")
        self._clock = clock
        self._retention_s = float(retention_s)
        self._max_entries = max_entries
        self._by_key = {}
        self._by_id = {}
        self._lock = threading.RLock()

    def _now(self):
        value = self._clock()
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("clock must return a numeric timestamp")
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("clock must return a finite timestamp")
        return value

    def _prune_locked(self, now):
        expired_ids = []
        for task_id, task in self._by_id.items():
            if task.is_prunable(now, self._retention_s):
                expired_ids.append(task_id)
        for task_id in expired_ids:
            task = self._by_id.pop(task_id)
            if self._by_key.get(task.idem_key) is task:
                del self._by_key[task.idem_key]

    def submit(self, task_id, idem_key, on_cancel=None):
        _validate_identifier(task_id, "task_id", MAX_TASK_ID_BYTES)
        _validate_identifier(idem_key, "idem_key", MAX_IDEMPOTENCY_KEY_BYTES)
        with self._lock:
            self._prune_locked(self._now())
            existing_id = self._by_id.get(task_id)
            if existing_id is not None:
                if existing_id.idem_key != idem_key:
                    raise ValueError("task_id already belongs to a different idempotency key")
                return existing_id, False
            existing = self._by_key.get(idem_key)
            if existing is not None:
                return existing, False
            if len(self._by_id) >= self._max_entries:
                raise OverflowError("task registry capacity reached")
            task = TaskState(task_id, idem_key, clock=self._clock,
                             on_cancel=on_cancel)
            self._by_key[idem_key] = task
            self._by_id[task_id] = task
            return task, True

    def expire_timeouts(self):
        with self._lock:
            tasks = list(self._by_id.values())
        return [task.task_id for task in tasks if task.timed_out()]


def demo():
    registry = TaskRegistry()
    task, created = registry.submit("demo-1", "idem-demo-1")
    duplicate, duplicate_created = registry.submit("demo-2", "idem-demo-1")
    print("dedupe:", created, duplicate_created, task is duplicate)
    task.transition("running")
    outcomes = []
    for _ in range(MAX_RETRY + 1):
        task.transition("failed")
        ok, note = task.fail_retry()
        outcomes.append((task.retries, task.state, note))
        if not ok:
            break
    print("continuous failures:", outcomes)
    return task


if __name__ == "__main__":
    demo()
