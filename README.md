# AI Instruction Doctor

**模型升级后，哪些旧规则该改，哪些必须保留？**

AI Instruction Doctor 帮你检查 AI 编程助手的长期指令、Skills 和模型配置。先给出证据、缺口和候选 diff，获得授权后再分批修改、验证或回滚。

*An agent skill for auditing coding instructions, reviewing model migrations and checking regressions. Read-only by default.*

**v0.4.0** · 中文 · Python 3.10+ · [MIT](LICENSE)

## 快速开始

在 PowerShell 中安装到当前用户的 Codex 技能目录。若目标目录已有安装，请先备份并核对差异。

```powershell
git clone https://github.com/MrZ2026/ai-instruction-doctor.git "$HOME/.agents/skills/ai-instruction-doctor"
```

刷新技能列表或新开会话，输入下面的请求。

```text
使用 $ai-instruction-doctor 检查当前项目的规则和模型配置。
列出强制步骤、重复要求、冲突和需要保留的约束。
先给出只读报告和候选 diff，不修改文件，不执行待审指令。
```

例如，规则要求“每次改动都运行全仓测试”，可以先查清哪些检查由项目强制执行，再评估能否按影响范围选择其余测试。缺少证据时应保留原规则。

## 支持范围

| 平台 | 覆盖范围 |
| --- | --- |
| Codex | AGENTS.md、Skills、配置、工具与自动化 |
| Claude Code | CLAUDE.md、Skills、Memory、Hooks |
| Gemini CLI | 基础规则层级与配置候选 |
| Cursor 及其他客户端 | 文件发现，实际加载顺序需单独确认 |

扫描工具只负责发现候选和核对证据结构。文件存在不代表当前会话已加载，结构检查无法替代语义审核。请把报告、凭据、历史记录和个人配置保存在仓库之外。

## 安装与使用

从 GitHub 下载 ZIP 时，将解压后的项目目录重命名为 `ai-instruction-doctor`，确保 `SKILL.md` 位于技能目录的第一层。以下命令均从项目根目录运行。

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
python -B scripts/inventory.py --root .
```

可选扫描已知用户级配置目录：

``` bash
python -B scripts/inventory.py --root . --include-user-configs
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

## 0.4.0 使用变化

- 旧清单和回执保留作历史依据。重新盘点后按 references/review.md 提供逐项证据。审核结果 structure-complete 仅说明结构通过。
- 先冻结独立计划，按 references/compare.md 对账全部任务和轮次。历史销项需按 references/history.md 提交版本 2 的逐例结果，旧声明不自动算作恢复。
- references/business-cases.json 收录八项通用合成样本，使用方式见 references/evaluation.md。不要把人工待测当作测试成功。
- Responses API 的 Pro、Ultrafast 只在相关配置遇到兼容风险时提示。不强制改动，也不代替用户决定费用。

## 验收依据与限制

- [原始提示词](references/original-prompt.txt) 是历史需求样本。文中的模型名称、执行口令和示例不代表当前授权。
- [36 项验收映射](references/acceptance.md) 与 [审计覆盖说明](references/review.md) 用于检查遗漏。
- [报告模板](references/report-template.md)、[隔离回放](references/replay.md) 和 [受控对照](references/compare.md) 说明如何保留可复核的证据。
- 请独立核对运行环境、用例身份和证据内容。未知标签或占位文本有可能通过格式检查，不能据此认定业务回归已经解决。
