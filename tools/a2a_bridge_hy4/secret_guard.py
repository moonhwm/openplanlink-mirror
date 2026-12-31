#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0
# -*- coding: utf-8 -*-
"""secret_guard.py —— 零回显凭据守卫（纯标准库，行号自 1 起，绝不回显凭据值或其片段）。

强规则（strong，绝不因变量名含 _KEY/_TOKEN 等而降级）与上下文规则（context，配合窄豁免）。
所有命中字典仅含：path, line, rule_id, severity, match_length。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

DEFAULT_MAX_BYTES = 5 * 1024 * 1024
MAX_LINE_CHARS = 200000

SUPPORTED_EXTS = frozenset({
    ".py", ".md", ".bat", ".cmd", ".ps1", ".sh", ".js", ".mjs", ".cjs",
    ".json", ".yaml", ".yml", ".txt", ".ini", ".cfg", ".toml",
})

FIXTURE_DIR_NAMES = frozenset({"test", "tests", "fixtures", "examples"})

# 规则表：(rule_id, kind, severity, pattern)。字面量均带字符类括号，不会自匹配源码。
_RULE_SPECS = [
    ("strong_sk", "strong", "high", r"sk-[A-Za-z0-9_-]{20,}"),
    ("strong_ark", "strong", "high", r"ark-[A-Za-z0-9_-]{20,}"),
    ("strong_akia", "strong", "high", r"AKIA[0-9A-Z]{16}"),
    ("strong_ltai", "strong", "high", r"LTAI[0-9A-Za-z]{12,}"),
    ("strong_ms_uuid", "strong", "high",
     r"ms-[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"),
    ("strong_sctp", "strong", "high", r"sctp[a-z0-9]{20,}"),
    ("strong_pem", "strong", "high", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("ctx_var_assign", "context", "medium",
     r"(?i)[\"']?([A-Za-z_][A-Za-z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|SENDKEY)[A-Za-z0-9_]*)"
     r"[\"']?\s*[:=]\s*(?:[rRuU])?[\"']([^\"'\r\n]{24,})[\"']"),
    ("ctx_cred_label", "context", "medium",
     r"(?i)(?:密码|passwd|password)\s*[:：=]\s*([^\s，。；）)】]{8,})"),
    ("ctx_gitcode_token", "context", "medium",
     r"(?i)(?:access_token|personal_token|gitcode_token)[\"'\s:=]{1,6}([A-Za-z0-9]{20,})"),
]

STRONG_RULES = tuple(
    (rid, sev, re.compile(pat)) for rid, kind, sev, pat in _RULE_SPECS if kind == "strong"
)
CONTEXT_RULES = tuple(
    (rid, sev, re.compile(pat)) for rid, kind, sev, pat in _RULE_SPECS if kind == "context"
)
ALL_RULE_IDS = tuple(rid for rid, *_ in _RULE_SPECS)

_PLACEHOLDER_MARKERS = ("your_", "placeholder", "redacted", "example", "xxxx")
_STRIP_PREFIXES = ("sk-cp-", "sk-", "ark-", "ms-", "sctp", "akia", "ltai")


def shannon_entropy(text: str) -> float:
    """计算字符串的 Shannon 熵（bits/char）。空串返回 0.0。"""
    n = len(text)
    if n == 0:
        return 0.0
    counts = Counter(text)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def _longest_unit_step_run(s: str) -> int:
    """同类字符（纯字母或纯数字）连续步长 ±1 的最长跑长度。"""
    best = cur = 0
    prev_o = None
    prev_cat = None
    direction = 0
    for ch in s:
        cat = "a" if ch.isalpha() else ("d" if ch.isdigit() else None)
        o = ord(ch.lower())
        if cat is not None and prev_o is not None and cat == prev_cat and abs(o - prev_o) == 1:
            step = 1 if o > prev_o else -1
            if direction == 0 or step == direction:
                cur += 1
                direction = step
            else:
                cur = 2
                direction = step
        else:
            cur = 1
            direction = 0
        if cat is not None:
            prev_o = o
            prev_cat = cat
            if cur > best:
                best = cur
        else:
            prev_o = prev_cat = None
    return best


def is_exempt(token: str, path: str | None = None) -> bool:
    """窄豁免判定。仅依据 token 自身特征，默认不按路径豁免。

    豁免口径：①区分字符数 <=4；②明确占位字样（your_ / placeholder / redacted / example / xxxx，大小写不敏感）；
    ③纯顺序串（剥除常见前缀后整串同类顺序长度 >=6，或含 >=10 位连续同类升降序片段）。
    """
    t = (token or "").strip().strip("\"'")
    if not t:
        return True
    if len(set(t)) <= 4:
        return True
    low = t.lower()
    if any(marker in low for marker in _PLACEHOLDER_MARKERS):
        return True
    body = low
    for pref in _STRIP_PREFIXES:
        if body.startswith(pref):
            body = body[len(pref):]
            break
    alnum_body = "".join(ch for ch in body if ch.isalnum())
    if len(alnum_body) >= 6:
        steps = {ord(alnum_body[i + 1]) - ord(alnum_body[i]) for i in range(len(alnum_body) - 1)}
        if steps in ({1}, {-1}) and len({ch.isalpha() for ch in alnum_body}) == 1:
            return True
    return _longest_unit_step_run(alnum_body) >= 10


def _collect_line_hits(line: str, rel_path: str, line_no: int, out: list[dict]) -> None:
    strong_spans: list[tuple[int, int]] = []
    for rid, sev, pat in STRONG_RULES:
        for m in pat.finditer(line):
            tok = m.group(0)
            if is_exempt(tok):
                continue
            s, e = m.span(0)
            if any(s < pe and ps < e for ps, pe in strong_spans):
                continue
            strong_spans.append((s, e))
            out.append({
                "path": rel_path, "line": line_no, "rule_id": rid,
                "severity": sev, "match_length": len(tok),
            })
    for rid, sev, pat in CONTEXT_RULES:
        for m in pat.finditer(line):
            if rid == "ctx_var_assign":
                val = m.group(2)
                s, e = m.span(2)
                if len(val) < 24 or shannon_entropy(val) < 3.5:
                    continue
            elif rid == "ctx_gitcode_token":
                val = m.group(1)
                s, e = m.span(1)
                if len(val) < 20 or shannon_entropy(val) < 3.5:
                    continue
            else:
                val = m.group(1).strip("\"'")
                if len(val) < 8:
                    continue
                s, e = m.span(1)
            if is_exempt(val):
                continue
            # 与强规则命中区间重叠时以强规则为准，避免同一凭据重复计数
            if any(s < pe and ps < e for ps, pe in strong_spans):
                continue
            out.append({
                "path": rel_path, "line": line_no, "rule_id": rid,
                "severity": sev, "match_length": len(val),
            })


def scan_text(text: str, rel_path: str = "<text>") -> list[dict]:
    """扫描内存文本，返回无凭据值命中字典列表（行号从 1 开始）。"""
    hits: list[dict] = []
    for idx, raw_line in enumerate(text.splitlines(), start=1):
        _collect_line_hits(raw_line[:MAX_LINE_CHARS], str(rel_path), idx, hits)
    return hits


def _scan_file_status(path: str, max_bytes: int) -> tuple[list[dict], str]:
    """内部实现：返回 (hits, status)。status ∈ ok / large / binary / error。"""
    try:
        size = os.path.getsize(path)
        if size > max_bytes:
            return [], "large"
        with open(path, "rb") as fb:
            head = fb.read(8192)
        if b"\x00" in head:
            return [], "binary"
        rel = Path(path).as_posix()
        hits: list[dict] = []
        line_no = 1
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            while True:
                line = f.readline(MAX_LINE_CHARS)
                if not line:
                    break
                if "\x00" in line:
                    return [], "binary"
                if line.endswith("\n"):
                    _collect_line_hits(line, rel, line_no, hits)
                    line_no += 1
                else:
                    # 超长单行：只扫前 MAX_LINE_CHARS 片段并丢弃该行剩余部分，防内存峰值
                    _collect_line_hits(line, rel, line_no, hits)
                    while True:
                        rest = f.readline(MAX_LINE_CHARS)
                        if not rest or rest.endswith("\n"):
                            break
                    line_no += 1
        return hits, "ok"
    except (OSError, UnicodeError):
        return [], "error"


def scan_file(path: str | os.PathLike, max_bytes: int = DEFAULT_MAX_BYTES) -> list[dict]:
    """扫描单个文本文件；二进制或超过 max_bytes 时返回空列表。"""
    hits, _status = _scan_file_status(os.fspath(path), max_bytes)
    return hits


def scan_paths(
    roots,
    max_bytes: int = DEFAULT_MAX_BYTES,
    exclude_fixture_dirs: bool = False,
) -> dict:
    """扫描文件或目录列表，返回汇总字典（含无值 hits 与跳过计数）。

    目录遍历恒跳过 .git；exclude_fixture_dirs 默认 False（不按目录名豁免测试夹具）。
    """
    if isinstance(roots, (str, os.PathLike)):
        root_list = [os.fspath(roots)]
    else:
        root_list = [os.fspath(r) for r in roots]

    hits: list[dict] = []
    files_scanned = 0
    skipped_large_files = 0
    skipped_binary_files = 0
    seen: set[str] = set()

    def handle_file(fp: str) -> None:
        nonlocal files_scanned, skipped_large_files, skipped_binary_files
        key = os.path.normcase(os.path.abspath(fp))
        if key in seen:
            return
        seen.add(key)
        if Path(fp).suffix.lower() not in SUPPORTED_EXTS:
            return
        fhits, status = _scan_file_status(fp, max_bytes)
        if status == "ok":
            files_scanned += 1
            hits.extend(fhits)
        elif status == "large":
            skipped_large_files += 1
        elif status == "binary":
            skipped_binary_files += 1

    for root in root_list:
        if os.path.isfile(root):
            handle_file(root)
            continue
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(
                d for d in dirnames
                if d != ".git"
                and not (exclude_fixture_dirs and d.lower() in FIXTURE_DIR_NAMES)
            )
            for name in sorted(filenames):
                handle_file(os.path.join(dirpath, name))

    return {
        "hits": hits,
        "files_scanned": files_scanned,
        "skipped_large_files": skipped_large_files,
        "skipped_binary_files": skipped_binary_files,
    }


def summarize(result: dict, roots: list[str]) -> dict:
    by_rule = {rid: 0 for rid in ALL_RULE_IDS}
    for h in result["hits"]:
        by_rule[h["rule_id"]] = by_rule.get(h["rule_id"], 0) + 1
    return {
        "roots": roots,
        "files_scanned": result["files_scanned"],
        "skipped_large_files": result["skipped_large_files"],
        "skipped_binary_files": result["skipped_binary_files"],
        "hit_count": len(result["hits"]),
        "by_rule": by_rule,
        "hits": result["hits"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="零回显凭据扫描守卫")
    parser.add_argument("--root", action="append", required=True, help="扫描根（可重复）")
    parser.add_argument("--fail-on-hit", action="store_true", help="有命中时退出码为 1")
    parser.add_argument("--json-out", default=None, help="将汇总 JSON 写入指定路径")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    result = scan_paths(args.root, max_bytes=args.max_bytes)
    summary = summarize(result, args.root)
    payload = json.dumps(summary, ensure_ascii=False, indent=2)
    sys.stdout.write(payload + "\n")
    if args.json_out:
        out_path = Path(args.json_out)
        if out_path.parent:
            out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")
    return 1 if (args.fail_on_hit and summary["hit_count"] > 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
