# 零 Kimi 调用与单总装节点纪律 · 只读复核基线

| 要素 | 内容 |
| --- | --- |
| 席位 ID | `workbuddy-hy4 / 沈铎（实例 B）` |
| 执笔 | 沈铎（WorkBuddy Hy4 执行席） |
| UID | `UID-HY4-20261222-05` |
| 件号 | `DF-META-20261222-WORKBUDDY-01` |
| 时点 | 2026-12-22 13:07 北京时间（`date -u` = 2026-12-22 05:07:26 UTC，UTC+8 换算） |
| 内容指纹 | 口径 B：本件不登记自身指纹（规避自指）；禁 R-4（写入时哈希），复算由独立复核方按口径 B 追加 |

> 工单：W4 / T-P0-03。性质：**只读**核查，输出可验证基线与断言，不修改任何既有文件、不改任何仓库、不调用 Kimi 服务、不调用任何外部服务（未 WebFetch 在线文档；仅以任务给定锚点与本地只读镜像为参考）、不改动两份在线 WPS 文档及超链接。

---

## 一、核查范围与命令

**范围**：`C:/Users/欧阳宏俊/WorkBuddy/2026-09-24-01-52-13/`，重点 `GOVERNANCE/`、`tools/`、`.workbuddy/` 的配置与脚本；并对 `out/` 做关键词聚类以区分历史文献。不递归扫个人目录（Documents / OneDrive / WPSDrive 仅作为**路径字样**被命中，未读取、未进入）。

**检索命令**（Grep 工具，大小写不敏感；一次一条、无 `&&`/`;`）：

1. `kimi`（含 `kimi-code`）全 scope
2. `heartbeat` 全 scope
3. `cron` 全 scope
4. `定时轮询` 全 scope
5. `api\.kimi\.com|api\.moonshot|moonshot\.cn|kimi\.com/v1|KIMI_API_KEY` 端点补扫
6. `find <scope> -maxdepth 4 -type f \( -iname "*automation*" -o -iname "*cron*" -o -iname "*schedule*" -o -iname "*.toml" -o -iname "jobs.json" \)` → **返回空**
7. `date -u "+%Y-%m-%d %H:%M:%S UTC"` → `2026-12-22 05:07:26 UTC`

**四态口径**（用于 §三）：
- **VERIFIED**：证据正面确认命题成立（含"停用声明在案"这类正面事实）。
- **NOT_FOUND**：在方法与范围内穷尽检索后未发现目标，**不等于**范围外不存在。
- **UNVERIFIABLE**：目标在范围外/被他方改名/需外部状态才能判定，如实报"测不了"。
- **REFUTED**：有反证正面推翻命题（如状态标记 retired、计数为 0 且明确退役）。

---

## 二、三类清单

摘录中凭据样式字符串一律遮蔽为 `[REDACTED]`。本件未读取任何明文凭据值。

### (a) 仅作为历史文献 / 源文档引述出现

**A1 源文档锚点（本地只读遮蔽镜像，非调用）** — `out/润色版_正本镜像_20261222.md`：
- `:1069`：「彻底停用所有kimi调用通道，统一将「码道agent应用（GLM5.2，ArkTS）」设置为整个系统的唯一总装节点」
- `:1070`：第一节 停用与移交——关键词列表 `kimi/kimi-code/heartbeat/cron/定时轮询`、总开关常量默认值设为 false、向码道 GLM5.2-ArkTS 迁移
- `:1071`：第二节 注册与心跳策略——初始 30s，指数退避 60/120/300s，±20% 抖动，60s 窗口批量合并；连续 3 次失败或 5 分钟错误率 >50% → 15 分钟熔断 + 1 次半开探测；额度 50%/80%/95% 三级告警
- `:1072`：第三节 任务分发——`task_id`、幂等 key、`queued/running/succeeded/failed/cancelled`、重试上限 3、超时 120s
- `:1073`：第四节 回归验证——含「原服务停用后 24 小时零 Kimi 调用」断言
- `:1074`：第五节 合规边界
- 同一正文未润色版见 `out/_openplanlink_text.md:930,932,938,947`（表述同源）。

