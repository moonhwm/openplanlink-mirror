# -*- coding: utf-8 -*-
"""node_discovery.py - node discovery + seat registration (Phase 3b, L1).
roster: aggregate seats from EX bus + seat-card dir; register: write seat card JSONL."""
import argparse, glob, hashlib, json, os, sys, time

FIELDS = ['id', 'name', 'role', 'channel', 'capabilities', 'ts']


def load_bus(bus):
    rows = []
    if os.path.exists(bus):
        for line in open(bus, encoding='utf-8'):
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
    return rows


def roster(bus, cards_dir):
    rows = load_bus(bus)
    seats = {}
    for r in rows:
        s = r.get('seat', '?')
        d = seats.setdefault(s, {'id': s, 'count': 0, 'first_seq': None, 'last_seq': None,
                                 'last_ts': '', 'last_kind': ''})
        seq = r.get('seq')
        if seq is not None:
            d['count'] += 1
            d['first_seq'] = seq if d['first_seq'] is None else min(d['first_seq'], seq)
            d['last_seq'] = max(d['last_seq'] if d['last_seq'] is not None else seq, seq)
            d['last_ts'] = r.get('ts', '')
            d['last_kind'] = r.get('kind', '')
    cards = {}
    for f in sorted(glob.glob(os.path.join(cards_dir, 'seat_card_*.json'))):
        try:
            c = json.load(open(f, encoding='utf-8'))
            cards[c['id']] = c
        except Exception:
            pass
    out = []
    for s, d in sorted(seats.items()):
        card = cards.get(s, {})
        out.append({'seat': s, 'name': card.get('name', ''),
                    'role': card.get('role', ''), 'bus_count': d['count'],
                    'first_seq': d['first_seq'], 'last_seq': d['last_seq'],
                    'last_ts': d['last_ts'], 'last_kind': d['last_kind']})
    print(json.dumps({'ok': True, 'bus_rows': len(rows), 'seats': out}, ensure_ascii=False))
    return 0


def register(cards_dir, a):
    card = {
        'id': a.id,
        'name': a.name,
        'role': a.role,
        'channel': 'EX bus + mirror',
        'capabilities': [c for c in a.caps.split(',') if c],
        'ts': int(time.time()),
    }
    missing = [k for k in FIELDS if k not in card]
    if missing:
        print(json.dumps({'ok': False, 'why': 'missing ' + str(missing)}))
        return 1
    os.makedirs(cards_dir, exist_ok=True)
    path = os.path.join(cards_dir, 'seat_card_%s.json' % a.id)
    body = json.dumps(card, ensure_ascii=False, sort_keys=True)
    sha = hashlib.sha3_512(body.encode('utf-8')).hexdigest()[:24]
    with open(path, 'w', encoding='utf-8') as f:
        f.write(body + '\n')
    print(json.dumps({'ok': True, 'path': path, 'sha': sha}, ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bus', default='')
    ap.add_argument('--cards-dir', default='.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('roster')
    reg = sub.add_parser('register')
    reg.add_argument('--id', required=True)
    reg.add_argument('--name', required=True)
    reg.add_argument('--role', default='')
    reg.add_argument('--caps', default='')
    a = ap.parse_args()
    if a.cmd == 'roster':
        return roster(a.bus, a.cards_dir)
    if a.cmd == 'register':
        return register(a.cards_dir, a)
    return 1


if __name__ == '__main__':
    sys.exit(main())
