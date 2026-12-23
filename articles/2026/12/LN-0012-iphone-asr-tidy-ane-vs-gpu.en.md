---
id: LN-0012
title: "Voice Transcription and Cleanup on the iPhone ANE"
subtitle: "Cleaning up a recording on the Apple Neural Engine takes 59–103 ms with 63% less energy than GPU. Paired with transcription, final text arrives in 0.28 s."
date: 2026-12-21
updated: 2026-12-23
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Speech, Decoding, Memory and caching, Engine performance]
models: [Qwen3.5-0.8B-Base, Qwen3-ASR-1.7B]
hardware: M6 32 GB
sources:
  - https://github.com/luokelabs/qwen3.5-0.8b-ane
  - https://huggingface.co/luokelabs/Qwen3.5-0.8B-Base-CoreAI-ANE
  - https://huggingface.co/luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE
  - https://github.com/luokelabs/roundtable-demo
  - https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone
  - https://huggingface.co/Qwen/Qwen3.5-0.8B-Base
  - https://huggingface.co/Qwen/Qwen3-ASR-1.7B
  - https://github.com/ml-explore/mlx-swift
  - https://github.com/Anemll/anemll-forge
  - https://developer.apple.com/documentation/coreai
supersedes: []
datasets: [luoke-voice-tidy-4]
cover: ../../../assets/LN-0012/cover.svg
lang: en
summary: "In our previous study, Qwen3.5-0.8B was slower on Mac ANE for tiny IME re-ranking. Moving Qwen3.5-0.8B spoken-text cleanup (removing fillers, false starts, and stutters, formatting numbers) onto the iPhone 17 Pro Max (A19 Pro 12 GB) flips that verdict completely. Using Core AI tree-entry graphs (t2/t8/p64), single-call transcript draft verification, a 386-token DeltaNet prefix cache, and 8-partition argmax, 0.8B runs in 59–103 ms on iPhone ANE—1.7–2.5× faster than matched 4-bit MLX Swift GPU (126–175 ms) and 63% lower net energy (0.48 J vs. 1.31 J). Plugging 0.8B ANE behind streaming ASR also eliminates the 'half-ANE power trap,' cutting whole-device live power from 8.39 W to 5.62 W (−33%), net energy per utterance by 38% (40.0 J vs. 64.8 J), and post-speech finalization lag to 0.28 s."
---

