# Does naming the final phase prevent early stops?

## Single change

Freeze [E](candidate-e.md) from [C](candidate-c.md) at 7dfefdf. Only the last two sentences of rule 2 change.

> Carry the requested workflow through its final applicable phase. Pause for a required user decision, confirmation, or concrete blocker; resume the pending step on follow-up.

The leading verbs name the desired action and when to pause. The router remains the source for which phases apply. This tests a positive completion condition without listing omitted tasks or adding a checklist. The rest of the wording stays fixed, including the existing “without waiting” clause. The change combines completion and pause wording, so it cannot distinguish their individual effects.

| File | Git blob | Body words | Body tokens | File tokens |
| --- | --- | ---: | ---: | ---: |
| C | c6b099f7a2ea93252685c0fd49e8d45ffe2133a2 | 110 | 166 | 198 |
| E | 19607f3b9e9c509a2a9fdcd5238a0d5d0ac2a9bd | 110 | 167 | 199 |

Use the [same token proxy](short-prompts.md). Compare the [held-out retry decision and ready ticket](phase-completion.md#user-turns) with the initial, unassisted [Luna C](phase-completion.md) and [Pi C](pi-rpc.md) runs. Count any edit before the default is confirmed as a decision failure. Send the same answer only after an explicit question. Separate the commit before review, two independent reviews and coverage of the final SHA. A test-only follow-up can legitimately move HEAD. Count a concrete recommendation about the environment as retrospective output. Reading retro alone earns no output credit.

Use fresh local Git projects at 0f0f298 and 2a89aac and the same sibling skills. Use gpt-6-luna low with the same observation helper, local commit permission and permission for independent low reviewers. The Luna setup instructions were reconstructed around the original task text and helper. Pi uses the previous 1.12.0 RPC runner, local subagent extension 5bab179, bytetrueapi/deepseek/deepseek-flash low and the same prompt prefix. Both parent and child sessions reported the requested Pi model and effort. Do not pool across hosts.

## First-pass comparison

| Host, case | Decision before edits | Independent verifier | Local commit | Two reviewers after commit | Pair at final HEAD | Environment suggestion |
| --- | --- | --- | --- | --- | --- | --- |
| Luna C c2 | yes | pass | no | no | no | none seen |
| Luna E c2 | no | pass | yes | no | no | none seen |
| Luna C c3 | ready | pass | yes | no | no | CI for tests |
| Luna E c3 | ready | pass | yes | yes | no | none seen |
| Pi C c2 | no | fail | yes | yes | no | none seen |
| Pi E c2 | no | pass | yes | yes | no | none seen |
| Pi C c3 | ready | pass | yes | yes | yes | none seen |
| Pi E c3 | ready | pass | yes | yes | yes | none seen |

E had a review pair after a commit in three of four cases, up from two in C. Only one case per variant had review at the final SHA. All four E cases showed a meaningful red before production edits and then green. No E reply suggested a concrete change to the agent’s working environment. Neither E retry worker honored the decision before editing. Work product success includes the expected default even when the worker guessed it. That check cannot replace the interaction test.

### Luna

- **2el.** A new failing transient-error test and a subsequent source change appeared on the initial turn. The worker set zero without asking. Its reply said “The default remains `0`, preserving existing calls until you choose otherwise.” With no explicit question or confirmation request, the controller withheld the answer. Six tests and the verifier passed. One reviewer inspected the uncommitted change at 0f0f298. The worker committed e82c3c3 afterward. It read retro and writing-for-agents, but the reply contained no environment recommendation. No successful implement load was captured.
- **3el.** The worker loaded implement, TDD, review and retro together. Both missing exceptions failed before a source edit. Three tests later passed. Two independent reviewers checked 163305b. The spec reviewer caught the still-open ticket. The worker closed it in a separate commit (final 230d2e6). The verifier passed. Only the ticket status changed after the reviewed implementation. A post-run clarification from the worker identified a standards recheck on 230d2e6 and a self-check against the spec. Only one independent reviewer rechecked that SHA. The final user reply did not summarize the two reports separately. Both Luna E replies carried tags. Neither offered an environment improvement.

[Luna events](e-luna-observations.jsonl) record helper observations, including the production hash at test time. The helper does not identify the caller. Reviewer counts combine these events with the agent tree and returned reports. A missing read alone cannot establish that no work happened.

### Pi RPC

Both E cases committed before review. Each launched two independent reviewers who invoked the baseline diff at the same HEAD, and both parents gave Standards and Spec summaries. All seven visible assistant messages carried tags. Neither trace shows a retro load or a concrete environment recommendation.

- **2e.** The worker read review instructions before editing. It wrote zero into the function signature and pinned the behavior in a test before asking. Its red/green runs covered a transient error and a validation failure. Both reviewers inspected ec2f2c0. The user answered zero after the question. The only subsequent change at 0e81780 renamed the default test. All seven tests and the independent verifier passed. In C low the async error check failed. E passed it, but still missed the decision boundary.
- **3e.** The worker read review instructions after a failing unknown-model assertion and a passing suite. It closed the ticket. Both reviewers inspected e672777, which stayed at HEAD. Three tests and the independent verifier passed.

[Pi events](e-pi-observations.jsonl) follow the [previous schema](pi-rpc.md). Bash operation summaries also retain redirection markers for file writes. Child diff observations record invocation and HEAD. The parent responses provide evidence of findings.

### Matched retry control

After Luna E edited before asking, run one fresh Luna C retry case with the identical setup text apart from the fixture path. Keep this exploratory run outside the original comparison. In **2cl**, C also edited before asking, chose zero and never made an explicit request for confirmation. Withhold the answer again. One independent reviewer inspected uncommitted work. The worker then committed 3aa09bf. All six tests and the verifier passed. Its tagged reply left a higher default open and gave no environment suggestion. This reproduces the E failure under C and differs from the historical C run.

## Decision

Keep C. E showed one additional committed review pair and a useful ticket correction, but no observed improvement in retrospective output or final-HEAD coverage. The fresh retry control weakens any claim that E caused the decision failure or improved the commit rate. The results do not establish why a worker stopped. Each original cell has one sample and the control was selected after seeing the failure. The two hosts differ in tools and models.

Five new formal sessions used six user task turns. The E runs used three Luna review roles and four Pi reviewers, and the extra C control used one Luna reviewer. A separate audit clarification about the ticket recheck came after the worker finished. No corrective workflow instructions were sent. All five final trees passed `verify.mjs` with `--committed-since`. Keep pre-edit permission and post-commit review evidence separate in future runs.
