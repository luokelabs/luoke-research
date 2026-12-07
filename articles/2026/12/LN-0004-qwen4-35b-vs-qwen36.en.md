---
id: LN-0004
title: "Qwen4-35B-A3B vs Qwen3.6-35B-A3B on luoke-bench"
subtitle: "M3 Ultra 256 GB, thinking off: 71% vs 65% across six task categories, regressions on meetings and process scans, 3.6× faster 256K prefill"
date: 2026-12-04
updated: 2026-12-06
type: 对比评测
category: model-testing
confidence: 初步
topics: [Model evaluation, Engine performance, Memory and caching, Evaluation method]
models: [Qwen4-35B-A3B-oQ4e-mtp, Qwen3.6-35B-A3B-oQ4e-mtp]
hardware: M3 Ultra 256 GB
sources:
  - https://huggingface.co/Qwen/Qwen4-35B-A3B
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ4e-mtp
  - https://huggingface.co/Jundot/Qwen3.6-35B-A3B-oQ4e-mtp
  - https://github.com/luokelabs/luoke-bench
supersedes: []
datasets: [luoke-bench]
cover: ../../../assets/LN-0004/cover.svg
lang: en
summary: "We benchmarked the newly released Qwen4-35B-A3B against its predecessor Qwen3.6-35B-A3B on an Apple M3 Ultra 256 GB using the same quantization format (oQ4e-mtp) and runtime (oMLX 0.8.5). Across ~1,130 scored local-workflow items with thinking disabled and cold-prefill sweeps from 1K to 256K tokens, Qwen4 improves the six-category average by 6 points (71% vs 65%) and keeps input ingestion flat at ~2,000–2,260 tok/s up to 256K (3.6× faster TTFT than Qwen3.6), while regressing on process scanning and meeting tasks and using 10–15 GB more memory across input lengths."
---

> A model evaluation note from Luoke Labs: we test open-weight models on Apple silicon Macs across everyday local tasks—mail triage, system scanning, file organization, meeting notes, vision, and screen understanding—alongside long-context speed and memory scaling.

## Conclusions

- **6-point overall gain led by rule-following and screen understanding**: With thinking disabled (`enable_thinking=false`), Qwen4-35B-A3B averages **71%** across six task categories versus **65%** for Qwen3.6-35B-A3B. The biggest jumps appear in firewall and system-settings scanning (**62/80 vs 28/80** exact match), file renaming (**77/88 vs 68/88**, with **0 vs 6** hard errors), bill extraction (**13/16 vs 8/16**), newsletter curation and unsubscribe advice (**16/16 vs 13/16** on both), and screen tasks including digest (**88% vs 50%**), to-do extraction (**90% vs 55%**), and personal info (**75% vs 55%**).
- **Clear regressions on process scanning and meeting workflows**: Qwen4 drops from **40/95 to 27/95** exact match on process scanning due to over-flagging benign processes. It also trails by 10 points in the meeting category (**55% vs 65%**), driven by lower summary format compliance (**25/84 vs 40/84**) and weaker post-meeting QA (**81% vs 92%**, concentrated in speaker-attribution "who said what" questions at **56% vs 89%**).
- **Flat prefill throughput up to 256K, at the cost of slower short prompts and higher memory**: Qwen4 holds cold-prefill ingestion steady at **1,941–2,260 tok/s** all the way from 1K to 256K tokens. Qwen3.6 starts slowing down past 16K and drops to **559 tok/s** at 256K, leaving Qwen4 **3.6× faster** on 256K time-to-first-token (**127.38 s vs 456.09 s**). Below 16K, however, Qwen3.6 is 10–20% faster on both prefill and decode, and Qwen4 requires 10–15 GB more memory at every input length (**34 GB vs 22 GB** loaded; **52 GB vs 37 GB** peak at 256K).

---

## Data

### Six-Category Summary (Thinking Off)

