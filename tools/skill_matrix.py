#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""skill_matrix.py —— 技能目录三源/多源对照与文档技能清单覆盖核对（只读、纯标准库）。

增量定位：把纲要 28 项技能清单在多技能目录（如本机已装 skills、镜像仓 skills、正本仓 skills、
skills-experience 等）的命中情况做成可复算工具：显式别名正名归一（不改源目录名）、SKILL.md
存在性核验（只检查文件是否存在，绝不读取文件正文）、集合交并差与覆盖缺口统计。
只读扫描目录项名称，不读取、不修改、不执行任何技能文件，不访问网络，不接触任何凭据。
SPDX-License-Identifier: AGPL-3.0-only
"""
import argparse
import json
import os
import pathlib
import shutil
import sys
import tempfile


def normalize_skill_name(name, alias_map=None):
    """按显式 alias_map 把文档写法归一到真实目录名（去首尾空白；无映射原样返回）。"""
    key = str(name).strip()
    amap = alias_map or {}
    return amap.get(key, key)


def scan_skill_dirs(root):
    """只读扫描 root 下一层目录：统计目录名、非目录条目、含 SKILL.md 的目录与缺失清单。"""
    p = pathlib.Path(root)
    if not p.is_dir():
        return {
            "path": str(p), "exists": False, "dirs": [], "dir_count": 0,
            "non_dir_count": 0, "skill_md_count": 0, "missing_skill_md": [],
        }
    dirs, non_dirs, has_md = [], [], []
    for entry in sorted(p.iterdir(), key=lambda e: e.name):
        if entry.is_dir():
            dirs.append(entry.name)
            if (entry / "SKILL.md").is_file():
                has_md.append(entry.name)
        else:
            non_dirs.append(entry.name)
    missing_md = [d for d in dirs if d not in set(has_md)]
    return {
        "path": str(p), "exists": True, "dirs": dirs, "dir_count": len(dirs),
        "non_dir_count": len(non_dirs), "skill_md_count": len(has_md),
        "missing_skill_md": missing_md,
    }


def compute_set_relations(source_dirs):
    """给定 {源标签: [目录名...]}，计算全集并集、两两交集规模与方向差集规模（确定性排序）。"""
    labels = sorted(source_dirs.keys())
    sets = {k: set(v) for k, v in source_dirs.items()}
    union = set().union(*(sets[k] for k in labels)) if labels else set()
    pairwise = {}
    diffs = {}
    for a in labels:
        for b in labels:
            if a < b:
                pairwise[f"{a}&{b}"] = len(sets[a] & sets[b])
            if a != b:
                diffs[f"{a}-{b}"] = len(sets[a] - sets[b])
    return {
        "labels": labels, "dir_counts": {k: len(sets[k]) for k in labels},
        "union_count": len(union), "pairwise_intersections": pairwise,
        "directed_differences": diffs,
    }


def evaluate_coverage(doc_skills, source_dirs, alias_map=None):
    """逐项计算文档技能清单在各源的命中（按归一后正名比对）与全源缺失项。"""
    labels = sorted(source_dirs.keys())
    sets = {k: set(v) for k, v in source_dirs.items()}
    items = []
    per_source_hits = {k: 0 for k in labels}
    missing_all = []
    for doc_name in doc_skills:
        canon = normalize_skill_name(doc_name, alias_map)
        hits = {k: (canon in sets[k]) for k in labels}
        for k, ok in hits.items():
            if ok:
                per_source_hits[k] += 1
        all_missing = not any(hits.values())
        if all_missing:
            missing_all.append(str(doc_name))
        items.append({
            "doc_name": str(doc_name), "canonical_name": canon,
            "hits": hits, "all_missing": all_missing,
        })
    return {
        "doc_count": len(doc_skills), "per_source_hits": per_source_hits,
        "missing_all": missing_all, "missing_all_count": len(missing_all),
        "items": items,
    }


def build_skill_matrix(sources, doc_skills=None, alias_map=None):
    """sources: {标签: 目录路径}；聚合扫描结果、集合关系与覆盖报告（不写任何文件）。"""
    scans = {k: scan_skill_dirs(p) for k, p in sorted(sources.items())}
    source_dirs = {k: v["dirs"] for k, v in scans.items()}
    result = {
        "sources": scans,
        "relations": compute_set_relations(source_dirs),
        "alias_map": dict(sorted((alias_map or {}).items())),
    }
    if doc_skills is not None:
        result["coverage"] = evaluate_coverage(doc_skills, source_dirs, alias_map)
    else:
        result["coverage"] = None
    return result


def _selftest():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="skill_matrix_test_"))
    try:
        a = tmp / "a"
        b = tmp / "b"
        (a / "fusion-cast-ops").mkdir(parents=True)
        (a / "fusion-cast-ops" / "SKILL.md").write_text("test", encoding="utf-8")
        (a / "no_md_dir").mkdir()
        (a / "readme.txt").write_text("x", encoding="utf-8")
        (b / "fusion-cast-ops").mkdir(parents=True)
        m = build_skill_matrix(
            {"A": str(a), "B": str(b), "C": str(tmp / "missing")},
            doc_skills=["fusion-cast-op", "star-owner-ops"],
            alias_map={"fusion-cast-op": "fusion-cast-ops"},
        )
        assert m["sources"]["A"]["dir_count"] == 2
        assert m["sources"]["A"]["skill_md_count"] == 1
        assert m["sources"]["A"]["missing_skill_md"] == ["no_md_dir"]
        assert m["sources"]["A"]["non_dir_count"] == 1
        assert m["sources"]["C"]["exists"] is False
        assert m["relations"]["pairwise_intersections"]["A&B"] == 1
        assert m["relations"]["directed_differences"]["A-B"] == 1
        cov = m["coverage"]
        assert cov["per_source_hits"] == {"A": 1, "B": 1, "C": 0}
        assert cov["missing_all"] == ["star-owner-ops"] and cov["missing_all_count"] == 1
        assert normalize_skill_name(" fusion-cast-op ", {"fusion-cast-op": "fusion-cast-ops"}) == "fusion-cast-ops"
        print("skill_matrix SELFTEST PASS")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="只读技能目录多源对照与覆盖核对")
    ap.add_argument("--selftest", action="store_true", help="在系统临时目录运行自测后自动清理")
    ap.add_argument("--source", action="append", default=[], help="标签=目录路径，可重复")
    ap.add_argument("--doc-list", default=None, help="每行一个技能名的文本文件（# 开头为注释）")
    ap.add_argument("--alias", action="append", default=[], help="文档写法=真实目录名，可重复")
    ap.add_argument("--out", default=None, help="可选输出 JSON 文件路径（不指定则打印到 stdout）")
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    sources = {}
    for item in args.source:
        if "=" not in item:
            ap.error("--source 须为 标签=路径 格式")
        k, v = item.split("=", 1)
        sources[k.strip()] = v
    if not sources:
        ap.error("至少指定一个 --source（或使用 --selftest）")
    doc_skills = None
    if args.doc_list:
        doc_skills = [
            ln.strip() for ln in pathlib.Path(args.doc_list).read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
    alias_map = {}
    for item in args.alias:
        if "=" not in item:
            ap.error("--alias 须为 文档写法=真实目录名 格式")
        k, v = item.split("=", 1)
        alias_map[k.strip()] = v.strip()
    res = build_skill_matrix(sources, doc_skills, alias_map)
    txt = json.dumps(res, ensure_ascii=False, indent=2)
    if args.out:
        pathlib.Path(args.out).write_text(txt, encoding="utf-8")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
