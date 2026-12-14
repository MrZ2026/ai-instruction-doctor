# 官方来源目录

**本文件是官方入口索引，不是永久有效的配置清单。每次执行时都必须重新核实页面内容、产品版本和日期。**

## OpenAI / Codex

Responses API 的 Pro 和 Ultrafast 仅作条件提示。未涉及 Responses API 或未发现相关设置时跳过。只有本次涉及的请求实际配置了相关模式，且当前目标的官方兼容性证据显示有风险时，才说明影响和可选方案。无需为了完成体检而修改、删除或切换这些设置，不将其作为通用验收阻断项。不得自动改变费用或服务档位。实际请求若失败，按真实结果报告，继续其他获准工作。

模型或客户端升级时优先从以下当前入口核实，再根据本轮目标定位适用版本。页面迁移时沿官方索引更新证据。

- [目标模型与迁移指南](https://developers.openai.com/api/docs/guides/latest-model)
- [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)
- [Agents 配置与已有会话更新](https://developers.openai.com/api/docs/guides/agents-api/configuration)
- [Codex 配置参考](https://learn.chatgpt.com/docs/config-file/config-reference)
- [AGENTS.md 发现与覆盖](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [技能发现与按需读取](https://learn.chatgpt.com/docs/build-skills)
- [Agent Skills 规范](https://agentskills.io/specification)

下列文章和示例用于理解设计背景；历史模型指南不覆盖当前版本的产品说明。

-   OpenAI：Rethinking skills and prompts for GPT-6 Astra\
    https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra
-   OpenAI API：Skills\
    https://developers.openai.com/api/docs/guides/tools-skills
-   OpenAI Plugins：Skills concepts\
    https://developers.openai.com/plugins/concepts/skills
-   OpenAI Plugins：Build skills\
    https://developers.openai.com/plugins/build/skills
-   OpenAI Codex prompting guide（AGENTS.md 加载说明，需核实适用版本）\
    https://developers.openai.com/cookbook/examples/gpt-5/codex_prompting_guide
-   Agent Skills 开放规范\
    https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx

## Anthropic / Claude Code

-   Claude Code Overview\
    https://code.claude.com/docs/en/overview
-   Claude Code How it works\
    https://code.claude.com/docs/en/how-claude-code-works
-   Claude Code Settings\
    https://code.claude.com/docs/en/settings
-   Claude Code 文档索引\
    https://code.claude.com/docs/llms.txt

执行时从官方文档索引定位当前
Skills、Memory、Hooks、MCP、权限和模型配置页面，不要依赖旧版 URL
或社区教程。

## Google / Gemini CLI

-   GEMINI.md context files\
    https://google-gemini.github.io/gemini-cli/docs/cli/gemini-md.html
-   Gemini CLI 官方文档首页\
    https://google-gemini.github.io/gemini-cli/

## 其他平台

Cursor、GitHub Copilot、Windsurf、Cline、Roo Code 等平台暂不在 MVP
完整适配范围内。只有在用户要求或后续版本纳入时，才增加经过核实的官方文档入口。

## 来源使用规则

每次核查记录： - 页面标题； - 官方域名； - URL； - 核查日期； -
页面发布日期或更新时间（若可见）； - 适用产品与版本； -
与上次检查相比的实质变化； - 对当前用户文件的具体影响。

不能仅凭搜索摘要、论坛帖子、社交媒体截图或第三方文章认定官方规范发生变化。
