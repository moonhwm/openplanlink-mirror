#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0
# -*- coding: utf-8 -*-
"""低内存流式复算 Git 暂存区 OPL SHA3-512 Merkle 树（不验证 HMAC）。

血统说明：沈铎 (workbuddy-hy4) / Kimi-K3.2-Flash。
仅使用 Python 标准库；通过 git cat-file --batch 逐条同步读取并分块（默认 1 MiB）
更新哈希，内存占用与单个 blob 大小基本无关，绝不一次性拼接全仓 blob。
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tracemalloc

DEFAULT_MANIFEST = "attest-hmac-sha3-512.json"
MAX_SAFE_INTEGER = 2 ** 53 - 1


def _git_env():
    env = os.environ.copy()
    for name in list(env):
        if name.upper() in {"OPL_A2A_HMAC_KEY_B64", "OPL_A2A_HMAC_KEY_DPAPI_B64"}:
            del env[name]
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def _normalize_path(file_path):
    if not isinstance(file_path, str) or not file_path or file_path.startswith("/") or "\x00" in file_path:
        raise ValueError("unsafe path")
    for segment in file_path.split("/"):
        if not segment or segment in {".", ".."}:
            raise ValueError("unsafe path segment")
    return file_path


def _read_exact(stream, n):
    """从流精确读取 n 字节（循环处理短读）；EOF 提前到达则抛 ValueError。"""
    parts = []
    remaining = n
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            raise ValueError("unexpected EOF in git cat-file stream")
        parts.append(chunk)
        remaining -= len(chunk)
    return b"".join(parts)


def _merkle_root_hex(leaves):
    if not leaves:
        raise ValueError("cannot build an empty tree")
    level = list(leaves)
    while len(level) > 1:
        next_level = []
        for index in range(0, len(level), 2):
            left = level[index]
            right = level[index + 1] if index + 1 < len(level) else left
            next_level.append(hashlib.sha3_512(b"\x01" + left + right).digest())
        level = next_level
    return level[0].hex()


def index_records(repo, manifest_name="attest-hmac-sha3-512.json"):
    """读取暂存区索引记录，排除 manifest_name 与 gitlink，按 path UTF-8 字节序排序。

    返回 [(path, object_id), ...]。stage 非 0、非法 mode 或非规范 UTF-8 路径抛 ValueError。
    """
    proc = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "--stage", "-z", "--cached"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=_git_env(),
        check=False,
    )
    if proc.returncode != 0:
        raise ValueError(f"git ls-files failed with rc={proc.returncode}")
    raw = proc.stdout
    records = []
    for item in raw.split(b"\0") if raw else []:
        if not item:
            continue
        metadata, sep, path_bytes = item.partition(b"\t")
        if not sep:
            raise ValueError("invalid git index record")
        try:
            mode, object_id, stage = metadata.decode("ascii").split(" ")
            file_path = path_bytes.decode("utf-8", "strict")
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError("invalid git index record encoding") from exc
        if file_path.encode("utf-8") != path_bytes:
            raise ValueError("git path is not canonical UTF-8")
        _normalize_path(file_path)
        if stage != "0":
            raise ValueError(f"unmerged index entry: {file_path}")
        if mode == "160000":
            continue
        if mode not in {"100644", "100755"}:
            raise ValueError(f"unsupported git mode {mode}: {file_path}")
        if file_path == manifest_name:
            continue
        records.append((file_path, object_id.lower()))
    records.sort(key=lambda r: r[0].encode("utf-8"))
    return records


def iter_blob_hashes(repo, records, chunk_size=1048576):
    """流式生成器：逐条同步查询 cat-file --batch，产出 (path, size, content_sha3_hex, leaf_sha3_bytes)。

    内部固定按 chunk_size（默认 1 MiB）分块读入哈希器，读完一条立即释放缓冲再读下一条。
    """
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer")
    records = list(records)
    if not records:
        return
    proc = subprocess.Popen(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=_git_env(),
    )
    try:
        for file_path, expected_id in records:
            _normalize_path(file_path)
            proc.stdin.write((expected_id + "\n").encode("ascii"))
            proc.stdin.flush()
            header = proc.stdout.readline()
            if not header:
                raise ValueError("truncated git cat-file header")
            fields = header.rstrip(b"\r\n").split(b" ")
            if len(fields) != 3:
                raise ValueError(f"invalid git blob header: {file_path}")
            oid_text, type_text, size_text = fields
            if oid_text.decode("ascii").lower() != expected_id.lower() or type_text != b"blob":
                raise ValueError(f"unexpected git object response: {file_path}")
            try:
                size = int(size_text)
            except ValueError as exc:
                raise ValueError(f"invalid blob size header: {file_path}") from exc
            if size < 0 or size > MAX_SAFE_INTEGER:
                raise ValueError(f"invalid blob size: {file_path}")
            hasher = hashlib.sha3_512()
            remaining = size
            while remaining > 0:
                step = chunk_size if chunk_size < remaining else remaining
                chunk = _read_exact(proc.stdout, step)
                hasher.update(chunk)
                del chunk
                remaining -= step
            if _read_exact(proc.stdout, 1) != b"\n":
                raise ValueError(f"missing blob separator newline: {file_path}")
            content_hex = hasher.hexdigest()
            content_digest = hasher.digest()
            path_bytes = file_path.encode("utf-8")
            leaf_digest = hashlib.sha3_512(
                b"\x00" + struct.pack(">I", len(path_bytes)) + path_bytes
                + struct.pack(">Q", size) + content_digest
            ).digest()
            del content_digest
            yield (file_path, size, content_hex, leaf_digest)
    finally:
        try:
            if proc.stdin is not None:
                proc.stdin.close()
        except OSError:
            pass
        if proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
            except OSError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        try:
            if proc.stdout is not None:
                proc.stdout.close()
        except OSError:
            pass


def compute_tree(repo, manifest_name="attest-hmac-sha3-512.json", manifest=None, verify_entries=True):
    """流式复算暂存区 Merkle 根并可选核对 manifest，返回结构化核验 dict。

    manifest 可为 dict、文件路径（绝对或相对 repo），或 None（默认尝试读取
    <repo>/<manifest_name>；若不存在则只做纯根计算）。空树或错误 manifest 抛 ValueError。
    """
    manifest_data = None
    manifest_source = "none"
    if isinstance(manifest, dict):
        manifest_data = manifest
        manifest_source = "dict"
    elif manifest is not None and not isinstance(manifest, (str, Path)):
        raise ValueError("manifest must be a dict, path or None")
    else:
        if isinstance(manifest, (str, Path)) and str(manifest):
            raw_path = Path(manifest)
            candidates = [raw_path] if raw_path.is_absolute() else [Path(repo) / raw_path, raw_path]
        else:
            candidates = [Path(repo) / manifest_name]
        found = None
        for cand in candidates:
            if cand.is_file():
                found = cand
                break
        if found is None:
            if isinstance(manifest, (str, Path)) and str(manifest):
                raise ValueError(f"manifest file not found: {manifest}")
        else:
            try:
                manifest_data = json.loads(found.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError(f"invalid manifest JSON: {found}") from exc
            manifest_source = "worktree_file" if manifest is None or str(manifest) == manifest_name else str(found)

    expected_root = None
    manifest_index = {}
    manifest_declared_count = None
    if manifest_data is not None:
        if not isinstance(manifest_data, dict) or not isinstance(manifest_data.get("files"), list):
            raise ValueError("manifest must contain a files list")
        if "merkle_root_sha3_512" not in manifest_data:
            raise ValueError("manifest missing merkle_root_sha3_512")
        expected_root = manifest_data["merkle_root_sha3_512"]
        if expected_root is not None and not isinstance(expected_root, str):
            raise ValueError("manifest merkle_root_sha3_512 must be a hex string")
        if expected_root is not None:
            expected_root = expected_root.lower()
        manifest_declared_count = manifest_data.get("file_count")
        for entry in manifest_data["files"]:
            if not isinstance(entry, dict) or "path" not in entry:
                raise ValueError("invalid manifest file entry")
            manifest_index[entry["path"]] = (
                entry.get("size"),
                entry.get("content_sha3_512"),
                entry.get("leaf_sha3_512"),
            )

    records = index_records(repo, manifest_name=manifest_name)
    leaves = []
    computed_count = 0
    mismatch_details = []
    seen_paths = set()
    compare_entries = manifest_data is not None and verify_entries

    for path, size, content_hex, leaf_bytes in iter_blob_hashes(repo, records):
        computed_count += 1
        leaves.append(leaf_bytes)
        seen_paths.add(path)
        if compare_entries:
            expected = manifest_index.get(path)
            if expected is None:
                mismatch_details.append((path, "missing_in_manifest"))
            else:
                exp_size, exp_content, exp_leaf = expected
                if exp_size != size:
                    mismatch_details.append((path, "size"))
                if exp_content != content_hex:
                    mismatch_details.append((path, "content_sha3_512"))
                if exp_leaf != leaf_bytes.hex():
                    mismatch_details.append((path, "leaf_sha3_512"))

    if computed_count == 0 or not leaves:
        raise ValueError("cannot build an empty tree")
    merkle_root = _merkle_root_hex(leaves)

    if manifest_data is not None:
        missing_from_tree = len([p for p in manifest_index if p not in seen_paths])
        mismatches_count = len(mismatch_details) + missing_from_tree
        for path in sorted(manifest_index):
            if path not in seen_paths and len(mismatch_details) < 20:
                mismatch_details.append((path, "missing_in_tree"))
        declared_ok = not isinstance(manifest_declared_count, bool) and isinstance(manifest_declared_count, int) and manifest_declared_count == computed_count
        root_ok = (expected_root is None or merkle_root == expected_root)
        entries_ok = (mismatches_count == 0) if verify_entries else True
        ok = bool(declared_ok and root_ok and entries_ok)
        file_count = manifest_declared_count if isinstance(manifest_declared_count, int) and not isinstance(manifest_declared_count, bool) else computed_count
    else:
        mismatches_count = 0
        ok = computed_count > 0
        file_count = computed_count

    return {
        "ok": ok,
        "file_count": file_count,
        "computed_file_count": computed_count,
        "merkle_root": merkle_root,
        "expected_root": expected_root,
        "mismatches_count": mismatches_count,
        "first_mismatches_path_only": [{"path": p, "field": f} for p, f in mismatch_details[:20]],
        "manifest_source": manifest_source,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Streamed SHA3-512 Merkle tree verification of staged Git files.")
    parser.add_argument("--repo", required=True, help="Path to the Git repository (never written to).")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST, help="Manifest filename inside repo or path.")
    parser.add_argument("--json-out", default=None, help="Optional path to write the JSON summary.")
    args = parser.parse_args(argv)

    tracemalloc.start()
    try:
        result = compute_tree(args.repo, manifest_name=args.manifest, manifest=args.manifest)
        result["manifest_source"] = "worktree_file"
        result["manifest_name"] = args.manifest
    except Exception as exc:
        result = {
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}"[:300],
            "manifest_source": "worktree_file",
        }
    current, peak = tracemalloc.get_traced_memory()
    del current
    tracemalloc.stop()
    result["tracemalloc_peak_mb"] = round(peak / (1024 * 1024), 3)
    result["repo"] = str(Path(args.repo).resolve())

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
