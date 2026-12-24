---
id: LN-0018
title: "Can the GPU and the NPU work together on Ryzen AI?"
subtitle: "Running two copies of Qwen4 at once, the GPU keeps 94% of its speed and the NPU 72%; the NPU's extra loss tracks package power."
date: 2026-12-24
updated: 2026-12-25
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Concurrency, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/luokelabs/amd-ai-bench/tree/lab-data
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0018-media
supersedes: []
datasets: []
cover: ../../../assets/LN-0018/cover.svg
lang: en
summary: "On one Ryzen AI Max 390, with the GPU and the NPU running the same Qwen4 at once, the GPU keeps 94% of its reply speed and the NPU 72%. Memory load slows both; the NPU has a further loss that tracks package power: almost none below about 85 W and about 0.7% per watt above it."
---

An APU combines a CPU, an integrated GPU and an NPU that share memory, power and cooling. This note examines what happens when the GPU and the NPU work at once: how much each slows down and where the loss comes from.

We ran the same model on the GPU and the NPU concurrently and separated the slowdown with loads of adjustable strength.

## Conclusions

- **Running together slows the two unevenly.**　The GPU keeps 94% of its reply speed and the NPU 72%; together they write about 51 tokens/s, about 14% above the GPU's 44.8 alone.
- **Memory load slows both.**　With 1 to 4 processes copying memory alongside, the GPU keeps 84% to 93% of its reply speed and the NPU 85% to 93%; with 8, the NPU keeps only 62%.
- **The NPU's slowdown tracks package power, with a knee.**　With the GPU busy a quarter of the time the NPU drops by 2%; with the GPU busy all the time, by 26%. Below about 85 W of package power there is almost no loss, and above it about 0.7% per watt.
- **The NPU also slows down on its own as the machine warms.**　Across three idle readings in one run, prompt reading fell from 378 to 228 tokens/s while the CPU went from 75°C to 89°C.
- **A power term times a memory term matches the NPU's result when run together.**　Predicted 72% kept, measured 72%; the two points with the GPU reading prompts took no part in deriving the power curve, and are predicted at 92% and 75% against 90% and 69% measured.

## Data

### 1. The GPU and the NPU together

| | Alone (tokens/s) | Together (tokens/s) | Kept |
|---|---:|---:|---:|
| GPU reading a prompt | 1,188 | 1,076 | 91% |
| GPU writing a reply | 44.8 | 42.0 | 94% |
| NPU reading a prompt | 250 | 183 | 73% |
| NPU writing a reply | 12.9 | 9.2 | 72% |

The GPU side uses llama.cpp on Vulkan and the NPU side uses FastFlowLM, both serving requests without pause; they ran together twice. "Kept" is the speed together divided by the speed alone, measured minutes apart. Data: [interference-pair.csv](../../../data/LN-0018/interference-pair.csv).

![Terminal output of the interference test: alone, beside a load, and both together](../../../assets/LN-0018/interference-pair.webp)

