# -*- coding: utf-8 -*-
"""triple_check.py - SOP step-4 reconciliation (Phase 10b3, L1): EX seq/id, ledger hash,
repo heads/unpushed, mirror attest root."""
import argparse, json, os, subprocess, sys, time

def last_line(p):
    last = ''
    for line in open(p, encoding='utf-8', errors='ignore'):
        line = line.strip()
        if line:
            last = line
    return last

def git_head_unpushed(repo):
    try:
        h = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=repo,
                           capture_output=True, text=True, timeout=60).stdout.strip()
        u = subprocess.run(['git', 'rev-list', '--count', '@{u}..HEAD'], cwd=repo,
                           capture_output=True, text=True, timeout=60).stdout.strip()
        return h, int(u or -1)
    except Exception:
        return '?', -2

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bus', required=True)
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--cairn', required=True)
    ap.add_argument('--mirror', required=True)
    ap.add_argument('--attest', required=True)
    a = ap.parse_args()
    bus_last = json.loads(last_line(a.bus))
    led_last = json.loads(last_line(a.ledger))
    led_hash = led_last.get('hash') or led_last.get('chain_hash') or ''
    ch, cu = git_head_unpushed(a.cairn)
    mh, mu = git_head_unpushed(a.mirror)
    attest = json.load(open(a.attest, encoding='utf-8'))
    root = attest.get('merkle_root_sha3_512', '')[:24]
    print(json.dumps({
        'ts': int(time.time()),
        'ex_seq': bus_last.get('seq'), 'ex_id': str(bus_last.get('id', ''))[:16],
        'ledger_rows': sum(1 for _ in open(a.ledger, encoding='utf-8')),
        'ledger_last_hash': led_hash[:24],
        'cairn_head': ch, 'cairn_unpushed': cu,
        'mirror_head': mh, 'mirror_unpushed': mu,
        'attest_root24': root,
    }, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
