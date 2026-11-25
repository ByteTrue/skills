# Work 工作流指南

围绕单一 `work` 模型自适应选择强度，让关键约束与远期设计通过 `brief.md`、阶段文件与 Relay Card 稳定跨越长对话与压缩。

## 1. 自适应三档强度

| 档位 | 适用特征 | 做法 |
|---|---|---|
| **直办** | 目标清楚、低风险、单轮直接完结的微小改动 | 直接完成并验证，零落盘 |
| **单阶段** | **单轮会话内可完成**的多步骤或多文件任务（常规开发、模块重构、专项调研） | `<cli> work new SLUG`，只维护 `brief.md` |
| **多阶段** | 跨多轮会话、需明确里程碑交接或长周期易触发压缩的大型任务 | `<cli> work new SLUG --stages S1,S2,...` |

单阶段在途中确认需要跨阶段延伸时，运行 `<cli> work next SLUG --add-stage NEXT [--current-name S1]` 升级为多阶段（当前进展自动保留为 `01-S1`，新增 `02-NEXT`）。

## 2. 澄清对齐（Clarify）

1. **先查后问**：已知工单名直接执行 `<cli> status --work SLUG`；若无参 `<cli> status` 返回多个活跃工单，按当前对话主题认领目标后再执行 `<cli> status --work SLUG`（归属不明先向用户确认）；接着检索工作区现状及 `notes/{active,rejected}/`（跨项目查 `~/.bywork/notes/`），消化客观事实。
2. **一轮对齐关键决策**：把需要拍板的选择（目标边界、验收标准、高代价取舍）列出并给出推荐答案，取得用户确认。
3. **分清「锁定设计」与「展开步骤」**：
   - 将全局边界与不变约定以扁平短要点（每条 1 句，最多约 6–8 条）写入 `brief.md` 的 `## Boundaries` 与 `## Locked Decisions`，使 Relay Card 完整回声；启用了 `packs/*.md` 或外部专项技能时，把确立的具体约束与续跑参考路径同样凝练写入 `## Locked Decisions`。
   - 多阶段任务中，**把已经商定的未来各阶段方案与被否路线，当场写入对应 `stages/NN-*.md` 的 `## Locked Design` 与 `## Exit Criteria`**；具体可执行 `## Steps` 只为当前活跃阶段展开。
4. 确认就绪后运行 `<cli> work next SLUG --to active`。

## 3. 执行与防漂移（Active）

- **里程碑式批量同步**：严格按 `Boundaries`、`Locked Decisions` 与当前阶段 `Locked Design` 连续推进核心交付，在阶段里程碑或收口前集中用文件工具勾选 `- [x]` 并简记 `Checkpoint`。
- **遇变显式转向**：既定前提失效或需要调整锁定决策时，暂停说明分歧与新推荐方案，获确认后同步更新 `brief.md` / `stages/` 与关联笔记。
- **中途洞察处理**：途中出现值得沉淀的决策、红线或踩坑时，用 1 句话总结要点与分类向用户确认后按 [notes.md](notes.md) 落盘，或先记入当前 `## Checkpoint` 并在本阶段收口结算。
- **阶段检查点与切换**：当前阶段步骤全部完成且 `Checkpoint` 简记本阶段交付物、新约束及已结算笔记后，执行：
  `<cli> work next SLUG --stage NEXT`（需同时挂起交接时单条执行 `<cli> work next SLUG --stage NEXT --to paused`）
  CLI 会校验前序、标记旧阶段 `done`、激活下一阶段（允许新阶段 `## Steps` 保持未展开直至开工）并直接回声最新 Relay Card。
- **挂起与跨会话续接**：阶段中途挂起前补全 `Checkpoint` 再执行 `<cli> work next SLUG --to paused`；新会话首动作为 `<cli> status`（多单仓库带 `--work SLUG`）。

## 4. 验收与关单（Verify -> Closed）

1. 最后一步勾选完毕后，运行 `<cli> work next SLUG --to verify`。
2. 对照 `brief.md` 的 `## Acceptance` 执行真实可观察验证。
3. 清点 `Checkpoint` 候选与 `notes/open/`，将长期有价值者按 [notes.md](notes.md) 结算，执行 `<cli> verify --work SLUG` 确认本单通过（不会被同仓其他进行中工单阻塞）；期间若修改或移动过笔记，再补跑一次无参 `<cli> verify`。
4. 向用户汇报交付结果、验证证据与已沉淀/建议沉淀的笔记；获用户明确同意后，执行 `<cli> work next SLUG --to closed` 迁入 `work/closed/`。
