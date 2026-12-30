---
id: LN-0026
title: "A 35B model on a Mac mini, at 1.7x Strata’s throughput"
subtitle: "M6 32 GB, 4 GB of resident experts, 8 concurrent requests: Luoke Engine 48.3 tok/s in aggregate, Strata 28.5, oMLX 24.5"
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
summary: "Qwen4-35B-A3B on a 32 GB M6 Mac mini with a 4 GB cap on resident expert weights. With eight requests in flight, Luoke Engine generated 48.3 tokens per second in aggregate, Strata 28.5 and oMLX 24.5."
---

When you chat with a local model, you notice how long it takes to start answering and how quickly the rest of the reply appears. When several apps share the same model, those two measures can favor different engines.

We ran the same set of chat prompts through Luoke Engine, Strata and oMLX on one Mac mini. With one request at a time, Luoke Engine and Strata both started answering in about 0.7 seconds. Strata then generated the rest of the reply faster. With eight requests in flight, median time to first token rose to 13.29 seconds for Strata and 1.07 seconds for Luoke Engine.

The Mac had 32 GB of unified memory. Our quantized model files alone took up about 31 GB on disk. Each active request also needs memory for its own context and intermediate results. We started with the largest part of the model we could move out of the way.

## 4 GB of resident experts is nearly as fast as 8 GB

Qwen4-35B-A3B is a mixture-of-experts (MoE) model. At each MoE layer, it selects 8 of 256 experts for each token. The selection varies from token to token, so the engine only needs a subset of the weights at any one step.

We stored the expert weights in separate files and accessed them on demand. To measure how much it helped to keep more of those weights resident, we ran the same 100 chat prompts with the cap set to 4 GB and then to 8 GB.

| Luoke Engine | 1 request | 4 concurrent | 8 concurrent |
|---|---:|---:|---:|
| Aggregate throughput, 4 GB cap (tok/s) | 30.0 | 42.6 | 48.3 |
| Aggregate throughput, 8 GB cap (tok/s) | 30.4 | 41.9 | 49.0 |
| Peak process footprint, 4 GB cap (GB) | 5.33 | 6.03 | 7.10 |

Halving the cap changed aggregate throughput by less than 2% at each concurrency level. With eight requests in flight, median time to first token differed by just 0.01 seconds between runs.

**The 4 GB cap applies only to the expert weights the engine keeps resident.** macOS can use spare memory to cache recently accessed file pages. If the pages for an expert are still cached when the model needs them again, the GPU can use them directly. When other apps need memory, macOS can reclaim those pages. Accessing them again may then require another read from the SSD.

That distinction matters when you look at the **5.33 GB** peak footprint for one request. The footprint metric used by Activity Monitor excludes the mapped expert file pages in this setup. It tells us how much memory macOS charged to the process, but it can’t tell us the minimum RAM this workload needs. Memory pressure stayed at the lowest level throughout these runs. Other apps competing for memory could leave less room for the file cache and increase SSD reads.

## Three engines compared: our lead grows with concurrency

We kept Luoke Engine’s cap at 4 GB for the comparison. oMLX used the same model files. The main table shows its better-performing configuration, with 8.59 GB of resident expert weights. Strata used its own Compact package, with different quantization and about 4 GB of expert weights in total.

### Aggregate throughput and time to first token

We ran 100 SiliconBench chat prompts at each concurrency level. Each client sent a new request as soon as its previous one finished. **Aggregate throughput** counts all output tokens divided by the wall time for the entire run, including queueing and prompt processing. **Time to first token** starts when the client sends a request.

| Engine | 1 client | 4 clients | 8 clients | Median time to first token, 8 clients | Total time, 8 clients |
|---|---:|---:|---:|---:|---:|
| Luoke Engine | 30.0 | 42.6 | **48.3** | **1.07 s** | **150.9 s** |
| Strata Compact | 28.4 | 28.5 | 28.5 | 13.29 s | 260.5 s |
| oMLX | 27.9 | 24.5 | 24.5 | 7.57 s | 306.7 s |

The first three columns after the engine name show aggregate output tokens per second. All runs in this table completed all 100 requests.

With one client, the three engines were within about 2 tok/s of one another. With eight clients, Luoke Engine delivered **61% more throughput** than it did with one. That put it at **1.7× Strata’s throughput** and **nearly twice oMLX’s**.

