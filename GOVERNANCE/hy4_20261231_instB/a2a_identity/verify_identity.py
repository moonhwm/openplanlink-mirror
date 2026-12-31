#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_identity.py -- W5 / T-P1-07 零第三方依赖校验器

校验对象：A2A v1.0.1 Agent Card + 连续可追溯节点身份标识 + 生命周期日志。

校验项：
  1. A2A v1.0.1 必填字段（含 skills 子字段）
  2. 明文凭据模式扫描（不读取真实值，只判模式）
  3. A2AID 身份标识格式 / 纪元 / 四态状态
  4. 命名纪律声明（命名权归席 / 代名禁止 / 统一≠同一 / EXAMPLE_ONLY）
  5. 生命周期日志字段完整性 / 状态迁移合法性 / 末态一致性
  6. JCS(RFC 8785) 规范化摘要 sha256 一致性
  7. JWS(RFC 7515) protected header 结构与许可算法；示例签名不伪造 PASS

用法：
  python verify_identity.py selftest
  python verify_identity.py agent-card.example.json

零第三方依赖：仅用标准库 json/base64/hashlib/re/math/datetime/copy/sys。
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import re
import sys
from datetime import datetime

# ---------------------------------------------------------------- 常量定义

IDENTITY_PATTERN = re.compile(
    r"^A2AID\|(?P<ver>[1-9][0-9]*)\|"
    r"(?P<tier>T[0-9]+-[A-Z][A-Z0-9-]*(?:\.T[0-9]+-[A-Z][A-Z0-9-]*)*)\|"
    r"(?P<node>[a-z0-9][a-z0-9-]{2,31})\|"
    r"(?P<instance>[A-Z0-9]{1,8})\|"
    r"(?P<epoch>[0-9]{6})\|"
    r"(?P<chain>NO_UPSTREAM|UP:(?:T[0-9]+-[A-Z][A-Z0-9-]*(?:\.T[0-9]+-[A-Z][A-Z0-9-]*)*)"
    r"/[a-z0-9][a-z0-9-]{2,31}/[A-Z0-9]{1,8}@[0-9]{6})$"
)

STATES = ("GENERATED", "DISTRIBUTED", "UPDATED", "REVOKED")
TRANSITIONS = {
    "GENERATED": {"DISTRIBUTED", "REVOKED"},
    "DISTRIBUTED": {"UPDATED", "REVOKED"},
    "UPDATED": {"UPDATED", "REVOKED"},
    "REVOKED": set(),
}

REQUIRED_CARD_FIELDS = (
    "name", "description", "url", "version", "capabilities",
    "securitySchemes", "security", "defaultInputModes",
    "defaultOutputModes", "skills",
)
REQUIRED_SKILL_FIELDS = ("id", "name", "description", "tags")
REQUIRED_LOG_FIELDS = (
    "ts", "identity", "event", "from_state", "to_state",
    "actor", "uid", "epoch", "digest",
)
ALLOWED_ALGS = {"ES256", "ES384", "RS256", "PS256", "EdDSA"}
EXAMPLE_PREFIX = "EXAMPLE_ONLY"

SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"ark-[A-Za-z0-9]{16,}"),
    re.compile(r"(?i)sendkey[=:]\s*[A-Za-z0-9]{8,}"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{20,}"),
    re.compile(r"(?i)(api[_-]?key|secret|token)\"\s*:\s*\"[A-Za-z0-9._\-]{16,}\""),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)

# ---------------------------------------------------------------- JCS / RFC 8785


def _utf16_sort_key(text: str) -> bytes:
    """RFC 8785: 对象键按 UTF-16 码元升序排列。"""
    return text.encode("utf-16-be", "surrogatepass")


