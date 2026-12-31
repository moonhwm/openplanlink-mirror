#!/usr/bin/env node
// server.js — OpenPlanLink Panel 标准 v1 生产化参考实现
// 零第三方依赖；仅绑定 127.0.0.1（禁止 0.0.0.0）。
// 两级访问：公开只读层 / 令牌控制台层。
// 密钥来自环境变量 PANEL_HMAC_KEY，禁止硬编码，禁止在响应与日志中回显。

import http from 'node:http';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// ---------------------------------------------------------------------------
// 配置（全部来自环境变量，带安全默认值）
// ---------------------------------------------------------------------------
const HOST = '127.0.0.1'; // 硬红线：仅回环地址
const PORT = parseInt(process.env.PANEL_PORT || '8731', 10);
const HMAC_KEY = process.env.PANEL_HMAC_KEY; // 必需，无硬编码
const ISSUER_SECRET = process.env.PANEL_ISSUER_SECRET || ''; // 可选：签发端点引导口令
const SEED = process.env.PANEL_SEED || 'OPENPLANLINK-V2-SEED-2026';
const DATA_DIR = process.env.PANEL_DATA_DIR || path.join(__dirname, 'data');
const CHAIN_FILE = path.join(DATA_DIR, 'chain.jsonl');
const STATE_FILE = path.join(DATA_DIR, 'state.json');
const DEFAULT_TTL = 300; // 令牌默认有效期（秒）
const MAX_TTL = 86400; // 允许的最大有效期，测试可用负值签发过期令牌

if (!HMAC_KEY) {
  console.error('[FATAL] 环境变量 PANEL_HMAC_KEY 未设置；拒绝以硬编码密钥启动。');
  process.exit(1);
}

// ---------------------------------------------------------------------------
// 规范序列化（与 verify_chain.py 严格一致）
// 规则：顶层按固定字段顺序 seq,ts,type,actor,params,prev_hash 拼成紧凑 JSON；
//       params 内部按键字典序递归排序；字符串用 JSON 转义；整数用十进制；无空格。
// ---------------------------------------------------------------------------
function stableValue(v) {
  if (v === null) return 'null';
  if (typeof v === 'number') {
    if (!Number.isFinite(v)) throw new Error('non-finite number');
    return String(v);
  }
  if (typeof v === 'boolean') return v ? 'true' : 'false';
  if (typeof v === 'string') return JSON.stringify(v);
  if (Array.isArray(v)) return '[' + v.map(stableValue).join(',') + ']';
  if (typeof v === 'object') {
    const keys = Object.keys(v).sort();
    return '{' + keys.map(k => JSON.stringify(k) + ':' + stableValue(v[k])).join(',') + '}';
  }
  throw new Error('unsupported value type: ' + typeof v);
}

function canonicalJson(entry) {
  return '{' +
    '"seq":' + stableValue(entry.seq) + ',' +
    '"ts":' + stableValue(entry.ts) + ',' +
    '"type":' + stableValue(entry.type) + ',' +
    '"actor":' + stableValue(entry.actor) + ',' +
    '"params":' + stableValue(entry.params) + ',' +
    '"prev_hash":' + stableValue(entry.prev_hash) +
    '}';
}

function sha256Hex(s) {
  return crypto.createHash('sha256').update(s, 'utf8').digest('hex');
}

// ---------------------------------------------------------------------------
// 状态与 append-only 审计链
// ---------------------------------------------------------------------------
let chain = [];
let state = null;
const usedNonces = new Set(); // 进程内防重放；生产应持久化（见 README 边界声明）

function ensureDataDir() {
  fs.mkdirSync(DATA_DIR, { recursive: true });
}

function loadChain() {
  chain = [];
  if (!fs.existsSync(CHAIN_FILE)) return;
  const text = fs.readFileSync(CHAIN_FILE, 'utf8');
  for (const line of text.split('\n')) {
    const t = line.trim();
    if (!t) continue;
    chain.push(JSON.parse(t));
  }
}

function loadState() {
  if (fs.existsSync(STATE_FILE)) {
    try {
      const loaded = JSON.parse(fs.readFileSync(STATE_FILE, 'utf8'));
      if (loaded.seed === SEED) state = loaded;
    } catch {
      state = null;
    }
  }
  if (!state) {
    state = { seed: SEED, seq: 0, value: 0, tier: 'LOW', history: [] };
  }
}

