# Cost map

Which model and effort for which work, and the numbers behind the choice.
Used by [templates/CLAUDE.md](../templates/CLAUDE.md) and the dispatch line ([dispatch-line.md](dispatch-line.md)).

## 1. Public benchmark: model x effort

Source: Artificial Analysis, Intelligence Index v5.1, pages
`artificialanalysis.ai/models/claude-{opus-5-6,sonnet-5-6,haiku-5-5}`, read on 2026-12-21.
**The index scale changed**: these numbers do not compare with the earlier table (v4.3.2, read 2026-10-07).
Cost per task is Artificial Analysis's benchmark cost, not a measurement of any user's spend.
Hallucination is AA-Omniscience: of the questions the model did not know, how many it answered anyway (lower is better).
Re-check the pages before relying on these numbers; they change with each release.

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

## 2. What the numbers decide

1. **Sonnet 5.6 low (45.9, $0.55) scores above Haiku high (26.3, $0.84) and xhigh (31.2, $1.33) and costs less.**
   Haiku stays in low, for mechanical work.
2. **Sonnet 5.6 medium (49.1, $0.73) is the default for code and analysis.**
3. **Opus 5.6 low (58.7, $1.42) scores above Sonnet high (54.2, $1.40) for about the same cost.** Sonnet at
   high or more is off the map.
4. **Opus 5.6 low and medium are almost tied** (58.7 vs 58.9, low is about 10% cheaper). High adds 2.3 points
   for 34% more cost, so keep it and xhigh for very critical work.
5. **max is off the map** on every model.
6. **Lower hallucination is not knowing the facts.** Facts that must be exact stay with the orchestrator
   checking the source.

Haiku's benchmark cost includes long tasks, and above 100k tokens of context it is priced 5x higher, so batches
of up to about 60k tokens come out cheaper than the table.

The resulting map (also in the template):

| Work | Model - effort |
|---|---|
| mechanical work in batches up to ~60k tokens: extract, count, list, summarize | Haiku - low (swarm if it splits) |
| classify or check against a ready criterion | Sonnet - low |
| code, script, tooling, analysis | Sonnet - medium |
| Sonnet is stuck, or a subagent needs more intelligence | Opus - low |
| risky claim, decision, talking to the user | Opus, main session in medium |
| very critical only | Opus - high or xhigh |

Off the map: Haiku above low, Sonnet at high or more, and max on any model.

## 3. Quota is a separate currency from price

Quota (the 5-hour and weekly windows of a subscription) is not priced like the API. Method: measured on one
heavy-usage Claude Code account over 30 days from the usage dashboard; your numbers will differ (see
"How to measure your own"). Measured with the 5.5 models. The same quota pool yielded very different amounts of work per model:

| Pool | Relative work per unit of quota |
|---|---|
| Opus | 1x (baseline) |
| Sonnet | about 2x |
| Haiku, context above 100k | about 5.5x |
| Haiku, context up to 100k | **about 27x** (about 14x Sonnet) |

So Haiku below 100k of context is the cheapest unit of work by a wide margin, which is why the swarm is capped at
about 60k tokens per agent ([architecture.md](architecture.md) describes the governance side; the cap lives in
[config.example.toml](../templates/config.example.toml) as `swarm_max_tokens`).

## 4. Measured shares of spend

Method: measured on one heavy-usage Claude Code account over 30 days from the usage dashboard. They are shares,
not dollar amounts, and your numbers will differ; see "How to measure your own" below.

| Finding | Share |
|---|---|
| Tool results (file reads plus shell output) | about 69% of all spend (reads about 27%, shell about 26%) |
| Model reasoning | about 0.1% |
| Model replies | about 2.6% |
| Cache churn from idle gaps | the largest single line of the panel, larger than model switches |
| Messages above 150k of context | about 94% of usage |
| Most expensive messages | all one-word messages ("go", "hi", "."): tiny prompt, huge cache rewrite |

What each one drives in swarmtier:

- 69% in tool results -> "the orchestrator never reads big files" and the Haiku summarizer rule.
- Idle gaps -> the `cold-cache` hook and the "checkpoint and compact before leaving" rule.
- One-word messages -> "the return must bring work".
- Model switches -> "never switch model mid-session; test a new model in a new session".

## 5. How to measure your own

`python -m core.budget` reads your local transcripts and does steps 2 and 3 for you, at API list prices.

1. Take your usage export or panel for a fixed window (30 days is enough).
2. Split cost by **component**: cache reads, cache writes, tool results, assistant text, reasoning.
3. Find the **ten most expensive messages** and read their length. If they are very short, the cost is cache, not the prompt.
4. Sum **idle gaps**: consecutive messages in one session separated by more than the cache TTL
   (`cache_ttl_minutes`, default 60). Price each as one full-context cache rewrite.
5. Count **model switches** inside sessions and price each as a cache rewrite as well.
6. Compare shares, not totals. The shares transfer between users; absolute amounts do not.
7. Re-measure after one week of using swarmtier and compare the same shares.

Do not publish a dollar figure from your own usage; keep it in proportions.
