---
id: LN-0020
title: "Nemotron 3 Diarization on Apple Silicon: ANE vs. GPU"
subtitle: "M6 & iPhone 17 Pro Max: ANE cuts energy 50–76%, runs 20–40% faster at 1x speech, stays within 0.5 pp on 4 AMI meetings, and uses 105 MB phone RAM"
date: 2026-12-25
updated: 2026-12-25
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Speech, Quantization, Runtime, Memory and caching]
models:
  - Nemotron-3-Diarization
  - Nemotron-3-Diarization-CoreAI-ANE
hardware: M6 32 GB
sources:
  - https://github.com/luokelabs/roundtable-demo
  - https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE
  - https://huggingface.co/nvidia/Nemotron-3-Diarization
  - https://huggingface.co/FluidInference/nemotron-3-diarization-coreml
  - https://github.com/FluidInference/FluidAudio
  - https://groups.inf.ed.ac.uk/ami/corpus/
  - https://developer.apple.com/documentation/coreai
supersedes: []
datasets: [ami-test-4]
cover: ../../../assets/LN-0020/cover.svg
ogLine: "ANE vs GPU: 50–76% less energy · 20–40% faster at 1x · +0.5 pp AMI DER · 105 MB phone RAM"
ogDescription: "Head-to-head ANE vs. GPU benchmarks of Nemotron 3 Diarization on M6, M3 Pro, and iPhone 17 Pro Max: 50–76% lower energy per step, 20–40% faster at 1x real time, within 0.5 pp DER on 4 AMI meetings."
lang: en
summary: "We rebuilt NVIDIA Nemotron 3 Diarization into a unified 100 MB Core AI int8 model for Mac and iPhone and benchmarked ANE against GPU using the exact same model file and Swift code on M6 32 GB, M3 Pro 36 GB, and iPhone 17 Pro Max (A19 Pro 12 GB). ANE wins across both desktop and mobile: per-step net energy drops 50% on M6 (148 vs. 294 mJ, with the GPU rail idle at 0.00 W) and 76% on iPhone (about 57 vs. 240 mJ, roughly one-quarter of GPU). While ANE and GPU tie under 10x continuous load, at 1x real-time speech the GPU clocks down between sparse bursts and slows sharply, making ANE 40% faster on M6 (12.4 vs. 20.6 ms) and 20% faster on iPhone (30.1 vs. 37.7 ms). Same-file decision agreement is 99.8–99.99%, and on 4 real AMI meetings (92 minutes) Core AI int8 on ANE lands within 0.5 percentage points of unquantized fp16 on GPU (31.1% vs. 30.6%). Standalone iPhone execution holds steady at 105 MB net RAM over 10 minutes with zero growth, and stateless 0.64 s previews cut live speaker lights from ~3 s to 1.18 s with zero flicker."
---

