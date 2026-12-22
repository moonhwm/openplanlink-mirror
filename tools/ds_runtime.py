# -*- coding: utf-8 -*-
"""ds_runtime.py - config-driven datasource gate (Phase 8b, L1).
Loads ds_sources_*.json; a source whose cred_env is absent = unconfigured (no call)."""
import argparse, json, os, sys, time

try:
    import datasource_adapter as da
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import datasource_adapter as da

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--health', default='')
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding='utf-8'))
    status = []
    called = 0
    for s in cfg['sources']:
        env = s.get('cred_env', '')
        has_cred = bool(env and os.environ.get(env))
        if not s.get('enabled'):
            st = 'disabled'
        elif env and not has_cred:
            st = 'unconfigured'
        else:
            st = 'configured'
        row = {'id': s['id'], 'kind': s['kind'], 'state': st, 'note': s.get('note', '')}
        if st == 'configured' and s['kind'] == 'mock':
            ds = da.DataSource(s['id'], fetch_fn=da.fake_fetch, fallbacks=[])
            rec = ds.call({'q': s['id']})
            row['probe'] = rec['ok']
            called += 1
            if a.health:
                with open(a.health, 'a', encoding='utf-8') as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        status.append(row)
    print(json.dumps({'ok': True, 'sources': len(status), 'called': called, 'status': status},
                     ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
