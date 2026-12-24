---
id: LN-0017
title: "Which channel should local AI take on Ryzen AI?"
subtitle: "Qwen4 on four channels: the GPU writes 44 to 47 tokens/s, the NPU 14.0. The NPU draws the least power yet needs about twice the GPU's energy to write a token."
date: 2026-12-24
updated: 2026-12-25
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/luokelabs/amd-ai-bench
  - https://github.com/luokelabs/amd-ai-bench/tree/lab-data
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0017-media
supersedes: []
datasets: []
cover: ../../../assets/LN-0017/cover.svg
lang: en
summary: "The same speed test on one Ryzen AI Max 390: Vulkan writes 47.4 tokens/s, ROCm 44.5, the CPU 23.5 and the NPU 14.0; with 32k tokens in, the first token takes about half a minute on the GPU, 88 seconds on the NPU and 242 on the CPU. Writing on the NPU draws 58 W, the lowest of the four, but writing a token costs about twice the GPU's energy. Loaded and waiting, every channel draws about 3 W, the same as with nothing running."
---

One Ryzen AI chip offers four channels for running a local model: Vulkan and ROCm on the GPU, the CPU, and the NPU. This note runs the same speed test on each channel in isolation to compare speed and package power, dividing each request into reading the prompt and writing the reply.

## Conclusions

- **The GPU writes fastest; the NPU ranks second at reading prompts.**　Vulkan and ROCm write at 47.4 and 44.5 tokens/s, the CPU at 23.5 and the NPU at 14.0; the NPU reads prompts at 409 tokens/s, 2.6 times the CPU.
- **Longer inputs mean a longer wait for the first token and wider gaps between channels.**　With 32,768 tokens in, the first token takes 33 to 35 seconds on the GPU, 88 on the NPU and 242 on the CPU.
- **The NPU draws the least power while writing, but its energy per token is higher.**　Writing draws 58 W on the NPU against 85 to 100 W on the GPU; writing one token costs about 2 times the GPU's energy on the NPU and about 1.6 to 1.7 times on the CPU channel. Reading 1,000 tokens costs 2.3 times the GPU's energy on the NPU and 5.4 times on the CPU channel.
- **While the NPU reads a prompt, the CPU carries most of the compute.**　That phase draws 95 W with the GPU at 0% and the CPU reaching 97°C.
- **Sent again word for word, a long prompt is re-read in full on the NPU channel; a follow-up question is not.**　On the second send of an unchanged 32k prompt, the GPU and CPU channels produce the first token in under 0.2 seconds; the NPU channel still takes 87 seconds. A follow-up question after that context gets its first token in 0.86 seconds on the NPU channel.
- **Longer replies do not change the speed; several users at once do.**　From 256 to 1,024 tokens out, speed is unchanged on all four channels; on the GPU, 4 requests at once total about 61 tokens/s, 26 tokens/s each.
- **Each GPU backend has its own trade-off.**　Vulkan writes about 7% faster than ROCm, whereas ROCm draws about 15 W less while writing and needs about 9% less energy to write a token.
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

![Terminal panel of the speed test on the NPU channel](../../../assets/LN-0017/speed-npu.webp)

Recording: the full speed test on the NPU channel in about 1 minute, at about 3.5x. Full-resolution videos: [GPU (ROCm and Vulkan)](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-gpu.mp4) · [CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-cpu.mp4) · [NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-npu.mp4)

### 2. As the input grows

![Time to first token on the four channels with 512 to 32,768 tokens in](../../../assets/LN-0017/fig4-long-input-en.svg)

| Time to first token (s) | 512 in | 2,048 in | 8,192 in | 16,384 in | 32,768 in |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 0.54 | 1.76 | 6.88 | 14.56 | 32.78 |
| llama.cpp ROCm | 0.54 | 1.82 | 7.28 | 15.64 | 35.19 |
| llama.cpp CPU | 3.23 | 13.20 | 56.09 | 115.77 | 242.01 |
| FastFlowLM NPU | 1.51 | 5.01 | 20.83 | 41.87 | 88.04 |

| Reply speed (tokens/s) | 512 in | 2,048 in | 8,192 in | 16,384 in | 32,768 in |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 47.9 | 47.4 | 46.5 | 44.9 | 43.0 |
| llama.cpp ROCm | 44.9 | 44.5 | 42.5 | 40.7 | 37.6 |
| llama.cpp CPU | 24.8 | 23.5 | 23.0 | 22.6 | 22.0 |
| FastFlowLM NPU | 14.5 | 14.0 | 13.9 | 13.9 | 12.8 |

