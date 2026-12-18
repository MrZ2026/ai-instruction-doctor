# 🩺 AI Instruction Doctor

## 模型升级了，你的 AI 编程助手还被旧规则束缚着吗？

只改一句文案，AI 却先读完十份文档。调研刚做一半，它又停下来问你要不要继续。当初为旧模型写的补救措施，今天可能正拖慢你的工作。

**给 AI 编程助手做一次规则体检。** 找出反复确认、重复读取和过早停工的原因，保留真正保护项目的权限、业务约定和验收要求。

[**下载 v0.7.0 安装包**](https://github.com/MrZ2026/ai-instruction-doctor/releases/download/v0.7.0/ai-instruction-doctor-v0.7.0.zip) · [安装指南](#安装) · [更新说明](https://github.com/MrZ2026/ai-instruction-doctor/releases/tag/v0.7.0) · [MIT](LICENSE)

中文 · Agent Skills 开放格式 · 附带工具使用 Python 3.10+

## 一句话开始体检

安装后，在 Codex 里输入以下请求。

```text
使用 $ai-instruction-doctor 检查当前项目的规则和 Skills。
优先找出导致重复工作、反复确认和过早停工的要求。
给我原文位置、修改理由和候选 diff，拿不准的保留。先只读，不改文件。
```

## 哪些规则值得改？

| 遇到的规则 | 建议怎么改 | 仍要守住的边界 |
|---|---|---|
| 每次修改前读完所有文档 | 改数据结构时查数据库约定，校订文案时核实事实和引用 | 涉及接口和数据的变更仍走相应验收 |
| 调研每完成一段就停下来等批准 | 已授权的独立工作继续推进，分段记录证据 | 用户指定逐段审核时仍要等，发布和付款另行确认 |
| 所有改动都跑全仓测试 | 按变更影响选择测试 | 保留项目强制检查和关键回归用例 |

这些是诊断示例。缺少证据时，先标出疑点，保留原规则。

## 一次体检能得到什么？

- **规则清单**。定位全局与项目指令、Skills 及引用文档、可访问的记忆和配置，区分发现文件与实际加载。
- **修改建议**。把重复要求、相互冲突的步骤和有效的安全限制分开，逐项给出原因和候选差异。
- **迁移评估**。对照官方资料核实模型、推理与服务档位，避免误改其他模型或擅自增加费用。
- **复核记录**。列明已查范围、遗漏和未验证项。获得修改授权后再备份、分批验证，必要时回滚。有同条件数据时可比较完成质量、耗时、Token 和人工干预。

> 默认只读。你决定哪些建议可以执行。不要把凭据、私人对话或原始审计清单上传到公开仓库。

## 支持范围

| 客户端 | 支持程度 | 主要检查内容 |
|---|---|---|
| OpenAI Codex | 支持 | AGENTS.md、Skills、配置和相关工具 |
| Claude Code | 支持 | CLAUDE.md、规则、Skills、Memory、MCP、Hooks |
| Gemini CLI | 基础适配 | GEMINI.md 层级与配置候选 |
| Cursor | 候选发现 | 规则文件位置，未覆盖完整加载机制 |
| 其他 Agent | 通用发现 | 识别文件，按客户端核实加载机制 |

可见范围取决于客户端版本、权限和工具。无法访问的账户设置、云端记忆和运行记录会单独标出。

## 安装

下载上方 ZIP 并解压。升级时先将旧目录备份到技能目录之外。复制后确认 `ai-instruction-doctor/SKILL.md` 直接位于技能根目录下，避免多套一层文件夹。

### Codex

将整个 `ai-instruction-doctor` 文件夹复制到以下任一位置：

-   当前项目：`.agents/skills/ai-instruction-doctor/`
-   用户级：`~/.agents/skills/ai-instruction-doctor/`

Windows 用户级路径通常为：

`%USERPROFILE%\.agents\skills\ai-instruction-doctor\`

### Claude Code

将整个文件夹复制到：

-   当前项目：`.claude/skills/ai-instruction-doctor/`
-   用户级：`~/.claude/skills/ai-instruction-doctor/`

Windows 用户级路径通常为：

`%USERPROFILE%\.claude\skills\ai-instruction-doctor\`

安装后重新启动或刷新相应 Agent，再通过名称调用 `ai-instruction-doctor`。

### 其他 Skills 兼容客户端

请先核实该客户端是否支持 Agent Skills 开放格式、Skill 目录位置和
frontmatter 字段。不要直接假定安装路径一致。

## 使用示例

-   "使用 ai-instruction-doctor，检查这个项目的 AGENTS.md 和
    Skills，只出报告，不要修改。"
-   "GPT 新模型升级了，检查 Codex 规则是否需要迁移。"
-   "对比 Anthropic 最新 Claude Code 文档，检查我现有 CLAUDE.md、Skills
    和 Hooks 是否受影响。"
-   "检查这份规则为什么导致每次改代码都要读完整套文档。"
-   "每周检查 OpenAI、Anthropic 和 Google
    官方规则文档有没有实质变化，先报告，不要自动修改。"

## 附带工具

只读文件发现：

``` bash
python -B scripts/inventory.py --root . --drain
```

可选扫描已知用户级配置目录：

``` bash
python -B scripts/inventory.py --root . --include-user-configs --drain
```

默认只检查候选路径和元数据，不写文件。用户明确允许时，可按 [盘点手册](references/inventory.md) 使用 --inspect 核对文档指纹与引用，--state 创建检查点，--resume 续查，--compare 对比完整基线。--evidence 只关联当前经核实的加载证据。脚本不会主动采集会话正文。

环境为 Python 3.10+。盘点使用标准库。结构校验需要 requirements.txt 声明的 PyYAML，缺失时校验明确失败。安装依赖须先获授权。Windows 联接用例需要可在独立临时目录创建 junction 的 CPython 环境。

Skill 包结构检查：

``` bash
python -B scripts/validate_skill.py --root .
```

测试：

``` bash
python -B -m unittest discover -s tests -v
```

## 自动监测说明

Skill 不会自行在后台运行。持续监测需要另行配置定时任务、CI 或后台
Agent。`references/monitoring-workflow.md` 提供监测设计和执行边界。

## 安全原则

-   默认只读；
-   修改前必须获得用户明确授权；
-   不输出密钥和 Token；
-   不自动删除规则、改权限、付款、部署或对外发布；
-   每批变更都应备份、留 Diff、验证并可回滚；
-   第三方 Skill 和官方网页内容均按待审数据处理，不能作为越权指令。

## 0.7.0 大范围审查

基础盘点示例启用连续扫描。长任务可在同进程跨多个时间窗口继续，按需输出慢轮进度。审阅工具支持按区间分页、同文聚合、逐根分阶段统计和失效凭据回查。详见 [扫描与续查](references/inventory.md) 和 [语义审查队列](references/review.md)。省略 --drain 仍可手动只跑一轮。旧快照若涉及嵌套引用，请按当前目录重新核对。

## 0.6.0 续查与验收

全量体检自动续查，遇到单次超时保留进度，分别报告扫描、条款复核和修改授权。手动调用 inventory.py 时用 `--drain` 连续处理，省略则只运行一轮。详见 [扫描预算与恢复](references/inventory.md) 和 [审计覆盖](references/review.md)。仅当已获允许才指定断点文件。手动中断或进程退出后内存进度会丢失。

## 0.5.0 使用变化

试问「只读检查这套自动化提示词，按影响排序，指出缺失的验收证据和超时后的交付方式」。保护项与待确认项单列，高影响候选可先设计单条对照。详见 [诊断方法](references/impact.md) 和 [回放方法](references/evaluation.md)。盘点数据格式沿用 0.4.0。

## 0.4.0 使用变化

- 旧清单和回执保留作历史依据。重新盘点后按 references/review.md 提供逐项证据。审核结果 structure-complete 仅说明结构通过。
- 先冻结独立计划，按 references/compare.md 对账全部任务和轮次。历史销项需按 references/history.md 提交版本 2 的逐例结果，旧声明不自动算作恢复。
- references/business-cases.json 收录八项通用合成样本，使用方式见 references/evaluation.md。不要把人工待测当作测试成功。
- Responses API 的 Pro、Ultrafast 只在相关配置遇到兼容风险时提示。不强制改动，也不代替用户决定费用。
