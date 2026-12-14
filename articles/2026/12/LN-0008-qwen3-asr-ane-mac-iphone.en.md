---
id: LN-0008
title: "Running Qwen3-ASR-1.7B on Mac and iPhone Neural Engine"
subtitle: "1.8x faster and 56%–63% less energy on Mac; 75 ms first token on iPhone 17 Pro Max, and ANE is the only backend that survives screen lock"
date: 2026-12-14
updated: 2026-12-14
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Speech, Quantization, Decoding, Memory and caching]
models: [Qwen3-ASR-1.7B, Qwen3-ASR-1.7B-8bit]
hardware: M6 32 GB
sources:
  - https://github.com/luokelabs/roundtable-demo
  - https://huggingface.co/luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE
  - https://github.com/luokelabs/luoke-bench
  - https://huggingface.co/Qwen/Qwen3-ASR-1.7B
  - https://huggingface.co/mlx-community/Qwen3-ASR-1.7B-8bit
  - https://github.com/Anemll/anemll-forge
  - https://github.com/Blaizzy/mlx-audio
  - https://developer.apple.com/documentation/coreai
supersedes: []
datasets: [luoke-bench-voice-300, luoke-bench-voice-features-40, luoke-bench-voice-21]
cover: ../../../assets/LN-0008/cover.svg
lang: en
summary: "We moved Qwen3-ASR-1.7B end-to-end onto the Apple Neural Engine (ANE) across Mac (M6 32 GB) and iPhone 17 Pro Max (A19 Pro 12 GB). Pairing a Core ML audio encoder with a host-owned-KV Core AI decoder, 4-bit mixed-precision quantization, and cross-draft reuse makes streaming dictation on Mac ~1.8x faster with 56%–63% lower energy and ~2.1 GB memory at matched accuracy; on iPhone, ANE delivers 75 ms time-to-first-token, ~41% lower energy than MLX GPU, and is the only backend that keeps transcribing when the screen locks."
---

