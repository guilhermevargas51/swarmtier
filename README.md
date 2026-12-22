<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.png">
    <img alt="swarmtier" src="assets/banner-light.png" width="100%">
  </picture>
</p>

**Your Opus plans. Haiku does the volume. Your quota lasts the week.**

A Claude Code plugin that routes every subagent to the cheapest model that gets it right, and proves it with numbers.

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757.svg)](https://docs.claude.com/en/docs/claude-code/plugins)
[![tests](https://github.com/guilhermevargas51/swarmtier/actions/workflows/ci.yml/badge.svg)](https://github.com/guilhermevargas51/swarmtier/actions/workflows/ci.yml)
[![GitHub stars](https://img.shields.io/github/stars/guilhermevargas51/swarmtier?style=flat)](https://github.com/guilhermevargas51/swarmtier/stargazers)
[![HOL Guard](https://img.shields.io/endpoint?url=https%3A%2F%2Fhol.org%2Fapi%2Fregistry%2Fbadges%2Fplugin%3Fslug%3Dguilhermevargas51%252Fswarmtier%26metric%3Dtrust)](https://hol.org/registry/plugins/guilhermevargas51%2Fswarmtier)

![demo](assets/demo.gif)

## The problem

In the usage data below, very little of the bill is the model thinking. Measured on one heavy-usage account over 30 days ([method](docs/cost-map.md#4-measured-shares-of-spend)):

- **Tool results are about 69% of all spend** (file reads about 27%, shell output about 26%). Reasoning is about 0.1%, replies about 2.6%.
- **Idle gaps are the largest single line** on the usage panel. Come back after the cache expires and the whole conversation is rewritten.
- **Haiku under 100k of context does about 27x the work of Opus per unit of quota** (about 14x Sonnet). Measured with the 5.5 models.

These are proportions from one account. Your mileage will vary; [measure your own](docs/cost-map.md#5-how-to-measure-your-own).

In [How We Build Effective Agents](https://ai.engineer/talks/effective-ai-agents), Barry Zhang (Anthropic) leaves budget-awareness as an open question: how do you explain and enforce a time, money or token budget to an agent? swarmtier is one practical answer for Claude Code. Every dispatch must state its effort, the quota reading carries its age, and swarms are sized to stay under the small-model ceiling.

## Quick start

```
/plugin marketplace add guilhermevargas51/swarmtier
/plugin install swarmtier@swarmtier
```

Requires Python 3.10+ on your PATH as `python`. Windows, macOS and Linux.

Optional second step: give your orchestrator the rules. Copy [`templates/CLAUDE.md`](templates/CLAUDE.md) into your project's `CLAUDE.md`, and [`templates/config.example.toml`](templates/config.example.toml) to `swarmtier.toml` in the project root (every key is optional).

**What you'll see.** Dispatch a subagent without `effort` and the `require-effort` hook blocks the call and tells the model how to fix it:

```
DISPATCH WITHOUT EFFORT. Choose model + effort for THIS task and repeat the call:
  extract / count / list / summarize        -> model haiku,  effort low
  classify / check against a ready criterion -> sonnet,      effort low
  code / script / edit / analysis           -> sonnet,       effort medium
  ...
Write the dispatch line first: scenario - quota - agent/model + effort - why - who reviews.
```

Make a mistake once, record it, and the next similar prompt arrives with the lesson attached:

```
LESSONS LEARNED - we already got this wrong before. Read before acting:
  - [inline python in heredoc] heredoc python breaks on Windows quoting; write a temp .py file instead
```

## Dashboard

A live board of every dispatch, read from the ledger. It runs on your machine only (127.0.0.1) and changes nothing.

```
python -m dashboard                 # port from swarmtier.toml (dashboard_port), default 8790
python -m dashboard --port 9000
python -m dashboard --ledger path/to/ledger.jsonl
```

![swarmtier dashboard](assets/dashboard.png)

## What's inside

| Component | What it does | Cost it prevents |
|---|---|---|
| `hooks/require-effort.py` | Blocks any `Agent` call with no `effort`; refuses `max` on Sonnet (configurable) | A subagent silently inheriting the session's effort |
| `hooks/delegation-ledger.py` | Records every dispatch, wait and failure | Delegation that nobody can audit |
| `dashboard/` | Live board of every dispatch from the ledger | Delegation nobody can see |
| `hooks/cold-cache.py` | On the first prompt after an idle gap longer than the cache TTL, says so and counts cold returns per day | Paying the full-context rewrite twice |
| `hooks/cold-cache-watch.py` | At the end of a big turn, reminds you to checkpoint and `/compact` before stepping away | The rewrite on the way back |
| `hooks/lesson-inject.py` | Adds up to 3 relevant past lessons to the prompt before the model acts | Repeating a mistake already paid for |
| `hooks/lesson-capture.py` | Collects failed shell commands as lesson candidates and reminds you to record them | Failures that teach nothing |
| `hooks/user-correction.py` | Spots correction language ("that is wrong", "I told you") and injects a verify-at-the-source protocol | Fixing the symptom and missing the family of errors |
| `core.quota` | Stores the percentages you copy from `/usage`, with their age | Dispatching on a stale reading |
| `core.budget` | Prices your local transcripts at API list prices | Cutting where the spend is not |
| `core.swarm_split` | Slices material into batches under the Haiku ceiling | Haiku batches above 100k, where work per quota drops about 5x |
| `core.learning`, `core.ledger` | Lesson store and delegation record behind the hooks | Lessons that live only in chat |
| `agents/triage` (Haiku) | Classify, extract, count against a criterion you provide | Using Sonnet or Opus for volume |
| `agents/executor` (Sonnet) | Scripts and edits with a check; stops and escalates when the same check fails twice | Expensive retries on hard tasks |
| `agents/vision-reader` (Sonnet) | Transcribes images literally, marks what it cannot read | Interpretation mixed into transcription |
| `agents/reviewer` (Sonnet) | Checks work it did not write against the open source, with `file:line` | Authors approving their own output |
| `skills/dispatch-by-cost` | The dispatch line, the cost map, control points | Choosing a model by habit |
| `skills/swarm-split` | When and how to fan out to parallel Haiku | Swarms that do not divide or cannot be verified |
| `skills/improve-skills` | Folds lessons back into the skill step that caused them | Lessons parked in a footer |

## How it works

```mermaid
flowchart LR
    O["Orchestrator<br/>(Opus: plans, decides, closes)"] --> D["Dispatch line<br/>scenario · quota · model + effort · why · reviewer"]
    D -->|volume, checkable| H["Haiku low, swarm<br/>(triage)"]
    D -->|code, scripts| S["Sonnet medium<br/>(executor)"]
    D -->|images| V["Vision reader"]
    S -.->|when Sonnet is stuck| P["Opus low<br/>(subagent)"]
    H --> R["Sonnet low<br/>(reviewer)"]
    S --> R
    V --> R
    P --> R
    R -->|findings| O
    R --> L["Ledger"]
    L --> E["Lesson engine"]
    E -->|injected into the next prompt| O
```

![Chart: intelligence index against cost per task for 15 model and effort pairs. In the map: Haiku low (17.2, $0.18), Sonnet low (45.9, $0.55), Sonnet medium (49.1, $0.73), Opus low (58.7, $1.42) and Opus medium (58.9, $1.58).](assets/cost-chart.svg)

Each point is one model at one effort, from public benchmark data. Up is a better score, left is cheaper, and the cost axis is a log scale. The five large points are the ones we use. The same numbers are in [the cost map](#the-cost-map).

The longer version, including governance, is in [docs/architecture.md](docs/architecture.md).

## The dispatch line

One line the orchestrator writes before every delegation. It forces three decisions that otherwise get skipped: who does the work, at what effort, and who reviews.

```
Scenario X · 5h N% / week N% (Nx pace) · -> agent/model + effort · why · who reviews
```

```
Scenario A · 5h 32% / week 58% (1.4x pace) · -> executor/Sonnet + medium · code with a test, week is over pace so no Opus subagent · reviewed against the test and one run of the real input
```

Fields and more examples: [docs/dispatch-line.md](docs/dispatch-line.md). The enforced part is `effort`.

## The cost map

Public benchmark data (Artificial Analysis, Intelligence Index v5.1, read 2026-12-21). The index scale changed, so these numbers do not compare with the earlier table.

- Haiku only in low, for mechanical work in batches of up to about 60k tokens.
- Sonnet low to classify and check. It scores above Haiku high or xhigh and costs less.
- Sonnet medium for code and analysis.
- Opus low when Sonnet is stuck. It scores above Sonnet high for about the same cost.
- Opus medium for the main session. High or xhigh only for very critical work.
- Sonnet at high or more, and max on any model, are off the map.

| Model - effort | Index | $ per task | Hallucination | Output tokens per task |
|---|---:|---:|---:|---:|
| Haiku 5.5 low | 17.2 | $0.18 | 40% | 40k |
| Haiku 5.5 medium | 22.1 | $0.46 | 40% | 70k |
| Haiku 5.5 high | 26.3 | $0.84 | 39% | 109k |
| Haiku 5.5 xhigh | 31.2 | $1.33 | 39% | 164k |
| Haiku 5.5 max | 34.1 | $2.28 | 34% | 281k |
| Sonnet 5.6 low | 45.9 | $0.55 | 42% | 25k |
| Sonnet 5.6 medium | 49.1 | $0.73 | 43% | 32k |
| Sonnet 5.6 high | 54.2 | $1.40 | 39% | 57k |
| Sonnet 5.6 xhigh | 57.4 | $2.80 | 39% | 100k |
| Sonnet 5.6 max | 59.1 | $7.82 | 35% | 221k |
| Opus 5.6 low | 58.7 | $1.42 | 36% | 31k |
| Opus 5.6 medium | 58.9 | $1.58 | 35% | 34k |
| Opus 5.6 high | 61.2 | $2.12 | 35% | 45k |
| Opus 5.6 xhigh | 62.0 | $3.35 | 36% | 68k |
| Opus 5.6 max | 64.8 | $11.37 | 31% | 199k |

Sources and details: [docs/cost-map.md](docs/cost-map.md).

## Budget meter

```
python -m core.budget                          # last 7 days
python -m core.budget --since 2026-12-18 --top 10
python -m core.budget --reset-weekday fri --reset-hour 2 --weekly-percent 40
```

It reads the Claude Code transcripts on your machine and prices them at API list prices: spend by model, conversation versus subagents, how much was context re-read, context written and answer, and the most expensive dispatches. With your weekly reset day and the percent shown by `/usage`, it estimates what 1% of your week is worth. Read-only, no network, no credentials. The price table is dated and sits at the top of [`core/budget.py`](core/budget.py).

What we learned from it (one user, 4 days): the main conversation was about 80% of the spend, and 88% of that was context re-read and written. Only about 12% was the answer. The context of your main conversation usually weighs more than the subagents, so `/compact` saves more than lowering the effort.

## Quota

swarmtier does not read your quota; you tell it. Copy the two percentages from `/usage`:

```
python -m core.quota set --5h 42 --week 64
python -m core.quota show
```

```
5h window: 42.0%   weekly: 64.0%   (age 0s)   weekly pace: unknown
```

swarmtier never reads your token or credentials, and the code makes no network calls. The reading is a number you typed, stored locally with a timestamp, so a stale one can be recognized as stale. See [SECURITY.md](SECURITY.md).

## FAQ

<details>
<summary>Is this official from Anthropic?</summary>

No. swarmtier is an independent community project that works with Claude Code. It is not made, endorsed, or supported by Anthropic.
</details>

<details>
<summary>Does it work without Haiku?</summary>

Yes. Haiku saves the most, but the pieces are independent: the effort hook, the cold-cache warning, the ledger and the lesson engine do not need it. Without Haiku, point `triage` at Sonnet low and expect the swarm to cost more.
</details>

<details>
<summary>Where is my data stored?</summary>

Locally, in `data_dir` from your config, or `~/.swarmtier` (override with `SWARMTIER_HOME`). That holds the ledger, lessons and session timestamps. swarmtier itself sends nothing anywhere.
</details>

<details>
<summary>Can I trust the cost numbers?</summary>

The model and effort table comes from public Artificial Analysis pages, with date and source. The spend shares were measured on one account and are given only as proportions. Yours will differ; [docs/cost-map.md](docs/cost-map.md) shows how to measure them.
</details>

<details>
<summary>How do I turn off a hook?</summary>

Remove or comment its entry in `hooks/hooks.json`, or disable the plugin. To exempt only some agents from the effort check, list them in `exempt_agents`.
</details>

More in [docs/faq.md](docs/faq.md). Worked examples with commands: [examples/README.md](examples/README.md).

## Contributing

One pull request, one change. Run the tests and the privacy scan first. Details in [CONTRIBUTING.md](CONTRIBUTING.md).


## License

[MIT](LICENSE)

[🇧🇷 Leia em português](README.pt-BR.md)