> Research release from Luoke Labs: head-to-head **ANE vs. GPU** evaluation of streaming speaker diarization ([NVIDIA Nemotron 3 Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization), rebuilt from [FluidInference's Core ML weights](https://huggingface.co/FluidInference/nemotron-3-diarization-coreml)) across Mac and iPhone, covering per-step energy, 1x vs. 10x latency, real-meeting AMI quality, standalone phone memory, and live app deployment. Swift code and export scripts are merged in [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo), and the cross-platform Core AI int8 model is on [Hugging Face](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE).

## Conclusions

- **ANE uses 50% less energy on M6 and 76% less on iPhone (roughly 1/4 of GPU) while leaving the GPU completely idle**: Running the exact same 100 MB Core AI int8 file and Swift pipeline (mel features + previews) with only the compute unit switched, 10x real-time energy measurements show ANE uses **148 mJ/step** vs. **294 mJ/step** on **M6 32 GB** (**2.88 W** vs. 5.73 W extra whole-machine power, with the GPU rail `PP1b` at **0.00 W**), and **~57 mJ/step** vs. **~240 mJ/step** on **iPhone 17 Pro Max** (at 1x real-time speech, ANE extra power is too small to measure vs. +0.25 W on GPU).
- **At real-time 1x speech, ANE is also 20%–40% faster on both Mac and iPhone**: Under heavy 10x continuous load (19.5 steps/s), the GPU stays clocked up and roughly ties ANE (12.2 vs. 12.6 ms on M6; 27.9 vs. 27.2 ms on iPhone). At realistic **1x real-time speech** (1.93 steps/s), sparse bursts let the GPU clock down while ANE stays flat: **ANE is 40% faster on M6 (12.4 vs. 20.6 ms)** and **20% faster on iPhone (30.1 vs. 37.7 ms)**; on M3 Pro 36 GB (Core ML W8A8), ANE similarly beats GPU by **43%** (14.7 vs. 25.7 ms).
- **Quality holds within 0.5 pp on 4 real AMI meetings, phone RAM stays at 105 MB, and live previews hit 1.18 s with zero flicker**: Same-file ANE vs. GPU decision agreement reaches **99.83%–99.99%**. Across 4 real AMI meetings (92 minutes), Core AI int8 on ANE scores **31.1%** weighted DER vs. **30.6%** for unquantized fp16 on GPU (+0.5 pp, with an important caveat for quiet speakers detailed below). Standalone iPhone execution takes **105 MB** net RAM (97.7 MB ANE) with zero growth over 10 continuous minutes, and stateless 0.64 s previews plus three anti-flicker UI rules cut live seat lights from ~3 s to **1.18 s** with zero flicker.

## Data

Aggregated numbers are in [benchmarks.csv](../../../data/LN-0020/benchmarks.csv). Below we present the head-to-head ANE vs. GPU energy and speed comparison, 4-meeting AMI and synthetic quality checks, Core ML vs. Core AI memory and compile comparisons, and live Roundtable concurrency results.

### 1. Head-to-head ANE vs. GPU on M6 and iPhone 17 Pro Max (energy, power rails, 1x vs. 10x speed)

![ANE vs. GPU per-step energy and 1x/10x step latency on M6 32 GB and iPhone 17 Pro Max](../../../assets/LN-0020/fig1-ane-vs-gpu-energy-speed-en.svg)

Both sides execute the identical `nemotron3_fast32_int8.aimodel` (100 MB) and Swift loop (including mel features and 0.64 s previews), switching only the target compute unit between ANE and GPU. Energy is measured at 10x real-time audio (19.5 steps/s) over interleaved alternating rounds minus idle power (M6: 4 rounds x 40 s via SMC `PSTR`, <5% variance across rounds; iPhone: unplugged 2 rounds x 90 s at `thermal 1` via Xcode Power Profiler scaled to 19 Wh); 1x real-time speed (1.93 steps/s) ran one 60 s pass on each device:

| Same-file ANE vs. GPU | M6 ANE | M6 GPU | iPhone 17 Pro Max ANE | iPhone 17 Pro Max GPU |
|---|---:|---:|---:|---:|
| Net energy per step (at 10×) | **148 mJ** | 294 mJ | **57 mJ** | 240 mJ |
| Extra whole-device power at 10× | **2.88 W** | 5.73 W | **1.13 W** | 4.70 W |
| Extra power at 1× real time | — | — | **0.00 W** | 0.25 W |
| Step latency at 10×, p50 / p90 (ms) | **12.2 / 12.4** | 12.6 / 13.6 | 27.9 / 31.4 | **27.2 / 30.9** |
| **Step latency at 1× real time, p50 / p90 (ms)** | **12.4 / 12.7** | 20.6 / 20.9 | **30.1 / 34.2** | 37.7 / 38.1 |
| Worst step at 1× real time (ms) | **13.7** | 25.1 | **45.0** | 53.7 |
| Same-file decision agreement (10×) | 99.83% | — | 99.91% | — |

Two hardware behaviors stand out immediately:
- **Sparse real-time bursts slow the GPU down, while ANE stays flat**: Under sustained 10x feeding, the GPU stays boosted and matches ANE. At true 1x conversational cadence (~1.93 calls/s), the GPU clocks down between calls, pushing median latency from 12.6 ms to **20.6 ms** on M6 (+66%) and from 27.2 ms to **37.7 ms** on iPhone. ANE barely budges (12.2 → **12.4 ms** on M6; 27.9 → **30.1 ms** on iPhone). On the M6 1x pass, ANE and GPU agreed on **99.992%** of 47,104 frame decisions.
- **Zero GPU rail draw on M6**: SMC power rails confirm that at 10x on M6, ANE adds **2.88 W** total with GPU rail `PP1b` at **0.00 W** (CPU rail `PP0b` +1.33 W for mel features and scheduling), whereas GPU adds **5.73 W** total (`PP1b` +1.39 W, `PP0b` +0.24 W). Keeping diarization on ANE saves 50%–76% energy and leaves the entire GPU untouched for LLMs or UI rendering.

Switching compute units on M3 Pro 36 GB (Core ML `fast32-split-w8a8`, 168 chunks) confirms the same ordering:

| M3 Pro 36 GB compute unit check | Median step (ms) | Kernel ANE ledger (MB) | `MLComputePlan` ANE ops |
|---|---:|---:|---|
| ANE (`.cpuAndNeuralEngine`) | **14.7** | 98 | 1,649 / 1,649 |
| GPU (`.cpuAndGPU`) | 25.7 | 0 | — |
| CPU (`.cpuOnly`) | 102.0 | 0 | — |

### 2. Output quality: 4 real AMI meetings (92 minutes) and 3 synthetic recordings

![AMI 4-meeting 2x2 quality matrix and ANE vs. GPU decision agreement](../../../assets/LN-0020/fig2-quality-ami-and-agreement-en.svg)

Same-file agreement proves switching chips barely shifts outputs, but checking whether **converting to Core AI and quantizing to int8** degrades diarization requires comparing against the **unquantized fp16 Core ML original**. On M3 Pro, we evaluated 4 real 4-speaker meetings from the University of Edinburgh AMI test set (`ES2004a`, `IS1009a`, `TS3003a`, `EN2002a`, Mix-Headset, 92 minutes total, natural overlap and interruptions) in a full **2×2 matrix** (original fp16 vs. Core AI int8 x GPU vs. ANE; zero collar, overlap scored; lower DER is better):

| AMI real meeting (4 speakers each, DER) | Original fp16 GPU | Original fp16 ANE | Core AI int8 GPU | Core AI int8 ANE |
|---|---:|---:|---:|---:|
| ES2004a (923 s speech) | 27.0% | 27.0% | 27.1% | 27.5% |
| IS1009a (696 s speech) | 26.1% | 27.2% | 26.9% | **28.1%** |
| TS3003a (1,026 s speech) | 35.5% | 35.5% | 35.8% | 35.6% |
| EN2002a (2,530 s speech) | 31.1% | 31.0% | 31.3% | 31.4% |
| **Speech-weighted total (5,175 s)** | **30.6%** | **30.7%** | **30.9%** | **31.1%** |
| IS1009a quiet speaker slot (~70 s ref) | 31 s | 20 s | 24 s | **6 s** |

Three findings matter for deployment:
- **Overall delta is just 0.5 percentage points**: Moving from original fp16 GPU (30.6%) to Core AI int8 ANE (31.1%) breaks down into +0.1 pp from moving to ANE (30.6% → 30.7%) and +0.3 pp from int8 quantization (30.6% → 30.9%), totaling +0.5 pp.
- **Quiet speakers are more vulnerable to being merged**: The 2.0 pp gap on `IS1009a` comes from one of the two least-active speakers (~70 s reference speech each) whom the original model already frequently confused with the other. The slot mainly attributed to that person shrank from **31 s** on original fp16 GPU to **20 s** on original fp16 ANE, **24 s** on int8 GPU, and **6 s** on int8 ANE — echoing FluidInference's reported AMI speaker-count drop for int8 builds.
- **Absolute DER is inflated by word-level reference pauses (relative comparison only)**: Missed-speech frames sit only 1–7 dB above silence (vs. 16–33 dB for true speech), showing that official word-level timestamps include short pauses inside speech segments. All four configurations are affected identically, so relative deltas are valid, while **absolute values should not be compared against published AMI leaderboards**.

On three multi-language synthetic clips (M3 Pro), Core AI int8 on ANE likewise tracks unquantized fp16 on GPU closely (the 1.2 pp gap on Game Show comes from int8 quantization — unquantized Core AI fp16 scores 17.6%):

| Synthetic recording (M3 Pro) | Frame agreement | Original fp16 GPU (DER) | Core AI int8 ANE (DER) |
|---|---:|---:|---:|
| 5-lang 8-speaker Roundtable (141 s) | 99.9% | 7.8% | 8.0% |
| English Game Show (158 s) | 99.7% | 17.6% | 18.8% |
| 8-language Synthetic (83 s) | 98.6% | 37.7% | 35.6% |

### 3. Memory, compile time, and Core ML vs. Core AI (plus 10-min standalone iPhone RAM)

![Core ML W8A8 vs. Core AI int8 cold compile across 3 devices and 10-minute standalone iPhone memory trace](../../../assets/LN-0020/fig3-memory-and-compile-en.svg)

Previously, the app shipped separate Core ML files — 193 MB fp16 on Mac and 97 MB W8A8 on iPhone — and hit **41–54 s** first-launch compile on M3 Pro (**93 s** on M6 under background load). Rebuilding the 31-layer Transformer in ANE-native **`(1, C, 1, T)` layout with 1x1 convolutions, 3D attention, and overflow-safe LayerNorm** (naive `(B, T, C)` exports drop to 90% agreement or fall partially off ANE at 64 ms) yields one unified **100 MB** Core AI int8 file for Mac and iPhone:

| Core ML W8A8 vs. Core AI int8 (ANE) | M3 Pro Core ML | M3 Pro Core AI | M6 Core ML | M6 Core AI | iPhone Core ML | iPhone Core AI |
|---|---:|---:|---:|---:|---:|---:|
| Median step latency (ms) | 14.0–14.7 | 14.8–15.1 | **8.7–9.1** | 11.7–12.3 | **16.7–19.9** | 21.9–26.2 |
| First cold compile (s) | 41–54 | **10–14** | 93 | **20** | — | **8.4–9.0** |
| Cached reload (s) | 0.09–0.14 | **0.02–0.04** | 0.07 | **0.02** | — | **0.1** |
| Model ANE memory (MB) | 98 | **95** | 134 | **97** | — | **97.7** |
| Extra app RAM after load (MB) | 23–27 | **5** | 23 | **5** | — | 7 |

Note: Core AI int8 is 3–6 ms slower per step than Core ML W8A8 on M6 and iPhone (likely because Core ML W8A8 also quantizes activations to 8-bit while Core AI keeps fp16 activations), which is imperceptible at a 2.56 s cadence while unifying both platforms and speeding up Mac cold compile 3–4x.

To isolate true phone memory without ASR or UI noise, we built a standalone iOS app containing only the Core AI diarizer with previews enabled and ran **10 minutes** of looped audio at 4x speed (234 committed + 937 preview calls) across a cold load and a cached reload:

| Standalone iPhone 17 Pro Max (`phys_footprint`) | Cold first load (8.5 s) | Cached second load (0.1 s) | ANE counted RAM |
|---|---:|---:|---:|
| Before load (empty app) | 8.7 MB | 8.7 MB | 0.0 MB |
| Right after model load | 119.3 MB | 110.5 MB | 95.2 MB |
| Steady 10-min run (10 s → 600 s) | **114.6 → 114.7 MB** | **113.1 → 114.0 MB** | **97.7 MB** |
| Overall peak | **141.1 MB** | **115.3 MB** | 97.7 MB |
| After releasing model | 16.4 MB | 15.6 MB | 0.0 MB |

Subtracting the 8.7 MB empty-app baseline, steady standalone use is **~105 MB** net RAM (**97.7 MB** ANE weights, 100% counted in `phys_footprint`). The **141.1 MB** peak occurs only during the 8.5 s first compile, settles cleanly to 114–115 MB with zero growth across 10 minutes (`thermal 0`), and drops back to ~16 MB with 0.0 MB ANE on unload.

### 4. Live Roundtable deployment: 0.6% ANE share, 1.7B ASR concurrency, and 1.2 s previews

![Roundtable live preview latency, anti-flicker seat lights, and 1.7B ASR ANE contention](../../../assets/LN-0020/fig4-roundtable-preview-and-contention-en.svg)

Profiling all five stages on M3 Pro shows CPU mel (0.87 ms), projection/packing (0.09 ms), readback (0.02 ms), and state update (0.14 ms) total just **1.12 ms**, with ANE forward accounting for 93% (14.70 ms) — only **0.6% ANE utilization** every 2.56 s (vs. 25%–30% for 1.7B ASR). Switching to fp16 inputs or IOSurface zero-copy changes latency by only ~0.1 ms (14.38 / 14.35 / 14.25 ms).

The ~3 s user-facing lag comes from waiting for 32 + 4 frames (2.88 s). Running an uncommitted preview on a state copy every **0.64 s** (holding back 4 frames, discarding state after display) keeps committed outputs **bit-identical**; adding three UI-only anti-flicker rules (0.3 s min on-time, 0.8 s pause hold, immediate handover) cuts median seat-light response to **1.18 s** across M3 Pro, M6, and iPhone 17 Pro Max, drops 141 s light activations from 33 to 16 with zero blips or mid-utterance dropouts, and adds only ~0.18 W on unplugged iPhone (within run noise). Merging the v2 Core AI ASR encoder brings full Roundtable iPhone peak RAM down from **2.01 GB to 1.63 GB** (<7% diarizer).

Concurrent testing with live 1.7B ASR on the same ANE (~every 0.45 s) shows median ASR update latency (ms):

| Diarizer cadence | M3 Pro round 1 (ms) | M3 Pro round 2 (ms) | M6 (ms) |
|---|---:|---:|---:|
| Diarizer off (baseline) | 135 | 108 | 74–79 |
| Every 2.56 s (formal default) | 139 | 112 | 76–78 |
| Every 0.64 s (with preview) | 117 | 114 | 76–78 |
| Every 0.32 s (fast preview) | 127 | 134 | 76–78 |
| Back-to-back with no gap | **2,225** | **1,577** | **585–611** |

Normal streaming and even 0.32 s previews do not slow concurrent ASR at all; only unpaced back-to-back catch-up stalls ASR by over 10x, so offline catch-up loops must yield between steps.

## Method

- **Hardware & OS**: Mac mini (M6 32 GB, macOS 27.0.1); iPhone 17 Pro Max (A19 Pro 12 GB, iOS 27); MacBook Pro (M3 Pro 36 GB, macOS 27.0.1).
- **Models & settings**: Upstream `nvidia/Nemotron-3-Diarization`; unquantized fp16 baseline from FluidInference `Nemotron3Diarizer_fast32.mlmodelc` (`chunkLen=32`, `chunkRightContext=4`, `fifoLen=40`, `spkcacheLen=264`, fixed 340 frames x 80 ms). Core AI int8 is exported from the same fp16 weights via `tools/export_diarizer.py` (`t340`, fp16 IOSurface I/O, per-channel int8 weights).
- **ANE vs. GPU protocol**:
  - Identical model file and Swift harness (`diarcmp` / standalone iOS app, mel + previews), toggling only `gpu: false / true`.
  - M6 10x energy ran 4 alternating 40 s rounds via SMC `PSTR`/`PP1b`/`PP0b`/`PP2b` minus idle; M6 1x speed ran one 60 s pass.
  - iPhone ran unplugged after cooling to `thermal 1` (two alternating 90 s 10x rounds + one 60 s 1x pass), logged with Xcode Power Profiler scaled to 19 Wh minus 3 idle windows (0.92 W mean).
- **Quality & memory**:
  - `ami-test-4` uses 4 Mix-Headset meetings from the AMI test set (`ES2004a`, `IS1009a`, `TS3003a`, `EN2002a`, 92 min), scored from official word-level timestamps with zero collar and overlap included, weighted by speech duration.
  - Memory reads process `phys_footprint` and kernel ANE ledgers (`ledger_tag_neural_footprint` / `ledger_tag_neural_nofootprint`).

## Reproduce

All Swift code and export scripts are open-source in [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo), and pre-converted weights are published at [luokelabs/Nemotron-3-Diarization-CoreAI-ANE](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE) under the OpenMDW 1.1 license.

1. **Download pre-converted weights and run the CLI benchmark** (requires macOS 27 / iOS 27):

```bash
git clone https://github.com/luokelabs/roundtable-demo && cd roundtable-demo
hf download luokelabs/Nemotron-3-Diarization-CoreAI-ANE --local-dir Models/diarizer
cd Kit && swift build -c release --product rtbench
.build/release/rtbench ../Models/diarizer <audio.wav> out.json
```

2. **Re-export from FluidInference's fp16 Core ML weights** (requires `torch`, `coreai-torch`, `coreai-opt`):

```bash
python3 tools/export_diarizer.py Nemotron3Diarizer_fast32.mlmodelc Models/diarizer/nemotron3_fast32_int8.aimodel
```

3. **Key source files**:
   - Core AI loader (supports toggling `gpu: false / true`): `Kit/Sources/RoundtableKit/DiarizerModel.swift`, `CoreAIRun.swift`
   - 0.64 s stateless preview inference: `Kit/Sources/RoundtableKit/StreamingDiarizer.swift`
   - Three anti-flicker UI rules: `Kit/Sources/RoundtableKit/SeatLights.swift`
   - Export script: `tools/export_diarizer.py`

## Limitations

1. **Only 4 AMI meetings evaluated, and quiet speakers degrade more on ANE + int8**: Four meetings (92 minutes) show overall DER stays close (+0.5 pp), but are too few to estimate reliable speaker-counting accuracy. On `IS1009a`, one of the two least-active speakers (~70 s reference) dropped from 31 s attributed on original fp16 GPU to 6 s on Core AI int8 ANE; a full 16-meeting AMI evaluation comparing fp16 or mixed precision is still needed. Word-level reference pauses also inflate absolute DER, restricting results to relative comparisons.
2. **Phone power scaling and single-pass 1x runs**: iPhone Power Profiler wattage scales battery percentage against 19 Wh (~10%–20% absolute uncertainty, while same-device ANE vs. GPU ratios remain reliable). The 10x phone comparison used 2 rounds (ANE extra power 0.98 / 1.27 W), and 1x real-time passes ran once per device.
3. **No direct comparison with NVIDIA's PyTorch reference or live microphone capture**: Quality baselines use FluidInference's unquantized fp16 Core ML build; unplugged iPhone power after merging the v2 ASR encoder and long-duration three-model thermal runs (adding the 0.8B tidying model) remain unmeasured.
4. **Runtime caveats**: Default/low-priority Core AI calls once slowed transiently to ~94 ms on M3 Pro before self-recovering (not seen on M6), so the app pins high priority; `coreai-build` ahead-of-time compilation failed across target chips (likely related to `amax().clamp_min()` in LayerNorm), so first launch compiles on-device; nearly full disks can cause macOS to evict or corrupt compile caches.

## Changelog

- 2026-12-25: Initial release centered on head-to-head **ANE vs. GPU** benchmarks of NVIDIA Nemotron 3 Diarization across M6 32 GB, M3 Pro 36 GB, and iPhone 17 Pro Max (A19 Pro 12 GB), including per-step energy, 1x vs. 10x speed, 4-meeting AMI 2x2 quality, 10-minute standalone iPhone memory, and 1.2 s zero-flicker Roundtable previews, alongside public code in [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo) and weights in [luokelabs/Nemotron-3-Diarization-CoreAI-ANE](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE).
