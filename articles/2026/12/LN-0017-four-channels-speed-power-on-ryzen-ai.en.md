---
id: LN-0017
title: "How fast and how power-hungry is each channel on Ryzen AI?"
subtitle: "One Qwen4 on four channels: the GPU writes 44 to 47 tokens/s, the CPU 23.5, the NPU 14.0. The NPU draws the least power yet uses 2.2x the GPU's energy a token."
date: 2026-12-24
updated: 2026-12-24
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/Keith-CY/amd-ai-bench
  - https://github.com/Keith-CY/amd-ai-bench/tree/lab-data
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0017-media
supersedes: []
datasets: []
cover: ../../../assets/LN-0017/cover.svg
lang: en
summary: "The same speed test on one Ryzen AI Max 390: Vulkan writes 47.4 tokens/s, ROCm 44.5, the CPU 23.5 and the NPU 14.0; the NPU reads prompts 2.6 times as fast as the CPU. Writing on the NPU draws 58 W, the lowest of the four, but its energy per output token is 2.2 times the GPU's, and the CPU channel's is 3.7 times. Loaded and waiting, every channel draws about 3 W, the same as with nothing running."
---

In the [previous note](LN-0016-luoke-bench-bills-on-amd-channels.en.md) the same bills ran on four channels to compare how correctly they were read. This note runs the same standard speed test on each channel in isolation to compare speed and package power, dividing each request into reading the prompt and writing the reply. The GPU and the NPU working at once are covered in the [next note](LN-0018-gpu-npu-together-on-ryzen-ai.en.md).

## Conclusions

- **The GPU writes fastest; the NPU ranks second at reading prompts.**　Vulkan and ROCm write at 47.4 and 44.5 tokens/s, the CPU at 23.5 and the NPU at 14.0; the NPU reads prompts at 409 tokens/s, 2.6 times the CPU.
- **Longer inputs mean a longer wait for the first token and wider gaps between channels.**　With 8,192 tokens in, the first token takes about 7 seconds on the GPU, 21 on the NPU and 56 on the CPU.
- **The NPU draws the least power while writing, but its energy per token is higher.**　Writing draws 58 W on the NPU against 85 to 100 W on the GPU; energy per output token is 2.2 times the GPU's on the NPU and 3.7 times on the CPU channel.
- **While the NPU reads a prompt, the CPU does most of the work.**　That phase draws 95 W with the GPU at 0% and the CPU reaching 97°C.
- **Each GPU backend has its own trade-off.**　Vulkan writes about 7% faster than ROCm, whereas ROCm draws about 15 W less while writing and gets slightly more speed per watt.
- **Keeping a model loaded adds no package power.**　Loaded and waiting, all four channels draw 3.1 to 3.2 W, matching the 3.1 to 3.3 W with nothing running; a GPU channel holds about 11 GiB of system RAM on top of roughly 22 GiB of dedicated GPU memory.

## Data

### 1. How fast each channel is alone

![Reply and prompt speed on the four channels](../../../assets/LN-0017/fig1-channels-en.svg)

| Channel | Writing the reply (tokens/s) | Reading the prompt (tokens/s) |
|---|---:|---:|
| llama.cpp Vulkan | 47.4 | 1,166 |
| llama.cpp ROCm | 44.5 | 1,123 |
| llama.cpp CPU | 23.5 | 155 |
| FastFlowLM NPU | 14.0 | 409 |

Both columns are medians of 3 requests with 2,048 tokens in and 256 out; prompt speed is input tokens divided by the time to the first token. The NPU is the slowest at writing replies but much faster than the CPU at reading prompts.

![Terminal panel of the standard speed test on the NPU channel](../../../assets/LN-0017/speed-npu.webp)

Recording: the full speed test on the NPU channel in about 1 minute, at about 3.5x. Full-resolution videos: [GPU (ROCm and Vulkan)](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-gpu.mp4) · [CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-cpu.mp4) · [NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-npu.mp4)

### 2. As the input grows

