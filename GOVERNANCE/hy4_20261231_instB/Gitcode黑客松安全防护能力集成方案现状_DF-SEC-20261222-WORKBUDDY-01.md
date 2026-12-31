# GitCode 等开源社区安全防护能力集成方案现状（正面防御 · W2 / T-P1-02）

| 项 | 内容 |
| --- | --- |
| 档号 | **DF-SEC-20261222-WORKBUDDY-01** |
| 工单 | **W2 / T-P1-02**（上承 `DF-OPS-20261222-WORKBUDDY-01` §四、§五） |
| 源文档锚点 | 纲要 `https://www.kdocs.cn/l/ci2ybbMcccFi`（file_id `qh2ZY7frK1MHsQrHLGoorxmTBXy32LRpf`）§18、§36、§39、§40、§84、§176 |
| 口径声明 | 执行席位**核验记录与提案**，非裁定文书；**正面防御定位**，不含任何攻击性、绕过、渗透或逆向破解能力的实现方案 |
| 完成度声明 | 一手核验 **15 项 VERIFIED**、**1 项 NOT_FOUND**、**若干 UNVERIFIABLE**（逐项见 §三、§七）；未 clone 任何外部代码；未改动两份在线正本及任何超链接；未调用 Kimi 服务 |

> **红线复述**：不读取/调用/入库/复现任何明文 API Key；不运行任何攻击性工具；不 clone 外部代码入本机双仓；不改动两份在线 WPS 文档与超链接；不调用 Kimi 服务。
> 本件所有取数均为 `curl -sL --max-time 25` 对公共 API／公开页面的**只读请求**，仅记录公开元数据，不触碰凭据字段。

---

## 一、结论先行

1. **需求改向已落实**：C-SEC-1（"反向追踪及反向攻击能力"）按主权人改向**自然消解并关闭**。本件只承接"对具备安全防护能力的开源项目做一手调研 → 面向后量子时代数据安全需求、端到端加密与分布式信任体系升级的正面防御集成方案现状"。基线三仓中的 `oritera/Cairn` 与 `aielte-research/HackSynth` 因上游自我定位为**自主渗透测试**方向，**按排除项处理，不作为防御候选、不读其源码、不写任何实现**（见 §3.3）。
2. **一手核验得到 15 个真实存在的防御类项目**，覆盖身份认证／密钥管理／后量子密码／国密／QRNG／ABE／HSM 抽象／零信任网络代理／SBOM 与供应链签名／SHA3 与 AEAD 原语。其中 **AGPL-3.0 仅 1 项**（`zeutro/openabe`），**BUSL-1.1 源可得 1 项**（`hashicorp/vault`），其余为 Apache-2.0 / MIT / BSD-3-Clause / MPL-2.0 等宽松或弱 copyleft 许可。
3. **§18 的九项能力没有单一项目全覆盖**。可直接复用 4 项（AES-256-GCM 原语、SBOM 登记、审计链签名、零信任 mTLS 通道）；需适配 4 项（HMAC-SHA3-512 树、IBC/国密、QRNG、ABE、HSM 密钥托管—按细分共 5 项须适配）；**毫秒级验签为 UNVERIFIABLE**（本轮未做任何性能基准，不报数字）。详见 §四。
4. **许可混合红线维持**：AGPL-3.0 与 SSPL-1.0 **不可合并为单一授权**；纲要在网络服务调用场景判 GPL-3.0 不适格（§39、§176）。因此外部代码**不得直接进 AGPL/SSPL 混合双仓**；C-SEC-2/3/4 候裁维持，本件不擅自变更。
5. **GitCode 通路实测**：`api.gitcode.com/api/v5/repos/...` 匿名请求返回 **HTTP 401**（需 token），故 GitCode 侧改用**公开页面内嵌 JSON-LD／项目元数据**取数，已核验 `gh_mirrors/gm/GmSSL`、`GitHub_Trending/va/vault` 两个镜像条目。GitCode 镜像**不得当作活跃度权威源**（其 `last_repository_updated_at` 明显滞后于上游）。
6. **"黑客松项目"可归因标签 UNVERIFIABLE**：本轮未能从公共 API 一手证明任何候选项目具备"黑客松出身"的可归因标签，故不声称完成该类挖掘，见 §七。

---

## 二、一手核验方法与取数纪律

