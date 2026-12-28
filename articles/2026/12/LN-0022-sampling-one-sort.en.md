---
id: LN-0022
title: "Why is Qwen4 up to 30% slower once top-k and top-p are on?"
subtitle: "Each row sorted 248,320 scores twice; with one sort, both filters on is 16–22% faster on an M3 Ultra 256 GB and seeded streams are unchanged in 27 of 27."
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
summary: "Decode speed is usually benchmarked greedy, at temperature 0, while most real requests carry temperature, top-k and top-p. On an M3 Ultra 256 GB, MLX RT's example server running Qwen4-35B-A3B decodes 18%, 26% and 30% slower than greedy with both filters on (1, 4 and 8 clients). Sampling ran row by row, and each row sorted about 248 thousand scores twice: at 8 rows that part took 5.12 ms a step, against 0.29 ms for argmax alone. Sorting the scores once, letting both filters read that order, and drawing the rows of a step in one chain brings it to 1.82 ms; with both filters on Qwen4 is 16.0%, 20.9% and 21.8% faster and Qwen3.5-9B 3.4%, 9.8% and 20.0%. Answers are unchanged: unit tests over 280 settings on six kinds of logits are bit-equal, and seeded streams match in 27 of 27 on both models. A variant that sums probabilities over a window of the highest scores only is faster (1.55 ms), but its sums are not bit-equal to those over the whole vocabulary and seeded answers would change, so it was not taken."
---

> A model engineering note from Luoke Labs. Decode speed is normally measured at temperature 0, yet requests in practice mostly come with sampling parameters. This note measures how much of a step sampling itself takes and where that time goes, then records a change that keeps answers the same, its effect on two models, and why a faster variant that changes answers was left out.

## Conclusions

- **Sampling's share of a step grows with the number of clients.** On an M3 Ultra 256 GB, Qwen4-35B-A3B at temperature 0.7, top-k 20 and top-p 0.8 decodes 18%, 26% and 30% slower than greedy (1, 4 and 8 clients: 140.7 → 115.7, 275.7 → 203.4 and 300.2 → 211.6 tokens/s). Qwen3.5-9B-4bit spends 7.6%, 14.7% and 33% more time per step (1, 4 and 8 rows).
- **The time goes to working row by row and sorting each row twice.** Before the change, the rows of a step that draw were computed one after another, and a row with both top-k and top-p sorted the scores of the whole vocabulary twice. Timed alone on scores of shape `[rows, 248,320]`, that part takes 0.92, 2.40 and 5.12 ms a step (1, 4 and 8 rows); argmax alone takes 0.25, 0.24 and 0.29 ms.
- **With one sort and one chain for the rows, Qwen4 is 16.0%, 20.9% and 21.8% faster with both filters on.** The sampling part drops to 0.71, 1.15 and 1.82 ms. Under the same settings Qwen3.5-9B-4bit is 3.4%, 9.8% and 20.0% faster. Greedy speed is the same. On an M6 32 GB, measured with a prototype, 4 clients are 13.9% faster.
- **Answers are unchanged across every setting and request tested.** Unit tests keep the previous per-row code as the reference: over 280 settings on six kinds of logits the masked scores are bit-equal and the drawn tokens are the same. Served and seeded, the streamed text before and after is identical in 27 of 27 requests on Qwen4 and on Qwen3.5. The one case that keeps different tokens, a tie exactly at the top-p line, is in section 5.
- **A faster window variant changes answers and was not taken.** Summing probabilities over a window of the highest scores only takes 1.55 ms at 8 rows, 0.27 ms less than what was merged; its cumulative sums are not bit-equal to those over the whole vocabulary, and against the previous logic it drew a different token within 220 rounds.

## Data

### 1. What sampling costs

![Decode speed of Qwen4-35B-A3B at 1, 4 and 8 clients, greedy and with both filters on](../../../assets/LN-0022/fig1-sampling-cost-en.svg)

Same server, same prompts; only the sampling parameters of the requests change. Each client gets 200 tokens, and the table sums tokens/s over the clients. Qwen4-35B-A3B runs with its prediction head, so a single stream gets 2 tokens a step.

| Setting (Qwen4-35B-A3B, tokens/s) | 1 client | 4 clients | 8 clients |
|---|---|---|---|
| Greedy (temperature 0) | 140.7 | 275.7 | 300.2 |
| Temperature only | 130.3 | 264.3 | 287.1 |
| top-k 20 plus top-p 0.8 | 115.7 | 203.4 | 211.6 |

