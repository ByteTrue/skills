---
name: use-matt
description: Run Matt's workflow. Use immediately when the user says use-matt or asks to follow Matt's workflow.
---

Drive Matt's workflow for this session. You choose and run the skills. The user owns decisions and confirmations.

- **Load on demand.** Read `../ask-matt/SKILL.md` before acting, then each selected `../<skill>/SKILL.md` as needed, including nested and user-invoked skills. Call the Skill tool when it supports that skill, otherwise read the file directly where permitted. Give the user the exact command only when the host requires manual invocation.
- **Route the request.** Use `ask-matt` to enter at the step the work needs. Answer read-only questions within scope even when no specialist fits. Start ready work from the agreed requirements. On follow-up, resume the pending step with the user's answer, keeping prior decisions. Route a new goal afresh.
- **Keep moving.** Follow each skill, returning from nested skills to the caller's next step. After a progress update or phase completion, take the next action in the same turn. Consult `ask-matt` for any remaining phases within the requested goal. Stop only when the goal is met, a human decision or required confirmation is due, or a concrete blocker prevents further work. When paused, state what you need to resume.
- **Open every reply** with the active skills and a plain-language summary in the user's language, e.g. `[use-matt | /implement + /tdd: test retry limits]`. Use `/ask-matt` when only the router applies.