### Prefill and decode speed per request

In these runs, Strata generated one reply at a time and queued the rest. Once a request reached the front of the queue, Strata decoded at an average of 52.6 tok/s in the eight-client test. Luoke Engine batched requests together. More clients saw their first token sooner, but each reply streamed at an average of 7.2 tok/s.

| Luoke Engine | Median time to first token | Mean decode rate per request | Time for 100 chats |
|---|---:|---:|---:|
| 1 client | 0.68 s | 46.9 tok/s | 244.7 s |
| 4 clients | 0.89 s | 13.1 tok/s | 176.8 s |
| 8 clients | 1.07 s | 7.2 tok/s | 150.9 s |

If you’re reading a long answer as it streams, the per-request decode rate matters. If several jobs depend on the results, you may care more about when the whole batch finishes. Luoke Engine completed these 100 chats about 94 seconds sooner with eight clients than with one.

We also measured prefill and decode speed separately, with a single request at a time.

| Single request (tok/s) | Luoke Engine | Strata Compact | oMLX |
|---|---:|---:|---:|
| Prefill, about 1K tokens | 908 | 905 | 752 |
| Prefill, about 4K tokens | **1,129** | 947 | 1,053 |
| Prefill, about 16K tokens | 1,054 | 943 | **1,149** |
| Decode, 512 tokens of continuous output | 42.7 | **46.2** | 45.6 |

Luoke Engine read the 4K prompt fastest, while oMLX led at 16K. Strata was fastest at decoding. This test generated 512 tokens without a break, unlike the short chats above, so the decode rates differ.

### With about 4 GB for experts each, 3.6× oMLX’s throughput

Reducing oMLX’s resident expert weights from 8.59 GB to 4.29 GB brought its eight-client throughput down from 24.5 to 13.3 tok/s. Median time to first token rose from 7.57 to 15.75 seconds. At the lower setting, Luoke Engine delivered 3.6× the throughput of oMLX.

The two engines account for expert weights differently. oMLX reads resident experts into process memory, while Luoke Engine maps the files directly. Subtracting the process footprints would give a misleading estimate of how much memory the system saves.

## How we optimized the engine for concurrent requests

With only 4 GB of experts resident and several requests in flight, the GPU can easily end up waiting for data, and new requests can end up waiting in line. We made three optimizations to address these two problems.

### Skip the copy and let the GPU read weights directly

A batch of tokens from a long prompt can select more than a hundred distinct experts in one layer. Even when the files are cached, copying each expert’s weights into a new buffer consumes memory bandwidth.

We reserve a contiguous range of virtual addresses for each layer and map the selected experts’ file pages into adjacent slots. The GPU can then process the weights as a batch without an intermediate copy.

