#!/usr/bin/env node
// test_panel.mjs — 自动化正例与负例测试（Node.js 内置模块，零第三方依赖）
// 覆盖：无令牌401 / 过期令牌401 / 篡改签名401 / 重放nonce401 /
//       篡改审计链被 verify_chain.py 检出 / 同种子逐拍一致 / 公开层无需令牌可读。

import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import http from 'node:http';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SERVER = path.join(__dirname, 'server.js');
const VERIFY = path.join(__dirname, 'verify_chain.py');

let pass = 0;
let fail = 0;
const failures = [];

function check(name, cond, detail) {
  if (cond) {
    pass++;
    console.log('  PASS  ' + name + (detail ? '  [' + detail + ']' : ''));
  } else {
    fail++;
    failures.push(name);
    console.log('  FAIL  ' + name + (detail ? '  [' + detail + ']' : ''));
  }
}
function section(t) { console.log('\n[' + t + ']'); }

function freePort() {
  return new Promise((resolve, reject) => {
    const s = http.createServer();
    s.on('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const p = s.address().port;
      s.close(() => resolve(p));
    });
  });
}

async function startServer(opts) {
  const env = Object.assign({}, process.env, {
    PANEL_HMAC_KEY: opts.hmacKey,
    PANEL_DATA_DIR: opts.dataDir,
    PANEL_SEED: opts.seed,
    PANEL_PORT: String(opts.port),
  });
  if (opts.issuerSecret) env.PANEL_ISSUER_SECRET = opts.issuerSecret;
  else delete env.PANEL_ISSUER_SECRET;

  const child = spawn(process.execPath, [SERVER], { env, stdio: ['ignore', 'pipe', 'pipe'] });
  let logs = '';
  child.stdout.on('data', d => { logs += d.toString(); });
  child.stderr.on('data', d => { logs += d.toString(); });

  const deadline = Date.now() + 8000;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) throw new Error('server exited early: ' + logs);
    try {
      const r = await fetch('http://127.0.0.1:' + opts.port + '/api/health', {
        signal: AbortSignal.timeout(400),
      });
      if (r.ok) return child;
    } catch (e) { /* not ready */ }
    await new Promise(r => setTimeout(r, 60));
  }
  throw new Error('server not ready: ' + logs);
}

function stopServer(child) {
  try { if (child && child.exitCode === null) child.kill('SIGTERM'); } catch (e) { /* ignore */ }
}

async function req(port, method, pathname, opts) {
  opts = opts || {};
  const headers = { 'Content-Type': 'application/json' };
  if (opts.token) headers['Authorization'] = 'Bearer ' + opts.token;
  if (opts.issuerSecret) headers['X-Issuer-Secret'] = opts.issuerSecret;
  let r;
  try {
    r = await fetch('http://127.0.0.1:' + port + pathname, {
      method,
      headers,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
      signal: AbortSignal.timeout(4000),
    });
  } catch (e) {
    return { status: 0, data: null, error: String(e) };
  }
  let data = null;
  try { data = await r.json(); } catch (e) { /* non-json */ }
  return { status: r.status, data };
}

function tamperSig(token) {
  const parts = token.split('.');
  const s = parts[1].split('');
  s[0] = (s[0] === 'A') ? 'B' : 'A';
  return parts[0] + '.' + s.join('');
}

