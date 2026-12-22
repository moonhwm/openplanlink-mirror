# -*- coding: utf-8 -*-
"""notify_digest.py - index outbox/notify updates (Phase 1b2, L1)."""
import argparse, json, os, re, sys, time

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rows = []
    for name in sorted(os.listdir(a.dir)):
        p = os.path.join(a.dir, name)
        if not os.path.isfile(p) or not name.endswith('.md'):
            continue
        txt = open(p, encoding='utf-8', errors='ignore').read()
        m = re.search(r'doc_update_(\d{8})_(\d{4})', name)
        stamp = (m.group(1) + ' ' + m.group(2)) if m else ''
        changed = re.findall(r'-\s+\*\*([A-Za-z_0-9]+)\*\*', txt)
        rows.append({'file': name, 'stamp': stamp, 'changed_docs': sorted(set(changed)),
                     'mtime': int(os.path.getmtime(p))})
    dig = {'ts': int(time.time()), 'notify_files': len(rows), 'digest': rows}
    open(a.out, 'w', encoding='utf-8').write(json.dumps(dig, ensure_ascii=False, indent=1))
    print(json.dumps({'ok': True, 'files': len(rows), 'out': a.out}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
