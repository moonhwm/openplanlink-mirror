# SPDX-License-Identifier: AGPL-3.0
"""OpenPlanLink Panel v1 实时推演与离线握手面板生成器（纯标准库、零外发）。"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Optional

ENTRY_FIELDS = ("seq", "ts", "type", "actor", "params", "prev_hash", "hash")
PAYLOAD_FIELDS = ("seq", "ts", "type", "actor", "params", "prev_hash")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
DEFAULT_OUT = Path(__file__).resolve().parent / "dist" / "index.html"

DEFAULT_SNAPSHOT: dict[str, Any] = {
    "generated_at": "2026-12-31 13:48 +0800",
    "mirror": {
        "head": "8503e60a",
        "remote_head": "8503e60a",
        "ahead": 0,
        "behind": 0,
        "attest_files": 5283,
        "manifest": {"file_count": 5283},
        "merkle_root": (
            "f90673ca2a9c97c4d0b7f0173ff53f0df6b6a5ccf3a9d117954eb70caa2ad0d0"
            "d12bf1d1e29cc4ad3dae2bf84cbb80393bbda138103bfbb4824adc4f31b96fda"
        ),
        "note": "attest 5283 项（含自排除口径以 stream_tree 实测为准）",
    },
    "cairn": {"head": "843e1f3", "remote_head": "843e1f3", "ahead": 0, "behind": 0},
    "bus": {
        "seq": 432,
        "last_ts": "2026-12-26 08:48:29 +0800",
        "note": "交换区总线最后 emit；静默≠进程死亡",
    },
    "docs": [
        {"name": "建设纲要", "cloud_version": 183},
        {"name": "润色-1 (3)", "cloud_version": 7},
    ],
    "seats": [
        {
            "seat": "workbuddy-hy4",
            "process": "running (WorkBuddy-app.exe)",
            "bus": "quiet (last emit 12-26)",
            "git": "synced 0/0",
        },
        {
            "seat": "cairn-node-local",
            "process": "not running",
            "bus": "quiet since 12-26 08:48",
            "git": "last push 12-26 23:25",
        },
        {
            "seat": "hu16-heartbeat-legacy",
            "process": "scheduled hourly (exit 1)",
            "bus": "not connected to bus.jsonl",
            "git": "ledger/anchor PASS; registry 7/17, stale process-name rule",
        },
    ],
    "redaction": {
        "doc1_replacements": 11,
        "doc2_replacements": 14,
        "note": "云端源文档仍存在明文/准凭据段落；脱敏底本已替换为 [REDACTED_SECRET]，原凭据轮换与云端改写须主权人拍板。",
    },
}


def make_entry(
    seq: int,
    ts: str,
    type_: str,
    actor: str,
    params: Any,
    prev_hash: str = "GENESIS",
) -> dict[str, Any]:
    """按 Panel v1 固定字段序构造 entry 并计算 SHA-256。"""
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        raise ValueError("seq 必须为 >= 1 的整数")
    for name, val in (("ts", ts), ("type", type_), ("actor", actor), ("prev_hash", prev_hash)):
        if not isinstance(val, str) or not val:
            raise ValueError(f"{name} 必须为非空字符串")
    payload = {
        "seq": seq,
        "ts": ts,
        "type": type_,
        "actor": actor,
        "params": params,
        "prev_hash": prev_hash,
    }
    try:
        canonical = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"params 不可 JSON 序列化: {exc}") from exc
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return {
        "seq": seq,
        "ts": ts,
        "type": type_,
        "actor": actor,
        "params": params,
        "prev_hash": prev_hash,
        "hash": digest,
    }


def verify_chain(entries: list[dict]) -> tuple[bool, dict]:
    """校验 seq 连续性、prev_hash 链接与 SHA-256；返回 (ok, info)。"""
    length = len(entries) if isinstance(entries, list) else 0
    info: dict[str, Any] = {
        "ok": False,
        "checked": 0,
        "length": length,
        "head_hash": None,
        "error": None,
        "failed_index": None,
    }

    def fail(index: Optional[int], message: str) -> tuple[bool, dict]:
        info["error"] = message
        info["failed_index"] = index
        return False, info

    if not isinstance(entries, list) or not entries:
        return fail(None, "链必须为非空列表")

    prev_hash = "GENESIS"
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            return fail(i, f"第 {i + 1} 条不是对象")
        missing = [k for k in ENTRY_FIELDS if k not in entry]
        if missing:
            return fail(i, f"第 {i + 1} 条缺少字段: {','.join(missing)}")
        seq = entry["seq"]
        if isinstance(seq, bool) or not isinstance(seq, int) or seq != i + 1:
            return fail(i, f"seq 不连续或首条非 1（位置 {i}，seq={seq!r}）")
        expected_prev = "GENESIS" if i == 0 else entries[i - 1].get("hash")
        if entry["prev_hash"] != expected_prev or entry["prev_hash"] != prev_hash:
            return fail(i, f"prev_hash 链接断裂（seq={seq}）")
        for k in ("ts", "type", "actor"):
            if not isinstance(entry[k], str) or not entry[k]:
                return fail(i, f"{k} 必须为非空字符串（seq={seq}）")
        h = entry["hash"]
        if not isinstance(h, str) or not HASH_RE.match(h):
            return fail(i, f"hash 非 64 位小写十六进制（seq={seq}）")
        payload = {k: entry[k] for k in PAYLOAD_FIELDS}
        canonical = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        calc = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if calc != h:
            return fail(i, f"SHA-256 不匹配（seq={seq}）")
        prev_hash = h
        info["checked"] = i + 1

    info["ok"] = True
    info["head_hash"] = prev_hash
    return True, info


def _parse_dt(text: str) -> Optional[datetime]:
    for fmt in ("%Y-%m-%d %H:%M:%S %z", "%Y-%m-%d %H:%M %z", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _silence_label(bus: dict[str, Any], generated_at: str) -> str:
    end = _parse_dt(generated_at)
    start = _parse_dt(str(bus.get("last_ts", "")))
    if end is None or start is None:
        return "无法由时间戳确定（以 last_ts 为准）"
    seconds = max(0, int((end - start).total_seconds()))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{days} 天 {hours} 小时 {minutes} 分 {secs} 秒（截至快照时点）"


def build_snapshot(data: Optional[dict] = None) -> dict:
    """构造默认实测聚合快照；data 可覆盖顶层或合并 mirror/cairn/bus 子字段。"""
    snap = deepcopy(DEFAULT_SNAPSHOT)
    data = data or {}
    if not isinstance(data, dict):
        raise ValueError("snapshot data 必须为 JSON 对象")
    for key, value in data.items():
        if key in ("mirror", "cairn", "bus", "redaction") and isinstance(value, dict):
            snap[key].update(deepcopy(value))
        elif key not in ("chain", "initial_events"):
            snap[key] = deepcopy(value)
    fc = snap["mirror"].get("attest_files", 5283)
    snap["mirror"].setdefault("manifest", {})["file_count"] = int(fc)
    snap["bus"]["silence_label"] = _silence_label(snap["bus"], snap["generated_at"])
    return snap


def build_initial_chain(snapshot: Optional[dict] = None) -> list[dict]:
    """生成 >= 4 条真实治理/握手/本轮包事件的初始演示链。"""
    snap = snapshot or build_snapshot()
    fc = snap["mirror"].get("manifest", {}).get("file_count", snap["mirror"].get("attest_files"))
    specs = [
        (
            "2026-12-31T13:44:00+08:00",
            "governance.baseline",
            "沈铎 (workbuddy-hy4)",
            {
                "model": "Kimi-K3.2-Flash",
                "doc1_cloud_version": 183,
                "doc2_cloud_version": 7,
                "scope_mode": "HOLD",
                "rule": "只读脱敏底本；不拉取未脱敏云端原文；凭据零回显",
            },
        ),
        (
            "2026-12-31T13:45:00+08:00",
            "tree.attest.readonly",
            "stream_tree",
            {
                "mirror_head": snap["mirror"]["head"],
                "file_count": fc,
                "read_only": True,
                "cairn_head": snap["cairn"]["head"],
            },
        ),
        (
            "2026-12-31T13:46:00+08:00",
            "outbox.saga.guardrail",
            "outbox_relay",
            {
                "dlq_replay": "non-destructive (original preserved)",
                "saga_compensation": "AWAITING_APPROVAL only",
                "external_side_effect": False,
            },
        ),
        (
            "2026-12-31T13:47:00+08:00",
            "package.increment.sdd",
            "gstack-product-reviewer",
            {
                "package": "a2a_bridge_hy4",
                "modules": [
                    "stream_tree",
                    "secret_guard",
                    "liveness_audit",
                    "adapter_health",
                    "outbox_relay",
                    "panel/build_panel",
                ],
                "sdd": "spec-first (## 关键函数 ↔ def 对齐)",
                "license": "AGPL-3.0 (code) / CC BY-SA 4.0 (docs)",
            },
        ),
        (
            "2026-12-31T13:48:00+08:00",
            "handshake.proposal.offline",
            "workbuddy-hy4",
            {
                "handshake_id": "OPL-OFFLINE-20261231",
                "peer_label": "qtorrent 观测站（本地替代演练，非对端实连）",
                "external_url_reachable_1226": False,
                "external_sent": False,
            },
        ),
    ]
    chain: list[dict] = []
    prev = "GENESIS"
    for i, (ts, typ, actor, params) in enumerate(specs, 1):
        entry = make_entry(i, ts, typ, actor, params, prev)
        chain.append(entry)
        prev = entry["hash"]
    return chain


# 纯 JS SHA-256（UTF-8）与链校验核心：无外部依赖，file:// 与 http:// 均可运行。
JS_CORE = r"""
// SHA256_PURE_BEGIN
function rotr32(x, n) { return (x >>> n) | (x << (32 - n)); }
function utf8Bytes(str) {
  if (typeof TextEncoder !== "undefined") return new TextEncoder().encode(str);
  var bin = unescape(encodeURIComponent(str));
  var out = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
function sha256Hex(input) {
  var K = [
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
  ];
  var bytes = utf8Bytes(String(input));
  var total = Math.ceil((bytes.length + 9) / 64) * 64;
  var msg = new Uint8Array(total);
  msg.set(bytes);
  msg[bytes.length] = 0x80;
  var view = new DataView(msg.buffer);
  view.setUint32(total - 8, Math.floor(bytes.length / 536870912));
  view.setUint32(total - 4, (bytes.length * 8) >>> 0);
  var h0=0x6a09e667,h1=0xbb67ae85,h2=0x3c6ef372,h3=0xa54ff53a,
      h4=0x510e527f,h5=0x9b05688c,h6=0x1f83d9ab,h7=0x5be0cd19;
  var w = new Uint32Array(64);
  for (var off = 0; off < total; off += 64) {
    for (var i = 0; i < 16; i++) w[i] = view.getUint32(off + i * 4);
    for (var j = 16; j < 64; j++) {
      var x = w[j - 15], y = w[j - 2];
      var s0 = rotr32(x, 7) ^ rotr32(x, 18) ^ (x >>> 3);
      var s1 = rotr32(y, 17) ^ rotr32(y, 19) ^ (y >>> 10);
      w[j] = (w[j - 16] + s0 + w[j - 7] + s1) >>> 0;
    }
    var a=h0,b=h1,c=h2,d=h3,e=h4,f=h5,g=h6,h=h7;
    for (var k = 0; k < 64; k++) {
      var S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
      var ch = (e & f) ^ ((~e) & g);
      var t1 = (h + S1 + ch + K[k] + w[k]) >>> 0;
      var S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
      var maj = (a & b) ^ (a & c) ^ (b & c);
      var t2 = (S0 + maj) >>> 0;
      h=g; g=f; f=e; e=(d+t1)>>>0; d=c; c=b; b=a; a=(t1+t2)>>>0;
    }
    h0=(h0+a)>>>0; h1=(h1+b)>>>0; h2=(h2+c)>>>0; h3=(h3+d)>>>0;
    h4=(h4+e)>>>0; h5=(h5+f)>>>0; h6=(h6+g)>>>0; h7=(h7+h)>>>0;
  }
  return [h0,h1,h2,h3,h4,h5,h6,h7].map(function(v){ return v.toString(16).padStart(8, "0"); }).join("");
}
// SHA256_PURE_END

function canonicalPayload(e) {
  return JSON.stringify({seq: e.seq, ts: e.ts, type: e.type, actor: e.actor, params: e.params, prev_hash: e.prev_hash});
}
function computeEntryHash(e) {
  return sha256Hex(canonicalPayload(e));
}
function makeEntryJs(seq, ts, type_, actor, params, prevHash) {
  var e = {seq: seq, ts: ts, type: type_, actor: actor, params: params, prev_hash: prevHash || "GENESIS"};
  e.hash = computeEntryHash(e);
  return e;
}
function verifyChainJs(chain) {
  if (!Array.isArray(chain) || chain.length === 0) {
    return {ok: false, checked: 0, length: 0, error: "链为空或不是数组"};
  }
  for (var i = 0; i < chain.length; i++) {
    var e = chain[i];
    if (!e || typeof e !== "object") return {ok: false, checked: i, length: chain.length, error: "条目非对象", failedIndex: i};
    if (e.seq !== i + 1) return {ok: false, checked: i, length: chain.length, error: "seq 不连续: " + e.seq, failedIndex: i};
    var expectedPrev = i === 0 ? "GENESIS" : chain[i - 1].hash;
    if (e.prev_hash !== expectedPrev) return {ok: false, checked: i, length: chain.length, error: "prev_hash 断裂于 seq=" + e.seq, failedIndex: i};
    if (!/^[0-9a-f]{64}$/.test(e.hash)) return {ok: false, checked: i, length: chain.length, error: "hash 格式错误", failedIndex: i};
    if (computeEntryHash(e) !== e.hash) return {ok: false, checked: i, length: chain.length, error: "SHA-256 不匹配于 seq=" + e.seq, failedIndex: i};
  }
  return {ok: true, checked: chain.length, length: chain.length, headHash: chain[chain.length - 1].hash, error: null};
}
"""


def _js_json(obj: Any) -> str:
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def render_html(snapshot: dict, chain: list[dict]) -> str:
    """渲染单文件自包含离线 HTML；初始链不合法时拒绝生成。"""
    ok, info = verify_chain(chain)
    if not ok:
        raise ValueError(f"初始链校验失败，拒绝渲染: {info['error']}")
    snap_json = _js_json(snapshot)
    chain_json = _js_json(chain)
    html = r"""<!DOCTYPE html>
<!-- SPDX-License-Identifier: AGPL-3.0 -->
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:;">
<title>OpenPlanLink A2A 实时推演与离线握手面板 · Panel v1</title>
<style>
:root {
  --bg: #f4f6fa; --surface: #ffffff; --surface-2: #f8fafc; --text: #162033;
  --muted: #55637a; --border: #d9e1ee; --accent: #1d4ed8; --accent-soft: #e8f0ff;
  --ok: #15803d; --ok-bg: #e9f8ee; --warn: #b45309; --warn-bg: #fef5e7;
  --bad: #b91c1c; --bad-bg: #fdecec; --mono: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", monospace;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0f172a; --surface: #172033; --surface-2: #1e293b; --text: #e5edf9;
    --muted: #9fb0c9; --border: #2e3b52; --accent: #60a5fa; --accent-soft: #1e3a68;
    --ok: #4ade80; --ok-bg: #123524; --warn: #fbbf24; --warn-bg: #3b2b0d;
    --bad: #f87171; --bad-bg: #451b1b;
  }
}
:root[data-theme="dark"] {
  --bg: #0f172a; --surface: #172033; --surface-2: #1e293b; --text: #e5edf9;
  --muted: #9fb0c9; --border: #2e3b52; --accent: #60a5fa; --accent-soft: #1e3a68;
  --ok: #4ade80; --ok-bg: #123524; --warn: #fbbf24; --warn-bg: #3b2b0d;
  --bad: #f87171; --bad-bg: #451b1b;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text); font: 14px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif; }
main { max-width: 1180px; margin: 0 auto; padding: 24px 20px 56px; }
header.hero { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 22px 24px; margin-bottom: 18px; }
h1 { margin: 0 0 8px; font-size: 22px; line-height: 1.35; }
h2 { margin: 0 0 12px; font-size: 17px; }
.sub { color: var(--muted); margin: 4px 0 12px; }
.demo-banner { background: var(--warn-bg); color: var(--warn); border: 1px solid var(--warn); font-weight: 700; border-radius: 8px; padding: 10px 14px; display: inline-block; }
.header-actions { float: right; }
button { cursor: pointer; border: 1px solid var(--border); background: var(--surface); color: var(--text); border-radius: 7px; padding: 8px 13px; font-weight: 600; font-size: 13px; }
button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
button:hover { filter: brightness(0.97); }
.grid4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 18px; }
.card { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 18px; margin-bottom: 18px; }
.grid4 .card { margin-bottom: 0; }
.kpi { font-size: 22px; font-weight: 750; margin: 4px 0; font-family: var(--mono); word-break: break-all; }
.kpi-small { font-size: 14px; font-weight: 700; margin: 4px 0; word-break: break-all; }
.muted { color: var(--muted); font-size: 12px; }
.mono { font-family: var(--mono); }
.badge { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 12px; font-weight: 700; }
.badge.ok { background: var(--ok-bg); color: var(--ok); }
.badge.warn { background: var(--warn-bg); color: var(--warn); }
.badge.bad { background: var(--bad-bg); color: var(--bad); }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
th { background: var(--surface-2); color: var(--muted); font-weight: 700; position: sticky; top: 0; }
tr.bad-row { background: var(--bad-bg); }
.scroll { overflow-x: auto; max-height: 420px; overflow-y: auto; border: 1px solid var(--border); border-radius: 8px; }
.notice { background: var(--accent-soft); border-left: 4px solid var(--accent); padding: 10px 12px; border-radius: 6px; margin-bottom: 14px; font-weight: 600; }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 14px; margin-bottom: 12px; }
label { display: block; font-size: 12px; color: var(--muted); font-weight: 700; margin-bottom: 4px; }
input, textarea, select { width: 100%; padding: 8px 10px; border: 1px solid var(--border); border-radius: 7px; background: var(--surface-2); color: var(--text); font: 13px var(--mono); }
textarea { min-height: 78px; resize: vertical; }
.span2 { grid-column: span 2; }
.toolbar { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
.steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin: 12px 0; }
.step { border: 1px solid var(--border); background: var(--surface-2); border-radius: 10px; padding: 12px; }
.step.active { border-color: var(--accent); background: var(--accent-soft); }
.step.done { border-color: var(--ok); }
.step-title { font-weight: 800; font-size: 14px; margin-bottom: 6px; }
#handshake-log { white-space: pre-wrap; background: var(--surface-2); padding: 10px; border-radius: 8px; min-height: 54px; font: 12px var(--mono); }
footer { color: var(--muted); font-size: 12px; text-align: center; margin-top: 20px; }
@media (max-width: 980px) { .grid4 { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 620px) { .grid4, .steps, .form-grid { grid-template-columns: 1fr; } .span2 { grid-column: span 1; } .header-actions { float: none; margin-bottom: 10px; } }
</style>
</head>
<body>
<main>
  <header class="hero">
    <div class="header-actions"><button id="btn-theme" type="button">切换浅/深色</button></div>
    <h1>OpenPlanLink A2A 实时推演与离线握手面板 · Panel v1</h1>
    <div class="sub">单文件自包含 · 零外链脚本 · 零网络请求 · 浏览器本地复算 Panel v1 哈希链</div>
    <div class="demo-banner">DEMO_KEY 仅用于前端演示，非生产鉴权</div>
    <div class="sub" id="meta-line" style="margin-top:12px;margin-bottom:0;"></div>
  </header>

  <section class="grid4" aria-label="概览指标">
    <div class="card">
      <div class="muted">① 双仓同步状态与 HEAD</div>
      <div class="kpi" id="kpi-sync"></div>
      <div class="kpi-small" id="kpi-sync-cairn"></div>
      <div class="muted">ahead / behind 均为 0 仅代表该时点快照，不代推他席提交</div>
    </div>
    <div class="card">
      <div class="muted">② 树 Merkle 根与文件数</div>
      <div class="kpi" id="kpi-files"></div>
      <div class="kpi-small mono" id="kpi-root"></div>
      <div class="muted" id="kpi-root-note"></div>
    </div>
    <div class="card">
      <div class="muted">③ 总线最新 seq 与静默时长</div>
      <div class="kpi" id="kpi-seq"></div>
      <div class="kpi-small" id="kpi-silence"></div>
      <div class="muted" id="kpi-bus-note"></div>
    </div>
    <div class="card">
      <div class="muted">④ 云文档版本与明文凭据脱敏告警</div>
      <div class="kpi" id="kpi-docs"></div>
      <div class="kpi-small"><span class="badge warn">脱敏告警 · 原凭据候裁定</span></div>
      <div class="muted" id="kpi-redaction"></div>
    </div>
  </section>

  <section class="card">
    <h2>席位三平面状态（进程 / 总线 emit / Git 同步）</h2>
    <div class="notice">进程存活 ≠ 总线活跃 ≠ 远端同步</div>
    <div class="scroll">
      <table>
        <thead><tr><th>席位</th><th>进程平面</th><th>总线 emit 平面</th><th>Git 同步平面</th></tr></thead>
        <tbody id="seat-rows"></tbody>
      </table>
    </div>
  </section>

  <section class="card">
    <h2>Panel v1 审计链浏览器端实时校验</h2>
    <div class="toolbar">
      <span id="chain-status" class="badge ok">校验中…</span>
      <span id="chain-length" class="mono"></span>
      <span id="webcrypto-status" class="muted"></span>
    </div>
    <div class="toolbar">
      <button id="btn-reset" type="button">重置为初始链</button>
      <span class="muted">契约：seq,ts,type,actor,params,prev_hash,hash · 首条 prev_hash=GENESIS · SHA-256 紧凑 UTF-8 JSON</span>
    </div>
    <div class="scroll">
      <table>
        <thead><tr><th>seq</th><th>type / actor</th><th>ts</th><th>prev_hash</th><th>hash（前缀 + 重算状态）</th></tr></thead>
        <tbody id="chain-rows"></tbody>
      </table>
    </div>

    <h2 style="margin-top:20px;">追加推演事件（浏览器端实时算哈希）</h2>
    <div class="form-grid">
      <div><label for="in-actor">actor（署名/席位）</label><input id="in-actor" value="workbuddy-hy4 (browser-demo)"></div>
      <div><label for="in-type">type（事件类型）</label><input id="in-type" value="scenario.deduction"></div>
      <div class="span2"><label for="in-params">params（JSON 对象/任意 JSON；非 JSON 文本将包装为 {"text": ...}）</label><textarea id="in-params">{"scenario": "适配器超时自动回退", "expected": "health 降级 + 审计链新增一条记录", "external_effect": false}</textarea></div>
    </div>
    <div class="toolbar">
      <button id="btn-append" class="primary" type="button">追加推演事件</button>
      <span id="append-hint" class="muted"></span>
    </div>
  </section>

  <section class="card">
    <h2>离线握手演练</h2>
    <p class="muted">模拟提案 → 核验 → 回执三段握手并写入上方演示链。仅浏览器本地内存状态迁移：不连接任何远端、不触发 IM/Server酱推送、不构成对外承诺。</p>
    <div class="form-grid">
      <div><label for="hs-peer">对端标签（仅演示）</label><input id="hs-peer" value="observatory-peer (offline-label)"></div>
      <div><label for="hs-proposer">提案席 actor</label><input id="hs-proposer" value="workbuddy-hy4"></div>
    </div>
    <div class="steps">
      <div class="step" id="hs-step-1"><div class="step-title">1 · 提案 proposal</div><div class="muted">生成握手 ID、指针标签与禁则声明</div></div>
      <div class="step" id="hs-step-2"><div class="step-title">2 · 核验 verify</div><div class="muted">本地重算哈希链与提案参数一致性</div></div>
      <div class="step" id="hs-step-3"><div class="step-title">3 · 回执 receipt</div><div class="muted">写入本地回执事件并标注未外发</div></div>
    </div>
    <div class="toolbar">
      <button id="btn-handshake" class="primary" type="button">运行三段离线握手</button>
      <span id="handshake-state" class="badge warn">未开始</span>
    </div>
    <div id="handshake-log">等待演练…</div>
  </section>

  <footer>代码 AGPL-3.0 · 文档 CC BY-SA 4.0 · Panel v1 离线推演面板（演示数据非实时轮询）</footer>
</main>
<script>
"use strict";
const DEMO_KEY = "DEMO_KEY_LOCAL_ONLY";
const SNAPSHOT = __SNAPSHOT_JSON__;
const INITIAL_CHAIN = __CHAIN_JSON__;
let chain = INITIAL_CHAIN.map(function(e){ return JSON.parse(JSON.stringify(e)); });

__JS_CORE__

function esc(s) {
  return String(s).replace(/[&<>"']/g, function(c){ return ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]); });
}
function shortHash(h) { return (h && h.length > 14) ? h.slice(0, 12) + "…" + h.slice(-6) : String(h); }

function renderSnapshot() {
  document.getElementById("meta-line").textContent = "快照生成时点：" + SNAPSHOT.generated_at + " · 席位：沈铎 (workbuddy-hy4) · 模型：Kimi-K3.2-Flash · DEMO_KEY=" + DEMO_KEY;
  document.getElementById("kpi-sync").textContent = "mirror " + SNAPSHOT.mirror.head + " ↔ " + SNAPSHOT.mirror.remote_head;
  document.getElementById("kpi-sync-cairn").textContent = "cairn " + SNAPSHOT.cairn.head + " ↔ " + SNAPSHOT.cairn.remote_head + " (0/0)";
  var fc = (SNAPSHOT.mirror.manifest && SNAPSHOT.mirror.manifest.file_count) || SNAPSHOT.mirror.attest_files;
  document.getElementById("kpi-files").textContent = Number(fc).toLocaleString() + " 文件";
  document.getElementById("kpi-root").textContent = shortHash(SNAPSHOT.mirror.merkle_root);
  document.getElementById("kpi-root").title = SNAPSHOT.mirror.merkle_root;
  document.getElementById("kpi-root-note").textContent = SNAPSHOT.mirror.note || "";
  document.getElementById("kpi-seq").textContent = "seq " + SNAPSHOT.bus.seq;
  document.getElementById("kpi-silence").textContent = "静默 " + (SNAPSHOT.bus.silence_label || SNAPSHOT.bus.last_ts);
  document.getElementById("kpi-bus-note").textContent = SNAPSHOT.bus.note + "（" + SNAPSHOT.bus.last_ts + "）";
  document.getElementById("kpi-docs").textContent = (SNAPSHOT.docs || []).map(function(d){ return d.name + " v" + d.cloud_version; }).join(" / ");
  document.getElementById("kpi-redaction").textContent = (SNAPSHOT.redaction && SNAPSHOT.redaction.note) || "";
  var tb = document.getElementById("seat-rows");
  tb.innerHTML = (SNAPSHOT.seats || []).map(function(s){
    return "<tr><td class='mono'>" + esc(s.seat) + "</td><td>" + esc(s.process) + "</td><td>" + esc(s.bus) + "</td><td>" + esc(s.git) + "</td></tr>";
  }).join("");
}

function renderChain() {
  var res = verifyChainJs(chain);
  var st = document.getElementById("chain-status");
  st.textContent = res.ok ? ("PASS · 全链 " + res.length + " 条哈希复算一致") : ("FAIL · " + res.error);
  st.className = "badge " + (res.ok ? "ok" : "bad");
  document.getElementById("chain-length").textContent = "当前链长 = " + chain.length + " · head = " + shortHash(chain.length ? chain[chain.length - 1].hash : "");
  var tb = document.getElementById("chain-rows");
  tb.innerHTML = chain.map(function(e, i){
    var bad = !res.ok && res.failedIndex !== undefined && i >= res.failedIndex;
    return "<tr class='" + (bad ? "bad-row" : "") + "'><td class='mono'>" + e.seq + "</td>" +
      "<td><span class='mono'>" + esc(e.type) + "</span><br><span class='muted'>" + esc(e.actor) + "</span></td>" +
      "<td class='mono'>" + esc(e.ts) + "</td>" +
      "<td class='mono' title='" + esc(e.prev_hash) + "'>" + esc(shortHash(e.prev_hash)) + "</td>" +
      "<td class='mono' title='" + esc(e.hash) + "'>" + esc(shortHash(e.hash)) + "</td></tr>";
  }).join("");

  if (window.crypto && window.crypto.subtle && window.TextEncoder) {
    Promise.all(chain.map(function(e){
      var bytes = new TextEncoder().encode(canonicalPayload(e));
      return crypto.subtle.digest("SHA-256", bytes).then(function(buf){
        return Array.from(new Uint8Array(buf)).map(function(b){ return b.toString(16).padStart(2, "0"); }).join("");
      });
    })).then(function(digests){
      var same = digests.every(function(d, i){ return d === chain[i].hash; });
      document.getElementById("webcrypto-status").textContent = same ? "（WebCrypto 独立复核一致）" : "（WebCrypto 复核不一致，以 FAIL 复核）";
    }).catch(function(){ document.getElementById("webcrypto-status").textContent = "（当前上下文未开放 WebCrypto，已由内置纯 JS SHA-256 完成校验）"; });
  } else {
    document.getElementById("webcrypto-status").textContent = "（内置纯 JS SHA-256 校验，不依赖 file:// 下的 WebCrypto）";
  }
}

function parseParams(raw) {
  try { return JSON.parse(raw); } catch (_) { return {text: raw}; }
}
function appendEvent(type_, actor, params) {
  var prev = chain.length ? chain[chain.length - 1].hash : "GENESIS";
  var seq = chain.length ? chain[chain.length - 1].seq + 1 : 1;
  var e = makeEntryJs(seq, new Date().toISOString(), type_, actor, params, prev);
  chain.push(e);
  renderChain();
  return e;
}

document.getElementById("btn-theme").addEventListener("click", function(){
  var cur = document.documentElement.getAttribute("data-theme");
  document.documentElement.setAttribute("data-theme", cur === "dark" ? "light" : "dark");
});
document.getElementById("btn-reset").addEventListener("click", function(){
  chain = INITIAL_CHAIN.map(function(e){ return JSON.parse(JSON.stringify(e)); });
  renderChain();
  document.getElementById("append-hint").textContent = "已重置为初始链。";
});
document.getElementById("btn-append").addEventListener("click", function(){
  var actor = document.getElementById("in-actor").value.trim() || "anonymous-demo";
  var type_ = document.getElementById("in-type").value.trim() || "scenario.custom";
  var params = parseParams(document.getElementById("in-params").value);
  var e = appendEvent(type_, actor, params);
  document.getElementById("append-hint").textContent = "已追加 seq=" + e.seq + "，hash=" + e.hash.slice(0, 16) + "…";
});

document.getElementById("btn-handshake").addEventListener("click", function(){
  var peer = document.getElementById("hs-peer").value.trim() || "offline-peer";
  var actor = document.getElementById("hs-proposer").value.trim() || "workbuddy-hy4";
  var hid = "OFFLINE-" + Date.now().toString(36).toUpperCase();
  var steps = [document.getElementById("hs-step-1"), document.getElementById("hs-step-2"), document.getElementById("hs-step-3")];
  steps.forEach(function(s){ s.className = "step"; });
  var logs = [];
  var state = document.getElementById("handshake-state");

  steps[0].className = "step active";
  var p = appendEvent("handshake.proposal", actor, {handshake_id: hid, peer_label: peer, terms: "互挂指针 / 双端回核 / 断链报警（本地提案）", external_sent: false});
  steps[0].className = "step done";
  logs.push("[1 proposal] seq=" + p.seq + " id=" + hid + " hash=" + p.hash.slice(0, 12));

  steps[1].className = "step active";
  var check = verifyChainJs(chain);
  var v = appendEvent("handshake.verify", actor + " -> local-verifier", {handshake_id: hid, ref_seq: p.seq, chain_verify: check.ok ? "PASS" : "FAIL", signature_check: "DEMO_ONLY (生产须服务端验签)"});
  steps[1].className = "step done";
  logs.push("[2 verify] seq=" + v.seq + " chain=" + (check.ok ? "PASS" : "FAIL") + " hash=" + v.hash.slice(0, 12));

  steps[2].className = "step active";
  var r = appendEvent("handshake.receipt", actor + " (local-echo)", {handshake_id: hid, ref_seq: v.seq, ack: "LOCAL_DEMO_ACK", delivered_to_external: false, note: "未向对端发送；正式握手须双端机主拍板"});
  steps[2].className = "step done";
  logs.push("[3 receipt] seq=" + r.seq + " local_ack=LOCAL_DEMO_ACK external_sent=false hash=" + r.hash.slice(0, 12));

  state.textContent = "本地三段握手完成（未外发）";
  state.className = "badge ok";
  document.getElementById("handshake-log").textContent = logs.join("\n");
});

renderSnapshot();
renderChain();
</script>
</body>
</html>
"""
    return (
        html.replace("__SNAPSHOT_JSON__", snap_json)
        .replace("__CHAIN_JSON__", chain_json)
        .replace("__JS_CORE__", JS_CORE)
    )


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="生成 Panel v1 实时推演与离线握手单文件面板")
    parser.add_argument("--data", default=None, help="快照 JSON 文件路径（可含 chain 或 initial_events）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出 HTML 路径（默认写入包内 panel/dist/index.html）")
    args = parser.parse_args(argv)

    data: dict[str, Any] = {}
    if args.data:
        with open(args.data, encoding="utf-8-sig") as f:
            loaded = json.load(f)
        if not isinstance(loaded, dict):
            parser.error("--data JSON 顶层必须为对象")
        data = loaded

    snapshot = build_snapshot(data)
    if isinstance(data.get("chain"), list):
        chain = data["chain"]
    elif isinstance(data.get("initial_events"), list):
        chain = []
        prev = "GENESIS"
        for i, item in enumerate(data["initial_events"], 1):
            entry = make_entry(
                i,
                item.get("ts", snapshot["generated_at"]),
                item["type"],
                item["actor"],
                item.get("params", {}),
                prev,
            )
            chain.append(entry)
            prev = entry["hash"]
    else:
        chain = build_initial_chain(snapshot)

    html_text = render_html(snapshot, chain)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_text, encoding="utf-8", newline="\n")
    print(json.dumps({"ok": True, "out": str(out), "chain_length": len(chain), "bytes": len(html_text.encode("utf-8"))}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
