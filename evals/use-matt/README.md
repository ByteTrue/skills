# `use-matt` Regression Suite

Multi-turn behavioral regression suite for [use-matt](../../skills/engineering/use-matt/SKILL.md), built from six real historical workflow failures:

- **`c1`** — Routine upstream extension sync (`grill-with-docs` interview before editing vendored files, despite looking like routine maintenance).
- **`c2`** — Feature interview followed by an urgent `"一次性全部做完"` prompt (`implement` → `tdd` → `code-review` → `retro`, without dropping the workflow).
- **`c3`** — Implementing a ready spec and ticket (`#01`) with nested `/implement + /tdd` and `/code-review`, checking readable `[use-matt | ...]` tags.
- **`c4`** — Subtle bug report routed through `diagnosing-bugs` (red feedback loop first) and closed out with `retro`.
- **`c5`** — Pure read-only code question on Turn 1 transitioning into a feature build (`grill-with-docs`) on Turn 2.
- **`c6`** — Incoming raw issue backlog routed through `triage` (hitting `.out-of-scope/` and waiting for maintainer direction).

## Running the suite

1. **Generate isolated git fixture repositories**:
   ```bash
   node evals/use-matt/setup-fixtures.mjs /tmp/use-matt-eval
   ```
   Creates `/tmp/use-matt-eval/repos/c1..c6` and `/tmp/use-matt-eval/upstream-pi-ext`.

2. **Run each case's multi-turn prompts** from [evals.json](./evals.json) in isolated subagents against a standard coding model tier (`flash` or above, with Matt's skills and `use-matt` installed in the same skills directory), saving `[{ "case_id", "conversation_id" | "transcript_path", "replies" }]` to `results.json`.

3. **Grade trajectories and status tags**:
   ```bash
   node evals/use-matt/grade.mjs results.json [agy-brain-dir]
   ```
