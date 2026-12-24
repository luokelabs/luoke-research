---
id: LN-0017
title: "How much do the GPU and NPU slow each other down on Ryzen AI?"
subtitle: "Running two copies of Qwen4 at once, the GPU keeps 94% of its speed and the NPU 72%; the NPU's extra loss tracks package power."
date: 2026-12-24
updated: 2026-12-24
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Concurrency, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/Keith-CY/amd-ai-bench
  - https://github.com/Keith-CY/amd-ai-bench/tree/lab-data
  - https://ezcook.de/amd-ai-bench/interference/
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0017-media
supersedes: []
datasets: []
cover: ../../../assets/LN-0017/cover.svg
lang: en
summary: "On one Ryzen AI Max 390 the GPU writes 44 to 47 tokens/s, the CPU 23.5 and the NPU 14.0. With the GPU and the NPU running together the GPU keeps 94% of its speed and the NPU 72%. The NPU loses almost nothing below about 85 W of package power and about 0.7% per watt above it."
---

An APU combines a CPU, an integrated GPU and an NPU that share memory, power and cooling. In the [previous note](LN-0016-luoke-bench-bills-on-amd-channels.en.md) the same bills ran across four channels, one engine at a time. This note examines what happens when the GPU and the NPU work at once: how much each slows down and where the loss comes from.

We first ran the same standard speed test on all four channels, splitting each request into reading the prompt and writing the reply and recording package power for each. We then ran the same model on the GPU and the NPU at once and broke the slowdown down with loads of adjustable strength.

## Conclusions

- **The GPU writes fastest; the NPU ranks second at reading prompts.**　Vulkan and ROCm write at 47.4 and 44.5 tokens/s, the CPU at 23.5 and the NPU at 14.0; the NPU reads prompts at 409 tokens/s, 2.6 times the CPU.
- **Running together slows the two unevenly.**　The GPU keeps 94% of its reply speed and the NPU 72%; together they write about 51 tokens/s, about 14% above the GPU's 44.8 alone.
- **The NPU's slowdown tracks package power, with a knee.**　With the GPU busy a quarter of the time the NPU drops by 2%; with the GPU busy all the time, by 26%. Below about 85 W of package power there is almost no loss, and above it about 0.7% per watt.
- **The NPU also slows down on its own as the machine warms.**　Across three idle readings in one run, prompt reading fell from 378 to 228 tokens/s while the CPU went from 75°C to 89°C.

## Data

### 1. How fast each channel is alone

![Reply and prompt speed on the four channels](../../../assets/LN-0017/fig1-channels-en.svg)

| Channel | Writing the reply (tokens/s) | Reading the prompt (tokens/s) | First token, 2,048 tokens in (s) | First token, 8,192 tokens in (s) |
|---|---:|---:|---:|---:|
| llama.cpp Vulkan | 47.4 | 1,166 | 1.76 | 6.88 |
| llama.cpp ROCm | 44.5 | 1,123 | 1.82 | 7.28 |
| llama.cpp CPU | 23.5 | 155 | 13.20 | 56.09 |
| FastFlowLM NPU | 14.0 | 409 | 5.01 | 20.83 |

The first two columns come from requests of 2,048 tokens in and 256 out, median of 3; prompt speed is input tokens divided by the time to the first token. The NPU is the slowest at writing replies but much faster than the CPU at reading prompts: for 8,192 tokens in, the CPU waits 56 seconds for the first token and the NPU 21. Full results for all three request sizes are in [channels-speed.csv](../../../data/LN-0017/channels-speed.csv).

![Terminal panel of the standard speed test on the NPU channel](../../../assets/LN-0017/speed-npu.webp)

Recording: the full speed test on the NPU channel in about 1 minute, at about 3.5x. Full-resolution videos: [GPU (ROCm and Vulkan)](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-gpu.mp4) · [CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-cpu.mp4) · [NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-npu.mp4)

### 2. What the machine does while reading and while writing

![Package power on the four channels while reading prompts and writing replies](../../../assets/LN-0017/fig2-power-en.svg)

