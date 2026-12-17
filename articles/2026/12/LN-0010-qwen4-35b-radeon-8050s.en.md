---
id: LN-0010
title: "Qwen4-35B-A3B on a Radeon 8050S: OS, 256K context, Q4 vs Q8, MTP"
subtitle: "Ryzen AI Max 390 128 GB, llama.cpp with ROCm: 256K first read takes about 13 minutes, Q8 is 6% slower, MTP makes code generation about 79% faster"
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
lang: en
summary: "On a mini PC with a Ryzen AI Max 390 (integrated Radeon 8050S, 128 GB of unified memory) we measured four things about Qwen4-35B-A3B with llama.cpp and ROCm. Moving the same Q4 weights from Windows 11 to Ubuntu 26.04.1 made 16 of 18 configurations finish sooner, with a median reduction of 8.4%. Q4 and Q8 both completed a 262,144-token input, waiting 768 and 780 seconds for the first token; Q8 took longer in all 28 groups, by a median of 6.15%, and free system memory fell to 5.40 GiB. On 90 public questions Q4 and Q8 passed 73 and 74, and 73 each once an ambiguous question is removed. With multi-token prediction (MTP) on, 91 of 96 request pairs generated faster: about 79% faster for code, 9–14% for writing."
---

> This is a model testing note from Luoke Labs. We usually measure local models on Apple silicon; this one moves to an x86 mini PC: an AMD Ryzen AI Max 390 with an integrated Radeon 8050S and 128 GB of unified memory. The questions: on a machine like this, which operating system to run Qwen4-35B-A3B on, how long an input fits, whether Q8 is worth the extra memory, and which tasks multi-token prediction helps.

## Conclusions

- **Operating system: most configurations are faster on Ubuntu; ROCm with MTP finishes 3.7–8.1% sooner.** With the same Q4 weights and the same inputs, Ubuntu 26.04.1 finished sooner than Windows 11 in **16 of 18** llama.cpp configurations, with a median reduction of **8.4%**. The Vulkan backend changed far more: at a 16,384-token input its prompt speed went from 536 to 1,030 tokens/s. The system, the drivers and the engine build all changed together, so these differences cannot all be attributed to the operating system.
- **Long inputs: Q4 and Q8 both completed 256K, and the first read takes about 13 minutes.** With a 262,144-token input and no prefix reuse, the first token arrived after **768 and 780 seconds**; asking again on the same prefix (99.998% reused) took **16.1 and 16.6 seconds** for the whole request. Q8 took longer in all 28 groups, by a median of **6.15%**; its main model buffers are 55.86 GiB (Q4: 32.76 GiB) and free system memory fell to **5.40 GiB** over the run (Q4: 14.99 GiB).
- **Quality and MTP: a small sample shows no accuracy gain from Q8; MTP helps code and summaries a lot, chat and writing a little.** On 90 public questions Q4 and Q8 passed **73 and 74**, and 73 of 89 each once an ambiguous question is removed; the sample is too small to call them equivalent. With MTP on, **91 of 96** request pairs generated faster: about **78–80%** faster for code, 57–63% for summaries, 15–18% for chat and 9–14% for writing.

---

## Data

### 1. Windows 11 vs Ubuntu 26.04.1 (Q4, llama.cpp)

The 18 llama.cpp configurations are two backends (ROCm, Vulkan) × three decoding modes (no speculation, MTP, another draft model) × three input and output sizes. The table lists the three sizes for ROCm with MTP; the rest is in [platform.csv](../../../data/LN-0010/platform.csv). Each cell is the median of three runs, and the reduction is relative to Windows.

| Input / output tokens | System | Prompt speed (tokens/s) | Generation speed (tokens/s) | Total time (s) | Reduction on Ubuntu |
|---|---|---:|---:|---:|---:|
| 512 / 128 | Windows 11 | 1,048 | 68.78 | 2.34 | — |
| 512 / 128 | Ubuntu 26.04.1 | 1,113 | 75.24 | 2.15 | 8.1% |
| 2,048 / 256 | Windows 11 | 1,156 | 61.97 | 5.89 | — |
| 2,048 / 256 | Ubuntu 26.04.1 | 1,193 | 67.18 | 5.51 | 6.4% |
| 16,384 / 128 | Windows 11 | 1,040 | 59.89 | 17.99 | — |
| 16,384 / 128 | Ubuntu 26.04.1 | 1,069 | 63.20 | 17.33 | 3.7% |

- The two configurations where Ubuntu was slower are both ROCm without speculative decoding: 1.1% slower at 512 / 128 and 0.5% slower at 2,048 / 256.
- The longer the input, the more of the time goes to reading it, and the less a faster generation changes the total.

