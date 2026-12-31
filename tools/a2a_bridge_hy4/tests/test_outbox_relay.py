# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""outbox_relay 单元测试（全部在临时目录运行）。"""
import hashlib
import pathlib
import tempfile
import unittest

import outbox_relay


def _dir_fingerprints(td: str) -> dict:
    root = pathlib.Path(td)
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


class OutboxRelayTests(unittest.TestCase):
    def test_idempotent_append_and_success(self):
        with tempfile.TemporaryDirectory() as td:
            r1 = outbox_relay.append_outbox(td, "sync", "unit", {"v": 1}, idempotency_key="dup-1")
            r2 = outbox_relay.append_outbox(td, "sync", "unit", {"v": 1}, idempotency_key="dup-1")
            self.assertEqual(r1["outbox_id"], r2["outbox_id"])
            self.assertTrue(r2["deduplicated"])
            seen = []
            st = outbox_relay.relay_once(td, {"sync": lambda ev: seen.append(ev["idempotency_key"])})
            self.assertEqual(st["done"], 1)
            self.assertEqual(seen, ["dup-1"])
            # 已 DONE 不重复投递
            st2 = outbox_relay.relay_once(td, {"sync": lambda ev: seen.append(ev["idempotency_key"])})
            self.assertEqual(st2["processed"], 0)
            self.assertEqual(seen, ["dup-1"])

    def test_retry_dlq_and_non_destructive_replay(self):
        with tempfile.TemporaryDirectory() as td:
            outbox_relay.append_outbox(td, "flaky", "unit", {"k": "v"}, idempotency_key="flaky-1")
            calls = {"n": 0}
            def bad_handler(ev):
                calls["n"] += 1
                raise RuntimeError("secret-looking-detail " + "z" * 40)
            for _ in range(3):
                outbox_relay.relay_once(td, {"flaky": bad_handler}, max_retries=3)
            self.assertEqual(calls["n"], 3)
            dlq_lines = (pathlib.Path(td) / "dlq.jsonl").read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(dlq_lines), 1)
            self.assertNotIn("z" * 40, dlq_lines[0])  # 异常消息不落盘

            before = _dir_fingerprints(td)
            dry = outbox_relay.replay_dlq(td, "flaky-1", confirm=False)
            self.assertTrue(dry["dry_run"])
            self.assertEqual(before, _dir_fingerprints(td))

            real = outbox_relay.replay_dlq(td, "flaky-1", operator="tester", confirm=True)
            self.assertTrue(real["ok"])
            after_dlq_lines = (pathlib.Path(td) / "dlq.jsonl").read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(dlq_lines, after_dlq_lines)  # 原 DLQ 一字未改

            delivered = []
            st = outbox_relay.replay_dlq  # 引用存在性
            st2 = outbox_relay.relay_once(td, {"flaky": lambda ev: delivered.append(ev["outbox_id"])}, max_retries=3)
            self.assertEqual(st2["done"], 1)
            self.assertEqual(delivered, [real["new_outbox_id"]])

    def test_missing_handler_and_compensation_plan_order(self):
        with tempfile.TemporaryDirectory() as td:
            outbox_relay.append_outbox(td, "unknown", "unit", {}, idempotency_key="u-1")
            st = outbox_relay.relay_once(td, {}, max_retries=1)
            self.assertEqual(st["dlq"], 1)
            plan = outbox_relay.plan_saga_compensation(
                td, "SAGA-9", ["reserve", "charge", "notify"], reason="partial failure"
            )
            self.assertEqual(plan["status"], "AWAITING_APPROVAL")
            self.assertFalse(plan["execution_performed"])
            self.assertEqual(
                [s["original_step"] for s in plan["compensation_steps"]],
                ["notify", "charge", "reserve"],
            )
            self.assertTrue((pathlib.Path(td) / "compensation_plans.jsonl").exists())

    def test_self_test(self):
        self.assertTrue(outbox_relay.self_test()["ok"])


if __name__ == "__main__":
    unittest.main()