**A2 治理件中的"零 Kimi"纪律声明（引述/纪律，非调用）**：
- `GOVERNANCE/宏伟建构设想_A2A任务矩阵与四态核验_DF-OPS-20261222-WORKBUDDY-01.md:49,63,85`（本工单 T-P0-03 定义、红线"不作新旧通道并行"）
- `GOVERNANCE/Gitcode黑客松安全防护能力集成方案现状_DF-SEC-20261222-WORKBUDDY-01.md:9,11,174`（"未调用 Kimi 服务"红线）
- `GOVERNANCE/panel_prod_ref/README.md:137`（"不调用 Kimi 服务"）
- `GOVERNANCE/数字人员工记忆分层架构与经验沉淀方案_DF-ARCH-20261009-WORKBUDDY-01.md:56,524`（Kimi K3 集群作为引述场景）

**A3 技能库/归档镜像中的署名与命名参照（Kimi K3 为作者名或模型参照，非本机调用）** — 代表行：
- `out/qoder-skills-hub/wechat-article-deep-ingest/SKILL.md:8,46-52`
- `out/qoder-skills-hub/vision-ocr-pipeline/SKILL.md:26,29,44`
- `out/qoder-skills-hub/cron-task-forge/SKILL.md:17`
- `out/qoder-skills-hub/grad-path-scorer/SKILL.md:14`
- `out/openplanlink-mirror/skills/wechat-article-deep-ingest/SKILL.md:8,46-52`（同族镜像）
- `GOVERNANCE/Context7上下文压缩迁移操作集_DF-OPS-20261009-WORKBUDDY-01.md:176,446`（`heartbeat.jsonl` 为数据 schema 描述）
- `.workbuddy/memory/2026-09-24.md:38`（历史指令"模型用 HY3/Kimi"，记载本席**未**据此 spawn worker）

> `out/` 下此类命中数量最多，按目录聚类列代表行；`kimi` 多为署名 "Orchestrator (Kimi K3)" 或模型比较语，**不构成运行时调用**。

### (b) 实际可执行调用入口或定时配置（逐条四态判定）

| 编号 | 路径:行 | 摘录（凭据已遮蔽） | 性质 | 判定 |
| --- | --- | --- | --- | --- |
| B1 | `tools/_bus_raw_paged.py:13-15,21` | `BRIDGE = r'C:/Users/欧阳宏俊/Documents/kimi/router-hub/bridge/a2a_bridge.mjs'`；`subprocess.run([NODE, BRIDGE, '--config', CFG, 'read', ...])` | 可执行子进程，目标是 **A2A bridge** 读取总线；`kimi` 为个人目录名 | **NOT_FOUND**（Kimi 服务调用）：本文件无 Kimi API 端点/SDK；bridge 本体在个人目录未读 → 内部行为 **UNVERIFIABLE** |
| B2 | `tools/_gate_recompute_v2.py:70,87` | `hb = [r for r in sub if r['kind'] == 'heartbeat']` | 对静态 dump 的离线数据过滤 | **NOT_FOUND**（调用/定时器）：`heartbeat` 是数据 kind 标签，无网络调用 |
| B3 | `tools/gauge_group_demo.py:20,22,178` | `('kimi-code-quantlab', 0)`；`kimi 已退役不计入活跃` | 群论演示的静态数据 | **REFUTED**（"kimi 席活跃"）；**NOT_FOUND**（调用入口） |
| B4 | `out/a2a-console/data/governance.json:23`；`out/_dump_node.html:177`；`out/a2a-console/index.html:207` | `{"id":"kimi-code-quantlab",...,"hb_interval_s":null,"status":"retired","desc":"kimi 系已退役；零 kimi 调用为硬纪律。"}` | 拓扑状态声明（含 manifest/展示层） | **VERIFIED**（停用声明在案、心跳间隔为 null）；**REFUTED**（作为活跃调用/心跳配置项） |
| B5 | `out/qoder-skills-hub/k3-everything-archive/output/forge_heartbeat.py:2,10` | `"""燧炉心跳（cron 自包含，纯标准库）"""`；`LOG = os.path.join(FORGE, 'heartbeat_runs.jsonl')` | 归档脚本、占位路径 `<注册处>/<输出区>` | **NOT_FOUND**（活跃定时任务）：scope 内无 crontab/automation 与之绑定 |
| B6 | `.workbuddy/memory/2026-09-25.md:34-36` | `verify_kimi_shutdown.py`；`13 个 kimi 进程`；`C2 tasklist 瞬时假阴` | 历史记忆日志（外部 GUI 进程） | **UNVERIFIABLE**（外部 GUI、脚本不在 scope）；本席"零 kimi 调用"；含检测器缺陷例证 |
| B7 | `.workbuddy/memory/2026-09-25.md:46` | `config.toml / cron/jobs.json 原件已被他方禁用改名…判 UNVERIFIABLE` | 历史记忆日志 | **UNVERIFIABLE**（原件被改名）；检测器故障例证 |
| B8 | 全 scope 检索（命令 6） | `find … -iname "*cron*" …` → 空 | 全局定时任务配置检索 | **NOT_FOUND**（工作区内无自动化/定时任务配置文件） |

