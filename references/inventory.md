# 盘点、增量、证据与断点

在本技能目录运行。以下为 PowerShell 示例。只选用户授权的根目录。默认不写文件，不执行目标脚本。脚本名单、配置和命中均不能替代运行证据。需要带时间和依赖的审计时选 JSON 格式。

## 默认盘点

```powershell
python -B scripts/inventory.py --root . --drain --format json
python -B scripts/validate_skill.py --root .
```

- 重复使用 `--root` 或 `--extra-root` 指定多个目录。同一路径按系统路径规则去重，不合并父子范围。统计重叠目录时按绝对路径去重。未传 root 时默认当前目录。
- 有用户级权限时才用 `--include-user-configs`，额外检查用户目录下的 .codex、.agents、.claude、.gemini、.cursor。缺失根产生缺口。若只用 Codex，优先单独指定所需根。
- 文件名匹配规则、Skills、references、命令授权、MCP、Hooks（含 mjs 和 cjs）、自动化 TOML、提示模板与部分记忆。默认只有路径、类别、字节数、修改时间与范围统计。动态拼接、普通源码中的 Prompt、模型 ID、非标准目录、云端设置需另行定向核验。
- 仅获准读正文时加 `--inspect`，读取不超过 1,500,000 字节的规则与提示文档，生成 SHA-256 并解析相对 Markdown 链接、内联资源路径及其传递文档引用。跳过围栏示例、远程链接和绝对路径。只追踪同根 md、mdx、mdc、rst、txt 文档。根外引用或无法读取时记录缺口。主文引用脚本存在性另用校验器验证。每篇文档最多 256 个不同目标，触限报告不完整。
- 不为配置、自动化、Hook 代码、普通记忆原文生成内容指纹，元数据相同不证明内容一致。识别凭据类文件名后跳过。路径和指纹仍可能敏感，仅用于本地受控目录。若目录或规则含私密信息，将其隔离或使用元数据模式，展示报告前检查脱敏。
- 不跟随符号链接和 Windows 重解析点。排除常见依赖、构建、缓存和 Codex 会话等目录。具体集合见 doctor_scan 的 EXCLUDE 与目录筛选。排除计数按入口记录，不代表其子树文件数。
- 大目录按名称排序，游标计入排除项和普通文件。扫描复用本次枚举的条目信息，候选文件另行检查类型和身份。续查时重新枚举，检查目录及其上级路径；若暂停中的目录修改时间变化，记录 `directory-changed-rescan`，需重新扫描该范围。枚举结果不会写入断点。

## 获准保存时才使用下列选项

保持项目和输出相互隔离。指定已存在的、只有本人可访问的私有输出目录。下列变量分别指向获批根目录和该输出目录。不要把状态交给他人或纳入 Git。

```powershell
python -B scripts/inventory.py --root $project --inspect --state "$private/first.json" --max-entries 3000 --seconds 20 --drain --format json
python -B scripts/inventory.py --root $project --inspect --resume "$private/first.json" --max-entries 3000 --seconds 20 --drain --format json
python -B scripts/inventory.py --root $project --inspect --compare "$private/first.json" --state "$private/next.json" --drain --format json
```

1. 首次用 state 创建新文件，不覆盖已有文件。只在结果为 paused 时使用 resume，重复直到所有根均无待处理游标。每次调用可重新设预算；保持相同根、顺序、inspect 和比较基线。继续增量批次时同时传原 compare 与新一轮的 resume，不能用新一轮的 state 覆盖基线。
2. 按根独立执行。每轮每根默认 100,000 个条目和 30 秒软预算，最多 1,000,000 个条目和 3,600 秒。单个系统 I/O、目录排序或一个文件分析不可抢占。单目录最多 50,000 个名字，单根队列、记录与缺口有约 50,000 项保护阈值。超限、无进度或访问异常时，缩小根范围并重跑。若未获保存授权则只读分根补查。
3. 状态记录根、队列、游标、时间、候选元数据、可选文档指纹与引用、缺口及比较标识。单文件限 32 MiB。每根处理返回时通过临时文件替换；带证据时在核验通过后统一写入。意外退出仅能恢复最近写入点。独占锁遗留时先核实没有并发写入，另用新路径扫描，不强制删锁。摘要仅防意外损坏，不提供身份认证，不能加载外部提供的状态。
4. 仅比较同版、同范围、同模式且完整的基线。重新枚举和核对指纹，复用未变文档的引用解析，输出 added、modified、removed 和沿新旧反向引用传播的 affected。元数据变化也算变化。partial 或 paused 时 removed 为 null。断点续查不是事务快照，已完成子树可能被并发修改。扫描期间发生改动时重扫，正式迁移前复核原件。
5. complete 仅表示本次筛选与预算内完成。paused 仍有待办。partial 有不可读、链接、缺失引用、边界或限额问题。完整返回 0，未完整或参数错误返回 2。参数错误见标准错误，逐根进度看 JSON。代码不会恢复、删除或修改被审计文件。

