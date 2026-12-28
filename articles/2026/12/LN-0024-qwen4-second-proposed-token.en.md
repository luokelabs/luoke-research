---
id: LN-0024
title: "How many tokens should Qwen4-35B-A3B's prediction head propose a step?"
subtitle: "M3 Ultra 256 GB: one kernel for the two-position step gives 132, a second token from a chance of 0.7 gives 138; checked on an M6 32 GB."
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
summary: "Qwen4-35B-A3B carries a multi-token prediction head: each step also proposes the next token, and the following step checks it. MLX RT changed two things in how it decodes one request. First, the most common step, the one that reads two positions, now runs its convolution on the kernel used for reading prompts: the step drops from 12.45 to 11.98 ms in the example and served decoding rises from 128 to 132 tokens/s, with all 48 answers unchanged. Second, the head goes on to a second token only when it gave its first one a chance of at least 0.7 and the server holds a single request, which brings served decoding to 138 tokens/s. Two tokens from any chance give 135.2 and three give 125.7, slower than one; with four requests at once and no cap, throughput falls from 100.3 to 88.6 tokens/s. On an M6 32 GB the same default is fastest on 12 prompts (66.0 against 64.2 tokens/s) and within the spread of the other two-token settings on 24. With the new default, 16 of 48 answers at temperature 0 differ from those with one token."
---

> A model engineering note from Luoke Labs. How many tokens should the prediction head of Qwen4-35B-A3B propose per step? This note measures two changes in MLX RT: a shorter path for two-position steps, and using the head's own probability to decide whether to propose a second token.

Two terms first. The **prediction head** is a small module that ships with the model: while a step computes the current token, the head also proposes the next one. The **positions in a step** are the tokens that step reads. Without the head, a step reads 1 position and gives 1 token. When the head proposes 1 token, the next step reads 2 positions, the token already settled and the proposed one; if the token the model picks at the first position matches the proposal, the result at the second position is usable and the step gives 2 tokens. With 2 proposed tokens the next step reads 3 positions and gives up to 3. Positions computed for a wrong proposal are thrown away.

## Conclusions

- **Moving the two-position step onto the prompt-reading convolution kernel takes the step from 12.45 to 11.98 ms and served decoding from 128 to 132 tokens/s.** Before, a step of two positions went through a concatenation, MLX's convolution, the activation and their copies, and its kernels waited for one another 885 times a step, against 764 for a step of three positions. After the change the served step drops from 14.00 to 13.56 ms, decoding over 48 chat prompts rises from 127.8 and 128.1 to 132.3, 131.8 and 131.6 tokens/s, and all 48 answers keep the same text.
- **Letting the head propose a second token only when it is confident and only for a single request takes 132 to 138 tokens/s.** The threshold is a chance of at least 0.7 for the first proposal. Tokens per step rise from 1.79 to 2.17, the step from 13.56 to 15.7 ms, and decoding reaches 137.7 and 138.0 tokens/s. On a benchmark of 100 requests sent one at a time the sequence is 125.2, 129.4, 135.4 tokens/s.
- **An extra proposal pays only when it costs less than the tokens it brings.** Two tokens from any chance give 135.2 tokens/s, from 0.5 136.4, from 0.7 137.7 and 138.0, from 0.85 137.3; three tokens give 125.7, slower than one; with the head off it is 94.1. The head's probability tracks how often a proposal holds: 98.5% at 0.9 or more, 52% between 0.5 and 0.6.
- **With several requests at once, no second token is proposed.** Four at once, one token gives 101.8 tokens/s and two tokens among any number of requests give 88.6; the default proposes a second token only for one request and gives 100.3 with four, the same as before the change.
- **On an M6 32 GB the same default is the fastest setting or within the spread of the fastest.** On 12 prompts the default gives 66.0 tokens/s, always one token 64.2 and always two 64.4, and the default's range overlaps neither of the other two; on 24 prompts the two-token settings sit between 61.1 and 65.0 with overlapping ranges; three tokens are slower in both sets.
- **With the new default, 16 of 48 answers at temperature 0 differ from those with one token.** The number of rows in a step changed and so did the rounding. Every token given out is one the model picked.

