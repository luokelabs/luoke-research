---
id: LN-0022
title: "Why does Qwen4 decode up to 30% slower with top-k and top-p on?"
subtitle: "Each row sorted 248,320 logits twice. Sorting once and batching rows is 16–22% faster on an M3 Ultra 256 GB, and all 27 seeded outputs are unchanged."
date: 2026-12-28
updated: 2026-12-28
type: 测量
category: model-engineering
confidence: 初步
topics: [Engine performance, Decoding, Concurrency]
models: [Qwen4-35B-A3B-oQ3e-mtp, Qwen3.5-9B-4bit]
hardware: [M3 Ultra 256 GB, M6 32 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/174
  - https://github.com/ml-explore/mlx
supersedes: []
datasets: []
cover: ../../../assets/LN-0022/cover.svg
lang: en
summary: "Decoding benchmarks usually run greedy, but real requests set top-k and top-p. On an M3 Ultra 256 GB, MLX RT's example server decodes Qwen4-35B-A3B 18–30% slower than greedy with both filters on (1, 4 and 8 concurrent requests), because sampling ran row by row and sorted each row's logits twice. Sorting once and batching the rows makes it 16.0–21.8% faster. All 27 seeded single-stream outputs per model are unchanged; to keep that, we rejected a windowed variant that is 0.27 ms per step faster."
---

> A model engineering note from Luoke Labs. Decoding speed is usually benchmarked at temperature 0, but most production requests set sampling parameters. This note asks how much of a decoding step sampling takes, and how much of that can be removed without changing the output.

## Conclusions

- **The cost of sampling grows with concurrency, because sampling ran row by row and sorted each row twice.** On an M3 Ultra 256 GB, Qwen4-35B-A3B at temperature 0.7, top-k 20 and top-p 0.8 decodes 18%, 26% and 30% slower than greedy at 1, 4 and 8 concurrent requests. A row with both filters sorted all 248,320 logits twice; in isolation, sampling 8 rows took 5.12 ms per step, against 0.29 ms for argmax alone.
- **With one sort and batched sampling across rows, both filters on is 16.0%, 20.9% and 21.8% faster on Qwen4 and 3.4%, 9.8% and 20.0% faster on Qwen3.5-9B-4bit (M3 Ultra 256 GB; 1, 4 and 8 concurrent requests).** Sampling 8 rows drops from 5.12 ms to 1.82 ms per step, and greedy speed is unchanged. On an M6 32 GB, measured with a prototype, 4 concurrent requests are 13.9% faster.
- **Outputs are unchanged across every setting and request tested, and we rejected a faster windowed variant to keep it that way.** Served single-stream with a seed, the streamed text is identical before and after in 27 of 27 requests on each model; unit tests over 280 settings on six kinds of logits give bit-identical filtered logits. The one exception, a tie exactly at the top-p cutoff, is in section 5. The windowed variant takes 1.55 ms at 8 rows, 0.27 ms less, but it changes seeded outputs.

## Data

### 1. Cost of sampling

![Decoding speed of Qwen4-35B-A3B at 1, 4 and 8 concurrent requests, greedy vs. both filters on](../../../assets/LN-0022/fig1-sampling-cost-en.svg)

Same server, same prompts; only the sampling parameters in the requests change. Each client generates 200 tokens, and the table reports tokens/s summed across clients. Qwen4-35B-A3B runs with its multi-token prediction (MTP) head on, so a single stream emits 2 tokens per decoding step.

| Setting (Qwen4-35B-A3B, tokens/s) | 1 client | 4 clients | 8 clients |
|---|---|---|---|
| Greedy (temperature 0) | 140.7 | 275.7 | 300.2 |
| Temperature only | 130.3 | 264.3 | 287.1 |
| top-k 20 + top-p 0.8 | 115.7 | 203.4 | 211.6 |

With both filters on, decoding is 18%, 26% and 30% slower than greedy. With temperature alone and no filter, it is 7%, 4% and 4% slower.

Qwen3.5-9B-4bit emits one token per row per step, so its table reports milliseconds per step, which is also milliseconds per token for each client:

| Setting (Qwen3.5-9B-4bit, ms/step) | 1 row | 4 rows | 8 rows |
|---|---|---|---|
| Greedy (temperature 0) | 8.44 | 13.71 | 14.72 |
| Temperature only | 8.49 | 13.92 | 15.22 |
| top-k 20 | 8.77 | 14.63 | 16.77 |
| top-p 0.8 | 8.98 | 15.04 | 17.71 |
| top-k 20 + top-p 0.8 | 9.08–9.18 | 15.70–15.72 | 19.52–19.61 |

The last row shows the range over two runs. Taking 9.08, 15.72 and 19.61, a step with both filters on takes 7.6%, 14.7% and 33% longer than a greedy step; the measured throughput is 118.4 → 110.1, 291.9 → 254.5 and 543.3 → 407.9 tokens/s. At 8 rows, both filters add 4.89 ms to a greedy step; top-k alone adds 2.05 ms and top-p alone 2.99 ms.

On both models, sampling takes a larger share of the step as concurrency rises: the forward pass batches the rows, while sampling, before the change, handled them one at a time.

### 2. Sampling in isolation

![Sampling time per step at 1, 4 and 8 rows for five variants](../../../assets/LN-0022/fig2-sampling-chain-ms-en.svg)

Here sampling runs outside the server, timed on bfloat16 logits of shape `[rows, 248,320]` with top-k 20 and top-p 0.8.

| Variant (ms/step) | 1 row | 4 rows | 8 rows |
|---|---|---|---|
| argmax only | 0.25 | 0.24 | 0.29 |
| Temperature only | 0.34 | 0.57 | 0.69 |
| Before: row by row, two sorts per row | 0.92 | 2.40 | 5.12 |
| After: one sort, batched across rows | 0.71 | 1.15 | 1.82 |
| Windowed variant (inexact, not adopted) | 0.49 | 0.80 | 1.55 |

**Before.** Each sampled row in a step (temperature above zero) was processed on its own: softmax, sort, cumulative sum, noise, argmax. The results were stacked at the end. A row with both top-k and top-p sorted twice: once to find the k-th largest logit, once to order the probabilities. Eight rows took 5.6 times as long as one.

**After.** Two changes:

- The logits are sorted once and both filters use that order: top-k reads the k-th largest logit from it, and top-p accumulates probability along it. With top-k alone the sort is the same as before; with neither filter there is no sort.
- All sampled rows in a step are processed together: one graph over `[rows, vocabulary]`, with each row's temperature, top-k, top-p and min-p as a column. A row that leaves a filter unset gets a value that filters nothing. Each row's noise still depends only on its own seed and token index, not on the rest of the batch.

Greedy rows are untouched; a step with only greedy rows is still a single argmax. This is the default path, with no flag to toggle it.

After the change, eight rows take 2.6 times as long as one, and 36% of the time they took before (5.12 → 1.82 ms); four rows take 48% and one row 77%. The more rows, the larger the saving.

**The windowed variant.** A prototype that preceded the merged version is faster still: everything after the sort runs only on a window of the largest logits, with probabilities computed through logsumexp. It takes 1.55 ms at 8 rows, 0.27 ms less than the merged version (0.35 ms less at 4 rows, 0.22 ms less at 1). Its cumulative probabilities are not bit-identical to those accumulated over the full vocabulary. Checked against the previous logic on bfloat16 logits with many ties, it sampled a different token within 220 trials. The trade-off is a few tenths of a millisecond per step against seeded outputs staying the same, and we chose the outputs: the same seed and the same request produce the same text before and after an upgrade.

### 3. Before and after, end to end

![Decoding speed before and after with both filters on at 1, 4 and 8 concurrent requests, Qwen4-35B-A3B and Qwen3.5-9B-4bit](../../../assets/LN-0022/fig3-before-after-en.svg)

The baseline and the new build alternated: 2 server launches per build, 3 runs per launch, so each configuration has 6 values, reported as median [min–max] in tokens/s summed across clients. In the sampled configurations, "temperature" is temperature 0.7, "top-k" adds top-k 20, "top-p" adds top-p 0.8, and the last row adds both.

Qwen4-35B-A3B (3-bit experts, MTP head on):

| Setting | Clients | Before | After | Change |
|---|---|---|---|---|
| greedy | 1 | 108.0 [102.8–115.9] | 106.3 [104.5–115.7] | −1.6% |
| temperature | 1 | 102.7 [101.7–109.7] | 104.2 [103.2–110.2] | +1.4% |
| top-k | 1 | 99.1 [96.6–104.2] | 101.3 [99.6–106.5] | +2.3% |
| top-p | 1 | 94.5 [69.6–103.5] | 101.8 [94.2–105.8] | +7.7% |
| top-k + top-p | 1 | 87.8 [67.5–98.5] | 101.8 [94.4–106.1] | +16.0% |
| greedy | 4 | 223.5 [143.6–229.6] | 228.2 [224.2–232.1] | +2.1% |
| temperature | 4 | 221.8 [182.2–226.0] | 220.0 [213.7–234.1] | −0.8% |
| top-k | 4 | 196.0 [181.8–204.2] | 212.1 [203.8–218.4] | +8.2% |
| top-p | 4 | 191.2 [177.9–195.1] | 210.8 [206.2–213.8] | +10.2% |
| top-k + top-p | 4 | 172.3 [138.5–174.9] | 208.3 [179.1–213.3] | +20.9% |
| greedy | 8 | 249.6 [179.7–253.3] | 247.0 [245.2–252.3] | −1.0% |
| temperature | 8 | 237.9 [164.3–240.0] | 239.4 [237.4–242.2] | +0.7% |
| top-k | 8 | 209.6 [192.5–215.3] | 222.4 [171.2–224.9] | +6.1% |
| top-p | 8 | 189.4 [184.9–198.1] | 217.2 [188.1–220.2] | +14.7% |
| top-k + top-p | 8 | 175.5 [171.5–179.4] | 213.7 [211.2–220.3] | +21.8% |

Qwen3.5-9B-4bit:

| Setting | Clients | Before | After | Change |
|---|---|---|---|---|
| greedy | 1 | 114.7 [112.5–117.2] | 115.5 [97.1–118.0] | +0.7% |
| temperature | 1 | 113.8 [105.4–116.9] | 114.2 [93.0–116.1] | +0.3% |
| top-k | 1 | 111.7 [98.7–114.3] | 113.4 [106.3–114.1] | +1.5% |
| top-p | 1 | 108.0 [88.1–111.2] | 110.7 [96.9–111.7] | +2.5% |
| top-k + top-p | 1 | 107.2 [91.2–108.7] | 110.9 [109.7–111.4] | +3.4% |
| greedy | 4 | 289.6 [277.2–293.0] | 290.6 [280.3–292.9] | +0.3% |
| temperature | 4 | 285.5 [275.7–287.9] | 286.6 [275.3–289.4] | +0.4% |
| top-k | 4 | 271.1 [262.6–273.2] | 281.0 [270.8–281.9] | +3.6% |
| top-p | 4 | 264.4 [248.1–266.7] | 275.1 [264.5–276.0] | +4.0% |
| top-k + top-p | 4 | 250.5 [242.4–255.2] | 274.9 [262.7–275.8] | +9.8% |
| greedy | 8 | 525.3 [502.7–540.2] | 530.8 [511.4–540.9] | +1.1% |
| temperature | 8 | 502.0 [481.8–514.1] | 523.5 [509.5–528.5] | +4.3% |
| top-k | 8 | 440.2 [394.9–474.5] | 499.1 [487.1–510.1] | +13.4% |
| top-p | 8 | 438.1 [394.0–451.7] | 485.2 [470.1–496.1] | +10.8% |
| top-k + top-p | 8 | 403.4 [377.6–405.9] | 484.0 [470.6–492.5] | +20.0% |

From these two tables, the gap between both filters on and greedy on the same build:

| Model | Clients | Before | After |
|---|---|---|---|
| Qwen4-35B-A3B | 1 | −18.7% | −4.2% |
| Qwen4-35B-A3B | 4 | −22.9% | −8.7% |
| Qwen4-35B-A3B | 8 | −29.7% | −13.5% |
| Qwen3.5-9B-4bit | 1 | −6.5% | −4.0% |
| Qwen3.5-9B-4bit | 4 | −13.5% | −5.4% |
| Qwen3.5-9B-4bit | 8 | −23.2% | −8.8% |

What the tables show:

- Configurations with both filters gain the most: +16.0%, +20.9% and +21.8% on Qwen4 at 1, 4 and 8 clients, and +3.4%, +9.8% and +20.0% on Qwen3.5. At 4 and 8 clients, the minimum after the change is above the maximum before it.
- Single-filter configurations are faster too: at 8 clients, top-k gains 6.1% and top-p 14.7% on Qwen4, and 13.4% and 10.8% on Qwen3.5. These configurations sort as often as before, so the gain comes from batching the rows.
- The gain is small at 1 client and large at higher concurrency: on Qwen3.5 it goes from +3.4% at 1 client to +20.0% at 8.
- Greedy configurations move between −1.6% and +2.1%, within each configuration's own min–max range; greedy runs the same code as before. Temperature-only configurations move between −0.8% and +4.3%. No configuration is slower by more than its range.
- After the change, both filters on is 4.2–13.5% slower than greedy on Qwen4 and 4.0–8.8% slower on Qwen3.5, down from 18.7–29.7% and 6.5–23.2%.

### 4. M6 32 GB

The M6 32 GB measurements use the prototype flag that preceded the merged version (one sort for both filters), on Qwen4-35B-A3B with all experts in memory. Each configuration has 6 values, reported as median [min–max] in tokens/s.

| Clients | Greedy | top-k + top-p, before | top-k + top-p, prototype | Prototype vs. before |
|---|---|---|---|---|
| 1 | 61.0 [55.5–63.0] | 54.3 [52.2–54.9] | 55.5 [53.9–56.7] | +2.2% |
| 4 | 115.0 [113.3–121.6] | 97.2 [92.7–98.1] | 110.7 [105.8–115.4] | +13.9% |

On the M6, both filters on was 11% slower than greedy at 1 client and 15.5% slower at 4 before the change. At 4 clients the prototype is 13.9% faster than the baseline, the two ranges do not overlap, and it is 4% short of greedy. At 1 client it is 2.2% faster and the ranges overlap. For one seeded 120-token request, the prototype emits the same tokens as the baseline, and the same tokens across both server launches.

### 5. Output equivalence

The unit tests keep the previous per-row code in the test module as the reference:

- 280 settings: top-k unset, 0, 1, 2, 20, V−1, V and V+7 (V is the vocabulary size); top-p unset, 1, 0.95, 0.8, 0.3, 1e-6 and 0; min-p unset, 0, 0.05, 0.5 and 1; four temperatures.
- Six kinds of logits: bfloat16, float32, rounded to half-integers (ties everywhere), all equal, a single peak, half at negative infinity.
- Vocabulary sizes of 257, 4,096 and 248,320; 8-row batches with mixed settings and 3-row batches with one setting.
- Result: the filtered logits are bit-identical to each row computed alone, and the sampled tokens match each row computed alone, including rows with penalties and greedy rows in the same batch.

Seeded outputs compared through the server: a single stream, 160 tokens per request, three prompts (English, Chinese, code) times nine settings (temperature only; top-k; top-p; both; both plus min-p at temperature 1; top-p at temperature 1.5; min-p at temperature 1.2; both plus repetition and presence penalties; temperature 0 plus a repetition penalty), for 27 requests per model.

| Model | Comparison | Requests | Identical outputs |
|---|---|---|---|
| Qwen4-35B-A3B | before vs. after | 27 | 27 |
| Qwen3.5-9B-4bit | before vs. after | 27 | 27 |
| Qwen4-35B-A3B | before, repeated on one server | 27 | 24 |
| Qwen4-35B-A3B | after, repeated on one server | 27 | 24 |
| Qwen3.5-9B-4bit | before, repeated on one server | 27 | 27 |
| Qwen3.5-9B-4bit | after, repeated on one server | 27 | 27 |

On Qwen4, 3 requests repeated on the same server differ from their first run. They are the three temperature-only requests, on the baseline and the new build alike: the second run resumes from the prefix cache.

One case does keep different tokens before and after, and a dedicated test pins it down: tokens whose logits differ but whose float32 probabilities are exactly equal, sitting right at the top-p cutoff. The previous code kept an arbitrary one of them; the new code keeps the one with the higher logit. The number of tokens kept is the same.

The change also fixes a bug: a `top_k` larger than `i32::MAX` used to wrap to a negative number and index out of bounds; it now filters nothing, like any k at or above the vocabulary size.

## Method

- **Software**: `mlx-rt-serve`, the example server of [MLX RT](https://github.com/Keith-CY/mlx-rt), a Rust runtime built on [MLX](https://github.com/ml-explore/mlx). The change is [Keith-CY/mlx-rt#174](https://github.com/Keith-CY/mlx-rt/pull/174), in `crates/mlx-rt/src/serve/sample.rs`. In section 3, "before" is `main` at `d04273c` and "after" is that pull request's branch; section 1 was measured on `main` at `cdf7751`.
- **Models**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) (3-bit experts, MTP head on, the server's defaults) and `mlx-community/Qwen3.5-9B-4bit`.
- **Hardware**: M3 Ultra 256 GB; M6 32 GB (macOS 27.0.1).
- **Decoding speed**: one streaming request per client, 200 tokens (ignoring the end-of-sequence token), tokens/s from the first token to the last, summed across clients. 1, 4 and 8 clients send concurrently.
- **Sampling settings**: sampled configurations use temperature 0.7, top-k 20 and top-p 0.8; greedy is temperature 0.
- **Repeats**: section 1 reports the median of 3 runs per configuration. In section 3 the two builds alternated, 2 server launches per build with 3 runs each, for 6 values per configuration, reported as median and min–max. Section 4 also has 6 values per configuration.
- **Microbenchmark**: a small program that only samples, fed bfloat16 logits of shape `[rows, 248,320]`; it times graph construction, evaluation and read-back together and reports the median of 200 runs.
- **Output comparison**: the unit tests are described in section 5; the served comparison is one streaming request with a fixed seed, compared chunk by chunk.
- **Sections 1 and 3 use different prompts**: they also use different builds, so their absolute numbers are not comparable; within a section the prompts are the same.

## Reproduce

The data is in [`data/LN-0022/`](../../../data/LN-0022/); the `README.md` there describes the files. The third table of section 3 can be recomputed from `before-after.csv`:

```python
import csv
rows = list(csv.DictReader(open("data/LN-0022/before-after.csv")))
cell = {(r["model"], r["setting"], r["clients"]): r for r in rows}
for model in ("Qwen4-35B-A3B-oQ3e-mtp", "Qwen3.5-9B-4bit"):
    for clients in ("1", "4", "8"):
        greedy = cell[model, "greedy", clients]
        both = cell[model, "top-k + top-p", clients]
        for side in ("before", "after"):
            key = side + "_tokens_per_s"
            print(model, clients, side, round(100 * (float(both[key]) / float(greedy[key]) - 1), 1))
```

Build the server before and after the change (requires Apple silicon, macOS 14 or later, Xcode with the Metal toolchain, CMake and Rust 1.85 or later; the first build compiles MLX from source):

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recurse-submodules https://github.com/Keith-CY/mlx-rt
cd mlx-rt
git checkout d04273c          # before; for after use a555643 (the commit that merged #174)
cargo run --release -p serve -- --model ../model
# the server listens on 127.0.0.1:8080
```

A seeded streaming request with sampling:

```bash
HOST=127.0.0.1
curl -N "http://$HOST:8080/v1/chat/completions" -H 'Content-Type: application/json' -d '{
  "messages": [{"role": "user", "content": "Why is the sky blue?"}],
  "max_tokens": 200, "ignore_eos": true, "stream": true,
  "temperature": 0.7, "top_k": 20, "top_p": 0.8, "seed": 7
}'
```

For greedy, set `temperature` to 0 and drop `top_k` and `top_p`. For N concurrent requests, send N of these at once, time each from its first token to its last, and sum the tokens/s. To compare outputs, send both builds the same request with a `seed` and compare the streamed text chunk by chunk.

The unit tests (the reference implementation and all the settings are in the test module of `sample.rs`):

```bash
git checkout a555643
cargo test -p mlx-rt filters_keep_what_a_row_alone_keeps
cargo test -p mlx-rt tokens_are_those_of_the_rows_alone
cargo test -p mlx-rt different_scores_of_one_probability
```

## Limitations

- **The M6 numbers come from the prototype.** The M6 32 GB was measured with the prototype flag that preceded the merged version; the merged code was not re-measured there, and only Qwen4 at 1 and 4 clients was measured.
- **The machine had other load.** On the M3 Ultra, a compile job ran alongside the first baseline server launch, so the minimums of several baseline configurations are low (for example 69.6, 143.6 and 164.3); each configuration reports the median of 6 values.
- **One set of sampling settings.** All speed tables use temperature 0.7, top-k 20 and top-p 0.8 with 200 tokens per client; the gain from min-p alone is not broken out.
- **Two models.** The microbenchmark used a single vocabulary size, 248,320; other vocabulary sizes were not timed.
- **The served output comparison is single-stream.** Seeded text under concurrent requests was not compared through the server; mixed multi-row batches are covered by the unit tests.
- **The cost of penalties is not measured.** Repetition and presence penalties appear only in the output comparison; their effect on speed was not measured.

## Changelog

- 2026-12-28: first published.
- 2026-12-28: the conclusion "answers are unchanged" now reads "across every setting and request tested" and points to the one exception recorded in section 5.
- 2026-12-28: shortened the summary and conclusions; English text rewritten with standard terminology.
