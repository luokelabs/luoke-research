---
id: LN-0010
title: "Qwen4-35B-A3B on Radeon 8050S: OS, 256K, Q4 vs Q8, and MTP"
subtitle: "Ryzen AI Max 390 128 GB, llama.cpp + ROCm: ~13 min cold 256K prefill, Q8 is 6% slower, MTP speeds up code generation by ~79%"
date: 2026-12-17
updated: 2026-12-17
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Quantization, Decoding, Memory and caching, Model evaluation]
models: [Qwen4-35B-A3B-UD-Q4_K_M, Qwen4-35B-A3B-Q8_0]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/Keith-CY/radeon-bench/tree/94e9186cf6061a63d915eba37da493755d0e0284
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/salesforce/WikiSQL
  - https://github.com/facebookresearch/cruxeval
  - https://github.com/openai/grade-school-math
  - https://huggingface.co/datasets/google/IFEval
  - https://huggingface.co/datasets/zai-org/LongBench
supersedes: []
datasets: [wikisql-20, cruxeval-o-20, gsm8k-20, ifeval-20, longbench-retrieval-10, radeon-bench-stress-90]
cover: ../../../assets/LN-0010/cover.svg
lang: en
summary: "On a Ryzen AI Max 390 mini PC (integrated Radeon 8050S, 128 GB unified memory), we benchmarked Qwen4-35B-A3B with llama.cpp across four axes. Moving the same Q4 weights from Windows 11 to Ubuntu 26.04.1 cut total time in 16 of 18 configurations (median reduction: 8.4%). Both Q4 and Q8 completed a 262,144-token prompt, waiting 768 s and 780 s for the first token; Q8 was slower in all 28 groups (median: +6.15%) and pushed available system memory down to 5.40 GiB. On 90 public questions, Q4 and Q8 passed 73 and 74 (both 73 after dropping one ambiguous item). With multi-token prediction (MTP) enabled, 91 of 96 request pairs generated faster: about 79% faster for code, versus 9–14% for writing."
---

> This is a model testing note from Luoke Labs. We usually benchmark local models on Apple silicon; here we move to an x86 mini PC with an AMD Ryzen AI Max 390, an integrated Radeon 8050S, and 128 GB of unified memory. Four practical questions: which OS to run Qwen4-35B-A3B on, how long a context fits, whether Q8 justifies its extra memory, and where multi-token prediction (MTP) actually pays off.

## Conclusions

- **Operating system: Ubuntu is faster in most configurations (3.7–8.1% less total time with ROCm and MTP), though the OS is not the only variable.** With identical Q4 weights and inputs, Ubuntu 26.04.1 finished sooner than Windows 11 in **16 of 18** llama.cpp configurations, with a median reduction of **8.4%**. Vulkan shifted much more sharply: at a 16,384-token prompt, prefill jumped from 536 to 1,030 tokens/s. Because the OS, drivers, and engine builds all changed together, these deltas cannot be attributed to the OS alone.
- **256K context and quantization cost: both Q4 and Q8 fit, cold prefill takes ~13 minutes, and Q8 is consistently slower with tighter headroom.** At 262,144 tokens with no prefix reuse, the first token arrived in **768 s (Q4) and 780 s (Q8)**; repeating the same prefix (99.998% reused) completed the whole request in **16.1 s and 16.6 s**. Q8 took longer in all 28 groups (median: **+6.15%**), expanding main model buffers from 32.76 GiB to 55.86 GiB and pulling the lowest available system memory down to **5.40 GiB** (vs 14.99 GiB for Q4).
- **Accuracy and MTP: no Q8 accuracy gain on a small sample; MTP gains depend heavily on the kind of task.** Across 90 public questions, Q4 and Q8 passed **73 and 74** (both 73 of 89 without one ambiguous item)—too small a sample to claim equivalence. With MTP on, **91 of 96** pairs generated faster: roughly **78–80%** faster for code, 57–63% for summaries, 15–18% for chat, and 9–14% for writing. Because output lengths shift, faster generation does not always mean an earlier finish.

