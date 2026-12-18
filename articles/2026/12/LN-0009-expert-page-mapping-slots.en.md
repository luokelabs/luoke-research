---
id: LN-0009
title: "Experts on SSD: mapping file pages in place into a stacked tensor"
subtitle: "M6 32 GB, Qwen4-35B-A3B: with no expert limit prompts read 16–24% faster than one expert at a time and level with resident experts; under a limit, the 24–54% first published is roughly level since the one-at-a-time path improved"
date: 2026-12-16
updated: 2026-12-19
type: 方法
category: model-engineering
confidence: 初步
topics: [Engine performance, Memory and caching, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp]
hardware: [M6 32 GB, M3 Ultra 256 GB, M2 16 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://huggingface.co/Qwen/Qwen4-35B-A3B
  - https://github.com/ml-explore/mlx
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/102
  - https://github.com/Keith-CY/mlx-rt/pull/106
  - https://github.com/Keith-CY/mlx-rt/pull/111
  - https://developer.apple.com/documentation/metal/mtldevice/makebuffer(bytesnocopy:length:options:deallocator:)
  - https://github.com/Anemll/flash-moe
  - https://github.com/Anemll/anemll-flash-llama.cpp
supersedes: []
datasets: []
cover: ../../../assets/LN-0009/cover.svg
lang: en
summary: "When the expert weights of a mixture-of-experts model stay on the SSD, one forward pass over a piece of a prompt uses a hundred or more distinct experts per layer, and computing them one at a time costs accordingly. We reserve a fixed range of virtual addresses per layer as slots and map the file pages of the selected experts into it in place with mmap(MAP_FIXED), so that a layer's experts form one stacked tensor without a copy and the batched algorithm used when all experts are resident applies. Measured on an M6 32 GB with the current main branch and Qwen4-35B-A3B (warm page cache): with no expert memory limit, prompt-reading throughput is 16–24% above the one-expert-at-a-time path and at the level of all experts resident (1,024 tokens in one pass: 1,568–1,574 against 1,548–1,549 tokens/s), with a decode step median of 23.8–23.9 ms/token (24.5–24.6 resident, 27.7–28.1 one at a time); with an expert memory limit of 1.35–6.75 GB the two paths are roughly level: mapped slots are 2–5% faster for passes of 1,024 tokens, between −5% and +0.5% in chunks of 512, and 12–17% slower in chunks of 128, with equal decode steps. When this article was first published the gain under a limit was 24–54%; a later change aimed at decode steps made the one-at-a-time path read prompts 25–70% faster while the throughput of mapped slots stayed the same, so most of that gap is gone. When every pass over the prompt uses the slots, the logits after the prompt are bit-identical to those with all experts resident. An ablation that copies experts into the slots reaches only 22–24% of the in-place throughput. With the pages of the selected experts looked up in the page cache before a pass computes, and the missing ones read ahead in merged requests (now the default), both paths read prompts 1.4–3.3 times as fast when started with the expert files evicted from the page cache (a cold start), and with a warm page cache the change is between −2.3% and +0.3%. The relative gaps between the two paths in the sections on cold starts, long prompts and the 16 GB machine were measured before that change and have not been remeasured on the M6."
---

> A model engineering note from Luoke Labs. The problem: with expert weights on the SSD and only part of them resident under a memory limit, prompt-reading throughput is more than 30% below that with all experts resident. This note gives a method that removes most of that gap using virtual-memory page mapping, with its controls, an ablation and its limitations.

## Conclusions

- **The hypothesis holds: the file pages of the selected experts can be arranged as one stacked tensor without a copy.** We reserve a fixed address range per layer, map each expert's pages in the weight file onto a slot of it with `mmap(MAP_FIXED)`, and hand the whole range to MLX as one array over external memory. On both the M6 and the M3 Ultra, Metal accepts it as a no-copy buffer: the number of fallbacks to a copy is 0 in every run.
- **With no limit, prompts read 16–24% faster than one expert at a time, level with resident experts.** Current main branch, warm page cache, three runs per cell: 1,024 tokens in one pass, mapped slots 1,568–1,574 tokens/s, resident 1,548–1,549, one at a time 1,348–1,360; 4,096 tokens in chunks of 128, 765–779, 726–731 and 642–646. Decode step median 23.8–23.9 ms/token, against 24.5–24.6 resident and 27.7–28.1 one at a time.
- **Under a limit the two paths are now roughly level; the 24–54% first published is relative to the one-at-a-time path before a later change.** With an expert memory limit of 1.35–6.75 GB, mapped slots are 2.1–3.8% faster for 1,024 tokens in one pass, 2.1–4.5% faster for 4,096 tokens in chunks of 1,024, between −5.1% and +0.5% in chunks of 512, and 12–17% slower in chunks of 128; decode steps are equal (4 GB limit: 28.4–28.8 against 28.3–28.8 ms/token). As first published, at the 4 GB limit: 958–959 → 1,243–1,244 tokens/s (one pass) and 267–269 → 412–413 (chunks of 128). The throughput of mapped slots has not changed since (now 1,220–1,264 and 370–411); the one-at-a-time path has: after a change aimed at decode steps ([mlx-rt#111](https://github.com/Keith-CY/mlx-rt/pull/111)) it reaches 1,175–1,219 and 422–484. See "The two paths on the current main branch".
- **Zero copy is a necessary condition.** In the ablation that copies experts into the slots, prompt reading reaches 276–299 tokens/s, 22–24% of in-place mapping (1,269–1,272) and below the one-at-a-time path (957).
- **Under a limit the slots do not suit decode steps, and the threshold that chooses the path by pass length needs to be set again.** With slots on every pass, decode step latency is 1.4–2.0 times that of the one-at-a-time path (4 GB limit: 66.2 against 33.1–33.4 ms/token, numbers from before the change). The path is therefore chosen by the number of tokens in a pass. The threshold of 32 was set against the one-at-a-time path before the change, when the two paths crossed between 16 and 32 tokens; by the current numbers mapped slots no longer lead in chunks of 512 and are 12–17% slower in chunks of 128, so the threshold should be higher, and the new value has not been measured yet.
- **The change to the one-at-a-time path itself.** After [mlx-rt#111](https://github.com/Keith-CY/mlx-rt/pull/111), the decode step median of the one-at-a-time path at a 4 GB expert memory limit fell from 34.8–36.9 to 30.0–30.2 ms/token (24.5–25.1 with resident experts), 13–20% lower across the limits; with a warm page cache it reads prompts 25–70% faster (4 GB limit: 1,024 tokens in one pass 927–988 → 1,177–1,191 tokens/s; 4,096 tokens in chunks of 128, 260–263 → 444–445). See "After the decode change".
- **The relative gaps between the two paths in the next three points come from commits before this change and have not been remeasured on the M6.** Each configuration's own throughput and the effect of reading ahead still hold. One set was measured on an M2 16 GB at a commit that includes the change (4 GB limit, cold start): 4,096 tokens in chunks of 512, mapped slots 75 tokens/s, one at a time 59.
- **The gain persists on a cold start; its size depends on where the clock starts.** Started with the expert files evicted from the page cache and the first two chunks of the prompt read before the clock starts, with a 4 GB expert memory limit and 4,096 tokens read in chunks of 512, mapped slots reach 811–815 tokens/s against 641–642 one at a time (27% higher); in chunks of 128, 349–350 against 254–259 (36% higher). With a warm page cache in the same session the gains are 30% and 45%. Timed from the first pass of the process (another session), both paths are bound by page-fault reads: 1,024 tokens in one pass run at 123–125 tokens/s on either, chunks of 512 at 325–326 against 302–303 (8% higher), chunks of 128 at 224–225 against 183–186 (22% higher).
- **Cold reads are slow because pages arrive one fault at a time; reading ahead before computing removes most of that.** Before a pass computes, the pages of the selected experts are looked up in the page cache, and those missing are read in requests merged by position in the file (`fcntl(F_RDADVISE)`). This is now the default for experts left in files, and the results are bit-identical to those without it. With a 4 GB expert memory limit on a cold start, 1,024 tokens in one pass go from 123–125 to 374–379 tokens/s one at a time and from 123 to 409–410 with mapped slots; 4,096 tokens in chunks of 512 go from 302–303 to 534–536 and from 325–326 to 655–657. With a warm page cache the change is between −2.3% and +0.3% across configurations, and the median decode step is unchanged. The conclusion holds with 10 GB of memory held by another process (one pass: 121–123 → 365–371 and 120 → 390–395). Three further measures were not made defaults: reading the next layer's predicted experts ahead helps only the first prompt of a cold start and more than halves prompts read in chunks when memory is tight; choosing the path by the share in the page cache, and reads that bypass the page cache, are slower.
- **The gain holds for prompts up to 32K tokens; from 128K the page cache is the limit; a 16 GB machine needs a limit set.** For prompts of 8K and 32K tokens, mapped slots are 16–19% above one at a time in chunks of 2,048 and 29–33% in chunks of 512. At 128K the expert files stay in the page cache only when MLX's buffer cache is returned to the system after every chunk (4 GB expert memory limit: 811 tokens/s one at a time, 918 with mapped slots); at 256K a 32 GB machine cannot keep them and the gain falls to 7–8%. On an M2 16 GB under a limit (1.35–6.75 GB) nothing was swapped out, the default read-ahead brings prompt reading to 1.3–4.4 times, and mapped slots are 3–36% above one at a time (about a fifth below in one condition); without a limit a decode step with mapped slots takes 18–19 seconds, and resident experts do not fit.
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

### The two paths on the current main branch

mlx-rt main branch at commit `001fd8b` (which includes the change to the one-at-a-time path in [mlx-rt#111](https://github.com/Keith-CY/mlx-rt/pull/111); see "After the decode change"), MLX 0.33.0, M6 32 GB, warm page cache, threshold 32. Both paths were measured with one executable in one session: three runs per cell, the two paths of a cell next to each other within a round and alternating which goes first; the tables give the range of the three runs. With no limit every pass uses the slots. To match the sections below, the tables give the numbers with reading ahead off (`--experts-read-none`); with the default read-ahead each cell differs by 1–2% and the conclusions are the same.

Prompt reading (tokens/s). "Against one at a time" is computed within a round; the range over the three rounds is given:

| Workload | Expert memory limit | One at a time | Mapped slots | Resident | Mapped slots against one at a time |
|---|---|---:|---:|---:|---:|
| 1,024 tokens in one pass | 1.35 GB | 1,177–1,218 | 1,221–1,260 | | +3.4 to +3.7% |
| | 4 GB | 1,175–1,219 | 1,220–1,264 | | +3.7 to +3.8% |
| | 6.75 GB | 1,190–1,226 | 1,215–1,257 | | +2.1 to +2.6% |
| | none | 1,348–1,360 | 1,568–1,574 | 1,548–1,549 | +15.5 to +16.5% |
| 4,096 tokens, chunks of 1,024 | 1.35 GB | 1,131–1,168 | 1,163–1,207 | | +2.8 to +3.4% |
| | 4 GB | 1,134–1,169 | 1,178–1,220 | | +3.9 to +4.5% |
| | 6.75 GB | 1,133–1,169 | 1,157–1,201 | | +2.1 to +2.8% |
| | none | 1,298–1,301 | 1,510–1,518 | 1,464 | +16.3 to +16.7% |
| 4,096 tokens, chunks of 512 | 1.35 GB | 883–921 | 840–898 | | −4.9 to −2.5% |
| | 4 GB | 885–924 | 858–917 | | −3.1 to +0.5% |
| | 6.75 GB | 881–921 | 836–893 | | −5.1 to −2.8% |
| | none | 1,082–1,087 | 1,335–1,345 | 1,263–1,267 | +23.4 to +23.8% |
| 4,096 tokens, chunks of 128 | 1.35 GB | 433–484 | 365–401 | | −17.1 to −15.7% |
| | 4 GB | 422–484 | 370–411 | | −15.9 to −12.3% |
| | 6.75 GB | 435–485 | 364–401 | | −17.3 to −16.3% |
| | none | 642–646 | 765–779 | 726–731 | +19.2 to +20.6% |

The 256 decode steps after 1,024 tokens read in one pass, head off (median, ms/token):

| Expert memory limit | One at a time | Mapped slots | Resident |
|---|---:|---:|---:|
| 1.35 GB | 29.8–30.9 | 29.5–30.6 | |
| 4 GB | 28.3–28.8 | 28.4–28.8 | |
| 6.75 GB | 27.8–28.2 | 27.8–28.3 | |
| none | 27.7–28.1 | 23.8–23.9 | 24.5–24.6 |

- **Under a limit the two paths are roughly level.** Mapped slots are 2.1–4.5% faster for passes of 1,024 tokens, between −5.1% and +0.5% in chunks of 512, and 12–17% slower in chunks of 128. Decode steps take the one-at-a-time path in both and their latency is equal. Why mapped slots fall behind for small chunks was not investigated; their slots keep no content from one chunk to the next.
- **With no limit mapped slots are 16–24% faster, read prompts 1–7% faster than resident experts, and their decode step is 0.6–0.8 ms/token lower.**
- **Compared with first publication, the throughput of mapped slots is unchanged and the one-at-a-time path is faster.** 4 GB limit, one pass: mapped slots 1,243–1,244 as first published, 1,220–1,264 now; one at a time 958–959 → 1,175–1,219. Chunks of 128: mapped slots 412–413 → 370–411, one at a time 267–269 → 422–484. Whether the prompt tokens here are the same as in the sessions of the first publication was not recorded, and the MLX version differs (0.33.0 against 0.32.5), so absolute values across sessions are indicative only.
- With the head on (1.35 and 4 GB limits, one pass): mapped slots read the prompt 3.0–5.1% faster; decode steps are 41.8–44.0 against 42.4–44.9 ms/step (1.35 GB) and 39.0–39.8 against 39.1–39.7 (4 GB), 31.4 resident.
- In the cells under a limit, the first round is 3–13% below the other two on both paths; the cause was not investigated.
- Not measured here: a threshold sweep, cold starts, slots on every pass under a limit.

**The sections from here to "A 16 GB machine" come from commits before this change.** The throughput of mapped slots in them still holds; "one at a time" there is the path before the change, and the gains of mapped slots over it are the comparison of that time, not the present gap.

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
- In this session the timing example computes the first two chunks of the prompt once before the clock starts, and the experts those two chunks use are back in the page cache when timing begins; the table above therefore measures a cold start with the beginning already read, and "1,024 tokens in one pass" was not captured in this session. The whole process takes 7–8 s longer on a cold start (18.5–18.6 s against 10.7–11.1 s for mapped slots), most of it outside the timed region. A cold start timed from the first pass of the process is in the next section.

### Reading ahead on cold reads

The cold start of the previous section reads nothing ahead: an expert's pages are read by page faults, one page at a time, as the computation reaches them. A benchmark that only reads files (the expert files of 8 layers, 2,688 MiB, none of it in the page cache, mean of two runs) gives the rate of each way of reading:

| Way of reading | Threads | Rate (MiB/s) |
|---|---:|---:|
| Page faults (one thread touching every page of the mapping) | 1 | 1,411 |
| `pread` into a scratch buffer, one request per expert | 1 | 6,235 |
| `pread`, neighbouring experts merged into one request | 1 / 4 / 8 / 16 | 6,245 / 6,250 / 6,207 / 6,153 |
| `fcntl(F_RDADVISE)`, merged | 1 / 4 | 6,715 / 6,493 |
| `madvise(MADV_WILLNEED)`, merged | 1 / 4 | 3,486 / 6,159 |

Page faults bring pages in at 21–23% of the rate of explicit reads (single-threaded `MADV_WILLNEED` aside). A step was therefore added before the computation: the pages of the selected experts are looked up in the page cache, and those missing are sorted by position in the file, neighbours merged into one request, and read with `fcntl(F_RDADVISE)` (see "Method"). Below, this step off against on by default; sixth measurement session, threshold 32, timed from the first pass of the process (the first chunks are not computed beforehand). "Cold start" is as in the previous section; "warm" is the page cache as the previous run of the same load left it. Prompt reading, tokens/s:

| Expert memory limit | Configuration | Page cache | 1,024 tokens in one pass | 4,096 tokens, chunks of 128 | 4,096 tokens, chunks of 512 |
|---|---|---|---:|---:|---:|
| 4 GB | One at a time | Cold start | 123–125 → 374–379 | 183–186 → 261–262 | 302–303 → 534–536 |
| 4 GB | Mapped slots | Cold start | 123 → 409–410 | 224–225 → 352–355 | 325–326 → 655–657 |
| 4 GB | One at a time | Warm | 964–965 → 950–956 | 284–295 → 284–287 | 679 → 676–686 |
| 4 GB | Mapped slots | Warm | 1,192–1,193 → 1,164–1,166 | 418–419 → 412–414 | 900–908 → 893 |
| 1.35 GB | One at a time | Cold start | 124–125 → 378–379 | 192 → 267 | 302–303 → 535–536 |
| 1.35 GB | Mapped slots | Cold start | 123 → 410 | 225 → 357 | 326–327 → 657–658 |
| 1.35 GB | One at a time | Warm | 939–951 → 932–933 | 298–305 → 295 | 686–694 → 679–681 |
| 1.35 GB | Mapped slots | Warm | 1,194–1,199 → 1,176–1,179 | 421–422 → 415 | 908–911 → 895–898 |

Each cell is "no read-ahead → default read-ahead", the range of two runs each.

- **Cold start**: read-ahead makes prompt reading 1.4–3.3 times as fast (by midpoints: 3.0–3.3 times in one pass, 1.8–2.0 times in chunks of 512, 1.4–1.6 times in chunks of 128).
- **Warm**: the change is between −2.3% and +0.3%, the cost of the lookup in the page cache.
- **Mapped slots over one at a time**: on a cold start without read-ahead the two are equal in one pass (−1%), mapped slots are 8% higher in chunks of 512 and 17–22% higher in chunks of 128; with the default read-ahead they are 8–9%, 23% and 34–35% higher. Warm in this session they are 22–45% higher (default read-ahead) and 24–45% higher (none); the 22–24% in one pass at a 4 GB expert memory limit is below the 30% of the first session for the same configuration. Here the clock includes the cost of the first pass of the process (timed the same way, resident reaches only 732 tokens/s, against 1,562 in the first session), which is the same absolute amount on both paths.
- **Read on a cold start**: none of the 8,207 experts taken into use by 1,024 tokens in one pass is in the page cache, and mapped slots read 10.5 GiB in 3,381 merged requests; of the experts taken into use by the 256 decode steps that follow, 94% are already in the page cache.

The 256 decode steps after a 1,024-token prompt (4 GB expert memory limit, cold start, ms/token):

| Configuration | Read-ahead | Median | Of 20 steps, 19 within | Slowest step |
|---|---|---:|---:|---:|
| One at a time | Off | 34.3–34.7 | 39.9–40.0 | 57.2–97.1 |
| One at a time | Default | 33.8–33.9 | 37.1–37.4 | 56.3–60.3 |
| Mapped slots | Off | 35.2–35.3 | 46.6–47.0 | 58.6–59.2 |
| Mapped slots | Default | 33.9–34.0 | 38.5–38.6 | 56.2–56.9 |

Warm, the median is 33.3–33.6 ms/token with either setting.

**With memory tight.** Another process wires 10 GB with `mlock`, so that the page cache cannot hold all of the expert files (13.1 GiB); a run that would be warm then reads 6.5–9.2 GiB again, and is listed as "partly cached". 4 GB expert memory limit, three runs per cell, tokens/s, "no read-ahead → default read-ahead":

| Configuration | Page cache | 1,024 tokens in one pass | 4,096 tokens, chunks of 512 |
|---|---|---:|---:|
| One at a time | Cold start | 121–123 → 365–371 | 290–296 → 509–515 |
| Mapped slots | Cold start | 120 → 390–395 | 311–317 → 618–621 |
| One at a time | Partly cached | 248–255 → 485–535 | 362–389 → 546–553 |
| Mapped slots | Partly cached | 241–254 → 539–563 | 498–513 → 618–636 |

- The condition is repeatable: each of the four cold-start configurations with the default read-ahead was measured in three batches (three runs each), and the batches differ by at most 4% (mapped slots in one pass: 385–387, 384–389, 390–395); no run of the configurations in the table swapped out. "Partly cached" depends on what the previous run left, and spreads by about 10% in one pass.
- The median decode step after a prompt read in one pass is unaffected (33.7–35.2 ms/token); the slowest step is higher than with memory to spare (74–154 ms, with read-ahead on or off).

**Measures tried and not made defaults** (4 GB expert memory limit; the first five were measured in the fifth session, "overlap" and "share" against a baseline of `pread` read-ahead on 4 threads; the last in the sixth session, against the default read-ahead):

| Measure | Result (tokens/s, cold start unless stated) | Outcome |
|---|---|---|
| Looking up every page of an expert in the page cache | Warm, one pass: one at a time 968–977 → 839–844, mapped slots 1,175–1,196 → 1,010–1,012 | Changed to the first and last page only, and no second lookup of an expert within 1 s |
| Number of reading threads | `pread` on 4 threads equals 8 (mapped slots, one pass: 392–393 against 391–392); `F_RDADVISE` on 1 thread equals 4 (412 against 408) | The default reads on the thread that starts the computation |
| Reads overlapped with computation (one at a time only) | One pass 362–364 → 363–364; chunks of 128, 250–251 → 258–259; chunks of 512, 513–515 → 528–530 | An option, off by default |
| One at a time when under half of the experts are in the page cache | Mapped slots, one pass 392–393 → 344–346; chunks of 512, 623–624 → 590–594 | An option, not used by default |
| Reads that bypass the page cache (copied slots, `F_NOCACHE`) | One pass 183 → 124; chunks of 512, 303 → 68–69; warm, one pass 719–723 → 362–363 | Not included |
| Reading the next layer's predicted experts ahead | See below | An option, off by default |

Reading the next layer's predicted experts ahead (on top of the default read-ahead, confidence threshold 0.9):

| Condition | Load | One at a time | Mapped slots | Read by prediction (GiB) | Of it later used (GiB) |
|---|---|---:|---:|---:|---:|
| Cold start | 1,024 tokens in one pass | 381–382 → 453–455 | 410 → 469–471 | 3.6–4.1 | 2.8–2.9 |
| Cold start | 4,096 tokens, chunks of 128 | 260–262 → 258–260 | 357 → 360–361 | 4.7–4.9 | 3.3–3.5 |
| Cold start | 4,096 tokens, chunks of 512 | 534–535 → 544–550 | 659 → 678–679 | 4.6–5.0 | 3.1–3.6 |
| Warm | 1,024 tokens in one pass | 955–963 → 903–916 | 1,177–1,178 → 1,165–1,171 | 0.9–1.4 | 0 |
| Memory tight, cold start | 1,024 tokens in one pass | 358–360 → 427–437 | 384–389 → 435–443 | 3.6–4.1 | 2.7–2.9 |
| Memory tight, cold start | 4,096 tokens, chunks of 512 | 523–527 → 225–267 | 614–624 → 205–226 | 20.0–23.7 | 9.5–12.7 |
| Memory tight, partly cached | 4,096 tokens, chunks of 512 | 547–567 → 178–222 | 626–658 → 189–207 | 23.3–26.8 | 10.6–14.1 |

- The gain is confined to the first prompt of a cold start read in one pass: 15–19% (23–31% with 4 reading threads as well, 501–503 tokens/s). In chunks it is within 3%.
- Warm, it reads 0.9–1.4 GiB of which nothing is used: what it does is bring into the page cache the part of the expert files this load does not touch.
- With memory tight, prompts read in chunks fall to under half of what they are without prediction, the system pages in 38–54 GiB during a run in place of 13.8 GiB, and the slowest of the decode steps that follow rises from 48–59 ms to 110–154 ms (cold start). The three runs of these configurations spread widely (225–267, for one) and show a direction only.
- At a confidence threshold of 0.9 the decode steps ask for nothing ahead (a decode step's prediction rests on the share of experts a layer selects again on the next step, measured at 0.37). At a threshold of 0.3, with a 32-token prompt and 256 steps: on a cold start 1.2–1.3 GiB is read and 0.35–0.58 GiB of it used; warm, 0.9 GiB is read and none of it used, and the short prompt falls from 153–155 to 124–126 tokens/s (one at a time). The median decode step is unchanged in every condition.

### Long prompts (8K–256K tokens)

This is a seventh measurement session: M6 32 GB, commit `3464648` (read-ahead on by default), prompts taken as the first 8,192, 32,768, 131,072 and 262,144 tokens of a synthetic mail text of about 500 thousand tokens, read in chunks of 2,048 or 512 tokens, page cache warm. Two runs per configuration at 8K and 32K, one at 128K and 256K.

Prompt reading (tokens/s); the gain is computed from the means of the two runs:

| Prompt | Chunk (tokens) | Expert memory limit | One at a time | Mapped slots | Gain of mapped slots over one at a time |
|---|---:|---|---:|---:|---:|
| 8K | 2,048 | 4 GB | 1,144–1,159 | 1,314–1,371 | 17% |
| 8K | 2,048 | 1.35 GB | 1,121–1,145 | 1,328–1,364 | 19% |
| 8K | 512 | 4 GB | 641–652 | 850–854 | 32% |
| 8K | 512 | 1.35 GB | 637–639 | 849–853 | 33% |
| 32K | 2,048 | 4 GB | 1,008–1,016 | 1,185–1,186 | 17% |
| 32K | 2,048 | 1.35 GB | 1,020–1,021 | 1,182–1,184 | 16% |
| 32K | 512 | 4 GB | 601–602 | 778–779 | 29% |
| 32K | 512 | 1.35 GB | 604 | 777–778 | 29% |

128K and 256K (tokens/s, one run each). "Kept" is what the timing example did before; "returned every chunk" gives MLX's buffer cache back to the system after each chunk:

| Prompt | Configuration | Chunk (tokens) | Kept | Returned every chunk |
|---|---|---:|---:|---:|
| 128K | resident | 2,048 | 338 | 988 |
| 128K | one at a time, 4 GB | 2,048 | 500 | 811 |
| 128K | mapped slots, 4 GB | 2,048 | 526 | 918 |
| 128K | one at a time, 1.35 GB | 2,048 | 487 | 815 |
| 128K | mapped slots, 1.35 GB | 2,048 | 532 | 928 |
| 128K | one at a time, 4 GB | 512 | 225 | 511 |
| 128K | mapped slots, 4 GB | 512 | 241 | 666 |
| 256K | one at a time, 4 GB | 2,048 | 415 | 494 |
| 256K | mapped slots, 4 GB | 2,048 | 432 | 528 |
| 256K | one at a time, 1.35 GB | 2,048 | 395 | 489 |
| 256K | mapped slots, 1.35 GB | 2,048 | 436 | 526 |
| 256K | one at a time, 4 GB | 512 | 175 | 412 |
| 256K | mapped slots, 4 GB | 512 | 181 | 445 |

- **Up to 32K the gain is of the same size as for short prompts**: 16–19% in chunks of 2,048 and 29–33% in chunks of 512, with at most 2.9 GiB paged in during a run and nothing swapped out.
- **At 128K, whether the page cache keeps the expert files depends on MLX's buffer cache.** With the cache kept, the configurations under a limit paged in 457–1,530 GiB during a run (the expert files are 13.4 GiB in all), and only 25–36% of the experts taken into use were found in the page cache. With the cache returned every chunk, page-ins fall to 2.3–14.6 GiB and mapped slots are 13–14% above one at a time in chunks of 2,048 and 30% in chunks of 512. The library's interface for reading a prompt in chunks returns the cache after every chunk; the prompts of the earlier sections are at most 4,096 tokens and are not affected.
- **At 256K this machine cannot keep them.** With the cache returned every chunk, the four configurations in chunks of 2,048 still paged in 433–610 GiB, 57–73% of the experts taken into use were in the page cache, and mapped slots are only 7–8% above one at a time. At this length the context itself brings MLX's active memory to 12.3–12.5 GB and its peak to 19.5 GB (7.1 GB and 9.0 GB at 8K), and the memory left to the page cache does not hold all the expert files.
- **Throughput falls with the position in the prompt, in every configuration**: at 128K with the cache returned, cutting the prompt into eight parts by position, the first and the last part read at 1,365 and 774 tokens/s with resident experts, 1,194 and 756 with mapped slots (4 GB), and 1,060 and 672 one at a time (4 GB).
- **The 128K result is sensitive to other memory pressure**: other load appeared on the machine during the second runs, and all four configurations under a limit fell to 478–487 tokens/s with 443–642 GiB paged in. The "returned every chunk" column at 128K therefore rests on one clean run.
- The 256 decode steps after a long prompt (one at a time, 4 GB expert memory limit, median): 34.3–34.5 ms after 8K, 37.1–37.5 after 32K, 42.3 after 128K, 50.0 after 256K; with resident experts 24.9–25.1, 25.8–26.2 and 29.8 ms (the resident run at 256K swapped out and is not listed).

### A 16 GB machine

This is an eighth measurement session: M2 16 GB, the same commit and the same weights, the clock starting at the first pass of the process. Resident experts do not fit on this machine (the control run took swap in use from 0.2 GiB to 5.8 GiB within 17 seconds and was stopped). Two runs per configuration; the tables give the range of the two.

Prompt reading (tokens/s), cold start, "no read-ahead → default read-ahead":

| Expert memory limit | Load | One at a time | Mapped slots |
|---|---|---|---|
| 4 GB | 1,024 tokens in one pass | 42 → 86 | 53 → 88–89 |
| 4 GB | 4,096 tokens, chunks of 512 | 24 → 58–59 | 47–48 → 76 |
| 4 GB | 4,096 tokens, chunks of 128 | 9 → 22–23 | 19 → 30–31 |
| 1.35 GB | 1,024 tokens in one pass | 41–42 → 85–86 | 52–53 → 88–89 |
| 1.35 GB | 4,096 tokens, chunks of 512 | 25 → 59 | 48–49 → 74–75 |
| 1.35 GB | 4,096 tokens, chunks of 128 | 9 → 39–40 | 18–19 → 30 |
| 6.75 GB | 1,024 tokens in one pass | 40–41 → 86 | 52 → 88–89 |
| 6.75 GB | 4,096 tokens, chunks of 512 | 25 → 58 | 46–48 → 75–76 |
| no limit | 1,024 tokens in one pass | 40–41 → 85–86 | 41 → 31 |
| no limit | 4,096 tokens, chunks of 512 | 25–26 → 28 | 24–25 → 23–24 |

The 256 decode steps after 1,024 tokens (median, ms/token), cold start, "no read-ahead → default read-ahead":

| Expert memory limit | One at a time | Mapped slots |
|---|---|---|
| 4 GB | 138–140 → 86–91 | 79–80 → 67.5–67.6 |
| 1.35 GB | 143–146 → 90–91 | 86–87 → 73 |
| 6.75 GB | 136–141 → 100 | 79–81 → 69–70 |
| no limit | 102–103 → 94–102 | 18,144–18,544 → 18,617–18,892 |

- **Under a limit the method is usable on 16 GB.** In 167 of 168 runs nothing was swapped out (1 MiB in one), and the count of fallbacks to a copy is 0. The default read-ahead brings prompt reading to 1.3–4.4 times; mapped slots against one at a time (both with the default read-ahead) are 3–11% higher in one pass, 25–34% in chunks of 512, and 26–36% in chunks of 128 at a 4 GB limit.
- **Without a limit it is not.** Mapped slots read the prompt at 23–45 tokens/s and take 18–19 seconds per decode step. In the commit measured, the default of the expert memory limit is no limit, so a 16 GB machine has to set one.
- **One condition where mapped slots are behind**: at a 1.35 GB limit in chunks of 128, one at a time with the default read-ahead reads 37–40 tokens/s and mapped slots 30. The cause was not looked into.
- **The expert files do not all stay in the page cache on this machine**: in the runs under a limit, 4–67% of the experts taken into use were found in the page cache, and 9–67% when a run followed another (warm), so warm and cold numbers are close (the warm numbers are in the data file). A run paged in 13–24 GiB (one pass), 44–74 GiB (chunks of 512) and 108–215 GiB (chunks of 128).
- **Decode steps are faster in the mapped-slots configuration than in the one-at-a-time configuration** (default read-ahead, under a limit: 67.5–74 against 86–103 ms), although both take the same one-at-a-time path for decode steps. This did not appear on the M6; the cause was not looked into and it is recorded as an observation only.
- The tail of the decode steps (under a limit): 19 steps in 20 fall within 131–193 ms with the default read-ahead and within 223–270 ms without; the slowest step is 232–1,041 ms.
- Read-ahead on and off give the same output: at a 4 GB limit, 1,024 tokens and 64 steps, the token and top logit of all 64 steps are the same on each path. Mapped slots could not be compared with resident experts on this machine.

### After the decode change

The decode steps in the sections above all come from commits before this change. [mlx-rt#111](https://github.com/Keith-CY/mlx-rt/pull/111) changed three things in the one-at-a-time path, none of which changes the values computed:

- A row of a file (all the arrays of one expert) is one buffer of the device, and the arrays are ranges of it; before, each array was wrapped in a buffer of its own.
- The shared expert and a layer's sum are submitted earlier, so the device idles less while the routing result is read back.
- In a decode step of one token, the products of the selected experts are computed by two calls of one Metal kernel in place of three products per expert. This is taken only where the kernel supports the quantization packing and sizes and every selected expert is in the page cache.

The results below are from another measurement session: M6 32 GB, warm page cache, the one-at-a-time path and resident experts only; mapped slots were not measured. "Before" is the behaviour of the main branch (commit `3db0f95`) in the same session, and "after" is commit `88accbd` on the branch of that pull request; it was not measured again after it was merged into the main branch (merge commit `1a3b446`).

The 256 decode steps after a 1,024-token prompt read in one pass, prediction head off (median, ms/token):

| Expert memory limit | One at a time, before | One at a time, after | Resident |
|---|---:|---:|---:|
| 1.35 GB | 38.9–40.6 | 30.9–32.4 | |
| 4 GB | 34.8–36.9 | 30.0–30.2 | |
| 6.75 GB | 33.8–34.6 | 28.6–29.6 | |
| No limit | 32.8 | 28.2–29.1 | 24.5–25.1 |

- "After" has two runs per cell; "before" has four at 1.35 GB, six at 4 GB, three at 6.75 GB and one with no limit.
- By midpoints the decode step is 13% (no limit) to 20% (1.35 GB) lower; at the 4 GB limit the difference from resident experts falls from about 11 ms to about 5 ms.
- Prediction head on, 4 GB limit (2 tokens per step, ms/step): 45.9–46.4 → 40.5–40.8, against 31.2–31.4 with resident experts. Steps of two tokens do not take the new kernel; the change here comes from the first two items.
- At the 4 GB limit, the token, the top logit and its margin over the second of the 256 steps are the same line for line before and after; after the change the lines are also the same at all four limits. With the released weights, 5 prompts and limits of 1.35 and 4 GB, the scores with the new kernel on and off are bit-identical.

The same change also made the one-at-a-time path read prompts faster (4 GB expert memory limit, warm page cache, tokens/s):

| Workload | One at a time, before | One at a time, after | Median of the 8 steps that follow (ms/token), before → after |
|---|---:|---:|---:|
| 1,024 tokens in one pass | 927–988 | 1,177–1,191 | |
| 4,096 tokens, chunks of 512 | 619–659 | 849–882 | 38.9–39.2 → 31.2–32.8 |
| 4,096 tokens, chunks of 128 | 260–263 | 444–445 | 37.8–38.8 → 31.1–31.7 |

- For 1,024 tokens in one pass at the other limits: 918–963 → 1,184–1,206 (1.35 and 6.75 GB), and 1,324 → 1,351–1,356 with no limit.
- **Mapped slots were not measured in this session.** For the two paths in one executable after the change, see "The two paths on the current main branch": roughly level under a limit, mapped slots 16–24% faster with no limit.
- On the M2 16 GB, the two paths were measured in one executable of a commit that includes this change (`b801ec4`; 4 GB expert memory limit, default read-ahead, cold start, mapped slots against one at a time): 1,024 tokens in one pass at 89 against 86–87 tokens/s, 4,096 tokens in chunks of 512 at 75 against 59, and a decode step median of 60.6–60.7 against 85.8–89.2 ms.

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

### Cold reads: look up, then read ahead in merged requests

In-place mapping reads nothing from the file: when an expert's pages are not in the page cache they are read by page faults, one page at a time, at the moment the computation reaches them, at about a fifth of the rate of explicit reads (see the benchmark in "Reading ahead on cold reads"). Two steps were therefore added between taking a layer's experts into use and computing, the same on the one-at-a-time path and the mapped slots:

1. **Lookup.** For each expert taken into use, `mincore` reports whether its pages in the file are in the page cache. Only the first and the last page are looked up, and an expert is not looked up again within 1 s. Looking up every page makes prompt reading 13–15% slower with a warm page cache.
2. **Read-ahead.** The experts not in the page cache are sorted by position in the file, neighbours are merged into one request, and the requests are read into the page cache with `fcntl(F_RDADVISE)` on the thread that starts the computation; when the call returns the pages are in the page cache. Mapping and computation then proceed as before.

Read-ahead changes only how and when pages enter the page cache; mapping and computation are unchanged, and the results are bit-identical to those without it. It is now the default for experts left in files and can be turned off. Reading the next layer's predicted experts ahead is an option on top of it: while a layer computes, the experts the next layer is predicted to select are handed to background threads to read, and a request no thread has reached within a deadline (50 ms) is dropped, to be read when the expert is selected. The prediction is simple: a pass of many tokens selects most of a layer's experts, so the probability of each expert being selected is estimated as under even selection, and above the confidence threshold the whole layer is read ahead (from 73 tokens at a threshold of 0.9); a pass of few tokens takes the experts the layer selected last time, which are selected again about 0.37 of the time as measured.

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
- **Page cache**: except in "Cold start" and "Reading ahead on cold reads", all timings were taken with a warm page cache (the expert files had been read before; the machine was idle). For a cold start, before every run each of the 40 expert files is mapped shared and read-only and `msync(MS_INVALIDATE)` is called on the mapping, which removes its pages from the page cache; the difference of the pageins count of `vm_stat` before and after the run confirms that the run read from the SSD.
- **Reading ahead on cold reads**: implemented in [this pull request](https://github.com/Keith-CY/mlx-rt/pull/106) (merge commit `3464648`). The fifth session compares the candidate measures on commits of that branch before the merge (`496239a` and earlier); the sixth compares no read-ahead with the default read-ahead and measures reading ahead by prediction, with the executable of commit `474fac8` (the last commit before the merge changes tests only). Both sessions time from the first pass of the process (`--no-warm`), unlike the first four.
- **The tight-memory condition**: another process allocates 10 GB and wires it with `mlock`; timing starts once the system's free pages and swap use have stopped changing; the swapouts count of `vm_stat` before and after a run confirms that nothing was swapped out.
- **Long prompts (seventh session)**: M6 32 GB, commit `3464648`. The prompt is a synthetic mail text made by a script (about 500 thousand tokens, of which only 464 are different), and each run takes its first N tokens. "Returned every chunk" ran an executable of that commit with one switch added to the timing example; the switch is not merged into the main branch yet. One run each at 128K and 256K; a run whose swap in use rose about 4–5 GB above its start was stopped.
- **A 16 GB machine (eighth session)**: M2 16 GB, macOS 26.4.1, the same executable of commit `3464648`, the published files of the same weights commit. The conditions are four expert memory limits × two paths × read-ahead off and default × cold and warm, the clock starting at the first pass of the process, two runs per configuration, 168 runs in all. Chunks of 128 were measured at the 1.35 and 4 GB limits only.
- **The decode change**: M6 32 GB, warm page cache, one warm-up pass before the clock starts, default read-ahead, the one-at-a-time path and resident experts only. "Before" is the behaviour of main-branch commit `3db0f95`, and "after" is commit `88accbd` on the branch of [that pull request](https://github.com/Keith-CY/mlx-rt/pull/111) (before merge commit `1a3b446`). The prompt is the tokens of the same fixed text.
- **Runs**: two per configuration (three in the tight-memory condition). The numbers come from six measurement sessions: threshold 16 (the main tables), the remeasurement at threshold 32, the remaining limits and loads at threshold 32, the cold start, the comparison of cold-read measures, and the default read-ahead; the second to the fourth ran the merged commit `45fb7ad`. Sessions are not compared with each other.
- **Memory**: the peak process footprint is the "peak memory footprint" of `/usr/bin/time -l`; wired memory is the system-wide count of `vm_stat`, less its value at idle; MLX's active memory is its own count.
- **Fallback count**: every run prints how many times MLX fell back to copying external memory.

### Correctness checks

- Unit tests on a small model: the slot configurations (fewer slots than a pass selects, as many as one token selects, no limit, copies, the path chosen by token count) against resident experts bit for bit, through prompts read in chunks, decode steps with proposed tokens, and concurrent requests through the batcher. The whole suite: 734 passed, 0 failed, 23 ignored.
- Released weights: see "Agreement with resident experts".
- Reading ahead on cold reads: unit tests on a small model check that the default reads ahead, that results are bit-identical with read-ahead on and off, and that reading ahead by prediction and overlapped reads change no result; the full suite has 748 passed, 0 failed, 24 ignored. With the released weights, 5 prompts and expert memory limits of 1.35 and 4 GB: the default read-ahead is bit-identical to none (both paths), and slots every pass remain bit-identical to resident.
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

- Reading ahead on cold reads (the tables of "Reading ahead on cold reads"): check out the commit that contains it and build again:

  ```bash
  git checkout 346464864dd91406b2cdcc2ed4a072c81fddb417
  git submodule update --init --recursive
  cargo build --release -p qwen4
  ```

  From this commit on, read-ahead is on by default. `--no-warm` starts the clock at the first pass of the process; `--experts-read-none` turns read-ahead off (the "no read-ahead" side of the tables); `--experts-count` prints the counts of lookups in the page cache and of reads; `--experts-ahead 0.9` turns on reading ahead by prediction, and `--experts-read-threads 4` reads on 4 threads. To reproduce the tables of the earlier sections with this commit, add `--experts-read-none` and leave out `--no-warm`. The tight-memory condition: start another process that allocates 10 GB and calls `mlock` on it, and keep it until the run ends.
- Each run prints the prompt's tokens/s, the median decode step, a line `experts in files` (whose `copied` is the number of fallbacks to a copy) and MLX's active memory. Take the process footprint with `/usr/bin/time -l` and wired memory with `vm_stat` during the run.

## Limitations

- **Cold reads were measured in one way only.** A cold start is obtained by evicting the pages of the expert files with `msync(MS_INVALIDATE)`; the machine was not restarted and no other SSD was measured; "warm" and "partly cached" are the state the previous run left. The cold-start numbers with the default read-ahead come from one session, with the executable of the last commit but one before the merge (the one after it changes tests only). Tight memory was measured in one condition (10 GB wired, a 4 GB expert memory limit, one pass and chunks of 512); a 1.35 GB expert memory limit and chunks of 128 were not measured in it.
- **Reading ahead by prediction is not a default, and as implemented it is harmful when memory is tight.** With a page cache already warm it still reads about 1 GiB of experts that are not used, and with memory tight it more than halves prompts read in chunks; the runs of those configurations spread widely and show a direction only. To be usable it would at least have to stop once the files are in the page cache and not read whole layers ahead when memory is tight; neither was done.
- **The gain of read-ahead depends on the read rate of the SSD.** Explicit reads at about 6,200–6,700 MiB/s are this machine's internal SSD; with the default read-ahead, 1,024 tokens in one pass on a cold start still reach only 35–40% of the warm throughput, and prompts read in chunks 73–92% (4 GB expert memory limit).
- **The main tables come from one machine, two runs per configuration.** No confidence intervals; apart from the M6 32 GB and the M2 16 GB of "A 16 GB machine", other chips, SSDs and system versions were not measured.
- **The long-prompt numbers rest on few runs and a synthetic prompt.** 128K and 256K have one clean run each; the 128K result does not hold with other load on the machine. The prompt has only 464 different tokens, so the experts selected may be more concentrated than for real text and the pressure on the page cache may be understated. No cold start was measured at 256K. Both the long-prompt and the 16 GB sections use the commit from before the change to decode steps, and their decode step latencies are those of that commit.
- **Not measured on 16 GB**: chunks of 128 at the 6.75 GB limit and with no limit, slots on every pass, predicted read-ahead, prompts above 8K; the bit-for-bit comparison of mapped slots with resident experts (resident experts do not fit). The causes of two observations were not looked into: decode steps being faster in the mapped-slots configuration than in the one-at-a-time configuration, and mapped slots being behind at the 1.35 GB limit in chunks of 128.
- **In the commit measured, the default of the expert memory limit is no limit.** That is usable on 32 GB and not on 16 GB. A later commit ([mlx-rt#114](https://github.com/Keith-CY/mlx-rt/pull/114)) takes three quarters of the machine's memory as the limit where none is set and the expert files exceed half the memory; on 16 GB that is 12 GiB. With that commit on the same M2 16 GB, against limits of 4 and 6.75 GB (default read-ahead, two runs per configuration): nothing was swapped out in 48 runs; mapped slots read prompts and take decode steps indistinguishably from the two smaller limits; one-at-a-time decode steps have a median of 75–78 ms (85–91 ms at the two smaller limits), and a 4,096-token prompt in chunks of 512 is read at 50–51 tokens/s (58–60 at the two smaller limits), the cause of which was not looked into. Read-ahead off, chunks of 128 and no limit at all were not measured in this comparison.
- **Wired memory is a system-wide rise**, not a per-process quantity, and includes whatever else changed in the system at the time.
- **Every weight tensor must fill whole pages exactly.** The expert files of this model do; a model or quantization format that does not degrades to copied slots, with the throughput of the ablation table.
- **The documented requirement for no-copy buffers.** Apple's [documentation](https://developer.apple.com/documentation/metal/mtldevice/makebuffer(bytesnocopy:length:options:deallocator:)) requires the memory of a no-copy buffer to lie in a single virtual-memory region. A range assembled page by page with `MAP_FIXED` was accepted on these two machines and the current system version (0 fallbacks to a copy); other system versions were not verified. Where it is refused the results stay correct, but the data is copied.
- **Decode step logits are not bit-identical to resident experts; bit-identity after the prompt is conditional.** The former comes from the one-at-a-time path itself (22–24 of 25 greedy tokens equal to resident) and is a rounding difference (see "Where the difference between one at a time and resident comes from"); with mapped slots all 25 tokens were equal, but only 5 prompts, each read in one pass, were checked. When a prompt is read in chunks some of which are shorter than 32 tokens, those chunks take the one-at-a-time path and the state after the prompt is not bit-identical to resident experts. The effect on generation quality was not evaluated.
- **This method does not itself make decode steps faster.** In the commits of the main tables a decode step under a limit is about 9 ms/token slower than with resident experts; the later change to the one-at-a-time path brought that difference down to about 5 ms at the 4 GB limit (see "After the decode change"), and the rest is not addressed.
- **The comparison after the decode change was measured under one condition only.** "The two paths on the current main branch" is an M6 32 GB with a warm page cache and three runs per cell; the gains of mapped slots over one at a time in the sections on cold starts, reading ahead and long prompts remain relative to the one-at-a-time path before the change and were not remeasured. In that comparison the first round of the cells under a limit is 3–13% below the other two, and the cause was not investigated; whether the prompt tokens are the same as in the sessions of the first publication was not recorded, and the MLX version differs. The threshold of 32 was set against the path before the change and has not been set again; why mapped slots fall behind for small chunks under a limit was not investigated. The "after" numbers in "After the decode change" come from a commit before the merge into the main branch.
- **The cause of slow decoding is an inference.** "Slots every pass decode slowly because the stacked tensor is rebuilt at every change of the slots" follows from the miss rates and the latencies; no profile was taken.
- **Not checked**: mapped slots against the float32 reference outputs, with a logits hook, and with a draft model; bit-identical results on the M6 (the two machines' GPU algorithms differ); the comparison of the one-at-a-time path with the float32 reference covers 4 prompts of 25 steps each, and the 1,300-token prompt was left out of the layer-by-layer comparison.
- **Not measured through a server.** No HTTP, no concurrency.

## Changelog

- 2026-12-16: first published.
- 2026-12-16: added the cold-start measurements; added the remeasurement of the remaining limits, chunk sizes and alternating rounds at threshold 32; added where the difference between one at a time and resident comes from; stated the condition for bit-identity after the prompt (every pass uses the slots); in the limitations, "cold reads were not measured" became what was and was not measured.
- 2026-12-17: added "Reading ahead on cold reads": a lookup in the page cache and merged read-ahead before computing ([mlx-rt#106](https://github.com/Keith-CY/mlx-rt/pull/106), the default from merge commit `3464648`), off against on, the tight-memory condition, and the measures tried and not made defaults; added the cold start timed from the first pass of the process (including 1,024 tokens in one pass). Correction: the earlier "prompts read in chunks remain 27–37% faster on a cold start" holds with the first two chunks of the prompt read before the clock starts; timed from the first pass without read-ahead the gain is 0–22%, and with the default read-ahead 8–35%. In the limitations, "no reportable numbers under memory pressure" was replaced by the results in a repeatable condition. Reproducing the earlier tables with `3464648` or later requires `--experts-read-none`.
- 2026-12-18: added "Long prompts (8K–256K tokens)" and "A 16 GB machine" with the matching conclusion, conditions and limitations; the title and the earlier tables are unchanged.
- 2026-12-18: the limitations now carry the comparison of the limit chosen automatically (three quarters of memory, 12 GiB on 16 GB) with 4 and 6.75 GB on the M2 16 GB.
- 2026-12-18: added "After the decode change": decode steps and prompt reading of the one-at-a-time path before and after three changes to it ([mlx-rt#111](https://github.com/Keith-CY/mlx-rt/pull/111)), with the matching conclusion, conditions and limitations. Correction: "under a limit a decode step remains about 9 ms/token slower than with resident experts" in the limitations is the number before the change; after it the difference is about 5 ms at the 4 GB limit. Note: the change also made the one-at-a-time path read prompts faster, and mapped slots were not remeasured on the M6 after it, so the 24–54% in the title and the tables is relative to the one-at-a-time path before the change. The earlier tables are unchanged.
- 2026-12-19: added "The two paths on the current main branch": prompt reading and decode steps of the two paths in one executable after the decode change (M6 32 GB, warm page cache). Correction: "prompts read 24–54% faster than one expert at a time" in the subtitle, the summary and under "Conclusions" (and in the title of the Chinese version) holds only against the one-at-a-time path before the change; on the current main branch the two paths are roughly level under a limit (mapped slots 2–5% faster for passes of 1,024 tokens, 12–17% slower in chunks of 128), and mapped slots are 16–24% faster with no limit. The subtitle, the summary and "Conclusions" are rewritten to the current result (the Chinese title drops the number); the earlier tables are kept as the comparison before the change.