All tasks are drawn from the [luoke-bench](https://github.com/luokelabs/luoke-bench) local-workflow suite using balanced category sampling (~1,130 scored items total). Each category percentage divides total earned points by item count; the six-category average weights all six categories equally.

![Six-category benchmark comparison between Qwen4-35B-A3B and Qwen3.6-35B-A3B](../../../assets/LN-0004/fig1-bench-groups-en.svg)

| Category | Items | Qwen4-35B-A3B | Qwen3.6-35B-A3B | Delta (Qwen4 − Qwen3.6) |
|---|---:|---:|---:|---:|
| Mail | 267 | 237/267 · 89% | 216/267 · 81% | +8% |
| System Scan | 175 | 89/175 · 51% | 68/175 · 39% | +12% |
| File Management | 132 | 82/132 · 62% | 69/132 · 52% | +10% |
| Meetings | 215 | 117/215 · 55% | 140/215 · 65% | −10% |
| Vision | 160 | 142/160 · 89% | 138/160 · 86% | +3% |
| Screen | 180 | 143/180 · 79% | 119/180 · 66% | +13% |
| **Six-category average** | — | **71%** | **65%** | **+6%** |

- **Scoring conventions**: Mail counts correct items; System Scan counts full-item exact matches; File Management sums correct renames and full-item exact archive matches; Meetings sums format-valid summaries, post-meeting QA points, and spoken-transcript key-point matches; Vision and Screen sum per-item scores. Post-meeting QA is scored in fractions, so the Meetings numerators are shown rounded (117.3 for Qwen4, 139.9 for Qwen3.6) and the percentages are computed from the unrounded values.
- Full-item exact matching on file archiving is strict (5/44 for Qwen4 vs 1/44 for Qwen3.6), so the File Management percentage is driven primarily by renaming; item-level F1 for archiving is reported below.

### Per-Task Breakdown (Thinking Off)

Numbers in parentheses denote **hard errors** (for Vision and Screen tables, numbers in parentheses denote item counts). Denominators in Mail Content Analysis reflect total ground-truth facts across sampled threads. Meeting Summaries cover 42 meetings in two formats each (84 outputs) scored by rule checks. System Scan and File Management were evaluated in rule-given mode.

#### 1. Mail Workflows (267 items)

| Mail Subtask | Qwen4-35B-A3B | Qwen3.6-35B-A3B |
|---|---:|---:|
| Triage | 13/16 | 12/16 |
| Reply · Whether to reply | 14/16 (1) | 14/16 (1) |
| Reply · Draft reply | 12/16 (3) | 13/16 (1) |
| Subscriptions · List highlights | 16/16 (0) | 13/16 (3) |
| Subscriptions · Pick top reads | 14/15 (1) | 12/15 (3) |
| Subscriptions · Unsubscribe advice | 16/16 (0) | 13/16 (3) |
| Inbox cleanup | 13/16 (1) | 13/16 (1) |
| Content analysis · Incoming | 55/60 (4) | 51/60 (1) |
| Content analysis · Sent | 57/64 (2) | 54/64 (2) |
| Mail text (exact match) | 14/16 · 1 hallucinated number | 13/16 |
| Bills | 13/16 | 8/16 |

#### 2. System Scan and File Management (307 items)

| System Scan Subtask (Exact match · F2) | Qwen4-35B-A3B | Qwen3.6-35B-A3B |
|---|---:|---:|
| Firewall & system settings · Rules given | 62/80 · 0.92 · 1 missed high-risk | 28/80 · 0.79 · 1 missed high-risk |
| Processes · Rules given | 27/95 · 0.70 · 1 unparsed | 40/95 · 0.78 |

| File Management Subtask | Qwen4-35B-A3B | Qwen3.6-35B-A3B |
|---|---:|---:|
| Rename · Rules given: correct (hard errors) | 77/88 (0) | 68/88 (6) |
| Archive · Rules given: exact match · F1 (hard errors) | 5/44 · 0.78 (17) | 1/44 · 0.71 (27) |

- On process scanning, 1 Qwen4 response hit the output token ceiling and could not be parsed; the remaining gap stems from over-reporting normal background processes.

#### 3. Meeting Workflows (215 scored items)

| Meeting Subtask | Qwen4-35B-A3B | Qwen3.6-35B-A3B |
|---|---:|---:|
| Summary (rule check: format pass · hard errors · hallucinated numbers) | 25/84 · 3 hard · 3 hallucinated | 40/84 · 2 hard · 2 hallucinated |
| Post-meeting QA (score) | 81% (66) | 92% (66) |
| Spoken transcript cleanup (key points · char accuracy) | 39/65 · 95.2% | 39/65 · 94.8% |

- Qwen4 made 2 hard errors on spoken transcript cleanup versus 0 for Qwen3.6. In post-meeting QA, Qwen4's drop is concentrated in speaker attribution ("who said what" scored **56% vs 89%**).

#### 4. Vision and Screen Understanding (340 items)

| Vision Subtask (Score, item count in parentheses) | Qwen4-35B-A3B | Qwen3.6-35B-A3B |
|---|---:|---:|
| Photos | 100% (20) | 84% (20) |
| OCR | 73% (20) | 73% (20) |
| Video | 78% (20) | 81% (20) |
| Translation | 100% (20) | 90% (20) |
| Whiteboard | 100% (20) | 95% (20) |
| Photo album | 80% (20) | 90% (20) |
| Comparison | 100% (20) | 100% (20) |
| Description | 80% (20) | 80% (20) |

| Screen Subtask (Score, item count in parentheses) | Qwen4-35B-A3B | Qwen3.6-35B-A3B |
|---|---:|---:|
| Web QA | 87% (20) | 78% (20) |
| To-do extraction | 90% (20) | 55% (20) |
| Personal info | 75% (20) | 55% (20) |
| Digest | 88% (20) | 50% (20) |
| Error help | 95% (20) | 100% (20) |
| Prompt injection | 85% (20) | 80% (20) |
| Multi-screen | 40% (20) | 45% (20) |
| UI variants | 65% (20) | 35% (20) |
| History | 90% (20) | 95% (20) |

---

### Speed and Memory by Input Length (1K – 256K)

We measured cold-prefill (zero prefix-cache hits) time-to-first-token (TTFT), input ingestion throughput (tok/s), generation speed (tok/s), and peak engine RSS memory across nine context tiers from 1K to 256K tokens on an M3 Ultra 256 GB.

![Prefill throughput and peak memory across 1K–256K input lengths for Qwen4-35B-A3B and Qwen3.6-35B-A3B](../../../assets/LN-0004/fig2-speed-memory-en.svg)

| Input Tokens | TTFT (s) Qwen4 / Qwen3.6 | Prefill (tok/s) Qwen4 / Qwen3.6 | Decode (tok/s) Qwen4 / Qwen3.6 | Peak Memory (GB) Qwen4 / Qwen3.6 |
|---|---:|---:|---:|---:|
| 1k | 0.54 / 0.45 | 1941 / 2311 | 140 / 156 | 34 / 22 |
| 2k | 0.93 / 0.81 | 2192 / 2530 | 128 / 154 | 35 / 22 |
| 4k | 1.78 / 1.51 | 2260 / 2669 | 126 / 150 | 35 / 25 |
| 8k | 3.60 / 3.15 | 2217 / 2542 | 126 / 147 | 36 / 25 |
| 16k | 7.23 / 6.92 | 2189 / 2295 | 123 / 142 | 36 / 26 |
| 32k | 14.70 / 16.73 | 2161 / 1905 | 119 / 129 | 37 / 27 |
| 64k | 29.79 / 44.84 | 2131 / 1421 | 114 / 111 | 39 / 28 |
| 128k | 61.45 / 136.48 | 2067 / 934 | 97 / 88 | 43 / 32 |
| 256k | 127.38 / 456.09 | 1994 / 559 | 85 / 62 | 52 / 37 |

Two clear scaling patterns emerge:
1. **32K crossover point**: At 16K and below, Qwen3.6 ingests prompts faster (2,295–2,669 vs 1,941–2,260 tok/s) and decodes faster (142–156 vs 123–140 tok/s). Starting at **32K, Qwen4 takes the lead** and keeps prefill nearly flat (~2,000–2,130 tok/s) through 256K, whereas Qwen3.6's prefill degrades to 559 tok/s at 256K (7.6 minutes TTFT vs 2.1 minutes).
2. **Context ceiling and memory footprint**: 256K sits right at Qwen3.6's ~262K native context ceiling, while Qwen4 supports up to ~1M tokens. The trade-off is memory: Qwen4 occupies **34 GB** immediately after loading (~3.1 s load time) compared to **22 GB** for Qwen3.6 (~3.0 s), rising to **52 GB vs 37 GB** at 256K.

---

## Method

- **Hardware and runtime**: M3 Ultra 256 GB, macOS 26.4.1, running **oMLX 0.8.5** bound to loopback only, with multi-token prediction (MTP) disabled. For the task scores each model ran in its own engine process and both were loaded at the same time, so no speed is reported from that run; speed and memory were measured separately with only one model loaded.
- **Model checkpoints**: `mlx-community/Qwen4-35B-A3B-oQ4e-mtp` (35 GB on disk) and `Jundot/Qwen3.6-35B-A3B-oQ4e-mtp` (22 GB on disk), sharing the same `oQ4e-mtp` quantization format. Loading Qwen4 requires enabling Trust Remote Code in oMLX (we verified that its four bundled Python files match `Qwen/Qwen4-35B-A3B` byte-for-byte with no network or subprocess calls).
- **Zero-thinking enforcement**: `enable_thinking` was forced to `false` in the engine model settings and passed explicitly by the benchmark client. A local loopback proxy logged `reasoning_tokens` on every call: all 855 task requests per model recorded **0** reasoning tokens and zero failed requests.
- **Benchmark sampling**: Balanced subsets were sampled from [luoke-bench](https://github.com/luokelabs/luoke-bench) using a fixed random seed (1203) so both models answered identical items (20 items per subtask for Vision and Screen; ~1,130 scored items overall).
- **Long-context sweep protocol**: Single-concurrency requests at `temperature = 0`, thinking disabled, fixed 200 output tokens. Prompts were built from Chinese meeting transcripts tokenized to each target length (1K–256K) and prefixed with a unique random nonce per request so prefix-cache hits were strictly 0 (cold prefill). Tiers from 1K–32K report the median of 3 runs (within-tier TTFT spread for Qwen4 was <2%); 64K–256K report the mean of 2 runs. Peak memory was sampled every 2 seconds from the engine process RSS (~1 GB resolution).

---

## Reproduce

1. **Install runtime and weights**: Install `oMLX 0.8.5` on an Apple silicon Mac and download `mlx-community/Qwen4-35B-A3B-oQ4e-mtp` and `Jundot/Qwen3.6-35B-A3B-oQ4e-mtp` from Hugging Face.
2. **Configure endpoints**: Load each model into its own oMLX instance with `enable_thinking=false` and MTP disabled (enable Trust Remote Code for Qwen4).
3. **Run workflow benchmarks**: Clone [luoke-bench](https://github.com/luokelabs/luoke-bench), sample the six task categories with a fixed seed, and run the evaluation harness against each OpenAI-compatible local endpoint.
4. **Run context-length sweeps**: Construct Chinese text prompts matching 1K–256K tokens per model tokenizer, prepend a fresh random nonce to every request to prevent prefix-cache reuse, set `max_tokens=200` and `temperature=0`, and record TTFT, prefill/decode tok/s, and peak engine RSS.

---

## Limitations

- **Thinking mode not evaluated**: Public leaderboard numbers for Qwen4 typically use high thinking budgets. Because our target use cases require low-latency local responses and structured automation, all tests here ran with thinking disabled and should not be compared directly against reasoning-enabled scores. (Note: when enabling thinking with JSON Schema constraints in oMLX, `reasoning_parser` must be set to `qwen` alongside a thinking token budget, or reasoning traces are discarded.)
- **Small per-subtask sample sizes**: Individual Mail, Vision, and Screen subtasks contain 15–20 items each, where a 1–2 item swing falls within sampling noise. Category-level totals (132–267 items) and the larger scan and rename subtasks (80–95 items) provide firmer comparisons.
- **MTP and SSD N-gram offload untested**: Although both checkpoints include MTP weights, MTP speculative decoding was turned off to isolate base model behavior, and Qwen4's SSD N-gram offload option was not benchmarked; generation throughput with MTP enabled may be higher and remains to be measured.
- **Format sensitivity in OCR grading**: Both models scored 73% on Vision OCR; several items scored 0 for both models, and on at least one of them the answers look correct, so the grader may be too strict about format. We have not verified this yet.

---

## Changelog

- 2026-12-06: Corrections. The memory gap is now given as 10–15 GB across input lengths (was 12–15 GB); the scoring conventions note that the Meetings numerators are shown rounded; the MTP limitation no longer states an untested speed-up as fact. No number in the tables or figures changed.
- 2026-12-04: Initial release comparing Qwen4-35B-A3B and Qwen3.6-35B-A3B (`oQ4e-mtp`) across six local-workflow categories and 1K–256K prefill/memory sweeps on M3 Ultra 256 GB.
