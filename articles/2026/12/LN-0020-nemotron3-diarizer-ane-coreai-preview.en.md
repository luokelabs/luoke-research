---
id: LN-0020
title: "Nemotron 3 Diarization: Core AI vs. Core ML & ANE vs. GPU"
subtitle: "16-meeting AMI tie (9.56% vs. 9.52%), same-network parity on M6, 3–5x faster Mac cold load, and 50–76% lower ANE energy vs. GPU"
date: 2026-12-25
updated: 2026-12-28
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
  - https://github.com/nttcslab-sp/diar-forced-alignment
  - https://developer.apple.com/documentation/coreai
supersedes: []
datasets: [ami-test-16]
cover: ../../../assets/LN-0020/cover.svg
ogLine: "Core AI vs Core ML: 9.56% vs 9.52% AMI-16 · 3–5x faster load · ANE 50–76% less energy vs GPU"
ogDescription: "Core AI vs. FluidInference Core ML and ANE vs. GPU for Nemotron 3 Diarization: 16-meeting AMI tie (9.56% vs. 9.52%), same-network M6 speed parity, 3–5x faster Mac cold load, and 50–76% lower ANE energy."
lang: en
summary: "We compare two Apple Silicon conversions of streaming speaker diarization model NVIDIA Nemotron 3 Diarization — Luoke's unified 100 MB Core AI int8 build and FluidInference's Core ML build (matching size and 2.88 s latency in fast32-split-w8a8) — across M6 32 GB, M3 Pro 36 GB, and iPhone 17 Pro Max (A19 Pro 12 GB), alongside same-file ANE vs. GPU energy and speed benchmarks. On the full 16-meeting AMI test set (forced-alignment protocol), both int8 builds tie statistically (9.56% vs. 9.52% DER, 13/16 speaker counts right each, 14/16 meetings within 0.2 pp). Investigating FluidInference's 2.9 ms single-step lead on M6 (8.21 vs. 11.09 ms) refuted three hypotheses: exporting our exact same network to Core ML yields identical speed (11.13 vs. 11.09 ms) and cold compile (~19 s), both default to using both M6 ANEs, and adding 8-bit activations saves only 0.58 ms while adding 63 MB ANE RAM and 13 s compile time — proving the trade-off comes from graph authoring rather than framework or ANE count. Core AI wins on 3–5x faster Mac first compile, 55 MB lower M6 RAM (102 vs. 157 MB), and one file for Mac and iPhone; FluidInference Core ML wins on per-step speed, macOS 14 / iOS 17 support, and 7 latency presets. Same-file ANE cuts energy 50–76% and runs 20–40% faster than GPU at 1x real-time speech."
---

