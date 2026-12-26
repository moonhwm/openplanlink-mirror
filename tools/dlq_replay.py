#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""dlq_replay.py —— 死信队列非破坏性重放与指数退避控制（SDD：规范见 tools/spec/spec-dlq_replay.md）。

增量定位：补充既有 event_driven.py 死信重放的「非破坏性重放（ack 后才移除）」与「退避间隔」能力。
本模块只处理调用方显式指定的目录/文件（默认系统临时目录下子目录），不读取任何凭据。
SPDX-License-Identifier: AGPL-3.0-only
"""
import json
import os
import pathlib
import tempfile
import time

DEFAULT_DIR = pathlib.Path(tempfile.gettempdir()) / "opl_dlq_replay"


def compute_backoff(tries, base=2.0, cap=60.0):
    """指数退避间隔（秒）：base * 2^(tries-1)，不超过 cap；tries<=1 时返回 base 与 cap 的较小值。"""
    t = max(1, int(tries))
    return min(float(cap), float(base) * (2 ** (t - 1)))


def _path(path=None):
    return pathlib.Path(path) if path else DEFAULT_DIR / "dlq.jsonl"


def read_dlq(path=None):
    """读取死信清单（非破坏性，不删除文件）；文件不存在返回空列表。"""
    p = _path(path)
    if not p.exists():
        return []
    items = []
    with open(p, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                items.append(json.loads(line))
    return items


def write_dlq(items, path=None):
    """原子写入死信清单：先写临时文件再替换，避免中途崩溃丢消息。"""
    p = _path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    os.replace(tmp, p)
    return len(items)


def replay_dlq(handler, items=None, max_retries=3, path=None, sleep_fn=time.sleep, now=None):
    """非破坏性重放：仅 handler 返回 {"ok": True} 的事件出队；异常/失败保留并 tries+1。

    返回 {"acked": 成功数, "kept": 保留数, "exhausted": 达上限仍保留数, "remaining": 剩余列表}
    """
    current = read_dlq(path) if items is None else [dict(x) for x in items]
    remaining, acked, exhausted = [], 0, 0
    for ev in current:
        tries = int(ev.get("tries", 0))
        if tries >= max_retries:
            remaining.append(ev)
            exhausted += 1
            continue
        ok = False
        try:
            r = handler(ev)
            ok = bool(isinstance(r, dict) and r.get("ok"))
        except Exception:
            ok = False
        if ok:
            acked += 1
        else:
            ev2 = dict(ev)
            ev2["tries"] = tries + 1
            remaining.append(ev2)
            if ev2["tries"] >= max_retries:
                exhausted += 1
    if path is not None or items is None:
        write_dlq(remaining, path)
    return {"acked": acked, "kept": len(remaining), "exhausted": exhausted, "remaining": remaining}


if __name__ == "__main__":
    import shutil
    d = pathlib.Path(tempfile.mkdtemp(prefix="dlq_replay_selftest_"))
    try:
        p = d / "dlq.jsonl"
        write_dlq([
            {"key": "k1", "type": "state_change", "source": "test", "tries": 0},
            {"key": "k2", "type": "state_change", "source": "test", "tries": 0},
        ], p)
        def h(ev):
            return {"ok": ev["key"] == "k1"}
        r1 = replay_dlq(h, path=p)
        assert r1["acked"] == 1 and r1["kept"] == 1 and r1["remaining"][0]["tries"] == 1, r1
        r2 = replay_dlq(lambda e: (_ for _ in ()).throw(RuntimeError("boom")), path=p, max_retries=2)
        assert r2["kept"] == 1 and r2["exhausted"] == 1, r2
        assert read_dlq(p) == r2["remaining"]
        assert compute_backoff(1) <= compute_backoff(2) <= compute_backoff(10) == 60.0
        print("dlq_replay SELFTEST PASS", r1["acked"], r2["exhausted"])
    finally:
        shutil.rmtree(d, ignore_errors=True)
