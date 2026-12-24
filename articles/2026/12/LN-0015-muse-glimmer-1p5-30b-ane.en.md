---
id: LN-0015
title: "Running Muse Glimmer 1.5 30B on the Apple ANE"
subtitle: "M6 32 GB Mac mini: tree drafting & GPU prefill give 57–86% faster decode at half the energy, 4K+32K tiers with zero short-chat loss, matched 380-item accuracy"
date: 2026-12-23
updated: 2026-12-24
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Quantization, Decoding, Memory and caching, Engine performance]
models:
  - Muse-Glimmer-1.5-30B-INT4-MLX
  - Muse-Glimmer-1.5-30B-INT4-assistant-MLX
  - Muse-Glimmer-1.5-30B-CoreAI-ANE
hardware: M6 32 GB
sources:
  - https://github.com/luokelabs/glimmer1.5-30b-ane
  - https://huggingface.co/luokelabs/Muse-Glimmer-1.5-30B-CoreAI-ANE
  - https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B
  - https://huggingface.co/Avifenesh/Muse-Glimmer-1.5-30B-INT4-MLX
  - https://huggingface.co/Avifenesh/Muse-Glimmer-1.5-30B-INT4-assistant-MLX
  - https://github.com/luokelabs/gemma4-31b-ane
  - https://github.com/Anemll/anemll-forge
  - https://github.com/Blaizzy/mlx-vlm
supersedes: []
datasets: [gsm8k-100, cmmlu-134, humaneval-plus-82, ifeval-64]
cover: ../../../assets/LN-0015/cover.svg
lang: en
summary: "We ported our Apple Neural Engine (ANE) pipeline from Gemma 4 31B to Meta Muse Glimmer 1.5 30B, adding 16-node tree speculative verification, GPU+ANE pipelined prefill, and shared-weight 4K+32K context tiers (~12.7 GB). On a 32 GB M6 Mac mini, decode runs 57–67% faster than pure GPU on short-to-3.4K prompts at 49–55% less energy with matched 380-item accuracy (89.2% vs. 89.5%); at 8K–30K prompts, decode is 73–86% faster (22.8–24.5 vs. 13.2 tok/s) at under 40% GPU energy (1.20–1.28 vs. 3.06 J/tok) with zero short-chat regression and 9/9 passcodes retrieved."
---

