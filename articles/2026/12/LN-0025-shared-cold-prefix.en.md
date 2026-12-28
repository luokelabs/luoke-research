---
id: LN-0025
title: "Why are 8 concurrent requests on one document slower than 8 in a row?"
subtitle: "The prefix cache was on, but the others began prefilling before the first had finished: 33.27 s vs 7.07 s. Waiting for the first gives 6.44 s. M3 Ultra 256 GB."
date: 2026-12-28
updated: 2026-12-28
type: 测量
category: model-engineering
confidence: 初步
topics: [Concurrency, Memory and caching, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp, Qwen3.5-9B-4bit]
hardware: [M3 Ultra 256 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/188
  - https://github.com/ml-explore/mlx
supersedes: []
datasets: []
cover: ../../../assets/LN-0025/cover.svg
lang: en
summary: "Eight requests start with the same 8,000-token document. With Qwen4-35B-A3B on MLX RT, on an M3 Ultra 256 GB, sending them one by one takes 7.07 s and sending them concurrently takes 33.27 s, with the prefix cache on throughout: the first request had not yet cached the document when the others began prefilling it from scratch. Making later requests wait until the first has prefilled the shared part brings the concurrent run to 6.44 s, and unrelated requests keep the same time to first token."
---

> An engineering note from Luoke Labs, expanding section 2 of [LN-0023](LN-0023-prefix-cache-what-to-keep.en.md).

Send 8 requests to the example server of [MLX RT](https://github.com/Keith-CY/mlx-rt). Each starts with the same 8,000-token document, followed by 40 tokens of its own. Sent one by one, they finish in 7.07 s. Sent concurrently, they take 33.27 s. The prefix cache is on the whole time.

A prefix cache can only serve what has already been computed. When the 8 requests arrive together, the first one is still prefilling the document, and the others have already been admitted and are prefilling it from the start, each on its own.

## Conclusions

- **A prefix cache does nothing for concurrent requests while the prefix is still being prefilled.** For 8 requests sharing an 8,000-token prefix, the model prefills 10,560 prompt tokens in 7.07 s when they are sent one by one, and 53,568–60,736 tokens in 33.27 s when they are sent concurrently, 4.7 times as long. Four concurrent requests sharing 8,000 tokens take 17.53 s; four that share nothing take 17.62 s. Sharing the prefix bought nothing.
- **When later requests wait for the first to prefill the shared part, the concurrent run beats the sequential one.** The same 8 requests finish in 6.44 s with 10,560 tokens prefilled, and the median time to first token (TTFT) drops from 18.98 s to 5.33 s. The behaviour is on by default. A request waits only if the shared part is at least 8 blocks (256 tokens) longer than what the cache already holds for it.
- **A waiting request holds no running slot, so unrelated requests are not delayed; if chunk sizes are not repeatable, waiting gains nothing.** Two unrelated requests alongside the 8 reach their first token in 1.55 and 2.61 s before the change and 1.54 and 2.60 s after. With Qwen3.5-9B, exact resume on and time-based chunk sizes, the requests that waited found nothing to resume in two configurations and took as long as before; with the server's defaults they all resumed.

## Data

Terms: once a prompt has been prefilled, the keys and values of every 32 tokens are stored as a **block**. Models with per-sequence state, such as Qwen4 and Qwen3.5, also need a **snapshot** of that state to resume from a position; a position a request can resume from is a **resume point**. A **cold prefix** is a prompt start that several requests share and the cache does not hold yet. A prompt is prefilled in several forward passes, one **chunk** per pass. "Before" is `main` before the change was merged; "after" is the change.

### 1. The effect: concurrent is slower than one by one

![8 requests sharing a cold 8,000-token prefix: wall time one by one, concurrently before the change and concurrently after it, and the prompt tokens the model prefilled](../../../assets/LN-0025/fig1-together-vs-one-by-one-en.svg)

Qwen4-35B-A3B with its prediction head on, before the change. A cold prefix of 8,000 or 2,000 tokens shared by 8 or 4 requests, each with 40 tokens of its own, generating 16 tokens. Time is wall time from the first request sent to the last answer, in seconds, median [range] of 3 runs; "prefilled" is the number of prompt tokens the model computed for the group.

| Case | One by one, time | Concurrent, time | One by one, prefilled | Concurrent, prefilled |
|---|---:|---:|---:|---:|
| 8,000 × 8 | 7.07 [7.05..7.10] | 33.27 [29.47..33.30] | 10,560 | 53,568–60,736 |
| 8,000 × 4 | 5.51 [5.51..5.53] | 17.53 [17.52..17.54] | 9,120 | 32,160 |
| 2,000 × 8 | 4.15 [4.15..4.17] | 8.83 [8.06..8.85] | 5,568 | 14,784–16,320 |
| 2,000 × 4 | 2.53 [2.53..2.54] | 4.53 [4.52..4.53] | 3,552 | 8,160 |

- One by one, the first request prefills its full 8,040 tokens and the 7 later ones resume from the cache and prefill 2,520 between them (10,560 − 8,040, an average of 360 each).
- Concurrently, both 4-request rows show exactly one full prefill per request (4 × 8,040 = 32,160 and 4 × 2,040 = 8,160). Eight full prefills would be 64,320 tokens; the measured range is 53,568–60,736.
- The concurrent runs take 4.7, 3.2, 2.1 and 1.8 times as long as the sequential ones. The gap grows with the prefix length and the number of requests.

A request is admitted as soon as it arrives, when the cache does not hold the prefix yet; by the time the first request finishes prefilling, the others are partway through. The prefix cache was capped at 16 GiB in these runs, and in the sequential runs every later request resumed from it.

### 2. The fix: later requests wait for the first to prefill the shared part

With the change ([#188](https://github.com/Keith-CY/mlx-rt/pull/188), on by default), a queued request whose prompt starts like one that a running request is still prefilling waits for that request to finish the shared part, and is then admitted and takes it from the cache:

- it waits only for a point it can resume from, and only if that gives it at least 8 blocks more than memory and the disk tier already hold;
- while it waits it holds no running slot, and requests queued behind it are admitted past it;
- it is admitted as soon as the running request has passed the last such point, has finished or was cancelled.

The same cases, before and after in alternating runs, 3 runs each:

| Case | Time, before | Time, after | Prefilled, before | Prefilled, after |
|---|---:|---:|---:|---:|
| 8,000 × 8 concurrent | 33.27 [29.47..33.30] | 6.44 [6.43..6.46] | 53,568–60,736 | 10,560 |
| 8,000 × 4 concurrent | 17.53 [17.52..17.54] | 5.25 [5.24..5.25] | 32,160 | 9,120 |
| 2,000 × 8 concurrent | 8.83 [8.06..8.85] | 3.49 [3.47..3.52] | 14,784–16,320 | 5,568 |
| 2,000 × 4 concurrent | 4.53 [4.52..4.53] | 2.17 [2.17..2.17] | 8,160 | 3,552 |
| 8,000 × 8 one by one | 7.07 [7.05..7.10] | 7.08 [7.08..7.11] | 10,560 | 10,560 |
| 8,000 × 4 one by one | 5.51 [5.51..5.53] | 5.51 [5.51..5.51] | 9,120 | 9,120 |
| 2,000 × 8 one by one | 4.15 [4.15..4.17] | 4.15 [4.15..4.15] | 5,568 | 5,568 |
| 2,000 × 4 one by one | 2.53 [2.53..2.54] | 2.53 [2.53..2.54] | 3,552 | 3,552 |
| 4 prompts of 8,000 sharing nothing, concurrent | 17.62 [17.62..17.63] | 17.63 [17.63..17.64] | 32,160 | 32,160 |

- After the change, the concurrent runs prefill exactly as many tokens as the sequential ones (10,560, 9,120, 5,568, 3,552). Wall time drops by 52% (2,000 × 4) to 81% (8,000 × 8).
- For 8,000 × 8 concurrent, median TTFT goes from 18.98 [15.17..19.01] s to 5.33 [5.33..5.33] s. 6 or 7 of the 8 requests waited (3 of 4).
- Concurrent is faster than one by one (6.44 s vs 7.08 s) because the requests that waited prefill their own endings in the same batch.
- The sequential rows and the row sharing nothing are the same before and after.

### 3. Unrelated requests, a second model, and two configurations that did not resume

![8 requests sharing a cold prefix alongside 2 unrelated requests: when the last of the 8 was answered, and the time to first token of the 2 others](../../../assets/LN-0025/fig2-beside-others-en.svg)

8 requests sharing a cold 8,000-token prefix plus 2 requests of 2,000 tokens that share nothing with anyone, all sent at once. Qwen4, seconds:

| | Before | After |
|---|---:|---:|
| Last of the 8 answered | 35.71 [33.55..35.72] | 8.65 [8.64..8.65] |
| TTFT of the 2 others | 1.55, 2.61 | 1.54, 2.60 |
| Full answers of the 2 others | 4.61–5.77 | 4.64–5.79 |

Qwen3.5-9B quantized to 4 bits, the same cases. "Exact resume" uses the same flags as Qwen4, 2 runs each; "defaults" are the server's defaults (exact resume off), 1 run each. Seconds:

| Case | Before, exact resume | After, exact resume | Before, defaults | After, defaults |
|---|---:|---:|---:|---:|
| 8,000 × 8 concurrent | 62.82 / 62.85 | 10.90 / 10.90 | 65.97 | 10.53 |
| 8,000 × 4 concurrent | 31.40 / 31.40 | 31.38 / 31.39 | 31.15 | 8.83 |
| 2,000 × 8 concurrent | 16.69 / 16.69 | 7.48 / 8.53 | 14.90 | 5.36 |
| 2,000 × 4 concurrent | 8.31 / 8.31 | 5.27 / 5.30 | 7.71 | 3.64 |
| 4 sharing nothing, concurrent | 31.35 / 31.35 | 31.35 / 31.35 | 31.90 | 31.88 |
| 8 sharing 8,000 alongside 2 others: last of the 8 | 67.37 / 67.36 | 67.42 / 67.44 | 72.24 | 14.62 |
| TTFT of the 2 others | 2.72, 5.03 / 2.72, 5.04 | 2.72, 5.04 / 2.72, 5.04 | 23.07, 23.07 | 6.10, 6.09 |

- Two configurations in the exact-resume columns got no faster (8,000 × 4, and the 8 alongside 2 others). Exact resume (`--exact-resume on`) lets a request resume only from blocks computed with its own chunk boundaries, and with time-based chunk sizes the same prompt is split differently from one request to the next. The requests that waited found no usable blocks when they were admitted and prefilled their whole prompts, in the same time as before (equal in one configuration, 0.06 s longer in the other).
- Sequential requests hit the same limit: before the change, the 8 Qwen3.5 requests sharing 8,000 tokens, sent one by one with time-based chunk sizes, resumed only 0–3,072 tokens each and took 51.5 s in total; with the chunk size fixed at 512 tokens they resumed 7,680 and took 10.7 s.
- With the defaults, every request that waited resumed, and the TTFT of the 2 others went from 23.07 s to 6.09 and 6.10 s.

Answers: sent one by one, where no request waits, the 24 answers of every run are the same as before the change (6 runs of Qwen4 with the head on, 3 with it off, 4 of Qwen3.5). Concurrent requests are computed in the same step as others, and rows computed together round differently than each alone, so an answer depends on which requests share its step. Across the 3 runs before the change, each Qwen4 prompt got 1.0–2.0 different answers on average in the four concurrent cases. Of the 72 answers after the change in those cases, 43 are among the answers the same prompts got before it.

## Method

- **Machine and software**: M3 Ultra 256 GB. The example server of [MLX RT](https://github.com/Keith-CY/mlx-rt), a Rust runtime on [MLX](https://github.com/ml-explore/mlx), in release builds, bound to the loopback address.
- **Models**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) with its prediction head on, and Qwen3.5-9B quantized to 4 bits.
- **Flags**: `--exact-resume on --alone-step-ms 0 --prefix-cache 16`, with a fresh server for each case. The "defaults" runs of Qwen3.5 leave these flags out.
- **Requests**: the cold prefix is synthetic text of 8,000 or 2,000 tokens; each request adds 40 tokens of its own, at temperature 0, generating 16 tokens. "Concurrent" sends the whole group at once; "one by one" sends each request after the previous one has been answered.
- **What is measured**: wall time from the first request sent to the last answer; the prompt tokens prefilled and the number of requests that waited come from the server's counters. The builds before and after the change run in alternation.
- **Whether answers are the same**: compared token by token with the answer to the same request before the change.

## Reproduce

The numbers of this note are in [`data/LN-0025/`](../../../data/LN-0025/); `README.md` there lists the files.

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recurse-submodules https://github.com/Keith-CY/mlx-rt
cd mlx-rt
git checkout 69cc0e2                    # after; "before" is its parent, c002fd6
cargo build --release -p serve          # builds target/release/mlx-rt-serve

./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --alone-step-ms 0 --prefix-cache 16
# chunk size fixed at 512 tokens:
./target/release/mlx-rt-serve --model ../model --port 8080 --exact-resume on --prefix-cache 16 \
    --step-tokens 512 --alone-step-tokens 512
```

Send the requests to `POST /v1/completions`: a text of 8,000 or 2,000 tokens followed by 40 tokens that differ per request, with `temperature` 0 and `max_tokens` 16; 8 or 4 of them at once, or one by one. `POST /tokenize` counts tokens. Restart the server before each case so the prefix is cold. The counters are at `GET /v1/stats`: `prompt_tokens` is the prompt tokens the model prefilled, `followed` the requests that waited.

## Limitations

- **One machine.** Every number comes from an M3 Ultra 256 GB; machines with slower prefill were not measured.
- **Two models, few runs.** Qwen4 numbers are medians of 3 runs; the exact-resume columns of Qwen3.5 have 2 runs each and the defaults columns 1.
- **Synthetic prefixes, sent at the same instant.** No real usage traces were measured, and neither were requests that arrive some time apart.
- **One waiting threshold.** A request waits for at least 8 more blocks; no other value was tried.
- **The two configurations that did not resume are unchanged.** With exact resume and time-based chunk sizes a request that waited may find nothing to resume; making time-based chunk sizes repeatable over a shared prefix has not been done.

## Changelog

- 2026-12-28: first published.
