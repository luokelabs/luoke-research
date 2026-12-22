---
id: LN-0013
title: "Qwen4-35B-A3B decodes 11–22% faster on mlx-rt"
subtitle: "M6 32 GB and M3 Ultra 256 GB: 76–85% of the per-pass gap sits in the multi-token prediction path."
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
summary: "Our inference server has two implementations: an earlier one built on MLX's Swift bindings and a current one built on mlx-rt, a Rust runtime on MLX. Both are compiled from the same commit and run the same Qwen4-35B-A3B weights. At defaults, the current implementation decodes 11% faster on an M6 32 GB and 22% faster on an M3 Ultra 256 GB; broken down per forward pass, 85% and 76% of the gap sits in the multi-token prediction path, narrowing to 0.5 and 1.2 ms with the prediction head off. Reading a 16K-token prompt takes 3.8 and 23 times as much CPU time in the earlier implementation. Across tool-calling turns, the earlier prefix cache stalls at 1,492 tokens, whereas 32-token block caching resumes on every turn. Not every metric improves: once a load-time step unique to the earlier implementation is removed, load plus first request is not faster on the M6, and outputs are not token-identical. Each mechanism is labelled as measured or inferred from code."
---

> A model engineering note from Luoke Labs. Given the same model and weights, when an inference server moves from MLX's Swift bindings to another runtime built on MLX, how much of each metric change comes from the implementation itself, how much from differing defaults, and where within the implementation does it arise? This note presents the breakdown, the numbers, and which explanations are measured versus inferred from code.

## Conclusions

- **The decoding gap sits mainly in the multi-token prediction path, largely as host-side overhead.** At defaults (prediction head on), the current implementation takes 32.62 ms per forward pass on the M6 32 GB and 20.51 ms on the M3 Ultra 256 GB, compared with 35.83 and 25.69 ms for the earlier one—11.4% and 22.2% more tokens per second. With the prediction head off on both sides, passes are only 0.49 and 1.22 ms apart, meaning 85% and 76% of the head-on gap appears only when the head is enabled. Per pass, the earlier implementation executes 49 million and 62 million more instructions and uses 2.9 and 6.2 ms more CPU time. These figures are measured. That the cause is the earlier implementation evaluating the full head for both accepted and rejected cases is inferred from the code and was not verified by modifying it.
- **Prompt-reading CPU time differs by 3.8x to 23x, matching two ways of reading a table row by row.** Reading 16,384 tokens at each side's default step size, the earlier implementation uses 280 ms (M6) and 1,239 ms (M3 Ultra) of CPU time per 1,000 tokens, against 73 and 53 ms for the current one. On the M3 Ultra, stack samples show the thread submitting work spends 12% of samples waiting on row reads in the earlier implementation versus 0.4% in the current one. The difference between the two reading strategies (concurrent readers on one file versus sorting and merging adjacent offsets on the calling thread) is read from the code and was not isolated by swapping implementations.
- **In a tool-calling conversation, the earlier prefix cache stalls at 1,492 tokens, whereas storing 32-token blocks resumes on every request.** Over 10 requests whose prompt grows from 770 to 3,646 tokens, the earlier implementation resumes at most 1,492 tokens from the 6th request onward (M3 Ultra) and takes 1,692 ms on the final turn; the current one resumes 3,584 tokens on the final turn in 290 ms. With state snapshots enabled, the earlier implementation resumes 3,599 tokens on the final turn, showing the difference lies in default storage points rather than resume capacity.
- **Not every phase is faster.** On the M6, the first request after load is 0.42 s slower in the current implementation (1.62 vs. 1.20 s). Loading is 2.39 s faster, of which roughly 2.1 s comes from draft calibration performed at load in the earlier implementation; without that step, load plus first request is 0.17 s slower on the M6 (4.46 vs. 4.29 s) and 0.96 s faster on the M3 Ultra (1.13 vs. 2.09 s).
- **Outputs from the two implementations are not token-identical.** Across 512-token responses at temperature 0, 0 of 27 pairs match token for token, with shared prefixes spanning 2.5–2.9% of total length. That matches the divergence seen when toggling the prediction head within a single implementation (0 of 27 pairs, 1.9–2.6%); repeated runs of the same configuration match in all 9 pairs.

