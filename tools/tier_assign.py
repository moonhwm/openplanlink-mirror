# -*- coding: utf-8 -*-
"""tier_assign.py - hot/warm/cold tier classification (Phase 4b, L1).
hot <=1d, warm <=7d, cold >7d (mtime); writes tier index jsonl + aggregates."""
import argparse, hashlib, json, os, sys, time

def sha16(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()[:16]

def tier_of(mtime, now):
    age_d = (now - mtime) / 86400.0
    if age_d <= 1:
        return 'hot'
    if age_d <= 7:
        return 'warm'
    return 'cold'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--now', type=float, default=0.0)
    a = ap.parse_args()
    now = a.now if a.now else time.time()
    rows = []
    for dp, dn, fn in os.walk(a.dir):
        for name in fn:
            p = os.path.join(dp, name)
            try:
                st = os.stat(p)
            except Exception:
                continue
            rows.append({'path': p, 'mtime': int(st.st_mtime), 'bytes': st.st_size,
                         'tier': tier_of(st.st_mtime, now), 'sha': sha16(p)})
    agg = {}
    for r in rows:
        t = r['tier']
        d = agg.setdefault(t, {'files': 0, 'bytes': 0})
        d['files'] += 1
        d['bytes'] += r['bytes']
    with open(a.out, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n')
    print(json.dumps({'ok': True, 'out': a.out, 'files': len(rows), 'agg': agg}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