**判定说明**：B1 的 `Documents/kimi/...` 是路径字样，不是调用目标；B4 是本次复核最硬的"停用基线"证据——`status=retired` 且 `hb_interval_s=null`。**未发现任何 `api.kimi.com` / `api.moonshot.cn` / `/v1/chat/completions` 的 http(s) 调用端点在 scope 内（端点补扫仅命中图像托管域，见 §(c)）。**

### (c) 托管平台 / 分享链接中的域名残留

| 路径:行 | 摘录（凭据已遮蔽） | 残留类型 |
| --- | --- | --- |
| `GOVERNANCE/qtorrent握手协同_v1.0.md:4,48,86,133,138` | `qtorrent.ok.kimi.link`；`https://www.kimi.com/sdk-seed.js`（旁注"**未执行、未求值**"） | 观测站/第三方脚本引用 |
| `GOVERNANCE/网络鉴权分流与推送通道_v1.0.md:18,24,487,488,498,520,602` | `qtorrent.ok.kimi.link`；页脚 `kimi.com/build` | 观测站/平台注入样板 |
| `GOVERNANCE/OpenPlanLink_协商整合推进_v2.0.md:33` | `qtorrent.ok.kimi.link` 为"只读观测站" | 域名声明 |
| `GOVERNANCE/OpenPlanLink_逐条批注与协商整合_沈铎_v1.0.md:157` | `qtorrent.ok.kimi.link`（版本 c1a9b5d，指纹 `b3cffb08…034a`） | 域名声明 |
| `GOVERNANCE/OpenPlanLink_清理移除清单_v1.md:27`；`_v2.md:27` | `visual-solution.app.kimi.com` | 应用分享域 |
| `out/润色版_正本镜像_20261222.md:1154`；`out/_openplanlink_text.md:1032` | `https://xtcc.cloud.tencent.com/login_cb?tag=[REDACTED]&from=private_area` | 登录回跳 token（已遮蔽） |
| `out/润色版_正本镜像_20261222.md:1179`；`out/_openplanlink_text.md:1072` | `https://skillgiven.ok.kimi.link` | 技能托管分享域 |
| `.workbuddy/memory/2026-09-27.md:7` | `skillgiven.ok.kimi.link` 交割页 | 分享域 |
| `.workbuddy/memory/2026-10-01.md:100,103` | `qtorrent.ok.kimi.link`；`aipersona.ok.kimi.link`（取空 → UNVERIFIABLE） | 分享域 |
| `out/qoder-skills-hub/cross-session-workflow-bridge/references/cross_ai_coordination.md:38` | `kimi.com/share/…`（需登录态，实测失败一次） | 分享链接 |
| `out/qoder-skills-hub/cross-session-workflow-bridge/vendor/cos_upload.py:17` | `BUCKET = "kimi-share-[REDACTED]"` | 分享托管桶名（数字 ID 遮蔽） |
| `out/qoder-skills-hub/k3-everything-archive/mcp/other-mcp-manifests.json:28,68,109,149`；`mcp/cloudflare/kimi.plugin.json:30`；`mcp/lark/kimi.plugin.json:38` | `avatar.moonshot.cn`；`test-kimi-img.moonshot.cn` | 头像/图片托管域 |
| `out/qoder-skills-hub/k3-everything-archive/output/kimi_share_raw.html:1` | `statics.moonshot.cn/kimi-web-seo/...` | 静态托管域 |
| `out/qoder-skills-hub/eastmoney-rumor-sentinel/references/source-tiers.md:17`（及 openplanlink-mirror / sector-stock 同族） | 凭证优先级 `KIMI_API_KEY→AGENT_GW_TOKEN→[REDACTED]`（仅变量名与路径，无明文值） | 凭据路径名（已遮蔽） |

