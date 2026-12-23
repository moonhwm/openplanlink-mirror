# -*- coding: utf-8 -*-
"""totp.py - RFC 6238 TOTP soft token (stdlib only, L1). Secret via env OPL_TOTP_SECRET
(base32 or raw ASCII seed), never persisted. Self-test uses RFC 6238 Appendix B vectors."""
import argparse, base64, hashlib, hmac, os, secrets, struct, sys, time

# 生产/A2A 节点接口契约为 6 位；RFC 6238 Appendix B 的 SHA1 向量为 8 位，自测显式传 8。
DIGITS = 6
RFC_VECTOR_DIGITS = 8
STEP = 30


def b32decode_flex(s):
    s = s.strip().replace(' ', '').upper()
    if all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567=' for c in s):
        return base64.b32decode(s + '=' * ((8 - len(s) % 8) % 8))
    return s.encode('utf-8')


def _hotp(key, counter, digits=DIGITS):
    msg = struct.pack('>Q', counter)
    h = hmac.new(key, msg, hashlib.sha1).digest()
    off = h[-1] & 0x0F
    code = (struct.unpack('>I', h[off:off + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code).zfill(digits)


# 新代码可继续使用 hotp 名称；SDD spec 与旧调用方使用 _hotp。
hotp = _hotp


def totp(key, t=None, step=STEP, digits=DIGITS):
    t = int(time.time()) if t is None else int(t)
    return _hotp(key, t // step, digits)


def verify(key, code, t=None, step=STEP, digits=DIGITS, window=1):
    t = int(time.time()) if t is None else int(t)
    code = str(code)
    for dt in range(-window, window + 1):
        if hmac.compare_digest(totp(key, t + dt * step, step, digits), code):
            return True
    return False


def gen_secret(nbytes=20):
    """生成 base32 随机密钥（供 TOTP 应用导入）；不写盘、不打印。"""
    return base64.b32encode(secrets.token_bytes(nbytes)).decode('ascii')


def self_test():
    seed = b'12345678901234567890'
    vecs = [(59, '94287082'), (1111111109, '07081804'), (1111111111, '14050471'),
            (1234567890, '89005924'), (2000000000, '69279037'), (20000000000, '65353130')]
    ok = True
    for t, want in vecs:
        got = totp(seed, t=t, digits=RFC_VECTOR_DIGITS)
        if got != want:
            ok = False
            print('FAIL t=%d got=%s want=%s' % (t, got, want))
    production_code = totp(seed)
    if len(production_code) != DIGITS or not verify(seed, production_code):
        ok = False
        print('FAIL production default digits/verify code=%s' % production_code)
    print('self_test', 'OK' if ok else 'FAIL')
    return ok


def cmd_gen(a):
    key = b32decode_flex(os.environ.get('OPL_TOTP_SECRET', ''))
    if not key:
        raise SystemExit('need OPL_TOTP_SECRET')
    print(totp(key))
    return 0


def cmd_verify(a):
    key = b32decode_flex(os.environ.get('OPL_TOTP_SECRET', ''))
    if not key:
        raise SystemExit('need OPL_TOTP_SECRET')
    now = int(time.time())
    ok = False
    for dt in range(-1, 2):
        if totp(key, now + dt * STEP) == a.code:
            ok = True
    print('verify', 'OK' if ok else 'FAIL')
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--self-test', action='store_true')
    sub = ap.add_subparsers(dest='cmd')
    g = sub.add_parser('gen')
    v = sub.add_parser('verify'); v.add_argument('--code', required=True)
    a = ap.parse_args()
    if a.self_test:
        return 0 if self_test() else 1
    if a.cmd == 'gen':
        return cmd_gen(a)
    if a.cmd == 'verify':
        return cmd_verify(a)
    return 1


if __name__ == '__main__':
    sys.exit(main())
