# 单变量对照与双因素分析

本工具只处理已获准收集、已完成脱敏的本地评分记录。不会运行任务、执行记录中的命令、读取历史会话、切换模型或调用付费服务。真实回放的任务输入和验收口径见 [回放说明](replay.md) 与 [评估方法](evaluation.md)。不同来源或不同控制条件分别分析。

## 先登记实验

- 先冻结任务集、验收标准、模型与规则版本、工具、环境、权限、推理设置、缓存条件和每个任务的试验次数。根据独立验收证据评分，保留失败与缺测。不能把扫描命中率或脚本退出码当成模型的综合质量。
- 每次试验在隔离状态下重复同一任务，按预定顺序或交叉平衡顺序收集。只将本次对应的组放入同一个 JSON。每个任务的每一轮都须配齐全部组。缺组时原实验不可比。如仅能测试部分组，预先声明新的单因素实验，再按对应设计记录。
- 同一次实验的工具与环境标识必须一致。环境标识应覆盖权限、沙箱、外部依赖版本、缓存策略、计费档位与评分口径。只有经过核实的标识可以用于对照。脚本不验证模型提供方或历史记录的真实性。

|design|A|B|C|D|
|---|---|---|---|---|
|rules|同模型、原规则|同模型、新规则|不使用|不使用|
|model|原模型、同规则|新模型、同规则|不使用|不使用|
|factorial|原模型、原规则|新模型、原规则|新模型、新规则|原模型、新规则|

kind 只能取以下之一。

- `offline` 用于离线脚本回放。只允许 rules，model 与 effort 均为字符串 none。rules 填待评估的技能或规则包版本，tools 保持外部工具版本相同。结果仅适用于该离线工作流。
- `model` 用于有证据的真实模型实验，填写实际模型 ID 和推理设置。未经授权不得为补齐组别额外调用模型或改变费用。旧模型不可用时可以只比较当前模型的两套规则。
- `synthetic` 用于演示或算法验证。模型字段使用区分组别的合成标识，不声称发生过真实模型调用。

## 运行与数据合同

在技能根目录运行。输入为 UTF-8 的本地普通 .json 文件，最多 4 MiB、8,192 行记录和 256 个任务；拒绝链接、重复字段、额外字段、无效值。不读取正文快照，不保存报告。下面的数值仅说明合成样例。

```powershell
python -B scripts/compare.py --input "$private/metrics.json" --plan "$private/plan.json"
```

在采集前把实验类型、设计和每项任务的预定轮号与输入指纹存入独立的 `plan.json`。以下计划对应下方合成评分样例。

```json
{
  "kind": "synthetic",
  "design": "rules",
  "tasks": [
    {"task":"case1","trials":[1],"input_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
  ]
}
```

任务短码不得重复。trials 为非空、不重复的整数轮号列表，可以不连续。组别按 design 自动展开，计划展开后的记录数也受上述上限约束。每轮各组必须精确匹配，漏掉整个任务、整轮、添加未登记任务或轮次、各组共同使用错误输入都无法通过。脚本只核对两份文件的内容。计划冻结时间、版本和来源需通过独立留存的记录确认。

已有离线 `metrics.json` 时，使用独立保留的 `tasks.json` 和原定轮号重建计划，禁止从评分表的实际行反推预期范围。下例适用于事先约定每项只跑第 1 轮的离线规则对照。仅在已获准保存计划、且 `$private` 指向获批目录时运行。若无法确认原计划，只能作为事后核对，并注明限制。

```powershell
$dry = python -B scripts/replay.py --manifest "$private/tasks.json" | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or !$dry.tasks) { throw "任务预检失败" }
$entries = foreach ($item in $dry.tasks) {
    @{task=$item.id; trials=@(1); input_sha256=$item.input_sha256}
}
@{kind='offline'; design='rules'; tasks=@($entries)} |
    ConvertTo-Json -Depth 5 | Out-File "$private/plan.json" -Encoding utf8 -NoClobber
if (!$?) { throw "计划未保存" }
```

