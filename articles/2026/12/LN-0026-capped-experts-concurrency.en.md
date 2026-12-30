---
id: LN-0026
title: "Faster single-stream decode, yet 73% longer at 8 clients. Why?"
subtitle: "M6 32 GB, Qwen4-35B-A3B under a memory cap: 100 chats in 150.9 s on Luoke Engine vs 260.5 s on Strata; first token 1.07 s vs 13.29 s"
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
ogLine: "8 clients on M6 32 GB: 150.9 s vs 260.5 s for 100 chats; first token 1.07 s vs 13.29 s"
lang: en
summary: "Qwen4-35B-A3B on a 32 GB Mac with resident expert weights capped at 4 GB. One request at a time, Strata decodes about 10% faster than Luoke Engine. With 8 clients, Luoke Engine finishes SiliconBench's 100 chat prompts in 150.9 s against 260.5 s, and median time to first token is 1.07 s against 13.29 s. Luoke Engine's footprint grows from 5.33 to 7.10 GB with concurrency."
---

> A model-testing note from Luoke Labs. A 35B mixture-of-experts (MoE) model does not fit in a 32 GB Mac, so the usual answer is to leave most expert weights on disk and keep only part of them resident. On an M6 32 GB we ran the chat prompts from [SiliconBench](https://github.com/WindChimeRan/SiliconBench) against two engines that can serve Qwen4-35B-A3B this way: [Luoke Engine](https://github.com/luokelabs/luoke-engine) and Strata. The question is a single one: as concurrent requests pile up, which engine finishes first and which keeps users waiting.

## Conclusions

- **With one client the two engines are close: Strata decodes at 52.4 tokens/s per request and Luoke Engine at 46.9, while wall time for 100 chat prompts goes the other way, 244.7 s for Luoke Engine and 260.9 s for Strata.** Luoke Engine runs with a 4 GB expert cap; Strata uses its Compact pack. Median time to first token (TTFT) is 0.68 s and 0.69 s.
- **With 8 clients Strata takes 1.73x as long: Luoke Engine finishes the 100 prompts in 150.9 s, Strata in 260.5 s, and median TTFT is 1.07 s against 13.29 s.** At 4 clients it is 176.8 s against 260.3 s (1.47x) and 0.89 s against 7.90 s. Luoke Engine batches concurrent requests, so aggregate output throughput rises from 30.0 tokens/s at 1 client to 48.3 at 8; Strata serves one request at a time on a Mac, so its wall time does not change with concurrency and later requests queue.
- **Luoke Engine's process footprint grows with concurrency: 5.33, 6.03 and 7.10 GB at 1, 4 and 8 clients; Strata stays at 8.5 GB at all three.** Raising the expert cap from 4 GB to 8 GB changes neither speed nor footprint on these chat prompts.

## Data

Three terms. The **expert cap** is a Luoke Engine startup flag that bounds how much expert weight stays resident; the rest is read from disk when routed to. **Aggregate output throughput** is all output tokens of the 100 requests divided by wall time, so prefill time is included. **Per-request decode speed** is each request's rate from its first to its last token, averaged over the 100 requests.

### 1. Chat, 100 prompts, 1, 4 and 8 clients

![Wall time for 100 chat prompts and median time to first token at 1, 4 and 8 clients, Luoke Engine and Strata Compact](../../../assets/LN-0026/fig1-wall-time-and-first-token-en.svg)

| Clients | Engine and configuration | Wall time (s) | Aggregate output (tokens/s) | Per-request decode (tokens/s) | TTFT median (s) | TTFT p99 (s) | Peak footprint (GB) |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Luoke Engine, 4 GB expert cap | 244.7 | 30.0 | 46.9 | 0.68 | 3.2 | 5.33 |
| 1 | Luoke Engine, 8 GB expert cap | 241.3 | 30.4 | 47.8 | 0.66 | 3.2 | 5.35 |
| 1 | Strata Compact, expert cache 60 | 260.9 | 28.4 | 52.4 | 0.69 | 3.8 | 8.51 |
| 1 | Strata Compact, expert cache 121 | 261.0 | 28.4 | 52.4 | 0.69 | 3.8 | 8.51 |
| 4 | Luoke Engine, 4 GB expert cap | 176.8 | 42.6 | 13.1 | 0.89 | 6.2 | 6.03 |
| 4 | Luoke Engine, 8 GB expert cap | 170.4 | 41.9 | 13.0 | 0.87 | 6.5 | 6.08 |
| 4 | Strata Compact, expert cache 60 | 260.3 | 28.5 | 52.7 | 7.90 | 21.6 | 8.52 |
| 4 | Strata Compact, expert cache 121 | 260.7 | 28.4 | 52.4 | 7.87 | 21.1 | 8.52 |
| 8 | Luoke Engine, 4 GB expert cap | 150.9 | 48.3 | 7.2 | 1.07 | 9.7 | 7.10 |
| 8 | Luoke Engine, 8 GB expert cap | 148.4 | 49.0 | 7.3 | 1.08 | 8.0 | 7.18 |
| 8 | Strata Compact, expert cache 60 | 260.5 | 28.5 | 52.6 | 13.29 | 49.1 | 8.46 |
| 8 | Strata Compact, expert cache 121 | 256.7 | 28.9 | 52.5 | 13.16 | 57.1 | 8.53 |

Each row is a fresh server start, and all 100 requests succeeded in every row. Input totals 100,507 tokens; output is between 7,140 and 7,535 tokens.

What the table shows:

- **1 client.** Strata's per-request decode is 10% to 12% faster (52.4 against 46.9 and 47.8). Luoke Engine's wall time is 6% to 8% shorter (244.7 and 241.3 s against 260.9 and 261.0 s): wall time also contains prefill, and these prompts carry more than 13 times as many input tokens as output tokens.
- **4 and 8 clients.** Luoke Engine's wall time drops to 176.8 and 150.9 s and its aggregate output rises to 42.6 and 48.3 tokens/s; each request's own decode speed falls to 13.1 and 7.2 tokens/s because every step now computes more rows. Strata's wall time stays near 260 s and its per-request decode stays at 52 to 53 tokens/s.
- **Waiting.** Strata's median TTFT is 7.90 s at 4 clients and 13.29 s at 8, and the slowest 1% wait 21.6 s and 49.1 s: a queued request waits for the ones ahead of it to finish. Luoke Engine's median at 8 clients is 1.07 s and its slowest 1% wait 9.7 s.
- **The two Strata rows are two starts of the same configuration.** Its flag counts experts kept in GPU memory, and 60 and 121 give the same speed and footprint: the Compact pack holds about 4 GB of expert weights in total and maps all of them at startup, so neither value binds. Wall time differs by 0.0% to 1.5% between the two rows.

### 2. Multi-turn, 100 prompts, 4 clients

Multi-turn conversations with tool calls, about 461k input tokens in total, 4.6 times the chat set.

| Engine and configuration | Wall time (s) | Aggregate output (tokens/s) | Per-request decode (tokens/s) | TTFT median (s) | TTFT p99 (s) | Peak footprint (GB) |
|---|---:|---:|---:|---:|---:|---:|
| Luoke Engine, 4 GB expert cap | 460.1 | 21.4 | 7.6 | 4.88 | 20.0 | 6.68 |
| Strata Compact, expert cache 60 | 728.4 | 14.0 | 51.3 | 22.69 | 91.6 | 8.49 |

Strata takes 1.58x as long (728.4 s against 460.1 s) and its median TTFT is 22.69 s against 4.88 s. Longer inputs lengthen TTFT on both sides, and the gap points the same way as in the chat set.

### 3. Memory

![Peak process footprint by concurrency, and Luoke Engine wall time at a 4 GB and an 8 GB expert cap](../../../assets/LN-0026/fig2-footprint-and-cap-en.svg)

| Engine and configuration | Load (s) | Footprint after load (GB) | Peak at 1 client (GB) | Peak at 4 clients (GB) | Peak at 8 clients (GB) |
|---|---:|---:|---:|---:|---:|
| Luoke Engine, 4 GB expert cap | 0.9–1.4 | 3.49 | 5.33 | 6.03 | 7.10 |
| Strata Compact, expert cache 60 | 13.4–18.4 | 4.03 | 8.51 | 8.52 | 8.46 |

What the table shows:

- **Luoke Engine holds 3.49 GB after load and grows with concurrency once it runs.** 8 clients use 1.77 GB more than 1. The expert cap did not change; the extra scales with the number of requests being computed at once.
- **Strata holds 4.03 GB after load, reaches 8.5 GB once it runs, and does not grow with concurrency.** It computes one request at a time.
- **A 4 GB and an 8 GB expert cap are indistinguishable on these prompts.** Wall time at 1, 4 and 8 clients is 244.7, 176.8 and 150.9 s against 241.3, 170.4 and 148.4 s, and peak footprint differs by 0.02 to 0.08 GB. These 100 chat prompts route to less than 4 GB of experts, so a higher cap has nothing to hold.
- **Load.** Luoke Engine returns its first token 0.9 to 1.4 s after start, Strata after 13.4 to 18.4 s.

## Method

- **Hardware**: M6 32 GB, macOS 27.0.1. One engine runs at a time.
- **Model**: Qwen4-35B-A3B, each engine with its own pack. Luoke Engine 0.1.9 uses [mlx-community/Qwen4-35B-A3B-oQ3e-mtp](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp), about 17 GB of expert weights, exported to files and capped with `--qwen4-experts-gb 4` (or `8`); every other flag is at its default and the multi-token prediction head is on. Strata 0.2.44 uses its own Compact pack and the Compact configuration written at install time (memory-mapped experts, 2 draft tokens), with only `--expert-cache` changed to 60 and 121.
- **Prompts**: `scripts/benchmark.py` from SiliconBench commit `58cc538`, unmodified, with its two pinned prompt files: 100 chat prompts and 100 multi-turn prompts with tool calls. Temperature 0, thinking off, 3 warmup requests, then 100 requests in a closed loop at a fixed concurrency. Luoke Engine's API requires a key, so an `Authorization` header was added to each connection; the request body is unchanged.
- **One fresh server start per level**, with the on-disk prefix cache cleared first, so prompts read at one level are not carried into the next.
- **Speed figures** are `benchmark.py`'s own summary: wall time, aggregate output throughput (`output_throughput_tps`), per-request decode (`throughput_avg_tps`), and TTFT median and p99.
- **Process footprint** is sampled separately: `ri_lifetime_max_phys_footprint` of the engine's process tree once a second, maximum over the run, alongside swap usage and memory pressure. In all 14 starts in the tables memory pressure stayed at its lowest level and swap did not grow.
- Each configuration ran once at each level.

## Reproduce

1. Check out SiliconBench at `58cc538` and install `aiohttp`.
2. Start an engine bound to localhost. Luoke Engine: `luoke-engine serve --model-dir <model dir> --host 127.0.0.1 --port <port> --qwen4-experts-dir <expert files dir> --qwen4-experts-gb 4`, then POST once to `/v1/models/<model name>/load`.
3. Run one level: `python scripts/benchmark.py --host 127.0.0.1 --port <port> --model <model name> --framework <label> --split chat --concurrency 8 --requests 100 --warmup 3 --output result.json`. For the multi-turn set use `--split agent`.
4. Stop the engine and start it again for the next level.

Per-start figures are in [`data/LN-0026/runs.csv`](../../../data/LN-0026/runs.csv).

## Limitations

- The two engines do not use the same model file; quantization differs and answer quality was not compared.
- One machine only, an M6 32 GB.
- One run per configuration per level; Strata's two starts differ by 0.0% to 1.5% in wall time, and Luoke Engine has no repeat.
- The multi-turn set was run at 4 clients only, not at 1.
- Telling a 4 GB cap from an 8 GB cap needs prompts that route to more experts; on these chat prompts the two are the same.
- Strata's Compact pack holds about 4 GB of expert weights, so a cap does not bind it; its larger packs were not tested.

## Changelog

- 2026-12-30: first published.