## Data

### 1. Decoding: time per forward pass

![Time per forward pass of the two implementations on two machines, prediction head off and on](../../../assets/LN-0013/fig1-decode-pass-en.svg)

This model includes a multi-token prediction head (hereafter the prediction head): beyond the token at the current position, each forward pass proposes a candidate for the next position, yielding two tokens when accepted. Enabling the head therefore slows each pass while increasing tokens produced per pass. Separating tokens per second into milliseconds per pass and tokens per pass enables a term-by-term comparison.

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

- Tokens produced per pass are nearly identical across both sides (1.61 vs. 1.63, and 1.61 vs. 1.57), with no distinguishable difference in candidate acceptance rate; the gap lies in pass duration.
- With the prediction head on, the earlier implementation executes 49 million (M6) and 62 million (M3 Ultra) more instructions per pass and uses 2.9 and 6.2 ms more CPU time across all threads. On the M3 Ultra, the CPU-time difference exceeds the wall-time difference, indicating part of the extra work is spread across other threads.
- On the M3 Ultra, stack samples show the thread submitting computation is on CPU in 46% of samples for the earlier implementation and 41% for the current one. By that ratio, of the 5.2 ms gap roughly 3.4 ms is additional CPU time and roughly 1.8 ms is additional wait time. Of the earlier implementation's on-CPU samples, 13% fall in Swift and Objective-C runtimes, compared with 2% for the current one.
- The hypothesis that the extra overhead is a fixed machine-independent cost does not hold: it is 3.2 ms on the M6 and 5.2 ms on the M3 Ultra, in the same direction on both machines.

Inferred from the code, not verified by changing it: on its fast path, the earlier implementation evaluates both token positions through the full prediction head and output head regardless of whether the candidate is accepted, whereas mlx-rt evaluates only the row needed for sampling. This explains the instruction and CPU-time differences, though extra GPU time was not measured directly (see Limitations).

### 2. Reading a prompt: CPU time and reading a table by row