## 加载证据

没有可归属证据一律保留 found-candidate。默认不读取聊天记录，不调用 MCP，也不触发 Hook。核对当前客户端会话、工具或审计日志后，允许使用 `--inspect --evidence 文件路径 --session 本轮标识` 加载受控、预先脱敏的 JSONL 事件。仅支持有内容指纹的文档，其他证据按报告模板人工标注。不要为了填写字段伪造或重新执行事件。

每行严格为以下七个字符串字段。root 是结果中的绝对根，path 为该根下的正斜杠相对路径，sha256 须与本轮文档一致，session 是本次非秘密标识，utc 是含时区的 ISO 时间，id 是可追溯的数字行号，event 见下表。上限 2,000,000 字节。上下文不符、未来时间、指纹不符或额外字段会拒绝整个证据输入。核实原始出处和会话起止时间是操作者职责，脚本不验证提供者身份。

|事件|判定|
|---|---|
|menu|仅候选|
|manual-read、injected、executed|分别记录主动读取、注入、执行，计 loaded-confirmed|
|disabled|对应路径 not-loaded-confirmed|
|读取或执行与禁用证据冲突|unknown，回查原始时序|

观察结果只合入本次输出，不进入下一次快照。非当前线程的旧证据不得继承。JSON 的 summary 按根汇总加载、类别、指纹数、引用边与缺口；对外报告按 report-template 补足优先级、真实业务含义、风险和未核范围。

## 自动续查与结束条件

全量体检默认调用以下命令。仅获元数据许可时去掉 --inspect。

```powershell
python -B scripts/inventory.py --root $project --inspect --drain --format json
```

- --seconds 和 --max-entries 限制每根每轮。--drain 按根轮转，--total-seconds 是本次调用的软上限，默认 120 秒，最多 3600 秒。根据用户剩余期限和宿主工具上限缩短预算。预算内遇到单次本地读取 TimeoutError 最多额外尝试一次，持续超时列为 read-timeout 缺口并按路径补查。拒绝访问不重试。单次 I/O 不可抢占，用户叫停时中断进程，不自动重启。
- rounds 为本次处理轮数。stop_reason 为 single-slice 或 call-budget 且仍有余量时继续。无保存授权时优先在同一进程复用 doctor_scan.scan 的 job。进程已退出时按未完根分段重查，不能声称从精确游标恢复。已获断点许可时用 --state 或 --resume 配合 --drain，保持原范围和基线。逐轮写入，带外部证据时只在验证成功后写入。旧版本未完断点涉及引用规则变化时用独立新清单重查，勿覆盖旧文件。
- 进度看访问量、队列与偏移、引用记录及缺口。连续两轮完全不动才标 stalled，改为拆根或调整单轮预算。split-root 需保留根级文件、跨目录引用与排除规则。resolve-gaps 逐项找原因。review-content 进入内容审查。各根独立，调用结束仍按授权继续待办。
- Markdown 链接和显式相对路径遵循文件目录。仅对 references 目录中行内裸 references/ 路径，在原目标不存在、同根上级有真实 SKILL.md 和安全普通目标文件时允许按技能根解析。歧义、越界或链接不自动改写。该目录重新解析引用，避免文件树变化造成缓存误判。

## 多窗口与慢轮提示

```powershell
python -B scripts/inventory.py --root $project --inspect --drain --seconds 10 --total-seconds 45 --max-calls 3 --progress --format json
```

按已获授权调整根和正文权限。示例软预算合计最多 135 秒，单次系统操作可能超出。--max-calls 仅配合 --drain，取 1 到 64，默认 1。每窗最多 --total-seconds，跨窗保持轮转位置、连续停滞计数和内存队列。不要超过用户总期限或工具可用时长。最后一窗仍有 pending 时继续按根核查，明确撤权时立即停止对应动作。已获断点许可时仍可用 --state 和 --resume，进程结束不能只靠进度消息重建队列。

--progress 向标准错误发送匿名 JSON 行。start、slow-slice、end 指示根编号、窗口、轮次、起始阶段、耗时、访问和待续数。超过 10 秒或本轮软限中较短者会尝试提示。阶段为 directory 或 references，只反映轮次起点，不推断具体瓶颈。标准输出 JSON 仍含盘点路径，按私有材料处理，不把两个流合并。last_call、longest_slice_s 和 slowest_stage 用于复核最慢轮及所处阶段。

嵌套 references 子目录也按最近的 SKILL.md 确认所属技能。仅在原目标确实缺失时尝试行内裸 references/ 路径，真实近端目标、显式相对链接、访问失败、排除目录、链接和跨根路径不作猜测性替换。