The time to the first token scales roughly with input length. With 32,768 tokens in, the first token takes 33 to 35 seconds on the GPU, 88 on the NPU and 242 on the CPU. Longer inputs also slow the reply: from 512 to 32,768 tokens in, Vulkan drops by 10%, ROCm by 16%, the CPU by about 11% and the NPU by about 12%. Data: [channels-speed.csv](../../../data/LN-0017/channels-speed.csv), [channels-speed-standard.csv](../../../data/LN-0017/channels-speed-standard.csv) and [channels-long-input.csv](../../../data/LN-0017/channels-long-input.csv).

### 3. Longer replies, and the same prompt sent again

| Channel | 256 out (tokens/s) | 1,024 out (tokens/s) | First token, 32k prompt sent first (s) | First token, same prompt sent again (s) |
|---|---:|---:|---:|---:|
| llama.cpp Vulkan | 47.3 | 47.4 | 32.78 | 0.06 |
| llama.cpp ROCm | 44.4 | 44.3 | 35.19 | 0.07 |
| llama.cpp CPU | 23.2 | 23.3 | 242.01 | 0.11 |
| FastFlowLM NPU | 14.0 | 14.0 | 88.04 | 87.11 |

Going from 256 to 1,024 tokens out, reply speed does not change on any of the four channels.

When the same 32k prompt is sent a second time unchanged, both GPU channels and the CPU channel return the first token in under 0.2 seconds by reusing what the engine read the first time, whereas the NPU channel still takes 87 seconds, close to the first send. FastFlowLM keeps the prompts it has read but reuses one only when the new prompt is longer than the kept one. Follow-up questions and multi-turn chats are therefore not affected: one more question after a 32k context gets its first token in 0.86 seconds on the NPU channel and 0.22 seconds on the Vulkan channel. What is affected is retrying the same request unchanged. Data: [channels-follow-up.csv](../../../data/LN-0017/channels-follow-up.csv).

![Terminal output of the 32k input on the NPU channel](../../../assets/LN-0017/long-npu.webp)

![Terminal output of the 32k input on the CPU channel](../../../assets/LN-0017/long-cpu.webp)

Recording: two 32k prompts on each of the NPU and CPU channels, each sent twice, with waits cut. Full-resolution videos: [32k input on the NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-long-input-npu.mp4) · [32k input on the CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-long-input-cpu.mp4) · [five-repeat test on the NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-standard-npu.mp4) · [five-repeat test on the CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-standard-cpu.mp4)

### 4. Several users at once on the GPU

| Requests at once | ROCm total (tokens/s) | ROCm per request (tokens/s) | Vulkan total (tokens/s) | Vulkan per request (tokens/s) |
|---|---:|---:|---:|---:|
| 1 | 33.8 | 44.5 | 35.9 | 47.5 |
| 2 | 47.7 | 36.2 | 48.6 | 36.8 |
| 4 | 61.3 | 26.0 | 61.2 | 25.7 |
| 8 | 65.8 | 11.1 | 67.2 | 11.0 |
| 16 | 73.7 | 5.8 | 66.1 | 5.0 |
| 32 | 82.7 | 3.1 | 74.9 | 2.9 |

Each request is 2,048 tokens in and 256 out, each level lasts 180 seconds, and no request failed. Total speed grows slowly above 4 requests at once: about 61 tokens/s at 4 and 75 to 83 tokens/s at 32, while the speed of each request falls from 44 to 48 tokens/s alone to about 3 tokens/s at 32. Data: [gpu-concurrency.csv](../../../data/LN-0017/gpu-concurrency.csv).

### 5. What the machine does while reading and while writing

![Package power on the four channels while reading prompts and writing replies](../../../assets/LN-0017/fig2-power-en.svg)

| Channel | Reading prompts (W) | Writing replies (W) | Reading 1,000 tokens (J) | Writing 1 token (J) | CPU peak (°C) |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 120.7 | 100.2 | 104 | 2.11 | 77 |
| llama.cpp ROCm | 115.9 | 85.4 | 103 | 1.92 | 70 |
| llama.cpp CPU | 86.9 | 78.8 | 561 | 3.35 | 97 |
| FastFlowLM NPU | 95.3 | 57.8 | 233 | 4.13 | 97 |

Power is the package power the chip reports. The last two energy columns are the power of a phase divided by the speed of that phase.

