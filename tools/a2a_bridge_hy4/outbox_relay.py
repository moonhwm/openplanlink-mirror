# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""outbox_relay.py — 事件溯源 Transactional Outbox、DLQ 非破坏重放与 Saga 补偿工单器。

纯标准库；所有文件写入均限定在调用方显式提供的 work_dir 内。
不执行任何外部命令、网络写操作或扣费动作；Saga 补偿只生成待审批计划。
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import pathlib
import sys
import tempfile
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

OUTBOX_FILE = "outbox.jsonl"
STATE_FILE = "outbox_state.jsonl"
DLQ_FILE = "dlq.jsonl"
REPLAY_FILE = "replay_journal.jsonl"
PLAN_FILE = "compensation_plans.jsonl"


def _now_pair(now: Any = None) -> Tuple[str, float]:
    """返回 (ISO 时间字符串, epoch 秒)。兼容 None / 秒时间戳 / datetime / ISO 字符串。"""
    if now is None:
        ts = time.time()
        return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds"), ts
    if isinstance(now, (int, float)):
        ts = float(now)
        return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds"), ts
    if isinstance(now, datetime):
        dt = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
        return dt.isoformat(), dt.timestamp()
    if isinstance(now, str):
        try:
            dt = datetime.fromisoformat(now)
            if dt.tzinfo is None:
                dt = dt.astimezone()
            return dt.isoformat(), dt.timestamp()
        except ValueError:
            return now, time.time()
    return str(now), time.time()


def _append_jsonl(work_dir: pathlib.Path, name: str, obj: dict) -> None:
    work_dir.mkdir(parents=True, exist_ok=True)
    line = json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"
    with open(work_dir / name, "a", encoding="utf-8") as f:
        f.write(line)


