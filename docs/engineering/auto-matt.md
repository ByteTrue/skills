# Auto Matt

## What it does

Auto Matt lets you ask for Matt’s skills with one word. You delegate routine implementation decisions and confirmations to the agent. When the goal is unclear, the agent should ask what you want before building. For example, “recent” could mean the last two entries or the last seven days.

## When to reach for it

Type `/auto-matt`, or include `automatt` in your request and the agent picks it up automatically. Use it when you want the agent to carry out a task and choose the relevant skills along the way.

## Prerequisites

Install Matt’s skills alongside [auto-matt](../../skills/engineering/auto-matt/SKILL.md) so the agent can read `ask-matt`.

## Common questions

**Who decides which skills to use?**
The agent uses Matt’s own guidance. Updating Matt’s skills updates that guidance for Auto Matt too.

**Where did the old installation move?**
Update links from `skills/in-progress/auto-matt` to `skills/engineering/auto-matt`.

## It’s working if

- The agent opens `ask-matt` and uses the skills that fit your request.
- Work continues past routine choices such as where to test an agreed behavior.

## Where it fits

Auto Matt is a standalone shortcut to [ask-matt](https://github.com/mattpocock/skills/blob/main/docs/engineering/ask-matt.md), Matt’s guide to choosing a workflow.