> Research release from Luoke Labs: an experiment in running a dense 30B model on the Apple Neural Engine (ANE) with tree drafting, hybrid GPU+ANE prefill, and dual 4K+32K context tiers, not a model used in Luoke products. Code is at [luokelabs/glimmer1.5-30b-ane](https://github.com/luokelabs/glimmer1.5-30b-ane) and ANE weights are on [Hugging Face](https://huggingface.co/luokelabs/Muse-Glimmer-1.5-30B-CoreAI-ANE) (the initial 4K-only build is preserved under the `4k-only` tag). Building on [Running Gemma 4 31B on the Apple ANE](../../2026/11/LN-0002-gemma4-31b-ane.en.md), we ported the same Core AI toolchain to Meta's **Muse Glimmer 1.5 30B** (52-layer text backbone) and report head-to-head results against pure GPU, the ablations that worked, and the dead ends we ruled out.

## Conclusions

- **57–86% faster decode across 170–30K tokens at half or less the energy**: On a 32 GB M6 Mac mini, our best ANE setup (ANE target + 16-node tree drafting + 12-layer GPU pipelined prefill) reaches **28.6, 28.8, and 28.9 tok/s** on short, medium, and 3.4K prompts versus **18.2, 17.7, and 17.2 tok/s** on pure GPU (MLX INT4 + default `mlx-vlm` DFlash-2 chain), cutting whole-machine decode energy by **49–55%** (**1.01–1.06 J** vs. 2.09–2.24 J/tok); with chain drafting on both sides, ANE is still ~**32%** faster and ~**41%** lower energy. Extended to 8K–30K prompts, ANE holds **22.8–24.5 tok/s** vs. **13.2 tok/s** on GPU (**+73–86%**) at **1.20–1.28 J/tok** vs. **3.06 J/tok** (**−58–61%** energy).
- **Tree drafting adds +18% with identical output, and 4K+32K shared tiers avoid short-chat slowdown, while 30K prefill trails GPU**: Replacing a 16-token chain with a 16-node tree lifts decode by **+18%** (**+27%** on Chinese) with 16/16 identical outputs. Using 2048-block streaming global attention and capping 32K prefill at `T=32` (preventing `T=64@32K` working-memory reservation from stalling 4K decode) fits both 4K and 32K in the same 12.7 GB weights with zero short-chat regression (**29.0–29.1 tok/s**). While 12-layer GPU pipelining beats GPU prefill by **36%** at 2.2K–3.4K (277 vs. 203 tok/s), GPU prefill leads at 8K–30K (284 vs. 224 / 188 tok/s; 30K TTFT 107 vs. 138 / 162 s), so at 30K ANE wins total wall time once generation exceeds **~770 tokens**.
- **No distillation needed and matched accuracy through 30K**: Because upstream weights are already QAT INT4, direct 128-channel grouped 4-bit LUT refitting (64-channel output head) matches pure GPU on 380 paired items (**339/380 = 89.2%** vs. **340/380 = 89.5%**, McNemar `p = 1.00`), retrieves **9/9** passcodes across 8K–30K, and achieves **93.4% (538/576)** top-1 logit agreement at 8K–30K. Adding 12 GPU prefill layers costs ~2–3 GB extra peak RAM (reaching 30.5 GB at 30K; ANE-only prefill stays at **27.6 GB**, below pure GPU's 29.7 GB).

## Data

Summary data is in [benchmarks.csv](../../../data/LN-0015/benchmarks.csv). Below we report the head-to-head comparison, baseline ablations, tree vs. chain drafting, hybrid prefill scaling, prompts past the 2048 sliding window, 380-item paired accuracy, and the optimizations we tested and rejected.

### 1. Best ANE setup vs. pure GPU on identical prompts

All runs alternated on the same 32 GB M6 Mac mini with no background interference and zero memory pauses, using greedy decoding (`reasoning_effort=low`). Pure GPU runs MLX INT4 + default DFlash-2; the best ANE setup runs the 52-layer model on ANE with 16-node tree drafting and 12 layers pipelined on GPU during prefill. Both sides use a 256 MB MLX buffer cache cap (verified not to slow GPU: 18.2 vs. 18.2 tok/s on short prompts and 17.7 vs. 17.6 tok/s on medium prompts, while saving ~3 GB peak memory).

![Muse Glimmer 1.5 30B ANE best setup vs. pure GPU decode speed and energy per token](../../../assets/LN-0015/fig1-best-vs-gpu-en.svg)

| Metric | Short (~170 tok, 16 prompts) GPU → Best | Medium (553–1075 tok, 6 prompts) GPU → Best | Long (2160–3365 tok, 6 prompts) GPU → Best |
|---|---|---|---|
| Decode speed (tok/s) | 18.2 → **28.6 (+57%)** | 17.7 → **28.8 (+63%)** | 17.2 → **28.9 (+67%)** |
| Decode energy (J/token) | 2.09 → **1.06 (−49%)** | 2.24 → **1.05 (−53%)** | 2.24 → **1.01 (−55%)** |
| Decode whole-machine power (W) | 38.0 → **30.3** | 39.6 → **30.2** | 38.7 → **29.1** |
| Prefill speed (tok/s) | **261** → 223 (−14%) | 247 → **264 (+7%)** | 203 → **277 (+36%)** |
| Mean TTFT (s) | **0.65** → 0.76 | 3.22 → **3.02** | 13.6 → **10.0 (−26%)** |
| Prefill energy (mJ/token) | 146 → **137** | 176 → **131 (−26%)** | 210 → **124 (−41%)** |
| Suite total wall time (s) | 122 → **83 (−32%)** | 183 → **118 (−36%)** | 126 → **86 (−32%)** |
| Suite total energy (kJ) | 4.6 → **2.5 (−46%)** | 7.3 → **3.6 (−50%)** | 5.2 → **2.8 (−46%)** |
| Peak whole-machine used memory (GB) | **24.8** → 28.0 | **26.5** → 28.8 | **26.5** → 28.5 |

Per-category short-prompt decode speeds (GPU → Best): Code 20.8 → 43.4, Math 24.9 → 41.7, English 17.9 → 26.3, Chinese 13.3 → 18.3 tok/s. Because minor quantization differences cause the two engines to diverge in wording, draft acceptance varies by wording, so per-category splits are indicative rather than strictly apples-to-apples.

### 2. Step-by-step ablation: plain decode, chain draft, and memory delta

To separate the contributions of the ANE port itself, single-chain DFlash-2 drafting, and tree drafting, the table below lists short-prompt measurements (16 prompts × 128 tokens). Memory delta is each mode's peak whole-machine used memory minus pre-run idle memory (excluding file cache).

| Configuration | Decode speed (tok/s) | Prefill speed (tok/s) | TTFT (170 tok, s) | Whole-machine power (W) | Decode energy (J/tok) | Added used memory (GB) |
|---|---:|---:|---:|---:|---:|---:|
| GPU (MLX INT4), no drafter | 9.1 | 242 | 0.74 | 28.9 | 3.16 | 16.7 |
| GPU + DFlash-2 (default chain) | 18.4 | 242 | 0.64 | 37.4 | 2.04 | 18.2 |
| ANE, no drafter | 9.0 | 218 | 0.86 | 25.0 | 2.79 | 14.1 |
| ANE + GPU chain draft (16 slots) | 24.4 | 218 | 0.86 | 29.4 | 1.21 | 17.5 |
| ANE + GPU tree draft (16 slots) | 28.1 | 218 | 0.88 | 29.8 | 1.06 | — |

The pattern mirrors Gemma 4 31B, amplified by DFlash-2's 16-token block size: without a drafter, ANE (9.0 tok/s) and GPU (9.1 tok/s) are both bandwidth-bound at the same speed, though ANE draws less power (25.0 vs. 28.9 W) and uses 2.6 GB less memory (14.1 vs. 16.7 GB) thanks to grouped 4-bit LUT packing. With drafting enabled, verifying 16 tokens on the ANE takes 8.7 ms per 4-layer chunk versus 7.9 ms for 1 token, while the 5-layer GPU drafter costs ~27–28 ms per round. Even with chain drafting on both sides, ANE leads by ~32% in speed and saves ~41% in energy.

Adding the GPU drafter raises ANE's memory delta from 14.1 to 17.5 GB (+3.4 GB) because the drafter holds its own 1.9 GB weights plus GPU copies of the shared 4-bit embedding table and output head.

### 3. Tree drafting: +18% from the same 16 slots with identical output

DFlash-2 already scores multiple candidates at every position, yet a standard chain commits all 15 draft slots to one path. If token 1 misses, the other 14 slots are wasted. Keeping the exact 16-slot verification budget (1 committed token + 15 drafts), we exposed the intra-block attention mask of the `T=16` ANE entry as a runtime input (`mask_b`), built a probability-ordered tree that places more candidates in early steps, and committed only the winning path's KV and feature rows on the host.

![Tree vs. chain drafting speedup and 380-item paired accuracy comparison](../../../assets/LN-0015/fig3-tree-and-accuracy-en.svg)

Measured on the same tree-capable ANE model (mean of 5 chain runs vs. 8 tree runs):

| Metric | Chain draft (16 slots) | Tree draft (16 nodes) | Change |
|---|---:|---:|---:|
| Overall 16-prompt decode (tok/s) | 23.9 | **28.1** | **+18%** |
| Decode energy (J/tok) | 1.23 | **1.06** | **−14%** |
| Mean accepted drafts per round | 2.70 | **3.37** | **+25%** |
| Zero-accept rounds (%) | 33 | **18** | −15 pt |
| GPU draft / ANE verify per round (ms) | 27.5 / 126 | 27.9 / 127 | ~unchanged |
| Chinese decode (tok/s) | 14.3 | **18.1** | **+27%** |
| English decode (tok/s) | 22.0 | **24.9** | **+13%** |
| Math decode (tok/s) | 35.9 | **40.2** | **+12%** |
| Code decode (tok/s) | 40.7 | **44.7** | **+10%** |

- **Bit-exact outputs**: Across all 16 prompts (2,026 tokens), tree and chain decoding produce 16/16 token-identical outputs. Single-chunk numerical checks show a minimum cosine similarity of 0.999998 between tree execution and per-path serial execution, and full-model KL stays 0.0671.
- **Hardest categories gain the most**: Chinese previously averaged only 1–1.6 accepted drafts per round with frequent zero-accept rounds; spreading early candidates cuts zero-accept rounds from 33% to 18% and lifts Chinese speed by **27%**.
- **Why 16 nodes rather than 32 or 64**: Offline replay across 12,354 positions showed 32-node trees add only 1–2 percentage points while requiring an extra compiled entry, and 64-node trees lose 34–37% overall due to slower verification.

### 4. GPU + ANE pipelined hybrid prefill

ANE-only prefill runs at ~218–220 tok/s, slightly behind pure GPU (242–261 tok/s). By slicing prompts into 64-token chunks, we pipeline the two accelerators: while the GPU runs the first `L` layers of chunk `j+1`, the ANE concurrently runs the remaining `52 - L` layers of chunk `j`. GPU-produced KV states write directly into the ANE's pre-bound buffers, and decoding stays entirely on the ANE.

![GPU + ANE pipelined prefill layer sweep and long-prompt comparison](../../../assets/LN-0015/fig2-hybrid-prefill-en.svg)

Sweeping GPU layer count across 6 medium prompts (553–1075 tokens, 3 clean runs each):

| GPU layers | Prefill speed (tok/s) | 553-tok TTFT (s) | 1075-tok TTFT (s) | Whole-machine power (W) | Prefill energy (mJ/tok) | Extra GPU weights (GB) | KL vs. GPU INT4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 (ANE only) | 219.8 | 2.54 | 4.79 | 27.3 | 124 | 0.0 | 0.0671 |
| 8 | 248.2 | 2.32 | 4.18 | 31.4 | 126 | 2.9 | — |
| **12 (recommended)** | **269.2** | **2.07** | **3.87** | **35.2** | **131** | **4.0** | **0.0655** |
| 16 | 294.5 | 1.93 | 3.57 | 37.6 | 128 | 5.1 | 0.0634 |
| Pure GPU baseline (MLX) | 242.0 | — | — | 39.7 | 164 | — | 0.0000 |

- **Faster than either accelerator alone, still more efficient than GPU**: At 12 GPU layers, prefill climbs 23% over ANE-only for ~6% more energy per token; at 16 layers it reaches 294.5 tok/s, beating pure GPU by ~22% while using ~22% less energy. Computing early layers in native GPU INT4 also nudges KL slightly down from 0.0671 to 0.0655 / 0.0634.
- **Why we chose 12 layers over 16**: Once integrated with the drafter (which already holds the embedding table), 12 layers add only ~2.0–2.2 GB over ANE-only prefill (27.8–28.8 GB peak), whereas 16 layers push peak used memory to 29.2–29.8 GB, leaving too little headroom on a 32 GB Mac.
- **Short prompts see less overlap**: A ~170-token prompt splits into only 3 chunks of 64 tokens, limiting pipeline overlap and leaving short-prompt TTFT 0.11 s behind pure GPU (0.76 vs. 0.65 s).

### 5. Long prompts past the 2048 sliding window (2160–3365 tokens)

Muse Glimmer 1.5 uses a 2048-token sliding window (3 sliding layers + 1 global layer per 4 layers). We tested 6 prompts spanning 2160–3365 tokens across English, Chinese, and code, planting a unique passcode in the first 5% of each prompt (outside the 2048 window at ~3400 tokens, requiring global layers to retrieve) and generating 128 tokens each:

| Metric | ANE-only prefill | GPU 12 layers (best) | GPU 16 layers |
|---|---:|---:|---:|
| Prefill speed (tok/s) | 223.7 | **277.4** | 301.7 |
| ~2200-tok TTFT (s) | 9.7 | **7.7** | 7.3 |
| ~3400-tok TTFT (s) | 15.0 | **12.2** | 11.0 |
| 6-prompt total wall time (s) | 99.1 | **84.6** | 79.9 |
| Prefill energy (mJ/tok) | 123 | 126 | 126 |
| Decode speed (tok/s) | 30.4 | 30.5 | 30.4 |
| Peak whole-machine used memory (GB) | 25.8 | **28.4** | 29.8 |
| KL vs. GPU INT4 (384 positions) | 0.0286 | 0.0299 | 0.0291 |
| Top-1 agreement (out of 384) | 366 | 367 | 366 |
| Passcode retrieved at 5% depth (out of 6) | 6 | 6 | 6 |

Sliding-window wraparound works cleanly: all three configurations retrieve 6/6 passcodes with nearly identical KL, and 12-layer hybrid prefill cuts 6-prompt total time by 15% over ANE-only while cutting ~3400-token TTFT from ~16.3 s on pure GPU down to 12.2 s (mean 10.0 s vs. 13.6 s in Table 1).

### 6. Paired accuracy on 380 benchmark items

We sampled 380 items (fixed seed 0) across four public benchmarks and ran greedy decoding (`reasoning_effort=low`, max 3072 tokens) across pure GPU, single-chain ANE, and the best ANE setup (tree drafting + 12-layer GPU prefill):

| Benchmark | Items | Pure GPU correct | ANE chain correct | ANE best correct | Best − GPU (pt) | 95% CI |
|---|---:|---:|---:|---:|---:|---|
| GSM8K (math) | 100 | 93 | 94 | 94 | +1.0 | −1.0 to +3.0 |
| CMMLU (Chinese, 67 subjects × 2) | 134 | 114 | 111 | 113 | −0.7 | −4.6 to +3.1 |
| HumanEval+ (code) | 82 | 78 | 77 | 77 | −1.2 | −3.6 to +1.2 |
| IFEval (instruction following) | 64 | 55 | 57 | 55 | 0.0 | −4.3 to +4.3 |
| **Total** | **380** | **340** | **339** | **339** | **−0.3** | **−2.0 to +1.4** |

- **Indistinguishable accuracy**: The best ANE setup scores 339/380 (89.2%) vs. 340/380 (89.5%) on pure GPU, with 6 GPU-only wins and 5 ANE-only wins (McNemar `p = 1.00`). Manual inspection of all 11 differing items found zero grading errors.
- **No GPTQ or distillation needed**: Unlike Gemma 4 31B (where direct 4-bit LUT conversion started at 0.529 KL and required 1–2 days of GPTQ plus distillation to reach 0.220), Muse Glimmer 1.5's upstream weights are already QAT INT4, so direct grouped 4-bit LUT refitting lands at **0.0655–0.0671** KL and rules out any overall drop larger than 2.0 points on this 380-item suite.
- **Clean run throughput**: The best ANE setup finished all 380 items in **49 minutes** with zero truncations (mean **31.3 tok/s** including prefill, **4.67** accepted drafts per round).

### 7. Rejected optimizations (negative results)

We tested and discarded four additional ideas:

1. **Speculative lookahead drafting inside a single request**: DFlash-2 requires the 5 tap features and committed token from round `k` to draft round `k+1`. Pre-drafting on the assumption that all 15 drafts will be accepted only pays off when all 15 are accepted, which happened in just **3%** of rounds (17/544) for <1% theoretical gain while contending for memory bandwidth. Instead, we trimmed host overhead (FP16 argmax directly on raw logits before softcap plus per-token embedding caching), cutting host time from 9.2 ms to **3.8 ms** (~+4% decode speed).
2. **Two-request interleaving (ANE verifies A while GPU drafts B)**: Because ANE utilization is already 85% on a single stream, the theoretical cap is +18%. Concurrent unified-memory reads slowed ANE verify by **10%** (121 → 134 ms) and GPU drafting by **54%** (27 → 41 ms), yielding only **+7%** aggregate throughput (21.1 → 22.8 tok/s) while halving per-request speed (24.4 → 12.4 tok/s).
3. **Short-vocabulary drafter head**: Pruning DFlash-2's 202,048-token LM head to 47K (top 32K + all CJK + special tokens) or 31K shaved 8–9 ms off drafting (29.0 → 20.7 / 19.8 ms), but missed 8–13% of long-tail English tokens in test outputs, dropping accepted drafts from 2.74 to 2.21 / 1.94 and slowing total decode by 9–17% (24.2 → **22.0 / 20.2 tok/s**).
4. **Ungrouping LUTs on selected chunks for prefill**: Switching 2 chunks (8 layers) to per-tensor ungrouped LUTs sped up `T=64` by 35% per chunk (20.8 → 13.5 ms) and full prefill by +7.5% (218 → 234 tok/s), but cost 0.85 GB resident memory per chunk and barely moved speculative decode (+1%). Per GB of added memory, GPU hybrid prefill delivers ~+8%/GB versus ~+4%/GB for ungrouped LUTs, making GPU pipelining the better trade on 32 GB machines.

### 8. Dual-tier 4K + 32K context and 8K–30K prompts

Muse Glimmer 1.5 natively supports 1M context, with only 13 of its 52 layers attending globally (the other 39 stay inside a 2048 sliding window) and just 2 KV heads (~0.4 GB KV state at 32K). To extend context to 32K without slowing short chats, we probed single-chunk 32K attention designs and built a shared-weight 4K + 32K dual-tier model (~12.7 GB, same size as the 4K-only build; short requests stay on the 4K tier and switch automatically to 32K as context grows).

**Single-chunk (4-layer random weights) probes** uncovered the first constraint: scaling global attention naively to 32K fails Core AI compilation for the ANE and falls back to GPU (>20× slower, ~5 GB resident). Switching to pre-transposed K with 2048-block streaming global attention (`KT_ATTN=1`, `KT_STREAM=1`) keeps every chunk on ANE for just ~0.13 GB extra resident memory (cosine ≥ 0.999998 vs. 4K):

| Single 4-layer chunk | T=1 (ms) | T=16 verify (ms) | T=64 prefill (ms) | Resident (GB) | Fully on ANE |
|---|---:|---:|---:|---:|---|
| 4K baseline | 8.5 | 9.5 | 24.3 | 1.00 | Yes |
| 16K blocked attention | 8.7 | 11.0 | 27.2 | 1.06 | Yes |
| **32K blocked attention** | **8.4** | **12.3** | **32.4** | **1.13** | **Yes** |
| 32K naive scaling | 234 | 235 | 247 | 5.00 | No (GPU fallback) |

**The second constraint appeared in the full build**: our first 4K + 32K build included `T=64` on the 32K tier. Because the ANE reserves working memory for each chunk's largest entry even when unused, `T=64@32K` added ~0.1 GB/chunk during 4K short chats, pushing free RAM below 4 GB and triggering repeated memory-guard pauses (decode collapsed to ~8 tok/s). Capping the 32K tier at `T=32` (`TS=1,16,32,16c4096,64c4096`, `HEAD_TS=1,8,16,64`) eliminated the slowdown with nearly identical per-token prefill speed: 16 short prompts re-benchmarked at **29.0 / 29.1 tok/s** (vs. 28.5–28.7 on the 4K build), 16/16 token-identical outputs, and 28.3–28.6 GB peak RAM (+0.3–0.6 GB).

![Dual-tier 4K and 32K ANE model decode speed, energy, 30K TTFT, and peak memory on 8K to 30K prompts](../../../assets/LN-0015/fig4-32k-context-en.svg)

Across 9 long prompts (English, Chinese, and code × 8K, 16K, and 30K tokens; planted passcode and 128 output tokens each, 1 run per group; pure GPU aborted under memory guard with default prefill batch size and required `PFSTEP=512` to finish cleanly):

| Metric (8K–30K, 9 prompts) | ANE (first 12 GPU prefill layers) | ANE (ANE-only prefill) | Pure GPU + DFlash-2 (`PFSTEP=512`) |
|---|---:|---:|---:|
| Decode speed (tok/s) | 22.8 | **24.5** | 13.2 |
| Prefill speed (tok/s) | 224 | 188 | **284** |
| 8K TTFT (s) | 32 | 40 | **27** |
| 16K TTFT (s) | 70 | 85 | **56** |
| 30K TTFT (s) | 138 | 162 | **107** |
| Decode energy (whole machine, J/token) | 1.28 | **1.20** | 3.06 |
| Prefill energy (whole machine, mJ/token) | 176 | **156** | 164 |
| Peak whole-machine used memory (GB) | 30.5 | **27.6** | 29.7 |
| Planted passcodes retrieved (out of 9) | 9 | 9 | 9 |

- **30K breakeven and memory choice**: At 8K–30K, ANE decodes **73–86%** faster at under 40% of GPU decode energy, but prefills slower than GPU; for a 30K prompt, ANE (12 GPU prefill layers) overtakes pure GPU in total wall time once the answer exceeds **~770 tokens**. Relative to short chats, both ANE modes add only **~2 GB** at 30K (28.4→30.5 GB and 25.6→27.6 GB), versus **~5 GB** on pure GPU (24.8→29.7 GB). Because 30.5 GB is tight on a 32 GB Mac, **ANE-only prefill** (27.6 GB peak, ~3 GB leaner, +24 s on 30K TTFT) is preferable when multitasking.
- **Per-position logit agreement and tier switch** (vs. GPU INT4 logits on identical tokens):

| Scenario and setup | Mean KL | Median KL | Top-1 agreement |
|---|---:|---:|---|
| Short prompts (256 positions), ANE-only | 0.0669 | 0.0042 | 222 / 256 |
| Short prompts (256 positions), first 12 GPU prefill layers | 0.0656 | 0.0041 | 223 / 256 |
| 8K–30K (576 positions), first 12 GPU prefill layers | 0.0355 | 0.0003 | 538 / 576 |
| 8K–30K (576 positions), ANE-only (initial 32K build) | 0.0388 | 0.0003 | 541 / 576 |

Switching automatically from the 4K tier to the 32K tier matches running 32K from the start on all 16 greedy tokens with negligible switching overhead.

## Method

- **Hardware and OS**: One Apple M6 32 GB Mac mini running macOS 27.0.1 (26A434).
- **Software stack**: ANE chunks exported with `coreai-torch` 0.4.2 and executed via the [ANEMLL Forge](https://github.com/Anemll/anemll-forge) Swift bridge with pre-bound IOSurface buffers. GPU baseline and DFlash-2 drafter ran on `mlx` 0.33.0, `mlx-vlm` 0.8.5, and `transformers` 5.27.1.
- **Model and quantization**:
  - Target architecture: Meta Superintelligence Labs [Muse Glimmer 1.5 30B](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B) (Apache 2.0 with USAGE_POLICY; 52-layer dense text backbone, hidden 6656, FFN 19968 SwiGLU, 32 query / 2 KV heads GQA 16:1, 3:1 alternating 2048 sliding-window RoPE θ=500K and NoPE global layers, gated attention, sandwich RMSNorm, logit softcap 20, vocab 202,048).
  - Format probes confirmed Core AI cannot execute asymmetric block-quantized INT4 on the ANE (both group-64 and group-256 fall back to GPU at ~33 ms per MLP layer, ~17× slower); splitting into 26 grouped convolutions stays on ANE but slows decode 2× and prefill 2–4×. Starting from [`Avifenesh/Muse-Glimmer-1.5-30B-INT4-MLX`](https://huggingface.co/Avifenesh/Muse-Glimmer-1.5-30B-INT4-MLX) (17.4 GB, preserving Meta's exact 4-bit INT4 codes), we refitted 4-bit grouped lookup tables with per-channel scales (`LUT_GROUP=128` for transformer blocks; `LUT_GROUP=64` for the 202,048-row output head because 202,048 is not divisible by 128).
  - The 52 layers split cleanly into 13 four-layer chunks (3 sliding + 1 global each) plus 1 output head (14 `.aimodel` packages, 12.7 GB total), with 4 entries per chunk (`T=1/8/16/64`, well within the 7-entry ANE fast limit), all verified on ANE. Peak activations measured 1424 (residual) and 302 (down-proj input), so FP16 runs without overflow and needs no down-proj prescaling.
  - Drafter: paired QAT INT4 DFlash-2 [`Avifenesh/Muse-Glimmer-1.5-30B-INT4-assistant-MLX`](https://huggingface.co/Avifenesh/Muse-Glimmer-1.5-30B-INT4-assistant-MLX) (1.9 GB, 5 layers, block size 16, reading target hidden states from layers 1, 13, 25, 37, and 49).
- **Prompts and measurement**:
  - Main comparison (Table 1): 16 short prompts (4 each of code/math/English/Chinese, ~170 tok, 128 output tokens, averaged over 2 runs), 6 medium prompts (553–1075 tok, up to 512 output tokens), and 6 long prompts (2160–3365 tok, passcode planted at 5% depth, 128 output tokens). Greedy decoding, `reasoning_effort=low`.
  - Power and memory: `mactop` sampled whole-machine power every 500 ms (SMC rails, including 7.96 W idle) and integrated separately over prefill and decode windows. Peak memory reports whole-machine used memory (wired + anonymous + compressed, excluding file cache).
  - Quality: KL and top-1 measured against GPU MLX INT4 (256 positions on 4 short prompts; 384 positions on 6 long prompts). Paired 380-item benchmark sampled with seed 0 from GSM8K (100), CMMLU (67 subjects × 2 = 134), HumanEval+ (82), and IFEval (64) at max 3072 tokens.

## Reproduce

Requirements: a 32 GB Apple Silicon Mac, macOS 27 (with Core AI), Xcode Command Line Tools (`swiftc`), Python 3.12 (or [uv](https://docs.astral.sh/uv/) to provision it automatically), and at least 55 GB of free disk space (13 GB ANE model + 17.4 GB MLX INT4 weights + 1.9 GB DFlash-2 drafter, plus 20+ GB headroom for the Core AI compile cache).

Set up the environment and download all required weights (the latest 4K + 32K dual-tier weights live at [luokelabs/Muse-Glimmer-1.5-30B-CoreAI-ANE](https://huggingface.co/luokelabs/Muse-Glimmer-1.5-30B-CoreAI-ANE), while the original 4K-only build is preserved under the `4k-only` tag in both repos; `scripts/download.sh` fetches the ANE weights together with the MLX INT4 weights and DFlash-2 drafter and verifies SHA-256 checksums):

```bash
git clone https://github.com/luokelabs/glimmer1.5-30b-ane && cd glimmer1.5-30b-ane
scripts/setup.sh                 # create Python 3.12 runtime venv, clone pinned ANEMLL Forge, build Swift bridge
scripts/download.sh              # download 4K+32K ANE model (~13 GB), MLX INT4 (17.4 GB), and DFlash-2 (1.9 GB)
```

The first load triggers Core AI compilation (several minutes, once per macOS version); subsequent loads take a few seconds. If a download stalls, re-running `scripts/download.sh` resumes cleanly.

Run prompts directly with the best setup (tree drafting + first 12 layers GPU hybrid prefill; set `GPU_LAYERS=0` for ~3 GB lower peak RAM at 32K):

```bash
GPU_LAYERS=12 TREE=1 .venv/bin/python ane_spec.py models/glimmer15-ane-32k eval/prompts/spec_prompts.json --max 128 --out out.json
```

Reproduce the head-to-head pure GPU vs. best ANE setup (tree drafting + 12-layer GPU prefill) benchmarks from Table 1 (install `mactop` via `brew install mactop` for power sampling):

```bash
# Short prompts (16 prompts × 128 tokens)
scripts/bench.sh gpu_short gpu eval/prompts/spec_prompts.json 128
scripts/bench.sh ane_short 12  eval/prompts/spec_prompts.json 128

# Medium prompts (553–1075 tokens, max 512 tokens)
scripts/bench.sh gpu_e2e gpu eval/prompts/e2e_prompts.json 512
scripts/bench.sh ane_e2e 12  eval/prompts/e2e_prompts.json 512
```

To rebuild the 4K + 32K ANE model from the MLX INT4 weights yourself (requires an extra Python 3.13 export venv; ~85 minutes on M6):

```bash
EXPORT=1 scripts/setup.sh
SKIP_ANE=1 scripts/download.sh
scripts/build.sh                 # exports 13 chunks (TS=1,16,32,16c4096,64c4096, KT_ATTN=1, LUT_GROUP=128) + head (LUT_GROUP=64)
```

The 380-item paired accuracy evaluation can be reproduced via `eval/acc_items.py` and `scripts/accuracy.sh`. All summary numbers are archived in [`data/LN-0015/benchmarks.csv`](../../../data/LN-0015/benchmarks.csv).

## Limitations

- **Single machine and OS version**: All results come from one M6 32 GB Mac mini on macOS 27.0.1. ANE-to-GPU compute and bandwidth ratios vary significantly across Apple Silicon generations, so numbers do not transfer directly to other M-series chips or 24 GB Macs.
- **No tree drafting on the GPU baseline**: Table 1 compares our tree-drafting ANE runtime against `mlx-vlm`'s built-in single-chain DFlash-2. Chain-vs-chain numbers are reported separately in Section 2 (24.4 vs. 18.4 tok/s, ~32% faster, ~41% lower energy).
- **Long-context task accuracy is untested**: None of the 380 benchmark items exceeded 2048 tokens; quality beyond the sliding window is currently verified via 2.2K–3.4K (6 passcodes + 384-position KL 0.0299) and 8K–30K (9 passcodes + 576-position KL 0.0355), but full long-context task benchmarks remain to be run. Accuracy is also compared against GPU INT4 rather than unquantized FP16.
- **Single-run 8K–30K timing, tier-switch logit spread, and no 25-minute thermal soak**: Each 8K–30K group in Section 8 ran once, and differing wording across modes changes draft acceptance, so the 22.8 vs. 24.5 tok/s gap between the two ANE modes is not statistically significant. 30K prefill remains slower than GPU, making GPU faster end-to-end on short answers. Switching 4K→32K matched all 16 greedy tokens, though one logit position dipped to 0.99696 cosine (vs. ≥0.99981 within a tier); root cause was not investigated, and real long-text KL showed no degradation. Sustained 25-minute thermal behavior was not measured.
- **Minor background activity during tree ablation and compile-cache sensitivity**: The 8 tree runs in Section 3 overlapped with short background jobs, though run-to-run spread was ~1% and aligns with the clean Table 1 runs (28.6 vs. 28.1 tok/s). Also, when free disk space drops below ~15–20 GB, macOS can silently evict Core AI compile cache contents (`nilError`); after one output-head recompile, 5 of 28 prompts diverged at near-tie tokens despite identical KL (0.0671). Within a single compile cache, repeated prefill and decode runs are bit-/token-reproducible.

## Changelog

- 2026-12-23: first version, covering Muse Glimmer 1.5 30B grouped 4-bit ANE conversion, 16-node tree drafting, 12-layer GPU+ANE pipelined prefill, and 380-item paired accuracy on M6 32 GB.
- 2026-12-24: added 4K + 32K shared-weight dual-tier results (Section 8 and Fig. 4), documenting 32K blocked streaming global attention, the `T=64@32K` working-memory pitfall and `T=32` fix, 8K–30K speed/energy/memory/KL benchmarks, and updated reproduction commands (`glimmer15-ane-32k`, with the initial 4K build tagged `4k-only`).
