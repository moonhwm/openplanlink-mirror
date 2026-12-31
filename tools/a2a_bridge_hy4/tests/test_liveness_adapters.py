# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""test_liveness_adapters.py — liveness_audit 与 adapter_health 的离线确定性单测。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import adapter_health as ah  # noqa: E402
import liveness_audit as la  # noqa: E402


def _git(repo: str, *args: str) -> str:
    p = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", repo] + list(args),
        capture_output=True, text=True, timeout=20,
    )
    if p.returncode != 0:
        raise AssertionError("git failed: %s" % args)
    return p.stdout.strip()


class LivenessAuditTests(unittest.TestCase):
    def test_probe_processes_workbuddy_new_name_vs_stale_rule(self):
        names = ["WorkBuddy-app.exe", "python.exe", "wps365-cli.exe"]
        res = la.probe_processes(names)
        self.assertTrue(res["workbuddy"]["alive"])
        self.assertEqual(res["workbuddy"]["count"], 1)
        self.assertEqual(res["workbuddy"]["matched_names"], ["WorkBuddy-app.exe"])
        self.assertFalse(res["cairn"]["alive"])
        self.assertTrue(res["wps"]["alive"])
        old_rule = la.probe_processes(names, patterns={"wb": [r"^WorkBuddy\.exe$"]})
        self.assertFalse(old_rule["wb"]["alive"])
        self.assertEqual(old_rule["wb"]["count"], 0)
        case_ins = la.probe_processes(["WORKBUDDY-APP.EXE"])
        self.assertTrue(case_ins["workbuddy"]["alive"])

    def test_probe_bus_fresh_stale_empty_and_missing(self):
        tz = timezone(timedelta(hours=8))
        base_dt = datetime(2026, 12, 26, 8, 48, 29, tzinfo=tz)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bus.jsonl"
            lines = [
                json.dumps({"seq": 1, "ts": "2026-12-26 08:00:00 +0800", "seat": "a"}),
                "not-a-json-line",
                json.dumps({"seq": 432, "ts": "2026-12-26 08:48:29 +0800", "seat": "a2a-node-local"}),
            ]
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            fresh = la.probe_bus(str(p), stale_min=10, now_ts=base_dt.timestamp() + 60)
            self.assertTrue(fresh["exists"])
            self.assertEqual(fresh["lines"], 3)
            self.assertEqual(fresh["last_seq"], 432)
            self.assertEqual(fresh["last_seat"], "a2a-node-local")
            self.assertAlmostEqual(fresh["age_minutes"], 1.0, places=2)
            self.assertEqual(fresh["freshness"], "fresh")
            self.assertIn("不等于", fresh["note"])

            stale = la.probe_bus(str(p), stale_min=10, now_ts=base_dt.timestamp() + 3600)
            self.assertEqual(stale["freshness"], "stale")

            empty = Path(td) / "empty.jsonl"
            empty.write_text("", encoding="utf-8")
            er = la.probe_bus(str(empty))
            self.assertTrue(er["exists"])
            self.assertEqual(er["lines"], 0)
            self.assertEqual(er["freshness"], "unknown")

            missing = la.probe_bus(str(Path(td) / "nope.jsonl"))
            self.assertFalse(missing["exists"])
            self.assertEqual(missing["freshness"], "unknown")

    def test_probe_git_temp_repo_ahead_behind_and_signatures(self):
        with tempfile.TemporaryDirectory() as td:
            repo = str(Path(td) / "repo")
            Path(repo).mkdir()
            _git(repo, "init", "-b", "main")
            Path(repo, "a.txt").write_text("hello\n", encoding="utf-8")
            _git(repo, "add", "a.txt")
            _git(repo, "commit", "-m", "c1")
            _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
            g1 = la.probe_git(repo)
            self.assertEqual(g1["ahead"], 0)
            self.assertEqual(g1["behind"], 0)
            self.assertTrue(g1["synced_to_local_origin"])
            self.assertEqual(g1["dirty_count"], 0)
            self.assertEqual(g1["signed_G"], 0)
            self.assertEqual(g1["unsigned_N_or_other"], 1)

            Path(repo, "a.txt").write_text("hello2\n", encoding="utf-8")
            _git(repo, "commit", "-am", "c2")
            g2 = la.probe_git(repo)
            self.assertEqual(g2["ahead"], 1)
            self.assertEqual(g2["behind"], 0)
            self.assertFalse(g2["synced_to_local_origin"])
            self.assertEqual(g2["unsigned_N_or_other"], 2)

            Path(repo, "dirty.txt").write_text("x", encoding="utf-8")
            g3 = la.probe_git(repo)
            self.assertGreaterEqual(g3["dirty_count"], 1)

    def test_check_remote_ls_remote_mocked_dual_channel(self):
        fake_ok = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"abc123\trefs/heads/main\n", stderr=b"")
        with mock.patch("liveness_audit.subprocess.run", return_value=fake_ok) as m:
            res = la.check_remote_ls_remote("x")
            self.assertTrue(res["ok"])
            self.assertEqual(res["remote_head"], "abc123")
            self.assertEqual(res["channel"], "direct_no_proxy")
            self.assertIn("-c", m.call_args[0][0])

        fail = subprocess.CompletedProcess(args=[], returncode=128, stdout=b"", stderr=b"token=SECRET")
        fake_env_ok = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"def456\trefs/heads/main\n", stderr=b"")
        with mock.patch("liveness_audit.subprocess.run", side_effect=[fail, fake_env_ok]):
            res2 = la.check_remote_ls_remote("x")
            self.assertTrue(res2["ok"])
            self.assertEqual(res2["channel"], "default_env_proxy")
            self.assertNotIn("SECRET", json.dumps(res2))

    def test_analyze_heartbeat_log_stale_rule_and_registry(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "hb.jsonl"
            rows = []
            for i in range(6):
                rows.append(json.dumps({
                    "seq": 562 + i, "ts": "2026-12-31T13:29:05", "status": "FAIL",
                    "checks": {
                        "registry": {"ok": 7, "total": 17, "pass": False},
                        "seats": {"pass": False, "alive": [], "missing": ["WorkBuddy.exe", "yuanbao.exe"]},
                    },
                }))
            p.write_text("\n".join(rows) + "\n", encoding="utf-8")
            pinfo = {"workbuddy": {"alive": True}}
            r = la.analyze_heartbeat_log(str(p), process_info=pinfo)
            self.assertTrue(r["exists"])
            self.assertEqual(r["total_lines"], 6)
            self.assertEqual(r["entries_read"], 5)
            self.assertEqual(r["registry_missing_count"], 10)
            self.assertTrue(r["stale_seat_name_rule"])
            self.assertIn("WorkBuddy-app.exe", r["stale_seat_note"])
            self.assertFalse(r["checks"]["seats"]["pass"])
            r2 = la.analyze_heartbeat_log(str(p), process_info={"workbuddy": {"alive": False}})
            self.assertFalse(r2["stale_seat_name_rule"])

    def test_audit_offline_with_mocked_processes(self):
        with tempfile.TemporaryDirectory() as td:
            bus = Path(td) / "bus.jsonl"
            bus.write_text(json.dumps({"seq": 9, "ts": "2026-12-26 08:48:29 +0800"}) + "\n", encoding="utf-8")
            with mock.patch("liveness_audit._tasklist_names", return_value=["WorkBuddy-app.exe"]):
                res = la.audit(bus_path=str(bus), repos=[], heartbeat_log=None, online=False)
            self.assertEqual(res["note"], "进程存活、总线 emit、远端同步是三件独立的事，不得单因果互推")
            self.assertTrue(res["planes"]["process"]["summary"]["workbuddy"])
            self.assertIn("bus_emit", res["planes"])
            self.assertIn("git_sync", res["planes"])


class AdapterHealthTests(unittest.TestCase):
    def test_circuit_breaker_lifecycle(self):
        clock = [100.0]
        cb = ah.CircuitBreaker(threshold=3, cooldown_sec=60, now_fn=lambda: clock[0])
        self.assertEqual(cb.state, "closed")
        cb.record_failure()
        cb.record_failure()
        self.assertEqual(cb.state, "closed")
        cb.record_failure()
        self.assertEqual(cb.state, "open")
        self.assertFalse(cb.allow_request())
        clock[0] += 61.0
        self.assertEqual(cb.state, "half_open")
        self.assertTrue(cb.allow_request())
        self.assertFalse(cb.allow_request())  # 只允许一次在途试探
        cb.record_success()
        self.assertEqual(cb.state, "closed")
        self.assertTrue(cb.allow_request())

        # half_open 试探失败 -> 立即回 open
        for _ in range(3):
            cb.record_failure()
        clock[0] += 61.0
        self.assertTrue(cb.allow_request())
        cb.record_failure()
        self.assertEqual(cb.state, "open")
        self.assertFalse(cb.allow_request())

    def test_run_with_policy_backoff_and_final_exception(self):
        sleeps = []
        attempts = []

        def flaky():
            attempts.append(1)
            if len(attempts) < 3:
                raise ValueError("transient")
            return "ok"

        out = ah.run_with_policy(flaky, retries=2, backoff_sec=0.05, sleep_fn=sleeps.append)
        self.assertEqual(out, "ok")
        self.assertEqual(sleeps, [0.05, 0.1])
        self.assertEqual(len(attempts), 3)

        sleeps2 = []
        counter = [0]

        def always_fail():
            counter[0] += 1
            raise RuntimeError("fail-%d" % counter[0])

        with self.assertRaises(RuntimeError) as ctx:
            ah.run_with_policy(always_fail, retries=2, backoff_sec=0.05, sleep_fn=sleeps2.append)
        self.assertEqual(str(ctx.exception), "fail-3")
        self.assertEqual(sleeps2, [0.05, 0.1])
        self.assertEqual(counter[0], 3)

    def test_run_with_policy_breaker_integration(self):
        clock = [0.0]
        cb = ah.CircuitBreaker(threshold=1, cooldown_sec=10, now_fn=lambda: clock[0])
        calls = []

        def bad():
            calls.append(1)
            raise ValueError("boom")

        with self.assertRaises(ValueError):
            ah.run_with_policy(bad, retries=0, breaker=cb, sleep_fn=lambda s: None)
        self.assertEqual(cb.state, "open")
        with self.assertRaises(ah.CircuitOpenError):
            ah.run_with_policy(bad, retries=3, breaker=cb, sleep_fn=lambda s: self.fail("should not sleep"))
        self.assertEqual(len(calls), 1)

    def test_adapter_health_and_registry_no_secret_leak(self):
        base = ah.Adapter()
        with self.assertRaises(NotImplementedError):
            base.probe()

        class BadAdapter(ah.Adapter):
            name = "bad-src"

            def probe(self):
                raise RuntimeError("https://api.example.com/v1?api_key=TOPSECRET failed")

        bad_h = BadAdapter().health(policy={"retries": 1, "backoff_sec": 0.01, "sleep_fn": lambda s: None})
        self.assertFalse(bad_h["ok"])
        self.assertEqual(bad_h["error_type"], "RuntimeError")
        self.assertEqual(bad_h["error"], "RuntimeError")
        self.assertNotIn("TOPSECRET", json.dumps(bad_h))
        self.assertIn("latency_ms", bad_h)
        self.assertIn("timestamp", bad_h)

        class GoodAdapter(ah.Adapter):
            name = "good-src"

            def probe(self):
                return True

        reg = ah.SourceRegistry()
        reg.register(BadAdapter())
        reg.register(GoodAdapter())
        res = reg.check_all(policy={"retries": 0, "sleep_fn": lambda s: None})
        self.assertEqual(res["total"], 2)
        self.assertEqual(res["healthy_count"], 1)
        self.assertTrue(reg.unregister("bad-src"))
        self.assertFalse(reg.unregister("bad-src"))
        res2 = reg.check_all(policy={"retries": 0, "sleep_fn": lambda s: None})
        self.assertEqual(res2["total"], 1)
        self.assertEqual(res2["healthy_count"], 1)


if __name__ == "__main__":
    unittest.main()