---

## Data

### 1. Windows 11 vs Ubuntu 26.04.1 (Q4, llama.cpp)

The 18 llama.cpp configurations cross two backends (ROCm, Vulkan) × three decoding modes (no speculation, MTP, another draft model) × three input/output sizes. The table below shows the three sizes for ROCm with MTP; the full set is in [platform.csv](../../../data/LN-0010/platform.csv). Each cell is the median of three runs, with reduction relative to Windows.

![Total time and prompt speed on Windows 11 and Ubuntu 26.04.1](../../../assets/LN-0010/fig1-windows-ubuntu-en.svg)

| Input / output tokens | System | Prompt speed (tokens/s) | Generation speed (tokens/s) | Total time (s) | Reduction on Ubuntu |
|---|---|---:|---:|---:|---:|
| 512 / 128 | Windows 11 | 1,048 | 68.78 | 2.34 | — |
| 512 / 128 | Ubuntu 26.04.1 | 1,113 | 75.24 | 2.15 | 8.1% |
| 2,048 / 256 | Windows 11 | 1,156 | 61.97 | 5.89 | — |
| 2,048 / 256 | Ubuntu 26.04.1 | 1,193 | 67.18 | 5.51 | 6.4% |
| 16,384 / 128 | Windows 11 | 1,040 | 59.89 | 17.99 | — |
| 16,384 / 128 | Ubuntu 26.04.1 | 1,069 | 63.20 | 17.33 | 3.7% |

- The two configurations where Ubuntu trailed were both ROCm without speculative decoding: 1.1% slower at 512 / 128 and 0.5% slower at 2,048 / 256.
- As prompts grow longer, prefill dominates wall time, diluting the impact of faster generation on total latency.

Prompt speed of the two backends with MTP at 16,384 tokens in and 128 out:

| Backend | Windows 11 (tokens/s) | Ubuntu 26.04.1 (tokens/s) | Change |
|---|---:|---:|---:|
| ROCm | 1,040 | 1,069 | +2.8% |
| Vulkan | 536 | 1,030 | +92.0% |

- The memory bandwidth microbenchmark (clpeak) is essentially unchanged across systems: 226.83 vs 224.60 GB/s.

### 2. Inputs from 512 to 262,144 tokens (Ubuntu, ROCm with MTP)

No prefix reuse, fixed 128 generated tokens, median of three runs. 1K = 1,024 tokens.

![Prompt speed and wait for the first token from 512 to 262,144 input tokens](../../../assets/LN-0010/fig2-context-length-en.svg)

| Input | Quantization | First token (s) | Prompt speed (tokens/s) | Generation speed (tokens/s) | Total time (s) |
|---|---|---:|---:|---:|---:|
| 512 | Q4 | 0.47 | 1,100 | 75.16 | 2.16 |
| 512 | Q8 | 0.50 | 1,022 | 58.59 | 2.67 |
| 2K | Q4 | 1.75 | 1,174 | 71.06 | 3.53 |
| 2K | Q8 | 1.86 | 1,102 | 58.33 | 4.04 |
| 8K | Q4 | 7.26 | 1,129 | 61.48 | 9.33 |
| 8K | Q8 | 7.68 | 1,067 | 66.50 | 9.55 |
| 16K | Q4 | 15.59 | 1,051 | 62.49 | 17.62 |
| 16K | Q8 | 16.45 | 996 | 54.52 | 18.78 |
| 32K | Q4 | 35.49 | 923 | 60.85 | 37.49 |
| 32K | Q8 | 37.18 | 882 | 57.77 | 39.38 |
| 64K | Q4 | 88.31 | 742 | 49.49 | 90.86 |
| 64K | Q8 | 91.65 | 715 | 50.18 | 94.13 |
| 128K | Q4 | 246.13 | 533 | 43.93 | 249.02 |
| 128K | Q8 | 252.46 | 519 | 37.90 | 255.86 |
| 256K | Q4 | 768.21 | 341 | 28.26 | 772.71 |
| 256K | Q8 | 780.33 | 336 | 27.35 | 784.95 |

