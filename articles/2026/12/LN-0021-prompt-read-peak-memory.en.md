---
id: LN-0021
title: "How low can Qwen4-35B-A3B's peak go on a 20,000-token prompt?"
subtitle: "M6 32 GB: server peak 7.80 to 5.87 GB with MLX's cache bounded during prompt reads and the embedding table in files; same answers at a fixed piece length"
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
summary: "With its experts left in files and mapped, Qwen4-35B-A3B holds only 3.5–4.1 GB at rest; what goes over 6 GB is the peak while a long prompt is read. We measured what that peak is made of for a 20,000-token prompt and built two options into MLX RT: bound MLX's free buffers at 64 MiB during the steps that read prompts, and leave the input embedding table in the files and read it by row. On an M6 32 GB the server's peak falls from 7.80 to 5.87 GB, prompt reading from 888 to 764 tokens/s, and decoding stays at 45.6 against 45.8 tokens/s; on an M3 Ultra 256 GB the four combinations give 8.02 / 6.72 / 7.40 / 6.18 GB. At a fixed piece length neither option changes the answers. The peak can also be computed by part before the read: over 22 cells the library's prediction is at most 2.5% under and 13.8% over, and the server uses it to choose the piece length from a memory limit. Given 5.5 GiB it chooses pieces of 512 and peaks at 5.66 GB, reading the prompt 40% more slowly."
---

> A model engineering note from Luoke Labs, following [Where the memory goes when a Mac runs a local model on MLX](LN-0006-mlx-memory-long-prompts-and-unload.en.md) and [Qwen4-35B-A3B under 6 GB: experts stay on the SSD](LN-0007-qwen4-35b-experts-on-ssd.en.md). Once the experts are left in files, what the process holds at rest is small enough; what remains is the peak while a long prompt is read. This note answers three questions: what the peak is made of, which parts can go and what each costs in speed, and whether the peak can be computed before the read.

## Conclusions

- **Reading a 20,000-token prompt, the server's peak on an M6 32 GB falls from 7.80 to 5.87 GB.** Two options are on together: MLX's free buffers bounded at 64 MiB during the steps that read prompts (`--prompt-mlx-cache 0.0625`), and the input embedding table left in the files and read by row (`--embedding-in-files on`). The footprint at rest falls from 4.06 to 3.52 GB, prompt reading from 888 to 764 tokens/s, and decoding is 45.6 against 45.8 tokens/s. On an M3 Ultra 256 GB the same server's four combinations give 8.02 (neither), 6.72 (cache bounded), 7.40 (table in files) and 6.18 GB (both). The peak is the process footprint (`phys_footprint`); mapped pages of the expert files are not counted in it.
- **In the single-request example, 16 of 18 settings on the M6 32 GB peak within 6 GB.** Pieces of 512, 1,024 and 2,048; cache unbounded, 256 MB and 64 MB; table in memory or in the files: 18 cells. Only the two cells with pieces of 2,048 and an unbounded cache are over (7.45 and 7.99 GB). With nothing changed (pieces of 1,024, cache unbounded, table in memory) the peak is 5.82 GB.
- **The two options save different amounts at different costs.** Bounding the cache saves more: on the M3 Ultra 6.77 → 5.32 GB in the example and 8.02 → 6.72 GB in the server. Prompt reading is 6% slower in the example (1232 → 1160 tokens/s); in the server it is 2008 against 2000 tokens/s with experts in memory and 1197 → 1089 tokens/s with experts in files. Leaving the table in the files saves 0.53–0.58 GB (0.54 GB of the footprint after loading) at the same prompt speed, and a decoded token takes 0.21 ms more with the prediction head on (7.82 → 8.03 ms).
- **At a fixed piece length, neither option changes the answers.** The server's 256 streamed pieces are identical between table in memory and table in files, and with the cache bound on and off, including on a second 20,000-token prompt and with the prediction head off. A different piece length gives different answers.
- **The peak can be computed by part before the read and used to choose the piece length.** Over 22 validation cells the library's prediction is at most 2.5% under and at most 13.8% over the measured peak; with the server's 10% margin on the step it is 0.6–17.5% over and never under. Given a 5.5 GiB limit the server chooses pieces of 512 and peaks at 5.66 GB, 1.67 GB below the peak without a limit, reading the prompt 40% more slowly.
- **Both options are off by default.** MLX RT's defaults are the fastest settings; saving memory is for the caller to turn on.