![CPU time per 1,000 tokens when reading 16,384 tokens, and the share of the submitting thread's samples spent waiting on row reads](../../../assets/LN-0013/fig2-prefill-cpu-en.svg)

A 16,384-token prompt is processed. Step size is the number of tokens fed per forward pass; because the two implementations default to different step sizes (2,048 earlier, 1,024 current), both step sizes are measured on both.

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

- At each side's default step size, the earlier implementation uses 3.8 times (M6) and 23 times (M3 Ultra) as much CPU time per 1,000 tokens. Throughput differences are much smaller (7.8% and 24.7%) because prompt evaluation spends most of its time on the GPU.
- M3 Ultra stack samples (sampled every millisecond): the earlier implementation's process records `pread` at the top of the stack in 8,646 samples, all within concurrent row reads, against 167 in the current one. The earlier implementation's submitting thread waits on these reads in 12% of samples, versus 0.4% in the current one.

Inferred from the code, not verified by changing it: the model uses an on-disk n-gram table read row by row—16 rows per token and 3 `pread` calls per row. The earlier implementation fans these reads out across up to 32 concurrent workers contending on one file in the kernel, whereas mlx-rt sorts needed rows by file offset, coalesces adjacent reads, and reads on the calling thread. Based on the 12% sample share, roughly half of the M3 Ultra prompt-reading gap may lie here; because the earlier implementation was not re-measured with the alternative read strategy, this share is only an estimate.

On the M6, moving the current implementation from step size 1,024 to 2,048 raises CPU time per 1,000 tokens from 73 to 170 ms; the cause was not investigated.

### 3. A tool-calling conversation: how much the prefix cache resumes

![Tokens resumed from the cache for each of the 10 requests of a tool-calling conversation, and the time of the last request](../../../assets/LN-0013/fig3-resumed-tokens-en.svg)

Prefix caching retains state after prompt evaluation so a subsequent request sharing a prefix can resume from the cached point instead of starting over. A 10-request sequence models iterative tool calling, with each prompt extending the prior one by a new tool result. Both sides use a 512 MB cache cap.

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

- At defaults, resumed tokens in the earlier implementation stop increasing after request 6 (1,492 on the M3 Ultra; on the M6 it reaches 1,845 at request 8 and remains flat). Raising its cache cap to 4 GB leaves every turn in this sequence unchanged, ruling out capacity limits.
- With state snapshots enabled, the earlier implementation resumes on every turn at counts close to the current implementation (3,599 vs. 3,584 on the last turn).
- All resumed token counts in the current implementation are multiples of 32.
- Even with nearly identical resumed token counts, the final request is still 25% (M6) and 40% (M3 Ultra) faster in the current implementation; this remaining difference was not broken down further.
- In a separate 6-turn follow-up set over roughly 3,000 tokens of context, the earlier implementation at defaults fails to resume on every other turn (0, 3,027, 3,097, 3,097, 3,235, 3,235) and resumes on all turns at a 4 GB cap, whereas the current implementation resumes on every turn at 512 MB.

Inferred from the code, not verified by changing it: the earlier implementation stores monolithic states that must be resumed whole (states containing linear-attention layers cannot be sliced) and, by default, saves snapshots only when a prompt ends with a user turn. Because tool-calling prompts end with tool results, no new snapshot is saved and later requests can resume only from the last saved point. mlx-rt caches blocks every 32 tokens at fixed block boundaries independent of conversation structure. Why request 8 on the M6 resumed 1,845 tokens was not investigated.

### 4. Loading and the first request

![Load time and the first request after it: the earlier implementation, the earlier one without draft calibration at load, and the current one](../../../assets/LN-0013/fig4-load-first-en.svg)

The earlier implementation performs two extra steps during load: a pass through the model and a draft calibration step (about 2.1 s). Draft calibration can be disabled while the model pass cannot; the current implementation performs neither. Rows two and five below show the earlier implementation with draft calibration disabled.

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

- According to its own logs, the earlier implementation's M6 load comprises 0.54 s graph construction, 2.39 s model pass, and 2.15 s draft calibration. Of the current implementation's 2.84 s load, 0.08 s is user CPU and 2.4 s kernel CPU, reflecting largely reading 17.8 GB of weights.
- Draft calibration accounts for 90% (M6) and 65% (M3 Ultra) of the load-time gap.
- On the M6, the current implementation's first request is 0.68 s slower than its second, with 1.38 s of kernel CPU time (0.19 s on the second) and a 0.57 GB increase in process footprint (0.09 GB for the earlier implementation); skipping vision weights or disabling the prefix cache does not change this. On the M3 Ultra, the first request also uses more CPU time (430 vs. 175 ms) without taking longer.
- With draft calibration removed, load plus request 1 is 0.17 s slower in the current implementation on the M6 and 0.96 s faster on the M3 Ultra.

Inferred, not verified: because the current implementation runs no forward pass during load, first-time GPU use of weights and scratch buffers falls on the first request, whereas the earlier implementation incurs that cost during its load-time model pass.

### 5. Where the defaults differ

Several defaults differ between the two implementations. Aligning them one at a time widens some gaps and narrows others; both default to having the prediction head enabled, with the dual-off row included as a reference:

| Item | Earlier | Current | After aligning |
|---|---|---|---|
| Step size | 2,048 | 1,024 | Margin by which the current implementation reads 16,384 tokens faster: on the M6 from 7.8% to 21.7% (both at 1,024) and 17.2% (both at 2,048); on the M3 Ultra from 24.7% to 29.3% and 30.9% |
| Effect of step size on peak memory while reading a prompt | 2,048 | 1,024 | Current minus earlier: on the M6 from −0.42 GB to +0.36 GB and +0.11 GB; on the M3 Ultra from −1.53 GB to −0.08 GB and −0.45 GB |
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

- At defaults, the current implementation's lower peak footprint during prompt reading reflects its smaller default step size rather than the runtime itself. Doubling the step size raises peak memory by 0.5–0.8 GB (M6) and 1.1–1.5 GB (M3 Ultra); once step size is matched, the two implementations sit within 0.1–0.5 GB of each other with opposite signs on the two machines.
- A smaller step size carries a throughput cost: reading 16,384 tokens at the current implementation's default 1,024 is 8% (M6) and 5% (M3 Ultra) slower than at 2,048.
- During decoding, the current implementation holds roughly 1.0 GB more memory, of which 0.75 GB comes from the vision weights.

### 6. Whether the output is the same

Temperature 0, 512 output tokens, 3 prompts; each configuration runs 3 times and configuration pairs are compared pairwise.

| Comparison | Pairs | Token-identical | Shared prefix as a share of the length |
|---|---|---|---|
| Rerun of one configuration | 9 | 9 | 100% |
| Within one implementation, changing step size, draft calibration, the vision part or the prefix cache | 27 | 27 | 100% |
| Current implementation: head on against off | 27 | 0 | 2.5–2.6% |
| Earlier implementation: head on against off | 27 | 0 | 1.9–2.0% |
| Current against earlier, each at defaults | 27 | 0 | 2.5–2.9% |
| Current against earlier, head off on both | 27 | 0 | 0.4–1.9% |

Each implementation is deterministic: reruns of the same configuration are token-identical, as are changes that leave the numerical computation untouched. Across the two implementations, outputs diverge within the first few percent of the response—about as early as when toggling the prediction head within one implementation. This note therefore compares the speed of two numerically distinct computations rather than two algorithms producing the same sequence.

## Method

- **The two implementations**: two implementations of the same inference server built from the same commit. The earlier implementation uses the [Swift bindings](https://github.com/ml-explore/mlx-swift) of [MLX](https://github.com/ml-explore/mlx); the current one uses [mlx-rt](https://github.com/Keith-CY/mlx-rt) 0.3.1, a Rust runtime built on MLX. Both execute on the GPU via Metal.
- **Model**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp), using identical weight files.
- **Machines**: M6 32 GB (macOS 27.0.1) and M3 Ultra 256 GB (macOS 26.4.1).
- **One run**: a single server process with no memory cap, bound only to the loopback interface; the current implementation does not persist the prefix cache to disk, and the cache directory is cleared before each run. Measured in sequence: load; first three requests after load (about 840 tokens each, distinct prompts, 16 output tokens); decoding (3 requests of 512 output tokens each, streaming, temperature 0); prompt reading (4,096 and 16,384 tokens, two requests each).
- **Configurations**: each side's defaults; prediction head off; step sizes swapped; earlier implementation without load-time draft calibration; prefix cache off; current implementation without vision weights. 10 configurations on the M6 and 7 on the M3 Ultra; 3 runs each in rotation, reporting medians.
- **Accounting**: process resource usage is recorded before and after each phase (user and kernel CPU time across all threads, executed instructions, and process footprint), with process footprint also sampled every 0.2 s. Forward passes are counted from gaps between consecutive streamed chunks (gaps over 3 ms count as one pass).
- **Stack sampling**: `/usr/bin/sample` at 1 ms intervals; sampled runs are excluded from timing tables.
- **Multi-turn conversations**: one set of 10 iterative tool-calling requests and one set of 6 follow-up questions over roughly 3,000 tokens of context, recording prompt length, resumed cache tokens, and latency per request—one run per configuration.
- **Comparing output**: temperature-0 responses are compared token by token pairwise for exact identity and shared prefix share of total length.
- **Excluded data**: in round 1 on the M3 Ultra, 5 configurations experienced interference from other machine load; the full round was discarded and replaced by round 4.
- **"Measured" and "inferred"**: passages labelled measured come from the accounting above; passages labelled inferred are explanations read from both codebases without code modifications to verify them.

## Reproduce

Because the two server implementations are private, the exact runs in this note cannot be reproduced as written. The dataset, runtime, and model are public, and the portions that can be replicated follow.

Data files reside in [`data/LN-0013/`](../../../data/LN-0013/) and are documented in its `README.md`. The second table of section 1 can be recomputed from `decode-step.csv`:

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
