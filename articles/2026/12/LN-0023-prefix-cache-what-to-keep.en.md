---
id: LN-0023
title: "Why does a 512 MB prefix cache reuse only 15% of the prompt?"
subtitle: "Mid-prompt snapshots evict the end-of-prompt ones. Evicting them first lifts reuse to 40% and cuts multi-turn time 19–24%, output unchanged. M3 Ultra 256 GB."
date: 2026-12-28
updated: 2026-12-28
type: 测量
category: model-engineering
confidence: 初步
topics: [Memory and caching, Concurrency, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp, Qwen3.5-9B-4bit]
hardware: [M3 Ultra 256 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/163
  - https://github.com/Keith-CY/mlx-rt/pull/185
  - https://github.com/Keith-CY/mlx-rt/pull/187
  - https://github.com/Keith-CY/mlx-rt/pull/188
  - https://github.com/ml-explore/mlx
supersedes: []
datasets: []
cover: ../../../assets/LN-0023/cover.svg
lang: en
summary: "A prefix cache's payoff depends on what it keeps and when requests wait, as well as on its size. On an M3 Ultra 256 GB running the MLX RT example server, a 512 MB cache reused only 15.3% of prompt tokens across 48 multi-turn requests, because mid-prompt snapshots evicted the end-of-prompt ones; evicting mid-prompt snapshots first raised reuse to 40.2% with token-identical output. When 8 concurrent requests share a cold 8,000-token prefix, having the later ones wait for the first cuts wall time from 33.27 s to 6.44 s."
---

> An engineering note from Luoke Labs. A prefix cache keeps the state of prompts that have already been prefilled, so the next request with the same prefix resumes from there. This note answers four questions on [MLX RT](https://github.com/Keith-CY/mlx-rt): does the cache keep what the next request needs, who runs prefill when several requests want the same prefix at once, does a resumed request produce the same output as a full prefill, and how long does a prefix take to restore from disk. Each question maps to one merged change.

## Conclusions

- **A 512 MB (0.5 GiB) cache reuses little because it keeps the wrong snapshots.** Across 48 requests (6 conversations of 8 turns, one request at a time), Qwen4-35B-A3B reused only 15.3% of its prompt tokens, against 88.5% with 8 GiB: mid-prompt snapshots evicted the end-of-prompt snapshots, which are the ones the next turn resumes from. Evicting mid-prompt snapshots first raises reuse to 40.2% and cuts total multi-turn time by 19–24%; the cache uses no more memory, and all 48 outputs in every run are token-identical to the baseline.
- **Concurrent requests that share a cold prefix now wait for the first one to prefill it, where each used to prefill it separately.** With 8 requests sharing 8,000 tokens on Qwen4-35B-A3B, wall time drops from 33.27 s to 6.44 s and the prompt tokens the model prefills drop from 53,568–60,736 to 10,560; unrelated requests running alongside are not slowed.
- **With exact resume on (`--exact-resume on`), block names that include chunk boundaries bring the number of requests whose output differs from a no-cache run to 0.** Previously, two requests with the same prefix and different resume points prefilled it in different chunks and left blocks with the same name whose contents differed in the last bits. On Qwen4 with one client at temperature 0, 3 of 111 requests replayed turn by turn and 8 of 100 agent prompts produced output that differed from the no-cache run; after the change both counts are 0, with total time at 43.76 vs 43.17 s and 196.89 vs 196.36 s.

## Data

Terminology. After a prompt is prefilled, the keys and values for every 32 tokens are stored as a **block**. Models with per-sequence state, such as Qwen4 and Qwen3.5 (gated delta layers), also need a **snapshot** of that state to resume at a given position; a position where a request can resume is a **resume point**. Prefill runs as several forward passes, and the span of tokens processed in one pass is a **chunk**. **Reuse** is the share of a request's prompt tokens that were resumed from the cache instead of being prefilled again. **TTFT** is time to first token. The **disk tier** writes blocks and snapshots that no longer fit in memory to files and reads them back on demand. "Before" is `main` just before a change was merged; "after" is the change.

### 1. The wrong things kept: mid-prompt snapshots evict end-of-prompt snapshots

![Share of prompt tokens reused across 48 multi-turn requests with a 512 MB prefix cache: before, after, and with 8 GiB, for two models](../../../assets/LN-0023/fig1-reuse-512mb-en.svg)

By default MLX RT takes a snapshot every 16 blocks during prefill and one more at the end of the prompt. A Qwen4 snapshot is 66.0 MB (52.7 MB for Qwen3.5), so 512 MB holds 7–8 of them. The change ([#187](https://github.com/Keith-CY/mlx-rt/pull/187)) tags mid-prompt snapshots: once the same prompt has a later snapshot, they are evicted first under memory pressure, ahead of any cached block and any end-of-prompt snapshot.

The multi-turn workload: 6 conversations of 8 turns each, interleaved, one request at a time, 48 requests in total. The cache limit is set in GiB; 0.5 GiB is 512 MiB, written as 512 MB in this note. Total time and TTFT are the median [range] of 3 runs.

| Model | Prefix cache | Reuse, before | Reuse, after | Total s, before | Total s, after | Summed TTFT s, before | Summed TTFT s, after |
|---|---|---:|---:|---:|---:|---:|---:|
| Qwen4, MTP on | 0.5 GiB | 15.3% | 40.2% | 127.0 [125.3..127.7] | 103.2 [96.9..104.5] | 101.4 [100.1..103.3] | 75.6 [74.1..76.1] |
| Qwen4, MTP off | 0.5 GiB | 12.5% | 34.5% | 147.5 | 111.6 | 101.1 | 76.8 |
| Qwen4, MTP on | 8 GiB | 88.5% | 88.5% | 40.6 [39.5..43.6] | 39.6 [39.5..40.1] | 16.2 [16.1..16.4] | 16.2 [16.1..16.4] |
| Qwen3.5 | 0.5 GiB | 21.0% | 40.0% | 178.6 [176.1..181.0] | 144.3 [143.1..145.9] | 144.9 [143.9..145.7] | 111.2 [110.8..111.5] |
| Qwen3.5 | 8 GiB | 88.1% | 88.1% | 59.9 [59.5..59.9] | 59.6 [59.6..60.7] | 23.6 [23.6..23.8] | 23.6 [23.6..23.6] |

The "before" figures in the first row come from 4 runs; the second row has 1 run per build. "MTP on/off" says whether the model's multi-token prediction (MTP) head drafts tokens.

- At 0.5 GiB, total time for the 48 requests drops by 19% (Qwen4 with MTP on, Qwen3.5) to 24% (Qwen4 with MTP off). At 8 GiB nothing needs to be evicted, so reuse and timings are unchanged.
- The gap between 88.5% and 15.3% is 73 points; the eviction order alone recovers 25 of them. The rest comes down to snapshot size: 512 MB still holds only 7–8.
- All 48 outputs in every run above (3,125 tokens for Qwen4, 3,590 for Qwen3.5) are token-identical to the baseline, at both cache sizes and with MTP on and off.
- With the disk tier enabled (64 GiB limit, still 0.5 GiB in memory, Qwen4), both builds write the same files (657 blocks and 90 snapshots, 6.43 GB), reuse is 88.5% for both, and the 48 requests take 43.45 vs 43.47 s.

**Should mid-prompt snapshots go to disk?** We ran the same kind of session with the disk tier, restarted the server, sent one more turn of each conversation, and logged which files were read back: of Qwen4's 43 mid-prompt snapshot files (2.84 GB), none were. So we first tried not writing them at all: the session wrote 44% fewer bytes with the same reuse. We then timed requests restored purely from disk (nothing kept in memory). TTFT, s:

| Request restored from disk | Mid-prompt snapshots written (as before) | Mid-prompt snapshots not written |
|---|---:|---:|
| Prefix off a block boundary (16,400 tokens, 16,384 restored) | 0.62–0.67 | 9.3–9.5 |
| Another prompt (2,030 tokens, 1,536 restored) | 0.37 | 1.05–1.13 |

When a prefix does not end on a block boundary, the request resumes from a mid-prompt snapshot; if that file is missing, the whole prompt is prefilled from scratch. Mid-prompt snapshots therefore still go to disk, and the change affects only the in-memory eviction order.

**Compressing snapshots.** Measured offline on 8 snapshots per model; compressed size as a fraction of the original (Qwen4 / Qwen3.5; a single range covers both models):

| Method | Compressed size, fraction of original | Lossy? |
|---|---|---|
| bf16 | 0.501 / 0.500 | yes |
| float16 | 0.501 / 0.500 | yes |
| 8-bit per row with a scale factor | 0.259 / 0.257 | yes |
| lz4 | 0.985–0.986 | no |
| zstd-3 | 0.914–0.919 | no |
| byte shuffle, then zstd-3 | 0.834–0.836 / 0.842–0.845 | no |
| bf16, byte shuffle, zstd-3 | 0.360–0.367 | yes |
| XOR with the adjacent snapshot, byte shuffle, zstd-3 | 0.817–0.845 | no |

Adjacent snapshots of the same prompt share only 0.006–0.07% of their 32-bit words, so delta-encoding them gains almost nothing. Every lossless method leaves at least 0.817 of the original size.

Storing snapshots as bf16 in the library and rerunning the multi-turn workload (512 MB; each cell is Qwen4 / Qwen3.5):

| | float32 | bf16 |
|---|---|---|
| Snapshot size, MB | 66.0 / 52.7 | 33.1 / 26.3 |
| Snapshots that fit in 512 MB | 8 / 9 | 13 / 14 |
| Reuse | 15.3% / 21.0% | 41.2% / 44.8% |
| Resumed requests with changed output | 0 / 0 | 26 / 28 |

We compared the output of resumed requests token by token against the float32 build. With bf16, 26 of Qwen4's 32 resumed requests differ, with the first differing token at a median position of 5, and 28 of Qwen3.5's 43 differ. Rerunning with float32, every resumed request produces identical output. Half precision more than doubles reuse but changes the output of most resumed requests; the new eviction order reaches similar reuse (40.2%) with unchanged output, so we did not adopt half precision.

### 2. Redundant prefill: concurrent requests sharing a cold prefix

This section is expanded in a separate note: [Why are 8 concurrent requests on one document slower than 8 in a row?](LN-0025-shared-cold-prefix.en.md)

![8 concurrent requests sharing a cold 8,000-token prefix: wall time from the first request sent to the last response, and prompt tokens the model prefilled](../../../assets/LN-0023/fig2-shared-cold-prefix-en.svg)

Several requests arrive at once, and all begin with the same text that has not been prefilled yet (a system prompt, a document, the earlier turns of a conversation). Previously each was admitted immediately and prefilled that prefix on its own. With the change ([#188](https://github.com/Keith-CY/mlx-rt/pull/188), on by default), a queued request whose prompt shares a prefix with a request that is still prefilling waits for that request to finish the shared part, then gets admitted and resumes from the cache:

- it waits only for a point it can resume from, and only when waiting gains at least 8 blocks over what memory and the disk tier already provide;
- while waiting it holds no running slot, and requests queued behind it are admitted ahead of it;
- it is admitted as soon as the prefilling request passes the last such resume point, finishes, or is cancelled.

Qwen4, MTP on. A cold prefix of 8,000 or 2,000 tokens is shared by 8 or 4 requests; each request adds 40 tokens of its own and generates 16 tokens. Time is wall time from the first request sent to the last response, in seconds, median [range] of 3 runs; "prefilled" is the number of prompt tokens the model actually prefilled for the batch.

| Configuration | Time, before | Time, after | Prefilled, before | Prefilled, after |
|---|---:|---:|---:|---:|
| 8,000 × 8 concurrent | 33.27 [29.47..33.30] | 6.44 [6.43..6.46] | 53,568–60,736 | 10,560 |
| 8,000 × 4 concurrent | 17.53 [17.52..17.54] | 5.25 [5.24..5.25] | 32,160 | 9,120 |
| 2,000 × 8 concurrent | 8.83 [8.06..8.85] | 3.49 [3.47..3.52] | 14,784–16,320 | 5,568 |
| 2,000 × 4 concurrent | 4.53 [4.52..4.53] | 2.17 [2.17..2.17] | 8,160 | 3,552 |
| 8,000 × 8 sequential | 7.07 [7.05..7.10] | 7.08 [7.08..7.11] | 10,560 | 10,560 |
| 8,000 × 4 sequential | 5.51 [5.51..5.53] | 5.51 [5.51..5.51] | 9,120 | 9,120 |
| 2,000 × 8 sequential | 4.15 [4.15..4.17] | 4.15 [4.15..4.15] | 5,568 | 5,568 |
| 2,000 × 4 sequential | 2.53 [2.53..2.54] | 2.53 [2.53..2.54] | 3,552 | 3,552 |
| 4 prompts of 8,000 sharing nothing, concurrent | 17.62 [17.62..17.63] | 17.63 [17.63..17.64] | 32,160 | 32,160 |

- Sent concurrently, the requests now prefill exactly as many tokens as they do sequentially (10,560, 9,120, 5,568, 3,552). The time saved grows with prefix length and request count: 52% for 2,000 × 4, 81% for 8,000 × 8.
- For 8,000 × 8 concurrent, median TTFT drops from 18.98 [15.17..19.01] s to 5.33 [5.33..5.33] s. 6 or 7 of the 8 requests waited (3 of 4 in the four-request configurations).
- Concurrent is faster than sequential (6.44 vs 7.08 s) because the later requests prefill their own suffixes in parallel.
- The sequential rows and the nothing-shared row are the same before and after.

Alongside unrelated requests: 8 requests sharing a cold 8,000-token prefix plus 2 requests of 2,000 tokens that share nothing, all sent at once. Seconds:

| | Before | After |
|---|---:|---:|
| Last of the 8 completes | 35.71 [33.55..35.72] | 8.65 [8.64..8.65] |
| TTFT of the 2 others | 1.55, 2.61 | 1.54, 2.60 |
| Completion time of the 2 others | 4.61–5.77 | 4.64–5.79 |

Qwen3.5-9B 4-bit, same configurations. "Exact resume" uses the same flags as above, 2 runs each; "defaults" uses the server defaults (exact resume off), 1 run each. Seconds:

| Configuration | Before, exact resume | After, exact resume | Before, defaults | After, defaults |
|---|---:|---:|---:|---:|
| 8,000 × 8 concurrent | 62.82 / 62.85 | 10.90 / 10.90 | 65.97 | 10.53 |
| 8,000 × 4 concurrent | 31.40 / 31.40 | 31.38 / 31.39 | 31.15 | 8.83 |
| 2,000 × 8 concurrent | 16.69 / 16.69 | 7.48 / 8.53 | 14.90 | 5.36 |
| 2,000 × 4 concurrent | 8.31 / 8.31 | 5.27 / 5.30 | 7.71 | 3.64 |
| 4 prompts, nothing shared, concurrent | 31.35 / 31.35 | 31.35 / 31.35 | 31.90 | 31.88 |
| 8 sharing 8,000 alongside 2 others: last of the 8 completes | 67.37 / 67.36 | 67.42 / 67.44 | 72.24 | 14.62 |
| TTFT of the 2 others | 2.72, 5.03 / 2.72, 5.04 | 2.72, 5.04 / 2.72, 5.04 | 23.07, 23.07 | 6.10, 6.09 |

Two configurations in the exact-resume columns did not get faster (8,000 × 4, and the 8 alongside 2 others). With exact resume on and time-based chunk sizing, the same prompt is split into different chunks from one request to the next. When a request that had waited was admitted, it found no blocks prefilled with its own chunk boundaries and prefilled its whole prompt, taking as long as before (the same in one configuration, 0.06 s longer in the other). This is the flip side of section 3: once block names include chunk boundaries, different chunking means nothing to resume from. Before the change, sending the 8 requests that share 8,000 tokens sequentially with time-based chunk sizing resumed only 0–3,072 tokens per request and took 51.5 s in total; with the chunk size fixed at 512 tokens, each resumed 7,680 tokens and the total was 10.7 s. With the defaults, every request that waited was able to resume.

Output: when requests are sent sequentially and nobody waits, all 24 outputs in every run match the baseline (6 runs of Qwen4 with MTP on, 3 with MTP off, 4 of Qwen3.5). Concurrent requests are batched into the same step as other requests, and rows in a batch round differently than they do alone, so the output depends on which requests share a step. Across the 3 baseline runs, each Qwen4 prompt got 1.0–2.0 distinct outputs on average in the four concurrent configurations. Of the 72 outputs after the change in those four configurations, 43 match an output the baseline produced for the same prompt.

### 3. Resumed, but different output: block names without chunk boundaries

![Requests whose output differs with and without the cache, and prefill passes per request: before, after, and with --point-spacing 4](../../../assets/LN-0023/fig3-answers-and-passes-en.svg)

With exact resume on (`--exact-resume on`), the server guarantees that resuming from the prefix cache produces the same output as a full prefill. A stateful model prefills a prompt in chunks, and where the chunk boundaries fall changes the last bits of the result. A block used to be named by a hash of its tokens and of the blocks before it. Two requests with the same prefix and different resume points prefilled that prefix in different chunks and left blocks with the same name whose contents differed in the last bits, so a later request could resume from one request's snapshot on top of the other's blocks. With the change ([#163](https://github.com/Keith-CY/mlx-rt/pull/163)), the name also encodes the chunks in which the block's positions were prefilled (the start and end of each), and a request resumes only where one of its own chunks would end. The same change adds `--point-spacing` (default 0): a resume point fewer than this many blocks past the end of the previous chunk is skipped, and writers and readers skip by the same rule.

Qwen4, one client, temperature 0, 16 output tokens per request. "Outputs that differ" compares each request with the same request run without a cache (`--prefix-cache 0`).

Set 1: 12 tool-calling conversations replayed turn by turn, 111 requests, 250,985 prompt tokens, on a freshly started server.

| | Before | After | After, `--point-spacing 4` |
|---|---:|---:|---:|
| Outputs that differ from the no-cache run | 3 | 0 | 0 |
| Prefill passes per request | 2.27 | 2.27 | 1.88 |
| Blocks restored from disk | 58 | 0 | 0 |
| Prompt tokens resumed | 216,160 | 216,160 | 213,312 |
| Prefill time, s | 24.64 | 24.69 | 24.92 |
| Total time, s | 43.76 | 43.17 | 43.55 |
| Mean TTFT, s | 0.264 | 0.260 | 0.264 |

Set 2: 100 agent prompts sent sequentially to the same server after set 1, 460,795 prompt tokens.

| | Before | After | After, `--point-spacing 4` |
|---|---:|---:|---:|
| Outputs that differ from the no-cache run | 8 | 0 | 0 |
| Prefill passes per request | 9.37 | 9.44 | 6.22 |
| Blocks restored from disk | 4,062 | 3,256 | 4,955 |
| Prompt tokens resumed | 165,408 | 157,824 | 212,032 |
| Prefill time, s | 167.04 | 171.40 | 134.81 |
| Total time, s | 196.89 | 196.36 | 159.70 |

- Before the change both sets had requests whose output differed (the 3 in set 1 belong to one conversation); after it, both have 0.
- In set 2 the change resumes 7,584 fewer tokens (4.6%): these are the tokens that used to be resumed on top of blocks prefilled with another request's chunk boundaries. Total time is 196.89 vs 196.36 s.
- `--point-spacing 4` cuts prefill passes per request in set 2 from 9.37 to 6.22 and makes prefill 19% faster; in set 1, where most of each prompt is resumed, it prefills 2,848 extra tokens and prefill is 1% slower. The default stays at 0. Output at spacing 4 matches the no-cache output at spacing 4.
- Without a cache, set 1 takes 8.65 prefill passes per request and 165.4 s of prefill in total.

### 4. Restoring from disk: the checksum is the bottleneck

![Before and after switching the checksum to four-way CRC-32C: read throughput through the disk tier, and TTFT for a prefix restored from disk](../../../assets/LN-0023/fig4-restore-checksum-en.svg)

With nothing kept in memory (`--prefix-cache 0`) and only the disk tier, restoring a 16,384-token prompt means reading back 513 files, 0.416 GiB. The disk thread took 283–308 ms to do this, or 1.35–1.47 GiB/s; reading the same files one by one straight into a buffer took 33–34 ms. Timing each stage of the disk thread: the checksum (SipHash over every byte, 2.0 GiB/s) accounts for 68–72%, open, allocate and read for 20–25%, and the file header for 3%.

The change ([#185](https://github.com/Keith-CY/mlx-rt/pull/185)) switches the checksum to CRC-32C: the data is split into 8-byte words, word i goes to stream i mod 4, each stream computes its own CRC-32C (using the CPU's CRC instructions), and the checksum is the four stream CRCs. The four streams have no dependencies on each other, so they run in parallel. Files are read 1 MB at a time, and each part is checksummed while it is still in the CPU cache.

A disk-tier microbenchmark: files are written through the tier and read back for 5 rounds; 3 runs each of before and after, alternating; GiB/s, median [range]. The files stay in the OS page cache.

| Files | Write, before | Write, after | Read through the tier, before | Read through the tier, after | Direct read |
|---|---:|---:|---:|---:|---:|
| 48 × 64 MiB | 1.49 [0.91..1.52] | 4.74 [4.67..4.76] | 1.56 [1.35..1.56] | 5.01 [5.00..5.35] | 6.3 |
| 2,048 × 1 MiB | 1.23 [1.21..1.38] | 3.62 [3.32..3.64] | 1.82 [1.63..1.82] | 9.03 [8.78..9.29] | 16.0 |

The 0.91 in the "before" write range is the first run, which overlapped with a compile job on the machine.

Server, Qwen4, exact resume on: a 16,414-token prompt is prefilled cold; then, 4 times over, a different 2,030-token prompt is sent, followed by the first 16,384 tokens of the first prompt with a new 30-token suffix; 8 output tokens each. 3 runs each of before and after, alternating. TTFT, s, median [range] (count):

| Request | Before | After |
|---|---:|---:|
| 16,384-token prefix restored from disk (512 blocks and a snapshot, 448 MB) | 0.580 [0.555..0.726] (11) | 0.422 [0.387..0.556] (12) |
| The other prompt, 1,536 tokens restored from disk (48 blocks and a snapshot, 102 MB) | 0.363 [0.361..0.735] (9) | 0.329 [0.320..0.361] (9) |
| The cold prompt | 8.98 [8.98..10.65] | 8.98 [8.97..9.17] |

- Reads through the tier are 3.2× faster (64 MiB files) and 5.0× faster (1 MiB files); writes are 3.2× and 2.9× faster.
- The 16,384-token prefix is restored 0.16 s sooner (27%). The upper bound, measured before the change by skipping the checksum entirely, was 0.19 s. Restoring a full 65,536-token prefix takes 0.97–1.04 s after the change and 1.62–1.72 s before.
- After the change, reads through the tier reach 5.01–9.03 GiB/s, against 6.3–16.0 GiB/s for direct reads; the remaining gap on small files is open, allocate and read.
- The restored bytes are identical and output is unchanged. The file format version goes from 2 to 3; version 2 files are treated as missing, then deleted and rewritten.

## Method

- **Machine and software**: M3 Ultra 256 GB. The example server from [MLX RT](https://github.com/Keith-CY/mlx-rt), a Rust runtime built on [MLX](https://github.com/ml-explore/mlx), release build, listening on loopback only.
- **Models**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) (it ships with an MTP head; "MTP off" in the tables means the head drafts no tokens) and a 4-bit quantization of Qwen3.5-9B.
- **Before and after**: each change is compared against `main` just before its merge, with the two builds run alternately. For sections 1 and 4, `main` is commit e365bd5 (d04273c for the first two 0.5 GiB rows in section 1, 5edd552 for the disk-tier runs).
- **Section 1**: `--exact-resume on --alone-step-ms 0`. 6 conversations of 8 turns, interleaved, one request at a time; a shared 1,200-word system text, 600 words of context per conversation, 120 words per turn; greedy decoding, up to 96 output tokens per request. 48 requests, 197,120 prompt tokens with Qwen4 and 197,993 with Qwen3.5. The conversation history replays the responses from one reference run, so every run sends the same prompts. Reuse is prompt tokens resumed from the cache divided by all prompt tokens. Compression ratios were computed offline on 8 snapshots.
- **Section 2**: `--exact-resume on --alone-step-ms 0 --prefix-cache 16`, with a freshly started server for each configuration. The cold prefix is synthetic text. The Qwen3.5 "defaults" runs omit these flags.
- **Section 3**: `--exact-resume on --step-tokens 1024 --alone-step-tokens 0 --snapshot-every 32 --step-reserve on --prefix-cache 0.5 --snapshot-cache 0.125`, with the disk tier. Prefill passes, prefilled tokens and prefill time come from the server's counters; the "before" build is `main` plus those three counters.
- **Section 4**: the restore breakdown comes from `main` with a timer around each stage of the disk thread, re-prefilling a 16,384-token prompt 4 times. The benchmark is `disk_tier_bench` in the repository. The TTFT runs use `--prefix-cache 0`, the disk tier and `--exact-resume on`.
- **Output comparison**: at temperature 0 (or greedy), token by token. Sections 1, 2 and 4 compare against the same request on the "before" build; section 3 compares against the same request without a cache.
- **Excluded data**: in the restore-from-disk runs of section 1, one "before" request resumed only 512 tokens and took 8.8 s, in a run whose cold prefill was also slower; that request is excluded. One "before" request is excluded from the TTFT runs of section 4 for the same reason. In the disk-tier runs of section 1, the slowest "after" run (52.60 s) spent 29.4 s decoding where the other runs spent 22.5–23.5 s, while other jobs were running on the machine; it is kept in the range.

## Reproduce

All numbers in this note are in [`data/LN-0023/`](../../../data/LN-0023/); the `README.md` there describes each file.

Build the server and download the model:

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recurse-submodules https://github.com/Keith-CY/mlx-rt
cd mlx-rt
cargo build --release -p serve          # builds target/release/mlx-rt-serve
```

To compare before and after, check out the commits just before and after each change and build both (e365bd5 is "before" for #187 and #185). The server exposes its counters at `GET /v1/stats` (prefill passes `prompt_steps`, prefilled tokens `prompt_tokens`, requests that waited `followed`).

Section 1, three cache settings (generate 6 conversations of 8 turns in the shape described above and send them interleaved, one request at a time):

```bash
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --alone-step-ms 0 --prefix-cache 0.5
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --alone-step-ms 0 --prefix-cache 8
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --alone-step-ms 0 --prefix-cache 0.5 \
    --disk-cache <directory> --disk-cache-limit 64
```

Section 2 (an 8,000- or 2,000-token text followed by 40 tokens that differ per request; send 8 or 4 requests concurrently, or sequentially):

```bash
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --alone-step-ms 0 --prefix-cache 16
# chunk size fixed at 512 tokens:
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --prefix-cache 16 \
    --step-tokens 512 --alone-step-tokens 512
```

Section 3 (run the same requests once per setting; the last line is the no-cache reference):

```bash
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --step-tokens 1024 --alone-step-tokens 0 \
    --snapshot-every 32 --step-reserve on --prefix-cache 0.5 --snapshot-cache 0.125 --disk-cache <directory>
# add --point-spacing 4 for point spacing 4
# replace --prefix-cache 0.5 with --prefix-cache 0 for the no-cache reference
```

Section 4:

```bash
cargo run --release -p mlx-rt --example disk_tier_bench -- <directory> --mib 64 --files 48 --rounds 5
cargo run --release -p mlx-rt --example disk_tier_bench -- <directory> --mib 1 --files 2048 --rounds 5

./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --prefix-cache 0 --disk-cache <directory>
```

## Limitations

- **One machine.** Every number comes from an M3 Ultra 256 GB. We did not measure 16 GB or 32 GB machines, where the disk tier and memory pressure interact.
- **Few runs.** Most configurations report the median of 3 runs; the MTP-off row in section 1 and the two Qwen3.5 "defaults" columns in section 2 have 1 run each, and the two Qwen3.5 exact-resume columns have 2 runs each.
- **Section 3 covers Qwen4 only.** Qwen3.5 was not run on those two sets.
- **Restores were measured with the files in the OS page cache.** Restore time from a cold disk was not measured.
- **The workloads are synthetic or replayed.** Section 1 uses conversations assembled to fixed word counts, section 2 a cold prefix of synthetic text, and section 3 replayed tool-calling conversations and agent prompts; nothing was measured on real usage traces.
- **Two gaps were measured and left as they are.** Reuse at 512 MB is 40% after the change, against 88% with 8 GiB; and with exact resume on and time-based chunk sizing, a request that waited may find nothing to resume from. We did not try any wait threshold other than 8 blocks.

## Changelog

- 2026-12-28: first published.
- 2026-12-28: states that 512 MB in the text means 0.5 GiB, that is 512 MiB.
- 2026-12-28: shortened the summary and conclusions; English text rewritten with standard terminology.