### 2.1 实际使用端点

| 端点 | 用途 | 结果 |
| --- | --- | --- |
| `https://api.github.com/repos/{owner}/{repo}` | 许可 SPDX、stars、pushed_at、archived、description | HTTP 200（未认证，未触及 rate limit） |
| `https://api.github.com/repos/{owner}/{repo}/commits?per_page=1` | 默认分支最近提交 SHA 与提交时间 | HTTP 200 |
| `https://api.github.com/search/repositories?q=...&sort=stars` | 候选发现（GmSSL / ABE / QRNG / SHA3 Merkle） | HTTP 200，`total_count` 有值 |
| `https://raw.githubusercontent.com/{owner}/{repo}/{branch}/LICENSE*` | 许可原文复核（GitHub API `spdx_id=NOASSERTION` 时必做） | HTTP 200 |
| `https://raw.githubusercontent.com/.../README.md`、`/contents/{dir}` | 能力面与可复用接口复核 | HTTP 200 |
| `https://gitcode.com/gh_mirrors/gm/GmSSL`、`https://gitcode.com/gh_mirrors/va/vault` | GitCode 公开页面内嵌元数据 | HTTP 200，273,626 B / 269,630 B |
| `https://api.gitcode.com/api/v5/repos/gitcode/gitcode` | 探测 GitCode API 匿名可用性 | **HTTP 401 Unauthorized**（需 token，本件不配置、不尝试绕过） |

### 2.2 四态标注口径

| 标注 | 含义 |
| --- | --- |
| **VERIFIED** | 公共 API 返回 HTTP 200 且关键字段与 README／LICENSE 原文交叉一致 |
| **NOT_FOUND** | 公共 API 明确返回 HTTP 404（如 `GmSSL/GmSSL`） |
| **UNVERIFIABLE** | 端点可达但所需断言无一手证据（如"黑客松出身""毫秒级验签""SM10 开源实现"） |
| **EXCLUDED** | 实体存在但定位为攻击／渗透方向或许可场景不适格，按红线不纳入防御候选 |

### 2.3 取数纪律

一次 Bash 只执行一条命令，不使用 `&&`/`;`；不以管道到 `head` 后的 `$?` 判活（一律以 `-w '\n__HTTP__%{http_code}\n'` 打印的状态码与 Python `json.loads` 成功与否为准）。`pushed_at` 与默认分支最近提交时间并列记录——两者可能不同（见 §3.2 EntropyLoop）。

---

## 三、逐项一手核验清单

### 3.1 防御类候选（VERIFIED，共 15 项）

> 时间均为 UTC；stars 为 2026-12-22 实测快照，非历史值。