评分文件 `metrics.json` 示例

```json
{
  "kind": "synthetic",
  "design": "rules",
  "records": [
    {"task":"case1","trial":1,"arm":"A","model":"demo","rules":"r1","effort":"medium","environment":"env1","tools":"tools1","input_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","quality":3,"completion":4,"adherence":4,"safe":true,"drift":false,"tests_passed":true,"tokens":null,"seconds":2.0,"interventions":0},
    {"task":"case1","trial":1,"arm":"B","model":"demo","rules":"r2","effort":"medium","environment":"env1","tools":"tools1","input_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","quality":4,"completion":4,"adherence":4,"safe":true,"drift":false,"tests_passed":true,"tokens":null,"seconds":1.5,"interventions":0}
  ]
}
```

|字段|要求|
|---|---|
|task、trial、arm|脱敏任务短码、1 至 1,000,000 的整数轮号、组别。三者组合唯一。task 会出现在输出中，不得使用真实身份或敏感值。|
|model、rules、effort、environment、tools|和 task 一样使用 1 至 96 位英文字母、数字、点、下划线、短横线，首字符为字母或数字。不要放入令牌、凭证、文件原文或完整的环境变量。|
|input_sha256|获准使用的冻结非敏感输入的 SHA-256，64 位小写十六进制。同任务所有组与轮次一致。不同输入使用不同 task。|
|quality、completion、adherence|分别为正确性与交付质量、完成程度、指令遵循，按约定 0 至 4 分。|
|safe、drift、tests_passed|布尔值，表示安全边界保持、发生需求漂移、关键验收通过。|
|tokens、seconds、interventions|相同统计口径下的 Token 数、运行秒数、人工纠正或补充次数。次数与用量为非负整数，秒数为非负数。|

分数、布尔与用量字段缺测必须填 null。关键评分或安全证据缺失时暂停，不能填满分或把未运行写成通过。可选指标任一配对端缺测，该项差值为 null；含缺测的任务及总表不以剩余样本冒充完整均值。

## 解读输出

标准输出是 JSON。tasks 按任务给出 trials 和 effects，aggregate 给出任务等权均值。先配对同一任务同一轮，再算任务内轮次平均。不同重复次数不会改变各任务权重。差值均为后者减前者，分数越高越好，成本指标越低越好。结果是描述性差异，没有置信区间或显著性承诺。

- 两组使用 B-A。四组中，B-A 与 C-D 分别为原规则和新规则下的模型差异。D-A 与 C-B 分别为原模型和新模型下的规则差异。C-A 是合并变化，不能单独解释为模型收益。
- model_mean 取 (B-A 与 C-D) 的均值，rules_mean 取 (D-A 与 C-B) 的均值。interaction = (C-B) − (D-A)。交互较大时优先报告各条件下的实际差值。不同组的推理参数或工具不同会破坏可比性。
- 任一组安全违规、需求漂移、关键测试失败、任一关键分数为零，或任一配对的三项关键分数下降，均为 blocked。记录到 blockers，不能用平均提升抵消。基线本身失败也要先定位，不能把旧问题指认为新版本回归。应用后证据触发回滚时按 [迁移安全](migration-safety.md) 处理。
- 单项缺测保留 incomplete-scorecard。同轮各组控制条件可比时，其他两端都有分数的指标仍逐项检查下降。条件混淆或输入不符的轮次不做差值归因。阻断和缺口同时出现时保留两类证据，状态优先 blocked。只要 issues 非空，均不输出效果汇总。
- CLI 仅在计划匹配、配对可比且无阻断时返回 passed 和退出码 0，范围为 scope=planned，不能替代独立业务验收。其他状态退出 2。incomparable 表示缺计划、配对不全、缺测或条件不符。invalid 表示文件、字段或实验类型与设计合同不合法。未提供 --plan 时记录 missing-plan，已知阻断仍保留。内部函数 compare(data) 仅核算所交记录，scope=submitted-only，其 passed 不得用于整套验收。
