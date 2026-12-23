---
id: LN-0016
title: "Is local AI on Ryzen AI viable? We tested four channels on one APU"
subtitle: "The same bills score almost alike on all four, and the NPU and CPU, which need no GPU, show a different kind of potential."
date: 2026-12-23
updated: 2026-12-23
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Model evaluation, Concurrency, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/luokelabs/luoke-bench
  - https://github.com/Keith-CY/amd-ai-bench/tree/v0.3.1
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0016-media
supersedes: []
datasets: [luoke-bench-bills-55, luoke-bench-mail-48]
cover: ../../../assets/LN-0016/cover.svg
lang: en
summary: "Across 55 anonymized bills, each of four channels read 36 or 37 right with no wrong reading accepted, yet only 32 bills were right on all four. Vulkan and ROCm took about 8.5 minutes, the CPU 22:04, and the NPU 28:31."
---

We maintain a bill-extraction benchmark for the Luoke mail assistant: 55 anonymized real bills from which a local model extracts amounts, dates and line items for programmatic verification. Previously run only on Macs, the suite was moved unchanged to a Ryzen AI Max 390 128 GB system and run once per channel across llama.cpp on Vulkan, ROCm and CPU, plus FastFlowLM on NPU.

The evaluation script was unchanged. The four channels read 37, 36, 37 and 36 bills right, though bill-by-bill inspection shows more variation than the totals imply. On this set the answer is yes: the GPU reads the 55 bills in about 8.5 minutes, and the NPU and CPU, without the GPU, read as many right in 22 to 29 minutes.

## Conclusions

- **All four channels reach similar totals with no dangerous errors.** Of 55 bills, each channel read 36 or 37 right, and all 14 or 15 wrong readings were caught by verification. Both "wrong, accepted" and "unusable" are 0 across all channels.
- **Matching totals do not mean identical per-bill results.** 32 bills were read right on all four channels and 11 wrong on all four, while 8 varied by channel; any two channels differed on 4 to 7 bills.
- **The main gap is runtime.** Vulkan and ROCm each finished in about 8.5 minutes, whereas CPU took 22:04 and NPU took 28:31. In a separate 48-request mail-triage replay, the GPU handled about 17.5 requests per minute sequentially and 38 to 39 at concurrency 8.

## Data

### 1. Bills: how many right, how long

![Verdicts and time for 55 bills on four channels](../../../assets/LN-0016/fig1-bills-en.svg)

| Channel | Right, accepted | Right, not accepted | Wrong, caught | Unusable | Wrong, accepted | Not run | Read right | Time (min:sec) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 22 | 15 | 14 | 0 | 0 | 4 | 37 | 8:13 |
| llama.cpp ROCm | 18 | 18 | 15 | 0 | 0 | 4 | 36 | 8:28 |
| llama.cpp CPU | 22 | 15 | 14 | 0 | 0 | 4 | 37 | 22:04 |
| FastFlowLM NPU | 22 | 14 | 15 | 0 | 0 | 4 | 36 | 28:31 |

Each bill receives one of six verdicts. "Right, accepted" means the extraction was right and passed verification; "right, not accepted" means it was right, but the bill lacked a checkable total so the program did not accept it; "wrong, caught" means an incorrect extraction rejected by verification; "wrong, accepted" is the only dangerous verdict and is 0 on every channel. The 4 "not run" bills exceed 6,000 characters and were skipped by rule.

Vulkan and ROCm differ by 15 seconds. CPU runtime is 2.6 to 2.7 times that of the GPU, and NPU runtime is 3.4 to 3.5 times. The NPU runs FastFlowLM's `qwen4-lowmem:35b-a3b`, which uses different weights from the UD-Q4_K_M file run on GPU and CPU.

Counts read right by bill category are shown below:

