# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""liveness_audit.py — A2A 三平面（进程存活 / 总线 emit 新鲜度 / Git 同步与签名）解耦核验器。

纪律边界：
- 纯标准库、只读探测；git 仅调用 rev-parse / rev-list / log / status / ls-remote，
  并使用 --no-optional-locks 避免刷新 index 写盘；绝不 fetch/push/commit。
- 进程存活、总线 emit、远端同步是三件独立的事，不得单因果互推。
"""
from __future__ import annotations

import argparse
import collections
import csv
from datetime import datetime
import io
import json
import os
import re
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Sequence

DEFAULT_PATTERNS: Dict[str, List[str]] = {
    "workbuddy": [r"^workbuddy-app\.exe$", r"^workbuddy\.exe$"],
    "cairn": [r"cairn"],
    "hermes": [r"hermes"],
    "zcode": [r"^zcode\.exe$"],
    "wps": [r"^wps.*\.exe$"],
}

DEFAULT_BUS_NOTE = "总线无 emit 不等于节点进程死亡：静默仅表示无新件写入该总线，与进程是否存活相互独立。"
INDEPENDENCE_NOTE = "进程存活、总线 emit、远端同步是三件独立的事，不得单因果互推"


def _tasklist_names() -> List[str]:
    """调用 tasklist 并以 gbk(errors=replace) 解码 CSV，避免中文环境解码崩溃。"""
    proc = subprocess.run(["tasklist", "/FO", "CSV"], capture_output=True, timeout=20)
    raw = proc.stdout or b""
    text = raw.decode("gbk", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    return [r[0] for r in rows[1:] if r and r[0]]


def probe_processes(process_names: Optional[Sequence[str]] = None,
                    patterns: Optional[Dict[str, Sequence[str]]] = None) -> Dict[str, Dict[str, Any]]:
    """按正则（大小写不敏感）分类统计进程名，返回 count / matched_names(前10) / alive。"""
    names = list(process_names) if process_names is not None else _tasklist_names()
    pats = patterns if patterns is not None else DEFAULT_PATTERNS
    result: Dict[str, Dict[str, Any]] = {}
    for category, exprs in pats.items():
        compiled = [re.compile(p, re.IGNORECASE) for p in exprs]
        matched: List[str] = []
        count = 0
        for name in names:
            if any(rx.search(name) for rx in compiled):
                count += 1
                if name not in matched and len(matched) < 10:
                    matched.append(name)
        result[category] = {"count": count, "matched_names": matched, "alive": count > 0}
    return result


def _parse_bus_ts(ts: Any) -> Optional[float]:
    if not isinstance(ts, str) or not ts.strip():
        return None
    text = ts.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S %z", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.strptime(text, fmt).timestamp()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text).timestamp()
    except ValueError:
        return None


def probe_bus(bus_path: str, stale_min: float = 1440, now_ts: Optional[float] = None) -> Dict[str, Any]:
    """流式逐行读取总线 JSONL（O(1) 内存），统计行数与最后一条可解析 JSON 的新鲜度。"""
    out: Dict[str, Any] = {
        "path": str(bus_path),
        "exists": False,
        "lines": 0,
        "last_seq": None,
        "last_ts": None,
        "last_seat": None,
        "age_minutes": None,
        "freshness": "unknown",
        "note": DEFAULT_BUS_NOTE,
    }
    if not os.path.isfile(bus_path):
        return out
    out["exists"] = True
    last_obj: Optional[Dict[str, Any]] = None
    with open(bus_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            out["lines"] += 1
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict):
                last_obj = obj
    if last_obj is None:
        return out
    out["last_seq"] = last_obj.get("seq")
    out["last_ts"] = last_obj.get("ts")
    out["last_seat"] = last_obj.get("seat", last_obj.get("from"))
    epoch = _parse_bus_ts(last_obj.get("ts"))
    if epoch is not None:
        now = float(now_ts) if now_ts is not None else time.time()
        age = (now - epoch) / 60.0
        out["age_minutes"] = round(age, 2)
        out["freshness"] = "fresh" if age <= stale_min else "stale"
    return out


def _git(repo_path: str, args: Sequence[str], timeout: int = 15) -> subprocess.CompletedProcess:
    cmd = ["git", "--no-optional-locks", "-C", str(repo_path)] + list(args)
    return subprocess.run(cmd, capture_output=True, timeout=timeout)


def probe_git(repo_path: str) -> Dict[str, Any]:
    """只读核验本地 HEAD、本地缓存 origin/main、ahead/behind、签名与工作区脏行数（不联网）。"""
    out: Dict[str, Any] = {
        "repo": str(repo_path),
        "head": None,
        "origin_main": None,
        "behind": None,
        "ahead": None,
        "synced_to_local_origin": None,
        "signed_G": 0,
        "unsigned_N_or_other": 0,
        "dirty_count": 0,
        "note": "仅对比本地缓存的 origin/main 引用，未联网 fetch/ls-remote，不代表远端当前 HEAD。",
    }
    try:
        r_head = _git(repo_path, ["rev-parse", "HEAD"])
        r_org = _git(repo_path, ["rev-parse", "origin/main"])
        if r_head.returncode != 0:
            out["error"] = "git_rev_parse_head_failed"
            return out
        out["head"] = r_head.stdout.decode("utf-8", "replace").strip()
        if r_org.returncode == 0:
            out["origin_main"] = r_org.stdout.decode("utf-8", "replace").strip()
            r_cnt = _git(repo_path, ["rev-list", "--left-right", "--count", "origin/main...HEAD"])
            if r_cnt.returncode == 0:
                parts = r_cnt.stdout.decode("utf-8", "replace").strip().split()
                if len(parts) >= 2:
                    # origin/main...HEAD 左侧为 origin/main 独有提交(behind)，右侧为 HEAD 独有提交(ahead)
                    out["behind"] = int(parts[0])
                    out["ahead"] = int(parts[1])
        r_sig = _git(repo_path, ["log", "-10", "--format=%G?"])
        if r_sig.returncode == 0:
            sigs = [x for x in r_sig.stdout.decode("utf-8", "replace").splitlines() if x.strip()]
            out["signed_G"] = sum(1 for x in sigs if x.strip() == "G")
            out["unsigned_N_or_other"] = sum(1 for x in sigs if x.strip() != "G")
        r_st = _git(repo_path, ["status", "--porcelain"])
        if r_st.returncode == 0:
            text = r_st.stdout.decode("utf-8", "replace")[:5000]
            out["dirty_count"] = sum(1 for ln in text.splitlines() if ln.strip())
        if out["behind"] is not None and out["ahead"] is not None:
            out["synced_to_local_origin"] = (out["behind"] == 0 and out["ahead"] == 0)
    except (OSError, subprocess.SubprocessError) as exc:
        out["error"] = type(exc).__name__
    return out


def check_remote_ls_remote(repo_path: str, timeout: int = 10) -> Dict[str, Any]:
    """联网只读 ls-remote 核验远端 refs/heads/main；先试直连(清代理)，失败再用默认环境代理。"""
    attempts = [
        ("direct_no_proxy", ["-c", "http.proxy="]),
        ("default_env_proxy", []),
    ]
    for label, extra in attempts:
        cmd = ["git"] + extra + ["-C", str(repo_path), "ls-remote", "origin", "refs/heads/main"]
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError) as exc:
            last_err = type(exc).__name__
            continue
        if p.returncode == 0:
            lines = p.stdout.decode("utf-8", "replace").strip().splitlines()
            sha = lines[0].split()[0] if lines and lines[0].split() else None
            return {
                "ok": True,
                "channel": label,
                "remote_head": sha,
                "note": "通过 ls-remote 实测远端 refs/heads/main（只读，未 fetch）。",
            }
        last_err = "returncode_%d" % p.returncode
    return {
        "ok": False,
        "channel": "all_failed",
        "remote_head": None,
        "error_type": last_err if "last_err" in locals() else "unknown",
        "note": "ls-remote 双通道均失败（不回显 stderr 以防 URL 凭据泄漏）。",
    }


def _safe_check_summary(val: Dict[str, Any]) -> Dict[str, Any]:
    summary: Dict[str, Any] = {"pass": bool(val.get("pass"))}
    for k, v in val.items():
        if k == "pass":
            continue
        if isinstance(v, (int, float, bool)) or v is None:
            summary[k] = v
        elif isinstance(v, str) and len(v) <= 120:
            summary[k] = v
        elif isinstance(v, list) and len(v) <= 20 and all(isinstance(x, str) for x in v):
            summary[k] = v
    return summary


def analyze_heartbeat_log(log_path: str, process_info: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """读取心跳日志最后 5 条 JSON，检查旧席位名规则误报与 registry 缺失计数。"""
    out: Dict[str, Any] = {
        "path": str(log_path),
        "exists": os.path.isfile(log_path),
        "total_lines": 0,
        "entries_read": 0,
        "last_seq": None,
        "last_ts": None,
        "last_status": None,
        "checks": {},
        "pass_trend": [],
        "registry_missing_count": None,
        "stale_seat_name_rule": False,
        "stale_seat_note": "",
    }
    if not out["exists"]:
        return out
    dq: collections.deque = collections.deque(maxlen=5)
    with open(log_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            out["total_lines"] += 1
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except ValueError:
                continue
            if isinstance(obj, dict):
                dq.append(obj)
    out["entries_read"] = len(dq)
    for e in dq:
        checks = e.get("checks") if isinstance(e.get("checks"), dict) else {}
        failed = sorted(k for k, v in checks.items() if isinstance(v, dict) and not v.get("pass"))
        out["pass_trend"].append({"seq": e.get("seq"), "status": e.get("status"), "failed_checks": failed})
    if not dq:
        return out
    last = dq[-1]
    out["last_seq"] = last.get("seq")
    out["last_ts"] = last.get("ts")
    out["last_status"] = last.get("status")
    checks = last.get("checks") if isinstance(last.get("checks"), dict) else {}
    out["checks"] = {k: _safe_check_summary(v) for k, v in checks.items() if isinstance(v, dict)}
    reg = checks.get("registry") or {}
    if isinstance(reg.get("ok"), int) and isinstance(reg.get("total"), int):
        out["registry_missing_count"] = reg["total"] - reg["ok"]
    seats = checks.get("seats") or {}
    missing = seats.get("missing") or []
    wb_alive = bool(((process_info or {}).get("workbuddy") or {}).get("alive"))
    if seats.get("pass") is False and wb_alive and "WorkBuddy.exe" in missing:
        out["stale_seat_name_rule"] = True
        out["stale_seat_note"] = (
            "旧规则查 WorkBuddy.exe 而本机实际运行 WorkBuddy-app.exe；"
            "进程 plane 已证实 workbuddy 存活，seats.pass=False 属陈旧席位名口径误报。"
        )
    return out


def audit(bus_path: Optional[str] = None, repos: Optional[Sequence[str]] = None,
          heartbeat_log: Optional[str] = None, online: bool = False) -> Dict[str, Any]:
    """汇总三平面核验结果，各自独立成结论，不做单因果互推。"""
    try:
        procs = probe_processes()
        proc_plane = {k: v["alive"] for k, v in procs.items()}
        proc_conclusion = "已探测本机进程：" + ", ".join(
            "%s=%s" % (k, "alive" if v["alive"] else "absent") for k, v in procs.items())
    except Exception as exc:
        procs = {}
        proc_plane = {}
        proc_conclusion = "进程探测失败：" + type(exc).__name__

    bus = probe_bus(bus_path) if bus_path else {"skipped": True}
    bus_plane = bus if bus.get("skipped") else {
        "exists": bus["exists"], "lines": bus["lines"], "last_seq": bus["last_seq"],
        "last_ts": bus["last_ts"], "age_minutes": bus["age_minutes"],
        "freshness": bus["freshness"], "note": bus["note"],
    }

    git_map: Dict[str, Any] = {}
    for r in (repos or []):
        g = probe_git(r)
        if online:
            rem = check_remote_ls_remote(r)
            g["remote_check"] = rem
            if rem.get("ok") and g.get("head") is not None:
                g["matches_remote_head"] = (g["head"] == rem["remote_head"])
        git_map[str(r)] = g
    git_plane = {
        str(r): {
            "head": v.get("head"),
            "origin_main": v.get("origin_main"),
            "ahead": v.get("ahead"),
            "behind": v.get("behind"),
            "synced_to_local_origin": v.get("synced_to_local_origin"),
            "dirty_count": v.get("dirty_count"),
            "unsigned_N_or_other": v.get("unsigned_N_or_other"),
            **({"matches_remote_head": v["matches_remote_head"]} if "matches_remote_head" in v else {}),
        }
        for r, v in git_map.items()
    }
    hb = analyze_heartbeat_log(heartbeat_log, process_info=procs) if heartbeat_log else {"skipped": True}
    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "online": bool(online),
        "note": INDEPENDENCE_NOTE,
        "planes": {
            "process": {"summary": proc_plane, "conclusion": proc_conclusion},
            "bus_emit": bus_plane,
            "git_sync": git_plane,
        },
        "processes": procs,
        "bus": bus,
        "git": git_map,
        "heartbeat": hb,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="A2A 三平面存活/emit/同步解耦审计（只读）")
    parser.add_argument("--bus", default=None, help="共享交换区 bus.jsonl 路径")
    parser.add_argument("--repo", action="append", default=None, help="仓库路径（可多次指定）")
    parser.add_argument("--heartbeat-log", default=None, help="幻16 heartbeat.jsonl 路径")
    parser.add_argument("--online", action="store_true", help="显式联网执行只读 ls-remote 对比远端")
    parser.add_argument("--json-out", default=None, help="可选 JSON 落盘路径")
    args = parser.parse_args(argv)
    result = audit(bus_path=args.bus, repos=args.repo, heartbeat_log=args.heartbeat_log, online=args.online)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
