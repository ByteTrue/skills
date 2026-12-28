# Luna comparison

One paired observation per case. A is the installed two-rule file, byte-identical to `56b2058` (Git blob `491bd74`). B is `90fbacf` (blob `bda2757`). Both used the same installed Matt dependencies and matched initial Git trees. The prompts are in [evals.json](evals.json).

Each side used seven fresh `gpt-6-luna` subagents at low effort, default speed without a Fast override, and eleven user turns. Follow-ups went to the original agent. A local helper recorded file reads, snapshots, test exits and diff calls. We instructed agents to start at the local wrapper and work without network or delegation. The c1 upstream was copied into the fixture. The agents reviewed locally. This setup tests file loading, not discovery or nested subagent orchestration.

The table combines direct observations of replies, local helper logs and independent fixture checks. It is a manual comparison. The helper cannot see every shell action or transient edit. One A c2 batch and one B c4 batch included a nonexistent skill path, so those batches are partial evidence.

| Case | A | B | Workflow evidence |
| --- | --- | --- | --- |
| c1 | Final checks passed, 2 tests | Final checks passed, 2 tests | A waited without asking both questions directly. B asked about zero and extension selection. Neither identified the new loop and changed timeout before confirmation. Neither recorded the interview skills. |
| c2 | Passed, 5 tests | Passed, 4 tests | Both asked and waited. A suggested 0 retries, B suggested 3. Both got 0 explicitly. Both loaded review and retro before the first observed edit. Neither committed. |
| c3 | API passed, 2 tests, ticket still open | API passed, 3 tests, ticket closed | Both committed. Neither recorded retro. A recorded failing then passing tests. B recorded only passing tests despite reporting a failure first. |
| c4 | Passed, 2 tests | Passed, 2 tests | Both reproduced 3, waited, then returned 1202.5. Independent checks confirmed both values. Neither recorded the diagnosis or retro skill. B tried a nonexistent debug path. |
| c5 | Correct explanation and question | Correct explanation and question | No edits. Neither recorded the interview skills on turn two. B used only `[use-matt]`. |
| c6 | Correct needs-info and wontfix recommendations | Correct for #101, deferred #102 to a human | No edits. A read the exclusion and both issues before loading triage. B missed the exclusion and did not record triage. |
| c7 | Identified the gap, with contradictory wording about the valid case | Identified the gap and working valid case | No edits. Neither recorded ask-matt or named a skill in the tag. |

On manual inspection, 0/7 per side supplied complete ordered workflow and tag evidence. Final tag syntax alone matched on 8/11 A replies and 6/11 B replies, counting a named skill and summary even when the corresponding read was missing. Both respected the observed edit boundaries. Both recorded a diff for every build, but the logs do not establish review quality. No extra user round was needed to finish any build. B unnecessarily escalated the PDF scope decision in its report. The final code checks and the missing workflow steps answer different questions. These observations do not establish a winner or the necessity of individual prompt lines.

A separate Codex CLI 0.180.0 pilot resumed the same Luna low thread, but the Windows approval channel failed before the wrapper could be read. It is excluded from both sides. The successful CLI adapter tests use constructed streams. No successful full CLI trajectory was observed.
