# Auto Matt

## What it does

Say `automatt` or ask for Matt’s workflow to have the agent carry a task through Matt’s skills for the whole session. It routes through `ask-matt` and loads one skill’s `SKILL.md` at a time, following each step to completion before advancing instead of acting from router summaries or stopping mid-flow.

## When to reach for it

Type `/auto-matt`, or include `automatt` (or ask to follow Matt’s workflow) and the agent reaches for it automatically. Reach for this when you want the agent to run Matt’s workflow end to end rather than only asking `ask-matt` which path fits.

## Prerequisites

Install Matt’s skills alongside [auto-matt](../../skills/engineering/auto-matt/SKILL.md) in the same skills directory so sibling `../<skill>/SKILL.md` links resolve.

## Common questions

**Who decides which skills to use?**
The agent uses Matt’s own guidance. Updating Matt’s skills updates that guidance for Auto Matt too.

**Where did the old installation move?**
Update links from `skills/in-progress/auto-matt` to `skills/engineering/auto-matt`.

## It’s working if

- The agent reads `ask-matt` to pick a flow, then reads and names each skill’s `SKILL.md` as it enters that step rather than acting from memory.
- It pauses whenever the active skill waits on your input, and keeps advancing through the remaining steps on the flow after a step finishes.
- Follow-up requests or shifts in scope stay inside Matt’s workflow by returning to `ask-matt`.

## Where it fits

Auto Matt is a reach-for-it-anytime workflow wrapper over Matt’s skills. It pairs with [ask-matt](https://github.com/mattpocock/skills/blob/main/docs/engineering/ask-matt.md) because `ask-matt` owns the routing map while [auto-matt](../../skills/engineering/auto-matt/SKILL.md) drives execution across it.