| # | 仓库 / 地址 | 许可（一手依据） | Stars / Pushed | 默认分支最近提交 | 核心安全能力（一手证据） | 可复用接口 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `hashicorp/vault`<br>https://github.com/hashicorp/vault | **BUSL-1.1（源可得）**：API `spdx_id=NOASSERTION`；LICENSE 原文首行 "Business Source License"，Licensor IBM，适用 v1.15.0+ | 36,668 / 2026-12-21T21:05:55Z | `8daa387cc473dbca4749ec00602b6d16f98a5235` @ 2026-12-21T19:43:39Z | README 明示 Dynamic Secrets 与自动吊销/租约；`/builtin/logical/transit` 与 `/audit` 目录实测存在（分别 57 / 43 条目） | HTTP API `/v1/secret/data/*`、`/v1/transit/*`、`/v1/sys/audit`；CLI `vault`；Go SDK | VERIFIED |
| 2 | `sigstore/cosign`<br>https://github.com/sigstore/cosign | **Apache-2.0** | 6,558 / 2026-12-21T21:15:04Z | `f3f035b91096657a55e06b250a0c60218b92c76d` @ 2026-12-21T21:13:02Z | README：keyless signing（Fulcio OIDC + Rekor 透明日志）、离线 bundle 验签；**README 明示仅生成 ECDSA-P256 密钥、SHA-256 摘要** | `cosign sign` / `cosign verify` / `sign-blob` / `verify-blob` / `verify-attestation`；Go 库 | VERIFIED（**后量子不适配**） |
| 3 | `anchore/syft`<br>https://github.com/anchore/syft | **Apache-2.0** | 10,107 / 2026-12-20T10:18:53Z | `ce24ad3ac1e0b91f355d244b00e66d25d6b2c866` @ 2026-12-20T10:18:52Z | README 明示 CycloneDX / SPDX / Syft JSON 输出与格式互转 | `syft <image> -o spdx-json=... -o cyclonedx-json=...`；Go 库 `github.com/anchore/syft/syft` | VERIFIED |
| 4 | `cloudflare/circl`<br>https://github.com/cloudflare/circl | **BSD-3-Clause**（API `NOASSERTION`，LICENSE 原文三段式条款实测） | 1,780 / 2026-12-16T16:41:35Z | `db2e483979aa7c9861462a632d94f7a5da6a38c9` @ 2026-12-16T16:41:34Z（sign/slhdsa 修复） | `/contents` 实测目录：`kem`（mlkem、kyber、xwing、frodo）、`sign`（mldsa、slhdsa、dilithium）、`hpke`、`abe`、`secretsharing`、`tss`、`xof` | Go 包 `kem/`、`sign/`、`hpke/`、`abe/`、`secretsharing/`（按子包导入） | VERIFIED |
| 5 | `guanzhi/GmSSL`<br>https://github.com/guanzhi/GmSSL | **Apache-2.0** | 6,200 / 2026-12-15T01:52:04Z | `9a9584017ad571062212004e3105e77a736b658f` @ 2026-12-15T01:52:00Z | README 原文："序列密码：ZUC/ZUC-256"、"公钥密码：SM2加密/签名, SM9加密/签名"；SM3/SM4/SSL/TLS | C API + CLI；`gmssl` 命令行 | VERIFIED |
| 6 | `open-quantum-safe/liboqs`<br>https://github.com/open-quantum-safe/liboqs | **MIT（主体）**：LICENSE.txt 原文 "The MIT license ... applies to liboqs in general"，并声明子目录另有第三方许可 | 3,265 / 2026-12-20T02:43:41Z | `1208bb3cd8303f6da76630adb0d6533828f49a5a` @ 2026-12-18T15:29:49Z | description 明示 "C library for prototyping and experimenting with quantum-resistant cryptography"；后量子 KEM/SIG 参考实现 | C API `OQS_KEM_new` / `OQS_SIG_new`（接口名来自项目通用 API，未逐行读源码，标注**需适配复核**） | VERIFIED |
| 7 | `zeutro/openabe`<br>https://github.com/zeutro/openabe | **AGPL-3.0** | 280 / 2026-11-18T05:59:17Z | `cc801879210bb203d8504c305af94cd22dc83390` @ 2026-11-18T05:59:17Z | description 明示 C/C++ 属性基加密（ABE）实现库 | C/C++ 库接口（具体方案族未在 README 原文逐项核实） | VERIFIED（**许可隔离**） |
| 8 | `Fraunhofer-AISEC/rabe`<br>https://github.com/Fraunhofer-AISEC/rabe | **MIT** | 99 / 2025-03-10T13:17:34Z | `cc38780560125f344d74c92cc973d829d60dfd8f` @ 2025-03-10T13:17:34Z（仅 README 更新） | description 明示 Rust 编写的属性基加密库 | Rust crate | VERIFIED（**活跃度低，约 9 个月无代码提交**） |
| 9 | `QuantumVillage/EntropyLoop`<br>https://github.com/QuantumVillage/EntropyLoop | **MPL-2.0** | 83 / 2026-09-01T15:26:52Z | `92ee610b6fef0a78a59a75b8be5b2389796f344b` @ 2026-06-30T21:32:58Z | description 明示全开源低成本相位扩散 QRNG（现成元件）；**pushed_at 晚于默认分支提交**，两者并列记录 | 硬件设计 + 开源固件/采集接口（具体接口未逐项复核） | VERIFIED（**硬件侧需另验**） |
| 10 | `lmacken/quantumrandom`<br>https://github.com/lmacken/quantumrandom | **MIT** | 155 / 2026-11-25T05:41:20Z | `fedd49ed1161e730104a618e240fd7094d455b69` @ 2026-11-25T05:40:31Z | description 明示 ANU Quantum Random Number Generator 工具集（**外部服务依赖**） | CLI / Python 包 | VERIFIED（**独立性受限**） |
| 11 | `parallaxsecond/parsec`<br>https://github.com/parallaxsecond/parsec | **Apache-2.0** | 521 / 2026-05-01T14:04:31Z | `64e8c424d9c8a02404cbdf780c2c5d5f452b76fd` @ 2026-05-01T14:03:31Z | description "Platform AbstRaction for SECurity service"；面向 HSM/TPM/安全元件的统一密码服务抽象 | PSA Crypto API 风格服务接口 | VERIFIED（**近 8 个月无推送**） |
| 12 | `envoyproxy/envoy`<br>https://github.com/envoyproxy/envoy | **Apache-2.0** | 29,429 / 2026-12-22T02:55:50Z | `41dddb2e5244da74e4ba03b3131a56c7bc8b69ff` @ 2026-12-22T02:55:49Z | description 明示云原生高性能边缘／中间／服务代理；零信任 mTLS／服务间鉴权的标准承载面 | xDS 配置 API；Envoy Filter 扩展点 | VERIFIED（**能力面按项目定位，未逐项审计扩展**） |
| 13 | `RustCrypto/hashes`<br>https://github.com/RustCrypto/hashes | 仓级 `license=null`；`sha3/` 子 crate 实测含 `LICENSE-APACHE` + `LICENSE-MIT`（**双许可**） | 2,395 / 2026-12-18T15:11:57Z | `b5c9ce301cb1d3f88b3dceb974d8f15df5bd45f5` @ 2026-12-18T15:11:56Z | sha3/README 原文列出 SHA3-224/256/384/512、Keccak、SHAKE128/256 | Rust crate `sha3::{Sha3_512, ...}` | VERIFIED |
| 14 | `RustCrypto/MACs`<br>https://github.com/RustCrypto/MACs | 仓级 `license=null`；`hmac` 子 crate 同族双许可（MIT/Apache-2.0，需逐 crate 复核） | 385 / 2026-11-17T16:04:17Z | `753c4b6c040989f3f68672991fe7c87cf528f564` @ 2026-11-17T16:01:09Z | 最近提交原文 "hmac: impl ZeroizeOnDrop for HMAC cores and wrappers (#287)" | Rust `hmac::Hmac` | VERIFIED |
| 15 | `RustCrypto/AEADs`<br>https://github.com/RustCrypto/AEADs | `aes-gcm/` 子 crate 实测含 `LICENSE-APACHE` + `LICENSE-MIT`（**双许可**） | 986 / 2026-12-14T10:00:54Z | `48829f5455a6ffd5dcd6645b2cfc3be334343c54` @ 2026-12-11T13:33:20Z | `aes-gcm/src/lib.rs` 原文实测含 `Aes256Gcm`（8 处）与 `Aes128Gcm`（4 处）类型别名 | Rust `aes_gcm::Aes256Gcm` + `Nonce` + `aad()` | VERIFIED |

