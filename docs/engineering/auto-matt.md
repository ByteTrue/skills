# Auto Matt

## What it does

Say `automatt` with a task to delegate routine decisions through Matt Pocock’s workflow. The agent can choose how to test an agreed behavior and carry on. You still decide what the product should promise when there’s a real choice.

## When to reach for it

Type `/auto-matt`, or the agent selects it automatically when you request `automatt` in a prompt. Mentioning the skill in a discussion doesn’t start a build.

- **New work:** “automatt, build the agreed filters and open a draft PR.”
- **Resume:** “automatt, pick up the remaining tickets in this spec.”
- **Limited scope:** “automatt, take this idea through the spec only.”

## Prerequisites

Install Matt Pocock’s skills alongside [auto-matt](../../skills/engineering/auto-matt/SKILL.md) in the same skills directory. The agent needs access to the installed files, including skills the picker hides. The project supplies its tracker and documentation conventions.

## What needs your judgment?

| Situation | What to expect |
| --- | --- |
| The repo already answers the question | The agent checks it and continues. |
| Several reversible implementations meet the agreed goal | The agent chooses one and records consequential assumptions. |
| A new device might receive private data | You get a recommendation, its consequences and a chance to decide before that work starts. |
| The task ends at a draft PR | The handoff stops there, even if CI is green. |

## Common questions

**Will I still have to say “go with your recommendation” at each stage?**
No. The agent can choose test boundaries, split tickets and work out their dependencies even when a step normally asks for approval. A choice that changes scope or authority goes back to you. Explicit requests to wait still apply.

**What survives a new session?**
For a larger build, the project’s spec and tickets preserve the intent. Terms and decisions live in the project’s glossary and ADRs when they qualify. Progress records show what remains blocked and which revision passed which checks. A reviewer can compare the result with the original request even when a ticket missed something.

**Why did it stop after finding a hidden skill?**
A skill missing from the picker can still have a readable file. If the dependency is absent or the host requires you to invoke it, the agent identifies the specific blocker.

**Where did the old installation move?**
The skill moved from `skills/in-progress/auto-matt` to `skills/engineering/auto-matt`. Update any installation that still points at the old directory.

## It’s working if

- For a build, you see test evidence and separate Standards and Spec findings. The Spec review covers the original request as well as its tickets.
- A resumed run reuses existing issues and checks which revision was reviewed.
- You can tell what passed, what remains unverified and which decisions are yours.

## Where it fits

Auto Matt is a standalone wrapper. The installed [ask-matt](https://github.com/mattpocock/skills/blob/main/docs/engineering/ask-matt.md) router selects the path and the individual Matt skills supply the method. Auto Matt carries the task between them.
