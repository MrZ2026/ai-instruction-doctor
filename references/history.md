# 长期体检档案与趋势

只保留脱敏的数字指标、版本及短标识。档案不能替代逐项审计、原始提示词验收或同条件回放。先从可信报告核对统计范围、任务集和指标口径。观察不到的值填 null。

## 使用

在技能目录运行。PowerShell 变量 `$vault` 指向用户已批准、已存在的专用私有本地目录，`$inputRecord` 指向目录外的单个已脱敏 JSON 文件。未获写入授权时只读或预览，不创建输入文件和档案。

```powershell
python -B scripts/history.py --archive "$vault"
python -B scripts/history.py --archive "$vault" --record "$inputRecord"
python -B scripts/history.py --archive "$vault" --record "$inputRecord" --save
```

前两条分别读取和预览，只有第三条新增一条记录。每条记录一个以 id 命名的 JSON 文件。脚本拒绝写入技能目录、不可信路径、软硬链接、重解析点、重复编号及同组同秒重复观测。写入时加独占锁并一次性发布，不能覆盖旧文件。不要把提示词、密钥、Token 字符串、聊天原文、路径、账号、会话编号或用户资料塞入任何字段。不要把档案放在项目仓库或共享目录。

输入为 UTF-8，最多 8 KiB。根字段必须完整，未知字段和重复 JSON 键会被拒绝。下面是合成格式例子，不能作为真实历史数据录入。

```json
{
  "version": 2,
  "id": "demo-a",
  "utc": "2026-01-01T00:00:00Z",
  "skill": "0.4.0",
  "scope": "example",
  "suite": "demo-v1",
  "environment": "win-py311",
  "source": "synthetic",
  "model": null,
  "effort": null,
  "complete": true,
  "cases": {
    "a": "tp", "b": "tp", "c": "tp", "d": "tp", "e": "fp",
    "f": "tn", "g": "tn", "h": "tn", "i": "fn"
  },
  "metrics": {
    "rules": 30,
    "trigger_cases": 9,
    "triggers": 5,
    "false_triggers": 1,
    "missed_triggers": 1,
    "interventions": 2,
    "tokens": null,
    "elapsed_ms": 1200,
    "passed": 7,
    "total": 9,
    "safe": true
  },
  "regressions": ["trigger-drift"],
  "fixes": []
}
```

- version 是记录格式版本。skill 是三个数字段组成的技能版本。utc 用 UTC 秒级时间，不得晚于当前时间。
- id、scope、suite、environment、model、effort 和事件标识用小写字母起首，允许小写字母、数字、点及连字符分段，最长 32 字符。编号是关联标识，具体报告、修复依据和命令另存于获准的证据位置。
- scope 固定根目录集合和计数单位；suite 固定输入、验收条件、重复次数和采样顺序；environment 固定系统、工具版本、权限、网络和缓存口径。任一实质变化都要换标识。
- source 取 offline、model 或 synthetic。实际模型运行才使用 model 来源。此时 model、effort 都要填写真实可比值，未知时暂不入组；另外两类可同时填 null。complete 仅在本组要求范围已全部覆盖时为 true，和是否通过测试分开。
- metrics 可省略未采集的子项，至少一个值有效。safe 为布尔值或 null；其余是非负整数。rules 是按明确口径去重后的规则条数，不是文件数、行数或关键词命中数。passed 需要 total，false_triggers 需要 triggers，missed_triggers 需要 trigger_cases。triggers 是实际触发次数，误触发占比为 false_triggers / triggers。样本覆盖全部应触发与不应触发场景时才填写 trigger_cases。触发准确率等于一减误触发和漏触发之和占所有样本的比例。人工介入次数不含任务首次输入。tokens 只填可观测的总用量并在环境标签区分计量来源；elapsed_ms 记录同一计时范围内的毫秒数。
- regressions 和 fixes 中每项是经确认的回归或修复编号，各最多 32 个，不含原文。关闭同组内已打开的事件必须有完整、安全且通过全部非空用例的复验结果。另以报告给出复现、修复和验收证据，脚本无法独立证明这些结论。

## 销项证据

- 版本 2 必填非空 cases。键为逐次执行的稳定脱敏编号，命名限制与 id 相同。输入、预期或采样变化须更新编号和 suite。值为普通用例的 pass、fail，或触发测试的 tp（应触发且触发）、fn（漏触发）、tn（不应触发且未触发）、fp（误触发）。脚本核对编号和结果，无法识别沿用旧编号却更换任务内容的情况，需另核冻结的测试清单。
- total 为编号数，passed 为 pass、tp、tn 之和。存在触发用例或填写任一非空触发指标时，四项触发统计全部必填且与用例一致。triggers 为 tp 和 fp 之和。登记回归时至少一个用例失败。一次记录的每个事件共用完整用例集。
- 仅当同组同事件历次未关闭记录均完整、具备版本 2 证据且用例编号与触发预期完全相同时，才接受完整复测、safe 为 true、所有用例通过的 fixes。原 9/10 不能用 1/1 或换过用例的 10/10 关闭。编号或预期变化、版本混用会阻断趋势比较。
- 版本 1 可读，可追加无 fixes 的统计记录。旧档案中缺少逐例证据的修复声明列入 unverified_fixes，原事件保持未关闭。证据不足或范围冲突时保留原档，另行人工核验，禁止回填猜测的用例或重写历史。

## 解读结果

- records 按时间排序。comparisons 优先与同组上一轮比较，未找到同组时列出与前一条记录不可比的原因。分组由 scope、suite、environment、source、model、effort 共同决定，不限定技能版本。总用例数或触发样本数变化、覆盖不完整也会阻断差值。可比时 delta 为本轮减前轮，缺项与零分母记 null。不同模型的因果归因交给专门的受控实验。
- safety_failures 是明确的安全失败。comparisons 中 safe 为 null 不能视作通过。blocked 标记安全失败、显式回归、通过率或触发准确率下降。open_regressions 与 resolutions 记录问题首次出现及修复编号。任何质量下降、需求漂移或关键失败仍须按迁移安全规则停止并回滚，不能单看指标平均值。
- 成功返回 0 只表示档案操作完成。输入错误、档案不一致、非预期文件、冲突、超限或文件系统失败返回 2。单个档案最多 1,000 条，到上限后换新的授权目录。遇到遗留锁或损坏记录先保全现场，不自动修复、删锁或覆写。
