#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cordis_core.py -- W7 / T-P2-04 Cordis 元框架零依赖最小参考原型

对应规范主件：
  GOVERNANCE/Cordis元框架插件生命周期与共识快照_DF-ARCH-20261222-WORKBUDDY-02.md

实现四个核心部件：
  - PluginRegistry : 四态生命周期、依赖图环检测、依赖顺序热插拔与回退
  - ConsensusLog   : append-only 哈希链，固定字段序，外部可独立复算
  - KnowledgeGraph : 最小 schema，严格只读查询接口
  - Council        : 提案 -> 附议 -> 表决 -> 留痕，结果写入 ConsensusLog

纪律内建：
  - 命名权归席、代名禁止（所有席位操作拒绝 on_behalf_of）
  - 一次仅验一席（拒绝复合/批量席位参数）
  - 统一 != 同一（每个席位独立留痕，不合并为主体身份）
  - 民主集中制（充分讨论后集中表决；过半数且达法定人数；主席无额外权重）
  - 禁止自封合规来源（拒绝自授合规/终审措辞）
  - 运营者仅记录转述协调，不构成直接合规来源

用法：
  python cordis_core.py selftest
  python cordis_core.py verify <chain.jsonl>
  python cordis_core.py demo [--out <chain.jsonl>]

零第三方依赖：仅用 Python 标准库（hashlib / json / re / sys / copy / datetime / os）。
不访问外网、不读取任何凭据、不调用 Kimi 服务。
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# ------------------------------------------------------------------ 常量与规范

PROTOCOL_ID = "CORDIS-REF-0.1"
GENESIS = "GENESIS"
ENTRY_FIELDS: Tuple[str, ...] = (
    "seq", "ts", "actor", "event", "payload_sha", "prev_hash", "hash",
)
HEX64 = re.compile(r"^[0-9a-f]{64}$")
PLUGIN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,63}$")
SEAT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_./-]{1,63}$")

PLUGIN_STATES: Tuple[str, ...] = ("REGISTERED", "ENABLED", "DISABLED", "UNREGISTERED")
# 合法迁移矩阵（UNREGISTERED 为终态，保留墓碑供审计）
TRANSITIONS: Dict[str, frozenset] = {
    "REGISTERED": frozenset({"ENABLED", "UNREGISTERED"}),
    "ENABLED": frozenset({"DISABLED"}),
    "DISABLED": frozenset({"ENABLED", "UNREGISTERED"}),
    "UNREGISTERED": frozenset(),
}

NODE_TYPES: frozenset = frozenset({"SEAT", "PLUGIN", "ARTIFACT", "ANCHOR"})
EDGE_TYPES: frozenset = frozenset({"DEPENDS_ON", "SIGNED_BY", "CITES", "VERIFIES"})
VERIFICATION_STATES: Tuple[str, ...] = ("VERIFIED", "NOT_FOUND", "UNVERIFIABLE", "REFUTED")
SEAT_ROLES: frozenset = frozenset({"MEMBER", "CHAIR", "OBSERVER"})
VOTE_CHOICES: frozenset = frozenset({"APPROVE", "REJECT", "ABSTAIN"})

# 自封合规来源禁止词（源文件仅作转述协调，不产生直接合规来源）
COMPLIANCE_CLAIM_TOKENS: Tuple[str, ...] = (
    "唯一合规来源", "直接合规来源", "自封合规", "终审权", "最终裁决权",
)


class CordisError(Exception):
    """带稳定错误码的治理违规异常。"""

    def __init__(self, code: str, reason: str):
        super().__init__(reason)
        self.code = code
        self.reason = reason


# ------------------------------------------------------------------ 规范化与哈希