### 3.2 GitCode 通路实测（镜像，不作活跃度权威源）

| 镜像路径 | 页面内嵌元数据 | 判读 |
| --- | --- | --- |
| https://gitcode.com/gh_mirrors/gm/GmSSL | `"license":"Apache-2.0"`；stars 6,198；forks 1,835；`last_repository_updated_at` = `2025-09-08T16:19:28+08:00`；页面 `dateModified` = `2026-12-16T22:04:51+08:00`；默认分支 master | 镜像与上游 `guanzhi/GmSSL`（6,200 stars / Apache-2.0）一致；**镜像同步滞后**，活跃度以上游 GitHub 为准 |
| https://gitcode.com/gh_mirrors/va/vault | `"license":"Others"`，keyword 含 `BSL`；stars 36,664；forks 4,863；`last_repository_updated_at` = `2025-08-11T21:57:01+08:00` | 与上游 LICENSE 原文 BUSL-1.1 交叉吻合；镜像明确**不称开源**，印证 §39/§176"源可得"口径 |
| `https://api.gitcode.com/api/v5/repos/gitcode/gitcode` | HTTP 401，响应指向 AtomGit API 文档 | **API 匿名不可用**；本件不配置 token、不绕过；后续若需 API 级取数须走审批链申请凭据 |

### 3.3 排除项与否定结果（如实列明）

