---
id: LN-0026
title: "A 35B model on a Mac mini, at 1.7x Strata’s throughput"
subtitle: "M6 32 GB, 8 concurrent requests: Luoke Engine 48.3 tok/s in aggregate, Strata 28.5, oMLX 24.5"
date: 2026-12-30
updated: 2026-12-30
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Concurrency, Memory and caching]
models: [Qwen4-35B-A3B-oQ3e-mtp, Qwen4-35B-A3B]
hardware: M6 32 GB
sources:
  - https://github.com/WindChimeRan/SiliconBench
  - https://huggingface.co/datasets/windchimeran/SiliconBench
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/luokelabs/luoke-engine
supersedes: []
datasets: [siliconbench-prompts]
cover: ../../../assets/LN-0026/cover.svg
ogLine: "8 requests at once on M6 32 GB: Luoke Engine 48.3 tok/s, Strata 28.5, oMLX 24.5"
lang: en
summary: "Running Qwen4-35B-A3B on a 32 GB M6 Mac mini, Luoke Engine sits at 3.49 GB of process memory after load and peaks at 7.10 GB under 8-client concurrency. With eight requests in flight, it reaches 48.3 tok/s in aggregate and a 1.07 s median time to first token, 1.7× Strata Compact (28.5 tok/s, 13.29 s) and nearly 2× oMLX (24.5 tok/s, 7.57 s)."
---

When one person chats with a local model on a Mac, different inference engines often feel similar. The gap opens up once several apps or agents share the same model: whether requests sit in a queue, how long the first token takes, and how much RAM stays free for the rest of the machine.

We benchmarked Luoke Engine, Strata Compact, and oMLX on the same 32 GB M6 Mac mini running a ~31 GB quantized Qwen4-35B-A3B model. With one request at a time, aggregate throughput was close across all three. With eight concurrent requests, Luoke Engine delivered **48.3 tok/s** in aggregate, 1.7× Strata Compact’s throughput and nearly 2× oMLX’s, with a **1.07 s** median time to first token. Its process footprint was **3.49 GB** after load and peaked at **7.10 GB** with eight clients, excluding mapped expert file pages.

## Three engines compared: concurrency opens the gap

We ran 100 SiliconBench chat prompts at 1, 4, and 8 clients in flight, sending a new request as soon as a previous one finished. **Aggregate throughput** divides all output tokens by total wall time (including queueing and prompt processing). **Time to first token** (TTFT) starts when the client sends the request.

Luoke Engine kept its resident expert weight cap at 4 GB. oMLX used the exact same model files, and the main table shows its better-performing 8.59 GB resident expert setting. Strata used its own Compact package (different quantization, ~4 GB of expert weights total, expert cache set to 60).

| Engine | 1 client | 4 clients | 8 clients | Median TTFT (8 clients) | Total time (8 clients) | Loaded / 8-client peak footprint |
|---|---:|---:|---:|---:|---:|---:|
| Luoke Engine (4 GB expert cap) | 30.0 | 42.6 | **48.3** | **1.07 s** | **150.9 s** | **3.49 / 7.10 GB** |
| Strata Compact | 28.4 | 28.5 | 28.5 | 13.29 s | 260.5 s | 4.03 / 8.46 GB |
| oMLX (8.59 GB resident) | 27.9 | 24.5 | 24.5 | 7.57 s | 306.7 s | 14.21 / 19.82 GB |

Throughput is in output tokens per second, and every run completed all 100 requests. The footprints do not cover the same things: oMLX reads resident experts into process memory, so its numbers include them, while Luoke Engine maps the expert files directly, so its numbers exclude the mapped pages. Subtracting one footprint from another does not give system-wide RAM savings; the numbers are shown for reference.

With one client, all three engines were within ~2 tok/s, and Luoke Engine and Strata both started answering in about 0.7 s. With eight clients, Luoke Engine produced **61% more throughput** than it did with one, finishing the 100-chat batch in 150.9 s, nearly 110 s sooner than Strata and twice as fast as oMLX.

### The trade-off between batch throughput and per-request speed