In a [separate experiment on the M6](https://luoke.ai/blog/expert-page-mapping-slots), we set the resident expert cap to 3.4 GB and tried two ways of filling the same slots. Copying the weights yielded 276–299 prompt tokens per second. Mapping them in place yielded 1,269–1,272. We built the copying path specifically to measure the cost of that extra copy.

### Submit work early to cut GPU waiting

At each layer, the engine needs the routing decision before it can prepare the selected weights. We submit work that can run independently of that decision early. We also group each expert’s weights into a single block and process all eight selected experts in two GPU calls.

On the M6, with the expert cap at 4 GB and multi-token prediction disabled, these changes brought decode time per step down from 34.8–36.9 ms to 30.0–30.2 ms. The results were bit-for-bit identical. [Implementation and measurements](https://github.com/Keith-CY/mlx-rt/pull/111)

### Process new requests in chunks without stalling active replies

Suppose the model is halfway through a long reply when a second request arrives with a document attached. Finishing the first reply before starting the second would leave the new client waiting. Processing the whole document at once could stall the reply already in progress.

Luoke Engine splits the new prompt into chunks and processes them between decode steps for active requests. This is **chunked prefill**. As soon as the second request is ready to generate, it joins the current batch. When a request finishes, another can take its place. This is **continuous batching**.

Requests in the same batch can share some of the work of reading weights and running the model. Each reply streams more slowly, but the batch finishes sooner. The main benchmark measures the combined result. We didn’t isolate the contribution of each optimization in that test.

## Results in other scenarios

We also ran 100 multi-turn conversations with tool calls. With one client, oMLX led at 17.8 tok/s, followed by Luoke Engine at 16.0 and Strata at 15.4. With four clients, Luoke Engine reached 21.4 tok/s, Strata 15.5 and oMLX 12.5. We didn’t run this workload with eight clients.

Two other workloads illustrate how the details of a request affect performance. We measured both separately on an M3 Ultra.

- **Several requests share a document.** When eight requests arrived together with the same 8,000-token prefix, most of the document was processed repeatedly because the first request had only cached a small part of it. Having the other requests wait for the full prefix to be cached cut total time from 28.52 to 7.43 seconds. [Shared prefix experiment](https://luoke.ai/blog/prefix-cache-what-to-keep)
- **Generation uses both top-k and top-p sampling.** We replaced two sorts per request with one and batched the work across requests. With eight clients, throughput rose from 185.6 to 233.0 tok/s. The main benchmark used a temperature of zero, so this optimization didn’t affect those results. [Sampling experiment](https://luoke.ai/blog/sampling-one-sort)

For a single chat session, start with the per-request decode rate. If several apps or agents share a local model, try your prompts with one client and then four before moving up to eight. On this Mac mini, a 4 GB cap on resident experts gave us nearly the same throughput as an 8 GB cap. Long documents can also require substantial temporary memory, which we measured in a [separate study of prompt processing](https://luoke.ai/blog/prompt-read-peak-memory).

## Test setup and how to reproduce

- **Hardware.** M6 Mac mini with 32 GB of unified memory, running macOS 27.0.1. Only one engine ran at a time.
- **Versions and settings.** Luoke Engine 0.1.9 and oMLX 0.8.10.dev1 used the same [Qwen4-35B-A3B-oQ3e-mtp](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) files with multi-token prediction enabled. We tested oMLX with resident expert fractions of 0.305 and 0.609. Strata 0.2.44 used its Compact package with the expert cache set to 60 in the main table. Setting it to 121 yielded 28.9 tok/s with eight clients.
- **Protocol.** We used the chat and multi-turn tool-use workloads from [SiliconBench](https://github.com/WindChimeRan/SiliconBench/tree/58cc538). For each configuration, we restarted the server, cleared its on-disk prefix cache and sent three warm-up requests before measuring 100 requests. Temperature was zero and thinking mode was off. Output lengths varied slightly across engines.
- **Single-request prefill and decode.** We used synthetic prompts, three per length, and report the median. Prefill speed is prompt tokens divided by time to first token. oMLX used its 8.59 GB configuration.
- **Scope.** We sampled the process tree’s peak memory footprint counter once per second. The main table reports one complete run per configuration. We reran some configurations. At 4.29 GB, oMLX’s memory guard rejected 47 of the 100 chat requests in the four-client run, so we left that incomplete run out of the main table. After startup, its process footprint was also about 12.8 GB higher than in the eight-client run at the same setting, so conditions may have differed. We didn’t assess answer quality. [All 28 runs](https://github.com/luokelabs/luoke-research/blob/3e7fa82142e61626ae963355dd49ee213a245df3/data/LN-0026/runs.csv)
- **Limitations.** We compared the engines on this one Mac mini only. We ran oMLX’s single-client multi-turn test three times: two runs took about 535 seconds and one took 738.9. We report the third run, at 535.3 seconds.

To reproduce the 4 GB configuration with [Luoke Engine](https://github.com/luokelabs/luoke-engine), replace the paths below with local directories. The first load exports the expert weights to separate files, which require about 14.1 GB of additional disk space.

```sh
luoke-engine serve \
  --model-dir /path/to/model \
  --host 127.0.0.1 --port 8080 \
  --qwen4-experts-dir /path/to/experts \
  --qwen4-experts-gb 4
```

The engine’s API requires a key, which is stored in its `settings.json`. `benchmark.py` does not send one, so add an `Authorization: Bearer <key>` header to its requests first. Once the model is loaded, run the following command from the SiliconBench directory. Replace MODEL_ID with the model name reported by the server. Repeat with concurrency set to 1, 4 and 8.

```sh
python scripts/benchmark.py --host 127.0.0.1 --port 8080 \
  --model MODEL_ID --framework luoke --split chat \
  --concurrency 8 --requests 100 --warmup 3 --output result.json
```

## Changelog

- 2026-12-30: first published.
