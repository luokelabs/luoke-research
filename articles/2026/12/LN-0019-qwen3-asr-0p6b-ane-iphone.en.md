---
id: LN-0019
title: "Qwen3-ASR-0.6B on the ANE vs GPU: iPhone and M6"
subtitle: "643 MB Core AI model vs MLX Swift GPU: ANE wins live streaming (2x faster on iPhone, 32%–42% less energy, half RAM); GPU wins whole-clip decode."
date: 2026-12-25
updated: 2026-12-25
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Speech, Quantization, Decoding, Memory and caching, Engine performance]
models: [Qwen3-ASR-0.6B, Qwen3-ASR-0.6B-CoreAI-ANE, Qwen3-ASR-0.6B-8bit, Qwen3-ASR-1.7B, Qwen3.5-0.8B-Base]
hardware: [M6 32 GB, M3 Pro 36 GB]
sources:
  - https://github.com/luokelabs/qwen3-asr-0.6b-ane
  - https://huggingface.co/luokelabs/Qwen3-ASR-0.6B-CoreAI-ANE
  - https://huggingface.co/luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE
  - https://github.com/luokelabs/roundtable-demo
  - https://github.com/luokelabs/luoke-bench
  - https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone
  - https://luoke.ai/zh/blog/iphone-asr-tidy-ane-vs-gpu
  - https://huggingface.co/Qwen/Qwen3-ASR-0.6B
  - https://huggingface.co/mlx-community/Qwen3-ASR-0.6B-8bit
  - https://github.com/ml-explore/mlx-swift
  - https://github.com/Anemll/anemll-forge
  - https://developer.apple.com/documentation/coreai
supersedes: []
datasets: [luoke-bench-voice-300, common-voice-17-zh-1500, fleurs-7lang-525, luoke-voice-tidy-4]
cover: ../../../assets/LN-0019/cover.svg
ogLine: "643 MB · iPhone live 59 vs 115 ms, 4.7 vs 8.1 J · M6 live 38 vs 52 ms · 0.6 vs 1.3 GB RAM"
ogDescription: "Benchmarked 643 MB Qwen3-ASR-0.6B on ANE vs MLX Swift GPU across iPhone 17 Pro Max and Mac mini M6: ANE wins live streaming (32%–42% less energy, half RAM), while GPU wins whole-clip decode."
lang: en
summary: "We compressed Qwen3-ASR-0.6B into a 643 MB full Core AI model and benchmarked it head-to-head against native MLX Swift GPU (8-bit and matched mixed-precision) on iPhone 17 Pro Max (A19 Pro) and Mac mini (M6 32 GB) across encoding, prefill, token-by-token decode, draft verification, live streaming, whole-clip transcription, memory, CPU, and energy. A clear workload split emerges: for live streaming with draft verification, ANE wins decisively on both devices (59 vs 115/141 ms on iPhone, 38 vs 52/53 ms on M6; 32%–42% less net energy; half the memory; 1/6 the CPU). For offline whole-clip transcription without drafts, single-entry ANE pays a 64-row compute cost per token, so GPU is substantially faster on M6 (75–94 vs 136 ms) and roughly tied on iPhone. We also document our 643 MB multilingual compression recipe, a 17-minute run on a 6 GB iPhone 15 Plus, and full public-script reproduction."
---

