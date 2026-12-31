#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_attest_failclosed.py —— 只读、fail-closed 的独立 attest 校验器。

- 纯 Python 标准库；不联网；不调用子进程；不修改/新建任何文件（仅向 stdout/stderr 输出）。
- 支持字节契约：opl-hmac-sha3-512-tree/1（tools/SHA3_TREE.md，与 sha3-tree.mjs 同源）：
    叶 = SHA3-512(0x00 || uint32be(path_utf8_len) || path_utf8 || uint64be(size) || sha3_512(content))
    父 = SHA3-512(0x01 || left_digest || right_digest)；奇数复制右项
    MAC = HMAC-SHA3-512(key, UTF8("OpenPlanLink-A2A-Merkle-v1\\0" 中 \\0 为单字节 NUL)
                        || root_digest || uint64be(file_count)
                        || uint16be(key_id_len) || key_id_utf8
                        || uint16be(generated_at_len) || generated_at_utf8)
- 明确不支持 opl-attest/1（tools/verify.mjs 的另一套无域分隔、叶不绑路径长度的树域），
  传入该 schema 一律以退出码 4 拒绝，杜绝跨算法域混用。
- 绝不 SKIP-as-PASS：未带 MAC、MAC 为 null、未提供有效 64 字节密钥、密钥长度错误，均非零退出。

用法：
  python verify_attest_failclosed.py --root <快照目录> --manifest attest-hmac-sha3-512.json \
      --key-env MY_KEY_HEX_VAR
  # 或 --key-file <64 字节原始密钥文件路径>（显式指定，绝不默认读 ~/.a2a-hmac-key.bin）

托管范围（scope）判定：
  默认 = 快照根目录下全部常规文件（递归，含隐藏文件，不静默忽略 .git），排除项仅为：
    1) manifest 自身的相对路径；
    2) 调用方通过 --exclude-glob 显式给出的 POSIX fnmatch 模式（会在输出中逐条披露）。
  scope 内发现符号链接（文件或目录）或非普通文件 -> 退出码 7（拒绝）。
  scope 内发现声明之外的文件或缺失声明文件 -> 退出码 8。

退出码（状态机，详见主文档判定表）：
  0  ACCEPT            全部校验通过（结构+算法+编码+排序+scope 全集+逐文件哈希+叶+根+HMAC）
  2  E_USAGE           参数错误、--root 不存在/非目录、manifest 不在 root 内或指向符号链接
  3  E_JSON            manifest 不存在/不可读/超大/含 BOM/非 UTF-8/JSON 语法错/重复键/非对象
  4  E_SCHEMA_ALG      schema、tree_algorithm、mac_algorithm、编码契约串、key_id 未知或不匹配
  5  E_STRUCTURE       必填字段缺失、字段集合非法、file_count 类型/范围错、len(files) 不符、
                       entry 字段/类型错、size 非法、generated_at 非规范 UTC、prev 规则违反
  6  E_HEX_ENCODING    root/hmac/content/leaf/prev 非严格 128 位小写十六进制（拒大写/0x/缺前导零）
  7  E_PATH_ORDER      路径不安全（绝对/.. /反斜杠/NUL/盘符冒号/ADS/Windows 保留尾点尾空格等）、
                       路径重复或大小写折叠冲突、未按 UTF-8 字节严格递增、scope 内符号链接
  8  E_FILE_SET        声明文件缺失（NOT_FOUND）或 scope 内存在未声明多余文件
  9  E_HASH_MISMATCH   文件 size / content_sha3_512 / leaf_sha3_512 / merkle_root 任一不符
 10  E_MAC_MISMATCH    HMAC-SHA3-512 计算值与声明值不符（密钥错误或被篡改）
 11  E_AUTH_UNVERIFIED 清单未带有效 MAC（null/空）或校验端缺有效 64 字节 HMAC 密钥
 12  E_INTERNAL        未预期内部异常（兜底非零，绝不默认放行）

