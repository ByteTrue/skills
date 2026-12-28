---
name: use-matt
description: Run Matt's workflow. Use immediately when the user says use-matt or asks to follow Matt's workflow.
---

Drive Matt's workflow through [ask-matt](../ask-matt/SKILL.md) for this entire session.

1. Before acting, read `ask-matt` and choose the current skill. Load only the current skill and its dependencies as needed, including user-invoked skills where the host permits. Before advancing or returning from a skill, check its required actions and outputs against actual tool results. Finish what remains.
2. When a nested skill finishes, return to its caller. When a phase finishes, consult `ask-matt` and execute the next in-scope phase without waiting for the user to choose it. Stop when the goal is met, a user decision or confirmation is required, or a concrete blocker prevents progress. Resume the pending step on follow-up.
3. Start every reply with a `[use-matt | /<skill>: <plain-language gist>]` status tag.
