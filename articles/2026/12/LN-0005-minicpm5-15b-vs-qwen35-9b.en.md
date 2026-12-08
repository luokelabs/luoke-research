---
id: LN-0005
title: "MiniCPM5-15B-A2.5B (MLX 4-bit) vs Qwen3.5-9B on Luoke Bench"
subtitle: "M3 Ultra 256 GB, thinking off: 46.5% vs 46.7% across four text categories, 2× faster prefill below 8K, slower from 64K up"
date: 2026-12-08
updated: 2026-12-08
type: 对比评测
category: model-testing
confidence: 初步
topics: [Model evaluation, Engine performance, Memory and caching]
models: [MiniCPM5-15B-A2.5B-MLX-4bit, Qwen3.5-9B-4bit]
hardware: M3 Ultra 256 GB
sources:
  - https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B-MLX
  - https://github.com/Neywa-Labs/mlx-vlm
  - https://huggingface.co/Qwen/Qwen3.5-9B
  - https://github.com/luokelabs/luoke-bench
supersedes: []
datasets: [luoke-bench]
cover: ../../../assets/LN-0005/cover.svg
lang: en
summary: "After the MiniCPM5-15B-A2.5B weights were released, we ran the official MLX 4-bit build on an Apple M3 Ultra 256 GB through the four text categories of Luoke Bench (789 scored items, thinking disabled) and swept cold prefill from 1K to 256K tokens, with Qwen3.5-9B 4-bit as the comparison. The two land in the same tier (46.5% vs 46.7% four-category average). MiniCPM5 reads short inputs about twice as fast, but its speed falls quickly with length: from 64K up it is slower to first token than the 9B, and at 256K it times out under default engine settings."
---

> A model evaluation note from Luoke Labs: we test open-weight models on Apple silicon Macs across everyday local tasks—mail triage, system scanning, file organization, and meeting notes—alongside long-context speed and memory scaling.

## Conclusions

- **Same tier as Qwen3.5-9B**: With thinking disabled (`enable_thinking=false`), MiniCPM5-15B-A2.5B (official MLX 4-bit) averages **46.5%** across four text categories versus **46.7%** for Qwen3.5-9B 4-bit; on the same items Qwen4-35B-A3B scores 64.1% and Qwen3.6-35B-A3B 59.3%. The largest gaps between the two small models are in mail content analysis and point in opposite directions: incoming mail **17/60 vs 41/60**, sent mail **48/64 vs 41/64**. Both are weak on system scans (exact match **23/80 and 13/95** vs **21/80 and 9/95**).
- **Fast on short inputs, degrades quickly on long ones**: Below 8K tokens MiniCPM5 ingests at about **2,165–2,529 tok/s**, roughly twice the 9B (**1,138–1,199 tok/s**), with less than half the time to first token. Its prefill speed then falls with length, to **1,275 tok/s** at 32K and **468 tok/s** at 128K; from 64K up the 9B reaches the first token sooner (**273.93 s vs 177.80 s** at 128K). At 256K MiniCPM5 hits the engine's default 600-second wait limit, while the 9B takes **510.55 s**.
- **3–4 GB more memory, text only**: After load MiniCPM5 holds **9.3 GB** against **6.9 GB** for the 9B; peak memory is 3–4 GB higher up to 32K (equal at 2K) and close at 128K (**18 GB vs 17 GB**). MiniCPM5-15B-A2.5B is a text-only model, so the vision and screen categories of the benchmark cannot be run.

---

## Data

### Four Text Categories (Thinking Off)