## Data

### 1. The step of two positions

![Three levels of served decoding: 127.8 and 128.1 before, 132.3, 131.8 and 131.6 with the one kernel, 137.7 and 138.0 tokens/s with a second token when likely; tokens per step and step time on the right](../../../assets/LN-0024/fig1-three-steps-en.svg)

The model's gated delta layers run a convolution over the positions a step reads. When a prompt is read, a piece has many positions and one dedicated kernel does this convolution. In decoding, that kernel was used only for steps of three positions or more; a step of two positions took another path: a concatenation, MLX's convolution, the activation, and the copies between them. A step is a chain of GPU kernels in which each waits for the result of the one before; a step of two positions had 885 such waits and a step of three only 764. With the head proposing 1 token nearly every step has two positions, so the most common step took the longest way round.

The change sends the step of two positions to the same kernel (`GatedDelta::convolve`). It gives the same bits as the operations it replaces.

In the example program, 240 steps after a prompt of 1,024 tokens, median step, two runs each (ms):

| Positions in a step | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Before | 10.41 | 12.45 | 13.86 | 15.30 |
| After | 10.38 | 11.98 | 13.84 | 15.32 |
| Before, with the head | 11.29 | 13.49 | 14.97 | 16.63 |
| After, with the head | 11.31 | 13.05 | 14.92 | 16.62 |

- The step of two positions is 0.47 ms shorter without the head and 0.44 ms shorter with it; steps of 1, 3 and 4 positions move by at most 0.05 ms.
- After the change, with the head, each further position adds 1.74, 1.87 and 1.70 ms, three similar increments; before, going from 1 to 2 positions added 2.20 ms and from 2 to 3 only 1.48 ms.
- With the experts kept in files (`--experts-dir`) and the head on, steps of 1, 2 and 3 positions take 23.6, 30.7 and 35.2 ms, from 23.6, 31.2 and 35.3 ms before.
- Peak memory is unchanged: 18.2 GB of MLX memory in the example (18.7 GB with the head) and 28.2 GB on the 100-request benchmark.
- Also tried: one thread per row for the packed products of 2 to 4 rows, in place of MLX's product that reads the matrix once. With the head, steps of 2, 3 and 4 positions took 14.1, 17.5 and 20.5 ms against 13.1, 14.9 and 16.6 ms. Slower, and left out.

### 2. Served: how many tokens, and from what chance

![Left: tokens/s for one request under each setting, a second token from a chance of 0.7 is fastest and three tokens are slower than one; right: tokens/s with four requests at once](../../../assets/LN-0024/fig2-how-many-en.svg)

The head can go on from its own proposal to the token after it (`--num-draft-tokens` above 1). Each further proposal costs one more pass of the head and one more position in the next step, and both are wasted when the proposal does not hold. In earlier measurements two tokens gave one request very little and made several requests at once slower, so the default was one token.

This change adds two conditions. `--mtp-further-from <0..1>`: the head goes on to a second token only when it gave its first proposal at least this chance. That chance is computed in the step anyway, so the test costs nothing extra. `--mtp-further-among <n>`: the head goes on only while the server holds at most that many requests. With the head as the only proposer, the default is now 2 tokens, from a chance of 0.7, for one request.

48 chat prompts at temperature 0, up to 256 tokens each, one at a time; the tokens/s column has one number per start of the server:

| Setting | Tokens per step | Step (ms) | Tokens/s |
|---|---|---|---|
| Before, 1 token (the default then) | 1.79 | 14.00 | 127.8, 128.1 |
| After, 1 token | 1.79 | 13.56 | 132.3, 131.8, 131.6 |
| After, 2 tokens, from 0.7 (the default now) | 2.17 | 15.7 | 137.7, 138.0 |
| Before, 2 tokens, from any chance | 2.25 | 16.65 | 134.8 |
| After, 2 tokens, from any chance | 2.25 | 16.61 | 135.2 |
| After, 2 tokens, from 0.5 | 2.22 | 16.3 | 136.4 |
| After, 2 tokens, from 0.85 | 2.12 | 15.4 | 137.3 |
| After, 3 tokens, from 0.7 | 2.32 | 18.4 | 125.7 |
| Before, head off | 0.99 | 10.48 | 94.7 |
| After, head off | 0.99 | 10.55 | 94.1 |