> Research release from Luoke Labs: a comprehensive head-to-head comparison of two Apple Silicon conversions of [NVIDIA Nemotron 3 Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization) — our unified **100 MB Core AI int8 build** (rebuilt from [FluidInference's Core ML fp16 weights](https://huggingface.co/FluidInference/nemotron-3-diarization-coreml)) vs. **FluidInference's Core ML builds** (especially `fast32-split-w8a8`, same size, same 2.88 s latency, both 100% on ANE) — alongside same-file **ANE vs. GPU** energy/speed benchmarks and live Roundtable deployment data. All code is in [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo), and the cross-platform Core AI int8 weights are on [Hugging Face](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE).

## Conclusions

- **Core AI vs. FluidInference Core ML tie on 16-meeting AMI accuracy, with crisp engineering trade-offs**: On all **16 AMI test meetings** using FluidInference's own [NTT forced-alignment references](https://github.com/nttcslab-sp/diar-forced-alignment) (no collar, overlap scored), our Core AI int8 scores **9.56%** pooled DER vs. **9.52%** for FluidInference Core ML int8 (fp16 ANE original: **9.46%**), with **13 / 16** exact speaker counts each; the mean per-meeting delta is `+0.24` pp (95% CI `−0.26` to `+0.93`, crossing 0), and **14 of 16 meetings stay within 0.2 pp**. Core AI wins on **3–5x faster Mac cold compile** (~12 s vs. 41–54 s on M3 Pro; 18–21 s vs. 93 s on M6), **55 MB lower M6 total memory** (102 vs. 157 MB), and a single 100 MB file for Mac and iPhone. FluidInference Core ML wins on **per-step speed** (`8.2` vs. `11.1 ms` on M6; `17–20` vs. `22–26 ms` on iPhone — imperceptible at a 2.56 s cadence), **macOS 14 / iOS 17 compatibility**, 7 ready-made latency presets, and drop-in FluidAudio SDK integration.
- **Three hypotheses refuted — Core ML and Core AI run at identical speed on the same network; graph authoring explains both the speed gap and compile lead**: Why is FluidInference ~2.9 ms faster on M6? Exporting our exact same PyTorch network to Core ML (**99.97%** frame decision agreement) and reading M6 kernel ANE driver logs (`Using Bonded NID`) proved that **our network runs at identical speed in Core ML (11.13 ms, 19 s cold load) and Core AI (11.09 ms, 18–21 s cold load), and both automatically use both M6 ANEs** (forcing 1 ANE runs 13.09 ms, a +18% dual-ANE gain). Testing calibrated 8-bit activations saved only **0.58 ms (5%)** while adding **+63 MB ANE RAM (97 → 160 MB)** and **+13 s compile time**, so we rejected it. Both the remaining ~2.3 ms speed gap and our 3–5x faster cold compile come from **how the model graph is written**, not framework overhead or ANE count.
- **Regardless of framework, diarization belongs on ANE — 50%–76% less energy and 20%–40% faster at 1x real-time speech**: Switching only the compute unit on the same 100 MB Core AI int8 file and Swift harness, ANE uses **148 mJ/step** vs. **294 mJ/step** on **M6 32 GB** (**50% less energy**, GPU rail `PP1b` at **0.00 W**) and **~57 mJ/step** vs. **~240 mJ/step** on **iPhone 17 Pro Max** (**76% less energy**). While GPU ties ANE at 10x continuous load, sparse **1x real-time speech** (1.93 calls/s) lets the GPU clock down, making ANE **40% faster on M6** (12.4 vs. 20.6 ms) and **20% faster on iPhone** (30.1 vs. 37.7 ms). Standalone iPhone RAM stays at **~105 MB** net over 10 minutes with zero leak, and 0.64 s stateless previews plus anti-flicker rules deliver **1.18 s** zero-flicker speaker lights.

## Data

Aggregated metrics are in [benchmarks.csv](../../../data/LN-0020/benchmarks.csv). Below we cover: **Core AI vs. FluidInference Core ML full comparison & decision guide**, **16-meeting AMI accuracy & M6 root-cause elimination**, **same-file ANE vs. GPU energy & speed**, and **standalone memory & live Roundtable deployment**.

### 1. Comprehensive comparison: Luoke Core AI vs. FluidInference Core ML

Because our Core AI build was rebuilt directly from FluidInference's fp16 `fast32` weights, both share the exact same streaming window and intrinsic latency (one formal step every 2.56 s; 2.88 s latency). The direct apples-to-apples counterpart is **FluidInference's int8 `fast32-split-w8a8`**: same 100 MB size, same 2.88 s latency, both 100% on ANE.

#### Capabilities, OS support, and packaging

| Dimension | FluidInference (Core ML) | Luoke (Core AI) |
|---|---|---|
| Minimum OS | **macOS 14 / iOS 17** | macOS 27 / iOS 27 |
| Available variants | **7**: five fp16 presets (1.04–30.4 s), two int8 (2.88 / 10.56 s) | 1: int8 (2.88 s, single file for Mac & iPhone) |
| Size & quantization | fp16 199 MB; int8 100 MB (8-bit weights & activations) | 100 MB (8-bit weights, fp16 activations) |
| ANE coverage | int8 100% ANE; fp16 ~99% (`offline` off ANE) | 100% ANE |
| Integration | Drop-in via FluidAudio SDK | Custom loader (merged in Roundtable; mel & memory still FluidAudio) |
| Low-latency / preview | Ready-made 1.04 s preset, or 0.64 s stateless preview | 2.88 s build + 0.64 s stateless preview (1.18 s seat lights) |
| License | OpenMDW 1.1 | OpenMDW 1.1 |

#### Speed, first compile, and memory across 3 devices (both int8, ANE)

| Measured metric (int8, ANE) | Device | FluidInference (Core ML) | Luoke (Core AI) |
|---|---|---:|---:|
| Median step latency (loaded) | M3 Pro 36 GB | **14.0–14.7 ms** | 14.8–15.1 ms |
| Median step latency (idle 3-run / loaded) | M6 32 GB | **8.21 ms** / **8.7–9.1 ms** | 11.09 ms / 11.7–12.3 ms |
| Median step latency (next to 1.7B ASR) | iPhone 17 Pro Max | **17–20 ms** | 22–26 ms |
| **First cold compile time** | M3 Pro 36 GB | 41–54 s | **10–14 s (~12 s)** |
| **First cold compile time** | M6 32 GB | 93 s (with background load) | **18–21 s** |
| **Cached reload time** | M3 Pro / M6 | 0.09–0.14 s / 0.07 s | **0.02–0.04 s / 0.02 s** |
| **Model ANE memory** | M3 Pro / M6 | 98 MB / 134 MB | **95 MB / 97 MB** |
| **Extra app RAM after cached reload** | M3 Pro / M6 | 23–27 MB / 23 MB | **5 MB / 5 MB** |

Note: FluidInference does not publish RAM, energy, or cold-compile times (they report 9.7 ms/step on M5 Pro). We have not directly benchmarked standalone energy of FluidInference Core ML int8 vs. Luoke Core AI int8, nor FluidInference's standalone iPhone RAM/cold load; whole-device iPhone Roundtable power was comparable (`6.0–6.5 W` Core ML vs. `5.7–6.6 W` Core AI, dominated by concurrent ASR).

#### When to choose which

| Requirement | Recommended build |
|---|---|
| Already on Core AI (OS 27+), prioritizing fast first load, one file, and lower RAM | **Luoke Core AI int8** (Roundtable default; no reason to switch back) |
| Supporting macOS 14–26 or iOS 17–26 | **FluidInference Core ML int8 (`fast32-split-w8a8`)** |
| Drop-in integration without maintaining custom runtime code | **FluidInference + FluidAudio SDK** |
| Post-meeting processing where speaker-count accuracy matters most | **FluidInference `c128-split-w8a8` (10.56 s, 100% published count) or `fast128`** |
| Sub-~1 s live speaker feedback | **FluidInference `low` / `fast` preset, or 2.88 s build + 0.64 s preview** |

### 2. Full 16-meeting AMI accuracy & M6 root-cause elimination

![Full 16-meeting AMI forced-alignment accuracy and M6 root-cause elimination across Core ML, Core AI, dual ANE, and 8-bit activations](../../../assets/LN-0020/fig2-coreml-vs-coreai-ami16-en.svg)

#### Full 16-meeting AMI test set (forced-alignment protocol, M3 Pro ANE)

Our earlier release evaluated 4 AMI meetings against word-level timestamps (which include pauses inside speech and inflate absolute DER to 27%–36%). We have upgraded to **all 16 AMI test meetings** (`EN2002a–d`, `ES2004a–d`, `IS1009a–d`, `TS3003a–d`, Mix-Headset, 3–4 English speakers) following FluidInference's exact protocol: **[NTT forced-alignment references](https://github.com/nttcslab-sp/diar-forced-alignment)**, raw 10 ms decisions (`p > 0.5`), no collar, overlap scored (lower DER is better; a slot counts as a speaker with ≥ 0.2 s uninterrupted activity):

| Model (M3 Pro ANE, 16 AMI meetings) | Pooled DER | Missed | False alarm | Confusion | Mean of meetings | Count right | FI published |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original Core ML fp16 (`fast32`, ANE) | 9.46% | 4.74 | 3.75 | 0.96 | 9.67% | **15 / 16** | 9.53% / 93.8% |
| FluidInference Core ML int8 (`fast32-split-w8a8`) | **9.52%** | 5.13 | 3.48 | 0.90 | 9.60% | 13 / 16 | 9.76% / 75.0% |
| **Luoke Core AI int8 (published)** | **9.56%** | 5.02 | 3.53 | 1.02 | 9.84% | **13 / 16** | — |
| Luoke Core AI A8 `mix` (experimental) | 9.52% | — | — | — | 9.79% | 15 / 16 | — |

Key statistical findings and edge cases:
- **Statistical tie between the two int8 builds**: Averaged across meetings, Luoke Core AI int8 minus FluidInference Core ML int8 is **+0.24 pp**, with a paired bootstrap 95% CI of **`−0.26` to `+0.93`** (crossing 0); excluding `IS1009a`, the delta flips to `−0.06` pp. In **14 of 16 meetings**, both int8 builds stay within **0.2 pp**. Against original fp16 ANE, our build is +0.16 pp on average (95% CI `+0.03` to `+0.36`). Our reproduction closely tracks FluidInference's published figures (fp16 9.46%–9.49% vs. 9.53%; int8 9.52% vs. 9.76%).
- **One outlier meeting each, plus a quiet-speaker caveat**: On `IS1009a`, we score **19.55%** vs. FluidInference's **14.87%** (fp16 ANE 18.11%, GPU 16.65%); on `ES2004c`, we score **5.95%** vs. FluidInference's **7.66%** (fp16 ANE 5.97%). In `IS1009a`, the quietest speaker talks for only **64 s** total; our int8 recalls **6%** of that time vs. **62%** for FluidInference int8 and **25%** for original fp16 ANE (**43%** on GPU). The risk is real, though isolated to 1 of 16 meetings.
- **Speaker-count threshold sensitivity**: Both int8 builds get **13 / 16** right at ≥ 0.2 s (original fp16 GPU also gets 13 / 16); every error is +1 extra speaker lasting only 1–2 s, never an undercount. Shifting the threshold to 0.01 s or 0.5 s moves our build to 12/16 or 14/16 while FluidInference stays at 13/16 — so a 1–2 meeting difference is noise.

On three short multi-language synthetic clips (up to 8 speakers or languages, M3 Pro ANE), our int8 trails by 0.3–1.0 pp (too few clips to rank):

| Synthetic recording (M3 Pro ANE, lower DER is better) | FluidInference Core ML int8 | Luoke Core AI int8 |
|---|---:|---:|
| 5-lang 8-speaker Roundtable (141 s) | 7.1% | 8.0% |
| English Game Show (158 s) | 17.7% | 18.7% |
| 8-language Synthetic (83 s) | 35.3% | 35.6% |

#### Root-cause elimination: why is FluidInference Core ML ~2.9 ms faster on M6?

On an idle M6, FluidInference Core ML int8 runs in **8.21 ms** vs. **11.09 ms** for our Core AI int8. We tested three intuitive hypotheses — (1) 8-bit activations (W8A8 vs. W8A16), (2) Core ML vs. Core AI framework overhead, and (3) M6 dual-ANE dispatch — over 3 interleaved idle rounds on M6 32 GB (round variance `<0.02 ms`) while counting kernel ANE driver `Using Bonded NID` events. **All three hypotheses were refuted**:

| Idle M6 32 GB ablation (median of 3 rounds) | Step latency (ms) | First cold load (s) | ANE RAM (MB) | Active ANEs |
|---|---:|---:|---:|---:|
| FluidInference Core ML W8A8 | **8.21** | 93 (prior loaded run) | 134 | 2 |
| **Luoke same network → Core ML (W8A16)** | **11.13** | **19** | — | **2** |
| **Luoke same network → Core AI default (W8A16)** | **11.09** | **18–21** | **97** | **2** |
| Luoke Core AI, bonded mode `0 / 2` | 11.09 / 11.09 | — | 97 | 2 |
| Luoke Core AI, bonded mode `1` (forced single ANE) | 13.09 | — | — | 1 |
| Luoke Core AI + 8-bit act `in` (inputs only) | 10.89 | 34 | 160 | 2 |
| Luoke Core AI + 8-bit act `mix` (skip tail outs) | 10.51 | 34 | 160 | 2 |
| Luoke Core AI + 8-bit act `io` (all I/O) | 10.46 | 31 | 160 | 2 |

Three decisive takeaways:
1. **8-bit activations are not worth it**: Calibrating static 8-bit activation scales on 3 synthetic clips (without touching AMI), `io` degraded accuracy (4-meeting AMI 13.64% → 15.55%) because a ~1,000 outlier in the last layer stretches quantization scale; skipping attention/FFN final outputs and the head output (`mix`) tied on 16-meeting AMI (9.52%, −0.05 pp mean), but ran slower on M3 Pro (14.8–14.9 vs. 13.9–14.4 ms) and saved only **0.58 ms (5%)** on M6 while inflating ANE RAM by **+63 MB (97 → 160 MB)** and compile time by **+13 s (21 → 34 s)** — rejected.
2. **Same network = identical speed, compile time, and dual-ANE bonding in Core ML and Core AI**: Exporting our exact PyTorch network to Core ML (**99.97%** frame decision agreement with Core AI) ran in **11.13 ms** with a **19 s** cold load — virtually identical to Core AI's **11.09 ms** and **18–21 s**. Kernel logs confirm both automatically bond **both M6 ANEs** (forcing 1 ANE runs **13.09 ms**, so dual-ANE bonding adds only **+18%** on this lightweight model).
3. **Both the speed gap and compile lead come from graph authoring**: 8-bit activations explain ~0.6 ms; the remaining ~2.3 ms stems from how the network graph is authored. Our ANE-native `(1, C, 1, T)` + 1x1 conv + 3D attention + overflow-safe LayerNorm layout trades ~2.3 ms/step for 3–5x faster Mac cold compile and 55 MB lower M6 RAM (naively porting FluidInference's `(B, T, C)` style into Core AI ran at 64 ms on M3 Pro).

### 3. Same-file ANE vs. GPU on M6 and iPhone 17 Pro Max (energy, power rails, 1x vs. 10x speed)

![ANE vs. GPU per-step energy and 1x/10x step latency on M6 32 GB and iPhone 17 Pro Max](../../../assets/LN-0020/fig1-ane-vs-gpu-energy-speed-en.svg)

With Core AI vs. Core ML trade-offs established, we benchmark the identical `nemotron3_fast32_int8.aimodel` (100 MB) and Swift loop (mel features + 0.64 s previews) toggling only ANE vs. GPU. Energy is measured at 10x real-time audio (19.5 steps/s) over alternating rounds minus idle (M6: 4 rounds x 40 s via SMC `PSTR`, <5% variance; iPhone: unplugged 2 rounds x 90 s at `thermal 1` via Xcode Power Profiler scaled to 19 Wh); 1x real-time speech (1.93 steps/s) ran one 60 s pass per device:

| Same-file ANE vs. GPU | M6 ANE | M6 GPU | iPhone 17 Pro Max ANE | iPhone 17 Pro Max GPU |
|---|---:|---:|---:|---:|
| Net energy per step (at 10×) | **148 mJ** | 294 mJ | **57 mJ** | 240 mJ |
| Extra whole-device power at 10× | **2.88 W** | 5.73 W | **1.13 W** | 4.70 W |
| Extra power at 1× real time | — | — | **0.00 W** | 0.25 W |
| Step latency at 10×, p50 / p90 (ms) | **12.2 / 12.4** | 12.6 / 13.6 | 27.9 / 31.4 | **27.2 / 30.9** |
| **Step latency at 1× real time, p50 / p90 (ms)** | **12.4 / 12.7** | 20.6 / 20.9 | **30.1 / 34.2** | 37.7 / 38.1 |
| Worst step at 1× real time (ms) | **13.7** | 25.1 | **45.0** | 53.7 |
| Same-file decision agreement (10×) | 99.83% | — | 99.91% | — |

- **50%–76% less energy and 0.00 W on the GPU rail**: On M6, ANE draws **148 mJ/step** vs. **294 mJ/step** on GPU (**−50%**) while keeping GPU rail `PP1b` at **0.00 W** (GPU mode adds +1.39 W on `PP1b`); on iPhone, ANE draws **~57 mJ/step** vs. **~240 mJ/step** (**−76%**), and 1x real-time extra power is unmeasurable vs. +0.25 W on GPU.
- **20%–40% faster at 1x real-time speech**: Under 10x continuous load the GPU stays boosted and ties ANE, but at sparse 1x conversational cadence (~1.93 calls/s) the GPU clocks down (12.6 → **20.6 ms** on M6; 27.2 → **37.7 ms** on iPhone), while ANE holds flat (**12.4 ms** on M6, 40% faster; **30.1 ms** on iPhone, 20% faster; M6 1x decision agreement **99.992%**).

Switching compute units on M3 Pro 36 GB (FluidInference Core ML `fast32-split-w8a8`, 168 chunks) confirms the exact same pattern:

| M3 Pro 36 GB compute unit check (Core ML W8A8) | Median step (ms) | Kernel ANE ledger (MB) | `MLComputePlan` ANE ops |
|---|---:|---:|---|
| ANE (`.cpuAndNeuralEngine`) | **14.7** | 98 | 1,649 / 1,649 |
| GPU (`.cpuAndGPU`) | 25.7 | 0 | — |
| CPU (`.cpuOnly`) | 102.0 | 0 | — |

### 4. Memory envelope & live Roundtable deployment (10-min phone RAM, 0.64 s previews, 1.7B ASR)

![Core ML vs. Core AI cold compile and M6 RAM comparison plus 10-minute standalone iPhone memory trace](../../../assets/LN-0020/fig3-memory-and-compile-en.svg)

To isolate true mobile memory without ASR or UI noise, we ran a standalone iOS app loading only the Core AI diarizer + previews for **10 minutes** of looped audio at 4x speed (234 committed + 937 preview calls):

| Standalone iPhone 17 Pro Max (`phys_footprint`) | Cold first load (8.5 s) | Cached second load (0.1 s) | ANE counted RAM |
|---|---:|---:|---:|
| Before load (empty app) | 8.7 MB | 8.7 MB | 0.0 MB |
| Right after model load | 119.3 MB | 110.5 MB | 95.2 MB |
| Steady 10-min run (10 s → 600 s) | **114.6 → 114.7 MB** | **113.1 → 114.0 MB** | **97.7 MB** |
| Overall peak | **141.1 MB** | **115.3 MB** | 97.7 MB |
| After releasing model | 16.4 MB | 15.6 MB | 0.0 MB |

Subtracting the 8.7 MB empty-app baseline, standalone net usage is **~105 MB** (**97.7 MB** ANE weights, 100% counted in `phys_footprint`). The **141.1 MB** peak lasts only during the 8.5 s cold compile, holds steady across 10 minutes with zero growth (`thermal 0`), and drops to 0.0 MB ANE on release.

![Roundtable live preview latency, anti-flicker seat lights, and 1.7B ASR ANE contention](../../../assets/LN-0020/fig4-roundtable-preview-and-contention-en.svg)

Five-stage profiling on M3 Pro shows CPU mel (0.87 ms), packing (0.09 ms), readback (0.02 ms), and state update (0.14 ms) total just **1.12 ms**, with ANE forward at 93% (14.70 ms) — only **0.6% ANE utilization** every 2.56 s (vs. 25%–30% for 1.7B ASR). Running a stateless preview on a state copy every **0.64 s** (holding back 4 frames, keeping committed outputs bit-identical) plus three UI anti-flicker rules (0.3 s min on-time, 0.8 s pause hold, instant handover) cuts seat-light response from ~3 s to **1.18 s** across M3 Pro, M6, and iPhone (141 s activations `33 → 16`, zero blips/dropouts; merging the v2 Core AI ASR encoder brought full Roundtable iPhone peak RAM from **2.01 GB down to 1.63 GB**, <7% diarizer).

Concurrent testing with live 1.7B ASR on the same ANE (~every 0.45 s) measures median ASR update latency (ms):

| Diarizer cadence | M3 Pro round 1 (ms) | M3 Pro round 2 (ms) | M6 (ms) |
|---|---:|---:|---:|
| Diarizer off (baseline) | 135 | 108 | 74–79 |
| Every 2.56 s (formal default) | 139 | 112 | 76–78 |
| Every 0.64 s (with preview) | 117 | 114 | 76–78 |
| Every 0.32 s (fast preview) | 127 | 134 | 76–78 |
| Back-to-back with no gap | **2,225** | **1,577** | **585–611** |

Normal streaming and even 0.32 s fast previews never slow ASR; only unpaced back-to-back catch-up stalls ASR by over 10x, so offline catch-up loops must pace between steps.

## Method

- **Hardware & OS**: Mac mini (M6 32 GB, macOS 27.0.1); iPhone 17 Pro Max (A19 Pro 12 GB, iOS 27); MacBook Pro (M3 Pro 36 GB, macOS 27.0.1).
- **Models & setup**: Upstream `nvidia/Nemotron-3-Diarization`; Core ML references are FluidInference `fast32` (fp16) and `fast32-split-w8a8` (int8 W8A8, 100 MB); Core AI int8 (`nemotron3_fast32_int8.aimodel`, 100 MB, `t340`) is exported from the same fp16 weights via `tools/export_diarizer.py` using `(1, C, 1, T)` + 1x1 conv + 3D attention + overflow-safe LayerNorm, fp16 IOSurface I/O, and per-channel int8 weights. Identical streaming config: `chunkLen=32`, `chunkRightContext=4`, `fifoLen=40`, `spkcacheLen=264` (2.88 s latency).
- **16-meeting AMI & root-cause protocols**:
  - `ami-test-16` covers all 16 AMI Mix-Headset test meetings (`EN2002a–d`, `ES2004a–d`, `IS1009a–d`, `TS3003a–d`) scored against NTT forced-alignment RTTMs (`nttcslab-sp/diar-forced-alignment`), raw 10 ms decisions (`p > 0.5`), no collar, overlap included, speech-weighted pooled DER, 20,000-sample paired bootstrap 95% CI, and ≥ 0.2 s uninterrupted slot duration for speaker counting.
  - 8-bit activation scales were statically calibrated on 3 synthetic clips (never touching AMI). Same-network Core ML vs. Core AI exported the exact PyTorch graph to Core ML (99.97% frame agreement) and ran 3 interleaved idle M6 rounds while logging kernel `ANE` driver `Using Bonded NID` counts via `log stream`.
- **ANE vs. GPU & memory**:
  - Same model file and Swift harness (`diarcmp` / standalone iOS app, mel + previews), toggling only `gpu: false / true`. M6 10x energy ran 4 alternating 40 s rounds via SMC `PSTR`/`PP1b`/`PP0b`/`PP2b` minus idle; iPhone ran unplugged at `thermal 1` for 2 alternating 90 s rounds (Power Profiler scaled to 19 Wh minus 0.92 W idle mean); 1x speed ran one 60 s pass per device.
  - Memory reads `phys_footprint` and kernel ANE ledgers (`ledger_tag_neural_footprint` / `ledger_tag_neural_nofootprint`).

## Reproduce

All Swift code and export scripts are open-source in [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo), and pre-converted weights are published at [luokelabs/Nemotron-3-Diarization-CoreAI-ANE](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE) under the OpenMDW 1.1 license.

1. **Download pre-converted Core AI weights and run the CLI benchmark** (requires macOS 27 / iOS 27):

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

3. **Key source files & comparison references**:
   - Core AI loader (`gpu: false / true` switches ANE/GPU): `Kit/Sources/RoundtableKit/DiarizerModel.swift`, `CoreAIRun.swift`
   - 0.64 s stateless previews & anti-flicker rules: `Kit/Sources/RoundtableKit/StreamingDiarizer.swift`, `SeatLights.swift`
   - Counterpart builds & forced-alignment references: [FluidInference/nemotron-3-diarization-coreml](https://huggingface.co/FluidInference/nemotron-3-diarization-coreml), [nttcslab-sp/diar-forced-alignment](https://github.com/nttcslab-sp/diar-forced-alignment)

## Limitations

1. **Language, speaker count, and quiet-speaker edge case**: All 16 AMI test meetings are 3–4 speaker English meetings; Chinese and >4-speaker real meetings remain untested. In `IS1009a`, the quietest speaker (64 s total) received only 6% recall on our int8 build vs. 62% on FluidInference int8 and 25% on fp16 ANE (43% GPU); although isolated to 1 of 16 meetings, applications sensitive to quiet speakers should watch this or consider longer-window presets (e.g., FluidInference `c128-split-w8a8`).
2. **Unmeasured direct comparisons**: We have not directly measured standalone per-step energy of FluidInference Core ML int8 vs. Luoke Core AI int8 (whole-device iPhone Roundtable power was comparable, dominated by ASR), nor FluidInference's standalone iPhone cold-load/RAM, nor which exact graph operators account for the ~2.3 ms M6 step difference.
3. **Phone power scaling and single-pass 1x runs**: iPhone Power Profiler wattage scales battery percentage against 19 Wh (~10%–20% absolute uncertainty; same-device ANE vs. GPU ratios remain reliable), with 2 rounds at 10x (ANE extra power 0.98 / 1.27 W) and 1 pass per device at 1x. Long-duration 3-model live microphone thermal runs (adding the 0.8B tidying model) are not yet complete.
4. **Runtime caveats**: Default/low-priority Core AI calls once slowed transiently to ~94 ms on M3 Pro before recovering (not seen on M6), so the app pins high priority; `coreai-build` AOT compilation failed across targets, so first launch compiles on-device; nearly full disks can cause macOS to evict or corrupt compile caches.

## Changelog

- 2026-12-28: Comprehensive update adding a full head-to-head comparison with [FluidInference Core ML](https://huggingface.co/FluidInference/nemotron-3-diarization-coreml): (1) upgraded from 4-meeting word-level AMI to **all 16 AMI test meetings with NTT forced-alignment references** (`ami-test-16`, Luoke Core AI int8 `9.56%` vs. FluidInference Core ML int8 `9.52%`, `13/16` speaker count each); (2) added M6 **8-bit activation ablation** (`11.09 → 10.51 ms` at `+63 MB` ANE RAM and `+13 s` compile, rejected) and **same-network Core ML vs. Core AI / dual-ANE kernel proof** (`11.13` vs. `11.09 ms`, ~19 s load, both 2 ANEs — refuting framework and ANE-count hypotheses); (3) added full capability and decision matrices while retaining all same-file ANE vs. GPU and live Roundtable benchmarks.
- 2026-12-25: Initial release centered on head-to-head ANE vs. GPU benchmarks of NVIDIA Nemotron 3 Diarization across M6 32 GB, M3 Pro 36 GB, and iPhone 17 Pro Max (A19 Pro 12 GB), including per-step energy, 1x vs. 10x speed, 4-meeting AMI 2x2 quality, 10-minute standalone iPhone memory, and 1.2 s zero-flicker Roundtable previews, alongside public code and model weights.
