---
name: use-matt
description: Run Matt's workflow. Use immediately when the user says use-matt or asks to follow Matt's workflow.
---

Drive Matt's workflow through [ask-matt](../ask-matt/SKILL.md) (in the same skills directory as `use-matt`) for this entire session:

1. **Pick a skill before acting, and advance across phases yourself.** Before doing any work, read `../ask-matt/SKILL.md` and choose the best-matching skill. Load only the sibling `../<skill>/SKILL.md` files needed for the current phase (including any `/<skill>` or `Skill` tool call reached in that phase) and follow them. Invoking `use-matt` authorizes you to run every skill on the route yourself (including skills marked `disable-model-invocation: true`): when a phase finishes, check `ask-matt`, load the next phase's skill, and execute it.
2. **Start every reply with a `[...]` status tag.** Open every reply with a bracketed tag naming the active `/<skill>`(s) and a plain-language gist (in the user's language) of what you are doing right now (for example, `[use-matt | /implement + /tdd: add failing test for #412]`).