## Data

### 1. What the peak is made of

The peak of the process footprint while a prompt is read is the sum of the parts below. The first three follow from the model's shapes and the options, the fourth has to be measured, and the fifth follows the fourth:

- **The weights the process holds.** With the experts left in files under a 4 GiB limit, the example's footprint after loading is 3.385 GB on the M3 Ultra and 3.129 GB on the M6; the mapped pages of the experts' files are not counted in the process footprint.
- **The request's cache.** It grows linearly with the prompt: 0.069 GB plus 23.2 kB per token (table below). The server also keeps snapshots of the state inside the prompt; its prefix cache gets a 32nd of the memory budget, 0.67 GiB in the settings here, which holds 10 snapshots of 66 MB.
- **A constant for the process.** A process that has computed with MLX has a footprint 0.29–0.32 GB above what MLX itself counts, whatever the model's size.
- **What a step takes while it runs.** The intermediate results of reading one piece, released when the piece is done. Fitted on 1,432 recorded pieces: 0.065 GB plus 0.98 MB per token of the piece, plus 4.1 bytes per (token of the piece × token of context). For a piece of 1,024 at 20,000 tokens of context that is 1.15 GB.
- **MLX's free buffers.** Buffers of finished computations are not returned to the system at once; they stay in MLX's cache for reuse. With the cache given back after each piece, buffers that a step leaves behind and no later layer of the step reuses still count toward the peak, alongside those in use. With the cache never given back, the peak after 20,000 tokens is 10.2 GB, 6.0 GB of it in the cache.

| Prompt, tokens | The request's cache, GB |
|---:|---:|
| 5,000 | 0.185 |
| 10,000 | 0.301 |
| 20,000 | 0.534 |
| 80,000 | 1.927 |

What can move is the last two parts and a small piece of the first: shorter pieces need less per step; the buffers can be bounded; and the weights include a 0.54 GB input embedding table (token id to first hidden state) that sits in memory whole even though a step uses only a few rows.

### 2. The probe in the single-request example, M3 Ultra 256 GB

The three knobs were first measured one by one in the single-request example: piece length, the limit of MLX's cache, and the table in memory or in files. A 20,000-token prompt, 64 tokens out, experts mapped under a 4 GiB limit.

Table in memory and in files at four piece lengths (cache unbounded, 3 runs each):

| Piece | Peak GB, table in memory | Peak GB, table in files | Prompt tokens/s, table in memory | Prompt tokens/s, table in files |
|---:|---:|---:|---:|---:|
| 256 | 4.997 | 4.458 | 708 | 701 |
| 512 | 5.545 | 5.006 | 948 | 954 |
| 1,024 | 6.766 | 6.229 | 1227 | 1219 |
| 2,048 | 9.375 | 8.840 | 1487 | 1479 |

- With the table in files every piece length is 0.54 GB lower; the footprint after loading falls from 3.385 to 2.844 GB. Prompt speed is within the spread of the runs.
- The median decoding step goes from 25.9 to 26.4 ms.
- Longer pieces read faster and peak higher: from 256 to 2,048 the speed is 2.1 times as high and the peak 4.38 GB higher.

The limit of MLX's cache (pieces of 1,024, table in memory, 2 runs each):

| Cache limit | Peak GB | Prompt tokens/s | Decoding step, ms |
|---|---:|---:|---:|
| none | 6.77 | 1232 | 25.8 |
| 1,024 MB | 6.21 | 1208 | 25.8 |
| 256 MB | 5.52 | 1202 | 25.8 |
| 64 MB | 5.32 | 1160 | 25.8 |
| 0 | 5.24 | 1050 | 35.8 |

- A 64 MB limit saves 1.45 GB and reads the prompt 6% more slowly. Going on to 0 saves only 0.08 GB more, and the decoding step goes from 25.8 to 35.8 ms: the cache no longer keeps the buffers decoding reuses. So the option, as built, applies the limit only during the steps that read prompts; decoding steps run under the limit they had.

