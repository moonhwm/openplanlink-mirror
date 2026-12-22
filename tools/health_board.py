# -*- coding: utf-8 -*-
"""health_board.py - aggregate health_registry jsonl per datasource (Phase 8b2, L1)."""
import argparse, json, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--registry', required=True)
    a = ap.parse_args()
    agg = {}
    n = 0
    for line in open(a.registry, encoding='utf-8', errors='ignore'):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        n += 1
        ds = r.get('ds', '?')
        d = agg.setdefault(ds, {'ok': 0, 'fail': 0, 'lat_ms': [], 'last_ts': 0, 'last_status': ''})
        if r.get('ok'):
            d['ok'] += 1
        else:
            d['fail'] += 1
        if r.get('latency_ms') is not None:
            d['lat_ms'].append(r['latency_ms'])
        if r.get('ts', 0) > d['last_ts']:
            d['last_ts'] = r['ts']
            d['last_status'] = r.get('status', '')
    board = []
    for ds, d in sorted(agg.items()):
        lat = sorted(d['lat_ms'])
        p50 = lat[len(lat) // 2] if lat else 0
        total = d['ok'] + d['fail']
        board.append({'ds': ds, 'ok': d['ok'], 'fail': d['fail'],
                      'success_rate': round(d['ok'] / total, 3) if total else 0,
                      'p50_lat_ms': p50, 'last_status': d['last_status']})
    print(json.dumps({'ok': True, 'rows': n, 'board': board}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
