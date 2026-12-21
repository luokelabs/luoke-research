---
id: LN-0012
title: "On-Device Voice Transcription + Cleanup on iPhone: Full ANE vs. GPU"
subtitle: "Matched 4-bit Qwen3-ASR-1.7B + Qwen3.5-0.8B on iPhone 17 Pro Max: 0.28 s final lag, 5.62 W whole-device power, and 38% less energy per utterance."
date: 2026-12-21
updated: 2026-12-21
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Speech, Decoding, Memory and caching, Engine performance]
models: [Qwen3-ASR-1.7B, Qwen3.5-0.8B-Base]
hardware: M6 32 GB
sources:
  - https://github.com/luokelabs/roundtable-demo
  - https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone
  - https://huggingface.co/Qwen/Qwen3-ASR-1.7B
  - https://huggingface.co/Qwen/Qwen3.5-0.8B-Base
  - https://github.com/ml-explore/mlx-swift
  - https://github.com/Anemll/anemll-forge
  - https://developer.apple.com/documentation/coreai
supersedes: []
datasets: [luoke-voice-tidy-4]
cover: ../../../assets/LN-0012/cover.svg
lang: en
summary: "On an iPhone 17 Pro Max (A19 Pro 12 GB), we compare a matched 4-bit on-device pipeline—Qwen3-ASR-1.7B transcription followed by Qwen3.5-0.8B spoken-text cleanup—across Apple Neural Engine (ANE) and MLX Swift GPU with identical speculative draft verification and prefix caching. Unlike Mac mini (M6 32 GB), where GPU holds a ~10% edge, ANE wins every stage on iPhone: 0.8B Core AI tree-entry cleanup runs in 59–103 ms (~2× faster, 63% less energy). In live real-time streaming, moving both models onto ANE avoids the 'half-ANE power trap,' cutting whole-device power from 8.39 W to 5.62 W (−33%), net energy per utterance by 38% (40 J vs. 65 J), and post-speech finalization lag in half to 0.28 s."
---

> This is a research publication from Luoke Labs: following up on our [Qwen3-ASR-1.7B on Mac and iPhone ANE](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) study, we evaluate a **two-model on-device voice input pipeline (speech transcription + small-LLM transcript cleanup)** on an iPhone 17 Pro Max (A19 Pro 12 GB) against a Mac mini (M6 32 GB) baseline. Our Swift Core AI real-time speech inference reference lives in [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo).

## Conclusions

