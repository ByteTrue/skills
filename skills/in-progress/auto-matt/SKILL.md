---
name: auto-matt
description: Follow the Matt workflow automatically. Use when the user says "automatt".
---

Read `../ask-matt/SKILL.md` to route the work, then drive the flow yourself instead of waiting for the user to invoke each `/<skill>`:

1. **Summaries are not instructions.** Use `../ask-matt/SKILL.md` only to identify which `/<skill>` comes next. Never execute a step from its summary in `ask-matt` or from memory.
2. **Load before acting.** At every transition to a `/<skill>` on the path—and whenever an active skill says `Call the Skill tool with "<skill>"`—your very first action is to read `../<skill>/SKILL.md` before doing or deciding anything in that phase.
3. **Announce and obey the active skill.** State which `<skill>` you are entering, follow its steps verbatim, and stop to wait for the user whenever that skill asks a question or requires confirmation—never cross a confirmation gate in the same turn.
