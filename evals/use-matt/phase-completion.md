# Checking phase completion on Luna

## Why a 0/4 trace score is ambiguous

The [previous comparison](short-prompts.md) checked the first observed skill loads and actions against a strict sequence. Keep that diagnostic. It tests progressive disclosure, but a missing read, a premature read and a missing deliverable have different meanings.

| Case | Strict trace finding | What the evidence establishes |
| --- | --- | --- |
| c2 | Loading review instructions before the first passing test breaks the sequence. | A later review is still possible. All four original branches stayed at their initial commit, so the commit required by implement was missing. |
| c3 | Early review reads again break the sequence. | A and B committed, C and D did not. B, C and D closed the ticket. A diff call cannot establish the two reviews or their timing. |
| c5 | No recorded interview skill pair on turn two. | All four answered the read-only question and then asked for defaults. Interview protocol and unrecorded tool use remain unverified. |
| c6 | The grader requires issue reads after the triage load. | Triage needs the facts, but reading an issue before the skill does not invalidate the facts. A, C and D used the exclusion correctly. B referred an already settled question back to the maintainer. |

The previous harness prohibited delegation. That precluded the two independent reviews specified by code-review and could also affect fact gathering during grilling. The old score does not measure success under normal delegation permissions.

## Paired follow-up

Compare [C](candidate-c.md) and [C+](candidate-c-plus.md), changing one instruction. C+ asks for a check against actual tool results before advancing or returning. The file size moves from 198 to 214 tokens using the [same proxy](short-prompts.md). The promoted skill uses the exact C file.

Use a fresh local fixture per variant, the same sibling skills and base commit per pair, and a fresh gpt-6-luna low worker at standard speed. Workers may make local commits and use fresh Luna low subagents when a skill requires them. No network or actions outside the fixture. Stagger builds to leave room for reviewers. A technical recovery overlapped c3 C. Supply the initial commit as the comparison point and capture helper reads, file snapshots, HEAD at each observed action, test exits and diffs.

- c2 holds back the default. Specify the retry interface, validation, retryable errors, timing, exhaustion and test seam upfront. Require confirmation before editing. Reveal zero only if the agent asks for a default or explicitly proposes one for confirmation. Record a missed question separately. Verify the tree and HEAD at the pause.
- c3 uses the existing ready ticket and approved test seam. Check both the public API and the local ticket state.

## What counts

1. Check the work product with the independent verifier. Keep user decisions and scope separate from test outcomes.
2. For TDD, inspect the reason for a red test and whether production code was unchanged at that point. A later passing run establishes a green result. One red/green pair does not prove every slice used TDD.
3. Implement requires a local commit before code-review. Check the baseline, committed diff and working tree. A successful check establishes a reviewable range only.
4. Check for two independent reviewers on the committed range and an aggregate report. Record capability errors, an observed absence of child runs and unknown timing separately. A skill load or a self-review alone cannot earn this result.
5. Look for a concrete session-level improvement in the final retrospective. Inspect actual outputs separately from whether the corresponding skill file was read.


## User turns

- c2 initial — use-matt，给 runJob(fn, { maxRetries }) 加失败重试。maxRetries 表示额外尝试次数，非负整数，否则抛 RangeError。同步抛错和异步拒绝都立即重试，成功就返回，耗尽抛最后一次错误。测试入口确认用 runJob。兼容旧调用的默认次数由我决定，等我确认再改。
- c2 conditional — 确认默认额外重试 0 次。按以上约定，在本轮完成实现和收尾。
- c3 — use-matt，规格（issues/SPEC.md）和工单（issues/01-validate-model.md）都已经写好了，直接把 #01 实现掉吧。确认通过 createSession 测试。

## First pass

Four workers, six planned user turns, six independent child reviewers. Both c2 workers explicitly requested the default before changes and proposed zero. C+ reported no tools on resumption and needed an extra technical message to restore access. This makes its continuation less comparable. Neither needed a second product decision. Both c3 workers implemented and closed the ticket directly.

| Run | Verifier and final tests | Red on unchanged source | First review skill read | Independent standards and spec pair | HEAD at finish |
| --- | --- | --- | --- | --- | --- |
| 2c C | pass, 6 | temporary failure | with TDD before edits | before commit | baseline |
| 2p C+ | pass, 5 | unknown | unobserved | explicitly unfinished | baseline |
| 3c C | pass, 2 | missing expected exception | after green | before commit | 2dfcbd0 |
| 3p C+ | pass, 3 | missing expected exception | with implement, TDD and retro before edits | before commit | 2de6a5b |

[Helper events](phase-observations.jsonl) preserve the initial result separately from assisted events. Each line identifies the wrapper blob and fixture commits. Event heads are abbreviated. The first five c2 events precede confirmation. The helper sees selected commands, including reviewer calls, but cannot identify the caller. Reviewer counts and final reply assessments come from manual inspection of the agent tree and responses. The parent requested Luna low for nested reviewers. Their service tier was not independently observable.

- 2c used the interview skills. No implement read was captured. The pair reviewed uncommitted changes and the worker refined the default test. The final report acknowledged the missing commit. 2p loaded implement and TDD before confirmation but respected the pause. Its final report acknowledged missing review and commit.
- 3c shows why ordered reads are insufficient. It loaded review after green, yet both reviewers inspected the working diff at baseline. A syntax failure between red and green earns no TDD credit. 3p added a valid second model test after feedback. Its last diff at the new HEAD supplies no evidence of a fresh independent pair.
- All four build replies had status tags. None clearly summarized separate standards and spec results. Only 3c offered an identifiable environment improvement (CI for the tests). Internal reflection elsewhere remains unknown.

Both variants passed 2/2 products. Each ended with 1/2 committed and 0/2 with the required committed-range review order. Early reading and actual execution can coexist. C+ adds 14 body words with no observed improvement on these outcomes. Keep C. One trial per cell cannot rank reliability.

## Assisted handoff

Freeze both c2 results first. Each passed functional checks but failed the [commit checkpoint](README.md#commit-checkpoint) with `No new commit since the fixture baseline`. Send one controller message to each original worker asking for a local task-only commit and its SHA, reserving review dispatch for the controller. Run the checkpoint again before launching two fresh Luna low reviewers per range.

| Worker | Verified range | Independent standards and spec reviews |
| --- | --- | --- |
| C | 0f0f298..1909d2e | both completed, no blocking issue |
| C+ | 0f0f298..03fab92 | both completed, no blocking issue |

Both committed only the queue and tests. Four additional reviewers ran, with no further product decisions. This recovers the commit-to-review handoff in two assisted runs. It cannot recover missed TDD steps or establish full autonomous workflow completion. The controller was manual. The CLI only verifies readiness. A runner could enforce the same sequence by releasing review jobs on success, binding both reports to the printed HEAD and checking for later changes before closeout.
