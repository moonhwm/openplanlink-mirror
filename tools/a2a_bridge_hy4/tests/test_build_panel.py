# SPDX-License-Identifier: AGPL-3.0
# -*- coding: utf-8 -*-
"""panel/build_panel.py 单元测试（全部临时目录运行，零外发、零凭据）。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

PANEL_DIR = Path(__file__).resolve().parents[1] / "panel"
if str(PANEL_DIR) not in sys.path:
    sys.path.insert(0, str(PANEL_DIR))

import build_panel  # noqa: E402


class BuildPanelChainTests(unittest.TestCase):
    def test_make_entry_field_order_and_canonical_hash(self):
        e = build_panel.make_entry(1, "2026-12-31T13:48:00+08:00", "测试.类型", "席位甲", {"中文": "值", "n": 1})
        self.assertEqual(list(e.keys()), ["seq", "ts", "type", "actor", "params", "prev_hash", "hash"])
        payload = {k: e[k] for k in ("seq", "ts", "type", "actor", "params", "prev_hash")}
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        self.assertIn("测试", raw)
        self.assertNotIn(": ", raw)
        self.assertEqual(e["prev_hash"], "GENESIS")
        self.assertEqual(e["hash"], hashlib.sha256(raw.encode("utf-8")).hexdigest())

    def test_make_entry_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            build_panel.make_entry(0, "t", "type", "a", {})
        with self.assertRaises(ValueError):
            build_panel.make_entry(True, "t", "type", "a", {})
        with self.assertRaises(ValueError):
            build_panel.make_entry(1, "", "type", "a", {})

    def test_verify_chain_valid_and_tamper_cases(self):
        chain = []
        prev = "GENESIS"
        for i in range(1, 6):
            e = build_panel.make_entry(i, f"2026-12-31T13:4{i}:00+08:00", "gov", "席乙", {"序号": i, "emoji": "✓"}, prev)
            chain.append(e)
            prev = e["hash"]

        ok, info = build_panel.verify_chain(chain)
        self.assertTrue(ok)
        self.assertEqual(info["checked"], 5)
        self.assertEqual(info["length"], 5)
        self.assertEqual(info["head_hash"], chain[-1]["hash"])
        self.assertIsNone(info["error"])

        for label, mutator in [
            ("改 params", lambda c: c[2]["params"].update({"序号": 999})),
            ("断 prev_hash", lambda c: c[3].update({"prev_hash": "GENESIS"})),
            ("跳 seq", lambda c: c[1].update({"seq": 9})),
            ("大写 hash", lambda c: c[0].update({"hash": c[0]["hash"].upper()})),
            ("非列表", lambda c: None),
            ("空链", lambda c: c.clear()),
        ]:
            with self.subTest(label=label):
                bad = json.loads(json.dumps(chain, ensure_ascii=False))
                if label == "非列表":
                    bad = "not-a-list"
                else:
                    mutator(bad)
                ok2, info2 = build_panel.verify_chain(bad)
                self.assertFalse(ok2)
                self.assertIsInstance(info2, dict)
                self.assertTrue(info2["error"])

    def test_verify_chain_detects_uppercase_tamper(self):
        e = build_panel.make_entry(1, "t", "type", "a", {"x": 1})
        e["hash"] = e["hash"].upper()
        ok, info = build_panel.verify_chain([e])
        self.assertFalse(ok)
        self.assertIn("十六进制", info["error"])

    def test_default_chain_and_snapshot(self):
        snap = build_panel.build_snapshot()
        self.assertEqual(snap["mirror"]["manifest"]["file_count"], 5283)
        self.assertIn("5 天 4 小时 59 分", snap["bus"]["silence_label"])
        chain = build_panel.build_initial_chain(snap)
        self.assertGreaterEqual(len(chain), 4)
        self.assertTrue(any("package.increment" in e["type"] for e in chain))
        ok, _ = build_panel.verify_chain(chain)
        self.assertTrue(ok)


class BuildPanelHtmlAndCliTests(unittest.TestCase):
    def test_render_html_self_contained_and_hygiene(self):
        snap = build_panel.build_snapshot()
        chain = build_panel.build_initial_chain(snap)
        html = build_panel.render_html(snap, chain)
        self.assertIn("<!-- SPDX-License-Identifier: AGPL-3.0 -->", html.splitlines()[1])
        for token in [
            "OpenPlanLink A2A 实时推演与离线握手面板 · Panel v1",
            "DEMO_KEY 仅用于前端演示，非生产鉴权",
            "进程存活 ≠ 总线活跃 ≠ 远端同步",
            "离线握手演练",
            "追加推演事件",
            "8503e60a",
            "843e1f3",
            "cloud_version",
        ]:
            self.assertIn(token, html)
        self.assertNotIn("C:\\Users", html)
        self.assertNotIn("C:/Users", html)
        self.assertNotIn("454461837", html)
        self.assertNotRegex(html, r"<script[^>]+\bsrc\s*=")
        self.assertNotRegex(html, r"<link[^>]+\bhref\s*=\s*['\"]https?:")
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)

    def test_render_html_rejects_broken_chain(self):
        snap = build_panel.build_snapshot()
        chain = build_panel.build_initial_chain(snap)
        chain[1]["params"]["tampered"] = True
        with self.assertRaises(ValueError):
            build_panel.render_html(snap, chain)

    def test_cli_with_data_file_in_tempdir(self):
        with tempfile.TemporaryDirectory() as td:
            data_path = Path(td) / "input.json"
            out_path = Path(td) / "nested" / "panel.html"
            data_path.write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-31 13:50 +0800",
                        "bus": {"seq": 433, "last_ts": "2026-12-26 08:48:29 +0800", "note": "测试快照"},
                        "initial_events": [
                            {"ts": "2026-12-31T13:49:00+08:00", "type": "t1", "actor": "甲", "params": {"k": "中文"}},
                            {"ts": "2026-12-31T13:49:30+08:00", "type": "t2", "actor": "乙", "params": [1, 2]},
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, "-B", str(PANEL_DIR / "build_panel.py"), "--data", str(data_path), "--out", str(out_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads(proc.stdout)
            self.assertTrue(summary["ok"])
            self.assertEqual(summary["chain_length"], 2)
            text = out_path.read_text(encoding="utf-8")
            self.assertIn('"seq":433', text)
            self.assertIn("中文", text)

    def test_sdd_spec_functions_match_defs(self):
        root = Path(__file__).resolve().parents[1]
        spec = (root / "spec" / "spec-build_panel.md").read_text(encoding="utf-8")
        m = re.search(r"^## 关键函数[ \t]*\r?\n(.*?)(?=\r?\n## |\Z)", spec, re.S | re.M)
        self.assertIsNotNone(m)
        listed = re.findall(r"^-\s+(\w+)\s*$", m.group(1), re.M)
        self.assertTrue(listed)
        src = (PANEL_DIR / "build_panel.py").read_text(encoding="utf-8")
        defs = set(re.findall(r"^def\s+(\w+)\s*\(", src, re.M))
        for name in listed:
            self.assertIn(name, defs)


@unittest.skipUnless(shutil.which("node"), "node 不可用则跳过 JS 交叉验证")
class JsSha256CrossCheckTests(unittest.TestCase):
    def test_node_pure_js_matches_python_hashlib_and_chain_verify(self):
        vectors = [
            "abc",
            "中文测试向量：智能体协同 · OpenPlanLink",
            "🚀 后量子与树核验 HMAC-SHA3-512 ✓",
            "",
            "a" * 55,
            "汉" * 19,
            "b" * 64,
            "c" * 120,
        ]
        with tempfile.TemporaryDirectory() as td:
            script = (
                build_panel.JS_CORE
                + "\nconst payload = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));"
                + "\nconst out = {hashes: payload.vectors.map(sha256Hex), chain: verifyChainJs(payload.chain)};"
                + "\nconsole.log(JSON.stringify(out));"
            )
            script_path = Path(td) / "check.js"
            payload_path = Path(td) / "payload.json"
            script_path.write_text(script, encoding="utf-8")
            payload_path.write_text(
                json.dumps({"vectors": vectors, "chain": build_panel.build_initial_chain()}, ensure_ascii=False),
                encoding="utf-8",
            )
            proc = subprocess.run(
                ["node", str(script_path), str(payload_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            for vec, got in zip(vectors, data["hashes"]):
                self.assertEqual(got, hashlib.sha256(vec.encode("utf-8")).hexdigest())
            self.assertTrue(data["chain"]["ok"], data["chain"])


if __name__ == "__main__":
    unittest.main()
