# Model-invoked vs user-invoked

Every `SKILL.md` in this repo is a skill. The one axis that splits them is **invocation**, who can reach it:

- **User-invoked**: reachable **only by the human typing its name**. Set `disable-model-invocation: true` in the frontmatter and `policy.allow_implicit_invocation: false` in `agents/openai.yaml`. The `description` is **human-facing**: a one-line summary read by a person browsing slash-commands. Strip trigger lists ("Use when the user says…").
- **Model-invoked**: reachable by **model or user**. The default: omit `disable-model-invocation` and the `policy` block from `agents/openai.yaml`. The `description` is **model-facing** and keeps rich trigger phrasing ("Use when the user wants…, mentions…, asks for…") so auto-invocation fires. The test for whether a skill should stay model-invoked: _could the model usefully reach for this autonomously?_ (Reuse is the reason to extract a skill, not the test.)

A user-invoked skill may invoke model-invoked skills, but it can never reach another user-invoked skill.

Every skill also carries an `agents/openai.yaml` beside its `SKILL.md`. It holds Codex UI metadata: `interface.display_name` and `interface.short_description` for the skill picker, and, for user-invoked skills, `policy.allow_implicit_invocation: false`. Keep the invocation metadata in sync with the frontmatter.

The promoted buckets’ `README.md`s and the top-level `README.md` group entries into **User-invoked** and **Model-invoked**.

## Dependencies between them

Dependencies are expressed as an explicit instruction to invoke the named skill through the host’s skill mechanism. Where the host exposes a Skill tool, name it explicitly (`Call the Skill tool with "<name>"`). Shared reference docs live inside the skill that owns them; other skills reach that material by invoking its owner, rather than linking across skill folders.

This is about **operative** instructions: a skill’s own steps telling the agent to go run another skill right now. Router prose that just names skills for a human to pick from isn’t invoking anything, so it keeps `/skill`-style names as plain labels.

A step that needs two skills invokes each separately.

This whole convention only holds when the named skill is **model-invoked**. When a step’s precondition is a user-invoked skill, phrase it as an instruction for the human to act on: "tell the user to run `/<name>`".

**External Matt workflow.** An explicit `use-matt` (or Matt workflow) request tells [use-matt](../skills/engineering/use-matt/SKILL.md) to follow Matt’s workflow for the task. On file-based hosts that allow it, this wrapper can load the installed Matt instructions directly, including ones hidden from discovery. A host requirement for manual invocation still applies. This exception is scoped to that request.