def _read_jsonl(work_dir: pathlib.Path, name: str) -> List[dict]:
    fp = work_dir / name
    if not fp.exists():
        return []
    out: List[dict] = []
    with open(fp, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                v = json.loads(line)
                if isinstance(v, dict):
                    out.append(v)
            except json.JSONDecodeError:
                continue
    return out


def _payload_hash(payload: dict) -> str:
    s = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha3_512(s.encode("utf-8")).hexdigest()


def _work_dir(work_dir: Any) -> pathlib.Path:
    if not str(work_dir):
        raise ValueError("work_dir must be a non-empty explicit path")
    return pathlib.Path(work_dir).expanduser().resolve()


def append_outbox(work_dir: Any, event_type: str, source: str, payload: dict,
                  idempotency_key: Optional[str] = None, now: Any = None) -> dict:
    """幂等追加事件到 outbox.jsonl。相同 idempotency_key 已存在时返回原记录并标 deduplicated=True。"""
    wd = _work_dir(work_dir)
    ph = _payload_hash(payload if isinstance(payload, dict) else {"value": payload})
    key = idempotency_key or (event_type + ":" + ph)
    existing = _read_jsonl(wd, OUTBOX_FILE)
    for rec in existing:
        if rec.get("idempotency_key") == key and not rec.get("is_replay"):
            dup = dict(rec)
            dup["deduplicated"] = True
            return dup
    ts_iso, ts_epoch = _now_pair(now)
    oid = "out-" + hashlib.sha3_512(f"{key}|{len(existing)}|{ts_iso}".encode("utf-8")).hexdigest()[:20]
    rec = {
        "outbox_id": oid,
        "seq": len(existing) + 1,
        "ts": ts_iso,
        "ts_epoch": round(ts_epoch, 6),
        "type": str(event_type),
        "source": str(source),
        "payload": payload if isinstance(payload, dict) else {"value": payload},
        "payload_sha3_512": ph,
        "idempotency_key": key,
        "state": "PENDING",
        "attempts": 0,
        "replay_of": None,
        "is_replay": False,
    }
    _append_jsonl(wd, OUTBOX_FILE, rec)
    out = dict(rec)
    out["deduplicated"] = False
    return out


def load_events(work_dir: Any) -> List[dict]:
    """读取全部 outbox 事件（只读）。"""
    return _read_jsonl(_work_dir(work_dir), OUTBOX_FILE)


def load_states(work_dir: Any) -> Dict[str, dict]:
    """由状态迁移流推导每个 outbox_id 的最新状态（只读）。"""
    wd = _work_dir(work_dir)
    latest: Dict[str, dict] = {}
    for rec in _read_jsonl(wd, OUTBOX_FILE):
        latest[rec["outbox_id"]] = {
            "outbox_id": rec["outbox_id"],
            "state": "PENDING",
            "attempts": int(rec.get("attempts", 0)),
            "next_attempt_ts": 0.0,
            "error_type": None,
        }
    for st in _read_jsonl(wd, STATE_FILE):
        oid = st.get("outbox_id")
        if oid in latest:
            latest[oid] = dict(st)
    return latest


def _record_transition(wd: pathlib.Path, oid: str, state: str, attempts: int,
                       ts_iso: str, error_type: Optional[str] = None,
                       next_attempt_ts: float = 0.0) -> None:
    _append_jsonl(wd, STATE_FILE, {
        "outbox_id": oid,
        "ts": ts_iso,
        "state": state,
        "attempts": attempts,
        "next_attempt_ts": round(next_attempt_ts, 6),
        "error_type": error_type,
    })


def relay_once(work_dir: Any, handlers: Dict[str, Callable[[dict], Any]],
               max_retries: int = 3, now: Any = None, backoff_sec: float = 0.0) -> dict:
    """对到期 PENDING/RETRY 事件执行一次投递。

    handler 抛异常或返回 False 视为本次失败；其余返回值视为成功。
    达到 max_retries 后记入 DLQ（追加 dlq.jsonl，不删原事件）。
    返回统计 dict（done / retried / dlq / processed）。
    """
    wd = _work_dir(work_dir)
    ts_iso, ts_epoch = _now_pair(now)
    max_retries = max(1, int(max_retries))
    latest = load_states(wd)
    stats = {"done": 0, "retried": 0, "dlq": 0, "processed": 0}
    for rec in load_events(wd):
        st = latest.get(rec["outbox_id"], {})
        if st.get("state") not in ("PENDING", "RETRY"):
            continue
        if float(st.get("next_attempt_ts") or 0.0) > ts_epoch:
            continue
        stats["processed"] += 1
        handler = handlers.get(rec.get("type"))
        attempts = int(st.get("attempts", 0)) + 1
        err_type: Optional[str] = None
        if handler is None:
            err_type = "NoHandlerError"
        else:
            try:
                ret = handler(rec)
                if ret is False:
                    err_type = "HandlerReturnedFalse"
            except Exception as exc:  # 只留异常类型名，防异常消息泄露敏感参数
                err_type = type(exc).__name__
        if err_type is None:
            _record_transition(wd, rec["outbox_id"], "DONE", attempts, ts_iso)
            latest[rec["outbox_id"]]["state"] = "DONE"
            latest[rec["outbox_id"]]["attempts"] = attempts
            stats["done"] += 1
        elif attempts >= max_retries:
            _record_transition(wd, rec["outbox_id"], "DLQ", attempts, ts_iso, err_type)
            latest[rec["outbox_id"]]["state"] = "DLQ"
            latest[rec["outbox_id"]]["attempts"] = attempts
            _append_jsonl(wd, DLQ_FILE, {
                "outbox_id": rec["outbox_id"],
                "idempotency_key": rec["idempotency_key"],
                "ts": ts_iso,
                "attempts": attempts,
                "last_error_type": err_type,
                "payload_sha3_512": rec["payload_sha3_512"],
            })
            stats["dlq"] += 1
        else:
            nxt = ts_epoch + max(0.0, backoff_sec) * (2 ** (attempts - 1))
            _record_transition(wd, rec["outbox_id"], "RETRY", attempts, ts_iso, err_type, nxt)
            latest[rec["outbox_id"]]["state"] = "RETRY"
            latest[rec["outbox_id"]]["attempts"] = attempts
            latest[rec["outbox_id"]]["next_attempt_ts"] = nxt
            stats["retried"] += 1
    return stats


def replay_dlq(work_dir: Any, idempotency_key: str, operator: str = "workbuddy-hy4",
               confirm: bool = False, now: Any = None) -> dict:
    """DLQ 非破坏重放。confirm=False 纯 dry-run（不创建/修改任何文件）。"""
    wd = _work_dir(work_dir)
    dlq_items = [x for x in _read_jsonl(wd, DLQ_FILE) if x.get("idempotency_key") == idempotency_key]
    if not dlq_items:
        return {"ok": False, "dry_run": not confirm, "reason": "not_in_dlq",
                "idempotency_key": idempotency_key}
    if not confirm:
        return {
            "ok": True,
            "dry_run": True,
            "would_replay": True,
            "idempotency_key": idempotency_key,
            "dlq_entry_count": len(dlq_items),
            "note": "dry-run 未写入任何文件；confirm=True 才追加新投递记录且保留原 DLQ",
        }
    last_dlq = dlq_items[-1]
    originals = [e for e in load_events(wd)
                 if e.get("outbox_id") == last_dlq.get("outbox_id")]
    if not originals:
        return {"ok": False, "dry_run": False, "reason": "origin_outbox_missing"}
    src = originals[0]
    ts_iso, ts_epoch = _now_pair(now)
    existing_count = len(load_events(wd))
    new_id = "rpl-" + hashlib.sha3_512(
        f"{idempotency_key}|{operator}|{existing_count}|{ts_epoch}".encode("utf-8")
    ).hexdigest()[:20]
    new_rec = {
        "outbox_id": new_id,
        "seq": existing_count + 1,
        "ts": ts_iso,
        "ts_epoch": round(ts_epoch, 6),
        "type": src["type"],
        "source": src["source"],
        "payload": src["payload"],
        "payload_sha3_512": src["payload_sha3_512"],
        "idempotency_key": idempotency_key,
        "state": "PENDING",
        "attempts": 0,
        "replay_of": src["outbox_id"],
        "is_replay": True,
        "replayed_by": str(operator)[:80],
    }
    _append_jsonl(wd, OUTBOX_FILE, new_rec)
    _append_jsonl(wd, REPLAY_FILE, {
        "ts": ts_iso,
        "operator": str(operator)[:80],
        "idempotency_key": idempotency_key,
        "replay_outbox_id": new_id,
        "replay_of": src["outbox_id"],
    })
    return {
        "ok": True,
        "dry_run": False,
        "new_outbox_id": new_id,
        "replay_of": src["outbox_id"],
        "original_dlq_preserved": True,
    }


def plan_saga_compensation(work_dir: Any, saga_id: str, completed_steps: list,
                           reason: str = "", now: Any = None) -> dict:
    """生成 Saga 逆序补偿审批工单（恒为 AWAITING_APPROVAL，绝不自动执行外部动作）。"""
    wd = _work_dir(work_dir)
    ts_iso, _ = _now_pair(now)
    steps = list(completed_steps or [])
    comp_steps = []
    for rev_idx, original in enumerate(reversed(steps)):
        comp_steps.append({
            "order": rev_idx + 1,
            "compensate_step_index": len(steps) - 1 - rev_idx,
            "original_step": original,
            "action": "compensate",
            "requires_approval": True,
        })
    pid = "sagaplan-" + hashlib.sha3_512(
        f"{saga_id}|{ts_iso}|{len(steps)}".encode("utf-8")
    ).hexdigest()[:20]
    plan = {
        "plan_id": pid,
        "saga_id": str(saga_id)[:200],
        "ts": ts_iso,
        "status": "AWAITING_APPROVAL",
        "reason": str(reason)[:500],
        "compensation_steps": comp_steps,
        "approvals": {
            "proposer": "workbuddy-hy4",
            "committee_review": None,
            "sovereign_decision": None,
        },
        "execution_performed": False,
    }
    _append_jsonl(wd, PLAN_FILE, plan)
    return plan


def self_test() -> dict:
    """在系统临时目录内完成闭环自检，不遗留外部状态。"""
    with tempfile.TemporaryDirectory() as td:
        a = append_outbox(td, "ok_ev", "selftest", {"x": 1}, idempotency_key="k-ok")
        b = append_outbox(td, "ok_ev", "selftest", {"x": 1}, idempotency_key="k-ok")
        assert a["outbox_id"] == b["outbox_id"] and b["deduplicated"]
        append_outbox(td, "bad_ev", "selftest", {"x": 2}, idempotency_key="k-bad")
        h_ok = lambda ev: True
        def h_bad(ev):
            raise RuntimeError("simulated failure with sensitive token-like detail")
        for _ in range(3):
            st = relay_once(td, {"ok_ev": h_ok, "bad_ev": h_bad}, max_retries=3)
        assert st["dlq"] == 1, st
        before = {p.name: p.read_bytes() for p in pathlib.Path(td).iterdir()}
        dry = replay_dlq(td, "k-bad", confirm=False)
        after = {p.name: p.read_bytes() for p in pathlib.Path(td).iterdir()}
        assert dry["dry_run"] and before == after
        real = replay_dlq(td, "k-bad", confirm=True)
        assert real["ok"] and real["original_dlq_preserved"]
        st2 = relay_once(td, {"bad_ev": lambda ev: True}, max_retries=3)
        assert st2["done"] == 1, st2
        plan = plan_saga_compensation(td, "S1", [{"name": "reserve"}, {"name": "pay"}, {"name": "ship"}], "dlq test")
        assert plan["status"] == "AWAITING_APPROVAL"
        assert [s["compensate_step_index"] for s in plan["compensation_steps"]] == [2, 1, 0]
    return {"ok": True, "message": "outbox_relay self-test PASS"}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Transactional Outbox / DLQ / Saga approval planner")
    ap.add_argument("--work-dir", default=None, help="状态目录（不使用模块所在目录）")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        print(json.dumps(self_test(), ensure_ascii=False))
        return 0
    ap.error("请使用 --self-test 或在代码中导入模块并指定 --work-dir")
    return 2


if __name__ == "__main__":
    sys.exit(main())