Writing on the NPU draws 58 W, the lowest of the four channels, but it writes slowly, so writing one token costs about 2 times the GPU's energy; the CPU channel costs about 1.6 to 1.7 times. The gap is wider for reading: 1,000 tokens cost about 103 to 104 joules on the GPU, 233 on the NPU and 561 on the CPU. Reading a prompt on the NPU draws 95 W with the GPU at 0% and the CPU reaching 97°C: the CPU does most of the work in that phase. On the GPU, ROCm draws about 15 W less than Vulkan while writing. Data: [channels-energy.csv](../../../data/LN-0017/channels-energy.csv) and [channels-power.csv](../../../data/LN-0017/channels-power.csv).

### 6. Time, GPU memory and disk reads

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

"Total time" is the cumulative time in that phase over the whole test. Both GPU backends load the model in 13 seconds, peak near 22 GiB of dedicated GPU memory and hardly read the disk afterwards. The CPU and NPU channels use no dedicated GPU memory and keep faulting pages in from disk throughout the test: about 120 thousand times on the CPU channel and about 18 thousand on the NPU channel. The CPU channel spends 218 seconds reading prompts, nearly 8 times the GPU; the NPU channel spends most of its time writing replies. Data: [channels-phases.csv](../../../data/LN-0017/channels-phases.csv).

### 7. Loaded and waiting

![Power and memory held on the four channels once loaded and waiting](../../../assets/LN-0017/fig3-standby-en.svg)

| State | Package power (W) | Dedicated GPU memory (GiB) | Available RAM (GiB) | Engine process (GiB) | Start to ready (s) |
|---|---:|---:|---:|---:|---:|
| Nothing running (start) | 3.3 | 0.18 | 28.08 |  |  |
| llama.cpp Vulkan, loaded and waiting | 3.1 | 21.89 | 16.68 | 11.10 | 9.5 |
| llama.cpp ROCm, loaded and waiting | 3.1 | 22.21 | 16.47 | 11.85 | 10.5 |
| llama.cpp CPU, loaded and waiting | 3.2 | 0.18 | 22.44 | 27.58 | 11.2 |
| FastFlowLM NPU, loaded and waiting | 3.1 | 0.18 | 23.42 | 5.93 | 9.5 |
| Nothing running (end) | 3.1 | 0.18 | 28.14 |  |  |

Each state is a 60-second mean. Loaded and with no request to serve, all four channels draw 3.1 to 3.2 W of package power, the same as the 3.1 to 3.3 W with nothing running: keeping a model ready adds no package power.

The memory held varies by channel. Both GPU backends use roughly 22 GiB of dedicated GPU memory and also lower available RAM by 11.4 to 11.6 GiB. The CPU channel's process holds 27.6 GiB while available RAM falls by only 5.6 GiB, because the weights are a mapped file that mostly still counts as available. The NPU channel lowers available RAM by 4.7 GiB. From start to answering a first short request the four channels take 9.5 to 11.2 seconds, with the model file already in the system page cache. Data: [channels-standby.csv](../../../data/LN-0017/channels-standby.csv).

![Terminal output of the standby power run](../../../assets/LN-0017/standby.webp)

Recording: the terminal output of this run at about 3x, with waits cut. Full-resolution video: [standby power](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-standby.mp4)


## Method