The evaluation uses the local everyday-task suite from [Luoke Bench](https://github.com/luokelabs/luoke-bench), with exactly the same sample as [the Qwen4 vs Qwen3.6 note](LN-0004-qwen4-35b-vs-qwen36.en.md), restricted to its four text categories (789 scored items). Each category percentage is the sum of subtask scores divided by the item count; the four-category average weights the four percentages equally. The Qwen4 and Qwen3.6 columns are taken from that note for reference.

![MiniCPM5-15B-A2.5B vs Qwen3.5-9B scores across four text categories](../../../assets/LN-0005/fig1-bench-groups-en.svg)

| Category | Items | MiniCPM5-15B-A2.5B | Qwen3.5-9B | Qwen4-35B-A3B | Qwen3.6-35B-A3B |
|---|---:|---:|---:|---:|---:|
| Mail | 267 | 166/267 · 62% | 179/267 · 67% | 237/267 · 89% | 216/267 · 81% |
| System Scan | 175 | 36/175 · 21% | 30/175 · 17% | 89/175 · 51% | 68/175 · 39% |
| File Management | 132 | 68/132 · 52% | 68/132 · 52% | 82/132 · 62% | 69/132 · 52% |
| Meetings | 215 | 112/215 · 52% | 110/215 · 51% | 117/215 · 55% | 140/215 · 65% |
| **Four-category average** | — | **46.5%** | **46.7%** | 64.1% | 59.3% |

- **Scoring**: mail counts correct items; system scan counts exact-match items; file management adds correct renames and exact-match archive items; meetings add summaries that pass the format check, the post-meeting QA score, and spoken-cleanup items with all key points right. QA is scored fractionally, so the meeting numerators are shown rounded and the percentages use the unrounded values.
- The four-category average is given to one decimal: the two small models differ by 0.2 points, which is within single-run noise and does not rank them.

### Subtask Results (Thinking Off)

Numbers in parentheses are **hard errors**. The denominator for content analysis is the number of facts to extract across the sampled mail groups; meeting summaries cover 42 meetings in 2 formats each (84 outputs) checked by rules; scans and file management are evaluated in the "rules given" mode.

#### 1. Mail Workflows (267 items)

| Mail subtask | MiniCPM5-15B-A2.5B | Qwen3.5-9B |
|---|---:|---:|
| Triage | 11/16 | 8/16 |
| Reply · Whether to reply | 12/16 (3) | 12/16 (2) |
| Reply · Draft reply | 11/16 (1) | 12/16 (3) |
| Subscriptions · List highlights | 12/16 (1) | 11/16 (4) |
| Subscriptions · Pick top reads | 12/15 (3) | 11/15 (4) |
| Subscriptions · Unsubscribe advice | 16/16 (0) | 13/16 (3) |
| Inbox cleanup | 12/16 (0) | 12/16 (0) |
| Content analysis · Incoming | 17/60 (6) | 41/60 (11) |
| Content analysis · Sent | 48/64 (3) | 41/64 (2) |
| Mail text (exact match) | 10/16 | 10/16 · hallucinated numbers 1 |
| Bills | 5/16 | 8/16 |

Where the 16 bills ended up (the cross-check compares each extraction against the bill text automatically; anything that fails it is not released):

| Bill outcome | MiniCPM5-15B-A2.5B | Qwen3.5-9B |
|---|---:|---:|
| Extracted correctly | 3 | 3 |
| Correct but rejected by the cross-check | 2 | 5 |
| Wrong and rejected by the cross-check | 10 | 8 |
| Unusable reply | 1 | 0 |
| Wrong and not caught | 0 | 0 |

- MiniCPM5 extracted the most bills wrongly (10), but the cross-check rejected all of them, so no wrong amount got through; the 1 unusable reply ran into the output limit.

#### 2. System Scan and File Management (307 items)

| System scan subtask (exact match · F2) | MiniCPM5-15B-A2.5B | Qwen3.5-9B |
|---|---:|---:|
| Firewall & system settings · Rules given | 23/80 · 0.50 · missed high-risk 4 | 21/80 · 0.64 · missed high-risk 1 |
| Processes · Rules given | 13/95 · 0.41 · missed high-risk 1 · unparsed 2 | 9/95 · 0.60 · missed high-risk 3 |

| File management subtask | MiniCPM5-15B-A2.5B | Qwen3.5-9B |
|---|---:|---:|
| Rename · Rules given: correct (hard errors) | 66/88 (3) | 68/88 (5) |
| Archive · Rules given: exact match · F1 (hard errors) | 2/44 · 0.60 (30) | 0/44 · 0.67 (32) |

- MiniCPM5 has low precision on both scans (0.29 and 0.19) and modest recall (0.61 and 0.57): it over-reports and still misses findings. Two process-scan replies ran into the output limit and could not be parsed (counted as unparsed).
- In renaming, MiniCPM5 left all 25 files that should stay untouched; of the 63 that needed a new name it got 41 right.

#### 3. Meeting Workflows (215 scored items)

| Meeting subtask | MiniCPM5-15B-A2.5B | Qwen3.5-9B |
|---|---:|---:|
| Summary (rule check: format pass · hard errors · hallucinated numbers) | 26/84 · hard errors 2 · hallucinated numbers 2 | 25/84 · hard errors 1 · hallucinated numbers 1 |
| Post-meeting QA (score) | 72% (66) | 72% (66) |
| Spoken transcript cleanup (key points · char accuracy) | 38/65 · 94.0% | 38/65 · 94.3% |

- MiniCPM5 post-meeting QA by question type: numbers 76%, who said it 56%, final decision 75%, not mentioned 57%, gist 91%.

---

### Speed and Memory by Input Length (1K – 256K)

On the M3 Ultra 256 GB we measured cold prefill (no prefix-cache hits) at 9 input lengths from 1K to 256K: time to first token (TTFT), prefill throughput, decode speed, and peak engine-process memory. Each cell is MiniCPM5-15B-A2.5B (MLX-VLM 0.8.4) / Qwen3.5-9B (oMLX 0.8.5).

![Prefill throughput and peak memory by input length for MiniCPM5-15B-A2.5B and Qwen3.5-9B](../../../assets/LN-0005/fig2-speed-memory-en.svg)

| Input tokens | TTFT (s) MiniCPM5 / 9B | Prefill (tok/s) MiniCPM5 / 9B | Decode (tok/s) MiniCPM5 / 9B | Peak memory (GB) MiniCPM5 / 9B |
|---|---:|---:|---:|---:|
| 1k | 0.41 / 0.92 | 2529 / 1138 | 141 / 118 | 11 / 7 |
| 2k | 0.81 / 1.72 | 2529 / 1187 | 138 / 118 | 9 / 9 |
| 4k | 1.65 / 3.36 | 2439 / 1199 | 134 / 116 | 13 / 9 |
| 8k | 3.71 / 6.81 | 2165 / 1177 | 125 / 98 | 13 / 9 |
| 16k | 9.13 / 14.00 | 1760 / 1135 | 101 / 99 | 14 / 10 |
| 32k | 25.14 / 30.23 | 1275 / 1054 | 82 / 99 | 14 / 11 |
| 64k | 78.32 / 69.66 | 819 / 914 | 60 / 83 | 15 / 12 |
| 128k | 273.93 / 177.80 | 468 / 717 | 39 / 62 | 18 / 17 |
| 256k | timed out / 510.55 | timed out / 499 | timed out / 37 | timed out / 26 |

1. **The crossover sits between 32K and 64K**: at 32K the two are close on time to first token (25.14 s vs 30.23 s); from 64K the 9B is faster. MiniCPM5's decode speed also falls as the input grows (141 tok/s at 1K, 82 at 32K, 39 at 128K); the 9B stays flat to 32K (99 tok/s) and declines more slowly after that.
2. **No 256K result for MiniCPM5**: both 256K requests were aborted when the wait for the first token passed 600 seconds (the MLX-VLM default, adjustable with the `MLX_VLM_TOKEN_QUEUE_TIMEOUT` environment variable). It was not an out-of-memory failure.
3. **Memory**: MiniCPM5's 11 GB at 1K is higher than its 9 GB at 2K because the 1K run directly follows the warm-up request, before the engine released its buffers.

---

## Method

- **Hardware and engines**: M3 Ultra 256 GB, macOS 26.4.1. MiniCPM5 runs on **MLX-VLM 0.8.4** (mlx 0.32.5), the runtime named on its model card; Qwen3.5-9B runs on **oMLX 0.8.5**. Both engines listen on loopback only; for the speed sweep only one model is loaded at a time.
- **Weights**: `openbmb/MiniCPM5-15B-A2.5B-MLX` (the official MLX build, 4-bit, group size 128, 9.22 GB weight file) with the repository's `chat_template.jinja`; Qwen3.5-9B uses 4-bit MLX weights.
- **Thinking-off verification**: every request carries `enable_thinking=false`, and a loopback statistics proxy sits between the evaluation client and the engine. All 676 MiniCPM5 task requests returned normally with empty thinking content; 3 ran into the output limit (2 process scans, 1 bill).
- **Benchmark and sampling**: the [Luoke Bench](https://github.com/luokelabs/luoke-bench) suite with fixed seed 1203, the same sampling plan as the Qwen4 vs Qwen3.6 note, so all four models see identical items. Requests that carry a JSON Schema keep it; `temperature = 0`; one run per model.
- **Long-context timing**: single concurrent request, `temperature = 0`, thinking off, 200 output tokens. Inputs are Chinese meeting transcripts concatenated to the target length with each model's tokenizer, and each request starts with a different random nonce so prefix-cache hits are 0. 1K–32K take the median of 3 runs, 64K and above use 2 runs; peak memory is the maximum of the engine process footprint polled every 2 seconds (about 1 GB resolution). The Qwen3.5-9B rows for 1K–32K were measured on December 5; 64K and above were added on December 8 with the same script.

---

## Reproduce

1. **Environment and weights**: on an Apple silicon Mac install MLX-VLM 0.8.4 and download the **whole** `openbmb/MiniCPM5-15B-A2.5B-MLX` repository from Hugging Face (do not filter to `*.safetensors` and `*.json`: the chat template is a separate `chat_template.jinja`, and without it the engine raises no error but the scores are meaningless).
2. **Start the engine**: `python -m mlx_vlm.server --host 127.0.0.1 --port 8095 --model <weights dir>`.
3. **Run the benchmark**: clone [Luoke Bench](https://github.com/luokelabs/luoke-bench), sample the four text categories with the fixed seed, and point it at the local OpenAI-compatible endpoint; send `chat_template_kwargs: {"enable_thinking": false}` with every request.
4. **Run the long-context sweep**: build prompts from long Chinese text at each target token count, prepend a random nonce to bypass the prefix cache, send single requests with `max_tokens=200` and `temperature=0`, and record time to first token, prefill and decode speed, and the engine's peak memory. Raise `MLX_VLM_TOKEN_QUEUE_TIMEOUT` for inputs beyond 128K.

---

## Limitations

- **The two models run on different engines**: MiniCPM5 on MLX-VLM, Qwen3.5-9B (and the Qwen4 and Qwen3.6 references) on oMLX, with different quantization schemes. Items and prompts are identical, but constrained JSON output and chat templating are each engine's own implementation; this note does not separate how much of the speed-versus-length difference comes from the model and how much from the engine.
- **One run per model**: single mail subtasks have 15–16 items, so a gap of one or two items is not a finding; category totals (132–267 items) and the larger scan and rename subtasks (80–95 items) are more reliable.
- **Thinking-off only**, and the vision and screen categories are not covered (MiniCPM5-15B-A2.5B does not accept images), so there is no six-category average.
- **No MiniCPM5 data at 256K**: it timed out under the engine's default wait limit and was not re-measured with a higher limit.

---

## Changelog

- 2026-12-08: Initial release of the four-text-category results and 1K–256K speed and memory measurements for MiniCPM5-15B-A2.5B (official MLX 4-bit) and Qwen3.5-9B 4-bit on an M3 Ultra 256 GB.
