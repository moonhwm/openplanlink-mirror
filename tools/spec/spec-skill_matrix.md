# spec-skill_matrix

## 目的
技能目录多源（如本机已装目录、镜像仓 skills、正本仓 skills、skills-experience）只读对照与文档技能清单覆盖核对。通过显式别名表归一文档拼写差异（不修改任何目录名或源文件），核验各源 `SKILL.md` 存在性并统计交并差与全源缺口，替代一次性手工目录比对。

## 输入/输出
输入：源标签→目录路径映射、可选文档技能名列表、可选别名映射（文档写法→真实目录名）。输出：各源目录扫描摘要（存在性、目录名列表、非目录计数、SKILL.md 计数与缺失名单）、集合交并差统计、逐项覆盖命中与全源缺失清单。默认输出 stdout JSON，仅在显式指定 `--out` 时写调用方指定路径。

## 不变量
全程只读目录项与 SKILL.md 存在性，绝不打开或读取技能文件正文；不访问网络、不读取任何凭据；相同输入产生确定性排序输出；自测只写系统临时目录并在结束后清理。

## 失败模式
源路径不存在时不抛异常，返回 `exists=false` 与空目录列表；参数缺少 `=` 或空源时 CLI 返回非零退出码（argparse error），不写部分输出文件。

## 关键函数
- normalize_skill_name
- scan_skill_dirs
- compute_set_relations
- evaluate_coverage
- build_skill_matrix

## 验收断言
`python tools/skill_matrix.py --selftest` 退出码为 0 且输出含 `SELFTEST PASS`；`python tools/sdd_gate.py` 输出 `VERDICT=PASS`；别名归一命中后不再把文档拼写差异误报为缺失；目录名与 `SKILL.md` 缺失名单按字典序确定性排序。