| Channel | Reading prompts (W) | Writing replies (W) | Tokens/s per watt | Joules per output token | CPU peak (°C) |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 120.7 | 100.2 | 0.433 | 4.27 | 77 |
| llama.cpp ROCm | 115.9 | 85.4 | 0.446 | 4.13 | 70 |
| llama.cpp CPU | 86.9 | 78.8 | 0.276 | 15.67 | 97 |
| FastFlowLM NPU | 95.3 | 57.8 | 0.189 | 9.20 | 97 |

Power is the package power the chip reports, not outlet power. Tokens/s per watt and energy per output token cover the whole one-user test, including the time spent reading prompts.

Writing on the NPU draws 58 W, the lowest of the four channels, but it writes slowly, which puts its energy per output token at about 2.2 times the GPU's. Reading a prompt on the NPU draws 95 W with the GPU at 0% and the CPU reaching 97°C: the CPU does most of the work in that phase. On the GPU, ROCm draws about 15 W less than Vulkan while writing. Data: [channels-phases.csv](../../../data/LN-0017/channels-phases.csv) and [channels-power.csv](../../../data/LN-0017/channels-power.csv).

### 3. The GPU and the NPU together

| | Alone (tokens/s) | Together (tokens/s) | Kept |
|---|---:|---:|---:|
| GPU reading a prompt | 1,188 | 1,076 | 91% |
| GPU writing a reply | 44.8 | 42.0 | 94% |
| NPU reading a prompt | 250 | 183 | 73% |
| NPU writing a reply | 12.9 | 9.2 | 72% |

The GPU side uses llama.cpp on Vulkan and the NPU side uses FastFlowLM, both serving requests without pause; they ran together twice. "Kept" is the speed together divided by the speed alone, measured minutes apart. Data: [interference-pair.csv](../../../data/LN-0017/interference-pair.csv).

![Terminal output of the interference test: alone, beside a load, and both together](../../../assets/LN-0017/interference-pair.webp)

Recording: the whole run for this section and the next at about 3x, with idle waits cut. Full-resolution video: [together and beside loads](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-interference-pair.mp4)

### 4. First part of the loss: memory

![Reply speed the GPU and the NPU keep beside processes that copy memory](../../../assets/LN-0017/fig3-memory-en.svg)

| Load beside it | GPU reply speed kept | NPU reply speed kept | Load's copy rate beside the GPU (GB/s) | Beside the NPU (GB/s) | Load alone (GB/s) |
|---|---:|---:|---:|---:|---:|
| 1 process copying memory | 93% | 93% | 30.3 | 44.2 | 52.5 |
| 2 processes copying memory | 87% | 88% | 43.5 | 63.6 | 67.4 |
| 4 processes copying memory | 84% | 85% | 50.0 | 78.7 | 75.3 |
| 8 processes copying memory | 86% | 62% | 76.0 | 127.7 | 139.2 |
| 8 processes using only the CPU | 101% | 93% | | | |

The load is a set of processes, adjustable in number, that keep copying 256 MiB blocks of memory and report their own copy rate. Both engines slow down under memory load: with 1 to 4 processes they keep similar shares, and with 8 the NPU keeps only 62%. Seen from the load's side, its copy rate drops by 34% to 45% beside the GPU engine and by at most 16% beside the NPU engine: the GPU engine itself puts heavy traffic on memory and the NPU engine little.

Eight CPU-only processes that copy no memory affect reply speed little and prompt speed more: the GPU keeps 93% of its prompt speed and the NPU 76%. Data: [interference-bubbles.csv](../../../data/LN-0017/interference-bubbles.csv).

### 5. Second part of the loss: how busy the GPU is

![NPU reply speed kept as the GPU works a larger share of the time](../../../assets/LN-0017/fig4-gpu-load-en.svg)