> This is a research publication from Luoke Labs: in our previous article, [Qwen3-ASR-1.7B on Mac and iPhone ANE](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone), we highlighted a counterexample—running **Qwen3.5-0.8B** on a Mac (M6) for 1–8 token typing completion was ~3× slower on ANE than on GPU. Here we return specifically to **Qwen3.5-0.8B** for **on-device spoken-text cleanup** (stripping fillers, self-corrections, and stutters, and formatting spoken numbers as digits), measuring what happens when we port it as a Core AI tree-entry runtime onto the **iPhone 17 Pro Max (A19 Pro 12 GB) Neural Engine**. 0.8B quantization, Core AI export, and benchmark scripts live in [luokelabs/qwen3.5-0.8b-ane](https://github.com/luokelabs/qwen3.5-0.8b-ane), prebuilt Core AI ANE weights are published at [luokelabs/Qwen3.5-0.8B-Base-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3.5-0.8B-Base-CoreAI-ANE), and our Swift Core AI real-time speech reference lives in [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo).

## Conclusions

- **Same Qwen3.5-0.8B model, opposite verdict on iPhone — ANE is ~2× faster and uses 63% less energy**: Combining **Core AI tree entries (`t2/t8/p64`) + transcript-suffix drafts + a 386-token prefix cache**, matched 4-bit 0.8B cleanup runs in **59–103 ms** on iPhone 17 Pro Max ANE (nearly unchanged from 56–94 ms on Mac mini M6), whereas MLX Swift GPU slows nearly 2× from 66–96 ms on M6 down to **126–175 ms**. In unplugged 60-second sustained loops, ANE cleans **852 utterances/min** vs. 356 on GPU (2.4× throughput), cutting net energy per cleanup by **63%** (**0.48 J vs. 1.31 J**) with 4/4 bit-identical output to plain greedy decoding.
- **Why Qwen3.5-0.8B's DeltaNet architecture favors Core AI tree-entry on ANE**: `Qwen3.5-0.8B` pairs 18 Gated DeltaNet linear-attention layers with 6 full-attention layers. Because DeltaNet recurrent state cannot be trimmed after a rejected draft, MLX GPU must split every verification step into **two forward calls** (commit known tokens, snapshot state, verify draft, then restore). Our ANE tree graph packs `[K committed + D draft]` ($K + D \le 8$) into **one single call**, committing only the first $K$ rows via masks. Every tree entry (`t2/t8/t12/t24/t32/p64`) loads and passes parity against `t8` on A19 Pro (100% argmax match, max absolute logit diff ≤ 0.0474), warm-loads in **77.2 ms**, and prefills each transcript in **19 ms** (vs. 38–43 ms on GPU).
- **Moving 0.8B onto ANE is what breaks the "half-ANE power trap" in live voice dictation**: In real-time streaming (24 clips, 151.5 s audio, ~0.3 s refresh cadence), placing only ASR-1.7B on ANE while keeping 0.8B cleanup on GPU still wakes the GPU every 0.3 s, holding whole-device power at **7.08 W** and net energy at **52.4 J/clip**—essentially tied with full GPU in the same trace (7.22 W, 54.4 J). Moving 0.8B onto ANE lets the GPU stay completely idle: whole-device power drops **33%** to **5.62 W** (vs. 8.39 W full GPU), net energy per utterance falls **38%** (**40.0 J vs. 64.8 J**), energy per live refresh nearly halves (**2.21 J vs. 4.21 J**), post-speech finalization lag halves (**0.28 s vs. 0.55 s**), and CPU usage falls to **0.09 cores** (vs. 0.35), with 24/24 exact accuracy on both sides.

## Data

Full summary metrics live in [benchmarks.csv](../../../data/LN-0012/benchmarks.csv). Below we focus first on **Qwen3.5-0.8B cleanup latency ablations, tree-entry mechanics, and sustained energy**, then show how moving 0.8B onto ANE transforms the **live streaming voice pipeline**, followed by upstream ASR reference numbers and memory breakdown.

### 1. Core Benchmark: Qwen3.5-0.8B Cleanup Ablations and the Cross-Device Flip

Raw speech transcripts routinely contain fillers (`Um, like, you know`), mid-sentence self-corrections (`Tuesday? No. Wait. Wednesday afternoon.`), stutters (`I I I ... the the the ...`), and spoken numbers (`twenty-five dollars ... March third`). Our cleanup stage uses a ~407-token few-shot prompt on **Qwen3.5-0.8B-Base** (4-bit) to rewrite raw transcripts directly into clean written sentences (fixing self-corrections, removing fillers and repeats, and formatting `$25` / `March 3`).

To separate algorithmic gains from hardware behavior, we fed both ANE and MLX Swift GPU the exact same four ANE transcripts on iPhone 17 Pro Max (A19 Pro 12 GB) across four ablation tiers (median of 9 runs per clip):

![Qwen3.5-0.8B four-tier optimization ablation and cross-device flip vs. Mac M6](../../../assets/LN-0012/fig1-isolated-latency-en.svg)

| Qwen3.5-0.8B cleanup tier (4 English clips, 9-run median) | ANE (Core AI tree) | GPU (MLX Swift) | ANE advantage |
|---|---:|---:|---|
| Baseline: plain greedy, no prefix cache (ms) | **214–269** | 292–322 | 16–27% faster |
| Transcript-suffix draft only (ms) | **171–217** | 281–316 | 31–40% faster |
| 386-token prefix cache only (ms) | **101–156** | 121–191 | 17–19% faster |
| **Draft + prefix cache (ms)** | **59–103** | 126–175 | **1.7–2.5× faster** |
| Cached transcript-only prefill (ms) | **19** | 38–43 | 2.0–2.2× faster |
| Reference: Mac mini (M6 32 GB) draft + cache (ms) | 56–94 | 66–96 | Roughly tied |

This ablation explains two striking findings:
1. **Why 0.8B suddenly pulls 2× ahead on iPhone**: Compare the last two rows. On Mac mini (M6 32 GB), ANE (56–94 ms) and desktop GPU (66–96 ms) are neck and neck. On **iPhone 17 Pro Max (A19 Pro 12 GB)**, ANE barely changes at **59–103 ms**, while mobile GPU drops nearly 2× to **126–175 ms** as mobile GPU bandwidth and launch overhead scale down far more steeply than ANE.
2. **Why "draft only" saves 43–96 ms on ANE yet barely moves GPU (292–322 → 281–316 ms)**: The culprit is **Qwen3.5-0.8B's hybrid DeltaNet architecture**:
   - Because clean output copies most tokens from the raw transcript, our draft heuristic matches the newest 3→2→1 output tokens backward into the raw transcript and proposes the following tokens—cutting decode calls from 10–16 down to 5–10 while remaining **100% mathematically lossless** (4/4 exact match to plain greedy).
   - However, **18 of Qwen3.5-0.8B's 24 layers are Gated DeltaNet linear-attention layers** (only 6 are full attention). Unlike a KV cache, DeltaNet's recurrent state updates in place and **cannot be trimmed back** when a draft is rejected.
   - On **MLX GPU**, each draft step therefore requires **two forward passes**: commit $K$ known tokens → snapshot DeltaNet recurrent/conv arrays → run a second call to verify the draft → restore the snapshot on mismatch. Without prefix caching, that two-call overhead nearly wipes out the step reduction.
   - On our **Core AI tree-entry build (`lut4_c3p`)**, `[K committed tokens + D draft tokens]` ($K + D \le 8$) pack into **one single `t8` ANE call**: tree masks commit only the first $K$ rows while draft rows produce logits without mutating state. Pairing this with a 386-token prefix cache (restoring only DeltaNet `rec`/`conv` buffers—no KV rows copied) shrinks per-transcript prefill from 132 ms to **19 ms** and total cleanup to **59–103 ms**.

### 2. Three On-Device Engineering Hurdles for 0.8B Tree-Entry on iPhone

Shipping the 0.8B Core AI tree runtime on iPhone required solving three concrete device-level challenges:

![Qwen3.5-0.8B Core AI tree-entry and DeltaNet prefix-cache architecture](../../../assets/LN-0012/fig4-architecture-en.svg)

1. **Full tree-entry numerical parity on A19 Pro**: We split 0.8B into 3 chunks × 8 layers (staying below Core AI's >12-layer chunk limit) and omit `T=1` and `T=16` (which fail ANE compilation), exposing `t2/t8/t12/t24/t32` tree entries plus `p64` prefill. Loading every entry on iPhone 17 Pro Max and cross-checking against `t8` yielded **100% argmax parity** across multi-branch trees (`t2` 2/2, `t12` 12/12, `t24` 24/24, `t32` 32/32), 22-step commit chains (22/22), and `p64` prefill (2/2), with max absolute logit diff of just **0.0474**. First-time compile of all entries takes 88.1 s (one-off); production loads only `t2/t8/p64` from cache in **77.2 ms** (clearing `coreai-cache` automatically recovers if Core AI raises `nilError` on stale cache).
2. **8-partition `pm` argmax over 248k vocabulary**: Qwen3.5-0.8B's vocabulary has 248,320 rows; scanning all logits on CPU every step adds avoidable latency. Partitioning the head into 8 blocks and emitting per-partition maxima `pm` from ANE lets Swift pick the winning block first and **scan only 1/8 of the vocabulary**.
3. **4-bit LUT boundary drift from full-width punctuation**: During live streaming integration, Qwen3-ASR occasionally emitted full-width CJK punctuation inside English transcripts (`help me， move on， Saturday。`, `before lunch。`). While MLX 4-bit GPU still normalized them, ANE's 4-bit LUT quantization was slightly more conservative at close punctuation probabilities—turning clip 3's trailing `?` into `.` and keeping clip 2's leading `Um,`. Adding a zero-cost **ASCII punctuation normalizer** (when no CJK characters are present) plus updating one few-shot spoken question example to end with a period (keeping `?` in the clean target) restored **24/24 exact accuracy** on both backends.

### 3. Isolated 60-Second Sustained Energy: 0.48 J per 0.8B Cleanup

On iOS 27, in-app battery current queries return zero samples (`power_n = 0`), and kernel `task_energy` omits ANE silicon draw (reporting 32.6 mJ vs. 134.5 mJ for 0.8B—not directly comparable). Instead, we unplugged the unlocked, awake iPhone and recorded system-wide **Power Profiler** traces from Mac via `xcrun xctrace` (`SystemPowerLevel` in `%/h`, converted via ~19 Wh battery capacity) over continuous 60 s loops, subtracting steady idle baselines (excluding the elevated post-load `idle0`; steady idle was 0.54 W in the ANE run and 0.81 W in the GPU run).

![Sustained 60-second whole-device net energy and throughput on iPhone 17 Pro Max](../../../assets/LN-0012/fig2-isolated-energy-en.svg)

| Sustained 60 s loop workload (unplugged iPhone 17 Pro Max) | ANE net power (gross) | ANE 60 s count / net energy | GPU net power (gross) | GPU 60 s count / net energy | ANE savings |
|---|---:|---|---:|---|---:|
| **0.8B cleanup (draft + prefix cache)** | 6.87 W (7.41 W) | **852 items / 0.48 J** | 7.67 W (8.48 W) | 356 items / 1.31 J | **63%** |
| Upstream ref: whole ASR-1.7B | 8.65 W (9.19 W) | 100 items / **5.33 J** | 10.75 W (11.56 W) | 80 items / 8.13 J | **34%** |
| Upstream ref: streaming ASR-1.7B (all passes) | 8.30 W (8.84 W) | 40 items / **12.77 J** | 7.83 W (8.64 W) | 24 items / 19.77 J | **35%** |

The 0.8B row makes ANE's energy advantage crystal clear: active draw is only ~13% lower (7.41 W vs. 8.48 W), yet **ANE finishes 852 cleanups per minute vs. 356 on GPU (2.39× throughput)**. Finishing far faster and returning to idle sooner cuts net energy per cleanup by **63%** down to **0.48 J**.

### 4. Plugging 0.8B ANE Into Live Streaming: Breaking the "Half-ANE Power Trap"

Looking at isolated numbers alone invites a tempting shortcut: *"0.8B cleanup costs only 0.48 J on ANE vs. 1.31 J on GPU—tiny next to 12.8 J for streaming ASR. Why not put ASR on ANE and leave 0.8B on GPU?"*

We tested exactly that inside our Roundtable iOS demo app's new live "Transcribe + Tidy" page (refreshing raw and clean text roughly every 0.3 s while audio plays at 1× real time, with monotonic anti-flicker rendering, muted across 6 rounds × 4 clips = 24 utterances / 151.5 s audio under Mac `xctrace` Power Profiler). **The real-time trace shattered the "half-ANE is good enough" assumption**:

![End-to-end real-time streaming comparison before and after moving 0.8B onto ANE](../../../assets/LN-0012/fig3-e2e-pipeline-en.svg)

| Real-time streaming config (24 clips, 151.5 s audio, all 24/24 exact) | 0.8B cleanup mean / p90 (ms) | ASR mean / p90 (ms) | Live refreshes | Post-speech lag (s) | Gross power (W) | Net energy / clip (J) | Net energy / refresh (J) | Memory steady / peak (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Full ANE: ASR ANE + 0.8B ANE** | **64 / 88** | **201 / 348** | **434** | **0.28** | **5.62** | **40.0** | **2.21** | 2.4 / 2.6 |
| Half-ANE: ASR ANE + 0.8B GPU (MLX) | 106 / 141 | 209 / 342 | 415 | 0.47 | 7.08 | 52.4 | 3.03 | 2.5 / 3.2 |
| Full GPU (paired w/ Half-ANE): MLX + MLX | 115 / 177 | 333 / 508 | 346 | 0.60 | 7.22 | 54.4 | 3.77 | 2.0 / 2.6 |
| **Full GPU (paired w/ Full ANE): MLX + MLX** | 112 / 162 | 305 / 459 | 369 | 0.55 | 8.39 | 64.8 | 4.21 | **2.0 / 2.5** |
| Unfair control: CoreAI-GPU ASR + 0.8B GPU | 125 / 197 | 2411 / 4095 | 104 | 2.69 | 8.40 | 99.2 | 22.90 | 3.1 / 4.0 |

Moving 0.8B from GPU to ANE delivers outsized system-level leverage:
1. **Why half-ANE fails to save battery**: During live dictation, a "transcribe → clean" pass fires every ~0.3 s. Leaving 0.8B on MLX GPU wakes the GPU three times a second, preventing the GPU rail from settling and holding whole-device power at **7.08 W** (**52.4 J/clip**)—nearly identical to full GPU in the same trace (7.22 W, 54.4 J/clip).
2. **Moving 0.8B onto ANE unlocks the real efficiency leap**: Once 0.8B runs on Core AI tree-entry ANE, GPU inference stays completely silent during speech—cleanup drops from 106–112 ms to **64 ms** (p90 88 ms), whole-device power plunges **33%** (**5.62 W vs. 8.39 W**), net energy per clip drops **38%** (**40.0 J vs. 64.8 J**), energy per refresh nearly halves (**2.21 J vs. 4.21 J**, with 18% more live updates), post-speech finalization lag halves (**0.28 s** = 201 ms final ASR + 77 ms final cleanup vs. **0.55 s**), and CPU load drops to **0.09 cores** (vs. 0.35).
3. **Benchmarking pitfall documented (bottom row)**: Earlier, flipping Core AI's GPU flag to force the ANE-exported ASR graph (LUT4 + fixed `p64`) onto GPU yielded **2,411 ms/pass** and fell behind real time (301.5 s wall time for 151.5 s audio)—a misleading "11× ANE win." Swapping in a matched 4-bit native MLX Swift decoder brought GPU to 305–333 ms for the fair baseline above.

### 5. Upstream ASR-1.7B Reference and Dual-Model Memory Breakdown

For complete end-to-end context, the tables below summarize isolated upstream **ASR-1.7B** latency (matched 4-bit + 8-bit `down_proj`, 5-run medians) and memory footprint (`phys_footprint`):

| Upstream ASR-1.7B isolated latency (5-run median) & combined | ANE (e17m + cai_q4m) | GPU (e17m + MLX) | ANE advantage |
|---|---:|---:|---|
| Whole-utterance transcription (ms) | **520–761** | 569–823 | 8–14% faster |
| Streaming final request, draft + reuse (ms) | **90–324** (mean 205) | 230–386 (mean 298) | 31% faster mean |
| Streaming cumulative sum of all requests (s) | **0.94–2.07** | 1.58–3.33 | ~38% faster |
| Combined: streaming final ASR + 0.8B cached-draft cleanup (ms) | **174–383** | 378–512 | 1.3–2.7× faster |

| Memory scenario (App `phys_footprint`, GB) | ANE | GPU (MLX Swift) |
|---|---:|---:|
| Isolated: Qwen3.5-0.8B cleanup only | **0.52** | 3.20 (uncapped cache) |
| Isolated: ASR-1.7B only (encoder + decoder) | 1.82 | 1.55–1.61 (peak 1.77) |
| Isolated: both models loaded (256 MB MLX cache cap) | **1.90** (~0.20 idle) | 2.00–2.20 |
| End-to-end live streaming app (steady / peak) | 2.40 / 2.57 | **1.95 / 2.54** |

Standalone 0.8B on ANE takes just **0.52 GB**. On GPU, forgetting to cap the MLX buffer pool let standalone 0.8B balloon to **3.20 GB**; setting a 64–256 MB cap immediately restored tight footprints. Full ANE in the live app uses 2.40 GB steady (2.57 GB peak)—~0.4 GB above full GPU due to ASR's ~600 MB FP16 embedding table—leaving **3.74 GB** of headroom under the ~6.14 GB `increased-memory-limit` ceiling.

## Method

- **Hardware & OS**: Primary phone is an **iPhone 17 Pro Max (A19 Pro 12 GB, iOS 27.3.0)**; cross-device reference is a **Mac mini (M6 32 GB)** at the same 4-bit precision.
- **Primary model — Qwen3.5-0.8B-Base (matched 4-bit)**:
  - **ANE**: 3-chunk × 8-layer Core AI tree-entry build (`lut4_c3p`, 18 Gated DeltaNet + 6 full-attention layers, 4-bit LUT, omitting `T=1`/`T=16`, exposing `t2/t8/t12/t24/t32` and `p64` prefill; runtime loads `t2/t8/p64` with an 8-partition `pm` argmax head).
  - **GPU**: Hand-written Swift `mlx-swift 0.32.3` model (4-bit group-64, 18 Gated DeltaNet Metal kernel layers + explicit state snapshot/restore; MLX cache capped at 64 MB in the live app and 256 MB in isolated power runs).
  - **Cleanup algorithm**: 407-token few-shot prompt (386 fixed prefix tokens cached; ANE snapshots only `rec`/`conv`, GPU snapshots DeltaNet arrays + KV offset); drafts use longest 3→2→1 suffix match in the raw transcript. Isolated runs feed identical Mac ANE transcripts to both sides (9-run medians per clip).
- **Upstream model — Qwen3-ASR-1.7B (matched 4-bit + 8-bit `down_proj`)**: Core ML FP16 8 s encoder (`.cpuAndNeuralEngine` for ANE, `.cpuAndGPU` for GPU) paired with a 4×7-layer Core AI host-KV decoder (`cai_q4m`) or matched MLX Swift decoder (`mlx_q4m`, `vmax = 64`). Isolated streaming issues 1 request/sec (28 requests, 5-run medians); live E2E streaming feeds 1× real-time audio with ~0.3 s "transcribe → clean" ticks (muted, 6 rounds × 4 clips = 24 utterances, 151.5 s audio).
- **Whole-device power**: Unplugged, unlocked, screen kept awake; Mac runs `xcrun xctrace record --instrument "Power Profiler"` to log 1 Hz `SystemPowerLevel` (`%/h`), converted via 19 Wh / 100, aligned to phone wall-clock timestamps via `toc` `start-date` while skipping the first 3 s ramp of each window. Net energy per item = `(P_work − P_idle) × seconds / count`.

## Reproduce

1. **Requirements**: An iPhone with A17 Pro or newer running iOS 27, Xcode 27 (with Metal Toolchain), and `mlx-swift 0.32.3`.
2. **Code & weights**:
   - 0.8B quantization, Core AI tree export & benchmark scripts: [luokelabs/qwen3.5-0.8b-ane](https://github.com/luokelabs/qwen3.5-0.8b-ane) (`quant/gptq.sh`, `export/tree_build.py`, `check.py`, `tidy.py`)
   - Prebuilt ANE weights: [luokelabs/Qwen3.5-0.8B-Base-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3.5-0.8B-Base-CoreAI-ANE) (`lut4_c3p` tree-entry build + FP16 embeddings, ready for `hf download`), [luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE)
   - Swift Core AI real-time speech reference: [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)
   - Upstream models: [Qwen/Qwen3.5-0.8B-Base](https://huggingface.co/Qwen/Qwen3.5-0.8B-Base), [Qwen/Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B)
   - Core AI graph builder & Swift bridge reference: [Anemll/anemll-forge](https://github.com/Anemll/anemll-forge)
3. **Export & verify Qwen3.5-0.8B tree ANE vs. MLX GPU**:
   - Export `Qwen3.5-0.8B-Base` as a 3×8-layer 4-bit Core AI tree build (skipping `T=1`/`T=16`, loading `t2/t8/p64` at runtime, splitting the head into 8 partitions with `pm`); run full-entry parity check against `t8` on device first.
   - Export 4-bit group-64 MLX weights for GPU with Gated DeltaNet state snapshot/restore and an explicit MLX cache cap (64–256 MB).
   - Export upstream `Qwen3-ASR-1.7B` following our [previous recipe](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) for Core ML encoder and matched Core AI / MLX decoders.
4. **Unplugged whole-device power trace**:
   - Install over USB and run one warm-up pass so the ~88 s one-time ANE compile settles into disk cache before timing.
   - Unplug USB, keep the phone unlocked and awake, and start recording from Mac:
     ```bash
     xcrun xctrace record --instrument "Power Profiler" --device <UDID> --all-processes --time-limit 900s --output power.trace
     ```
   - Launch benchmarks via `xcrun devicectl device process launch --console` (exiting on completion so `--console` returns), log ISO wall-clock window boundaries, and export `SystemPowerLevel` to compute net joules above steady idle.

## Limitations

1. **Small English-only test set**: Measurements use four 4.1–9.4 s English utterances (25.25 s/round; 24 runs over 6 rounds) designed to test self-correction, fillers, repeats, and number formatting plus hardware efficiency—they do **not** measure general cleanup accuracy across Chinese, code-switching, or long (>15 s) dictation.
2. **Single device & non-cold-soaked thermals**: All phone numbers come from one iPhone 17 Pro Max (A19 Pro 12 GB) without cold-soaking or locked screen brightness. While the final full-ANE and full-GPU runs were recorded back-to-back with matching idle floors (0.49 W vs. 0.51 W), other chips (A17 Pro / A18 Pro) may scale differently.
3. **~10%–20% absolute power uncertainty**: Power Profiler records battery drain rate (`%/h`), converted via an approximate 19 Wh capacity; absolute watts/joules carry ~10%–20% estimation error, though relative within-trace ratios (33%–63% savings) are reliable. Each power trace was recorded once.
4. **Minor harness differences between isolated and E2E runs**: Isolated 0.8B latency used the original few-shot prompt (and the isolated GPU latency run lacked the 256 MB MLX cache cap added later for power/memory). The final E2E run added non-CJK ASCII punctuation normalization and the single question-example tweak, and did not reuse ASR prompt prefixes across passes (identical across ANE and GPU within that run).
5. **Lock-screen background & >10 min endurance not re-tested**: Our [previous article](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) already confirmed that only ANE continues running after iOS screen lock (GPU is killed within ~15 s); we did not separately measure screen-off power or 10+ minute thermal endurance for the combined ASR + 0.8B full-ANE pipeline.

## Changelog

- 2026-12-23: Corrected the Core ML setting of the ASR-1.7B encoder on the ANE side in Method: it was `.cpuAndNeuralEngine`, not `.all` as first written. No measurements changed.
- 2026-12-22: Refocused structure and figures around `Qwen3.5-0.8B` spoken-text cleanup on iPhone ANE (tree-entry mechanics, four-tier ablation, 63% energy savings, and breaking the live streaming "half-ANE power trap").
- 2026-12-21: First version covering matched 4-bit Qwen3-ASR-1.7B + Qwen3.5-0.8B isolated latency, 60-second sustained whole-device energy, and three-stage real-time streaming benchmarks on iPhone 17 Pro Max (A19 Pro 12 GB).
