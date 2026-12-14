---
name: session-history
description: Inspect or search raw Pi session transcripts ($PI_SESSION_FILE) when conversation history was compacted, a tool output was truncated or scrolled past, earlier user constraints, decisions, file paths, or command errors need verbatim recall, or an abandoned /tree branch or prior session needs checking.
---

# Session History

Reference for reading raw Pi session transcripts (JSONL v3) with targeted shell queries that print bounded parsed excerpts.

## Where transcripts live

- **Active session**: `$PI_SESSION_FILE` (with `$PI_SESSION_ID`), injected by Pi into `bash` tool calls. Unset under `--no-session` (no persisted file).
- **Persistence**: Entries flush synchronously before tool calls run, so the final entry in `$PI_SESSION_FILE` is already on the active branch.
- **Other sessions**: `~/.pi/agent/sessions/--<encoded-cwd>--/<timestamp>_<session-id>.jsonl` (`$PI_CODING_AGENT_SESSION_DIR` overrides), where `<encoded-cwd>` strips the leading path separator and replaces `/`, `\`, and `:` with `-`. Forked or cloned sessions record `"parentSession"` in line 1's header.

## JSONL v3 format & tree walk

- **Line 1 header**: `{"type":"session","version":3,"id","timestamp","cwd","parentSession"?}` — metadata only (no `id` or `parentId`).
- **Tree entries**: Every subsequent line has `{ id, parentId, timestamp, type, ... }` (`parentId: null` at root; multiple roots can exist after `resetLeaf()`).
- **Active branch**: `/tree` branching leaves abandoned branches in the same `.jsonl` file. Build an `id -> entry` map, walk backward from the final entry via `parentId`, then reverse for chronological order.
- **Abandoned branch**: Locate `type: "branch_summary"` entries and walk backward from `fromId` the same way.

## Entry types & message shapes

- **`type: "message"`** (`entry.message.role`):
  - `"user"`: `content` is `string | Array<{ type: "text", text } | { type: "image", ... }>`.
  - `"assistant"`: `content` is `Array<{ type: "text", text } | { type: "thinking", thinking } | { type: "toolCall", id, name, arguments }>`. Keep `thinking` separate from spoken `text` (private reasoning, distinct from spoken output).
  - `"toolResult"`: `toolName`, `toolCallId`, `isError`, `content: Array<{ type: "text", text } | ...>`. Often large; include only when tracing command output, errors, or read file contents.
  - `"bashExecution"` (`!` shell runs): `command`, `output`, `exitCode`, `truncated`, `fullOutputPath?`, `excludeFromContext?`.
  - `"system"`: prompt/tool loadout checkpoints and patches (`sections`, `toolsAdded`, `toolsRemoved`) — skip when reading conversation.
- **`type: "compaction"`**: `summary`, `firstKeptEntryId`, `tokensBefore`. The **latest** `compaction` on the active branch marks the live-context boundary: entries strictly before `firstKeptEntryId` were compacted away (when `firstKeptEntryId === compaction.id`, nothing before it was kept).
- **`type: "custom_message"`**: `customType`, `content`.
- **`type: "branch_summary"`**: `fromId`, `summary`.
- **`type: "context_edit"`**: `targetId`, `replacement` — changes future LLM context only; the raw target entry keeps its original content.
- **Metadata to skip**: `model_change`, `thinking_level_change`, `usage`, `custom`, `label`, `session_info`.

## Querying cleanly

- Run a short ad-hoc script via stdin (e.g., `node - <<'EOF'` in bash, `@' ... '@ | node -` in PowerShell, or `python3 -` / `jq`) against `$PI_SESSION_FILE` that parses JSON and prints bounded excerpts. Plain `cat` or `grep` over raw JSONL returns megabyte single lines containing large `toolResult`s, base64 images, and `system` checkpoints.
- Start on the active branch, default to `user` and `assistant` `text` blocks, and opt into `toolResult`, `toolCall`, or `bashExecution` when checking command output, file reads, or errors.
- When exact wording is unknown (e.g., a paraphrased user constraint), print a compact numbered index of active-branch `user` messages (first ~120 chars each) to find the turn, then slice bounded excerpts around that index.

### Starting Node idiom

Adapt this starting snippet via `node -` stdin (`node - <<'EOF'` in bash, `@' ... '@ | node -` in PowerShell so unescaped quotes stay intact):

```js
const { readFileSync } = require("node:fs");
const entries = readFileSync(process.env.PI_SESSION_FILE, "utf8")
  .trim().split(/\r?\n/).slice(1).filter(Boolean).map((line) => JSON.parse(line));
const byId = new Map(entries.map((e) => [e.id, e]));
const branch = [];
for (let cur = entries.at(-1); cur; cur = cur.parentId ? byId.get(cur.parentId) : undefined) {
  branch.push(cur);
}
branch.reverse();
const textOf = (c) => typeof c === "string" ? c : (c ?? []).filter((p) => p.type === "text").map((p) => p.text).join("");
// Filter `branch` by entry.type ("message", "compaction") and message.role, then print bounded slices.
```
