# W1 / T-P1-01 · OpenPlanLink Panel 标准 v1 生产化参考实现

把《2026-9-25-OpenPlanLink 润色-1 (3)》「开放计划 v2」第三节 Panel 标准 v1 的演示级 `DEMO_KEY` 方案，升级为**可验证的生产化参考实现**，供 MicroFish / Star-Office-UI 类开源项目接入 OpenPlanLink 时直接复用。

本件仅新建于 `GOVERNANCE/panel_prod_ref/`，不改动任何在线正本、超链接或该目录外既有文件。

---

## 1. 文件清单

| 文件 | 职责 |
|------|------|
| `server.js` | 零第三方依赖 Node.js HTTP 服务，绑定 `127.0.0.1`；公开只读层 / 令牌签发 / 控制台推进三端点；append-only 哈希链 |
| `index.html` | 纯静态零 CDN 前端，公开只读视图 + 令牌控制台视图；不内嵌任何密钥或 `DEMO_KEY` |
| `verify_chain.py` | 独立 Python 复算脚本，逐条复算 hash 与 prev_hash，输出 PASS/FAIL 与断链位置 |
| `test_panel.mjs` | 自动化正例/负例测试，含统计通过数与失败数 |
| `README.md` | 本说明 |
| `TEST_RESULT.txt` | 实际运行 `node test_panel.mjs` 与 `python verify_chain.py` 的真实输出 |
| `data/chain.jsonl` | 由测试落盘的示例审计链（append-only 数据，非源码） |

---

## 2. 依赖清单

- **Node.js ≥ 18**（实测 v24.14.0）：仅用内置 `http` / `crypto` / `fs` / `path` / `url` / `os` 模块，零 npm 包。
- **Python 3**（实测 3.13.14）：仅用标准库 `hashlib` / `json` / `os` / `sys`。
- 无 CDN、无外部网络调用、无数据库、无第三方服务。

---

## 3. 运行入口

### 3.1 启动服务（必须先设置密钥环境变量）

```bash
export PANEL_HMAC_KEY='<your-32-byte-secret>'      # 必填：服务端 HMAC 密钥
export PANEL_ISSUER_SECRET='<issuer-bootstrap>'    # 可选：签发端点引导口令
export PANEL_SEED='OPENPLANLINK-V2-SEED-2026'      # 可选：确定性种子
export PANEL_PORT=8731                              # 可选：默认 8731
export PANEL_DATA_DIR='./data'                      # 可选：数据目录
node server.js
```

Windows PowerShell 用 `$env:PANEL_HMAC_KEY='...'` 形式设置。未设置 `PANEL_HMAC_KEY` 时服务**拒绝启动**，杜绝硬编码回退。

服务绑定 `127.0.0.1`，浏览器打开 `http://127.0.0.1:8731/` 即得 `index.html`（与 API 同源）。

### 3.2 申请短期令牌（服务端签发，前端不接触密钥）

```bash
curl -X POST http://127.0.0.1:8731/api/auth/token \
  -H 'Content-Type: application/json' \
  -H 'X-Issuer-Secret: <issuer-bootstrap>' \
  -d '{"expiresIn":300}'
# 返回 { token_type, token, scope, expires_in, expires_at }；不回显密钥
```

`expiresIn` 允许负数（如 `-1`）以便本地验证"过期令牌被拒"逻辑，这是测试钩子，生产应移除或用配置开关约束。

### 3.3 推进一拍

```bash
curl -X POST http://127.0.0.1:8731/api/control/step \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <token>' \
  -d '{}'
```

### 3.4 独立复算审计链

```bash
python verify_chain.py                 # 默认读 ./data/chain.jsonl
python verify_chain.py <path.jsonl>    # 指定 JSONL 或 JSON 数组文件
```

退出码：`0`=PASS，`1`=断链/篡改，`2`=文件不可读。

### 3.5 自动化测试

```bash
node test_panel.mjs
```

---

## 4. 环境变量说明

| 变量 | 必需 | 默认 | 说明 |
|------|------|------|------|
| `PANEL_HMAC_KEY` | **是** | 无 | 服务端 HMAC-SHA256 密钥；禁止硬编码，禁止在响应/日志回显。未设置即退出 |
| `PANEL_ISSUER_SECRET` | 否 | 空 | 签发端点引导口令；设置后 `/api/auth/token` 须带 `X-Issuer-Secret` 头 |
| `PANEL_SEED` | 否 | `OPENPLANLINK-V2-SEED-2026` | 确定性种子；同种子同拍序结果一致 |
| `PANEL_PORT` | 否 | `8731` | 监听端口，仅绑定 `127.0.0.1` |
| `PANEL_DATA_DIR` | 否 | `<脚本目录>/data` | `chain.jsonl`（append-only）与 `state.json` 存放目录 |