| Kind of bill | Bills (run) | Vulkan | ROCm | CPU | NPU |
|---|---:|---:|---:|---:|---:|
| China Mobile phone bill | 8 | 5 | 3 | 3 | 3 |
| BOCOM card statement | 7 | 6 | 6 | 6 | 6 |
| CCB card statement | 5 | 3 | 3 | 3 | 3 |
| SPDB card summary | 6 | 5 | 6 | 6 | 6 |
| CMB card statement | 6 | 6 | 5 | 5 | 5 |
| CMB card summary | 9 | 3 | 4 | 4 | 3 |
| CMB card notice | 10 | 9 | 9 | 10 | 10 |

CMB card summaries were the hardest, with only 3 or 4 of 9 read right and errors concentrated in due dates and minimum payments. CMB card notices were the easiest, with 9 or 10 of 10 read right. There are 11 BOCOM card statements; the table counts the 7 that ran, and the other 4 are the bills too long to run, which the bills column of `bills-by-kind.csv` includes. Full figures are in [bills.csv](../../../data/LN-0016/bills.csv) and [bills-by-kind.csv](../../../data/LN-0016/bills-by-kind.csv).

<video autoplay muted loop playsinline controls poster="https://raw.githubusercontent.com/luokelabs/luoke-research/main/assets/LN-0016/video-bills.jpg" src="https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-vulkan.mp4" style="max-width:100%"></video>

Recording: [the whole Vulkan pass over the 55 bills](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-vulkan.mp4), about 1 minute: idle waits are cut and the whole is sped up about 1.4x; the real time of each bill is on screen. The other three channels: [ROCm](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-rocm.mp4) · [CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-cpu.mp4) · [NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-npu.mp4).

### 2. Bill by bill: 8 depend on the channel

![The verdict of every bill on the four channels](../../../assets/LN-0016/fig2-per-bill-en.svg)

Among the 51 bills that ran, 32 were right on all four channels, 11 were wrong on all four, and 8 were right on some channels and wrong on others. The matrix below counts bills with differing verdicts between each pair of channels (across any of the six verdicts):

| | Vulkan | ROCm | CPU | NPU |
|---|---:|---:|---:|---:|
| Vulkan | – | 7 | 7 | 6 |
| ROCm | 7 | – | 6 | 7 |
| CPU | 7 | 6 | – | 4 |
| NPU | 6 | 7 | 4 | – |

With temperature set to 0 and identical prompts, changing channels still shifted verdicts on 4 to 7 bills. ROCm had 4 fewer "right, accepted" bills than the other three channels (18 vs. 22), offset under "right, not accepted". Because each channel ran once, we cannot separate channel effects from run-to-run variation. Per-bill verdicts and times are in [bills-per-bill.csv](../../../data/LN-0016/bills-per-bill.csv), and pairwise counts in [bills-agreement.csv](../../../data/LN-0016/bills-agreement.csv).

### 3. Replaying 48 mail-triage requests

Bill scores measure extraction accuracy. To observe serving throughput and latency under application requests, we recorded requests sent by the mail assistant to the engine and replayed 48 of them unchanged at concurrencies of 1, 4 and 8.

![Replaying 48 requests: requests a minute and time to first token](../../../assets/LN-0016/fig3-replay-en.svg)

| Channel | At once | Requests a minute | First token (s) | Per request (s) | Tokens/s in all | Output tokens | Answers identical to one at a time |
|---|---:|---:|---:|---:|---:|---:|---:|
| llama.cpp ROCm | 1 | 17.5 | 0.27 | 2.97 | 40.1 | 6,591 | – |
| llama.cpp ROCm | 4 | 33.7 | 0.97 | 5.73 | 76.6 | 6,547 | 6 |
| llama.cpp ROCm | 8 | 38.4 | 1.89 | 8.93 | 87.6 | 6,562 | 3 |
| llama.cpp Vulkan | 1 | 17.7 | 0.30 | 2.84 | 41.7 | 6,791 | – |
| llama.cpp Vulkan | 4 | 31.7 | 1.01 | 6.23 | 74.6 | 6,779 | 2 |
| llama.cpp Vulkan | 8 | 39.4 | 1.95 | 9.68 | 90.2 | 6,602 | 3 |
| FastFlowLM NPU | 1 | 2.1 | 0.84 | 29.34 | 13.8 | 19,183 | – |