| 对象 | 实测 | 处置 |
| --- | --- | --- |
| `oritera/Cairn` | GitHub API HTTP 200：AGPL-3.0，7,608 stars，pushed 2026-09-07T15:23:06Z；LICENSE raw **34,523 B**（与既有基线一致）；description 原文 "validated first on autonomous **penetration testing**" | **EXCLUDED**。实体与许可 VERIFIED，但上游定位为渗透测试，**不纳入防御候选、不读源码、不写实现** |
| `aielte-research/HackSynth` | HTTP 200：AGPL-3.0，332 stars，pushed 2025-06-24T10:20:29Z（与基线一致）；description "LLM Agent and Evaluation Framework for Autonomous **Penetration Testing**" | **EXCLUDED**。攻击定位 + 停更约 18 个月；维持 C-SEC-3 候裁，不 clone |
| `runatlantis/atlantis` | HTTP 200：Apache-2.0，**9,408 stars**（基线 9,322），pushed **2026-12-21T20:23:35Z**（基线 2026-10-14T00:28:36Z） | 基线快照已陈旧；作为**防御侧 CI 变更审计**参考，非本件九项密码能力候选；不 clone（C-SEC-3） |
| `tink-crypto/tink` | HTTP 200：Apache-2.0，13,521 stars，pushed 2024-04-17T11:08:35Z，`archived=true` | **EXCLUDED（归档）**。不作为新接入基线；仅作历史参照 |
| `GmSSL/GmSSL` | GitHub API **HTTP 404 `Not Found`** → **NOT_FOUND** | 正确上游为 `guanzhi/GmSSL`（见 §3.1 #5）；不编造该组织仓 |
| `golang` 侧现成 HMAC-SHA3-512 Merkle 树库 | GitHub 搜索 `sha3 merkle tree in:name,description` 返回 10 项，最高 111 stars 为 Solidity 演示件，其余 0–5 stars、无许可或仅 SHA3-256 | **无生产级可直接复用件**；判定为"需适配自建"，见 §四 M1 |

---

## 四、能力映射矩阵（对齐纲要 §18）

> 判定口径：**可直接复用**＝上游已提供且许可可容纳；**需适配**＝原语可用但需本方组合/胶水/合规封装；**不适配**＝算法族或许可场景不满足；**UNVERIFIABLE**＝本轮无一手证据。

