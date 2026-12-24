---
name: auto-matt
description: Use when the user requests automatt or Matt's workflow.
---

Route the task through [ask-matt](../ask-matt/SKILL.md) and carry its chosen flow to completion for the session.

1. **Read one step at a time.** Treat every `/<skill>` and `Call the Skill tool with "<skill>"` as reading `../<skill>/SKILL.md`. Read the active step's `SKILL.md` first, name the skill as you enter it, and follow it in full before reading the next step.
2. **Finish each step, then check the map.** Pause whenever the active skill waits on the user. When a step completes, check the rest of the active `SKILL.md` and then [ask-matt](../ask-matt/SKILL.md), advancing until every step on the chosen flow has run.
3. **Re-route when the work shifts.** When a follow-up request or new finding changes the task, return to [ask-matt](../ask-matt/SKILL.md) to select the next step.
