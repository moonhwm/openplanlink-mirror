#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pre_commit_gate.py -- W6 / T-P2-02 零第三方依赖发布门禁脚本

对传入的一个或多个文件执行：
  1. 六要素署名与 UID / 件号格式（仅 .md 治理件）
  2. 指纹自声明口径识别 + 口径 C 复算（禁 R-4"写入时哈希"；脚本只读不回写）
  3. 凭据模式扫描（命中 FAIL，只输出类型 + 行列位置，绝不输出原值）
  4. 许可分层冲突提示（AGPL-3.0 与 SSPL-1.0 作为单一授权 -> WARN）
  5. AV1 / H265(HEVC) 资产文件名与扩展名合规标签检查
  6. 逐项 PASS/FAIL/WARN/INFO + 总体退出码（存在 FAIL 则退出码 1）

用法：
  python pre_commit_gate.py selftest            # 内置正负样例自检，不写临时文件
  python pre_commit_gate.py <file> [<file> ...] # 实检一个或多个文件
  python pre_commit_gate.py                     # 无参数默认跑 selftest
  python pre_commit_gate.py -h                  # 用法

零第三方依赖：仅标准库 hashlib / os / re / sys / datetime。
凭据纪律：只判模式，不读取完整值、不调用、不入库、不复现字面量；命中仅输出
「类型 + 行:列」，不输出任何匹配文本。
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
from datetime import datetime, timezone

# ---------------------------------------------------------------- 常量定义

SIX_KEYS = ("席位ID", "执笔", "UID", "件号", "时点", "内容指纹")

SIGN_ROW_RE = re.compile(
    r"^\|\s*(席位\s*ID|执笔|UID|件号|时点|内容指纹)\s*\|\s*(.*?)\s*\|\s*$"
)
UID_RE = re.compile(r"^UID-HY4-[0-9]{8}-[0-9]{2}$")
DOCNO_RE = re.compile(r"^DF-[A-Z]+-[0-9]{8}-WORKBUDDY-[0-9]{2}$")

CONVENTION_RE = re.compile(
    r"口径\s*([ABC])(?![A-Za-z0-9])|convention\s*([ABC])(?![A-Za-z0-9])",
    re.IGNORECASE,
)
DECLARED_RE = re.compile(r"sha256:([0-9a-fA-F]{64})")
ZERO_FILL_RE = re.compile(rb"sha256:[0-9a-fA-F]{64}")

