---
id: LN-0010
title: "How long do you wait for Qwen4-35B-A3B on a GEEKOM mini PC?"
subtitle: "Radeon 8050S, 128 GB of memory. We tested Q4, Q8 and multi-token prediction at up to 256K tokens, and checked published NVIDIA DGX Spark results."
date: 2026-12-17
updated: 2026-12-25
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Quantization, Decoding, Memory and caching, Model evaluation]
models: [Qwen4-35B-A3B-UD-Q4_K_M, Qwen4-35B-A3B-Q8_0]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/luokelabs/amd-ai-bench/tree/94e9186cf6061a63d915eba37da493755d0e0284
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/salesforce/WikiSQL
  - https://github.com/facebookresearch/cruxeval
  - https://github.com/openai/grade-school-math
  - https://huggingface.co/datasets/google/IFEval
  - https://huggingface.co/datasets/zai-org/LongBench
  - https://gezel.com/docs/model-scorecard/2026-12-09-spark-qwen4-sizes/
  - https://gpuwerk.com/blog/qwen4-35b-a3b-dgx-spark/
supersedes: []
datasets: [wikisql-20, cruxeval-o-20, gsm8k-20, ifeval-20, longbench-retrieval-10, radeon-bench-stress-90]
cover: ../../../assets/LN-0010/cover.svg
lang: en
summary: "On this 128 GB mini PC, we’d start with Ubuntu, ROCm and Q4. Multi-token prediction (MTP) saved about ten seconds per coding request in our tests. For long documents, what matters most is how much the model has to read again."
---

We gave Qwen4-35B-A3B a set of simulated benchmark logs and asked it to write a Python script to calculate medians and validate the samples. We fixed the input at 256K tokens and the output at 512. The first run with Q4 took **13 minutes and 5 seconds**. We sent exactly the same request again. It finished in **16 seconds**.

The model wrote at nearly the same speed both times, 32.13 and 32.11 tokens per second. On the second pass, it could reuse the work it had done on 99.998% of the input. Give it a fresh batch of logs and it has to read them all over again.

## Conclusions

For this test, we moved from the Apple silicon machines we usually use at Luoke Labs to a GEEKOM mini PC with an AMD Ryzen AI Max 390, integrated Radeon 8050S graphics and 128 GB of unified memory. Here is what we would choose after four experiments with llama.cpp.

- **Try Ubuntu first.** On the same machine, 16 of 18 configurations finished sooner under Ubuntu. The median reduction in elapsed time was 8.4%. If you already use ROCm on Windows, check the row closest to your workload in section 1 before switching.
- **Start with Q4.** Q4 finished sooner in all 28 comparisons and used 23.10 GiB less space for the main model buffers. Q8 passed one more question out of 90, but the two models disagreed on 15. Try the tasks that matter to you.
- **Watch generation speed for code and time to first token for long documents.** With MTP, Q4 generated code 79.5% faster. When summarizing 32K tokens, it generated 58.6% faster, yet the full request took only 5.4% less time.

How close is the 8050S to an **NVIDIA DGX Spark**? Its Q8 generation rate came close to one of Gezel’s published results. The gap was wider during prompt processing. Section 5 puts our measurements alongside two independent Spark tests.

