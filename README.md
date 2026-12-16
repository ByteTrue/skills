# Skills

Personal agent skills.

These skills are designed to be small, easy to adapt, and composable. They work with any model. Hack around with them. Make them your own. Enjoy.

The scaffold and documentation are adapted from [Matt Pocock’s skills](https://github.com/mattpocock/skills), under the [MIT license](./LICENSE).

## Installation

Install the skills you want as editable files:

```bash
npx skills@latest add ByteTrue/skills -a <agent>  # cursor, opencode, devin, windsurf, amp, pi; omit -a to choose
```

To update, run `npx skills@latest update`, and re-run `add` to pick up new skills.

## Reference

These split on one axis: who can invoke them. **User-invoked** skills are reachable only when you type them (e.g. `/skill-name`); their job is to orchestrate. **Model-invoked**

- [auto-matt](./skills/engineering/auto-matt/SKILL.md) - Follow the Matt workflow automatically when the user says `"automatt"`. skills can be invoked by you _or_ reached for automatically by the agent when the task fits; they hold the reusable discipline. A user-invoked skill may invoke model-invoked skills, but never another user-invoked one.

### Engineering

Skills I use daily for code work.

**User-invoked**

**Model-invoked**

- [auto-matt](./skills/engineering/auto-matt/SKILL.md) - Follow the Matt workflow automatically when the user says `"automatt"`.

### Productivity

General workflow tools, not code-specific.

**User-invoked**

**Model-invoked**

- [auto-matt](./skills/engineering/auto-matt/SKILL.md) - Follow the Matt workflow automatically when the user says `"automatt"`.