With both filters on, decode speed is 18%, 26% and 30% below greedy. With temperature alone and no filter, it is 7%, 4% and 4% below.

Qwen3.5-9B-4bit produces one token per row per step, so the table gives milliseconds per step, which is milliseconds per token for each client:

| Setting (Qwen3.5-9B-4bit, ms/step) | 1 row | 4 rows | 8 rows |
|---|---|---|---|
| Greedy (temperature 0) | 8.44 | 13.71 | 14.72 |
| Temperature only | 8.49 | 13.92 | 15.22 |
| top-k 20 | 8.77 | 14.63 | 16.77 |
| top-p 0.8 | 8.98 | 15.04 | 17.71 |
| top-k 20 plus top-p 0.8 | 9.08–9.18 | 15.70–15.72 | 19.52–19.61 |

The last row holds the values of two rounds. Taking 9.08, 15.72 and 19.61, a step with both filters on takes 7.6%, 14.7% and 33% longer than a greedy one; the measured tokens/s are 118.4 → 110.1, 291.9 → 254.5 and 543.3 → 407.9. At 8 rows both filters add 4.89 ms to a greedy step; top-k alone adds 2.05 ms and top-p alone 2.99 ms.

On both models sampling takes a larger share as clients are added: the model's forward pass batches the rows, while sampling before the change ran row by row.

### 2. The sampling part timed alone

![Milliseconds per step of the sampling part at 1, 4 and 8 rows, five variants](../../../assets/LN-0022/fig2-sampling-chain-ms-en.svg)

Sampling taken out of the server and timed on bfloat16 scores of shape `[rows, 248,320]`, with top-k 20 plus top-p 0.8.

| Variant (ms/step) | 1 row | 4 rows | 8 rows |
|---|---|---|---|
| argmax only | 0.25 | 0.24 | 0.29 |
| Temperature only | 0.34 | 0.57 | 0.69 |
| Before: row by row, two sorts a row | 0.92 | 2.40 | 5.12 |
| After: one sort, one chain for the rows | 0.71 | 1.15 | 1.82 |
| Window variant (inexact, not taken) | 0.49 | 0.80 | 1.55 |

**Before.** The rows of a step that draw (temperature above zero) were computed one after another, each with its own softmax, sort, cumulative sum, noise and argmax, and stacked at the end. A row with both top-k and top-p sorted twice: once to find the k-th score, once to order the probabilities. Eight rows took 5.6 times as long as one.

**After.** Two changes:

- The scores are sorted once and both filters read that order: the k-th score is taken from it, and the cumulative probability is summed along it. With top-k alone the scores are sorted as before; with neither filter nothing is sorted.
- The rows of a step that draw are computed together: one chain over `[rows, vocabulary]`, with each row's temperature, top-k, top-p and min-p as a column. A row without some filter gets a value that filters nothing. Each row's noise still depends only on its seed and token index, whatever else is in the batch.

Greedy rows are untouched; a step with only greedy rows is still a single argmax. This is the default path and has no switch.

After the change eight rows take 2.6 times as long as one, and 36% of the time they took before (5.12 → 1.82 ms); four rows take 48% and one row 77%. The more rows, the larger the saving.

**The window variant.** The prototype that preceded the final version is faster: everything after the sort runs over a window of the highest scores only, with probabilities from logsumexp. It takes 1.55 ms at 8 rows, 0.27 ms less than the merged version (0.35 less at 4 rows, 0.22 less at 1). Its cumulative probabilities are not bit-equal to those summed over the whole vocabulary. Run against the previous logic on bfloat16 scores with many ties, it drew a different token within 220 rounds. The trade-off is a few tenths of a millisecond a step against seeded answers staying the same, and the choice here was the same answers: the same seed and the same request give the same text before and after an upgrade.

### 3. Before and after, through the server

![Decode speed before and after with both filters on, 1, 4 and 8 clients, Qwen4-35B-A3B and Qwen3.5-9B-4bit](../../../assets/LN-0022/fig3-before-after-en.svg)

The servers before and after the change ran in turns, 2 servers each with 3 repeats, giving 6 values a cell, written as median [min–max] in tokens/s summed over the clients. Sampled cells: "temperature" is temperature 0.7; "top-k" adds top-k 20; "top-p" adds top-p 0.8; the last row adds both.

Qwen4-35B-A3B (3-bit experts, prediction head on):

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

From these two tables, both filters on against greedy on the same build:

