#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_failclosed.py —— verify_attest_failclosed.py 的黑盒子进程退出码测试。

- 全部测试夹具建于系统临时目录（tempfile.TemporaryDirectory），测试结束自动清理。
- 仅用测试进程内临时生成的随机 64 字节 HMAC 密钥签名**自建合成夹具**；
  不读取本机任何真实私钥/密钥文件，不对仓库真实清单重签，不伪造任何他席签名。
- 对共享仓库 C:/Users/欧阳宏俊/openplanlink-mirror 只执行只读 git ls-tree / cat-file；
  真实快照目录以只读方式交给被测校验器核验，绝不修改。
- 独立参照实现（本文件内 oracle，不 import 被测模块）用于生成合法夹具期望值。
- 末尾输出 `TOTAL pass=<N> fail=<M>` 与 `OVERALL=PASS` / `OVERALL=FAIL`；全过自身 exit 0。
"""

import hashlib
import hmac
import json
import os
import pathlib
import secrets
import struct
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = pathlib.Path(__file__).resolve().parent
WS = HERE.parent.parent
VERIFIER = HERE / "verify_attest_failclosed.py"
SANDBOX = WS / "out" / "p3_attest_sandbox"
REAL_SNAPSHOT = SANDBOX / "snapshot"
MIRROR = r"C:\Users\欧阳宏俊\openplanlink-mirror"
REAL_REV = "8503e60a6b78ea2b5fbc57754f37c89baabc55f6"
REAL_MANIFEST = "attest-hmac-sha3-512.json"
TEST_ENV = "OPL_FC_TEST_KEY_HEX"

LEAF_ENCODING = "0x00 || uint32be(path_utf8_len) || path_utf8 || uint64be(size) || sha3_512(content)"
NODE_ENCODING = "0x01 || left_digest || right_digest; duplicate odd right node"
MAC_ENCODING = (
    "UTF8(OpenPlanLink-A2A-Merkle-v1\\0) || root_digest || uint64be(file_count) || "
    "uint16be(key_id_utf8_len) || key_id_utf8 || uint16be(generated_at_utf8_len) || generated_at_utf8"
)


def sha3(b: bytes) -> bytes:
    return hashlib.sha3_512(b).digest()


def oracle_leaf(path: str, size: int, cd_hex: str) -> str:
    pb = path.encode("utf-8")
    return sha3(b"\x00" + struct.pack(">I", len(pb)) + pb + struct.pack(">Q", size) + bytes.fromhex(cd_hex)).hex()


def oracle_root(leaves_hex) -> str:
    lv = [bytes.fromhex(x) for x in leaves_hex]
    assert lv, "oracle forbids empty tree"
    while len(lv) > 1:
        nxt = []
        for i in range(0, len(lv), 2):
            r = lv[i + 1] if i + 1 < len(lv) else lv[i]
            nxt.append(sha3(b"\x01" + lv[i] + r))
        lv = nxt
    return lv[0].hex()


def oracle_hmac(key: bytes, root_hex: str, count: int, key_id: str, gen: str) -> str:
    msg = (b"OpenPlanLink-A2A-Merkle-v1\x00" + bytes.fromhex(root_hex)
           + struct.pack(">Q", count)
           + struct.pack(">H", len(key_id.encode("utf-8"))) + key_id.encode("utf-8")
           + struct.pack(">H", len(gen.encode("utf-8"))) + gen.encode("utf-8"))
    return hmac.new(key, msg, hashlib.sha3_512).hexdigest()


def write_manifest(root: pathlib.Path, m: dict):
    (root / REAL_MANIFEST).write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_fixture(base: pathlib.Path, key: bytes):
    base.mkdir(parents=True, exist_ok=True)
    payload = {
        "README.md": b"# Synthetic Fixture\nsecond line\n",
        "assets/blob.bin": bytes(range(256)) + b"\x00\r\n\x00tail",
        "数据/清单.txt": "中文路径测试：甲\n乙丙丁\n".encode("utf-8"),
    }
    entries = []
    for rel, data in payload.items():
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_bytes(data)
        cd = sha3(data).hex()
        entries.append({"path": rel, "size": len(data), "content_sha3_512": cd,
                        "leaf_sha3_512": oracle_leaf(rel, len(data), cd)})
    entries.sort(key=lambda e: e["path"].encode("utf-8"))
    root_hex = oracle_root([e["leaf_sha3_512"] for e in entries])
    gen = "2026-12-31T00:00:00.000Z"
    kid = "fixture-test-key"
    m = {
        "schema": "opl-hmac-sha3-512-tree/1",
        "generated_at": gen,
        "tree_algorithm": "sha3-512",
        "mac_algorithm": "hmac-sha3-512",
        "leaf_encoding": LEAF_ENCODING,
        "node_encoding": NODE_ENCODING,
        "mac_encoding": MAC_ENCODING,
        "key_id": kid,
        "file_count": len(entries),
        "merkle_root_sha3_512": root_hex,
        "hmac_sha3_512": oracle_hmac(key, root_hex, len(entries), kid, gen),
        "files": entries,
    }
    write_manifest(base, m)
    return m, payload


def run_verifier(root: pathlib.Path, manifest=REAL_MANIFEST, extra=None, key_hex=None):
    """key_hex=None 表示完全不传 --key-env/--key-file（测试无密钥拒绝）；
    否则把 key_hex 写入子进程环境变量 TEST_ENV，并以 --key-env TEST_ENV 传给被测器（值不进命令行）。"""
    env = dict(os.environ)
    env.pop(TEST_ENV, None)
    cmd = [sys.executable, "-B", str(VERIFIER), "--root", str(root), "--manifest", manifest]
    if key_hex is not None:
        env[TEST_ENV] = key_hex
        cmd += ["--key-env", TEST_ENV]
    if extra:
        cmd += extra
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300, env=env)
    return p.returncode, p.stdout, p.stderr


def expect_rc(rc, expected, out, err, ctx=""):
    if isinstance(expected, tuple):
        ok = rc in expected
    else:
        ok = rc == expected
    if not ok:
        tail = (out + "\n" + err).strip().splitlines()[-8:]
        raise AssertionError(f"{ctx} expected exit {expected}, got {rc}; tail={tail}")
    if rc != 0:
        assert "VERDICT=ACCEPT" not in out, f"{ctx} non-zero run emitted ACCEPT verdict"


def extract_exact_git_blobs(dest: pathlib.Path, rev: str):
    """只读提取指定 rev 的全部 blob 原始字节（不经工作树/autocrlf），跳过 gitlink。返回统计。"""
    ls = subprocess.run(["git", "-C", MIRROR, "-c", "core.quotepath=false",
                         "ls-tree", "-r", "-z", rev],
                        capture_output=True, check=True, timeout=120).stdout
    records = []
    gitlinks = 0
    for rec in ls.split(b"\0"):
        if not rec:
            continue
        meta, pb = rec.split(b"\t", 1)
        mode, typ, oid = meta.decode("ascii").split()
        rel = pb.decode("utf-8")
        if typ != "blob":
            gitlinks += 1
            continue
        records.append((rel, oid))
    records.sort(key=lambda x: x[0].encode("utf-8"))
    proc = subprocess.Popen(["git", "-C", MIRROR, "cat-file", "--batch"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    req = "".join(oid + "\n" for _, oid in records).encode("ascii")
    out, _ = proc.communicate(input=req, timeout=300)
    assert proc.returncode == 0, f"git cat-file exit {proc.returncode}"

    off = 0
    written = 0
    manifest_bytes = None
    for rel, expected_oid in records:
        nl = out.index(b"\n", off)
        hdr = out[off:nl].split()
        assert hdr[1] == b"blob", f"non-blob object for {rel}"
        sz = int(hdr[2])
        s0 = nl + 1
        data = out[s0:s0 + sz]
        assert len(data) == sz and out[s0 + sz:s0 + sz + 1] == b"\n"
        off = s0 + sz + 1
        if rel == REAL_MANIFEST:
            manifest_bytes = data
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            (dest / rel).write_bytes(data)
        else:
            fp = dest / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(data)
            written += 1
    assert off == len(out), "trailing data in cat-file output"
    assert manifest_bytes is not None
    return written, gitlinks, json.loads(manifest_bytes.decode("utf-8"))


# ------------------------- 测试用例 -------------------------

def t01_valid_signed():
    with tempfile.TemporaryDirectory(prefix="fc_t01_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        build_fixture(root, key)
        rc, out, err = run_verifier(root, key_hex=key.hex())
        expect_rc(rc, 0, out, err, "T01 valid")
        assert "VERDICT=ACCEPT" in out
        assert not (HERE / "__pycache__").exists()
        return "exit=0 VERDICT=ACCEPT (3 files incl. UTF-8 non-ASCII path & odd leaf duplication)"


def t02_single_byte_tamper():
    with tempfile.TemporaryDirectory(prefix="fc_t02_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        build_fixture(root, key)
        fp = root / "assets" / "blob.bin"
        data = bytearray(fp.read_bytes())
        data[10] ^= 0x01
        fp.write_bytes(bytes(data))
        rc, out, err = run_verifier(root, key_hex=key.hex())
        expect_rc(rc, 9, out, err, "T02 tamper")
        return f"exit={rc} (1-bit/1-byte flip detected as E_HASH_MISMATCH)"


def t03_missing_declared_file():
    with tempfile.TemporaryDirectory(prefix="fc_t03_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        build_fixture(root, key)
        (root / "README.md").unlink()
        rc, out, err = run_verifier(root, key_hex=key.hex())
        expect_rc(rc, 8, out, err, "T03 missing")
        assert "NOT_FOUND" in out
        return f"exit={rc} (declared file deleted -> E_FILE_SET NOT_FOUND)"


def t04_extra_managed_file_and_scope():
    with tempfile.TemporaryDirectory(prefix="fc_t04_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        build_fixture(root, key)
        extra = root / "deliverables" / "new_untracked.py"
        extra.parent.mkdir(parents=True)
        extra.write_text("x = 1\n", encoding="utf-8")
        rc, out, err = run_verifier(root, key_hex=key.hex())
        expect_rc(rc, 8, out, err, "T04 extra default scope")
        # 同一文件若被调用方显式声明为非托管排除项，则按声明 scope 放行（且披露排除规则）
        rc2, out2, err2 = run_verifier(root, extra=["--exclude-glob", "deliverables/*"], key_hex=key.hex())
        expect_rc(rc2, 0, out2, err2, "T04 explicit scope exclusion")
        return f"default extra exit={rc} (E_FILE_SET); explicit --exclude-glob scope exit={rc2}"


def t05_prev_root_missing():
    with tempfile.TemporaryDirectory(prefix="fc_t05_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        m, _ = build_fixture(root, key)
        results = []
        # (a) root 字段缺失
        m1 = dict(m); m1.pop("merkle_root_sha3_512")
        write_manifest(root, m1)
        rc, out, err = run_verifier(root, key_hex=key.hex())
        expect_rc(rc, 5, out, err, "T05a missing root"); results.append(rc)
        # (b) require-prev 但 prev 字段缺失
        write_manifest(root, m)
        rc, out, err = run_verifier(root, extra=["--require-prev"], key_hex=key.hex())
        expect_rc(rc, 5, out, err, "T05b missing prev"); results.append(rc)
        # (c) prev 自环（prev == root）
        m2 = dict(m); m2["prev"] = m["merkle_root_sha3_512"]
        write_manifest(root, m2)
        rc, out, err = run_verifier(root, extra=["--require-prev"], key_hex=key.hex())
        expect_rc(rc, 5, out, err, "T05c prev self-loop"); results.append(rc)
        return f"missing root exit={results[0]}, missing prev exit={results[1]}, prev self-loop exit={results[2]}"


def t06_unknown_algorithm_and_domain():
    with tempfile.TemporaryDirectory(prefix="fc_t06_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        m, _ = build_fixture(root, key)
        codes = []
        for field, val in (("tree_algorithm", "sha256"), ("tree_algorithm", "sha3-256"),
                           ("mac_algorithm", "hmac-sha256"), ("schema", "opl-attest/1")):
            mm = dict(m); mm[field] = val
            write_manifest(root, mm)
            rc, out, err = run_verifier(root, key_hex=key.hex())
            expect_rc(rc, 4, out, err, f"T06 {field}={val}")
            codes.append(f"{field}={val}->exit {rc}")
        return ", ".join(codes)


def t07_corrupted_json_and_dup_keys():
    with tempfile.TemporaryDirectory(prefix="fc_t07_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        build_fixture(root, key)
        mp = root / REAL_MANIFEST
        good = mp.read_bytes()
        mp.write_bytes(b'{"schema": "opl-hmac-sha3-512-tree/1", broken')
        rc, out, err = run_verifier(root, key_hex=key.hex())
        expect_rc(rc, 3, out, err, "T07 syntax")
        # 重复键攻击（JSON 解析后少一个 file_count，但原始文本含两个同名键）
        txt = good.decode("utf-8")
        dup = txt.replace('"file_count": 3', '"file_count": 3, "file_count": 3', 1)
        assert dup != txt
        mp.write_text(dup, encoding="utf-8")
        rc2, out2, err2 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc2, 3, out2, err2, "T07 duplicate key")
        # BOM 注入
        mp.write_bytes(b"\xef\xbb\xbf" + good)
        rc3, out3, err3 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc3, 3, out3, err3, "T07 BOM")
        return f"syntax exit={rc}, duplicate JSON key exit={rc2}, BOM exit={rc3}"


def t08_empty_and_all_skip():
    with tempfile.TemporaryDirectory(prefix="fc_t08_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        m, _ = build_fixture(root, key)
        codes = []
        # (a) 空声明 files=[] / file_count=0 / 空 root
        me = dict(m, files=[], file_count=0, merkle_root_sha3_512="")
        write_manifest(root, me)
        rc, out, err = run_verifier(root, key_hex=key.hex())
        expect_rc(rc, 5, out, err, "T08 empty"); codes.append(f"empty_tree exit={rc}")
        # (b) 树完全合法但 MAC 为 null（未签名件）——即便给了正确密钥也拒绝
        ms = dict(m, mac_algorithm=None, hmac_sha3_512=None, key_id=None)
        # key_id=None 会先撞 key_id 规则（exit 4）；按真实 cd_attest 输出 key_id 为 null，先验证 exit 4 亦属 fail-closed，
        # 再单独构造 key_id 保留合法、仅 MAC 为 null 的纯「未签名件」验证 exit 11。
        write_manifest(root, ms)
        rc0, out0, err0 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc0, 4, out0, err0, "T08 unsigned with null key_id")
        ms2 = dict(m, mac_algorithm=None, hmac_sha3_512=None)
        write_manifest(root, ms2)
        rc2, out2, err2 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc2, 11, out2, err2, "T08 null MAC"); codes.append(f"null_MAC exit={rc2} (also null_key_id exit={rc0})")
        # (c) 清单带 MAC 但校验端未提供密钥 —— 拒绝（exit 11），绝不 SKIP-as-PASS
        write_manifest(root, m)
        rc3, out3, err3 = run_verifier(root, key_hex=None)
        expect_rc(rc3, 11, out3, err3, "T08 missing key"); codes.append(f"MAC_but_no_key exit={rc3}")
        return ", ".join(codes)


def t09_hex_case_and_leading_zero():
    with tempfile.TemporaryDirectory(prefix="fc_t09_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        m, _ = build_fixture(root, key)
        # (a) 大写 hex
        mu = dict(m, merkle_root_sha3_512=m["merkle_root_sha3_512"].upper())
        write_manifest(root, mu)
        rc1, out1, err1 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc1, 6, out1, err1, "T09 uppercase")
        # (b) 构造真实「前导 00 被吞成 126 位 hex」的条目：穷举一个 sha3_512 以 00 开头的内容（约 256 次）
        nonce = 0
        while True:
            blob = f"leading-zero-search-{nonce}".encode("ascii")
            digest = sha3(blob)
            if digest[0] == 0:
                break
            nonce += 1
        stripped = digest.hex()[2:]
        assert len(stripped) == 126
        ml = json.loads(json.dumps(m))
        ml["files"][0]["content_sha3_512"] = stripped
        write_manifest(root, ml)
        rc2, out2, err2 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc2, 6, out2, err2, "T09 stripped leading 00")
        # (c) root 本身 126 位
        mr = dict(m, merkle_root_sha3_512=m["merkle_root_sha3_512"][2:].rjust(126, "a")[:126])
        write_manifest(root, mr)
        rc3, out3, err3 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc3, 6, out3, err3, "T09 126-char root")
        return f"uppercase exit={rc1}, 126-char stripped leading-00 content digest exit={rc2} (nonce={nonce}), 126-char root exit={rc3}"


def t10_real_repo_readonly():
    assert REAL_SNAPSHOT.is_dir(), f"sandbox snapshot missing: {REAL_SNAPSHOT}"
    key_hex = secrets.token_bytes(64).hex()
    # (a) 仓库真实 attest.json（opl-attest/1）——域隔离拒绝 exit 4
    rca, outa, erra = run_verifier(REAL_SNAPSHOT, manifest="attest.json", key_hex=key_hex)
    expect_rc(rca, 4, outa, erra, "T10a real attest.json")
    # (b) git archive 导出快照（core.autocrlf=true 使文本文件 CRLF 化）——原始字节比对拒绝 exit 9，不做 CRLF 兜底救回
    rcb, outb, errb = run_verifier(REAL_SNAPSHOT, manifest=REAL_MANIFEST, key_hex=None)
    expect_rc(rcb, 9, outb, errb, "T10b CRLF archive snapshot")
    # (c) 直接由 git blob 流式构建精确字节快照（临时目录，自动清理）：
    #     不带密钥 -> 所有树/文件/根检查 OK 后于 HMAC 阶段 exit 11；
    #     错误密钥 -> 所有树/文件/根检查 OK 后于 HMAC 值比对 exit 10。
    with tempfile.TemporaryDirectory(prefix="fc_t10_exact_") as td:
        exact_root = pathlib.Path(td) / "tree"
        exact_root.mkdir(parents=True)
        n_files, n_gitlinks, manifest = extract_exact_git_blobs(exact_root, REAL_REV)
        rc1, out1, err1 = run_verifier(exact_root, manifest=REAL_MANIFEST, key_hex=None)
        expect_rc(rc1, 11, out1, err1, "T10c exact blobs no key")
        stage_ok = f"STAGE scope_files_leaves_root = OK ({n_files} files" in out1
        assert stage_ok, f"exact blob tree check did not pass before HMAC: {out1[-500:]}"
        wrong_key = secrets.token_bytes(64).hex()
        rc2, out2, err2 = run_verifier(exact_root, manifest=REAL_MANIFEST, key_hex=wrong_key)
        expect_rc(rc2, 10, out2, err2, "T10c exact blobs wrong key")
        assert f"STAGE scope_files_leaves_root = OK ({n_files} files" in out2
    return (f"attest.json schema guard exit={rca}; CRLF-archive snapshot exit={rcb} (no CRLF rescue); "
            f"exact git-blob snapshot ({n_files} files, {n_gitlinks} gitlinks skipped, declared root "
            f"{manifest['merkle_root_sha3_512'][:16]}...): no-key exit={rc1} [tree/root stage OK, HMAC unverified], "
            f"wrong-key exit={rc2} [tree/root stage OK, HMAC mismatch]")


def t11_path_safety_and_order():
    with tempfile.TemporaryDirectory(prefix="fc_t11_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        m, _ = build_fixture(root, key)
        codes = []
        # (a) ../ 越界路径
        mt = json.loads(json.dumps(m))
        mt["files"][0]["path"] = "../outside.txt"
        write_manifest(root, mt)
        rc, out, err = run_verifier(root, key_hex=key.hex())
        expect_rc(rc, 7, out, err, "T11 traversal"); codes.append(f"traversal exit={rc}")
        # (b) 反斜杠路径
        mb = json.loads(json.dumps(m))
        mb["files"][0]["path"] = "a\\b.txt"
        write_manifest(root, mb)
        rc2, out2, err2 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc2, 7, out2, err2, "T11 backslash"); codes.append(f"backslash exit={rc2}")
        # (c) 条目未按 UTF-8 字节排序（交换前两条）
        ms = json.loads(json.dumps(m))
        ms["files"][0], ms["files"][1] = ms["files"][1], ms["files"][0]
        write_manifest(root, ms)
        rc3, out3, err3 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc3, 7, out3, err3, "T11 unsorted"); codes.append(f"unsorted exit={rc3}")
        # (d) 重复路径（同步调整 file_count 排除计数干扰）
        md = json.loads(json.dumps(m))
        dup_entry = dict(md["files"][0])
        md["files"] = [dup_entry, dict(dup_entry)]
        md["file_count"] = 2
        write_manifest(root, md)
        rc4, out4, err4 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc4, 7, out4, err4, "T11 duplicate path"); codes.append(f"duplicate_path exit={rc4}")
        return ", ".join(codes)


def t12_mac_tamper_wrong_key_and_bad_keyenv():
    with tempfile.TemporaryDirectory(prefix="fc_t12_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        m, _ = build_fixture(root, key)
        # (a) MAC 改一位小写 hex（长度仍 128）
        old = m["hmac_sha3_512"]
        flipped = ("0" if old[0] != "0" else "1") + old[1:]
        mm = dict(m, hmac_sha3_512=flipped)
        write_manifest(root, mm)
        rc1, out1, err1 = run_verifier(root, key_hex=key.hex())
        expect_rc(rc1, 10, out1, err1, "T12 MAC nibble")
        write_manifest(root, m)
        # (b) 错误 64 字节密钥
        rc2, out2, err2 = run_verifier(root, key_hex=secrets.token_bytes(64).hex())
        expect_rc(rc2, 10, out2, err2, "T12 wrong key")
        # (c) 畸形密钥环境变量（非 128 hex）——exit 11，绝不降级未签名
        rc3, out3, err3 = run_verifier(root, key_hex="short-bad-hex")
        expect_rc(rc3, 11, out3, err3, "T12 malformed key env")
        return f"MAC tamper exit={rc1}, wrong key exit={rc2}, malformed key env exit={rc3} (no silent downgrade)"


def t13_non_pass_substring_in_failure_output():
    """校验非零退出输出绝不出现 PASS / VERIFIED（防下游子串匹配误判）。"""
    with tempfile.TemporaryDirectory(prefix="fc_t13_") as td:
        root = pathlib.Path(td) / "snap"
        key = secrets.token_bytes(64)
        build_fixture(root, key)
        (root / "README.md").unlink()
        rc, out, err = run_verifier(root, key_hex=key.hex())
        expect_rc(rc, 8, out, err, "T13")
        assert "PASS" not in out and "VERIFIED" not in out, f"forbidden token in failure output: {out}"
        return f"exit={rc}, failure output free of PASS/VERIFIED tokens"


TESTS = [
    ("T01 合法签名样本通过", t01_valid_signed),
    ("T02 单字节篡改拒绝", t02_single_byte_tamper),
    ("T03 缺失声明文件拒绝", t03_missing_declared_file),
    ("T04 多余受管文件拒绝与显式 scope 排除", t04_extra_managed_file_and_scope),
    ("T05 root/prev 字段缺失或自环拒绝", t05_prev_root_missing),
    ("T06 未知算法/schema 跨域拒绝", t06_unknown_algorithm_and_domain),
    ("T07 损坏 JSON/重复键/BOM 拒绝", t07_corrupted_json_and_dup_keys),
    ("T08 空声明与全 skip/无密钥拒绝", t08_empty_and_all_skip),
    ("T09 大小写与缺前导零编码畸形拒绝", t09_hex_case_and_leading_zero),
    ("T10 原仓库真实导出样本只读核验", t10_real_repo_readonly),
    ("T11 路径越界/反斜杠/乱序/重复拒绝", t11_path_safety_and_order),
    ("T12 MAC 篡改/错密钥/畸形密钥环境变量拒绝", t12_mac_tamper_wrong_key_and_bad_keyenv),
    ("T13 失败输出防子串误判自检", t13_non_pass_substring_in_failure_output),
]


def main():
    now_utc = datetime.now(timezone.utc)
    now_bj = now_utc.astimezone(timezone(timedelta(hours=8)))
    vbytes = VERIFIER.read_bytes()
    v_lf = vbytes.replace(b"\r\n", b"\n")
    print(f"test_failclosed.py run at (UTC+8): {now_bj.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3]}+08:00")
    print(f"Python: {sys.version.split()[0]} | verifier LF sha256: {hashlib.sha256(v_lf).hexdigest()}")
    print("Fixture HMAC keys: per-fixture secrets.token_bytes(64) generated in-memory only (never written to repo or logged).")
    npass = nfail = 0
    for name, fn in TESTS:
        try:
            detail = fn()
            npass += 1
            print(f"[PASS-CASE] {name} -> {detail}")
        except Exception as exc:  # noqa: BLE001
            nfail += 1
            print(f"[FAIL-CASE] {name} -> {type(exc).__name__}: {exc}")
    print(f"TOTAL pass={npass} fail={nfail}")
    print("OVERALL=" + ("PASS" if nfail == 0 else "FAIL"))
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