All requests completed with zero failures. Both GPU backends performed similarly: moving from concurrency 1 to 8 roughly doubled throughput (about 2.2x requests per minute) while median time to first token rose from about 0.3 s to about 1.9 s. On the GPU the 48 requests total 50,910 input tokens, of which 42,023 were reused from the prefix cache during sequential replay.

Concurrency alters exact outputs: at concurrency 4 or 8, only 2 to 6 of the 48 responses match the sequential run character for character. This mirrors the bill-level findings: fine-grained outputs vary even when aggregate metrics look steady.

The NPU's 2.1 requests per minute cannot be directly compared with GPU throughput. On the same 48 requests, the NPU generated 19,183 output tokens, 2.8 to 2.9 times as many as the GPU, resulting in a 29.34 s median per request. We did not verify what accounts for the extra output, as replay logs retain only answer hashes. GPU utilization was 0% during the NPU run. Full metrics are in [replay.csv](../../../data/LN-0016/replay.csv).

<video autoplay muted loop playsinline controls poster="https://raw.githubusercontent.com/luokelabs/luoke-research/main/assets/LN-0016/video-replay.jpg" src="https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-replay-gpu.mp4" style="max-width:100%"></video>

Recording: [the terminal panel during the ROCm and Vulkan replay](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-replay-gpu.mp4), at about 15x, 1 minute. The NPU pass has its own: [about 28x, 1 minute](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-replay-npu.mp4).

### 4. Outlook: where the NPU's potential lies

This section is our judgment, not a measurement.

- **What the data already shows**　The NPU read 36 bills right, as many as ROCm, and likewise had no wrong reading accepted; GPU utilization was 0% during the NPU replay. Background work that is not time-critical, such as reading bills or triaging mail, can go to the NPU on these scores, leaving the GPU and the 96 GiB assigned to it for work that needs an immediate answer.
- **How far speed is behind**　For the 55 bills the NPU took 28:31 and Vulkan 8:13. In the replay the NPU produced 13.8 tokens/s in all against 40.1 to 41.7 for the GPU run sequentially, about a third. The NPU's output is 2.8 to 2.9 times as long as the GPU's; if the extra part can be removed each request gets faster, but we did not verify that, and it would not close the gap in decoding speed.
- **Evidence still missing**　How much the NPU and the GPU slow each other down when each runs a task at the same time was not measured. Power was not measured with an outlet meter, so this article neither supports nor refutes the claim that the NPU uses less energy. The two sides do not run the same weights. Concurrency on the NPU was not measured.

These four are what we will measure next. Until then, the NPU's potential here means good enough scores without occupying the GPU, not higher speed or lower energy use.

## Method

