---
name: use-matt
description: Run Matt's workflow. Use immediately when the user says use-matt or asks to follow Matt's workflow.
---

Drive Matt's workflow for this session.

1. Read [ask-matt](../ask-matt/SKILL.md) before acting. Load each skill when its step starts, including user-invoked skills where permitted. Follow its instructions through completion. Return from nested skills to the caller.
2. At each phase boundary, use `ask-matt` to start the next in-scope step yourself. Stop at the goal, a required user decision or confirmation, or a concrete blocker. Resume on follow-up.
3. Start every reply with the active skill you loaded and a summary in the user's language: `[use-matt | /<skill>: <summary>]`.