function appendEntry(entry) {
  ensureDataDir();
  // append-only：只追加，不覆盖既有字节
  fs.appendFileSync(CHAIN_FILE, JSON.stringify(entry) + '\n', 'utf8');
  chain.push(entry);
}

function persistState() {
  ensureDataDir();
  fs.writeFileSync(STATE_FILE, JSON.stringify(state), 'utf8');
}

// ---------------------------------------------------------------------------
// 确定性推进：仅依赖 seed 与 seq，不依赖时间戳或真实随机，
// 保证同种子两次运行逐拍结果一致（双端对账逐拍比对）。
// ---------------------------------------------------------------------------
function deterministicStep(seed, seq) {
  const digest = sha256Hex(`${seed}:${seq}`);
  const value = parseInt(digest.slice(0, 8), 16) % 100;
  return { value, digest };
}

function tierOf(value) {
  if (value < 34) return 'LOW';
  if (value < 67) return 'MID';
  return 'HIGH';
}

// ---------------------------------------------------------------------------
// 短期 HMAC-SHA256 令牌：exp / nonce / scope
// ---------------------------------------------------------------------------
function signToken(payload) {
  const body = Buffer.from(JSON.stringify(payload), 'utf8').toString('base64url');
  const sig = crypto.createHmac('sha256', HMAC_KEY).update(body, 'utf8').digest('base64url');
  return body + '.' + sig;
}

function verifyToken(token) {
  if (typeof token !== 'string') return { ok: false, reason: 'malformed' };
  const parts = token.split('.');
  if (parts.length !== 2 || !parts[0] || !parts[1]) return { ok: false, reason: 'malformed' };
  const [body, sig] = parts;
  const expected = crypto.createHmac('sha256', HMAC_KEY).update(body, 'utf8').digest();
  let provided;
  try {
    provided = Buffer.from(sig, 'base64url');
  } catch {
    return { ok: false, reason: 'malformed' };
  }
  if (provided.length !== expected.length || !crypto.timingSafeEqual(provided, expected)) {
    return { ok: false, reason: 'bad_signature' };
  }
  let payload;
  try {
    payload = JSON.parse(Buffer.from(body, 'base64url').toString('utf8'));
  } catch {
    return { ok: false, reason: 'malformed' };
  }
  if (payload.scope !== 'control:step') return { ok: false, reason: 'bad_scope' };
  const now = Math.floor(Date.now() / 1000);
  if (typeof payload.exp !== 'number' || !Number.isFinite(payload.exp) || payload.exp <= now) {
    return { ok: false, reason: 'expired' };
  }
  if (typeof payload.nonce !== 'string' || !payload.nonce) return { ok: false, reason: 'malformed' };
  if (usedNonces.has(payload.nonce)) return { ok: false, reason: 'replayed' };
  return { ok: true, payload };
}

// ---------------------------------------------------------------------------
// HTTP 辅助
// ---------------------------------------------------------------------------
function json(res, status, obj) {
  const body = JSON.stringify(obj);
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(body),
    'Cache-Control': 'no-store',
  });
  res.end(body);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let data = '';
    req.on('data', c => {
      data += c;
      if (data.length > 1e6) {
        reject(new Error('payload too large'));
        req.destroy();
      }
    });
    req.on('end', () => {
      if (!data) return resolve({});
      try {
        resolve(JSON.parse(data));
      } catch {
        reject(new Error('invalid json'));
      }
    });
    req.on('error', reject);
  });
}

function extractToken(req) {
  const h = req.headers['authorization'] || '';
  if (typeof h === 'string' && h.startsWith('Bearer ')) return h.slice(7).trim();
  return '';
}

function publicStateView() {
  return {
    seed: state.seed,
    seq: state.seq,
    value: state.value,
    tier: state.tier,
    history: state.history.slice(-20),
  };
}