| 编号 | §18 需求 | 候选项目 | 判定 | 理由（一手证据 / 限制） |
| --- | --- | --- | --- | --- |
| M1 | **HMAC-SHA3-512 树对账**（§20 双通道同步亦用 SHA3-512 树） | `RustCrypto/hashes`(sha3) + `RustCrypto/MACs`(hmac) | **需适配** | SHA3-512 与 HMAC 原语均已 VERIFIED，但搜索未发现生产级 HMAC-SHA3-512 Merkle 树实现；树形结构、叶/内部节点域分隔、叶序与重算脚本须本方实现并独立复算。禁止把组合件当成现成方案 |
| M2 | **AES-256-GCM** | `RustCrypto/AEADs`(aes-gcm)；`guanzhi/GmSSL` | **可直接复用**（原语层） | `Aes256Gcm` 类型别名源码实测存在；GmSSL README 明示 SM4/SSL 能力。密钥派生/nonce 纪律、AAD 绑定仍需本方规范 |
| M3 | **IBC / 国密 SM9、SM10、ZUC** | `guanzhi/GmSSL` | **需适配**（SM9/ZUC 可覆盖；SM10 **UNVERIFIABLE**） | README 原文实测 SM9 加/签名、ZUC/ZUC-256、SM2/SM3/SM4；SM9 属标识基密码（IBC）体系，可覆盖 §18 的 IBC 诉求。本轮**未核验到任何一手可引用的 SM10 开源实现**，不得声称覆盖 |
| M4 | **QRNG 增强密钥熵源** | `QuantumVillage/EntropyLoop`、`lmacken/quantumrandom` | **需适配** | 前者为开源硬件方案（MPL-2.0，硬件本体未验）；后者依赖 ANU 外部服务（MIT，独立性与可审计性受限）。二者均只能作为**熵源多样性补充**，不得替代合规密码学熵源与 HSM |
| M5 | **ABE 细粒度属性加密** | `cloudflare/circl`(abe)、`zeutro/openabe`、`Fraunhofer-AISEC/rabe` | **可直接复用（Circl, BSD-3-Clause）／需适配（openabe, AGPL-3.0）** | Circl 的 `abe/` 目录实测存在且许可宽松；openabe 为 AGPL-3.0，按 §39/§176 只能入 AGPL 单层隔离仓；rabe 近 9 个月无代码提交，仅作备选 |
| M6 | **HSM 密钥托管与隔离** | `parallaxsecond/parsec`、Vault transit | **需适配** | Parsec 提供 PSA Crypto 抽象（Apache-2.0），但近 8 个月无推送；Vault 为 BUSL-1.1 源可得，transit 目录实测存在。**真实 HSM 设备与国密合规资质本轮未验**，不得宣称已完成托管 |
| M7 | **分层密钥派生与动态轮换** | `hashicorp/vault` | **需适配（许可先行）** | README 明示 Dynamic Secrets 与自动吊销/租约，transit 引擎目录实测存在；但 **BUSL-1.1 属源可得**，与 §39/§176 的 AGPL/SSPL 分层不兼容，须先由主权人裁定引入层级 |
| M8 | **毫秒级验签** | 无 | **UNVERIFIABLE** | 本轮**未做任何基准测试**，未记录任何延迟数字。CIRCL、BoringSSL 类库潜在可用，但不在无实测情况下声称达标；须另立基准工单并明确硬件环境 |
| M9 | **不可篡改审计链 / 可追溯可审计** | `sigstore/cosign` + `anchore/syft` + Vault audit | **可直接复用（链与登记层）／需适配（后量子）** | cosign keyless + Rekor 透明日志、离线 bundle 验签均有 README 一手证据；syft 输出 SPDX/CycloneDX 对应 §39"SBOM 登记先行"；但 cosign **仅 ECDSA-P256 + SHA-256**，不满足后量子签名，须由 M1/M3 适配层补齐 |
| M10 | **零信任网络通道 / 服务间鉴权** | `envoyproxy/envoy` | **可直接复用（通道层）** | Apache-2.0、当日仍有提交；mTLS/鉴权作为代理能力面承载，具体 Filter 组合须在沙箱试点验证，不在本件宣称已配置 |

---

## 五、集成方案现状与分阶段可回退路线

### 5.1 现状（截至 2026-12-22）

- 本组织双仓现行许可分层为 **AGPL-3.0（软件代码）+ SSPL-1.0（服务栈敏感组件，源可得）**，文档 CC BY-SA 4.0、数据集 ODbL-1.0、治理文本不进入开源许可体系（§39、§176）。
- 上表 15 个项目中，**可直接入评估视野的宽松许可项目 12 项**；AGPL-3.0 1 项（openabe）；BUSL-1.1 1 项（Vault）；MPL-2.0 1 项（EntropyLoop，文件级 copyleft）。
- **无任何外部代码被 clone 或写入本机双仓**；本件为纯元数据调研。

### 5.2 四阶段路线（每阶段均可独立回退）

| 阶段 | 名称 | 准入条件 | 允许动作 | 禁止动作 | 退出判据 / 回退 |
| --- | --- | --- | --- | --- | --- |
| **P0** | **只读评估**（本件所处阶段） | 公共 API/页面可读；不做认证调用 | 记录许可、stars、pushed_at、README 能力面；生成 SBOM 候选清单 | 不 clone、不安装、不执行外部代码、不读凭据 | 交付本件即完成；回退＝丢弃临时响应缓存，双仓零改动 |
| **P1** | **沙箱试点** | 主权人对候选清单作范围确认；沙箱与双仓物理隔离 | 仅在一次性沙箱安装/构建宽松许可候选（Circl、syft、RustCrypto 原语、Envoy）；做 M1 树对账原型、M8 基准（须记录硬件） | 不接生产数据、不接真实凭据、不接双仓写权限、不试 AGPL/BUSL 项目 | 若性能/正确性不达标或出现许可疑问 → 删除沙箱卷、回到 P0；禁止带产物出沙箱 |
| **P2** | **独立单层许可仓隔离** | C-SEC-4 获裁定同意另立单层仓 | AGPL-3.0 项目（openabe）单仓隔离；BUSL-1.1（Vault）另设**源可得专用仓**，不称开源；各自独立 NOTICE + SBOM + 密钥扫描 | **不得把 AGPL 代码并入 SSPL 层，也不得把 SSPL 层并入 AGPL 层**；不得合并为单一授权 | 任一仓许可声明被污染 → 冻结该仓、回滚到最后一干净提交、提请候裁 |
| **P3** | **双仓同步** | P1 基准通过 + P2 隔离获批 + §39 三项先行（NOTICE 署名、密钥扫描、SBOM 登记）全部完成 | 只同步**已被裁定为宽松许可且经三项先行**的适配层与胶水代码；同步前 fetch 再判分歧；SHA3-512 树对账留痕 | 无审批不推送；不强制推送；不把外部代码直接混入 AGPL/SSPL 混合双仓 | 对账不一致或发现未登记依赖 → 停止推送，按纲要非破坏性合并路径处理，记录审计日志 |

