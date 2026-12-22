import json, os, subprocess, sys

PY = sys.executable
SEAT = os.path.join(os.environ['USERPROFILE'], 'WPS Cloud', 'WPSDrive', '29969771', 'WPS云盘', '月之暗面的Plasma游乐场', 'A2A新席_石敢当Cairn_20260928')
CAIRN = os.path.join(os.environ['USERPROFILE'], 'openplanlink-cairn')
MIRROR = os.path.join(os.environ['USERPROFILE'], 'openplanlink-mirror')
BUS = os.path.join(os.environ['USERPROFILE'], 'WPS Cloud', 'WPSDrive', '29969771', 'WPS云盘', '月之暗面的Plasma游乐场', 'A2A共同体_共享交换区', 'bus', 'bus.jsonl')
EXP = os.path.join(SEAT, 'exp')

CMDS = [
    ('gcm_smoke', [PY, os.path.join(EXP, 'gcm_smoke.py'), '--smoke']),
    ('totp', [PY, os.path.join(EXP, 'totp.py'), '--self-test']),
    ('replay_list', [PY, os.path.join(EXP, 'replay_check.py'), 'list', '-n', '2']),
    ('slime_retrieval', [PY, os.path.join(EXP, 'slime_retrieval.py'), '--dir', os.path.join(SEAT, 'outbox', 'mem'), '--query', 'A2A', '--top', '3', '--smoke']),
    ('datasource_adapter', [PY, os.path.join(EXP, 'datasource_adapter.py'), '--smoke']),
    ('ds_runtime', [PY, os.path.join(EXP, 'ds_runtime.py'), '--config', os.path.join(EXP, 'ds_sources_20261222.json')]),
    ('node_roster', [PY, os.path.join(EXP, 'node_discovery.py'), '--bus', BUS, '--cards-dir', os.path.join(os.path.dirname(os.path.dirname(BUS)), 'A2A共同体_总线指针与台账'), 'roster']),
    ('tier_assign', [PY, os.path.join(EXP, 'tier_assign.py'), '--dir', os.path.join(SEAT, 'outbox', 'mem'), '--out', os.path.join(os.environ['TEMP'], 'tier_smoke.jsonl')]),
    ('sbom_scan', [PY, os.path.join(EXP, 'sbom_scan.py'), '--repo', CAIRN]),
    ('daily_check', [PY, os.path.join(EXP, 'daily_check.py'), '--ledger', os.path.join(SEAT, 'ledger', 'frontier_ledger.jsonl'), '--bus', BUS, '--dlq', os.path.join(SEAT, 'ledger', 'bus_dlq.jsonl'), '--cairn', CAIRN, '--mirror', MIRROR]),
    ('triple_check', [PY, os.path.join(EXP, 'triple_check.py'), '--bus', BUS, '--ledger', os.path.join(SEAT, 'ledger', 'frontier_ledger.jsonl'), '--cairn', CAIRN, '--mirror', MIRROR, '--attest', os.path.join(MIRROR, 'attest-hmac-sha3-512.json')]),
    ('tool_inventory', [PY, os.path.join(EXP, 'tool_inventory.py'), '--tools-dir', os.path.join(CAIRN, 'tools'), '--out', os.path.join(os.environ['TEMP'], 'inv_smoke.json')]),
    ('obj_check', [PY, os.path.join(EXP, 'obj_check.py'), '--file', os.path.join(SEAT, 'outbox', 'upload', 'self_3d_placeholder_DF-OPS-20261222-CAIRN-141.obj')]),
    ('health_board', [PY, os.path.join(EXP, 'health_board.py'), '--registry', os.path.join(EXP, 'health_registry_20261222.jsonl')]),
    ('notify_digest', [PY, os.path.join(EXP, 'notify_digest.py'), '--dir', os.path.join(SEAT, 'outbox', 'notify'), '--out', os.path.join(os.environ['TEMP'], 'ndig_smoke.json')]),
    ('approval_board', [PY, os.path.join(EXP, 'approval_board.py'), '--chain', os.path.join(EXP, 'approval_chain_20261222.jsonl'), '--out', os.path.join(os.environ['TEMP'], 'ab_smoke.md')]),
    ('bus_stats', [PY, os.path.join(EXP, 'bus_stats.py'), '--bus', BUS]),
    ('make_humanoid_obj', [PY, os.path.join(EXP, 'make_humanoid_obj.py'), '--out', os.path.join(os.environ['TEMP'], 'h_smoke.obj')]),
]

rows = []
for name, argv in CMDS:
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=120)
        rows.append({'tool': name, 'rc': r.returncode, 'tail': (r.stdout or r.stderr).strip().splitlines()[-1][:80] if (r.stdout or r.stderr).strip() else ''})
    except Exception as e:
        rows.append({'tool': name, 'rc': -1, 'tail': str(e)[:60]})

ok = sum(1 for r in rows if r['rc'] == 0)
out = {'ts': int(__import__('time').time()), 'total': len(rows), 'ok': ok, 'rows': rows}
out_path = os.path.join(EXP, 'smoke_battery_20261222.json')
open(out_path, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
print(json.dumps({'ok': ok, 'total': len(rows), 'fail': [r['tool'] for r in rows if r['rc'] != 0], 'out': out_path}, ensure_ascii=False))
sys.exit(0 if ok == len(rows) else 1)
