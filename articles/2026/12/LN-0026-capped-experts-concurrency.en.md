---
id: LN-0026
title: "A 35B model on a 32 GB Mac: who keeps up with 8 requests at once?"
subtitle: "M6 32 GB, Qwen4-35B-A3B, 4 GB expert cap: 100 chats in 150.9 s on Luoke Engine, 260.5 s on Strata, 548.1 s on oMLX"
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
ogLine: "8 clients, 100 chats on M6 32 GB: Luoke Engine 150.9 s, Strata 260.5 s, oMLX 548.1 s"
lang: en
summary: "Qwen4-35B-A3B on a 32 GB Mac with resident expert weights capped near 4 GB, three engines on SiliconBench's 100 chat prompts. With 8 clients Luoke Engine finishes in 150.9 s, Strata in 260.5 s and oMLX in 548.1 s; median time to first token is 1.07, 13.29 and 15.75 s. Peak footprint is 5.33 to 7.10 GB for Luoke Engine, 8.5 GB for Strata and 14 to 24 GB for oMLX."
---

> A model-testing note from Luoke Labs. A 35B mixture-of-experts (MoE) model does not fit in a 32 GB Mac, so the usual answer is to leave most expert weights on disk and keep only part of them resident. On an M6 32 GB we ran the prompts from [SiliconBench](https://github.com/WindChimeRan/SiliconBench) against three engines that can serve Qwen4-35B-A3B this way: [Luoke Engine](https://github.com/luokelabs/luoke-engine), Strata and oMLX. The question is a single one: as concurrent requests pile up, which engine finishes first, which keeps users waiting, and how much memory each one holds.

## Conclusions

- **With 8 clients, Luoke Engine finishes 100 chat prompts in 150.9 s, Strata in 260.5 s and oMLX in 548.1 s; median time to first token (TTFT) is 1.07, 13.29 and 15.75 s.** Luoke Engine and oMLX both run with an expert cap near 4 GB; Strata uses its Compact pack. With the cap raised to about 8 GB, oMLX takes 306.7 s with a 7.57 s median TTFT. Luoke Engine batches concurrent requests, so its wall time shrinks as clients are added; Strata serves one request at a time, so its wall time does not change.
- **With one client and 8 GB to work with, the three engines are close: 241.3 s for Luoke Engine, 261.0 s for Strata, 272.2 s for oMLX; with only about 4 GB oMLX takes 561.4 s, and at 4 clients its memory guard rejects 47 of the 100 requests.** Per-request decode is 52.4 tokens/s on Strata, 50.7 on oMLX and 47.8 on Luoke Engine.
- **Under the same kind of expert cap, process footprint differs widely: 5.33 to 7.10 GB for Luoke Engine, 8.5 GB for Strata, 14.34 to 23.73 GB for oMLX.** Raising Luoke Engine's cap from 4 GB to 8 GB changes neither speed nor footprint; raising oMLX's cuts wall time by 52% at 1 client and 44% at 8.

## Data

Three terms. The **expert cap** bounds how much expert weight stays resident, with the rest read from disk when routed to; Luoke Engine sets it in GB, oMLX as a resident fraction, Strata as a number of experts. **Aggregate output throughput** is all output tokens of the successful requests divided by wall time, so prefill time is included. **Per-request decode speed** is each request's rate from its first to its last token, averaged over the requests.

### 1. Chat, 100 prompts, 1, 4 and 8 clients

![Wall time for 100 chat prompts and median time to first token at 1, 4 and 8 clients: Luoke Engine, Strata Compact and oMLX](../../../assets/LN-0026/fig1-wall-time-and-first-token-en.svg)

| Clients | Engine and configuration | Succeeded | Wall time (s) | Aggregate output (tokens/s) | Per-request decode (tokens/s) | TTFT median (s) | TTFT p99 (s) | Peak footprint (GB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Luoke Engine, 4 GB expert cap | 100 | 244.7 | 30.0 | 46.9 | 0.68 | 3.2 | 5.33 |
| 1 | Luoke Engine, 8 GB expert cap | 100 | 241.3 | 30.4 | 47.8 | 0.66 | 3.2 | 5.35 |
| 1 | Strata Compact, expert cache 60 | 100 | 260.9 | 28.4 | 52.4 | 0.69 | 3.8 | 8.51 |
| 1 | Strata Compact, expert cache 121 | 100 | 261.0 | 28.4 | 52.4 | 0.69 | 3.8 | 8.51 |
| 1 | oMLX, 4.29 GB of experts resident | 100 | 561.4 | 13.5 | 32.5 | 2.75 | 8.8 | 23.25 |
| 1 | oMLX, 8.59 GB of experts resident | 100 | 272.2 | 27.9 | 50.7 | 0.99 | 3.8 | 16.88 |
| 4 | Luoke Engine, 4 GB expert cap | 100 | 176.8 | 42.6 | 13.1 | 0.89 | 6.2 | 6.03 |
| 4 | Luoke Engine, 8 GB expert cap | 100 | 170.4 | 41.9 | 13.0 | 0.87 | 6.5 | 6.08 |
| 4 | Strata Compact, expert cache 60 | 100 | 260.3 | 28.5 | 52.7 | 7.90 | 21.6 | 8.52 |
| 4 | Strata Compact, expert cache 121 | 100 | 260.7 | 28.4 | 52.4 | 7.87 | 21.1 | 8.52 |
| 4 | oMLX, 4.29 GB of experts resident | 53 | 411.5 | 9.8 | 10.8 | 13.88 | 191.1 | 23.73 |
| 4 | oMLX, 8.59 GB of experts resident | 100 | 293.5 | 24.5 | 11.6 | 2.62 | 22.2 | 16.97 |
| 8 | Luoke Engine, 4 GB expert cap | 100 | 150.9 | 48.3 | 7.2 | 1.07 | 9.7 | 7.10 |
| 8 | Luoke Engine, 8 GB expert cap | 100 | 148.4 | 49.0 | 7.3 | 1.08 | 8.0 | 7.18 |
| 8 | Strata Compact, expert cache 60 | 100 | 260.5 | 28.5 | 52.6 | 13.29 | 49.1 | 8.46 |
| 8 | Strata Compact, expert cache 121 | 100 | 256.7 | 28.9 | 52.5 | 13.16 | 57.1 | 8.53 |
| 8 | oMLX, 4.29 GB of experts resident | 100 | 548.1 | 13.3 | 6.2 | 15.75 | 178.0 | 14.34 |
| 8 | oMLX, 8.59 GB of experts resident | 100 | 306.7 | 24.5 | 7.0 | 7.57 | 64.5 | 19.82 |

Each row is a fresh server start. Input totals 100,507 tokens.

What the table shows:

- **8 clients.** Luoke Engine takes 150.9 s; Strata takes 1.73x as long, oMLX 2.03x with about 8 GB and 3.63x with about 4 GB. Median TTFT is 1.07 s on Luoke Engine and between 7.57 and 15.75 s on the other three configurations; the slowest 1% wait 9.7 s on Luoke Engine, 49.1 s on Strata, and 64.5 s and 178.0 s on oMLX.
- **4 clients.** Luoke Engine takes 176.8 s, Strata 260.3 s (1.47x), oMLX with about 8 GB 293.5 s (1.66x). In the oMLX run with about 4 GB only 53 requests succeeded and the other 47 received HTTP 400: its prefill memory guard judged that reading one more prompt would exceed its own memory ceiling and rejected the request. Wall time in that row covers the 53 successful requests only.
- **1 client.** Luoke Engine takes 244.7 and 241.3 s, Strata 260.9 and 261.0 s, oMLX with about 8 GB 272.2 s, all within 13% of each other; per-request decode is fastest on Strata (52.4 tokens/s), then oMLX at 50.7 and Luoke Engine at 46.9 and 47.8. With about 4 GB oMLX takes 561.4 s and decodes at 32.5 tokens/s per request.
- **Concurrency acts differently on the three engines.** Luoke Engine's wall time falls from 244.7 to 176.8 and 150.9 s and its aggregate output rises from 30.0 to 48.3 tokens/s, while each request's own decode speed falls to 13.1 and 7.2 tokens/s. Strata's wall time stays near 260 s and its per-request decode stays at 52 to 53 tokens/s, with later requests queued. oMLX with about 8 GB stays between 272.2 and 306.7 s and does not get shorter with more clients.
- **The two Strata rows are two starts of the same configuration.** The Compact pack holds about 4 GB of expert weights in total and maps all of them at startup, so neither cache size, 60 or 121, binds. Wall time differs by 0.0% to 1.5% between the two rows.

### 2. Multi-turn, 100 prompts, 4 clients: Luoke Engine and Strata

Multi-turn conversations with tool calls, about 461k input tokens in total, 4.6 times the chat set. This set compares Luoke Engine and Strata only.

| Engine and configuration | Wall time (s) | Aggregate output (tokens/s) | Per-request decode (tokens/s) | TTFT median (s) | TTFT p99 (s) | Peak footprint (GB) |
|---|---:|---:|---:|---:|---:|---:|
| Luoke Engine, 4 GB expert cap | 460.1 | 21.4 | 7.6 | 4.88 | 20.0 | 6.67 |
| Strata Compact, expert cache 60 | 728.4 | 14.0 | 51.3 | 22.69 | 91.6 | 8.49 |

All 100 requests succeeded on both sides. Strata takes 1.58x as long (728.4 s against 460.1 s) and its median TTFT is 22.69 s against 4.88 s. Longer inputs lengthen TTFT on both sides, and the gap points the same way as in the chat set.

### 3. Memory and the expert cap

![Peak process footprint by concurrency, and wall time as the expert cap is raised from 4 GB to 8 GB](../../../assets/LN-0026/fig2-footprint-and-cap-en.svg)

Load and footprint of each configuration in the chat set:

| Engine and configuration | Load (s) | Footprint after load (GB) | Peak at 1 client (GB) | Peak at 4 clients (GB) | Peak at 8 clients (GB) |
|---|---:|---:|---:|---:|---:|
| Luoke Engine, 4 GB expert cap | 0.9–1.4 | 3.49 | 5.33 | 6.03 | 7.10 |
| Strata Compact, expert cache 60 | 13.4–18.4 | 4.03 | 8.51 | 8.52 | 8.46 |
| oMLX, 4.29 GB of experts resident | 6.7–11.5 | 9.90–22.72 | 23.25 | 23.73 | 14.34 |
| oMLX, 8.59 GB of experts resident | 6.2–6.9 | 14.19–14.21 | 16.88 | 16.97 | 19.82 |

What the table shows:

- **Luoke Engine holds 3.49 GB after load and grows to 5.33, 6.03 and 7.10 GB as clients are added.** 8 clients use 1.77 GB more than 1. The expert cap did not change; the extra scales with the number of requests being computed at once.
- **Strata holds 4.03 GB after load, reaches 8.5 GB once it runs, and does not grow with concurrency.** It computes one request at a time.
- **oMLX's expert cap bounds the experts and nothing else.** Its log reports 14.09 GB of expert weights with 4.29 and 8.59 GB resident in the two configurations; peak process footprint is 14.34 to 23.73 GB and 16.88 to 19.82 GB. Across the three starts with about 4 GB, footprint after load was 22.72, 22.72 and 9.90 GB (the 1-, 4- and 8-client starts), so starts of the same configuration differ; the two starts with the higher footprint are the one with the slowest decode and the one with rejected requests.
- **Raising the cap from 4 GB to 8 GB.** Luoke Engine's wall time at 1, 4 and 8 clients is 244.7, 176.8 and 150.9 s against 241.3, 170.4 and 148.4 s, and peak footprint differs by 0.02 to 0.08 GB: these 100 chat prompts route to less than 4 GB of experts. oMLX's wall time falls from 561.4 to 272.2 s at 1 client and from 548.1 to 306.7 s at 8.
- **Load.** Luoke Engine returns its first token 0.9 to 1.4 s after start, oMLX after 6.2 to 11.5 s, Strata after 13.4 to 18.4 s.

## Method

- **Hardware**: M6 32 GB, macOS 27.0.1. One engine runs at a time.
- **Model**: Qwen4-35B-A3B. Luoke Engine 0.1.9 and oMLX 0.8.10.dev1 read the same pack, [mlx-community/Qwen4-35B-A3B-oQ3e-mtp](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp), with 14.09 GB of expert weights; Strata 0.2.44 uses its own Compact pack.
  - Luoke Engine: expert weights exported to files and capped with `--qwen4-experts-gb 4` (or `8`); every other flag at its default, multi-token prediction head on.
  - oMLX: `mtp_enabled` and `moe_expert_offload_enabled` set in the model settings, with `moe_expert_offload_resident_fraction` at 0.305 and 0.609; its log reports 4.29 and 8.59 GB resident. At startup it also keeps its n-gram table on disk, and the log gives the reason as full residency exceeding its own memory ceiling.
  - Strata: the Compact configuration written at install time (memory-mapped experts, 2 draft tokens), with only `--expert-cache` changed to 60 and 121.
- **Prompts**: `scripts/benchmark.py` from SiliconBench commit `58cc538`, unmodified, with its two pinned prompt files: 100 chat prompts and 100 multi-turn prompts with tool calls. Temperature 0, thinking off, 3 warmup requests, then 100 requests in a closed loop at a fixed concurrency. Luoke Engine's API requires a key, so an `Authorization` header was added to each connection; the request body is unchanged.
- **One fresh server start per level**, with the on-disk prefix cache cleared first, so prompts read at one level are not carried into the next.
- **Speed figures** are `benchmark.py`'s own summary: wall time, aggregate output throughput (`output_throughput_tps`), per-request decode (`throughput_avg_tps`), and TTFT median and p99. When requests fail, these figures cover the successful ones only.
- **Process footprint** is sampled separately: `ri_lifetime_max_phys_footprint` of the engine's process tree once a second, maximum over the run, alongside swap usage and memory pressure. Swap did not grow in any start; memory pressure stayed at its lowest level except in the 1-client oMLX start with about 4 GB, where it reached the second level.
- Each configuration ran once at each level.

## Reproduce

1. Check out SiliconBench at `58cc538` and install `aiohttp`.
2. Start an engine bound to localhost. Luoke Engine: `luoke-engine serve --model-dir <model dir> --host 127.0.0.1 --port <port> --qwen4-experts-dir <expert files dir> --qwen4-experts-gb 4`, then POST once to `/v1/models/<model name>/load`. oMLX: write the three settings above for this model into its `model_settings.json`, then `omlx serve --model-dir <model dir> --host 127.0.0.1 --port <port> --base-path <settings dir> --headless`.
3. Run one level: `python scripts/benchmark.py --host 127.0.0.1 --port <port> --model <model name> --framework <label> --split chat --concurrency 8 --requests 100 --warmup 3 --output result.json`. For the multi-turn set use `--split agent`.
4. Stop the engine and start it again for the next level.

Per-start figures are in [`data/LN-0026/runs.csv`](../../../data/LN-0026/runs.csv).

## Limitations

- Strata does not use the same model file and its quantization differs; answer quality was not compared across the three engines.
- One machine only, an M6 32 GB.
- One run per configuration per level. Strata's two starts differ by 0.0% to 1.5% in wall time; Luoke Engine and oMLX have no repeats, and the three oMLX starts with about 4 GB differ in footprint after load.
- The multi-turn set was run at 4 clients only and compares Luoke Engine and Strata only.
- The three engines express the cap in different units (GB, a fraction, a count); the two oMLX configurations are fractions chosen to give 4.29 and 8.59 GB resident.
- Strata's Compact pack holds about 4 GB of expert weights, so a cap does not bind it; its larger packs were not tested.

## Changelog

- 2026-12-30: first published.
