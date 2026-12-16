---
id: LN-0009
title: "Experts on SSD: mapping file pages in place into a stacked tensor"
subtitle: "M6 32 GB, Qwen4-35B-A3B, expert limit 1.35–6.75 GB: prompts read 24–54% faster than one expert at a time, decode step latency unchanged"
date: 2026-12-16
updated: 2026-12-16
type: 方法
category: model-engineering
confidence: 初步
topics: [Engine performance, Memory and caching, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp]
hardware: [M6 32 GB, M3 Ultra 256 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://huggingface.co/Qwen/Qwen4-35B-A3B
  - https://github.com/ml-explore/mlx
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/102
  - https://developer.apple.com/documentation/metal/mtldevice/makebuffer(bytesnocopy:length:options:deallocator:)
  - https://github.com/Anemll/flash-moe
  - https://github.com/Anemll/anemll-flash-llama.cpp
supersedes: []
datasets: []
cover: ../../../assets/LN-0009/cover.svg
lang: en
summary: "When the expert weights of a mixture-of-experts model stay on the SSD, one forward pass over a piece of a prompt uses a hundred or more distinct experts per layer, and computing them one at a time costs accordingly. We reserve a fixed range of virtual addresses per layer as slots and map the file pages of the selected experts into it in place with mmap(MAP_FIXED), so that a layer's experts form one stacked tensor without a copy and the batched algorithm used when all experts are resident applies. On an M6 32 GB, with Qwen4-35B-A3B and an expert memory limit of 1.35–6.75 GB, prompt-reading throughput is 24–54% above the one-expert-at-a-time path (more for smaller chunks); decode steps keep that path and their latency is unchanged; when every pass over the prompt uses the slots, the logits after the prompt are bit-identical to those with all experts resident. An ablation that copies experts into the slots reaches only 22–24% of the in-place throughput. Started with the expert files evicted from the page cache (a cold start), prompts read in chunks remain 27–37% faster than one expert at a time."
---

> A model engineering note from Luoke Labs. The problem: with expert weights on the SSD and only part of them resident under a memory limit, prompt-reading throughput is more than 30% below that with all experts resident. This note gives a method that removes most of that gap using virtual-memory page mapping, with its controls, an ablation and its limitations.

## Conclusions

- **The hypothesis holds: the file pages of the selected experts can be arranged as one stacked tensor without a copy.** We reserve a fixed address range per layer, map each expert's pages in the weight file onto a slot of it with `mmap(MAP_FIXED)`, and hand the whole range to MLX as one array over external memory. On both the M6 and the M3 Ultra, Metal accepts it as a no-copy buffer: the number of fallbacks to a copy is 0 in every run.
- **Prompt-reading throughput is 24–54% above the one-expert-at-a-time path; decode step latency is unchanged.** With a 4 GB expert memory limit and a 1,024-token prompt read in one pass, it rises from 958–959 to 1,243–1,244 tokens/s (1,562 with all experts resident); reading 4,096 tokens in chunks of 128, from 267–269 to 412–413. Decode steps keep the one-at-a-time path: 33.1–33.4 ms/token for both.
- **Zero copy is a necessary condition.** In the ablation that copies experts into the slots, prompt reading reaches 276–299 tokens/s, 22–24% of in-place mapping (1,269–1,272) and below the one-at-a-time path (957).
- **It applies to prompt reading only.** With slots on every pass, decode step latency is 1.4–2.0 times that of the one-at-a-time path (4 GB limit: 66.2 against 33.1–33.4 ms/token). The path is therefore chosen by the number of tokens in a pass; the two paths cross between 16 and 32 tokens, and the threshold is set to 32.
- **The gain persists on a cold start, and narrows.** Started with the expert files evicted from the page cache, with a 4 GB expert memory limit and 4,096 tokens read in chunks of 512, mapped slots reach 811–815 tokens/s against 641–642 one at a time (27% higher); in chunks of 128, 349–350 against 254–259 (36% higher). With a warm page cache in the same session the gains are 30% and 45%. A cold start lowers mapped slots by 7–12% and one at a time by 4–8%.
- **Bit-identity with resident experts is conditional.** The logits after the prompt are bit-identical to resident experts only when every pass over the prompt uses the slots. Under a limit, chunks shorter than 32 tokens take the one-at-a-time path, whose results differ numerically from resident experts; the difference is rounding caused by a different order of operations, and the two paths are equally far from a float32 reference.

---

## Data

The configuration names are fixed throughout:

| Configuration | Meaning |
|---|---|
| Resident | All experts in memory; the upper bound on throughput |
| One at a time | Control: each expert mapped as a no-copy buffer; the selected experts computed one by one and combined with the router's weights |
| Mapped slots | The method: passes of at least the threshold number of tokens use the slots (prompt reading), the rest go one at a time (decode steps) |
| Slots every pass | Every pass uses the slots |
| Copied slots | Ablation: a slot holds a copy read into process memory |

Unless stated otherwise, each configuration was run twice and the tables give the range of the two runs; a single value means one run, or two equal ones.

### Prompt reading and decode steps

A 1,024-token prompt read in one pass, then 256 decode steps, multi-token prediction head off, threshold 16.

![With a 4 GB expert memory limit: prompt-reading throughput and decode step latency of three configurations](../../../assets/LN-0009/fig1-prefill-decode-en.svg)

| Expert memory limit | Configuration | Prompt reading (tokens/s) | Decode step (ms/token) |
|---|---|---:|---:|
| none | Resident | 1,562 | 24.0–24.4 |
| none | Slots every pass | 1,574 | 23.33 |
| 6.75 GB | One at a time | 993–1,006 | 32.9–33.0 |
| 6.75 GB | Mapped slots | 1,241–1,242 | 32.6 |
| 6.75 GB | Slots every pass | 1,310–1,321 | 62.6–63.3 |
| 4 GB | One at a time | 958–959 | 33.1–33.4 |
| 4 GB | Mapped slots | 1,243–1,244 | 33.1–33.4 |
| 4 GB | Slots every pass | 1,277–1,278 | 66.2 |
| 1.35 GB | One at a time | 952–953 | 37.3–37.7 |
| 1.35 GB | Mapped slots | 1,238–1,243 | 37.0 |
| 1.35 GB | Slots every pass | 1,255–1,257 | 52.5–52.7 |

- Mapped slots read prompts 24% (6.75 GB) to 30% (4 GB, 1.35 GB) faster than one at a time; decode step latency is indistinguishable from one at a time within the range of two runs.
- Slots every pass read prompts another 1–6% faster, but their decode step latency is 1.4–2.0 times that of one at a time.
- With no limit, slots every pass run at the speed of resident experts.

With the multi-token prediction head on, each decode step reads 2 tokens (ms/step):

| Expert memory limit | Resident | One at a time | Mapped slots | Slots every pass |
|---|---:|---:|---:|---:|
| none | 30.7–31.0 | | | |
| 4 GB | | 43.1–43.3 | 43.2–43.4 | 87.8–87.9 |
| 1.35 GB | | 52.3–52.5 | 50.9–51.0 | 62.5 |

### Gain by chunk size

A 4,096-token prompt, 4 GB expert memory limit, threshold 16, read in chunks of different sizes (tokens/s). The gain is computed from the midpoints of the two runs.

| Chunk (tokens) | Resident | One at a time | Mapped slots | Slots every pass | Gain of mapped slots over one at a time |
|---:|---:|---:|---:|---:|---:|
| 128 | 657–735 | 267–269 | 412–413 | 439–442 | 54% |
| 512 | 1,168–1,255 | 655–660 | 897–900 | 924–930 | 37% |
| 1,024 | 1,407–1,451 | 923 | 1,184–1,206 | 1,230–1,240 | 29% |

Mapped slots are 3–6% below slots every pass: their slots keep nothing between chunks.

### Remeasured with the threshold at 32

The threshold was finally set to 32. The table below is a remeasurement with threshold 32 in a separate measurement session (4 GB expert memory limit). In that session the control itself was about 4% lower than above, so comparisons are made within one session only.

| Load | Measured | Resident | One at a time | Mapped slots |
|---|---|---:|---:|---:|
| 1,024 tokens in one pass | Prompt reading (tokens/s) | 1,556 | 915–922 | 1,198–1,200 |
| then 256 steps, head off | Decode step (ms/token) | 24.4 | 34.1 | 34.0–35.6 |
| then 256 steps, head on | Decode step (ms/step) | | 44.0 | 44.3 |
| 4,096 tokens, chunks of 128 | Prompt reading (tokens/s) | | 228–245 | 361–362 |
| 4,096 tokens, chunks of 512 | Prompt reading (tokens/s) | | 617–641 | 823–826 |

The relative gains agree with those at threshold 16: 31% in one pass, 53% in chunks of 128, 31% in chunks of 512.

The remaining limits and loads were remeasured with threshold 32 in a third measurement session (resident experts have no limit and are listed on the rows of the same load):

| Expert memory limit | Load | Measured | Resident | One at a time | Mapped slots |
|---|---|---|---:|---:|---:|
| 6.75 GB | 1,024 tokens in one pass | Prompt reading (tokens/s) | 1,556–1,562 | 995–999 | 1,249–1,250 |
| 6.75 GB | then 256 steps, head off | Decode step (ms/token) | 24.0–24.3 | 33.1–33.4 | 33.8–33.9 |
| 1.35 GB | 1,024 tokens in one pass | Prompt reading (tokens/s) | 1,556–1,562 | 944–949 | 1,241–1,245 |
| 1.35 GB | then 256 steps, head off | Decode step (ms/token) | 24.0–24.3 | 37.5–38.1 | 36.9–37.2 |
| 1.35 GB | 1,024 tokens in one pass, head on | Prompt reading (tokens/s) | 1,554–1,561 | 923–928 | 1,244–1,249 |
| 1.35 GB | then 256 steps, head on | Decode step (ms/step) | 30.8–31.1 | 52.3–52.6 | 51.2–51.4 |
| 4 GB | 4,096 tokens, chunks of 1,024 | Prompt reading (tokens/s) | 1,358–1,461 | 925–932 | 1,190–1,202 |

"Read a prompt, then decode" alternated four times (1,024 tokens, chunks of 512, 4 GB expert memory limit, threshold 32):

| Configuration | Prompt reading (tokens/s) | Median decode step (ms/token) | First step after the prompt (ms) |
|---|---:|---:|---:|
| One at a time | 601–698 | 35.5–37.2 | 42–46 |
| Mapped slots | 867–930 | 33.9–35.7 | 43–48 |

- Gain in prompt reading: 25% at 6.75 GB, 31% at 1.35 GB (35% with the head on), 29% in chunks of 1,024, all within the 24–54% found at threshold 16; the gain is present in every one of the alternating rounds.
- The midpoints of decode step latency differ from one at a time by −1.1 to +0.6 ms, in no consistent direction.
- Peak rise of wired memory in the same session (system-wide, 4 GB expert memory limit): while decoding, 7.7 GiB one at a time, 6.6 GiB for mapped slots, 15.7–16.6 GiB for resident experts; while reading an 8,192-token prompt, 7.0–7.1 GiB one at a time, 3.1–3.3 GiB for mapped slots, 16.3 GiB for resident experts.

### Cold start

A cold start means that before every run the pages of the 40 expert files are evicted from the page cache (13,440 MiB in all); in the run that follows, each expert is read from the SSD the first time it is used and is found in the page cache thereafter. During a run after eviction the system paged in 10.4–11.5 GiB, against 0.0–0.3 GiB in the warm control. This is a fourth measurement session, threshold 32, with warm and cold runs taken in the same session. A 4,096-token prompt read in chunks (tokens/s); the gain is computed from the midpoints of the two runs.

| Expert memory limit | Chunk (tokens) | Page cache | One at a time | Mapped slots | Gain of mapped slots over one at a time |
|---|---:|---|---:|---:|---:|
| 4 GB | 512 | warm | 671 | 875–876 | 30% |
| 4 GB | 512 | cold start | 641–642 | 811–815 | 27% |
| 4 GB | 128 | warm | 270–276 | 396 | 45% |
| 4 GB | 128 | cold start | 254–259 | 349–350 | 36% |
| 1.35 GB | 512 | warm | 678 | 886–888 | 31% |
| 1.35 GB | 512 | cold start | 641–646 | 821–825 | 28% |
| 1.35 GB | 128 | warm | 282–283 | 404 | 43% |
| 1.35 GB | 128 | cold start | 256–263 | 354–356 | 37% |

The 256 decode steps after a 1,024-token prompt (4 GB expert memory limit, ms/token):

| Page cache | One at a time, median | One at a time, slowest step | Mapped slots, median | Mapped slots, slowest step |
|---|---:|---:|---:|---:|
| warm | 33.7 | 43.6–45.5 | 33.6–34.5 | 43.1–50.3 |
| cold start | 34.3 | 52.4–57.6 | 35.0–35.3 | 56.9–57.3 |

- On a cold start, mapped slots read prompts 7–12% slower than warm and one at a time 4–8% slower; the gain of mapped slots over one at a time falls from 30–45% to 27–37%.
- The cost of a cold start is concentrated at the beginning: in chunks of 128 with a 4 GB expert memory limit, the first timed chunk to meet uncached experts takes 0.75 s with mapped slots (0.32 s warm) and 0.84 s one at a time (0.46 s warm), and the chunks after it fall back (0.56, 0.49 and 0.39 s for the next three with mapped slots).
- The median decode step is 0.6–1.1 ms/token higher by midpoints, and the slowest step rises from 43–50 ms to 52–58 ms.
- In this session the warm gain in chunks of 128 is 43–45%, below the 53–54% of the first two sessions; sessions differ by more than the two runs within a session do, so comparisons are made within a session only.
- The timing example computes the first two chunks of the prompt once before the clock starts, so the cold-start throughput of "1,024 tokens in one pass" was not captured; the whole process takes 7–8 s longer on a cold start (18.5–18.6 s against 10.7–11.1 s for mapped slots), most of it outside the timed region.

### Choosing the threshold

A 512-token prompt, 4 GB expert memory limit, read in chunks of 4–64 tokens, one at a time against slots every pass (tokens/s).

![Ablation: prompt-reading throughput of in-place mapping, copied slots and one at a time; and where the two paths cross as the chunk grows](../../../assets/LN-0009/fig3-ablation-threshold-en.svg)

| Chunk (tokens) | One at a time | Slots every pass |
|---:|---:|---:|
| 4 | 73–74 | 60 |
| 8 | 102–108 | 87–88 |
| 16 | 143–146 | 124 |
| 32 | 141–143 | 167 |
| 64 | 191–192 | 220–221 |

The two paths cross between 16 and 32 tokens.

### Cost of switching paths

"Read a prompt (1,024 tokens, chunks of 512), then decode" alternated four times, 4 GB expert memory limit, threshold 16.

| Configuration | Prompt reading (tokens/s) | Median decode step (ms/token) | First step after the prompt (ms) |
|---|---:|---:|---:|
| One at a time | 603–695 | 35.5–37.6 | 42–45 |
| Mapped slots | 885–928 | 33.5–35.4 | 43–47 |
| Slots every pass | 903–969 | 71–80 | |

Mapped slots keep their prompt-reading gain in every round; the first decode step after a prompt is indistinguishable from one at a time.

### Ablation: what zero copy contributes

A 1,024-token prompt read in one pass, then 256 decode steps, slots on every pass.

| Configuration | Expert memory limit | Prompt reading (tokens/s) | Decode step (ms/token) | Peak process footprint (GB) |
|---|---|---:|---:|---:|
| One at a time | 3.4 GB | 957 | 33.73 | 4.54 |
| Slots every pass (mapped in place) | 3.4 GB | 1,269–1,272 | 65.08 | 4.13–4.15 |
| Copied slots | 3.4 GB | 276–299 | 63.27 | 7.94 |
| Copied slots | 1.35 GB | 228–246 | 61.00 | 5.79–5.82 |

The footprint of copied slots is 3.8 GB above that of in-place mapping, which is the size of the experts in the slots: copied experts count towards the process footprint, mapped ones do not (next section).

### Memory

- **Mapped experts do not count towards the process footprint.** Pages mapped into a GPU no-copy buffer are wired by the system and are not memory of the process. In every configuration under a limit the peak process footprint is 4.1–4.6 GB; with no limit it is 4.37 GB for slots every pass and 18.47 GB for resident experts, while the two wire a comparable amount of memory.
- **What bounds the memory in use is the expert memory limit, not the process footprint.**

Wired memory, the rise of the system-wide count over idle, 4 GB expert memory limit:

| Phase | Resident | One at a time | Mapped slots | Slots every pass |
|---|---:|---:|---:|---:|
| Decoding (GiB) | 15.7 | 6.4 | 5.9–6.5 | 6.5 |
| Reading an 8,192-token prompt (GiB) | | 6.9 | 3.1 | 3.1 |

Peak active memory as counted by MLX itself (4 GB expert memory limit): 6.98 GB for mapped slots, 7.88 GB one at a time. While reading a prompt, mapped slots hold, on top of the experts within the limit, at most one layer's selected experts (about 0.34 GiB for this model).

### Slot miss rate while decoding

For slots every pass, the share of selected experts that were not in a slot over 256 decode steps:

| Expert memory limit | Miss rate |
|---|---:|
| 6.75 GB | 6% |
| 4 GB | 13% |
| 1.35 GB | 35% |

### Agreement with resident experts

Checked on an M3 Ultra 256 GB with the released weights and 5 prompts (44 to 1,300 tokens).

| Configuration | Expert memory limit | Logits after the prompt | The 25 greedy tokens that follow | Largest difference in decode step logits |
|---|---|---|---:|---:|
| Slots every pass | 1.35 GB, 3.4 GB, none | bit-identical | — | — |
| Mapped slots | 1.35 GB, 4 GB | bit-identical | 25 / 25 | 5.9 |
| One at a time | 1.35 GB, 4 GB | not bit-identical | 22–24 / 25 | 12.8 |

- The decode steps of mapped slots take the one-at-a-time path, whose products differ from those of resident experts, so decode step logits are not bit-identical.
- Slots every pass were compared in a separate check: the logits compared were bit-identical, and two concurrent requests through the batcher with the multi-token prediction head produced the same tokens; the 25 decode tokens were not counted the way the table does.
- **The condition for bit-identity.** The prompts of the table are read in one pass each; every pass is at least the threshold long and uses the slots. Under a limit, chunks shorter than 32 tokens take the one-at-a-time path; when a prompt is read in chunks some of which are that short, the state after the prompt is no longer bit-identical to resident experts, and outputs with and without mapped slots may differ token for token. A user of the library that cuts prompts at the positions where it keeps state observed this: of 13 requests, the opening equalled that of resident experts in 4 with mapped slots and in 5 without.

### Where the difference between one at a time and resident comes from

The outputs of the one-at-a-time path are not bit-identical to resident experts. To decide whether this is a defect of the implementation, the two paths were compared layer by layer on an M3 Ultra 256 GB, with a forward pass of resident experts in float32 as the reference (4 prompts of 44 to 1,300 tokens; 3 of them in the layer-by-layer comparison).

| Comparison | Result |
|---|---|
| Given the same input state, the experts the router selects in the 40 layers | all equal |
| Given the same input state, the experts' output of each layer in a single decode step | bit-identical |
| Given the same input state, the experts' output of each layer while reading the prompt (3 prompts × 40 layers) | Of the 120 (prompt, layer) pairs, in 42 at most 0.2% of the values differ, relative RMS difference 1.6×10⁻⁵–2.0×10⁻⁴; in 78, 10–37% of the values differ, relative RMS difference 0.6×10⁻³–3.9×10⁻³ |
| Relative distance of each layer's expert output from the float32 reference | 1.1×10⁻²–1.4×10⁻¹ for both paths, within 1% of each other |
| Logits of the one-at-a-time path under three limits (none, 4 GB, 1.35 GB) | all 100 rows bit-identical |
| Of 100 decode steps given the same preceding tokens, those selecting the token of the float32 reference | 92 one at a time, 92 resident |
| Largest difference in decode step logits | 12.78 between one at a time and resident; 12.62 between the float32 reference and resident at the same step |

- The two paths differ only in the passes that read a prompt, by about one rounding step of the storage precision (bfloat16), which is less than the distance of either path from the float32 reference. The difference accumulates through the layers: when each path continues from its own state, the relative RMS difference of the state grows from 1.7×10⁻⁵ at the first layer to the order of 10⁻¹.
- Of the 9 steps where one at a time and resident select different tokens, in 8 the lead of the resident choice is at most 0.625 (one bfloat16 step at that magnitude is 0.125; 2 of the 8 are ties); in the remaining one the lead is 4.375, and there the float32 reference selects the token of the one-at-a-time path.
- Conclusion: this is a rounding difference from a different order of operations, not a defect; the two paths are equally close to the float32 reference. Which compute kernel the difference arises in is a judgement from reading the source and was not verified layer by layer.

All numbers are in [`data/LN-0009/results.csv`](../../../data/LN-0009/results.csv).

## Method

### Problem and hypothesis

Let E be the number of experts per layer (256 here) and k the number the router selects per token (8 here). With the experts in files, the control path splits the computation into as many small operations as there are distinct selected experts. A decode step involves 8 experts per layer; a chunk of a prompt often selects a hundred or more distinct experts per layer, and the cost grows with them. With all experts resident there is no such cost: a layer's experts are one stacked tensor, rows are gathered by index, and one batched operation computes them.

Hypothesis: if a layer's selected experts can be arranged as one contiguous stacked tensor without copying weights, prompt reading can use the batched algorithm of resident experts while memory stays bounded by the limit.

### The method: in-place page mapping into per-layer slots

![The pages of experts in the weight file are mapped in place into the slots reserved for a layer and form one stacked no-copy tensor](../../../assets/LN-0009/fig2-mechanism-en.svg)

1. **Write the expert files.** Each weight tensor of the experts is laid out expert by expert in a file, aligned to whole pages.
2. **Reserve addresses.** For each weight tensor of each layer, reserve one contiguous range of virtual addresses (anonymous `mmap`, `PROT_NONE`) of "number of slots × bytes of that tensor for one expert". This takes no physical memory.
3. **Fill a slot.** When a selected expert is not in a slot, map its pages of the file onto a slot's address with `mmap` and `MAP_FIXED | MAP_SHARED`. The physical pages in the slot are the file's pages in the system page cache; no byte is copied.
4. **Build the stacked tensor.** Make an array over external memory with the start of the reserved range as its data pointer and the number of filled slots as its first dimension. Where the data is page-aligned and Metal accepts it, MLX uses it as a no-copy buffer; otherwise it falls back to a copy, which is counted.
5. **Compute.** The router's expert indices are translated to slot indices through an expert-to-slot table; the gather and the matrix operations after it are those of resident experts, one batched operation per layer.
6. **Evict.** When the slots run out, the least recently used expert is evicted: after everything computed from those slots has completed, anonymous empty pages are mapped at its address, which releases the file's pages.

In-place mapping requires that every weight tensor fills whole pages exactly; otherwise the method degrades to reading experts into process memory, the "copied slots" of the ablation.

As a technical contrast: existing implementations that keep experts on SSD (for example [flash-moe](https://github.com/Anemll/flash-moe) and [anemll-flash-llama.cpp](https://github.com/Anemll/anemll-flash-llama.cpp)) read experts into slots with `pread`, which is the copy of our ablation; here a slot holds the file's pages themselves.

### Choosing the path by the number of tokens in a pass

The stacked tensor is rebuilt whenever the slots change, a fixed cost per pass. A threshold therefore decides: a pass of at least the threshold number of tokens uses the slots, a shorter one the one-at-a-time path. A decode step reads 1 token (2 with the multi-token prediction head) and goes one at a time.

Under a limit, the whole limit belongs to the one-at-a-time path; the slots keep nothing between passes, and while a prompt is read they hold at most one layer's selected experts on top, released when the next layer's are placed or the first decode step begins. With no limit every expert has a slot of its own and every pass uses the slots.

### Conditions

- **Machines**: timings on an M6 32 GB (internal SSD) with no other load. The agreement checks and the test suite on an M3 Ultra 256 GB.
- **Model**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp), commit `ef6dc3d`, text only. 40 layers, 8 of 256 experts per layer.
- **Engine**: [mlx-rt](https://github.com/Keith-CY/mlx-rt), a Rust runtime on [MLX](https://github.com/ml-explore/mlx). The control is its main branch (commit `6691078`); the method is implemented in [this pull request](https://github.com/Keith-CY/mlx-rt/pull/102) (measured at commit `c4aa736`, since merged into main as `45fb7ad`). Release build. What ran is the repository's timing example: one sequence, no HTTP server, no concurrency.
- **Loads**: the prompt is the tokens of a fixed text; decoding is greedy.
  - 1,024 tokens in one pass, then 256 decode steps; with the multi-token prediction head off and on.
  - 4,096 tokens in chunks of 128, 512 and 1,024.
  - 512 tokens in chunks of 4–64, to choose the threshold.
  - "Read a prompt, then decode" alternated four times, to test the cost of switching paths.
- **Expert memory limit**: 6.75, 4, 3.4 and 1.35 GB, and none.
- **Page cache**: except in "Cold start", all timings were taken with a warm page cache (the expert files had been read before; the machine was idle). For a cold start, before every run each of the 40 expert files is mapped shared and read-only and `msync(MS_INVALIDATE)` is called on the mapping, which removes its pages from the page cache; the difference of the pageins count of `vm_stat` before and after the run confirms that the run read from the SSD.
- **Runs**: two per configuration. The numbers come from four measurement sessions: threshold 16 (the main tables), the remeasurement at threshold 32, the remaining limits and loads at threshold 32, and the cold start; the last three ran the merged commit `45fb7ad`. Sessions are not compared with each other.
- **Memory**: the peak process footprint is the "peak memory footprint" of `/usr/bin/time -l`; wired memory is the system-wide count of `vm_stat`, less its value at idle; MLX's active memory is its own count.
- **Fallback count**: every run prints how many times MLX fell back to copying external memory.

### Correctness checks

- Unit tests on a small model: the slot configurations (fewer slots than a pass selects, as many as one token selects, no limit, copies, the path chosen by token count) against resident experts bit for bit, through prompts read in chunks, decode steps with proposed tokens, and concurrent requests through the batcher. The whole suite: 734 passed, 0 failed, 23 ignored.
- Released weights: see "Agreement with resident experts".
- The check on released weights found and fixed one error: with few experts stacked, MLX chooses a different gather algorithm and logits differed by up to 5.8; the sorted flag is now passed only where MLX would choose that algorithm with all experts stacked as well.

## Reproduce

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --revision ef6dc3d4873ef511aa6303ee7975250b15664bff --local-dir model

git clone --recursive https://github.com/Keith-CY/mlx-rt
cd mlx-rt
git checkout 45fb7ad08b22b089a72b46eb82a77223523c7b93
git submodule update --init --recursive
cargo build --release -p qwen4
```

The first run with `--experts-dir` writes the experts to files (about 14.5 GB). In order: resident, one at a time, mapped slots, slots every pass, copied slots:

```bash
Q=./target/release/qwen4
RUN="--model ../model --tokens 1024 --chunk 1024 --steps 256"
E="--experts-dir experts --experts-gb 4"

$Q $RUN
$Q $RUN $E
$Q $RUN $E --experts-slots
$Q $RUN $E --experts-slots --experts-slots-from 1
$Q $RUN $E --experts-slots-copied
```

- Prompts in chunks: `--tokens 4096 --chunk 128 --steps 8` (and 512, 1024).
- Threshold: `--tokens 512 --chunk 4` (and 8, 16, 32, 64), without and with `--experts-slots --experts-slots-from 1`.
- Multi-token prediction head: add `--mtp --rows 2`.
- Four alternating rounds: add `--again 3`.
- `--ids <file>` gives the prompt's token ids (a JSON list); without it the program generates ids, and the experts selected differ from those of real text.
- Cold start: evict the pages of the expert files before every run, then run the commands for prompts in chunks above. Evict with this script (`python3 evict.py experts/*`):

  ```python
  import ctypes, mmap, os, sys
  libc = ctypes.CDLL(None, use_errno=True)
  libc.mmap.restype = ctypes.c_void_p
  libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_longlong]
  libc.msync.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
  libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
  for path in sys.argv[1:]:
      n = os.path.getsize(path)
      if n == 0: continue
      fd = os.open(path, os.O_RDONLY)
      p = libc.mmap(None, n, mmap.PROT_READ, mmap.MAP_SHARED, fd, 0)
      if p in (None, ctypes.c_void_p(-1).value): raise OSError(ctypes.get_errno(), "mmap " + path)
      if libc.msync(p, n, 2) != 0: raise OSError(ctypes.get_errno(), "msync " + path)  # MS_INVALIDATE
      libc.munmap(p, n); os.close(fd)
  ```

- Each run prints the prompt's tokens/s, the median decode step, a line `experts in files` (whose `copied` is the number of fallbacks to a copy) and MLX's active memory. Take the process footprint with `/usr/bin/time -l` and wired memory with `vm_stat` during the run.

## Limitations

- **Cold starts were measured for prompts read in chunks only.** With in-place mapping, a page not yet cached is read on the fault at its first access. Prompts read in chunks and the decode steps after them were measured on a cold start (see "Cold start"); the cold-start throughput of a prompt read in one pass was not captured, because the timing example computes the first chunks once before the clock starts. A further condition is memory pressure, where the page cache cannot hold the expert files: it was tried once, the two runs of one configuration differed several-fold, and no reportable numbers were obtained.
- **One machine, two runs per configuration.** No confidence intervals; other chips, SSDs and system versions were not measured.
- **Wired memory is a system-wide rise**, not a per-process quantity, and includes whatever else changed in the system at the time.
- **Every weight tensor must fill whole pages exactly.** The expert files of this model do; a model or quantization format that does not degrades to copied slots, with the throughput of the ablation table.
- **The documented requirement for no-copy buffers.** Apple's [documentation](https://developer.apple.com/documentation/metal/mtldevice/makebuffer(bytesnocopy:length:options:deallocator:)) requires the memory of a no-copy buffer to lie in a single virtual-memory region. A range assembled page by page with `MAP_FIXED` was accepted on these two machines and the current system version (0 fallbacks to a copy); other system versions were not verified. Where it is refused the results stay correct, but the data is copied.
- **Decode step logits are not bit-identical to resident experts; bit-identity after the prompt is conditional.** The former comes from the one-at-a-time path itself (22–24 of 25 greedy tokens equal to resident) and is a rounding difference (see "Where the difference between one at a time and resident comes from"); with mapped slots all 25 tokens were equal, but only 5 prompts, each read in one pass, were checked. When a prompt is read in chunks some of which are shorter than 32 tokens, those chunks take the one-at-a-time path and the state after the prompt is not bit-identical to resident experts. The effect on generation quality was not evaluated.
- **Decode steps are not faster.** Under a limit a decode step remains about 9 ms/token slower than with resident experts; this method does not address that.
- **The cause of slow decoding is an inference.** "Slots every pass decode slowly because the stacked tensor is rebuilt at every change of the slots" follows from the miss rates and the latencies; no profile was taken.
- **Not checked**: mapped slots against the float32 reference outputs, with a logits hook, and with a draft model; bit-identical results on the M6 (the two machines' GPU algorithms differ); the comparison of the one-at-a-time path with the float32 reference covers 4 prompts of 25 steps each, and the 1,300-token prompt was left out of the layer-by-layer comparison.
- **Not measured through a server.** No HTTP, no concurrency.

## Changelog

- 2026-12-16: first published.
- 2026-12-16: added the cold-start measurements; added the remeasurement of the remaining limits, chunk sizes and alternating rounds at threshold 32; added where the difference between one at a time and resident comes from; stated the condition for bit-identity after the prompt (every pass uses the slots); in the limitations, "cold reads were not measured" became what was and was not measured.