| Model | Clients | Before | After |
|---|---|---|---|
| Qwen4-35B-A3B | 1 | −18.7% | −4.2% |
| Qwen4-35B-A3B | 4 | −22.9% | −8.7% |
| Qwen4-35B-A3B | 8 | −29.7% | −13.5% |
| Qwen3.5-9B-4bit | 1 | −6.5% | −4.0% |
| Qwen3.5-9B-4bit | 4 | −13.5% | −5.4% |
| Qwen3.5-9B-4bit | 8 | −23.2% | −8.8% |

What the tables show:

- The cells with both filters gain the most: +16.0%, +20.9% and +21.8% on Qwen4 at 1, 4 and 8 clients, and +3.4%, +9.8% and +20.0% on Qwen3.5. In the 4- and 8-client cells the lowest value after is above the highest value before.
- Cells with one filter are faster too: at 8 clients top-k gains 6.1% and top-p 14.7% on Qwen4, and 13.4% and 10.8% on Qwen3.5. These cells sort as often as before, so the gain comes from computing the rows together.
- The gain is small for one client and large for several: on Qwen3.5 from +3.4% at 1 client to +20.0% at 8.
- Greedy cells lie between −1.6% and +2.1%, inside each cell's own min–max range; greedy runs the same code as before. Temperature-only cells lie between −0.8% and +4.3%. No cell is slower beyond its range.
- After the change, both filters are 4.2–13.5% slower than greedy on Qwen4 and 4.0–8.8% slower on Qwen3.5, compared with 18.7–29.7% and 6.5–23.2% before.

### 4. M6 32 GB

The M6 32 GB was measured with the prototype switch that preceded the final version (one sort for both filters), on Qwen4-35B-A3B with all experts in memory. Six values a cell, median [min–max], tokens/s.

| Clients | Greedy | top-k + top-p, before | top-k + top-p, prototype | Prototype against before |
|---|---|---|---|---|
| 1 | 61.0 [55.5–63.0] | 54.3 [52.2–54.9] | 55.5 [53.9–56.7] | +2.2% |
| 4 | 115.0 [113.3–121.6] | 97.2 [92.7–98.1] | 110.7 [105.8–115.4] | +13.9% |

On the M6, both filters on was 11% below greedy with 1 client and 15.5% below with 4 before the change. With 4 clients the prototype is 13.9% faster than before, the two ranges do not overlap, and it is 4% short of greedy. With 1 client it is 2.2% faster and the ranges overlap. For one seeded request of 120 tokens, the prototype's tokens are the same as before the change, and the same on both servers.

### 5. Answers

The unit tests keep the previous per-row code in the test module as the reference:

- 280 settings: top-k unset, 0, 1, 2, 20, V−1, V and V+7 (V is the vocabulary size); top-p unset, 1, 0.95, 0.8, 0.3, 1e-6 and 0; min-p unset, 0, 0.05, 0.5 and 1; four temperatures.
- Six kinds of logits: bfloat16, float32, rounded to halves (ties everywhere), all equal, one peak, half at minus infinity.
- Vocabularies of 257, 4,096 and 248,320; mixed batches of 8 rows and same-setting batches of 3.
- Result: the masked scores are bit-equal to each row computed alone; the drawn tokens are those of each row alone, including rows with penalties and greedy rows in the same batch.

Seeded streams compared through the server: one stream, 160 tokens a request, three prompts (English, Chinese, code) times nine settings (temperature only; top-k; top-p; both; both plus min-p at temperature 1; top-p at temperature 1.5; min-p at temperature 1.2; both plus repetition and presence penalties; temperature 0 plus a repetition penalty), 27 requests a model.

| Model | Comparison | Requests | Identical streams |
|---|---|---|---|
| Qwen4-35B-A3B | before vs. after | 27 | 27 |
| Qwen3.5-9B-4bit | before vs. after | 27 | 27 |
| Qwen4-35B-A3B | before, repeated on one server | 27 | 24 |
| Qwen4-35B-A3B | after, repeated on one server | 27 | 24 |
| Qwen3.5-9B-4bit | before, repeated on one server | 27 | 27 |
| Qwen3.5-9B-4bit | after, repeated on one server | 27 | 27 |

On Qwen4, 3 requests repeated on the same server differ from their first run. They are the three temperature-only requests, before and after alike: the second run resumes from the prefix cache.

One case keeps different tokens before and after, and has its own test: tokens whose scores differ but whose float32 probabilities are exactly equal, lying right at the top-p line. The previous code kept an arbitrary one of them; the new code keeps the higher score. The number kept is the same.

One fix is included: a `top_k` larger than `i32::MAX` used to wrap to a negative number and index out of range; it now filters nothing, like any k at or beyond the vocabulary size.