> This is a research release from Luoke Labs evaluating end-to-end execution of Qwen3-ASR-1.7B on the Apple Neural Engine (ANE) across Mac and iPhone. The prototype reported here is an experimental measurement and has not yet been integrated into our shipping on-device inference engine. The shared macOS and iOS Swift Core AI + Core ML inference implementation is available at [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo), and pre-converted ANE weights are on [Hugging Face](https://huggingface.co/luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE).

## Conclusions

- **Faster than GPU on Mac (M6 32 GB), with less than half the energy and zero GPU contention**: Switching the text decoder from Core ML to **Core AI (host-owned KV)** and layering previous-draft speculative verification with cross-draft prefix reuse cuts median streaming final latency on 150 real AISHELL utterances from **146 ms to 79 ms (~1.8x faster)** on a quiet machine, while dropping whole-machine energy per dictation from **29.2 J to 10.8 J (63% less energy)** and from **210 J to 93 J (56% less energy)** on 24 s long utterances. Character accuracy across 300 real-speech items is **95.46%** vs **95.57%** on GPU (279/300 verbatim identical), with the GPU power rail near **0 W**.
- **Total memory compressed to ~2.1 GB with near-lossless 4-bit mixed precision**: Memory-mapping the embedding table, collapsing each decoder chunk to a single 64-row entry, and applying **per-8-row GPTQ 4-bit LUT with `down_proj` kept in INT8** cuts resident memory from ~3.8 GB to **~2.1 GB** (below MLX GPU 8-bit's 3.0–3.5 GB) at **95.35%** 300-item accuracy (within 0.11 percentage points of INT8), while verifying up to 63 draft tokens per call and holding final p90 at **131 ms**.
- **On iPhone 17 Pro Max (A19 Pro 12 GB), ANE is the only viable path for background dictation**: At matched bit-widths against MLX Swift GPU, ANE achieves **2.2x faster time-to-first-token (75 ms vs ≈165 ms)**, shorter per-recording latency (**378 ms vs ≈530 ms**), ~41% lower net energy (**≈3.0 J vs ≈5.1 J**), 1/8 the app CPU usage (**0.05 vs 0.40 cores**), and only 9%–10% slowdown over 3 minutes of sustained load at normal thermals (vs 28% throttling in 1.5 minutes on MLX). Decisively, in our **screen-locked background test** with silent audio keep-alive, ANE continued transcribing at 32–35 ms/step with 21/21 exact output, whereas MLX was terminated by iOS after ~15 seconds due to the OS ban on background GPU work.
- **Not every small model benefits from the ANE**: We also evaluated the **Qwen3.5-0.8B** typing model (reranking and short 1–8 token next-word prediction for our on-device input method). Fixed ANE invocation overhead erased its power edge, making it **~3x slower** than GPU on M6 (rerank 17 ms vs 6 ms, predict 99 ms vs 30 ms). We do not recommend moving it to ANE.

## Data

Full summary metrics are available in [benchmarks.csv](../../../data/LN-0008/benchmarks.csv). Below we present the Mac framework turnaround, quiet-machine real-speech speed and energy, memory compression and 4-bit mixed precision, and the three-way iPhone 17 Pro Max evaluation.

### 1. Mac (M6 32 GB): Turning Core ML Behind GPU into Core AI Ahead of GPU

Profiling our MLX GPU voice pipeline showed that the audio encoder takes only ~10% of total latency (47–54 ms), while 70%–80% goes to text decoding (13.3 ms/token). Moving only the encoder to ANE saves little; the full encoder-plus-decoder chain must run on ANE.

Our first ANE decoder used Core ML (`MLState`). Because ANE cannot perform dynamic-index in-place KV updates, rewriting the entire KV buffer via one-hot masks placed all ops on ANE but slowed decode to **21.5 ms/token** (and **63 ms/token** at KV capacity 2048). Switching to **Core AI with host-owned KV** following [ANEMLL Forge](https://github.com/Anemll/anemll-forge) (where ANE only reads KV history and emits newly computed rows) matched GPU decode speed (**13.5 ms/token**), kept KV 2048 at **16.4 ms/token**, and verified 8 draft tokens in **14.3 ms** (vs 16.9 ms on GPU).

| Decode & Transcription Setup (M6, 5 Synthetic Clips) | Decode 1 tok (ms) | Verify 8 tok (ms) | KV 2048 Decode (ms) | Per Transcription (ms) | Whole Power (W) | Energy / Call (J) |
|---|---:|---:|---:|---:|---:|---:|
| GPU MLX (baseline, no draft) | 13.3 | — | — | 492 | 22.6 | 11.1 |
| GPU MLX + previous draft | 13.3 | 16.9 | — | 218 | 30.4 | 6.6 |
| ANE (Core ML LUT8, no draft) | 21.5 | — | 63.0 | 706 | 15.0 | 10.6 |
| ANE (Core ML LUT8) + draft | 21.5 | — | 63.0 | 405 | 14.8 | 6.0 |
| ANE (Core AI INT8, no draft) | 13.5 | — | 16.4 | 445 | 18.0 | 8.0 |
| **ANE (Core AI INT8) + draft** | **13.5** | **14.3** | **16.4** | **168** | **18.4** | **3.1** |

This experiment also exposed a zero-hardware-cost optimization: **previous-draft speculative verification**. Because streaming dictation resends the accumulated audio every second, feeding the previous partial transcript as draft tokens verifies multiple tokens in one forward pass. On GPU alone this halves latency (492 → 218 ms) and cuts energy by 40%; on Core AI ANE it reaches **168 ms / 3.1 J**, matching GPU token-for-token across 239/239 consecutive power-loop runs.

### 2. Mac (M6 32 GB): 300-Item Real Speech, Cross-Draft Reuse, and Whole-Machine Energy

Connecting the masked 8 s-window Core ML audio encoder directly to the Core AI decoder (zero MLX involvement), we evaluated 300 real-speech items (AISHELL 150 + Common Voice 100 + ASCEND Mandarin-English code-switching 50, mean 5.3 s) plus 40 feature items (hotwords, context, short words, silence):

- **Matched character accuracy**: ANE achieved **95.46%** overall (AISHELL 98.77%, CV 92.38%, ASCEND 92.33%) vs **95.57%** on GPU (98.86% / 92.64% / 92.20%) — a 0.11-point delta, with **279/300** outputs verbatim identical.
- **Feature parity**: Across 40 items (64 runs), 60/64 matched GPU verbatim: hotword hit rate **12/16** (GPU 13/16), context **8/8**, short words **7/7**. All 6 silence/leakage edge cases failed identically on both backends (and are blocked by the engine's silence gate), confirming model rather than ANE behavior.
- **Lossless cross-draft reuse**: Completed 8 s encoder windows reuse cached outputs when mel features are bit-identical, and unchanged prompt prefixes (system prompt, context, completed audio windows) skip prefill by reusing host KV rows. Outputs stayed 100% verbatim identical (150/150 AISHELL, 20/20 long utterances), cutting long-utterance encoder time from 41 ms to **19 ms** and final p50 / p90 from 241 / 536 ms to **155 / 365 ms** in paired relative runs.

![Mac M6 real-speech streaming latency and energy per dictation](../../../assets/LN-0008/fig1-mac-latency-energy-en.svg)

Re-measured on a completely quiet machine (2.0 W idle) with 1 s streaming drafts and final pass (both backends using draft verification; ANE adding cross-draft reuse):

| Quiet-Machine Real-Speech Streaming (M6 32 GB) | GPU (MLX + draft) | **ANE (Core AI INT8 + draft + reuse)** | ANE vs GPU |
|---|---:|---:|---|
| AISHELL 150 items (5.1 s avg) final p50 / p90 (ms) | 146 / 193 | **79 / 107** | 1.85x faster |
| AISHELL draft p50 / p90 (ms) | 162 / 220 | **90 / 133** | 1.80x faster |
| Mean whole-machine power (W) | 32.0 | **20.6** | −36% |
| GPU rail / CPU rail power (W) | 6.3 / 1.2 | **0.2 / 5.8** | GPU freed |
| Compute time per short dictation (s) | 0.91 | **0.52** | −43% |
| Energy per short dictation (total / net, J) | 29.2 / 27.4 | **10.8 / 9.7** | **63% less energy** |
| ~24 s long utterances (20 items) final p50 / p90 (ms) | 295 / 479 | **173 / 484** | 1.71x median |
| Energy per long dictation (total / net, J) | 210 / 198 | **93 / 85** | **56% less energy** |
| Character accuracy (AISHELL / long, %) | 98.86 / 98.94 | **98.77 / 98.86** | Tied |

> Correction note: An earlier 300-item run suffered background GPU contention, inflating GPU latency (332 vs 118 ms, making ANE look ~2.6x faster). Re-running on an idle machine established the true speedup as **~1.8x**, reflected in the table above. The 5.8 W CPU rail on Mac ANE comes mainly from the Python driver; moving to Swift should lower it further (consistent with 0.05 CPU cores on iPhone below).

### 3. Memory Compression (3.8 → 2.1 GB) and 4-bit Mixed Precision

Our initial ANE pipeline used ~**3.8 GB** total (0.9 GB process + ~2.9 GB wired ANE programs), slightly above MLX GPU (3.0–3.5 GB). Component-by-component profiling let us cut total memory by 45% in two stages:

1. **Structural compression (3.8 → 2.7 GB, lossless)**: Memory-mapping the 151,936-vocab fp16 embedding table dropped its resident cost from **0.59 GB to ≈0 GB**. Measuring Core AI entry memory revealed that `v1 + v8 + p64` entries do not fully share resident memory (518 MB vs 346 MB for `p64` alone). Consolidating each decoder chunk into a **single 64-row entry** reduced the 4 chunks from 2.07 GB to **1.42 GB** while raising the speculative draft horizon to 63 tokens, cutting final p50 from 118 ms to **68 ms**. Quantizing the audio encoder to 8-bit LUT cost 1.1 points on Common Voice and k-means failed to finish in 3.5 hours, so the encoder stays FP16 (0.69 GB).
2. **4-bit GPTQ and mixed precision (2.7 → 2.1 GB)**: Uncalibrated 4-bit LUT collapsed completely (0.2% top-1 parity on 48 held-out sentences). Per-8-row GPTQ calibrated on 128 synthetic Chinese utterances restored usability, but all-4-bit lost ~3 points on Mandarin-English code-switching (ASCEND) and raised final p90 to 239 ms from extra draft rejections. Keeping only `down_proj` (which receives Qwen3's massive activations) in INT8 recovered both accuracy and tail latency:

![Memory compression path and 4-bit mixed-precision trade-off](../../../assets/LN-0008/fig2-quant-memory-en.svg)

| Decoder Config (M6, 300 Real Items, FP16 Encoder) | Chunk File (MB) | Total Memory (GB) | AISHELL (%) | CV (%) | ASCEND (%) | 300-Item Total (%) | Final p50 / p90 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| INT8 initial (3 entries + RAM embed) | 336 | 3.8 | 98.77 | 92.38 | 92.33 | 95.46 | — |
| INT8 single entry + mmap embed | 336 | 2.7 | 98.77 | 92.45 | 92.20 | 95.46 | 68 / 144 |
| All 4-bit (group 8 GPTQ, ZH calib) | 168 | 1.9 | 98.22 | 91.87 | 89.39 | 94.52 | 67 / 239 |
| **4-bit + `down_proj` INT8 (ZH calib, recommended)** | **221** | **2.1** | **98.82** | **92.38** | **91.56** | **95.35** | **70 / 131** |
| 4-bit + `down_proj` INT8 (mixed calib) | 221 | 2.1 | 98.63 | 91.61 | 91.94 | 95.07 | 62 / 120 |

> Note: In the "INT8 single entry + mmap embed" row, 68 / 144 ms and AISHELL / ASCEND come from the full 300-item run with LUT8 encoder (95.07% overall), combined with CV 92.45% from reverting the encoder to FP16 (99/100 verbatim match); the clean INT8 baseline is row 1. Mixed-language synthetic calibration boosted simulated parity on synthetic code-switched held-out data (74.8% → 97.3%) but did not transfer to real recordings, so we standardize on Chinese-calibrated **4-bit + `down_proj` INT8**.

### 4. iPhone 17 Pro Max: Swift Port, Three-Way Comparison, and Screen-Lock Verdict

We ported the recommended **4-bit + `down_proj` INT8** pipeline to native Swift (first verified on M6 CLI at 21/21 token-for-token parity with Python, 23.1 ms/step) and built a minimal iOS test app (~2.1 GB bundled, personal signing without extended-memory entitlement, default iOS per-app cap ~3.4 GB) on **iPhone 17 Pro Max (A19 Pro 12 GB, iOS 27.2.1)**.

For a fair GPU comparison, we also implemented a Swift MLX Qwen3 decoder at matched bit-widths (4-bit group 64 linear layers + 8-bit `down_proj`) and measured all three backends cold on battery at fixed 59% brightness using on-device Power Profiler (21 balanced real-speech clips, no draft):

![iPhone 17 Pro Max three-way comparison: latency, energy, thermals, and screen-lock test](../../../assets/LN-0008/fig3-iphone-comparison-en.svg)

| Metric (iPhone 17 Pro Max, 21 Clips, No Draft, Median) | **ANE (Core AI)** | GPU (MLX Swift) | GPU (Core AI) |
|---|---:|---:|---:|
| ① Encoder (per 8 s window, ms) | **20** | 30 | 57 |
| ② Prefill (ms) | **54** | 134 | 435 |
| ③ **Time to first token (TTFT, ms)** | **75** | 165 | 490 |
| ④ Decode speed (tok/s) | 32 | **36** | 3.7 |
| Total per recording (no draft, ms) | **378** | 530 | 3,200 |
| Decode step under sustained load (ms) | 33 → 36 (3 min) | 27 → 35 (1.5 min) | 328 → 359 (1.5 min) |
| App memory (GB) | 1.8 | **1.6** | 2.8 |
| App CPU usage (cores) | **0.05** | 0.40 | 0.45 |
| Whole-phone sustained / idle power (W) | 6.7 / 0.8 | 9.0 / 0.5 | 5.8 / 0.6 |
| **Net energy per recording (minus idle, J)** | **3.0** | 5.1 | 26.0 |
| Warm decoder load (s) | **0.36** | 0.96 | 15.0 |
| Token-for-token match with Mac (clips) | **21 / 21** | 9 / 21 | 19 / 21 |
| 21-clip accuracy (Mac, 365 chars, %) | 95.3 | 95.6 | — |
| **Screen locked / background (silent audio keep-alive)** | **Keeps running (21/21 exact)** | **Terminated after ~15 s** | **Terminated (inferred)** |

Four findings stand out on iPhone:
1. **ANE wins front-end speed, energy, and sustained thermals**: Faster encoder and prefill make TTFT 2.2x faster than MLX. MLX decodes 13% faster cold (36 vs 32 tok/s), but draws 2.3 W more power and throttles 28% within 1.5 minutes (27 → 35 ms/step), falling to ANE's speed; ANE slows only 9%–10% across 3 full minutes from cold with normal thermals (starting already heated to `serious` from a prior GPU run caused ANE to throttle ~45% after 55 s).
2. **Screen-locked execution is decisive**: iOS forbids all apps from submitting GPU work from the background. With silent audio keep-alive active and the screen locked, MLX was terminated on its first background GPU submission (~15 s), while **ANE ran continuously for 1.5 minutes at 32–35 ms/step with 21/21 exact results**. Because iOS custom keyboard extensions are capped at tens of MB and cannot access the microphone, on-device voice models must run in the main app with background audio and pass text via an App Group — making **ANE the only workable backend on iPhone**.
3. **Core AI targeted at GPU is unusable**: Running the same 4-bit LUT package on MPSGraph GPU dropped decode to 3.7 tok/s (~10x slower) and inflated memory to 2.8 GB (only 0.5 GB headroom), likely due to dequantizing LUT weights to fp16 before execution.
4. **Cross-device scaling**: Identical Swift code and models run ~1.4x slower per step on iPhone 17 Pro Max (33.2 ms/step, 31.4 s first compile) than on M6 Mac mini (23.1 ms/step, 56.7 s first compile), with warm reload taking just **0.36 s**.

## Method

![End-to-end Qwen3-ASR-1.7B ANE architecture across Mac and iPhone](../../../assets/LN-0008/fig4-architecture-en.svg)

### Architecture Rewrites and Seven ANE Pitfalls Resolved

Qwen3-ASR-1.7B pairs a 24-layer 8 s-window bidirectional audio encoder (d=1024, 13 audio tokens/s) with a 28-layer Qwen3 text decoder (d=2048, 16 Q / 8 KV heads, 151,936 tied vocabulary). Getting the full pipeline accurate and fast on ANE required resolving seven low-level issues:

1. **ANE GELU inaccuracy (20% → 2.1% encoder error)**: Layer bisection showed convolutions had only 0.04% error on ANE, while native erf/tanh GELU introduced 4.4% per-op error that compounded to 20%. Rewriting GELU as `x * sigmoid(1.5957691 * (x + 0.044715 * x^3))` dropped error to 2.1% (matching CPU FP16) with 8/8 verbatim transcript match.
2. **Qwen3 massive activations and INT8 overflow**: From layer 2 onward, residual activations reach ~10,752, overflowing ANE FP16 squares in RMSNorm and INT8 matmuls to `inf`. Scaling RMSNorm inputs by `max|x|` and scaling `down_proj` inputs by `/128` (and outputs by `*128`) eliminated overflow at zero speed cost.
3. **Host-owned KV instead of full-KV rewrite**: Core AI chunks use `(1, D, 1, T)` 1×1 convs, read KV history `[8, 512, 128]`, and output only the `T` newly computed rows for zero-copy `IOSurface` host insertion — cutting KV 2048 decode from 63 ms (Core ML) to 16.4 ms.
4. **Per-program ANE size limit**: Packing 14 layers (~1.06 GB program) failed with `no procedureInfo entry` (near ~1.1 GB risks kernel panic). Splitting into **4 chunks × 7 layers** (~0.53 GB each) plus a 4-part LM head resolved it cleanly.
5. **Single 64-row entry**: Because Core AI multi-entry models do not fully share resident memory, consolidating to one `p64` entry handles prefill, decode, and up to 63-token draft verification, saving 0.65 GB and cutting calls per request from 4.98 to 4.06.
6. **Per-8-row GPTQ 4-bit + sensitive-layer protection**: Calibrating Hessians on 128 synthetic Chinese utterances outside the benchmark, injecting exact per-8-row 4-bit LUTs via Core AI `UNIQUE` mode, and preserving `down_proj` in per-channel INT8 balanced size and accuracy.
7. **Core AI `nilError` cache eviction**: Free disk below ~15 GB, switching Python binaries, or reinstalling an iOS app can invalidate compiled caches and trigger `nilError`. Catching load failure in Swift, clearing `coreai-cache`, and retrying compile resolves it automatically.

### Software Stack and Measurement Protocol

- **Hardware & OS**: Mac mini (M6 32 GB, macOS 27.0.1, ~2.0 W idle); iPhone 17 Pro Max (A19 Pro 12 GB, iOS 27.2.1, unplugged on battery, fixed 59% screen brightness).
- **Software**: `coreai-torch` 0.4.2, `coremltools` 9.0, `mlx` 0.32.4, `mlx-audio` 0.5.7, and the Swift bridge from [ANEMLL Forge](https://github.com/Anemll/anemll-forge) (`703131e`); native Swift Core AI / Core ML and MLX Swift on iPhone.
- **Benchmarks & scoring**: 300 real-speech items and 40 feature items from [luokelabs/luoke-bench](https://github.com/luokelabs/luoke-bench), scored with its `score_text` (punctuation stripped, lenient numeral matching) aggregated by total character errors over total characters (AISHELL 2,196 + CV 1,562 + ASCEND 782). Streaming sends 1 s chunks sequentially for drafts followed by a final pass; long utterances concatenate same-speaker AISHELL clips with 0.3 s silence to 20–28 s (20 items).
- **Power methodology**: On Mac, SMC `PSTR` (whole-machine) and `PP1b`/`PP0b` rails sampled every 200 ms; energy per dictation = mean power × total batch compute time ÷ item count (net figures subtract 2.0 W idle). On iPhone, because USB charging zeros `xctrace` power, Wi-Fi `xctrace` reports offline, and iOS hides live battery current from apps, we recorded whole-device battery drain (%/hour) using iOS Developer **Power Profiler**, converted to watts at ~19 Wh nominal capacity, and subtracted bright-screen idle baseline (±10%–20% absolute tolerance; reliable relative comparison).

## Reproduce

Both the shared macOS and iOS **Swift runtime implementation** (Core ML encoder, Core AI host-owned-KV decoder, and draft-verification loop) and the **pre-converted ANE weights** (`e17m.mlmodelc` + `cai_q4m` + `embed.f16`, ~2.1 GB) are published and ready to download without re-running GPTQ from scratch:

1. **Download pre-converted weights & reference implementation**:
   - Pre-converted ANE weights: [luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE) (Apache 2.0)
   - Mac & iPhone Swift ANE runtime reference: [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo) (`CoreAIRun.swift`, `QwenASR.swift`, and streaming draft-verification pipeline)
   - Upstream models: [Qwen/Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B), [mlx-community/Qwen3-ASR-1.7B-8bit](https://huggingface.co/mlx-community/Qwen3-ASR-1.7B-8bit)

```bash
hf download luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE --local-dir Models/asr
```
   - Voice benchmark & scorer: [luokelabs/luoke-bench](https://github.com/luokelabs/luoke-bench)
   - Core AI conversion & Swift bridge reference: [Anemll/anemll-forge](https://github.com/Anemll/anemll-forge) (`703131e`)
2. **Core ML audio encoder**: Export the 24-layer encoder as a fixed 8 s window (`mel [1, 128, 800]` + valid-frame mask `km [1, 1, 1, 104]` → `emb [1, 104, 2048]`) in FP16 `.mlpackage`, replacing GELU with `x * sigmoid(1.5957691 * (x + 0.044715 * x^3))`.
3. **Core AI decoder (`4-bit + down_proj INT8`)**:
   - Accumulate per-layer Hessians via teacher-forced FP32 forward passes on out-of-benchmark synthetic speech (128 utterances) and run per-8-row 4-bit GPTQ on all linear layers except `down_proj` plus the 4-part LM head.
   - Split into 4 chunks × 7 layers with `(1, 2048, 1, 64)` single `p64` entry, host-owned KV `[8, 512, 128]`, static `/128`–`*128` scaling on `down_proj` kept in per-channel INT8.
   - Store the 151,936 × 2048 FP16 embedding table as raw binary and load via `mmap`.
4. **iPhone on-device & power reproduction**: Requires an A17 Pro or newer iPhone running iOS 27 and Xcode 27. To measure battery power accurately, unplug USB, fix display brightness, and record locally via Settings → Developer → Performance Trace (Power Profiler) before exporting the trace for phase-aligned integration.

## Limitations

1. **Single-device coverage**: Measurements cover one M6 Mac mini (32 GB) and one iPhone 17 Pro Max (A19 Pro 12 GB). ANE/GPU bandwidth ratios and compiler behavior differ across Apple silicon generations and cannot be extrapolated linearly.
2. **Mac power not yet re-measured on 4-bit + Swift**: Quiet-machine Mac power (10.8 J / 93 J) was measured on the **INT8 decoder with the Python driver**, not yet on the recommended **4-bit + `down_proj` INT8 + Swift** stack. Additionally, a brief ~4 W GPU background spike appeared near the end of the ANE long-utterance power run, so 93 J may be slightly overstated.
3. **iPhone draft reuse and locked-screen power untested**: The 21-clip three-way iPhone comparison ran without draft reuse (378 ms median); adding cross-draft reuse is estimated to reach 100–150 ms (unverified on-device). The screen-locked test confirmed uninterrupted speed and accuracy over 1.5 minutes, but locked-screen power draw and >10-minute background keep-alive stability remain untested.
4. **KV 2048 not yet merged into one package**: The recommended `4-bit + down_proj INT8` build currently loads KV 512 (sufficient for all 300 benchmark clips and typical dictation); KV 2048 was verified for per-step speed (16.4 ms) but not yet merged into shared weights or regressed on long real prompts.
5. **iPhone power conversion and small accuracy sample**: Converting Power Profiler battery percentage drain at ~19 Wh carries an estimated 10%–20% absolute error (relative ordering across backends is reliable). The 21-clip MLX vs ANE accuracy check (365 characters) only verifies numerical correctness and is too small for fine-grained quality ranking.

## Changelog

- 2026-12-14: Initial release covering end-to-end Core AI ANE on Mac (M6 32 GB), memory compression and 4-bit mixed precision, plus iPhone 17 Pro Max (A19 Pro 12 GB) three-way benchmarks and screen-locked background testing.