- **Machine and software**　Ryzen AI Max 390 (12 cores, Radeon 8050S integrated GPU), 128 GB of memory, 96 GiB of it set aside for the GPU by firmware. Ubuntu 26.04.1 (kernel 7.0), the ROCm and Vulkan builds of llama.cpp b13304, ROCm runtime 10.0.0; FastFlowLM 1.0.17, NPU firmware 1.1.2.65.
- **Models**　GPU and CPU use Qwen4-35B-A3B UD-Q4_K_M from [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF); the NPU uses FastFlowLM's `qwen4-lowmem:35b-a3b`.
- **Speed test**　The speed test of [amd-ai-bench](https://github.com/luokelabs/amd-ai-bench), one request at a time, temperature 0, thinking off. The quick preset is three request sizes (512, 2,048 and 8,192 tokens in), 3 times each; the standard preset is four (512 in and 128 out, 2,048 in and 256 out, 2,048 in and 1,024 out, 16,384 in and 128 out), 5 times each. The tool reads the chip's counters 4 times a second and cuts time into reading the prompt and writing the reply at each request's first token. For the two GPU backends the tool starts the engine itself; for the CPU and the NPU the engine was started by hand and the tool measured it.
- **32k input and concurrency**　The two GPU backends use the tool's long-input test (first send and second send, 2 times each per size) and its concurrency test (1 to 32 at once, 180 seconds a level). The 32k input on the CPU and the NPU uses a script: two different prompts, each sent twice, about 32,300 tokens in and at most 128 out; both engines run with default settings. The follow-up was measured on 25 December with a long-input test newly added to the tool (Vulkan and NPU channels): each prompt is sent once, sent again unchanged, then followed by one more question after its reply, 2 prompts per size.
- **The CPU channel**　The engine is the ROCm build of llama.cpp started without the ROCm runtime, with every layer left on the CPU; its log lists no GPU device. Thread count and other settings are the defaults.
- **Standby power**　The four engines are started in turn; each answers one short request to confirm it has loaded, and after 45 seconds package power, GPU memory and RAM are read once a second for 60 seconds. A reading with nothing running is taken at the start and at the end.
- **Runs and order**　Each channel ran each preset once. The GPU's standard preset, long inputs and concurrency are from a run on 21 December (tool 0.2.0); the GPU's quick preset is from 23 December; the quick preset, standard preset and 32k input on the CPU and the NPU, and standby power on all four channels, are from 24 December. On the three sizes the two GPU runs share, results differ by less than 1%.
- **Recordings**　The terminal was recorded for every run on 23 and 24 December; the speed-test recordings are sped up to about 1 minute each and local paths on screen are replaced with placeholder names.

## Reproduce

You need the same machine, the ROCm and Vulkan builds of llama.cpp b13304, FastFlowLM and the models above. The standby power and 32k input scripts and their results are on the [lab-data branch](https://github.com/luokelabs/amd-ai-bench/tree/lab-data) of amd-ai-bench.

```bash
HOST=127.0.0.1

# The tool starts the engine for the two GPU backends
cargo install --git https://github.com/luokelabs/amd-ai-bench
aab run --models qwen4-35b-a3b-q4 --backends rocm,vulkan --no-concurrency
aab run --models qwen4-35b-a3b-q4 --backends rocm,vulkan --preset standard

# NPU and CPU: start the engine first, then let the tool measure it
flm serve qwen4-lowmem:35b-a3b       # listens on 52625
aab run --endpoint "http://$HOST:52625/v1" --endpoint-channel npu \
  --endpoint-model qwen4-lowmem:35b-a3b --no-concurrency
llama-server -m Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf \
  -ngl 0 -c 16384 -np 1 --alias qwen4-35b-a3b-q4 --port 18080
aab run --endpoint "http://$HOST:18080/v1" --endpoint-channel cpu \
  --endpoint-model qwen4-35b-a3b-q4 --no-concurrency

# Standard preset and 32k input on the CPU and the NPU: run against each of the two addresses above (start the CPU engine with -c 34000)
aab run --preset standard --endpoint "http://$HOST:52625/v1" --endpoint-channel npu \
  --endpoint-model qwen4-lowmem:35b-a3b --no-concurrency
python3 long_input.py "http://$HOST:52625/v1" qwen4-lowmem:35b-a3b NPU 32768 long-npu.json

# Standby power: the script starts the four engines in turn (set the paths at its top first)
python3 standby.py standby.json
```

## Limitations

- Each request size has 3 to 5 requests and the 32k input 2 per channel; each preset ran once, on one machine.
- The model on the NPU is not the same weights as the one on the GPU and the CPU.
- Thread count and other settings of the CPU channel are the defaults and were not tuned.
- The CPU and NPU channels reached 96 to 97°C during the test, so their speed may be affected by temperature; that effect was not measured separately.
- The load phase of the CPU and NPU channels was not recorded.
- Concurrency was measured only on the two GPU backends, not on the CPU and the NPU.
- The GPU's standard preset, long-input and concurrency data are three days older than the rest and come from version 0.2.0 of the tool; that run has no power or per-phase record.
- The follow-up was measured only on the Vulkan and NPU channels, 2 prompts per size, after a previous reply of 128 tokens.
- The two replies to the 32k input on the NPU channel ended after 77 and 60 tokens, and reply speed is over that many tokens.
- The energy to read 1,000 tokens and to write one token is the mean power of a phase divided by the speed of that phase, from the quick-preset run only.
- Standby power was read for 60 seconds per state, once; it is the package power the chip reports and leaves out the board, memory, disk and power-supply losses, so standby power at the outlet will be higher.
- Power is the package power the chip reports; no outlet meter was attached.

## Changelog

- 2026-12-24: first published.
- 2026-12-25: correction. The note said that follow-up questions and multi-turn chats are re-read in full on the NPU channel at every turn; that was inferred from sending a prompt again unchanged, and follow-ups had not been measured. Measured since, a follow-up gets its first token in 0.32 seconds on the NPU channel; only a word-for-word resend is re-read in full. The conclusion and section 3 are corrected and a data table is added.
- 2026-12-25: the first-token time of a follow-up on the NPU channel is changed from 0.32 to 0.86 seconds. In the earlier measurement the previous reply carried back was empty; it was measured again with a reply of 128 tokens.