- Prompt speed drops from ~1,170 tokens/s at 2K to ~340 tokens/s at 256K; generation also slows with context length, down to 27–28 tokens/s at 256K.
- Q4 finished sooner across all 28 groups (including 8 sizes with 1,024 output tokens, 4 output lengths at a fixed 2K input, and 4 cold-read/prefix-reuse pairs). Group-by-group, Q8's wall-time increase over Q4 has a median of 6.15%, peaking at 23.7% (512-token input) and bottoming out at 1.5% (256K). Full table: [context.csv](../../../data/LN-0010/context.csv).

One cold read followed by a repeat request on the same prefix (512 output tokens):

| Input | Quantization | Total time of the first read (s) | Total time with the prefix reused (s) |
|---|---|---:|---:|
| 8K | Q4 | 14.20 | 7.02 |
| 8K | Q8 | 15.01 | 7.67 |
| 32K | Q4 | 43.24 | 7.74 |
| 32K | Q8 | 45.52 | 8.37 |
| 128K | Q4 | 256.73 | 10.63 |
| 128K | Q8 | 263.98 | 11.65 |
| 256K | Q4 | 784.66 | 16.12 |
| 256K | Q8 | 796.40 | 16.60 |

- On reuse, 99.95–100% of the prefix hit the cache and the first token returned in 0.07–0.20 s. That reflects repeated-input overhead only, not how long a new document takes to read.

Memory and load across the full run ([memory.csv](../../../data/LN-0010/memory.csv)):

| Over the whole run | Q4 | Q8 |
|---|---:|---:|
| Main model buffers, total (GiB) | 32.76 | 55.86 |
| Of which on the GPU (GiB) | 21.70 | 35.09 |
| Of which on the host (GiB) | 11.05 | 20.77 |
| Draft model buffers (GiB) | 1.86 | 1.86 |
| Peak of the video memory counter (GiB) | 32.54 | 45.96 |
| Lowest available system memory (GiB) | 14.99 | 5.40 |
| Peak swap in use (GiB) | 0 | 0 |
| Mean GPU busy rate (%) | 99.3 | 99.1 |
| Mean of the power sensor (W) | 118.4 | 117.3 |

- The buffer and video-memory counters overlap in scope and cannot be summed to get total unified memory usage. Power comes from the chip sensor, not the wall meter.

### 3. Accuracy of Q4 vs Q8

One generation per question per quantization, temperature 0, thinking off. Hitting the output cap counts as a fail. "Only Q4 passed" and "Only Q8 passed" mark the disagreements.

| Set | Questions | Q4 passed | Q8 passed | Only Q4 passed | Only Q8 passed |
|---|---:|---:|---:|---:|---:|
| WikiSQL | 20 | 17 | 19 | 1 | 3 |
| CRUXEval-O | 20 | 11 | 10 | 4 | 3 |
| GSM8K | 20 | 19 | 19 | 1 | 1 |
| IFEval | 20 | 16 | 16 | 1 | 1 |
| LongBench retrieval | 10 | 10 | 10 | 0 | 0 |
| Public questions, total | 90 | 73 | 74 | 7 | 8 |
| Public questions without the ambiguous one | 89 | 73 | 73 | 7 | 7 |
| Our own stress questions | 90 | 21 | 25 | 3 | 7 |

- The two quantizations disagreed on 15 public questions (7 won by Q4, 8 by Q8; two-sided exact binomial test p = 1.00). On the stress set, p = 0.344.
- The ambiguous item is a GSM8K price comparison whose sign can be read two ways; it is excluded only in the sensitivity analysis.
- Grading rules move the totals. Checking only the last line of Python answers shifts the public totals to 75 (Q4) and 77 (Q8). On the 10 stress retrieval items, strict grading passes 3 and 4, while checking array values alone passes 8 and 5. All variants are in [quality.csv](../../../data/LN-0010/quality.csv).

