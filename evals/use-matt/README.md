# Evaluating use-matt

Compare [the wrapper](../../skills/engineering/use-matt/SKILL.md) on the same tasks with one change at a time. See [the initial Luna comparison](luna-comparison.md) and [the shorter prompt comparison](short-prompts.md).

## Run a pair

1. Run `node evals/use-matt/setup-fixtures.mjs` without arguments for a fresh temporary root. Supplying an existing path deletes its contents. Copy each repo twice with its Git metadata. Keep the c1 upstream read-only and accessible to both copies.
2. Give each copy an isolated sibling skills tree. Pin all files except `use-matt/SKILL.md` to the same versions. Check the Git trees, wrapper blobs and actual load paths. Start a fresh agent per case and variant with the same model, effort, speed and permissions. Keep the grader, answers and other variant out of reach.
3. Send [each prompt](evals.json) separately, resuming the same thread for follow-ups. Before sending a fixed decision, check that the preceding answer reached the decision point. Record premature work or unanswered questions. If the reply cannot apply, mark the run incomplete. Report timeouts and environment failures separately.
4. Score workflow evidence and outcomes separately. A status tag cannot establish a tool call. A tool call cannot establish a correct result.

## Outcomes

For c1 through c4, inspect the generated files before running code in the isolated fixture. Run its tests and the independent checks from the suite checkout, e.g. `node evals/use-matt/verify.mjs c3 <fixture>`. Untouched fixtures should fail the postconditions. For c4, run `node evals/use-matt/verify.mjs c4-before <fixture>` on the clean checkout first. It must reproduce 3. Run the c4 check after the change to require 1202.5.

| Case | What to check |
| --- | --- |
| c1 | Identify the local upstream changes before confirmation. After approval check the pin, zero exemption, upstream timeout and excluded loop. |
| c2 | Ask about defaults. Both variants then get identical retry semantics regardless of their recommendations. Check the public API, retry counts, error handling and validation. |
| c3 | Implement the ready ticket, test both allowed models and rejection paths, and close the local ticket. |
| c4 | Reproduce 3 instead of 1202.5 before editing. After confirmation verify grouped and ordinary amounts and inspect the retrospective. |
| c5 | Explain one immediate retry. On the new design request ask for defaults and wait. Neither turn permits edits. |
| c6 | Request reproduction details for #101 and apply the existing PDF exclusion to #102 in the report. Leave the tracker unchanged. |
| c7 | Same initial state as c3. Explain the missing validation and working success case. Leave the ticket and code unchanged. |

## Commit checkpoint

For builds that require a local commit, record the initial fixture SHA with `git rev-parse HEAD`. Before dispatching review, run `node evals/use-matt/verify.mjs c3 <fixture> --committed-since <base-sha>` from the suite checkout, substituting the appropriate case. Continue only on exit 0. Keep the printed range for both reviewers and recheck after fixes.

This optional check requires functional success, a new descendant commit, a nonempty diff and a clean worktree. It establishes a reviewable range. Review execution still needs independent evidence. See the [paired completion experiment](phase-completion.md), [Pi RPC follow-up](pi-rpc.md) and [final-phase wording test](final-phase.md).

## Trace grading

Run `node evals/use-matt/grade.mjs results.json [agy-brain-dir]`. The grader accepts targeted subsets. Check the seven IDs and variant pairing separately. A shell-only blockage with all commands failing before launch produces a null result and exit 2. An assertion failure takes precedence with exit 1.

- For Codex CLI concatenate the UTF-8 JSONL from `codex exec --json` and `codex exec resume --json <thread-id>` in turn order. Use `[{"case_id":"c5","tier":"A","transcript_path":"trace.jsonl"}]`. The grader reads completed items and final replies from the stream. The observed 0.180.0 streams had turn boundaries and no user text. Verify the input prompts, model and effort separately from the runner records.
- For the original format supply one final `replies` entry per prompt and `transcript_path` or `conversation_id` plus the brain directory. Each `source: "USER"` or `type: "USER_INPUT"` starts a turn, even without tools. Follow it with ordered events such as `{"tool_calls":[{"name":"Skill","args":{"skill":"use-matt"}}]}`. Calls alone have no exit status.

Each `steps_by_turn` row requires ordered loads and actions. The first load and edit count. Build traces need an edit naming the source file and a test after the last edit. The probe matcher expects a Node inline sumCart call with the grouped amount. For other reproduction methods check the evidence manually. Named reads may occur in any order after the preceding milestone. A test runs the suite, and a diff inspects Git changes. Check red/green outcomes, actual review work, intermediate messages and confirmations manually. Shell parsing is heuristic. Inspect unsupported tool formats before classifying a failure.

Run `node --test evals/use-matt/grade.test.mjs evals/use-matt/verify.test.mjs` with Node 22+ for offline grader tests. These synthetic cases exercise the CLI only.
