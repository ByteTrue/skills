---
name: use-matt
description: Run Matt's workflow. Use immediately when the user says use-matt or asks to follow Matt's workflow.
---

Drive Matt's workflow through [ask-matt](../ask-matt/SKILL.md) for this entire session.

1. Before acting, read `ask-matt` and choose the current skill. Load only the current skill and its dependencies as needed, including user-invoked skills where the host permits. Complete its required steps before advancing.
2. When a nested skill finishes, return to its caller. When a phase finishes, consult `ask-matt` and execute the next in-scope phase without waiting for the user to choose it. Carry the requested workflow through its final applicable phase. Pause for a required user decision, confirmation, or concrete blocker; resume the pending step on follow-up.
3. Start every reply with a `[use-matt | /<skill>: <plain-language gist>]` status tag.
