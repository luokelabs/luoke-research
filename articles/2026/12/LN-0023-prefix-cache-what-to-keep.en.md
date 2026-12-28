---
id: LN-0023
title: "Why does a 512 MB prefix cache reuse only 15% of the prompt?"
subtitle: "Partway snapshots pushed out the ones at the end; evicting them first lifts reuse to 40% and cuts multi-turn time by 19–24%, answers unchanged. M3 Ultra 256 GB."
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
summary: "How much time a prefix cache saves depends on its size, and also on what it keeps, what it drops and what it waits for. We measured four cases with the example server of MLX RT on an M3 Ultra 256 GB. With a 512 MB cache, 48 multi-turn requests reused only 15.3% of their prompt tokens (88.5% with 8 GiB), because snapshots taken partway through a prompt pushed out the ones at its end; evicting the partway ones first gives 40.2%, 19–24% less total time, and token-identical answers. When 8 requests arrive together sharing a cold 8,000-token prefix, having the later ones wait for the first to read it cuts the time from 33.27 s to 6.44 s and the prompt tokens the model reads from 53,568–60,736 to 10,560. Once block names cover the pieces a block was read in, the requests whose answers differ with and without the cache go from 3 of 111 and 8 of 100 to 0. Restoring a prefix from files spent 68–72% of its time on the checksum; with a four-lane CRC-32C the time to first token for a 16,384-token prefix goes from 0.580 s to 0.422 s."
---