Prompt speed of the two backends with MTP at 16,384 tokens in and 128 out:

| Backend | Windows 11 (tokens/s) | Ubuntu 26.04.1 (tokens/s) | Change |
|---|---:|---:|---:|
| ROCm | 1,040 | 1,069 | +2.8% |
| Vulkan | 536 | 1,030 | +92.0% |

- The memory bandwidth microbenchmark (clpeak) is essentially the same on both: 226.83 vs 224.60 GB/s.

### 2. Inputs from 512 to 262,144 tokens (Ubuntu, ROCm with MTP)

No prefix reuse, 128 generated tokens, median of three runs. 1K is 1,024 tokens.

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

- Prompt speed falls from about 1,170 tokens/s at 2K to about 340 tokens/s at 256K; generation also slows as the context grows, to 27–28 tokens/s at 256K.
- Across all 28 groups (also 8 sizes with 1,024 output tokens, 4 output lengths at a fixed 2K input, and 4 pairs of a first read followed by a reused prefix) Q4 had the shorter total time. The increase of Q8 over Q4, group by group, has a median of 6.15%, a maximum of 23.7% at the 512-token input and a minimum of 1.5% at 256K. The full table is [context.csv](../../../data/LN-0010/context.csv).

A first read, then one more request on the same prefix (512 output tokens):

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

- With reuse, 99.95–100% of the prefix was found and the first token arrived in 0.07–0.20 seconds. This is the cost of repeating the same input, and says nothing about how long a new document takes.

Memory and load over the whole run ([memory.csv](../../../data/LN-0010/memory.csv)):

| Over the whole run | Q4 | Q8 |
|---|---:|---:|
| Main model buffers, total (GiB) | 32.76 | 55.86 |
| Of which on the GPU (GiB) | 21.70 | 35.09 |
| Of which on the host (GiB) | 11.05 | 20.77 |
| Draft model buffers (GiB) | 1.86 | 1.86 |
| Peak of the video memory counter (GiB) | 32.54 | 45.96 |
| Lowest free system memory (GiB) | 14.99 | 5.40 |
| Peak swap in use (GiB) | 0 | 0 |
| Mean GPU busy rate (%) | 99.3 | 99.1 |
| Mean of the power sensor (W) | 118.4 | 117.3 |

- The buffers and the video memory counter overlap in what they count, so they cannot be added up as the total use of unified memory. Power is the chip's sensor, not power at the wall.

### 3. Accuracy of Q4 vs Q8

One generation per question per quantization, temperature 0, thinking off. Reaching the output limit counts as a fail. "Only Q4" and "only Q8" are the questions where the two differ.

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

- The two differ on 15 public questions, 7 won by Q4 and 8 by Q8; a two-sided exact binomial test gives p = 1.00. On the stress questions p = 0.344.
- The ambiguous question is a price comparison from the GSM8K sample whose sign can be read two ways; it is removed only in the sensitivity analysis.
- The scoring rule changes the numbers. If only the last line of the answer is checked for the Python questions, the public totals become 75 for Q4 and 77 for Q8. The 10 retrieval questions of the stress set pass 3 and 4 under the strict rule, and 8 and 5 when only the values of the array are checked. Every variant is in [quality.csv](../../../data/LN-0010/quality.csv).

### 4. Multi-token prediction (MTP) on four kinds of task

Four scenarios with 4 synthetic prompts each (2 Chinese, 2 English), generated until the model stops; the same prompt with MTP off and on makes a pair, 12 pairs per scenario per quantization. Speeds are medians over the pairs; the gain and the time saved are computed per pair, then the median is taken; the acceptance rate is all accepted draft tokens over all proposed.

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

- With MTP on, 91 of 96 pairs generated faster and 86 received the whole answer sooner. The 5 slower pairs all come from one Chinese writing prompt.
- The higher the acceptance, the larger the gain: about 78–80% for code, about 32–34% for writing.
- Faster generation does not mean an earlier finish: at temperature 0 the answers with MTP off and on are not identical (none of the 96 pairs match), and their lengths change. One chat prompt on Q8 went from a 24-token answer to a 251-token answer with MTP on, and from 0.88 to 5.44 seconds in total.

The summary scenario split by input length (6 pairs per length per quantization):

| Input tokens | Quantization | Prompt speed with MTP on (tokens/s) | Generation gain | Reduction in total time |
|---|---|---:|---:|---:|
| about 8,200 | Q4 | 1,098 | 67.0% | 17.8% |
| about 8,200 | Q8 | 1,028 | 58.0% | 21.2% |
| about 32,800 | Q4 | 915 | 58.6% | 5.4% |
| about 32,800 | Q8 | 866 | 56.3% | 10.1% |