The 64 MB limit at other piece lengths, and together with the table in files:

| Piece | Table | Runs | Peak GB | Prompt tokens/s |
|---:|---|---:|---:|---:|
| 512 | in memory | 1 | 4.82 | 822 |
| 1,024 | in memory | 2 | 5.32 | 1160 |
| 2,048 | in memory | 1 | 6.56 | 1427 |
| 1,024 | in files | 1 | 4.78 | 1160 |
| 2,048 | in files | 1 | 6.03 | 1423 |

- With both, the peak at pieces of 1,024 falls from 6.77 to 4.78 GB.
- With the cache bounded, long pieces cost much less: the peak at 2,048 falls from 9.38 to 6.56 GB, below the unbounded 1,024 (6.77 GB), at 1427 against 1232 tokens/s.

### 3. The probe in the single-request example, M6 32 GB

![Peaks of the 18 settings of piece length, MLX cache limit and table placement on an M6 32 GB, against the 6 GB line](../../../assets/LN-0021/fig1-m6-grid-en.svg)

The same source and the same prompt, measured again on an M6 32 GB. The decoding step is measured at 20,000 tokens of context with the prediction head on.

| Piece | Cache limit | Peak GB, table in memory | Peak GB, table in files | Prompt tokens/s, table in memory | Prompt tokens/s, table in files | Decoding step ms, table in memory | Decoding step ms, table in files |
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

- 16 of the 18 cells are within 6 GB, with decoding steps of 33.3–35.4 ms, 28–30 steps a second. The two cells over are pieces of 2,048 with an unbounded cache (7.45 and 7.99 GB).
- With nothing changed (1,024, cache unbounded, table in memory) the peak is 5.82 GB, 0.18 GB under 6 GB.
- The table in files is 0.53–0.58 GB lower across the cells (after loading, 3.129 → 2.589 GB, 0.54 GB lower); prompt reading is 0.7–1.5% slower and the decoding step 0.3–0.5 ms longer.
- Bounding the cache: at pieces of 1,024, the peak goes 5.82 → 5.08 → 4.85 GB with prompt reading 6% and 11% slower; at 2,048, 7.99 → 5.83 → 5.61 GB with prompt reading 5% and 10% slower.
- The cell with pieces of 2,048, 256 MB and the table in files is 5.25 GB at 985 tokens/s: 0.57 GB lower at the peak and 6% faster at reading the prompt than with nothing changed. The same request as the first thing the process computes (no warm-up), 3 runs: 5.27 [5.23–5.35] GB, 964 [947–972] tokens/s. With the pages of the experts' files dropped from the file cache first (0 of 10,240 experts left in it; 16.2 GB read from the disk during the prompt): 5.30 [5.27–5.33] GB, 903 [897–907] tokens/s, decoding step 34.9 ms.
- Expert limits of 2, 3 and 4 GiB and no limit, 3 runs each, 12 runs: 0 pages swapped out in every run, swap in use 749.56 MB before and after, and the process footprint does not depend on the limit.
- Against the M3 Ultra (1,024, cache unbounded, table in memory): the peak is 0.95 GB lower (5.82 against 6.77), prompt reading 930 against 1,227 tokens/s, the decoding step 35 against 26 ms.

### 4. Built as options and measured again in the server

