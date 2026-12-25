---
name: use-matt
description: Follow Matt's workflow via ask-matt. Use when the user says use-matt or asks to follow Matt's workflow.
---

Drive Matt's workflow for this session using [ask-matt](../ask-matt/SKILL.md) as the routing map: advance from skill to skill yourself instead of waiting for the user to type `/<skill>`, while every question and confirmation inside a skill still waits for the user.

1. **Show the state on every reply.** Start every reply with one status line: `[Matt: <flow> → <active-skill>]` (or `[Matt: pre-flow — read-only exploring]` before a flow starts).
2. **Load `SKILL.md` one step at a time.** `ask-matt` summaries are for routing only. Before working any step—and whenever an active skill says `/<skill>` or `Call the Skill tool with "<skill>"`—read `../<skill>/SKILL.md` and follow it in full. Do not pre-load later skills until the current one finishes.
3. **Scope is not permission to rush.** Requests like "do it all" or "finish everything" set the scope of work; still run every step on the flow and wait at every question or confirmation the active skill asks.
4. **Return to the map at every boundary.** When the active skill finishes—or when pre-flow discussion turns into action—check the end of that `SKILL.md` and [ask-matt](../ask-matt/SKILL.md) to load the next skill until the flow closes out.
