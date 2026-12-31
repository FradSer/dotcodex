# Heuristic 操作手册

## 选一个入口

普通功能开发在信任 Hook 后自动使用 Observe。它在编码前提供当前目录下仍与文件哈希匹配的代码和测试引用，结束时单独记录实际检查、失败类别和不确定结果。无需指标，不参与策略评分。工程选型可使用 Decide。有可靠指标和可重复评测时再使用 Evolve。可在工作目录创建 `.heuristic/observe.off` 关闭观察。详见[隐私、限制和清除命令](../../../README.md#observe-ordinary-development)。

Codex 可直接调用七个本地 MCP 工具。脚本入口是本技能目录下的 `scripts/heuristic.py`。MCP 和 CLI 共用实现、参数和默认数据库。日常用法只需对 Codex 说出目标。手动调试时，工具名是子命令，输入为一份 UTF-8 JSON。运行 `python3 -B scripts/heuristic.py schema` 查看完整字段和类型。

| 工具 | 输入要点 | 作用 |
| --- | --- | --- |
| `recall` | `space`，可选 `topic`、`count` | 最近 5 组，可取 1 到 30 组，每组最多显示最后 3 次尝试的经验 |
| `rank` | [方案示例](plan.json) | 只读排序，返回 `recommended`、`ranking`、`blocked` |
| `start` | 方案加 `run`、`baseline`、`baseline_evidence`、`max_trials`，可选 `target` | 记录基线与候选快照，返回 `state` |
| `resume` | `space`、`run` | 只读恢复原方案、初始排序、当前状态和全部试验 |
| `record` | `space`、`run`、`step`、`strategy`、`outcome`、`source`、`evidence` 及条件字段 | 在同一事务中记录结果和下一步 |
| `finish` | `space`、`run`、`step`、`reason`，可选 `invalidate` | 提前停止，或将整组不可信的结果排除出后续学习 |
| `review` | `space`，可选 `topic` | 只读比较预测误差与各类结果次数 |

## 先准备一个可以复用的方案

1. `space` 是项目别名，`topic` 是任务类型，`run` 是本组唯一编号。所有标识符使用小写字母、数字、中文、点、短横线或下划线，以字母、数字或汉字开头，最多 80 个字符。别把路径、用户全名或令牌用作标识。
2. 以 `goal` 说明目的。用 `metric` 指定唯一主指标与单位，`direction` 取 `min` 或 `max`。用 `protocol` 固定评测方法、数据版本、环境、时间和资源单位。更换测试机、数据分布或评分者口径时改版本。协议名无法自动验证评测条件，由调用方负责一致性。
3. `min_gain` 是接受一次改进所需的最小绝对增量，默认为 0。相等不晋级。`limit` 是每次尝试的成本上限。给出上限时，每个未排除的方案必须有同单位的 `cost` 估计。实际运行需要独立落实超时限制。用 `guards` 列出每次都要通过的检查。用 `tags` 描述相似上下文，如 `["sqlite","aggregation"]`，保持命名稳定。
4. `options` 包含 1 到 32 个方案，每项有稳定的 `id`、简洁的 `plan`、五项 `scores`，以及按需填写的 `cost` 或 `blocked` 原因。不同策略不能复用同一个 ID。用 `weights` 自定义全部五个相对权重，范围 0 到 100，至少一个大于 0。
5. `success` 表示预期达到保留条件的机会，`fit` 衡量需求契合，`maintainability` 衡量后续维护与复用，`efficiency` 衡量成本效率，`safety` 衡量风险可控性。全部 0 到 100，高分更好。难以估计时报告不确定性，不要伪造精度。

### 记录一次反馈

假设已按 [订单查询方案](plan.json) 建立 `shop/sqlite-1`，实际测得以下结果。以下数据仅解释接口，请勿作为新项目的历史写入。可用发布包中的 `examples/benchmark.py` 在临时数据库完整重现。

```json
{
  "space": "shop",
  "run": "sqlite-1",
  "step": 1,
  "strategy": "amount-index",
  "outcome": "measured",
  "source": "measurement",
  "evidence": "SQLite VM 26334 steps, SUM=30057",
  "checks": {"correct-total": true},
  "value": 26334,
  "lesson": "金额范围命中多数行，先按客户筛选值得验证。"
}
```

- `source` 只能取 `measurement` 或 `human`。人评必须来自明确的实际反馈，并按同一量表打分。证据只保存精简引用或摘要。程序验证输入结构，无法自动证实来源。
- `measured` 需要数值 `value`，有约束时逐项提供布尔 `checks`，设了上限则必须提供本次实际 `cost`。有可归因的方案崩溃时用 `crash`，无法判定时用 `inconclusive`。后两种不传 `value`、`checks` 或 `cost`。
- `step` 取 `state.next_step`。重复发送同一输入会返回已记录的结果与当前状态，不会重复学习。相同步骤的冲突输入会失败。试其他未尝试且可行的方案需要说明 `override` 原因。同一策略每组只试一次，把噪声评测的固定多次运行汇总为一次观测。
- `state.best` 和 `best_strategy` 指示账本中应保留的版本。保留多次改动时，最后的策略 ID 只代表最后一次变化。可从 `resume.trials` 还原保留顺序。记录精简的版本标识有助于核对实际文件。
- 仅 `active` 状态允许试下一项。其他状态为 `target_reached`、`budget_spent`、`exhausted`、`stopped` 或 `invalidated`。目标达到优先于次数限制。预算最多 32 次，每次提交结果都占一次，包括无法判断的结果。
- 误录时用 `finish` 并指定 `invalidate: true` 和当前的 `next_step`，包括已结束的组。后续排名会排除该组，已有预测快照保留当时所见。若其他进行中的组依赖此错误历史，重新开组。普通提前停止保留已有有效反馈。

## 计算与解释

默认五项权重依次为 35、25、20、10、10。先排除 `blocked` 和预估超预算的候选，再按归一化权重加总。只对 `success` 做基于结果的平滑修正。并列时优先较易维护者，再沿用输入顺序。

按项目、任务类型、策略 ID、指标、方向、评测协议、最小提升、资源上限和检查名称集合精确匹配。每个策略最多使用最近 256 条有效观测。目标值、基线、偏好权重和描述变化不自动分组。如基线难度或业务含义变化明显，请换协议或上下文标签。

```text
历史权重 w  = 标签交并比 × 2 ^ (−距今天数 / 90)
有效样本量  = Σ w
校准成功率  = (4 × 初始成功率 + Σ(w × 是否保留)) / (4 + Σ w)
总分变化    = 成功维度的归一化权重 × 成功分变化
```

公式中概率按 0 到 1 计算，接口按百分制显示。双方均无标签时相似度为 1，仅一方无标签或无重合时为 0。初始成功率有 4 个样本的权重，90 天半衰期和 256 条窗口是默认工程取值。返回 `memory.references` 中权重最高的两条记录，便于追溯。`effective_trials` 是衰减后的权重和。

每次都与当前保留的最佳值比较，同时满足严格改进、最小增量、全部检查和预算才记为 `keep`，贡献 1。`discard` 与可归因的 `crash` 贡献 0。`inconclusive` 只进入日志。预测和未选项不会产生训练样本。

代码演进另有留出验收。训练中的 `keep` 可以更新当前最佳版本，只有最终通过留出验收的文件才会给后续排序提供正向样本。中间版本和未通过验收的改进可用 `resume` 或 CLI `export` 追溯。训练中实测的 `discard` 仍会参与校准。

用 `review` 查看最近 500 次未失效的尝试。只在事前已有可比历史且结果可判定的样本上，计算校准前后预测概率与实际 0 或 1 的均方误差（Brier 分数）。越低越好。样本数为 0 时返回 `null`。该指标只评价已尝试方案，不能证明未选方案更差，也无法排除选择偏差。若校准后变差，应复查分组、评测口径和过时经验。
