---
id: LN-0024
title: "How many tokens should Qwen4 predict per decoding step?"
subtitle: "M3 Ultra 256 GB: a second draft token only at confidence ≥ 0.7 and with one active request lifts decoding from 132 to 138 tokens/s; rechecked on an M6 32 GB."
date: 2026-12-28
updated: 2026-12-28
type: 测量
category: model-engineering
confidence: 初步
topics: [Engine performance, Decoding, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp]
hardware: [M3 Ultra 256 GB, M6 32 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/165
  - https://github.com/ml-explore/mlx
supersedes: []
datasets: []
cover: ../../../assets/LN-0024/cover.svg
lang: en
summary: "Qwen4-35B-A3B ships with a multi-token prediction (MTP) head that drafts upcoming tokens for the next decoding step to verify. How many should it draft? Another draft token pays off only if its marginal cost is below the current average time per token: 7.58 ms with one draft, 5.6 ms for a second draft gated at confidence ≥ 0.7, 18 ms for a third. With that gate and a single active request, MLX RT decodes at 138 tokens/s instead of 132 on an M3 Ultra 256 GB."
---

> A model engineering note from Luoke Labs. How many tokens should Qwen4-35B-A3B's multi-token prediction (MTP) head draft per decoding step? We measure two changes in MLX RT: a shorter code path for the two-position decoding step, and a confidence threshold that decides whether to draft a second token.

Two terms first. The **MTP head** is a small module that ships with the model: while a decoding step computes the current token, the head drafts the next one. The **positions in a step** are the tokens that step takes as input. Without the head, a step processes 1 position and emits 1 token. With 1 draft token, the next step processes 2 positions: the token already committed and the draft. If the token the model selects at the first position matches the draft, the draft is accepted, the output at the second position is valid, and the step emits 2 tokens. With 2 draft tokens the next step processes 3 positions and emits up to 3. Positions computed after a rejected draft are discarded.

## Conclusions

- **Drafting another token raises throughput only if its marginal cost is below the current average time per token, so the default now drafts a second token only at confidence ≥ 0.7 and with a single active request: 132 → 138 tokens/s.** On an M3 Ultra 256 GB, with 48 chat prompts sent one at a time, each emitted token costs 7.58 ms with one draft token. A second draft gated at 0.7 adds tokens at 5.6 ms each, the further tokens gained by dropping the threshold cost 11.4 ms each, and those from a third draft cost 18 ms each, which is why two draft tokens with no threshold (135.2 tokens/s) and three (125.7, slower than one) both lose to the default. With four concurrent requests, drafting a second token regardless of load drops throughput from 100.3 to 88.6 tokens/s, hence the single-request condition. On an M6 32 GB the same default is fastest on 12 prompts (66.0 vs 64.2 tokens/s) and level with one draft token on 24.
- **Running the two-position decoding step on the prefill convolution kernel lifts decoding from 128 to 132 tokens/s, and all 48 temperature-0 answers tested keep the same text.** In the example program the two-position step drops from 12.45 to 11.98 ms, while steps of 1, 3 and 4 positions move by at most 0.05 ms. Through the server, with the experts in memory and one request at a time, the step drops from 14.00 to 13.56 ms.
- **Under the new default, 16 of 48 temperature-0 answers differ from those with one draft token; every emitted token is still the model's own choice.** A three-position step rounds differently from a two-position step, so the scores at a given position differ slightly and a different token can be selected. One draft token vs MTP off already differs on 35 of 48.

## Data

### 1. The two-position decoding step

![Decoding speed through the server in three stages: 127.8 and 128.1 before, 132.3, 131.8 and 131.6 with the two-position step on the prefill kernel, 137.7 and 138.0 tokens/s with a confidence-gated second draft token; tokens per step and step time on the right](../../../assets/LN-0024/fig1-three-steps-en.svg)

The model's gated delta layers run a convolution across the positions a step processes. During prefill a chunk has many positions, and a dedicated kernel handles this convolution. During decoding, that kernel was used only for steps with three or more positions. The two-position step took a different path: a concatenation, MLX's convolution, the activation, and the copies between them. A step is a chain of GPU kernels, each waiting on the output of the previous one. The two-position step had 885 such waits; the three-position step had only 764. With 1 draft token nearly every step has two positions, so the most common step was taking the longest path.

The change routes the two-position step through the same kernel (`GatedDelta::convolve`). Its output is bit-identical to that of the operations it replaces.

Median step time in the example program, 240 steps after a 1,024-token prompt, two runs each (ms):

| Positions per step | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Before | 10.41 | 12.45 | 13.86 | 15.30 |
| After | 10.38 | 11.98 | 13.84 | 15.32 |
| Before, MTP on | 11.29 | 13.49 | 14.97 | 16.63 |
| After, MTP on | 11.31 | 13.05 | 14.92 | 16.62 |

- The two-position step is 0.47 ms faster without the MTP head and 0.44 ms faster with it; steps of 1, 3 and 4 positions move by at most 0.05 ms.
- After the change, with MTP on, each additional position adds 1.74, 1.87 and 1.70 ms, three similar increments. Before, going from 1 to 2 positions added 2.20 ms and from 2 to 3 only 1.48 ms.
- With the experts left on disk (`--experts-dir`) and MTP on, steps of 1, 2 and 3 positions take 23.6, 30.7 and 35.2 ms, down from 23.6, 31.2 and 35.3 ms.
- Peak memory is unchanged: 18.2 GB of MLX memory in the example program (18.7 GB with MTP on) and 28.2 GB on the 100-request benchmark.
- We also tried one thread per row for the packed matrix products of 2 to 4 rows, replacing the MLX product that reads the matrix once. With MTP on, steps of 2, 3 and 4 positions took 14.1, 17.5 and 20.5 ms, against 13.1, 14.9 and 16.6 ms. It was slower, so we dropped it.

### 2. Through the server: how many draft tokens, and at what confidence

![Left: tokens/s for each configuration with one request at a time; a second draft token at a confidence threshold of 0.7 is fastest, and three draft tokens are slower than one. Right: tokens/s with four concurrent requests](../../../assets/LN-0024/fig2-how-many-en.svg)

The head can keep going and draft the token after its own draft (`--num-draft-tokens` above 1). Each additional draft token costs one more pass of the head and one more position in the next step, and both are wasted if the draft is rejected. In earlier measurements a second draft token did very little for a single request and slowed down concurrent requests, so the default was one.

This change adds two conditions. `--mtp-further-from <0..1>` is a confidence threshold: the head drafts a second token only if the probability it assigned to its first draft is at least this value. The step computes that probability anyway, so the check is free. `--mtp-further-among <n>` limits concurrency: the head drafts a second token only while the server has at most that many active requests. When the MTP head is the only source of drafts, the default is now 2 draft tokens, a threshold of 0.7, and a single active request.

48 chat prompts at temperature 0, up to 256 tokens each, sent one at a time. The tokens/s column lists one number per server run:

| Configuration | Tokens per step | Step time (ms) | Tokens/s |
|---|---|---|---|
| Before, 1 draft token (default at the time) | 1.79 | 14.00 | 127.8, 128.1 |
| After, 1 draft token | 1.79 | 13.56 | 132.3, 131.8, 131.6 |
| After, 2 draft tokens, threshold 0.7 (current default) | 2.17 | 15.7 | 137.7, 138.0 |
| Before, 2 draft tokens, no threshold | 2.25 | 16.65 | 134.8 |
| After, 2 draft tokens, no threshold | 2.25 | 16.61 | 135.2 |
| After, 2 draft tokens, threshold 0.5 | 2.22 | 16.3 | 136.4 |
| After, 2 draft tokens, threshold 0.85 | 2.12 | 15.4 | 137.3 |
| After, 3 draft tokens, threshold 0.7 | 2.32 | 18.4 | 125.7 |
| Before, MTP off | 0.99 | 10.48 | 94.7 |
| After, MTP off | 0.99 | 10.55 | 94.1 |

- Kernel change: tokens per step stay at 1.79, the step is 0.44 ms shorter, and decoding speed goes from a mean of 127.95 to 131.9 tokens/s, 3.1% faster.
- Second draft token: 0.38 more tokens per step for 2.14 ms more step time, and decoding speed goes from 131.9 to a mean of 137.85 tokens/s, 4.5% faster. The two changes together give 7.7%.
- Why the threshold works: with 1 draft token, each emitted token costs 7.58 ms on average (13.56 ÷ 1.79). A second draft at threshold 0.7 yields 0.38 more tokens for 2.14 ms, or 5.6 ms each. That is below 7.58, so throughput goes up. Removing the threshold yields another 0.08 tokens for another 0.91 ms, or 11.4 ms each. That is above 7.58, so drafting without a threshold is slower.
- Raising the threshold to 0.85 gives 0.05 fewer tokens per step and a step 0.3 ms shorter: 137.3 tokens/s, 0.4 and 0.7 below the two runs at 0.7. Lowering it to 0.5 gives 136.4.
- Third draft token: 0.15 more tokens per step than with two, for 2.7 ms more, or 18 ms each. Three draft tokens are 4.7% slower than one.
- With MTP off, decoding runs at 94.1 tokens/s; the current default is 46% faster.

Acceptance rates:

- The first draft token is accepted 84% of the time, before and after the change (2,129 of 2,540 steps, the same steps).
- Share of all steps in which the second draft token is accepted too: 47% with no threshold, 44% at 0.5, 39% at 0.7, 34% at 0.85. With 3 draft tokens at threshold 0.7, all three are accepted in 15% of steps.
- The head's confidence tracks acceptance: across 1,921 steps from 50 chat prompts, first drafts with confidence 0.9 or higher were accepted 98.5% of the time, and those between 0.5 and 0.6 were accepted 52% of the time. Drafting past a token that ends up rejected wastes both the head's extra pass and the extra position in the next step, which is why the threshold applies to the first draft's confidence.

### 3. Concurrent requests

A 100-request chat benchmark. "One at a time" is the mean of the per-request decoding speeds; "four concurrent" is total output tokens divided by wall time (tokens/s):

| Configuration | One at a time | Four concurrent |
|---|---|---|
| Before (1 draft token) | 125.2 | 100.3 |
| After, 1 draft token | 129.4 | 101.8 |
| After, default (2 draft tokens, threshold 0.7, single request only) | 135.4 | 100.3 |
| 2 draft tokens, threshold 0.7, any number of requests | 135.4 | 88.6 |
| 2 draft tokens, no threshold, any number of requests | 133.0 | — |

- One at a time: 125.2, 129.4, 135.4 tokens/s. The two changes add 3.4% and 4.6%, 8.1% together, consistent with the 48-prompt set.
- Four concurrent requests with a second draft token regardless of load: 88.6 tokens/s, 13% below the 101.8 with 1 draft token and 12% below the 100.3 from before the change. Concurrent requests are batched into the same step, so an extra position for one request makes every other request wait.
- The default caps second-token drafting at 1 active request. With four concurrent requests each step verifies only the head's one draft and throughput is 100.3 tokens/s, the same as before the change; one at a time it matches the uncapped 135.4.

### 4. Recheck on an M6 32 GB

![Tokens/s on an M6 32 GB for each configuration on sets of 12 and 24 chat prompts, median and range over 3 server runs](../../../assets/LN-0024/fig3-m6-en.svg)

The default was picked on the M3 Ultra. We measured it again on an M6 32 GB with the same model, the experts in memory, one request at a time, and temperature 0. One set has 12 chat prompts (1,007 output tokens in total; identical text across runs and across all MTP-on configurations), the other has 24 (2,106–2,251 output tokens; text varies from run to run). Each configuration gets 3 server runs; the table shows median [min–max] in tokens/s:

| Configuration | 12 prompts | 24 prompts |
|---|---|---|
| Default (2 draft tokens, threshold 0.7) | 66.0 [65.3–66.4] | 63.3 [62.5–65.5] |
| Always 1 draft token | 64.2 [63.9–64.7] | 63.5 [62.0–64.3] |
| Always 2 draft tokens | 64.4 [63.4–64.5] | 61.1 [58.0–64.0] |
| 2 draft tokens, threshold 0.5 | — | 64.7 [63.5–65.3] |
| 2 draft tokens, threshold 0.85 | — | 65.0 [63.3–65.7] |
| 3 draft tokens (12 prompts: always; 24 prompts: threshold 0.7) | 57.4 [56.4–57.5] | 59.8 [59.6–60.5] |
| MTP off | 45.2 [44.6–45.3] | 44.2 [42.9–45.5] |

Per step:

| Configuration | Tokens per step | Step time (ms) | Draft acceptance rate |
|---|---|---|---|
| Always 1 draft token | 1.77 | 27.3–28.5 | 82–83% |
| Default (2 draft tokens, threshold 0.7) | 2.12–2.15 | 32.4–34.0 | 71% |
| Always 2 draft tokens | 2.20–2.23 | 34.3–37.9 | 65% |
| Always 3 draft tokens | 2.40 | 41.7–42.5 | 50% |
| MTP off | — | 21.8–23.1 | — |

- 12-prompt set: the default is 2.8% faster than always 1 and 1.6 tokens/s faster than always 2, and its range overlaps neither (those two overlap each other). Always 3 is 13% slower.
- 24-prompt set: the medians for the default, always 1, threshold 0.5 and threshold 0.85 fall between 63.3 and 65.0, with overlapping ranges. The highest median is 65.0 at threshold 0.85, 2.7% above the default and inside the default's range (62.5–65.5). Three draft tokens are 5.5% slower than the default.
- No configuration beats the default by 3% or more in either set. On the M3 Ultra the default is 4.5% faster than 1 draft token; on the M6 it is 2.8% faster (12 prompts) and level (24 prompts).
- Tokens per step and acceptance rates are close to the M3 Ultra's (1.77 vs 1.79 with 1 draft token, 2.12–2.15 vs 2.17 at the default); a step takes about twice as long. In the example program on the M6, MTP-on steps of 1 to 4 positions take 25.57, 28.93, 33.18 and 36.83 ms, each additional position adding 3.4, 4.3 and 3.7 ms.
- The MTP head helps as much on the M6 as on the M3 Ultra: the default is 46% (12 prompts) and 43% (24 prompts) faster than MTP off.

### 5. Answers at temperature 0

48 chat prompts on the M3 Ultra at temperature 0, compared as text:

| Comparison | Prompts | Answers that differ |
|---|---|---|
| Before vs after the kernel change, MTP on | 48 | 0 |
| Before vs after the kernel change, MTP off | 48 | 0 |
| 2 draft tokens at threshold 0.7 (current default) vs 1 draft token | 48 | 16 |
| 2 draft tokens with no threshold vs 1 draft token | 48 | 15 |
| 1 draft token vs MTP off | 48 | 35 |

- The kernel change alters no answer. The steps taken and the drafts accepted are identical too (2,129 of 2,540 steps).
- Moving the default from 1 draft token to 2 changes the text of 16 of the 48 answers. A three-position step rounds differently from a two-position step, so the scores at a given position differ slightly, and at temperature 0 a different token can be selected. The effect predates this change: 2 draft tokens with no threshold vs 1 already differed on 15 of 48, and 1 draft token vs MTP off differs on 35 of 48.
- Every emitted token is the one the model selected at that position. A draft only determines which extra positions the next step processes, and positions after a rejected draft are discarded.
- On the M6, the 12-prompt set produces identical text across all MTP-on configurations and runs, and different text with MTP off; on the 24-prompt set, text differs between runs of the same configuration.

## Method

- **Code**: a single change to [MLX RT](https://github.com/Keith-CY/mlx-rt), a Rust runtime built on [MLX](https://github.com/ml-explore/mlx): [Keith-CY/mlx-rt#165](https://github.com/Keith-CY/mlx-rt/pull/165). Build settings are the same before and after.
- **Model**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp). The experts are in memory everywhere except the experts-on-disk row in section 1.
- **Hardware**: M3 Ultra 256 GB; the recheck ran on an M6 32 GB (macOS 27.0.1, MLX 0.33.0).
- **Step time in the example program**: the `qwen4` example, 240 steps after a 1,024-token prompt, with `--rows` setting the positions per step; median step time, two runs per configuration. The example treats every draft as accepted, so it measures the cost of the step itself.
- **Server**: the example server, bound to loopback only. 48 chat prompts at temperature 0, up to 256 tokens each, sent one at a time after two requests that are not counted. Decode time runs from the first token to the last. Each configuration gets one to three server runs, all listed in the table.
- **100-request benchmark**: the same server. One at a time: the mean of the per-request decoding speeds. Four concurrent: total output tokens divided by wall time.
- **Confidence vs acceptance**: 50 chat prompts with four draft tokens at every step, 1,921 steps, binned by the confidence the head assigned to its first draft.
- **Answer comparison**: temperature-0 answers compared as text, counting those that differ.
- **M6 recheck**: a build with both changes, the experts in memory, one request at a time, temperature 0, chat prompts with `max_tokens` of at least 256. Sets of 12 and 24 prompts, three server runs per configuration, median with min and max. "Always n" means `--num-draft-tokens n --mtp-further-from 0`; MTP off is `--mtp off`. The example program's step times come from 200 steps after a 1,024-token prompt, three runs.

## Reproduce

The numbers are in [`data/LN-0024/`](../../../data/LN-0024/); the `README.md` there describes each file.

Get the model and the code. `38a4e85` is the commit that merged the change, and `534ab5e` is the commit before it:

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recursive https://github.com/Keith-CY/mlx-rt
cd mlx-rt
git checkout 38a4e856be520ea9a9f47c880663576152896514   # before: 534ab5e1145d23bcff664a990d03592e6d7e5dc1
git submodule update --init --recursive
cargo build --release -p qwen4 -p serve
```

Step times for section 1: `--rows` from 1 to 4, with and without `--mtp`, on both commits:

```bash
./target/release/qwen4 --model ../model --tokens 1024 --steps 240 --rows 2
./target/release/qwen4 --model ../model --tokens 1024 --steps 240 --rows 2 --mtp
```

The server for sections 2 and 3, one server run per configuration:

```bash
cargo run --release -p serve -- --model ../model                                               # default: 2 draft tokens, threshold 0.7, single request only
cargo run --release -p serve -- --model ../model --num-draft-tokens 1                          # 1 draft token
cargo run --release -p serve -- --model ../model --num-draft-tokens 2 --mtp-further-from 0     # 2 draft tokens, no threshold
cargo run --release -p serve -- --model ../model --num-draft-tokens 2 --mtp-further-from 0.5   # threshold 0.5; likewise 0.85
cargo run --release -p serve -- --model ../model --num-draft-tokens 3                          # 3 draft tokens, threshold 0.7
cargo run --release -p serve -- --model ../model --mtp-further-among 0                         # second draft token at any concurrency
cargo run --release -p serve -- --model ../model --mtp off                                     # MTP off
```

Once the server is up, send chat requests to `/v1/chat/completions` on loopback (port 8080 by default) with `"temperature": 0`, `"max_tokens": 256` and `"stream": true`: two requests that are not counted, then the rest one at a time. A request's decoding speed is the number of tokens between its first and last token divided by the time between them. For the four-concurrent column, keep four requests in flight and divide total output tokens by wall time.

Recompute the time per token from `served-48.csv`:

```python
import csv
for r in csv.DictReader(open("data/LN-0024/served-48.csv")):
    print(r["change"], r["num_draft_tokens"], r["further_from"],
          round(float(r["step_ms"]) / float(r["tokens_per_step"]), 2))
```

## Limitations

- **One to three server runs per configuration on the M3 Ultra.** The tables list every run; configurations with a single run have no range.
- **Only thresholds of 0.5, 0.7 and 0.85, and a request cap of 1 or none.** Two or three concurrent requests were not measured.
- **The MTP head combined with prompt lookup or a draft model was not remeasured.** In those modes the two new options are off by default and decoding works as before.
- **The best number of draft tokens with the experts left on disk was not measured.** That layout only has step times from the example program on the M3 Ultra; it was not run through the server on either machine.
- **One model, two machines, chat prompts, temperature 0.** Sampling, other prompt types and other chips were not measured.
- **Answer quality was not compared.** Section 5 only counts answers whose text differs. The chat prompts are not published with this note.

## Changelog

- 2026-12-28: first published.
- 2026-12-28: on the M6's 12-prompt set, "the three ranges do not overlap" now reads "the default's range overlaps neither of the other two": always one and always two overlap each other.
- 2026-12-28: shortened the summary and conclusions; English text rewritten with standard terminology.