| Channel | First token, 512 in (s) | First token, 2,048 in (s) | First token, 8,192 in (s) | Prompt speed, 512 in (tokens/s) | Prompt speed, 2,048 in (tokens/s) | Prompt speed, 8,192 in (tokens/s) | Reply speed, 512 in (tokens/s) | Reply speed, 8,192 in (tokens/s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 0.54 | 1.76 | 6.88 | 948 | 1,166 | 1,190 | 47.9 | 46.5 |
| llama.cpp ROCm | 0.54 | 1.82 | 7.28 | 955 | 1,123 | 1,125 | 44.9 | 42.5 |
| llama.cpp CPU | 3.23 | 13.20 | 56.09 | 158 | 155 | 146 | 24.8 | 23.0 |
| FastFlowLM NPU | 1.51 | 5.01 | 20.83 | 339 | 409 | 393 | 14.5 | 13.9 |

The time to the first token scales roughly with input length: on every channel the prompt speed at 2,048 and at 8,192 tokens differs by less than 6%. With 512 tokens in, the GPU and the NPU read the prompt more slowly, whereas the CPU does not. From 512 to 8,192 tokens in, reply speed drops by 3% to 7%. Full data: [channels-speed.csv](../../../data/LN-0017/channels-speed.csv).

### 3. What the machine does while reading and while writing

![Package power on the four channels while reading prompts and writing replies](../../../assets/LN-0017/fig2-power-en.svg)

| Channel | Reading prompts (W) | Writing replies (W) | Tokens/s per watt | Joules per output token | CPU peak (°C) |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 120.7 | 100.2 | 0.433 | 4.27 | 77 |
| llama.cpp ROCm | 115.9 | 85.4 | 0.446 | 4.13 | 70 |
| llama.cpp CPU | 86.9 | 78.8 | 0.276 | 15.67 | 97 |
| FastFlowLM NPU | 95.3 | 57.8 | 0.189 | 9.20 | 97 |

Power is the package power the chip reports, not outlet power. Tokens/s per watt and energy per output token cover the whole one-user test, including the time spent reading prompts.

Writing on the NPU draws 58 W, the lowest of the four channels, but it writes slowly, which puts its energy per output token at about 2.2 times the GPU's. Reading a prompt on the NPU draws 95 W with the GPU at 0% and the CPU reaching 97°C: the CPU does most of the work in that phase. On the GPU, ROCm draws about 15 W less than Vulkan while writing. Data: [channels-power.csv](../../../data/LN-0017/channels-power.csv).

### 4. Time, GPU memory and disk reads

| Channel | Phase | Total time (s) | GPU busy | Package power (W) | Dedicated GPU memory peak (GiB) | Page faults read from disk |
|---|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | load | 13.0 | 14% | 24.1 | 21.93 | 254 |
| llama.cpp Vulkan | reading prompts | 27.5 | 98% | 120.7 | 21.96 | 1 |
| llama.cpp Vulkan | writing replies | 32.3 | 95% | 100.2 | 21.96 | 0 |
| llama.cpp ROCm | load | 13.0 | 11% | 21.3 | 22.18 | 639 |
| llama.cpp ROCm | reading prompts | 28.9 | 99% | 115.9 | 22.28 | 108 |
| llama.cpp ROCm | writing replies | 34.7 | 99% | 85.4 | 22.28 | 1 |
| llama.cpp CPU | reading prompts | 218.0 | 0% | 86.9 | 0.18 | 69,273 |
| llama.cpp CPU | writing replies | 65.2 | 0% | 78.8 | 0.18 | 52,148 |
| FastFlowLM NPU | reading prompts | 82.4 | 0% | 95.3 | 0.18 | 6,849 |
| FastFlowLM NPU | writing replies | 108.4 | 0% | 57.8 | 0.18 | 11,103 |

"Total time" is the cumulative time in that phase over the whole test. Both GPU backends load the model in 13 seconds, peak near 22 GiB of dedicated GPU memory and hardly read the disk afterwards. The CPU and NPU channels use no dedicated GPU memory and keep faulting pages in from disk throughout the test: about 120 thousand times on the CPU channel and about 18 thousand on the NPU channel. The CPU channel spends 218 seconds reading prompts, nearly 8 times the GPU; the NPU channel spends most of its time writing replies. Because the engines of the CPU and NPU channels were started by hand, their load phase was not recorded. Data: [channels-phases.csv](../../../data/LN-0017/channels-phases.csv).

### 5. Loaded and waiting

![Power and memory held on the four channels once loaded and waiting](../../../assets/LN-0017/fig3-standby-en.svg)

| State | Package power (W) | Dedicated GPU memory (GiB) | Available RAM (GiB) | Engine process (GiB) | Start to ready (s) |
|---|---:|---:|---:|---:|---:|
| Nothing running (start) | 3.3 | 0.18 | 28.08 |  |  |
| llama.cpp Vulkan, loaded and waiting | 3.1 | 21.89 | 16.68 | 11.10 | 9.5 |
| llama.cpp ROCm, loaded and waiting | 3.1 | 22.21 | 16.47 | 11.85 | 10.5 |
| llama.cpp CPU, loaded and waiting | 3.2 | 0.18 | 22.44 | 27.58 | 11.2 |
| FastFlowLM NPU, loaded and waiting | 3.1 | 0.18 | 23.42 | 5.93 | 9.5 |
| Nothing running (end) | 3.1 | 0.18 | 28.14 |  |  |

Each state is a 60-second mean. Loaded and with no request to serve, all four channels draw 3.1 to 3.2 W of package power, comparable to the 3.1 to 3.3 W with nothing running: this reading shows no extra draw from keeping a model ready.

The memory held varies by channel. Both GPU backends use roughly 22 GiB of dedicated GPU memory and also lower available RAM by 11.4 to 11.6 GiB. The CPU channel's process holds 27.6 GiB while available RAM falls by only 5.6 GiB, because the weights are a mapped file that mostly still counts as available. The NPU channel lowers available RAM by 4.7 GiB. From start to answering a first short request the four channels take 9.5 to 11.2 seconds, with the model file already in the system page cache. Data: [channels-standby.csv](../../../data/LN-0017/channels-standby.csv).

![Terminal output of the standby power run](../../../assets/LN-0017/standby.webp)

Recording: the terminal output of this run at about 3x, with waits cut. Full-resolution video: [standby power](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-standby.mp4)


## Method

- **Machine and software**　Ryzen AI Max 390 (12 cores, Radeon 8050S integrated GPU), 128 GB of memory, 96 GiB of it set aside for the GPU by firmware. Ubuntu 26.04.1 (kernel 7.0), the ROCm and Vulkan builds of llama.cpp b13304, ROCm runtime 10.0.0; FastFlowLM 1.0.17, NPU firmware 1.1.2.65.
- **Models**　GPU and CPU use Qwen4-35B-A3B UD-Q4_K_M from [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF); the NPU uses FastFlowLM's `qwen4-lowmem:35b-a3b`.
- **Speed test**　The standard speed test of [amd-ai-bench](https://github.com/Keith-CY/amd-ai-bench): three request sizes (512, 2,048 and 8,192 tokens in), 3 times each, one at a time, temperature 0, thinking off. The tool reads the chip's counters 4 times a second and cuts time into reading the prompt and writing the reply at each request's first token. For the two GPU backends the tool starts the engine itself; for the CPU and the NPU the engine was started by hand and the tool measured it.
- **The CPU channel**　The engine is the ROCm build of llama.cpp started without the ROCm runtime, with every layer left on the CPU; its log lists no GPU device. Thread count and other settings are the defaults.
- **Standby power**　The four engines are started in turn; each answers one short request to confirm it has loaded, and after 45 seconds package power, GPU memory and RAM are read once a second for 60 seconds. A reading with nothing running is taken at the start and at the end.
- **Runs and order**　Each channel ran once. The two GPU backends were measured one after the other in the same run; the CPU and the NPU were measured separately the next day.
- **Recordings**　The terminal was recorded for every run; the three recordings are sped up to about 1 minute each and local paths on screen are replaced with placeholder names.

## Reproduce

You need the same machine, the ROCm and Vulkan builds of llama.cpp b13304, FastFlowLM and the models above. The standby power script and its result are on the [lab-data branch](https://github.com/Keith-CY/amd-ai-bench/tree/lab-data/standby/2026-12-24) of amd-ai-bench.

```bash
HOST=127.0.0.1

# The tool starts the engine for the two GPU backends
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

# Standby power: the script starts the four engines in turn (set the paths at its top first)
python3 standby.py standby.json
```

## Limitations

- Each request size has only 3 requests, each channel one run, on one machine.
- The model on the NPU is not the same weights as the one on the GPU and the CPU.
- Thread count and other settings of the CPU channel are the defaults and were not tuned.
- The CPU and NPU channels reached 96 to 97°C during the test, so their speed may be affected by temperature; that effect was not measured separately.
- The load phase of the CPU and NPU channels was not recorded.
- Only one request at a time was measured; concurrency was not.
- Standby power was read for 60 seconds per state, once; it is the package power the chip reports and leaves out the board, memory, disk and power-supply losses, so standby power at the outlet will be higher.
- Power is the package power the chip reports; no outlet meter was attached.

## Changelog

- 2026-12-24: first published.
