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

These split on one axis: who can invoke them. **User-invoked** skills are reachable only when you type their name. **Model-invoked** skills can also be selected by the agent when the task fits.

### Engineering

Skills I use daily for code work.

**User-invoked**

**Model-invoked**

- [auto-matt](./skills/engineering/auto-matt/SKILL.md) - Drive Matt’s workflow on `automatt`, bringing you in for consequential decisions.

### Productivity

General workflow tools, not code-specific.

**User-invoked**

**Model-invoked**
