# -*- coding: utf-8 -*-
"""obj_check.py - OBJ asset validator (Phase 6b, L1): v/f counts, index bounds,
boundary-edge count (manifold-lite)."""
import argparse, collections, json, sys

def check(path):
    verts = 0
    faces = []
    for line in open(path, encoding='utf-8', errors='ignore'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        parts = line.split()
        if parts[0] == 'v':
            verts += 1
        elif parts[0] == 'f':
            idx = []
            for tok in parts[1:]:
                v = tok.split('/')[0]
                if v.isdigit():
                    idx.append(int(v))
            if idx:
                faces.append(idx)
    oob = []
    for f in faces:
        for i in f:
            if i < 1 or i > verts:
                oob.append((f, i))
    edges = collections.Counter()
    for f in faces:
        n = len(f)
        for k in range(n):
            a, b = f[k], f[(k + 1) % n]
            edges[tuple(sorted((a, b)))] += 1
    boundary = sum(1 for cnt in edges.values() if cnt == 1)
    return {'vertices': verts, 'faces': len(faces), 'out_of_range': oob[:5],
            'boundary_edges': boundary,
            'verdict': 'OK' if verts and faces and not oob else 'FAIL'}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', required=True)
    a = ap.parse_args()
    r = check(a.file)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r['verdict'] == 'OK' else 1

if __name__ == '__main__':
    sys.exit(main())