> 个人目录路径残留（非域名，未读取）：`tools/_bus_raw_paged.py:13-15`、`GOVERNANCE/WorkBuddy生态AI数字员工_部署到验收全流程陪跑方案_v1.1.md:12`、`.workbuddy/memory/2026-10-05.md:140` 中的 `C:\Users\欧阳宏俊\Documents\kimi\…` / `OneDrive\…\kimi_evolution`。按硬红线未递归进入。

---

## 三、四态结论汇总（针对"存在活跃 Kimi 调用入口 / 定时配置"这一命题）

| 命题 | 结论 | 依据 |
| --- | --- | --- |
| scope 内存在活跃 Kimi API 调用入口 | **NOT_FOUND** | B1/B2/B3/B5；端点补扫无 http(s) 调用端点 |
| scope 内存在活跃定时/心跳配置（crontab/automation/jobs.json） | **NOT_FOUND** | B8 检索返回空；B5 为归档占位脚本 |
| kimi 系席位/通道的停用声明已在案 | **VERIFIED** | B4 三处 `status=retired`、`hb_interval_s=null` |
| "kimi 席仍活跃" | **REFUTED** | B3 计数 0 且注明退役；B4 retired |
| 外部 Kimi GUI 进程 / bridge 本体实际状态 | **UNVERIFIABLE** | B1 bridge 在个人目录、B6 外部 GUI，均不在 scope 且本轮未读/未调用 |

**"检测器故障 ≠ 目标有问题"**：B7 记录 `config.toml / cron/jobs.json` 被他方改名后巡检器抛 `FileNotFoundError`、把"处置已生效"误报成"测不了"；B6 记录 C2 `tasklist` 瞬时假阴（报无进程、实有 13 进程），而 C1 端口为可靠信号。两例均说明**检测器的失败是检测器自身的问题，不能直接推断目标存在违规**。反之，本件所有 NOT_FOUND 也仅限"本方法与本范围未发现"，不宣称范围外不存在。

**单总装节点纪律**：源文档锚点 A1(`:1069`)要求码道 GLM5.2 ArkTS 为唯一总装节点；本机 `out/a2a-console/data/governance.json:12-14` 载有边界声明「码道为独立席位、为独立个体：不被引用，不接入本工作流」（`seat_key=yan-jian-codearts-glm52`），`.workbuddy/memory/2026-10-01.md:80` 亦记「曾『码道被当唯一总装节点』⇒已纠偏」。即**本机当前实操口径是"码道为边界席、不接入工作流"**，与源文档的目标态存在口径差异；本件只登记基线，不擅自统一或改写。

---

## 四、24h 零 Kimi 调用断言 · 可执行验证命令模板

> 模板供后续独立复核方在授权快照上执行；**本轮未执行**（无总线快照读权限、禁止调用任何外部服务）。一次一条命令，禁 `&&`/`;`；进程取证用 `netstat`/`tasklist`，**不用** `pgrep -f`/`pkill -f`（会自杀）。`<DUMP_PATH>`/`<SCOPE>` 为占位符。

