# SDD 规范：stream_tree（低内存流式暂存区 SHA3-512 Merkle 树核验）

- SPDX-License-Identifier: CC-BY-SA-4.0
- 血统：沈铎 (workbuddy-hy4) / 驱动模型 Kimi-K3.2-Flash。
- 目标：替代一次性 `subprocess.run(..., stdout=PIPE)` 拼接全仓 blob 的 `read_index_blobs`（近 2 GB 峰值内存、会触发 OOM），以逐 blob 流式读取复算 `opl-hmac-sha3-512-tree/1` 的 Merkle 根。只复算内容树与核对 manifest 条目，**不验证 HMAC，不读取任何密钥，绝不修改被检仓库**。

## 算法契约（与 tools/sha3-tree.mjs 及 tools/verify_opl_tree.py 对齐）
1. **索引来源**：`git -C <repo> ls-files --stage -z --cached`，解析 `<mode> <object_id> <stage>\t<path>`；`stage` 必须为 `"0"`，拒绝未合并条目。
2. **过滤**：跳过 `mode == "160000"`（gitlink/子模块指针）；其余仅允许 `100644` / `100755`；排除 `path == manifest_name`（默认 `attest-hmac-sha3-512.json`）。
3. **路径规范**：非空 UTF-8 相对路径，不以 `/` 开头，不含 NUL，无空段、`.`、`..` 段；按 path 的 UTF-8 字节序升序排列。
4. **叶子编码**：`content_hash = SHA3_512(content)`；`leaf = SHA3_512(0x00 || uint32be(len(path_utf8)) || path_utf8 || uint64be(size) || content_hash)`。
5. **树归并**：每层两两相邻，奇数个时复制末尾节点一次作为右节点，`node = SHA3_512(0x01 || left || right)`，直至单一根；空树抛 `ValueError` 拒绝。
6. **流式读取与防死锁**：使用 `subprocess.Popen(["git","-C",str(repo),"cat-file","--batch"], stdin=PIPE, stdout=PIPE)`，严格逐条「写一行 object_id → flush → 读 header 行 → 按 `chunk_size`（默认 1,048,576 字节）分块读满 size 并更新 `hashlib.sha3_512()` → 精确读 1 字节 `\n` 分隔符校验」，绝不一次性写完全部 oid 再读 stdout；短读由 `_read_exact` 循环补齐；读完一条立即释放 chunk 再处理下一条；退出或异常时在 `finally` 关闭 stdin、回收子进程。
7. **结果脱敏**：mismatch 详情只含 `path` 与字段名（`size` / `content_sha3_512` / `leaf_sha3_512` / `missing_in_manifest` / `missing_in_tree`），不输出文件内容或大段哈希负载（summary 中根哈希除外）。

## manifest 核对规则
- `manifest` 参数可为 `dict`、文件路径（绝对路径或相对 `repo` 的路径）或 `None`。
- 显式给出文件路径但文件不存在、JSON 非法、缺 `files` 列表或缺 `merkle_root_sha3_512` 时抛 `ValueError`。
- `manifest=None` 时尝试读取 `<repo>/<manifest_name>`（UTF-8）；不存在则只做纯根计算（`expected_root=None`，非空树 `ok=True`）。
- 核对字段：逐 path 比较 `size`、`content_sha3_512`、`leaf_sha3_512`，并检查 `file_count` 与 `merkle_root_sha3_512`。`verify_entries=False` 时跳过逐条字段比对，仅核对 `file_count` 与根哈希。
- 返回 dict 字段：`ok`、`file_count`（manifest 声明值或计算值）、`computed_file_count`（实际暂存非 manifest 文件数）、`merkle_root`、`expected_root`、`mismatches_count`、`first_mismatches_path_only`（前 20 条 `{path, field}`）、`manifest_source`。

## CLI
- `python -B stream_tree.py --repo <路径> [--manifest attest-hmac-sha3-512.json] [--json-out <可选路径>]`
- 所有 git 命令均带 `-C repo` 与 `GIT_OPTIONAL_LOCKS=0`，不依赖调用方当前工作目录，不写入仓库。
- manifest 从磁盘 `<repo>/<manifest_name>` 读取（UTF-8），结果标 `manifest_source="worktree_file"`，含义为「暂存区文件内容 vs 工作区指定 manifest 文件」。
- 输出 JSON 摘要含 `ok`、`file_count`、`merkle_root`、`expected_root`、`tracemalloc_peak_mb`；`ok=True` 退出码 0，否则 1。

## 关键函数
- index_records
- iter_blob_hashes
- compute_tree
- main