In these runs, Strata generated one reply at a time and queued the rest. Once a request reached the front of the queue, it decoded at an average of 52.6 tok/s, but queued requests waited a median of 13.29 s for their first token. Luoke Engine batched active requests together, keeping first-token wait at 1.07 s while each reply streamed at an average of 7.2 tok/s.

| Luoke Engine (4 GB expert cap) | Median time to first token | Mean decode per request | Time for 100 chats | Peak process footprint |
|---|---:|---:|---:|---:|
| 1 client | 0.68 s | 46.9 tok/s | 244.7 s | 5.33 GB |
| 4 clients | 0.89 s | 13.1 tok/s | 176.8 s | 6.03 GB |
| 8 clients | 1.07 s | 7.2 tok/s | 150.9 s | 7.10 GB |

If you are watching a single long answer stream word by word, per-request decode rate matters most. If several apps or agents are waiting on results in parallel, total batch time and queue wait matter much more.

We also measured single-request prefill and continuous decode separately, along with 100 multi-turn tool-use conversations:

| Single request (tok/s) | Luoke Engine | Strata Compact | oMLX |
|---|---:|---:|---:|
| Prefill, ~1K tokens | 908 | 905 | 752 |
| Prefill, ~4K tokens | **1,129** | 947 | 1,053 |
| Prefill, ~16K tokens | 1,054 | 943 | **1,149** |
| Decode, 512 continuous tokens | 42.7 | **46.2** | 45.6 |

On multi-turn tool use, oMLX led with one client (17.8 tok/s vs. Luoke Engine 16.0 and Strata 15.4). At four clients, Luoke Engine moved ahead to **21.4 tok/s**, compared with Strata’s 15.5 and oMLX’s 12.5. We did not run this workload at eight clients.

## Cutting resident expert memory from 8 GB to 4 GB barely changed speed

Qwen4-35B-A3B is a mixture-of-experts (MoE) model that selects 8 of 256 experts per layer for each token. Out of ~31 GB of quantized model files, about 14 GB are expert weights, yet any single step only touches a small fraction of them.

We cut Luoke Engine’s resident expert weight cap in half, from 8 GB down to 4 GB, and re-ran the same 100 chat prompts:

| Luoke Engine | 1 client | 4 clients | 8 clients |
|---|---:|---:|---:|
| Aggregate throughput, 8 GB cap (tok/s) | 30.4 | 41.9 | 49.0 |
| Aggregate throughput, 4 GB cap (tok/s) | 30.0 | 42.6 | 48.3 |
| Peak process footprint, 4 GB cap (GB) | 5.33 | 6.03 | 7.10 |

Halving the cap changed aggregate throughput by less than 2% across all three concurrency levels, and 8-client median time to first token differed by just 0.01 s (1.08 s vs. 1.07 s).

One important accounting detail: **the 4 GB cap applies only to expert weights the engine keeps resident, and the 3.49–7.10 GB Activity Monitor footprint excludes mapped expert file pages.** In practice, macOS caches recently accessed file pages in spare RAM so the GPU can reuse them directly; when other apps need memory, the OS reclaims those pages and reads from SSD only if needed again. Memory pressure stayed at the lowest level throughout these runs. Under heavy memory competition from other apps, a smaller file cache and more SSD reads will affect speed.

By comparison, lowering oMLX’s resident experts from 8.59 GB to a similar 4.29 GB dropped its 8-client throughput from 24.5 to **13.3 tok/s** and pushed median time to first token to **15.75 s**. At comparable ~4 GB expert caps, Luoke Engine delivered **3.6×** oMLX’s 8-client throughput.

## How it stays fast at low memory under concurrency

Running multiple concurrent requests with only 4 GB of resident experts usually hits two walls: copying weights burns memory bandwidth while the GPU waits, and incoming prompts stall active replies. Luoke Engine addresses both together.

**Zero-copy weight mapping and earlier GPU work.** A batch of prompt tokens can touch over a hundred distinct experts in one layer. Even when those files sit in the OS cache, copying each expert into a fresh buffer wastes bandwidth. We reserve a contiguous virtual address range per layer and map the selected expert file pages directly into adjacent slots so the GPU reads them as a batch with no intermediate copy. Work that does not depend on expert routing is submitted early, and the eight selected experts are grouped into two GPU calls to cut idle time.

