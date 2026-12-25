# Use Matt

## What it does

Say `use-matt` to have the agent drive Matt’s workflow across skills for the whole session. Using `ask-matt` as its map, the agent advances from skill to skill automatically instead of waiting for you to type each `/<skill>` command, while every interview question and confirmation inside a skill still waits for your answer.

## When to reach for it

Type `/use-matt`, or include `use-matt` (or ask to follow Matt’s workflow) in your prompt and the agent reaches for it automatically. Reach for this when you want the agent to run Matt’s workflow rather than only asking `ask-matt` which path fits.

## Prerequisites

Install Matt’s skills alongside [use-matt](../../skills/engineering/use-matt/SKILL.md) in the same skills directory so sibling `../<skill>/SKILL.md` links resolve.

## Automatic transitions, human decisions

`use-matt` separates phase handoffs from product and design choices so broad prompts like “finish everything” set the scope of work without skipping interviews or approvals:

| Responsibility | Who owns it |
| --- | --- |
| Choosing the flow, loading the next `SKILL.md`, and showing `[use-matt ...]` on every reply | The agent |
| Answering grilling rounds, confirming test seams or ticket splits, and approving scope trade-offs | You |

## Common questions

**Who decides which skills to use?**
The agent follows `ask-matt` and each skill’s `SKILL.md`. Updating Matt’s skills updates that guidance for Use Matt too.

**Where did `auto-matt` go?**
It was renamed from `auto-matt` to `use-matt` (and earlier moved from `skills/in-progress/auto-matt` into `skills/engineering/`) so its name reflects following Matt’s workflow rather than unattended autonomy. Remove any old `auto-matt` directory when updating local installs.

## It’s working if

- Every reply begins with a standalone `[use-matt /<skill>: ...]` status line (or `[use-matt: ...]` for read-only checks and direct housekeeping) summarizing what the agent is doing right now.
- The agent loads and follows one skill’s `SKILL.md` at a time, pausing whenever that skill asks for your input—even when you ask to finish everything in scope.
- When a nested skill finishes, the agent resumes its calling skill; when a top-level step finishes, it returns to `ask-matt` and advances through the closing steps of the flow.

## Where it fits

Use Matt is a reach-for-it-anytime standalone wrapper over Matt’s skills. It pairs with [ask-matt](https://github.com/mattpocock/skills/blob/main/docs/engineering/ask-matt.md) because `ask-matt` owns the routing map while [use-matt](../../skills/engineering/use-matt/SKILL.md) drives execution across it.
