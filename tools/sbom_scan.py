# -*- coding: utf-8 -*-
"""sbom_scan.py - dependency manifest inventory + NOTICE gate (Phase 7b, L1)."""
import argparse, glob, json, os, re, sys

MANIFESTS = ('requirements*.txt', 'package.json', 'pyproject.toml', 'poetry.lock', 'Pipfile', 'Pipfile.lock')

def parse_reqs(p):
    pkgs = []
    for line in open(p, encoding='utf-8', errors='ignore'):
        line = line.strip()
        if not line or line.startswith('#') or line.startswith('-'):
            continue
        m = re.match(r'^([A-Za-z0-9_.\-]+)', line)
        if m:
            pkgs.append(m.group(1).lower())
    return sorted(set(pkgs))

def parse_pkgjson(p):
    try:
        d = json.load(open(p, encoding='utf-8'))
    except Exception:
        return []
    deps = {}
    deps.update(d.get('dependencies') or {})
    deps.update(d.get('devDependencies') or {})
    return sorted(set(str(k).lower() for k in deps))

def parse_pyproject(p):
    pkgs = []
    try:
        for line in open(p, encoding='utf-8', errors='ignore'):
            m = re.match(r'\s*"([A-Za-z0-9_.\-]+)(\[[^\]]*\])?\s*(==|>=|<=|~=|\^|\*)', line)
            if m:
                pkgs.append(m.group(1).lower())
    except Exception:
        pass
    return sorted(set(pkgs))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    a = ap.parse_args()
    hits = {}
    for pat in MANIFESTS:
        for p in glob.glob(os.path.join(a.repo, '**', pat), recursive=True):
            if any(seg in p.split(os.sep) for seg in ('.git', 'node_modules', '__pycache__')):
                continue
            name = os.path.basename(p)
            pkgs = []
            if name.startswith('requirements'):
                pkgs = parse_reqs(p)
            elif name == 'package.json':
                pkgs = parse_pkgjson(p)
            elif name == 'pyproject.toml':
                pkgs = parse_pyproject(p)
            else:
                pkgs = ['(lockfile)']
            hits[os.path.relpath(p, a.repo)] = pkgs
    notice = os.path.exists(os.path.join(a.repo, 'NOTICE')) or os.path.exists(os.path.join(a.repo, 'NOTICE.md'))
    license_ = any(os.path.exists(os.path.join(a.repo, n)) for n in ('LICENSE', 'LICENSE.md'))
    total = sum(len(v) for v in hits.values())
    verdict = 'OK' if (not hits or notice) else 'BLOCK(缺NOTICE)'
    print(json.dumps({'ok': True, 'repo': a.repo, 'manifest_files': len(hits),
                      'packages_total': total, 'notice_present': notice,
                      'license_present': license_, 'verdict': verdict,
                      'manifests': {k: v[:12] for k, v in sorted(hits.items())}},
                     ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
