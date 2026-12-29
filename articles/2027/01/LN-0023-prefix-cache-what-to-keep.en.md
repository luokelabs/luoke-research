---
id: LN-0023
title: "With a prefix cache on, why are 8 concurrent requests slower?"
subtitle: "28.52 s concurrently vs 8.03 s one by one; 7.43 s once later requests wait for the first. Also: what a 512 MB cache keeps, and restarts. M3 Ultra 256 GB"
date: 2027-01-03
updated: 2027-01-03
type: 测量
category: model-engineering
confidence: 初步
topics: [Memory and caching, Concurrency, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp, Qwen3.5-9B-4bit]
hardware: [M3 Ultra 256 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/luokelabs/luoke-engine
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/185
  - https://github.com/Keith-CY/mlx-rt/pull/187
  - https://github.com/Keith-CY/mlx-rt/pull/188
supersedes: []
datasets: []
cover: ../../../assets/LN-0023/cover.svg
lang: en
summary: "Eight requests start with the same 8,000-token document. On an M3 Ultra 256 GB, Luoke Engine running Qwen4-35B-A3B with the prefix cache on answers them in 8.03 s one by one and 28.52 s concurrently. Once later requests wait for the first to prefill the shared part, concurrent takes 7.43 s and unrelated requests keep their time to first token. A 512 MB cache without the disk tier goes from 21.4% to 33.6% of prompt tokens reused; with the disk tier it is 89.6%."
---

> An engineering note from Luoke Labs.

Send [Luoke Engine](https://github.com/luokelabs/luoke-engine) 8 requests that each start with the same 8,000-token document, followed by 40 tokens of their own. One by one, all 8 are answered in 8.03 s. Sent concurrently, they take 28.52 s. The prefix cache is on the whole time.

The reason: a prefix cache can only serve what has already been prefilled. When the 8 arrive together, the first has prefilled just the first 1,024 tokens of the document when the other 7 pick up behind it, and each of them prefills the remaining 7,016 tokens itself. With later requests waiting for the first to finish the shared part (the change is in the underlying runtime, MLX RT: [#188](https://github.com/Keith-CY/mlx-rt/pull/188)), concurrent takes 7.43 s, less than one by one.

This note covers that first, then two more things about the same cache: what it keeps when it has only 512 MB, and how long a prefix takes to come back from disk after the engine restarts.

## Conclusions

- **A prefix cache cannot help concurrent requests while the prefix is still being prefilled; once later requests wait for the first to finish the shared part, concurrent beats one by one.** For 8 requests sharing an 8,000-token start: 8.03 s one by one; concurrently, 28.52 s before the change (3.6x, with 57,152–58,176 prompt tokens prefilled) and 7.43 s after (14,144 tokens). Two unrelated requests sent alongside had a time to first token (TTFT) of 0.97 and 1.94 s before, 0.95 and 1.90 s after.
- **With a 512 MB cache and no disk tier, evicting mid-prompt snapshots first raises reuse from 21.4% to 33.6%; with the disk tier on (the engine default) it is 89.6% before and after.** Over 48 requests from 6 interleaved 8-turn conversations, total time without the disk tier drops from 92.66 s to 82.52 s; with the disk tier it is 25.34–25.42 s, 0.13–0.28 s more than with an 8 GiB cache (25.12–25.21 s).
- **After an engine restart, a 16,384-token prefix restored from disk gives the first request a TTFT of 0.359 s; a cold prefill takes 8.0 s.** Before the checksum used when reading the files was replaced it was 0.547 s; outputs are identical before and after.

## Data

Terms: Luoke Engine prefills a prompt in fixed **chunks** of 1,024 tokens and stores what it has prefilled in **blocks** of 32 tokens. Models with per-sequence state, such as Qwen4 and Qwen3.5, also need a **snapshot** of that state to resume from a position: the engine keeps one at the end of every chunk (every 1,024 tokens) and at message boundaries. A **cold prefix** is a start that several requests share and the cache does not hold yet. **Reuse** is the share of a request's prompt tokens resumed from the cache instead of prefilled again (`cached_tokens` in the response). The **disk tier** writes blocks and snapshots evicted from memory to files and reads them back when needed; the engine defaults to a 512 MB prefix cache with the disk tier on.

"Before" and "after" are the same Luoke Engine code with only the runtime underneath pinned to the commit before and after the change was merged; "today" is the engine's current main branch. Unless noted, sections 1 to 3 use a 16,384 MB prefix cache and no disk tier (`--prefix-cache-mb 16384 --prefix-disk-mb 0`), and times are the median [range] of 3 runs, in seconds.

### 1. The symptom: concurrent is slower than one by one

![8 requests sharing a cold 8,000-token prefix: wall time one by one, concurrently before the change and concurrently after it, and the prompt tokens the model prefilled](../../../assets/LN-0023/fig1-together-vs-one-by-one-en.svg)

Qwen4-35B-A3B with its multi-token prediction (MTP) head on. A cold prefix of 8,000 tokens shared by 8 or 4 requests, each with 40 tokens of its own, document and question in one user message, 16 output tokens. Wall time runs from sending the first request to receiving the last response; "prefilled" is the number of prompt tokens the model prefilled for the group.

| Case | Wall, before | Wall, after | Wall, today | Prefilled, before | Prefilled, after | Prefilled, today |
|---|---:|---:|---:|---:|---:|---:|
| 8,000 × 8 concurrent | 28.52 [28.50..28.98] | 7.43 [7.41..7.43] | 7.41 [7.38..7.41] | 57,152–58,176 | 14,144 | 14,144 |
| 8,000 × 8 one by one | 8.03 [8.02..9.41] | 8.04 [7.99..8.07] | 8.04 [8.03..8.05] | 14,144 | 14,144 | 14,144 |
| 8,000 × 4 concurrent | 14.56 [14.51..14.57] | 5.42 [5.41..5.45] | 5.40 [5.40..5.44] | 29,088 | 10,656 | 10,656 |
| 8,000 × 4 one by one | 5.71 [5.70..5.71] | 5.71 [5.71..5.71] | 5.69 [5.68..5.72] | 10,656 | 10,656 | 10,656 |
| 4 requests of 8,040 sharing nothing, concurrent | 15.88 [15.87..16.38] | 15.87 [15.87..16.41] | 15.96 [15.94..16.83] | 32,160 | 32,160 | 32,160 |

- Before the change, concurrent took 3.6x (8 requests) and 2.5x (4 requests) as long as one by one. Four requests sharing 8,000 tokens took 14.56 s concurrently, four sharing nothing 15.88 s: the shared prefix saved 1.32 s.
- One by one, the first request prefills all 8,040 tokens and each later one resumes at 7,168 (the end of the 7th chunk) and prefills 872: 8,040 + 7 × 872 = 14,144.
- Concurrently before the change, each later request resumed only 1,024 tokens (the snapshot left when the first request finished its first chunk) and prefilled 7,016 itself: 8,040 + 7 × 7,016 = 57,152. In one run only 6 of the 8 resumed, for 58,176.
- The change ([#188](https://github.com/Keith-CY/mlx-rt/pull/188), on by default) makes a queued request whose prompt starts like a prompt that a running request is still prefilling wait for that request to finish the shared part, then admits it to resume from the cache; while it waits it takes no running slot. After the change, concurrent prefills exactly as many tokens as one by one (14,144 and 10,656) and takes 74% (8 requests) and 63% (4 requests) less time.
- For 8,000 × 8 concurrent, median TTFT drops from 16.14 [16.12..16.59] s to 5.83 [5.81..5.83] s (today 5.80).
- After the change, concurrent is faster than one by one (7.43 vs 8.04 s): the 872 tokens of each of the 7 later requests are prefilled side by side.
- For the one-by-one rows and the row sharing nothing, the ranges of the three builds overlap.
- With the engine's default settings (512 MB, disk tier on), 8,000 × 8 concurrent goes from 28.43 [28.42..28.44] s to 7.39 [7.39..7.41] s (today 7.39); one by one is 8.02, 8.01 and 8.04 s.

### 2. Why a short prefix shows no difference

The same procedure with a cold prefix of 2,000 tokens:

| Case | Wall, before | Wall, after | Wall, today | Prefilled, before | Prefilled, after | Prefilled, today |
|---|---:|---:|---:|---:|---:|---:|
| 2,000 × 8 concurrent | 5.29 [4.77..5.75] | 4.80 [4.77..4.83] | 4.85 [4.80..4.94] | 9,152–11,200 | 9,152 | 9,152 |
| 2,000 × 8 one by one | 5.33 [5.31..5.40] | 5.31 [5.30..5.32] | 5.31 [5.31..5.59] | 9,152 | 9,152 | 9,152 |
| 2,000 × 4 concurrent | 2.64 [2.62..2.65] | 2.63 [2.63..2.65] | 2.63 [2.62..2.64] | 5,088 | 5,088 | 5,088 |
| 2,000 × 4 one by one | 2.92 [2.91..2.93] | 2.92 [2.90..2.93] | 2.92 [2.90..2.92] | 5,088 | 5,088 | 5,088 |

- A 2,000-token prefix has a single place to resume from: 1,024. The next snapshot is at 2,048, past the shared part. Before the change later requests already resumed at 1,024, and after waiting they can still only resume there, so both prefill 2,040 + 3 × 1,016 = 5,088 tokens (2,040 + 7 × 1,016 = 9,152 for 8 requests).
- 4 requests: 2.64 vs 2.63 s, overlapping ranges. 8 requests: before the change, in 2 of the 3 runs not all 8 resumed (up to 11,200 tokens and 5.75 s); after it all 3 runs prefilled 9,152 tokens in 4.77–4.83 s. The two ranges overlap.
- So the gain from this change depends on how many snapshots fall inside the shared part: with 8,000 tokens a later request resumes 6 chunks further (1,024 → 7,168), with 2,000 tokens none.

### 3. Unrelated requests, a second model, and the document as the system message

![8 requests sharing a cold prefix alongside 2 that share nothing: when the last of the 8 was answered, and the time to first token of the other 2](../../../assets/LN-0023/fig2-beside-others-en.svg)

**Unrelated requests.** 8 requests share a cold 8,000-token prefix; 2 more of 2,000 tokens each share nothing with anyone; all 10 are sent at once. Qwen4:

| | Before | After | Today |
|---|---:|---:|---:|
| Last of the 8 answered | 28.04 [27.98..28.51] | 9.51 [9.51..9.52] | 9.51 [9.50..9.56] |
| TTFT of the other 2 | 0.97, 1.94 | 0.95, 1.90 | 0.95, 1.90 |
| Other 2 fully answered | 4.52–6.20 | 4.41–6.78 | 4.39–6.80 |

Requests waiting for a prefix take no running slot, and the TTFT of the other 2 is no later (0.97 and 1.94 s vs 0.95 and 1.90 s); their full responses arrive in 4.52–6.20 s vs 4.41–6.78 s.

**A second model.** Qwen3.5-9B quantized to 4 bits, same cases, 2 runs each, both shown:

| Case | Before | After | Today |
|---|---:|---:|---:|
| 8,000 × 8 concurrent | 52.78 / 51.85 | 13.04 / 13.05 | 13.03 / 13.04 |
| 8,000 × 8 one by one | 13.61 / 13.61 | 13.61 / 13.61 | 13.59 / 13.61 |
| 8,000 × 4 concurrent | 26.27 / 26.29 | 9.60 / 9.62 | 9.61 / 9.61 |
| 2,000 × 8 concurrent | 10.88 / 10.89 | 8.14 / 8.14 | 8.13 / 8.13 |
| 2,000 × 4 concurrent | 7.33 / 7.29 | 4.56 / 4.56 | 4.55 / 4.55 |
| 4 sharing nothing, concurrent | 28.91 / 28.91 | 28.92 / 28.92 | 28.93 / 28.94 |
| 8 sharing 8,000 beside 2 others: last of the 8 | 49.12 / 49.11 | 16.91 / 16.95 | 16.93 / 16.94 |
| TTFT of the other 2 | 1.66, 3.42 / 1.66, 3.42 | 2.50, 4.26 / 1.66, 3.42 | 1.66, 3.41 / 1.66, 3.42 |

- For 8,000 × 8, concurrent took 3.8–3.9x as long as one by one before the change and is 0.56–0.57 s faster than one by one after it, as with Qwen4. The token counts match too: 58,176 / 57,152 prefilled before, 14,144 after.
- A short prefix does make a difference on this model: for 2,000 × 4, all 4 requests prefilled from the start before the change (8,160 tokens, 7.33 / 7.29 s) and prefill 5,088 tokens in 4.56 s after it; for 2,000 × 8 it is 12,224 vs 9,152 tokens.
- TTFT of the 2 unrelated requests: of the two runs after the change, one gave 1.66 and 3.42 s, as before the change, and the other 2.50 and 4.26 s, 0.84 s later; today's engine gave 1.66 and 3.41–3.42 s in both runs.
- With the engine's default settings, 8,000 × 8 concurrent, 1 run each: 51.85 s vs 13.07 s (today 13.07).

**The document as the system message.** The same document and questions, with the document as a system message of its own and the question as the user message. Qwen4:

| Case | Wall, before | Wall, after | Wall, today | Prefilled, before | Prefilled, after | Prefilled, today |
|---|---:|---:|---:|---:|---:|---:|
| 8,000 × 8 concurrent | 28.87 [28.79..28.87] | 4.62 [4.60..4.62] | 4.63 [4.63..4.63] | 57,184 | 8,576 | 8,576 |
| 8,000 × 8 one by one | 5.60 [5.59..5.61] | 5.58 [5.56..5.60] | 5.59 [5.56..5.60] | 8,576 | 8,576 | 8,576 |
| 8,000 × 4 concurrent | 14.70 [14.68..14.71] | 4.27 [4.27..4.27] | 4.28 [4.27..4.28] | 29,104 | 8,272 | 8,272 |
| 2,000 × 8 concurrent | 4.92 [4.92..5.39] | 1.76 [1.76..1.76] | 1.74 [1.74..1.75] | 9,184–10,208 | 2,464 | 2,464 |
| 2,000 × 4 concurrent | 2.72 [2.71..2.73] | 1.38 [1.38..1.38] | 1.38 [1.38..1.41] | 5,104 | 2,224 | 2,224 |

- The engine keeps a snapshot where the system message ends, and later requests resume there (7,968 and 1,984, rounded to a block), prefilling only 76 or 60 tokens each: 8,044 + 7 × 76 = 8,576, and 2,044 + 3 × 60 = 2,224.
- 8,000 × 8 concurrent takes 4.62 s after the change, against 7.43 s with the document inside the user message.
- With this layout a short prefix gains as well (2,000 × 4: 2.72 → 1.38 s): 1,024 is no longer the only place to resume from.
- Before the change, concurrent is as slow as with the document in the user message (28.87 vs 28.52 s): the system message has not been prefilled yet, so its snapshot does not exist.

**Outputs.** One by one, every output of every run is identical to the one before the change (72 for Qwen4 over four cases and 3 runs, 16 for Qwen3.5 over 2 runs of 8,000 × 8). Concurrent requests are computed in the same step as other requests, and their output depends on which requests share the step: for the 4 requests sharing nothing, which this change does not touch, only 1 output per run matches the one before the change; for 8,000 × 8 concurrent, 0–1 per run match.

### 4. What a 512 MB cache keeps

![Share of prompt tokens resumed from a 512 MB prefix cache over 48 multi-turn requests, and total time: no disk tier before, no disk tier after, disk tier on](../../../assets/LN-0023/fig3-reuse-512mb-en.svg)

In a multi-turn conversation the next turn resumes from the snapshot at the end of the previous one. The engine also keeps a mid-prompt snapshot every 1,024 tokens while it prefills; in a small cache those pushed out the snapshots at the ends of the conversations. The change ([#187](https://github.com/Keith-CY/mlx-rt/pull/187)) marks mid-prompt snapshots: once a later snapshot of the same prompt exists, they are evicted first when memory is needed, ahead of any cached block and of the snapshot at the end of any prompt.

6 conversations of 8 turns each, interleaved, one request at a time: 48 requests, 191,636 prompt tokens. Qwen4. Total time is the median [range] of 3 runs (1 run each for the row with the cache off).

| Prefix cache | Reuse, before | Reuse, after | Reuse, today | Total s, before | Total s, after | Total s, today |
|---|---:|---:|---:|---:|---:|---:|
| 512 MB, no disk tier | 21.4% | 33.6% | 33.6% | 92.66 [92.58..92.83] | 82.52 [82.46..82.55] | 82.32 [81.98..82.53] |
| 512 MB, disk tier on (engine default) | 89.6% | 89.6% | 89.6% | 25.42 [25.39..25.48] | 25.34 [25.29..25.45] | 25.40 [25.38..25.47] |
| 8 GiB, no disk tier | 89.6% | 89.6% | 89.6% | 25.21 [25.01..25.22] | 25.21 [25.11..25.23] | 25.12 [25.06..25.25] |
| Off (0) | 0.0% | 0.0% | 0.0% | 110.48 | 110.58 | 110.58 |

- 512 MB without the disk tier: reuse rises by 12.2 points, the 48 requests take 10.14 s less (11%), and summed TTFT drops from 81.16 s to 71.00 s.
- With the disk tier on, blocks and snapshots evicted from memory are written to files and read back when needed; reuse is 89.6% before and after, the same as with 8 GiB all in memory, and the total-time ranges overlap. After the engine stops there are 668 files, 4.87 GB, on disk.
- The disk tier is 0.13–0.28 s slower than 8 GiB all in memory (over all 48 requests).
- With the new eviction order, 512 MB without the disk tier still reaches only 33.6%, 56 points short of 89.6%; under the engine's default settings the disk tier covers that gap.
- In every run above, all 48 outputs (1,507 tokens in total) are identical to those before the change and to those with the cache off.

### 5. Restoring a prefix from disk after a restart

![A 16,384-token prefix: TTFT for a cold prefill and for a restore from disk after a restart, and the restore before and after the change](../../../assets/LN-0023/fig4-restore-from-disk-en.svg)

By default the engine keeps the prefix cache on disk as well: blocks and snapshots are written to `<base-path>/prefix-cache/` when they are evicted from memory, when a model is unloaded and when the engine stops; started again on the same directory, a request with the same start resumes from the files. A checksum is verified as the files are read. The change ([#185](https://github.com/Keith-CY/mlx-rt/pull/185)) replaces SipHash with CRC-32C: the data is split into four lanes, each with its own CRC-32C computed with the processor's instructions, the four running side by side; a file is read 1 MB at a time and each part is checked while it is still in the processor's cache.

Engine default settings (512 MB, disk tier on), Qwen4. The long prefix is a system message of about 16,384 tokens, each time with a different ending of 30 to 40 tokens; the other prompt is about 2,030 tokens. Each is first prefilled cold, then each is asked 4 more times in the same process, alternating; then the engine is stopped and restarted twice, and after each restart the long prefix is asked first and the other prompt second. 8 output tokens. TTFT in seconds, median [range] (count):

| Request | Before | After | Today |
|---|---:|---:|---:|
| Long prefix, cold | 8.017 [7.999..8.026] (3) | 8.005 [8.004..8.045] (3) | 8.006 [7.995..8.028] (3) |
| Long prefix, first request after a restart (16,384 resumed) | 0.547 [0.530..0.569] (6) | 0.359 [0.328..0.377] (6) | 0.355 [0.329..0.389] (6) |
| Long prefix, again in the same process (16,384 resumed) | 0.144 [0.117..0.159] (12) | 0.107 [0.080..0.113] (12) | 0.107 [0.081..0.113] (12) |
| Other prompt, cold | 1.006 [1.005..1.011] (3) | 1.014 [1.014..1.016] (3) | 1.012 [1.009..1.014] (3) |
| Other prompt, after a restart (1,568 resumed) | 0.357 [0.330..0.526] (6) | 0.301 [0.286..0.316] (6) | 0.302 [0.287..0.318] (6) |
| Other prompt, again in the same process (1,568 resumed) | 0.347 [0.274..0.375] (12) | 0.297 [0.275..0.313] (12) | 0.300 [0.275..0.328] (12) |

- For the first request after a restart, with the 16,384-token prefix restored from disk, TTFT drops from 0.547 s to 0.359 s, 0.188 s earlier (34%); a cold prefill takes 8.0 s, 22x the restore.
- Asking the long prefix again in the same process is faster too (0.144 → 0.107 s). The other prompt after a restart goes from 0.357 to 0.301 s; for the same prompt asked again in the same process the two ranges overlap.
- The ranges of the two cold rows overlap across the three builds: the change only touches reading files.
- Every request's output after the change and today is identical to the one before the change (42 per build).

## Method

- **Machine and software**: M3 Ultra 256 GB. Luoke Engine, release build, bound to the loopback address, `--memory-guard-gb 0`. The runtime under the engine is [MLX RT](https://github.com/Keith-CY/mlx-rt), and the three changes in this note are in MLX RT: [#188](https://github.com/Keith-CY/mlx-rt/pull/188) (sections 1 to 3), [#187](https://github.com/Keith-CY/mlx-rt/pull/187) (section 4) and [#185](https://github.com/Keith-CY/mlx-rt/pull/185) (section 5).
- **Before, after, today**: before and after are the same Luoke Engine code with only MLX RT pinned to the commit before and after the change was merged: c002fd6 and 69cc0e2 for #188, e45f78e and c002fd6 for #187, 5edd552 and 0233307 for #185. Today is the engine's current main branch (MLX RT 0.3.5). The builds alternate within every case, in a different order each run.
- **Models**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) (MTP head on) and Qwen3.5-9B quantized to 4 bits.
- **Engine settings**: the chunk size is fixed at 1,024 tokens (the default). The engine runs with exact resume: resuming from the cache and prefilling from the start give the same output. The 48 requests of section 4, and two further synthetic sets (a step-by-step replay of tool-calling conversations, 111 requests, and 100 agent prompts), were compared one by one with the cache off: 0 outputs differ in every build.
- **Sections 1 to 3**: `--prefix-cache-mb 16384 --prefix-disk-mb 0` (one group omits both flags). Every run starts a new engine, loads the model, sends one short unrelated request and then the group. The document is synthetic English words; a whole prompt is exactly 8,040 or 2,040 tokens (8,000 or 2,000 of document and 40 of its own; 8,044 and 2,044 with the document as the system message), temperature 0, thinking off, 16 output tokens. "Concurrent" sends the whole group at once; "one by one" sends each request after the previous response.
- **Section 4**: 6 conversations of 8 turns, interleaved, one request at a time; a shared system text of 1,200 words, 600 words of background per conversation, 120 words per turn; temperature 0, at most 96 output tokens. The assistant turns in the history come from one reference run, so every run sends the same prompts.
- **Section 5**: engine default settings. Every run uses a new `--base-path`, and the stops and restarts use that same directory; each restart follows its stop immediately, so the files are still in the operating system's file cache. 3 runs.
- **What is measured**: wall time from sending the first request to receiving the last response. TTFT is the time from sending a request to the first piece of text in the streamed response. "Prefilled" is `prompt_tokens` minus `cached_tokens`, summed over the requests; reuse is the sum of `cached_tokens` over the sum of `prompt_tokens`.
- **Whether outputs match**: temperature 0; the text of each output is compared with that of the same request in the same run before the change.

## Reproduce

The numbers are in [`data/LN-0023/`](../../../data/LN-0023/); `README.md` there describes the files.

Start the engine (every subdirectory of the model directory that has a `config.json` is a model):

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir models/Qwen4-35B-A3B-oQ3e-mtp

mkdir -p base
printf '{"auth": {"api_key": "%s"}}' "$(openssl rand -hex 16)" > base/settings.json
chmod 600 base/settings.json

# sections 1 to 3
luoke-engine serve --base-path base --model-dir models --host 127.0.0.1 --port 8080 --memory-guard-gb 0 \
    --prefix-cache-mb 16384 --prefix-disk-mb 0
# the four settings of section 4: replace the last line with
#   --prefix-cache-mb 512 --prefix-disk-mb 0      512 MB, no disk tier
#   --prefix-cache-mb 512                         512 MB, disk tier on
#   --prefix-cache-mb 8192 --prefix-disk-mb 0     8 GiB, no disk tier
#   --prefix-cache-mb 0                           off
# section 5: no cache flags; after stopping, start again on the same --base-path
```

Load the model and send 8 requests with the same start at once:

```python
import http.client, json, threading, time

KEY = json.load(open("base/settings.json"))["auth"]["api_key"]
MODEL = "Qwen4-35B-A3B-oQ3e-mtp"

def post(path, body):
    c = http.client.HTTPConnection("127.0.0.1", 8080, timeout=900)
    c.request("POST", path, json.dumps(body), {"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    return json.load(c.getresponse())

post(f"/v1/models/{MODEL}/load", {})
doc = open("document.txt").read()            # a text of about 8,000 tokens
read = []

def ask(i):
    out = post("/v1/chat/completions", {
        "model": MODEL, "temperature": 0, "max_tokens": 16,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "user", "content": f"{doc}\n\nQuestion {i}: summarize part {i}."}]})
    usage = out["usage"]
    read.append(usage["prompt_tokens"] - usage["prompt_tokens_details"]["cached_tokens"])

start = time.time()
threads = [threading.Thread(target=ask, args=(i,)) for i in range(8)]
for t in threads: t.start()
for t in threads: t.join()
print(f"{time.time() - start:.2f} s, read {sum(read)} prompt tokens")
```

For one by one, send the same 8 in a loop. Restart the engine before every case (with a new `--base-path`) so the prefix is cold. For the document as the system message, make `messages` one `system` message (the document) and one `user` message (the question). To compare before and after, build the engine once with its runtime pinned to each of the commits listed under Method.

## Limitations

- **One machine.** Every number comes from an M3 Ultra 256 GB; machines with slower prefill or less memory were not measured.
- **Few runs, and one model for the last two sections.** Qwen4 numbers are medians of 3 runs, Qwen3.5 has 2 runs each, and the row with the cache off has 1 run each; sections 4 and 5 were measured on Qwen4 only.
- **Synthetic prompts, sent at the same instant.** Nothing was measured on real usage traces, nor with requests arriving some time apart.
- **On Qwen3.5 the TTFT of the unrelated requests was 0.84 s later in one run.** It happened in one of the two runs after the change and in neither run of today's engine; with only 2 runs, the cause was not investigated.
- **Restores were measured with the files in the operating system's file cache.** How long a restore takes after a machine reboot, with the files not cached, was not measured.

## Changelog

- 2026-12-28: first draft committed.
- 2026-12-28: states that 512 MB in the text means 0.5 GiB, that is 512 MiB.
- 2026-12-28: shortened the summary and conclusions; English text rewritten with standard terminology.
- 2026-12-29: re-measured on Luoke Engine and updated every number; merged in the former LN-0025.
- 2027-01-03: published.
