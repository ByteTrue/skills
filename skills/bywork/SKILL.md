---
name: bywork
description: "通用轻量工作流与防腐蚀笔记系统（不限于编码）。支持三层按需协同：推进多步或跨会话任务（clarify 边界与验收、锁定设计防漂移、检查点与 verify 关单）、沉淀与检索决策/红线/踩坑/外部前提，或执行只读调查、按需独立评审及加载调试、工程设计、实证、写作、UI 与需求深化经验包。Lightweight universal workflow & anti-rot memory system with on-demand packs for debugging, craft, empirical evidence, technical writing, UI contracts, and requirement sharpening."
---

# Bywork

Markdown 即唯一真相源：单文件 Python CLI 托管脚手架、状态流转、抗压缩 Relay Card 与防腐蚀校验，配合三层按需阅读保持低上下文开销。

## 1. 入口姿态路由（按意图单选，只读命中文件）

| 姿态 | 适用场景 | 执行路径 |
|---|---|---|
| **直办** | 目标清楚、低风险的单轮微调或单点问答 | 无关联活跃任务时直接完成并验证，零落盘 |
| **交付推进** | 多步开发、重构、长周期或恢复挂起任务 | 已知工单名直接执行 `<cli> status --work SLUG`，否则先执行 `<cli> status`（多单时按主题认领后再带 `--work SLUG`，归属不明先问用户），再读 [references/work.md](references/work.md) |
| **知识沉淀与检索** | 记录、同步或归档长期知识，或排查过往决策/回归 | 读 [references/notes.md](references/notes.md)；追溯过往先查 `.bywork/notes/{active,rejected}/`（跨项目查 `~/.bywork/notes/`），需过程证据再查 `.bywork/work/closed/` |
| **只读调查** | 询问“怎么工作的 / 为什么这样设计 / 影响范围” | 读 [references/investigate.md](references/investigate.md)；保持只读、零落盘 |
| **独立评审** | 仅用户明确要求 review / 评审 / 挑刺 diff 或方案时触发 | 读 [references/review.md](references/review.md)；只审指定范围、默认只审不改、零落盘 |

## 2. 按需经验包（命中再读，未命中不预读）

| 经验包 | 何时读取 |
|---|---|
| [debug.md](references/packs/debug.md) | 修 bug、排查异常、试修失败或基于同一前提连续碰壁 |
| [craft.md](references/packs/craft.md) | 架构与模块接口设计、控制新增复杂度、安全重构或编写行为测试 |
| [evidence.md](references/packs/evidence.md) | 上线影响面核验、性能定位与迭代调优、用一次性原型裁决技术分叉 |
| [writing.md](references/packs/writing.md) | 撰写或润色文档、RFC、README、PR 说明、长汇报与去 AI 腔 |
| [ui.md](references/packs/ui.md) | 界面布局、多状态交互或动态浮层空间契约 |
| [sharpen.md](references/packs/sharpen.md) | 开工前深化模糊或高风险需求、切分实验决策与人工决策、界定质量承诺 |

- **同级外部技能协同**：工作区或宿主已有专项外部技能（如前端、API 或平台专属技能）时，将其视为同级按需能力直接协同；直接应用方法，仅在解释关键取舍时自然点名。
- **跨压缩保留约束**：长任务启用了经验包或外部技能时，将其确立的具体约束（及续跑所需参考路径）写入 `brief.md` 的 `## Locked Decisions`，随 Relay Card 跨越压缩。

## 3. CLI 黑盒调用与完整签名

`<cli>` 为本 `SKILL.md` 同目录下的 `scripts/bywork.py`（直接用当前环境可用的 Python 如 `python` / `python3` / `uv run python` 调用；Windows 下前置 `PYTHONUTF8=1`）。**将 CLI 视为黑盒工具，直接按下列完整签名调用**（`work next` 支持单条组合如 `--stage 02 --to paused`，并自动回声最新 Relay Card）：

```text
init       [--global | --root DIR] [--ignore-work] [--print-anchor]
status     [--work SLUG] [--global | --root DIR] [--json]
work new   SLUG [--title T] [--stages S1,S2,...] [--global | --root DIR]
work next  SLUG [--to clarify|active|verify|paused|closed] [--stage 02|NAME]
                [--add-stage SLUG [--current-name S1]] [--global | --root DIR]
note new   active|open|rejected decision|boundary|lesson|context SLUG
           [--title T] [--summary S] [--tags a,b] [--reason R] [--audit-only] [--global | --root DIR]
note move  PATH active|rejected|open|archived [--reason R] [--superseded-by PATH] [--global | --root DIR]
verify     [--work SLUG] [--global | --root DIR] [--json]
```

## 4. 核心原则

- **Markdown 即真相源**：`work new` / `note new` 生成的模板已自带全部必填 `##` 标题，直接按模板用文件工具维护正文；流转、审计、归档封印与校验由 `<cli>` 完成。
- **开工先查事实**：动手或提问前先自查工作区与 `.bywork/notes/{active,rejected}/`（跨项目查 `~/.bywork/notes/`），再提出带推荐选项的关键取舍。
- **消费契约先探针**：涉及 API、Schema、持久化格式或下游消费者时，先按 [Work 工作流](references/work.md) 在 pristine consumer / 临时 fixture 上取得真实行为观察，再写 `Locked Decisions`；终验按 [Evidence 实证](references/packs/evidence.md) 复跑关键观察。CLI 不执行 Markdown 中记录的命令，结构校验不等于行为证明。
- **重要承诺即时落盘**：已拍板的边界与全局约定写入 `brief.md`；跨会话后续阶段的设计先行写入 `stages/NN-*.md` 的 `Locked Design`。
- **按节奏结算状态与笔记**：多步骤推进中按里程碑批量勾选 `- [x]`；途中有新关键取舍/红线/踩坑时，向用户一句话确认后跑 `note new --audit-only` 并落盘，或先记入 `## Checkpoint` 并在本阶段收口结算。
- **单次校验并信任结果**：推进或收口单个工单时跑 `<cli> verify --work SLUG`，通过即可继续；期间若新增、编辑或移动了笔记，再跑一次无参 `<cli> verify` 确认笔记与归档封印。全部 `Acceptance` 验证通过并获用户确认后，执行 `work next SLUG --to closed`。
