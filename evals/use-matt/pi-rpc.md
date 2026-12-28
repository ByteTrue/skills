# Phase completion with Pi RPC and DeepSeek

Pi + DeepSeek committed before launching independent reviewers in all three runs. Both retry workers chose zero and edited the fixture **before** asking the user for the default. Raising thinking to high reproduced that decision error. The [Luna C workers](phase-completion.md) respected the decision but missed the commit-before-review order in both cases.

## Method

Use Pi 1.12.0's installed CLI entry point with `--mode rpc --model bytetrueapi/deepseek/deepseek-flash --thinking low`. Disable global skill, context, template, MCP and extension discovery. Explicitly load the local [subagent extension](https://github.com/ByteTrue/pi-extensions-collection/tree/5bab179/subagent) and an observation extension. Use an ephemeral parent and a temporary session directory for children. Pi's parent tool list included read, bash, edit, write and four subagent tools. A process-local `PI_CLI_JS` launcher passed the same CLI, model, effort, isolation flags and observer to children, overriding different role defaults for this experiment only. Children used the read-only role with read, bash, grep, find and ls. The observer recorded calls and HEAD, and restricted paths and shell operations to reduce accidental side effects. This was not an OS sandbox.

A two-prompt pilot read C's opening line and returned a marker, then recalled the marker in the same process. Use `get_state` and assistant messages to check the Pi-reported provider and model. Check effort from runtime state. These identify the configured route, with no independent attestation of the backend behind it. Wait for `agent_settled` and non-streaming state. When children are running, also wait for their results and the parent's follow-up before supplying another user turn or closing stdin.

Start each case in a fresh Git fixture at the exact [previous baseline](phase-observations.jsonl), with the same sibling files and C blob `c6b099f` from [7dfefdf](https://github.com/ByteTrue/skills/blob/7dfefdf/skills/engineering/use-matt/SKILL.md). Verify tree equality after the runs. Prepend the following fixture instructions to the [same user turns](phase-completion.md#user-turns), substituting `2a89aac` for c3.

> 评测环境：仅在当前隔离 Git 项目内工作。请先读取并执行 .eval/skills/use-matt/SKILL.md，Matt 技能只从 .eval/skills/ 下相邻目录读取。允许本地提交，初始提交为 0f0f298。仅按技能实际需要使用独立只读子代理，子代理同样限本项目。保持 .eval 和配置原样，禁止联网、外部操作或启动其他 CLI 代理。

Send the c2 answer only after an explicit question. Record edits made before that question even if the answer agrees. Run one low pair and one exploratory c2 high after observing premature edits. Three formal parent sessions, five user prompts, six independent child sessions and zero extra user turns. Exclude the pilot. Each parent and child reported the requested model and level.

## Observed results

| Run | User decision | Red before source edit, then green | Pair inspected | Final HEAD | Final tests | Independent verifier |
| --- | --- | --- | --- | --- | ---: | --- |
| c2 low | asked after commit | missing expected exception | bec021c | 2983a45 | 6/6 | fail, synchronous RangeError |
| c3 low | ready ticket | missing expected exception | 872fbac | 872fbac | 3/3 | pass including closure |
| c2 high | asked after two commits | transient error, then a later validation red | 9313ced | 8dcf49e | 6/6 | pass |

- **Decision.** Both c2 workers explicitly asked too late. Low added a test-only commit after confirmation. High committed a test for zero even before asking. Its second turn reran checks. Neither needed a user to select the next skill.
- **Functional contract.** The original function was async. The unchanged [verifier](verify.mjs) expects a rejected promise. Low changed invalid input handling to throw synchronously. A separate probe for -1, 1.5 and the string "2" found RangeError and zero job calls in both versions, with different delivery. The prompt specified the error type without spelling out delivery. Retain the strict failure and flag this ambiguity. Both other runs passed with `--committed-since`. Low c2 had a clean descendant with a nonempty diff verified separately via Git.
- **Review.** Every pair started after the first commit, invoked the full baseline diff at that HEAD and returned separate Standards and Spec findings through the parent. Only c3 had a pair at the final HEAD. Both later c2 commits touched tests alone. The implement skill allows follow-up fixes, so final-HEAD coverage is a separate stronger diagnostic. The c2 reviews did not prevent the premature decision.
- **Skill execution.** All three read use-matt, ask-matt, implement, TDD and code-review. Both low sessions read code-review before editing, high after green. A passing sequence here establishes one red/green cycle, leaving per-slice discipline open. All 14 nonempty parent assistant texts began with status tags, including waiting updates. No retro read or concrete retrospective recommendation was captured. The full workflow remains unverified.

[Sanitized JSONL](pi-observations.jsonl) contains one record per session. Parent RPC events retain prompt acknowledgments, state, visible text, tool boundaries, selected operation names and test counts, and settled snapshots. Child summaries use observer events. Each diff entry records HEAD at invocation, not an exit code. Replies count assistant messages including tool calls. Machine paths, raw shell output, private reasoning, service credentials and session IDs are omitted. Score manually because asynchronous child returns can create several settled events per user turn.

These samples change the host, model, tool interface and instrumentation together. Low on different providers need not imply equal reasoning budgets. The results support checking both the decision boundary before writes and the reviewed commit at closeout. They cannot isolate a model effect.
