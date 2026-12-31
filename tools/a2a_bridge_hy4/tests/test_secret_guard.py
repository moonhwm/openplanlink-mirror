#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0
# -*- coding: utf-8 -*-
"""secret_guard 单元测试：所有密钥夹具均在运行时拼接合成，源码无凭据字面量。"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import secret_guard  # noqa: E402

EXPECTED_KEYS = {"path", "line", "rule_id", "severity", "match_length"}


def make_sk() -> str:
    return "sk-" + "a9b8c7d6e5f4" * 2


def make_ark() -> str:
    return "ark-" + "x7K9p2Qm4Nv8Rs3Tz5Wb"


def make_akia() -> str:
    return "AKIA" + "Z8K7M6N5B4V3C2X1"


def make_ltai() -> str:
    return "LTAI" + "a1b2c3d4e5f6g7"


def make_ms() -> str:
    return "ms-" + "3f2504e0-4f89-11d3-9a0c-0305e82c3301"


def make_sctp() -> str:
    return "sctp" + "k9j8h7g6f5e4d3c2b1a0z9"


def make_pem() -> str:
    return "-----BEGIN " + "RSA PRIVATE KEY-----"


def assert_clean(case: unittest.TestCase, hits: list[dict], secrets: list[str]) -> None:
    for h in hits:
        case.assertEqual(set(h.keys()), EXPECTED_KEYS)
        case.assertNotIn("value", h)
        case.assertNotIn("match", h)
        case.assertIsInstance(h["line"], int)
        case.assertGreaterEqual(h["line"], 1)
    blob = json.dumps(hits, ensure_ascii=False)
    for sec in secrets:
        case.assertNotIn(sec, blob)
        case.assertNotIn(sec[:8], blob)


class SecretGuardRulesTest(unittest.TestCase):
    def test_strong_sk_not_downgraded_by_key_varname(self):
        sk = make_sk()
        src = "title = ok\nMY_OPENAI_KEY = \"" + sk + "\"\n"
        hits = secret_guard.scan_text(src, "demo.py")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["line"], 2)
        self.assertEqual(hits[0]["rule_id"], "strong_sk")
        self.assertEqual(hits[0]["severity"], "high")
        assert_clean(self, hits, [sk])

    def test_strong_family_coverage(self):
        sk_cp = "sk-cp-" + "Ab3dEf5gH7jK9mN2pQ4r"
        cases = [
            (sk_cp, "strong_sk"),
            (make_ark(), "strong_ark"),
            (make_akia(), "strong_akia"),
            (make_ltai(), "strong_ltai"),
            (make_ms(), "strong_ms_uuid"),
            (make_sctp(), "strong_sctp"),
            (make_pem(), "strong_pem"),
        ]
        for tok, expected_rule in cases:
            with self.subTest(rule=expected_rule):
                # 即使赋给带 _TOKEN 的变量也绝不降级或漏报
                text = "AUTH_TOKEN = \"" + tok + "\"\n"
                hits = secret_guard.scan_text(text)
                self.assertEqual(len(hits), 1, expected_rule)
                self.assertEqual(hits[0]["rule_id"], expected_rule)
                self.assertEqual(hits[0]["severity"], "high")
                self.assertEqual(hits[0]["line"], 1)
                assert_clean(self, hits, [tok])

    def test_context_rules_and_thresholds(self):
        hv = "Q7w9Z2x4V6b8N3m5K1j7H9g4"
        tok = "G7f9D2s5A8p3Q1z6R4k7"
        pw = "M8k2P9q4L7n3X6"
        text = "\n".join([
            "api_key = \"" + hv + "\"",
            "说明：密码：" + pw + "。",
            "gitcode_token = '" + tok + "'",
        ]) + "\n"
        hits = secret_guard.scan_text(text, "cfg.ini")
        by_rule = {h["rule_id"]: h for h in hits}
        self.assertIn("ctx_var_assign", by_rule)
        self.assertIn("ctx_cred_label", by_rule)
        self.assertIn("ctx_gitcode_token", by_rule)
        self.assertEqual(by_rule["ctx_var_assign"]["line"], 1)
        self.assertEqual(by_rule["ctx_cred_label"]["line"], 2)
        self.assertEqual(by_rule["ctx_gitcode_token"]["line"], 3)
        self.assertTrue(all(h["severity"] == "medium" for h in hits))
        assert_clean(self, hits, [hv, tok, pw])

        # 低熵串（熵 3.0 < 3.5）不满足上下文赋值门槛，且不被 is_exempt 豁免
        low_entropy_long = "aabbccddee" * 3
        self.assertFalse(secret_guard.is_exempt(low_entropy_long))
        self.assertEqual(
            secret_guard.scan_text("API_KEY = \"" + low_entropy_long + "\"\n"), []
        )

    def test_exemptions_narrow_and_default_no_path_exemption(self):
        seq_sk = "sk-" + "abcdefghijklmnopqrstuvwx"
        seq_num = "123456789012345678901234"
        placeholders = [
            "YOUR_KEY_PLACEHOLDER",
            "sk-" + "YOUR_SECRET_PLACEHOLDER_123456789",
            "gh-" + "REDACTED12345678901234567890",
            "tok_" + "EXAMPLE_12345678901234567890",
        ]
        few_distinct = "a1b2" * 7
        self.assertTrue(secret_guard.is_exempt(seq_sk))
        self.assertTrue(secret_guard.is_exempt(seq_num))
        for ph in placeholders + [few_distinct]:
            self.assertTrue(secret_guard.is_exempt(ph), ph)
            self.assertEqual(secret_guard.scan_text("x = \"" + ph + "\"\n"), [])
        self.assertEqual(secret_guard.scan_text("k=" + seq_sk + "\n"), [])
        self.assertEqual(secret_guard.scan_text(seq_num + "\n"), [])

        with tempfile.TemporaryDirectory() as td:
            sub = pathlib.Path(td) / "tests" / "fixtures"
            sub.mkdir(parents=True)
            sk = make_sk()
            f = sub / "fixture_case.py"
            f.write_text("K = \"" + sk + "\"\n", encoding="utf-8")
            res_default = secret_guard.scan_paths([td])
            self.assertEqual(len(res_default["hits"]), 1, "默认不得按 tests/fixtures 目录名豁免")
            res_opt = secret_guard.scan_paths([td], exclude_fixture_dirs=True)
            self.assertEqual(res_opt["hits"], [])


class SecretGuardFilesTest(unittest.TestCase):
    def test_bat_scanned_git_binary_large_skipped(self):
        sk = make_sk()
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "run.bat").write_text("@echo off\r\nset K=" + sk + "\r\n", encoding="utf-8")
            git_dir = root / ".git"
            git_dir.mkdir()
            (git_dir / "leak.py").write_text("K = \"" + sk + "\"\n", encoding="utf-8")
            (root / "blob.json").write_bytes(b'{"x":"' + sk.encode() + b'\x00"}\n')
            big = root / "big.txt"
            big.write_bytes(b"a" * 5000)
            # 不支持的后缀默认不扫
            (root / "ignored.log").write_text(sk + "\n", encoding="utf-8")

            res = secret_guard.scan_paths([root], max_bytes=4096)
            self.assertEqual(res["skipped_binary_files"], 1)
            self.assertEqual(res["skipped_large_files"], 1)
            self.assertEqual(res["files_scanned"], 1, "仅 run.bat 被计为已扫文本文件")
            self.assertEqual(len(res["hits"]), 1)
            self.assertTrue(res["hits"][0]["path"].endswith("run.bat"))
            assert_clean(self, res["hits"], [sk])
            self.assertEqual(secret_guard.scan_file(str(big)), [])
            self.assertEqual(secret_guard.scan_file(str(root / "blob.json")), [])

    def test_scan_file_respects_default_max_bytes(self):
        self.assertEqual(secret_guard.DEFAULT_MAX_BYTES, 5 * 1024 * 1024)


class SecretGuardCliTest(unittest.TestCase):
    def test_cli_fail_on_hit_and_json_out_zero_echo(self):
        sk = make_sk()
        mod = pathlib.Path(secret_guard.__file__).resolve()
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "a.py").write_text("K = \"" + sk + "\"\n", encoding="utf-8")
            out_json = root / "summary.json"
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            p1 = subprocess.run(
                [sys.executable, "-B", str(mod), "--root", str(root), "--fail-on-hit", "--json-out", str(out_json)],
                capture_output=True, text=True, encoding="utf-8", env=env, cwd=td,
            )
            self.assertEqual(p1.returncode, 1)
            data = json.loads(p1.stdout)
            self.assertEqual(data["hit_count"], 1)
            self.assertEqual(data["by_rule"]["strong_sk"], 1)
            self.assertNotIn(sk, p1.stdout)
            disk = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(disk["hit_count"], 1)

            p2 = subprocess.run(
                [sys.executable, "-B", str(mod), "--root", str(root)],
                capture_output=True, text=True, encoding="utf-8", env=env, cwd=td,
            )
            self.assertEqual(p2.returncode, 0)


if __name__ == "__main__":
    unittest.main()