def _serialize_string(text: str) -> str:
    """ECMA-262 JSON.stringify 字符串转义。"""
    out = ['"']
    for ch in text:
        cp = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif cp == 0x08:
            out.append("\\b")
        elif cp == 0x0C:
            out.append("\\f")
        elif cp == 0x0A:
            out.append("\\n")
        elif cp == 0x0D:
            out.append("\\r")
        elif cp == 0x09:
            out.append("\\t")
        elif cp < 0x20:
            out.append("\\u%04x" % cp)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _float_to_es(value: float) -> str:
    """ECMAScript Number::toString 的最短往返十进制表示。"""
    if value == 0:
        return "0"
    sign = "-" if value < 0 else ""
    absolute = abs(value)
    text = repr(absolute)
    if "e" in text.lower():
        mantissa, exp_text = re.split("[eE]", text)
        exponent = int(exp_text)
    else:
        mantissa, exponent = text, 0
    if "." in mantissa:
        int_part, frac_part = mantissa.split(".")
    else:
        int_part, frac_part = mantissa, ""
    digits = (int_part + frac_part).lstrip("0") or "0"
    leading_removed = len(int_part) - len(int_part.lstrip("0"))
    point = len(int_part) - leading_removed + exponent
    sci_exp = point - 1
    if absolute >= 1e21 or absolute < 1e-6:
        body = digits[0] + ("." + digits[1:] if len(digits) > 1 else "")
        return sign + body + "e" + ("+" if sci_exp >= 0 else "-") + str(abs(sci_exp))
    if point <= 0:
        return sign + "0." + "0" * (-point) + digits
    if point >= len(digits):
        return sign + digits + "0" * (point - len(digits))
    return sign + digits[:point] + "." + digits[point:]


def _serialize_number(value) -> str:
    if isinstance(value, bool):
        raise TypeError("boolean 不走数字序列化")
    if isinstance(value, int):
        if abs(value) >= 10 ** 21:
            return _float_to_es(float(value))
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("JCS 不接受非有限数字")
        return _float_to_es(value)
    raise TypeError("不支持的数字类型")


def jcs_canonicalize(obj) -> str:
    """RFC 8785 规范化序列化 -> 字符串。"""
    if obj is None:
        return "null"
    if obj is True:
        return "true"
    if obj is False:
        return "false"
    if isinstance(obj, str):
        return _serialize_string(obj)
    if isinstance(obj, (int, float)):
        return _serialize_number(obj)
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(jcs_canonicalize(item) for item in obj) + "]"
    if isinstance(obj, dict):
        for key in obj:
            if not isinstance(key, str):
                raise TypeError("JCS 对象键必须为字符串")
        pairs = sorted(obj.items(), key=lambda kv: _utf16_sort_key(kv[0]))
        return "{" + ",".join(
            _serialize_string(key) + ":" + jcs_canonicalize(value)
            for key, value in pairs
        ) + "}"
    raise TypeError("不支持的 JCS 类型: %s" % type(obj).__name__)


def jcs_bytes(obj) -> bytes:
    return jcs_canonicalize(obj).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def signable_core(card: dict) -> dict:
    """签名核心：整卡剔除 signatures 与 x-a2a-integrity，规避自指循环。"""
    return {
        key: value
        for key, value in card.items()
        if key not in ("signatures", "x-a2a-integrity")
    }


# ---------------------------------------------------------------- 报告容器


class Report:
    def __init__(self):
        self.items = []

    def add(self, status: str, name: str, reason: str) -> None:
        self.items.append((status, name, reason))

    def ok(self, name: str, reason: str) -> None:
        self.add("PASS", name, reason)

    def fail(self, name: str, reason: str) -> None:
        self.add("FAIL", name, reason)

    def info(self, name: str, reason: str) -> None:
        self.add("INFO", name, reason)

    def status_of(self, name: str):
        for status, item_name, _ in self.items:
            if item_name == name:
                return status
        return None

    @property
    def failed(self):
        return [item for item in self.items if item[0] == "FAIL"]

    def render(self):
        return ["[%s] %s: %s" % item for item in self.items]


# ---------------------------------------------------------------- 校验实现


def _valid_timestamp(text: str) -> bool:
    try:
        normalized = text.strip()
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        parsed = datetime.fromisoformat(normalized)
        return parsed.tzinfo is not None
    except Exception:
        return False


