<!-- prettier-ignore -->
<div align="center">

# bywork

*轻量级通用工作流与防腐蚀长期记忆 Agent Skill（不限于编码）*

[![Agent Skills](https://img.shields.io/badge/Agent_Skills-Compatible-00a3ee?style=flat-square)](skills/bywork/SKILL.md)
[![Python >=3.9](https://img.shields.io/badge/Python-%3E%3D3.9-3776AB?style=flat-square&logo=python&logoColor=white)](skills/bywork/scripts/bywork.py)
![Zero Dependencies](https://img.shields.io/badge/Dependencies-zero-3c873a?style=flat-square)
[![npx skills](https://img.shields.io/badge/npx_skills-ByteTrue%2Fbywork-181717?style=flat-square&logo=npm&logoColor=white)](#安装)
[![GitHub Stars](https://img.shields.io/github/stars/ByteTrue/bywork?style=flat-square&logo=github&label=Stars)](https://github.com/ByteTrue/bywork/stargazers)

⭐ 如果这个项目对你有帮助，欢迎在 GitHub 点个 Star！

[核心特性](#核心特性) • [安装](#安装) • [三层结构](#三层按需结构) • [存储布局](#存储布局) • [CLI 参考](#cli-参考) • [验证与基准](#验证与基准)

</div>

**bywork** 以结构化 Markdown 为唯一真相源，配合单文件零依赖 Python CLI 托管脚手架、状态流转、抗压缩 **Relay Card** 回声与防腐蚀校验。它通过「薄总控 + 正交姿态 + 按需经验包」三层渐进披露，让简单任务零落盘直办，只把上下文预算留给跨阶段、跨会话的复杂任务。

> [!NOTE]
> 运行 CLI 仅需 **Python 3.9+ 标准库**，零第三方依赖（支持 `python` / `python3` / `uv run python`）。在 Windows 环境下建议前置 `PYTHONUTF8=1`（PowerShell：`$env:PYTHONUTF8="1"`）以保证中文 Markdown 读写一致。

## 核心特性

- **跨压缩与跨会话防漂移**：多阶段长任务预先锁定远期 `Locked Design` 与 `Exit Criteria`，只为当前阶段展开 `Steps`；每次 `status` / `work next` 按当前状态自适应回声 **Relay Card**（≤42 行，含 1 行 `Goal`、边界、`Stage Exit Criteria`，并在 `clarify` / `verify` 阶段投影 `Acceptance`），上下文压缩后无需翻遍全仓即可对齐边界与硬约束。
- **多任务同仓隔离**：同仓存在多个活跃工单时，`status` 默认输出紧凑认领清单，通过 `status --work <slug>` 与 `verify --work <slug>` 按工单隔离运行，避免被同仓其他进行中工单阻塞。
- **防腐蚀长期记忆**：只记录无法从当前代码或 Git 历史推导的知识（`decision`、`boundary`、`lesson`、`context`）；写前自动做词元重叠审计（`--audit-only`），废弃笔记由 `note move ... archived` 写入 SHA-256 封印清单防篡改。
- **按复杂度自适应开销**：目标清晰、低风险的单轮改动直接完成并验证、零落盘；只有命中对应姿态或垂直问题时才按需加载下层指南与经验包。

## 安装

最快捷的方式是通过 [`npx skills`](https://skills.sh/) 安装；如需本地开发或自举调试，可展开下方的手动链接方式。

<details open>
<summary><h3>使用 npx skills（推荐）</h3></summary>

支持 Claude Code、Cursor、Codex、OpenCode、Antigravity 等兼容 Agent Skills 规范的宿主：

```bash
# 安装到当前项目（交互式选择目标 Agent）
npx skills add ByteTrue/bywork

# 全局安装到用户级技能目录（如 ~/.agents/skills/）
npx skills add ByteTrue/bywork -g

# 仅针对指定 Agent 非交互安装（示例：Claude Code）
npx skills add ByteTrue/bywork -a claude-code -y

# 安装前先预览仓库内包含的技能列表
npx skills add ByteTrue/bywork --list
```

</details>

<details>
<summary><h3>手动安装 / 本地开发链接</h3></summary>

克隆本仓库后，将 `skills/bywork` 复制或软链接到宿主的技能目录（例如 `~/.agents/skills/bywork`）：

```bash
git clone https://github.com/ByteTrue/bywork.git
ln -s "$(pwd)/bywork/skills/bywork" ~/.agents/skills/bywork
```

Windows PowerShell（无需管理员权限，使用 Directory Junction）：

```powershell
git clone https://github.com/ByteTrue/bywork.git
New-Item -ItemType Junction -Path "$HOME\.agents\skills\bywork" -Target "$(Resolve-Path .\bywork\skills\bywork)"
```

如需在团队仓库的 `AGENTS.md` / `CLAUDE.md` 中添加 3 行极简引导锚点，可运行：

```bash
python skills/bywork/scripts/bywork.py init --print-anchor
```

</details>

## 三层按需结构

Agent 启动时只需读取薄入口 [SKILL.md](skills/bywork/SKILL.md)（意图路由表 + 黑盒 CLI 签名 + 核心原则），下层文件仅在意图命中时按需加载：

| 层级 | 文件 | 职责与触发时机 |
|---|---|---|
| **Layer 1：薄路由总控** | [SKILL.md](skills/bywork/SKILL.md) | 入口意图单选、7 条完整 CLI 签名、跨压缩约束保留规则 |
| **Layer 2：4+1 正交姿态** | **直办**（无需读文件） | 目标清晰、低风险的单轮微调或问答，直接完成并验证，零落盘 |
| | [references/work.md](skills/bywork/references/work.md) | 多步开发、重构或跨会话长任务：三档强度、`clarify → active → verify → closed` 规约、分层只读核验与实证关单 |
| | [references/notes.md](skills/bywork/references/notes.md) | 长期知识分类、写前重叠审计、同题原地同步与单向归档封印 |
| | [references/investigate.md](skills/bywork/references/investigate.md) | 只读因果链路追踪、设计溯源与可选只读子代理协同 |
| | [references/review.md](skills/bywork/references/review.md) | 仅用户显式要求 review 时触发：有界范围、证据分级、默认只审不改 |
| **Layer 3：按需经验包** | [packs/debug.md](skills/bywork/references/packs/debug.md) | 排障快路径、根因外推、同一前提连续 2 次失败强制推翻与 4 级根治梯子 |
| | [packs/craft.md](skills/bywork/references/packs/craft.md) | 5 级「从不新增开始」梯子、模块深度与删除测试、纯重构行为锚定 |
| | [packs/evidence.md](skills/bywork/references/packs/evidence.md) | 实证铁律、5 级影响面核验、性能 7 步口诀、指标爬坡与一次性原型 |
| | [packs/writing.md](skills/bywork/references/packs/writing.md) | Diátaxis 四象限、清晰度规则与去 AI 腔清单 |
| | [packs/ui.md](skills/bywork/references/packs/ui.md) | ASCII/Mermaid 视觉契约、动态浮层空间边界与真机动态态验收 |
| | [packs/sharpen.md](skills/bywork/references/packs/sharpen.md) | 需求深化四问、实验/人工决策切分、Security 与 Safety 分离的质量承诺 |

> [!TIP]
> 当工作区或宿主已安装其他专项技能（如特定前端框架、云平台或 API 技能）时，`bywork` 将其视为同级能力直接协同；长任务中确立的约束可写入 `brief.md` 的 `## Locked Decisions`，随 Relay Card 跨越压缩。

## 存储布局

在项目中使用时，CLI 会在仓库根目录按需创建 `.bywork/`；跨项目通用规则与个人偏好可通过 `--global` 存入 `~/.bywork/`（支持环境变量 `BYWORK_GLOBAL_DIR` 覆盖，或用 `--root DIR` 指定任意仓外目录）：

```text
.bywork/
├── .gitignore                   # 使用 init --ignore-work 时生成，忽略临时 work/
├── work/
│   ├── <slug>/
│   │   ├── brief.md             # 目标、边界、锁定决策、验收标准与进度
│   │   └── stages/              # 多阶段任务专属：01-*.md, 02-*.md ...
│   └── closed/                  # 获用户确认关单后迁入的历史工单
└── notes/
    ├── active/                  # 现行生效：{decision,boundary,lesson,context}/
    ├── open/                    # 待拍板候选
    ├── rejected/                # 已否决路线（必填 reason，防重踩）
    └── archived/                # 单向冻结历史 + manifest.json (SHA-256 封印)
```

> [!TIP]
> 团队协作仓库建议运行 `init --ignore-work`：将 `.bywork/notes/` 纳入 Git 共享团队决策与红线，同时让进行中的临时 `.bywork/work/` 留在本地不污染提交历史。

## CLI 参考

下列示例使用 `uv run python`，也可直接替换为当前环境的 `python` 或 `python3`（通过 `npx skills` 安装后，将脚本路径替换为对应技能目录中的 `scripts/bywork.py`）：

```bash
# 1. 初始化存储（推荐加 --ignore-work 仅提交 notes/）
uv run python skills/bywork/scripts/bywork.py init --ignore-work

# 2. 查看状态：单工单直接输出 Relay Card；多工单输出紧凑认领清单
uv run python skills/bywork/scripts/bywork.py status
uv run python skills/bywork/scripts/bywork.py status --work <slug>   # 只查看单个工单（--all 可展开全部）

# 3. 创建与推进任务（单阶段 / 多阶段 / 途中升级）
uv run python skills/bywork/scripts/bywork.py work new my-task
uv run python skills/bywork/scripts/bywork.py work new big-task --stages research,implement,verify
uv run python skills/bywork/scripts/bywork.py work next big-task --stage 02 --to paused
uv run python skills/bywork/scripts/bywork.py work next my-task --add-stage rollout

# 4. 防腐蚀笔记：先审计重叠，再创建或流转归档
uv run python skills/bywork/scripts/bywork.py note new active decision use-sqlite \
  --summary "本地索引沿用 SQLite" --tags db,local --audit-only
uv run python skills/bywork/scripts/bywork.py note new active decision use-sqlite \
  --summary "本地索引沿用 SQLite" --tags db,local
uv run python skills/bywork/scripts/bywork.py note move <old-note-path> archived --superseded-by <new-note-path>

# 5. 跨项目全局笔记（~/.bywork/）
uv run python skills/bywork/scripts/bywork.py note new --global active context global-prefs \
  --summary "跨项目长期偏好"

# 6. 结构、链接与归档封印校验
uv run python skills/bywork/scripts/bywork.py verify --work <slug>   # 单工单隔离校验
uv run python skills/bywork/scripts/bywork.py verify                 # 全仓校验
```

## 验证与基准

```text
bywork/
├── skills/bywork/               # 可分发的 Agent Skill 本体（SKILL.md + references/ + scripts/bywork.py）
├── tests/
│   └── test_bywork_cli.py       # CLI 单元测试与多会话 / Relay Card 回归测试集
├── evals/
│   ├── evals.json               # 评测场景定义
│   └── run_pi_bench.py          # 基于 pi CLI 的可复现 A/B 基准脚本
└── .bywork/                     # 本仓自举存储（含测评方法论与提示词防踩坑笔记）
```

### 单元测试

```powershell
$env:PYTHONUTF8="1"
uv run python -m unittest discover -s tests -v
```

### `pi` 真实环境 A/B 基准

[evals/run_pi_bench.py](evals/run_pi_bench.py) 会在隔离临时目录与独立 `BYWORK_GLOBAL_DIR` 中对比有无 `bywork` 的真实表现，支持 `--only` 按场景定向复测：

```powershell
$env:PYTHONUTF8="1"
uv run python evals/run_pi_bench.py --thinking high
uv run python evals/run_pi_bench.py --only P04,P08,P10 --thinking high --p10-timeout 480
```
