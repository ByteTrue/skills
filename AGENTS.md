Skills are organized into bucket folders under `skills/`:

- `engineering/`: daily code work
- `productivity/`: daily non-code workflow tools
- `misc/`: kept around but rarely used, not promoted
- `in-progress/`: beta: public on purpose, feedback wanted
- `deprecated/`: no longer used

Every skill in `engineering/` or `productivity/` (the **promoted** buckets) must have a reference in the top-level `README.md` and an entry in `.claude-plugin/plugin.json`'s `skills` array (which also determines the `Bytetrue Skills` group in `npx skills`). Skills in `misc/`, `in-progress/`, and `deprecated/` do not appear in either.

Run `claude plugin validate .` after touching `.claude-plugin/plugin.json` or `.claude-plugin/marketplace.json`.

Each skill entry in the top-level `README.md` must link the skill name to its `SKILL.md`.

Each bucket folder has a `README.md` that lists every skill in the bucket with a one-line description, with the skill name linked to its `SKILL.md`. The promoted buckets’ `README.md`s and the top-level `README.md` group entries into **User-invoked** and **Model-invoked**; non-promoted bucket `README.md`s use a flat list.

Skills in `engineering/` and `productivity/` also have a human-facing docs page at `docs/<bucket>/<skill-name>.md` (the docs tree mirrors those two bucket folders under `skills/`). When you add, rename, or change the behaviour of a skill in `engineering/` or `productivity/`, create or re-sync its docs page following [.agents/writing-docs.md](./.agents/writing-docs.md). Skills in the non-promoted buckets (`misc/`, `in-progress/`, `deprecated/`) get no docs page.

Every `SKILL.md` is either user-invoked or model-invoked. See [.agents/invocation.md](./.agents/invocation.md) when choosing invocation mode, writing frontmatter, or declaring dependencies between skills.

Behavioral regression suites live under `evals/<skill-name>/`; run a skill’s suite whenever you change its behaviour.