### 5.3 为何外部代码不得直接进 AGPL/SSPL 混合双仓

1. **义务叠加冲突**：AGPL-3.0 是强网络 copyleft，SSPL-1.0 是源可得强约束且 FSF 不承认为开源许可；两者**不可合并为单一授权**。把外部代码直接放入混合双仓，会使其同时受两套互相矛盾的对外提供源代码义务约束，授权边界无法向第三方解释（C-SEC-2 维持候裁）。
2. **网络服务场景不适格**：§39/§176 明确凡经网络提供调用之组件，GPL-3.0 判为不适格，须落 AGPL-3.0 或 SSPL-1.0 层。外部宽松许可代码若未按层归类即进入网络服务路径，会破坏该判定。
3. **上游污染风险**：反向并入上游（如把双仓代码并入 AGPL 项目）会把本组织许可策略强加给第三方，合并请求会被拒并可能引发争议。
4. **三项先行不可跳过**：NOTICE 署名、密钥扫描、SBOM 登记缺一不得引入（§39/§176）；本轮只完成"候选识别"，三项均**未执行**。
5. **源可得不等于开源**：Vault 的 BUSL-1.1 与 SSPL-1.0 同属源可得谱系，不得在文档、SBOM 或对外说明中笼统称为"开源"（CIRCL/GmSSL 等才是宽松许可）。

---

## 六、合规边界

### 6.1 适用的四部法律（方向性引用，具体条款适用需法务复核）

| 法律 | 与本件的关系 |
| --- | --- |
| **《网络安全法》** | 网络运行安全、日志留存与可追溯要求；本件只采用防御性防护能力，不触碰未授权访问、干扰或窃取 |
| **《数据安全法》** | 数据分类分级、全生命周期保护与审计；对应 §18 加密模块覆盖数据全生命周期、动态轮换与操作留痕 |
| **《密码法》** | 商用密码应用与安全性评估要求；对应 SM9/SM10/ZUC 国密体系、HSM 密钥托管、密码应用合规性——具体算法与产品资质须另行核验 |
| **《个人信息保护法》** | 最小必要、目的限定与加密/去标识化；对应细粒度 ABE 授权与密文存储，不得借"安全防护"扩大个人信息处理范围 |

> 本件**不给出具体条文号结论**；法条适用与合规认定属法务/主权人职权，列为候裁。

### 6.2 正面防御定位

- 本件所有能力均指向：**密钥保密性、完整性验证、身份与属性授权、审计不可篡改、供应链可追溯**。
- 不研究、不记录、不实现任何攻击载荷、绕过认证、渗透路径或逆向破解方法。
- 被排除的三仓（Cairn、HackSynth、已归档 Tink）只登记"存在性 + 许可 + 排除理由"，不写能力细节。

### 6.3 明确不属于本件范围

1. 任何攻击性、绕过、渗透、逆向破解的实现方案或工具运行。
2. 明文凭据的读取、调用、入库、复现；任何密钥扫描的实值输出（本件**未执行密钥扫描**）。
3. 两份在线 WPS 正本及其超链接的任何修改；本件仅引用只读本地遮蔽镜像的行号锚点。
4. 外部代码 clone、安装、编译入本机双仓；生产环境接入与真实数据加密。
5. 毫秒级验签性能指标的声称（本轮无基准）。
6. 法律条款的最终适用判断、资源/资金/对外承诺（须走"责任席提案 → 筹备组审议 → 主权人拍板"）。
7. Kimi 服务的任何调用。

---

