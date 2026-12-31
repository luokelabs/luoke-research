---
id: LN-0027
title: "Qwen3.5-4B on Apple ANE: 1.85x Faster with MTP Tree Drafts"
subtitle: "First 16 layers in INT8 match MLX 4-bit quality; MTP tree drafts hit 73.4 tok/s on M6 and 34.0 tok/s on iPhone 17 Pro Max, cutting net energy 41%–49%."
date: 2026-12-30
updated: 2026-12-31
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Quantization, Decoding, Memory and caching, Engine performance]
models: [Qwen3.5-4B, Qwen3.5-4B-CoreAI-ANE, Qwen3.5-4B-4bit]
hardware: [M6 32 GB, M3 Pro 36 GB]
sources:
  - https://github.com/luokelabs/qwen3.5-4b-ane
  - https://huggingface.co/luokelabs/Qwen3.5-4B-CoreAI-ANE
  - https://github.com/luokelabs/qwen3.5-0.8b-ane
  - https://github.com/luokelabs/qwen3.5-9b-ane
  - https://huggingface.co/Qwen/Qwen3.5-4B
  - https://github.com/Anemll/anemll-forge
  - https://github.com/ml-explore/mlx-lm
  - https://github.com/ml-explore/mlx-swift
  - https://developer.apple.com/documentation/coreai
supersedes: []
datasets: [wikitext-2, luoke-voice-tidy-4, qwen35-4b-chat-12, zhwiki-16k]
cover: ../../../assets/LN-0027/cover.svg
ogLine: "M6 73.4 vs 60.4 tok/s (243 vs 452 mJ) · iPhone 34.0 tok/s (216 mJ, -49%) · 90.7% chat agree"
ogDescription: "Ported Qwen3.5-4B to Apple ANE on Mac mini M6 and iPhone 17 Pro Max: first 16 layers in INT8 match MLX 4-bit quality, while ANE MTP tree drafts run 1.85x faster and cut net energy per token 41%–49%."
lang: en
summary: "We ported Qwen3.5-4B (24 Gated DeltaNet + 8 gated full-attention layers, thinking off) to the Apple Neural Engine (ANE) via Core AI and compiled its native 1-layer MTP head into a standalone 289 MB INT8 tree drafter with a built-in 65,536-token head, benchmarking it against MLX 4-bit GPU on Mac mini (M6 32 GB) and iPhone 17 Pro Max (A19 Pro 12 GB). On quality, hardware probing shows that every 4-bit format using input-direction block scales falls back to the CPU on ANE; mixing bf16 chat calibration rows into GPTQ and keeping layers 0–15 in INT8 lifts chat token agreement from 80.9% to 90.7% and Wiki KL to 0.060 / 0.058, beating MLX 4-bit (90.3%, 0.079 / 0.074). On speed and energy, GPU decodes faster without drafts on M6 (51.6 vs 39.9 tok/s), but MTP tree drafting flips the ranking: because ANE verifies 12 rows for only 15% more latency than 1 row and host-side lazy state commit avoids DeltaNet rollback, ANE reaches 73.4 tok/s on M6 (1.84x speedup, 243 mJ/tok net, -41%), beating the best GPU MTP run (60.4 tok/s, 452 mJ/tok) by 22% with 46% less energy. On iPhone 17 Pro Max, a wider 3-2-1 tree reaches 34.0 tok/s (1.87x speedup, 216 mJ/tok unplugged net energy, -49%) at 3.1–3.4 GB peak app RAM within the 6 GB iOS limit."
---