We tested a previous-generation GEEKOM model. The current one is the [GEEKOM A9 MEGA](https://www.geekom.co.jp/products/geekom-a9-mega-minipc-ai-max-395-128gb-ram-2tb-ssd), with a Ryzen AI Max+ 395, Radeon 8060S graphics, 128 GB of memory and a 2 TB SSD. We haven’t tested it, so the results here apply only to the older machine.

## Data

**Prefill** measures how fast the model processes the prompt. **Decode** measures how fast it generates the response. Both rates are in tokens per second. **Time to first token** starts when we send the request and ends when the first output arrives. **Total time** runs all the way to the end of the response. We use 1K to mean 1,024 tokens.

### 1. How much time does switching to Ubuntu save?

Start with ROCm and MTP, the combination we used for the rest of the study. With 512 tokens in and 128 out, Ubuntu finished **0.19 seconds** earlier than Windows. At 16K in and the same 128 out, the saving grew to **0.66 seconds**, even as it fell from 8.1% to 3.7% of total time.

![Total time and prompt speed on Windows 11 and Ubuntu 26.04.1](../../../assets/LN-0010/fig1-windows-ubuntu-en.svg)

| Input / output | System | Prefill (tokens/s) | Decode (tokens/s) | Total time (s) | Time saved on Ubuntu |
|---|---|---:|---:|---:|---:|
| 512 / 128 | Windows 11 | 1,048 | 68.78 | 2.34 | — |
| 512 / 128 | Ubuntu 26.04.1 | 1,113 | 75.24 | 2.15 | 8.1% |
| 2,048 / 256 | Windows 11 | 1,156 | 61.97 | 5.89 | — |
| 2,048 / 256 | Ubuntu 26.04.1 | 1,193 | 67.18 | 5.51 | 6.4% |
| 16,384 / 128 | Windows 11 | 1,040 | 59.89 | 17.99 | — |
| 16,384 / 128 | Ubuntu 26.04.1 | 1,069 | 63.20 | 17.33 | 3.7% |

Both systems used the same Q4 weights. We tested two backends (ROCm and Vulkan) and three decoding modes (standard, MTP and DFlash2) at each of the three input and output lengths above. Each cell reports a median of three runs. Percentage changes use Windows 11 as the baseline and the values in [platform.csv](../../../data/LN-0010/platform.csv).

Ubuntu trailed in two cases, both on ROCm with speculative decoding off. It took 1.1% longer at 512 / 128 and 0.5% longer at 2,048 / 256. For someone working primarily at those settings, these measurements offer little reason to switch.

#### The backend matters at 16K

With MTP on and 128 tokens out, ROCm processed the prompt at similar rates on both systems. Vulkan processed just 536 tokens per second on Windows and nearly twice as many on Ubuntu.

| Backend | Windows 11 (tokens/s) | Ubuntu 26.04.1 (tokens/s) | Change |
|---|---:|---:|---:|
| ROCm | 1,040 | 1,069 | +2.8% |
| Vulkan | 536 | 1,030 | +92.0% |

The two systems measured 226.83 and 224.60 GB/s in the clpeak memory bandwidth test, a difference of about 1%. Drivers, runtimes and engine builds changed along with the OS.

### 2. How long does a 256K prompt take to read?

We fixed the output at 128 tokens and disabled prefix reuse. With Q4 and an 8K input, the first token appeared after **7.26 seconds**. At 64K the wait grew to **88.31 seconds**. At 256K it reached **768.21 seconds**. That last request took 772.71 seconds in all. Once the first token appeared, the rest took about 4.5 seconds.

![Prompt speed and wait for the first token from 512 to 262,144 input tokens](../../../assets/LN-0010/fig2-context-length-en.svg)

| Input | Quantization | Time to first token (s) | Prefill (tokens/s) | Decode (tokens/s) | Total time (s) |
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

Look at the 8K rows. Q8 generated 66.50 tokens/s against Q4’s 61.48. It also started answering 0.42 seconds later, so the full request still took 9.55 seconds against Q4’s 9.33.

At the long end, doubling the input from 128K to 256K increased the wait for Q4’s first token by a factor of 3.1. For interactive questions, it is worth timing a version that retrieves just the relevant passages.

[context.csv](../../../data/LN-0010/context.csv) also includes eight input lengths at 1,024 output tokens, four output lengths at a fixed 2K input, and the four initial and four repeat configurations below. We calculated how much longer Q8 took than Q4 in each of the 28 configurations. The increases ranged from 1.5% to 23.7%, with a median of **6.15%**.

#### Reading the same material twice

Both requests now generate 512 tokens. The first processes the entire input. The second repeats the exact request in the same server slot. Both columns report elapsed time through the end of the response.

| Input | Quantization | First request (s) | Repeat request (s) |
|---|---|---:|---:|
| 8K | Q4 | 14.20 | 7.02 |
| 8K | Q8 | 15.01 | 7.67 |
| 32K | Q4 | 43.24 | 7.74 |
| 32K | Q8 | 45.52 | 8.37 |
| 128K | Q4 | 256.73 | 10.63 |
| 128K | Q8 | 263.98 | 11.65 |
| 256K | Q4 | 784.66 | 16.12 |
| 256K | Q8 | 796.40 | 16.60 |

On the second pass, at least 99.95% of the input came from the cache. The first token arrived in 0.07 to 0.20 seconds. This explains the 16-second repeat in our opening example. Putting a new question before a document can shorten the shared prefix.

#### How much memory does Q8 leave free?

The main model buffers grew from 32.76 GiB for Q4 to 55.86 GiB for Q8. Neither run used swap. During the Q8 run, available system memory fell as low as **5.40 GiB**. That low point matters if the machine will be running other services.

| Over the whole run | Q4 | Q8 |
|---|---:|---:|
| Main model buffers, total (GiB) | 32.76 | 55.86 |
| GPU buffers (GiB) | 21.70 | 35.09 |
| Host buffers (GiB) | 11.05 | 20.77 |
| Draft model buffers (GiB) | 1.86 | 1.86 |
| Peak VRAM counter (GiB) | 32.54 | 45.96 |
| Lowest available system memory (GiB) | 14.99 | 5.40 |
| Peak swap in use (GiB) | 0 | 0 |
| Mean GPU busy rate (%) | 99.3 | 99.1 |
| Mean sensor power (W) | 118.4 | 117.3 |

[memory.csv](../../../data/LN-0010/memory.csv) covers the full run. Main model totals include both GPU and host buffers. The VRAM counter overlaps with some of those allocations, so adding the figures would double-count memory. Power readings come from a chip sensor.

### 3. Q8 passed one more question. Which answers changed?

Under the original rules, both models passed 66 public questions and both failed 9. Of the other 15, Q4 alone passed 7 and Q8 alone passed 8. **The gap was one question, but the choice of quantization changed the outcome on 15.**

| Set | Questions | Q4 passed | Q8 passed | Q4 only | Q8 only |
|---|---:|---:|---:|---:|---:|
| WikiSQL | 20 | 17 | 19 | 1 | 3 |
| CRUXEval-O | 20 | 11 | 10 | 4 | 3 |
| GSM8K | 20 | 19 | 19 | 1 | 1 |
| IFEval | 20 | 16 | 16 | 1 | 1 |
| LongBench retrieval | 10 | 10 | 10 | 0 | 0 |
| Public questions, total | 90 | 73 | 74 | 7 | 8 |
| Excluding the ambiguous item | 89 | 73 | 73 | 7 | 7 |
| Synthetic stress set | 90 | 21 | 25 | 3 | 7 |

One GSM8K price comparison allowed two readings of the sign of the difference. We kept the item in the main score and calculated a second score without it. Both models passed 73 of 89, with 14 disagreements. A two-sided exact binomial test on the disagreements gave p = 1.00 for the original public sample and p = 0.344 for the stress set. These small samples establish neither a general accuracy advantage nor equivalence.

The grading rules also matter. Checking only the final line of Python answers brought the public totals to 75 for Q4 and 77 for Q8. On the ten synthetic retrieval items, strict grading gave Q4 three passes and Q8 four. Checking just the array values changed the counts to eight and five. The right rule depends on what the downstream program can parse. [quality.csv](../../../data/LN-0010/quality.csv) lists the alternatives.

### 4. Why does MTP help code more than prose?

With multi-token prediction, a draft model proposes several tokens at once and the main model checks them together. The more it accepts, the more progress it makes in one step. We ran each prompt with MTP off and on, letting the model stop on its own up to an output limit.

![Generation speed and draft acceptance with MTP off and on, by scenario](../../../assets/LN-0010/fig3-mtp-scenarios-en.svg)

| Scenario | Quantization | MTP off (tokens/s) | MTP on (tokens/s) | Draft acceptance | Decode gain | Time saved (s) |
|---|---|---:|---:|---:|---:|---:|
| Chat | Q4 | 45.05 | 51.62 | 36.1% | 14.6% | 1.22 |
| Chat | Q8 | 41.95 | 49.25 | 38.8% | 18.0% | 0.97 |
| Writing | Q4 | 45.03 | 49.07 | 31.7% | 8.9% | 0.56 |
| Writing | Q8 | 41.98 | 48.00 | 33.7% | 14.4% | 1.65 |
| Code | Q4 | 44.96 | 80.69 | 77.7% | 79.5% | 10.05 |
| Code | Q8 | 41.88 | 74.54 | 79.8% | 78.0% | 10.69 |
| Summary | Q4 | 39.98 | 63.75 | 66.5% | 63.1% | 2.44 |
| Summary | Q8 | 37.53 | 59.36 | 67.1% | 56.9% | 4.35 |

For code, the main model accepted about 78–80% of draft tokens, and the median saving was about ten seconds per request. For writing, it accepted only about a third. All 24 code requests with MTP on reached the 1,024-token limit.

**A faster stream can still finish later.** With MTP on, 91 of 96 pairs decoded faster and 86 finished sooner. Even at temperature zero, no pair produced identical text. Two prompts show how output length can change the outcome in either direction.

- We asked for a two-week reading plan for a subway commute. Q8’s median decode rate rose from 41.67 to 49.23 tokens/s. The answer grew from 24 to 251 tokens, stretching the wait from 0.88 to 5.44 seconds.
- We asked for a short essay in Chinese about the morning the sign came down at a neighborhood photography shop. All five pairs that decoded more slowly came from this prompt. Each of those five answers was shorter and finished earlier.

#### For summaries, the length of the source matters

| Input tokens | Quantization | Prefill with MTP (tokens/s) | Decode gain | Time saved |
|---|---|---:|---:|---:|
| about 8,200 | Q4 | 1,098 | 67.0% | 17.8% |
| about 8,200 | Q8 | 1,028 | 58.0% | 21.2% |
| about 32,800 | Q4 | 915 | 58.6% | 5.4% |
| about 32,800 | Q8 | 866 | 56.3% | 10.1% |

At about 8K input tokens, MTP cut Q4’s total time by 17.8%. At about 32K, most of the request went into reading the document. A 58.6% gain in decode speed saved just 5.4% overall. [mtp.csv](../../../data/LN-0010/mtp.csv) summarizes each workload. [mtp-pairs.csv](../../../data/LN-0010/mtp-pairs.csv) gives rates, lengths and elapsed times for each pair.

### 5. How close is the Radeon 8050S to a DGX Spark?

Start with Q8_0. The 8050S generated **67.84** tokens/s. Gezel measured **69.58** on an NVIDIA DGX Spark (GB10) in its general capability suite. The gap was wider during prefill, at **1,103** and **1,346** tokens/s respectively. Relative to Gezel’s figures, our decode rate was about **2.5%** lower and our prefill rate about **18.1%** lower.

These are three independent tests of Qwen4-35B-A3B with llama.cpp and MTP. We tested only the 8050S. The Spark figures below use weights from ggml-org. We used Unsloth, so even a shared quantization label does not guarantee identical files.

| Device and source | Main weights | Workload | Prefill (tokens/s) | Decode (tokens/s) |
|---|---|---|---:|---:|
| 8050S · This study | Q8_0 | 2K in, 512 out | 1,103 | 67.84 |
| DGX Spark · [Gezel](https://gezel.com/docs/model-scorecard/2026-12-09-spark-qwen4-sizes/) | Q8_0 | General capability | 1,346 | 69.58 |
| 8050S · This study | UD-Q4_K_M | 2K in, 512 out | 1,175 | 72.50 |
| DGX Spark · [GPUwerk](https://gpuwerk.com/blog/qwen4-35b-a3b-dgx-spark/) | Q4_K_M | Mixed, 512 out | — | 64.4 |
| DGX Spark · [Gezel](https://gezel.com/docs/model-scorecard/2026-12-09-spark-qwen4-sizes/) | Q4_K_M | General capability | 1,713 | 82.84 |

**Does 2.5% measure the difference between the machines?** On the 8050S, we kept the same Q8 weights and 2K prompt and shortened the output from 512 to 128 tokens. Decode fell from 67.84 to 58.33 tokens/s. Changing output length alone moved the reading by 9.51 tokens/s, well beyond the 1.74 tokens/s separating the two Q8 results above.

The Q4 results tell a similar story. GPUwerk and Gezel both tested ggml-org’s Q4_K_M on a Spark. One measured 64.4 tokens/s and the other 82.84. Our 72.50 falls between them. The apparent winner changes depending on which Spark report you pick.

- **This study** uses group G17 in [context.csv](../../../data/LN-0010/context.csv). We used Unsloth weights, ROCm and one server slot. The model wrote code from benchmark logs. We fixed output length and took the median of three runs.
- **GPUwerk** used llama.cpp v1.1.1 (`1579b02`) on December 6. Its 12 prompts covered code, prose, JSON and reasoning, with 512 output tokens each. We show the single-request mean across two runs. The dash means that the published table did not list prefill.
- **Gezel** used llama.cpp b12977 and CUDA 13.0 on December 9–10. Each figure is the median of 33 trials, covering 11 general capability tasks repeated three times per quantization. Its 256K context window gives the available capacity. Actual prompts can be shorter.

For generating code after a short prompt, the 8050S can reach rates seen in some published Spark tests. For a fresh document hundreds of thousands of tokens long, the useful comparison is **how long each machine takes to start answering on that same input**.

## Method

- **Machine and software.** AMD Ryzen AI Max 390, Radeon 8050S and 128 GB unified memory, with 96 GiB assigned to graphics in firmware. The context, quality and MTP experiments ran on Ubuntu 26.04.1 (kernel 7.0), llama.cpp b13304 and ROCm 10.0.0 with one slot, an FP16 KV cache and `-t 8 -b 2048 -ub 512 -fa on`.
- **Weights.** Q4 and Q8 refer to [Unsloth’s](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) UD-Q4_K_M and Q8_0 files. Both used the same Q8_0 draft model with MTP, proposing up to three tokens per step. The logs confirmed that all 42 main model layers were offloaded to the GPU.
- **Operating systems.** We recorded 173 generations on each of Windows 11 and Ubuntu. The 18 llama.cpp streaming configurations ran three times each, for 54 generations per OS. The rest used separate ONNX weights and a different interface. We kept those results separate. We set the context window to 18,432, temperature to zero and the seed to 8050, with prefix reuse off. After correcting a startup check on Ubuntu, we reran all 18 streaming configurations and counted only successful requests.
- **Context and quantization.** One synthetic coding task, eight input lengths, 28 configurations per quantization and three trials each yielded 168 requests. We used ROCm and MTP, temperature zero and a fixed seed. We ignored end-of-sequence tokens to control output length and disabled context shifting. The largest slot held 264,192 tokens. Timings exclude server startup and warm-up. We collected 11,170 sensor samples at roughly two-second intervals.
- **Answer quality.** A fixed manifest records the upstream revision, ID and hash of each public question. We used only single-constraint IFEval items. The stress set included 20 items each for SQL, Python tracing, reasoning and structured output, plus ten for retrieval. Both models ran with MTP on, thinking off and temperature zero. Each answered every question once, giving 360 grades. The primary rule counted answers that hit the output cap as failures.
- **MTP pairs.** Each of four workloads had two Chinese and two English prompts. We ran both quantizations with MTP off and on for three rounds, varying the order, for 192 requests. We set the context window to 40,960 and disabled thinking and prefix reuse. Output limits were 512 tokens for chat, 1,024 for writing and code, and 768 for summaries.
- **MTP statistics.** Each workload had 12 pairs per quantization, with six pairs per length for summaries. Speeds are medians. We calculated gains and time saved within each prompt and round before taking the median. Draft acceptance is the total number of tokens accepted divided by the total proposed.

## Reproduce

The scripts and measurements are in [luokelabs/amd-ai-bench](https://github.com/luokelabs/amd-ai-bench/tree/94e9186cf6061a63d915eba37da493755d0e0284). These four commands check the published results without downloading model weights.

```bash
git clone https://github.com/luokelabs/amd-ai-bench
cd amd-ai-bench
git checkout 94e9186cf6061a63d915eba37da493755d0e0284
python3 -I tools/verify_data.py
```

To rerun inference on a matching Ubuntu machine, follow the [setup instructions](https://github.com/luokelabs/amd-ai-bench/tree/94e9186cf6061a63d915eba37da493755d0e0284/linux) and use Python 3.12 or later. The initial setup downloads the weights and runtime. Use `2-All.cmd` for the Windows side of the comparison.

```bash
# First-time setup and verification
python3 -I -u linux/assets.py fetch
python3 -I -u linux/assets.py check

# Platform comparison and context sweep
python3 -I -u linux/bench.py all
python3 -I -u linux/context.py Q4
python3 -I -u linux/context.py Q8

# Public questions, synthetic stress tests and MTP workloads
python3 -I -u linux/quality/prepare.py
python3 -I -u linux/quality/evaluate.py public
python3 -I -u linux/quality/evaluate.py stress
python3 -I -u linux/scenarios.py
```

See the [measurement notes and metadata](https://github.com/luokelabs/amd-ai-bench/tree/94e9186cf6061a63d915eba37da493755d0e0284/data) for weight revisions, file hashes, engine versions and prompt hashes. The six accompanying CSV files contain our local results with a few column names changed. The original Spark reports are linked in section 5.

## Limitations

- These are preliminary measurements on one machine. We ran each OS and context configuration three times and repeated each MTP prompt three times per setting. We did not estimate confidence intervals. Windows figures retain the precision of the original report.
- The 256K test establishes that this prompt fits in a single slot. Retrieval accuracy at that length, memory headroom under concurrency and whole-system energy efficiency remain open questions.
- We sampled 10 to 20 questions per public dataset and used local grading rules. Both models failed 62 of the synthetic stress items, limiting the sample’s ability to distinguish them.
- The 96 MTP pairs include repeated runs of the same 16 prompts. We did not grade those replies. The Spark reports differ in prompts, weight sources, engine builds and aggregation, limiting cross-study comparisons.

## Changelog

- 2026-12-17: First published.
- 2026-12-25: The script repository Keith-CY/radeon-bench was renamed amd-ai-bench; links and reproduce commands now point to the team repository luokelabs/amd-ai-bench at the same commit.