- In a 32K summary most of the time goes to reading the input: generation is nearly 60% faster and the total only 5–10% shorter. Pair-by-pair data is in [mtp-pairs.csv](../../../data/LN-0010/mtp-pairs.csv), the per-scenario summary in [mtp.csv](../../../data/LN-0010/mtp.csv).

---

## Method

- **Machine**: a mini PC with an AMD Ryzen AI Max 390, an integrated Radeon 8050S and 128 GB of unified memory, of which the firmware assigns 96 GiB to the GPU.
- **Model**: UD-Q4_K_M and Q8_0 from `unsloth/Qwen4-35B-A3B-GGUF`; multi-token prediction uses the Q8_0 draft model from the same repository and proposes at most 3 tokens at a time. The logs confirm all 42 layers of the main model on the GPU.
- **Software**: Ubuntu 26.04.1 (kernel 7.0), llama.cpp b13304, ROCm 10.0.0; arguments `-t 8 -b 2048 -ub 512 -fa on`, FP16 KV, one slot. The Windows side is the corresponding llama.cpp build on Windows 11.
- **Operating system comparison**: 173 generations per system, of which the 18 llama.cpp configurations ran 3 times each, 54 in all; the rest are tests of a separate set of ONNX weights and another interface, kept out of the tables above. Temperature 0, seed 8050, prompt reuse off, an 18,432-token context window. The first startup check on Ubuntu was wrong; after fixing it the 18 streaming configurations were rerun, and only successful requests are counted.
- **Long inputs**: a fixed synthetic coding task at 8 input sizes (512 to 262,144). 28 groups per quantization, 3 runs each, 168 requests in all. Fixed seed, temperature 0, the end-of-sequence token ignored (so output lengths are fixed), no context shift, a largest slot of 264,192 tokens. Times exclude server startup and warm-up. Sensors were sampled about every 2 seconds, 11,170 samples in all.
- **Questions**: the public questions follow a fixed list: 20 each from WikiSQL, CRUXEval-O, GSM8K and IFEval (single-constraint), and 10 LongBench retrieval questions; the list records upstream revisions, question ids and hashes. Our own 90 stress questions: 20 each of SQL, Python execution tracing, reasoning and structured output, and 10 of retrieval. One generation per question per quantization, 360 graded answers in all.
- **MTP**: chat, writing, code and summary, each with 2 Chinese and 2 English synthetic prompts; 4 scenarios × 4 prompts × 2 quantizations × off and on × 3 rounds, 192 requests and 96 pairs. Chat outputs at most 512 tokens, writing and code 1,024, summary 768; summary inputs are about 8K or 32K. A 40,960-token context, thinking off, prefix reuse off, the order of runs changed between rounds.

## Reproduce

The programs and every result table are in [Keith-CY/radeon-bench](https://github.com/Keith-CY/radeon-bench/tree/94e9186cf6061a63d915eba37da493755d0e0284); the commands below run from the root of that commit.

```bash
git clone https://github.com/Keith-CY/radeon-bench
cd radeon-bench
git checkout 94e9186cf6061a63d915eba37da493755d0e0284

# 1. the Ubuntu side of the operating system comparison (the Windows side starts from 2-All.cmd)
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

# check the repository's result tables offline
python3 -I tools/verify_data.py
```

- The revisions and hashes of the weights, the versions of the engine and of ROCm, and the hash of each prompt are in the metadata under that repository's `data/` directories.
- The tables in this article's `data/LN-0010/` are taken from that repository's result tables, with a few columns renamed.

## Limitations

- **One machine.** All four sets of tests ran on the same mini PC and were not repeated on a second one of the same configuration.
- **The operating system comparison changes more than the operating system.** Drivers, ROCm and the engine build changed with it, and the Windows numbers keep only the precision shown in the report. The large change on Vulkan was not investigated.
- **Three runs per group.** The tables give medians and no confidence intervals.
- **Long inputs were measured with one slot and one synthetic coding task.** Completing 256K only shows that it fits; whether answers over inputs that long are correct was not tested. Free memory with Q8 fell to 5.40 GiB, and neither concurrency nor longer outputs were measured.
- **The question samples are small.** Each public set has 10–20 questions, sampled locally and graded by our own rules, so these are not official scores of those benchmarks; each question was generated once. 90 questions cannot show that Q4 and Q8 are equivalent. Most stress questions failed on both, so they separate the two poorly.
- **The MTP test did not grade the answers.** All 24 code requests with MTP on wrote up to the output limit, and whether the code is complete or runs was not checked. The three rounds repeat the same 16 prompts; they are not 96 different questions.
- **Power and memory are sensor and counter readings**, not power at the wall and not an exact figure for unified memory.

## Changelog

- 2026-12-17: First published.