### 4. Multi-token prediction (MTP) on four kinds of task

Four scenarios with 4 synthetic prompts each (2 Chinese, 2 English), generated until natural stop; the same prompt with MTP off and on forms a pair (12 pairs per scenario per quantization). Speeds are pair medians; gains and time saved are computed per pair before taking the median; acceptance rate is total accepted draft tokens divided by total proposed.

![Generation speed and draft acceptance with MTP off and on, by scenario](../../../assets/LN-0010/fig3-mtp-scenarios-en.svg)

| Scenario | Quantization | MTP off (tokens/s) | MTP on (tokens/s) | Draft acceptance | Generation gain | Time saved (s) |
|---|---|---:|---:|---:|---:|---:|
| Chat | Q4 | 45.05 | 51.62 | 36.1% | 14.6% | 1.22 |
| Chat | Q8 | 41.95 | 49.25 | 38.8% | 18.0% | 0.97 |
| Writing | Q4 | 45.03 | 49.07 | 31.7% | 8.9% | 0.56 |
| Writing | Q8 | 41.98 | 48.00 | 33.7% | 14.4% | 1.65 |
| Code | Q4 | 44.96 | 80.69 | 77.7% | 79.5% | 10.05 |
| Code | Q8 | 41.88 | 74.54 | 79.8% | 78.0% | 10.69 |
| Summary | Q4 | 39.98 | 63.75 | 66.5% | 63.1% | 2.44 |
| Summary | Q8 | 37.53 | 59.36 | 67.1% | 56.9% | 4.35 |

- With MTP on, 91 of 96 pairs generated faster and 86 finished the full response sooner. All 5 slower pairs came from the same Chinese writing prompt.
- The higher the draft acceptance, the larger the gain: ~78–80% for code versus ~32–34% for writing.
- Faster generation does not guarantee an earlier finish: even at temperature 0, outputs with MTP off and on never matched verbatim (0 of 96 pairs) and lengths shifted. On one chat prompt with Q8, MTP turned a 24-token reply into 251 tokens, raising total time from 0.88 s to 5.44 s.

The summary scenario split by input length (6 pairs per length per quantization):

| Input tokens | Quantization | Prompt speed with MTP on (tokens/s) | Generation gain | Reduction in total time |
|---|---|---:|---:|---:|
| about 8,200 | Q4 | 1,098 | 67.0% | 17.8% |
| about 8,200 | Q8 | 1,028 | 58.0% | 21.2% |
| about 32,800 | Q4 | 915 | 58.6% | 5.4% |
| about 32,800 | Q8 | 866 | 56.3% | 10.1% |

- At 32K, prefill takes most of the wall time: nearly 60% faster generation cuts total latency by only 5–10%. Pair-level data is in [mtp-pairs.csv](../../../data/LN-0010/mtp-pairs.csv), scenario summaries in [mtp.csv](../../../data/LN-0010/mtp.csv).

---

## Method

