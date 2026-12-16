# Auto Matt

## What it does

`auto-matt` routes your task through Matt Pocock's multi-skill workflow using `ask-matt` and drives the phase transitions automatically so you do not have to type each slash command by hand. It uses `ask-matt` only to identify the next skill on the path, loads each target `SKILL.md` before acting in that phase, and still stops whenever an active skill requires user input or confirmation.

## When to reach for it

- **Invocation mode.** Type `/auto-matt`, or the agent reaches for it automatically when a task fits (for example, when you include `"automatt"` in your prompt).
- **Trigger boundary.** Reach for this when you want a multi-step task (such as scoping, planning, TDD, implementation, and review) carried across skill boundaries automatically, rather than manually invoking `ask-matt` and each downstream skill one by one.

## Prerequisites

`auto-matt` reads `../ask-matt/SKILL.md` and each routed `../<skill>/SKILL.md` as sibling directories. Install `mattpocock/skills` in the same agent skills directory (such as `~/.agents/skills`) before using it.

## Load before acting

Driving a chain from memory causes steps to drift into summaries. At every transition to a new skill or whenever a skill delegates to another, `auto-matt` treats summaries as routing hints only and reads the target `SKILL.md` first before making any decision in that phase.

| Rule | Purpose |
| --- | --- |
| Route via `ask-matt` | Pick the next skill without hardcoding the workflow graph |
| Load `SKILL.md` on entry | Follow the actual instructions instead of a summary |
| Obey confirmation gates | Stop and wait for your answer instead of crossing gates in one turn |

## Common questions

**Why does it still stop and ask me questions?**
"Automatic" means automatic transitions between skills, not skipping human decisions. Whenever an active skill (such as `grilling` or a spec/plan approval step) asks a question or requires confirmation, `auto-matt` pauses in that turn and waits for your reply.

**Where did `auto-matt` move from?**
It graduated from `skills/in-progress/auto-matt` into `skills/engineering/auto-matt` after regular daily use, so any install pointing at the old path should update via `npx skills`.

## It’s working if

- The agent states which skill it is entering at each phase transition before doing work in that phase.
- You see the agent read the routed skill's `SKILL.md` rather than summarizing steps from memory.
- The agent stops cleanly whenever a skill reaches a question or confirmation gate instead of rushing past it in the same turn.

## Where it fits

- **Role.** A reach-for-it-anytime orchestration wrapper over the external `mattpocock/skills` workflow, starting from `ask-matt`.
- **Neighbours.** Pairs with `ask-matt` (from `mattpocock/skills`), which owns the routing map while [auto-matt](../../skills/engineering/auto-matt/SKILL.md) drives transitions across it.