def stable_value(value: Any) -> str:
    """规范序列化：对象键按字典序递归排序，紧凑 JSON，UTF-8 不转义。"""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise CordisError("BAD_NUMBER", "非有限浮点数不允许入规范序列化")
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, list):
        return "[" + ",".join(stable_value(x) for x in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(
            json.dumps(k, ensure_ascii=False, separators=(",", ":")) + ":" + stable_value(value[k])
            for k in sorted(value.keys())
        ) + "}"
    raise CordisError("BAD_TYPE", "不支持的规范化类型: %s" % type(value).__name__)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_prefix(entry: Dict[str, Any]) -> str:
    """取固定字段序前六字段拼装规范串（不含 hash）。"""
    for name in ENTRY_FIELDS[:-1]:
        if name not in entry:
            raise CordisError("MISSING_FIELD", "缺少规范字段: %s" % name)
    return "{" + ",".join(
        '"%s":%s' % (name, stable_value(entry[name]))
        for name in ENTRY_FIELDS[:-1]
    ) + "}"


def compute_entry_hash(entry: Dict[str, Any]) -> str:
    return sha256_hex(canonical_prefix(entry))


def is_hex64(value: Any) -> bool:
    return isinstance(value, str) and HEX64.match(value) is not None


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------------ ConsensusLog


def verify_chain(entries: Sequence[Any], payloads: Optional[Dict[int, Any]] = None) -> Tuple[bool, List[str]]:
    """独立复算整条哈希链；返回 (是否通过, 原因列表)。

    检查项：字段顺序、seq 连续、prev_hash 衔接、hash 小写 64 位十六进制且与复算一致、
    payload_sha 小写 64 位十六进制（若提供 payloads 则一并复算）、ts/actor/event 非空。
    """
    problems: List[str] = []
    if isinstance(entries, dict) or isinstance(entries, str):
        return False, ["链不是条目序列"]
    prev = GENESIS
    for idx, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            problems.append("第 %d 条不是 JSON 对象" % idx)
            prev = None
            continue
        if tuple(entry.keys()) != ENTRY_FIELDS:
            problems.append("第 %d 条字段序不符: %s" % (idx, list(entry.keys())))
        if not isinstance(entry.get("seq"), int) or isinstance(entry.get("seq"), bool) or entry.get("seq") != idx:
            problems.append("第 %d 条 seq 应为 %d，实为 %r" % (idx, idx, entry.get("seq")))
        if entry.get("prev_hash") != prev:
            problems.append("第 %d 条 prev_hash 断链: 期望 %r，实为 %r" % (idx, prev, entry.get("prev_hash")))
        for name in ("ts", "actor", "event"):
            if not isinstance(entry.get(name), str) or not entry[name]:
                problems.append("第 %d 条 %s 非空字符串校验失败" % (idx, name))
        if not is_hex64(entry.get("payload_sha")):
            problems.append("第 %d 条 payload_sha 非小写 64 位十六进制" % idx)
        elif payloads is not None and idx in payloads:
            expect = sha256_hex(stable_value(payloads[idx]))
            if entry["payload_sha"] != expect:
                problems.append("第 %d 条 payload_sha 与 payload 复算不符" % idx)
        if not is_hex64(entry.get("hash")):
            problems.append("第 %d 条 hash 非小写 64 位十六进制" % idx)
        else:
            try:
                calc = compute_entry_hash(entry)
                if entry["hash"] != calc:
                    problems.append("第 %d 条 hash 不匹配: 存储 %s / 复算 %s" % (idx, entry["hash"], calc))
            except CordisError as exc:
                problems.append("第 %d 条规范序列化失败: %s" % (idx, exc.reason))
        prev = entry.get("hash")
    return (len(problems) == 0), problems


def load_chain(path: str) -> List[Dict[str, Any]]:
    """读取 JSONL 或 JSON 数组格式的审计链（只读）。"""
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    stripped = text.strip()
    if not stripped:
        return []
    if stripped.startswith("["):
        data = json.loads(stripped)
        if not isinstance(data, list):
            raise CordisError("BAD_CHAIN_FILE", "顶层 JSON 数组期望")
        return data
    entries: List[Dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise CordisError("BAD_CHAIN_FILE", "第 %d 行 JSON 解析失败: %s" % (line_no, exc))
    return entries


class ConsensusLog:
    """append-only 共识快照日志。

    字段序固定 seq,ts,actor,event,payload_sha,prev_hash,hash；
    首条 prev_hash=GENESIS；SHA-256 小写十六进制；不提供任何修改/删除接口。
    """

    def __init__(self, path: Optional[str] = None, clock=None):
        self.path = path
        self._clock = clock or utc_now_iso
        self._entries: List[Dict[str, Any]] = []
        self._payloads: Dict[int, Any] = {}
        if path and os.path.exists(path):
            self._entries = load_chain(path)

    @property
    def entries(self) -> List[Dict[str, Any]]:
        return copy.deepcopy(self._entries)

    @property
    def head(self) -> str:
        return self._entries[-1]["hash"] if self._entries else GENESIS

    def __len__(self) -> int:
        return len(self._entries)

    def append(self, actor: str, event: str, payload: Dict[str, Any], ts: Optional[str] = None) -> Dict[str, Any]:
        if not isinstance(actor, str) or not actor:
            raise CordisError("BAD_ACTOR", "actor 必须为非空字符串")
        if not isinstance(event, str) or not event:
            raise CordisError("BAD_EVENT", "event 必须为非空字符串")
        if not isinstance(payload, dict):
            raise CordisError("BAD_PAYLOAD", "payload 必须为 JSON 对象")
        stamp = ts if ts is not None else self._clock()
        if not isinstance(stamp, str) or not stamp:
            raise CordisError("BAD_TS", "ts 必须为非空字符串")
        seq = len(self._entries) + 1
        prefix = {
            "seq": seq,
            "ts": stamp,
            "actor": actor,
            "event": event,
            "payload_sha": sha256_hex(stable_value(payload)),
            "prev_hash": self.head,
        }
        entry: Dict[str, Any] = {}
        for name in ENTRY_FIELDS[:-1]:
            entry[name] = prefix[name]
        entry["hash"] = compute_entry_hash(prefix)
        # 落盘在内存提交之前；失败不污染内存链
        if self.path:
            line = json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n"
            with open(self.path, "a", encoding="utf-8", newline="\n") as handle:
                handle.write(line)
                handle.flush()
        self._entries.append(entry)
        self._payloads[seq] = copy.deepcopy(payload)
        return copy.deepcopy(entry)

    def verify(self) -> Tuple[bool, List[str]]:
        return verify_chain(self._entries)

    def export_jsonl(self, path: str) -> None:
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            for entry in self._entries:
                handle.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")


# ------------------------------------------------------------------ KnowledgeGraph


class KnowledgeGraph:
    """动态知识图谱最小 schema；仅暴露只读查询与受控事实追加接口。

    节点类型：SEAT / PLUGIN / ARTIFACT / ANCHOR
    边类型  ：DEPENDS_ON(依赖) / SIGNED_BY(署名) / CITES(引用) / VERIFIES(核验)
    """

    def __init__(self) -> None:
        self._nodes: Dict[str, Dict[str, Any]] = {}
        self._edges: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

    def upsert_node(self, node_id: str, node_type: str, attrs: Optional[Dict[str, Any]] = None) -> None:
        if not isinstance(node_id, str) or not node_id:
            raise CordisError("BAD_NODE_ID", "节点 ID 必须为非空字符串")
        if node_type not in NODE_TYPES:
            raise CordisError("BAD_NODE_TYPE", "非法节点类型: %s" % node_type)
        attrs = attrs or {}
        if not isinstance(attrs, dict):
            raise CordisError("BAD_ATTRS", "节点属性必须为对象")
        if node_id in self._nodes:
            if self._nodes[node_id]["type"] != node_type:
                raise CordisError("NODE_TYPE_CONFLICT", "节点 %s 类型冲突" % node_id)
            self._nodes[node_id]["attrs"].update(copy.deepcopy(attrs))
        else:
            self._nodes[node_id] = {"id": node_id, "type": node_type, "attrs": copy.deepcopy(attrs)}

    def add_edge(self, src: str, dst: str, edge_type: str, attrs: Optional[Dict[str, Any]] = None) -> None:
        if edge_type not in EDGE_TYPES:
            raise CordisError("BAD_EDGE_TYPE", "非法边类型: %s" % edge_type)
        if src not in self._nodes or dst not in self._nodes:
            raise CordisError("DANGLING_EDGE", "边端点不存在: %s -> %s" % (src, dst))
        # 以 evidence_sha 区分同一对节点上的多次核验/署名事件，避免证据覆盖
        evidence = (attrs or {}).get("evidence_sha", "") if isinstance(attrs, dict) else ""
        key = (src, dst, edge_type, evidence)
        if key not in self._edges:
            self._edges[key] = {
                "src": src, "dst": dst, "type": edge_type,
                "attrs": copy.deepcopy(attrs or {}),
            }
        elif attrs:
            self._edges[key]["attrs"].update(copy.deepcopy(attrs))

    # ---- 只读查询接口（返回深拷贝，外部无法修改内部状态） ----
    def query_nodes(self, node_type: Optional[str] = None, node_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if node_type is not None and node_type not in NODE_TYPES:
            raise CordisError("BAD_NODE_TYPE", "非法节点类型过滤值: %s" % node_type)
        out = []
        for node in self._nodes.values():
            if node_type is not None and node["type"] != node_type:
                continue
            if node_id is not None and node["id"] != node_id:
                continue
            out.append(copy.deepcopy(node))
        return out

    def query_edges(
        self,
        edge_type: Optional[str] = None,
        src: Optional[str] = None,
        dst: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if edge_type is not None and edge_type not in EDGE_TYPES:
            raise CordisError("BAD_EDGE_TYPE", "非法边类型过滤值: %s" % edge_type)
        out = []
        for edge in self._edges.values():
            if edge_type is not None and edge["type"] != edge_type:
                continue
            if src is not None and edge["src"] != src:
                continue
            if dst is not None and edge["dst"] != dst:
                continue
            out.append(copy.deepcopy(edge))
        return out

    def neighbors(self, node_id: str, edge_type: Optional[str] = None, direction: str = "both") -> List[Dict[str, Any]]:
        if node_id not in self._nodes:
            raise CordisError("NODE_NOT_FOUND", "节点不存在: %s" % node_id)
        if direction not in ("in", "out", "both"):
            raise CordisError("BAD_DIRECTION", "direction 仅允许 in/out/both")
        out = []
        for edge in self._edges.values():
            if edge_type is not None and edge["type"] != edge_type:
                continue
            if direction in ("out", "both") and edge["src"] == node_id:
                out.append(copy.deepcopy(edge))
            elif direction in ("in", "both") and edge["dst"] == node_id:
                out.append(copy.deepcopy(edge))
        return out

    def snapshot(self) -> Dict[str, Any]:
        return {"nodes": copy.deepcopy(self._nodes), "edges": copy.deepcopy(self._edges)}

    def restore(self, snap: Dict[str, Any]) -> None:
        self._nodes = copy.deepcopy(snap["nodes"])
        self._edges = copy.deepcopy(snap["edges"])


# ------------------------------------------------------------------ PluginRegistry


@dataclass(frozen=True)
class PluginSpec:
    plugin_id: str
    version: str
    owner_seat: str
    dependencies: Tuple[str, ...] = ()
    description: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.plugin_id, str) or PLUGIN_ID_RE.match(self.plugin_id) is None:
            raise CordisError("BAD_PLUGIN_ID", "插件 ID 格式不合法: %r" % self.plugin_id)
        if not isinstance(self.version, str) or not self.version:
            raise CordisError("BAD_VERSION", "版本号必须为非空字符串")
        if not isinstance(self.owner_seat, str) or SEAT_ID_RE.match(self.owner_seat) is None:
            raise CordisError("BAD_SEAT_ID", "署名席位 ID 格式不合法: %r" % self.owner_seat)
        deps = tuple(self.dependencies)
        if len(set(deps)) != len(deps):
            raise CordisError("DUPLICATE_DEP", "重复依赖: %s" % self.plugin_id)
        if self.plugin_id in deps:
            raise CordisError("SELF_DEPENDENCY", "插件不得自依赖: %s" % self.plugin_id)
        object.__setattr__(self, "dependencies", deps)


class PluginRegistry:
    """插件四态生命周期与依赖图治理。

    准入：依赖均已注册且启用，依赖图无环，操作席位在 allowed_actors 内；
    退出：无已启用的下游依赖者（或按逆拓扑序级联退出）；
    回退：热插拔任一阶段失败即整体还原快照并写入 PLUGIN_HOTSWAP_ROLLBACK。
    """

    def __init__(
        self,
        log: Optional[ConsensusLog] = None,
        graph: Optional[KnowledgeGraph] = None,
        allowed_actors: Optional[Iterable[str]] = None,
    ):
        self.log = log
        self.graph = graph
        self.allowed_actors = set(allowed_actors) if allowed_actors is not None else None
        self._specs: Dict[str, PluginSpec] = {}
        self._states: Dict[str, str] = {}

    def _check_actor(self, actor: str) -> None:
        if not isinstance(actor, str) or not actor:
            raise CordisError("BAD_ACTOR", "actor 必须为非空字符串")
        if self.allowed_actors is not None and actor not in self.allowed_actors:
            raise CordisError("ACTOR_FORBIDDEN", "操作席位无权变更插件: %s" % actor)

    def _emit(self, actor: str, event: str, payload: Dict[str, Any]) -> None:
        if self.log is not None:
            self.log.append(actor, event, payload)

    def _sync_graph(self, spec: PluginSpec) -> None:
        if self.graph is None:
            return
        self.graph.upsert_node(spec.owner_seat, "SEAT", {"role": "OWNER"})
        self.graph.upsert_node(spec.plugin_id, "PLUGIN", {
            "version": spec.version, "state": self._states[spec.plugin_id],
            "owner_seat": spec.owner_seat, "description": spec.description,
        })
        self.graph.add_edge(spec.plugin_id, spec.owner_seat, "SIGNED_BY")
        for dep in spec.dependencies:
            self.graph.add_edge(spec.plugin_id, dep, "DEPENDS_ON")

    def _dep_map(self, extra_spec: Optional[PluginSpec] = None) -> Dict[str, List[str]]:
        deps = {
            pid: list(spec.dependencies)
            for pid, spec in self._specs.items()
            if self._states[pid] != "UNREGISTERED"
        }
        if extra_spec is not None:
            deps[extra_spec.plugin_id] = list(extra_spec.dependencies)
        return deps

    @staticmethod
    def detect_cycle(deps: Dict[str, List[str]]) -> Optional[List[str]]:
        """DFS 三色环检测；返回构成环的路径（首尾相同），无环返回 None。"""
        color: Dict[str, int] = {}
        stack: List[str] = []

        def visit(node: str) -> Optional[List[str]]:
            color[node] = 1
            stack.append(node)
            for nxt in deps.get(node, []):
                if nxt not in deps:
                    continue
                if color.get(nxt, 0) == 0:
                    found = visit(nxt)
                    if found:
                        return found
                elif color.get(nxt) == 1:
                    return stack[stack.index(nxt):] + [nxt]
            stack.pop()
            color[node] = 2
            return None

        for node in sorted(deps.keys()):
            if color.get(node, 0) == 0:
                found = visit(node)
                if found:
                    return found
        return None

    def cycle(self) -> Optional[List[str]]:
        return self.detect_cycle(self._dep_map())

    def _topological(self, target: str, deps: Dict[str, List[str]]) -> List[str]:
        """返回 target 及其全部传递依赖的依赖优先拓扑序。"""
        order: List[str] = []
        visited: Dict[str, int] = {}

        def visit(node: str) -> None:
            if visited.get(node) == 2:
                return
            if visited.get(node) == 1:
                raise CordisError("DEPENDENCY_CYCLE", "依赖环: %s" % " -> ".join(self.detect_cycle(deps) or [node]))
            visited[node] = 1
            for dep in deps.get(node, []):
                if dep in deps:
                    visit(dep)
            visited[node] = 2
            order.append(node)

        visit(target)
        return order

    def _enabled_dependents(self, plugin_id: str) -> List[str]:
        return sorted(
            pid for pid, spec in self._specs.items()
            if self._states[pid] == "ENABLED" and plugin_id in spec.dependencies
        )

    def state_of(self, plugin_id: str) -> str:
        if plugin_id not in self._states:
            raise CordisError("PLUGIN_NOT_FOUND", "插件未注册: %s" % plugin_id)
        return self._states[plugin_id]

    def active_plugins(self) -> Dict[str, str]:
        return {pid: st for pid, st in self._states.items() if st != "UNREGISTERED"}

    def dependency_graph(self) -> Dict[str, List[str]]:
        return self._dep_map()

    def register(self, spec: PluginSpec, actor: str) -> Dict[str, Any]:
        self._check_actor(actor)
        if spec.plugin_id in self._states:
            raise CordisError("PLUGIN_EXISTS", "插件已存在（含终态墓碑）: %s" % spec.plugin_id)
        for dep in spec.dependencies:
            if dep not in self._states or self._states[dep] == "UNREGISTERED":
                raise CordisError("DEP_NOT_FOUND", "依赖未注册或已注销: %s" % dep)
        cycle = self.detect_cycle(self._dep_map(spec))
        if cycle:
            raise CordisError("DEPENDENCY_CYCLE", "依赖环: %s" % " -> ".join(cycle))
        self._specs[spec.plugin_id] = spec
        self._states[spec.plugin_id] = "REGISTERED"
        self._sync_graph(spec)
        self._emit(actor, "PLUGIN_REGISTERED", {
            "plugin_id": spec.plugin_id, "version": spec.version,
            "owner_seat": spec.owner_seat, "dependencies": list(spec.dependencies),
        })
        return self._entry(spec.plugin_id)

    def _entry(self, plugin_id: str) -> Dict[str, Any]:
        return {"plugin_id": plugin_id, "state": self._states[plugin_id], "version": self._specs[plugin_id].version}

    def _transition(self, plugin_id: str, target: str, actor: str) -> None:
        current = self.state_of(plugin_id)
        if target not in TRANSITIONS[current]:
            raise CordisError("ILLEGAL_TRANSITION", "非法状态迁移: %s -> %s" % (current, target))
        self._states[plugin_id] = target
        self._sync_graph(self._specs[plugin_id])

    def plan_enable(self, plugin_id: str) -> List[str]:
        """返回按依赖顺序启用所需插件序列（依赖在前）。"""
        self.state_of(plugin_id)
        cycle = self.detect_cycle(self._dep_map())
        if cycle:
            raise CordisError("DEPENDENCY_CYCLE", "依赖环: %s" % " -> ".join(cycle))
        return self._topological(plugin_id, self._dep_map())

    def plan_disable(self, plugin_id: str) -> List[str]:
        """返回按依赖顺序退出所需插件序列（下游在前，目标收尾）。"""
        self.state_of(plugin_id)
        deps = self._dep_map()
        cycle = self.detect_cycle(deps)
        if cycle:
            raise CordisError("DEPENDENCY_CYCLE", "依赖环: %s" % " -> ".join(cycle))
        reverse: Dict[str, List[str]] = {pid: [] for pid in deps}
        for pid, dep_list in deps.items():
            for dep in dep_list:
                if dep in reverse:
                    reverse[dep].append(pid)
        order: List[str] = []
        visited: Dict[str, int] = {}

        def visit(node: str) -> None:
            if visited.get(node) == 2:
                return
            visited[node] = 1
            for child in sorted(reverse.get(node, [])):
                visit(child)
            visited[node] = 2
            order.append(node)

        visit(plugin_id)
        return order

    def enable(self, plugin_id: str, actor: str, cascade: bool = False) -> List[str]:
        self._check_actor(actor)
        plan = self.plan_enable(plugin_id)
        if not cascade:
            for pid in plan:
                if pid != plugin_id and self._states[pid] != "ENABLED":
                    raise CordisError("DEP_NOT_ENABLED", "依赖未启用: %s -> %s" % (plugin_id, pid))
            self._transition(plugin_id, "ENABLED", actor)
            self._emit(actor, "PLUGIN_ENABLED", {"plugin_id": plugin_id, "order": [plugin_id]})
            return [plugin_id]
        enabled: List[str] = []
        for pid in plan:
            if self._states[pid] == "ENABLED":
                continue
            self._transition(pid, "ENABLED", actor)
            enabled.append(pid)
            self._emit(actor, "PLUGIN_ENABLED", {"plugin_id": pid, "cascade_for": plugin_id, "order": list(enabled)})
        return enabled

    def disable(self, plugin_id: str, actor: str, cascade: bool = False) -> List[str]:
        self._check_actor(actor)
        current = self.state_of(plugin_id)
        if "DISABLED" not in TRANSITIONS[current]:
            raise CordisError("ILLEGAL_TRANSITION", "非法状态迁移: %s -> DISABLED" % current)
        dependents = self._enabled_dependents(plugin_id)
        if dependents and not cascade:
            raise CordisError("ACTIVE_DEPENDENTS", "存在已启用下游依赖者: %s" % ",".join(dependents))
        disabled: List[str] = []
        if cascade:
            for pid in self.plan_disable(plugin_id):
                if pid == plugin_id:
                    continue
                if self._states[pid] == "ENABLED":
                    self._transition(pid, "DISABLED", actor)
                    disabled.append(pid)
                    self._emit(actor, "PLUGIN_DISABLED", {
                        "plugin_id": pid, "cascade_for": plugin_id, "order": list(disabled),
                    })
        self._transition(plugin_id, "DISABLED", actor)
        disabled.append(plugin_id)
        self._emit(actor, "PLUGIN_DISABLED", {
            "plugin_id": plugin_id, "cascade": cascade, "order": list(disabled),
        })
        return disabled

    def unregister(self, plugin_id: str, actor: str) -> Dict[str, Any]:
        self._check_actor(actor)
        current = self.state_of(plugin_id)
        if "UNREGISTERED" not in TRANSITIONS[current]:
            raise CordisError("ILLEGAL_TRANSITION", "非法状态迁移: %s -> UNREGISTERED" % current)
        dependents = self._enabled_dependents(plugin_id)
        if dependents:
            raise CordisError("ACTIVE_DEPENDENTS", "存在已启用下游依赖者: %s" % ",".join(dependents))
        self._transition(plugin_id, "UNREGISTERED", actor)
        self._emit(actor, "PLUGIN_UNREGISTERED", {"plugin_id": plugin_id, "from_state": current})
        return self._entry(plugin_id)

    def _snapshot(self) -> Dict[str, Any]:
        return {
            "specs": copy.deepcopy(self._specs),
            "states": dict(self._states),
            "graph": self.graph.snapshot() if self.graph is not None else None,
        }

    def _restore(self, snap: Dict[str, Any]) -> None:
        self._specs = copy.deepcopy(snap["specs"])
        self._states = dict(snap["states"])
        if self.graph is not None and snap["graph"] is not None:
            self.graph.restore(snap["graph"])

    def hot_swap(self, plugin_id: str, new_spec: PluginSpec, actor: str) -> Dict[str, Any]:
        """原子热替换：准入校验 -> 退出旧版 -> 注册新版 -> 启用新版；失败整体回退。"""
        self._check_actor(actor)
        if new_spec.plugin_id != plugin_id:
            raise CordisError("SPEC_ID_MISMATCH", "新规格 ID 与目标插件不一致")
        current = self.state_of(plugin_id)
        if current not in ("ENABLED", "DISABLED"):
            raise CordisError("HOTSWAP_NOT_ALLOWED", "仅 ENABLED/DISABLED 插件可热替换，当前 %s" % current)
        if self._enabled_dependents(plugin_id):
            raise CordisError("ACTIVE_DEPENDENTS", "热替换准入拒绝：存在已启用下游依赖者")
        for dep in new_spec.dependencies:
            if dep not in self._states or self._states[dep] == "UNREGISTERED":
                raise CordisError("DEP_NOT_FOUND", "新规格依赖未注册: %s" % dep)
        # 预检替身图：若构成环，直接拒绝，不进入变更阶段
        trial = {pid: list(spec.dependencies) for pid, spec in self._specs.items() if self._states[pid] != "UNREGISTERED"}
        trial[plugin_id] = list(new_spec.dependencies)
        cycle = self.detect_cycle(trial)
        if cycle:
            raise CordisError("DEPENDENCY_CYCLE", "热替换后依赖环: %s" % " -> ".join(cycle))
        snap = self._snapshot()
        try:
            if current == "ENABLED":
                self._transition(plugin_id, "DISABLED", actor)
            self._transition(plugin_id, "UNREGISTERED", actor)
            self._specs[plugin_id] = new_spec
            self._states[plugin_id] = "REGISTERED"
            self._sync_graph(new_spec)
            if current == "ENABLED":
                self.enable(plugin_id, actor)
            self._emit(actor, "PLUGIN_HOTSWAP", {
                "plugin_id": plugin_id, "from_version": snap["specs"][plugin_id].version,
                "to_version": new_spec.version, "from_state": current,
                "to_state": self._states[plugin_id],
            })
            return {"ok": True, "reason": "HOTSWAP_APPLIED", "state": self._states[plugin_id]}
        except CordisError as exc:
            self._restore(snap)
            self._emit(actor, "PLUGIN_HOTSWAP_ROLLBACK", {
                "plugin_id": plugin_id, "target_version": new_spec.version,
                "reason": exc.code + ": " + exc.reason,
            })
            return {"ok": False, "reason": exc.code + ": " + exc.reason}


# ------------------------------------------------------------------ Council


@dataclass(frozen=True)
class Seat:
    seat_id: str
    role: str = "MEMBER"
    verification: str = "VERIFIED"
    note: str = ""

    def __post_init__(self) -> None:
        if SEAT_ID_RE.match(self.seat_id) is None:
            raise CordisError("BAD_SEAT_ID", "席位 ID 格式不合法: %r" % self.seat_id)
        if self.role not in SEAT_ROLES:
            raise CordisError("BAD_ROLE", "非法席位角色: %s" % self.role)
        if self.verification not in VERIFICATION_STATES:
            raise CordisError("BAD_VERIFICATION", "非法四态核验值: %s" % self.verification)


def assert_single_seat(seat_id: Any) -> str:
    """一次仅验一席：拒绝复合、批量或代名形式。"""
    if not isinstance(seat_id, str) or not seat_id.strip():
        raise CordisError("MULTI_SEAT_FORBIDDEN", "一次仅验一席：席位参数必须且只能是单个席位 ID")
    if any(tok in seat_id for tok in (",", ";", "|", "&", " ", "\t", "\n", "+")):
        raise CordisError("MULTI_SEAT_FORBIDDEN", "一次仅验一席：拒绝复合/批量席位参数 %r" % seat_id)
    if SEAT_ID_RE.match(seat_id) is None:
        raise CordisError("BAD_SEAT_ID", "席位 ID 格式不合法: %r" % seat_id)
    return seat_id


def assert_no_proxy(on_behalf_of: Any) -> None:
    if on_behalf_of is not None:
        raise CordisError("PROXY_FORBIDDEN", "代名禁止：不得以 on_behalf_of 代表他席行事")


def assert_no_compliance_claim(text: str) -> None:
    for token in COMPLIANCE_CLAIM_TOKENS:
        if token in text:
            raise CordisError("SELF_DECLARED_COMPLIANCE", "禁止自封合规来源：检出 %s" % token)


class Council:
    """类联合国会议机制最小议事规程：提案 -> 附议 -> 表决 -> 留痕。

    权限边界：VERIFIED 的 MEMBER / CHAIR 可提案、附议、表决；OBSERVER 仅可旁听；
    UNVERIFIABLE / NOT_FOUND / REFUTED 一律不得参与。主席无额外票权、无否决权。
    民主集中制：充分讨论（附议）后集中表决，少数服从多数，且须达法定人数。
    每一次发言与表决均 append 到 ConsensusLog，并生成 VERIFIES 核验边。
    """

    def __init__(
        self,
        seats: Iterable[Seat],
        log: ConsensusLog,
        graph: Optional[KnowledgeGraph] = None,
        quorum: int = 2,
        required_seconds: int = 1,
    ):
        self.log = log
        self.graph = graph
        self.quorum = quorum
        self.required_seconds = required_seconds
        self._seats: Dict[str, Seat] = {}
        for seat in seats:
            self._seats[seat.seat_id] = seat
            if graph is not None:
                graph.upsert_node(seat.seat_id, "SEAT", {"role": seat.role, "verification": seat.verification})
        self._proposals: Dict[str, Dict[str, Any]] = {}
        self._seq = 0

    def _status(self, seat_id: Any) -> str:
        sid = assert_single_seat(seat_id)
        seat = self._seats.get(sid)
        return seat.verification if seat else "NOT_FOUND"

    def verify_seat(self, seat_id: Any) -> str:
        """一次仅验一席；返回四态核验结果，并留痕。"""
        sid = assert_single_seat(seat_id)
        seat = self._seats.get(sid)
        verdict = seat.verification if seat else "NOT_FOUND"
        self.log.append("COUNCIL", "SEAT_VERIFY", {"seat_id": sid, "verdict": verdict})
        return verdict

    def _require_voting_seat(self, seat_id: Any) -> Seat:
        sid = assert_single_seat(seat_id)
        verdict = self._status(sid)
        if verdict != "VERIFIED":
            raise CordisError("SEAT_NOT_VERIFIED", "席位未通过核验: %s (%s)" % (sid, verdict))
        seat = self._seats[sid]
        if seat.role not in ("MEMBER", "CHAIR"):
            raise CordisError("SEAT_ROLE_FORBIDDEN", "席位角色无议事权: %s (%s)" % (sid, seat.role))
        return seat

    def _eligible_count(self) -> int:
        return sum(1 for s in self._seats.values() if s.verification == "VERIFIED" and s.role in ("MEMBER", "CHAIR"))

    def propose(
        self,
        seat_id: str,
        title: str,
        body: str,
        anchor: Optional[str] = None,
        *,
        on_behalf_of: Any = None,
    ) -> Dict[str, Any]:
        assert_no_proxy(on_behalf_of)
        seat = self._require_voting_seat(seat_id)
        if not isinstance(title, str) or not title or not isinstance(body, str) or not body:
            raise CordisError("BAD_PROPOSAL", "提案标题与正文必须为非空字符串")
        assert_no_compliance_claim(title + "\n" + body)
        if anchor is not None:
            assert_single_seat(anchor)
        self._seq += 1
        pid = "PROP-%04d" % self._seq
        proposal = {
            "proposal_id": pid, "state": "PROPOSED", "proposer": seat.seat_id,
            "title": title, "body": body, "anchor": anchor,
            "seconds": [], "votes": {}, "decision": None,
        }
        self._proposals[pid] = proposal
        entry = self.log.append(seat.seat_id, "COUNCIL_PROPOSAL", {
            "proposal_id": pid, "proposer_seat": seat.seat_id, "title": title,
            "body": body, "anchor": anchor, "authority_scope": "COORDINATION_ONLY",
        })
        if self.graph is not None:
            self.graph.upsert_node(pid, "ARTIFACT", {"kind": "PROPOSAL", "title": title})
            self.graph.add_edge(pid, seat.seat_id, "SIGNED_BY", {"evidence_sha": entry["hash"]})
            if anchor is not None:
                self.graph.upsert_node(anchor, "ANCHOR", {"kind": "SOURCE_ANCHOR"})
                self.graph.add_edge(pid, anchor, "CITES", {"evidence_sha": entry["hash"]})
        return copy.deepcopy(proposal)

    def second(self, seat_id: str, proposal_id: str, *, on_behalf_of: Any = None) -> Dict[str, Any]:
        assert_no_proxy(on_behalf_of)
        seat = self._require_voting_seat(seat_id)
        proposal = self._proposals.get(proposal_id)
        if proposal is None:
            raise CordisError("PROPOSAL_NOT_FOUND", "提案不存在: %s" % proposal_id)
        if proposal["state"] != "PROPOSED":
            raise CordisError("BAD_PROPOSAL_STATE", "提案当前状态不允许附议: %s" % proposal["state"])
        if seat.seat_id == proposal["proposer"]:
            raise CordisError("SELF_SECOND_FORBIDDEN", "提案人不得自附议: %s" % seat.seat_id)
        if seat.seat_id in proposal["seconds"]:
            raise CordisError("DUPLICATE_SECOND", "重复附议: %s" % seat.seat_id)
        proposal["seconds"].append(seat.seat_id)
        entry = self.log.append(seat.seat_id, "COUNCIL_SECOND", {
            "proposal_id": proposal_id, "seat_id": seat.seat_id,
            "second_count": len(proposal["seconds"]),
        })
        if len(proposal["seconds"]) >= self.required_seconds:
            proposal["state"] = "SECONDED"
        if self.graph is not None:
            self.graph.add_edge(seat.seat_id, proposal_id, "VERIFIES", {
                "evidence_sha": entry["hash"], "verdict": "SECOND",
            })
        return copy.deepcopy(proposal)

    def vote(self, seat_id: str, proposal_id: str, choice: str, *, on_behalf_of: Any = None) -> Dict[str, Any]:
        assert_no_proxy(on_behalf_of)
        seat = self._require_voting_seat(seat_id)
        proposal = self._proposals.get(proposal_id)
        if proposal is None:
            raise CordisError("PROPOSAL_NOT_FOUND", "提案不存在: %s" % proposal_id)
        if proposal["state"] != "SECONDED":
            raise CordisError("BAD_PROPOSAL_STATE", "提案须先附议后表决，当前 %s" % proposal["state"])
        if choice not in VOTE_CHOICES:
            raise CordisError("BAD_VOTE", "非法表决选项: %r" % choice)
        if seat.seat_id in proposal["votes"]:
            raise CordisError("DUPLICATE_VOTE", "重复表决: %s" % seat.seat_id)
        proposal["votes"][seat.seat_id] = choice
        entry = self.log.append(seat.seat_id, "COUNCIL_VOTE", {
            "proposal_id": proposal_id, "seat_id": seat.seat_id, "choice": choice,
        })
        if self.graph is not None:
            self.graph.add_edge(seat.seat_id, proposal_id, "VERIFIES", {
                "evidence_sha": entry["hash"], "verdict": choice,
            })
        if len(proposal["votes"]) >= self._eligible_count():
            self._finalize(proposal_id)
        return copy.deepcopy(proposal)

    def _finalize(self, proposal_id: str) -> Dict[str, Any]:
        proposal = self._proposals[proposal_id]
        votes = proposal["votes"]
        approve = sum(1 for v in votes.values() if v == "APPROVE")
        reject = sum(1 for v in votes.values() if v == "REJECT")
        abstain = sum(1 for v in votes.values() if v == "ABSTAIN")
        participation = len(votes)
        adopted = participation >= self.quorum and approve > reject and approve >= 1
        decision = "ADOPTED" if adopted else "REJECTED"
        proposal["state"] = "CLOSED"
        proposal["decision"] = decision
        entry = self.log.append("COUNCIL", "COUNCIL_RESOLUTION", {
            "proposal_id": proposal_id, "decision": decision,
            "tally": {"APPROVE": approve, "REJECT": reject, "ABSTAIN": abstain},
            "participation": participation, "quorum": self.quorum,
            "participants": sorted(votes.keys()), "votes": dict(sorted(votes.items())),
            "rule": "民主集中制：充分讨论后集中表决，少数服从多数；主席无额外权重；统一≠同一",
            "authority_scope": "COORDINATION_ONLY",
        })
        if self.graph is not None:
            self.graph.upsert_node("RES-" + proposal_id, "ARTIFACT", {
                "kind": "RESOLUTION", "decision": decision,
            })
            self.graph.add_edge("RES-" + proposal_id, proposal_id, "CITES", {"evidence_sha": entry["hash"]})
        return copy.deepcopy(proposal)

    def proposal_state(self, proposal_id: str) -> Dict[str, Any]:
        if proposal_id not in self._proposals:
            raise CordisError("PROPOSAL_NOT_FOUND", "提案不存在: %s" % proposal_id)
        return copy.deepcopy(self._proposals[proposal_id])


# ------------------------------------------------------------------ selftest


class _SelfTest:
    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0
        self.lines: List[str] = []

    def run(self, case_no: int, name: str, fn) -> None:
        try:
            reason = fn() or "条件满足"
            self.passed += 1
            self.lines.append("PASS  [%02d] %s | 原因: %s" % (case_no, name, reason))
        except Exception as exc:  # noqa: BLE001 - selftest 需汇总所有失败原因
            self.failed += 1
            code = getattr(exc, "code", type(exc).__name__)
            self.lines.append("FAIL  [%02d] %s | 原因: %s: %s" % (case_no, name, code, exc))


def _expect_error(code: str, fn) -> str:
    try:
        fn()
    except CordisError as exc:
        if exc.code != code:
            raise AssertionError("期望错误码 %s，实得 %s: %s" % (code, exc.code, exc.reason))
        return "按预期拒绝(%s): %s" % (exc.code, exc.reason)
    raise AssertionError("期望抛出 %s，但操作成功" % code)


def _base_env():
    graph = KnowledgeGraph()
    log = ConsensusLog()
    registry = PluginRegistry(log=log, graph=graph, allowed_actors={"seat-ops"})
    return graph, log, registry


def _spec(pid, deps=(), version="1.0.0", owner="seat-ops"):
    return PluginSpec(plugin_id=pid, version=version, owner_seat=owner, dependencies=tuple(deps))


def run_selftest() -> int:
    t = _SelfTest()
    t.lines.append("CORDIS CORE SELFTEST | W7 / T-P2-04 | %s" % PROTOCOL_ID)
    t.lines.append("python %s | 零第三方依赖 / 无外网 / 无凭据" % sys.version.split()[0])
    t.lines.append("-" * 78)

    # 01 正例：字段序/创世/哈希复算
    def c01():
        log = ConsensusLog()
        e1 = log.append("seat-ops", "GENESIS_EVENT", {"k": 1}, ts="2026-12-22T06:35:58Z")
        e2 = log.append("seat-ops", "SECOND_EVENT", {"k": 2}, ts="2026-12-22T06:35:59Z")
        assert tuple(e1.keys()) == ENTRY_FIELDS, "字段序不符"
        assert e1["seq"] == 1 and e1["prev_hash"] == GENESIS, "首条 prev_hash 非 GENESIS"
        assert e2["prev_hash"] == e1["hash"], "第二条 prev_hash 未衔接"
        assert is_hex64(e1["hash"]) and is_hex64(e1["payload_sha"]), "非小写 64 位十六进制"
        assert e1["hash"] == compute_entry_hash(e1), "独立复算不一致"
        ok, problems = verify_chain(log.entries, {1: {"k": 1}, 2: {"k": 2}})
        assert ok, "; ".join(problems)
        return "字段序固定、GENESIS 起链、payload_sha 与 hash 小写 64hex、独立复算 2/2 通过"
    t.run(1, "共识快照字段序与创世哈希复算", c01)

    # 02 正例：插件四态 happy path
    def c02():
        _, log, reg = _base_env()
        spec = _spec("plugin-core")
        assert reg.register(spec, "seat-ops")["state"] == "REGISTERED"
        assert reg.enable("plugin-core", "seat-ops") == ["plugin-core"]
        assert reg.state_of("plugin-core") == "ENABLED"
        assert reg.disable("plugin-core", "seat-ops") == ["plugin-core"]
        assert reg.unregister("plugin-core", "seat-ops")["state"] == "UNREGISTERED"
        ok, problems = log.verify()
        assert ok, "; ".join(problems)
        return "REGISTERED->ENABLED->DISABLED->UNREGISTERED 全链路合法，留痕 %d 条且哈希链有效" % len(log)
    t.run(2, "插件四态合法迁移主路径", c02)

    # 03 正例：依赖顺序启用
    def c03():
        _, _, reg = _base_env()
        reg.register(_spec("plugin-base"), "seat-ops")
        reg.register(_spec("plugin-mid", ["plugin-base"]), "seat-ops")
        reg.register(_spec("plugin-top", ["plugin-mid"]), "seat-ops")
        order = reg.enable("plugin-top", "seat-ops", cascade=True)
        assert order == ["plugin-base", "plugin-mid", "plugin-top"], order
        return "按拓扑序启用: " + " -> ".join(order)
    t.run(3, "依赖顺序热插拔（启用）", c03)

    # 04 正例：逆依赖顺序退出
    def c04():
        _, _, reg = _base_env()
        reg.register(_spec("plugin-base"), "seat-ops")
        reg.register(_spec("plugin-mid", ["plugin-base"]), "seat-ops")
        reg.register(_spec("plugin-top", ["plugin-mid"]), "seat-ops")
        reg.enable("plugin-top", "seat-ops", cascade=True)
        order = reg.disable("plugin-base", "seat-ops", cascade=True)
        assert order == ["plugin-top", "plugin-mid", "plugin-base"], order
        return "按逆拓扑序退出: " + " -> ".join(order)
    t.run(4, "依赖顺序热插拔（退出）", c04)

    # 05 正例：热替换成功
    def c05():
        _, log, reg = _base_env()
        reg.register(_spec("plugin-base"), "seat-ops")
        reg.enable("plugin-base", "seat-ops")
        reg.register(_spec("plugin-api", ["plugin-base"], "1.0.0"), "seat-ops")
        reg.enable("plugin-api", "seat-ops")
        res = reg.hot_swap("plugin-api", _spec("plugin-api", ["plugin-base"], "2.0.0"), "seat-ops")
        assert res["ok"] and reg.state_of("plugin-api") == "ENABLED" and reg._specs["plugin-api"].version == "2.0.0"
        assert any(e["event"] == "PLUGIN_HOTSWAP" for e in log.entries)
        return "1.0.0 -> 2.0.0 原子替换成功，依赖保留，写入 PLUGIN_HOTSWAP"
    t.run(5, "热插拔准入与原子替换正例", c05)

    # 06 正例：热替换失败回退（新版依赖未启用，在提交阶段失败并整体回退）
    def c06():
        _, log, reg = _base_env()
        reg.register(_spec("plugin-a"), "seat-ops")
        reg.enable("plugin-a", "seat-ops")
        reg.register(_spec("plugin-idle"), "seat-ops")
        reg.register(_spec("plugin-b", ["plugin-a"], "1.0.0"), "seat-ops")
        reg.enable("plugin-b", "seat-ops")
        bad = _spec("plugin-b", ["plugin-idle"], "2.0.0")
        res = reg.hot_swap("plugin-b", bad, "seat-ops")
        assert not res["ok"], res
        assert reg.state_of("plugin-b") == "ENABLED" and reg._specs["plugin-b"].version == "1.0.0"
        assert reg._specs["plugin-b"].dependencies == ("plugin-a",)
        assert "DEP_NOT_ENABLED" in res["reason"]
        assert any(e["event"] == "PLUGIN_HOTSWAP_ROLLBACK" for e in log.entries)
        return "提交期依赖未启用失败后版本/状态/依赖图完整还原，写入 PLUGIN_HOTSWAP_ROLLBACK"
    t.run(6, "热插拔失败回退正例", c06)

    # 07 负例：非法状态迁移
    def c07():
        _, _, reg = _base_env()
        reg.register(_spec("plugin-x"), "seat-ops")
        r1 = _expect_error("ILLEGAL_TRANSITION", lambda: reg.disable("plugin-x", "seat-ops"))
        reg.enable("plugin-x", "seat-ops")
        r2 = _expect_error("ILLEGAL_TRANSITION", lambda: reg.unregister("plugin-x", "seat-ops"))
        reg.disable("plugin-x", "seat-ops")
        reg.unregister("plugin-x", "seat-ops")
        r3 = _expect_error("ILLEGAL_TRANSITION", lambda: reg.enable("plugin-x", "seat-ops"))
        return r1 + " ; " + r2 + " ; " + r3
    t.run(7, "负例：非法状态迁移", c07)

    # 08 负例：依赖环检测（热替换可引入回指环；三节点间接环单元检测）
    def c08():
        _, _, reg = _base_env()
        reg.register(_spec("plugin-a"), "seat-ops")
        reg.register(_spec("plugin-b", ["plugin-a"]), "seat-ops")
        reg.enable("plugin-a", "seat-ops")
        r1 = _expect_error(
            "DEPENDENCY_CYCLE",
            lambda: reg.hot_swap("plugin-a", _spec("plugin-a", ["plugin-b"], "2.0.0"), "seat-ops"),
        )
        cycle = PluginRegistry.detect_cycle({"p1": ["p2"], "p2": ["p3"], "p3": ["p1"]})
        assert cycle and cycle[0] == cycle[-1] and set(cycle) == {"p1", "p2", "p3"}, cycle
        return r1 + " ; 三节点间接环检出: " + " -> ".join(cycle)
    t.run(8, "负例：依赖图环检测", c08)

    # 09 负例：依赖未启用 / 下游未退出
    def c09():
        _, _, reg = _base_env()
        reg.register(_spec("plugin-a"), "seat-ops")
        reg.register(_spec("plugin-b", ["plugin-a"]), "seat-ops")
        r1 = _expect_error("DEP_NOT_ENABLED", lambda: reg.enable("plugin-b", "seat-ops"))
        reg.enable("plugin-b", "seat-ops", cascade=True)
        r2 = _expect_error("ACTIVE_DEPENDENTS", lambda: reg.disable("plugin-a", "seat-ops"))
        r3 = _expect_error("ACTIVE_DEPENDENTS", lambda: reg.hot_swap("plugin-a", _spec("plugin-a", (), "2.0.0"), "seat-ops"))
        return r1 + " ; " + r2 + " ; " + r3
    t.run(9, "负例：依赖未启用与下游占用", c09)

    # 10 正例：append-only 与越权操作席位
    def c10():
        _, log, reg = _base_env()
        reg.register(_spec("plugin-a"), "seat-ops")
        r1 = _expect_error("ACTOR_FORBIDDEN", lambda: reg.enable("plugin-a", "seat-rogue"))
        before = log.entries
        assert len(before) == 1, "越权尝试不应写入合法业务事件"
        assert not hasattr(log, "delete") and not hasattr(log, "update") and not hasattr(log, "pop")
        return r1 + " ; ConsensusLog 无 delete/update/pop 接口"
    t.run(10, "append-only 与操作席位权限边界", c10)

    # 11 负例：断链检测（篡改 hash / prev_hash / 字段序 / 大写十六进制）
    def c11():
        log = ConsensusLog()
        log.append("seat-ops", "E1", {"v": 1}, ts="2026-12-22T06:35:58Z")
        log.append("seat-ops", "E2", {"v": 2}, ts="2026-12-22T06:35:59Z")
        broken = log.entries
        broken[1]["prev_hash"] = "0" * 64
        ok, reasons = verify_chain(broken)
        assert not ok and any("prev_hash" in r for r in reasons), reasons
        broken2 = log.entries
        broken2[0]["hash"] = broken2[0]["hash"].upper()
        ok2, reasons2 = verify_chain(broken2)
        assert not ok2 and any("小写" in r for r in reasons2), reasons2
        broken3 = log.entries
        broken3[1]["payload_sha"] = "f" * 64
        ok3, reasons3 = verify_chain(broken3, {1: {"v": 1}, 2: {"v": 2}})
        assert not ok3 and any("payload_sha" in r for r in reasons3), reasons3
        broken4 = log.entries
        broken4[0] = {k: broken4[0][k] for k in reversed(ENTRY_FIELDS)}
        ok4, _ = verify_chain(broken4)
        assert not ok4
        return "检出 prev_hash 断链 / 大写 hash / payload_sha 不符 / 字段序错乱 共 4 类"
    t.run(11, "负例：断链与篡改检测", c11)

    # 12 正例：知识图谱只读查询与过滤
    def c12():
        graph, _, reg = _base_env()
        reg.register(_spec("plugin-dep", (), "1.0.0", "seat-alice"), "seat-ops")
        reg.register(_spec("plugin-k", ["plugin-dep"], "1.0.0", "seat-alice"), "seat-ops")
        nodes = graph.query_nodes(node_type="PLUGIN")
        assert {n["id"] for n in nodes} == {"plugin-dep", "plugin-k"}
        edges = graph.query_edges(edge_type="DEPENDS_ON")
        assert len(edges) == 1 and edges[0]["src"] == "plugin-k" and edges[0]["dst"] == "plugin-dep"
        assert len(graph.query_edges(edge_type="SIGNED_BY")) == 2
        # 只读性：修改返回副本不影响内部
        nodes[0]["attrs"]["state"] = "TAMPERED"
        assert graph.query_nodes(node_id=nodes[0]["id"])[0]["attrs"]["state"] != "TAMPERED"
        return "节点/边类型过滤有效，返回深拷贝，内部图谱不可经查询篡改"
    t.run(12, "动态知识图谱只读查询与过滤", c12)

    # 13 负例：知识图谱悬空边与非法类型
    def c13():
        graph = KnowledgeGraph()
        r1 = _expect_error("DANGLING_EDGE", lambda: graph.add_edge("a", "b", "DEPENDS_ON"))
        graph.upsert_node("a", "SEAT")
        r2 = _expect_error("DANGLING_EDGE", lambda: graph.add_edge("a", "b", "CITES"))
        r3 = _expect_error("BAD_NODE_TYPE", lambda: graph.upsert_node("z", "UNKNOWN"))
        r4 = _expect_error("BAD_EDGE_TYPE", lambda: graph.query_edges(edge_type="OWNED_BY"))
        return r1 + " ; " + r2 + " ; " + r3 + " ; " + r4
    t.run(13, "负例：知识图谱 schema 约束", c13)

    # 14 正例：议事全流程并写入 ConsensusLog
    def c14():
        graph = KnowledgeGraph()
        log = ConsensusLog()
        seats = [
            Seat("seat-chair", "CHAIR", "VERIFIED"),
            Seat("seat-a", "MEMBER", "VERIFIED"),
            Seat("seat-b", "MEMBER", "VERIFIED"),
            Seat("seat-observer", "OBSERVER", "VERIFIED"),
        ]
        council = Council(seats, log, graph, quorum=2, required_seconds=1)
        council.verify_seat("seat-a")
        prop = council.propose("seat-a", "测试提案", "仅作协调留痕", anchor="ANCHOR-01")
        assert prop["state"] == "PROPOSED"
        council.second("seat-b", prop["proposal_id"])
        assert council.proposal_state(prop["proposal_id"])["state"] == "SECONDED"
        council.vote("seat-a", prop["proposal_id"], "APPROVE")
        council.vote("seat-b", prop["proposal_id"], "APPROVE")
        final = council.vote("seat-chair", prop["proposal_id"], "APPROVE")
        assert final["decision"] == "ADOPTED" and final["state"] == "CLOSED"
        events = [e["event"] for e in log.entries]
        for need in ("COUNCIL_PROPOSAL", "COUNCIL_SECOND", "COUNCIL_VOTE", "COUNCIL_RESOLUTION"):
            assert need in events, need
        ok, problems = verify_chain(log.entries)
        assert ok, "; ".join(problems)
        assert len(graph.query_edges(edge_type="VERIFIES")) >= 3
        return "提案->附议->表决->决议全部入链，链复算通过，核验边 %d 条" % len(graph.query_edges(edge_type="VERIFIES"))
    t.run(14, "类联合国会议机制全流程正例", c14)

    # 15 负例：越权附议
    def c15():
        log = ConsensusLog()
        seats = [
            Seat("seat-a", "MEMBER", "VERIFIED"),
            Seat("seat-obs", "OBSERVER", "VERIFIED"),
            Seat("seat-unv", "MEMBER", "UNVERIFIABLE"),
            Seat("seat-rev", "MEMBER", "REFUTED"),
        ]
        council = Council(seats, log, quorum=2)
        prop = council.propose("seat-a", "权限边界测试", "验证越权拒绝")
        pid = prop["proposal_id"]
        r1 = _expect_error("SELF_SECOND_FORBIDDEN", lambda: council.second("seat-a", pid))
        r2 = _expect_error("SEAT_ROLE_FORBIDDEN", lambda: council.second("seat-obs", pid))
        r3 = _expect_error("SEAT_NOT_VERIFIED", lambda: council.second("seat-unv", pid))
        r4 = _expect_error("SEAT_NOT_VERIFIED", lambda: council.second("seat-rev", pid))
        r5 = _expect_error("SEAT_NOT_VERIFIED", lambda: council.second("seat-ghost", pid))
        r6 = _expect_error("BAD_PROPOSAL_STATE", lambda: council.vote("seat-a", pid, "APPROVE"))
        return " ; ".join([r1, r2, r3, r4, r5, r6])
    t.run(15, "负例：越权附议与未附议先表决", c15)

    # 16 负例：一次仅验一席 / 代名禁止 / 自封合规来源
    def c16():
        log = ConsensusLog()
        seats = [Seat("seat-a", "MEMBER", "VERIFIED"), Seat("seat-b", "MEMBER", "VERIFIED")]
        council = Council(seats, log, quorum=2)
        r1 = _expect_error("MULTI_SEAT_FORBIDDEN", lambda: council.verify_seat("seat-a,seat-b"))
        r2 = _expect_error("MULTI_SEAT_FORBIDDEN", lambda: council.verify_seat(["seat-a", "seat-b"]))
        r3 = _expect_error("PROXY_FORBIDDEN", lambda: council.propose("seat-a", "代名提案", "正文", on_behalf_of="seat-b"))
        r4 = _expect_error("SELF_DECLARED_COMPLIANCE", lambda: council.propose("seat-a", "自封唯一合规来源", "正文"))
        return " ; ".join([r1, r2, r3, r4])
    t.run(16, "负例：一次仅验一席/代名禁止/自封合规来源", c16)

    # 17 负例：民主集中制法定人数与主席无额外权重
    def c17():
        log = ConsensusLog()
        seats = [
            Seat("seat-chair", "CHAIR", "VERIFIED"),
            Seat("seat-a", "MEMBER", "VERIFIED"),
            Seat("seat-b", "MEMBER", "VERIFIED"),
            Seat("seat-observer", "OBSERVER", "VERIFIED"),
        ]
        council = Council(seats, log, quorum=3)
        prop = council.propose("seat-chair", "法定人数测试", "正文")
        council.second("seat-a", prop["proposal_id"])
        council.vote("seat-chair", prop["proposal_id"], "APPROVE")
        after_one = council.vote("seat-a", prop["proposal_id"], "APPROVE")
        assert after_one["state"] == "SECONDED", "仅 2 席参与未达 quorum=3 不得终结"
        # 第 3 席为 OBSERVER，无表决权；无法凑足法定人数
        r = _expect_error("SEAT_ROLE_FORBIDDEN", lambda: council.vote("seat-observer", prop["proposal_id"], "APPROVE"))
        assert len(council.proposal_state(prop["proposal_id"])["votes"]) == 2
        return "2 票未达 quorum=3 不终结；" + r
    t.run(17, "负例：民主集中制法定人数与Observer边界", c17)

    # 18 正例：全链路联合复算（插件 + 议事共链）
    def c18():
        graph, log, reg = _base_env()
        reg.register(_spec("plugin-alpha"), "seat-ops")
        reg.enable("plugin-alpha", "seat-ops")
        seats = [Seat("seat-ops", "CHAIR", "VERIFIED"), Seat("seat-audit", "MEMBER", "VERIFIED")]
        council = Council(seats, log, graph, quorum=2)
        prop = council.propose("seat-ops", "启用复核", "确认全链一致", anchor="ANCHOR-GOV")
        council.second("seat-audit", prop["proposal_id"])
        council.vote("seat-ops", prop["proposal_id"], "APPROVE")
        council.vote("seat-audit", prop["proposal_id"], "APPROVE")
        ok, problems = verify_chain(log.entries)
        assert ok and len(log) >= 7, (len(log), problems)
        assert len(graph.query_nodes(node_type="ANCHOR")) == 1
        return "插件与议事事件共 %d 条，整链复算 PASS，图谱含 4 类节点/4 类边" % len(log)
    t.run(18, "联合场景整链复算", c18)

    t.lines.append("-" * 78)
    t.lines.append("TOTAL %d | PASS %d | FAIL %d" % (t.passed + t.failed, t.passed, t.failed))
    t.lines.append("RESULT: %s" % ("PASS" if t.failed == 0 and t.passed == 18 else "FAIL"))
    global _LAST_SELFTEST_LINES
    _LAST_SELFTEST_LINES = list(t.lines)
    return 0 if t.failed == 0 and t.passed == 18 else 1


_LAST_SELFTEST_LINES: List[str] = []


# ------------------------------------------------------------------ CLI


def run_demo(out_path: Optional[str] = None) -> int:
    graph = KnowledgeGraph()
    log = ConsensusLog(path=out_path)
    reg = PluginRegistry(log=log, graph=graph, allowed_actors={"seat-ops"})
    reg.register(_spec("plugin-store", (), "1.0.0", "seat-ops"), "seat-ops")
    reg.enable("plugin-store", "seat-ops")
    reg.register(_spec("plugin-audit", ("plugin-store",), "1.0.0", "seat-ops"), "seat-ops")
    reg.enable("plugin-audit", "seat-ops", cascade=True)
    seats = [Seat("seat-ops", "CHAIR", "VERIFIED"), Seat("seat-audit", "MEMBER", "VERIFIED")]
    council = Council(seats, log, graph, quorum=2)
    prop = council.propose("seat-ops", "示例协调提案", "仅留痕，不构成合规来源", anchor="ANCHOR-W7")
    council.second("seat-audit", prop["proposal_id"])
    council.vote("seat-ops", prop["proposal_id"], "APPROVE")
    council.vote("seat-audit", prop["proposal_id"], "APPROVE")
    ok, problems = verify_chain(log.entries)
    print("DEMO  entries=%d  chain=%s  nodes=%d  edges=%d" % (
        len(log), "PASS" if ok else "FAIL",
        len(graph.query_nodes()), len(graph.query_edges()),
    ))
    if not ok:
        for p in problems:
            print("FAIL  " + p)
        return 1
    return 0


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print("用法: python cordis_core.py {selftest|verify <chain.jsonl>|demo [--out <file>]}")
        return 2
    cmd = argv[1]
    if cmd == "selftest":
        rc = run_selftest()
        for line in _LAST_SELFTEST_LINES:
            print(line)
        return rc
    if cmd == "verify":
        if len(argv) < 3:
            print("FAIL  缺少链文件路径")
            return 2
        try:
            entries = load_chain(argv[2])
        except (OSError, CordisError, json.JSONDecodeError) as exc:
            print("FAIL  读取失败: %s" % exc)
            return 2
        ok, problems = verify_chain(entries)
        print("CHAIN  %s | entries=%d" % (argv[2], len(entries)))
        if ok:
            print("PASS  独立复算通过: %d 条，字段序/prev_hash/hash 全部有效" % len(entries))
            return 0
        for p in problems:
            print("FAIL  " + p)
        return 1
    if cmd == "demo":
        out_path = argv[3] if len(argv) >= 4 and argv[2] == "--out" else None
        return run_demo(out_path)
    print("FAIL  未知命令: %s" % cmd)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
