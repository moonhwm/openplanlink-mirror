# -*- coding: utf-8 -*-
"""env_seal.py - bulk GCM envelope seal/open with manifest (Phase 2b2, L1).
Root key from env OPL_KDF_ROOT_B64; per-file aad = relative name."""
import argparse, base64, hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gcm_smoke as gs

def root():
    b64 = os.environ.get('OPL_KDF_ROOT_B64', '')
    if not b64:
        raise SystemExit('need OPL_KDF_ROOT_B64')
    return base64.b64decode(b64)

def sha256(b):
    return hashlib.sha256(b).hexdigest()

def cmd_seal(a):
    os.makedirs(a.out_dir, exist_ok=True)
    man = {'ver': a.ver, 'files': []}
    for name in sorted(os.listdir(a.dir)):
        p = os.path.join(a.dir, name)
        if not os.path.isfile(p) or name.startswith('.'):
            continue
        data = open(p, 'rb').read()
        env = gs.seal(root(), a.ver, data, name.encode())
        out = os.path.join(a.out_dir, name + '.gcm')
        open(out, 'wb').write(env)
        man['files'].append({'name': name, 'src_sha256': sha256(data),
                             'env_sha256': sha256(env), 'bytes': len(env)})
    open(os.path.join(a.out_dir, 'manifest.json'), 'w', encoding='utf-8').write(
        json.dumps(man, ensure_ascii=False, indent=1))
    print(json.dumps({'ok': True, 'ver': a.ver, 'files': len(man['files']),
                      'manifest': os.path.join(a.out_dir, 'manifest.json')}, ensure_ascii=False))
    return 0

def cmd_open(a):
    man = json.load(open(os.path.join(a.dir, 'manifest.json'), encoding='utf-8'))
    ok = True
    for f in man['files']:
        env = open(os.path.join(a.dir, f['name'] + '.gcm'), 'rb').read()
        try:
            data = gs.open_(root(), env, f['name'].encode())
            match = sha256(data) == f['src_sha256']
        except Exception:
            match = False
        ok = ok and match
        print(' ', f['name'], 'OK' if match else 'FAIL')
    print(json.dumps({'ok': ok, 'files': len(man['files'])}, ensure_ascii=False))
    return 0 if ok else 1

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('seal-dir'); s.add_argument('--dir', required=True); s.add_argument('--out-dir', required=True); s.add_argument('--ver', required=True)
    o = sub.add_parser('open-check'); o.add_argument('--dir', required=True)
    a = ap.parse_args()
    if a.cmd == 'seal-dir':
        return cmd_seal(a)
    if a.cmd == 'open-check':
        return cmd_open(a)
    return 1

if __name__ == '__main__':
    sys.exit(main())
