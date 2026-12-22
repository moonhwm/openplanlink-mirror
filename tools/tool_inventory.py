# -*- coding: utf-8 -*-
"""tool_inventory.py - inventory of cairn/tools with compile check (Phase 10b2, L1)."""
import argparse, json, os, py_compile, re, sys

def first_doc(p):
    for line in open(p, encoding='utf-8', errors='ignore'):
        line = line.strip()
        if line.startswith('#'):
            continue
        m = re.match(r'(r?)[\"\']{3}(.*?)[\"\']{3}', line)
        if m:
            return m.group(2)[:80]
        if line.startswith('"""') or line.startswith("'''"):
            return line.strip('"\'')[:80]
        if line:
            return ''
    return ''

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tools-dir', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    items = []
    for name in sorted(os.listdir(a.tools_dir)):
        if not name.endswith('.py'):
            continue
        p = os.path.join(a.tools_dir, name)
        comp = True
        try:
            py_compile.compile(p, doraise=True)
        except Exception:
            comp = False
        src = open(p, encoding='utf-8', errors='ignore').read()
        smoke = ('--smoke' in src) or ('--self-test' in src) or ('smoke' in name.lower())
        items.append({'name': name, 'bytes': os.path.getsize(p),
                      'doc': first_doc(p), 'compile': comp, 'has_smoke': smoke})
    inv = {'ts': int(__import__('time').time()), 'tools': items,
           'total': len(items), 'compile_ok': sum(1 for i in items if i['compile'])}
    open(a.out, 'w', encoding='utf-8').write(json.dumps(inv, ensure_ascii=False, indent=1))
    print(json.dumps({'ok': True, 'total': inv['total'], 'compile_ok': inv['compile_ok'],
                      'out': a.out}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
