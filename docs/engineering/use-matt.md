# Use Matt

## What it does

Say `use-matt` to have the agent drive Matt’s workflow across skills for the whole session. Using `ask-matt` as its map, the agent advances from skill to skill automatically instead of waiting for you to type each `/<skill>` command, while every interview question and confirmation inside a skill still waits for your answer.

## When to reach for it

Type `/use-matt`, or include `use-matt` (or ask to follow Matt’s workflow) in your prompt and the agent reaches for it automatically. Reach for this when you want the agent to run Matt’s workflow rather than only asking `ask-matt` which path fits.

## Prerequisites

Install Matt’s skills alongside [use-matt](../../skills/engineering/use-matt/SKILL.md) in the same skills directory.

- If the Skill tool cannot load a skill, the agent reads its file directly when your host allows it.
- If your host requires manual invocation, the agent gives you the exact command.

## Automatic transitions, human decisions

"Finish everything" lets the agent continue within your request. You still make product decisions.

| Responsibility | Who owns it |
| --- | --- |
| Choosing the skill on `ask-matt`, loading each phase’s `SKILL.md`, and starting every reply with `[use-matt | ...]` | The agent |
| Answering grilling rounds, confirming test seams or ticket splits, and approving scope trade-offs | You |

## Common questions

**Who decides which skills to use?**
The agent follows `ask-matt` and each skill’s `SKILL.md`. Updating Matt’s skills updates that guidance for Use Matt too.

**What happens when I follow up?**
- An answer resumes the pending step.
- A new request gets its own route. Asking how retries work gets an explanation. Asking to change them later may start an interview.
- A ready ticket can go straight to implementation with the decisions you already made.

**Where did `auto-matt` go?**
It was renamed from `auto-matt` to `use-matt` (and earlier moved from `skills/in-progress/auto-matt` into `skills/engineering/`) so its name reflects following Matt’s workflow rather than unattended autonomy. Remove any old `auto-matt` directory when updating local installs.

## It’s working if

- Every reply opens with a `[use-matt | /<skill>: ...]` tag naming the active skill(s) and a plain-language gist of what the agent is doing right now.
- Before acting, the agent checks `ask-matt`, loads only the current phase’s `SKILL.md` files, and pauses whenever an active skill asks for your input.
- After a nested skill finishes, the agent picks up where its caller left off.
- Progress reports and phase changes need no "continue" prompt. The agent finishes your request or explains which decision, approval or blocker needs you.

## Where it fits

Use Matt is a reach-for-it-anytime standalone wrapper over Matt’s skills. It pairs with [ask-matt](https://github.com/mattpocock/skills/blob/main/docs/engineering/ask-matt.md) because `ask-matt` owns the routing map while [use-matt](../../skills/engineering/use-matt/SKILL.md) drives execution across it.
