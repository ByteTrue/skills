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
2. **接口/Schema/消费者敏感任务先探针**：在写 `Locked Decisions` 前，对 pristine consumer 或临时 fixture 运行真实探针，在 `Checkpoint` 记录命令与精确观察；适用时核对 public signature/call shape、真实输入 headers/representative rows、consumer round-trip 的精确 top-level keys/value types。只读源码不算行为观察。
   - **保守兼容**：保持既有接口/格式意味着不向既有持久化对象添加 envelope/reserved keys、不拒绝既有 columns、不改签名，除非一手来源证据明确允许；“旧文件仍可读”或迁移旧文件不等于保持既有 shape。
   - 已确认约束写入 `Boundaries` / `Acceptance`；内部实现选择仍由作者决定。若外部可见契约经检查和探测仍未决，且没有可保留既有行为的实现，停留 clarify 并询问用户，不伪造进展。
3. **一轮对齐关键决策**：把需要拍板的选择（目标边界、验收标准、高代价取舍）列出并给出推荐答案，取得用户确认。通用“继续”不构成对某个开放产品决策的批准，绝不编造用户回答或确认。
4. **分清「锁定设计」与「展开步骤」**：
   - 将全局边界与不变约定以扁平短要点（每条 1 句，最多约 6–8 条）写入 `brief.md` 的 `## Boundaries` 与 `## Locked Decisions`，使 Relay Card 完整回声；启用了 `packs/*.md` 或外部专项技能时，把确立的具体约束与续跑参考路径同样凝练写入 `## Locked Decisions`。
   - 多阶段任务中，**把已经商定的未来各阶段方案与被否路线，当场写入对应 `stages/NN-*.md` 的 `## Locked Design` 与 `## Exit Criteria`**；具体可执行 `## Steps` 只为当前活跃阶段展开。
5. 确认就绪后运行 `<cli> work next SLUG --to active`。

## 3. 执行与防漂移（Active）

- **里程碑式批量同步**：严格按 `Boundaries`、`Locked Decisions` 与当前阶段 `Locked Design` 连续推进核心交付，在阶段里程碑或收口前集中用文件工具勾选 `- [x]` 并更新 `## Checkpoint`。
- **Checkpoint 只记增量与指针**：`## Checkpoint` 仅记录独立于源码与 Git 历史的增量事实（新发现约束、未决风险、待结算笔记候选），每条附精确指针（`file:line`、相对路径链接或可运行命令）。
- **遇变显式转向**：既定前提失效或需要调整锁定决策时，暂停说明分歧与新推荐方案，获确认后同步更新 `brief.md` / `stages/` 与关联笔记。
- **中途洞察处理**：途中出现值得沉淀的决策、红线或踩坑时，用 1 句话总结要点与分类向用户确认后按 [notes.md](notes.md) 落盘，或先记入当前 `## Checkpoint` 并在本阶段收口结算。
- **阶段检查点与切换**：当前阶段 `## Steps` 全部完成且 `## Checkpoint` 更新完毕后，按 `## Exit Criteria` 核验达标（涉及跨模块契约或高风险阶段先按 `## 4` 规则完成只读核验），再执行：
  `<cli> work next SLUG --stage NEXT`（需同时挂起交接时单条执行 `<cli> work next SLUG --stage NEXT --to paused`）
  CLI 会校验前序、标记旧阶段 `done`、自动同步 `brief.md` 中 `## Stage Roadmap` 的阶段勾选框（`work next --stage` 与 `work next --to closed` 均会自动同步），激活下一阶段（允许新阶段 `## Steps` 保持未展开直至开工）并直接回声最新 Relay Card。
- **挂起与跨会话续接**：阶段中途挂起前补全 `## Checkpoint` 再执行 `<cli> work next SLUG --to paused`；新会话首动作为 `<cli> status`（多单仓库带 `--work SLUG`）。

## 4. 验收与关单（Verify -> Closed）

1. 最后一步勾选完毕后，运行 `<cli> work next SLUG --to verify`。
2. **分层只读核验（按风险与跨度选择）**：
   - **直办或简单单阶段**：直接对照 `brief.md` 的 `## Acceptance` 执行真实可观察命令并读取输出，无需额外核验角色。
   - **多阶段（阶段门禁或终验）及高风险多文件改动**（如资金、权限、数据迁移或跨模块契约）：启用干净上下文的只读 Verifier（优雅降级）。若宿主支持子代理，派发只读子代理进行独立核验，仅传入客观输入：契约（Relay Card、`brief.md` 的 `Boundaries` / `Locked Decisions` / `Acceptance` 或阶段 `## Exit Criteria`）、实际 diff 与真实命令输出（剥离实现过程自述）。核验方只读只报，仅输出逐项判定与问题清单；发现问题后由执行方修复并重新核验。宿主不支持子代理时，在当前会话切回纯粹的「契约 + 实际 diff + 命令输出」只读对照核验一遍，并明确披露缺少独立 reviewer；这不是跳过核验或证明语义正确的理由。
   - **消费者契约复验**：依赖作者测试前，对最终实现重复 clarify 选定的 pristine consumer 探针并记录精确输出；作者测试仅作支持证据。
3. 清点 `## Checkpoint` 候选与 `notes/open/`，将长期有价值者按 [notes.md](notes.md) 结算，执行 `<cli> verify --work SLUG` 确认本单通过（不会被同仓其他进行中工单阻塞）；期间若修改或移动过笔记，再补跑一次无参 `<cli> verify`。
4. 向用户汇报交付结果、各条 `## Acceptance` 的实证输出与已结算/建议沉淀的笔记：每条验收标准须配对真实命令与输出证据，未实际运行的条目明确标注**「未实测」**并写明原因或复现命令。获用户明确同意后，执行 `<cli> work next SLUG --to closed` 迁入 `work/closed/`。