**Chunked prefill and continuous batching.** When a new request arrives with a long prompt while another reply is halfway done, waiting for the first reply to finish queues the new client, while processing the whole prompt at once stalls the active stream. Luoke Engine splits new prompts into small chunks processed between decode steps (**chunked prefill**). As soon as a new request is ready to generate, it joins the active batch, and finished requests immediately free their slots (**continuous batching**). Batched requests share weight reads and compute, finishing the whole workload sooner.

## Choosing a setup and reproducing

For a single interactive chat session, start with per-request decode rate. If multiple apps or local agents share one model, test your own prompts at 1 and 4 clients before scaling to 8. On this 32 GB M6 Mac mini, capping resident experts at 4 GB matched 8 GB within 2%, leaving more RAM for the OS cache and other apps.

### Test setup and scope

- **Hardware.** M6 Mac mini, 32 GB unified memory, macOS 27.0.1. One engine ran at a time.
- **Versions and settings.** Measured on Luoke Engine 0.1.9 (referenced by the 0.1.10 README) and oMLX 0.8.10.dev1 using the same [Qwen4-35B-A3B-oQ3e-mtp](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) files with multi-token prediction enabled. oMLX resident expert fractions were 0.305 and 0.609. Strata 0.2.44 used its Compact package with expert cache set to 60 in the main table (setting it to 121 yielded 28.9 tok/s at 8 clients).
- **Protocol.** [SiliconBench](https://github.com/WindChimeRan/SiliconBench/tree/58cc538) chat and multi-turn tool-use splits. Each setting restarted the server, cleared on-disk prefix cache, warmed up with 3 requests, and measured 100 requests at temperature 0 with thinking mode off. Output lengths varied slightly across engines.
- **Single-request prefill and decode.** Synthetic prompts, three runs per length, reporting the median. Prefill speed is prompt tokens divided by time to first token. oMLX used its 8.59 GB setting.
- **Accounting and limitations.** Process-tree peak footprint was sampled once per second. Main table reports one complete run per setting; answer quality was not evaluated. oMLX 4.29 GB at 4 clients had 47 requests rejected by its memory guard and started with ~12.8 GB higher process footprint than the 8-client run, so it was omitted from the main table. oMLX single-client multi-turn ran three times (two around 535 s, one at 738.9 s); the third run (535.3 s) is reported. Benchmarks ran on this one Mac mini only. See [all 28 runs](https://github.com/luokelabs/luoke-research/blob/3e7fa82142e61626ae963355dd49ee213a245df3/data/LN-0026/runs.csv).

### Reproducing the benchmark

To run the 4 GB configuration with [Luoke Engine](https://github.com/luokelabs/luoke-engine), replace the paths below with local directories. The first load exports expert weights to separate files, requiring about 14.1 GB of extra disk space:

```sh
luoke-engine serve \
  --model-dir /path/to/model \
  --host 127.0.0.1 --port 8080 \
  --qwen4-experts-dir /path/to/experts \
  --qwen4-experts-gb 4
```

The API key lives in `settings.json`. `benchmark.py` does not send one by default, so add an `Authorization: Bearer <key>` header first. Once loaded, run from the SiliconBench directory (varying `--concurrency` across 1, 4, and 8):

```sh
python scripts/benchmark.py --host 127.0.0.1 --port 8080 \
  --model MODEL_ID --framework luoke --split chat \
  --concurrency 8 --requests 100 --warmup 3 --output result.json
```

### Related notes

Standalone measurements and ablations for the underlying engine optimizations:
- [Mapping expert weights on SSD into a single tensor](https://luoke.ai/blog/expert-page-mapping-slots) (in-place mapping vs. copy ablation, plus [mlx-rt#111](https://github.com/Keith-CY/mlx-rt/pull/111) decode scheduling)
- [Cutting Qwen4’s peak memory by 16% on a 20,000-token prompt](https://luoke.ai/blog/prompt-read-peak-memory)
- [74% less time when concurrent requests share a document](https://luoke.ai/blog/prefix-cache-what-to-keep)
- [Qwen4 generates 22% to 26% faster under concurrent requests](https://luoke.ai/blog/sampling-one-sort)

## Changelog

- 2026-12-30: first published.
