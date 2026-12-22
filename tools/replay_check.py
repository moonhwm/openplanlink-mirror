# -*- coding: utf-8 -*-
"""replay_check.py - param replay registry (versioned, sha-pinned) for meta-cognition live-update.
register: pin params/dataset/metrics with hashes; verify: recompute dataset sha and compare."""
import argparse, hashlib, json, os, sys, time

REG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'replay_registry.jsonl')

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def sha256_obj(o):
    s = json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

def load():
    if not os.path.exists(REG):
        return []
    out = []
    for line in open(REG, encoding='utf-8'):
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out

def cmd_register(a):
    params = json.loads(a.params) if a.params else {}
    if getattr(a, 'params_file', None):
        params = json.load(open(a.params_file, encoding='utf-8'))
    metrics = json.loads(a.metrics) if a.metrics else {}
    if getattr(a, 'metrics_file', None):
        metrics = json.load(open(a.metrics_file, encoding='utf-8'))
    ds_sha = sha256_file(a.dataset) if a.dataset else ''
    rec = {
        'version': len(load()) + 1,
        'ts': int(time.time()),
        'algo': a.algo,
        'params': params,
        'params_sha': sha256_obj(params),
        'dataset': a.dataset,
        'dataset_sha': ds_sha,
        'metrics': metrics,
        'metrics_sha': sha256_obj(metrics),
    }
    with open(REG, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + '\n')
    print(json.dumps({'ok': True, 'version': rec['version'], 'params_sha': rec['params_sha'][:16],
                      'dataset_sha': rec['dataset_sha'][:16]}, ensure_ascii=False))
    return 0

def cmd_verify(a):
    rows = load()
    v = int(a.version)
    rec = rows[v - 1] if 0 < v <= len(rows) else None
    if rec is None:
        print(json.dumps({'ok': False, 'why': 'no such version'})); return 1
    ok = True
    checks = {}
    if rec['dataset']:
        cur = sha256_file(rec['dataset'])
        checks['dataset_sha_ok'] = cur == rec['dataset_sha']
        ok = ok and checks['dataset_sha_ok']
    curp = sha256_obj(rec['params'])
    checks['params_sha_ok'] = curp == rec['params_sha']
    ok = ok and checks['params_sha_ok']
    curm = sha256_obj(rec['metrics'])
    checks['metrics_sha_ok'] = curm == rec['metrics_sha']
    ok = ok and checks['metrics_sha_ok']
    print(json.dumps({'ok': ok, 'version': v, 'checks': checks}, ensure_ascii=False))
    return 0 if ok else 1

def cmd_list(a):
    rows = load()
    for r in rows[-int(a.n):]:
        print(r['version'], r['algo'], r['ts'], r['params_sha'][:12], r['dataset_sha'][:12])
    return 0

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('register'); r.add_argument('--algo', required=True); r.add_argument('--params', default='{}'); r.add_argument('--params-file', default=''); r.add_argument('--dataset', default=''); r.add_argument('--metrics', default='{}'); r.add_argument('--metrics-file', default='')
    v = sub.add_parser('verify'); v.add_argument('--version', required=True)
    l = sub.add_parser('list'); l.add_argument('-n', default='5')
    a = ap.parse_args()
    if a.cmd == 'register': return cmd_register(a)
    if a.cmd == 'verify': return cmd_verify(a)
    if a.cmd == 'list': return cmd_list(a)
    return 1

if __name__ == '__main__':
    sys.exit(main())