| What the GPU does | GPU busy | Package power (W) | CPU (°C) | NPU reading a prompt (tokens/s) | NPU writing a reply (tokens/s) | Reply speed kept |
|---|---:|---:|---:|---:|---:|---:|
| Idle (start) | 0% | 67.5 | 75.0 | 378 | 13.8 | |
| Writing replies, 25% of the time | 22% | 81.9 | 77.2 | 371 | 13.6 | 98% |
| Writing replies, 50% of the time | 44% | 93.2 | 80.0 | 327 | 12.8 | 93% |
| Writing replies, 75% of the time | 69% | 110.9 | 84.0 | 315 | 11.5 | 83% |
| Writing replies, all the time | 93% | 120.8 | 84.2 | 232 | 10.3 | 74% |
| Idle (middle) | 3% | 65.0 | 87.2 | 270 | 13.4 | |
| Reading prompts, 50% of the time | 46% | 95.7 | 86.6 | 232 | 11.6 | 90% |
| Reading prompts, all the time | 95% | 120.3 | 79.4 | 175 | 8.9 | 69% |
| Idle (end) | 2% | 61.5 | 89.1 | 228 | 12.4 | |

In this run the GPU engine works a set share of the time and acts as the load while the NPU beside it is observed. With the GPU writing all the time the NPU drops by 26%; if the slowdown occurred only while the GPU is busy, a GPU busy a quarter of the time would cost the NPU about 6% (measured: 2%) and half the time about 13% (measured: 7%). The loss is small at light load and grows faster at heavy load. Against package power it is more regular: almost no loss below about 85 W, then about 0.7% per watt.

![Terminal output of the run with the GPU working part of the time](../../../assets/LN-0017/interference-gpu-load.webp)

Recording: the whole run for this section at about 2x, with idle waits cut. Full-resolution video: [GPU working part of the time](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-interference-gpu-load.mp4)

The three idle readings themselves decline: 378, 270 and 228 tokens/s reading a prompt and 13.8, 13.4 and 12.4 tokens/s writing, while the CPU goes from 75°C to 89°C with its clock unchanged. The NPU's 250 tokens/s alone in section 3 was measured on an already warm machine. "Reply speed kept" uses the idle reading at the start as the baseline for the four writing rows and the mean of the middle and end readings for the two reading rows. Data: [interference-gpu-duty.csv](../../../data/LN-0017/interference-gpu-duty.csv) and the one-second log [gpu-duty-sensors.csv](../../../data/LN-0017/gpu-duty-sensors.csv).

### 6. Predicting the two together from the two parts

| What is predicted | Terms used | Predicted kept | Measured kept |
|---|---|---:|---:|
| GPU reading a prompt, NPU beside it | memory × CPU | 92% | 91% |
| GPU writing a reply, NPU beside it | memory × CPU | 100% | 94% |
| NPU writing a reply, GPU beside it | memory × CPU | 96% | 72% |
| NPU writing a reply, GPU beside it | power × memory | 72% | 72% |
| NPU writing a reply, GPU reading prompts 50% of the time | power | 92% | 90% |
| NPU writing a reply, GPU reading prompts all the time | power | 75% | 69% |

With only the memory and CPU terms, the GPU predictions are close to the measurements while the NPU one is off by 24 percentage points; adding the power curve of section 5 brings the NPU side into line. The power term in the fourth row comes from the point where the GPU writes all the time, which repeats the condition of the two running together, so it is a repeat, not an independent test. The last two rows (GPU reading prompts) were not used to derive the power curve. Data: [interference-prediction.csv](../../../data/LN-0017/interference-prediction.csv).

As a working relation, the share of speed the NPU keeps is roughly a power term times a memory term, with a further CPU term while it reads a prompt; the GPU side is governed mainly by the memory term.

## Method