> An engineering note from Luoke Labs. A prefix cache keeps prompts that have been read, so the next request with the same start resumes from there. How much time it saves depends on its size, and also on whether what it kept is what gets asked for next, on who does the reading when several requests want the same prefix at once, on whether a resumed answer equals one read from the start, and on how long a prefix takes to come back from files. We measured each on [MLX RT](https://github.com/Keith-CY/mlx-rt); each case matches one merged change.

## Conclusions

- **A 512 MB cache reuses little because it keeps the wrong snapshots.** Over 6 conversations of 8 turns each, 48 requests, Qwen4-35B-A3B reused only 15.3% of its prompt tokens; with 8 GiB it reused 88.5%. 512 MB holds 7–8 snapshots, and the ones taken partway through a prompt pushed out the ones at its end, which are what the next turn resumes from. Evicting partway snapshots first raises reuse to 40.2% and reduces total time from 127.0 s to 103.2 s; for Qwen3.5-9B, reuse rises from 21.0% to 40.0% and total time drops from 178.6 s to 144.3 s. The cache takes no more memory, and the 48 answers of every run are token-identical to those before the change.
- **Requests that arrive together with the same cold prefix each used to read it.** With 8 requests sharing 8,000 tokens, the model previously read 53,568–60,736 prompt tokens in 33.27 s; when later requests wait for the first to read the shared prefix, it reads 10,560 tokens in 6.44 s (81% less time). Requests beside them that share nothing got their first tokens after 1.55 and 2.61 s before and 1.54 and 2.60 s after: they were not slowed.
- **When block names leave out the pieces, answers with the cache can differ from answers without it.** Two requests with the same start and different snapshot points read that start in different pieces and leave blocks of the same name whose contents differ in the last bits. 3 of 111 requests replayed turn by turn and 8 of 100 agent prompts answered differently than without a cache; with the pieces in the name both counts are 0, and total time is 43.76 against 43.17 s and 196.89 against 196.36 s.
- **Restoring a prefix from files spends 68–72% of its time on the checksum.** With the checksum changed from SipHash to a four-lane CRC-32C, reads through the disk tier go from 1.56–1.82 GiB/s to 5.01–9.03 GiB/s, and the time to first token for a 16,384-token prefix restored from files goes from 0.580 s to 0.422 s. The restored bytes are the same.
- **Two ways of storing fewer bytes were measured and not adopted.** Not writing partway snapshots to disk at all writes 44% fewer bytes, but a request whose prefix does not end on a block boundary is then read from its start every time: 9.3–9.5 s to first token against 0.62–0.67 s when they are written. Storing snapshots in half precision lifts reuse at 512 MB to 41.2%, but 26 of the 32 resumed requests answered differently.

## Data

Some terms. Once a prompt is read, the keys and values of every 32 tokens are stored as a **block**. Models with per-sequence state, such as Qwen4 and Qwen3.5 (gated delta layers), also need a **snapshot** of that state to resume at a position; a position where a request may resume is a **point**. A prompt is read in several forward passes, and the part read in one pass is a **piece**. **Reuse** is the share of a request's prompt tokens that were resumed from the cache and not read again. The **disk tier** writes blocks and snapshots that no longer fit to files and reads them back when they are needed. "Before" is `main` before a change was merged; "after" is the change.

### 1. Keeping the wrong things: partway snapshots push out the ones at the end

![Share of prompt tokens reused over 48 multi-turn requests with a 512 MB prefix cache: before, after, and with 8 GiB, for two models](../../../assets/LN-0023/fig1-reuse-512mb-en.svg)

By default MLX RT keeps a snapshot every 16 blocks on the way through a prompt and one more at its end. A snapshot is 66.0 MB for Qwen4 (52.7 MB for Qwen3.5), so 512 MB holds 7–8 of them. The change ([#187](https://github.com/Keith-CY/mlx-rt/pull/187)) marks the partway snapshots: once the same prompt has a later snapshot, they are the first to go when memory is needed, before any cached block and before the snapshot at the end of any prompt.

The multi-turn workload: 6 conversations of 8 turns each, interleaved, one request at a time, 48 requests. The cache limit is given in GiB; 0.5 GiB is 512 MiB, written 512 MB here. Total time and time to first token are the median [range] of 3 runs.

| Model | Prefix cache | Reuse, before | Reuse, after | Total s, before | Total s, after | First token s (summed), before | First token s (summed), after |
|---|---|---:|---:|---:|---:|---:|---:|
| Qwen4, head on | 0.5 GiB | 15.3% | 40.2% | 127.0 [125.3..127.7] | 103.2 [96.9..104.5] | 101.4 [100.1..103.3] | 75.6 [74.1..76.1] |
| Qwen4, head off | 0.5 GiB | 12.5% | 34.5% | 147.5 | 111.6 | 101.1 | 76.8 |
| Qwen4, head on | 8 GiB | 88.5% | 88.5% | 40.6 [39.5..43.6] | 39.6 [39.5..40.1] | 16.2 [16.1..16.4] | 16.2 [16.1..16.4] |
| Qwen3.5 | 0.5 GiB | 21.0% | 40.0% | 178.6 [176.1..181.0] | 144.3 [143.1..145.9] | 144.9 [143.9..145.7] | 111.2 [110.8..111.5] |
| Qwen3.5 | 8 GiB | 88.1% | 88.1% | 59.9 [59.5..59.9] | 59.6 [59.6..60.7] | 23.6 [23.6..23.8] | 23.6 [23.6..23.6] |

"Before" in the first row is 4 runs; the second row is 1 run each.

- At 0.5 GiB the 48 requests take 19% (Qwen4 with the head on, Qwen3.5) to 24% (Qwen4 with the head off) less time. At 8 GiB nothing has to go, and reuse and times are the same.
- 88.5% and 15.3% are 73 points apart, and 25 of those come back from the eviction order alone. The rest is the size of a snapshot: 512 MB still holds only 7–8.
- The 48 answers of every run above (3,125 tokens for Qwen4, 3,590 for Qwen3.5) are token-identical to those before the change, at both cache sizes and with the head on and off.
- With the disk tier added (limit 64 GiB, still 0.5 GiB in memory, Qwen4), the same files are written before and after (657 blocks and 90 snapshots, 6.43 GB), reuse is 88.5% in both, and the 48 requests take 43.45 against 43.47 s.

**Whether to write partway snapshots to disk.** A session of the same kind with the disk tier, followed by a restart and one more turn of each conversation, recorded which files were read back: of Qwen4's 43 partway snapshot files (2.84 GB), none. So not writing them at all was tried first: 44% fewer bytes written in the session, and the same reuse. Then requests restored from the files alone (nothing kept in memory) were timed. Time to first token, s:

| Request restored from files | Partway snapshots written as before | Partway snapshots not written |
|---|---:|---:|
| Prefix off a block boundary (16,400 tokens, 16,384 restored) | 0.62–0.67 | 9.3–9.5 |
| Another prompt (2,030 tokens, 1,536 restored) | 0.37 | 1.05–1.13 |

When a prefix does not end on a block boundary, the place the request resumes from is a partway snapshot; with that file missing, the prompt is read from its start. So partway snapshots are still written to disk, and the change touches only the eviction order in memory.

**Making snapshots smaller.** Offline, on 8 snapshots of each model; size after as a share of the original (Qwen4 / Qwen3.5; a single range covers both models):

| Method | Size after, share of original | Lossy? |
|---|---|---|
| bf16 | 0.501 / 0.500 | yes |
| float16 | 0.501 / 0.500 | yes |
| 8 bits per row with a scale | 0.259 / 0.257 | yes |
| lz4 | 0.985–0.986 | no |
| zstd-3 | 0.914–0.919 | no |
| byte shuffle then zstd-3 | 0.834–0.836 / 0.842–0.845 | no |
| bf16, byte shuffle, zstd-3 | 0.360–0.367 | yes |
| XOR with the neighbouring snapshot, byte shuffle, zstd-3 | 0.817–0.845 | no |

Between neighbouring snapshots of one prompt only 0.006–0.07% of the 32-bit words are equal, so differencing them saves little more. Every lossless method leaves 0.817 of the original size or more.

With snapshots stored as bf16 inside the library, on the multi-turn workload (512 MB; each cell is Qwen4 / Qwen3.5):

| | float32 | bf16 |
|---|---|---|
| One snapshot, MB | 66.0 / 52.7 | 33.1 / 26.3 |
| Snapshots held in 512 MB | 8 / 9 | 13 / 14 |
| Reuse | 15.3% / 21.0% | 41.2% / 44.8% |
| Resumed requests whose answers changed | 0 / 0 | 26 / 28 |

Answers of resumed requests were compared token by token with the float32 build: with bf16, 26 of Qwen4's 32 differ, the first differing token at a median position of 5, and 28 of Qwen3.5's 43 differ. Rerun with float32, every resumed request answers the same. Half precision more than doubles reuse but changes most resumed answers; changing the eviction order gives about the same reuse (40.2%) with unchanged answers, so half precision was not adopted.

### 2. Reading it several times over: requests that arrive together with one cold prefix

![8 requests arriving together with a cold 8,000-token prefix: time from the first request sent to the last answer, and prompt tokens the model read](../../../assets/LN-0023/fig2-shared-cold-prefix-en.svg)

Several requests arrive at once, and all start with the same text that nobody has read yet (a system prompt, a document, the earlier turns of a conversation). Each used to be admitted at once and read that start by itself. With the change ([#188](https://github.com/Keith-CY/mlx-rt/pull/188), on by default), a waiting request whose prompt starts like one a running request is still reading waits for that request to read the shared part, and is then admitted and takes it from the cache:

- it waits only for a place it could resume after, and only for at least 8 blocks more than memory and the disk tier already give it;
- while waiting it takes no place among the running requests, and requests behind it are admitted past it;
- it is admitted as soon as the reading request has passed the last such point, has ended or was cancelled.

Qwen4, head on. A cold prefix of 8,000 or 2,000 tokens shared by 8 or 4 requests, each with 40 tokens of its own, 16 tokens out. Time is from the first request sent to the last answer, s, median [range] of 3 runs; "read" is the prompt tokens the model read for the group.

| Case | Time, before | Time, after | Read, before | Read, after |
|---|---:|---:|---:|---:|
| 8,000 × 8 together | 33.27 [29.47..33.30] | 6.44 [6.43..6.46] | 53,568–60,736 | 10,560 |
| 8,000 × 4 together | 17.53 [17.52..17.54] | 5.25 [5.24..5.25] | 32,160 | 9,120 |
| 2,000 × 8 together | 8.83 [8.06..8.85] | 3.49 [3.47..3.52] | 14,784–16,320 | 5,568 |
| 2,000 × 4 together | 4.53 [4.52..4.53] | 2.17 [2.17..2.17] | 8,160 | 3,552 |
| 8,000 × 8 one after another | 7.07 [7.05..7.10] | 7.08 [7.08..7.11] | 10,560 | 10,560 |
| 8,000 × 4 one after another | 5.51 [5.51..5.53] | 5.51 [5.51..5.51] | 9,120 | 9,120 |
| 2,000 × 8 one after another | 4.15 [4.15..4.17] | 4.15 [4.15..4.15] | 5,568 | 5,568 |
| 2,000 × 4 one after another | 2.53 [2.53..2.54] | 2.53 [2.53..2.54] | 3,552 | 3,552 |
| 4 prompts of 8,000 sharing nothing, together | 17.62 [17.62..17.63] | 17.63 [17.63..17.64] | 32,160 | 32,160 |

- Sent together, the requests now read exactly the tokens they read one after another (10,560, 9,120, 5,568, 3,552). The time saved grows with the prefix and the number of requests: 52% for 2,000 × 4, 81% for 8,000 × 8.
- For 8,000 × 8 together, the median time to first token goes from 18.98 [15.17..19.01] s to 5.33 [5.33..5.33] s. 6 or 7 of the 8 requests waited (3 of 4).
- Together is faster than one after another (6.44 against 7.08 s): the later requests read their own ends side by side.
- The rows sent one after another and the row sharing nothing are the same before and after.

Beside others: 8 requests sharing a cold 8,000-token prefix plus 2 requests of 2,000 tokens that share nothing, all sent at once. Seconds:

| | Before | After |
|---|---:|---:|
| Last of the 8 answered | 35.71 [33.55..35.72] | 8.65 [8.64..8.65] |
| First tokens of the 2 others | 1.55, 2.61 | 1.54, 2.60 |
| Whole answers of the 2 others | 4.61–5.77 | 4.64–5.79 |

Qwen3.5-9B in 4 bits, the same cases. "Exact resume" uses the same flags as above, 2 runs each; "defaults" are the server's defaults (exact resume off), 1 run each. Seconds:

| Case | Before, exact resume | After, exact resume | Before, defaults | After, defaults |
|---|---:|---:|---:|---:|
| 8,000 × 8 together | 62.82 / 62.85 | 10.90 / 10.90 | 65.97 | 10.53 |
| 8,000 × 4 together | 31.40 / 31.40 | 31.38 / 31.39 | 31.15 | 8.83 |
| 2,000 × 8 together | 16.69 / 16.69 | 7.48 / 8.53 | 14.90 | 5.36 |
| 2,000 × 4 together | 8.31 / 8.31 | 5.27 / 5.30 | 7.71 | 3.64 |
| 4 sharing nothing, together | 31.35 / 31.35 | 31.35 / 31.35 | 31.90 | 31.88 |
| 8 sharing 8,000 beside 2 others: the last of the 8 | 67.37 / 67.36 | 67.42 / 67.44 | 72.24 | 14.62 |
| First tokens of the 2 others | 2.72, 5.03 / 2.72, 5.04 | 2.72, 5.04 / 2.72, 5.04 | 23.07, 23.07 | 6.10, 6.09 |

Two cells of the exact-resume columns got no faster (8,000 × 4, and the 8 beside 2 others). With exact resume on and pieces sized by time, one prompt is split into different pieces from one request to the next; a request that waited found no blocks read in its own pieces when it was admitted and read its whole prompt, in the same time as before (equal in one cell, 0.06 s longer in the other). This is the other side of section 3: with the pieces in the block name, different pieces mean nothing to resume. Before the change, the 8 requests sharing 8,000 tokens sent one after another resumed only 0–3,072 tokens each with pieces sized by time and took 51.5 s; with pieces fixed at 512 tokens they resumed 7,680 and took 10.7 s. With the defaults, every request that waited resumed.

Answers: sent one after another, where nobody waits, the 24 answers of every run are the same as before (6 runs of Qwen4 with the head on, 3 with it off, 4 of Qwen3.5). Requests sent together are computed in the same step as others, and rows computed in one step round differently than each alone, so an answer depends on which requests share its step; across the 3 runs before the change, each Qwen4 prompt got 1.0–2.0 different answers on average in the four cases. Of the 72 answers after the change in those four cases, 43 are among the answers the same prompts got before it.

### 3. Resumed, but a different answer: block names without the pieces

![Requests whose answers differ with and without the cache, and passes over the prompt per request: before, after, and with point spacing 4](../../../assets/LN-0023/fig3-answers-and-passes-en.svg)

With exact resume on (`--exact-resume on`), the server promises that reading on from the prefix cache gives the answer that reading from the start gives. A model with state reads a prompt in pieces, and where the pieces end changes the last bits of the result. A block used to be named by a hash of its tokens and of the blocks before it; two requests with the same start and different points read that start in different pieces and left blocks of the same name whose contents differ in the last bits, and a later request could resume from one request's snapshot after the other's blocks. With the change ([#163](https://github.com/Keith-CY/mlx-rt/pull/163)), the name also covers the pieces the block's positions were read in (the start and end of each), and a request resumes only where one of its own pieces would end. The same change adds point spacing (`--point-spacing`, 0 by default): a point fewer than this many blocks after the end of the previous piece is passed over, by writers and readers alike.

Qwen4, one client, temperature 0, 16 tokens per answer. "Answers that differ" compares each request with the same request without a cache (`--prefix-cache 0`).

Set 1: 12 tool-calling conversations replayed turn by turn, 111 requests, 250,985 prompt tokens, on a fresh server.

| | Before | After | After, spacing 4 |
|---|---:|---:|---:|
| Answers that differ from no cache | 3 | 0 | 0 |
| Passes per request | 2.27 | 2.27 | 1.88 |
| Blocks restored from disk | 58 | 0 | 0 |
| Prompt tokens resumed | 216,160 | 216,160 | 213,312 |
| Time reading prompts, s | 24.64 | 24.69 | 24.92 |
| Total time, s | 43.76 | 43.17 | 43.55 |
| Mean time to first token, s | 0.264 | 0.260 | 0.264 |

Set 2: 100 agent prompts one after another, on the same server after set 1, 460,795 prompt tokens.

| | Before | After | After, spacing 4 |
|---|---:|---:|---:|
| Answers that differ from no cache | 8 | 0 | 0 |
| Passes per request | 9.37 | 9.44 | 6.22 |
| Blocks restored from disk | 4,062 | 3,256 | 4,955 |
| Prompt tokens resumed | 165,408 | 157,824 | 212,032 |
| Time reading prompts, s | 167.04 | 171.40 | 134.81 |
| Total time, s | 196.89 | 196.36 | 159.70 |

- Both sets had requests with different answers before (the 3 of set 1 are in one conversation); after, both have 0.
- In set 2 the change resumes 7,584 fewer tokens (4.6%), the ones that used to be resumed after blocks read in another request's pieces; total time is 196.89 against 196.36 s.
- Spacing 4 takes the passes per request in set 2 from 9.37 to 6.22 and reads prompts 19% faster; in set 1, where most of each prompt is resumed, it reads 2,848 more tokens again and is 1% slower. The default stays 0. The answers at spacing 4 equal those at spacing 4 without a cache.
- Without a cache, set 1 takes 8.65 passes per request and 165.4 s reading prompts.

### 4. Restoring from files is slow in the checksum

![Before and after the checksum changed to a four-lane CRC-32C: read rate through the disk tier, and time to first token for a prefix restored from files](../../../assets/LN-0023/fig4-restore-checksum-en.svg)

With nothing kept in memory (`--prefix-cache 0`) and only the disk tier, a 16,384-token prompt comes back as 513 files, 0.416 GiB. The disk thread took 283–308 ms for it, 1.35–1.47 GiB/s; reading the same files one after another straight into a buffer took 33–34 ms. Timing each part of the disk thread's work: the checksum (SipHash over every byte, 2.0 GiB/s) is 68–72%, opening, allocating and reading 20–25%, the file header 3%.

The change ([#185](https://github.com/Keith-CY/mlx-rt/pull/185)) replaces the checksum with CRC-32C: the data is taken as words of 8 bytes, word i goes to lane i mod 4, each lane is a CRC-32C of its words (computed with the processor's instructions), and the checksum is the four lane CRCs; the lanes do not wait on one another and run side by side. A file is read 1 MB at a time and each part is checked while it is still in the processor's cache.

A small benchmark of the disk tier: files written through the tier and read back for 5 rounds, 3 runs before and after in turns, GiB/s, median [range]. The files stay in the system's file cache.

| Files | Writes, before | Writes, after | Reads through the tier, before | Reads through the tier, after | Plain read |
|---|---:|---:|---:|---:|---:|
| 48 of 64 MiB | 1.49 [0.91..1.52] | 4.74 [4.67..4.76] | 1.56 [1.35..1.56] | 5.01 [5.00..5.35] | 6.3 |
| 2,048 of 1 MiB | 1.23 [1.21..1.38] | 3.62 [3.32..3.64] | 1.82 [1.63..1.82] | 9.03 [8.78..9.29] | 16.0 |

The 0.91 before the change is a first run that overlapped a compile on the machine.

The server, Qwen4, exact resume on: a 16,414-token prompt read cold, then 4 times another prompt of 2,030 tokens followed by the first prompt's first 16,384 tokens with a new 30-token ending; 8 tokens out. 3 runs before and after in turns. Time to first token, s, median [range] (count):

| Request | Before | After |
|---|---:|---:|
| The 16,384-token prefix from files (512 blocks and a snapshot, 448 MB) | 0.580 [0.555..0.726] (11) | 0.422 [0.387..0.556] (12) |
| The other prompt, 1,536 tokens from files (48 blocks and a snapshot, 102 MB) | 0.363 [0.361..0.735] (9) | 0.329 [0.320..0.361] (9) |
| The prompt read cold | 8.98 [8.98..10.65] | 8.98 [8.97..9.17] |

- Reads through the tier are 3.2 times as fast (64 MiB files) and 5.0 times (1 MiB files); writes 3.2 and 2.9 times.
- The 16,384-token prefix comes back 0.16 s sooner (27%). The bound measured earlier by skipping the checksum altogether was 0.19 s. A 65,536-token prefix restored in full takes 0.97–1.04 s after and 1.62–1.72 s before.
- After the change, reads through the tier are 5.01–9.03 GiB/s against 6.3–16.0 GiB/s for plain reads; what remains on small files is opening, allocating and reading.
- The restored bytes are the same and answers are unchanged. The file format version goes from 2 to 3; files of version 2 count as missing and are removed and written again.

## Method

- **Machine and software**: M3 Ultra 256 GB. The example server of [MLX RT](https://github.com/Keith-CY/mlx-rt), a Rust runtime on [MLX](https://github.com/ml-explore/mlx), in release builds, bound to the loopback address.
- **Models**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) (it has a prediction head; "head off" in the tables means it proposes nothing) and Qwen3.5-9B quantized to 4 bits.
- **Before and after**: each change is compared with `main` before its merge, the two builds run in turns. In sections 1 and 4 `main` is commit e365bd5 (d04273c for the first two rows at 0.5 GiB in section 1, 5edd552 for the runs with the disk tier).
- **Section 1**: `--exact-resume on --alone-step-ms 0`. 6 conversations of 8 turns, interleaved, one request at a time; a shared system text of 1,200 words, 600 words of context per conversation, 120 words per turn; greedy, up to 96 tokens out. 48 requests, 197,120 prompt tokens with Qwen4 and 197,993 with Qwen3.5. The history replays the answers of one reference run, so every run sends the same prompts. Reuse is the prompt tokens resumed from the cache over all prompt tokens. The compression ratios were computed offline on 8 snapshots.
- **Section 2**: `--exact-resume on --alone-step-ms 0 --prefix-cache 16`, a fresh server for each case. The cold prefix is synthetic text. The "defaults" runs of Qwen3.5 leave these flags out.
- **Section 3**: `--exact-resume on --step-tokens 1024 --alone-step-tokens 0 --snapshot-every 32 --step-reserve on --prefix-cache 0.5 --snapshot-cache 0.125`, with the disk tier. Passes over prompts, their tokens and their time come from the server's counters; the build before the change is `main` with those three counters added.
- **Section 4**: the breakdown of a restore comes from `main` with a timer around each part of the disk thread's work, a 16,384-token prompt read again 4 times. The benchmark is `disk_tier_bench` in the repository. The first-token runs use `--prefix-cache 0`, the disk tier and `--exact-resume on`.
- **Whether answers are the same**: at temperature 0 (or greedy), compared token by token. Sections 1, 2 and 4 compare with the same request before the change; section 3 compares with the same request without a cache.
- **Data left out**: in the restore-from-files runs of section 1, one read before the change resumed only 512 tokens and took 8.8 s, in a run that also read the cold prompt more slowly; it is not counted. One read before the change is left out of the first-token runs of section 4 for the same reason. In the disk-tier runs of section 1, the slowest run after the change (52.60 s) spent 29.4 s decoding where the others spent 22.5–23.5 s, with other work on the machine at the time; it is kept in the range.

## Reproduce

The numbers of this note are in [`data/LN-0023/`](../../../data/LN-0023/); `README.md` there lists the files.

Build the server and download the model:

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recurse-submodules https://github.com/Keith-CY/mlx-rt
cd mlx-rt
cargo build --release -p serve          # builds target/release/mlx-rt-serve
```

To compare before and after, check the repository out at the commits before and after each change and build both (e365bd5 is "before" for #187 and #185). The server's counters are at `GET /v1/stats` (passes over prompts `prompt_steps`, their tokens `prompt_tokens`, requests that waited `followed`).

Section 1, three cache settings (generate 6 conversations of 8 turns in the shape described above and send them interleaved, one request at a time):

```bash
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --alone-step-ms 0 --prefix-cache 0.5
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --alone-step-ms 0 --prefix-cache 8
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --alone-step-ms 0 --prefix-cache 0.5 \
    --disk-cache <directory> --disk-cache-limit 64
```

Section 2 (a text of 8,000 or 2,000 tokens followed by 40 tokens that differ per request; 8 or 4 requests sent at once, or one after another):

```bash
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --alone-step-ms 0 --prefix-cache 16
# pieces fixed at 512 tokens:
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --prefix-cache 16 \
    --step-tokens 512 --alone-step-tokens 512
```

Section 3 (the same requests once per setting):

```bash
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --step-tokens 1024 --alone-step-tokens 0 \
    --snapshot-every 32 --step-reserve on --prefix-cache 0.5 --snapshot-cache 0.125 --disk-cache <directory>
# add --point-spacing 4 for point spacing 4
# replace --prefix-cache 0.5 with --prefix-cache 0 for the reference without a cache
```

Section 4:

```bash
cargo run --release -p mlx-rt --example disk_tier_bench -- <directory> --mib 64 --files 48 --rounds 5
cargo run --release -p mlx-rt --example disk_tier_bench -- <directory> --mib 1 --files 2048 --rounds 5

./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --prefix-cache 0 --disk-cache <directory>
```

## Limitations

- **One machine.** Every number is from an M3 Ultra 256 GB; machines with 16 GB or 32 GB, where the disk tier and memory pressure act together, were not measured.
- **Few runs.** Most cells are the median of 3 runs; the head-off row of section 1 and the two "defaults" columns of Qwen3.5 in section 2 are 1 run each, and Qwen3.5's two exact-resume columns are 2 runs each.
- **Section 3 is Qwen4 only.** Qwen3.5 was not run on those two sets.
- **Restores were measured with the files in the system's file cache.** How long a restore takes from a cold disk was not measured.
- **The workloads are constructed or replayed.** Section 1 uses conversations assembled to fixed word counts, section 2 a cold prefix of synthetic text, section 3 replayed tool-calling conversations and agent prompts; nothing was measured on records of real use.
- **Two things were measured and left unchanged.** Reuse at 512 MB is 40% after the change and 88% with 8 GiB; with exact resume on and pieces sized by time, a request that waited may find nothing to resume. No threshold for waiting other than 8 blocks was tried.

## Changelog

- 2026-12-28: first published.
- 2026-12-28: states that 512 MB in the text means 0.5 GiB, that is 512 MiB.