# 凭据模式：只保留前缀 + 字符集阈值，不含任何真实凭据值。
SECRET_PATTERNS = (
    ("sk-*", re.compile(r"sk-[A-Za-z0-9]{16,}")),
    ("ark-*", re.compile(r"ark-[A-Za-z0-9]{16,}")),
    ("pTyw*", re.compile(r"pTyw[A-Za-z0-9]{8,}")),
    ("sctp*", re.compile(r"sctp[A-Za-z0-9]{8,}")),
    ("AKLT*", re.compile(r"AKLT[A-Za-z0-9]{16,}")),
    ("PRIVATE-KEY", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
)

# 许可合并断言：必须出现显式合并连接词；"与/和"等普通并列不算。
LICENSE_MERGE_RE = re.compile(
    r"(?:AGPL-3\.0[^。；;\n]{0,48}?(?:/|\+|或|合并为|统一为|作为单一授权|统一授权|"
    r"merged?\s+(?:into|as)|single\s+licen[cs]e)[^。；;\n]{0,48}?SSPL-1\.0"
    r"|SSPL-1\.0[^。；;\n]{0,48}?(?:/|\+|或|合并为|统一为|作为单一授权|统一授权|"
    r"merged?\s+(?:into|as)|single\s+licen[cs]e)[^。；;\n]{0,48}?AGPL-3\.0)",
    re.IGNORECASE,
)
LICENSE_NEGATIONS = (
    "不可", "不得", "禁止", "严禁", "不能", "未", "勿", "non-", "not ", "must not",
    "forbid", "prohibit",
)

VIDEO_EXTS = {
    ".mp4", ".mkv", ".webm", ".mov", ".m4v", ".ts", ".avi", ".flv",
    ".m2ts", ".hevc", ".h265", ".av1",
}
ARCHIVE_DIR_SUFFIX = ".vid"
CODEC_TOKENS = ("av1", "h265", "hevc")
LIC_TAGS = {"lic-rf", "lic-licensed", "lic-pending"}
FB_TAGS = {"fb-h264", "fb-vp9", "fb-none"}

# ---------------------------------------------------------------- 报告容器


class Report:
    def __init__(self):
        self.items = []

    def add(self, status, name, reason):
        self.items.append((status, name, reason))

    def ok(self, name, reason):
        self.add("PASS", name, reason)

    def fail(self, name, reason):
        self.add("FAIL", name, reason)

    def warn(self, name, reason):
        self.add("WARN", name, reason)

    def info(self, name, reason):
        self.add("INFO", name, reason)

    @property
    def failed(self):
        return [item for item in self.items if item[0] == "FAIL"]

    @property
    def warnings(self):
        return [item for item in self.items if item[0] == "WARN"]

    def status_of(self, name):
        for status, item_name, _ in self.items:
            if item_name == name:
                return status
        return None

    def render(self):
        return ["[%s] %s: %s" % item for item in self.items]


# ---------------------------------------------------------------- 工具函数


def clean_cell(value):
    """清洗表格单元格：去反引号、加粗标记与首尾空白。"""
    return value.strip().strip("*").strip().replace("`", "").strip()


def parse_signature(text):
    """解析署名表；同名行以后出现者为准（署名块位于文末）。"""
    fields = {}
    for line in text.splitlines():
        match = SIGN_ROW_RE.match(line.strip())
        if match:
            key = re.sub(r"\s+", "", match.group(1))
            fields[key] = match.group(2)
    return fields


def detect_convention(text, fp_cell=""):
    """优先取内容指纹栏的自声明，其次全文；识别口径 A/B/C。"""
    for source in (fp_cell, text):
        match = CONVENTION_RE.search(source)
        if match:
            return (match.group(1) or match.group(2)).upper()
    return None


def convention_c_hash(raw_bytes):
    """口径 C：CRLF->LF 归一，sha256:<64hex> 零填充，对 UTF-8 字节求 SHA-256。"""
    normalized = raw_bytes.replace(b"\r\n", b"\n")
    zeroed = ZERO_FILL_RE.sub(b"sha256:" + b"0" * 64, normalized)
    return hashlib.sha256(zeroed).hexdigest()


# ---------------------------------------------------------------- 检查 1/2


def check_signature(text, report, is_md):
    if not is_md:
        report.info("六要素署名", "非 .md 治理件，跳过署名检查")
        return
    fields = parse_signature(text)
    missing = [key for key in SIX_KEYS if not fields.get(key)]
    if missing:
        report.fail("六要素署名", "缺要素: " + "/".join(missing))
        return
    report.ok("六要素署名", "六要素齐备（席位ID/执笔/UID/件号/时点/内容指纹）")

    uid = clean_cell(fields["UID"])
    docno = clean_cell(fields["件号"])
    if UID_RE.fullmatch(uid):
        report.ok("UID格式", uid)
    else:
        report.fail("UID格式", "不符合 UID-HY4-<YYYYMMDD>-<两位序号>（长度=%d）" % len(uid))
    if DOCNO_RE.fullmatch(docno):
        report.ok("件号格式", docno)
    else:
        report.fail("件号格式", "不符合 DF-<域>-<YYYYMMDD>-WORKBUDDY-<NN>（长度=%d）" % len(docno))


def check_fingerprint(raw_bytes, text, fields, report, is_md):
    if not is_md:
        report.info("指纹口径识别", "非 .md 治理件，跳过口径识别与复算")
        report.ok("R-4禁自哈希", "非治理件；门禁只读复算，不回写指纹")
        return
    fp_cell = clean_cell(fields.get("内容指纹", ""))
    declared = DECLARED_RE.search(fp_cell)
    conv = detect_convention(text, fp_cell)

    if conv:
        report.ok("指纹口径识别", "自声明口径 %s" % conv)
    else:
        report.info("指纹口径识别", "未自声明 A/B/C（按旁证台账登记）")

    if conv == "C":
        actual = convention_c_hash(raw_bytes)
        if not declared:
            report.fail("口径C复算", "口径 C 须在内容指纹栏登记 sha256:<64hex>")
        elif declared.group(1).lower() != actual:
            report.fail(
                "口径C复算",
                "声明前12=%s… 复算=%s（LF 行尾 + sha256 段零填充）"
                % (declared.group(1).lower()[:12], actual),
            )
        else:
            report.ok("口径C复算", "sha256:%s 一致" % actual)
        report.ok("R-4禁自哈希", "口径 C 声明值由复算校验；门禁只读，不回写指纹")
    elif conv == "B":
        if declared:
            report.fail("R-4禁自哈希", "口径 B 件内出现自身 sha256:<64hex>，疑似写入时哈希（R-4 禁止）")
        else:
            report.ok("R-4禁自哈希", "口径 B 未登记自身指纹，实测值由旁证台账登记")
    elif conv == "A":
        report.ok("R-4禁自哈希", "口径 A 剔除指纹行后复算；门禁只读，不回写指纹")
        report.info("口径A复算", "本门禁强制项为口径 C 复算；口径 A 按旁证台账核验")
    else:
        report.ok("R-4禁自哈希", "无自声明指纹；门禁只读复算，不回写、不做写入时哈希")


# ---------------------------------------------------------------- 检查 3


def check_secrets(text, report):
    hits = []
    for label, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            line_start = text.rfind("\n", 0, match.start()) + 1
            col = match.start() - line_start + 1
            hits.append((label, line, col))
    if hits:
        detail = "; ".join("类型=%s@L%d:C%d" % hit for hit in hits)
        report.fail("凭据扫描", "命中 %d 处（值已遮蔽，不输出原值）: %s" % (len(hits), detail))
    else:
        report.ok("凭据扫描", "未命中 sk-/ark-/pTyw/sctp/AKLT/私钥 模式")


# ---------------------------------------------------------------- 检查 4


def check_license(text, report):
    if "AGPL-3.0" not in text and "SSPL-1.0" not in text:
        report.info("许可分层冲突", "未同时出现两种许可，跳过")
        return
    if "AGPL-3.0" not in text or "SSPL-1.0" not in text:
        report.info("许可分层冲突", "仅出现单一许可，跳过")
        return
    flagged = []
    for match in LICENSE_MERGE_RE.finditer(text):
        window = text[max(0, match.start() - 40): match.end() + 40]
        if any(word in window for word in LICENSE_NEGATIONS):
            continue
        flagged.append(match.group(0))
    if flagged:
        report.warn(
            "许可分层冲突",
            "疑似把 AGPL-3.0 与 SSPL-1.0 作为单一授权（%d 处）；"
            "两者许可族不同，须分层分列，不可合并" % len(flagged),
        )
    else:
        report.ok("许可分层冲突", "两许可分列或已声明不可合并，未构成单一授权")


# ---------------------------------------------------------------- 检查 5


def media_label_check(name):
    """返回 (status, reason)。仅对 AV1/H265 媒体资产强制标签。"""
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    stem, ext = os.path.splitext(base.lower())
    is_archive_dir = base.lower().endswith(ARCHIVE_DIR_SUFFIX)
    if ext not in VIDEO_EXTS and not is_archive_dir:
        return "PASS", "非 AV1/H265 媒体资产（扩展名 %s），标签检查不适用" % (ext or "目录")
    tokens = set(re.split(r"[._]+", stem))
    codecs = sorted(token for token in CODEC_TOKENS if token in tokens or token in stem)
    if not codecs:
        return "PASS", "媒体资产但非 AV1/H265，无需 AV1/H265 合规标签"
    problems = []
    if not (tokens & LIC_TAGS):
        problems.append("缺 lic-{rf|licensed|pending} 授权声明标签")
    if not (tokens & FB_TAGS):
        problems.append("缺 fb-{h264|vp9|none} 转码回退标签")
    if problems:
        return "FAIL", "AV1/H265 资产 %s 标签不全: %s" % (base, "; ".join(problems))
    suffix = "（按文件夹折合归档）" if is_archive_dir else ""
    return "PASS", "codec=%s 授权声明与转码回退标签齐备%s" % (",".join(codecs), suffix)


# ---------------------------------------------------------------- 汇总


def validate(name, raw_bytes, text):
    report = Report()
    is_md = name.lower().endswith(".md")
    fields = parse_signature(text)
    check_signature(text, report, is_md)
    check_fingerprint(raw_bytes, text, fields, report, is_md)
    check_secrets(text, report)
    check_license(text, report)
    status, reason = media_label_check(name)
    report.add(status, "AV1/H265标签", reason)
    return report


def validate_file(path):
    with open(path, "rb") as handle:
        raw = handle.read()
    return validate(os.path.basename(path), raw, raw.decode("utf-8", "replace"))


# ---------------------------------------------------------------- 内置样例


def _signature_block(convention_line):
    return (
        "## 署名（六要素）\n\n"
        "| 要素 | 内容 |\n"
        "| --- | --- |\n"
        "| 席位 ID | `workbuddy-hy4 / 沈铎（实例 B）` |\n"
        "| 执笔 | 沈铎（WorkBuddy Hy4 执行席） |\n"
        "| UID | `UID-HY4-20261222-07` |\n"
        "| 件号 | `DF-SEC-20261222-WORKBUDDY-02` |\n"
        "| 时点 | 2026-12-22 14:34 北京时间（基准 `date -u` = 2026-12-22 06:34:03 UTC） |\n"
        "| 内容指纹 | %s |\n"
    ) % convention_line


def _positive_text():
    return (
        "# 门禁样例（EXAMPLE_ONLY）\n\n"
        "本样例仅用于自检，不含任何真实凭据。\n\n"
        "AGPL-3.0 与 SSPL-1.0 不可合并为单一授权，须分层分列。\n\n"
        + _signature_block("按口径 B 不登记自身指纹，实测值由旁证台账登记；禁 R-4")
    )


def _synth(prefix, n=20):
    """构造合成填充串（非真实凭据），仅用于触发模式匹配自检。"""
    return prefix + "A" * n


def _print_case(title, report, expect_overall, target=None, expect_item=None):
    print("--- %s (EXPECT %s) ---" % (title, expect_overall))
    for line in report.render():
        print(line)
    overall = "FAIL" if report.failed else "PASS"
    hit = target is None or report.status_of(target) == expect_item
    good = (overall == expect_overall) and hit
    if target:
        print(
            "CASE RESULT: %s (expected %s) | 目标校验项=%s -> %s (expected %s)"
            % (overall, expect_overall, target, report.status_of(target), expect_item)
        )
    else:
        print("CASE RESULT: %s (expected %s)" % (overall, expect_overall))
    return good


def run_selftest():
    print("== pre_commit_gate.py selftest | W6/T-P2-02 ==")
    print(
        "UTC=%s | deps=stdlib-only | samples=in-memory(no temp files)"
        % datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    print("R-4=只读复算不回写 | secret-output=masked(type+position only)")
    outcomes = []

    positive = _positive_text()
    rep = validate("governance_note.md", positive.encode("utf-8"), positive)
    outcomes.append(_print_case("正例：合规治理件（口径 B）", rep, "PASS"))

    negative_secret = positive + "\nEXAMPLE_ONLY 合成凭据行: " + _synth("sk-") + "\n"
    negative_secret += "EXAMPLE_ONLY 合成凭据行: " + _synth("AKLT") + "\n"
    rep = validate("governance_note.md", negative_secret.encode("utf-8"), negative_secret)
    outcomes.append(
        _print_case("负例1：凭据命中（合成 sk-/AKLT 模式）", rep, "FAIL", "凭据扫描", "FAIL")
    )

    no_signature = "# 普通文件（EXAMPLE_ONLY）\n\n无署名块。\n"
    rep = validate("governance_note.md", no_signature.encode("utf-8"), no_signature)
    outcomes.append(
        _print_case("负例2：缺六要素署名", rep, "FAIL", "六要素署名", "FAIL")
    )

    wrong_fp = _signature_block(
        "口径 C（零填充分，LF 行尾）：`sha256:" + "0" * 64 + "`"
    )
    wrong_fp_text = "# 口径 C 自检样例（EXAMPLE_ONLY）\n\n" + wrong_fp
    rep = validate("governance_note.md", wrong_fp_text.encode("utf-8"), wrong_fp_text)
    outcomes.append(
        _print_case("负例3：口径 C 复算不符", rep, "FAIL", "口径C复算", "FAIL")
    )

    merged_license = positive + "\n许可声明（单一授权）：" + "AGPL-3.0" + "/" + "SSPL-1.0" + "\n"
    rep = validate("governance_note.md", merged_license.encode("utf-8"), merged_license)
    outcomes.append(
        _print_case("负例4：许可合并告警（WARN 不失败）", rep, "PASS", "许可分层冲突", "WARN")
    )

    rep = validate("raw.h265.mp4", b"EXAMPLE_ONLY media placeholder", "EXAMPLE_ONLY")
    outcomes.append(
        _print_case("负例5：AV1/H265 资产缺标签", rep, "FAIL", "AV1/H265标签", "FAIL")
    )

    passed = sum(1 for good in outcomes if good)
    total = len(outcomes)
    overall = "PASS" if passed == total else "FAIL"
    print("=" * 56)
    print(
        "SELFTEST_RESULT=%s CASES=%d PASSED=%d FAILED=%d"
        % (overall, total, passed, total - passed)
    )
    return overall == "PASS"


USAGE = """用法:
  python pre_commit_gate.py selftest             # 内置正负样例自检
  python pre_commit_gate.py <file> [<file> ...]  # 实检一个或多个文件
  python pre_commit_gate.py                      # 无参数默认跑 selftest
  python pre_commit_gate.py -h                   # 本帮助"""


def main(argv):
    args = argv[1:]
    if args and args[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    if not args or args[0] == "selftest":
        return 0 if run_selftest() else 1

    overall_fail = False
    for path in args:
        try:
            report = validate_file(path)
        except Exception as exc:
            print("== %s ==" % path)
            print("[FAIL] 读取/解析失败: %s" % exc)
            print("RESULT=FAIL")
            overall_fail = True
            continue
        print("== %s ==" % path)
        for line in report.render():
            print(line)
        result = "FAIL" if report.failed else "PASS"
        print(
            "RESULT=%s ITEMS=%d FAILS=%d WARNS=%d"
            % (result, len(report.items), len(report.failed), len(report.warnings))
        )
        if report.failed:
            overall_fail = True
    print("=" * 56)
    print("OVERALL=%s" % ("FAIL" if overall_fail else "PASS"))
    return 1 if overall_fail else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