- **Machine and software**　Ryzen AI Max 390 (12 cores, Radeon 8050S integrated GPU), 128 GB of memory, 96 GiB of it set aside for the GPU by firmware. Ubuntu 26.04.1 (kernel 7.0), the ROCm and Vulkan builds of llama.cpp b13304, ROCm runtime 10.0.0; FastFlowLM 1.0.17, NPU firmware 1.1.2.65.
- **Models**　GPU and CPU use Qwen4-35B-A3B UD-Q4_K_M from [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF); the NPU uses FastFlowLM's `qwen4-lowmem:35b-a3b`.
- **Speed test**　The standard speed test of [amd-ai-bench](https://github.com/Keith-CY/amd-ai-bench): three request sizes (512, 2,048 and 8,192 tokens in), 3 times each, one at a time, temperature 0, thinking off. The tool reads the chip's counters 4 times a second and cuts time into reading the prompt and writing the reply at each request's first token. For the two GPU backends the tool starts the engine itself; for the CPU and the NPU the engine was started by hand and the tool measured it.
- **The CPU channel**　The engine is the ROCm build of llama.cpp started without the ROCm runtime, with every layer left on the CPU; its log lists no GPU device. Thread count and other settings are the defaults.
- **Interference test**　Two Python scripts using only the standard library. A GPU request is about 2,400 tokens in and 200 out, an NPU request about 600 in and 96 out; 3 requests a point for the GPU and 2 or 3 for the NPU, median taken. Each process of the memory load copies one 256 MiB block onto another over and over and counts its own rate as read plus write. For the GPU's share of time the GPU engine writes a reply and then rests for the matching time; the share actually achieved is what the driver reports.
- **Runs and order**　Each condition ran once. The interference test took two runs about 10 hours apart; within a run the points follow one another with no wait for the machine to cool.
- **Recordings**　The terminal was recorded for every run. The three speed tests are sped up to about 1 minute, the two interference runs have idle waits cut, and local paths on screen are replaced with placeholder names.

## Reproduce

You need the same machine, the ROCm and Vulkan builds of llama.cpp b13304, FastFlowLM and the models above. The two interference scripts and all raw data are on the [lab-data branch](https://github.com/Keith-CY/amd-ai-bench/tree/lab-data) of amd-ai-bench.

```bash
HOST=127.0.0.1

# Speed test: the tool starts the engine for the two GPU backends
cargo install --git https://github.com/Keith-CY/amd-ai-bench
aab run --models qwen4-35b-a3b-q4 --backends rocm,vulkan --no-concurrency

# NPU and CPU: start the engine first, then let the tool measure it
flm serve qwen4-lowmem:35b-a3b       # listens on 52625
aab run --endpoint "http://$HOST:52625/v1" --endpoint-channel npu \
  --endpoint-model qwen4-lowmem:35b-a3b --no-concurrency
llama-server -m Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf \
  -ngl 0 -c 16384 -np 1 --alias qwen4-35b-a3b-q4 --port 18080
aab run --endpoint "http://$HOST:18080/v1" --endpoint-channel cpu \
  --endpoint-model qwen4-35b-a3b-q4 --no-concurrency

# Interference test: both engines running (GPU engine with -ngl 999 -np 2 --alias qwen4)
python3 interf.py pair-and-bubbles.json      # alone, beside loads, together
python3 interf2.py gpu-duty.json             # GPU working part of the time
```

## Limitations

- Each point has only 2 or 3 requests, each condition one run, on one machine.
- The model on the NPU is not the same weights as the one on the GPU and the CPU.
- In these data GPU use and package power rise together, so the "power term" may in fact be a "GPU busy" term. Telling them apart needs a way to limit power directly, which was not done.
- The machine warmed through every run and the NPU's idle speed fell with it, so the power term may include an effect of temperature.
- The memory load's copy rate is counted by its own processes, not by a hardware counter; it is not proportional to the number of processes (75 GB/s with 4, 139 GB/s with 8) and serves only as a relative scale.
- Only the GPU on Vulkan was run together with the NPU; ROCm together with the NPU, and the share-of-time test with the GPU as the one watched, were not run.
- On the first attempt at the share-of-time run the machine restarted once at the 50% step and left no log; on the second attempt the same step passed. The cause is unknown.
- Power is the package power the chip reports; no outlet meter was attached.

## Changelog

- 2026-12-24: first published.