```bash
# T0 时基
date -u "+%Y-%m-%d %H:%M:%S UTC"

# A. 静态排除：scope 内是否出现 Kimi 调用端点（只读；期望仅命中 retired/引述/托管域）
grep -RIn -E 'api\.kimi\.com|api\.moonshot\.cn|kimi\.com/v1|/v1/chat/completions' <SCOPE>

# B. 关键词基线复现（期望：kimi 命中均为 retired/引述/域名字样）
grep -RIn -E 'kimi|kimi-code|heartbeat|cron|定时轮询' <SCOPE>/GOVERNANCE <SCOPE>/tools <SCOPE>/.workbuddy

# C. 24h 窗口零调用断言（对只读快照 <DUMP_PATH> 计数 kimi 调用类事件）
python -c '
import json
import sys
from datetime import datetime, timezone, timedelta
p = sys.argv[1]
w = datetime.now(timezone.utc) - timedelta(hours=24)
n = 0
for line in open(p, encoding="utf-8", errors="replace"):
    if "kimi" not in line.lower():
        continue
    try:
        o = json.loads(line)
        ts = o.get("ts") or o.get("timestamp")
        if not ts:
            continue
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        kind = str(o.get("kind", "")).lower()
        if d >= w and ("call" in kind or "invoke" in kind):
            n += 1
    except Exception:
        pass
print("24h_kimi_call_events=", n)
print("ASSERT_ZERO_KIMI_CALL=", "PASS" if n == 0 else "FAIL")
' <DUMP_PATH>

# D. 进程/端口旁证（只读取证；若 Kimi.exe 在列，须判明是否机主手工 GUI，非本席 API 调用）
netstat -ano | findstr LISTENING
tasklist /FI "IMAGENAME eq Kimi.exe"
```

判据：C 段 `ASSERT_ZERO_KIMI_CALL=PASS`（n=0）且 A 段无 http(s) 调用端点命中 → 24h 零 Kimi 调用断言成立；D 段仅作旁证，出现进程**不自动**等同"本席发生 Kimi 调用"（见 §三检测器说明）。

---

## 五、未覆盖项与局限声明

1. **未读在线正本**：本轮未 WebFetch `kdocs.cn/l/csiE4H0dSPh9`，源文档锚点取自任务给定内容 + 本地只读镜像 `out/润色版_正本镜像_20261222.md:1068-1074`，未核验在线文本是否与镜像逐字一致。
2. **个人目录未扫**：`Documents/kimi/router-hub/bridge/a2a_bridge.mjs`、`~/.kimi/agent-gw.json`、`OneDrive/…/kimi_evolution` 等按硬红线未读取；B1 bridge 内部、外部 GUI 进程真实状态均 UNVERIFIABLE。
3. **未执行运行时取证**：本轮仅静态 Grep/find/date；未跑 `netstat`/`tasklist`/总线快照，故 §四断言模板**未被实跑**，不构成"已验证 24h 零调用"的结论。
4. **方法边界**：Grep 为词法检索，无法发现动态拼接/编码/反射式调用；NOT_FOUND 仅指"在词法方法 + 本范围内未发现"。
5. **`out/` 归档性质**：skill hub / mirror 为历史归档，可能不反映当前运行时；其中 cron/heartbeat 脚本不等同于已注册任务（B5/B8）。
6. **口径差异未裁决**：本机"码道为边界席"与源文档"码道为唯一总装节点"的口径差异仅登记，提请主权人裁定，本席不改任何配置。

**红线复述**：全程只读；未修改/删除任何既有文件；未读取、调用、入库或复现任何明文凭据；未调用 Kimi 服务；未调用任何外部服务；未改动两份在线 WPS 文档及超链接；Bash 一次一条命令、无 `&&`/`;`；未用 `pgrep -f`/`pkill -f`。唯一写入为**本件新文件**。
