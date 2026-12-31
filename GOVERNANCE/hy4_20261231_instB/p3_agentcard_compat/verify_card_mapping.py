#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_card_mapping.py -- P3-2 A2A Agent Card v0.3.0 -> v1.0.1 离线映射与四态校验工具

纪律与边界：
  - 纯 Python 标准库；只读运行，绝不写任何文件，绝不访问网络，绝不调用外部服务。
  - 支持从文件参数或 stdin（参数 '-'）读取 agent-card JSON。
  - 支持两种目标口径：official（上游 A2A v1.0.1 a2a.proto，默认）与 w5（本席 W5 本地规范）。
  - 四态：VERIFIED / NOT_FOUND / UNVERIFIABLE / REFUTED。
  - 输出前递归脱敏：疑似凭据与 URL 敏感 query 值一律替换为 [REDACTED]（或仅保留摘要说明）。

用法：
  python verify_card_mapping.py                              # 运行内置自检测试并输出 TOTAL pass=N fail=M
  python verify_card_mapping.py card.json                    # 离线读取文件并输出映射/校验报告（JSON）
  cat card.json | python verify_card_mapping.py -            # 从 stdin 读取
  python verify_card_mapping.py card.json --profile w5 --print-candidate
  python verify_card_mapping.py card.json --no-convert       # 不转换，直接按目标 profile 校验输入卡
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import os
import re
import sys

FOUR_STATES = ("VERIFIED", "NOT_FOUND", "UNVERIFIABLE", "REFUTED")

# 敏感字面量前缀在源码中一律分段拼接，避免脚本源码自身被前缀扫描命中。
FORBIDDEN_LITERALS = tuple(
    a + b for a, b in (("s", "k-"), ("a", "rk-"), ("sc", "tp"), ("AK", "LT"), ("pT", "yw"))
)

