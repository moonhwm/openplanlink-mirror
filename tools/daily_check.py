# -*- coding: utf-8 -*-
"""daily_check.py - routine health check (Phase 10b, L1): ledger lag, EX rows, repo unpushed,
DLQ rows, R_mem. Verdicts OK/WARN/FAIL per threshold."""
import argparse, ctypes, json, os, re, subprocess, sys, time

class MS(ctypes.Structure):
    _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
                ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]

def mem_mb():
    m = MS(); m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return round(m.ullAvailPhys / 1048576.0, 1)

def lines(p):
    try:
        return sum(1 for _ in open(p, encoding='utf-8', errors='ignore'))
    except Exception:
        return -1

def git_unpushed(repo):
    try:
        out = subprocess.run(['git', 'rev-list', '--count', '@{u}..HEAD'], cwd=repo,
                             capture_output=True, text=True, timeout=60)
        return int(out.stdout.strip() or -1)
    except Exception:
        return -2

def last_ts_minutes(path):
    try:
        last = None
        for line in open(path, encoding='utf-8', errors='ignore'):
            line = line.strip()
            if line:
                last = line
        if not last:
            return None, -1
        obj = json.loads(last)
        ts = obj.get('ts') or obj.get('stamp') or ''
        m = re.search(r'(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})', str(ts))
        if m:
            t = time.mktime((int(m.group(1)), int(m.group(2)), int(m.group(3)),
                             int(m.group(4)), int(m.group(5)), 0, 0, 0, -1))
            return ts, (time.time() - t) / 60.0
        return ts, -1
    except Exception:
        return None, -1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--bus', required=True)
    ap.add_argument('--dlq', required=True)
    ap.add_argument('--cairn', required=True)
    ap.add_argument('--mirror', required=True)
    a = ap.parse_args()
    checks = []
    ts, lag = last_ts_minutes(a.ledger)
    checks.append({'item': 'ledger_lag_min', 'value': round(lag, 1) if lag is not None else None,
                   'verdict': 'OK' if lag is not None and lag <= 60 else 'WARN'})
    checks.append({'item': 'ledger_ts', 'value': ts})
    eb = lines(a.bus)
    checks.append({'item': 'ex_rows', 'value': eb, 'verdict': 'OK' if eb > 0 else 'FAIL'})
    for name, repo in (('cairn', a.cairn), ('mirror', a.mirror)):
        u = git_unpushed(repo)
        checks.append({'item': name + '_unpushed', 'value': u,
                       'verdict': 'OK' if u == 0 else ('FAIL' if u > 0 else 'WARN(no-upstream)')})
    dl = lines(a.dlq)
    checks.append({'item': 'dlq_rows', 'value': dl, 'verdict': 'OK' if 0 <= dl <= 8 else 'WARN'})
    mm = mem_mb()
    checks.append({'item': 'r_mem_mb', 'value': mm,
                   'verdict': 'OK' if mm >= 819.2 else ('WARN' if mm >= 512 else 'FAIL')})
    print(json.dumps({'ok': True, 'ts': int(time.time()), 'checks': checks}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
