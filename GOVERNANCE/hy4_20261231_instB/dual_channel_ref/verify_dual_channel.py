# -*- coding: utf-8 -*-
"""
双通道本地对账工具（W8 / T-P2-03 配套件）

职责：对两个本地目录做逐文件对账，输出一致/缺失/差异清单与 SHA3-512 Merkle 根。
零第三方依赖：仅用 argparse / hashlib / json / os / sys / datetime。

实现约束（对齐纲要 §36）：
  - 仅 SHA3-512（hashlib.sha3_512，FIPS 202）；禁止与原始 Keccak-512 混用。
  - 域分离：LEAF_PREFIX=b"\\x00"，NODE_PREFIX=b"\\x01"，杜绝叶子/内部节点歧义。
  - 奇节点：提升（promote）而非复制（duplicate），结构无歧义。
  - 空树：返回 None，不以空串充当合法根。
  - 叶标识：相对根目录的文件路径；排序后构树，保证确定性。

用法：
  python verify_dual_channel.py --selftest --out TEST_RESULT.txt
  python verify_dual_channel.py --dir-a <A> --dir-b <B> [--out REPORT.json]
本工具不联网、不读凭据、不调用任何外部服务、不改动两份在线文档。
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

ALGO = "SHA3-512 (FIPS 202, hashlib.sha3_512)"
LEAF_PREFIX = b"\x00"
NODE_PREFIX = b"\x01"
LEAF_DELIM = b"\x1f"          # 路径与内容之间的域内分隔符
KECCAK_MIXED = False          # 硬口径：本工具从不调用 Keccak-512
ODD_NODE_POLICY = "promote"
EMPTY_TREE_ROOT = None


def sha3_512(data: bytes) -> str:
    """唯一允许的哈希原语：hashlib.sha3_512。返回小写 hex。"""
    return hashlib.sha3_512(data).hexdigest()


def leaf_hash(rel_path: str, content: bytes) -> str:
    """叶 = SHA3-512(0x00 || rel_path_utf8 || 0x1f || content)。rel 为相对根路径。"""
    return sha3_512(LEAF_PREFIX + rel_path.encode("utf-8") + LEAF_DELIM + content)


def node_hash(left_hex: str, right_hex: str) -> str:
    """内部 = SHA3-512(0x01 || left_hex_ascii || right_hex_ascii)。"""
    return sha3_512(NODE_PREFIX + left_hex.encode("ascii") + right_hex.encode("ascii"))


def build_tree(leaf_hashes):
    """返回 (root, levels)；levels[0] 为叶层。空输入返回 (None, [])。

    奇节点原样提升到上一层（promote），不复制、不补叶，结构无歧义。
    """
    leaf_hashes = list(leaf_hashes)
    if not leaf_hashes:
        return None, []
    levels = [list(leaf_hashes)]
    cur = list(leaf_hashes)
    while len(cur) > 1:
        nxt = [node_hash(cur[i], cur[i + 1]) for i in range(0, len(cur) - 1, 2)]
        if len(cur) % 2 == 1:
            nxt.append(cur[-1])            # 落单节点提升，不复制
        cur = nxt
        levels.append(cur)
    return cur[0], levels


def root_of(files: dict):
    """对 {rel: bytes} 计算 Merkle 根；先按 rel 排序再构树，保证确定性。"""
    leaves = [leaf_hash(rel, files[rel]) for rel in sorted(files.keys())]
    return build_tree(leaves)


def scan_dir(dirpath: str) -> dict:
    """递归扫描目录，返回 {相对路径(正斜杠): 原始字节}。"""
    out = {}
    for dp, dns, fns in os.walk(dirpath):
        dns.sort()
        for fn in sorted(fns):
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, dirpath).replace("\\", "/")
            try:
                with open(full, "rb") as fh:
                    out[rel] = fh.read()
            except OSError:
                continue
    return out


def reconcile_maps(a: dict, b: dict) -> dict:
    """纯函数对账：{rel: bytes} A 与 B。不产生任何文件 I/O。"""
    set_a, set_b = set(a), set(b)
    common = sorted(set_a & set_b)
    only_a = sorted(set_a - set_b)
    only_b = sorted(set_b - set_a)

    consistent = [rel for rel in common if a[rel] == b[rel]]
    differ = [rel for rel in common if a[rel] != b[rel]]

    root_a, levels_a = root_of(a)
    root_b, levels_b = root_of(b)

    status = "MATCH"
    if differ or only_a or only_b or (root_a != root_b):
        status = "MISMATCH"

    return {
        "algo": ALGO,
        "domain_separation": {"LEAF_PREFIX": "0x00", "NODE_PREFIX": "0x01"},
        "odd_node_policy": ODD_NODE_POLICY,
        "keccak512_mixed": KECCAK_MIXED,
        "file_count_a": len(a),
        "file_count_b": len(b),
        "consistent": consistent,
        "differ": differ,
        "missing_in_a": only_b,     # 仅 B 有 → A 缺失
        "missing_in_b": only_a,     # 仅 A 有 → B 缺失
        "root_a_sha3_512": root_a,
        "root_b_sha3_512": root_b,
        "levels_a": [len(x) for x in levels_a],
        "levels_b": [len(x) for x in levels_b],
        "status": status,
    }


def reconcile_dirs(dir_a: str, dir_b: str) -> dict:
    """目录对账包装：扫描两个目录后调用 reconcile_maps。"""
    out = {"dir_a": os.path.abspath(dir_a), "dir_b": os.path.abspath(dir_b)}
    for key, path in (("a", dir_a), ("b", dir_b)):
        if not os.path.isdir(path):
            out["scan_error_%s" % key] = "NOT_A_DIR: %s" % path
            return out
    out.update(reconcile_maps(scan_dir(dir_a), scan_dir(dir_b)))
    return out


def selftest() -> dict:
    """四类必需自检：正例 / 内容篡改 / 文件缺失 / 空树；全部内存态，不写临时文件。"""
    checks = {}

    # 1) 正例：两目录完全一致
    base = {"a.txt": b"alpha", "b.txt": b"beta", "c.txt": b"gamma"}
    pos = reconcile_maps(dict(base), dict(base))
    checks["positive"] = {
        "status": pos["status"],
        "consistent": pos["consistent"],
        "differ": pos["differ"],
        "missing_in_a": pos["missing_in_a"],
        "missing_in_b": pos["missing_in_b"],
        "roots_equal": pos["root_a_sha3_512"] == pos["root_b_sha3_512"],
    }
    checks["positive"]["PASS"] = (
        pos["status"] == "MATCH"
        and pos["consistent"] == ["a.txt", "b.txt", "c.txt"]
        and not pos["differ"] and not pos["missing_in_a"] and not pos["missing_in_b"]
        and checks["positive"]["roots_equal"]
    )

    # 2) 内容篡改：改一个字节 → 差异命中且根改变
    tampered = dict(base)
    tampered["b.txt"] = b"beta-TAMPERED"
    tam = reconcile_maps(dict(base), tampered)
    checks["content_tamper"] = {
        "status": tam["status"],
        "differ": tam["differ"],
        "roots_equal": tam["root_a_sha3_512"] == tam["root_b_sha3_512"],
    }
    checks["content_tamper"]["PASS"] = (
        tam["status"] == "MISMATCH"
        and tam["differ"] == ["b.txt"]
        and not checks["content_tamper"]["roots_equal"]
    )

    # 3) 文件缺失：B 少一个文件 → 缺失命中且根改变
    missing = {k: v for k, v in base.items() if k != "c.txt"}
    mis = reconcile_maps(dict(base), missing)
    checks["file_missing"] = {
        "status": mis["status"],
        "missing_in_b": mis["missing_in_b"],
        "roots_equal": mis["root_a_sha3_512"] == mis["root_b_sha3_512"],
    }
    checks["file_missing"]["PASS"] = (
        mis["status"] == "MISMATCH"
        and mis["missing_in_b"] == ["c.txt"]
        and not checks["file_missing"]["roots_equal"]
    )

    # 4) 空树：两空目录 → 根均为 None，叶层为空
    empty = reconcile_maps({}, {})
    root_e, levels_e = root_of({})
    checks["empty_tree"] = {
        "status": empty["status"],
        "root_a": empty["root_a_sha3_512"],
        "root_b": empty["root_b_sha3_512"],
        "levels_a": empty["levels_a"],
        "root_is_none": root_e is None and levels_e == [],
    }
    checks["empty_tree"]["PASS"] = (
        empty["status"] == "MATCH"
        and empty["root_a_sha3_512"] is None
        and empty["root_b_sha3_512"] is None
        and empty["levels_a"] == []
        and checks["empty_tree"]["root_is_none"]
    )

    # 附加不变量（防歧义 / 正确 promote / 单叶 / 仅 SHA3-512）
    three = [leaf_hash("x%d" % i, ("v%d" % i).encode()) for i in range(3)]
    r3, lv3 = build_tree(three)
    invariants = {
        "domain_separation_effective": leaf_hash("a", b"b") != node_hash("0" * 128, "1" * 128),
        "odd_node_promoted": lv3[1][1] == three[2] and len(lv3) == 3,
        "single_leaf_root_eq_leaf": build_tree([three[0]])[0] == three[0],
        "leaf_delimiter_bound": leaf_hash("a/b", b"c") != leaf_hash("a", b"b/c"),
        "keccak_never_mixed": KECCAK_MIXED is False,
        "sha3_512_only": sha3_512(b"x") == hashlib.sha3_512(b"x").hexdigest(),
    }

    all_pass = all(v.get("PASS", False) for v in checks.values()) and all(invariants.values())
    return {
        "tool": "verify_dual_channel.py",
        "work_order": "W8 / T-P2-03",
        "algo": ALGO,
        "domain_separation": {"LEAF_PREFIX": "0x00", "NODE_PREFIX": "0x01"},
        "odd_node_policy": ODD_NODE_POLICY,
        "empty_tree_root": "None",
        "keccak512_mixed": KECCAK_MIXED,
        "leaf_identity": "relative_path, sorted before tree build",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "cases": checks,
        "invariants": invariants,
        "ALL_PASS": all_pass,
    }


def emit(payload: dict, out_path: str = None) -> None:
    """输出 JSON；指定 --out 时落盘（UTF-8），保证 stdout 为空也可回读文件。"""
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if out_path:
        with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


def main():
    ap = argparse.ArgumentParser(description="双通道 SHA3-512 Merkle 本地对账工具")
    ap.add_argument("--dir-a", help="通道 A 本地目录")
    ap.add_argument("--dir-b", help="通道 B 本地目录")
    ap.add_argument("--selftest", action="store_true", help="运行四类自检")
    ap.add_argument("--out", help="结果落盘路径（UTF-8 JSON）")
    args = ap.parse_args()

    if args.selftest:
        emit(selftest(), args.out)
        return
    if args.dir_a and args.dir_b:
        emit(reconcile_dirs(args.dir_a, args.dir_b), args.out)
        return
    ap.error("请指定 --selftest 或同时指定 --dir-a 与 --dir-b")


if __name__ == "__main__":
    main()
