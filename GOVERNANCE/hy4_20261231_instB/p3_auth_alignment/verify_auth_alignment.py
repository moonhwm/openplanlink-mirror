#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P3-4 离线一致性校验与候选统一鉴权判定参考模型（纯 Python 标准库，零网络、零子进程）。

用途：
1. 校验 auth_alignment_matrix.json 结构完整性、四态枚举合法、证据文件存在且行号/子串吻合；
2. 内建自指治理规则测试：禁止把候选分层/本席提案标成 VERIFIED 正本明文，禁止来源等级自相矛盾；
   对镜像代码事实锚点校验 git blob SHA-1 与记录值一致（纯 hashlib 计算，不调用 git）；
3. 提供纯函数参考模型 decide_auth(context, policy)，断言 8 项安全不变量；
4. 输出逐项 PASS/FAIL，末尾打印 `TOTAL pass=<N> fail=<M>` 与 `OVERALL=PASS|FAIL`。

本文件本身绝不包含完整凭据样例，也不读取/输出任何密钥值。
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_WS = HERE.parent.parent

MATRIX_FILENAME = "auth_alignment_matrix.json"
MD_FILENAME = "四档鉴权L0-L3与Panel及发布门禁接口对齐表_DF-ENG-20261231-WORKBUDDY-02.md"

FOUR_STATES = ("VERIFIED", "NOT_FOUND", "UNVERIFIABLE", "REFUTED")
SOURCE_CLASSES = ("CANONICAL_TEXT", "MIRROR_CODE", "LOCAL_MECH_FACT", "PROPOSAL")
CANONICAL_FILES = (
    "out/纲要_正本镜像_20261222.md",
    "out/润色版_正本镜像_20261222.md",
)
TIERS = ("L0", "L1", "L2", "L3")
MECHANISMS = ("W1_PANEL", "W6_RELEASE_GATE", "MIRROR_A2A_HMAC")
DIMENSIONS = (
    "authn_factor",
    "key_source",
    "signature_canonicalization",
    "timestamp_window",
    "nonce_replay",
    "scope_permission",
    "failure_behavior",
    "audit_fields",
    "transport_binding",
    "cache_consistency",
)
TIER_NAMESPACE = "OPL_CANDIDATE_AUTH_TIER_V1"
AUDIT_FIELD_ORDER = ["seq", "ts", "type", "actor", "params", "prev_hash", "hash"]

# ---------------------------------------------------------------------------
# 候选统一鉴权判定器参考模型（纯函数）
# ---------------------------------------------------------------------------

AUTHN_TYPES = frozenset({
    "none",
    "hmac_sha256_token",
    "hmac_sha3_512_envelope",
    "cf_access_jwt",
    "webauthn_session",
})
HMAC_AUTHN_TYPES = frozenset({"hmac_sha256_token", "hmac_sha3_512_envelope"})
MFA_METHODS = frozenset({"totp", "webauthn"})  # W6 C-MFA-04：sms 禁止，不在合法枚举内
TRANSPORT_MODES = frozenset({"loopback_http", "ssh_tunnel", "cf_access_https", "direct_https"})
KNOWN_SCOPES = frozenset({
    "public:read",
    "control:step",
    "mailbox:read",
    "repo:push",
    "dlq:retry",
    "audit:read",
    "admin:manage",
    "release:approve",
})

CTX_REQUIRED = (
    "authn_type", "principal_id", "scope", "timestamp_skew", "nonce_seen", "nonce",
    "cache_hit", "mfa_verified", "mfa_method", "mfa_age_sec", "hmac_verified",
    "transport", "approval_ref",
)
POLICY_REQUIRED = (
    "required_scope", "allowed_authn_types", "max_clock_skew_sec", "require_nonce",
    "require_mfa", "allowed_mfa_methods", "require_hmac", "allow_anonymous",
    "max_mfa_age_sec", "deny_origin_direct",
)

REASON_CODES = frozenset({
    "ALLOW",
    "INVALID_POLICY",
    "MISSING_POLICY_FIELD",
    "MALFORMED_CONTEXT",
    "MISSING_FIELD",
    "UNKNOWN_AUTHN_TYPE",
    "INVALID_PRINCIPAL",
    "UNKNOWN_SCOPE",
    "INVALID_TRANSPORT",
    "UNKNOWN_TRANSPORT_MODE",
    "CACHE_HIT_MFA_RECHECK_REQUIRED",
    "CACHE_HIT_PROTECTED_RECHECK_REQUIRED",
    "ANONYMOUS_NOT_ALLOWED",
    "AUTHN_TYPE_NOT_ALLOWED",
    "HMAC_SIGNATURE_UNVERIFIED",
    "HMAC_REQUIRED_MFA_NOT_SUBSTITUTE",
    "MFA_REQUIRED",
    "MFA_METHOD_FORBIDDEN",
    "MFA_METHOD_NOT_ALLOWED",
    "MFA_STEPUP_STALE",
    "CLOCK_SKEW_EXCEEDED",
    "NONCE_REPLAYED",
    "NONCE_MISSING",
    "SCOPE_INSUFFICIENT",
    "TRANSPORT_MODE_NOT_ALLOWED",
    "ORIGIN_DIRECT_FORBIDDEN",
    "CF_ACCESS_REQUIRED",
    "APPROVAL_REQUIRED",
    "FAIL_CLOSED_INTERNAL",
})