def validate_required_fields(card, report):
    missing = [key for key in REQUIRED_CARD_FIELDS if key not in card]
    if missing:
        report.fail("A2A必填字段", "缺少 " + ", ".join(missing))
    else:
        report.ok("A2A必填字段", "%d 项齐备" % len(REQUIRED_CARD_FIELDS))

    skills = card.get("skills")
    if not isinstance(skills, list) or not skills:
        report.fail("skills子字段", "skills 必须为非空数组")
        return
    problems = []
    for index, skill in enumerate(skills):
        if not isinstance(skill, dict):
            problems.append("[%d]非对象" % index)
            continue
        absent = [key for key in REQUIRED_SKILL_FIELDS if key not in skill]
        if absent:
            problems.append("[%d]缺 %s" % (index, ",".join(absent)))
    if problems:
        report.fail("skills子字段", "; ".join(problems))
    else:
        report.ok(
            "skills子字段",
            "%d 项，各含 %s" % (len(skills), "/".join(REQUIRED_SKILL_FIELDS)),
        )


def validate_no_secrets(card, report):
    try:
        text = json.dumps(card, ensure_ascii=False)
    except Exception:
        text = ""
    hits = [pattern.pattern for pattern in SECRET_PATTERNS if pattern.search(text)]
    if hits:
        report.fail("凭据扫描", "命中疑似明文凭据模式 %d 项" % len(hits))
    else:
        report.ok("凭据扫描", "未发现明文 API Key / Token / 私钥 / sendkey 模式")


def validate_identity(card, report):
    identity = card.get("x-a2a-identity")
    if not isinstance(identity, str):
        report.fail("身份标识格式", "x-a2a-identity 缺失或非字符串")
        return None
    match = IDENTITY_PATTERN.fullmatch(identity)
    if not match:
        report.fail("身份标识格式", "不符合 A2AID 语法: %r" % identity)
        return None
    report.ok(
        "身份标识格式",
        "层级=%s 节点=%s 实例=%s 纪元=%s 链路=%s"
        % (
            match.group("tier"),
            match.group("node"),
            match.group("instance"),
            match.group("epoch"),
            match.group("chain"),
        ),
    )
    state = card.get("x-a2a-lifecycle-state")
    if state not in STATES:
        report.fail("生命周期状态", "非法状态 %r" % (state,))
    else:
        report.ok("生命周期状态", "当前 %s" % state)
    return match


def validate_naming(card, report):
    discipline = card.get("x-a2a-naming-discipline")
    if not isinstance(discipline, dict):
        report.fail("命名纪律声明", "x-a2a-naming-discipline 缺失或非对象")
        return
    problems = []
    if discipline.get("namingAuthority") != "SEAT":
        problems.append("namingAuthority != SEAT（命名权未归席）")
    if discipline.get("proxyNames") not in ("PROHIBITED", False):
        problems.append("proxyNames 未声明禁止代名")
    if discipline.get("unityNotIdentity") is not True:
        problems.append("unityNotIdentity 未声明（统一≠同一）")
    if discipline.get("operatorIsNotComplianceSource") is not True:
        problems.append("operatorIsNotComplianceSource 未声明（纲要 §61）")
    if card.get("x-a2a-example-only") is not True:
        problems.append("x-a2a-example-only 未标记 true")
    if problems:
        report.fail("命名纪律声明", "; ".join(problems))
    else:
        report.ok(
            "命名纪律声明",
            "命名权归席 / 代名禁止 / 统一≠同一 / 运营者非合规来源 / EXAMPLE_ONLY",
        )


