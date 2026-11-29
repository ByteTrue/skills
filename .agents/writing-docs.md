# Writing docs pages

Every skill in `engineering/` and `productivity/` has a human-facing **docs page** at `docs/<bucket>/<skill-name>.md`. The docs tree mirrors those two bucket folders under `skills/`. The page is not the skill and not a copy of `SKILL.md`. Only these two buckets are promoted; the rest (`misc/`, `in-progress/`, `deprecated/`) get no docs page.

For a **user-invoked** skill, *you* are the index that has to remember it exists and when to reach for it. That memory is **cognitive load**. The job of a docs page is to relieve it: to orient one reader around one skill so they can hold it in their head, know when to reach for it, and see where it sits in the system.

Act whenever a promoted skill is added, renamed, or has its behaviour changed: create or re-sync its docs page. A rename moves the file too (`docs/<bucket>/<old>.md` → `docs/<bucket>/<new>.md`); a skill that moves between `engineering/` and `productivity/` moves its docs file to the matching folder. A skill moving into a promoted bucket gains a page; one moving out or being removed loses it.

Use repo-relative links for docs and skills in this repository.

## Page structure

Fill the template below, keeping its order. The **fixed frame** (`## What it does`, `## When to reach for it`, `## Where it fits`) appears on every page. `## Prerequisites` and the free-form substance sections carry only what this particular skill needs; delete the rest.

Four sections make a page worth reading: `What it does`, `When to reach for it`, `Common questions`, `It’s working if`. The first two orient the reader; the last two are where the page stops summarising the skill and starts answering the reader’s own situation. Each of the last two has a bar to clear, below, but treat a page that clears neither as unfinished, not as finished-and-short.

<page-template>

# <Skill name>

## What it does

One or two plain-language paragraphs. Lead with the skill’s one-sentence job, then state the **defining constraint**: the single fact that makes this skill behave differently from the obvious default. Write it as a plain declarative sentence, never a labelled aside like "The defining constraint:" or "The key thing:"; the formula reads as filler. This line is the most valuable on the page; never omit it.

## When to reach for it

How and when you reach for the skill, in two beats:

- **Invocation mode.** State whether you type it or the agent fires it. A user-invoked skill: "You invoke this by typing `/<name>`, and the agent won’t reach for it on its own." A model-invoked skill: "Type `/<name>`, or the agent reaches for it automatically when a task fits."
- **Trigger boundary.** The index entry: "reach for this when …". Where the skill is confusable with a sibling, name the boundary and link to that sibling’s docs page.

## Prerequisites

Optional: include only when the skill needs something in place to be functional; omit the heading entirely otherwise. Covers a **workspace it writes into**, **prior setup**, or **repo-specific tooling**. A stateless skill that runs anywhere has no prerequisites, so drop the section.

## <free-form middle>

One to three short sections, in the skill’s *own vocabulary*, that make it click. Choose whatever headings fit the skill: the loop it runs, the artifact it produces, the fork it makes, the one anti-pattern it kills. There is no prescribed heading; the skills are too heterogeneous for one.

Surface the skill’s **leading word / defining idea**. The reader learns what the skill is, and learns the word they’ll later think with to reach for it.

## Common questions

The questions readers really ask about this skill, each in bold with the answer in the lines beneath it. No sub-headings.

An observed question always beats an invented one, so go and find them before you write any:

- **This repo’s issues.** `gh issue list --search "<skill-name>" --state all`. A question filed twice is a question the page owes an answer to.
- **Git history.** Anything renamed, moved, or behaviourally changed generates a "where did it go?" that the page has to answer.

Where the hunt comes up thin, the section may also carry a question a reader would plainly ask, but **the count stays honest to the evidence**. A well-discussed skill earns six; an obscure one earns one or two, or none at all. Padding a thin skill out to match a rich one is how the section fills with questions nobody has.

Order them by how often each comes up, sharpest first, and say the unflattering thing where it is true. Omit the heading where there is nothing worth answering.

## It’s working if

A few bullets naming what the reader sees when the skill is doing its job. The bar on each is that the reader can check it without opening `SKILL.md`: a signal in their own work, or in the trace in front of them. Include it wherever the tells are crisp; omit the heading where they stay vague.

## Where it fits

Always present. Situate the skill in the system in a sentence or two:

- **Role.** Name it: a **chain step**, a **run-once setup**, **periodic maintenance**, or a **reach-for-it-anytime standalone**. A standalone’s map is one honest sentence, which is far better than omitting the section.
- **Neighbours.** The one or two siblings that matter, each with a because-clause and a link to its docs page.

</page-template>

## Conventions

- Explain the **why**, not the process. The page orients and situates the skill; it never reproduces the `SKILL.md` steps or template dumps: a human choosing a tool does not need the runbook.
- Use the skill’s **leading words** so the page and the skill speak one language.
- **Branches go in a table or a list, never in a paragraph.** Where the page presents a choice, the reader is scanning for the one row that matches their situation.
- Keep the page itself low-load. Spare headings and restated links add work for the reader.

## Done when

- The page exists at `docs/<bucket>/<name>.md`, and no stale page survives a rename, bucket move, or removal.
- `## What it does` states the defining constraint as plain prose.
- `## When to reach for it` states invocation mode and the trigger boundary.
- `## Where it fits` names the role and links to the neighbours that matter.
- A prerequisite is stated where one exists, and the section is absent where none does.
- The middle surfaces the leading word.
- Every multi-way branch is a table or a list.
- The hunt for real questions ran, and `## Common questions` is sized to what it found.
- Every `## It’s working if` bullet is checkable without opening `SKILL.md`.
- The sections appear in the template’s order.
- Every link resolves.
