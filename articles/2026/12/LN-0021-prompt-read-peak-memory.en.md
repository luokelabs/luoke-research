---
id: LN-0021
title: "How low can Qwen4-35B-A3B's peak memory go on a 20,000-token prompt?"
subtitle: "M6 32 GB: server peak 7.80 → 5.87 GB with MLX's buffer cache capped during prefill and the embedding table kept on disk. The peak is predictable before prefill."
date: 2026-12-28
updated: 2026-12-28
type: 测量
category: model-engineering
confidence: 初步
topics: [Memory and caching, Engine performance, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp]
hardware: [M6 32 GB, M3 Ultra 256 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/168
  - https://github.com/Keith-CY/mlx-rt/pull/173
  - https://github.com/Keith-CY/mlx-rt/pull/175
  - https://github.com/Keith-CY/mlx-rt/pull/177
  - https://github.com/Keith-CY/mlx-rt/pull/186
  - https://github.com/ml-explore/mlx
supersedes: []
datasets: []
cover: ../../../assets/LN-0021/cover.svg
lang: en
summary: "With its experts memory-mapped from disk, Qwen4-35B-A3B only exceeds 6 GB during the prefill of a long prompt. Two MLX RT options, capping MLX's buffer cache during prefill and keeping the input embedding table on disk, cut the server's peak memory footprint on an M6 32 GB from 7.80 to 5.87 GB for a 20,000-token prompt (process footprint; mapped expert pages are not counted). The peak can also be predicted before prefill starts, and the server uses that prediction to pick a chunk size that fits a memory limit."
---

> A model engineering note from Luoke Labs, following [Where the memory goes when a Mac runs a local model on MLX](LN-0006-mlx-memory-long-prompts-and-unload.en.md) and [Qwen4-35B-A3B under 6 GB: experts stay on the SSD](LN-0007-qwen4-35b-experts-on-ssd.en.md). With the experts kept on disk, the idle footprint is small enough; what remains is the peak during the prefill of a long prompt. This note answers three questions: what makes up that peak, which parts can be cut and at what cost in speed, and whether the peak can be predicted before prefill starts.

## Conclusions

- **With experts memory-mapped from disk and both options on, the server's peak memory footprint on an M6 32 GB drops from 7.80 to 5.87 GB for a 20,000-token prompt.** The peak is the process footprint (`phys_footprint`), which does not count mapped pages of the expert files. The options are a 64 MiB cap on MLX's buffer cache during prefill (`--prompt-mlx-cache 0.0625`) and an input embedding table kept on disk and read row by row (`--embedding-in-files on`); both are off by default. In the single-request example on the same machine, 16 of 18 configurations peak within 6 GB.
- **At a fixed chunk size, neither option changes the output; the cost is speed.** The server's 256 streamed deltas are identical with each option on and off, while a different chunk size gives different output. On the M6 server, prefill slows from 888 to 764 tokens/s and decoding holds at 45.6 versus 45.8 tokens/s. On its own, the file-backed embedding table leaves prefill speed unchanged and adds 0.21 ms per decoded token when the multi-token prediction (MTP) head is on.
- **The peak can be predicted part by part before prefill, and the server uses the prediction to pick a chunk size that fits a memory limit.** Across 22 server configurations on an M3 Ultra 256 GB (experts on disk, one cold request each), the library's prediction is at most 2.5% under and at most 13.8% over the measured peak. Given a 5.5 GiB limit, the server picks 512-token chunks and peaks at 5.66 GB, 1.67 GB below the run with no limit, with prefill 40% slower.

## Data

### 1. What makes up the peak

The peak process footprint during prefill is the sum of the parts below. The first three follow from the model's shapes and the options, the fourth has to be measured, and the fifth depends on the fourth:

- **Resident weights.** With the experts kept on disk under a 4 GiB limit, the example's footprint after loading is 3.385 GB on the M3 Ultra and 3.129 GB on the M6. Mapped pages of the expert files do not count toward the process footprint.
- **The request's KV cache.** It grows linearly with the prompt: 0.069 GB plus 23.2 kB per token (table below). The server also keeps mid-prompt snapshots of the state; its prefix cache gets a 32nd of the memory budget, 0.67 GiB with the settings used here, which holds 10 snapshots of 66 MB.
- **Fixed process overhead.** A process that has run any MLX computation has a footprint 0.29–0.32 GB above what MLX itself reports, regardless of model size.
- **Transient memory of one step.** The intermediate results of prefilling one chunk, released when the chunk is done. Fitted on 1,432 recorded chunks: 0.065 GB plus 0.98 MB per token in the chunk, plus 4.1 bytes per (chunk token × context token). For a 1,024-token chunk at 20,000 tokens of context that is 1.15 GB.
- **MLX's buffer cache.** MLX does not return freed buffers to the system right away; it keeps them in a cache for reuse. Even when the cache is cleared after every chunk, buffers freed inside a step and not reused by its later layers still count toward the peak, on top of the buffers in use. If the cache is never cleared, the peak after 20,000 tokens is 10.2 GB, 6.0 GB of it in the cache.

| Prompt, tokens | Request's KV cache, GB |
|---:|---:|
| 5,000 | 0.185 |
| 10,000 | 0.301 |
| 20,000 | 0.534 |
| 80,000 | 1.927 |

The last two parts and a small part of the first are adjustable: a smaller chunk needs less per step, the buffer cache can be capped, and the weights include a 0.54 GB input embedding table (token id to first hidden state) that sits in memory in full even though a step uses only a few rows.

### 2. Single-request probe, M3 Ultra 256 GB

We first measured the three knobs one at a time in the single-request example: chunk size, MLX's cache limit, and the embedding table in memory or on disk. The prompt is 20,000 tokens, followed by 64 generated tokens; experts are memory-mapped under a 4 GiB limit.

Embedding table in memory and on disk at four chunk sizes (no cache limit, 3 runs each):

| Chunk size | Peak GB, table in memory | Peak GB, table on disk | Prefill tokens/s, table in memory | Prefill tokens/s, table on disk |
|---:|---:|---:|---:|---:|
| 256 | 4.997 | 4.458 | 708 | 701 |
| 512 | 5.545 | 5.006 | 948 | 954 |
| 1,024 | 6.766 | 6.229 | 1227 | 1219 |
| 2,048 | 9.375 | 8.840 | 1487 | 1479 |

- Keeping the table on disk lowers the peak by 0.54 GB at every chunk size; the footprint after loading drops from 3.385 to 2.844 GB. Prefill speed stays within run-to-run variation.
- The median decoding step goes from 25.9 to 26.4 ms.
- Larger chunks prefill faster and peak higher: from 256 to 2,048, prefill is 2.1 times as fast and the peak is 4.38 GB higher.

MLX's cache limit (chunk size 1,024, table in memory, 2 runs each):

| Cache limit | Peak GB | Prefill tokens/s | Decoding step, ms |
|---|---:|---:|---:|
| none | 6.77 | 1232 | 25.8 |
| 1,024 MB | 6.21 | 1208 | 25.8 |
| 256 MB | 5.52 | 1202 | 25.8 |
| 64 MB | 5.32 | 1160 | 25.8 |
| 0 | 5.24 | 1050 | 35.8 |

- A 64 MB limit saves 1.45 GB and slows prefill by 6%. Lowering it to 0 saves only another 0.08 GB, and the decoding step goes from 25.8 to 35.8 ms, because the cache no longer keeps the buffers that decoding reuses. That is why the shipped option applies the limit only to prefill steps; decoding steps keep the limit they had.

The 64 MB limit at other chunk sizes, and combined with the table on disk:

| Chunk size | Table | Runs | Peak GB | Prefill tokens/s |
|---:|---|---:|---:|---:|
| 512 | in memory | 1 | 4.82 | 822 |
| 1,024 | in memory | 2 | 5.32 | 1160 |
| 2,048 | in memory | 1 | 6.56 | 1427 |
| 1,024 | on disk | 1 | 4.78 | 1160 |
| 2,048 | on disk | 1 | 6.03 | 1423 |

- With both, the peak at chunk size 1,024 drops from 6.77 to 4.78 GB.
- With the cache capped, large chunks cost much less: the peak at 2,048 drops from 9.38 to 6.56 GB, below the 1,024 chunk with no limit (6.77 GB), at 1427 versus 1232 tokens/s.

### 3. Single-request probe, M6 32 GB

![Peak memory footprint of 18 configurations of chunk size, MLX cache limit and embedding table placement on an M6 32 GB, against the 6 GB line](../../../assets/LN-0021/fig1-m6-grid-en.svg)

The same source and the same prompt, measured again on an M6 32 GB. The decoding step is measured at 20,000 tokens of context with the MTP head on.

| Chunk size | Cache limit | Peak GB, table in memory | Peak GB, table on disk | Prefill tokens/s, table in memory | Prefill tokens/s, table on disk | Decoding step ms, table in memory | Decoding step ms, table on disk |
|---:|---|---:|---:|---:|---:|---:|---:|
| 512 | none | 4.85 | 4.31 | 767 | 760 | 33.4 | 33.8 |
| 512 | 256 MB | 4.65 | 4.11 | 736 | 727 | 33.6 | 33.9 |
| 512 | 64 MB | 4.46 | 3.92 | 685 | 680 | 33.3 | 33.7 |
| 1,024 | none | 5.82 | 5.28 | 930 | 915 | 35.2 | 34.8 |
| 1,024 | 256 MB | 5.08 | 4.52 | 882 | 874 | 33.7 | 33.9 |
| 1,024 | 64 MB | 4.85 | 4.32 | 836 | 828 | 33.3 | 33.7 |
| 2,048 | none | 7.99 | 7.45 | 1,048 | 1,035 | 33.9 | 34.0 |
| 2,048 | 256 MB | 5.83 | 5.25 | 996 | 985 | 34.3 | 34.4 |
| 2,048 | 64 MB | 5.61 | 5.04 | 942 | 934 | 34.8 | 35.4 |

- 16 of the 18 configurations stay within 6 GB, with decoding steps of 33.3–35.4 ms, or 28–30 steps per second. The two that exceed it use chunk size 2,048 with no cache limit (7.45 and 7.99 GB).
- The baseline (1,024, no cache limit, table in memory) peaks at 5.82 GB, 0.18 GB under 6 GB.
- Keeping the table on disk lowers the peak by 0.53–0.58 GB across configurations (after loading, 3.129 → 2.589 GB, 0.54 GB lower); prefill is 0.7–1.5% slower and the decoding step 0.3–0.5 ms longer.
- Capping the cache: at chunk size 1,024 the peak goes 5.82 → 5.08 → 4.85 GB with prefill 6% and 11% slower; at 2,048 it goes 7.99 → 5.83 → 5.61 GB with prefill 5% and 10% slower.
- Chunk size 2,048 with a 256 MB limit and the table on disk gives 5.25 GB at 985 tokens/s: a 0.57 GB lower peak and 6% faster prefill than the baseline. Running the same request as the first computation in the process (no warm-up), 3 runs: 5.27 [5.23–5.35] GB, 964 [947–972] tokens/s. After evicting the expert files from the page cache (0 of 10,240 experts left in it; 16.2 GB read from disk during prefill): 5.30 [5.27–5.33] GB, 903 [897–907] tokens/s, decoding step 34.9 ms.
- Expert limits of 2, 3 and 4 GiB and no limit, 3 runs each, 12 runs in total: 0 pages swapped out in every run, swap usage at 749.56 MB before and after, and a process footprint that does not depend on the limit.
- Compared with the M3 Ultra (1,024, no cache limit, table in memory): the peak is 0.95 GB lower (5.82 versus 6.77), prefill runs at 930 versus 1,227 tokens/s, and the decoding step takes 35 versus 26 ms.

### 4. The options in the server

![Four server configurations on an M3 Ultra 256 GB: peak process footprint and prefill speed](../../../assets/LN-0021/fig2-serve-combos-en.svg)

After the probe, three changes landed in MLX RT:

- [`prompt_mlx_cache`](https://github.com/Keith-CY/mlx-rt/pull/173): before a step that prefills prompt tokens, MLX's cache limit is set to the given value (unless it is already lower) and restored when the step finishes; decode-only steps are not affected. The server flag is `--prompt-mlx-cache <GiB>|0|off`.
- [`embedding_in_files`](https://github.com/Keith-CY/mlx-rt/pull/177): the input embedding table is read row by row from the checkpoint files. The model fingerprint does not change, so prefix cache entries work in both modes. The server flag is `--embedding-in-files on`. It cannot be combined with a draft model, which reads the in-memory table.
- [The server can keep the experts on disk](https://github.com/Keith-CY/mlx-rt/pull/175): `--experts-dir`, `--experts-limit`.

The first two options are off by default: MLX RT's defaults are the fastest settings, and saving memory is something the caller turns on.

Everything below comes from the example server: a fresh server for each run, one cold 20,000-token request, 256 generated tokens at temperature 0. On the M3 Ultra the chunk size is fixed at 1,024 with `--memory-budget 21.3`. Brackets give the minimum and maximum of 3 runs.

The four combinations with experts on disk under a 4 GiB limit (M3 Ultra 256 GB):

| Options | Peak GB | Prefill tokens/s | Decoding tokens/s |
|---|---:|---:|---:|
| neither | 8.02 [8.01..8.03] | 1197 [1001..1202] | 60.1 [37.4..60.1] |
| `--prompt-mlx-cache 0.0625` only | 6.72 [6.72..6.72] | 1089 [789..1103] | 55.8 [51.3..60.8] |
| `--embedding-in-files on` only | 7.40 [7.39..7.40] | 1187 [1104..1196] | 59.4 [58.3..59.9] |
| both | 6.18 [6.17..6.19] | 901 [863..1096] | 59.4 [57.9..59.4] |

- Capping the cache saves 1.30 GB, the table on disk 0.62 GB, and both together 1.84 GB.
- Median prefill speed is 9% lower with the cache capped and 25% lower with both; over 3 runs these two configurations range over 789–1103 and 863–1096 tokens/s.
- The server peaks higher than the single-request example (8.02 versus 6.77 GB with neither option): it keeps snapshots in its prefix cache (10 of 66 MB), and a step that takes a snapshot inside the chunk uses more memory than one that does not (section 6).

The same server on the M6 32 GB with the default chunk size and memory budget (time-based chunk sizing, 25.0 GiB budget), alternating between the two configurations:

| Options | Idle GB | Peak GB | Prefill tokens/s | Decoding tokens/s |
|---|---:|---:|---:|---:|
| neither | 4.06 | 7.80 [7.79..7.99] | 888 [794..930] | 45.6 [45.5..48.3] |
| `--prompt-mlx-cache 0.0625 --embedding-in-files on` | 3.52 | 5.87 [5.81..5.88] | 764 [717..779] | 45.8 [33.6..48.5] |

- The peak is 1.93 GB lower and stays within 6 GB in all 3 runs; prefill is 14% slower and decoding speed is unchanged.
- This pair uses time-based chunk sizing, which splits the prompt into 23–29 chunks depending on the run, so the output differs from run to run on both sides. Section 5 compares output at fixed chunk sizes.

Values of `--prompt-mlx-cache` with experts in memory (M3 Ultra 256 GB):

| `--prompt-mlx-cache` | Peak minus idle, GB | Prefill tokens/s | Decoding tokens/s |
|---|---:|---:|---:|
| off (default) | 3.76 [3.75..3.76] | 2008 [1760..2014] | 132.8 [128.4..132.9] |
| 0.25 | 3.03 [3.01..3.18] | 1968 [1965..1969] | 132.2 [132.1..132.6] |
| 0.0625 | 3.07 [3.03..3.07] | 2000 [1998..2010] | 132.5 [132.5..132.6] |
| 0 | 2.93 [2.89..2.94] | 1994 [1991..1996] | 132.0 [131.6..132.4] |

- With experts in memory, a 64 MiB cap saves 0.69 GB, with prefill at 2008 versus 2000 tokens/s and decoding at 132.8 versus 132.5 tokens/s.
- The cap applies only to prefill steps, so even 0 leaves decoding alone (132.0 tokens/s); in the probe, a limit of 0 applied throughout added 10 ms to the decoding step.
- The option is not specific to Qwen4: for Qwen3.5-9B at 4 bits prefilling 8,000 tokens, peak minus idle goes from 2.73 to 2.61 GB, at 1159 versus 1155 tokens/s.

Embedding table on disk, with experts in memory and on disk (M3 Ultra 256 GB):

| Experts | Table | Idle GB | Peak GB | Prefill tokens/s | Decoding tokens/s |
|---|---|---:|---:|---:|---:|
| in memory | in memory | 18.16 | 21.92 [21.90..21.92] | 1977 [1953..2002] | 127.8 [93.8..127.8] |
| in memory | on disk | 17.62 | 21.37 [21.37..21.38] | 1986 [1982..1989] | 124.5 [88.0..126.0] |
| on disk, 4 GiB limit | in memory | 4.06 | 8.03 [8.02..8.03] | 1135 [1008..1150] | 49.8 [23.1..56.2] |
| on disk, 4 GiB limit | on disk | 3.52 | 7.38 [7.38..7.39] | 1133 [1002..1171] | 55.1 [50.4..58.9] |

- The idle footprint is 0.54 GB lower and the peak 0.55–0.65 GB lower, at the same prefill speed.
- With experts in memory, each decoded token takes 0.21 ms longer (7.82 → 8.03 ms, +2.7%). The cost only exists with the MTP head on: the token the head picks has to be read back to the host before its row can be fetched from disk. With the head off, decoding runs at 40.4 versus 40.5 tokens/s.
- The pre-load memory estimate tracks the change: with the table on disk it is within 0.018% of what MLX holds after loading, and within 0.103% with the experts on disk as well; in every loading mode the table on disk accounts for exactly 540,344,320 fewer bytes.

### 5. Does the output change?

- **The cache cap does not change the output.** In the probe, the 64 tokens and the checksum of the logits after prefill are identical under every limit at a given chunk size. In the server, Qwen4's 256 streamed deltas are identical across settings (18 runs on the first prompt, 2 with and 2 without the cap on the second); Qwen3.5's are identical on two 8,000-token prompts.
- **Keeping the table on disk does not change the output.** In the probe, the tokens and the logits checksum match the in-memory table at every chunk size (3 runs each on the M3 Ultra; on the M6, 6 runs at 512, 13 at 1,024 and 20 at 2,048). In the server, the 256 deltas are identical in every pair, including on a second 20,000-token prompt and with the MTP head off. MLX RT's tests compare the logits of the two modes bit for bit.
- **Chunk size changes the output.** Runs at the same chunk size repeat exactly; across chunk sizes the 64 output tokens differ.
- **Experts on disk and experts in memory give different output.** The two modes run different compute kernels.

### 6. Predicting the peak before prefill

![Predicted and measured peak footprint of the 6 configurations at 20,000 tokens](../../../assets/LN-0021/fig3-predicted-vs-measured-en.svg)

The parts in section 1 add up to a prediction. We first checked the formula against the probe's numbers (chunk size 1,024, single-request example):

| Cache limit | Prompt, tokens | Measured peak GB | Formula GB |
|---|---:|---:|---:|
| 64 MB | 5,000 | 4.909 | 4.736 |
| 64 MB | 10,000 | 5.106 | 4.874 |
| 64 MB | 20,000 | 5.327 | 5.149 |
| none | 5,000 | 6.318 | 5.756 |
| none | 10,000 | 6.531 | 5.915 |
| none | 20,000 | 6.766 | 6.233 |
| none | 80,000 | 8.444 | 8.132 |

- The formula is 3.4–4.5% under in the three configurations with the cache capped and 3.7–9.4% under in the four with no limit.
- The transient memory of a step varies around the fitted line by −0.26 to +0.58 GB depending on the content. Using the worst-case 1.32 MB per chunk token instead of 0.98 MB moves the three capped configurations to −1.8% to +3.2%.

We then [turned it into a library module](https://github.com/Keith-CY/mlx-rt/pull/186) (`mlx_rt_models::fit`). `ReadNeeds::peak` returns the peak part by part:

- resident weights, taken from [the estimate computed from file headers before loading](https://github.com/Keith-CY/mlx-rt/pull/168): everything held in memory, plus the row caches of tables read row by row, but not the pages of experts kept on disk;
- the KV pools (which grow by a quarter at a time from their initial block count) and the state snapshots the options keep, computed from the model's layers;
- the transient memory of a step, using the measured coefficients above (`qwen4::STEP_NEED`);
- MLX's buffer cache during the step: the `prompt_mlx_cache` cap if set, otherwise assumed equal to the step's transient memory;
- fixed process overhead, set to 0.35 GB.

Validation in the server covers 22 configurations, each with one cold request to a fresh server (experts on disk under a 4 GiB limit, MTP head on, fixed chunk size, 256 generated tokens; repeating a configuration reproduces its peak within 0.01 GB). "Both" means `--prompt-mlx-cache 0.0625 --embedding-in-files on`; "with server margin" is the figure the server prints at startup, which adds 10% to the step's transient memory.

| Options | Prompt | Chunk size | Measured peak GB | Predicted | Error | With server margin | Error |
|---|---:|---:|---:|---:|---:|---:|---:|
| neither | 5,000 | 512 | 6.28 | 6.58 | +4.7% | 6.69 | +6.5% |
| neither | 5,000 | 1,024 | 7.71 | 7.61 | −1.3% | 7.82 | +1.4% |
| neither | 5,000 | 2,048 | 9.20 | 9.67 | +5.1% | 10.07 | +9.5% |
| neither | 10,000 | 512 | 6.23 | 6.65 | +6.8% | 6.76 | +8.6% |
| neither | 10,000 | 1,024 | 7.75 | 7.69 | −0.8% | 7.91 | +2.1% |
| neither | 10,000 | 2,048 | 9.79 | 9.78 | −0.1% | 10.21 | +4.3% |
| neither | 20,000 | 512 | 6.44 | 6.93 | +7.5% | 7.05 | +9.4% |
| neither | 20,000 | 1,024 | 8.03 | 8.02 | −0.1% | 8.24 | +2.6% |
| neither | 20,000 | 2,048 | 10.05 | 10.18 | +1.3% | 10.64 | +5.8% |
| both | 5,000 | 512 | 5.39 | 5.52 | +2.5% | 5.58 | +3.6% |
| both | 5,000 | 1,024 | 5.99 | 6.04 | +0.8% | 6.15 | +2.7% |
| both | 5,000 | 2,048 | 6.86 | 7.07 | +3.1% | 7.27 | +6.0% |
| both | 10,000 | 512 | 5.36 | 5.58 | +4.1% | 5.64 | +5.2% |
| both | 10,000 | 1,024 | 6.07 | 6.10 | +0.5% | 6.22 | +2.5% |
| both | 10,000 | 2,048 | 7.33 | 7.14 | −2.5% | 7.37 | +0.6% |
| both | 20,000 | 512 | 5.67 | 5.84 | +3.1% | 5.90 | +4.1% |
| both | 20,000 | 1,024 | 6.18 | 6.38 | +3.3% | 6.50 | +5.2% |
| both | 20,000 | 2,048 | 7.33 | 7.47 | +1.9% | 7.70 | +5.1% |
| both, `--snapshot-every off` | 5,000 | 512 | 4.77 | 4.92 | +3.2% | 4.99 | +4.6% |
| both, `--snapshot-every off` | 20,000 | 512 | 5.00 | 5.25 | +4.9% | 5.31 | +6.1% |
| both, `--snapshot-every off` | 20,000 | 1,024 | 5.22 | 5.79 | +11.0% | 5.91 | +13.2% |
| both, `--snapshot-every off` | 20,000 | 2,048 | 6.04 | 6.88 | +13.8% | 7.10 | +17.5% |

- The library's prediction ranges from 2.5% under to 13.8% over; 5 of the 22 configurations are under, by 0.1–2.5%.
- With the server margin it is 0.6–17.5% over and never under.
- The largest overestimates are the configurations without mid-prompt snapshots. The step coefficients were fitted on steps of the single-request example and give 1.15 GB for a 1,024-token chunk at 20,000 tokens; the same step in the server measures 0.84 GB without a snapshot inside the chunk and 1.28–1.33 GB with one.
- The weights, the KV pools and the snapshots are computed from shapes. The transient memory of a step cannot be derived from shapes and needs a set of measured coefficients per architecture. Only Qwen4 has them today, and the server exits with an error when the two flags are used with another architecture.

### 7. Choosing a chunk size from a memory limit

The prediction also works in reverse: given a memory limit, pick the largest chunk size predicted to fit. The example server's flags are `--fit-prompt-tokens <n> --fit-memory <GiB>`. At startup it picks the chunk size for a prompt of `n` tokens and prints the part-by-part prediction and the chosen size; if not even a 128-token chunk fits, it refuses to start.

20,000 tokens, chunk size at most 2,048, 3 runs each, alternating (M3 Ultra 256 GB):

| Options | `--fit-memory` | Chunk size chosen | Predicted GB | Peak GB | Prefill tokens/s | Decoding tokens/s |
|---|---|---:|---:|---:|---:|---:|
| both | 5.5 GiB (5.91 GB) | 512 | 5.90 | 5.66 [5.66..5.67] | 819 [740..824] | 58.2 [57.8..58.3] |
| both | not set | 2,048 | — | 7.33 [7.33..7.33] | 1375 [1373..1377] | 59.6 [59.3..59.7] |
| neither | 7 GiB (7.52 GB) | 704 | 7.50 | 7.46 [7.45..7.46] | 1062 [1061..1064] | 59.1 [58.8..59.2] |
| neither | not set | 2,048 | — | 10.08 [10.06..10.10] | 1422 [1421..1423] | 60.4 [60.3..60.4] |

- Both stay within the limit, 1.67 and 2.62 GB below the peak without the flags.
- The cost is prefill speed: 40% and 25% slower. Decoding is 2% slower.
- At 5.5 GiB the prediction is 5.90 GB and the measurement 5.66 GB, leaving 0.24 GB of headroom.
- Output: identical from run to run in each row. The tokens with the server-chosen 512 match those with 512 set by hand (`--alone-step-tokens 512 --step-tokens 512`); without the flags they match the 2,048 configurations in the previous section's table.
- The first version limited only the chunk size used when a request is prefilled alone. A request's first chunk uses the size for steps batched with other requests (2,048), and that run peaked at 6.05 GB, over the 5.91 GB limit. With the chosen size applied to both, the peak is 5.66 GB. Predicting only the chunks prefilled alone does not reveal this; we caught it when a measured run went over the limit.

Compared with the first two options: capping the cache and keeping the table on disk cost little speed and are suitable to leave on. Choosing the chunk size from a memory limit trades prefill speed for a guarantee: a longer prompt still stays under the limit, and a request that cannot fit is known before prefill starts.

## Method

- **Model**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp), MTP head on. Except in rows marked "experts in memory", the experts are kept on disk and memory-mapped under a 4 GiB limit. The Qwen3.5-9B used for comparison is the 4-bit quantization.
- **Machines**: M3 Ultra 256 GB; M6 32 GB, macOS 27.0.1.
- **Runtime**: [MLX RT](https://github.com/Keith-CY/mlx-rt), a Rust runtime built on [MLX](https://github.com/ml-explore/mlx). The probe ran on a branch with measurement switches added; the final numbers come from the code with the three changes merged. The binary run on the M6 was built for macOS 26.2.
- **Prompts**: 20,000 synthetic token ids (Chinese prose and code), sent as token ids; the second prompt was generated with a different seed. The prediction validation also uses 5,000 and 10,000 tokens, and the probe 80,000.
- **Peak**: the lifetime maximum of the process footprint (`phys_footprint`, `ri_lifetime_max_phys_footprint`), in decimal GB. "Idle" is the footprint after loading, before any request.
- **Probe**: the single-request example, generating 64 tokens after prefill and clearing MLX's cache after each chunk. On the M3 Ultra, 3 runs each, 2 each for the cache-limit set, and a single run where the table says 1. On the M6, configurations with 3 runs report the median.
- **Server**: the example server, a new process for each run, one cold request to `/v1/completions`, 256 generated tokens at temperature 0, listening on the loopback address only. On the M3 Ultra with the chunk size fixed at 1,024 (`--step-tokens 1024 --alone-step-tokens 1024`) and `--memory-budget 21.3`; on the M6 with the default chunk size and budget. Median of 3 runs, alternating between configurations.
- **Prediction validation**: one run for each of the 22 configurations; 3 runs each for the chunk-size selection table.
- **Output comparison**: the probe compares the 64 output tokens and the checksum of the logits after prefill; the server compares the 256 streamed deltas, one token each.
- **Transient memory of a step**: MLX's peak memory minus its active memory, fitted on the 1,432 chunks recorded across the probe's runs.

## Reproduce

The data is in [`data/LN-0021/`](../../../data/LN-0021/); the `README.md` there describes each file.

Download the model and build the example server:

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recursive https://github.com/Keith-CY/mlx-rt
cd mlx-rt
cargo build --release -p serve
```

Start a server. `/usr/bin/time -l` prints `peak memory footprint` when the process exits; that is the peak reported in this note. The expert files are written to `--experts-dir` on the first start, so discard that run: stop the server and start it again.

```bash
/usr/bin/time -l ./target/release/mlx-rt-serve --model ../model --port 8080 \
  --experts-dir ../experts --experts-limit 4 --memory-budget 21.3 \
  --step-tokens 1024 --alone-step-tokens 1024 \
  --prompt-mlx-cache 0.0625 --embedding-in-files on
```

Dropping one or both flags on the last line gives the other three combinations.

In another terminal, build a 20,000-token prompt and send it. `/tokenize` turns text into token ids, and the `prompt` field of `/v1/completions` accepts a list of token ids; `long.txt` is any sufficiently long text:

```python
import json, http.client

def post(path, body):
    conn = http.client.HTTPConnection("127.0.0.1", 8080, timeout=600)
    conn.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
    return json.load(conn.getresponse())

ids = post("/tokenize", {"prompt": open("long.txt").read()})["tokens"][:20000]
out = post("/v1/completions", {"prompt": ids, "max_tokens": 256, "temperature": 0})
print(out["usage"])
```

When the response has finished, press Ctrl-C in the server's terminal and read `peak memory footprint` (in bytes; divide by 10 to the 9th for the GB used in this note). Start a new server for every measurement.

To let the server choose the chunk size:

```bash
/usr/bin/time -l ./target/release/mlx-rt-serve --model ../model --port 8080 \
  --experts-dir ../experts --experts-limit 4 --memory-budget 21.3 \
  --step-tokens 2048 --alone-step-tokens 2048 \
  --prompt-mlx-cache 0.0625 --embedding-in-files on \
  --fit-prompt-tokens 20000 --fit-memory 5.5
```

At startup it prints the predicted peak and the chosen chunk size to standard error. The 22 configurations in section 6 were measured without the last two flags, with the two `--*step-tokens` flags set to 512, 1,024 and 2,048 and prompts of 5,000, 10,000 and 20,000 tokens; the configurations without snapshots add `--snapshot-every off`.

## Limitations

- Both options together in the server were measured on the M6 32 GB in a single set of 3 runs.
- Output at fixed chunk sizes was compared in the server on the M3 Ultra and in the probe on both machines; the server on the M6 used time-based chunk sizing, and output was not compared there.
- On the M3 Ultra, the probe's cache-limit set has 2 runs each, and the four configurations with a 64 MB limit at chunk sizes 512 and 2,048 or with the table on disk have 1 run each; in the M6 probe, 6 configurations have 3 runs and the rest have one.
- On the M3 Ultra, other builds were running on the machine while the table-on-disk table was measured, so its decoding speeds have a wide range; prefill speeds in the four-combination table have a wide range too.
- The step coefficients in the prediction were measured only on the M3 Ultra and only for Qwen4-35B-A3B, and the 22 configurations were validated only on the M3 Ultra. Qwen3.5 and Gemma 4 have no coefficients.
- Every number is for a single request; the peak with several requests in prefill at once was not measured.

## Changelog

- 2026-12-28: first published.
- 2026-12-28: the subtitle's "answers unchanged" now carries its condition, a fixed chunk size; the saving from the table in files reads 0.53–0.58 GB (0.54 GB of the footprint after loading) instead of "0.54 GB in every cell"; the conclusions state that the peak is the process footprint, without the mapped pages of the expert files.
- 2026-12-28: shortened the summary and conclusions; English text rewritten with standard terminology.