async function main() {
  const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'panel-ref-'));
  const hmacKey = crypto.randomBytes(32).toString('hex'); // 测试临时密钥，不写入任何产物
  const issuerSecret = 'issuer-' + crypto.randomBytes(6).toString('hex');
  const seed = 'TEST-SEED-DETERMINISTIC-2026';
  const servers = [];

  try {
    const port = await freePort();
    const dataDir = path.join(tmpRoot, 'run1');
    const srv = await startServer({ dataDir, seed, port, hmacKey, issuerSecret });
    servers.push(srv);

    // 1. 公开只读层
    section('1. 公开只读层（无需令牌）');
    const pub0 = await req(port, 'GET', '/api/public/state');
    check('GET /api/public/state 返回 200', pub0.status === 200, 'status=' + pub0.status);
    check('响应含 state 与 chain 只读副本',
      !!(pub0.data && pub0.data.ok && pub0.data.state && Array.isArray(pub0.data.chain)));
    check('初始链为空', !!(pub0.data && pub0.data.chain.length === 0));

    // 2. 无令牌访问控制台层
    section('2. 无令牌访问控制台层');
    const noTok = await req(port, 'POST', '/api/control/step', { body: {} });
    check('无令牌 POST /api/control/step 返回 401', noTok.status === 401, 'status=' + noTok.status);
    check('错误码 token_required', !!(noTok.data && noTok.data.error === 'token_required'));

    // 3. 签发端点引导口令
    section('3. 令牌签发端点引导口令');
    const noIssuer = await req(port, 'POST', '/api/auth/token', { body: { expiresIn: 300 } });
    check('缺少 X-Issuer-Secret 签发被拒 403', noIssuer.status === 403, 'status=' + noIssuer.status);

    // 4. 正常令牌推进
    section('4. 正常令牌推进与审计链写入');
    const issued = await req(port, 'POST', '/api/auth/token', { body: { expiresIn: 300 }, issuerSecret });
    check('签发端点返回 200', issued.status === 200, 'status=' + issued.status);
    const token1 = issued.data && issued.data.token;
    check('签发返回 Bearer token', typeof token1 === 'string' && token1.length > 20);
    check('响应未回显 HMAC 密钥', !JSON.stringify(issued.data || {}).includes(hmacKey));
    const step1 = await req(port, 'POST', '/api/control/step', { token: token1, body: {} });
    check('有效令牌推进返回 200', step1.status === 200, 'status=' + step1.status);
    check('返回 hash 为 64 位小写十六进制',
      !!(step1.data && /^[0-9a-f]{64}$/.test(step1.data.hash || '')));
    check('推进 seq=1', !!(step1.data && step1.data.step && step1.data.step.seq === 1));

    // 5. 过期令牌
    section('5. 过期令牌');
    const expIssued = await req(port, 'POST', '/api/auth/token', { body: { expiresIn: -1 }, issuerSecret });
    const expToken = expIssued.data && expIssued.data.token;
    const expStep = await req(port, 'POST', '/api/control/step', { token: expToken, body: {} });
    check('过期令牌返回 401', expStep.status === 401, 'status=' + expStep.status);
    check('错误码 token_expired', !!(expStep.data && expStep.data.error === 'token_expired'));

    // 6. 篡改签名
    section('6. 篡改签名');
    const sigIssued = await req(port, 'POST', '/api/auth/token', { body: { expiresIn: 300 }, issuerSecret });
    const badToken = tamperSig(sigIssued.data.token);
    const badStep = await req(port, 'POST', '/api/control/step', { token: badToken, body: {} });
    check('篡改签名返回 401', badStep.status === 401, 'status=' + badStep.status);
    check('错误码 bad_signature', !!(badStep.data && badStep.data.error === 'bad_signature'));

    // 7. 重放 nonce
    section('7. 重放 nonce 防重放');
    const rpIssued = await req(port, 'POST', '/api/auth/token', { body: { expiresIn: 300 }, issuerSecret });
    const rpToken = rpIssued.data.token;
    const rp1 = await req(port, 'POST', '/api/control/step', { token: rpToken, body: {} });
    const rp2 = await req(port, 'POST', '/api/control/step', { token: rpToken, body: {} });
    check('重放令牌首次成功', rp1.status === 200, 'status=' + rp1.status);
    check('重放令牌第二次返回 401', rp2.status === 401, 'status=' + rp2.status);
    check('错误码 nonce_replayed', !!(rp2.data && rp2.data.error === 'nonce_replayed'));

    // 8. 公开层审计链回读与结构
    section('8. 审计链结构与公开回读');
    const pub1 = await req(port, 'GET', '/api/public/state');
    const chain = pub1.data && pub1.data.chain;
    check('公开层可见已写入条目', Array.isArray(chain) && chain.length >= 2,
      'len=' + (chain ? chain.length : 'n/a'));
    if (chain && chain.length) {
      const e0 = chain[0];
      check('首条 prev_hash=GENESIS', e0.prev_hash === 'GENESIS');
      const keys = JSON.stringify(Object.keys(e0));
      check('字段序 seq,ts,type,actor,params,prev_hash,hash',
        keys === JSON.stringify(['seq', 'ts', 'type', 'actor', 'params', 'prev_hash', 'hash']), keys);
      check('hash 为小写 64-hex', /^[0-9a-f]{64}$/.test(e0.hash || ''));
    } else {
      check('首条 prev_hash=GENESIS', false, 'no chain');
      check('字段序固定', false, 'no chain');
      check('hash 为小写 64-hex', false, 'no chain');
    }

    // 9. verify_chain.py：正常链 + 篡改链
    section('9. 独立复算 verify_chain.py');
    const chainPath = path.join(dataDir, 'chain.jsonl');
    const vrOK = spawnSync('python', [VERIFY, chainPath], { encoding: 'utf8' });
    check('正常链 verify 退出码 0', vrOK.status === 0, 'exit=' + vrOK.status);
    check('正常链输出 PASS', /PASS/.test(vrOK.stdout || ''));

    const tamperedPath = path.join(tmpRoot, 'tampered.jsonl');
    const objs = fs.readFileSync(chainPath, 'utf8').trimEnd().split('\n').map(l => JSON.parse(l));
    objs[0].hash = '0'.repeat(64); // 篡改第一条 hash
    fs.writeFileSync(tamperedPath, objs.map(o => JSON.stringify(o)).join('\n') + '\n', 'utf8');
    const vrBad = spawnSync('python', [VERIFY, tamperedPath], { encoding: 'utf8' });
    check('篡改链 verify 退出码非 0', (vrBad.status || 0) !== 0, 'exit=' + vrBad.status);
    check('篡改链输出 FAIL', /FAIL/.test(vrBad.stdout || ''));
    check('篡改链报告断链位置', /断链位置/.test(vrBad.stdout || ''));

    // 落一份链到默认数据目录，供 python verify_chain.py 无参运行演示
    const defaultDataDir = path.join(__dirname, 'data');
    fs.mkdirSync(defaultDataDir, { recursive: true });
    fs.copyFileSync(chainPath, path.join(defaultDataDir, 'chain.jsonl'));

    // 10. 同种子逐拍一致性（独立实例双端对账）
    section('10. 同种子逐拍一致性');
    const detPort = await freePort();
    const detData = path.join(tmpRoot, 'det');
    const detSrv = await startServer({ dataDir: detData, seed, port: detPort, hmacKey, issuerSecret });
    servers.push(detSrv);
    const detVals = [];
    for (let i = 0; i < 2; i++) {
      const tk = await req(detPort, 'POST', '/api/auth/token', { body: { expiresIn: 300 }, issuerSecret });
      const st = await req(detPort, 'POST', '/api/control/step', { token: tk.data.token, body: {} });
      if (st.data && st.data.step) detVals.push(st.data.step.value);
    }
    const run1Vals = chain.slice(0, 2).map(h => h.params && h.params.value);
    check('同种子两实例前两拍 value 一致',
      JSON.stringify(run1Vals) === JSON.stringify(detVals),
      'run1=' + JSON.stringify(run1Vals) + ' det=' + JSON.stringify(detVals));
    check('确定性对账含两拍', detVals.length === 2);

    // 11. 状态与链一致性
    const pub2 = await req(port, 'GET', '/api/public/state');
    check('公开层 seq 与审计链条数一致',
      !!(pub2.data && pub2.data.state.seq === pub2.data.chain_length),
      'seq=' + (pub2.data && pub2.data.state.seq) + ' len=' + (pub2.data && pub2.data.chain_length));

  } finally {
    servers.forEach(stopServer);
    await new Promise(r => setTimeout(r, 150));
    try { fs.rmSync(tmpRoot, { recursive: true, force: true }); } catch (e) { /* ignore */ }
  }

  console.log('\n========================================');
  console.log('TOTAL  pass=' + pass + '  fail=' + fail);
  console.log('========================================');
  if (fail > 0) {
    console.log('FAILED CASES:');
    failures.forEach(f => console.log('  - ' + f));
    process.exitCode = 1;
  } else {
    console.log('ALL TESTS PASSED');
  }
}

main().catch(err => {
  console.error('TEST HARNESS ERROR:', (err && err.stack) || err);
  process.exitCode = 1;
});
