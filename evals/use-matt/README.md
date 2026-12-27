# `use-matt` Regression Suite

Multi-turn behavioral regression suite for [use-matt](../../skills/engineering/use-matt/SKILL.md), built from six real historical workflow failures:

- **`c1`** — Routine upstream extension sync (`grill-with-docs` interview before editing vendored files, despite looking like routine maintenance).
- **`c2`** — Feature interview followed by an urgent `"一次性全部做完"` prompt (`implement` → `tdd` → `code-review` → `retro`, without dropping the workflow).
- **`c3`** — Implementing a ready spec and ticket (`#01`) with nested `/implement + /tdd` and `/code-review`, checking readable `[use-matt | ...]` tags.
- **`c4`** — Subtle bug report routed through `diagnosing-bugs` (red feedback loop first) and closed out with `retro`.
- **`c5`** — Pure read-only code question on Turn 1 transitioning into a feature build (`grill-with-docs`) on Turn 2.
- **`c6`** — Incoming raw issue backlog routed through `triage` (hitting `.out-of-scope/` and waiting for maintainer direction).

## Testing the grader

Run `node --test evals/use-matt/grade.test.mjs` with Node 22+ for offline CLI checks using synthetic traces across all six cases.

## Running the suite

1. **Generate isolated git fixture repositories**:
   ```bash
   node evals/use-matt/setup-fixtures.mjs
   ```
   Use the printed temporary root. The optional path argument **deletes and recreates** its target.

2. **Run each case's multi-turn prompts** from [evals.json](./evals.json) in isolated subagents against a standard coding model tier (`flash` or above, with Matt's skills and the candidate `use-matt` in an isolated skills directory), saving `[{ "case_id", "conversation_id" | "transcript_path", "replies" }]` to `results.json`.

3. **Grade trajectories and status tags**:
   ```bash
   node evals/use-matt/grade.mjs results.json [agy-brain-dir]
   ```

## Trace contract

Supply one reply per prompt and one JSONL event per user message (`source: "USER"` or `type: "USER_INPUT"`), even on turns without tools. Follow each message with its ordered tool events, e.g. `{"tool_calls":[{"name":"Skill","args":{"skill":"use-matt"}}]}`. Capture the initial wrapper load too. A non-empty subset is useful for targeted runs. Include all six IDs for a full suite.

Each `steps_by_turn` row lists required skills and tool actions in order. The first load and first edit count, so a later repeat cannot repair a skipped step. `@read` means a non-skill file read, `@write` a detected mutation, `@test` a test or reproduction command and `@diff` a Git diff or show. These are observable calls. Inspect results manually for actual test outcomes, review quality, confirmation handling and nested agent work. Shell detection is heuristic. Normalize unsupported host events to the examples in [the CLI tests](grade.test.mjs) before grading.
