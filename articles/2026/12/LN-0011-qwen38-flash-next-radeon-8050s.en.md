---
id: LN-0011
title: "Qwen3.8-Flash-Next on a Radeon 8050S: ROCm or Vulkan?"
subtitle: "Ryzen AI Max 390 with 128 GB. Two llama.cpp backends from 512 to 256K input tokens. ROCm only loads after a change of load mode."
date: 2026-12-19
updated: 2026-12-22
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Memory and caching, Runtime]
models: [Qwen3.8-Flash-Next-UD-IQ4_XS]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF
  - https://github.com/ggml-org/llama.cpp
supersedes: []
cover: ../../../assets/LN-0011/cover.svg
lang: en
summary: "The model takes 60 GiB on the GPU. Up to 32K input tokens ROCm reads faster; from 64K Vulkan leads, and at 256K ROCm waits ten and a half minutes longer for the first token. ROCm stalls when loading through mmap and loads in 12 seconds with direct I/O."
---

The UD-IQ4_XS quantization of Qwen3.8-Flash-Next is 93.67 GB on disk, and 60.1 GiB of it goes to the GPU. In our first two runs llama.cpp tried ROCm first. Both times it waited the full 20 minutes without finishing the load, and fell back to Vulkan.

The load mode was the problem. Of this machine's 128 GB, 96 GiB is assigned to the GPU, which leaves the system about 30 GiB. With the load mode changed from mmap to direct I/O, ROCm loaded in **under 12 seconds**. We then ran both backends on the same inputs.

## Conclusions

- **Up to 32K input tokens, ROCm reads 5% to 12% faster.** Its decode speed is 3% to 12% lower. Total time differs by less than 6%.
- **From 64K input tokens, Vulkan leads on both.** At 256K, ROCm reads 167 tokens per second and Vulkan 280. ROCm takes 1,569 seconds to the first token, Vulkan 937.
- **To run this model with ROCm on this machine, load it with direct I/O (`--load-mode dio`).** ROCm does not finish loading through mmap. Vulkan loads either way, at the same measured speed.

## Data

Below, **prefill** is the speed of processing the input and **decode** is the output speed once the answer has started, both in tokens per second. **Time to first token** runs from sending the request to the first piece of output, and **total time** runs to the end of the reply. Each row is the median of three runs.

### 1. Two backends, the same inputs

Both runs load with direct I/O. Differences use Vulkan as the baseline; a positive number means the ROCm value is larger.

![Prefill and decode speed of ROCm and Vulkan by input length](../../../assets/LN-0011/fig1-prefill-decode-en.svg)

| Input tokens | ROCm prefill | Vulkan prefill | Prefill diff | ROCm decode | Vulkan decode | Decode diff |
|---|---:|---:|---:|---:|---:|---:|
| 512 | 496 | 444 | +11.7% | 28.16 | 29.08 | -3.1% |
| 2,048 | 523 | 481 | +8.7% | 27.91 | 28.91 | -3.5% |
| 8,192 | 500 | 462 | +8.2% | 26.82 | 28.52 | -6.0% |
| 16,384 | 467 | 433 | +7.6% | 25.73 | 27.68 | -7.0% |
| 32,768 | 414 | 392 | +5.4% | 23.95 | 27.07 | -11.5% |
| 65,536 | 340 | 353 | -3.8% | 20.81 | 25.98 | -19.9% |
| 131,072 | 252 | 316 | -20.0% | 16.47 | 23.50 | -29.9% |
| 262,144 | 167 | 280 | -40.3% | 11.59 | 20.40 | -43.2% |

Output is fixed at 128 tokens, except the 2,048 row, which generates 256. Both backends slow down as the input grows, and ROCm slows down more: from 512 to 256K, ROCm's prefill speed falls to 34% of its starting value and Vulkan's to 63%.

The same runs as waiting time:

![Time to first token for ROCm and Vulkan, and ROCm total time relative to Vulkan](../../../assets/LN-0011/fig2-first-token-en.svg)

| Input tokens | ROCm first token (s) | Vulkan first token (s) | ROCm total (s) | Vulkan total (s) | Total diff |
|---|---:|---:|---:|---:|---:|
| 512 | 1.03 | 1.15 | 5.54 | 5.52 | +0.4% |
| 2,048 | 3.92 | 4.26 | 13.06 | 13.09 | -0.2% |
| 8,192 | 16.40 | 17.75 | 21.14 | 22.20 | -4.8% |
| 16,384 | 35.12 | 37.80 | 40.07 | 42.39 | -5.5% |
| 32,768 | 79.23 | 83.54 | 84.53 | 88.09 | -4.0% |
| 65,536 | 192.88 | 185.54 | 198.98 | 190.42 | +4.5% |
| 131,072 | 519.40 | 415.33 | 527.12 | 420.70 | +25.3% |
| 262,144 | 1569.05 | 937.36 | 1579.99 | 943.60 | +67.4% |

At 512 and 2,048 tokens ROCm reads faster and decodes slower, and the two cancel out: total time is almost the same. Between 8K and 32K ROCm finishes 1 to 4 seconds earlier. At 128K Vulkan finishes 106 seconds earlier, and at 256K, 636 seconds earlier.

All values are in [backends.csv](../../../data/LN-0011/backends.csv). Per-request rows are in [requests-rocm-dio.csv](../../../data/LN-0011/requests-rocm-dio.csv) and [requests-vulkan-dio.csv](../../../data/LN-0011/requests-vulkan-dio.csv).

### 2. Why ROCm did not load at first

The first two runs loaded through mmap (`--load-mode mmap`). Both times ROCm was not ready within the 1,200-second startup limit, and the test program completed the run on Vulkan.