# 错误码映射表（提案，候裁不代批）：reason_code -> 外部 HTTP 与各机制原生表示
ERROR_MAP = {
    "ALLOW": {"http_status": 200, "w1_native": "200 ok:true", "w6_native": "exit 0 / PASS", "mirror_native": "(True, 'ok')"},
    "INVALID_POLICY": {"http_status": 500, "w1_native": "500 internal_error", "w6_native": "配置检查 FAIL / exit 1", "mirror_native": "未定义（适配层新增）"},
    "MISSING_POLICY_FIELD": {"http_status": 500, "w1_native": "500 internal_error", "w6_native": "环境缺失按 UNVERIFIABLE 告警（拒放行）", "mirror_native": "未定义（适配层新增）"},
    "MALFORMED_CONTEXT": {"http_status": 400, "w1_native": "400 invalid_json 类", "w6_native": "读取/解析失败 RESULT=FAIL exit 1", "mirror_native": "(False, '包络格式非法')"},
    "MISSING_FIELD": {"http_status": 400, "w1_native": "malformed_token / token_required(401)", "w6_native": "缺要素 FAIL exit 1", "mirror_native": "(False, '包络字段集合不匹配')"},
    "UNKNOWN_AUTHN_TYPE": {"http_status": 401, "w1_native": "401 unauthorized", "w6_native": "UNVERIFIABLE 拒绝", "mirror_native": "(False, 'version 不匹配')"},
    "INVALID_PRINCIPAL": {"http_status": 401, "w1_native": "401 token_required 类", "w6_native": "身份断言失败 FAIL", "mirror_native": "(False, '包络格式非法')"},
    "UNKNOWN_SCOPE": {"http_status": 403, "w1_native": "401 bad_scope", "w6_native": "FAIL", "mirror_native": "库无 scope（调用方拒）"},
    "INVALID_TRANSPORT": {"http_status": 400, "w1_native": "400 invalid_json 类", "w6_native": "FAIL", "mirror_native": "包络格式非法"},
    "UNKNOWN_TRANSPORT_MODE": {"http_status": 403, "w1_native": "非回环不监听/反代拒", "w6_native": "网络基线断言 FAIL", "mirror_native": "未定义（适配层拒）"},
    "CACHE_HIT_MFA_RECHECK_REQUIRED": {"http_status": 401, "w1_native": "重取令牌/重认证", "w6_native": "cache_hit ⇒ force_auth_recheck", "mirror_native": "重新验签与新 nonce（库无缓存豁免）"},
    "CACHE_HIT_PROTECTED_RECHECK_REQUIRED": {"http_status": 401, "w1_native": "no-store 重新请求", "w6_native": "强制认证复查", "mirror_native": "重新验签"},
    "ANONYMOUS_NOT_ALLOWED": {"http_status": 401, "w1_native": "401 token_required", "w6_native": "匿名不可写原则（分流 B1/B2）", "mirror_native": "401（调用方）"},
    "AUTHN_TYPE_NOT_ALLOWED": {"http_status": 401, "w1_native": "401 unauthorized", "w6_native": "方法白名单外拒（C-MFA-04 类比）", "mirror_native": "(False, 'version 不匹配')"},
    "HMAC_SIGNATURE_UNVERIFIED": {"http_status": 401, "w1_native": "401 bad_signature / malformed_token", "w6_native": "凭据/指纹 FAIL", "mirror_native": "(False, 'tag 不匹配' 或 '正文摘要不匹配')"},
    "HMAC_REQUIRED_MFA_NOT_SUBSTITUTE": {"http_status": 401, "w1_native": "401 bad_signature（MFA 不抵 HMAC 签名）", "w6_native": "FAIL", "mirror_native": "(False, 'tag 不匹配')"},
    "MFA_REQUIRED": {"http_status": 401, "w1_native": "无原生码（W1 未做 MFA）", "w6_native": "C-MFA-05 未注册/未过 MFA 不得会话", "mirror_native": "401 TOTP 失败（调用方文案）"},
    "MFA_METHOD_FORBIDDEN": {"http_status": 401, "w1_native": "无原生码", "w6_native": "MFA.method 白名单 {totp,webauthn} 禁 sms", "mirror_native": "调用方 401 TOTP 失败"},
    "MFA_METHOD_NOT_ALLOWED": {"http_status": 401, "w1_native": "无原生码", "w6_native": "MFA_METHOD_ALLOWLIST 不符", "mirror_native": "调用方 401 TOTP 失败"},
    "MFA_STEPUP_STALE": {"http_status": 401, "w1_native": "无原生码", "w6_native": "C-MFA-07 step-up 重认证要求", "mirror_native": "未实现（需外层适配）"},
    "CLOCK_SKEW_EXCEEDED": {"http_status": 401, "w1_native": "401 token_expired（exp 语义）", "w6_native": "会话 TTL 过期断言", "mirror_native": "(False, '时间窗超界')"},
    "NONCE_REPLAYED": {"http_status": 401, "w1_native": "401 nonce_replayed", "w6_native": "禁以旧 PASS 作凭证（类比）", "mirror_native": "(False, '重复 nonce')"},
    "NONCE_MISSING": {"http_status": 400, "w1_native": "401 malformed_token（nonce 空）", "w6_native": "FAIL", "mirror_native": "(False, '包络格式非法')"},
    "SCOPE_INSUFFICIENT": {"http_status": 403, "w1_native": "401 bad_scope（原生401，提案映射403，候裁）", "w6_native": "越级拒绝 FAIL", "mirror_native": "库无 scope（适配层拒）"},
    "TRANSPORT_MODE_NOT_ALLOWED": {"http_status": 403, "w1_native": "仅回环或反代通道", "w6_native": "C-NET-02 裸 HTTP 仅走隧道", "mirror_native": "调用方 403/404"},
    "ORIGIN_DIRECT_FORBIDDEN": {"http_status": 403, "w1_native": "反代/防火墙拦截", "w6_native": "C-CF-02 origin_direct_allow==false", "mirror_native": "反代/防火墙拦截"},
    "CF_ACCESS_REQUIRED": {"http_status": 401, "w1_native": "反代 CF Access 拦截", "w6_native": "CF Access JWT iss/aud 断言", "mirror_native": "反代 CF Access 拦截"},
    "APPROVAL_REQUIRED": {"http_status": 403, "w1_native": "无原生码（需适配层）", "w6_native": "三项先行/审批断言", "mirror_native": "无原生码（需适配层）"},
    "FAIL_CLOSED_INTERNAL": {"http_status": 500, "w1_native": "500 internal_error（不回显 message）", "w6_native": "RESULT=FAIL exit 1", "mirror_native": "未定义（外层兜底拒）"},
}

assert set(ERROR_MAP.keys()) == REASON_CODES, "ERROR_MAP 必须覆盖全部 REASON_CODES"

_NONCE_RE = re.compile(r"^[A-Za-z0-9-]{16,128}$")
_PRINCIPAL_RE = re.compile(r"^[A-Za-z0-9._:@/-]{1,128}$")
_APPROVAL_RE = re.compile(r"^[A-Za-z0-9._/-]{4,80}$")


def _is_num(v):
    return isinstance(v, (int, float)) and type(v) is not bool and math.isfinite(v)


def make_context(**overrides):
    """构造含全部必填字段的参考上下文（纯测试/参考模型辅助函数，不含真实凭据）。"""
    ctx = {
        "authn_type": "none",
        "principal_id": "anonymous",
        "scope": ["public:read"],
        "timestamp_skew": 0,
        "nonce_seen": False,
        "nonce": "0123456789abcdef0123456789abcdef",
        "cache_hit": False,
        "mfa_verified": False,
        "mfa_method": None,
        "mfa_age_sec": None,
        "hmac_verified": False,
        "transport": {"mode": "loopback_http", "origin_direct": False},
        "approval_ref": None,
        "tier_namespace": TIER_NAMESPACE,
        "tier_label": "L0",
    }
    ctx.update(overrides)
    return ctx


def make_policy(tier="L2", **overrides):
    """构造候选档位参考策略（仅测试与提案演示用，非现役部署配置）。"""
    base = {
        "L0": {
            "required_scope": "public:read",
            "allowed_authn_types": ["none"],
            "max_clock_skew_sec": 300,
            "require_nonce": False,
            "require_mfa": False,
            "allowed_mfa_methods": ["totp", "webauthn"],
            "require_hmac": False,
            "allow_anonymous": True,
            "max_mfa_age_sec": None,
            "deny_origin_direct": False,
        },
        "L1": {
            "required_scope": "control:step",
            "allowed_authn_types": ["hmac_sha256_token", "hmac_sha3_512_envelope"],
            "max_clock_skew_sec": 300,
            "require_nonce": True,
            "require_mfa": False,
            "allowed_mfa_methods": ["totp", "webauthn"],
            "require_hmac": True,
            "allow_anonymous": False,
            "max_mfa_age_sec": None,
            "deny_origin_direct": True,
        },
        "L2": {
            "required_scope": "control:step",
            "allowed_authn_types": ["hmac_sha256_token", "hmac_sha3_512_envelope", "cf_access_jwt"],
            "max_clock_skew_sec": 300,
            "require_nonce": True,
            "require_mfa": True,
            "allowed_mfa_methods": ["totp", "webauthn"],
            "require_hmac": False,
            "allow_anonymous": False,
            "max_mfa_age_sec": 300,
            "deny_origin_direct": True,
        },
        "L3": {
            "required_scope": "admin:manage",
            "allowed_authn_types": ["cf_access_jwt"],
            "max_clock_skew_sec": 60,
            "require_nonce": True,
            "require_mfa": True,
            "allowed_mfa_methods": ["totp", "webauthn"],
            "require_hmac": False,
            "allow_anonymous": False,
            "max_mfa_age_sec": 120,
            "deny_origin_direct": True,
            "require_approval": True,
        },
    }[tier]
    pol = copy.deepcopy(base)
    pol.update(overrides)
    return pol