- The kernel change: tokens per step stay at 1.79, the step is 0.44 ms shorter, and decoding rises from a mean of 127.95 to 131.9 tokens/s, 3.1% faster.
- The second token: 0.38 more tokens per step for 2.14 ms more, and decoding rises from 131.9 to a mean of 137.85 tokens/s, 4.5% faster. Together the two changes give 7.7%.
- How the threshold works: with one token, each token costs 7.58 ms (13.56 ÷ 1.79). Going on from 0.7 brings 0.38 more tokens for 2.14 ms, 5.6 ms each, cheaper than 7.58, so it pays. Going on from any chance brings 0.08 more tokens than from 0.7 for 0.91 ms more, 11.4 ms each, dearer than 7.58, so ignoring the chance is slower.
- Raising the threshold to 0.85 gives 0.05 fewer tokens per step and a step 0.3 ms shorter, 137.3 tokens/s, 0.4 and 0.7 below the two starts at 0.7. Lowering it to 0.5 gives 136.4.
- The third token: 0.15 more tokens per step than with two, for 2.7 ms more, 18 ms each. Three tokens are 4.7% slower than one.
- With the head off decoding is 94.1 tokens/s; the default now is 46% faster.

How often proposals hold:

- The first proposal holds 84% of the time, before and after the change (2,129 of 2,540 steps, the same steps).
- Share of all steps in which the second also holds: 47% from any chance, 44% from 0.5, 39% from 0.7, 34% from 0.85. With 3 tokens from 0.7, all three hold in 15% of steps.
- The head's probability matches the outcome: over 1,921 steps of 50 chat prompts, a first proposal given 0.9 or more held 98.5% of the time and one given 0.5 to 0.6 held 52%. Going on from a token that does not hold wastes the head's pass and the extra row of the next step, so the threshold is set on the first proposal's chance.

### 3. Several requests at once

A chat benchmark of 100 requests. "One at a time" is the mean of the requests' decode rates; "four at once" is all output tokens over the wall time (tokens/s):

| Setting | One at a time | Four at once |
|---|---|---|
| Before (1 token) | 125.2 | 100.3 |
| After, 1 token | 129.4 | 101.8 |
| After, default (2 tokens, from 0.7, for one request) | 135.4 | 100.3 |
| 2 tokens, from 0.7, among any number of requests | 135.4 | 88.6 |
| 2 tokens, from any chance, among any number of requests | 133.0 | — |

- One at a time: 125.2, 129.4, 135.4 tokens/s, the two changes adding 3.4% and 4.6%, 8.1% together, in line with the 48-prompt set.
- Four at once with a second token among any number of requests: 88.6 tokens/s, 13% below the 101.8 of one token and 12% below the 100.3 from before the change. Requests share a step, so an extra row for one request delays the others too.
- The default caps the number of requests at 1: with four at once each step checks only the head's one proposal and gives 100.3 tokens/s, as before the change; one at a time it gives the same 135.4 as without the cap.

### 4. The check on an M6 32 GB

![On an M6 32 GB, tokens/s for each setting on sets of 12 and 24 chat prompts, median and range of 3 server starts](../../../assets/LN-0024/fig3-m6-en.svg)

The default was chosen on the M3 Ultra. It was measured again on an M6 32 GB with the same model, the experts in memory, one request, temperature 0: one set of 12 chat prompts (1,007 output tokens in all; the same texts in every run and every head-on setting) and one of 24 (2,106–2,251 output tokens; texts differ from run to run). Three server starts per setting; the table gives the median [min–max] in tokens/s:

| Setting | 12 prompts | 24 prompts |
|---|---|---|
| Default (2 tokens, from 0.7) | 66.0 [65.3–66.4] | 63.3 [62.5–65.5] |
| Always 1 token | 64.2 [63.9–64.7] | 63.5 [62.0–64.3] |
| Always 2 tokens | 64.4 [63.4–64.5] | 61.1 [58.0–64.0] |
| 2 tokens, from 0.5 | — | 64.7 [63.5–65.3] |
| 2 tokens, from 0.85 | — | 65.0 [63.3–65.7] |
| 3 tokens (12 prompts: always; 24 prompts: from 0.7) | 57.4 [56.4–57.5] | 59.8 [59.6–60.5] |
| Head off | 45.2 [44.6–45.3] | 44.2 [42.9–45.5] |

Per step:

| Setting | Tokens per step | Step (ms) | Share of proposals that held |
|---|---|---|---|
| Always 1 token | 1.77 | 27.3–28.5 | 82–83% |
| Default (2 tokens, from 0.7) | 2.12–2.15 | 32.4–34.0 | 71% |
| Always 2 tokens | 2.20–2.23 | 34.3–37.9 | 65% |
| Always 3 tokens | 2.40 | 41.7–42.5 | 50% |
| Head off | — | 21.8–23.1 | — |

- The 12-prompt set: the default is 2.8% faster than always one token and 1.6 tokens/s faster than always two, and the default's range overlaps neither of the other two (those two overlap each other); always three is 13% slower.
- The 24-prompt set: the medians of the default, always one, from 0.5 and from 0.85 lie between 63.3 and 65.0 with overlapping ranges; the highest median is 65.0 from 0.85, 2.7% above the default and inside the default's range (62.5–65.5). Three tokens are 5.5% slower than the default.
- In neither set does any setting beat the default by 3% or more. On the M3 Ultra the default is 4.5% faster than one token; on the M6 it is 2.8% faster (12 prompts) and level (24 prompts).
- Tokens per step and the share of proposals that hold are close to the M3 Ultra's (1.77 against 1.79 with one token, 2.12–2.15 against 2.17 at the default); a step takes about twice as long. In the example on the M6, steps of 1 to 4 positions with the head take 25.57, 28.93, 33.18 and 36.83 ms, each further position adding 3.4, 4.3 and 3.7 ms.
- The head is worth as much on the M6 as on the M3 Ultra: the default is 46% (12 prompts) and 43% (24 prompts) faster than with the head off.

### 5. Answers at temperature 0

48 chat prompts on the M3 Ultra at temperature 0, compared as text:

| Comparison | Prompts | Answers that differ |
|---|---|---|
| Before vs after the kernel change, with the head | 48 | 0 |
| Before vs after the kernel change, without the head | 48 | 0 |
| 2 tokens from 0.7 (the default now) vs 1 token | 48 | 16 |
| 2 tokens from any chance vs 1 token | 48 | 15 |
| 1 token vs head off | 48 | 35 |

- The kernel change alters no answer, and the steps taken and the proposals that held are the same too (2,129 of 2,540 steps).
- Changing the default from one token to two changes the text of 16 of the 48 answers. A step of three positions rounds differently from a step of two, the scores at a position differ slightly, and at temperature 0 a different token can be picked. Before this change, two tokens from any chance against one token already gave 15 of 48; one token against the head off gives 35 of 48, the same effect.
- Every token given out is the one the model picked at that position; a proposal only decides which extra positions the next step reads, and the positions after a wrong proposal are dropped.
- On the M6, the 12-prompt set gives the same texts in every head-on setting and every run, and different ones with the head off; on the 24-prompt set the texts differ between runs of one setting.

## Method

