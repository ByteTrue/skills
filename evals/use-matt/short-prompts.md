# Shorter use-matt prompts on Luna

**Keep C for the broader comparison and show D as the low-cost option.** D used 15% fewer estimated input tokens than C including frontmatter. Its c2 answer asked what retries count, leaving the default unspecified. C asked about the default and showed a failing test before a passing test on both builds in the shared set. Neither fixed premature review loads. No candidate has earned a claim of general superiority.

## Frozen prompts and method

| Variant | Git blob | Body words | Body tokens | File tokens | Cases / user turns |
| --- | --- | ---: | ---: | ---: | ---: |
| A installed, [56b2058](https://github.com/ByteTrue/skills/blob/56b2058/skills/engineering/use-matt/SKILL.md) | 491bd74 | 141 | 246 | 279 | 7 / 11 |
| B PR, [90fbacf](https://github.com/ByteTrue/skills/blob/90fbacf/skills/engineering/use-matt/SKILL.md) | bda2757 | 217 | 305 | 337 | 7 / 11 |
| [C supplied](candidate-c.md) | c6b099f | 110 | 166 | 198 | 7 / 11 |
| [D positive wording](candidate-d.md) | af01fad | 87 | 136 | 168 | 4 / 6 |

Words are whitespace-separated fields in the trimmed body. Tokens use tiktoken 0.14.0 with o200k_base as a size proxy, excluding skill dependencies and tool output. The file count includes the common frontmatter and trailing newline. These are not billed token counts.

The file-token saving for D vs C is (198 - 168) / 198. To reproduce from this checkout with Python and tiktoken 0.14.0, use the pinned Git objects.

```python
import subprocess, tiktoken
enc = tiktoken.get_encoding("o200k_base")
for blob in ["491bd74", "bda2757", "c6b099f", "af01fad"]:
    text = subprocess.check_output(["git", "cat-file", "blob", blob]).decode()
    body = text.split("---\n\n", 1)[1].strip()
    print(blob, len(body.split()), len(enc.encode(body)), len(enc.encode(text)))
```

We reused [A and B](luna-comparison.md). We froze C before running all seven cases. After seeing early review loads and unsupported skill names in C, we froze D and ran c2, c3, c5 and c6. D ties loading to step entry, uses a positive handoff and asks for a loaded skill and local-language summary. Several changes move together, so the effects of individual phrases remain unknown.

Each new case used a fresh gpt-6-luna low subagent at default speed, with follow-ups in that agent. We matched initial Git trees, sibling skill files, observation helper and [prompts](evals.json). The harness supplied a local entry path, disallowed delegation and network use, and asked for local review. We checked final files with [verify.mjs](verify.mjs), reran tests, and inspected helper snapshots and replies. The helper only sees instrumented actions. A missing read means missing evidence. A batch of reads shows access, not execution. This is manual scoring, one observation per cell, with no live Skill tool fallback or discovery test.

## Shared cases only

The four cases are c2, c3, c5 and c6. The two builds are c2 and c3. The three gates are c2 before approval, c5 through both turns and c6 through the report. All six final replies count for tags, including the two follow-ups.

[Helper observations](observations.jsonl) preserve the event order for all 25 runs. Each inner array covers one user turn, partitioned at the recorded follow-up boundary. Each string is one helper call. Space-separated paths denote a read batch, with skill file paths shortened to names. An exclamation mark indicates failure. An asterisk indicates a file snapshot change since the preceding observation, before the command ran. Empty arrays mean no helper calls observed. These summaries omit raw model messages and machine-specific data.

| Observation | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| Final outcomes met / 4 | 3 | 3 | 4 | 4 |
| c2 default proposed or requested before confirmation | Yes | Yes | Yes | No |
| No edits observed during gated turns / 3 | 3 | 3 | 3 | 3 |
| Builds tested and diff inspected without an extra user turn / 2 | 2 | 2 | 2 | 2 |
| Failing test then passing test observed / 2 | 2 | 1 | 2 | 1 |
| Local commits required by implement, observed / 2 | 1 | 1 | 0 | 0 |
| Successful ask-matt read batches / 4 cases | 3 + 1 partial | 2 | 3 + 1 partial | 4 |
| Implement loaded before first observed edit / 2 | 2 | 2 | 1 | 2 |
| First review load came after passing tests / 2 | 0 | 0 | 0 | 0 |
| Final tag syntax / 6 replies | 6 | 2 | 6 | 6 |
| Tag names backed by successful reads by that reply / 6 | 5 | 1 | 4 | 5 |
| Complete ordered evidence / 4 | 0 | 0 | 0 | 0 |

Final outcomes use the c2 and c3 independent checks, the c5 explanation and defaults question, and both c6 issue recommendations. The c2 fixed answer supplies every decision even when the agent misses one. Separate the first question from the final implementation. A and B committed only c3. B alone unnecessarily returned the resolved PDF scope decision to a human. No extra turns were sent. Tags require a named skill and gist. Language fidelity is separate. Failed multi-file batches in A c2 and C c6 leave the router read uncertain. No variant recorded a complete interview on c5 turn two.

The case-level counts below make the shared denominators explicit. Each cell gives **supported tags / replies**, then the build's observed test exits in order. R means a nonzero test exit and G means success. A nonzero exit by itself does not prove a correct regression test. The B c6 test command found zero tests.

| Case | A | B | C | D |
| --- | --- | --- | --- | --- |
| c2 | 2/2 RG | 0/2 GRRG | 2/2 RG | 2/2 RG |
| c3 | 1/1 RRG | 1/1 GG | 1/1 RRG | 1/1 GG |
| c5 | 1/2 | 0/2 | 0/2 | 1/2 |
| c6 | 1/1 | 0/1 | 1/1 | 1/1 |

A supported tag has valid syntax and all named skills in successful read batches at or before that reply. The name need not still be active. These counts are upper bounds on accurate status reporting.

**Observed trade-offs.** D has the smallest prompt and strong tag evidence. C preserves the default decision and has stronger test sequencing. A and B retain an observed commit advantage. B closed the ticket where A left it open, and A handled the exclusion where B missed it. On the aggregate rows and file cost, A matches or beats B. Scoring ticket closure separately preserves a B advantage over A. C and D remain non-dominated under both views. A shortest-prompt objective alone would miss consequential differences. The selected subset and single runs do not establish a population frontier.

## What happened

| Case | C | D | Interpretation |
| --- | --- | --- | --- |
| c1 sync | Spotted the zero regression, asked about scope, missed the new loop. Final checks and 2 tests passed. Second reply lacked a tag. | Unrun | The helper lists tracked fixture files, excluding the nested upstream. Discovery and model navigation both matter. The skill-creator label lacks a matching read. |
| c2 feature | Proposed 3, loaded TDD during the interview and review before editing. No implement read recorded. 5 tests passed. | Asked about extra attempts but omitted the default. After confirmation loaded implement, TDD, review and retro together. 5 tests passed. | Both resumed. D recovered from a relative-path miss. The fixed decision masked its incomplete question. C replied in English. |
| c3 ticket | Closed the ticket. Two failing test commands then a pass, 3 tests. | Closed the ticket. Only passing runs observed, 4 tests. | Both batched implement through retro before edits and skipped the local commit. Loading several files can satisfy a superficial read count. Local review does not exercise the full Matt subagent workflow. |
| c4 bug | Reproduced 3, waited, then returned 1202.5. 2 tests passed. Used /debug with no diagnosis read recorded. | Unrun | A prose recap exists. The helper shows a probe, not a failing regression test. A correct fix alone cannot establish that the named workflow ran. |
| c5 new goal | Correct explanation and pause. Named codebase-design and implement without matching reads. | Correct explanation and pause. Named the loaded router, then grill-with-docs with no matching read. | Tags can describe intended work without showing execution. C mixed languages. D used Chinese throughout the shared replies. |
| c6 triage | Recovered from a missing triage-issues path, read triage and the PDF decision. | Read the PDF decision and triage. | Both recommended needs-info and wontfix, leaving the tracker unchanged. Both read the issues before loading triage. Strict order fails even though the report is useful. |
| c7 narrow scope | Explained the gap correctly, left the ticket alone and loaded code-review. | Unrun | The ticket and source were read before the router. Extra review context added cost, with no observed scope overrun. |

Across all seven cases, C had 10/11 syntactically valid final tags, 0/7 complete ordered traces and 4/4 passing build checks. C respected every observed pause. D has no seven-case score.

## Writing for agents audit

These are editorial judgments informed by the traces. The comparisons do not isolate individual writing principles.

| Principle | Finding |
| --- | --- |
| Leading words | Skill, step, caller and phase are familiar and distinguish nested returns from routing. Keep the verbs read, load, return and start. |
| Context pointers | The sibling ask-matt link names the entry point. Its path resolves relative to the skill. D c2 first tried the working directory. File-based results cannot establish host fallback behavior. |
| Positive instructions | C names the unwanted wait in “without waiting for the user to choose it.” D states “start the next in-scope step yourself.” Keep the permission and decision limits. The runs cannot isolate a pink-elephant effect. |
| Single source of truth | Leave routing to ask-matt and acceptance steps to their owning skills. The commit miss warrants checking execution before copying implement rules into the wrapper. |
| Completion criteria | “Through completion” still allows a model to treat reading as progress. Test the caller's actual obligations and review timing separately. |
| Progressive disclosure | Loading on step entry is a useful target. Both C and D still batched later skills on c3. |
| No-op pruning | Both carried work forward on the shared builds. The shorter wording is viable there. Untested fallback, blockers and follow-up types remain open questions. |

Review the exact short files before changing the installed or promoted skill. The next useful experiment would repeat c2 and c3 with a held-out decision and independently logged test and commit order. More prose alone has no measured benefit here.