![The server's four combinations on an M3 Ultra 256 GB: peak process footprint and prompt reading speed](../../../assets/LN-0021/fig2-serve-combos-en.svg)

After the probe, three changes went into MLX RT:

- [`prompt_mlx_cache`](https://github.com/Keith-CY/mlx-rt/pull/173): before a step that reads prompt tokens, MLX's cache limit is set to the given value (unless it is lower already) and put back when the step has run; steps that only decode are not affected. The server's flag is `--prompt-mlx-cache <GiB>|0|off`.
- [`embedding_in_files`](https://github.com/Keith-CY/mlx-rt/pull/177): the input embedding table is read by row from the checkpoint's files. The model's fingerprint is unchanged, so the prefix cache is usable across the two. The server's flag is `--embedding-in-files on`. It cannot be combined with a draft model, which reads the table in memory.
- [The server can leave the experts in files](https://github.com/Keith-CY/mlx-rt/pull/175): `--experts-dir`, `--experts-limit`.

Everything below is from the example server: a server started for each run, one cold request of 20,000 tokens, 256 tokens out at temperature 0; on the M3 Ultra with fixed pieces of 1,024 and `--memory-budget 21.3`. Brackets give the lowest and highest of 3 runs.

The four combinations with experts in files under 4 GiB (M3 Ultra 256 GB):

| Options | Peak GB | Prompt tokens/s | Decoding tokens/s |
|---|---:|---:|---:|
| neither | 8.02 [8.01..8.03] | 1197 [1001..1202] | 60.1 [37.4..60.1] |
| `--prompt-mlx-cache 0.0625` only | 6.72 [6.72..6.72] | 1089 [789..1103] | 55.8 [51.3..60.8] |
| `--embedding-in-files on` only | 7.40 [7.39..7.40] | 1187 [1104..1196] | 59.4 [58.3..59.9] |
| both | 6.18 [6.17..6.19] | 901 [863..1096] | 59.4 [57.9..59.4] |

- Bounding the cache saves 1.30 GB, the table in files 0.62 GB, both together 1.84 GB.
- Median prompt speed: 9% slower with the cache bounded, 25% slower with both; the ranges of those two cells over 3 runs are 789–1103 and 863–1096 tokens/s.
- The server peaks higher than the single-request example (8.02 against 6.77 GB with neither): it keeps snapshots in its prefix cache (10 of 66 MB), and a step with snapshots inside the piece takes more memory than one without (section 6).

The same server on the M6 32 GB, with default pieces and memory budget (pieces by time, budget 25.0 GiB), alternating between the two settings:

| Options | At rest GB | Peak GB | Prompt tokens/s | Decoding tokens/s |
|---|---:|---:|---:|---:|
| neither | 4.06 | 7.80 [7.79..7.99] | 888 [794..930] | 45.6 [45.5..48.3] |
| `--prompt-mlx-cache 0.0625 --embedding-in-files on` | 3.52 | 5.87 [5.81..5.88] | 764 [717..779] | 45.8 [33.6..48.5] |

- The peak is 1.93 GB lower and within 6 GB in all 3 runs; prompt reading is 14% slower and decoding speed is unchanged.
- This pair used pieces chosen by time, which split the prompt into 23–29 pieces from run to run, so the answers differ in every run on both sides; answers are compared in section 5, at fixed piece lengths.

Values of `--prompt-mlx-cache`, experts in memory (M3 Ultra 256 GB):

| `--prompt-mlx-cache` | Peak over rest, GB | Prompt tokens/s | Decoding tokens/s |
|---|---:|---:|---:|
| off (default) | 3.76 [3.75..3.76] | 2008 [1760..2014] | 132.8 [128.4..132.9] |
| 0.25 | 3.03 [3.01..3.18] | 1968 [1965..1969] | 132.2 [132.1..132.6] |
| 0.0625 | 3.07 [3.03..3.07] | 2000 [1998..2010] | 132.5 [132.5..132.6] |
| 0 | 2.93 [2.89..2.94] | 1994 [1991..1996] | 132.0 [131.6..132.4] |

- With experts in memory a 64 MiB bound saves 0.69 GB, at 2008 against 2000 tokens/s for the prompt and 132.8 against 132.5 tokens/s decoding.
- The bound applies only during the steps that read prompts, so even 0 leaves decoding alone (132.0 tokens/s); in the probe, a limit of 0 throughout added 10 ms to the decoding step.
- The option is not specific to Qwen4: Qwen3.5-9B at 4 bits reading 8,000 tokens goes from 2.73 to 2.61 GB of peak over rest, at 1159 against 1155 tokens/s.

The table in files, with experts in memory and in files (M3 Ultra 256 GB):

| Experts | Table | At rest GB | Peak GB | Prompt tokens/s | Decoding tokens/s |
|---|---|---:|---:|---:|---:|
| in memory | in memory | 18.16 | 21.92 [21.90..21.92] | 1977 [1953..2002] | 127.8 [93.8..127.8] |
| in memory | in files | 17.62 | 21.37 [21.37..21.38] | 1986 [1982..1989] | 124.5 [88.0..126.0] |
| in files, limit 4 GiB | in memory | 4.06 | 8.03 [8.02..8.03] | 1135 [1008..1150] | 49.8 [23.1..56.2] |
| in files, limit 4 GiB | in files | 3.52 | 7.38 [7.38..7.39] | 1133 [1002..1171] | 55.1 [50.4..58.9] |

- 0.54 GB less at rest and 0.55–0.65 GB less at the peak, at the same prompt speed.
- With experts in memory a decoded token takes 0.21 ms more (7.82 → 8.03 ms, +2.7%). The cost exists only with the prediction head on: the token the head picks has to be read back to the host before its row can be fetched from the files. With the head off, decoding is 40.4 against 40.5 tokens/s.
- The load estimate follows: with the table in files the estimate is 0.018% from what MLX holds once loaded, and 0.103% with the experts in files as well; every way of loading holds exactly 540,344,320 bytes less.

### 5. Do the answers change

- **The cache bound does not change the answers.** In the probe, the 64 tokens and the checksum of the logits after the prompt are identical under every limit at a given piece length. In the server, Qwen4's 256 streamed pieces are identical across the settings (18 runs on the first prompt, 2 with and 2 without on the second); Qwen3.5's are identical on two 8,000-token prompts.
- **The table in files does not change the answers.** In the probe the tokens and the logits checksum equal those of the table in memory at every piece length (3 runs each on the M3 Ultra; on the M6, 6 runs at 512, 13 at 1,024 and 20 at 2,048). In the server the 256 pieces are identical in every pair, including on a second 20,000-token prompt and with the prediction head off. MLX RT's tests compare the scores of the two bit for bit.
- **The piece length changes the answers.** Runs at one piece length repeat exactly; between piece lengths the 64 output tokens differ.
- **Experts in files and experts in memory give different answers.** The two are computed by different kernels.

### 6. Predicting the peak before the read

![Predicted and measured peaks of the 6 cells at 20,000 tokens](../../../assets/LN-0021/fig3-predicted-vs-measured-en.svg)

The parts of section 1 add up to a prediction. The formula was first checked against the probe's numbers (pieces of 1,024, single-request example):

| Cache limit | Prompt, tokens | Measured peak GB | Formula GB |
|---|---:|---:|---:|
| 64 MB | 5,000 | 4.909 | 4.736 |
| 64 MB | 10,000 | 5.106 | 4.874 |
| 64 MB | 20,000 | 5.327 | 5.149 |
| none | 5,000 | 6.318 | 5.756 |
| none | 10,000 | 6.531 | 5.915 |
| none | 20,000 | 6.766 | 6.233 |
| none | 80,000 | 8.444 | 8.132 |

- The formula is 3.4–4.5% under in the three cells with the cache bounded and 3.7–9.4% under in the four without.
- What a step takes varies around the fitted line by −0.26 to +0.58 GB depending on the content. With the worst case of 1.32 MB per token of the piece in place of 0.98 MB, the three bounded cells become −1.8% to +3.2%.

It was then [built as a library module](https://github.com/Keith-CY/mlx-rt/pull/186) (`mlx_rt_models::fit`). `ReadNeeds::peak` gives the peak by part:

- the weights the process holds, from [the estimate made from the files' headers before loading](https://github.com/Keith-CY/mlx-rt/pull/168): what is in memory, plus the row caches of tables read by row; not the pages of experts left in files;
- the KV pools (growing by a quarter at a time from the blocks they start with) and the snapshots of state the options keep, from the model's layers;
- what a step takes while it runs, with the measured coefficients above (`qwen4::STEP_NEED`);
- MLX's free buffers during the step: the `prompt_mlx_cache` bound if set, otherwise taken as equal to what the step takes;
- a constant for the process, 0.35 GB.

Validation in the server, 22 cells, each one cold request to a server started for it (experts in files under 4 GiB, prediction head on, fixed pieces, 256 tokens out; the peak of a cell repeats within 0.01 GB). "Both" is `--prompt-mlx-cache 0.0625 --embedding-in-files on`; "with the server's margin" is what the server prints at its start, with 10% added to the step.

| Options | Prompt | Piece | Measured peak GB | Predicted | Error | With the server's margin | Error |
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

- The library's prediction: 2.5% under to 13.8% over; 5 of the 22 cells are under, by 0.1–2.5%.
- With the server's margin: 0.6–17.5% over, none under.
- It is furthest over in the cells without snapshots inside the prompt. The step's coefficients were fitted on the steps of the single-request example and give 1.15 GB for a piece of 1,024 at 20,000 tokens; the same step in the server measured 0.84 GB without snapshots inside the piece and 1.28–1.33 GB with them.
- The weights, the KV pools and the snapshots are computed from shapes; what a step takes cannot be derived from shapes and needs a set of measured coefficients per architecture. Only Qwen4 has them today, and the server stops with an error when the two flags are given for another architecture.

### 7. Choosing the piece length from a memory limit

A prediction can be turned around: given a memory limit, choose the longest piece predicted to fit. The example server's flags are `--fit-prompt-tokens <n> --fit-memory <GiB>`: at its start it chooses the piece for a prompt of `n` tokens and prints the prediction by part and the piece it chose; if not even pieces of 128 tokens fit, it does not start.

20,000 tokens, pieces of at most 2,048, 3 runs each, alternating (M3 Ultra 256 GB):

| Options | `--fit-memory` | Piece chosen | Predicted GB | Peak GB | Prompt tokens/s | Decoding tokens/s |
|---|---|---:|---:|---:|---:|---:|
| both | 5.5 GiB (5.91 GB) | 512 | 5.90 | 5.66 [5.66..5.67] | 819 [740..824] | 58.2 [57.8..58.3] |
| both | not given | 2,048 | — | 7.33 [7.33..7.33] | 1375 [1373..1377] | 59.6 [59.3..59.7] |
| neither | 7 GiB (7.52 GB) | 704 | 7.50 | 7.46 [7.45..7.46] | 1062 [1061..1064] | 59.1 [58.8..59.2] |
| neither | not given | 2,048 | — | 10.08 [10.06..10.10] | 1422 [1421..1423] | 60.4 [60.3..60.4] |

- Both stay within the limit, 1.67 and 2.62 GB below the peak without the flags.
- The cost is in prompt reading: 40% and 25% slower; decoding is 2% slower.
- At 5.5 GiB the prediction is 5.90 GB and the measurement 5.66 GB, a margin of 0.24 GB.
- Answers: identical from run to run in each row. The tokens with the server's chosen 512 equal those with 512 set by hand (`--alone-step-tokens 512 --step-tokens 512`); without the flags they equal those of the 2,048 cells in the table of the previous section.
- The first version bounded only the pieces of a prompt read alone. A request's first piece has the length of the steps read beside other requests (2,048), and that run peaked at 6.05 GB, over the 5.91 GB limit. With the chosen piece bounding both, the peak is 5.66 GB. Looking only at the pieces read alone does not show this; it was seen when a measured run went over the line.

Set beside the first two options: bounding the cache and leaving the table in files cost little speed and suit being left on; choosing the piece from memory is paid for in prompt speed, and what it buys is that a longer prompt still stays under the line and a request that cannot fit is known before it is read.

## Method

- **Model**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp), prediction head on. Except in rows marked "experts in memory", the experts are left in files and mapped under a 4 GiB limit. The Qwen3.5-9B used for comparison is the 4-bit quantization.
- **Machines**: M3 Ultra 256 GB; M6 32 GB, macOS 27.0.1.
- **Runtime**: [MLX RT](https://github.com/Keith-CY/mlx-rt), a Rust runtime built on [MLX](https://github.com/ml-explore/mlx). The probe ran on a branch with measurement switches added; the final numbers are from the code with the three changes merged. The executable run on the M6 was built for macOS 26.2.
- **Prompts**: 20,000 synthetic token ids (Chinese prose and code), sent as token ids; the second prompt was generated with another seed. The validation of the prediction also uses 5,000 and 10,000 tokens, and the probe 80,000.
- **Peak**: the lifetime maximum of the process footprint (`phys_footprint`, `ri_lifetime_max_phys_footprint`), in decimal GB. "At rest" is the footprint after loading, before any request.
- **Probe**: the single-request example, 64 tokens out after the prompt, MLX's cache given back after each piece. On the M3 Ultra 3 runs each, 2 each for the cache-limit set, and single runs where marked 1. On the M6, cells run 3 times give the median.
- **Server**: the example server, a new process for each run, one cold request to `/v1/completions`, 256 tokens out at temperature 0, bound to the loopback address only. On the M3 Ultra with fixed pieces of 1,024 (`--step-tokens 1024 --alone-step-tokens 1024`) and `--memory-budget 21.3`; on the M6 with default pieces and budget. Median of 3 runs, the settings alternating.
- **Validation of the prediction**: one run for each of the 22 cells; 3 runs each for the table of chosen pieces.
- **Comparing answers**: the probe compares the 64 output tokens and the checksum of the logits after the prompt; the server compares the 256 streamed pieces, one token a piece.
- **What a step takes**: MLX's peak less what it holds, fitted on the 1,432 pieces recorded across the probe's runs.

## Reproduce

The data is in [`data/LN-0021/`](../../../data/LN-0021/); its `README.md` describes each file.

Download the model and build the example server:

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recursive https://github.com/Keith-CY/mlx-rt
cd mlx-rt
cargo build --release -p serve
```

Start a server. `/usr/bin/time -l` prints `peak memory footprint` when the process exits, which is the peak of this note. The experts' files are written into `--experts-dir` at the first start; do not count that run, stop it and start again:

```bash
/usr/bin/time -l ./target/release/mlx-rt-serve --model ../model --port 8080 \
  --experts-dir ../experts --experts-limit 4 --memory-budget 21.3 \
  --step-tokens 1024 --alone-step-tokens 1024 \
  --prompt-mlx-cache 0.0625 --embedding-in-files on
```

Dropping one or both flags of the last line gives the other three of the four combinations.

In another terminal, make a 20,000-token prompt and send it. `/tokenize` turns text into token ids, and the `prompt` of `/v1/completions` may be a list of token ids; `long.txt` is any text that is long enough:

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

When the request is answered, press Ctrl-C in the server's terminal and read `peak memory footprint` (bytes; divided by 10 to the 9th it is the GB of this note). Start a new server for every measurement.

To let the server choose the piece length:

```bash
/usr/bin/time -l ./target/release/mlx-rt-serve --model ../model --port 8080 \
  --experts-dir ../experts --experts-limit 4 --memory-budget 21.3 \
  --step-tokens 2048 --alone-step-tokens 2048 \
  --prompt-mlx-cache 0.0625 --embedding-in-files on \
  --fit-prompt-tokens 20000 --fit-memory 5.5
```

At its start it prints the predicted peak and the piece it chose on standard error. The 22 cells of section 6 were measured without the last two flags, with the two `--*step-tokens` flags at 512, 1,024 and 2,048 and prompts of 5,000, 10,000 and 20,000 tokens; the cells without snapshots add `--snapshot-every off`.

## Limitations

- Both options together in the server were measured in one set of 3 runs on the M6 32 GB.
- Answers at fixed piece lengths were compared in the server on the M3 Ultra and in the probe on both machines; the server on the M6 used pieces chosen by time, and no answer comparison was made there.
- On the M3 Ultra the probe's cache-limit set has 2 runs each, and the four cells with a 64 MB limit at pieces of 512 and 2,048 or with the table in files have 1 run each; in the M6 probe 6 cells were run 3 times and the rest once.
- On the M3 Ultra, other builds were running while the table-in-files table was measured, and its decoding rates spread widely; prompt speeds in the four-combination table spread widely too.
- The step's coefficients in the prediction were measured on the M3 Ultra and on Qwen4-35B-A3B only, and the 22 cells were validated on the M3 Ultra only. Qwen3.5 and Gemma 4 have no coefficients.
- Every number is for a single request; the peak with several requests reading prompts at once was not measured.

## Changelog

- 2026-12-28: first published.
- 2026-12-28: the subtitle's "answers unchanged" now carries its condition, a fixed piece length; the saving from the table in files reads 0.53–0.58 GB (0.54 GB of the footprint after loading) instead of "0.54 GB in every cell"; the conclusions state that the peak is the process footprint, without the mapped pages of the expert files.
