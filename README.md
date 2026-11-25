# bywork

`bywork` 是一个轻量级通用工作流与防腐蚀长期记忆 Skill，采用「薄总控 + 正交姿态 + 按需经验包」三层渐进披露结构，在低上下文开销下防漂移、防腐蚀。

核心理念：
- **三层按需协同**：[SKILL.md](skills/bywork/SKILL.md) 保持薄入口与完整 CLI 黑盒签名；`references/` 承载 **4+1 正交姿态**（直办、交付推进、知识沉淀、只读调查、按需独立评审）；`references/packs/` 承载 6 个懒加载经验包（Debug、工程设计、实证、写作、UI 契约、需求深化与质量承诺），未命中不预读，跨压缩约束写入 `brief.md` 的 `## Locked Decisions`。
- **Markdown 即唯一真相源**：任务书（`brief.md`）、阶段设计与防腐蚀笔记以结构化 Markdown 落盘，方便人类与任意模型直接阅读检索。
- **黑盒 Python CLI 与多会话隔离**：单文件零第三方依赖的 [bywork.py](skills/bywork/scripts/bywork.py) 托管脚手架、阶段流转、抗压缩 **Relay Card** 回声、写前重叠审计（`--audit-only`）、SHA-256 归档封印与校验；同仓存在多个活跃工单时，`status` 默认输出紧凑清单避免串单，并通过 `status --work <slug>` 与 `verify --work <slug>` 按工单隔离运行。
- **自适应三档强度**：单轮微调直接办结（零落盘）；单轮可完结的多步任务使用单阶段（`brief.md`）；跨会话长任务拆分为多阶段（`--stages`），未来阶段先锁定 `Locked Design` 与 `Exit Criteria`，待激活时再展开 `Steps`。
- **只记现场无法推导的知识**：集中沉淀关键取舍（`decision`）、硬边界（`boundary`）、踩坑护栏（`lesson`）与外部前提（`context`），支持原地合并同类新否定备选与单向归档封印（`archived/manifest.json`）。

## 目录结构

```text
skills/bywork/
├── SKILL.md                      # Layer 1: 薄路由总控、CLI 黑盒签名与核心原则
├── references/
│   ├── work.md                   # Layer 2: 三档交付流与 Clarify/Active/Verify 规约
│   ├── notes.md                  # Layer 2: 防腐蚀记忆分类、写前审计与合并准则
│   ├── investigate.md            # Layer 2: 只读因果调查与可选只读子代理协同
│   ├── review.md                 # Layer 2: 按需独立评审、有界范围与证据分级
│   └── packs/                    # Layer 3: 按需惰性加载的垂直经验包
│       ├── debug.md              #   排障快路径/升级、根因外推与 4 级根治梯子
│       ├── craft.md              #   5 级最小化、模块深度、删除测试、领域建模与安全重构
│       ├── evidence.md           #   实证铁律、5 级影响面核验、性能口诀与一次性原型
│       ├── writing.md            #   Diátaxis 四象限、清晰度规则与去 AI 腔清单
│       ├── ui.md                 #   ASCII/Mermaid 视觉契约、动态浮层边界与动态态验收
│       └── sharpen.md            #   需求深化四问、实验/人工决策切分与质量承诺
└── scripts/
    └── bywork.py                 # Python 3.9+ 标准库 CLI（init/status/work/note/verify）
tests/
└── test_bywork_cli.py            # CLI 单元测试与 v3/v4 回归测试集
evals/
├── evals.json                    # 评测场景定义
└── run_pi_bench.py               # pi + DeepSeek 真实环境 A/B 基准脚本
```

## 快速命令

```bash
# 查看当前存储：单活跃工单输出完整 Relay Card；多活跃工单输出紧凑认领清单
uv run python skills/bywork/scripts/bywork.py status

# 按主题认领并只查看单个活跃工单（或用 --all 展开全部）
uv run python skills/bywork/scripts/bywork.py status --work <slug>

# 单阶段或跨会话多阶段任务
uv run python skills/bywork/scripts/bywork.py work new my-task
uv run python skills/bywork/scripts/bywork.py work new big-task --stages research,implement,verify

# 阶段切换或一步切阶段并挂起交接（允许下一阶段 Steps 暂不展开）
uv run python skills/bywork/scripts/bywork.py work next big-task --stage 02 --to paused

# 升级单阶段 -> 多阶段（原工作保留为 01-initial）
uv run python skills/bywork/scripts/bywork.py work next my-task --add-stage rollout

# 写前重叠审计与创建笔记
uv run python skills/bywork/scripts/bywork.py note new active decision use-sqlite --summary "Use SQLite" --tags db,local --audit-only
uv run python skills/bywork/scripts/bywork.py note new active decision use-sqlite --summary "Use SQLite" --tags db,local

# 按工单隔离校验（不被同仓进行中邻居阻塞）或全量校验
uv run python skills/bywork/scripts/bywork.py verify --work <slug>
uv run python skills/bywork/scripts/bywork.py verify

# 全局笔记（存储于 ~/.bywork/，支持 BYWORK_GLOBAL_DIR 覆盖或 --root DIR 指定仓外路径）
uv run python skills/bywork/scripts/bywork.py note new --global active context global-prefs --summary "跨项目长期偏好"

# 运行 pi 真实环境 A/B 评测（支持 --only P04,P10 定向复测）
uv run python evals/run_pi_bench.py --thinking high
```

## 运行测试

```powershell
$env:PYTHONUTF8="1"
uv run python -m unittest discover -s tests -v
```