def decide_auth(context, policy):
    """候选统一鉴权纯函数判定器。

    返回且仅返回 {"allow": <bool>, "code": <固定 REASON_CODES 字符串>}。
    绝不修改输入，绝不抛出异常（兜底 fail-closed），绝不回显任何输入值。
    注：mfa_verified / hmac_verified / nonce_seen / timestamp_skew / cache_hit 必须由
    服务端可信适配器计算后注入，禁止从客户端请求体直接反序列化。
    """
    def _ret(allow, code):
        if code not in REASON_CODES or type(allow) is not bool:
            return {"allow": False, "code": "FAIL_CLOSED_INTERNAL"}
        return {"allow": allow, "code": code}

    try:
        # 1. 策略结构校验（缺字段/非法类型/非法枚举一律 fail-closed）
        if not isinstance(policy, dict):
            return _ret(False, "INVALID_POLICY")
        for k in POLICY_REQUIRED:
            if k not in policy:
                return _ret(False, "MISSING_POLICY_FIELD")
        if policy["required_scope"] not in KNOWN_SCOPES or not isinstance(policy["required_scope"], str):
            return _ret(False, "INVALID_POLICY")
        if not isinstance(policy["allowed_authn_types"], list) or not policy["allowed_authn_types"]:
            return _ret(False, "INVALID_POLICY")
        if any(not isinstance(x, str) or x not in AUTHN_TYPES for x in policy["allowed_authn_types"]):
            return _ret(False, "INVALID_POLICY")
        if not _is_num(policy["max_clock_skew_sec"]) or policy["max_clock_skew_sec"] <= 0:
            return _ret(False, "INVALID_POLICY")
        for bk in ("require_nonce", "require_mfa", "require_hmac", "allow_anonymous", "deny_origin_direct"):
            if type(policy[bk]) is not bool:
                return _ret(False, "INVALID_POLICY")
        if (not isinstance(policy["allowed_mfa_methods"], list)
                or any(not isinstance(m, str) or m not in MFA_METHODS for m in policy["allowed_mfa_methods"])):
            return _ret(False, "INVALID_POLICY")  # 策略含 sms 等禁项也按非法策略 fail-closed
        if policy["max_mfa_age_sec"] is not None and (not _is_num(policy["max_mfa_age_sec"]) or policy["max_mfa_age_sec"] <= 0):
            return _ret(False, "INVALID_POLICY")
        scope_grants = policy.get("scope_grants", {})
        if not isinstance(scope_grants, dict):
            return _ret(False, "INVALID_POLICY")
        for gk, gv in scope_grants.items():
            if gk not in KNOWN_SCOPES or not isinstance(gv, list) or any(not isinstance(x, str) or x not in KNOWN_SCOPES for x in gv):
                return _ret(False, "INVALID_POLICY")
        allowed_tm = policy.get("allowed_transport_modes", sorted(TRANSPORT_MODES))
        if not isinstance(allowed_tm, list) or any(not isinstance(x, str) or x not in TRANSPORT_MODES for x in allowed_tm):
            return _ret(False, "INVALID_POLICY")

        # 2. 上下文结构校验
        if not isinstance(context, dict):
            return _ret(False, "MALFORMED_CONTEXT")
        for k in CTX_REQUIRED:
            if k not in context:
                return _ret(False, "MISSING_FIELD")

        if not isinstance(context["authn_type"], str) or context["authn_type"] not in AUTHN_TYPES:
            return _ret(False, "UNKNOWN_AUTHN_TYPE")
        if not isinstance(context["principal_id"], str) or not _PRINCIPAL_RE.fullmatch(context["principal_id"]):
            return _ret(False, "INVALID_PRINCIPAL")
        if not isinstance(context["scope"], list) or any(not isinstance(s, str) or s not in KNOWN_SCOPES for s in context["scope"]):
            return _ret(False, "UNKNOWN_SCOPE")
        if not _is_num(context["timestamp_skew"]):
            return _ret(False, "CLOCK_SKEW_EXCEEDED")
        for bk in ("nonce_seen", "cache_hit", "mfa_verified", "hmac_verified"):
            if type(context[bk]) is not bool:
                return _ret(False, "MALFORMED_CONTEXT")
        if context["nonce"] is not None and not isinstance(context["nonce"], str):
            return _ret(False, "MALFORMED_CONTEXT")
        if context["mfa_method"] is not None and (not isinstance(context["mfa_method"], str) or context["mfa_method"] not in MFA_METHODS):
            return _ret(False, "MFA_METHOD_FORBIDDEN")
        if context["mfa_age_sec"] is not None and (not _is_num(context["mfa_age_sec"]) or context["mfa_age_sec"] < 0):
            return _ret(False, "MALFORMED_CONTEXT")
        if not isinstance(context["transport"], dict) or "mode" not in context["transport"] or "origin_direct" not in context["transport"]:
            return _ret(False, "INVALID_TRANSPORT")
        tmode = context["transport"]["mode"]
        if not isinstance(tmode, str) or tmode not in TRANSPORT_MODES:
            return _ret(False, "UNKNOWN_TRANSPORT_MODE")
        if type(context["transport"]["origin_direct"]) is not bool:
            return _ret(False, "INVALID_TRANSPORT")

        # 3. 缓存命中强制复查不变量（W6 cache_hit ⇒ force_auth_recheck）
        if context["cache_hit"] is True:
            if policy["require_mfa"] is True:
                return _ret(False, "CACHE_HIT_MFA_RECHECK_REQUIRED")
            if policy["required_scope"] != "public:read" or policy["allow_anonymous"] is False:
                return _ret(False, "CACHE_HIT_PROTECTED_RECHECK_REQUIRED")

        # 4. 匿名边界（L0 匿名只读上下文不能通过非匿名策略，即便 scope 被伪造）
        if context["authn_type"] == "none":
            if context["principal_id"] != "anonymous":
                return _ret(False, "INVALID_PRINCIPAL")
            if policy["allow_anonymous"] is False:
                return _ret(False, "ANONYMOUS_NOT_ALLOWED")
        elif context["principal_id"] == "anonymous":
            return _ret(False, "INVALID_PRINCIPAL")

        # 5. 认证类型白名单
        if context["authn_type"] not in policy["allowed_authn_types"]:
            return _ret(False, "AUTHN_TYPE_NOT_ALLOWED")

        # 6. HMAC 因子独立校验（MFA 不可代替 HMAC）
        if context["authn_type"] in HMAC_AUTHN_TYPES and context["hmac_verified"] is not True:
            return _ret(False, "HMAC_SIGNATURE_UNVERIFIED")
        if policy["require_hmac"] is True:
            if context["authn_type"] not in HMAC_AUTHN_TYPES or context["hmac_verified"] is not True:
                return _ret(False, "HMAC_REQUIRED_MFA_NOT_SUBSTITUTE")

        # 7. MFA 因子独立校验（HMAC 不可代替 MFA）
        if context["mfa_verified"] is True and context["mfa_method"] is None:
            return _ret(False, "MFA_METHOD_FORBIDDEN")
        if context["mfa_verified"] is True and context["mfa_method"] not in policy["allowed_mfa_methods"]:
            return _ret(False, "MFA_METHOD_NOT_ALLOWED")
        if policy["require_mfa"] is True:
            if context["mfa_verified"] is not True:
                return _ret(False, "MFA_REQUIRED")
            if context["mfa_method"] not in policy["allowed_mfa_methods"]:
                return _ret(False, "MFA_METHOD_NOT_ALLOWED")
            if policy["max_mfa_age_sec"] is not None:
                age = context["mfa_age_sec"]
                if not _is_num(age) or age > policy["max_mfa_age_sec"]:
                    return _ret(False, "MFA_STEPUP_STALE")

        # 8. 时钟偏差窗口
        if abs(context["timestamp_skew"]) > policy["max_clock_skew_sec"]:
            return _ret(False, "CLOCK_SKEW_EXCEEDED")

        # 9. nonce 防重放（已见 nonce 一律拒）
        if context["nonce_seen"] is True:
            return _ret(False, "NONCE_REPLAYED")
        if policy["require_nonce"] is True:
            n = context["nonce"]
            if not isinstance(n, str) or not _NONCE_RE.fullmatch(n):
                return _ret(False, "NONCE_MISSING")

        # 10. scope 授权（显式 scope_grants，默认恒等不继承，避免 perm.py audit>manage）
        req_s = policy["required_scope"]
        granted = False
        if req_s in context["scope"]:
            granted = True
        else:
            for s in context["scope"]:
                if req_s in scope_grants.get(s, []):
                    granted = True
                    break
        if not granted:
            return _ret(False, "SCOPE_INSUFFICIENT")

        # 11. 传输与源站直连约束（网段/回环只作约束不作认证因子）
        if tmode not in allowed_tm:
            return _ret(False, "TRANSPORT_MODE_NOT_ALLOWED")
        if policy["deny_origin_direct"] is True and context["transport"]["origin_direct"] is True:
            return _ret(False, "ORIGIN_DIRECT_FORBIDDEN")
        if policy.get("require_cf_access", False) is True and tmode != "cf_access_https":
            return _ret(False, "CF_ACCESS_REQUIRED")
        if type(policy.get("require_cf_access", False)) is not bool:
            return _ret(False, "INVALID_POLICY")

        # 12. L3 审批链引用（涉资源/对外承诺正本审批链映射）
        if policy.get("require_approval", False) is True:
            ar = context["approval_ref"]
            if not isinstance(ar, str) or not _APPROVAL_RE.fullmatch(ar):
                return _ret(False, "APPROVAL_REQUIRED")
        elif type(policy.get("require_approval", False)) is not bool:
            return _ret(False, "INVALID_POLICY")

        return _ret(True, "ALLOW")
    except Exception:
        return {"allow": False, "code": "FAIL_CLOSED_INTERNAL"}