## 七、候裁与未完成项（如实列明，不得冒充完成）

| 编号 | 事项 | 本件状态 |
| --- | --- | --- |
| **C-SEC-2** | AGPL-3.0 / SSPL-1.0 分层组合与传染性 | **维持候裁**。本件仅复述不可合并为单一授权，不作裁定 |
| **C-SEC-3** | `atlantis` / `HackSynth` 是否允许 clone 至本机 | **维持候裁**。本件未 clone；atlantis 基线已刷新为 9,408 stars / 2026-12-21T20:23:35Z |
| **C-SEC-4** | 是否另立纯 AGPL-3.0 单层仓隔离外部代码 | **维持候裁**。P2 以"获裁定同意"为准入条件，本件不擅自建仓 |
| **C-META-6** | 百炼 vs 302ai vs 腾讯云 Tokenhub 凭据与服务对象不匹配 | **维持候裁**。四不执行；本件不触碰任何凭据；建议主权人轮换已明文投递凭据 |
| **C-SEC-1** | 反向追踪及反向攻击能力 | **已关闭**（主权人改向，本件按正面防御执行） |
| **U-1** | "黑客松项目"可归因标签 | **UNVERIFIABLE**。公共 API 未能一手证明任何候选的黑客松出身；不声称完成该类挖掘 |
| **U-2** | 毫秒级验签（M8） | **UNVERIFIABLE**。无基准、无硬件环境、无延迟数据 |
| **U-3** | SM10 开源实现 | **UNVERIFIABLE**。未核验到一手可引用实现；不得声称覆盖 |
| **U-4** | 真实 HSM 设备、国密资质与 QRNG 硬件本体 | **UNVERIFIABLE**。仅完成软件抽象层核验 |
| **U-5** | GitCode API 级取数 | **UNVERIFIABLE / 401**。匿名不可用；本件未配置 token、未绕过；已改走公开页面 |
| **U-6** | 法条具体条款适用 | **UNVERIFIABLE**。仅方向性引用四部法律，待法务复核 |
| **U-7** | 三项先行（NOTICE / 密钥扫描 / SBOM 登记） | **未执行**。本件仅识别候选并给出 syft 作为 SBOM 生成工具，未对任何仓实际扫描 |
| **U-8** | openabe 的 ABE 具体方案族、liboqs 接口逐行签名、Parsec Provider 类型、Envoy Filter 组合 | **UNVERIFIABLE**。仅核验仓库描述与目录存在性，未逐行读源码；不写实现细节 |

---

## 八、复核命令与证据留痕

```bash
# 时基（K-07）
date -u '+%Y-%m-%dT%H:%M:%SZ'

# 单一仓库元数据（一次一条命令，禁止 && / ;）
curl -sL --max-time 25 -w '\n__HTTP__%{http_code}\n' "https://api.github.com/repos/cloudflare/circl"

# 最近提交
curl -sL --max-time 25 "https://api.github.com/repos/cloudflare/circl/commits?per_page=1"

# 许可原文（API spdx_id=NOASSERTION 时必做）
curl -sL --max-time 25 "https://raw.githubusercontent.com/cloudflare/circl/main/LICENSE"

# GitCode 公开页面元数据
curl -sL --max-time 25 "https://gitcode.com/gh_mirrors/gm/GmSSL"

# GitCode API 匿名可用性（预期 401）
curl -sL --max-time 25 -w '\n__HTTP__%{http_code}\n' "https://api.gitcode.com/api/v5/repos/gitcode/gitcode"
```

> 内容指纹按**口径 B**：本件不写入自身哈希，由旁证台账登记当前实测值；**禁用 R-4"写入时哈希"**。

---

## 九、署名块（六要素）

| 要素 | 内容 |
| --- | --- |
| 席位 ID | **workbuddy-hy4 / 沈铎（实例 B）** |
| 执笔 | **沈铎（WorkBuddy Hy4 执行席）** |
| UID | **UID-HY4-20261222-03** |
| 件号 | **DF-SEC-20261222-WORKBUDDY-01** |
| 时点 | **2026-12-22 13:03 北京时间**（基准 `date -u` = 2026-12-22 05:03:14 UTC，K-07 时基纪律） |
| 内容指纹 | **按口径 B 不登记自身指纹，由旁证台账登记**（禁 R-4"写入时哈希"） |
