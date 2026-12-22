---
id: LN-0013
title: "One model, another runtime: where the speed comes from"
subtitle: "M6 32 GB and M3 Ultra 256 GB, Qwen4-35B-A3B: decoding is 11–22% faster, and 76–85% of the gap sits in the multi-token prediction path."
date: 2026-12-22
updated: 2026-12-22
type: 对比评测
category: model-engineering
confidence: 初步
topics: [Engine performance, Memory and caching, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp]
hardware: [M6 32 GB, M3 Ultra 256 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/ml-explore/mlx
  - https://github.com/ml-explore/mlx-swift
  - https://github.com/Keith-CY/mlx-rt
supersedes: []
datasets: []
cover: ../../../assets/LN-0013/cover.svg
lang: en
summary: "Our inference server has two implementations: an earlier one on the Swift bindings of MLX and the current one on mlx-rt, a Rust runtime built on MLX. Both are built from one commit and run the same Qwen4-35B-A3B weights. At defaults the current one decodes 11% faster on an M6 32 GB and 22% faster on an M3 Ultra 256 GB; split by forward pass, 85% and 76% of the gap sits in the multi-token prediction path, and with the prediction head off the two are 0.5 and 1.2 ms apart. Reading a 16K-token prompt, the earlier one uses 3.8 and 23 times the CPU time. In a tool-calling conversation the earlier prefix cache stalls at 1,492 tokens, while the one that stores a block every 32 tokens resumes on every request. Some things are not faster: with a load-time step that only the earlier implementation has removed, load plus first request is not faster on the M6, and the two implementations do not produce token-identical output. Each mechanism is labelled as measured or as inferred from the code."
---

> A model engineering note from Luoke Labs. The problem: with the same model and the same weights, an inference server moves from the Swift bindings of MLX to another runtime built on MLX. How much of the change in each metric comes from the implementation, how much from the two sides having different defaults, and where does the former arise? This note gives the decomposition, the numbers, and which explanations are measured and which are only inferred from the code.

## Conclusions

- **The decoding gap is mostly in the multi-token prediction path, and it is host-side cost.** At defaults (prediction head on) the current implementation takes 32.62 ms per forward pass on the M6 32 GB and 20.51 ms on the M3 Ultra 256 GB, against 35.83 and 25.69 ms for the earlier one: 11.4% and 22.2% more tokens per second. With the head off on both sides the two are 0.49 and 1.22 ms apart, so 85% and 76% of the gap with the head on appears only when the head is on. The earlier implementation executes 49 and 62 million more instructions per pass and uses 2.9 and 6.2 ms more CPU time. These are measured. That the cause is the earlier implementation evaluating the head for both the accepted and the rejected case is inferred from the code and was not verified by changing it.
- **Reading a prompt, CPU time differs by 3.8 to 23 times, which lines up with two ways of reading a table by row.** For 16,384 tokens at each side's default step size, the earlier implementation uses 280 ms (M6) and 1,239 ms (M3 Ultra) of CPU time per 1,000 tokens, the current one 73 and 53 ms. In stack samples on the M3 Ultra, the thread that submits the computation spends 12% of its samples waiting on row reads in the earlier implementation and 0.4% in the current one. The difference between the two ways of reading (many concurrent readers on one file, against sorted and merged reads on the calling thread) is read from the code; it was not isolated by swapping one for the other.
- **In a tool-calling conversation the earlier prefix cache stalls at 1,492 tokens; storing a block every 32 tokens resumes on every request.** Over 10 requests whose prompt grows from 770 to 3,646 tokens, the earlier implementation resumes only 1,492 tokens from the 6th request on (M3 Ultra) and takes 1,692 ms for the last one; the current one resumes 3,584 tokens on the last request and takes 290 ms. With its state-snapshot option on, the earlier implementation resumes 3,599, so the difference is in where states are stored by default, not in how much can be resumed.
- **Not everything is faster.** On the M6 the first request after loading is 0.42 s slower in the current implementation (1.62 against 1.20 s). Loading is 2.39 s faster, of which about 2.1 s is a draft calibration step that the earlier implementation performs at load; with that step removed, load plus first request on the M6 is 0.17 s slower in the current implementation (4.46 against 4.29 s) and 0.96 s faster on the M3 Ultra (1.13 against 2.09 s).
- **The two implementations do not produce token-identical output.** For 512-token answers at temperature 0, 0 of 27 pairs are identical and the shared prefix is 2.5–2.9% of the length. That is the same size of divergence as toggling the prediction head within one implementation (0 of 27, 1.9–2.6%); reruns of one configuration are identical in all 9 pairs.

## Data

### 1. Decoding: time per forward pass

![Time per forward pass of the two implementations on two machines, prediction head off and on](../../../assets/LN-0013/fig1-decode-pass-en.svg)

The model has a multi-token prediction head (the prediction head below): besides the token at the current position, a forward pass proposes a candidate for the next position, and when the candidate is accepted the pass has produced two tokens. With the head on, each pass is therefore slower but yields more tokens. Splitting tokens per second into milliseconds per pass and tokens per pass is what lets the two implementations be compared term by term.

| Machine | Implementation | Prediction head | ms/pass | tokens/pass | tokens/s | CPU ms/pass | million instructions/pass |
|---|---|---|---|---|---|---|---|
| M6 32 GB | earlier | off | 25.31 | 1.00 | 39.5 | 11.03 | 142 |
| M6 32 GB | current | off | 24.82 | 1.01 | 40.6 | 10.12 | 120 |
| M6 32 GB | earlier | on | 35.83 | 1.61 | 44.8 | 14.62 | 188 |
| M6 32 GB | current | on | 32.62 | 1.63 | 49.9 | 11.74 | 139 |
| M3 Ultra 256 GB | earlier | off | 17.51 | 1.00 | 57.1 | 14.10 | 145 |
| M3 Ultra 256 GB | current | off | 16.29 | 1.01 | 61.7 | 10.97 | 111 |
| M3 Ultra 256 GB | earlier | on | 25.69 | 1.61 | 62.7 | 19.36 | 191 |
| M3 Ultra 256 GB | current | on | 20.51 | 1.57 | 76.7 | 13.14 | 129 |

Derived from this table:

| Quantity | M6 32 GB | M3 Ultra 256 GB |
|---|---|---|
| Head off: earlier minus current (ms/pass) | 0.49 | 1.22 |
| Head on: earlier minus current (ms/pass) | 3.21 | 5.18 |
| Time the head adds to each pass, earlier / current (ms) | 10.52 / 7.80 | 8.18 / 4.22 |
| Share of the gap with the head on that appears only with the head on | 85% | 76% |
| How much faster the current implementation decodes, head off / on | 2.8% / 11.4% | 8.1% / 22.2% |
| Speed-up from the head, earlier / current | 13% / 23% | 10% / 24% |

Measured:

- Tokens per pass are nearly equal on the two sides (1.61 against 1.63, 1.61 against 1.57); the acceptance rate of candidates shows no distinguishable difference. The gap is in the time per pass.
- With the head on, the earlier implementation executes 49 million (M6) and 62 million (M3 Ultra) more instructions per pass and uses 2.9 and 6.2 ms more CPU time (all threads). On the M3 Ultra the CPU-time difference exceeds the wall-time difference, so part of the extra work is spread over other threads.
- Stack samples on the M3 Ultra: the thread that submits the computation is on the CPU in 46% of its samples in the earlier implementation and in 41% in the current one. By that proportion, of the 5.2 ms gap about 3.4 ms is extra time on the CPU and about 1.8 ms is extra waiting. Of the earlier implementation's on-CPU samples 13% fall in the Swift and Objective-C runtimes, against 2% for the current one.
- The hypothesis that the extra is a fixed cost independent of the machine does not hold: it is 3.2 ms on the M6 and 5.2 ms on the M3 Ultra. The direction is the same on both machines.

Inferred from the code, not verified by changing it: on its fast path, the earlier implementation evaluates both positions through the whole prediction head and the output layer for both the accepted and the rejected case; mlx-rt evaluates only the row that sampling needs. This accounts for the difference in instructions and CPU time, but how much extra GPU time it costs was not measured directly (see Limitations).

### 2. Reading a prompt: CPU time and reading a table by row

![CPU time per 1,000 tokens when reading 16,384 tokens, and the share of the submitting thread's samples spent waiting on row reads](../../../assets/LN-0013/fig2-prefill-cpu-en.svg)

A 16,384-token prompt is read. The step size is the number of tokens read in one forward pass; the two implementations have different defaults (2,048 earlier, 1,024 current), so both step sizes are measured on both.

| Machine | Implementation | Step size | tokens/s | CPU ms per thousand tokens |
|---|---|---|---|---|
| M6 32 GB | earlier | 2,048 (default) | 1,134 | 280 |
| M6 32 GB | earlier | 1,024 | 1,005 | 300 |
| M6 32 GB | current | 1,024 (default) | 1,223 | 73 |
| M6 32 GB | current | 2,048 | 1,329 | 170 |
| M3 Ultra 256 GB | earlier | 2,048 (default) | 1,577 | 1,239 |
| M3 Ultra 256 GB | earlier | 1,024 | 1,521 | 1,226 |
| M3 Ultra 256 GB | current | 1,024 (default) | 1,966 | 53 |
| M3 Ultra 256 GB | current | 2,048 | 2,064 | 43 |

Measured:

- At each side's default step size, the earlier implementation uses 3.8 times (M6) and 23 times (M3 Ultra) the CPU time per 1,000 tokens. The gap in speed is much smaller (7.8% and 24.7%), because most of the time spent reading a prompt is on the GPU.
- Stack samples on the M3 Ultra (one per millisecond): the earlier implementation's process has `pread` on top of the stack in 8,646 samples, all in concurrent row reads; the current one in 167. The earlier implementation's submitting thread waits on those reads in 12% of its samples, the current one's in 0.4%.

Inferred from the code, not verified by changing it: the model has an n-gram table that stays in a file and is read by row, 16 rows per token and 3 `pread` calls per row. The earlier implementation spreads these reads over up to 32 concurrent lanes, which contend in the kernel on one file; mlx-rt sorts the rows a pass needs by position in the file, merges adjacent ones into one read, and reads on the calling thread. By the 12% share, about half of the prompt-reading gap on the M3 Ultra is here. The earlier implementation was not measured with the other way of reading, so that share is an estimate only.

On the M6, the current implementation's CPU time per 1,000 tokens rises from 73 to 170 ms when the step size goes from 1,024 to 2,048; the cause was not investigated.

### 3. A tool-calling conversation: how much the prefix cache resumes

![Tokens resumed from the cache for each of the 10 requests of a tool-calling conversation, and the time of the last request](../../../assets/LN-0013/fig3-resumed-tokens-en.svg)

The prefix cache keeps the state after reading a prompt. When the next request's prompt starts with a stored stretch, reading resumes from there instead of from the beginning. A group of 10 requests imitates a conversation that calls tools turn by turn: each prompt is everything in the previous one plus a new tool result. The cache limit is 512 MB on both sides.

| Request | Prompt | Earlier, default (M3 Ultra) | Earlier, default (M6) | Earlier, state snapshots | Current |
|---|---|---|---|---|---|
| 1 | 770 | 0 | 0 | 0 | 0 |
| 2 | 976 | 768 | 768 | 768 | 768 |
| 3 | 1,155 | 991 | 991 | 974 | 960 |
| 4 | 1,307 | 1,170 | 1,170 | 1,153 | 1,152 |
| 5 | 1,477 | 1,322 | 1,322 | 1,305 | 1,280 |
| 6 | 1,657 | 1,492 | 1,492 | 1,475 | 1,472 |
| 7 | 1,830 | 1,492 | 1,492 | 1,655 | 1,632 |
| 8 | 1,954 | 1,492 | 1,845 | 1,828 | 1,824 |
| 9 | 3,601 | 1,492 | 1,845 | 1,952 | 1,952 |
| 10 | 3,646 | 1,492 | 1,845 | 3,599 | 3,584 |

Total time of the last request (ms):

| Configuration | M6 32 GB | M3 Ultra 256 GB |
|---|---|---|
| Earlier, default | 2,080 | 1,692 |
| Earlier, state snapshots | 648 | 486 |
| Current, default | 489 | 290 |

Measured:

- At defaults, the number of tokens the earlier implementation resumes stops growing at the 6th request (1,492 on the M3 Ultra; on the M6 it reaches 1,845 at the 8th and then stays). Raising its cache limit to 4 GB changes nothing in this group, so space is not the constraint.
- With its state-snapshot option on, the earlier implementation resumes on every request, by nearly the same amount as the current one (3,599 against 3,584 on the last).
- The current implementation's resumed counts are all multiples of 32.
- With nearly the same number of tokens resumed, the last request is still 25% (M6) and 40% (M3 Ultra) faster in the current implementation; this part was not decomposed further.
- In another group, 6 follow-up questions on about 3,000 tokens of material, the earlier implementation at defaults fails to resume on alternate requests (0, 3,027, 3,097, 3,097, 3,235, 3,235) and resumes on every one with a 4 GB limit; the current one resumes on every request at 512 MB.

Inferred from the code, not verified by changing it: the earlier implementation stores a whole state that can only be resumed whole (a state with linear-attention layers cannot be truncated), and by default stores one only when the prompt ends with a user message. In a tool-calling conversation the prompt ends with a tool result, so no new state is stored and later requests can only resume from the last one that was. mlx-rt stores a block every 32 tokens, at positions that do not depend on the shape of the conversation. Why the 8th request on the M6 resumed 1,845 tokens was not investigated.

### 4. Loading and the first request

![Load time and the first request after it: the earlier implementation, the earlier one without draft calibration at load, and the current one](../../../assets/LN-0013/fig4-load-first-en.svg)

The earlier implementation does two extra things at load: one pass through the model, and a draft calibration step (about 2.1 s). The latter can be switched off, the former cannot; the current implementation does neither. Rows two and five below are the earlier implementation with draft calibration off.

| Machine | Configuration | Load | Request 1 | Request 2 | Request 3 | Load + request 1 |
|---|---|---|---|---|---|---|
| M6 32 GB | Earlier, default | 5.23 | 1.20 | 1.10 | 1.12 | 6.43 |
| M6 32 GB | Earlier, no draft calibration | 3.09 | 1.21 | 1.10 | 1.12 | 4.29 |
| M6 32 GB | Current, default | 2.84 | 1.62 | 0.94 | 0.88 | 4.46 |
| M3 Ultra 256 GB | Earlier, default | 2.73 | 0.76 | 0.73 | 0.76 | 3.49 |
| M3 Ultra 256 GB | Earlier, no draft calibration | 1.31 | 0.78 | 0.73 | 0.76 | 2.09 |
| M3 Ultra 256 GB | Current, default | 0.55 | 0.58 | 0.57 | 0.58 | 1.13 |

In seconds; each request has a distinct prompt of about 840 tokens and produces 16 tokens.

Measured:

- By its own log, the earlier implementation's load on the M6 is 0.54 s building the graph, 2.39 s for the pass through the model and 2.15 s of draft calibration. Of the current implementation's 2.84 s, 0.08 s is user CPU and 2.4 s kernel CPU: essentially reading 17.8 GB of weights.
- Draft calibration is 90% (M6) and 65% (M3 Ultra) of the gap in load time.
- On the M6 the current implementation's first request is 0.68 s slower than its second, with 1.38 s of kernel CPU time (0.19 s for the second), and the process footprint grows by 0.57 GB during it (0.09 GB in the earlier implementation). Not loading the vision part or turning the prefix cache off does not change this. On the M3 Ultra the first request also uses more CPU time (430 against 175 ms) but is not slower.
- With draft calibration removed, load plus request 1 is 0.17 s slower in the current implementation on the M6 and 0.96 s faster on the M3 Ultra.

Inferred, not verified: the current implementation runs no forward pass at load, so the cost of the GPU using the weights and work buffers for the first time falls on the first request; the earlier implementation passes through the model at load, where that cost is paid.

### 5. Where the defaults differ

The two implementations differ in several defaults. Aligning them one at a time widens some gaps and narrows others; the prediction head is on by default on both sides, and the row with it off on both is a control:

| Item | Earlier | Current | After aligning |
|---|---|---|---|
| Step size | 2,048 | 1,024 | Margin by which the current implementation reads 16,384 tokens faster: on the M6 from 7.8% to 21.7% (both at 1,024) and 17.2% (both at 2,048); on the M3 Ultra from 24.7% to 29.3% and 30.9% |
| Effect of step size on peak memory while reading a prompt | 2,048 | 1,024 | Current minus earlier: on the M6 from −0.42 GB to +0.36 GB and +0.11 GB; on the M3 Ultra from −1.53 GB to −0.09 GB and −0.45 GB |
| Draft calibration at load | yes, about 2.1 s | no | The earlier implementation's load: from 5.23 s to 3.09 s on the M6, from 2.73 s to 1.31 s on the M3 Ultra |
| A pass through the model at load | yes, 2.4 s on the M6 | no | No switch on either side; not aligned |
| Weights of the vision part | not loaded | loaded | With the current implementation not loading them, footprint after load goes from 18.02 GB to 17.27 GB and speed is unchanged (measured on the M6 only) |
| Prediction head | on | on | With it off on both, the gap in time per pass goes from 9.0% to 1.9% on the M6 and from 20.2% to 7.0% on the M3 Ultra |
| Where prefix-cache states are stored | ends of user messages | every 32 tokens | See section 3 |

Peak process footprint by phase (GB):

| Machine | Configuration | After load | First three requests | Decoding | Reading the prompt |
|---|---|---|---|---|---|
| M6 32 GB | Earlier, step 2,048 (default) | 17.82 | 19.02 | 18.19 | 21.14 |
| M6 32 GB | Earlier, step 1,024 | 17.82 | 19.04 | 18.19 | 20.36 |
| M6 32 GB | Current, step 1,024 (default) | 18.02 | 19.59 | 19.19 | 20.72 |
| M6 32 GB | Current, step 2,048 | 17.58 | 19.59 | 19.19 | 21.25 |
| M6 32 GB | Current, vision part not loaded | 17.27 | 18.69 | 18.30 | 19.83 |
| M3 Ultra 256 GB | Earlier, step 2,048 (default) | 18.18 | 19.40 | 18.48 | 22.59 |
| M3 Ultra 256 GB | Earlier, step 1,024 | 18.10 | 19.40 | 18.48 | 21.14 |
| M3 Ultra 256 GB | Current, step 1,024 (default) | — | 20.06 | 19.47 | 21.06 |
| M3 Ultra 256 GB | Current, step 2,048 | — | 20.06 | 19.47 | 22.14 |

A dash means the load ended within one sampling interval (0.2 s) and no sample was taken.

Reading these:

- At defaults the current implementation's peak while reading a prompt is lower. That comes from its smaller default step size, not from the implementation. Doubling the step size adds 0.5–0.8 GB (M6) and 1.1–1.5 GB (M3 Ultra) to the peak; with the step size aligned the two sides are 0.1–0.5 GB apart, in different directions on the two machines.
- The smaller step size has a cost: reading 16,384 tokens at its default 1,024, the current implementation is 8% (M6) and 5% (M3 Ultra) slower than at 2,048.
- While decoding, the current implementation holds about 1.0 GB more, of which 0.75 GB is the weights of the vision part.

### 6. Whether the output is the same

Temperature 0, 512 output tokens, 3 prompts; each configuration is run 3 times and two configurations are compared pairwise.

| Comparison | Pairs | Token-identical | Shared prefix as a share of the length |
|---|---|---|---|
| Rerun of one configuration | 9 | 9 | 100% |
| Within one implementation, changing step size, draft calibration, the vision part or the prefix cache | 27 | 27 | 100% |
| Current implementation: head on against off | 27 | 0 | 2.5–2.6% |
| Earlier implementation: head on against off | 27 | 0 | 1.9–2.0% |
| Current against earlier, each at defaults | 27 | 0 | 2.5–2.9% |
| Current against earlier, head off on both | 27 | 0 | 0.4–1.9% |

Each implementation is deterministic: reruns of one configuration are token-identical, and so are configurations that do not change the computation. Between the two implementations the output differs, and it diverges within the first few percent of the answer, as early as it does when the prediction head is toggled within one implementation. This note therefore compares the speed of two numerically different computations, not two algorithms for one output sequence.

## Method

- **The two implementations**: two implementations of one inference server, built from the same commit. The earlier one is built on the [Swift bindings](https://github.com/ml-explore/mlx-swift) of [MLX](https://github.com/ml-explore/mlx); the current one on [mlx-rt](https://github.com/Keith-CY/mlx-rt) 0.3.1, a Rust runtime built on MLX. Both compute on the GPU through Metal.
- **Model**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp), the same weight files.
- **Machines**: M6 32 GB (macOS 27.0.1) and M3 Ultra 256 GB (macOS 26.4.1).
- **One run**: one server process with no memory limit, listening on the loopback address only; the current implementation does not write the prefix cache to disk, and the cache directory is emptied before the run. Measured in order: the load; the first three requests after it (about 840 tokens each, all distinct, 16 output tokens); decoding (3 requests of 512 output tokens each, streaming, temperature 0); reading a prompt (4,096 and 16,384 tokens, two requests each).
- **Configurations**: each side's defaults; prediction head off; step sizes swapped; the earlier implementation without draft calibration at load; prefix cache off; the current implementation without the vision part. 10 configurations on the M6 and 7 on the M3 Ultra. 3 runs each, in rotation; medians are reported.
- **Accounting**: the process's resource usage is read before and after each phase (user and kernel CPU time over all threads; instructions executed; process footprint), and the footprint is also sampled every 0.2 s. Forward passes are counted from the gaps between consecutive chunks of the streamed output (a gap over 3 ms counts as one pass).
- **Stack sampling**: `/usr/bin/sample`, one sample per millisecond. The sampled run is not included in the speed tables.
- **Multi-turn conversations**: a group of 10 requests calling tools turn by turn, and a group of 6 follow-up questions on about 3,000 tokens of material; for each request the prompt length, the tokens resumed from the cache and the time are recorded. One run per configuration.
- **Comparing output**: answers at temperature 0 are compared pairwise by token, recording whether they are identical and the shared prefix as a share of the length.
- **Excluded data**: in round 1 on the M3 Ultra, 5 configurations were disturbed by other load on the machine; the whole round was discarded and a round 4 was run instead.
- **"Measured" and "inferred"**: what the text labels measured comes from the accounting above; what it labels inferred is an explanation obtained by reading the code of both sides, not verified by changing the code.

## Reproduce

The two server implementations are not public, so the runs in this note cannot be repeated as they are. The data, the runtime and the model are public; the parts that can be followed are below.

The numbers are in [`data/LN-0013/`](../../../data/LN-0013/), with the files described in its `README.md`. The second table of section 1 can be recomputed from `decode-step.csv`:

```python
import csv
d = {(r["machine"], r["implementation"], r["mtp"]): float(r["ms_per_pass"])
     for r in csv.DictReader(open("data/LN-0013/decode-step.csv"))}
for m in ("M6 32 GB", "M3 Ultra 256 GB"):
    gap_on = d[m, "swift-bindings", "on"] - d[m, "mlx-rt", "on"]
    added_old = d[m, "swift-bindings", "on"] - d[m, "swift-bindings", "off"]
    added_new = d[m, "mlx-rt", "on"] - d[m, "mlx-rt", "off"]
    print(m, round(gap_on, 2), round(100 * (added_old - added_new) / gap_on))
```

On the mlx-rt side, decoding with the prediction head off and on can be measured with the timing example in its repository (a single sequence, not through a server, so the values are not directly comparable with those measured through the server here; see that repository's current documentation for the arguments):

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir model

git clone --recursive https://github.com/Keith-CY/mlx-rt
cd mlx-rt
cargo build --release -p qwen4

./target/release/qwen4 --model ../model --tokens 1024 --chunk 1024 --steps 256
./target/release/qwen4 --model ../model --tokens 1024 --chunk 1024 --steps 256 --mtp --rows 2
```

To apply the same decomposition to another pair of implementations:

1. Run the same weights on both, list every default that differs, and measure again with each one aligned on its own.
2. While decoding, record both tokens per second and the number of forward passes, and split speed into time per pass and tokens per pass; measure with the prediction head off and on.
3. Read the process's CPU time and instruction count before and after each phase and set them against wall time, to separate the host side from the GPU side.
4. Sample with `/usr/bin/sample <pid> <seconds> 1`, look only at the thread that submits the computation, and count on-CPU samples and waiting samples separately.
5. In multi-turn conversations, record the tokens resumed from the cache for each request, not only the time.

## Limitations

- **GPU time was not measured directly.** No GPU counters were read; the GPU-side part is inferred from wall time minus the CPU time of the submitting thread. How much extra GPU time the prediction head costs in each implementation was not measured.
- **The inferred mechanisms were not verified by changing code.** The extra evaluation in the prediction path, the two ways of reading the table by row, the earlier prefix cache not storing after a tool result, and the cause of the current implementation's slow first request are all explanations from reading the code. That about half of the prompt-reading gap is in the row reads is estimated from a share of samples, not isolated by swapping the way of reading.
- **Three runs per configuration.** There are no confidence intervals; differences under 2% should not be read as differences. The multi-turn conversations and the stack sampling have one run each.
- **No split between on-CPU and waiting on the M6.** The raw stack samples from the M6 were not kept, and the earlier summary counted waits on GPU events as on-CPU; the split exists for the M3 Ultra only.
- **The gap with 4 concurrent requests was not decomposed.** Every number here is for a single request; the gap between the two implementations under concurrent requests was not broken down.
- **Some observations are unexplained.** The current implementation's CPU time per 1,000 tokens rising to 170 ms at a step size of 2,048 on the M6; its last request still being 25–40% faster with the same number of tokens resumed; the earlier implementation resuming 1,845 tokens on the 8th request on the M6.
- **The pass through the model at load was not aligned.** Neither side has a switch for it, so the like-for-like comparison of load plus first request removes only the draft calibration step.
- **One model, two machines.** For a model without a prediction head or without a table read by row, the gaps of sections 1 and 2 need not appear. Other chips and system versions were not tested.
- **Answer quality was not compared.** Section 6 shows only that the two outputs are not token-identical, not which is better.
- **The two server implementations are not public**, so readers cannot repeat the measurements as they are.

## Changelog

- 2026-12-22: first published.