def validate_lifecycle_log(card, report, identity_match):
    log = card.get("x-a2a-lifecycle-log")
    if not isinstance(log, list) or not log:
        report.fail("生命周期日志字段", "x-a2a-lifecycle-log 缺失或为空数组")
        return
    identity = card.get("x-a2a-identity")
    problems = []
    for index, entry in enumerate(log):
        if not isinstance(entry, dict):
            problems.append("[%d]非对象" % index)
            continue
        absent = [key for key in REQUIRED_LOG_FIELDS if key not in entry]
        if absent:
            problems.append("[%d]缺字段 %s" % (index, ",".join(absent)))
            continue

        if entry["event"] not in STATES:
            problems.append("[%d]event 非法 %r" % (index, entry["event"]))
        if entry["to_state"] not in STATES:
            problems.append("[%d]to_state 非法 %r" % (index, entry["to_state"]))
        from_state = entry["from_state"]
        if from_state is not None and from_state not in STATES:
            problems.append("[%d]from_state 非法 %r" % (index, from_state))

        if index == 0:
            if entry["event"] != "GENERATED" or from_state is not None:
                problems.append("[0]首条须为 GENERATED 且 from_state=null")
        else:
            previous = log[index - 1]
            previous_state = previous.get("to_state") if isinstance(previous, dict) else None
            if from_state != previous_state:
                problems.append(
                    "[%d]from_state 与上一条 to_state 不连续（%r != %r）"
                    % (index, from_state, previous_state)
                )

        if from_state in STATES and entry["to_state"] in STATES:
            if entry["to_state"] not in TRANSITIONS.get(from_state, set()):
                problems.append(
                    "[%d]非法状态迁移 %s -> %s" % (index, from_state, entry["to_state"])
                )

        epoch = entry["epoch"]
        if not isinstance(epoch, int) or isinstance(epoch, bool):
            problems.append("[%d]epoch 非整数" % index)
        elif index > 0:
            previous_epoch = log[index - 1].get("epoch")
            if isinstance(previous_epoch, int) and epoch < previous_epoch:
                problems.append("[%d]epoch 回退（%d < %d）" % (index, epoch, previous_epoch))

        if not isinstance(entry["ts"], str) or not _valid_timestamp(entry["ts"]):
            problems.append("[%d]ts 非 RFC3339 UTC" % index)
        if entry["identity"] != identity:
            problems.append("[%d]identity 与卡片标识不一致" % index)
        if not isinstance(entry["actor"], str) or not entry["actor"].strip():
            problems.append("[%d]actor 为空（禁止孤立本席）" % index)
        if not isinstance(entry["uid"], str) or not entry["uid"].strip():
            problems.append("[%d]uid 为空" % index)

        digest = entry["digest"]
        valid_digest = isinstance(digest, str) and (
            re.fullmatch(r"sha256:[0-9a-f]{64}", digest) is not None
            or digest.startswith(EXAMPLE_PREFIX)
        )
        if not valid_digest:
            problems.append("[%d]digest 格式非法" % index)

    final_entry = log[-1]
    final_epoch = final_entry.get("epoch") if isinstance(final_entry, dict) else None
    if identity_match and final_epoch != int(identity_match.group("epoch")):
        problems.append(
            "末条 epoch=%r 与标识纪元 %s 不一致"
            % (final_epoch, identity_match.group("epoch"))
        )

    if problems:
        report.fail("生命周期日志字段", "; ".join(problems))
    else:
        report.ok(
            "生命周期日志字段",
            "%d 条：字段齐备 / 四态迁移合法 / 纪元单调不减且末条匹配" % len(log),
        )

    last = log[-1]
    final_state = last.get("to_state") if isinstance(last, dict) else None
    if final_state != card.get("x-a2a-lifecycle-state"):
        report.fail(
            "末态一致性",
            "末条 to_state=%r 与卡片状态 %r 不一致"
            % (final_state, card.get("x-a2a-lifecycle-state")),
        )
    else:
        report.ok("末态一致性", "日志末态与卡片状态一致（%s）" % final_state)


def validate_integrity(card, report):
    integrity = card.get("x-a2a-integrity")
    if not isinstance(integrity, dict):
        report.fail("JCS规范摘要", "x-a2a-integrity 缺失或非对象")
        return
    try:
        canonical = jcs_bytes(signable_core(card))
    except Exception as exc:
        report.fail("JCS规范摘要", "规范化失败: %s" % exc)
        return
    actual = sha256_hex(canonical)
    declared = integrity.get("canonical_digest")
    if not isinstance(declared, str) or re.fullmatch(r"[0-9a-f]{64}", declared) is None:
        report.fail("JCS规范摘要", "canonical_digest 格式非法: %r" % (declared,))
    elif declared != actual:
        report.fail(
            "JCS规范摘要",
            "摘要不一致 声明=%s 实测=%s" % (declared, actual),
        )
    else:
        report.ok("JCS规范摘要", "sha256:%s（UTF-16 键序递归规范化）" % actual)

    if (integrity.get("canonicalization") != "JCS-RFC8785"
            or integrity.get("digestAlg") != "sha256"):
        report.fail("摘要元数据", "canonicalization/digestAlg 声明不符")
    else:
        report.ok("摘要元数据", "JCS-RFC8785 + sha256")