// ---------------------------------------------------------------------------
// 路由
// ---------------------------------------------------------------------------
const server = http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url, `http://${HOST}`);
    const pathname = url.pathname;

    // 静态前端（与 API 同源，便于零 CDN 直连）
    if (req.method === 'GET' && (pathname === '/' || pathname === '/index.html')) {
      const htmlPath = path.join(__dirname, 'index.html');
      if (!fs.existsSync(htmlPath)) return json(res, 404, { ok: false, error: 'index_not_found' });
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
      return res.end(fs.readFileSync(htmlPath));
    }

    // 健康检查
    if (req.method === 'GET' && pathname === '/api/health') {
      return json(res, 200, { ok: true, bound: HOST, chain_length: chain.length });
    }

    // ① 公开只读层：无需令牌
    if (req.method === 'GET' && pathname === '/api/public/state') {
      return json(res, 200, {
        ok: true,
        state: publicStateView(),
        chain: chain.map(e => ({ ...e })), // 只读副本
        chain_length: chain.length,
      });
    }

    // ② 令牌签发：凭服务端密钥签发短期令牌
    if (req.method === 'POST' && pathname === '/api/auth/token') {
      if (ISSUER_SECRET && req.headers['x-issuer-secret'] !== ISSUER_SECRET) {
        return json(res, 403, { ok: false, error: 'issuer_secret_required' });
      }
      let body;
      try {
        body = await readBody(req);
      } catch {
        return json(res, 400, { ok: false, error: 'invalid_json' });
      }
      let ttl = DEFAULT_TTL;
      if (body && typeof body.expiresIn === 'number') {
        ttl = Math.trunc(body.expiresIn);
        if (!Number.isFinite(ttl) || ttl > MAX_TTL || ttl < -MAX_TTL) {
          return json(res, 400, { ok: false, error: 'invalid_expiresIn' });
        }
      }
      const now = Math.floor(Date.now() / 1000);
      const payload = {
        exp: now + ttl,
        nonce: crypto.randomUUID(),
        scope: 'control:step',
        iat: now,
      };
      // 不回显密钥；仅返回令牌与元信息
      return json(res, 200, {
        ok: true,
        token_type: 'Bearer',
        token: signToken(payload),
        scope: payload.scope,
        expires_in: ttl,
        expires_at: payload.exp,
      });
    }

    // ③ 令牌控制台层：校验签名 / exp / scope / nonce，通过后推进一拍并追加链
    if (req.method === 'POST' && pathname === '/api/control/step') {
      const token = extractToken(req);
      if (!token) return json(res, 401, { ok: false, error: 'token_required' });
      const v = verifyToken(token);
      if (!v.ok) {
        const codes = {
          bad_signature: 'bad_signature',
          malformed: 'malformed_token',
          bad_scope: 'bad_scope',
          expired: 'token_expired',
          replayed: 'nonce_replayed',
        };
        return json(res, 401, { ok: false, error: codes[v.reason] || 'unauthorized' });
      }
      usedNonces.add(v.payload.nonce);

      const nextSeq = state.seq + 1;
      const { value, digest } = deterministicStep(SEED, nextSeq);
      state.seq = nextSeq;
      state.value = value;
      state.tier = tierOf(value);
      state.history.push({ seq: nextSeq, value, tier: state.tier, digest });
      persistState();

      const entry = {
        seq: nextSeq,
        ts: new Date().toISOString(),
        type: 'step',
        actor: 'control:step',
        params: { seed: SEED, value, tier: state.tier, digest },
        prev_hash: chain.length ? chain[chain.length - 1].hash : 'GENESIS',
      };
      entry.hash = sha256Hex(canonicalJson(entry)); // 字段序 seq,ts,type,actor,params,prev_hash,hash
      appendEntry(entry);

      return json(res, 200, {
        ok: true,
        step: { seq: nextSeq, value, tier: state.tier, digest },
        hash: entry.hash,
      });
    }

    return json(res, 404, { ok: false, error: 'not_found' });
  } catch (err) {
    return json(res, 500, { ok: false, error: 'internal_error', message: String((err && err.message) || err) });
  }
});

loadChain();
loadState();

server.listen(PORT, HOST, () => {
  console.log(`[panel-ref] listening on http://${HOST}:${PORT}`);
  console.log(`[panel-ref] seed=${SEED} data_dir=${DATA_DIR}`);
  console.log('[panel-ref] HMAC key source=env(PANEL_HMAC_KEY) [never logged]');
});