> Research release from Luoke Labs: after compressing **Qwen3-ASR-0.6B** to 643 MB on the Core AI Apple Neural Engine (ANE), we ran a unified Swift benchmark against native **MLX Swift GPU** across **iPhone 17 Pro Max (A19 Pro)** and **Mac mini (M6 32 GB)** covering prefill, decode, memory, CPU, and full-system energy. Prebuilt weights are public at [luokelabs/Qwen3-ASR-0.6B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3-ASR-0.6B-CoreAI-ANE), and all build and evaluation scripts are open at [luokelabs/qwen3-asr-0.6b-ane](https://github.com/luokelabs/qwen3-asr-0.6b-ane).

## Conclusions

- **0.6B ANE vs GPU splits cleanly by workload — ANE wins live streaming, GPU wins offline whole-clip decode**: Measured with one Swift benchmark across all backends, **live streaming** (re-transcribing ~1/s with the previous output as a draft) favors ANE decisively on both devices: on iPhone 17 Pro Max, end-of-speech to final text takes **59 ms** on ANE vs **115 ms** on GPU 8-bit and **141 ms** on GPU mixed (~2× faster), using **4.7 J** per 6.3 s clip vs **8.1 / 6.9 J** (**32%–42%** less net energy); on Mac mini M6, ANE reaches **38 ms** vs **52 / 53 ms** and **6.9 J** vs **11.3 / 10.8 J** (**36%–39%** less energy). Peak memory is roughly half (**0.60 vs 1.29 / 0.99 GB** on iPhone; **~0.70 vs 1.50 / 1.19 GB** on M6), CPU usage is ~1/6 (**0.06–0.08 cores** vs **0.40–0.50 cores**), and 300-clip Chinese accuracy matches GPU 8-bit within noise (**94.63% vs 94.93%**). For offline **whole-clip** transcription without drafts, however, GPU is clearly faster on M6 (**75–94 ms vs 136 ms**) and roughly tied on iPhone (**202–234 ms**, **1.9–2.1 J**).
- **Stage-by-stage micro-benchmarks pinpoint the exact crossover**: ANE dominates **8 s audio encoding** (**10.1 vs 37.2–48.0 ms** on iPhone, 78%–82% less energy), **short-to-medium prefill (64–256 rows)** (**14.9–55.5 vs 40.4–95.4 ms** on iPhone — exactly where typical 40–154 row dictation prompts sit), and **64-token draft verification** (**18.4 vs 43.1–44.0 ms** on iPhone). Single-entry `p64` ANE's weakness is **token-by-token decode**, where every single token computes all 64 rows (**14.8 vs 6.2–10.2 ms/tok** on iPhone; **9.9 vs 3.4–5.2 ms/tok** on M6), alongside long prefill (**≥384 rows**). Streaming shifts almost all work into encode + short prefill + draft verify — right inside ANE's 2–4.8× sweet spot.
- **The 643 MB full Core AI model runs 17 minutes steadily on a 6 GB iPhone 15 Plus and reproduces from public scripts**: Combining lossless 8-bit embeddings (165 MB), a 4/6/8-bit Core AI encoder (136 MB), and a 646-prompt multilingually calibrated decoder keeping `k_proj` at INT8 (337 MB) halves size from 1,287 MB to **643 MB**, achieving **92.51%** on 1,500 Chinese clips (INT8 92.60%) and **92.19%** across 7 foreign languages (INT8 92.76%, 0 loops). On **iPhone 15 Plus (A16 6 GB)**, diarizer + 0.6B runs 17 minutes continuously at ~800 MB with zero crashes. Briefly compared with our 1.7B release, 0.6B uses less than half the phone RAM (609 vs 1,406 MiB) and runs ~40% faster in streaming, making it the default choice for memory-constrained phones, multi-model apps, and long sessions.

## Data

Full summary data are in [benchmarks.csv](../../../data/LN-0019/benchmarks.csv). Sections 1–2 focus on the complete **0.6B ANE vs GPU** comparison across iPhone 17 Pro Max and Mac mini M6; Sections 3–5 cover the 643 MB multilingual compression recipe, the iPhone 15 Plus 17-minute run (with a brief note vs 1.7B), and public-script reproduction.

### 1. Stage-by-Stage Micro-Benchmarks: Encode, Prefill, Decode, and Draft Verify

To give the GPU a fair, best-case baseline (earlier 1.7B testing showed running a Core AI LUT model on GPU drops decode to 3.7 tok/s), we implemented the GPU path directly in **MLX Swift 0.32.3** with both encoder and decoder on GPU, no unnecessary padding, fast SDPA, `asyncEval` pipelined decoding, and `Memory.cacheLimit = 16 MB`. One Swift benchmark measured three backends on **iPhone 17 Pro Max (A19 Pro 12 GB)** and **Mac mini (M6 32 GB)**:

- **ANE Released (Core AI, 643 MB)**: The published 4/6/8-bit model (single `p64` entry + 1-row head). The benchmark uses improved Swift host code (1-row head for single-token decode and a single-pass `amaxRows` scan for draft verification, cutting draft check from 43 to 22 ms on M3 Pro with identical output text).
- **GPU 8-bit (MLX, ~1 GB)**: Published `mlx-community/Qwen3-ASR-0.6B-8bit` (fp16 encoder + 8-bit decoder).
- **GPU Mixed (MLX, 686 MB)**: Temporary bit-width-matched baseline using plain affine g64 quantization without GPTQ (unpublished; built solely for matched-width speed, memory, and power comparison).

![Stage-by-stage latency of Qwen3-ASR-0.6B on iPhone 17 Pro Max and Mac mini M6: ANE vs GPU](../../../assets/LN-0019/fig1-ane-vs-gpu-stages-en.svg)

| Stage Micro-Benchmark (median, ms) | 17 Pro Max: **ANE** | 17 Pro Max: GPU 8-bit | 17 Pro Max: GPU mixed | M6: **ANE** | M6: GPU 8-bit | M6: GPU mixed |
|---|---:|---:|---:|---:|---:|---:|
| Encode 8 s audio | **10.1** | 37.2 | 48.0 | **6.7** | 18.0 | 22.4 |
| Prefill 64 rows | **14.9** | 41.9 | 40.4 | **10.1** | 17.9 | 17.5 |
| Prefill 128 rows | **28.4** | 56.6 | 54.0 | **19.3** | 24.7 | 23.8 |
| Prefill 256 rows | **55.5** | 95.4 | 93.9 | **37.2** | 40.1 | 39.3 |
| Prefill 384 rows | 82.6 | 75.2 | **72.6** | 55.5 | 30.1 | **28.9** |
| Prefill 447 rows | 97.0 | 88.2 | **86.5** | 64.5 | 36.0 | **35.5** |
| Token-by-token decode (ctx 90, ms/tok) | 14.8 | 10.2 | **6.2** | 9.9 | 5.2 | **3.4** |
| Verify 64-token draft | **18.4** | 44.0 | 43.1 | **13.0** | 19.1 | 18.5 |

The micro-benchmarks expose the exact hardware trade-off:
1. **Where ANE dominates**: **8 s audio encoding** is **3.7–4.8× faster** on iPhone (10.1 vs 37.2–48.0 ms) and **2.7–3.3× faster** on M6; **short prefill (64–128 rows)** is **2.0–2.8× faster** on iPhone (typical 5–10 s voice prompts are 40–154 rows); and **64-token draft verification** takes just **18.4 ms** on iPhone vs 43.1–44.0 ms on GPU (2.4× faster).
2. **Where GPU dominates**: **Token-by-token decode** is ANE's bottleneck because keeping a single 64-row `p64` entry to save RAM forces every single token to pay a full 64-row compute pass (**14.8 vs 6.2–10.2 ms/tok** on iPhone; **9.9 vs 3.4–5.2 ms/tok** on M6, 2–3× slower). On **long prefill (≥384 rows)**, GPU throughput also overtakes ANE (35.5–36.0 ms vs 64.5 ms at 447 rows on M6).
3. **Unexplained GPU 256-row dip**: On both iPhone and M6, MLX GPU ran **256-row prefill slower than 384 rows** (95.4 vs 75.2 ms on iPhone; 40.1 vs 30.1 ms on M6). Because the energy prefill window uses 256 rows, that single energy row is unfavorable to the GPU.

### 2. End-to-End Comparison: Live Streaming vs Whole-Clip, Energy, Memory, and CPU

Putting those stages together into real recordings produces an immediate split between **live streaming** (~1/s refresh with draft verification) and **offline whole-clip** transcription (no drafts, full token-by-token decode):

![End-to-end latency, net energy per clip, and system footprint on iPhone 17 Pro Max and Mac mini M6](../../../assets/LN-0019/fig2-ane-vs-gpu-e2e-energy-en.svg)

| End-to-End & Resource Metrics (median / two-round mean) | 17 Pro Max: **ANE** | 17 Pro Max: GPU 8-bit | 17 Pro Max: GPU mixed | M6: **ANE** | M6: GPU 8-bit | M6: GPU mixed |
|---|---:|---:|---:|---:|---:|---:|
| Time to first token, TTFT (24 clips×2, ms) | **41** | 85 | 104 | **27** | 38 | 39 |
| **Live streaming: end-of-speech to final (24×2, ms)** | **59** | 115 | 141 | **38** | 52 | 53 |
| Whole clip (24 clips×2, ms) | 258 | 234 | **208** | 168 | 114 | **89** |
| **Whole clip (300 Chinese clips, ms)** | 213 | 234 | **202** | 136 | 94 | **75** |
| Peak memory (GB) | **0.60** | 1.29 | 0.99 | **0.70** | 1.50 | 1.19 |
| CPU cores used (300 clips) | **0.06** | 0.43 | 0.42 | **0.08** | 0.40 | 0.50 |
| Energy: encode 8 s audio (J) | **0.08** | 0.36 | 0.44 | **0.12** | 0.46 | 0.57 |
| Energy: prefill 256 rows (J) | **0.35** | 0.70 | 0.68 | **0.54** | 1.22 | 1.16 |
| Energy: decode 100 tokens (J) | 10.5 | 8.9 | **5.3** | 14.5 | 10.0 | **7.9** |
| **Energy: whole clip, 6.3 s avg (J/clip)** | 2.0 | 2.1 | **1.9** | 3.2 | 3.0 | **2.8** |
| **Energy: live streaming, 6.3 s avg (J/clip)** | **4.7** | 8.1 | 6.9 | **6.9** | 11.3 | 10.8 |
| Active system power range (W) | 6.7–8.0 | 6.2–8.9 | 6.8–8.6 | **23–27** | 28–39 | 31–38 |
| 300-clip Chinese accuracy (Simplified, %) | 94.63 | **94.93** | 88.08 | 94.63 | **94.93** | 88.08 |

Four practical takeaways stand out:
1. **For live dictation, choose ANE on both iPhone and Mac**: Because streaming re-encodes the active window and verifies the prior draft in one pass, ANE cuts end-of-speech latency nearly in half on iPhone (**59 vs 115 / 141 ms**) and by ~27% on M6 (**38 vs 52 / 53 ms**), while cutting net energy per clip by **32%–42%** on iPhone (**4.7 vs 8.1 / 6.9 J**) and **36%–39%** on M6 (**6.9 vs 11.3 / 10.8 J**).
2. **For offline whole-clip batching, GPU wins on M6 and ties on iPhone**: Without drafts, decoding 100 tokens costs ANE **10.5 / 14.5 J** vs **5.3 / 7.9 J** on mixed GPU. On M6, GPU finishes whole clips nearly twice as fast (**75–94 vs 136 ms**, 2.8–3.0 vs 3.2 J); on iPhone, ANE's faster encoding and prefill offset its decode cost, leaving whole-clip speed (**213 vs 202–234 ms**) and energy (**2.0 vs 1.9–2.1 J**) essentially tied.
3. **Memory, CPU, and iOS background execution strongly favor ANE**: ANE cuts peak memory roughly in half (**0.60 vs 1.29 GB** on iPhone; **~0.70 vs 1.50 GB** on M6), keeps CPU at **0.06–0.08 cores** (vs 0.40–0.50 cores for GPU), leaves the GPU completely idle for other workloads, and remains the only backend iOS allows to keep running while locked or in the background (see [earlier lock-screen test](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone)).
4. **Accuracy parity — and the cost of skipping GPTQ**: All three backends produced 300/300 identical texts across iPhone and M6. ANE (**94.63%**) and GPU 8-bit (**94.93%**) differ by 0.31 points (95% CI `[−0.09, +0.73]`, not significant). Meanwhile, uncalibrated GPU mixed — despite identical bit widths to ANE — got stuck in an endless loop on clip `c094`, dragging its score to **88.08%** (without `c094`: 94.98% / 95.29% / 94.67%), underscoring why calibrated quantization is essential.

### 3. Shrinking 0.6B to 643 MB Without Losing Multilingual Quality

Compressing 0.6B from **1,287 MB / 1,256 MiB peak** down to **643 MB / 609 MiB peak** required solving four concrete engineering pitfalls:

![643 MB compression journey, FLEURS 7-language recovery, and 8-bit k_proj KL ablation](../../../assets/LN-0019/fig3-compression-multilingual-en.svg)

| 0.6B Compression Stage | Embed / Enc / Dec (MB) | Total Files (MB) | ZH 1,500 (Simp, %) | 300 Test (Simp, %) | 7-Lang 525 (%) | Foreign Loops | 17 Pro Max Peak / ANE (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| INT8 ref (8-bit encoder) | 311 / 192 / 598 | 1,106 | 92.60 | 94.91 | 92.76 | 0 | 1,086 / 951 |
| Uncompressed (INT8 + fp16 enc) | 311 / 373 / 598 | 1,287 | — | 94.89 | — | 0 | 1,256 / 1,123 |
| Earlier 4+8-bit (ZH-only calib) | 311 / 192 / 344 | 852 | 92.04 | 94.43 | **87.41** | **3** | 736 / 601 |
| Variant A (Core ML `x6` + `d6k8`) | 165 / 136 / 337 | 643 | 92.51 | 94.47 | 92.22 | 0 | 675 / 542 |
| Variant C (Smallest, mostly 4-bit) | 165 / 109 / 315 | 593 | 92.22 | 94.56 | 91.65 | 0 | 625 / 494 |
| **Released (Full Core AI `x6` + `cai_d6k8n`)** | **165 / 136 / 337** | **643** | **92.51** | **94.63** | **92.19** | **0** | **609 / 479** |

1. **Always normalize Traditional→Simplified and validate beyond 300 clips**: Our earlier Chinese-only 4-bit build (852 MB) looked nearly lossless in raw 300-clip accuracy (−0.18 pts, 94.34% → 94.16%), only because 4-bit reduced Traditional-character outputs from 11 clips to 4; after ICU `Hant-Hans` normalization, the real loss was **−0.46 points** (94.89% → 94.43%). Adding a disjoint **1,500-clip Common Voice** set overcame the ±0.5 point noise floor of 300 clips.
2. **Chinese-only calibration hid a 5.35-point multilingual collapse; 8-bit `k_proj` fixed it**: On **525 FLEURS clips across 7 languages**, the earlier 4-bit build dropped to **87.41%** (DE 81.1%, IT 80.7%, JA 83.1%) with **3 endless loops**. Layer sensitivity pinpointed **`k_proj`**: keeping it at INT8 costs only 15 MB yet halves simulated KL divergence (**0.081 → 0.038**), while moving `down_proj` to 6 bits recovers 22 MB (Core AI rejects 3-bit packing, supporting only 2/4/6 bits). Recalibrating on **646 real multilingual + hot-word prompts** restored all 7 languages to **92.19%** with zero loops and brought 1,500-clip Chinese to **92.51%** (−0.09 vs INT8, 95% CI −0.29 to +0.11):

| FLEURS 7 Foreign Languages (525 clips, 75 each) | INT8 Reference | Earlier 4-Bit (ZH-only calib) | Variant A (Core ML enc) | **Released (Full Core AI 643 MB)** |
|---|---:|---:|---:|---:|
| Japanese JA (%) | 90.5 | 83.1 | 89.6 | 89.6 |
| Korean KO (%) | 93.7 | 91.6 | 93.3 | 93.2 |
| English EN (%) | 94.8 | 93.3 | 94.4 | — |
| French FR (%) | 90.6 | 88.2 | 90.2 | — |
| German DE (%) | 92.1 | 81.1 | 91.4 | — |
| Spanish ES (%) | 94.6 | 93.3 | 94.6 | — |
| Italian IT (%) | 94.7 | 80.7 | 93.8 | — |
| **7-Language Total (%)** | **92.76** | **87.41** | **92.22** | **92.19** |
| Endless repetition loops (clips) | 0 | **3** | 0 | **0** |

3. **Lossless 8-bit embeddings, full Core AI encoder, and `amax + 1e-3` AOT fix**:
   - `embed.q8` keeps the source checkpoint's native 8-bit format (0 bit differences on fp16 expansion), cutting disk size 311 → **165 MB** (saving storage without changing memory-mapped RAM).
   - Moving the 4/6/8-bit encoder from Core ML to **Core AI (`x6.aimodel`, 136 MB)** shaved another **66 MiB** off peak iPhone RAM (675 → **609 MiB**) and slashed first-open time after reinstalling the app from **5.4 s to 0.2 s** (warm load **0.06 s**; initial compile 52 → 60 s).
   - Replacing `amax().clamp_min(1e-3)` with the mathematically equivalent **`amax() + 1e-3`** in RMSNorm fixed `xcrun coreai-build compile --architecture h18p` silently omitting ANE programs; all 6 files now emit valid ANE programs.

### 4. Older-Phone Stress Test on iPhone 15 Plus (A16 6 GB) & Brief Comparison vs 1.7B

Integrated into a live multilingual meeting prototype on **iPhone 15 Plus (A16 6 GB, iOS 27.3.1, ~3 GB default app limit)** and fed a continuous **17 min 21 s** multi-speaker recording:

![643 MB full Core AI architecture and iPhone 15 Plus 17-minute live memory profile](../../../assets/LN-0019/fig4-iphone15plus-architecture-en.svg)

| Live Meeting State (iPhone 15 Plus, A16 6 GB) | App Footprint (MB) | ANE nofootprint (MB) | Combined ~ (MB) | Headroom to 3 GB Limit (MB) |
|---|---:|---:|---:|---:|
| Speaker diarizer only (Core ML, 97 MB) | 47 | 98 | 145 | 3,024 |
| + 0.6B ASR loaded (Core AI, 643 MB) | 171 | 577 | **748** | 2,900 |
| 17-min playback: first 3 min median | 212 | 580 | **792** | 2,806 |
| 17-min playback: last 3 min median | 222 | 580 | **802** | 2,846 |
| + `Qwen3.5-0.8B` cleanup (Core AI, 853 MB) | 2,812 | 577 | 3,389 (killed) | 3–259 |

- **Diarizer + 0.6B runs 17 minutes steadily with zero crashes or loops**: App memory drifted only ~10 MB (transient peak 378 MB), finalized latency across 278 sentences was **p50 86 ms / p90 284 ms**, and warm load took <1 s (first load 67 s). Adding the `Qwen3.5-0.8B` cleanup model failed ANEC compilation on A16 (`MLIR MPS to ANEC conversion failed`), fell back to GPU (2–2.4 GB), and crashed 5/5 launches. (Note: A16 excludes ANE weights from app `phys_footprint`, so we add the kernel `neural nofootprint` ledger and do not compare footprints directly against A19 Pro.)
- **Brief reference vs Qwen3-ASR-1.7B**: On iPhone 17 Pro Max ANE, the 643 MB 0.6B release uses less than half the memory and storage of our latest 1.7B (~1,920 MB / 1,406 MiB peak). In an earlier same-session head-to-head (uncompressed 0.6B vs 1.7B), 0.6B was ~40% faster (247 vs 460 ms whole; 76 vs 130 ms stream final), used ~40% less energy (2.9 vs 4.7 J whole; 6.3 vs 10.7 J streaming), and stayed at thermal state 0 across 300 clips (1.7B reached thermal state 2 and slowed 17%), trading roughly **0.6–1.4 points** of accuracy on proper nouns, code-switching, and foreign languages (300-clip raw streaming 93.96% vs 95.37%; 7-language 92.19% vs 93.96%). Flagship accuracy-first defaults can keep 1.7B, while 6 GB phones, multi-model pipelines, and long-duration streaming clearly belong to 0.6B.

### 5. Independent Reproduction from Public Scripts

Running steps 4–6 of `luokelabs/qwen3-asr-0.6b-ane` from the prepared recordings rebuilt the decoder from scratch (~45 min on M3 Pro excluding downloads) with matching accuracy:

| Benchmark (M3 Pro 36 GB ANE, identical environment) | Rebuilt from Public Scripts | **Released 643 MB Model** |
|---|---:|---:|
| Chinese 300 clips (Simplified, %) | **94.67** | 94.63 |
| 7 foreign languages, 525 clips (%) | **92.02** | 92.19 |
| Chinese 1,500 clips (Simplified, %) | **92.43** | 92.51 |
| Simulated KL divergence vs 8-bit source | **0.0227** | 0.0228 |

Encoder re-quantization reproduced all 113 matrices bit-identically and embeddings were byte-identical; because the release generated step-4 transcripts using a Core ML 8-bit encoder while the public scripts use Core AI, rebuilt decoder weights matched on 88% of 4-bit and 79% of 6-bit values, with accuracy within **0.04–0.17 points** across all three sets and zero repetition loops.

## Method

- **Hardware and OS**: Primary ANE vs GPU benchmarks ran on **iPhone 17 Pro Max (A19 Pro 12 GB, iOS 27.3)** and **Mac mini (M6 32 GB, macOS 27)**; compression screening and reproduction ran on **MacBook Pro (M3 Pro 36 GB)**; live meeting stress tests ran on **iPhone 15 Plus (A16 6 GB, iOS 27.3.1)**.
- **ANE vs GPU harness**: One Swift benchmark implements a shared `Engine` protocol driving Core AI (released 643 MB `x6.aimodel` + `cai_d6k8n` + `embed.q8`) and **MLX Swift 0.32.3** (`mlx8`: `mlx-community/Qwen3-ASR-0.6B-8bit`; `mlxmix`: matched bit widths with plain affine g64 quantization, no GPTQ). MLX runs unpadded with fast SDPA, `asyncEval` pipelined decode, and `Memory.cacheLimit = 16 MB`. ANE uses a 1-row head for single-token decode and single-pass `amaxRows` for draft checks (300/300 identical texts to the released runtime).
- **Streaming and accuracy**: Live streaming re-transcribes ~1/s reusing full 8 s encoder windows, shared KV prefixes, and the prior draft; 24 clips ran 2 interleaved rounds (medians reported), and 300 Chinese clips from [luokelabs/luoke-bench](https://github.com/luokelabs/luoke-bench) were scored with `score_text` after ICU `Hant-Hans` Simplified normalization.
- **Memory and energy**: Memory polled `TASK_VM_INFO` (`phys_footprint`, `ledger_tag_neural_footprint`, `neural nofootprint` on A16, `ledger_tag_graphics_*`, and CPU cores). Energy ran 5 workload windows (encode, prefill 256, decode 64, whole 6.3 s, live 6.3 s) for 30 s (iPhone) or 40 s (M6) separated by 12 s / 20 s idle windows across 2 reversed rounds (6 rounds total), subtracting adjacent idle power. iPhone used unplugged Mac `xcrun xctrace` Power Profiler (1 Hz `%/h × 19 Wh / 100`, ±10%–20% absolute); M6 used 200 ms SMC `PSTR` (idle ~8.4 W, ≤6% round variance; `PP0b` rose to 10–12 W during ANE load despite 0.08 CPU cores, so only whole-machine `PSTR` was used), waiting 90 s for quiet and discarding any overlapped run.

## Reproduce

Prebuilt weights and standalone scripts are public for Apple silicon Macs (macOS 27, Xcode 27 CLT, Python 3.13):

1. **Try the 643 MB prebuilt model**:
   - Weights: [luokelabs/Qwen3-ASR-0.6B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3-ASR-0.6B-CoreAI-ANE)
   - Scripts & runtime: [luokelabs/qwen3-asr-0.6b-ane](https://github.com/luokelabs/qwen3-asr-0.6b-ane)
   - GPU baseline weights & framework: [mlx-community/Qwen3-ASR-0.6B-8bit](https://huggingface.co/mlx-community/Qwen3-ASR-0.6B-8bit), [ml-explore/mlx-swift](https://github.com/ml-explore/mlx-swift)
   - Live Swift reference pipeline: [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)
   ```bash
   git clone https://github.com/luokelabs/qwen3-asr-0.6b-ane
   cd qwen3-asr-0.6b-ane
   scripts/setup.sh          # Python venv + tested ANEMLL Forge commit
   scripts/download.sh       # downloads 645 MB release package
   .venv/bin/python transcribe.py models/Qwen3-ASR-0.6B-CoreAI-ANE recording.m4a --language auto
   ```
2. **Rebuild from source weights and recordings** (~20 GB disk budget; ~45 min on M3 Pro after downloads):
   ```bash
   scripts/setup.sh --bench && scripts/download.sh --src
   data/fetch.sh             # Common Voice, ASCEND, and FLEURS recordings
   scripts/build.sh          # outputs models/Qwen3-ASR-0.6B-CoreAI-ANE-build
   .venv/bin/python eval/accuracy.py models/Qwen3-ASR-0.6B-CoreAI-ANE-build bench check foreign
   ```
   - Environment note: installing full `requirements.txt` (including `torch`) makes `transformers` compute log-mel with torch rather than numpy, giving 94.58% on the 300 clips (4 clips differ by 1–2 chars) vs 94.63% without torch.

## Limitations

1. **iPhone thermal variance and battery scaling**: Power Profiler converts `%/h` at ~19 Wh (±10%–20% absolute uncertainty), and phone thermal states 1–2 caused up to ~25% variance between rounds (making iPhone whole-clip energy of 1.9–2.1 J a tie; M6 rounds agreed within ≤6%). Live streaming energy covers continuous model compute only, excluding screen and microphone draw while speaking.
2. **GPU 256-row prefill anomaly**: MLX GPU was slower at 256 rows than at 384 rows on both iPhone and M6 (root cause uninvestigated); because the prefill energy window used 256 rows, that row disfavors the GPU.
3. **Swift benchmark vs public Python runtime**: ANE speed and energy numbers use our improved Swift host driver (1-row head + single-pass `amaxRows`), which has not yet been ported into `asr_ane.py` (300-clip accuracy is identical at 94.63%).
4. **Untested GPU items and script boundaries**: Foreign-language accuracy, long recordings, and other iPhone models were not benchmarked on GPU; `mlxmix` lacks GPTQ and is not for production use. The 1,500-clip Common Voice set and 489-clip dev set were used for variant selection; offline `.aimodelc` binaries were not timed on device; `scripts/setup.sh`, `data/fetch.sh`, `data/fleurs.py`, and a single clean-folder `scripts/build.sh` run were not executed end-to-end.
5. **Production safeguards**: 4-bit quantization can occasionally loop on rare words (seen once in a discarded candidate and once in uncalibrated `mlxmix`; zero times across >2,200 clips and 17 min live playback on the release), so shipping apps should add output-length/repetition guards and optional Traditional-to-Simplified conversion.

## Changelog

- 2026-12-25: First version centering on complete 643 MB Qwen3-ASR-0.6B ANE vs MLX Swift GPU benchmarks across iPhone 17 Pro Max and Mac mini M6, plus 643 MB multilingual compression, iPhone 15 Plus 17-minute validation, and public-script reproduction.