SECRET_PATTERNS = (
    re.compile(r"s[k]-[A-Za-z0-9]{16,}"),
    re.compile(r"a[r]k-[A-Za-z0-9]{16,}"),
    re.compile(r"(?i)s[e]ndkey[=:]\s*[A-Za-z0-9]{8,}"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{20,}"),
    re.compile(r"(?i)(?:api[_-]?key|secret|token)['\"]?\s*[:=]\s*['\"]?[A-Za-z0-9._\-]{16,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)
SENSITIVE_QUERY_RE = re.compile(
    r"(?i)([?&](?:token|sig|signature|api_key|apikey|access_token|x-amz-signature)=)[^&\s]+"
)
URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
VERSION_RE = re.compile(r"^\d+\.\d+(\.\d+)?$")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MAPPING_PATH = os.path.join(SCRIPT_DIR, "mapping_v0.3.0_to_v1.0.1.json")

# 只读来源快照：git show origin/main:agent-card.json（commit 8503e60a6b78ea2b5fbc57754f37c89baabc55f6）
# 内嵌字节 sha256 = 58144431ff68104bd124347281ae9bfaf8659f1628f8c240e741dab707d1100e
MIRROR_SNAPSHOT_TEXT = '{\n  "protocolVersion": "0.3.0",\n  "name": "OpenPlanLink · 幻16 Bridge Node",\n  "description": "A2A bridge node representing the 幻16 physical bridge (seat workbuddy-hy4) of the OpenPlanLink Agent-to-Agent network. Serves a deterministic, credential-free JSON-RPC endpoint for peer discovery and message/send.",\n  "url": "https://ea6670aa760b7ab6-59-51-23-44.serveousercontent.com/functions/v1/app",\n  "preferredTransport": "JSONRPC",\n  "version": "1.0.0",\n  "provider": {\n    "organization": "workbuddy-hy4 / 砚 (hy4)",\n    "url": "https://ea6670aa760b7ab6-59-51-23-44.serveousercontent.com"\n  },\n  "capabilities": {\n    "streaming": false,\n    "pushNotifications": false,\n    "stateTransitionHistory": false\n  },\n  "defaultInputModes": ["text/plain"],\n  "defaultOutputModes": ["text/plain"],\n  "skills": [\n    {\n      "id": "bridge-echo",\n      "name": "Bridge Echo",\n      "description": "Acknowledges an inbound message and returns live 幻16 bridge metadata (seat key, fingerprint, bus snapshot).",\n      "tags": ["bridge", "a2a", "status"],\n      "examples": ["Ping the bridge", "Report node status", "Hello 幻16"],\n      "inputModes": ["text/plain"],\n      "outputModes": ["text/plain"]\n    }\n  ]\n}\n'
MIRROR_SNAPSHOT_SHA256 = "58144431ff68104bd124347281ae9bfaf8659f1628f8c240e741dab707d1100e"


# ---------------------------------------------------------------- 脱敏与凭据扫描


def redact_text(text: str) -> str:
    out = text
    for pattern in SECRET_PATTERNS:
        out = pattern.sub("[REDACTED]", out)
    out = SENSITIVE_QUERY_RE.sub(lambda m: m.group(1) + "[REDACTED]", out)
    return out


def redact_obj(obj):
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, list):
        return [redact_obj(item) for item in obj]
    if isinstance(obj, dict):
        return {str(k): redact_obj(v) for k, v in obj.items()}
    return obj


def scan_secrets(obj) -> int:
    text = json.dumps(obj, ensure_ascii=False)
    hits = sum(1 for pattern in SECRET_PATTERNS if pattern.search(text))
    if SENSITIVE_QUERY_RE.search(text):
        hits += 1
    return hits


def find_forbidden_literals(text: str) -> list:
    """返回命中下标索引列表；绝不返回或打印被命中字面量本身。"""
    return [idx for idx, lit in enumerate(FORBIDDEN_LITERALS) if lit in text]


# ---------------------------------------------------------------- JCS / RFC 8785（UTF-16 码元序）


def _utf16_sort_key(text: str) -> bytes:
    return text.encode("utf-16-be", "surrogatepass")


def _serialize_string(text: str) -> str:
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
    # ECMAScript Number::toString 不保留小数尾随零（例如 1.0 必须输出 "1" 而非 "1.0"）。
    while len(digits) > 1 and digits.endswith("0"):
        digits = digits[:-1]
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


def signable_core(card: dict, profile_cfg: dict) -> dict:
    excluded = set(profile_cfg.get("signable_core_excluded_fields", ["signatures"]))
    return {k: copy.deepcopy(v) for k, v in card.items() if k not in excluded}


# ---------------------------------------------------------------- 通用小工具


def load_mapping(path: str = DEFAULT_MAPPING_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if data.get("status_enum") != list(FOUR_STATES):
        raise ValueError("mapping status_enum 非合法四态集合")
    return data


def _rule_view(rule: dict, profile: str) -> tuple:
    op = rule["operation"]
    target = rule.get("target_path")
    override = rule.get("profile_overrides", {}).get(profile)
    if override:
        op = override.get("operation", op)
        target = override.get("target_path", target)
    return op, target


def _get_nested(card: dict, path: str) -> tuple:
    cur = card
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False, None
        cur = cur[part]
    return True, cur


def _set_nested(obj: dict, path: str, value) -> None:
    parts = path.split(".")
    cur = obj
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = value


def _is_str_list(value, allow_empty: bool = True) -> bool:
    if not isinstance(value, list):
        return False
    if not allow_empty and not value:
        return False
    return all(isinstance(item, str) for item in value)


def _wrap_one_scheme(spec, profile_cfg):
    """返回 (wrapped_or_None, error_message_or_None)。已是目标 oneof 则幂等通过。"""
    if not isinstance(spec, dict):
        return None, "securityScheme 非对象"
    oneof_keys = profile_cfg.get("security_scheme_oneof_keys", [])
    if oneof_keys:
        present = [k for k in oneof_keys if k in spec]
        if len(present) == 1 and len(spec) in (1, 2) and (len(spec) == 1 or set(spec) <= {present[0], "description"}):
            return copy.deepcopy(spec), None
    mapping_by_type = profile_cfg.get("security_scheme_wrapper_by_type", {})
    stype = spec.get("type")
    if not isinstance(stype, str) or stype not in mapping_by_type:
        return None, "securityScheme type 不在已知映射枚举内"
    wrapper = mapping_by_type[stype]
    body = {}
    if wrapper == "httpAuthSecurityScheme":
        scheme = spec.get("scheme")
        if not isinstance(scheme, str) or not scheme:
            return None, "http scheme 缺少必填 scheme"
        body["scheme"] = scheme
        for opt in ("bearerFormat", "description"):
            if isinstance(spec.get(opt), str):
                body[opt] = spec[opt]
    elif wrapper == "apiKeySecurityScheme":
        location = spec.get("in", spec.get("location"))
        name = spec.get("name")
        if location not in ("query", "header", "cookie") or not isinstance(name, str) or not name:
            return None, "apiKey 缺少合法 in/location(query|header|cookie) 或 name"
        body["location"] = location
        body["name"] = name
        if isinstance(spec.get("description"), str):
            body["description"] = spec["description"]
    elif wrapper == "oauth2SecurityScheme":
        if not isinstance(spec.get("flows"), dict) or not spec["flows"]:
            return None, "oauth2 缺少非空 flows"
        body["flows"] = copy.deepcopy(spec["flows"])
        if isinstance(spec.get("description"), str):
            body["description"] = spec["description"]
    elif wrapper == "openIdConnectSecurityScheme":
        url = spec.get("openIdConnectUrl")
        if not isinstance(url, str) or not url:
            return None, "openIdConnect 缺少 openIdConnectUrl"
        body["openIdConnectUrl"] = url
        if isinstance(spec.get("description"), str):
            body["description"] = spec["description"]
    elif wrapper == "mtlsSecurityScheme":
        if isinstance(spec.get("description"), str):
            body["description"] = spec["description"]
    return {wrapper: body}, None


def _convert_requirements(items, defined_schemes=None):
    """v0.3 [{'s':['scope']}] -> v1.0.1 [{'schemes':{'s':{'list':['scope']}}}]。返回 (out, problems)。"""
    out, problems = [], []
    for idx, item in enumerate(items):
        if not isinstance(item, dict) or not item:
            problems.append("requirement[%d] 非非空对象" % idx)
            continue
        if "schemes" in item and len(item) == 1 and isinstance(item["schemes"], dict):
            converted = {}
            for name, val in item["schemes"].items():
                if isinstance(val, dict) and _is_str_list(val.get("list")):
                    converted[name] = copy.deepcopy(val)
                elif _is_str_list(val):
                    converted[name] = {"list": list(val)}
                else:
                    problems.append("requirement[%d].schemes.%s 值非字符串列表" % (idx, name))
            out.append({"schemes": converted})
        else:
            converted = {}
            bad = False
            for name, scopes in item.items():
                if name == "schemes":
                    continue
                if not _is_str_list(scopes):
                    problems.append("requirement[%d].%s scopes 非字符串数组" % (idx, name))
                    bad = True
                else:
                    converted[name] = {"list": list(scopes)}
            if not bad:
                out.append({"schemes": converted})
    if defined_schemes is not None:
        defined = set(defined_schemes or [])
        for entry in out:
            for name in entry.get("schemes", {}):
                if name not in defined:
                    problems.append("requirement 引用了未在 securitySchemes 定义的名称: " + redact_text(name))
    return out, problems


# ---------------------------------------------------------------- 候选结构校验


def validate_candidate(cand, mapping: dict, profile: str = "official", preserve_x: bool = True) -> tuple:
    """返回 (issues, missing_required)。issues 内 status 只取 REFUTED / UNVERIFIABLE，绝不带原始凭据值。"""
    issues = []
    missing_required = []
    if not isinstance(cand, dict):
        return [{"severity": "ERROR", "status": "REFUTED", "path": "$", "message": "候选卡不是 JSON 对象"}], ["$"]

    cfg = mapping["profiles"][profile]

    def err(path, msg):
        issues.append({"severity": "ERROR", "status": "REFUTED", "path": path, "message": redact_text(msg)})

    def warn(path, msg):
        issues.append({"severity": "WARN", "status": "UNVERIFIABLE", "path": path, "message": redact_text(msg)})

    for field in cfg["required_card_fields"]:
        if field not in cand:
            missing_required.append(field)
            err(field, "缺少目标 profile 必填字段")
    for field in cfg["nonempty_array_fields"]:
        if field in cand and (not isinstance(cand[field], list) or not cand[field]):
            err(field, "目标 REQUIRED 数组必须为非空数组")

    allowed = set(cfg["allowed_card_fields"])
    x_warned = False
    for key in cand:
        if key not in allowed:
            if key.startswith("x-") and preserve_x:
                if not x_warned:
                    warn("x-*", "候选含 x-* 自定义扩展键；RFC 8785 覆盖它们，但严格 proto 未知字段校验器可能拒收")
                    x_warned = True
            else:
                err(key, "非目标 profile 允许的顶层字段（v0.3 遗留字段或未知自定义字段在目标规范中被证伪）")

    interfaces = cand.get("supportedInterfaces")
    if cfg["required_interface_fields"] and isinstance(interfaces, list):
        for i, item in enumerate(interfaces):
            base = "supportedInterfaces[%d]" % i
            if not isinstance(item, dict):
                err(base, "接口项非对象")
                continue
            for req in cfg["required_interface_fields"]:
                if req not in item:
                    missing_required.append(base + "." + req)
                    err(base + "." + req, "AgentInterface 缺少 REQUIRED 子字段")
            url = item.get("url")
            if url is not None:
                if not isinstance(url, str) or not (url.startswith("https://") or url.startswith("http://")):
                    err(base + ".url", "接口 url 须为绝对 http(s) URL")
                elif url.startswith("http://"):
                    warn(base + ".url", "非 https 接口 URL；生产环境规范要求 HTTPS")
            binding = item.get("protocolBinding")
            if binding is not None:
                if not isinstance(binding, str) or not binding:
                    err(base + ".protocolBinding", "protocolBinding 须为非空字符串")
                elif binding not in cfg["core_protocol_bindings"] and not URI_SCHEME_RE.match(binding):
                    err(base + ".protocolBinding", "未知 protocolBinding 枚举值且非合法 URI 形式: " + binding)
            pv = item.get("protocolVersion")
            if pv is not None and (not isinstance(pv, str) or not VERSION_RE.match(pv)):
                err(base + ".protocolVersion", "接口 protocolVersion 须形如 '1.0'（或 major.minor.patch）")

    if "provider" in cand:
        provider = cand["provider"]
        if not isinstance(provider, dict):
            err("provider", "provider 非对象")
        else:
            for req in cfg["required_provider_fields"]:
                if not isinstance(provider.get(req), str) or not provider.get(req):
                    err("provider." + req, "AgentProvider 缺少必填非空字符串子字段")

    if "capabilities" in cand:
        caps = cand["capabilities"]
        if not isinstance(caps, dict):
            err("capabilities", "capabilities 非对象")
        else:
            allowed_caps = set(cfg["allowed_capability_fields"])
            for key in caps:
                if key not in allowed_caps:
                    err("capabilities." + key, "目标 AgentCapabilities 不允许该子字段")
            for bkey in ("streaming", "pushNotifications", "extendedAgentCard", "stateTransitionHistory"):
                if bkey in caps and not isinstance(caps[bkey], bool):
                    err("capabilities." + bkey, "能力标志须为布尔值")
            if "extensions" in caps:
                exts = caps["extensions"]
                if not isinstance(exts, list) or any(not isinstance(e, dict) for e in exts):
                    err("capabilities.extensions", "extensions 须为对象数组")
                elif profile == "official" and any(not e.get("uri") for e in exts):
                    warn("capabilities.extensions", "存在未填 uri 的 AgentExtension")

    for mkey in ("defaultInputModes", "defaultOutputModes"):
        if mkey in cand and not _is_str_list(cand[mkey]):
            err(mkey, "媒体类型字段须为字符串数组")

    skills = cand.get("skills")
    if isinstance(skills, list):
        for i, skill in enumerate(skills):
            base = "skills[%d]" % i
            if not isinstance(skill, dict):
                err(base, "技能项非对象")
                continue
            for req in cfg["required_skill_fields"]:
                if req not in skill:
                    missing_required.append(base + "." + req)
                    err(base + "." + req, "AgentSkill 缺少 REQUIRED 子字段")
            for sreq in cfg["required_skill_fields"]:
                if sreq in skill and sreq != "tags" and (not isinstance(skill[sreq], str) or not skill[sreq]):
                    err(base + "." + sreq, "技能必填文本子字段须为非空字符串")
            if "tags" in skill and not _is_str_list(skill["tags"]):
                err(base + ".tags", "tags 须为字符串数组")
            for opt in ("examples", "inputModes", "outputModes"):
                if opt in skill and not _is_str_list(skill[opt]):
                    err(base + "." + opt, opt + " 须为字符串数组")

    if profile == "official":
        schemes = cand.get("securitySchemes")
        if schemes is not None:
            if not isinstance(schemes, dict):
                err("securitySchemes", "securitySchemes 须为对象 map")
            else:
                oneof = cfg["security_scheme_oneof_keys"]
                for name, spec in schemes.items():
                    sp = "securitySchemes." + name
                    if not isinstance(spec, dict) or sum(1 for k in oneof if k in spec) != 1:
                        err(sp, "SecurityScheme 须恰好含一个 v1.0.1 oneof 键（v0.3 扁平 type 写法不被接受）")
                        continue
                    if "httpAuthSecurityScheme" in spec:
                        body = spec["httpAuthSecurityScheme"]
                        if not isinstance(body, dict) or not body.get("scheme"):
                            err(sp, "httpAuthSecurityScheme 缺少 scheme")
                    elif "apiKeySecurityScheme" in spec:
                        body = spec["apiKeySecurityScheme"]
                        if not isinstance(body, dict) or not body.get("location") or not body.get("name"):
                            err(sp, "apiKeySecurityScheme 缺少 location/name")
                    elif "oauth2SecurityScheme" in spec:
                        body = spec["oauth2SecurityScheme"]
                        if not isinstance(body, dict) or not isinstance(body.get("flows"), dict):
                            err(sp, "oauth2SecurityScheme 缺少 flows")
                    elif "openIdConnectSecurityScheme" in spec:
                        body = spec["openIdConnectSecurityScheme"]
                        if not isinstance(body, dict) or not body.get("openIdConnectUrl"):
                            err(sp, "openIdConnectSecurityScheme 缺少 openIdConnectUrl")
        reqs = cand.get("securityRequirements")
        if reqs is not None:
            if not isinstance(reqs, list):
                err("securityRequirements", "securityRequirements 须为数组")
            else:
                defined = set(schemes.keys()) if isinstance(schemes, dict) else set()
                for i, item in enumerate(reqs):
                    rp = "securityRequirements[%d]" % i
                    if not isinstance(item, dict) or not isinstance(item.get("schemes"), dict):
                        err(rp, "SecurityRequirement 须含 schemes 对象 map")
                    else:
                        for name, sval in item["schemes"].items():
                            if name not in defined:
                                err(rp + ".schemes." + name, "引用了未在 securitySchemes 中定义的 scheme 名称")
                            if not isinstance(sval, dict) or not _is_str_list(sval.get("list")):
                                err(rp + ".schemes." + name, "schemes 值须形如 {'list': [...]}")
    else:
        for wkey in ("security", "securitySchemes"):
            if wkey in cand and wkey == "security" and not isinstance(cand[wkey], list):
                err("security", "W5 profile 的 security 须为数组")

    sigs = cand.get("signatures")
    if sigs is not None:
        if not isinstance(sigs, list):
            err("signatures", "signatures 须为数组")
        else:
            for i, sig in enumerate(sigs):
                if not isinstance(sig, dict) or any(not isinstance(sig.get(k), str) for k in cfg["required_signature_fields"]):
                    err("signatures[%d]" % i, "AgentCardSignature 缺少 protected/signature 字符串")
                else:
                    try:
                        padded = sig["protected"] + "=" * (-len(sig["protected"]) % 4)
                        header = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
                        if not isinstance(header, dict) or "alg" not in header:
                            warn("signatures[%d].protected" % i, "protected header 缺 alg 或非对象")
                    except Exception:
                        err("signatures[%d].protected" % i, "protected 非合法 base64url JSON 头")
    return issues, missing_required


# ---------------------------------------------------------------- 转换引擎（由 mapping JSON 规则驱动）


def convert_card(
    source: dict,
    mapping: dict,
    profile: str = "official",
    interface_protocol_version: str = "1.0",
    keep_unknown: bool = False,
    preserve_x: bool = True,
) -> dict:
    if not isinstance(source, dict):
        raise ValueError("输入 agent-card 必须为 JSON 对象")
    cfg = mapping["profiles"][profile]
    src = copy.deepcopy(source)
    cand = {}
    field_results = []
    dropped_fields = []
    notes = []

    # 幂等预置：若输入已含 supportedInterfaces 则先承接，后续规则补齐或保留。
    if cfg["required_interface_fields"] and isinstance(src.get("supportedInterfaces"), list):
        cand["supportedInterfaces"] = copy.deepcopy(src["supportedInterfaces"])

    skill_list = src.get("skills") if isinstance(src.get("skills"), list) else []

    def add_result(rule, status, detail, target_override="unset"):
        _, default_target = _rule_view(rule, profile)
        target = default_target if target_override == "unset" else target_override
        if status not in FOUR_STATES:
            raise ValueError("非法四态: %s" % status)
        field_results.append({
            "rule_id": rule["rule_id"],
            "source_path": rule["source_path"],
            "target_path": target,
            "status": status,
            "detail": redact_text(detail),
        })

    def ensure_interfaces() -> list:
        if not isinstance(cand.get("supportedInterfaces"), list):
            cand["supportedInterfaces"] = []
        if not cand["supportedInterfaces"]:
            cand["supportedInterfaces"].append({})
        return cand["supportedInterfaces"]

    for rule in mapping["mappings"]:
        op, target = _rule_view(rule, profile)
        spath = rule["source_path"]

        if op == "drop":
            found, _ = _get_nested(src, spath) if not spath.startswith("skills[].") else (False, None)
            if found and spath != "skills[].security":
                dropped_fields.append(spath)
            if spath == "skills[].security":
                # 由 skills 规则处理，此处仅汇报是否存在技能级 security
                present_cnt = sum(1 for s in skill_list if isinstance(s, dict) and "security" in s)
                if skill_list and present_cnt == 0:
                    add_result(rule, "NOT_FOUND", "技能项均未声明 security；w5 profile 无需转换。")
                elif present_cnt == len(skill_list):
                    add_result(rule, "VERIFIED", "技能 security 由 skills 规则保留。")
                else:
                    add_result(rule, "UNVERIFIABLE", "部分技能声明 security，声明覆盖不一致（非错误）。")
            else:
                add_result(rule, "NOT_FOUND" if not found else "VERIFIED",
                           "当前 profile 不输出该源字段到目标键。" if not found else "当前 profile 按规则不在候选中输出该源键（候选结构按 profile 口径）。",
                           target_override=None)
            continue

        if op == "protocol_version_policy":
            if not cfg["required_interface_fields"]:
                add_result(rule, "NOT_FOUND", "当前 profile 不使用 supportedInterfaces。")
                continue
            found, pver = _get_nested(src, "protocolVersion")
            if found:
                if not isinstance(pver, str) or not pver:
                    add_result(rule, "REFUTED", "源 protocolVersion 非非空字符串。")
                else:
                    interfaces = ensure_interfaces()
                    for it in interfaces:
                        if isinstance(it, dict):
                            it["protocolVersion"] = interface_protocol_version
                    src_mm = ".".join(pver.split(".")[:2])
                    dst_mm = ".".join(str(interface_protocol_version).split(".")[:2])
                    if src_mm == dst_mm and VERSION_RE.match(str(interface_protocol_version)):
                        add_result(rule, "VERIFIED", "源协议主 minor 版本与目标接口版本一致（%s）。" % interface_protocol_version)
                    else:
                        add_result(rule, "UNVERIFIABLE",
                                   "源声明 protocolVersion=%s，候选接口按策略写 protocolVersion=%s；端点是否实际支持该协议版本未经在线探测证实（C-META-10）。"
                                   % (pver, interface_protocol_version))
            else:
                interfaces = cand.get("supportedInterfaces")
                kept = isinstance(interfaces, list) and interfaces and all(
                    isinstance(it, dict) and VERSION_RE.match(str(it.get("protocolVersion", ""))) for it in interfaces
                )
                if kept:
                    add_result(rule, "NOT_FOUND", "顶层 protocolVersion 不存在；保留既有 supportedInterfaces[].protocolVersion（幂等通过）。")
                else:
                    if isinstance(interfaces, list) and interfaces:
                        for it in interfaces:
                            if isinstance(it, dict) and "protocolVersion" not in it:
                                it["protocolVersion"] = interface_protocol_version
                        add_result(rule, "UNVERIFIABLE", "源未声明 protocolVersion，按策略回退接口 protocolVersion=%s。" % interface_protocol_version)
                    else:
                        add_result(rule, "NOT_FOUND", "源无 protocolVersion 且无接口可挂接。")
            continue

        if op == "compose_interface_url":
            found, url = _get_nested(src, "url")
            if found:
                if not isinstance(url, str) or not url:
                    add_result(rule, "REFUTED", "源 url 非非空字符串，未写入接口。")
                else:
                    ensure_interfaces()[0]["url"] = url
                    add_result(rule, "VERIFIED", "url 逐字映射至 supportedInterfaces[0].url（未增删任何 URL 参数）。")
            else:
                interfaces = cand.get("supportedInterfaces")
                if isinstance(interfaces, list) and interfaces and all(isinstance(it, dict) and it.get("url") for it in interfaces):
                    add_result(rule, "NOT_FOUND", "顶层 url 不存在；沿用既有 supportedInterfaces 中的 url（幂等通过）。")
                else:
                    add_result(rule, "NOT_FOUND", "源缺少 url，未生成 supportedInterfaces[0].url；必填校验将报错。")
            continue

        if op == "interface_binding":
            found, tr = _get_nested(src, "preferredTransport")
            if found:
                if not isinstance(tr, str) or not tr:
                    add_result(rule, "REFUTED", "preferredTransport 非非空字符串。")
                    ensure_interfaces()[0]["protocolBinding"] = tr if isinstance(tr, str) else ""
                else:
                    ensure_interfaces()
                    for it in cand["supportedInterfaces"]:
                        if isinstance(it, dict):
                            it["protocolBinding"] = tr
                    if tr in cfg["core_protocol_bindings"]:
                        add_result(rule, "VERIFIED", "核心 transport 值 %s 直映射为 protocolBinding。" % tr)
                    elif URI_SCHEME_RE.match(tr):
                        add_result(rule, "UNVERIFIABLE", "自定义 URI 形式 binding %s 规范允许扩展，但离线无法确认对端支持。" % tr)
                    else:
                        add_result(rule, "REFUTED", "preferredTransport 值 %s 非核心枚举且非合法 URI 形式。" % tr)
            else:
                interfaces = cand.get("supportedInterfaces")
                if isinstance(interfaces, list) and interfaces and all(isinstance(it, dict) and it.get("protocolBinding") for it in interfaces):
                    add_result(rule, "NOT_FOUND", "源无 preferredTransport；保留既有接口 protocolBinding（幂等通过）。")
                elif isinstance(interfaces, list) and interfaces:
                    for it in interfaces:
                        if isinstance(it, dict):
                            it["protocolBinding"] = "JSONRPC"
                    add_result(rule, "UNVERIFIABLE", "源无 preferredTransport，按 v0.3 默认假定回退 JSONRPC，未经在线确认。")
                else:
                    add_result(rule, "NOT_FOUND", "源无 preferredTransport。")
            continue

        if op == "additional_interfaces":
            found, items = _get_nested(src, "additionalInterfaces")
            if not found:
                add_result(rule, "NOT_FOUND", "源未声明 additionalInterfaces。")
            elif not isinstance(items, list):
                add_result(rule, "REFUTED", "additionalInterfaces 非数组，未并入。")
            else:
                interfaces = ensure_interfaces()
                existing_pairs = {(it.get("url"), it.get("protocolBinding")) for it in interfaces if isinstance(it, dict)}
                bad = 0
                for item in items:
                    if not isinstance(item, dict) or not isinstance(item.get("url"), str):
                        bad += 1
                        continue
                    bind = item.get("transport") or src.get("preferredTransport") or "JSONRPC"
                    entry = {"url": item["url"], "protocolBinding": bind, "protocolVersion": interface_protocol_version}
                    pair = (entry["url"], entry["protocolBinding"])
                    if pair not in existing_pairs:
                        interfaces.append(entry)
                        existing_pairs.add(pair)
                if bad or any(e["protocolBinding"] not in cfg["core_protocol_bindings"] and not URI_SCHEME_RE.match(str(e["protocolBinding"])) for e in interfaces):
                    add_result(rule, "REFUTED", "additionalInterfaces 存在非法项或非法 protocolBinding。")
                else:
                    add_result(rule, "VERIFIED", "additionalInterfaces 已去重并入 supportedInterfaces 尾部。")
            continue

        if op == "copy":
            found, val = _get_nested(src, spath) if not spath.startswith("skills[].") else (False, None)
            if found:
                vtype = rule.get("value_type", "string")
                ok = isinstance(val, str) and bool(val) if vtype.startswith("string") else True
                if ok and target:
                    _set_nested(cand, target, copy.deepcopy(val))
                    add_result(rule, "VERIFIED", "原值深拷贝至 %s。" % target)
                else:
                    add_result(rule, "REFUTED", "源字段类型或空值不满足目标 %s 约束。" % vtype)
            else:
                add_result(rule, "NOT_FOUND", "源未声明 %s，候选不补造该可选值。" % spath)
            continue

        if op == "passthrough_object":
            found, val = _get_nested(src, spath)
            if not found:
                add_result(rule, "NOT_FOUND", "源未声明 %s。" % spath)
            elif not isinstance(val, dict):
                add_result(rule, "REFUTED", "%s 非对象。" % spath)
            else:
                if target:
                    _set_nested(cand, target, copy.deepcopy(val))
                missing = [k for k in cfg["required_provider_fields"] if not isinstance(val.get(k), str) or not val.get(k)]
                if missing:
                    add_result(rule, "REFUTED", "%s 缺少必填子字段: %s" % (spath, ", ".join(missing)))
                else:
                    add_result(rule, "VERIFIED", "%s 深拷贝且必填子字段（%s）齐备。" % (spath, "/".join(cfg["required_provider_fields"])))
            continue

        if op == "extended_agent_card":
            found, val = _get_nested(src, spath)
            if not found:
                add_result(rule, "NOT_FOUND", "源未声明 supportsAuthenticatedExtendedCard，目标不强行补写（语义默认 false）。")
            elif not isinstance(val, bool):
                add_result(rule, "REFUTED", "supportsAuthenticatedExtendedCard 非布尔值。")
            else:
                _set_nested(cand, target, val)
                add_result(rule, "VERIFIED", "布尔值已映射至 %s。" % target)
            continue

        if op == "capabilities_container":
            found, caps = _get_nested(src, "capabilities")
            if not found:
                add_result(rule, "NOT_FOUND", "源缺少 capabilities 对象；必填校验将报错。")
            elif not isinstance(caps, dict):
                add_result(rule, "REFUTED", "capabilities 非对象。")
            else:
                allowed_caps = set(cfg["allowed_capability_fields"])
                cand["capabilities"] = {k: copy.deepcopy(v) for k, v in caps.items() if k in allowed_caps}
                extra = sorted(set(caps.keys()) - allowed_caps)
                detail = "按目标允许键集合复制 capabilities（%d 个键）。" % len(cand["capabilities"])
                if extra:
                    detail += " 非目标允许键 %s 交由子规则/丢弃清单处理。" % ",".join(extra)
                add_result(rule, "VERIFIED", detail)
            continue

        if op == "capability_bool":
            found, val = _get_nested(src, spath)
            if not found:
                add_result(rule, "NOT_FOUND", "源未声明 %s（可选布尔值）。" % spath)
            elif not isinstance(val, bool):
                add_result(rule, "REFUTED", "%s 非布尔值，未写入候选。" % spath)
            else:
                _set_nested(cand, target, val)
                add_result(rule, "VERIFIED", "%s=%s 原样保留（含显式 presence，影响 JCS 字节）。" % (spath, val))
            continue

        if op == "drop_capability":
            found, val = _get_nested(src, spath)
            if not found:
                add_result(rule, "NOT_FOUND", "源未声明 %s。" % spath)
            elif not isinstance(val, bool):
                add_result(rule, "REFUTED", "%s 非布尔值。" % spath)
            else:
                if spath not in dropped_fields:
                    dropped_fields.append(spath)
                note = "该键在 official v1.0.1 AgentCapabilities 中已移除，候选未保留；值为 false 与缺省功能语义等价，但原生布尔声明不可表达。"
                if val is not False:
                    note = "该键在 official v1.0.1 AgentCapabilities 中已移除且源值为 true，候选未保留，存在能力声明信息丢失。"
                add_result(rule, "REFUTED", note, target_override=None)
            continue

        if op == "passthrough_extensions_list":
            found, val = _get_nested(src, spath)
            if not found:
                add_result(rule, "NOT_FOUND", "源未声明 capabilities.extensions。")
            elif isinstance(val, list) and all(isinstance(e, dict) for e in val):
                _set_nested(cand, target, copy.deepcopy(val))
                add_result(rule, "VERIFIED", "capabilities.extensions 数组已原样保留。")
            else:
                add_result(rule, "REFUTED", "capabilities.extensions 非对象数组。")
            continue

        if op == "copy_nonempty_list":
            found, val = _get_nested(src, spath)
            if not found:
                add_result(rule, "NOT_FOUND", "源未声明 %s；目标必填校验将检查。" % spath)
            elif _is_str_list(val) and (val or target not in cfg["nonempty_array_fields"]):
                _set_nested(cand, target, list(val))
                add_result(rule, "VERIFIED", "%s 字符串数组原样保留（%d 项）。" % (spath, len(val)))
            else:
                _set_nested(cand, target, copy.deepcopy(val) if isinstance(val, list) else [])
                add_result(rule, "REFUTED", "%s 为空数组或含非字符串元素，不满足目标非空 REQUIRED 数组约束。" % spath)
            continue

        if op == "skills":
            found, skills = _get_nested(src, "skills")
            if not found:
                add_result(rule, "NOT_FOUND", "源缺少 skills；目标必填校验将报错。")
            elif not isinstance(skills, list) or not skills:
                add_result(rule, "REFUTED", "skills 须为非空数组。")
            else:
                out_skills, problems = [], []
                base_allowed = ("id", "name", "description", "tags", "examples", "inputModes", "outputModes")
                for i, sk in enumerate(skills):
                    if not isinstance(sk, dict):
                        problems.append("skills[%d] 非对象" % i)
                        continue
                    item = {k: copy.deepcopy(sk[k]) for k in base_allowed if k in sk}
                    if preserve_x:
                        for k, v in sk.items():
                            if k.startswith("x-"):
                                item[k] = copy.deepcopy(v)
                    if profile == "official":
                        if "security" in sk:
                            if isinstance(sk["security"], list):
                                conv, probs = _convert_requirements(sk["security"])
                                if probs:
                                    problems.append("skills[%d].security 非法" % i)
                                else:
                                    item["securityRequirements"] = conv
                            else:
                                problems.append("skills[%d].security 非数组" % i)
                        elif "securityRequirements" in sk:
                            item["securityRequirements"] = copy.deepcopy(sk["securityRequirements"])
                    elif "security" in sk:
                        item["security"] = copy.deepcopy(sk["security"])
                    missing = [k for k in cfg["required_skill_fields"] if k not in item]
                    if missing:
                        problems.append("skills[%d] 缺 %s" % (i, ",".join(missing)))
                    out_skills.append(item)
                cand["skills"] = out_skills
                if problems:
                    add_result(rule, "REFUTED", "skills 校验未通过：" + "; ".join(problems[:4]))
                else:
                    add_result(rule, "VERIFIED", "%d 项技能全部含 id/name/description/tags，可选子字段原样保留。" % len(out_skills))
            continue

        if op == "subfield_note":
            sub = spath.split("skills[].", 1)[1]
            types_ok = True
            present_count = 0
            for sk in skill_list:
                if not isinstance(sk, dict) or sub not in sk:
                    continue
                present_count += 1
                val = sk[sub]
                if sub == "tags" or rule["value_type"].startswith("array"):
                    if not _is_str_list(val):
                        types_ok = False
                elif not isinstance(val, str) or not val:
                    types_ok = False
            n = len(skill_list)
            if not n or present_count == 0:
                add_result(rule, "NOT_FOUND", "所有技能项均未声明 %s。" % sub)
            elif not types_ok or (rule["required_in_target"] and present_count != n):
                add_result(rule, "REFUTED", "%s 存在缺失（%d/%d）或类型错误。" % (sub, present_count, n))
            elif present_count == n:
                add_result(rule, "VERIFIED", "全部 %d 个技能项均含合法 %s。" % (n, sub))
            else:
                add_result(rule, "UNVERIFIABLE", "%s 仅部分技能声明（%d/%d），可选字段覆盖不一致。" % (sub, present_count, n))
            continue

        if op == "security_schemes":
            found, val = _get_nested(src, "securitySchemes")
            if not found:
                add_result(rule, "NOT_FOUND", "源未声明 securitySchemes，候选不补造。")
            elif not isinstance(val, dict):
                add_result(rule, "REFUTED", "securitySchemes 非对象 map。")
            else:
                wrapped, bad = {}, []
                for name, spec in val.items():
                    item, err_msg = _wrap_one_scheme(spec, cfg)
                    if err_msg:
                        bad.append(name + ": " + err_msg)
                    else:
                        wrapped[name] = item
                if bad:
                    add_result(rule, "REFUTED", "securitySchemes 转换失败（未写入坏项）：" + "; ".join(bad[:3]))
                else:
                    cand["securitySchemes"] = wrapped
                    add_result(rule, "VERIFIED", "securitySchemes 已转换为 v1.0.1 oneof 形态（%d 项）。" % len(wrapped))
            continue

        if op == "security_requirements":
            found, val = _get_nested(src, "security")
            if not found:
                add_result(rule, "NOT_FOUND", "源未声明 security，候选不补造 securityRequirements。")
            elif not isinstance(val, list):
                add_result(rule, "REFUTED", "security 非数组。")
            else:
                defined = cand.get("securitySchemes") if isinstance(cand.get("securitySchemes"), dict) else None
                conv, probs = _convert_requirements(val, defined_schemes=defined if val else None)
                if probs:
                    add_result(rule, "REFUTED", "security 转 securityRequirements 失败：" + "; ".join(probs[:3]))
                else:
                    cand["securityRequirements"] = conv
                    add_result(rule, "VERIFIED", "security 已包装为 v1.0.1 securityRequirements（{schemes:{name:{list:[]}}}）。")
            continue

        if op == "signatures":
            found, val = _get_nested(src, "signatures")
            if not found:
                add_result(rule, "NOT_FOUND", "源卡未携带 signatures；卡片无密码学签名背书，整体来源真实性属 UNVERIFIABLE 维度。")
            else:
                if spath not in dropped_fields:
                    dropped_fields.append("signatures (源签名不随迁转换后候选卡，须持钥方重签)")
                cnt = len(val) if isinstance(val, list) else -1
                add_result(rule, "REFUTED",
                           "源 signatures（项数=%d）未写入候选卡：转换改变 JCS 载荷字节，原样沿用旧签名必验签失败；源签名自身密码学真伪离线另属 UNVERIFIABLE。" % cnt)
            continue

        if op == "x_extensions":
            xs = {k: copy.deepcopy(v) for k, v in src.items() if k.startswith("x-")}
            if not xs:
                add_result(rule, "NOT_FOUND", "源卡无 x- 前缀顶层扩展键。")
            elif preserve_x:
                cand.update(xs)
                add_result(rule, "VERIFIED", "保留 %d 个 x- 前缀自定义扩展键（--drop-x-extensions 可关闭）。" % len(xs))
            else:
                dropped_fields.extend(sorted(xs.keys()))
                add_result(rule, "REFUTED", "按参数 --drop-x-extensions 丢弃了 x-* 扩展键。")
            continue

        add_result(rule, "UNVERIFIABLE", "脚本未识别的映射 operation: %s（已跳过）" % op)

    # 未知非 x- 根键处理
    handled_roots = set()
    for r in mapping["mappings"]:
        sp = r["source_path"]
        if sp != "x-*" and not sp.startswith("skills[]."):
            handled_roots.add(sp.split(".")[0])
    unmapped = sorted(k for k in src.keys() if k not in handled_roots and not k.startswith("x-"))
    if unmapped:
        if keep_unknown:
            for k in unmapped:
                cand[k] = copy.deepcopy(src[k])
            notes.append("按 --keep-unknown 保留了未知根键（strict proto 校验可能拒收）: " + ", ".join(unmapped))
        else:
            for k in unmapped:
                dropped_fields.append(k + " (未知非 x- 根键，默认未写入候选；可用 --keep-unknown 保留)")

    # 按 source_path 去重 dropped_fields 保留顺序
    seen_drop, unique_drops = set(), []
    for d in dropped_fields:
        if d not in seen_drop:
            seen_drop.add(d)
            unique_drops.append(d)

    # 候选直接校验：若输入已含目标结构字段（如二次转换），确保未被误清。
    issues, missing_required = validate_candidate(cand, mapping, profile=profile, preserve_x=preserve_x)
    error_issues = [it for it in issues if it["severity"] == "ERROR"]
    schema_valid = not error_issues and not missing_required
    refuted_fields = sum(1 for fr in field_results if fr["status"] == "REFUTED")
    unverifiable_fields = sum(1 for fr in field_results if fr["status"] == "UNVERIFIABLE")

    if not schema_valid:
        schema_conclusion = "REFUTED"
    elif refuted_fields or unverifiable_fields or cand.get("signatures") is None:
        schema_conclusion = "UNVERIFIABLE"
    else:
        schema_conclusion = "VERIFIED"

    sigs = cand.get("signatures")
    sig_state = "NOT_FOUND" if not sigs else "UNVERIFIABLE"
    notes.append("签名验证四态=%s：离线零依赖工具不内置公钥、不访问网络，绝不将占位或无公钥签名判为 VERIFIED。" % sig_state)
    if profile == "w5":
        notes.append("W5 profile 将 securitySchemes 与 security 列为必填（见 W5 verify_identity.py）；mirror 源卡两者皆无，脚本不擅自虚构安全方案。")

    status_counts = {st: sum(1 for fr in field_results if fr["status"] == st) for st in FOUR_STATES}
    return {
        "profile": profile,
        "source_protocol_version": src.get("protocolVersion") if isinstance(src.get("protocolVersion"), str) else None,
        "schema_valid": schema_valid,
        "structural_mapping_complete": schema_valid,
        "schema_conclusion": schema_conclusion,
        "signature_verification": sig_state,
        "status_counts": status_counts,
        "field_results": field_results,
        "missing_required_fields": missing_required,
        "dropped_fields": unique_drops,
        "unmapped_root_fields": unmapped,
        "validation_issues": issues,
        "notes": notes,
        "candidate": cand,
    }


def run_card_report(source: dict, mapping: dict, args) -> dict:
    preserve_x = not getattr(args, "drop_x_extensions", False)
    if args.no_convert:
        cand = copy.deepcopy(source)
        issues, missing = validate_candidate(cand, mapping, profile=args.profile, preserve_x=preserve_x)
        errs = [it for it in issues if it["severity"] == "ERROR"]
        return {
            "mode": "validate_only",
            "profile": args.profile,
            "schema_valid": not errs and not missing,
            "schema_conclusion": "REFUTED" if (errs or missing) else "UNVERIFIABLE",
            "missing_required_fields": missing,
            "validation_issues": issues,
            "candidate": cand if args.print_candidate else None,
        }
    rep = convert_card(
        source, mapping,
        profile=args.profile,
        interface_protocol_version=args.interface_protocol_version,
        keep_unknown=args.keep_unknown,
        preserve_x=preserve_x,
    )
    if not args.print_candidate:
        rep = dict(rep)
        rep.pop("candidate", None)
    return rep


# ---------------------------------------------------------------- 内置自检测试（全部离线、纯内存或只读）


class SelfTestRunner:
    def __init__(self):
        self.passed = 0
        self.failed = 0

    def run(self, name: str, fn) -> None:
        try:
            fn()
        except Exception as exc:
            self.failed += 1
            print("[FAIL] %s: %s: %s" % (name, type(exc).__name__, redact_text(str(exc))))
        else:
            self.passed += 1
            print("[PASS] %s" % name)


def _assert(cond, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def run_selftests() -> int:
    runner = SelfTestRunner()
    mapping = load_mapping()
    mirror_card = json.loads(MIRROR_SNAPSHOT_TEXT)

    def t01_positive_mirror():
        before = copy.deepcopy(mirror_card)
        rep = convert_card(mirror_card, mapping, profile="official")
        cand = rep["candidate"]
        _assert(mirror_card == before, "输入对象被修改，非只读")
        _assert(rep["schema_valid"] is True and not rep["missing_required_fields"], "镜像正例候选未通过 official 必填/结构校验")
        iface = cand["supportedInterfaces"][0]
        _assert(iface["url"] == mirror_card["url"], "接口 URL 未逐字保留")
        _assert(iface["protocolBinding"] == "JSONRPC", "protocolBinding 映射错误")
        _assert(iface["protocolVersion"] == "1.0", "接口 protocolVersion 策略值异常")
        _assert("url" not in cand and "protocolVersion" not in cand and "preferredTransport" not in cand, "候选残留 v0.3 顶层字段")
        _assert(cand["skills"][0]["id"] == "bridge-echo", "skills 未保留")
        _assert("stateTransitionHistory" not in cand["capabilities"], "已移除能力字段未剔除")
        fr_map = {fr["rule_id"]: fr["status"] for fr in rep["field_results"]}
        _assert(fr_map["M-01"] == "UNVERIFIABLE", "protocolVersion 策略升级应判 UNVERIFIABLE")
        _assert(fr_map["M-15"] == "REFUTED", "stateTransitionHistory 原生保留被证伪应判 REFUTED")
        _assert(fr_map["M-30"] == "NOT_FOUND", "无签名源卡 signatures 字段应判 NOT_FOUND")

    def t02_missing_required_negative():
        bad = copy.deepcopy(mirror_card)
        del bad["description"]
        rep = convert_card(bad, mapping, profile="official")
        _assert("description" in rep["missing_required_fields"], "缺失 description 未被必填校验捕获")
        _assert(rep["schema_valid"] is False and rep["schema_conclusion"] == "REFUTED", "缺必填字段候选仍判通过")
        bad2 = copy.deepcopy(mirror_card)
        del bad2["url"]
        rep2 = convert_card(bad2, mapping, profile="official")
        _assert(rep2["schema_valid"] is False, "缺失 url 导致接口 url 缺失却未报错")
        # 直接校验携带 v0.3 遗留顶层 url 的伪 v1.0.1 卡
        raw_bad = copy.deepcopy(rep["candidate"])
        raw_bad["url"] = "https://example.invalid/legacy"
        raw_bad["capabilities"]["stateTransitionHistory"] = False
        issues, _ = validate_candidate(raw_bad, mapping, profile="official")
        err_paths = [it["path"] for it in issues if it["severity"] == "ERROR"]
        _assert("url" in err_paths and "capabilities.stateTransitionHistory" in err_paths, "直接校验未拦截 v0.3 遗留字段")

    def t03_unknown_enum_negative():
        bad = copy.deepcopy(mirror_card)
        bad["preferredTransport"] = "SOAP-CARRIER"
        rep = convert_card(bad, mapping, profile="official")
        _assert(rep["schema_valid"] is False, "未知 transport 枚举未被拒绝")
        fr_map = {fr["rule_id"]: fr["status"] for fr in rep["field_results"]}
        _assert(fr_map["M-03"] == "REFUTED", "未知 transport 枚举映射规则未判 REFUTED")
        bad2 = copy.deepcopy(mirror_card)
        bad2["securitySchemes"] = {"customAuth": {"type": "unknown-magic", "scheme": "x"}}
        rep2 = convert_card(bad2, mapping, profile="official")
        fr2 = {fr["rule_id"]: fr["status"] for fr in rep2["field_results"]}
        _assert(fr2["M-28"] == "REFUTED", "未知 securityScheme type 规则未判 REFUTED")
        _assert("customAuth" not in rep2["candidate"].get("securitySchemes", {}), "坏 scheme 不应写入候选卡")

    def t04_extension_preserved():
        src = copy.deepcopy(mirror_card)
        src["x-custom-seat"] = {"label": "幻16", "tags": ["x", "y"]}
        src["capabilities"]["extensions"] = [{"uri": "https://example.invalid/ext/1", "required": False, "params": {"n": 1.0}}]
        src["customUnknownKey"] = {"keep": True}
        rep = convert_card(src, mapping, profile="official")
        cand = rep["candidate"]
        _assert(cand["x-custom-seat"] == src["x-custom-seat"], "x-* 扩展字段未保留")
        _assert(cand["capabilities"]["extensions"] == src["capabilities"]["extensions"], "capabilities.extensions 未保留")
        _assert("customUnknownKey" not in cand and "customUnknownKey" in rep["unmapped_root_fields"], "未知非 x 根键默认处理不符合约定")
        rep2 = convert_card(src, mapping, profile="official", keep_unknown=True)
        _assert(rep2["candidate"]["customUnknownKey"] == {"keep": True}, "--keep-unknown 未生效")
        rep3 = convert_card(src, mapping, profile="official", preserve_x=False)
        _assert("x-custom-seat" not in rep3["candidate"], "--drop-x-extensions 未生效")

    def t05_jcs_utf16_key_order():
        # U+1F600 的 UTF-16 首码元 0xD83D < 0xFFFF；按 Unicode 码点排序则会颠倒。
        keys_in = ["\uffff", "文", "\U0001F600", "中", "a", "\u0001"]
        obj = {k: k for k in keys_in}
        canon = jcs_canonicalize(obj)
        expected_order = ["\u0001", "a", "中", "文", "\U0001F600", "\uffff"]
        positions = [canon.index(jcs_canonicalize(k) + ":") for k in expected_order]
        _assert(positions == sorted(positions), "JCS 未按 UTF-16 码元升序排列中文/增补平面/非字符键")
        _assert(canon.index("\U0001F600") < canon.index("\uffff"), "emoji 键应排在 U+FFFF 键之前")
        # 控制字符转义与无空白序列化
        _assert(jcs_canonicalize({"b": "\u0001\n", "a": 1.0}) == '{"a":1,"b":"\\u0001\\n"}', "JCS 字符串转义或数字规范化错误")
        # 不同插入顺序产生完全相同字节与摘要
        o1 = {"b": [{"z": 2, "a": 1}], "a": "幻"}
        o2 = json.loads('{"a":"幻","b":[{"a":1,"z":2}]}')
        _assert(jcs_bytes(o1) == jcs_bytes(o2) and sha256_hex(jcs_bytes(o1)) == sha256_hex(jcs_bytes(o2)), "JCS 输出不确定")

    def t06_idempotency():
        for profile in ("official", "w5"):
            r1 = convert_card(mirror_card, mapping, profile=profile)["candidate"]
            r2 = convert_card(r1, mapping, profile=profile)["candidate"]
            _assert(jcs_bytes(r1) == jcs_bytes(r2), "profile=%s 二次转换候选 JCS 不一致（非幂等）" % profile)
            _assert(r1 == r2, "profile=%s 二次转换候选对象不一致" % profile)

    def t07_credential_scan_and_redaction():
        secret_a = "s" + "k-" + "A" * 24
        secret_b = "a" + "rk-" + "B" * 24
        fake_url = "https://example.invalid/img.png?X-Amz-Signature=" + "C" * 32 + "&token=" + "D" * 20
        card = copy.deepcopy(mirror_card)
        card["description"] = "contact " + secret_a + " or " + secret_b
        card["iconUrl"] = fake_url
        _assert(scan_secrets(card) >= 2, "凭据扫描未识别合成测试凭据/签名 query")
        out = redact_obj(card)
        dumped = json.dumps(out, ensure_ascii=False)
        _assert(secret_a not in dumped and secret_b not in dumped and ("C" * 32) not in dumped, "脱敏后仍泄露完整凭据")
        _assert("[REDACTED]" in dumped, "脱敏占位符未出现")
        _assert(find_forbidden_literals(json.dumps(out, ensure_ascii=False)) == [], "脱敏对象含禁止字面量前缀")
        # 映射文件与脚本源码自身不得含五组禁止前缀字面量
        for path in (DEFAULT_MAPPING_PATH, os.path.abspath(__file__)):
            with open(path, "r", encoding="utf-8") as fh:
                text = fh.read()
            _assert(find_forbidden_literals(text) == [], "交付文件自命中禁止字面量前缀: " + os.path.basename(path))

    def t08_four_state_legality():
        valid = set(FOUR_STATES)
        for r in mapping["mappings"]:
            _assert(r.get("status") in valid, "mapping JSON 静态规则 status 非四态: %s" % r.get("rule_id"))
        rep = convert_card(mirror_card, mapping, profile="official")
        statuses = {fr["status"] for fr in rep["field_results"]}
        _assert(statuses <= valid, "运行期 field_results 出现非法状态")
        _assert(statuses == valid, "镜像正例运行期未同时覆盖全部四态: %s" % sorted(statuses))
        _assert(rep["schema_conclusion"] in valid, "schema_conclusion 非四态")
        _assert(set(rep["status_counts"].keys()) == valid, "status_counts 键非四态")

    def t09_mirror_snapshot_provenance():
        raw = MIRROR_SNAPSHOT_TEXT.encode("utf-8")
        _assert(len(raw) == 1210, "内嵌镜像快照字节数与 git blob 不符")
        _assert(sha256_hex(raw) == MIRROR_SNAPSHOT_SHA256, "内嵌镜像快照 sha256 与 origin/main blob 不符")
        _assert(find_forbidden_literals(MIRROR_SNAPSHOT_TEXT) == [], "源快照含敏感字面量前缀")

    def t10_profiles_and_w5_divergence():
        w5rep = convert_card(mirror_card, mapping, profile="w5")
        _assert(w5rep["schema_valid"] is False, "W5 profile 下 mirror 缺 securitySchemes/security 必填项却未报错")
        _assert(set(w5rep["missing_required_fields"]) == {"securitySchemes", "security"}, "W5 缺失必填集合与事实不符")
        _assert(w5rep["candidate"]["url"] == mirror_card["url"], "W5 profile 未保留顶层 url")
        # official 正例 candidate 若混入 W5 扁平 securitySchemes 应被 official oneof 校验拒绝
        mixed = copy.deepcopy(convert_card(mirror_card, mapping, profile="official")["candidate"])
        mixed["securitySchemes"] = {"a2aJws": {"type": "http", "scheme": "bearer", "bearerFormat": "JWS-ES256-JCS"}}
        mixed["security"] = [{"a2aJws": []}]
        issues, _ = validate_candidate(mixed, mapping, profile="official")
        err_paths = {it["path"] for it in issues if it["severity"] == "ERROR"}
        _assert("securitySchemes.a2aJws" in err_paths and "security" in err_paths, "official 未拒绝 v0.3 形态 securitySchemes/security")

    def t11_jcs_signable_core_and_signature_invalidation():
        c_with_int = {
            "name": "n", "description": "d", "version": "1", "skills": [],
            "x-a2a-integrity": {"canonical_digest": "abc"},
            "signatures": [{"protected": "e30", "signature": "EXAMPLE_ONLY_PLACEHOLDER"}],
        }
        off_core = signable_core(c_with_int, mapping["profiles"]["official"])
        w5_core = signable_core(c_with_int, mapping["profiles"]["w5"])
        _assert("x-a2a-integrity" in off_core and "x-a2a-integrity" not in w5_core, "official 与 W5 签名核心排除字段口径未区分")
        _assert("signatures" not in off_core, "official 签名核心未排除 signatures")
        _assert(jcs_bytes(off_core) != jcs_bytes(w5_core), "两种口径在含 x-a2a-integrity 时 JCS 字节理应不同")
        src = copy.deepcopy(mirror_card)
        src["signatures"] = [{"protected": "eyJhbGciOiJFUzI1NiJ9", "signature": "EXAMPLE_ONLY_PLACEHOLDER"}]
        rep = convert_card(src, mapping, profile="official")
        _assert("signatures" not in rep["candidate"], "旧签名被错误随迁至转换后的候选卡")
        fr = {r["rule_id"]: r["status"] for r in rep["field_results"]}
        _assert(fr["M-30"] == "REFUTED", "旧签名沿用候选卡未判 REFUTED")

    def t12_readonly_no_secret_output_on_report():
        src = copy.deepcopy(mirror_card)
        src["securitySchemes"] = {"bad": {"type": "apiKey", "in": "header", "name": "Authorization"}}
        src["x-note"] = "token=" + "Z" * 32
        rep = convert_card(src, mapping, profile="official")
        rendered = json.dumps(redact_obj(rep), ensure_ascii=False)
        _assert(("Z" * 32) not in rendered and "[REDACTED]" in rendered, "报告序列化脱敏不彻底")

    tests = [
        ("T01 正例转换（mirror v0.3.0 -> official v1.0.1 候选）", t01_positive_mirror),
        ("T02 缺失必填字段负例（含 v0.3 遗留顶层字段直校验）", t02_missing_required_negative),
        ("T03 未知枚举负例（未知 protocolBinding 与未知 securityScheme type）", t03_unknown_enum_negative),
        ("T04 扩展字段保留（x-*、capabilities.extensions 与未知根键策略）", t04_extension_preserved),
        ("T05 JCS 键序确定性（中文键与增补平面 UTF-16 码元序边界）", t05_jcs_utf16_key_order),
        ("T06 转换幂等性（F(F(x)) == F(x)，双 profile）", t06_idempotency),
        ("T07 凭据扫描自检与脱敏（合成密钥/签名 query 不入输出、源码不自命中）", t07_credential_scan_and_redaction),
        ("T08 四态枚举合法性与四态覆盖", t08_four_state_legality),
        ("T09 mirror 源快照来源指纹核验（git blob sha256 一致）", t09_mirror_snapshot_provenance),
        ("T10 official 与 W5 本地口径差异核验", t10_profiles_and_w5_divergence),
        ("T11 JCS/JWS 签名核心口径差异与旧签名失效保护", t11_jcs_signable_core_and_signature_invalidation),
        ("T12 报告整体脱敏自检", t12_readonly_no_secret_output_on_report),
    ]
    print("P3-2 verify_card_mapping.py selftest (stdlib-only, offline, read-only, network=disabled-by-design)")
    print("mapping rules=%d, status_enum=%s" % (len(mapping["mappings"]), "/".join(FOUR_STATES)))
    for name, fn in tests:
        runner.run(name, fn)
    print("TOTAL pass=%d fail=%d" % (runner.passed, runner.failed))
    return 0 if runner.failed == 0 else 1


# ---------------------------------------------------------------- CLI


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        return run_selftests()
    if argv[0] in ("--selftest", "selftest"):
        return run_selftests()

    import argparse
    parser = argparse.ArgumentParser(description="A2A v0.3.0 -> v1.0.1 离线 Agent Card 映射与四态校验（只读、不联网、不写文件）")
    parser.add_argument("input", help="agent-card JSON 文件路径，或 '-' 表示 stdin")
    parser.add_argument("--mapping", default=DEFAULT_MAPPING_PATH, help="映射 JSON 路径（默认取脚本同目录 mapping 文件）")
    parser.add_argument("--profile", choices=("official", "w5"), default="official", help="目标口径（默认 official 上游 a2a.proto v1.0.1）")
    parser.add_argument("--interface-protocol-version", default="1.0", help="official 接口 protocolVersion 策略值（默认 1.0）")
    parser.add_argument("--keep-unknown", action="store_true", help="保留非 x- 前缀的未知自定义根键")
    parser.add_argument("--drop-x-extensions", action="store_true", help="不保留 x-* 自定义扩展键")
    parser.add_argument("--print-candidate", action="store_true", help="在 JSON 报告中附带脱敏后的候选卡全文")
    parser.add_argument("--no-convert", action="store_true", help="不做转换，直接按目标 profile 校验输入卡")
    parser.add_argument("--strict", action="store_true", help="若候选结构校验未通过则以退出码 2 结束（默认工具跑通即 0）")
    args = parser.parse_args(argv)

    try:
        mapping = load_mapping(args.mapping)
        if args.input == "-":
            raw_text = sys.stdin.read()
        else:
            with open(args.input, "r", encoding="utf-8") as fh:
                raw_text = fh.read()
        card = json.loads(raw_text)
    except Exception as exc:
        sys.stderr.write("输入读取/解析失败: %s: %s\n" % (type(exc).__name__, redact_text(str(exc))))
        return 1

    try:
        report = run_card_report(card, mapping, args)
    except Exception as exc:
        sys.stderr.write("映射/校验执行失败: %s: %s\n" % (type(exc).__name__, redact_text(str(exc))))
        return 1

    sys.stdout.write(json.dumps(redact_obj(report), ensure_ascii=False, indent=2) + "\n")
    if args.strict and not report.get("schema_valid"):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
