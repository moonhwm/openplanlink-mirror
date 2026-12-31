# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""stream_tree 单元测试（所有 Git 仓库均位于临时目录，绝不触碰真实仓库）。"""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

PKG_DIR = Path(__file__).resolve().parent.parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import stream_tree  # noqa: E402

MANIFEST_NAME = "attest-hmac-sha3-512.json"
GIT_ID = "0123456789abcdef0123456789abcdef01234567"


def _git(repo, *args):
    proc = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t",
         "-c", "commit.gpgsign=false", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.decode('utf-8', 'replace')[:300]}")
    return proc.stdout


def _manual_leaf(path, content):
    path_b = path.encode("utf-8")
    ch = hashlib.sha3_512(content).digest()
    leaf = hashlib.sha3_512(
        b"\x00" + struct.pack(">I", len(path_b)) + path_b + struct.pack(">Q", len(content)) + ch
    ).digest()
    return leaf, {
        "path": path,
        "size": len(content),
        "content_sha3_512": ch.hex(),
        "leaf_sha3_512": leaf.hex(),
    }


def _manual_root(leaves):
    level = list(leaves)
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            nxt.append(hashlib.sha3_512(b"\x01" + left + right).digest())
        level = nxt
    return level[0].hex()


class StreamTreeTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.repo = Path(self._td.name)
        _git(self.repo, "init", "-q")
        self.files = {
            "a.txt": b"hello alpha\n",
            "dir/b.bin": bytes(range(256)) * 5,
            "z-\u5c3e\u58f0.txt": "中文内容\n".encode("utf-8"),
        }
        for rel, data in self.files.items():
            p = self.repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        _git(self.repo, "add", "a.txt", "dir/b.bin", "z-\u5c3e\u58f0.txt")

        ordered = sorted(self.files.items(), key=lambda kv: kv[0].encode("utf-8"))
        leaves = []
        entries = []
        for rel, data in ordered:
            leaf, entry = _manual_leaf(rel, data)
            leaves.append(leaf)
            entries.append(entry)
        self.expected_root = _manual_root(leaves)
        self.manifest = {
            "schema": "opl-hmac-sha3-512-tree/1",
            "file_count": len(entries),
            "merkle_root_sha3_512": self.expected_root,
            "files": entries,
        }
        self.manifest_path = self.repo / MANIFEST_NAME
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
        _git(self.repo, "add", MANIFEST_NAME)

    def tearDown(self):
        self._td.cleanup()

    def test_small_tree_matches_manual_formula_and_root(self):
        records = stream_tree.index_records(self.repo)
        paths = [p for p, _ in records]
        self.assertEqual(len(paths), 3)
        self.assertNotIn(MANIFEST_NAME, paths)
        self.assertEqual(paths, sorted(paths, key=lambda s: s.encode("utf-8")))

        # 字典直接传入
        res = stream_tree.compute_tree(self.repo, manifest=self.manifest)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["computed_file_count"], 3)
        self.assertEqual(res["file_count"], 3)
        self.assertEqual(res["merkle_root"], self.expected_root)
        self.assertEqual(res["mismatches_count"], 0)
        self.assertEqual(res["first_mismatches_path_only"], [])

        # 路径字符串传入与默认 manifest=None 读取磁盘
        res_path = stream_tree.compute_tree(self.repo, manifest=str(self.manifest_path))
        self.assertTrue(res_path["ok"])
        res_default = stream_tree.compute_tree(self.repo)
        self.assertTrue(res_default["ok"])
        self.assertEqual(res_default["manifest_source"], "worktree_file")

        # 生成器产出格式
        items = list(stream_tree.iter_blob_hashes(self.repo, records))
        self.assertEqual(len(items), 3)
        for path, size, content_hex, leaf_bytes in items:
            self.assertEqual(size, len(self.files[path]))
            self.assertEqual(content_hex, hashlib.sha3_512(self.files[path]).hexdigest())
            self.assertIsInstance(leaf_bytes, bytes)
            self.assertEqual(len(leaf_bytes), 64)

        # 纯根计算（manifest 不存在于磁盘时不传 manifest）
        no_m_repo = self.repo
        self.manifest_path.unlink()
        res_pure = stream_tree.compute_tree(no_m_repo, manifest=None)
        # index_records 排除 manifest，即使磁盘删了 manifest 也不影响暂存其它文件
        self.assertTrue(res_pure["ok"])
        self.assertIsNone(res_pure["expected_root"])
        self.assertEqual(res_pure["merkle_root"], self.expected_root)

    def test_tampered_staged_blob_fails_without_resign(self):
        (self.repo / "a.txt").write_bytes(b"tampered content!\n")
        _git(self.repo, "add", "a.txt")
        res = stream_tree.compute_tree(self.repo, manifest=str(self.manifest_path))
        self.assertFalse(res["ok"])
        self.assertNotEqual(res["merkle_root"], self.expected_root)
        self.assertGreaterEqual(res["mismatches_count"], 1)
        fields = {m["field"] for m in res["first_mismatches_path_only"]}
        self.assertIn("content_sha3_512", fields)
        for m in res["first_mismatches_path_only"]:
            self.assertEqual(set(m.keys()), {"path", "field"})

        # 仅改工作区未 add 时，核验的是暂存区内容，仍应通过（按磁盘 manifest）
        (self.repo / "a.txt").write_bytes(b"worktree only change\n")
        res_staged = stream_tree.compute_tree(self.repo, manifest=str(self.manifest_path))
        self.assertFalse(res_staged["ok"])  # 之前已把篡改内容 add 进暂存区

    def test_gitlink_is_skipped(self):
        before = stream_tree.compute_tree(self.repo, manifest=self.manifest)
        self.assertTrue(before["ok"])
        _git(self.repo, "update-index", "--add", "--cacheinfo", f"160000,{GIT_ID},vendor/sub")
        _git(self.repo, "write-tree")
        records = stream_tree.index_records(self.repo)
        self.assertNotIn("vendor/sub", [p for p, _ in records])
        after = stream_tree.compute_tree(self.repo, manifest=self.manifest)
        self.assertTrue(after["ok"], after)
        self.assertEqual(after["merkle_root"], before["merkle_root"])
        self.assertEqual(after["computed_file_count"], 3)

    def test_empty_tree_and_bad_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            _git(td, "init", "-q")
            with self.assertRaises(ValueError):
                stream_tree.compute_tree(td, manifest={"files": [], "merkle_root_sha3_512": "0" * 128})

        with self.assertRaises(ValueError):
            stream_tree.compute_tree(self.repo, manifest="does-not-exist-manifest.json")
        with self.assertRaises(ValueError):
            stream_tree.compute_tree(self.repo, manifest={"files": []})

        bad_root_manifest = dict(self.manifest)
        bad_root_manifest["merkle_root_sha3_512"] = "0" * 128
        res = stream_tree.compute_tree(self.repo, manifest=bad_root_manifest)
        self.assertFalse(res["ok"])
        self.assertEqual(res["mismatches_count"], 0)

    def test_read_exact_short_reads_and_cli(self):
        class ShortStream:
            def __init__(self, data):
                self.data = data

            def read(self, n):
                if not self.data:
                    return b""
                out = self.data[:1]
                self.data = self.data[1:]
                return out

        self.assertEqual(stream_tree._read_exact(ShortStream(b"abcdef"), 6), b"abcdef")
        with self.assertRaises(ValueError):
            stream_tree._read_exact(ShortStream(b"abc"), 5)

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run(
            [sys.executable, "-B", str(PKG_DIR / "stream_tree.py"), "--repo", str(self.repo)],
            cwd=tempfile.gettempdir(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            timeout=60,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace")[:500])
        summary = json.loads(proc.stdout.decode("utf-8"))
        self.assertTrue(summary["ok"])
        self.assertEqual(summary["manifest_source"], "worktree_file")
        self.assertLess(summary["tracemalloc_peak_mb"], 30)

    def test_no_undeclared_public_functions(self):
        spec_text = (PKG_DIR / "spec" / "spec-stream_tree.md").read_text(encoding="utf-8")
        section = spec_text.split("## 关键函数", 1)[1]
        declared = set()
        for line in section.splitlines():
            line = line.strip()
            if line.startswith("## "):
                break
            if line.startswith("- "):
                declared.add(line[2:].strip().split()[0].strip("`"))
        actual = {
            name for name, obj in vars(stream_tree).items()
            if not name.startswith("_") and callable(obj)
            and getattr(obj, "__module__", None) == stream_tree.__name__
        }
        self.assertEqual(actual, declared, f"undeclared={actual - declared}, missing={declared - actual}")


if __name__ == "__main__":
    unittest.main()