- **Machine**: an x86 mini PC with an AMD Ryzen AI Max 390, integrated Radeon 8050S, and 128 GB unified memory (96 GiB assigned to the GPU in firmware).
- **Model**: UD-Q4_K_M and Q8_0 from `unsloth/Qwen4-35B-A3B-GGUF`; MTP uses the Q8_0 draft model from the same repository, proposing up to 3 tokens at a time. Logs confirm all 42 layers of the main model on the GPU.
- **Software**: Ubuntu 26.04.1 (kernel 7.0), llama.cpp b13304, ROCm 10.0.0; flags `-t 8 -b 2048 -ub 512 -fa on`, FP16 KV cache, one slot. The Windows side uses the corresponding llama.cpp build on Windows 11.
- **Operating system comparison**: 173 generations per system, of which the 18 llama.cpp configurations ran 3 times each (54 total); the remainder tested a separate set of ONNX weights and interface, excluded from the tables above. Temperature 0, seed 8050, prompt reuse off, 18,432-token context window. An initial startup check on Ubuntu was misconfigured; after fixing it, all 18 streaming configs were rerun and only successful requests are counted.
- **Long inputs**: a fixed synthetic coding task across 8 input sizes (512 to 262,144). 28 groups per quantization × 3 runs = 168 requests. Fixed seed, temperature 0, EOS ignored (locking output lengths), context shift off, max slot 264,192 tokens. Times exclude server startup and warm-up. Sensors were polled every ~2 s (11,170 samples).
- **Questions**: public items follow a fixed manifest—20 each from WikiSQL, CRUXEval-O, GSM8K, and IFEval (single-constraint), plus 10 LongBench retrieval items—recording upstream revisions, IDs, and hashes. Our 90 stress items cover SQL, Python execution tracing, reasoning, and structured output (20 each), plus 10 retrieval items. One generation per question per quantization (360 graded answers).
- **MTP**: chat, writing, code, and summary, each with 2 Chinese and 2 English synthetic prompts; 4 scenarios × 4 prompts × 2 quantizations × off/on × 3 rounds = 192 requests (96 pairs). Output caps: 512 (chat), 1,024 (writing/code), 768 (summary); summary inputs are ~8K or ~32K. Context 40,960, thinking off, prefix reuse off, run order rotated between rounds.

## Reproduce

Scripts and full result tables are in [Keith-CY/radeon-bench](https://github.com/Keith-CY/radeon-bench/tree/94e9186cf6061a63d915eba37da493755d0e0284). Run all commands below from the root of that commit.

```bash
git clone https://github.com/Keith-CY/radeon-bench
cd radeon-bench
git checkout 94e9186cf6061a63d915eba37da493755d0e0284

# 1. Ubuntu side of the OS comparison (Windows entry point: 2-All.cmd)
python3 -I -u linux/bench.py all

# 2. long inputs
python3 -I -u linux/context.py Q4
python3 -I -u linux/context.py Q8

# 3. questions
python3 -I -u linux/quality/prepare.py
python3 -I -u linux/quality/evaluate.py public
python3 -I -u linux/quality/evaluate.py stress

# 4. MTP
python3 -I -u linux/scenarios.py

# offline check of repository result tables
python3 -I tools/verify_data.py
```

- Weight revisions and hashes, engine and ROCm versions, and prompt hashes are stored in metadata under each directory in the repository's `data/` folder.
- Tables in this article's `data/LN-0010/` are extracted from that repository's result tables with minor column renames.

## Limitations

- **One machine.** All four test suites ran on the same mini PC and were not repeated on a second identical unit.
- **The operating system comparison changes more than the OS.** Drivers, ROCm, and engine builds changed simultaneously, and Windows numbers retain only the precision shown in the report. The large Vulkan swing was not investigated.
- **Three runs per group.** Tables report medians without confidence intervals.
- **Long inputs tested one slot and one synthetic coding task.** Completing 256K proves capacity only; answer quality at that length was not tested. Free memory with Q8 dropped to 5.40 GiB, and neither concurrency nor longer outputs were measured.
- **Small question samples.** Each public set has 10–20 locally sampled items graded by our own rules, so these are not official benchmark scores; each question was generated once. 90 items cannot prove Q4 and Q8 equivalent. Most stress items failed on both, giving poor separation.
- **MTP tests did not grade output quality.** All 24 code requests with MTP on hit the output cap; completeness and runnability were not checked. The three rounds repeat the same 16 prompts rather than 96 distinct questions.
- **Power and memory figures are sensor and counter readings**, not wall power or exact unified-memory usage.

## Changelog

- 2026-12-17: First published.