- **Code**: one change to [MLX RT](https://github.com/Keith-CY/mlx-rt), a Rust runtime on [MLX](https://github.com/ml-explore/mlx): [Keith-CY/mlx-rt#165](https://github.com/Keith-CY/mlx-rt/pull/165). The same build settings before and after.
- **Model**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp). The experts are in memory everywhere except the experts-in-files line of section 1.
- **Machines**: M3 Ultra 256 GB; the check on an M6 32 GB (macOS 27.0.1, MLX 0.33.0).
- **Step time in the example**: the `qwen4` example program, 240 steps after a prompt of 1,024 tokens, `--rows` setting the positions in a step, median step, two runs per cell. The example treats every proposal as holding and so measures the step itself.
- **Served**: the example server, listening on loopback only. 48 chat prompts at temperature 0, up to 256 tokens each, one at a time, after two that are not counted; decode time runs from the first token to the last. One to three starts of the server per setting, each listed in the table.
- **The 100-request benchmark**: the same server. One at a time, the mean of the requests' decode rates; four at once, all output tokens over the wall time.
- **Chance against outcome**: 50 chat prompts with four tokens proposed at every step, 1,921 steps, binned by the chance the head gave its first proposal.
- **Answer comparison**: answers at temperature 0 compared as text, counting those that differ.
- **The M6 check**: a build containing both changes, the experts in memory, one request, temperature 0, chat prompts with `max_tokens` of at least 256. Sets of 12 and 24 prompts, three server starts per setting, median with min and max. "Always n" is `--num-draft-tokens n --mtp-further-from 0`; head off is `--mtp off`. The example's step times are 200 steps after a prompt of 1,024 tokens, three runs.

## Reproduce

The numbers are in [`data/LN-0024/`](../../../data/LN-0024/); `README.md` there describes each file.

Fetch the model and the code. `38a4e85` is the commit that merged the change and `534ab5e` the one before it:

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recursive https://github.com/Keith-CY/mlx-rt
cd mlx-rt
git checkout 38a4e856be520ea9a9f47c880663576152896514   # before: 534ab5e1145d23bcff664a990d03592e6d7e5dc1
git submodule update --init --recursive
cargo build --release -p qwen4 -p serve
```

Step times of section 1, with `--rows` from 1 to 4, with and without `--mtp`, on both commits:

```bash
./target/release/qwen4 --model ../model --tokens 1024 --steps 240 --rows 2
./target/release/qwen4 --model ../model --tokens 1024 --steps 240 --rows 2 --mtp
```

The server of sections 2 and 3, one start per setting:

```bash
cargo run --release -p serve -- --model ../model                                               # default: 2 tokens, from 0.7, for one request
cargo run --release -p serve -- --model ../model --num-draft-tokens 1                          # 1 token
cargo run --release -p serve -- --model ../model --num-draft-tokens 2 --mtp-further-from 0     # 2 tokens, from any chance
cargo run --release -p serve -- --model ../model --num-draft-tokens 2 --mtp-further-from 0.5   # from 0.5; likewise 0.85
cargo run --release -p serve -- --model ../model --num-draft-tokens 3                          # 3 tokens, from 0.7
cargo run --release -p serve -- --model ../model --mtp-further-among 0                         # a second token among any number of requests
cargo run --release -p serve -- --model ../model --mtp off                                     # head off
```

Once the server is up, send chat requests to its `/v1/chat/completions` on loopback, port 8080 by default (`"temperature": 0`, `"max_tokens": 256`, `"stream": true`): two that are not counted, then the rest one at a time. The decode rate of a request is its tokens between the first and the last divided by the time between them. For the four-at-once column keep four requests running and divide all output tokens by the wall time.

Time per token from `served-48.csv`:

```python
import csv
for r in csv.DictReader(open("data/LN-0024/served-48.csv")):
    print(r["change"], r["num_draft_tokens"], r["further_from"],
          round(float(r["step_ms"]) / float(r["tokens_per_step"]), 2))
```

## Limitations

- **One to three server starts per setting on the M3 Ultra.** The tables list every start; settings with a single start have no range.
- **Thresholds of 0.5, 0.7 and 0.85 only, and a cap of 1 or none.** Two or three requests at once were not measured.
- **The head beside a prompt lookup or a draft model was not measured again.** There the two new options are off by default and behaviour is as before.
- **How many tokens to propose with the experts kept in files was not measured.** That layout has step times from the example on the M3 Ultra only; it was not served on either machine.
- **One model, two machines, chat prompts, temperature 0.** Sampling, other kinds of prompt and other chips were not measured.
- **Answer quality was not compared.** Section 5 counts answers whose text differs. The chat prompts are not published with this note.

## Changelog

- 2026-12-28: first published.
- 2026-12-28: on the M6's 12-prompt set, "the three ranges do not overlap" now reads "the default's range overlaps neither of the other two": always one and always two overlap each other.
