# -*- coding: utf-8 -*-
"""bus_stats.py - EX bus aggregates: per-day, per-seat, per-kind (Phase 3b2, L1)."""
import argparse, collections, json, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bus', required=True)
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    days = collections.Counter()
    seats = collections.Counter()
    kinds = collections.Counter()
    n = 0
    for line in open(a.bus, encoding='utf-8', errors='ignore'):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        n += 1
        days[r.get('ts', '')[:10]] += 1
        seats[r.get('seat', '?')] += 1
        kinds[r.get('kind', '?')] += 1
    out = {'rows': n,
           'by_day': dict(sorted(days.items())),
           'by_seat': dict(sorted(seats.items())),
           'by_kind': dict(sorted(kinds.items()))}
    print(json.dumps(out, ensure_ascii=False))
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    return 0

if __name__ == '__main__':
    sys.exit(main())