---

## 5. API 契约

| 端点 | 方法 | 鉴权 | 说明 |
|------|------|------|------|
| `/` | GET | 无 | 静态 `index.html` |
| `/api/health` | GET | 无 | 健康检查，返回绑定地址与链长 |
| `/api/public/state` | GET | 无 | 公开只读层：当前状态 + 审计链只读副本 |
| `/api/auth/token` | POST | 可选 issuer secret | 签发含 `exp`/`nonce`/`scope` 的短期令牌 |
| `/api/control/step` | POST | Bearer 令牌 | 校验签名、过期、scope、nonce 后推进一拍并追加链 |

错误码：`token_required` / `malformed_token` / `bad_signature` / `bad_scope` / `token_expired` / `nonce_replayed` / `issuer_secret_required` / `invalid_json` / `invalid_expiresIn` / `not_found`。

---

## 6. 与 Panel 标准 v1 逐条对照

| 规范要点（源文档） | 本实现 | 落点 |
|--------------------|--------|------|
| 分流鉴权：公开只读层 / 令牌控制台层两级访问 | `GET /api/public/state` 无令牌；`POST /api/control/step` 必带 Bearer 令牌 | `server.js` 路由 |
| 概念验证用前端 HMAC-SHA256，`DEMO_KEY` 仅演示 | 升级为**服务端** HMAC-SHA256；密钥仅从 `PANEL_HMAC_KEY` 读取，前端零密钥 | `signToken` / `verifyToken` |
| 生产必须改服务端校验 + 短期令牌 | 服务端 `timingSafeEqual` 验签 + `exp` 过期 + `scope` 限定 + `nonce` 防重放 | `verifyToken` |
| 哈希链字段序固定 `seq,ts,type,actor,params,prev_hash,hash` | 顶层按该顺序构建对象并写入；规范序列化同序 | `canonicalJson` / `appendEntry` |
| SHA-256 小写十六进制 | `crypto.createHash('sha256').digest('hex')` | `sha256Hex` |
| 首条 `prev_hash=GENESIS` | 链空时取 `GENESIS` | `appendEntry` |
| 外部可用 Python 复算全链 | 独立脚本逐条复算 hash 与 prev_hash，输出 PASS/FAIL 与断链位置 | `verify_chain.py` |
| 确定性种子可复现：同种子同结果 | 推进值仅依赖 `seed` 与 `seq`（`sha256(seed:seq)`），不依赖时间戳 | `deterministicStep` |
| 双端对账逐拍比对 | 自动化测试起两个独立实例，逐拍比对 value 序列 | `test_panel.mjs` 第 10 节 |
| 自包含零外部依赖 | 仅 Node/Python 标准库，无 CDN；前端随服务同源提供 | 全件 |

---

## 7. 边界声明

- 本件为**参考实现**，非即插即用的生产系统：**未做生产密钥托管**（无 KMS/HSM、无密钥轮换、无密钥分发审计），**未做多因素认证**。接入方须自行补齐。
- `nonce` 防重放集合为**进程内存**，服务重启即失效；生产应持久化到共享存储并设 TTL。
- 令牌签发端点以 `PANEL_ISSUER_SECRET` 作轻量引导口令，生产应对接统一身份与最小权限。
- `expiresIn` 负值仅为本地验证过期逻辑的测试钩子，生产须关闭。
- 审计链为本地 append-only 文件，未做分布式共识、公证或 WORM 存储；防篡改强度依赖文件权限与外部复算。
- 服务仅绑定 `127.0.0.1`；如需对外，必须经反向代理 + TLS，且不得直接暴露签发端点。
- 本件不访问外网凭据端点、不读取/复现任何明文 API Key、不调用 Kimi 服务、不改动两份在线 WPS 文档及其超链接。

---

## 8. 署名块（六要素 · 口径 B）

- **席位 ID**：`workbuddy-hy4 / 沈铎（实例 B）`
- **执笔**：沈铎（WorkBuddy Hy4 执行席）
- **UID**：`UID-HY4-20261222-02`
- **件号**：`DF-ENG-20261222-WORKBUDDY-01`
- **时点**：2026-12-22 12:55:03（北京时间；UTC 2026-12-22 04:55:03 + 8h，由 `date -u` 换算）
- **内容指纹**：按**口径 B** 不登记自身指纹，改由主控台旁证台账登记（禁止"写入时哈希"口径）