注：为防止下游用子串匹配误判，凡非零退出的输出中绝不出现字符串 "PASS" 或 "VERIFIED"。
"""

import argparse
import fnmatch
import hashlib
import hmac
import json
import os
import pathlib
import re
import stat
import struct
import sys
from datetime import datetime

SCHEMA = "opl-hmac-sha3-512-tree/1"
TREE_ALGORITHM = "sha3-512"
MAC_ALGORITHM = "hmac-sha3-512"
LEAF_ENCODING = "0x00 || uint32be(path_utf8_len) || path_utf8 || uint64be(size) || sha3_512(content)"
NODE_ENCODING = "0x01 || left_digest || right_digest; duplicate odd right node"
MAC_ENCODING = (
    "UTF8(OpenPlanLink-A2A-Merkle-v1\\0) || root_digest || uint64be(file_count) || "
    "uint16be(key_id_utf8_len) || key_id_utf8 || uint16be(generated_at_utf8_len) || generated_at_utf8"
)
MAC_DOMAIN = b"OpenPlanLink-A2A-Merkle-v1\x00"

REQUIRED_KEYS = {
    "schema", "generated_at", "tree_algorithm", "mac_algorithm",
    "leaf_encoding", "node_encoding", "mac_encoding", "key_id",
    "file_count", "merkle_root_sha3_512", "hmac_sha3_512", "files",
}
OPTIONAL_KEYS = {
    "root", "commit", "key_fingerprint_sha3_512_16", "prev",
}
ENTRY_KEYS = {"path", "size", "content_sha3_512", "leaf_sha3_512"}

HEX_512_RE = re.compile(r"\A[0-9a-f]{128}\Z")
KEY_ID_RE = re.compile(r"\A[A-Za-z0-9._-]{1,64}\Z")
ISO_UTC_RE = re.compile(r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z\Z")
MAX_SAFE_INT = 2**53 - 1
MAX_MANIFEST_BYTES = 256 * 1024 * 1024

EXIT_NAMES = {
    0: "ACCEPT",
    2: "E_USAGE",
    3: "E_JSON",
    4: "E_SCHEMA_ALG",
    5: "E_STRUCTURE",
    6: "E_HEX_ENCODING",
    7: "E_PATH_ORDER",
    8: "E_FILE_SET",
    9: "E_HASH_MISMATCH",
    10: "E_MAC_MISMATCH",
    11: "E_AUTH_UNVERIFIED",
    12: "E_INTERNAL",
}

# Windows 保留设备名（大小写不敏感），防止跨平台快照落盘歧义
DOS_DEVICES = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}


class Reject(Exception):
    def __init__(self, code: int, reason: str):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def sha3(data: bytes) -> bytes:
    return hashlib.sha3_512(data).digest()


def leaf_bytes(path: str, size: int, content_digest: bytes) -> bytes:
    pb = path.encode("utf-8", errors="strict")
    return sha3(b"\x00" + struct.pack(">I", len(pb)) + pb + struct.pack(">Q", size) + content_digest)


def merkle_root(leaves: list) -> bytes:
    if not leaves:
        raise Reject(5, "empty leaf set is forbidden")
    level = list(leaves)
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            nxt.append(sha3(b"\x01" + left + right))
        level = nxt
    return level[0]


def reject_dup_pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate JSON key: {k!r}")
        out[k] = v
    return out


def reject_constant(val):
    raise ValueError(f"non-standard JSON constant: {val}")


def check_hex512(value, label: str):
    if not isinstance(value, str) or not HEX_512_RE.fullmatch(value):
        raise Reject(6, f"{label} must be exactly 128 lowercase hex chars (got len="
                     f"{len(value) if isinstance(value, str) else type(value).__name__})")


def validate_path_string(path) -> bytes:
    if not isinstance(path, str) or not path:
        raise Reject(7, f"path must be non-empty string: {path!r}")
    try:
        pb = path.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise Reject(7, f"path is not valid UTF-8: {path!r}") from exc
    if path.startswith("/") or "\\" in path or "\x00" in path or "\n" in path or "\r" in path:
        raise Reject(7, f"unsafe path characters: {path!r}")
    if ":" in path:
        raise Reject(7, f"colon/drive/ADS not allowed in path: {path!r}")
    segments = path.split("/")
    for seg in segments:
        if seg in ("", ".", ".."):
            raise Reject(7, f"unsafe path segment in {path!r}")
        if seg.endswith(" ") or seg.endswith("."):
            raise Reject(7, f"trailing dot/space segment not allowed: {path!r}")
        stem = seg.split(".", 1)[0].lower()
        if stem in DOS_DEVICES:
            raise Reject(7, f"reserved device name in path: {path!r}")
    return pb


def validate_manifest_fields(m: dict, require_prev: bool, expect_prev):
    if "schema" not in m:
        raise Reject(5, "missing required top-level field: ['schema']")
    if m["schema"] != SCHEMA:
        raise Reject(4, f"unsupported schema: {m['schema']!r} (only {SCHEMA!r} accepted)")

    keys = set(m.keys())
    missing = sorted(REQUIRED_KEYS - keys)
    if missing:
        raise Reject(5, f"missing required top-level fields: {missing}")
    unknown = sorted(keys - REQUIRED_KEYS - OPTIONAL_KEYS)
    if unknown:
        raise Reject(5, f"unknown top-level fields: {unknown}")

    # MAC 字段缺失键已在上面拦截；值为 None 或空串属于「声明未签名」，在末尾统一判 E_AUTH_UNVERIFIED
    mac_is_null = (m["mac_algorithm"] is None) or (m["hmac_sha3_512"] is None) or (m["hmac_sha3_512"] == "")
    if m["tree_algorithm"] != TREE_ALGORITHM:
        raise Reject(4, f"unknown/mismatched tree_algorithm: {m['tree_algorithm']!r}")
    if not mac_is_null and m["mac_algorithm"] != MAC_ALGORITHM:
        raise Reject(4, f"unknown/mismatched mac_algorithm: {m['mac_algorithm']!r}")
    if m["leaf_encoding"] != LEAF_ENCODING or m["node_encoding"] != NODE_ENCODING:
        raise Reject(4, "leaf_encoding / node_encoding contract mismatch")
    if m["mac_encoding"] != MAC_ENCODING:
        raise Reject(4, "mac_encoding contract mismatch")

    kid = m["key_id"]
    if not isinstance(kid, str) or not KEY_ID_RE.fullmatch(kid):
        raise Reject(4, f"invalid key_id: {kid!r}")

    gen = m["generated_at"]
    if not isinstance(gen, str) or not ISO_UTC_RE.fullmatch(gen):
        raise Reject(5, f"generated_at must be canonical YYYY-MM-DDTHH:MM:SS.mmmZ: {gen!r}")
    try:
        datetime.strptime(gen, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError as exc:
        raise Reject(5, f"generated_at invalid calendar time: {gen!r}") from exc

    fc = m["file_count"]
    if type(fc) is not int or fc < 1 or fc > MAX_SAFE_INT:
        raise Reject(5, f"file_count must be integer in [1, 2^53-1] (empty tree rejected), got {fc!r}")

    files = m["files"]
    if not isinstance(files, list) or len(files) != fc:
        raise Reject(5, f"files must be array of length file_count ({fc}), got "
                     f"{type(files).__name__} len={len(files) if isinstance(files, list) else 'NA'}")

    prev_pb = None
    folded = set()
    for idx, entry in enumerate(files):
        if not isinstance(entry, dict) or set(entry.keys()) != ENTRY_KEYS:
            raise Reject(5, f"entry #{idx} field set mismatch (missing or extra keys)")
        pb = validate_path_string(entry["path"])
        if prev_pb is not None and pb <= prev_pb:
            raise Reject(7, f"paths not strictly increasing in UTF-8 byte order at #{idx}: {entry['path']!r}")
        prev_pb = pb
        cf = entry["path"].lower()
        if cf in folded:
            raise Reject(7, f"case-fold path collision: {entry['path']!r}")
        folded.add(cf)
        sz = entry["size"]
        if type(sz) is not int or sz < 0 or sz > MAX_SAFE_INT:
            raise Reject(5, f"entry #{idx} size invalid: {sz!r}")

    check_hex512(m["merkle_root_sha3_512"], "merkle_root_sha3_512")
    if not mac_is_null:
        check_hex512(m["hmac_sha3_512"], "hmac_sha3_512")
    for idx, entry in enumerate(files):
        check_hex512(entry["content_sha3_512"], f"files[{idx}].content_sha3_512")
        check_hex512(entry["leaf_sha3_512"], f"files[{idx}].leaf_sha3_512")

    if require_prev or expect_prev is not None or "prev" in m:
        if "prev" not in m:
            raise Reject(5, "prev field required but missing")
        check_hex512(m["prev"], "prev")
        if m["prev"] == m["merkle_root_sha3_512"]:
            raise Reject(5, "prev must not equal current merkle_root (self-loop chain)")
        if expect_prev is not None and m["prev"] != expect_prev:
            raise Reject(5, "prev does not match expected previous root (--expect-prev)")

    return mac_is_null


def match_any_glob(rel_posix: str, patterns) -> bool:
    return any(fnmatch.fnmatchcase(rel_posix, pat) for pat in patterns)


def collect_scope_and_verify_files(root: pathlib.Path, m: dict, manifest_rel: str, exclude_globs):
    files = m["files"]
    declared_map = {e["path"]: e for e in files}
    excluded = [manifest_rel] + list(exclude_globs)
    on_disk = set()

    # 拒绝符号链接：目录与文件都检查（followlinks=False 下仍需显式查 dirs 中的链接）
    for dirpath, dirnames, filenames in os.walk(str(root), topdown=True, followlinks=False):
        base = pathlib.Path(dirpath)
        kept_dirs = []
        for d in sorted(dirnames):
            full = base / d
            rel = full.relative_to(root).as_posix()
            if full.is_symlink():
                if match_any_glob(rel, exclude_globs):
                    continue
                raise Reject(7, f"symbolic link directory in scope: {rel}")
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fn in sorted(filenames):
            full = base / fn
            rel = full.relative_to(root).as_posix()
            if rel == manifest_rel or match_any_glob(rel, exclude_globs):
                continue
            try:
                st = full.lstat()
            except OSError as exc:
                raise Reject(8, f"cannot lstat snapshot file {rel}: {exc}") from exc
            if full.is_symlink() or not stat.S_ISREG(st.st_mode):
                raise Reject(7, f"non-regular file or symlink in scope: {rel}")
            on_disk.add(rel)

    declared_set = set(declared_map.keys())
    missing = sorted(declared_set - on_disk, key=lambda s: s.encode("utf-8"))
    extra = sorted(on_disk - declared_set, key=lambda s: s.encode("utf-8"))
    if missing or extra:
        parts = []
        if missing:
            parts.append(f"NOT_FOUND {len(missing)} declared files (e.g. {missing[:5]})")
        if extra:
            parts.append(f"EXTRA {len(extra)} undeclared managed files (e.g. {extra[:5]})")
        raise Reject(8, "; ".join(parts))

    # 逐文件：size -> content_sha3_512 -> leaf_sha3_512（同时收集实算叶以复算根）
    computed_leaves = []
    bad_size, bad_content, bad_leaf = [], [], []
    for entry in files:
        rel = entry["path"]
        fp = root / rel
        # 词法与解析后双重遏制越界
        try:
            resolved = fp.resolve(strict=True)
            if not resolved.is_relative_to(root) or resolved == root:
                raise Reject(7, f"path escapes snapshot root: {rel}")
            data = resolved.read_bytes()
        except Reject:
            raise
        except OSError as exc:
            raise Reject(8, f"file unreadable during verification {rel}: {exc}") from exc

        cd = sha3(data)
        if len(data) != entry["size"]:
            bad_size.append(rel)
        if not hmac.compare_digest(cd.hex(), entry["content_sha3_512"]):
            bad_content.append(rel)
        actual_leaf = leaf_bytes(rel, len(data), cd)
        if not hmac.compare_digest(actual_leaf.hex(), entry["leaf_sha3_512"]):
            bad_leaf.append(rel)
        computed_leaves.append(actual_leaf)

    if bad_size or bad_content or bad_leaf:
        raise Reject(9, f"snapshot file mismatch: size_bad={len(bad_size)} {bad_size[:3]}, "
                     f"content_sha3_bad={len(bad_content)} {bad_content[:3]}, "
                     f"leaf_sha3_bad={len(bad_leaf)} {bad_leaf[:3]}")

    calc_root = merkle_root(computed_leaves).hex()
    if not hmac.compare_digest(calc_root, m["merkle_root_sha3_512"]):
        raise Reject(9, f"merkle_root_sha3_512 mismatch: computed {calc_root[:16]}... != declared "
                     f"{m['merkle_root_sha3_512'][:16]}...")

    return len(computed_leaves), excluded


def load_hmac_key(args) -> bytes:
    if bool(args.key_env) == bool(args.key_file):
        raise Reject(11, "specify exactly one of --key-env or --key-file (no default key fallback)")
    if args.key_env:
        raw = os.environ.get(args.key_env)
        if raw is None:
            raise Reject(11, f"key env var {args.key_env!r} is not set")
        if not re.fullmatch(r"[0-9a-fA-F]{128}", raw):
            raise Reject(11, f"key env var {args.key_env!r} must be hex of 64 bytes (128 hex chars)")
        try:
            key = bytes.fromhex(raw)
        except ValueError as exc:
            raise Reject(11, "key env hex decode failed") from exc
        if len(key) != 64:
            raise Reject(11, "decoded key is not 64 bytes")
        return key
    kp = pathlib.Path(args.key_file)
    try:
        if kp.is_symlink() or not kp.is_file():
            raise Reject(11, "key-file is symlink or not a regular file")
        key = kp.read_bytes()
    except OSError as exc:
        raise Reject(11, f"cannot read key-file: {exc}") from exc
    if len(key) != 64:
        raise Reject(11, f"key-file must contain exactly 64 raw bytes, got {len(key)}")
    return key


def run_verify(args, stages: list) -> tuple:
    # 返回 (exit_code, info_dict)；stages 由调用方传入并原地追加，异常中断时已完成阶段仍可留痕
    root_arg = pathlib.Path(args.root)
    if not root_arg.exists() or not root_arg.is_dir():
        raise Reject(2, f"--root is not an existing directory: {args.root}")
    root = root_arg.resolve(strict=True)

    mp_arg = pathlib.Path(args.manifest)
    if not mp_arg.is_absolute():
        mp_arg = root / mp_arg
    if mp_arg.is_symlink() or not mp_arg.exists() or not mp_arg.is_file():
        raise Reject(3, f"manifest missing or not a regular non-symlink file: {mp_arg}")
    mp = mp_arg.resolve(strict=True)
    if not mp.is_relative_to(root) or mp == root:
        raise Reject(2, "--manifest must be located inside --root")
    manifest_rel = mp.relative_to(root).as_posix()

    raw = mp.read_bytes()
    if len(raw) == 0 or len(raw) > MAX_MANIFEST_BYTES:
        raise Reject(3, f"manifest size invalid: {len(raw)} bytes")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise Reject(3, "manifest must not contain UTF-8 BOM")
    try:
        text = raw.decode("utf-8", errors="strict")
        m = json.loads(text, object_pairs_hook=reject_dup_pairs, parse_constant=reject_constant)
    except (UnicodeDecodeError, ValueError) as exc:
        raise Reject(3, f"invalid JSON manifest: {exc}") from exc
    if not isinstance(m, dict):
        raise Reject(3, "manifest JSON top-level value must be an object")

    stages.append(f"STAGE manifest_load = OK ({manifest_rel}, {len(raw)} bytes)")
    mac_is_null = validate_manifest_fields(m, args.require_prev, args.expect_prev)
    stages.append(f"STAGE schema_alg_structure_encoding = OK ({SCHEMA})")

    verified_count, excluded = collect_scope_and_verify_files(root, m, manifest_rel, args.exclude_glob)
    stages.append(f"STAGE scope_files_leaves_root = OK ({verified_count} files, root={m['merkle_root_sha3_512'][:16]}...)")

    if mac_is_null:
        raise Reject(11, "manifest has null/empty MAC (unsigned) — fail-closed, unauthenticated manifest")
    key = load_hmac_key(args)
    kid_b = m["key_id"].encode("utf-8")
    gen_b = m["generated_at"].encode("utf-8")
    if len(kid_b) > 0xFFFF or len(gen_b) > 0xFFFF:
        raise Reject(5, "key_id or generated_at utf8 length exceeds uint16 range")
    mac_msg = (
        MAC_DOMAIN
        + bytes.fromhex(m["merkle_root_sha3_512"])
        + struct.pack(">Q", m["file_count"])
        + struct.pack(">H", len(kid_b)) + kid_b
        + struct.pack(">H", len(gen_b)) + gen_b
    )
    calc_mac = hmac.new(key, mac_msg, hashlib.sha3_512).digest()
    decl_mac = bytes.fromhex(m["hmac_sha3_512"])
    if not hmac.compare_digest(calc_mac, decl_mac):
        raise Reject(10, "HMAC-SHA3-512 mismatch (wrong key or tampered MAC)")
    stages.append("STAGE hmac_sha3_512 = OK (64-byte key via explicit source, compare_digest matched)")

    info = {
        "schema": m["schema"],
        "manifest": manifest_rel,
        "file_count": verified_count,
        "merkle_root_sha3_512": m["merkle_root_sha3_512"],
        "scope_exclusions": excluded,
        "hmac_verified": True,
    }
    return 0, info


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Read-only fail-closed attest verifier (stdlib only)")
    ap.add_argument("--root", default=".", help="directory snapshot root")
    ap.add_argument("--manifest", default="attest-hmac-sha3-512.json",
                    help="manifest path (relative to --root, or absolute inside --root)")
    ap.add_argument("--key-env", default=None, help="env var name holding 128-hex (64-byte) HMAC key")
    ap.add_argument("--key-file", default=None, help="path to raw 64-byte HMAC key file (explicit only)")
    ap.add_argument("--exclude-glob", action="append", default=[],
                    help="explicit POSIX fnmatch scope exclusion (repeatable; printed in report)")
    ap.add_argument("--require-prev", action="store_true", help="require canonical prev field (chain linkage)")
    ap.add_argument("--expect-prev", default=None, help="require prev to equal this 128-hex root")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON result on stdout")
    args = ap.parse_args(argv)

    code, reason, info, stages = 12, "internal error", {}, []
    try:
        code, info = run_verify(args, stages)
    except Reject as rj:
        code, reason = rj.code, rj.reason
    except Exception as exc:  # noqa: BLE001 — 兜底必须非零，绝不默认通过
        code, reason = 12, f"unexpected internal exception: {type(exc).__name__}: {exc}"

    for line in stages:
        print(line)
    if code == 0:
        print("VERDICT=ACCEPT")
        print(f"ROOT={info['merkle_root_sha3_512']}")
        print(f"COUNT={info['file_count']} HMAC=VERIFIED_BY_HMAC_SHA3_512")
    else:
        print(f"VERDICT=REJECT code={code} ({EXIT_NAMES.get(code, 'UNKNOWN')}) reason={reason}")
    if args.json:
        payload = {
            "exit_code": code,
            "verdict": "ACCEPT" if code == 0 else "REJECT",
            "code_name": EXIT_NAMES.get(code, "UNKNOWN"),
            "reason": reason if code != 0 else "all checks passed",
            "info": info,
        }
        print("JSON_RESULT=" + json.dumps(payload, ensure_ascii=False, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