def _b64url_decode(text: str) -> bytes:
    if not isinstance(text, str):
        raise ValueError("protected 非字符串")
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def validate_jws(card, report):
    signatures = card.get("signatures")
    if not isinstance(signatures, list) or not signatures:
        report.fail("JWS结构", "signatures 缺失或为空数组")
        return
    first = signatures[0]
    if not isinstance(first, dict):
        report.fail("JWS结构", "signatures[0] 非对象")
        return
    try:
        header = json.loads(_b64url_decode(first.get("protected")).decode("utf-8"))
    except Exception as exc:
        report.fail("JWS结构", "protected 非合法 base64url JSON: %s" % exc)
        return
    if not isinstance(header, dict):
        report.fail("JWS结构", "protected 解码后非 JSON 对象")
        return
    problems = []
    for key in ("alg", "kid", "typ"):
        if key not in header:
            problems.append("protected 缺 %s" % key)
    if header.get("alg") not in ALLOWED_ALGS:
        problems.append("alg 不在许可集合: %r" % (header.get("alg"),))
    if problems:
        report.fail("JWS结构", "; ".join(problems))
        return
    report.ok(
        "JWS结构",
        "alg=%s typ=%s kid=%s" % (header["alg"], header.get("typ"), header.get("kid")),
    )

    signature = first.get("signature")
    if isinstance(signature, str) and signature.startswith(EXAMPLE_PREFIX):
        report.info(
            "JWS密码学验签",
            "EXAMPLE_ONLY 占位签名：不伪造 PASS，判定 UNVERIFIABLE",
        )
    else:
        report.info(
            "JWS密码学验签",
            "需外部公钥验证；零依赖工具不内置密钥，判定 UNVERIFIABLE",
        )


def verify_card(card):
    report = Report()
    validate_required_fields(card, report)
    validate_no_secrets(card, report)
    match = validate_identity(card, report)
    validate_naming(card, report)
    validate_lifecycle_log(card, report, match)
    validate_integrity(card, report)
    validate_jws(card, report)
    return report


# ---------------------------------------------------------------- 内置样例卡

EXAMPLE_IDENTITY = "A2AID|1|T2-SEAT|workbuddy-hy4|B|000006|NO_UPSTREAM"
EXAMPLE_UID = "UID-HY4-20261222-06"
EXAMPLE_ACTOR = "workbuddy-hy4/B"