We started ROCm once on its own to watch it. It read about 84 GiB in the first 37 seconds, then only about 1 GiB every 30 seconds, with resident memory staying near 29 GB. The kernel log repeated `amdgpu: SVM mapping failed, exceeds resident system memory limit`. The system side has about 30 GiB, which cannot hold the 60.1 GiB of mapped weights, so pages are evicted and read from disk again.

With the same command and only the load mode changed to direct I/O, that log line no longer appears.

| Backend | Load mode | Load result |
|---|---|---|
| ROCm | mmap | Over 1,200 seconds both times, never ready |
| ROCm | direct I/O | 11.7 to 11.8 seconds |
| Vulkan | mmap | 33.3 to 35.3 seconds |
| Vulkan | direct I/O | 19.6 to 20.9 seconds |

For Vulkan the load mode does not change the speed afterwards. Across the seven input sizes measured both ways, prefill differs by less than 0.5% and decode by less than 1%. The mmap runs are in [summary.csv](../../../data/LN-0011/summary.csv).

### 3. Memory headroom

| Whole-run metric | ROCm | Vulkan |
|---|---:|---:|
| Main model buffer (GiB) | 60.09 | 60.09 |
| Peak VRAM counter (GiB) | 68.96 | 69.59 |
| Lowest available system memory (GiB) | 26.69 | 26.77 |
| Peak swap use (GiB) | 0.10 | 0.09 |

The two backends use almost the same memory. The VRAM peak comes at 256K and leaves about 26 GiB below the 96 GiB limit. Samples are in [samples-rocm-dio.csv](../../../data/LN-0011/samples-rocm-dio.csv) and [samples-vulkan-dio.csv](../../../data/LN-0011/samples-vulkan-dio.csv).

## Method

- **Machine and software**: AMD Ryzen AI Max 390, Radeon 8050S, 128 GB of unified memory, with 96 GiB assigned to the GPU in firmware. Ubuntu 26.04.1 (kernel 7.0), the ROCm and Vulkan builds of llama.cpp b13304, ROCm runtime 10.0.0.
- **Model**: UD-IQ4_XS from [Unsloth](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF), four shards, 93.67 GB, revision `f5d175de`. The log shows all 49 layers on the GPU and a main model buffer of 61,534 MiB. The per-layer embedding tensor is read from disk on demand (`--lazy-mode on`).
- **Server flags**: one slot, FP16 KV cache, `-t 8 -b 2048 -ub 512 -fa on`, with multi-token prediction, prompt caching and context shift turned off. The full flags are recorded in the two `run-*-dio.json` files.
- **Inputs**: synthetic prompts cut by token count to 512, 2,048, 8,192, 16,384, 32,768, 65,536, 131,072 and 262,144. Both backends get byte-identical prompts, and the hashes are in the run records. Temperature 0, seed 8050.
- **Context window**: the first four sizes share an 18,432 window. Each of the last four gets a window 2,048 larger than its input, and the server restarts for each window. At 256K, input plus output exceeds the model's native 262,144, so YaRN is on with a scale factor of 1.0078.
- **Runs and order**: 3 per size, 24 requests per backend, all completed, none truncated. ROCm ran first. Vulkan ran after it ended and the VRAM was confirmed free. Timing excludes server startup. The next day we ran one more round with the order swapped and the same settings, as a check.
- **Memory sampling**: about once per second, reading available system memory, swap and the GPU driver's VRAM counter.

## Reproduce

You need a machine with the same configuration, both builds of llama.cpp b13304 and the weights above. Change `-dev` to `Vulkan0` for the other backend, and `-c` to the window of the size you are testing.

```bash
llama-server -m Qwen3.8-Flash-Next-UD-IQ4_XS-00001-of-00004.gguf \
  -dev ROCm0 -ngl 999 -np 1 -c 18432 -t 8 -b 2048 -ub 512 -fa on \
  -ctk f16 -ctv f16 --load-mode dio --lazy-mode on --fit off \
  --no-context-shift --jinja --no-mmproj --spec-type none \
  --cache-ram 0 --no-cache-prompt --host 127.0.0.1 --port 18080
```

When the server is ready, send streaming requests to `/v1/chat/completions` with temperature 0, seed 8050 and a fixed output length of 128. Prefill and decode speeds come from the `timings` the server returns; time to first token and total time are measured by the client. To see the mmap behaviour, change `--load-mode dio` to `--load-mode mmap` and watch the kernel log with `journalctl -k -f`.

## Limitations

- One machine, one model, one engine build, three runs per size, and no confidence intervals.
- The numbers in the text come from one round with ROCm first and Vulkan second. We later repeated the round with the order swapped. Against the numbers in the text, prefill and decode speeds differ by less than 0.7% for ROCm and less than 2.1% for Vulkan at every size, and Vulkan's lead from 64K is unchanged. Per-request rows for that round are in [requests-rocm-dio-swap.csv](../../../data/LN-0011/requests-rocm-dio-swap.csv) and [requests-vulkan-dio-swap.csv](../../../data/LN-0011/requests-vulkan-dio-swap.csv).
- We looked into why ROCm slows down more on long inputs: the time goes into attention over the history, and neither switching the attention kernel nor changing how query heads are grouped made it faster. We did not find the mechanism.
- We did not evaluate answer quality.
- The mmap load failure is an observation: two timeouts and one manual run watched for about 3 minutes. We did not read driver or engine code to confirm the cause, and a machine with more system memory may not show it.

## Changelog

- 2026-12-19: First published.
- 2026-12-21: Repeated one round with the two backends in swapped order; the results agree. Limitations rewritten to match, and the data files for that round added.
- 2026-12-22: Limitations now report what we found when looking into the ROCm slowdown on long inputs.
