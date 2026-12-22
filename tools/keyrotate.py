# -*- coding: utf-8 -*-
"""keyrotate.py - key version registry + envelope rotation/migration (Phase 2b, L1).
Root key comes from env OPL_KDF_ROOT_B64 (base64, 32B) - never persisted.
Registry stores only sha256 of derived keys (audit), never keys themselves."""
import argparse, base64, hashlib, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REG = os.path.join(HERE, 'keys_registry.jsonl')

try:
    import gcm_smoke as gs
except ImportError:
    sys.path.insert(0, HERE)
    import gcm_smoke as gs


def root():
    b64 = os.environ.get('OPL_KDF_ROOT_B64', '')
    if not b64:
        raise SystemExit('need OPL_KDF_ROOT_B64')
    return base64.b64decode(b64)


def load():
    out = []
    if os.path.exists(REG):
        for line in open(REG, encoding='utf-8'):
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def key_for(ver):
    return gs.derive(root(), ver, b'enc')


def cmd_register(a):
    ver = a.version
    kh = hashlib.sha256(key_for(ver)).hexdigest()
    prev = load()[-1]['hash_self'] if load() else 'GENESIS'
    rec = {'version': ver, 'ts': int(time.time()), 'key_hash': kh, 'hash_prev': prev}
    rec['hash_self'] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()
    with open(REG, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, sort_keys=True) + '\n')
    print(json.dumps({'ok': True, 'version': ver, 'key_hash': kh[:16]}, ensure_ascii=False))
    return 0


def cmd_rotate(a):
    blob = open(a.file, 'rb').read()
    ver_old = blob[len(gs.HDR):].split(b'|', 1)[0].decode()
    plain = gs.open_(root(), blob, a.aad.encode())
    newblob = gs.seal(root(), a.to, plain, a.aad.encode())
    with open(a.file, 'wb') as f:
        f.write(newblob)
    rec = {'op': 'rotate', 'ts': int(time.time()), 'file': a.file, 'from': ver_old, 'to': a.to}
    with open(REG, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, sort_keys=True) + '\n')
    print(json.dumps({'ok': True, 'file': a.file, 'from': ver_old, 'to': a.to,
                      'bytes': len(newblob)}, ensure_ascii=False))
    return 0


def cmd_verify(a):
    rows = load()
    n = 0
    for r in rows:
        if 'version' in r:
            calc = hashlib.sha256(json.dumps({k: v for k, v in r.items() if k != 'hash_self'},
                                             sort_keys=True).encode()).hexdigest()
            if calc != r['hash_self']:
                print(json.dumps({'ok': False, 'why': 'hash mismatch @ ' + r['version']})); return 1
            n += 1
    # envelope check
    if a.file and os.path.exists(a.file):
        blob = open(a.file, 'rb').read()
        try:
            gs.open_(root(), blob, a.aad.encode())
            env_ok = True
        except Exception:
            env_ok = False
        print(json.dumps({'ok': env_ok, 'registry_versions': n, 'envelope': 'OK' if env_ok else 'FAIL'},
                         ensure_ascii=False))
        return 0 if env_ok else 1
    print(json.dumps({'ok': True, 'registry_versions': n}, ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('register'); r.add_argument('--version', required=True)
    rot = sub.add_parser('rotate'); rot.add_argument('--file', required=True); rot.add_argument('--to', required=True); rot.add_argument('--aad', default='ctx')
    v = sub.add_parser('verify'); v.add_argument('--file', default=''); v.add_argument('--aad', default='ctx')
    a = ap.parse_args()
    if a.cmd == 'register': return cmd_register(a)
    if a.cmd == 'rotate': return cmd_rotate(a)
    if a.cmd == 'verify': return cmd_verify(a)
    return 1


if __name__ == '__main__':
    sys.exit(main())
