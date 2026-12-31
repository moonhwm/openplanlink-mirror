#!/usr/bin/env python3
# verify_chain.py — 独立复算 OpenPlanLink Panel 审计链
# 仅用 Python 标准库；规范序列化规则与 server.js 严格一致：
#   顶层按固定字段顺序 seq,ts,type,actor,params,prev_hash 拼成紧凑 JSON；
#   params 内部按键字典序递归排序；字符串用 JSON 转义；整数用十进制；无空格。
# 用法：python verify_chain.py [chain.jsonl|chain.json]
#   省略路径时默认读取脚本同目录 data/chain.jsonl。
# 退出码：0=PASS，1=断链/篡改，2=文件不可读。

import sys
import os
import json
import hashlib

GENESIS = "GENESIS"


def stable_value(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError("non-finite number")
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    if isinstance(v, list):
        return "[" + ",".join(stable_value(x) for x in v) + "]"
    if isinstance(v, dict):
        keys = sorted(v.keys())
        return "{" + ",".join(
            json.dumps(k, ensure_ascii=False, separators=(",", ":")) + ":" + stable_value(v[k])
            for k in keys
        ) + "}"
    raise TypeError("unsupported type: " + type(v).__name__)


def canonical_json(entry):
    return (
        "{"
        + '"seq":' + stable_value(entry["seq"]) + ","
        + '"ts":' + stable_value(entry["ts"]) + ","
        + '"type":' + stable_value(entry["type"]) + ","
        + '"actor":' + stable_value(entry["actor"]) + ","
        + '"params":' + stable_value(entry["params"]) + ","
        + '"prev_hash":' + stable_value(entry["prev_hash"])
        + "}"
    )


def compute_hash(entry):
    return hashlib.sha256(canonical_json(entry).encode("utf-8")).hexdigest()


def load_chain(path):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    stripped = text.strip()
    if not stripped:
        return []
    if stripped[0] == "[":
        data = json.loads(stripped)
        if not isinstance(data, list):
            raise ValueError("top-level JSON array expected")
        return data
    entries = []
    for i, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError as e:
            raise ValueError("line %d: invalid JSON: %s" % (i, e))
    return entries


def main(argv):
    default_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "chain.jsonl")
    path = argv[1] if len(argv) > 1 else default_path
    if not os.path.exists(path):
        print("FAIL  chain file not found: %s" % path)
        return 2
    try:
        entries = load_chain(path)
    except Exception as e:
        print("FAIL  chain load error: %s" % e)
        return 2

    print("CHAIN  %s" % path)
    print("COUNT  %d" % len(entries))
    if not entries:
        print("PASS  chain is empty (0 entries); nothing to verify")
        return 0

    ok = True
    prev = GENESIS
    for idx, entry in enumerate(entries, 1):
        problems = []
        if not isinstance(entry, dict):
            print("FAIL  entry #%d: not a JSON object" % idx)
            print("     断链位置: 第 %d 条" % idx)
            ok = False
            prev = None
            continue

        if entry.get("seq") != idx:
            problems.append("seq expected %d got %r" % (idx, entry.get("seq")))
        if entry.get("prev_hash") != prev:
            problems.append("prev_hash break: expected %r got %r" % (prev, entry.get("prev_hash")))

        calc = None
        try:
            calc = compute_hash(entry)
        except Exception as e:
            problems.append("canonicalization error: %s" % e)
        if calc is not None and entry.get("hash") != calc:
            problems.append("hash mismatch: stored=%r recomputed=%r" % (entry.get("hash"), calc))

        h = entry.get("hash")
        if not (isinstance(h, str) and len(h) == 64 and all(c in "0123456789abcdef" for c in h)):
            problems.append("hash not lowercase 64-hex")

        if problems:
            ok = False
            print("FAIL  entry #%d (seq=%r): %s" % (idx, entry.get("seq"), "; ".join(problems)))
            print("     断链位置: 第 %d 条 / seq %r" % (idx, entry.get("seq")))
        else:
            print("OK    entry #%d (seq=%r) hash=%s" % (idx, entry.get("seq"), h))
        prev = entry.get("hash")

    if ok:
        print("PASS  chain verified: %d entries, all hashes and links valid" % len(entries))
        return 0
    print("FAIL  chain verification failed (see entries above)")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
