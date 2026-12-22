# -*- coding: utf-8 -*-
"""approval_board.py - render approval_chain jsonl to markdown board (Phase 7b2, L1)."""
import argparse, json, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--chain', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rows = []
    for line in open(a.chain, encoding='utf-8', errors='ignore'):
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    md = ['# 审批链看板（gate 队列）', '',
          '| id | 事项 | 提案者 | 状态 | 备注 |', '|---|---|---|---|---|']
    for r in rows:
        md.append('| %s | %s | %s | %s | %s |' % (r.get('id', ''), r.get('subject', ''),
                  r.get('proposer', ''), r.get('state', ''), r.get('note', '')))
    open(a.out, 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    print(json.dumps({'ok': True, 'rows': len(rows), 'out': a.out}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