- **Machine and software**　Ryzen AI Max 390 (12 cores, Radeon 8050S integrated graphics), 128 GB of unified memory with 96 GiB assigned to the GPU by firmware. Ubuntu 26.04.1 (kernel 7.0), ROCm and Vulkan builds of llama.cpp b13304, ROCm runtime 10.0.0; FastFlowLM 1.0.17, NPU firmware 1.1.2.65.
- **Models**　GPU and CPU run the UD-Q4_K_M quantization of Qwen4-35B-A3B from [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF). The NPU runs `qwen4-lowmem:35b-a3b` provided by FastFlowLM.
- **Bills**　`mail/bills` in [luoke-bench](https://github.com/luokelabs/luoke-bench): 55 anonymized real bills, each with a field-verified reference answer. `run_bills.py` is run without modification with `--base-url` pointed at the local server. Temperature is 0; requests enforce a strict JSON Schema with thinking disabled; output is capped at 4,000 tokens per bill, and bills over 6,000 characters are skipped. llama.cpp runs with `-ngl 999 -c 20480 -np 1`.
- **Replay**　The first 48 requests sent by the mail assistant during triage evaluation (using synthetic emails), replayed unchanged via `--replay` in [amd-ai-bench](https://github.com/Keith-CY/amd-ai-bench/tree/v0.3.1) 0.3.1. Each prompt is roughly 1,060 tokens. First-token and per-request times are medians across the 48 requests; requests per minute and aggregate tokens/s are computed over total pass duration. Logged results store sizes, timings and response hashes only.
- **Where the CPU row comes from**　It started as an initial ROCm attempt: starting the ROCm server manually without the runtime library path meant the engine saw no GPU, raised no error, and executed the full model on the CPU. We spotted it because runtime was 2.7 times that of Vulkan. That run is kept and labelled as CPU, after which ROCm was rerun with the runtime path set, logging device ROCm0.
- **Runs and order**　Bills ran once per channel with one server active at a time. GPU replay ran twice, with the second pass reported in the table; across passes, sequential requests per minute matched and concurrencies 4 and 8 were within 6%. NPU replay ran once, at concurrency 1 only.
- **Recordings**　The terminal was recorded for every group. Each is cut to about 1 minute. In the four bill recordings idle waits are capped at 1.5 seconds and the whole is then sped up about 1.4x, and the colours were added over the recorded output by verdict; the two replay recordings play at about 15x and 28x, with local paths replaced by placeholders.

## Reproduce

You need a machine with matching hardware (Ryzen AI Max 390 128 GB), both builds of llama.cpp b13304, the ROCm runtime and the weights noted above. The bill dataset and evaluation script are in luoke-bench; the replay request file is not public and can be replaced with your own captured requests.

```bash
HOST=127.0.0.1

# GPU: the ROCm build needs its runtime; check that the engine sees the GPU first
export LD_LIBRARY_PATH=<llama.cpp dir>:<ROCm runtime>/lib
llama-server --list-devices          # should list ROCm0
llama-server -m Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf \
  -ngl 999 -c 20480 -np 1 --host 127.0.0.1 --port 18080

# Bills: the luoke-bench script; app code from the bench-real-mail branch of luoke-mail
LUOKE_MAIL=<luoke-mail> python3 mail/bills/run_bills.py \
  --base-url "http://$HOST:18080/v1" --model qwen4-35b-a3b-q4 --label <name>

# NPU: FastFlowLM instead
flm serve qwen4-lowmem:35b-a3b       # listens on 52625
LUOKE_MAIL=<luoke-mail> python3 mail/bills/run_bills.py \
  --base-url "http://$HOST:52625/v1" --model qwen4-lowmem:35b-a3b --label <name>

# Replay: amd-ai-bench 0.3.1; one chat-completions request body per line
cargo install amd-ai-bench
aab run --models qwen4-35b-a3b-q4 --backends rocm,vulkan --no-concurrency \
  --replay requests.jsonl --replay-limit 48 --replay-concurrency 1,4,8
aab run --endpoint "http://$HOST:52625/v1" --endpoint-channel npu \
  --endpoint-model qwen4-lowmem:35b-a3b --no-concurrency \
  --replay requests.jsonl --replay-limit 48 --replay-concurrency 1

```

## Limitations

- Bills ran 1 time per channel. Neither the 8 bills that depend on the channel nor ROCm's 4 fewer "right, accepted" were rerun to separate a channel difference from run-to-run variation.
- The model on the NPU is not the same weights as on the GPU and CPU, so the NPU row is not "the same model on another channel".
- The NPU replay produced 2.8 to 2.9 times the GPU's output for a reason we did not verify; its requests a minute cannot be compared with the GPU's.
- One machine, one model, one set of bills (55, of which 4 were too long to run).
- The request file of the replay is not public, so that section cannot be reproduced to the letter by others.
- The CPU row was not a planned measurement: it is what the ROCm build does when it sees no GPU, with thread count and other settings left at their defaults.

## Changelog

- 2026-12-23: first published.