def build_example_card() -> dict:
    """构造内置合法样例卡；摘要对 signable_core 现场重算，避免自指。"""
    log = [
        {
            "ts": "2026-12-22T05:04:00Z",
            "identity": EXAMPLE_IDENTITY,
            "event": "GENERATED",
            "from_state": None,
            "to_state": "GENERATED",
            "actor": EXAMPLE_ACTOR,
            "uid": EXAMPLE_UID,
            "epoch": 4,
            "digest": "EXAMPLE_ONLY_LOG_DIGEST_GENERATED",
            "note": "EXAMPLE_ONLY: 标识铸造并绑定摘要",
        },
        {
            "ts": "2026-12-22T05:07:00Z",
            "identity": EXAMPLE_IDENTITY,
            "event": "DISTRIBUTED",
            "from_state": "GENERATED",
            "to_state": "DISTRIBUTED",
            "actor": EXAMPLE_ACTOR,
            "uid": EXAMPLE_UID,
            "epoch": 5,
            "digest": "EXAMPLE_ONLY_LOG_DIGEST_DISTRIBUTED",
            "note": "EXAMPLE_ONLY: 卡片投递（无中心注册表假设）",
        },
        {
            "ts": "2026-12-22T05:10:44Z",
            "identity": EXAMPLE_IDENTITY,
            "event": "UPDATED",
            "from_state": "DISTRIBUTED",
            "to_state": "UPDATED",
            "actor": EXAMPLE_ACTOR,
            "uid": EXAMPLE_UID,
            "epoch": 6,
            "digest": "EXAMPLE_ONLY_LOG_DIGEST_UPDATED",
            "note": "EXAMPLE_ONLY: 字段映射补齐并重签",
        },
    ]
    protected_header = {
        "alg": "ES256",
        "kid": "EXAMPLE_ONLY_KEY_ID_DO_NOT_USE",
        "typ": "a2a-card+jws",
    }
    protected_b64 = base64.urlsafe_b64encode(
        jcs_bytes(protected_header)
    ).decode("ascii").rstrip("=")

    card = {
        "name": "WorkBuddy Hy4 执行席（实例 B，工作区侧）",
        "description": (
            "EXAMPLE_ONLY: 依据 A2A 协议 v1.0.1 与 OpenPlanLink 纲要构建的节点发现与接入"
            "执行席；不承载任何真实凭据。"
        ),
        "url": "https://example.invalid/a2a/workbuddy-hy4-b",
        "provider": {
            "organization": "WorkBuddy 生态（EXAMPLE_ONLY）",
            "url": "https://example.invalid/provider",
        },
        "version": "2026.12.22-01",
        "documentationUrl": "https://example.invalid/docs/a2a/workbuddy-hy4-b",
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": True,
            "extensions": [
                {
                    "uri": "https://example.invalid/a2a/ext/identity-v1",
                    "name": "a2a-identity",
                    "description": "EXAMPLE_ONLY: 连续可追溯节点身份标识",
                    "required": False,
                }
            ],
        },
        "securitySchemes": {
            "a2aJws": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWS-ES256-JCS",
                "description": "EXAMPLE_ONLY: 仅声明方案类型，不含任何凭据值",
            }
        },
        "security": [{"a2aJws": []}],
        "defaultInputModes": ["text/plain", "application/json"],
        "defaultOutputModes": ["text/plain", "application/json"],
        "skills": [
            {
                "id": "a2a-node-discovery",
                "name": "节点发现与接入校验",
                "description": (
                    "EXAMPLE_ONLY: 注册表留白下按 D1-D4 路径发现节点，校验 Agent Card "
                    "与身份标识。"
                ),
                "tags": ["a2a", "discovery", "identity", "jcs", "jws"],
                "examples": ["EXAMPLE_ONLY: 校验 x-a2a-identity 与生命周期日志"],
            },
            {
                "id": "a2a-integrity-verify",
                "name": "JCS 摘要与签名结构校验",
                "description": (
                    "EXAMPLE_ONLY: 重算 signable_core 的 JCS/SHA-256 摘要并检查 JWS "
                    "protected header。"
                ),
                "tags": ["jcs", "jws", "integrity"],
                "examples": [],
            },
        ],
        "supportsAuthenticatedExtendedCard": False,
        "x-a2a-example-only": True,
        "x-a2a-identity": EXAMPLE_IDENTITY,
        "x-a2a-lifecycle-state": "UPDATED",
        "x-a2a-lifecycle-log": log,
        "x-a2a-integrity": {
            "canonicalization": "JCS-RFC8785",
            "digestAlg": "sha256",
            "signableCore": "card minus signatures and x-a2a-integrity",
            "canonical_digest": "0" * 64,
            "note": (
                "EXAMPLE_ONLY: 摘要由零依赖校验器重算；签名段为占位符，不做密码学验证"
            ),
        },
        "x-a2a-naming-discipline": {
            "namingAuthority": "SEAT",
            "proxyNames": "PROHIBITED",
            "unityNotIdentity": True,
            "operatorIsNotComplianceSource": True,
            "note": (
                "EXAMPLE_ONLY: 命名权归席 / 代名禁止 / 统一≠同一 / "
                "运营者不构成直接合规来源"
            ),
        },
        "signatures": [
            {
                "protected": protected_b64,
                "signature": "EXAMPLE_ONLY_SIGNATURE_PLACEHOLDER_NOT_A_REAL_JWS",
                "header": {
                    "kid": "EXAMPLE_ONLY_KEY_ID_DO_NOT_USE",
                    "alg": "ES256",
                },
            }
        ],
    }
    card["x-a2a-integrity"]["canonical_digest"] = sha256_hex(
        jcs_bytes(signable_core(card))
    )
    return card


# ---------------------------------------------------------------- selftest


