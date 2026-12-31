import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from tools.task_state import MAX_RETRY, TIMEOUT_S, TaskRegistry, TaskState, demo


class FakeClock:
    def __init__(self, value=1000.0):
        self.value = value

    def __call__(self):
        return self.value


class TaskStateTests(unittest.TestCase):
    def test_registry_deduplicates_key_and_id(self):
        clock = FakeClock()
        registry = TaskRegistry(clock)
        first, created = registry.submit("a", "same-key")
        duplicate, duplicate_created = registry.submit("b", "same-key")
        same_id, same_id_created = registry.submit("a", "same-key")
        self.assertTrue(created)
        self.assertFalse(duplicate_created)
        self.assertFalse(same_id_created)
        self.assertIs(first, duplicate)
        self.assertIs(first, same_id)
        with self.assertRaises(ValueError):
            registry.submit("a", "different-key")

    def test_existing_id_cannot_be_redirected_to_another_tasks_key(self):
        registry = TaskRegistry()
        first, _ = registry.submit("first", "key-1")
        second, _ = registry.submit("second", "key-2")
        with self.assertRaises(ValueError):
            registry.submit("first", "key-2")
        self.assertIs(registry.submit("first", "key-1")[0], first)
        self.assertIs(registry.submit("second", "key-2")[0], second)

    def test_cancel_waiting_retry_signals_worker_only_once(self):
        calls = []
        task = TaskState("task", "key", on_cancel=lambda *args: calls.append(args))
        self.assertTrue(task.transition("running")[0])
        self.assertTrue(task.transition("failed")[0])
        self.assertTrue(task.transition("cancelled")[0])
        self.assertFalse(task.fail_retry()[0])
        self.assertFalse(task.transition("cancelled")[0])
        self.assertEqual(calls, [("task", "cancelled")])

    def test_ordinary_transition_cannot_bypass_retry_cap(self):
        t = TaskState("a", "k")
        self.assertEqual(t.transition("running")[0], True)
        for _ in range(MAX_RETRY):
            self.assertTrue(t.transition("failed")[0])
            self.assertTrue(t.fail_retry()[0])
        self.assertTrue(t.transition("failed")[0])
        self.assertFalse(t.fail_retry()[0])
        self.assertFalse(t.transition("running")[0])
        self.assertEqual(t.retries, MAX_RETRY)
        self.assertEqual(t.state, "failed")

    def test_retry_updates_timestamp(self):
        clock = FakeClock()
        t = TaskState("a", "k", clock)
        t.transition("running")
        t.transition("failed")
        clock.value += 5
        self.assertTrue(t.fail_retry()[0])
        self.assertEqual(t.ts, clock.value)

    def test_timeout_cancels_and_registry_reaps(self):
        clock = FakeClock()
        r = TaskRegistry(clock)
        task, _ = r.submit("a", "k")
        clock.value += TIMEOUT_S + 1
        self.assertEqual(r.expire_timeouts(), ["a"])
        self.assertEqual(task.state, "cancelled")
        self.assertEqual(task.terminal_reason, "timeout")
        self.assertFalse(task.timed_out())

    def test_expired_task_cannot_complete_and_cancel_hook_runs_once(self):
        clock = FakeClock()
        calls = []
        t = TaskState("a", "k", clock, timeout_s=10,
                      on_cancel=lambda task_id, reason: calls.append((task_id, reason)))
        self.assertTrue(t.transition("running")[0])
        clock.value += 10
        self.assertFalse(t.transition("succeeded")[0])
        self.assertEqual(t.state, "cancelled")
        self.assertEqual(t.terminal_reason, "timeout")
        self.assertEqual(calls, [("a", "timeout")])
        self.assertFalse(t.timed_out())
        self.assertEqual(len(calls), 1)

    def test_expired_failure_cannot_restart(self):
        clock = FakeClock()
        t = TaskState("a", "k", clock, timeout_s=10)
        self.assertTrue(t.transition("running")[0])
        self.assertTrue(t.transition("failed")[0])
        clock.value += 10
        self.assertFalse(t.fail_retry()[0])
        self.assertEqual(t.state, "cancelled")
        self.assertEqual(t.terminal_reason, "timeout")

    def test_retry_resets_timeout_window(self):
        clock = FakeClock()
        t = TaskState("a", "k", clock)
        t.transition("running")
        t.transition("failed")
        clock.value += TIMEOUT_S - 1
        t.fail_retry()
        clock.value += TIMEOUT_S - 1
        self.assertFalse(t.timed_out())
        clock.value += 2
        self.assertTrue(t.timed_out())

    def test_demo_attempts_one_retry_past_the_limit(self):
        original = TaskState.fail_retry
        results = []

        def record_retry(task):
            result = original(task)
            results.append(result)
            return result

        output = StringIO()
        with redirect_stdout(output), patch.object(TaskState, "fail_retry", record_retry):
            task = demo()
        self.assertEqual([ok for ok, _ in results], [True] * MAX_RETRY + [False])
        self.assertIn(results[-1][1], output.getvalue())
        self.assertEqual((task.state, task.retries, task.terminal_reason),
                         ("failed", MAX_RETRY, "retry_exhausted"))

    def test_continuous_failures_reach_retry_limit(self):
        clock = FakeClock()
        t = TaskState("a", "k", clock)
        t.transition("running")
        for retry_index in range(MAX_RETRY):
            self.assertTrue(t.transition("failed")[0])
            ok, _ = t.fail_retry()
            self.assertTrue(ok)
            self.assertEqual(t.retries, retry_index + 1)
        self.assertTrue(t.transition("failed")[0])
        self.assertEqual(t.retries, MAX_RETRY)
        self.assertFalse(t.fail_retry()[0])
        self.assertFalse(t.transition("running")[0])

    def test_concurrent_duplicate_submissions_create_one_task(self):
        registry = TaskRegistry()
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(
                lambda index: registry.submit("task-%d" % index, "shared-key"),
                range(48),
            ))
        tasks = [task for task, _ in results]
        created = [is_new for _, is_new in results]
        self.assertEqual(sum(created), 1)
        self.assertTrue(all(task is tasks[0] for task in tasks))

    def test_registry_is_bounded_and_prunes_only_expired_terminal_tasks(self):
        clock = FakeClock()
        registry = TaskRegistry(clock, retention_s=5, max_entries=1)
        first, _ = registry.submit("first", "key-1")
        with self.assertRaises(OverflowError):
            registry.submit("second", "key-2")
        self.assertTrue(first.transition("cancelled")[0])
        clock.value += 5
        second, created = registry.submit("second", "key-2")
        self.assertTrue(created)
        self.assertEqual(second.task_id, "second")

    def test_rejects_nonfinite_clock_and_oversized_idempotency_key(self):
        with self.assertRaises(ValueError):
            TaskState("a", "k", clock=lambda: float("nan"))
        with self.assertRaises(ValueError):
            TaskState("a", "x" * 257)


if __name__ == "__main__":
    unittest.main()
