---
id: LN-0022
title: "Why does Qwen4 decode 32% slower with top-k and top-p at 8 clients?"
subtitle: "On Luoke Engine (M3 Ultra 256 GB), one sort for both filters is 22.4% and 25.5% faster at 4 and 8 clients; at 1 the ranges overlap. The MTP head adds 33%."
date: 2026-12-31
updated: 2026-12-31
type: 测量
category: model-engineering
confidence: 初步
topics: [Engine performance, Decoding, Concurrency]
models: [Qwen4-35B-A3B-oQ3e-mtp, Qwen3.5-9B-4bit]
hardware: [M3 Ultra 256 GB, M6 32 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/luokelabs/luoke-engine
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/174
  - https://github.com/Keith-CY/mlx-rt/pull/165
  - https://github.com/ml-explore/mlx
supersedes: []
datasets: []
cover: ../../../assets/LN-0022/cover.svg
lang: en
summary: "Decoding benchmarks usually run greedy, but real requests set top-k and top-p. On Luoke Engine on an M3 Ultra 256 GB, Qwen4-35B-A3B with both filters on decodes 14.1%, 27.5% and 32.3% slower than greedy at 1, 4 and 8 concurrent requests. Sorting once for both filters and batching the rows makes 4 and 8 concurrent requests 22.4% and 25.5% faster; at 1 the difference is within run-to-run variation. With its prediction head on, Qwen4 decodes single requests 33% faster."
---

> A model engineering note from Luoke Labs. Decoding speed is usually benchmarked at temperature 0, but most real requests set sampling parameters. This note measures two things that set decoding speed on [Luoke Engine](https://github.com/luokelabs/luoke-engine): how much top-k and top-p cost and how much of that can be recovered, and how much Qwen4's multi-token prediction (MTP) head adds. Both changes are in the underlying runtime, MLX RT ([#174](https://github.com/Keith-CY/mlx-rt/pull/174), [#165](https://github.com/Keith-CY/mlx-rt/pull/165)).

## Conclusions

- **The cost of sampling grows with concurrency: with top-k and top-p on, Qwen4-35B-A3B decodes 14.1%, 27.5% and 32.3% slower than greedy at 1, 4 and 8 concurrent requests.** Measured on Luoke Engine before the change, on an M3 Ultra 256 GB at temperature 0.7, top-k 20 and top-p 0.8; Qwen3.5-9B-4bit is 6.8%, 12.7% and 23.9% slower. The forward pass batches the requests, but sampling ran row by row, and a row with both filters sorted the whole vocabulary twice.
- **With one sort for both filters and sampling batched across rows, Qwen4 is 22.4% and 25.5% faster at 4 and 8 concurrent requests; at 1 the difference is within run-to-run variation.** Throughput goes from 183.6 to 224.8 tokens/s at 4 and from 185.6 to 233.0 at 8, with the minimum after the change above the maximum before it. At 1 it goes from 105.8 to 111.0 (+4.9%), the ranges overlap, and greedy moved by 4.4% in the same runs. Every greedy configuration has overlapping ranges, and temperature-0 requests return identical text before and after (6 of 6 per model).
- **With the prediction head on, Qwen4 decodes single requests 33% faster on an M3 Ultra 256 GB and 34% faster on an M6 32 GB than with it off.** On today's engine that is 127.8 against 96.2 and 58.6 against 43.7 tokens/s, with 1.67 tokens settled per step on average. Moving the step that carries one draft token onto a single convolution kernel takes the M3 Ultra from 123.6 to 127.9 tokens/s (+3.5%, ranges do not overlap); on the M6, 58.3 to 58.8, the ranges overlap.

## Data

Three terms. **Before** and **after** are the same Luoke Engine code with only the underlying runtime pinned to the commit before or after the change. **Today's engine** is the current main branch. In the sampled configurations, "temperature only" is temperature 0.7, "top-k" adds top-k 20, "top-p" adds top-p 0.8, and "top-k + top-p" adds both. Greedy is temperature 0.

### 1. The cost of sampling grows with concurrency

![Decoding speed of Qwen4-35B-A3B on Luoke Engine before the change at 1, 4 and 8 concurrent requests, greedy vs. both filters on](../../../assets/LN-0022/fig1-sampling-cost-en.svg)

Same engine, same prompts; only the sampling parameters in the requests change. Each client generates 200 tokens. The tables report tokens/s summed across clients, the median of 6 runs per configuration, with the gap to greedy at the same concurrency in parentheses. Everything in this section is the "before" build. Qwen4-35B-A3B runs with the engine's defaults, prediction head on.

| Setting (Qwen4-35B-A3B, before, tokens/s) | 1 client | 4 clients | 8 clients |
|---|---|---|---|
| Greedy (temperature 0) | 123.1 | 253.1 | 274.1 |
| Temperature only | 118.9 (−3.4%) | 239.2 (−5.5%) | 254.1 (−7.3%) |
| top-k 20 | 112.5 (−8.6%) | 217.1 (−14.2%) | 227.9 (−16.9%) |
| top-p 0.8 | 110.0 (−10.6%) | 205.1 (−19.0%) | 202.3 (−26.2%) |
| top-k 20 + top-p 0.8 | 105.8 (−14.1%) | 183.6 (−27.5%) | 185.6 (−32.3%) |

Qwen3.5-9B-4bit has no prediction head and emits one token per row per step:

| Setting (Qwen3.5-9B-4bit, before, tokens/s) | 1 client | 4 clients | 8 clients |
|---|---|---|---|
| Greedy (temperature 0) | 117.2 | 291.6 | 535.8 |
| Temperature only | 116.8 (−0.3%) | 286.7 (−1.7%) | 523.4 (−2.3%) |
| top-k 20 | 114.3 (−2.5%) | 272.7 (−6.5%) | 477.2 (−10.9%) |
| top-p 0.8 | 111.8 (−4.6%) | 265.6 (−8.9%) | 448.4 (−16.3%) |
| top-k 20 + top-p 0.8 | 109.2 (−6.8%) | 254.6 (−12.7%) | 407.5 (−23.9%) |

What the tables show:

- On both models, sampling takes a larger share as concurrency rises. With both filters on, Qwen4 goes from −14.1% at 1 client to −32.3% at 8, and Qwen3.5 from −6.8% to −23.9%.
- With both filters on, Qwen4 at 8 clients produces barely more than at 4: greedy goes from 253.1 to 274.1 tokens/s (+8.3%), both filters only from 183.6 to 185.6 (+1.1%).
- A single filter costs too: at 8 clients, Qwen4 is 16.9% slower with top-k alone and 26.2% slower with top-p alone; temperature alone, with no filter, is 7.3% slower.

**How it worked before.** The forward pass batches the rows of a step (one row per request in the batch). Sampling did not: each sampled row (temperature above zero) was processed on its own, with its own softmax, sort, cumulative sum, noise and argmax, and the results were stacked at the end. A row with both top-k and top-p sorted the 248,320 logits of the vocabulary twice: once to find the k-th largest logit, once to order the probabilities. Sampling time grew with the number of rows while the batched forward pass grew much more slowly, so sampling took a larger share at higher concurrency.

### 2. After: one sort for both filters

![Decoding speed before and after with both filters on at 1, 4 and 8 concurrent requests, Qwen4-35B-A3B and Qwen3.5-9B-4bit](../../../assets/LN-0022/fig2-before-after-en.svg)

Two changes:

- The logits are sorted once and both filters use that order: top-k reads the k-th largest logit from it, and top-p accumulates probability along it. With top-k alone the sort is the same as before; with neither filter there is no sort.
- All sampled rows in a step are processed together: one graph over `[rows, vocabulary]`, with each row's temperature, top-k, top-p and min-p as a column. A row that leaves a filter unset gets a value that filters nothing.

Greedy rows are untouched; a step with only greedy rows is still a single argmax. This is the default path, with no flag to toggle it.

The three builds alternated: 2 server launches per build, 3 runs per launch, so each configuration has 6 values, reported as median [min–max] in tokens/s summed across clients. "Change" compares the median after with the median before; where the before and after ranges intersect, the cell says "ranges overlap".

Qwen4-35B-A3B (prediction head on):

| Setting | Clients | Before | After | Change | Today's engine |
|---|---|---|---|---|---|
| greedy | 1 | 123.1 [119.8–128.2] | 128.5 [127.0–129.6] | +4.4%, ranges overlap | 124.3 [117.7–130.6] |
| temperature only | 1 | 118.9 [114.9–123.7] | 121.2 [117.7–126.3] | +1.9%, ranges overlap | 119.4 [116.9–122.7] |
| top-k | 1 | 112.5 [109.3–117.0] | 115.9 [114.2–124.2] | +3.0%, ranges overlap | 113.7 [110.3–119.2] |
| top-p | 1 | 110.0 [106.8–116.7] | 111.4 [108.7–118.3] | +1.3%, ranges overlap | 113.6 [107.8–120.0] |
| top-k + top-p | 1 | 105.8 [102.2–110.6] | 111.0 [108.7–114.5] | +4.9%, ranges overlap | 114.3 [109.1–117.7] |
| greedy | 4 | 253.1 [244.5–257.0] | 248.0 [247.4–262.2] | −2.0%, ranges overlap | 256.1 [249.0–260.2] |
| temperature only | 4 | 239.2 [237.7–242.7] | 242.5 [233.5–251.3] | +1.4%, ranges overlap | 240.9 [239.6–246.4] |
| top-k | 4 | 217.1 [213.9–218.0] | 230.7 [224.7–237.0] | +6.3% | 228.5 [222.7–245.6] |
| top-p | 4 | 205.1 [199.4–208.8] | 224.4 [218.3–232.2] | +9.4% | 226.3 [223.7–232.1] |
| top-k + top-p | 4 | 183.6 [178.1–185.7] | 224.8 [223.7–226.5] | +22.4% | 222.3 [218.1–224.9] |
| greedy | 8 | 274.1 [269.5–275.7] | 276.0 [271.3–278.6] | +0.7%, ranges overlap | 272.7 [268.9–275.9] |
| temperature only | 8 | 254.1 [252.4–257.2] | 262.6 [254.9–267.4] | +3.3%, ranges overlap | 256.7 [253.4–260.2] |
| top-k | 8 | 227.9 [222.9–229.2] | 241.7 [238.8–248.6] | +6.1% | 236.2 [235.0–240.4] |
| top-p | 8 | 202.3 [200.7–206.2] | 232.4 [226.2–239.4] | +14.9% | 227.5 [224.5–230.4] |
| top-k + top-p | 8 | 185.6 [181.6–189.3] | 233.0 [229.1–237.0] | +25.5% | 226.5 [226.2–228.3] |

Qwen3.5-9B-4bit:

| Setting | Clients | Before | After | Change | Today's engine |
|---|---|---|---|---|---|
| greedy | 1 | 117.2 [116.9–117.7] | 117.8 [117.5–118.6] | +0.5%, ranges overlap | 117.5 [117.3–117.7] |
| temperature only | 1 | 116.8 [116.5–117.2] | 117.2 [116.9–118.0] | +0.3%, ranges overlap | 117.1 [116.8–117.1] |
| top-k | 1 | 114.3 [113.9–114.5] | 114.6 [114.5–115.5] | +0.3%, ranges overlap | 114.5 [114.3–114.7] |
| top-p | 1 | 111.8 [111.3–111.8] | 112.1 [111.7–112.8] | +0.3%, ranges overlap | 111.9 [111.7–112.1] |
| top-k + top-p | 1 | 109.2 [108.8–109.3] | 111.9 [111.7–112.7] | +2.5% | 111.9 [111.7–112.1] |
| greedy | 4 | 291.6 [286.0–292.0] | 291.7 [291.2–292.1] | 0.0%, ranges overlap | 291.7 [290.7–291.9] |
| temperature only | 4 | 286.7 [286.5–287.2] | 288.9 [288.3–289.1] | +0.8% | 289.2 [288.8–289.3] |
| top-k | 4 | 272.7 [272.0–273.1] | 280.9 [280.4–281.2] | +3.0% | 280.4 [279.0–281.1] |
| top-p | 4 | 265.6 [265.4–266.0] | 275.1 [274.7–275.5] | +3.6% | 274.8 [274.6–275.0] |
| top-k + top-p | 4 | 254.6 [254.0–254.7] | 274.6 [274.2–275.1] | +7.9% | 274.7 [274.4–275.4] |
| greedy | 8 | 535.8 [534.5–541.0] | 536.2 [534.0–542.6] | +0.1%, ranges overlap | 539.7 [538.8–545.7] |
| temperature only | 8 | 523.4 [521.7–528.4] | 523.9 [523.3–525.1] | +0.1%, ranges overlap | 526.7 [526.1–528.4] |
| top-k | 8 | 477.2 [476.1–478.9] | 506.3 [505.1–507.6] | +6.1% | 508.2 [505.5–508.9] |
| top-p | 8 | 448.4 [447.0–450.7] | 489.9 [489.0–490.5] | +9.3% | 493.0 [492.2–494.2] |
| top-k + top-p | 8 | 407.5 [406.9–409.1] | 488.7 [487.1–492.0] | +19.9% | 492.3 [490.3–493.6] |

From these two tables, the gap between both filters on and greedy on the same build:

| Model | Clients | Before | After | Today's engine |
|---|---|---|---|---|
| Qwen4-35B-A3B | 1 | −14.1% | −13.6% | −8.0% |
| Qwen4-35B-A3B | 4 | −27.5% | −9.4% | −13.2% |
| Qwen4-35B-A3B | 8 | −32.3% | −15.6% | −16.9% |
| Qwen3.5-9B-4bit | 1 | −6.8% | −5.0% | −4.8% |
| Qwen3.5-9B-4bit | 4 | −12.7% | −5.9% | −5.8% |
| Qwen3.5-9B-4bit | 8 | −23.9% | −8.9% | −8.8% |

What the tables show:

- **At 4 and 8 clients, configurations with both filters gain the most.** Qwen4 gains 22.4% and 25.5%, Qwen3.5 7.9% and 19.9%, and in each case the minimum after the change is above the maximum before it. The gap to greedy shrinks from −27.5% and −32.3% to −9.4% and −15.6% on Qwen4, and from −12.7% and −23.9% to −5.9% and −8.9% on Qwen3.5.
- **At 1 client the difference on Qwen4 is within run-to-run variation.** Both filters on is 105.8 [102.2–110.6] against 111.0 [108.7–114.5], +4.9%, and the ranges overlap; greedy at the same concurrency runs unchanged code and also moves by +4.4% with overlapping ranges. The gap to greedy is −14.1% before and −13.6% after, unchanged. Qwen3.5 varies far less at 1 client: +2.5%, and the ranges do not overlap (108.8–109.3 against 111.7–112.7).
- **Single-filter configurations are also faster at 4 and 8 clients.** On Qwen4, top-k gains 6.3% and 6.1% and top-p 9.4% and 14.9%; on Qwen3.5, top-k gains 3.0% and 6.1% and top-p 3.6% and 9.3%, none with overlapping ranges. These configurations sort as often as before, so the gain comes from batching the rows.
- **Greedy is unchanged.** The three greedy configurations move between −2.0% and +4.4% on Qwen4 and between 0.0% and +0.5% on Qwen3.5, all with overlapping ranges. Temperature-only configurations move between +1.4% and +3.3% on Qwen4, all with overlapping ranges, and between +0.1% and +0.8% on Qwen3.5. No configuration is slower by more than its range.
- **The gain is still there on today's engine.** With both filters on, Qwen4 runs at 114.3, 222.3 and 226.5 tokens/s, 21.1% and 22.0% above "before" at 4 and 8 clients; Qwen3.5 runs at 111.9, 274.7 and 492.3. Qwen4 at 8 clients is 2.8% below the "after" build (226.5 against 233.0, ranges do not overlap); today's engine is not the same engine code as the before/after pair, so this column only shows whether the gain has carried through.

**Outputs.** Temperature-0 requests are deterministic and can be compared verbatim. Three prompts (English, Chinese, code), 160 tokens each:

| Model | Setting | Comparison | Requests | Identical outputs |
|---|---|---|---|---|
| Qwen4-35B-A3B | temperature 0 | before vs. after | 3 | 3 |
| Qwen4-35B-A3B | temperature 0 | after vs. today's engine | 3 | 3 |
| Qwen4-35B-A3B | temperature 0 + repetition penalty 1.1 | before vs. after | 3 | 3 |
| Qwen4-35B-A3B | temperature 0 + repetition penalty 1.1 | after vs. today's engine | 3 | 3 |
| Qwen3.5-9B-4bit | temperature 0 | before vs. after | 3 | 3 |
| Qwen3.5-9B-4bit | temperature 0 | after vs. today's engine | 3 | 3 |
| Qwen3.5-9B-4bit | temperature 0 + repetition penalty 1.1 | before vs. after | 3 | 3 |
| Qwen3.5-9B-4bit | temperature 0 + repetition penalty 1.1 | after vs. today's engine | 3 | 3 |

Each build also received these requests twice within one server launch, and the two passes returned identical text as well.

### 3. The prediction head: how much it adds, and what changed in the step with one draft token

![Single-request decoding speed of Qwen4-35B-A3B: prediction head off, and on (before, after, today's engine), on an M3 Ultra 256 GB and an M6 32 GB](../../../assets/LN-0022/fig3-prediction-head-en.svg)

The **prediction head** is a small module that ships with Qwen4-35B-A3B: while a step computes the current token, the head also proposes the next one (a draft token). The next step reads both the settled token and the draft, two positions in one step. If the token the model picks at the first position matches the draft, the result at the second position is usable and the step settles 2 tokens; if not, it settles 1. Every token returned is one the model itself picked. Luoke Engine runs with the head on by default, proposing 1 token per step.

48 chat prompts at temperature 0, up to 256 tokens each, sent one at a time. "Tokens/s" is the median [min–max] across server launches:

| Hardware | Prediction head | Build | Server launches | Tokens per step | Step time (ms) | Tokens/s | vs. before |
|---|---|---|---|---|---|---|---|
| M3 Ultra 256 GB | on | before | 5 | 1.67 | 13.40 | 123.6 [116.7–124.0] | — |
| M3 Ultra 256 GB | on | after | 5 | 1.67 | 12.90 | 127.9 [127.9–128.3] | +3.5% |
| M3 Ultra 256 GB | on | today's engine | 4 | 1.67 | 12.95 | 127.8 [127.3–128.4] | +3.4% |
| M3 Ultra 256 GB | off | before | 2 | 1.03 | 10.40 | 96.0 [95.1–97.0] | — |
| M3 Ultra 256 GB | off | after | 2 | 1.03 | 10.35 | 96.3 [95.8–96.8] | +0.2%, ranges overlap |
| M3 Ultra 256 GB | off | today's engine | 2 | 1.03 | 10.40 | 96.2 [96.0–96.4] | +0.2%, ranges overlap |
| M6 32 GB | on | before | 3 | 1.68 | 28.70 | 58.3 [58.3–58.7] | — |
| M6 32 GB | on | after | 3 | 1.68 | 28.50 | 58.8 [58.6–58.8] | +0.7%, ranges overlap |
| M6 32 GB | on | today's engine | 3 | 1.68 | 28.50 | 58.6 [58.5–58.7] | +0.5%, ranges overlap |
| M6 32 GB | off | before | 2 | 1.03 | 22.80 | 43.8 [43.6–44.0] | — |
| M6 32 GB | off | after | 2 | 1.03 | 22.70 | 43.8 [43.6–44.0] | +0.1%, ranges overlap |
| M6 32 GB | off | today's engine | 2 | 1.03 | 22.85 | 43.7 [43.6–43.8] | −0.3%, ranges overlap |

What the table shows:

- **On is a third faster than off.** On today's engine, the M3 Ultra 256 GB runs at 127.8 against 96.2 tokens/s (+33%) and the M6 32 GB at 58.6 against 43.7 (+34%). With the head on, a step reads one more position and runs the head once more, so step time rises from 10.40 ms to 12.95 ms (22.85 to 28.50 on the M6), 24.5% and 24.7% longer; in return a step settles 1.67 tokens on average (1.68 on the M6), meaning the draft is accepted in about two steps out of three.
- **The step with one draft token is 3.5% faster on the M3 Ultra.** The model's gated delta layers run a convolution over the positions a step reads. During prefill a chunk has many positions and a dedicated kernel does that convolution; a step with one draft token has only two positions and used to take another path: a concatenation, a general-purpose convolution, an activation, and the copies between them. The change routes two-position steps through the same dedicated kernel. With the head on, nearly every step is one of these, and step time drops from 13.40 to 12.90 ms while throughput goes from 123.6 [116.7–124.0] to 127.9 [127.9–128.3] tokens/s, with ranges that do not overlap; tokens per step are unchanged.
- **On the M6 32 GB the difference from this change is within run-to-run variation.** 58.3 [58.3–58.7] against 58.8 [58.6–58.8], +0.7%, and the ranges overlap; step time goes from 28.70 to 28.50 ms.
- **With the head off, nothing changes.** A step then reads a single position and does not touch the changed code: 96.0 against 96.3 on the M3 Ultra and 43.8 against 43.8 on the M6, ranges overlapping in both cases.
- **Today's engine is as fast as "after".** 127.8 against 127.9 on the M3 Ultra and 58.6 against 58.8 on the M6.

With four requests at once (M3 Ultra 256 GB, head on, 100 prompts with four kept in flight, all output tokens divided by wall time), 2 server launches per build:

| Build | Launch 1 | Launch 2 | Median |
|---|---|---|---|
| before | 226.1 | 230.8 | 228.5 |
| after | 231.2 | 233.8 | 232.5 |
| today's engine | 232.5 | 233.2 | 232.9 |

Both values after the change are above both values before it, and the median is 1.8% higher; but the two "before" launches differ by 4.7 tokens/s, more than the 4.0 between the two builds' medians, so no gain is established here.

Outputs were compared prompt by prompt; the table covers the 48 prompts of the first server launch:

| Hardware | Comparison | Prediction head | Prompts | Outputs that differ |
|---|---|---|---|---|
| M3 Ultra 256 GB | before vs. after | on | 48 | 0 |
| M3 Ultra 256 GB | before vs. after | off | 48 | 0 |
| M3 Ultra 256 GB | after vs. today's engine | on | 48 | 0 |
| M3 Ultra 256 GB | after vs. today's engine | off | 48 | 0 |
| M3 Ultra 256 GB | today's engine, on vs. off | — | 48 | 48 |
| M6 32 GB | before vs. after | on | 48 | 0 |
| M6 32 GB | before vs. after | off | 48 | 0 |
| M6 32 GB | after vs. today's engine | on | 48 | 0 |
| M6 32 GB | after vs. today's engine | off | 48 | 0 |
| M6 32 GB | today's engine, on vs. off | — | 48 | 48 |

Before, after and today's engine return identical text for all 48 prompts, on both machines, with the head on and with it off. Outputs are also identical across the server launches of each build. On the same build, all 48 outputs differ between head on and head off: a two-position step rounds differently from a one-position step, so the logits at a given position differ slightly, a different token gets picked at some point, and the text diverges from there.

## Method

- **Software**: Luoke Engine's `luoke-engine serve` with its defaults plus `--memory-guard-gb 0`; the head-off configurations add `--no-qwen4-mtp`. The engine's underlying runtime is [MLX RT](https://github.com/Keith-CY/mlx-rt), and both changes in this note are in MLX RT: sampling is [#174](https://github.com/Keith-CY/mlx-rt/pull/174) (before `d04273c`, after `a555643`), and the step with one draft token is [#165](https://github.com/Keith-CY/mlx-rt/pull/165) (before `534ab5e`, after `38a4e85`). "Before" and "after" are the same Luoke Engine code with only this commit swapped; today's engine is the current main branch on MLX RT 0.3.5. The unit tests that came with #174 keep the previous per-row code as the reference and get bit-identical filtered logits; the one exception is tokens whose logits differ but whose float32 probabilities are exactly equal, sitting right at the top-p cutoff, where the previous code kept an arbitrary one and the new code keeps the one with the higher logit.
- **Models**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) (3-bit experts, with the prediction head) and `mlx-community/Qwen3.5-9B-4bit`.
- **Hardware**: M3 Ultra 256 GB; M6 32 GB. Sampling was measured on the M3 Ultra only, the prediction head on both.
- **Sampling speed**: one streaming request per client, each with a different long-essay prompt, thinking off, `max_tokens` 200, and every request ran to the full 200 tokens. Tokens/s is taken from the first token to the last for each client and summed across clients. 1, 4 and 8 clients send concurrently.
- **Sampling repeats**: the before, after and today builds alternated, 2 server launches each; each launch ran one uncounted warm-up and then 3 passes over 3 concurrency levels times 5 settings. Each configuration has 6 values, reported as median and min–max.
- **Sampling outputs**: the engine's requests do not take a `seed`, so outputs at temperature above 0 differ from run to run, and the verbatim comparison covers the two temperature-0 settings only (temperature 0; temperature 0 with repetition penalty 1.1), on three prompts at 160 tokens each.
- **Prediction-head speed**: each server launch loads the model, sends two uncounted warm-up prompts, then 48 synthetic chat prompts (24 Chinese, 24 English) at temperature 0, thinking off, up to 256 tokens each, one after another. Tokens/s is the tokens after the first of each output, summed, divided by the summed first-to-last-token time of the outputs. The three builds alternated; the table gives the number of launches.
- **Tokens per step and step time**: read off the stream. Chunks arriving within 4 ms of each other count as one step; step time is the median gap between consecutive steps. Today's engine has its own step counter, which on the same 48 prompts gives 1.66 tokens per step with the head on and 1.00 with it off, where the stream gives 1.67 and 1.03.
- **Ranges overlap**: the min–max intervals of the two builds intersect.

## Reproduce

The data is in [`data/LN-0022/`](../../../data/LN-0022/); the `README.md` there describes the files. The third table of section 2 can be recomputed from `before-after.csv`:

```python
import csv
rows = list(csv.DictReader(open("data/LN-0022/before-after.csv")))
cell = {(r["model"], r["setting"], r["clients"]): r for r in rows}
for model in ("Qwen4-35B-A3B-oQ3e-mtp", "Qwen3.5-9B-4bit"):
    for clients in ("1", "4", "8"):
        greedy = cell[model, "greedy", clients]
        both = cell[model, "top-k + top-p", clients]
        for build in ("before", "after", "today"):
            key = build + "_tokens_per_s"
            print(model, clients, build, round(100 * (float(both[key]) / float(greedy[key]) - 1), 1))
```

Download the models, write the API key and start the engine (every subdirectory of the model directory that has a `config.json` is a model, and the directory name is the model id):

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir models/Qwen4-35B-A3B-oQ3e-mtp
hf download mlx-community/Qwen3.5-9B-4bit --local-dir models/Qwen3.5-9B-4bit

BASE=$(mktemp -d); KEY=$(openssl rand -hex 16)
( umask 077; printf '{"auth": {"api_key": "%s"}}' "$KEY" > "$BASE/settings.json" )
luoke-engine serve --base-path "$BASE" --model-dir "$PWD/models" --host 127.0.0.1 --port 8080 --memory-guard-gb 0
# head off: append --no-qwen4-mtp
```

Load the model and send one sampled streaming request:

```bash
HOST=127.0.0.1; MODEL=Qwen4-35B-A3B-oQ3e-mtp
curl -X POST "http://$HOST:8080/v1/models/$MODEL/load" -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' -d '{}'
curl -N "http://$HOST:8080/v1/chat/completions" -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' -d '{
  "model": "'$MODEL'",
  "messages": [{"role": "user", "content": "Write a very long, detailed essay of at least 1000 words about the history of bridges. Do not stop early."}],
  "max_tokens": 200, "stream": true, "stream_options": {"include_usage": true},
  "chat_template_kwargs": {"enable_thinking": false},
  "temperature": 0.7, "top_k": 20, "top_p": 0.8
}'
```

For greedy, set `temperature` to 0 and drop `top_k` and `top_p`. For N concurrent requests, send N of these at once (each with a different prompt), time each from its first token to its last, and sum the tokens/s; the token count is `completion_tokens` in the `usage` at the end of the stream. The prediction-head section uses `temperature` 0 and `max_tokens` 256, one request after another.

To get the before and after builds, pin the runtime to the commit at the end of `rt/Cargo.toml` in the engine source, then build:

```bash
cat >> rt/Cargo.toml <<'EOF'

[patch.crates-io]
mlx-rt = { git = "https://github.com/Keith-CY/mlx-rt", rev = "d04273c" }
mlx-rt-sys = { git = "https://github.com/Keith-CY/mlx-rt", rev = "d04273c" }
mlx-rt-models = { git = "https://github.com/Keith-CY/mlx-rt", rev = "d04273c" }
mlx-rt-chat = { git = "https://github.com/Keith-CY/mlx-rt", rev = "d04273c" }
EOF
(cd rt && cargo build --release)      # produces rt/target/release/luoke-engine
```

Sampling: before `d04273c`, after `a555643`. The step with one draft token: before `534ab5e`, after `38a4e85`.

## Limitations

- **Sampling was measured on one machine.** Sampling speed comes from the M3 Ultra 256 GB only; on the M6 32 GB only the prediction head was measured.
- **One set of sampling settings.** All speed tables use temperature 0.7, top-k 20 and top-p 0.8 with 200 tokens per client; min-p and the penalties were not timed.
- **Sampled outputs were not compared verbatim.** Through the engine, only temperature-0 settings were compared, 6 requests per model; whether the tokens drawn at temperature above 0 are the same before and after was not measured here.
- **Few repeats for the prediction head.** Head-off configurations have 2 server launches each, head-on configurations on the M6 have 3, and the four-at-once configurations have 2.
- **Synthetic prompts.** The prediction head was measured on 48 popular-science chat prompts generated by a fixed rule, at temperature 0; the acceptance rate depends on content, so tokens per step will differ on other content.
- **Two models.** The prediction-head numbers cover Qwen4-35B-A3B only.

## Changelog

- 2026-12-28: first draft committed.
- 2026-12-28: the conclusion "answers are unchanged" now reads "across every setting and request tested" and points to the one exception recorded in section 5.
- 2026-12-28: shortened the summary and conclusions; English text rewritten with standard terminology.
- 2026-12-29: re-measured on Luoke Engine and updated every number; merged in the prediction-head part of the former LN-0024.
- 2026-12-31: published.