def _jcs_utf16_vector() -> bool:
    """JCS 与 Unicode 码点序的分歧向量：U+1F600 的 UTF-16 前导 D83D < U+FB33。"""
    obj = {"\ufb33": 1, "\U0001f600": 2}
    expected = '{"\U0001f600":2,"\ufb33":1}'
    return jcs_canonicalize(obj) == expected


def _print_case(title, report, expected, target=None):
    print("--- %s (EXPECT %s) ---" % (title, expected))
    for line in report.render():
        print(line)
    status = "FAIL" if report.failed else "PASS"
    hit = target is None or report.status_of(target) == "FAIL"
    good = (status == expected) and hit
    if target:
        print(
            "CASE RESULT: %s (expected %s) | 目标校验项=%s -> %s"
            % (status, expected, target, report.status_of(target))
        )
    else:
        print("CASE RESULT: %s (expected %s)" % (status, expected))
    return good, status


def run_selftest() -> bool:
    print("== verify_identity.py selftest | W5/T-P1-07 ==")
    print("JCS=UTF-16 key order | JWS=RFC7515 | identity=A2AID-v1 | deps=stdlib-only")
    outcomes = []

    base = build_example_card()

    rep = verify_card(copy.deepcopy(base))
    outcomes.append(_print_case("正例：完整合法样例卡", rep, "PASS"))

    card = copy.deepcopy(base)
    del card["skills"]
    rep = verify_card(card)
    outcomes.append(_print_case("负例1：缺必填字段 skills", rep, "FAIL", "A2A必填字段"))

    card = copy.deepcopy(base)
    card["x-a2a-identity"] = "A2AID|1|seat|WORKBUDDY-HY4|B|000006|NO_UPSTREAM"
    rep = verify_card(card)
    outcomes.append(_print_case("负例2：非法身份标识（层级小写/节点大写）", rep, "FAIL", "身份标识格式"))

    card = copy.deepcopy(base)
    card["x-a2a-lifecycle-log"].append(
        {
            "ts": "2026-12-22T05:11:00Z",
            "identity": base["x-a2a-identity"],
            "event": "DISTRIBUTED",
            "from_state": "REVOKED",
            "to_state": "DISTRIBUTED",
            "actor": EXAMPLE_ACTOR,
            "uid": EXAMPLE_UID,
            "epoch": 6,
            "digest": "EXAMPLE_ONLY_LOG_DIGEST_ILLEGAL",
            "note": "EXAMPLE_ONLY: selftest 负例，终态复活",
        }
    )
    rep = verify_card(card)
    outcomes.append(
        _print_case("负例3：非法状态迁移 REVOKED -> DISTRIBUTED", rep, "FAIL", "生命周期日志字段")
    )

    jcs_ok = _jcs_utf16_vector()
    print("--- JCS UTF-16 键序向量 (EXPECT PASS) ---")
    print("vector: {U+FB33:1, U+1F600:2} -> %s" % ("UTF-16 序（非码点序）" if jcs_ok else "排序错误"))
    print("JCS_UTF16_VECTOR: %s" % ("PASS" if jcs_ok else "FAIL"))
    outcomes.append((jcs_ok, "PASS"))

    passed = sum(1 for good, _ in outcomes if good)
    total = len(outcomes)
    overall = "PASS" if passed == total else "FAIL"
    print("=" * 56)
    print("SELFTEST_RESULT=%s CASES=%d PASSED=%d FAILED=%d"
          % (overall, total, passed, total - passed))
    return overall == "PASS"


USAGE = """用法:
  python verify_identity.py selftest
  python verify_identity.py <agent-card.json>"""


def main(argv) -> int:
    args = argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    if args[0] == "selftest":
        return 0 if run_selftest() else 1
    path = args[0]
    try:
        with open(path, "r", encoding="utf-8") as handle:
            card = json.load(handle)
    except Exception as exc:
        print("[FAIL] 读取/解析卡片失败: %s" % exc)
        print("RESULT=FAIL")
        return 1
    print("== verify %s ==" % path)
    report = verify_card(card)
    for line in report.render():
        print(line)
    result = "FAIL" if report.failed else "PASS"
    print("RESULT=%s ITEMS=%d FAILS=%d" % (result, len(report.items), len(report.failed)))
    return 0 if result == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
