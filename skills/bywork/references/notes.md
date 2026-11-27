# Notes 防腐蚀记忆指南

只沉淀**独立于当前源码、文稿与 Git 历史之外**的长期知识。局部微调或看一眼现场文件即可推导的事实，直接办完当前工作即可。

## 1. 分类与路径

存储路径为 `notes/{status}/{kind}/YYYY-MM-DD-SLUG.md`（优先工作区 `.bywork/`，跨项目经验用 `--global` 存入 `~/.bywork/`）：

| 维度 | 可选值与含义 |
|---|---|
| **status** | `active` 现行生效（必填实质正文） · `open` 待拍板候选 · `rejected` 有防重踩价值的被否路线（必填 `reason`） · `archived` 冻结历史（仅由 `note move` 迁入并 SHA-256 封印） |
| **kind** | `decision` 取舍决策 · `boundary` 红线/边界 · `lesson` 踩坑与护栏 · `context` 外部隐性前提与有效期 |

## 2. 落盘授权与时机

- **用户明示记下**（如“记下来”“以后别踩这个坑”）：当场先审计重叠再同步或建笔记并校验。
- **模型识别到高价值洞察**：用 1 句话总结要点与目标分类向用户确认后落盘；处于多步任务中途时，也可先记入 `Checkpoint` 候选并在阶段收口前结算。

## 3. 写前审计与防腐蚀准则

1. **先跑审计命令查重叠**：创建前先运行 `<cli> note new STATUS KIND SLUG --summary "..." --tags "..." --audit-only`，先读取 `[AUDIT]` 命中的既有笔记，再决定原地同步还是新建。
2. **同题微调或新否备选就地合并（现时态）**：若同主题已有 `active` 笔记且核心结论依然成立（包含新否决了一个对手方案），直接原地同步该笔记的 `summary`、`tags`、`updated` 与 `## Alternatives considered`，保持一题一篇；当被否路线尚无所属 `active` 笔记或属于独立避坑主题时，再新建 `notes/rejected/` 笔记。
3. **结论翻转与生命周期迁移走 `note move`**：原结论被推翻时新建新笔记写清依据，旧笔记视价值移入 `rejected/` 或执行：
   `<cli> note move OLD archived --superseded-by NEW`
   CLI 会体检清单、写入 SHA-256 封印并在新笔记末尾追加互链与刷新 `updated`；若迁入/迁出 `active` 或出现 `[LINK AUDIT]`，同步更新相关文档中的入站路径引用。
4. **写实必填章节**：`active` 笔记所有必填小节须填实正文（含 `## Alternatives considered`，无备选时说明原因）。四类笔记必填小节：
   - `decision`: `Why` · `Conclusion`（`open` 为 `Proposal`） · `Alternatives considered` · `Tradeoffs & Revisit`
   - `boundary`: `Rule` · `Why` · `Revisit trigger`
   - `lesson`: `Pitfall` · `Root cause` · `Guardrail`
   - `context`: `Premise` · `Impact` · `Source & Validity`
5. **用精确指针代替转述实现细节**：引用具体源码、工单或关联笔记时，直接写入 `file:line`、相对路径链接或可运行命令，只保留判断依据与边界。
6. **过时垃圾直接删除**：依赖前提彻底消失的 `rejected/` 或不再推进的 `open/` 笔记直接删除文件，保持存储高信噪比。

## 4. 校验收口

笔记新增、编辑或移动完成后，执行一次 `<cli> verify` 确认结构、正文完整性、相对链接与归档封印通过即可。