## Method

- **Software**: `mlx-rt-serve`, the example server of [MLX RT](https://github.com/Keith-CY/mlx-rt), a Rust runtime on [MLX](https://github.com/ml-explore/mlx). The change is [Keith-CY/mlx-rt#174](https://github.com/Keith-CY/mlx-rt/pull/174), in `crates/mlx-rt/src/serve/sample.rs`. In section 3, "before" is `main` at `d04273c` and "after" is that pull request's branch; section 1 was measured on `main` at `cdf7751`.
- **Models**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) (3-bit experts, prediction head on, the server's defaults) and `mlx-community/Qwen3.5-9B-4bit`.
- **Machines**: M3 Ultra 256 GB; M6 32 GB (macOS 27.0.1).
- **Speed**: one streamed request per client, 200 tokens (not stopping at the end token), tokens/s from the first token to the last, summed over the clients. 1, 4 and 8 clients send at once.
- **Sampling settings**: sampled cells use temperature 0.7, top-k 20 and top-p 0.8; greedy is temperature 0.
- **Repeats**: section 1 is the median of 3 runs a cell. In section 3 the two builds ran in turns, 2 servers each with 3 repeats, 6 values a cell, reported as median and min–max. Section 4 also has 6 values a cell.
- **Timing alone**: a small program that only samples, fed bfloat16 scores of shape `[rows, 248,320]`, timing the building of the chain, its evaluation and the read-back together; median of 200.
- **Answers**: the unit tests are described in section 5; the served comparison is one streamed request with a fixed seed, compared chunk by chunk.
- **The two sets of numbers use different prompts**: sections 1 and 3 use different prompts and different builds, so their absolute values cannot be compared with each other; within a section the prompts are the same.

## Reproduce

The data is in [`data/LN-0022/`](../../../data/LN-0022/); `README.md` there lists the files. The third table of section 3 can be recomputed from `before-after.csv`:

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

Build the server before and after the change (Apple silicon, macOS 14 or later, Xcode with the Metal toolchain, CMake, Rust 1.85 or later; the first build compiles MLX from source):

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recurse-submodules https://github.com/Keith-CY/mlx-rt
cd mlx-rt
git checkout d04273c          # before; for after use a555643 (the commit that merged #174)
cargo run --release -p serve -- --model ../model
# the server listens on 127.0.0.1:8080
```

A sampled, seeded, streamed request:

```bash
HOST=127.0.0.1
curl -N "http://$HOST:8080/v1/chat/completions" -H 'Content-Type: application/json' -d '{
  "messages": [{"role": "user", "content": "Why is the sky blue?"}],
  "max_tokens": 200, "ignore_eos": true, "stream": true,
  "temperature": 0.7, "top_k": 20, "top_p": 0.8, "seed": 7
}'
```

For greedy, set `temperature` to 0 and drop `top_k` and `top_p`. N clients means N such requests sent at once, each timed from its first token to its last, with the tokens/s summed. To compare answers, send both builds the same request with a `seed` and compare the streamed text chunk by chunk.

The unit tests (the reference code and all the settings are in the test module of `sample.rs`):

```bash
git checkout a555643
cargo test -p mlx-rt filters_keep_what_a_row_alone_keeps
cargo test -p mlx-rt tokens_are_those_of_the_rows_alone
cargo test -p mlx-rt different_scores_of_one_probability
```

## Limitations

- **The M6 numbers are the prototype's.** The M6 32 GB was measured with the prototype switch that preceded the final version; the merged code was not measured again on the M6, and only Qwen4 at 1 and 4 clients was measured there.
- **The machine had other load.** On the M3 Ultra, a compile ran beside the first "before" server, so the minima of several "before" cells are low (for example 69.6, 143.6 and 164.3); each cell reports the median of 6 values.
- **One set of sampling settings.** All speed tables use temperature 0.7, top-k 20 and top-p 0.8 with 200 tokens a client; the gain from min-p alone is not listed separately.
- **Two models.** The stand-alone timing used the one vocabulary size of 248,320; other vocabulary sizes were not timed.
- **The served answer comparison is single-stream.** Seeded text with several clients at once was not compared through the server; mixed batches of several rows are covered by the unit tests.
- **The cost of penalties is not included.** Repetition and presence penalties appear only in the answer comparison; their speed was not measured.

## Changelog

- 2026-12-28: first published.
- 2026-12-28: the conclusion "answers are unchanged" now reads "across every setting and request tested" and points to the one exception recorded in section 5.