- **The Mac result flips completely on iPhone — ANE wins every stage**: On a Mac mini (M6 32 GB) at matched 4-bit precision, GPU runs the combined transcription-plus-cleanup pipeline about 10% faster. On an **iPhone 17 Pro Max (A19 Pro 12 GB)**, every metric reverses: `Qwen3.5-0.8B` cleanup on ANE stays right at **59–103 ms** (nearly identical to M6's 56–94 ms), whereas MLX Swift GPU slows nearly 2× from 66–96 ms on M6 down to **126–175 ms**. In isolated 60-second sustained power loops, ANE cuts net energy per item by **34%** for whole-utterance ASR (5.3 J vs. 8.1 J), **35%** for streaming ASR (12.8 J vs. 19.8 J), and **63%** for 0.8B cleanup (0.48 J vs. 1.31 J).
- **Go full ANE, or the "half-ANE trap" erases battery gains**: In real-time live streaming (refreshing transcription and cleanup roughly every 0.3 s while audio plays), placing only ASR on ANE while leaving 0.8B cleanup on GPU keeps waking the GPU rail, holding whole-device power at **7.08 W** and net energy at **~52 J/utterance**—virtually tied with full GPU in the same run (7.22 W, ~54 J). Moving 0.8B cleanup onto the Core AI tree-entry ANE runtime drops whole-device power by **33%** to **5.62 W** (vs. 8.39 W full GPU), cuts net energy per utterance by **38%** (**~40 J vs. ~65 J**), nearly halves energy per live refresh (**2.2 J vs. 4.2 J**), halves post-speech finalization lag (**0.28 s vs. 0.55 s**), and trims CPU usage to **0.09 cores** (vs. 0.35), with 24/24 exact accuracy on both sides.
- **Three practical engineering milestones validated on device**: First, all Core AI tree entries (`t2/t8/t12/t24/t32` and `p64` prefill) load and pass numerical parity against `t8` on A19 Pro (100% identical argmax, max absolute logit diff ≤ 0.0474), with warm cached load taking just **77.2 ms**. Second, we expose two benchmarking pitfalls—forcing ANE-specialized Core AI graphs onto GPU (creating a misleading 11× gap) and trusting `task_energy` (which omits ANE silicon power). Third, normalizing occasional full-width punctuation emitted during streaming prevents 4-bit LUT punctuation drift on ANE.

## Data

Full summary metrics are in [benchmarks.csv](../../../data/LN-0012/benchmarks.csv). Below we break down isolated latency, sustained whole-device energy, the three-stage real-time streaming progression, and memory/architecture details.

### 1. Isolated Latency: ANE Sweeps Every Stage on iPhone 17 Pro Max

To separate compute performance from UI refresh scheduling, we first benchmarked **ASR-1.7B transcription** and **Qwen3.5-0.8B cleanup** in isolation inside a dedicated iOS test harness. Quantization bit-widths are strictly matched: both ASR decoders use **4-bit weights + 8-bit `down_proj`** (ANE uses per-8-row LUT4 + per-channel INT8; GPU uses MLX group-64 4-bit + 8-bit `down_proj`), and both 0.8B models are **4-bit**. Both backends run identical speculative draft verification and cache reuse logic.

![Isolated latency on iPhone 17 Pro Max and cross-device flip vs. Mac M6](../../../assets/LN-0012/fig1-isolated-latency-en.svg)

| ASR-1.7B scenario (4 clips, 5-run median each) | ANE (e17m + cai_q4m) | GPU (e17m + MLX) | ANE advantage |
|---|---:|---:|---|
| Whole-utterance transcription (ms) | **520–761** | 569–823 | 8–14% faster |
| Streaming: final request, draft + reuse (ms) | **90–324** (mean 205) | 230–386 (mean 298) | 31% faster mean |
| Streaming: 1 s intermediate requests (ms) | **174–237** | 306–365 | ~40% faster |
| Streaming: cumulative sum of all requests (s) | **0.94–2.07** | 1.58–3.33 | ~38% faster |
| Streaming baseline: final, no draft/reuse (ms) | 567–825 | 648–942 | — |
| Audio encoder per 8 s window (ms) | **20** | 30–35 | ~33–43% faster |

Across the four 4.1–9.4 s English spoken utterances, draft verification plus prefix/window reuse cuts final-request decoder calls from 17–25 down to 2–10 while remaining **100% lossless** (every mode produces bit-identical tokens across 5 runs and matches non-streaming greedy output). ANE matches Mac ANE transcripts verbatim on 4/4 clips; GPU differs on minor punctuation in 2 clips.

Next, we measure **Qwen3.5-0.8B spoken-text cleanup** (removing self-corrections, fillers, and stutters, and formatting spoken numbers as digits). Both backends receive the exact same ANE transcripts as input across four ablation tiers:

| Qwen3.5-0.8B cleanup & combined latency (9-run median) | ANE (Core AI tree) | GPU (MLX Swift) | ANE advantage |
|---|---:|---:|---|
| Baseline: plain greedy, no cache (ms) | **214–269** | 292–322 | 16–27% faster |
| Transcript draft only (ms) | **171–217** | 281–316 | 31–40% faster |
| Prefix cache only (ms) | **101–156** | 121–191 | 17–19% faster |
| **Draft + prefix cache (ms)** | **59–103** | 126–175 | **1.7–2.5× faster** |
| Cached transcript-only prefill (ms) | **19** | 38–43 | 2.0–2.2× faster |
| Combined: streaming final ASR + cached-draft cleanup (ms) | **174–383** | 378–512 | 1.3–2.7× faster |

Two architectural factors explain why iPhone flips the Mac mini M6 result:
1. **Asymmetric mobile scaling**: On Mac mini (M6 32 GB), cached-draft 0.8B cleanup runs in 56–94 ms on ANE vs. 66–96 ms on GPU, letting desktop GPU's higher memory bandwidth win the combined pipeline by ~10%. On iPhone (A19 Pro 12 GB), ANE holds steady at **59–103 ms**, while mobile GPU drops to **126–175 ms** (nearly 2× slower).
2. **DeltaNet state rollback vs. single-call tree verification**: Qwen3.5-0.8B mixes 18 Gated DeltaNet linear-attention layers with 6 full-attention layers. Because DeltaNet's recurrent state cannot be trimmed after a rejected draft, MLX GPU must split each step into **two calls** (commit known tokens, snapshot state, run draft, then restore state). By contrast, our Core AI tree-entry graph (`t2/t8`) packs $K$ committed tokens plus $D$ exploratory draft tokens ($K + D \le 8$) into **one single ANE call**, committing only the first $K$ rows via attention/tree masks. Combined with prefix caching of the 386 fixed few-shot prompt tokens, per-utterance prefill drops to **19 ms** on ANE, reducing model calls from 10–16 to 5–10 with 4/4 exact match against plain greedy decoding.

### 2. Isolated Sustained Whole-Device Energy: Why ANE Cleanup Saves 63%

On iOS 27, in-app battery current queries return zero samples (`power_n = 0`), and kernel `task_energy` omits ANE silicon power (reporting 55 mJ vs. 777 mJ for whole-utterance ASR—an invalid comparison). Instead, we unplugged the unlocked, awake iPhone and recorded system-wide **Power Profiler** traces from a Mac via `xcrun xctrace` (`SystemPowerLevel` battery drain in `%/h`, converted to watts using the ~19 Wh battery capacity). Each workload looped continuously for 60 s, subtracting steady idle baselines (0.54 W in the ANE run, 0.81 W in the GPU run; the elevated post-load `idle0` window is excluded).

![Sustained 60-second whole-device net energy and throughput on iPhone 17 Pro Max](../../../assets/LN-0012/fig2-isolated-energy-en.svg)

| Sustained 60 s loop workload | ANE net power (gross) | ANE 60 s count / net energy | GPU net power (gross) | GPU 60 s count / net energy | ANE savings |
|---|---:|---|---:|---|---:|
| Whole-utterance ASR-1.7B | 8.65 W (9.19 W) | 100 items / **5.33 J** | 10.75 W (11.56 W) | 80 items / 8.13 J | **34%** |
| Streaming ASR-1.7B (all requests, draft + reuse) | 8.30 W (8.84 W) | 40 items / **12.77 J** | 7.83 W (8.64 W) | 24 items / 19.77 J | **35%** |
| 0.8B cleanup (draft + prefix cache) | 6.87 W (7.41 W) | 852 items / **0.48 J** | 7.67 W (8.48 W) | 356 items / 1.31 J | **63%** |

Notice that under continuous saturation, instantaneous whole-device draw is only moderately lower on ANE (7.4–9.2 W vs. 8.5–11.6 W). Most of ANE's energy advantage comes from **finishing much faster**: in 60 seconds, ANE cleans **852 utterances** vs. **356** on GPU (2.4× higher throughput), combining with lower active power to cut net energy per cleanup by **63%**.

### 3. End-to-End Real-Time Streaming: Three Stages and the "Half-ANE Trap"

To test real voice-input UX—audio fed at 1× real-time pace, refreshing raw transcription and cleaned text roughly every 0.3 s with monotonic anti-flicker rendering—we added a dedicated "Transcribe + Tidy" demo page and headless benchmark mode to our Roundtable iOS app (6 rounds × 4 clips = 24 utterances, 151.5 s total audio, muted to exclude speaker draw). Three progressive runs tell the full story:

![Three-stage end-to-end real-time streaming progression on iPhone 17 Pro Max](../../../assets/LN-0012/fig3-e2e-pipeline-en.svg)

| Real-time streaming config (24 clips, 151.5 s audio, all 24/24 exact) | ASR mean / p90 (ms) | Cleanup mean / p90 (ms) | Live refreshes | Post-speech lag (s) | Gross power (W) | Net energy / clip (J) | Net energy / refresh (J) | Memory steady / peak (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Unfair control: CoreAI-GPU ASR + MLX cleanup | 2411 / 4095 | 125 / 197 | 104 | 2.69 | 8.40 | 99.2 | 22.90 | 3.1 / 4.0 |
| Half-ANE: ANE ASR + MLX cleanup | 209 / 342 | 106 / 141 | 415 | 0.47 | 7.08 | 52.4 | 3.03 | 2.5 / 3.2 |
| Fair mixed control: MLX ASR + MLX cleanup (same trace) | 333 / 508 | 115 / 177 | 346 | 0.60 | 7.22 | 54.4 | 3.77 | 2.0 / 2.6 |
| **Full ANE: ANE ASR + ANE cleanup** | **201 / 348** | **64 / 88** | **434** | **0.28** | **5.62** | **40.0** | **2.21** | **2.4 / 2.6** |
| **Full GPU: MLX ASR + MLX cleanup (final trace)** | 305 / 459 | 112 / 162 | 369 | 0.55 | 8.39 | 64.8 | 4.21 | 2.0 / 2.5 |

Three clear takeaways emerge across these stages:

1. **Never benchmark GPU using an ANE-specialized graph (Stage 1 pitfall)**: Forcing the ANE-exported Core AI decoder (`cai_q4m`, 4-bit LUT + fixed `p64` layout + host KV) onto GPU via Core AI's GPU flag slowed each pass to **2,411 ms** (p90 4,095 ms), falling behind real time (301.5 s wall time for 151.5 s audio) and creating an illusory 11× gap. Swapping in the matched 4-bit native **MLX Swift decoder** brought GPU down to **305–333 ms**, exposing the true **1.5–1.6×** per-pass speed gap.
2. **The "half-ANE trap" cancels out battery savings (Stage 2)**: Putting ASR on ANE while keeping 0.8B cleanup on MLX GPU still wakes the GPU every ~0.3 s during continuous speech. Whole-device power hovered at **7.08 W** vs. **7.22 W** for full GPU in the same session, yielding nearly identical per-utterance net energy (**52.4 J vs. 54.4 J**) — ANE's benefit only appeared as 20% more live refreshes (415 vs. 346) and ~20% lower energy per refresh.
3. **Full ANE unlocks the real mobile efficiency win (Stage 3)**: Once `Qwen3.5-0.8B` moved onto the Core AI tree-entry ANE runtime, GPU inference stayed completely idle throughout streaming:
   - **33% lower whole-device power**: **5.62 W vs. 8.39 W** (both atop ~0.49–0.51 W idle baselines);
   - **38% less net energy per utterance**: **40.0 J vs. 64.8 J**;
   - **48% less net energy per live refresh**: **2.21 J vs. 4.21 J**, while delivering **18% more live UI updates** (434 vs. 369);
   - **2× faster post-speech finalization**: **0.28 s** (201 ms final ASR + 77 ms final cleanup) vs. **0.55 s** (386 ms + 164 ms);
   - **3.9× lower CPU overhead**: **0.09 CPU cores** (61% busy) vs. **0.35 CPU cores** (78% busy).

### 4. Memory Footprint and Full-ANE Dual-Model Architecture

![Dual-model full-ANE pipeline architecture and Core AI tree-entry workflow](../../../assets/LN-0012/fig4-architecture-en.svg)

| Memory scenario (App `phys_footprint`, GB) | ANE | GPU (MLX Swift) |
|---|---:|---:|
| Isolated: ASR-1.7B only (encoder + decoder) | 1.82 | 1.55–1.61 (peak 1.77) |
| Isolated: Qwen3.5-0.8B cleanup only | **0.52** | 3.20 (uncapped cache) |
| Isolated: both models loaded (256 MB MLX cache cap) | **1.90** (~0.20 idle) | 2.00–2.20 |
| End-to-end live streaming app (steady / peak) | 2.40 / 2.57 | **1.95 / 2.54** |

Two practical memory observations stand out:
- **Cap the MLX allocator explicitly**: Leaving MLX's cache uncapped during isolated 0.8B runs let footprint balloon to **3.20 GB**; setting a 256 MB cap (64 MB in the live app) kept dual-model GPU footprint tight at **1.95–2.20 GB**.
- **Full ANE uses ~0.4 GB more steady RAM, matching peak**: Steady footprint is **2.40 GB** on full ANE vs. **1.95 GB** on full GPU (peaks nearly identical at 2.57 vs. 2.54 GB), mainly because the Core AI ASR path retains a ~600 MB FP16 embedding table alongside compiled programs. With `increased-memory-limit` (~6.14 GB app ceiling), full ANE still keeps **3.74 GB** of headroom and drops to ~0.2 GB when idle.

## Method

- **Hardware & OS**: Primary phone is an **iPhone 17 Pro Max (A19 Pro 12 GB, iOS 27.3.0)**; cross-device desktop baseline is a **Mac mini (M6 32 GB)** at the same 4-bit quantization.
- **Models & matched quantization**:
  - **Qwen3-ASR-1.7B**: Core ML FP16 8 s-window audio encoder (`.all` on ANE, `.cpuAndGPU` on GPU) + 4-bit decoder with 8-bit `down_proj`. ANE runs a 4-chunk × 7-layer Core AI host-owned-KV decoder with a single `p64` entry and `v1/v64` head; GPU runs a custom `mlx-swift 0.32.3` decoder (4-bit group-64 + 8-bit `down_proj`, draft verify window `vmax = 64`).
  - **Qwen3.5-0.8B-Base**: ANE runs a 3-chunk × 8-layer Core AI tree-entry build (`lut4_c3p`: `t2/t8/t12/t24/t32` and `p64` prefill; runtime loads `t2/t8/p64` only, using an 8-partition head where `pm` locates the max partition before scanning logits so we avoid scanning all 248k vocab rows). GPU runs a hand-written MLX Swift implementation (18 Gated DeltaNet Metal kernel layers + 6 full-attention layers, 4-bit group-64, with explicit DeltaNet state snapshot/restore).
- **Test set & algorithms (`luoke-voice-tidy-4`)**: Four 24 kHz mono English WAV clips resampled to 16 kHz (4.72 s, 9.41 s, 7.04 s, 4.08 s) covering self-corrections, fillers, stutters, and spoken numbers.
  - **Isolated latency**: ASR issues one request per added second of audio (28 requests total; precomputed log-mel excluded from timing), taking medians over 5 runs per clip. 0.8B cleanup uses a 407-token few-shot prompt (386 fixed prefix tokens cached; drafts proposed by 3→2→1 suffix match into the raw transcript), taking medians over 9 runs per clip.
  - **Tree-entry numerical parity**: All entries (`t2/t8/t12/t24/t32/p64`) loaded on iPhone and cross-checked against `t8` across multi-branch trees (2/12/24/32 rows), 22-step commit chains, and `p64` prefill — 100% argmax match, max absolute logit diff 0.0474.
  - **Real-time E2E streaming**: Audio is fed at 1× real time, triggering incremental transcription (~0.3 s cadence, with previous-result draft verification and no cross-pass prompt prefix reuse on either backend) immediately followed by cleanup, using monotonic anti-flicker UI updates. Each run loops 6 rounds × 4 clips (24 utterances, 151.5 s audio), muted to exclude speaker power.
  - **Punctuation drift fix**: Live streaming occasionally emitted full-width punctuation (`，`, `。`) inside English transcripts, which shifted 4-bit LUT argmax on ANE (turning clip 3's trailing `?` into `.` and keeping clip 2's leading `Um,`). Adjusting one few-shot spoken question example to end with a period (while keeping `?` in its clean target) and normalizing full-width punctuation to ASCII when no CJK is present restored 24/24 exact accuracy on both ANE and GPU.
- **Whole-device power**: Unplugged, unlocked, screen kept awake; Mac triggers `xcrun xctrace record --instrument "Power Profiler"` to capture 1 Hz `SystemPowerLevel` (`%/h`), multiplied by 19 Wh / 100 for watts, aligned to phone wall-clock timestamps via `toc` `start-date` while skipping the first 3 s ramp of each window. Net energy per item = `(P_work − P_idle) × seconds / count`.

## Reproduce

1. **Requirements**: An iPhone with A17 Pro or newer running iOS 27, Xcode 27 (with Metal Toolchain), and `mlx-swift 0.32.3`.
2. **Code & upstream weights**:
   - Swift Core AI real-time speech driver reference: [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)
   - Upstream models: [Qwen/Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B), [Qwen/Qwen3.5-0.8B-Base](https://huggingface.co/Qwen/Qwen3.5-0.8B-Base)
   - Core AI graph builder & Swift bridge reference: [Anemll/anemll-forge](https://github.com/Anemll/anemll-forge)
3. **Export & quantize both models**:
   - Export `Qwen3-ASR-1.7B` following our [previous recipe](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) (Core ML 8 s encoder with sigmoid-approximated GELU + Core AI 4×7-layer host-KV 4-bit mixed-precision decoder); export a matched 4-bit g64 + 8-bit `down_proj` MLX safetensors decoder for the GPU control.
   - Export `Qwen3.5-0.8B-Base` as a 3×8-layer Core AI tree-entry build (avoiding `T=1` and `T=16`, which fail ANE compilation; load only `t2/t8/p64` at runtime); export 4-bit g64 MLX weights for GPU with DeltaNet state snapshot/restore and an explicit MLX cache limit (64–256 MB).
4. **On-device parity & unplugged power trace**:
   - Install over USB and run one warm-up launch so Core ML / Core AI compiled caches settle on disk (avoiding the ~88 s first-time compile inside timed power windows).
   - Unplug USB, keep the phone unlocked and awake, and start recording from Mac:
     ```bash
     xcrun xctrace record --instrument "Power Profiler" --device <UDID> --all-processes --time-limit 900s --output power.trace
     ```
   - Launch benchmarks via `xcrun devicectl device process launch --console` printing ISO wall-clock timestamps around every window (exit the process on completion so `--console` returns cleanly), then export `SystemPowerLevel` to compute steady idle baselines and net joules.

## Limitations

1. **Small English-only test set**: Measurements rely on four 4.1–9.4 s English clips (25.25 s per round; 24 runs over 6 rounds) chosen to isolate four cleanup behaviors and measure hardware efficiency. They do **not** establish broad accuracy on Chinese, code-switching, or long (>15 s) utterances.
2. **Single device & non-cold-soaked thermals**: All phone numbers come from a single iPhone 17 Pro Max (A19 Pro 12 GB) without cold-soaking or locked display brightness. While the final full-ANE vs. full-GPU runs were recorded back-to-back with matching idle floors (0.49 W vs. 0.51 W), other Apple chips (A17 Pro / A18 Pro) may exhibit different ANE-to-GPU ratios.
3. **~10%–20% absolute power estimation uncertainty**: Power Profiler logs battery drain rate (`%/h`), converted via an approximate 19 Wh capacity. Absolute watt/joule numbers carry ~10%–20% estimation error, though relative within-trace comparisons (34%–63% savings) are reliable; each power trace was recorded once.
4. **Minor harness differences between isolated and E2E runs**: Isolated 0.8B latency used the original `prompt_v3` (and the GPU isolated latency run lacked the 256 MB MLX cache cap later added for the power/memory run). The final full-ANE E2E run added full-width punctuation normalization and the single few-shot question tweak, and did not reuse ASR prompt prefixes across streaming passes (identical for both ANE and GPU within that run).
5. **Lock-screen background & >10 min thermal endurance not re-tested**: Our [previous article](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) already verified that only ANE continues transcribing after iOS screen lock (GPU is killed within ~15 s); we did not separately log screen-off power or 10+ minute thermal endurance for the combined two-model full-ANE pipeline.

## Changelog

- 2026-12-21: First version covering matched 4-bit Qwen3-ASR-1.7B + Qwen3.5-0.8B isolated latency, 60-second sustained whole-device energy, and three-stage real-time streaming benchmarks on iPhone 17 Pro Max (A19 Pro 12 GB).