Recording: the whole run for this section and the next at about 3x, with idle waits cut. Full-resolution video: [together and beside loads](https://github.com/luokelabs/luoke-research/releases/download/ln-0018-media/ln-0018-interference-pair.mp4)

### 2. First part of the loss: memory

![Reply speed the GPU and the NPU keep beside processes that copy memory](../../../assets/LN-0018/fig1-memory-en.svg)

| Load beside it | GPU reply speed kept | NPU reply speed kept | Load's copy rate beside the GPU (GB/s) | Beside the NPU (GB/s) | Load alone (GB/s) |
|---|---:|---:|---:|---:|---:|
| 1 process copying memory | 93% | 93% | 30.3 | 44.2 | 52.5 |
| 2 processes copying memory | 87% | 88% | 43.5 | 63.6 | 67.4 |
| 4 processes copying memory | 84% | 85% | 50.0 | 78.7 | 75.3 |
| 8 processes copying memory | 86% | 62% | 76.0 | 127.7 | 139.2 |
| 8 processes using only the CPU | 101% | 93% | | | |

The load is a set of processes, adjustable in number, that keep copying 256 MiB blocks of memory and report their own copy rate. Both engines slow down under memory load: with 1 to 4 processes they keep similar shares, and with 8 the NPU keeps only 62%. Seen from the load's side, its copy rate drops by 34% to 45% beside the GPU engine and by at most 16% beside the NPU engine (with 4 processes it is slightly faster): the GPU engine itself puts heavy traffic on memory and the NPU engine little.

Eight CPU-only processes that copy no memory affect reply speed little and prompt speed more: the GPU keeps 93% of its prompt speed and the NPU 77%. Data: [interference-bubbles.csv](../../../data/LN-0018/interference-bubbles.csv).

### 3. Second part of the loss: how busy the GPU is

![NPU reply speed kept as the GPU works a larger share of the time](../../../assets/LN-0018/fig2-gpu-load-en.svg)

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

![Terminal output of the run with the GPU working part of the time](../../../assets/LN-0018/interference-gpu-load.webp)

Recording: the whole run for this section at about 2x, with idle waits cut. Full-resolution video: [GPU working part of the time](https://github.com/luokelabs/luoke-research/releases/download/ln-0018-media/ln-0018-interference-gpu-load.mp4)

The three idle readings themselves decline: 378, 270 and 228 tokens/s reading a prompt and 13.8, 13.4 and 12.4 tokens/s writing, while the CPU goes from 75°C to 89°C with its clock unchanged. The NPU's 250 tokens/s alone in section 1 was measured on an already warm machine. "Reply speed kept" uses the idle reading at the start as the baseline for the four writing rows and the mean of the middle and end readings for the two reading rows. Data: [interference-gpu-duty.csv](../../../data/LN-0018/interference-gpu-duty.csv) and the one-second log [gpu-duty-sensors.csv](../../../data/LN-0018/gpu-duty-sensors.csv).

### 4. Predicting the two together from the two parts

| What is predicted | Terms used | Predicted kept | Measured kept |
|---|---|---:|---:|
| GPU reading a prompt, NPU beside it | memory × CPU | 92% | 91% |
| GPU writing a reply, NPU beside it | memory × CPU | 100% | 94% |
| NPU writing a reply, GPU beside it | memory × CPU | 96% | 72% |
| NPU writing a reply, GPU beside it | power × memory | 72% | 72% |
| NPU writing a reply, GPU reading prompts 50% of the time | power | 92% | 90% |
| NPU writing a reply, GPU reading prompts all the time | power | 75% | 69% |

With only the memory and CPU terms, the GPU predictions are close to the measurements while the NPU one is off by 24 percentage points; adding the power curve of section 3 brings the NPU side into line. The power term in the fourth row comes from the point where the GPU writes all the time, and the last two rows (GPU reading prompts) were not used to derive the power curve, so they test it. Data: [interference-prediction.csv](../../../data/LN-0018/interference-prediction.csv).

As a working relation, the share of speed the NPU keeps is roughly a power term times a memory term, with a further CPU term while it reads a prompt; the GPU side is governed mainly by the memory term.

## Method

- **Machine and software**　Ryzen AI Max 390 (12 cores, Radeon 8050S integrated GPU), 128 GB of memory, 96 GiB of it set aside for the GPU by firmware. Ubuntu 26.04.1 (kernel 7.0), the ROCm and Vulkan builds of llama.cpp b13304, ROCm runtime 10.0.0; FastFlowLM 1.0.17, NPU firmware 1.1.2.65.
- **Models**　GPU and CPU use Qwen4-35B-A3B UD-Q4_K_M from [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF); the NPU uses FastFlowLM's `qwen4-lowmem:35b-a3b`.
- **Interference test**　Two Python scripts using only the standard library. A GPU request is about 2,400 tokens in and 200 out, an NPU request about 600 in and 96 out; 3 requests a point for the GPU and 2 or 3 for the NPU, median taken. Each process of the memory load copies one 256 MiB block onto another over and over and counts its own rate as read plus write. For the GPU's share of time the GPU engine writes a reply and then rests for the matching time; the share actually achieved is what the driver reports. The "alone" figures in the tables were measured in this test with these shorter requests.
- **Runs and order**　Each condition ran once. The test took two runs about 10 hours apart; within a run the points follow one another with no wait for the machine to cool.
- **Recordings**　The terminal was recorded for both runs, with idle waits cut and local paths on screen replaced with placeholder names.

## Reproduce

You need the same machine, the Vulkan build of llama.cpp b13304, FastFlowLM and the models above. The two scripts and all raw data are on the [lab-data branch](https://github.com/luokelabs/amd-ai-bench/tree/lab-data) of amd-ai-bench.

```bash
# Both engines running
flm serve qwen4-lowmem:35b-a3b
llama-server -m Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf \
  -ngl 999 -c 16384 -np 2 --alias qwen4 --port 18080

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
- With the GPU engine (Vulkan) and the NPU engine both loaded, this machine restarted by itself 3 times in 24 hours: once at the 50% step of the share-of-time run (the same step passed on the second attempt), and twice in later re-measurements, one of them with no memory load at all, the GPU engine idle and the NPU engine just starting to read a prompt. The kernel recorded the same cause all 3 times: the hardware reported an uncorrected error (data fabric sync flood). It has not happened with either engine running alone. Whether the fault lies in the hardware, the firmware or a driver is not known.
- In the row where a power term times a memory term matches the NPU's result when run together, the power term comes from the point where the GPU writes all the time, the same condition as the two together: a repeat measurement, not an independent test.
- Power is the package power the chip reports; no outlet meter was attached.

## Changelog

- 2026-12-24: first published.
- 2026-12-25: the limitation about the machine restarting is updated from 1 time to 3 times, with the cause the kernel recorded.