# ---------------------------------------------------------------------------
# 矩阵与锚点结构校验（返回错误列表，供正向与负向自指测试调用）
# ---------------------------------------------------------------------------

def git_blob_sha1_bytes(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def _safe_resolve(ws_root: Path, rel):
    if not isinstance(rel, str) or not rel or "\\" in rel:
        return None
    p = Path(rel)
    if p.is_absolute() or (len(rel) >= 2 and rel[1] == ":"):
        return None
    if any(part == ".." for part in rel.split("/")):
        return None
    full = (ws_root / rel).resolve()
    try:
        full.relative_to(ws_root.resolve())
    except ValueError:
        return None
    return full


def validate_anchor(anchor, ws_root: Path, mirror_blobs):
    errs = []
    if not isinstance(anchor, dict):
        return ["anchor not a dict"]
    rel = anchor.get("file")
    start, end, expect = anchor.get("start"), anchor.get("end"), anchor.get("expect")
    full = _safe_resolve(ws_root, rel)
    if full is None or not full.is_file():
        return ["anchor file missing or unsafe path: %r" % (rel,)]
    if type(start) is not int or type(end) is not int or not (1 <= start <= end):
        return ["anchor line range invalid: %r" % (anchor,)]
    if not isinstance(expect, str) or not expect:
        errs.append("anchor expect empty: %s" % rel)
    try:
        text = full.read_text(encoding="utf-8")
    except Exception as exc:
        return ["anchor read error: %s (%s)" % (rel, type(exc).__name__)]
    lines = text.splitlines()
    if end > len(lines):
        errs.append("anchor range out of bounds: %s:%d-%d > %d" % (rel, start, end, len(lines)))
    elif expect not in "\n".join(lines[start - 1:end]):
        errs.append("anchor expect mismatch: %s:%d-%d" % (rel, start, end))
    if rel.startswith("out/p3_auth_refs/"):
        if not isinstance(mirror_blobs, dict) or rel not in mirror_blobs:
            errs.append("mirror ref not pinned in mirror_blobs: %s" % rel)
        else:
            data = full.read_bytes()
            want = mirror_blobs[rel].get("blob_sha1")
            if git_blob_sha1_bytes(data) != want:
                errs.append("mirror blob sha1 mismatch: %s" % rel)
    return errs


def _check_ev_list(ev_list, ws_root, mirror_blobs, label):
    errs = []
    if not isinstance(ev_list, list) or not ev_list:
        return ["%s evidence empty" % label]
    for i, a in enumerate(ev_list):
        errs.extend("%s ev[%d]: %s" % (label, i, e) for e in validate_anchor(a, ws_root, mirror_blobs))
    return errs


def validate_matrix(m, ws_root):
    ws_root = Path(ws_root)
    errs = []
    if not isinstance(m, dict):
        return ["matrix root not dict"]
    if m.get("schema_version") != "p3-auth-alignment/v1":
        errs.append("bad schema_version")
    if m.get("doc_no") != "DF-ENG-20261231-WORKBUDDY-02" or m.get("uid") != "UID-HY4-20261231-04":
        errs.append("doc_no/uid mismatch")
    if m.get("verdict_states") != list(FOUR_STATES):
        errs.append("verdict_states not four-state enum")

    md = m.get("metadata", {})
    if not isinstance(md, dict):
        return ["metadata missing"]
    if md.get("seat") != "workbuddy-hy4" or "实例 B" not in str(md.get("instance", "")):
        errs.append("metadata seat/instance bad")
    if md.get("session_id") != "5622ad45-858a-42b6-9795-44485d081c52":
        errs.append("metadata session_id mismatch")
    if md.get("delegate_agent") != "p3-4-auth-align" or "委派" not in str(md.get("writer_role", "")):
        errs.append("metadata delegate info incomplete")
    if md.get("fingerprint_convention") != "B" or md.get("self_fingerprint_declared") is not False:
        errs.append("fingerprint convention B violated")
    for bk in ("online_docs_modified", "kimi_called", "mirror_push_performed", "mirror_worktree_modified"):
        if md.get(bk) is not False:
            errs.append("boundary flag %s must be False" % bk)
    for tk in ("generated_at_utc", "generated_at_utc_plus_8"):
        if not isinstance(md.get(tk), str) or not md.get(tk):
            errs.append("missing timestamp %s" % tk)

    cc = m.get("canonical_check", {})
    if cc.get("canonical_l0_l3_literal_defined") is not False or cc.get("status") != "NOT_FOUND":
        errs.append("canonical L0-L3 must be recorded as NOT_FOUND / false")

    mirror_blobs = m.get("mirror_blobs", {})
    if not isinstance(mirror_blobs, dict) or not mirror_blobs:
        errs.append("mirror_blobs missing")
        mirror_blobs = {}
    for rel, info in mirror_blobs.items():
        if not rel.startswith("out/p3_auth_refs/"):
            errs.append("mirror_blobs key outside p3_auth_refs: %s" % rel)
            continue
        full = _safe_resolve(ws_root, rel)
        if full is None or not full.is_file():
            errs.append("mirror_blobs file missing: %s" % rel)
        elif git_blob_sha1_bytes(full.read_bytes()) != info.get("blob_sha1"):
            errs.append("mirror_blobs sha1 mismatch: %s" % rel)

    cf = m.get("canonical_files_meta", {})
    if set(cf.keys()) != set(CANONICAL_FILES):
        errs.append("canonical_files_meta keys mismatch")
    for rel in CANONICAL_FILES:
        full = _safe_resolve(ws_root, rel)
        if full is None or not full.is_file():
            errs.append("canonical mirror file missing: %s" % rel)
            continue
        data = full.read_bytes()
        h = hashlib.sha256(data).hexdigest()
        if cf.get(rel, {}).get("sha256_hex") != h:
            errs.append("canonical file sha256 drift: %s" % rel)

    # tier_definitions 治理：候选档位必须标 PROPOSAL/UNVERIFIABLE，canonical_naming_status=NOT_FOUND
    tdefs = m.get("tier_definitions", [])
    if not isinstance(tdefs, list) or sorted(t.get("tier") for t in tdefs) != sorted(TIERS):
        errs.append("tier_definitions must cover L0-L3 exactly")
    else:
        for t in tdefs:
            lbl = "tier_def %s" % t.get("tier")
            if t.get("is_candidate") is not True or t.get("namespace") != TIER_NAMESPACE:
                errs.append("%s is_candidate/namespace invalid" % lbl)
            if t.get("canonical_naming_status") != "NOT_FOUND":
                errs.append("%s canonical_naming_status must be NOT_FOUND" % lbl)
            if t.get("source_class") != "PROPOSAL" or t.get("status") != "UNVERIFIABLE":
                errs.append("%s candidate definition must be PROPOSAL + UNVERIFIABLE (never VERIFIED)" % lbl)
            errs.extend(_check_ev_list(t.get("evidence"), ws_root, mirror_blobs, lbl))

    rls = m.get("red_lines", [])
    rl_ids = set()
    if not isinstance(rls, list) or len(rls) < 10:
        errs.append("red_lines count < 10")
    else:
        for r in rls:
            rid = r.get("id")
            if not isinstance(rid, str) or not re.fullmatch(r"RL-\d{2}", rid) or rid in rl_ids:
                errs.append("bad/duplicate red line id: %r" % rid)
                continue
            rl_ids.add(rid)
            for k in ("title", "rule", "attack_surface"):
                if not isinstance(r.get(k), str) or not r.get(k):
                    errs.append("red line %s missing %s" % (rid, k))
            if "候裁" not in str(r.get("mitigation_proposal", "")):
                errs.append("red line %s mitigation must state 候裁" % rid)
            errs.extend(_check_ev_list(r.get("evidence"), ws_root, mirror_blobs, rid))

    cells = m.get("matrix", [])
    expected_coords = {(t, mech, d) for t in TIERS for mech in MECHANISMS for d in DIMENSIONS}
    seen = set()
    if not isinstance(cells, list) or len(cells) != len(expected_coords):
        errs.append("matrix cell count != %d" % len(expected_coords))
    if isinstance(cells, list):
        for idx, c in enumerate(cells):
            if not isinstance(c, dict):
                errs.append("cell %d not dict" % idx)
                continue
            key = (c.get("tier"), c.get("mechanism"), c.get("dimension"))
            if key in seen:
                errs.append("duplicate cell coord: %r" % (key,))
            seen.add(key)
            lbl = "cell %r" % (key,)
            if key[0] not in TIERS or key[1] not in MECHANISMS or key[2] not in DIMENSIONS:
                errs.append("%s invalid coordinate" % lbl)
                continue
            if c.get("status") not in FOUR_STATES:
                errs.append("%s invalid four-state status: %r" % (lbl, c.get("status")))
            sc = c.get("source_class")
            if sc not in SOURCE_CLASSES:
                errs.append("%s invalid source_class: %r" % (lbl, sc))
                continue
            for tk in ("assertion", "observed", "proposal"):
                if not isinstance(c.get(tk), str) or not c.get(tk):
                    errs.append("%s empty %s" % (lbl, tk))
            if "候裁" not in str(c.get("proposal", "")):
                errs.append("%s proposal missing 候裁 marker" % lbl)
            if c.get("canonical_naming_asserted") is True:
                errs.append("%s claims L0-L3 canonical naming (forbidden)" % lbl)
            if c.get("status") == "REFUTED" and not str(c.get("correction", "")):
                errs.append("%s REFUTED missing correction" % lbl)
            rref = c.get("red_lines")
            if not isinstance(rref, list) or not rref or any(x not in rl_ids for x in rref):
                errs.append("%s invalid red_lines references" % lbl)
            evs = c.get("evidence")
            errs.extend(_check_ev_list(evs, ws_root, mirror_blobs, lbl))
            if isinstance(evs, list):
                files = [a.get("file") for a in evs if isinstance(a, dict)]
                if sc == "PROPOSAL" and c.get("status") != "UNVERIFIABLE":
                    errs.append("%s PROPOSAL source cannot be marked %s (must be UNVERIFIABLE pending decision)" % (lbl, c.get("status")))
                if sc == "CANONICAL_TEXT" and not any(f in CANONICAL_FILES for f in files):
                    errs.append("%s CANONICAL_TEXT lacks canonical mirror anchor" % lbl)
                if sc == "MIRROR_CODE" and not any(isinstance(f, str) and f.startswith("out/p3_auth_refs/") for f in files):
                    errs.append("%s MIRROR_CODE lacks exported mirror anchor" % lbl)
                if sc == "LOCAL_MECH_FACT" and not any(isinstance(f, str) and f.startswith("GOVERNANCE/") for f in files):
                    errs.append("%s LOCAL_MECH_FACT lacks local GOVERNANCE anchor" % lbl)
        if seen != expected_coords:
            errs.append("matrix coordinates incomplete")

    ap = m.get("adapter_proposal", {})
    if ap.get("approval") != "候裁不代批" or ap.get("status") != "UNVERIFIABLE" or ap.get("source_class") != "PROPOSAL":
        errs.append("adapter_proposal must be marked PROPOSAL / 候裁不代批")
    am = ap.get("audit_mapping", {})
    if am.get("field_order") != AUDIT_FIELD_ORDER or am.get("hash_alg") != "SHA-256" or am.get("prev_genesis") != "GENESIS":
        errs.append("audit_mapping violates canonical chain spec")
    if set(ap.get("reason_codes", [])) != REASON_CODES:
        errs.append("adapter reason_codes mismatch with REASON_CODES")
    em_keys = {e.get("reason_code") for e in ap.get("error_mapping", []) if isinstance(e, dict)}
    if em_keys != set(REASON_CODES):
        errs.append("error_mapping does not cover all REASON_CODES")
    ctx_names = {f.get("name") for f in ap.get("context_fields", []) if isinstance(f, dict)}
    if not set(CTX_REQUIRED).issubset(ctx_names):
        errs.append("adapter context_fields missing required context keys")

    return errs


# ---------------------------------------------------------------------------
# 测试套件
# ---------------------------------------------------------------------------

class TestFailure(Exception):
    pass


def _expect(cond, msg):
    if not cond:
        raise TestFailure(msg)


def _denied(res, expected_code=None):
    _expect(isinstance(res, dict) and set(res.keys()) == {"allow", "code"}, "bad result shape: %r" % (res,))
    _expect(type(res["allow"]) is bool and res["allow"] is False, "expected deny, got %r" % (res,))
    _expect(res["code"] in REASON_CODES, "reason code not in fixed enum: %r" % (res,))
    if expected_code is not None:
        _expect(res["code"] == expected_code, "expected code %s got %s" % (expected_code, res["code"]))


def _allowed(res):
    _expect(isinstance(res, dict) and set(res.keys()) == {"allow", "code"}, "bad result shape")
    _expect(res["allow"] is True and res["code"] == "ALLOW", "expected allow, got %r" % (res,))


def _load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_suite(ws_root=None, out_dir=None):
    ws_root = Path(ws_root) if ws_root else DEFAULT_WS
    out_dir = Path(out_dir) if out_dir else HERE
    cache = {}

    def get_matrix():
        if "m" not in cache:
            cache["m"] = json.loads((out_dir / MATRIX_FILENAME).read_text(encoding="utf-8"))
        return cache["m"]

    def t01_top_schema():
        m = get_matrix()
        _expect(m["doc_no"] == "DF-ENG-20261231-WORKBUDDY-02" and m["uid"] == "UID-HY4-20261231-04", "doc id")
        _expect(m["metadata"]["fingerprint_convention"] == "B" and m["metadata"]["self_fingerprint_declared"] is False, "口径B")
        errs = validate_matrix(m, ws_root)
        _expect(not errs, "validate_matrix errors: " + "; ".join(errs[:8]))

    def t02_grid_completeness():
        m = get_matrix()
        coords = {(c["tier"], c["mechanism"], c["dimension"]) for c in m["matrix"]}
        _expect(len(m["matrix"]) == 120 and len(coords) == 120, "120 cells expected")
        _expect(all(c["status"] in FOUR_STATES for c in m["matrix"]), "four-state enum")
        classes = {c["source_class"] for c in m["matrix"]}
        _expect(set(SOURCE_CLASSES).issubset(classes), "all 4 source classes represented: %r" % classes)

    def t03_anchors_exist_and_match():
        m = get_matrix()
        mb = m["mirror_blobs"]
        cnt = 0
        pools = [c["evidence"] for c in m["matrix"]] + [r["evidence"] for r in m["red_lines"]] + [t["evidence"] for t in m["tier_definitions"]]
        for pool in pools:
            for a in pool:
                errs = validate_anchor(a, ws_root, mb)
                _expect(not errs, "; ".join(errs))
                cnt += 1
        _expect(cnt > 250, "expected rich anchor coverage, got %d" % cnt)

    def t04_self_rule_reject_proposal_verified():
        base = get_matrix()
        m1 = copy.deepcopy(base)
        target = next(c for c in m1["matrix"] if c["source_class"] != "PROPOSAL")
        target["source_class"] = "PROPOSAL"  # 但保留 VERIFIED / NOT_FOUND 等
        target["status"] = "VERIFIED"
        _expect(len(validate_matrix(m1, ws_root)) > 0, "must reject PROPOSAL marked VERIFIED")
        m2 = copy.deepcopy(base)
        m2["tier_definitions"][0]["status"] = "VERIFIED"
        _expect(len(validate_matrix(m2, ws_root)) > 0, "must reject tier_def marked VERIFIED")
        m3 = copy.deepcopy(base)
        m3["tier_definitions"][0]["canonical_naming_status"] = "VERIFIED"
        _expect(len(validate_matrix(m3, ws_root)) > 0, "must reject canonical_naming_status VERIFIED")

    def t05_self_rule_reject_candidate_as_canonical():
        base = get_matrix()
        m1 = copy.deepcopy(base)
        m1["tier_definitions"][0]["source_class"] = "CANONICAL_TEXT"
        m1["tier_definitions"][0]["status"] = "VERIFIED"
        _expect(any(validate_matrix(m1, ws_root)), "candidate tier as CANONICAL_TEXT must fail")
        m2 = copy.deepcopy(base)
        c = next(c for c in m2["matrix"] if c["source_class"] == "MIRROR_CODE")
        c["source_class"] = "CANONICAL_TEXT"  # 保留其镜像代码锚点，无正本锚点
        _expect(any("CANONICAL_TEXT lacks canonical" in e for e in validate_matrix(m2, ws_root)), "CANONICAL_TEXT without canonical anchor must fail")
        m3 = copy.deepcopy(base)
        m3["matrix"][0]["canonical_naming_asserted"] = True
        _expect(any("canonical naming" in e for e in validate_matrix(m3, ws_root)), "canonical_naming_asserted flag must fail")

    def t06_self_rule_reject_bad_anchors_and_traversal():
        base = get_matrix()
        ws_p = Path(ws_root)
        for mut in ("missing_file", "bad_line", "bad_expect", "traversal"):
            m = copy.deepcopy(base)
            a = m["matrix"][0]["evidence"][0]
            if mut == "missing_file":
                a["file"] = "out/does_not_exist_p3_file.md"
            elif mut == "bad_line":
                a["start"], a["end"] = 999999, 1000001
            elif mut == "bad_expect":
                a["expect"] = "NONEXISTENT_EXPECT_SENTINEL_XYZ_999"
            else:
                a["file"] = "../outside_ws_forbidden.md"
            errs = validate_matrix(m, ws_root)
            _expect(len(errs) > 0, "anchor mutation %s not caught" % mut)

    def t07_mirror_blob_integrity_and_rule():
        base = get_matrix()
        m = copy.deepcopy(base)
        # 篡改 mirror 锚点文件记录的 blob sha1
        some_mirror = next(iter(m["mirror_blobs"]))
        m["mirror_blobs"][some_mirror]["blob_sha1"] = "0" * 40
        _expect(any("blob sha1 mismatch" in e for e in validate_matrix(m, ws_root)), "tampered blob sha1 must fail")
        # MIRROR_CODE 但只引用 GOVERNANCE 本地文件
        m2 = copy.deepcopy(base)
        c = next(c for c in m2["matrix"] if c["source_class"] == "MIRROR_CODE")
        c["evidence"] = [{"file": "GOVERNANCE/panel_prod_ref/server.js", "start": 18, "end": 18, "expect": "127.0.0.1"}]
        _expect(any("MIRROR_CODE lacks" in e for e in validate_matrix(m2, ws_root)), "MIRROR_CODE without mirror anchor must fail")

    def t08_red_lines_and_adapter_spec():
        m = get_matrix()
        rl_ids = {r["id"] for r in m["red_lines"]}
        _expect(len(rl_ids) >= 12 and len(rl_ids) == len(m["red_lines"]), "red lines >=12 unique")
        for c in m["matrix"]:
            _expect(all(r in rl_ids for r in c["red_lines"]), "dangling red line ref")
        ap = m["adapter_proposal"]
        _expect(ap["audit_mapping"]["field_order"] == AUDIT_FIELD_ORDER, "audit field order")
        _expect(set(ap["reason_codes"]) == set(REASON_CODES), "reason codes sync")

    def t09_main_doc_and_w6_gate():
        md_path = out_dir / MD_FILENAME
        _expect(md_path.is_file(), "main md missing")
        raw = md_path.read_bytes()
        text = raw.decode("utf-8")
        _expect(b"\r\n" not in raw, "main md must use LF newlines")
        for token in ("workbuddy-hy4", "p3-4-auth-align", "委派", "UID-HY4-20261231-04",
                      "DF-ENG-20261231-WORKBUDDY-02", "5622ad45-858a-42b6-9795-44485d081c52",
                      "口径 B", "候裁不代批", "NOT_FOUND"):
            _expect(token in text, "main md missing token: %s" % token)
        _expect(not re.search(r"sha256:[0-9a-fA-F]{64}", text), "main md must not contain self sha256 declaration (R-4)")
        # 用 W6 既有门禁 validate() 在内存中实检主文档（只读，不写文件）
        w6 = _load_module(ws_root / "GOVERNANCE/release_gate/pre_commit_gate.py", "w6_gate_ref")
        rep = w6.validate(md_path.name, raw, text)
        _expect(not rep.failed, "W6 pre_commit_gate FAIL items: " + repr(rep.failed))
        _expect(rep.status_of("凭据扫描") == "PASS" and rep.status_of("六要素署名") == "PASS", "W6 key checks")

    def t10_canonical_l0_l3_live_recount():
        m = get_matrix()
        sc = m["canonical_check"]["search_counts"]
        for rel in CANONICAL_FILES:
            txt = (ws_root / rel).read_text(encoding="utf-8")
            c_l = len(re.findall(r"\bL[0-3]\b", txt))
            c_s = txt.count("四档")
            c_d = txt.count("档位")
            _expect(c_l == 0 and c_s == 0 and c_d == 0, "L0-L3 unexpectedly found in %s" % rel)
            key = Path(rel).name
            rec = sc[key]
            _expect(rec["regex_L0_L3"] == c_l and rec["四档"] == c_s and rec["档位"] == c_d, "recorded search counts stale")
        # 确认正本检索有效性正对照：润色版 Panel 两级明文存在，且 perm.py 四级权限术语在正本 0 命中
        pol = (ws_root / CANONICAL_FILES[1]).read_text(encoding="utf-8")
        _expect("公开只读层/令牌控制台层两级访问" in pol, "positive control failed")
        for term in ("只读—执行", "管理—审计", "四级权限", "认证流程专章"):
            for rel in CANONICAL_FILES:
                _expect(term not in (ws_root / rel).read_text(encoding="utf-8"), "term %s found in canonical?" % term)

    # ---------------- decide_auth 不变量测试 ----------------

    def _l1_ctx(**kw):
        base = make_context(
            authn_type="hmac_sha3_512_envelope", principal_id="seat-a",
            scope=["control:step"], timestamp_skew=0, nonce_seen=False,
            nonce="abcdef0123456789abcdef0123456789", hmac_verified=True,
            transport={"mode": "loopback_http", "origin_direct": False},
            tier_label="L1",
        )
        base.update(kw)
        return base

    def _l2_ctx(**kw):
        base = make_context(
            authn_type="hmac_sha3_512_envelope", principal_id="user-or-seat-b",
            scope=["control:step", "mailbox:read"], timestamp_skew=5, nonce_seen=False,
            nonce="fedcba9876543210fedcba9876543210", hmac_verified=True,
            mfa_verified=True, mfa_method="totp", mfa_age_sec=20,
            transport={"mode": "cf_access_https", "origin_direct": False},
            tier_label="L2",
        )
        base.update(kw)
        return base

    def _l3_ctx(**kw):
        base = make_context(
            authn_type="cf_access_jwt", principal_id="admin-seat-c",
            scope=["admin:manage", "audit:read"], timestamp_skew=2, nonce_seen=False,
            nonce="11223344556677889900aabbccddeeff", hmac_verified=False,
            mfa_verified=True, mfa_method="webauthn", mfa_age_sec=30,
            transport={"mode": "cf_access_https", "origin_direct": False},
            approval_ref="PA-2026-0001", tier_label="L3",
        )
        base.update(kw)
        return base

    def t11_positive_baselines():
        _allowed(decide_auth(make_context(), make_policy("L0")))
        _allowed(decide_auth(_l1_ctx(), make_policy("L1")))
        _allowed(decide_auth(_l2_ctx(), make_policy("L2")))
        _allowed(decide_auth(_l3_ctx(), make_policy("L3")))
        # L2 的 JWT + WebAuthn 路线（require_hmac=False）
        _allowed(decide_auth(_l2_ctx(authn_type="cf_access_jwt", hmac_verified=False, mfa_method="webauthn", transport={"mode": "cf_access_https", "origin_direct": False}), make_policy("L2")))

    def t12_inv1_cache_hit_mfa():
        # ① 缓存命中且策略要求 MFA 时不得放行
        for tier, ctx_fn in (("L2", _l2_ctx), ("L3", _l3_ctx)):
            pol = make_policy(tier)
            ctx = ctx_fn(cache_hit=True)
            _denied(decide_auth(ctx, pol), "CACHE_HIT_MFA_RECHECK_REQUIRED")
        # 即使 require_mfa 由 True 改 False，受保护写端点缓存命中仍拒绝
        pol = make_policy("L2", require_mfa=False)
        _denied(decide_auth(_l2_ctx(cache_hit=True), pol), "CACHE_HIT_PROTECTED_RECHECK_REQUIRED")
        # L0 纯匿名只读缓存命中允许（仍须过 scope/其他检查）
        _allowed(decide_auth(make_context(cache_hit=True), make_policy("L0")))

    def t13_inv2_scope_denied():
        # ② 越权 scope 一律拒绝（含 perm.py 式 audit 想压 manage 的非线性防护）
        ctx = _l1_ctx(scope=["public:read"])
        _denied(decide_auth(ctx, make_policy("L1")), "SCOPE_INSUFFICIENT")
        ctx2 = _l3_ctx(scope=["audit:read"], approval_ref="PA-2026-0001")
        _denied(decide_auth(ctx2, make_policy("L3")), "SCOPE_INSUFFICIENT")  # audit:read 不蕴含 admin:manage
        # 显式 scope_grants 配置后只在配置范围内授予
        pol = make_policy("L1", scope_grants={"repo:push": ["control:step"]})
        _denied(decide_auth(_l1_ctx(scope=["public:read"]), pol), "SCOPE_INSUFFICIENT")
        _allowed(decide_auth(_l1_ctx(scope=["repo:push"]), pol))

    def t14_inv3_clock_skew():
        # ③ 时钟偏差超窗一律拒绝（正负超界均拒；NaN/inf/bool 非数值拒）
        pol = make_policy("L1", max_clock_skew_sec=60)
        _allowed(decide_auth(_l1_ctx(timestamp_skew=60), pol))
        _allowed(decide_auth(_l1_ctx(timestamp_skew=-60), pol))
        _denied(decide_auth(_l1_ctx(timestamp_skew=61), pol), "CLOCK_SKEW_EXCEEDED")
        _denied(decide_auth(_l1_ctx(timestamp_skew=-61), pol), "CLOCK_SKEW_EXCEEDED")
        for bad in (float("nan"), float("inf"), -float("inf"), True, "10", None):
            _denied(decide_auth(_l1_ctx(timestamp_skew=bad), pol), "CLOCK_SKEW_EXCEEDED")
        # 即便 L0 匿名只读策略，超窗也拒
        _denied(decide_auth(make_context(timestamp_skew=999), make_policy("L0")), "CLOCK_SKEW_EXCEEDED")

    def t15_inv4_nonce_replay():
        # ④ nonce 重放一律拒绝（不论策略 require_nonce 开关与档位）
        for pol, ctx in (
            (make_policy("L0"), make_context(nonce_seen=True)),
            (make_policy("L1"), _l1_ctx(nonce_seen=True)),
            (make_policy("L2"), _l2_ctx(nonce_seen=True)),
            (make_policy("L3"), _l3_ctx(nonce_seen=True)),
        ):
            _denied(decide_auth(ctx, pol), "NONCE_REPLAYED")
        # require_nonce 策略缺 nonce 或非格式串拒绝
        _denied(decide_auth(_l1_ctx(nonce=None), make_policy("L1")), "NONCE_MISSING")
        _denied(decide_auth(_l1_ctx(nonce="ab"), make_policy("L1")), "NONCE_MISSING")
        # 非布尔 nonce_seen（字符串 "false"）fail-closed 拒绝
        _denied(decide_auth(_l1_ctx(nonce_seen="false"), make_policy("L1")), "MALFORMED_CONTEXT")

    def t16_inv5_l0_anonymous_write_denied():
        # ⑤ L0 匿名只读上下文不能通过写端点策略（即使伪造 scope / 伪造 tier_label）
        write_policies = [make_policy("L1"), make_policy("L2"), make_policy("L3")]
        for wp in write_policies:
            _denied(decide_auth(make_context(), wp))
            forged = make_context(scope=["control:step", "admin:manage", "release:approve"], tier_label="L3", approval_ref="PA-2026-0001")
            _denied(decide_auth(forged, wp), "ANONYMOUS_NOT_ALLOWED")
        # 即便策略本身误开 allow_anonymous=True 且 allowed_authn_types 含 none，L0 公开只读 scope 也过不了写 scope 检查
        misconfigured = make_policy("L1", allow_anonymous=True, allowed_authn_types=["none"], require_hmac=False)
        _denied(decide_auth(make_context(), misconfigured), "SCOPE_INSUFFICIENT")
        # L0 上下文去访问 require_mfa=True 的写策略同样拒绝
        _denied(decide_auth(make_context(), make_policy("L2")), "ANONYMOUS_NOT_ALLOWED")

    def t17_inv6_missing_and_unknown_fail_closed():
        # ⑥ 缺字段 / 未知枚举 fail-closed 拒绝
        base = _l2_ctx()
        pol = make_policy("L2")
        for field in CTX_REQUIRED:
            c = copy.deepcopy(base)
            del c[field]
            _denied(decide_auth(c, pol))
        for field in POLICY_REQUIRED:
            p = copy.deepcopy(pol)
            del p[field]
            _denied(decide_auth(copy.deepcopy(base), p))
        bad_ctx_cases = [
            _l2_ctx(authn_type="magic-sso"),
            _l2_ctx(mfa_method="sms", mfa_verified=True),
            _l2_ctx(scope=["unknown:write"]),
            _l2_ctx(transport={"mode": "carrier_pigeon", "origin_direct": False}),
            _l2_ctx(transport={"mode": "cf_access_https", "origin_direct": "no"}),
            _l2_ctx(cache_hit="false"),
            _l2_ctx(mfa_verified=1),  # 严格 bool，拒绝整数 1
            _l2_ctx(hmac_verified="true"),
            _l2_ctx(principal_id="bad principal with spaces"),
            _l2_ctx(transport="not-a-dict"),
        ]
        for c in bad_ctx_cases:
            _denied(decide_auth(c, pol))
        # 策略含 sms 或未知认证枚举 -> INVALID_POLICY
        _denied(decide_auth(base, make_policy("L2", allowed_mfa_methods=["sms"])), "INVALID_POLICY")
        _denied(decide_auth(base, make_policy("L2", allowed_authn_types=["none"])), "AUTHN_TYPE_NOT_ALLOWED")
        # 非 dict 输入与引发内部错误的怪异对象也不抛异常且拒绝
        for junk in (None, [], "x", 42, object()):
            _denied(decide_auth(junk, pol))

    def t18_inv7_hmac_mfa_not_substitutable():
        # ⑦ HMAC 与 MFA 因子不可互相替代
        # 7a. 只有 HMAC（签名真）不能过 require_mfa 策略（即使 authn_type 声称 hmac）
        c_hmac_only = _l2_ctx(mfa_verified=False, mfa_method=None, mfa_age_sec=None)
        _denied(decide_auth(c_hmac_only, make_policy("L2")), "MFA_REQUIRED")
        # 7b. 只有 MFA（或 JWT 会话）不能过 require_hmac=True 策略
        c_mfa_only = _l2_ctx(authn_type="cf_access_jwt", hmac_verified=False)
        pol_need_hmac = make_policy("L2", require_hmac=True)
        _denied(decide_auth(c_mfa_only, pol_need_hmac), "HMAC_REQUIRED_MFA_NOT_SUBSTITUTE")
        # 7c. authn_type 声称 HMAC 但 hmac_verified=False，即便 mfa_verified=True 也拒
        c_fake_hmac = _l2_ctx(authn_type="hmac_sha256_token", hmac_verified=False, mfa_verified=True)
        _denied(decide_auth(c_fake_hmac, make_policy("L2")), "HMAC_SIGNATURE_UNVERIFIED")
        # 7d. 双向同时要求时：HMAC 真 + MFA 假 拒；MFA 真 + HMAC 假 拒；两者皆真放行
        strict = make_policy("L2", require_hmac=True, require_mfa=True)
        _denied(decide_auth(_l2_ctx(hmac_verified=True, mfa_verified=False, mfa_method=None), strict), "MFA_REQUIRED")
        _denied(decide_auth(_l2_ctx(hmac_verified=False, mfa_verified=True), strict), "HMAC_SIGNATURE_UNVERIFIED")
        _allowed(decide_auth(_l2_ctx(hmac_verified=True, mfa_verified=True), strict))

    def t19_inv8_output_shape_no_echo_determinism():
        # ⑧ 判定结果只输出布尔与原因码，绝不回显密钥/token 值；纯函数不改输入
        canary = "CANARY_SECRET_DO_NOT_ECHO_9f8e7d6c5b4a"
        pol = make_policy("L2")
        ctx = _l2_ctx(
            principal_id=canary,  # 触发 INVALID_PRINCIPAL 的携带金丝雀字符串
            nonce=canary,
            approval_ref=canary,
            extra_token_field=canary,
            transport={"mode": "bad-mode-" + canary, "origin_direct": False},
        )
        snap_c, snap_p = copy.deepcopy(ctx), copy.deepcopy(pol)
        r1 = decide_auth(ctx, pol)
        r2 = decide_auth(ctx, pol)
        _expect(r1 == r2, "decide_auth must be deterministic")
        _expect(ctx == snap_c and pol == snap_p, "decide_auth must not mutate inputs")
        _expect(set(r1.keys()) == {"allow", "code"} and type(r1["allow"]) is bool, "only bool+code")
        _expect(r1["code"] in REASON_CODES and canary not in json.dumps(r1), "no secret canary echo")
        # 遍历所有 REASON_CODES 映射表，确保外部映射本身也不拼接用户输入
        for code in REASON_CODES:
            _expect(isinstance(ERROR_MAP[code]["http_status"], int), "http status int")

    def t20_stepup_transport_approval_rules():
        # step-up 新鲜度：超 max_mfa_age_sec 拒绝
        _denied(decide_auth(_l2_ctx(mfa_age_sec=301), make_policy("L2")), "MFA_STEPUP_STALE")
        _denied(decide_auth(_l2_ctx(mfa_age_sec=None), make_policy("L2")), "MFA_STEPUP_STALE")
        # 源站直连绕过 CF 拒绝（L1/L2 默认 deny_origin_direct=True）
        _denied(decide_auth(_l2_ctx(transport={"mode": "cf_access_https", "origin_direct": True}), make_policy("L2")), "ORIGIN_DIRECT_FORBIDDEN")
        pol_l1_tm = make_policy("L1", allowed_transport_modes=["loopback_http", "ssh_tunnel"])
        _denied(decide_auth(_l1_ctx(transport={"mode": "direct_https", "origin_direct": False}), pol_l1_tm), "TRANSPORT_MODE_NOT_ALLOWED")
        # require_cf_access=True 时非 cf_access_https 拒绝（负例显式改用 ssh_tunnel 通道）
        pol_cf = make_policy("L2", require_cf_access=True)
        _denied(decide_auth(_l2_ctx(transport={"mode": "ssh_tunnel", "origin_direct": False}), pol_cf), "CF_ACCESS_REQUIRED")
        _allowed(decide_auth(_l2_ctx(transport={"mode": "cf_access_https", "origin_direct": False}), pol_cf))
        # L3 审批链引用必填
        _denied(decide_auth(_l3_ctx(approval_ref=None), make_policy("L3")), "APPROVAL_REQUIRED")
        _denied(decide_auth(_l3_ctx(approval_ref="x"), make_policy("L3")), "APPROVAL_REQUIRED")
        # 回环绑定 transport 绝不替代认证因子：L1 用 loopback_http 仍要求 HMAC 签名验证通过
        _denied(decide_auth(_l1_ctx(hmac_verified=False), make_policy("L1")), "HMAC_SIGNATURE_UNVERIFIED")

    def t21_secret_scan_directory():
        # 凭据模式自查：正则阈值匹配与裸前缀子串双重检查均为 0（前缀拆分拼接防自命中）
        prefixes = ["s" + "k-", "a" + "rk-", "sc" + "tp", "AK" + "LT", "pTy" + "w"]
        regexes = [
            re.compile(prefixes[0] + r"[A-Za-z0-9]{12,}"),
            re.compile(prefixes[1] + r"[A-Za-z0-9]{12,}"),
            re.compile(prefixes[2] + r"[A-Za-z0-9]{8,}"),
            re.compile(prefixes[3] + r"[A-Za-z0-9]{12,}"),
            re.compile(prefixes[4] + r"[A-Za-z0-9]{8,}"),
        ]
        pk_frag = "-----BEGIN "
        hits = []
        for p in sorted(Path(out_dir).iterdir()):
            if p.is_file() and p.suffix in (".md", ".json", ".py", ".txt"):
                txt = p.read_text(encoding="utf-8", errors="replace")
                for pr in prefixes:
                    if pr in txt:
                        hits.append("%s:literal" % p.name)
                for rx in regexes:
                    if rx.search(txt):
                        hits.append("%s:regex" % p.name)
                if pk_frag + "PRIVATE KEY" in txt or pk_frag + "RSA " in txt:
                    hits.append("%s:pem" % p.name)
        _expect(not hits, "credential pattern hits: " + repr(hits))
        print("    secret_pattern_hits=0 (regex+literal+pem, prefixes split-constructed)")

    tests = [
        ("T01 矩阵顶层 schema / 六要素元数据 / 口径B / 全量治理校验", t01_top_schema),
        ("T02 4档×3机制×10维度=120格完备且含四类来源", t02_grid_completeness),
        ("T03 全部证据锚点文件存在、行号在界内、expect子串吻合", t03_anchors_exist_and_match),
        ("T04 自指治理负例：提案或候选档位标 VERIFIED 必被拒", t04_self_rule_reject_proposal_verified),
        ("T05 自指治理负例：候选分层冒充 CANONICAL_TEXT 必被拒", t05_self_rule_reject_candidate_as_canonical),
        ("T06 自指治理负例：文件不存在/越界/子串不符/路径穿越锚点必被拒", t06_self_rule_reject_bad_anchors_and_traversal),
        ("T07 镜像 git blob SHA-1 完整性及 MIRROR_CODE 来源锚点约束", t07_mirror_blob_integrity_and_rule),
        ("T08 红线清单完备性与适配提案字段序/错误码同步", t08_red_lines_and_adapter_spec),
        ("T09 主文档 LF/六要素/口径B 且通过 W6 pre_commit_gate 实测", t09_main_doc_and_w6_gate),
        ("T10 现场重算正本 L0–L3 检索 0 命中及四级权限术语非正本核验", t10_canonical_l0_l3_live_recount),
        ("T11 候选判定器 L0/L1/L2/L3 正例基线放行", t11_positive_baselines),
        ("T12 不变量①：缓存命中且要求 MFA 必拒（含受保护写缓存拒）", t12_inv1_cache_hit_mfa),
        ("T13 不变量②：越权 scope 与非线性权限序一律拒", t13_inv2_scope_denied),
        ("T14 不变量③：时钟偏差超窗一律拒（含边界与非法值）", t14_inv3_clock_skew),
        ("T15 不变量④：nonce 重放一律拒且缺失格式 fail-closed", t15_inv4_nonce_replay),
        ("T16 不变量⑤：L0 匿名只读上下文（含伪造 scope）过不了写策略", t16_inv5_l0_anonymous_write_denied),
        ("T17 不变量⑥：缺字段/未知枚举/sms/非严格布尔一律 fail-closed", t17_inv6_missing_and_unknown_fail_closed),
        ("T18 不变量⑦：HMAC 与 MFA 因子双向不可互相替代", t18_inv7_hmac_mfa_not_substitutable),
        ("T19 不变量⑧：结果仅布尔+固定原因码、零回显金丝雀、纯函数确定性", t19_inv8_output_shape_no_echo_determinism),
        ("T20 策略扩展：step-up 新鲜度/源站禁直连/CF 强制/审批链引用", t20_stepup_transport_approval_rules),
        ("T21 交付目录凭据模式（五前缀拆分构造）正则与裸子串命中均为 0", t21_secret_scan_directory),
    ]
    results = []
    print("== P3-4 verify_auth_alignment offline suite ==")
    print("stdlib-only, network=disabled-by-design (no socket/urllib/subprocess imported), ws_root=%s" % ws_root)
    for name, fn in tests:
        try:
            fn()
            results.append(True)
            print("[PASS] %s" % name)
        except Exception as exc:
            results.append(False)
            print("[FAIL] %s -- %s: %s" % (name, type(exc).__name__, exc))
    passed = sum(1 for x in results if x)
    failed = len(results) - passed
    print("TOTAL pass=%d fail=%d" % (passed, failed))
    print("OVERALL=%s" % ("PASS" if failed == 0 and passed >= 14 else "FAIL"))
    return 0 if (failed == 0 and passed >= 14) else 1


def main(argv):
    ws_root = Path(argv[1]) if len(argv) > 1 else DEFAULT_WS
    return run_suite(ws_root=ws_root, out_dir=HERE)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