> Research release from Luoke Labs: following our Qwen3.5-0.8B and Qwen3.5-9B ports, we complete the 4B tier on the Apple Neural Engine (Core AI ANE) — the largest model we have run **end-to-end on a phone ANE while matching MLX 4-bit GPU chat quality**. All build, runtime, and benchmark code is open at [luokelabs/qwen3.5-4b-ane](https://github.com/luokelabs/qwen3.5-4b-ane), and prebuilt Core AI weights and MTP drafter are published at [luokelabs/Qwen3.5-4B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3.5-4B-CoreAI-ANE).

## Conclusions

- **Native MTP tree drafting flips ANE vs GPU — ~1.85× faster and 41%–49% less net energy per token on both Mac and iPhone**: Without drafts, MLX 4-bit GPU decodes 29% faster than ANE build C on Mac mini (M6 32 GB) (**51.6 vs 39.9 tok/s**). Compiling Qwen3.5-4B's built-in MTP head into a standalone **289 MB INT8 ANE program** (with an embedded **65,536-token** frequent-vocab head) and verifying a token tree in one main-model call pushes M6 ANE to **73.4 tok/s** with a `2-1-1` tree (**1.84×**), cutting net energy from **414 to 243 mJ/tok (−41%)**. On GPU, Gated DeltaNet recurrent states cannot be sliced across tree branches and require restoring and re-feeding on every miss, capping GPU MTP at **+17%** (**60.4 tok/s**) while raising net energy to **452 mJ/tok**. The final **M6 ANE + MTP build beats the best GPU run by 22% with 46% less net energy**. On **iPhone 17 Pro Max (A19 Pro)**, a wider `3-2-1` tree lifts decode from **18.2 to 34.0 tok/s** (**1.87×**, and **35.1 tok/s** after ~1,700-token prompts) while halving unplugged net energy from **420 to 216 mJ/tok (−49%)**.
- **ANE hardware rejects input-group 4-bit scales; chat-mixed GPTQ plus INT8 in layers 0–15 overtakes MLX 4-bit**: Single-matrix probing on M6 shows that `int4` per-32/64/128 group scales and LUTs with input-direction block scales all fall back to the CPU (~5× slower); only per-output-row formats stay on ANE. Wiki-only LUT4 GPTQ (build A) matches Wiki KL but drops chat token agreement to **80.9%**. Adding bf16-generated chat calibration rows and keeping **layers 0–15 in INT8** (released build C) raises chat agreement to **90.7%** (**90.71%** on iPhone, 12/12 token-identical to M6) and lowers English / Chinese Wiki KL to **0.060 / 0.058**, beating MLX 4-bit (**90.3%**, **0.079 / 0.074**). Matched GPU fake-quant yields identical metrics, confirming the ANE adds essentially zero numerical error.
- **On iPhone, ANE wins even without drafts, and host-owned state snapshots cut prefix TTFT by 29×**: Without drafts on iPhone 17 Pro Max, ANE build C outperforms native MLX Swift 4-bit GPU across the board — **2.6–3.0× faster prefill** (**695 / 691 vs 231 / 266 tok/s**), **43%–59% faster decode** (**19.2 vs 13.4 / 12.1 tok/s**), **1.55 GB lower peak app RAM** (**3.29 vs 4.84 GB**, and **3.12–3.36 GB** with MTP inside the 6 GB iOS limit), and **24%–28% less net energy** with zero throttling. Because KV history and DeltaNet states live on the host, caching an 1,800-token fixed prefix drops time-to-first-token from **1.46 s to 50 ms** on Mac and **2.9 s to 0.1 s** on iPhone (**29×** on both).

## Data

Full summary data are in [benchmarks.csv](../../../data/LN-0027/benchmarks.csv). Section 1 presents our headline **MTP tree drafting** results on Mac and iPhone; Section 2 details the **quantization quality ablation and ANE 4-bit format boundary**; Section 3 dissects the **tree-entry and lazy host-commit architecture**; Section 4 covers **iPhone 17 Pro Max baselines, prefix caching, and prompt-lookup drafts**.

### 1. Main Result: MTP Tree Drafting Accelerates ANE on Both Mac and iPhone

Qwen3.5-4B ships a native 1-layer MTP head (`fc` 5120→2560 plus one gated full-attention layer, which `mlx_lm` discards by default). We compile this layer into a standalone Core AI INT8 program: before each main-model call, the MTP drafter grows a small token tree one level per call, the main model (`t8` / `t12`) verifies the entire tree in a single ANE call, and the host commits the longest accepted path.

Three engineering iterations unlocked the full speedup: running MTP on the CPU reached only 43.5 tok/s (18.8 ms MTP + 10.6 ms full head); moving MTP alone to ANE (121 MB) reached 62.6 tok/s but remained bottlenecked by calling the full 248,320-token `lm_head` (8.8–11.6 ms/step); finally, folding an **INT8 head over the 65,536 most frequent tokens** (split into two 32,768-channel halves under ANE's 65,536-channel limit, covering ~94% of chat tokens) directly inside the MTP program (**289 MB**) reduced every draft level to a single ANE call.

![MTP tree drafting decode speed and net energy per token on Mac mini M6 and iPhone 17 Pro Max](../../../assets/LN-0027/fig1-mtp-decode-energy-en.svg)

#### Mac mini (M6 32 GB): 12 chats × 128 tokens

| Configuration (M6 32 GB, 12 chats) | Decode (tok/s) | vs No Drafts | Tokens / Main Call | Energy: Whole / Net (mJ/tok) | Identical to Plain |
|---|---:|---:|---:|---:|---:|
| ANE C, no drafts | 39.9 | 1.00× | 1.00 | 630 / 414 | 12 / 12 |
| ANE C + MTP on CPU (3-level chain) | 43.5 | 1.09× | 2.44 | — | — |
| ANE C + MTP on ANE, full 248k head (3-level chain) | 62.6 | 1.57× | 2.53 | — | 10 / 12 |
| ANE C + MTP on ANE, full 248k head (3-2-1 tree) | 61.2 | 1.53× | 2.93 | — | 8 / 12 |
| ANE C + MTP 64K head (3-level chain) | 68.6 | 1.72× | 2.40 | 385 / 256 | 9 / 12 |
| **ANE C + MTP 64K head (2-1-1 tree, Mac best)** | **73.4** | **1.84×** | **2.62** | **362 / 243** | 9 / 12 |
| ANE C + MTP 64K head (3-2-1 tree) | 71.8 | 1.80× | 2.79 | — | 9 / 12 |
| GPU MLX 4-bit, no drafts | 51.6 | 1.00× | 1.00 | 560 / 395 | 12 / 12 |
| GPU + MTP, 1-draft chain | 56.6 | 1.10× | 1.30 | 572 / 421 | 9 / 12 |
| GPU + MTP, 2-draft chain (GPU best) | 60.4 | 1.17× | 1.54 | 593 / 452 | 7 / 12 |
| GPU + MTP, 3-draft chain | 51.4 | 1.00× | 1.45 | 619 / 453 | 7 / 12 |

#### Mac mini (M6 32 GB): Long prompts (4 WikiText passages ~1,700 tokens + summarize, 128 tokens)

| Configuration (M6 long prompts, ~1,700 tokens) | Decode (tok/s) | Tokens / Main Call | Net Energy (mJ/tok, incl. prefill) |
|---|---:|---:|---:|
| ANE C, no drafts | 40.0 | 1.00 | 642 |
| ANE C + MTP 64K head (2-1-1 tree) | 71.0 | 2.55 | 536 |
| **ANE C + MTP 64K head (3-2-1 tree)** | **71.4** | **2.76** | **510** |
| GPU MLX 4-bit, no drafts | 50.2 | 1.00 | 658 |
| GPU + MTP, 1-draft chain (GPU best) | 57.7 | 1.39 | 679 |

#### iPhone 17 Pro Max (A19 Pro): 12 chats, long prompts, and unplugged net energy

| Configuration (iPhone 17 Pro Max, 12 chats) | Decode (tok/s) | Tokens / Main Call | Main / Draft (ms/step) | Unplugged Net Energy (mJ/tok) | Identical to Plain |
|---|---:|---:|---:|---:|---:|
| ANE C, no drafts | 18.2 | 1.00 | 49.3 / 0.0 | 420 | 12 / 12 |
| ANE C + MTP 64K head (3-level chain) | 31.8 | 2.40 | 51.2 / 15.1 | — | 10 / 12 |
| ANE C + MTP 64K head (2-1-1 tree) | 32.9 | 2.61 | 52.5 / 16.7 | — | 10 / 12 |
| **ANE C + MTP 64K head (3-2-1 tree, phone best)** | **34.0** | **2.83** | **55.6 / 17.0** | **216** | 10 / 12 |

Four clear engineering findings emerge from these tables:
1. **Double dividend in speed and energy**: Enabling MTP barely changes active power draw (7.7 W vs 7.8 W on iPhone), while yielding **2.62–2.83 tokens per main call** and eliminating ~60% of main-model invocations. As a result, decode accelerates **1.84–1.87×** while net energy per token drops **41% on Mac (414 → 243 mJ)** and **49% on iPhone (420 → 216 mJ, 40 → 20 J per chat)**. Long-prompt (~1,700 tokens) speedups hold steady at **71.4 tok/s (1.78×)** on Mac and **35.1 tok/s (1.86×)** on iPhone.
2. **Optimal tree shape depends on device step time**: On M6, a main call takes just **26 ms**, so a wider tree nudges main latency from 26.1 to 28.3 ms and adds draft overhead; the lean `2-1-1` tree (2 root branches, depth 3) wins (**73.4 tok/s**). On iPhone, a main step already takes **49–56 ms**, making wider verification nearly free; `3-2-1` (2.83 tok/call) wins (**34.0 tok/s**).
3. **Minimal memory overhead**: Loading the 289 MB MTP program adds only **+0.21 GB** whole-machine RAM on M6 (**3.88 → 4.09 GB**) and **+0.01 GB** peak app RAM on iPhone chats (**3.11 → 3.12 GB**; **3.36 GB** on long prompts, comfortably under the 6 GB limit).
4. **Faithful greedy output**: **9–10 of 12** chats are token-identical to plain decoding. Every divergence occurs at a near-tie between the top two candidates (**0.016–0.031** logit margin on ANE, i.e., 1–2 fp16 ULPs; **0–0.125** in bf16 on GPU, where 3–5 prompts likewise diverge) caused by tiny rounding differences across row counts. Feeding normalized vs raw hidden states to MTP gives virtually identical acceptance (2.44 vs 2.50 tok/call).

### 2. Quality & Quantization Ablation: Why Chat Calibration + INT8 Layers 0–15 Are Required

Matching MLX 4-bit (affine group-64 scaling) under ANE hardware constraints took three structured builds (A / B / C):

![Quantization ablation from RTN to ANE A/B/C vs MLX 4-bit: quality, speed, and energy trade-off](../../../assets/LN-0027/fig2-quality-quantization-ablation-en.svg)

| Build (vs bf16 reference) | WikiText-2 KL | Chinese Wiki KL | EN top-1 (%) | ZH top-1 (%) | Chat Agreement (%) |
|---|---:|---:|---:|---:|---:|
| bf16 self-check (noise ceiling) | 0.000 | 0.000 | 100.0 | 100.0 | 99.3 |
| GPU MLX 4-bit (default g64) | 0.079 | 0.074 | 86.1 | 84.2 | 90.3 |
| ANE RTN (no GPTQ, short set) | 0.153 | — | — | — | 86.5 |
| ANE A (all 4-bit, Wiki-only cal) | 0.080 | 0.085 | 87.4 | 84.9 | 80.9 |
| ANE B (+ chat cal, L0–7 INT8) | 0.075 | 0.070 | 87.5 | 85.7 | 86.4 |
| **ANE C (released, + L0–15 INT8)** | **0.060** | **0.058** | **89.0** | **87.2** | **90.7** |

| M6 No-Draft Baseline (1,900-tok prompt, 128-tok decode) | Prefill (tok/s) | Decode (tok/s) | Energy: Whole / Net (J/tok) | Peak Extra RAM (GB) | Disk (GB) |
|---|---:|---:|---:|---:|---:|
| GPU MLX 4-bit | **2,165** | 50.1 | 0.70 / 0.54 | 3.83 | 2.2 |
| ANE A (all 4-bit) | 1,431 | **52.2** | **0.52 / 0.34** | **3.30** | **2.0** |
| ANE B (L0–7 INT8) | 1,395 | 46.0 | 0.57 / 0.39 | 3.48 | 2.4 |
| **ANE C (released, L0–15 INT8)** | 1,313 | 39.8 | 0.64 / 0.43 | 3.62 | 2.8 |

Four transferable engineering lessons stand out:
1. **Fixing the 4B-specific head-order bug confirms near-zero ANE error**: In Qwen3.5-4B full attention, query group size (`16/4 = 4`) equals KV head count (`4`). The inherited export script swapped those two equal axes, spiking KL to **0.96**. Restoring head-major layout dropped RTN ANE KL to **0.153** — matching GPU fake-quant (**0.154**); build B matched GPU fake-quant identically (**0.075 / 0.070 / 86.4%**).
2. **Wiki-only GPTQ calibration hurts chat**: Build A matched MLX 4-bit on Wikipedia KL (0.080 / 0.085) yet dropped chat agreement to **80.9%** (even below RTN's 86.5%; GPU fake-quant was 81.7%). Mixing 32 bf16-generated chat answer rows into calibration immediately restored chat generalization.
3. **Hardware constraint: finer 4-bit block scales fall off the ANE**: Single-matrix tests on M6 showed that `int4` per-32/64/128 group scales and LUTs with input-direction block scales all fall back to the CPU (~5× slower). Only per-output-row scaling stays on ANE (per-8-row LUTs stay on ANE but run ~35% slower with minimal quality gain).
4. **INT8 in L0–15 recovers quality, and MTP wins back speed**: Promoting **L0–15 to per-channel INT8** (with attention `k`/`v` in INT8 throughout) lifts chat agreement to **90.7%** and cuts Wiki KL to **0.060 / 0.058**, beating MLX 4-bit. While the larger 2.8 GB footprint lowers plain M6 decode to 39.8 tok/s, MTP tree drafting boosts it straight past GPU to **73.4 tok/s**.

### 3. Architecture Breakdown: Why MTP Pays Off Far More on ANE Than GPU

![ANE tree entries, lazy host-commit, and 64K-head MTP architecture with single-call row scaling](../../../assets/LN-0027/fig3-ane-tree-mtp-architecture-en.svg)

| Single ANE Main-Model Call Rows (M6 idle) | 1 row | 2 rows | 4 rows | 8 rows | 12 rows |
|---|---:|---:|---:|---:|---:|
| Call latency (ms) | 24.3 | 24.0 | 25.5 | 25.5 | 28.0 |

The architectural contrast explains the ranking flip:
- **ANE (nearly free parallel verification + zero rollback cost)**: Main-model step time is dominated by streaming 2.8 GB of weights once, so verifying **12 rows takes 28.0 ms vs 24.3 ms for 1 row (+15%)** with ~0.1 ms Python overhead. An ancestor matrix replaces the causal triangle mask in both attention and chunked DeltaNet rules, and each Gated DeltaNet layer returns per-row deltas `kh / vn / cum` without mutating state; the host folds only the accepted path via `fold.c` (Swift on iOS). **Rejected branches cost nothing to discard, and accepted tokens never run twice.**
- **GPU (DeltaNet state rollback tax)**: On MLX GPU, DeltaNet recurrent states cannot be cleanly trimmed across tree branches; a miss forces restoring the saved state and re-feeding the accepted prefix. Thus GPU MTP is limited to short chains, peaks at 2 drafts (+17%), regresses at 3 drafts (51.4 tok/s), and raises net energy from 395 to 452–453 mJ/tok.

### 4. iPhone 17 Pro Max Full Comparison, Prefix Caching, and Prompt-Lookup Drafts

![iPhone 17 Pro Max ANE vs MLX Swift GPU comparison and 1,800-token prefix cache / dictation speedup](../../../assets/LN-0027/fig4-iphone-and-prefix-cache-en.svg)

#### iPhone 17 Pro Max Without Drafts (ANE C vs MLX Swift 4-bit GPU)

| Metric (iPhone 17 Pro Max, A19 Pro) | **ANE C** | GPU MLX Swift 4-bit |
|---|---:|---:|
| Chat token agreement (1,109 tokens, %) | **90.71** | 90.35 |
| Prefill: 512 / 1,900 tokens (tok/s) | **695 / 691** | 231 / 266 |
| Plain decode: after 512 / 1,900 tokens (tok/s) | **19.2 / 19.2** | 13.4 / 12.1 |
| App memory: loaded / peak (GB) | **3.28 / 3.29** | 2.83 / 4.84 |
| Unplugged net energy: round 1 / 2 (mJ/tok) | **467 / 418** | 614 / 583 |
| Cached load time (s; ANE first compile ~90 s) | 5.8 | **0.3** |

- **ANE dominates on phone even before MTP**: Unlike on M6, the mobile GPU has far less bandwidth and compute, so ANE C wins every runtime metric: **2.6–3.0× faster prefill**, **43%–59% faster plain decode**, **1.55 GB lower peak RAM** (GPU spikes to 4.84 GB during prefill), and **24%–28% less net energy** with zero throttling (GPU warmed slightly in round 2). Adding MTP `3-2-1` pushes phone decode further to **34.0–35.1 tok/s** and **216 mJ/tok**.
- **Phone decode bottleneck**: Plain phone decode (19.2 tok/s) is half M6's (39.8 tok/s). Per-step timing breaks down to **47 ms on ANE** and **5.4 ms in Swift host folding** — streaming 2.8 GB in 47 ms implies **~60 GB/s** (vs ~110 GB/s on M6), confirming memory bandwidth on ANE — not Swift glue code — is the ceiling, which is exactly why reducing main calls via MTP pays off so strongly.

#### Prefix Caching and Prompt-Lookup Drafts

| Workload (Mac mini M6 & iPhone 17 Pro Max) | **ANE C** | GPU MLX 4-bit |
|---|---:|---:|
| Prefix cache: 1,800-tok prefix + 64 new tokens TTFT (M6, ms) | 1,463 → **50.4** | 1,178 → **47.9** |
| Prefix cache: 1,800-tok prefix + 64 new tokens TTFT (iPhone, ms) | 2,900 → **100** | — |
| Dictation cleanup, 4 clips E2E: plain → prefix + lookup (M6, ms) | 585–733 → **137–284** | 457–523 → 182–258 |
| Open chat, 12 prompts + prompt-lookup drafts (M6, tok/s) | 39.9 → **41.4** | 50.4 → 38.7 |

- **29× faster TTFT via prefix snapshots**: Because recurrent and KV states live on the host, snapshotting an 1,800-token system prompt cuts TTFT from **1.46 s to 50 ms** on Mac and **2.9 s to 0.1 s** on iPhone.
- **Prompt-lookup vs MTP**: For dictation cleanup where output closely tracks input text, prefix caching + prompt-lookup drafts cut ANE latency **2.5–5.3×** (137–284 ms, beating GPU on 3 of 4 clips). In open chat, however, prompt lookup averages just **1.1 tok/call** (+4% on ANE — +26% code, +16% SQL, +18% JSON — while slowing GPU **−23%**), and lookup trees add nothing over chains (26.8 s vs 26.8 s). Native **MTP tree drafting** is what unlocks general chat speedups.

## Method

- **Hardware & OS**: Desktop runs on **Mac mini (M6 32 GB, macOS 27.0.1)**; mobile runs on **iPhone 17 Pro Max (A19 Pro 12 GB, iOS 27.2 / 27.3)**; layer-wise GPTQ and local validation on **MacBook Pro (M3 Pro 36 GB)** (note: M3 Pro's compiler rejects the wide grouped convolution and cannot place this 4B model on ANE).
- **Models & Baselines**:
  - Reference: official bf16 `Qwen/Qwen3.5-4B` (greedy decoding, thinking mode off).
  - ANE released build C: exported via `anemll-forge` with our head-major attention patch into 6 main chunks (`L00-03`, `04-07`, `08-11`, `12-15`, `16-23`, `24-31`) + `lm_head` (2.8 GB), entries `t2`, `t8`, `t12`, `p64` (`t32` dropped due to M6 compile error), KV history 2,048 rows; all programs verified `fullyPlacedOnANE` / `noGPUActivity`. MTP drafter: standalone INT8 program (289 MB) with embedded 65,536-token head.
  - GPU baselines: `mlx_lm` default 4-bit (g64) on Mac, with bf16 native MTP chain drafting; native **MLX Swift** 4-bit on iPhone packaged inside the same Swift test app as ANE.
- **Quality & Speed Protocol**:
  - Wiki KL and top-1 measured token-by-token against bf16 on 16×1,024 English WikiText-2 and 16×1,024 Chinese Wikipedia tokens. Chat agreement teacher-forces bf16 greedy replies (1,109 tokens across 12 prompts covering Chinese, English, code, SQL, math, and JSON).
  - All Mac benchmarks ran on an idle machine (≥40% free RAM, no competing workloads); plain 1,900-token benchmarks averaged 3 runs; long-prompt MTP used 4 ~1,700-token WikiText passages + summarize.
- **Memory & Energy Protocol**:
  - On Mac, ANE weights sit in wired system memory (process RSS is only 0.18 GB), so we report peak whole-machine memory increase; on iPhone we report app `phys_footprint` peak (6 GB limit with `increased-memory-limit`).
  - Mac energy uses whole-machine SMC power minus **8.2 W** idle; iPhone energy runs unplugged over Wi-Fi via Xcode Instruments Power Profiler across 2 alternating rounds (45 s idle + 90 s chat loop + 45 s idle) minus ~1 W idle.

## Reproduce

Code, patches, and scripts live at [luokelabs/qwen3.5-4b-ane](https://github.com/luokelabs/qwen3.5-4b-ane), and prebuilt weights at [luokelabs/Qwen3.5-4B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3.5-4B-CoreAI-ANE). On an Apple silicon Mac with macOS 27, Xcode 27 command line tools, Python 3.13, and ≥15 GB free disk (tested on M6):

```bash
git clone https://github.com/luokelabs/qwen3.5-4b-ane && cd qwen3.5-4b-ane
scripts/setup.sh                 # venv, pinned ANEMLL Forge + head-major patch, Swift bridge
scripts/download.sh              # prebuilt ANE weights + MTP drafter (~4.3 GB) into ./models
.venv/bin/python check.py models/Qwen3.5-4B-CoreAI-ANE/tree_i8x16   # verify all entries agree

# Interactive chat comparing MTP tree drafts vs plain decoding
.venv/bin/python chat.py "Explain the difference between TCP and UDP"
.venv/bin/python chat.py "Explain the difference between TCP and UDP" --draft none

# Reproduce Mac chat & long-prompt MTP benchmarks (run --gpu / --src setup flags for GPU comparison)
MTP=ane MTP_BUILD=models/Qwen3.5-4B-CoreAI-ANE/mtp_h64k MODES=plain,chain3,tree2-1-1,tree3-2-1 \
  .venv/bin/python mtp/draft.py models/Qwen3.5-4B-CoreAI-ANE/tree_i8x16 logs/mtp_ane.json
PSET=long MTP=ane MTP_BUILD=models/Qwen3.5-4B-CoreAI-ANE/mtp_h64k MODES=plain,tree2-1-1,tree3-2-1 \
  .venv/bin/python mtp/draft.py models/Qwen3.5-4B-CoreAI-ANE/tree_i8x16 logs/mtp_ane_long.json
.venv-mlx/bin/python mtp/gpu_mtp.py models/Qwen3.5-4B-4bit logs/mtp_gpu.json
```

First load compiles Core AI programs for the local ANE (a few minutes, once per macOS build); if low disk space evicts the compile cache (`nilError`), free space and run `fix_cache.py`. The iOS benchmark app is under `ios/`, and full weight rebuild steps are documented in `scripts/build.sh`.

## Limitations

- **Single-device hardware scope & benchmark coverage**: Measured on one Mac mini (M6 32 GB, macOS 27.0.1) and one iPhone 17 Pro Max (A19 Pro, iOS 27.2 / 27.3); M3 Pro cannot run this 4B build on ANE, and other M4 / M5 or older iPhone chips remain untested (run `check.py` on any new chip). Chat quality uses 12 diagnostic prompts rather than full capability suites (CMMLU / MMLU / IFEval / HumanEval+), so confidence is marked Preliminary.
- **Greedy decoding & 2,048-row KV cap**: Tree verification currently targets greedy decoding with thinking off; stochastic sampling acceptance and distribution preservation are untested. KV history is fixed at 2,048 rows (prompt + reply), and chains deeper than 8 rows in one call lose fp16 precision (handled by runtime splitting).
- **Draft vocabulary & build-chain caveats**: The embedded MTP head covers the 65,536 most frequent tokens (~94% of chat tokens), so rarer tokens are never drafted (the main 248,320-token head still produces them). GPU MTP peak memory and iPhone MLX GPU MTP were not measured, and `scripts/build.sh` documents the release recipe without a clean end-to-end rerun from an empty directory.

## Changelog

- 2026-12-30: first version.
- 2026-12-31: corrected the iPhone energy saving over the GPU without drafts from 25%–30% to 24%–28% (467 vs 614 and 418 vs 583 mJ/token in the two rounds), including Figure 4. The measurements are unchanged.
