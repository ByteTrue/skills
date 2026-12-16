# Auto Matt

## What it does

Say `automatt` to have the agent follow Matt’s workflow for your task. It starts with `ask-matt`, then reads and applies each skill’s instructions as it goes.

## When to reach for it

Type `/auto-matt` or include `automatt` in your request. For example, “automatt, help me work out how team invitations should work.”

## Prerequisites

Install Matt’s skills alongside [auto-matt](../../skills/engineering/auto-matt/SKILL.md) so the agent can read `ask-matt`.

## Common questions

**Who decides which skills to use?**
The agent uses Matt’s own guidance. Updating Matt’s skills updates that guidance for Auto Matt too.

**Where did the old installation move?**
Update links from `skills/in-progress/auto-matt` to `skills/engineering/auto-matt`.

## It’s working if

- The agent uses `ask-matt` to find a starting point for your task.
- You can see the chosen skill in action. For example, during an interview the agent asks about a decision and waits for your answer.

## Where it fits

Use [ask-matt](https://github.com/mattpocock/skills/blob/main/docs/engineering/ask-matt.md) to ask which workflow fits. Use `automatt` to have the agent follow it.
