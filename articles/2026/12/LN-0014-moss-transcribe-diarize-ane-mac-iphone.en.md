---
id: LN-0014
title: "Running MOSS-Transcribe-Diarize on Mac and iPhone ANE"
subtitle: "End-to-end 0.9B speech diarization: 30% faster and 31% less energy on iPhone ANE; faster on M6 GPU, 39% less energy on M6 ANE."
date: 2026-12-23
updated: 2026-12-23
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Speech, Quantization, Decoding, Memory and caching]
models: [MOSS-Transcribe-Diarize, WeSpeaker-ResNet34-LM]
hardware: M6 32 GB
sources:
  - https://github.com/luokelabs/moss-transcribe-diarize-ane
  - https://huggingface.co/luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE
  - https://huggingface.co/OpenMOSS-Team/MOSS-Transcribe-Diarize
  - https://github.com/luokelabs/roundtable-demo
  - https://github.com/luokelabs/luoke-bench
  - https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone
  - https://github.com/Anemll/anemll-forge
  - https://github.com/ml-explore/mlx
  - https://github.com/ml-explore/mlx-swift
  - https://github.com/wenet-e2e/wespeaker
  - https://developer.apple.com/documentation/coreai
supersedes: []
datasets: [luoke-bench-voice-300]
cover: ../../../assets/LN-0014/cover.svg
lang: en
summary: "We ported the 0.9B end-to-end speech transcription and diarization model MOSS-Transcribe-Diarize to the Apple Neural Engine (ANE) on Mac (M6 32 GB) and iPhone 17 Pro Max (A19 Pro 12 GB) for a matched comparison against MLX GPU. Speed flips by device: on iPhone, ANE is 30% faster on short utterances (177 vs 253 ms) and uses 31% less streaming net energy (2.88 vs 4.18 J/s); on M6, GPU wins latency across every stage (226 vs 347 ms on 26 s dialogs) while ANE saves 39% net energy and frees the GPU. With full 8-bit compression (1.40 GB), a 75 s sliding window, and a 13 MB voiceprint model, ANE runs a 10-minute unplugged iPhone roundtable soak without thermal throttling (1.00 → 1.05 s updates, 41% less net energy per update at 8.2 vs 13.8 J, 1.65 GB peak memory), while GPU hits serious throttling at minute 5 and slows ~2.5× (0.97 → 2.45 s). Code, Swift runtime, and pre-converted weights are now public."
---

> This is a research note from Luoke Labs evaluating end-to-end porting of [OpenMOSS-Team/MOSS-Transcribe-Diarize](https://huggingface.co/OpenMOSS-Team/MOSS-Transcribe-Diarize) (0.9B, Apache-2.0) to the Apple Neural Engine (ANE) on Mac and iPhone, measuring latency, power, thermals, memory boundaries, and multi-speaker meeting integration. Export scripts, benchmarks, and the standalone Swift runtime are open-sourced at [luokelabs/moss-transcribe-diarize-ane](https://github.com/luokelabs/moss-transcribe-diarize-ane), and pre-converted ANE / GPU model weights are published on [Hugging Face](https://huggingface.co/luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE); for our earlier pure-ASR ANE study on Qwen3-ASR-1.7B, see [Running Qwen3-ASR-1.7B on Mac and iPhone ANE](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone).

## Conclusions

- **Same model, opposite speed winners by device — ANE for iPhone, workload-dependent on M6**: Under an apples-to-apples setup (distilled 8 / 20 / 30 s encoder windows, streaming draft re-alignment, and up to 64-token draft verification on both sides), **iPhone 17 Pro Max** ANE beats GPU by **30%** on short utterances (**177 vs 253 ms**), stays steadier on dialogs (619 vs 644 ms; p90 1,121 vs 1,853 ms), and cuts streaming net energy per audio second by **31%** (**2.88 vs 4.18 J**). On **M6 32 GB**, the GPU is faster across encoding, prefill, and decoding (**104 vs 114 ms** on short clips; **226 vs 347 ms** on 26 s dialogs), leaving ANE's advantage squarely in **39% lower net energy** (**23.4 vs 38.6 J/item**), 37% lower whole-machine power (23.3 vs 37.2 W), and zero GPU contention.
- **Why Qwen3-ASR-1.7B beat the M6 GPU by 1.8× while MOSS does not**: Model architecture drives the difference. Qwen3-ASR-1.7B pairs a native **8 s chunked encoder** (completed chunks freeze so both encoder features and audio KV rows are reused across drafts) with a **1.7B decoder** (where single-token ANE matches GPU). MOSS pairs a **Whisper-medium 30 s global bidirectional encoder** (every new second shifts all prior frames, preventing >90% of prompt rows from being reused, and taking 142 ms on M6 ANE) with a small **0.6B decoder** (5.9 ms/token on M6 GPU vs 7.9 ms on ANE due to fixed dispatch and KV-read overhead).
- **Full 8-bit ANE in the iPhone roundtable: >1 GB less memory, zero thermal slowdown over 10 minutes, and 41% less energy per update**: Although multi-function Core ML packages deduplicate weights on disk, each activated fp16 window still wires ~610 MB on ANE; holding only the active window cuts benchmark peak memory from **2.69 / 2.79 GB down to 1.70 / 1.77 GB**. Quantizing the short-window encoder and embeddings to 8-bit (bundle **1.87 → 1.40 GB**, near GPU's 1.32 GB), extending the decoder to **CAP 2048 (75 s sliding window)**, and adding a 13 MB `WeSpeaker-ResNet34-LM` voiceprint brings ANE to parity with 120 s GPU on speaker tracking (8/8 roundtable, 7/8 quiz show, 7/8 8-language) at **1.63–1.65 GB** peak memory (>1 GB below GPU). In a **10-minute unplugged soak**, GPU hits serious throttling (level 2) at minute 5 and slows from 0.97 s to **2.45 s**, while ANE stays steady at **1.00 → 1.05 s**, completes 52% more updates (**428 vs 282**), and cuts net energy per update by **41%** (**8.2 vs 13.8 J**).

## Data

Full summary metrics are in [benchmarks.csv](../../../data/LN-0014/benchmarks.csv). Below we present the matched cross-device comparison, per-stage latency breakdown, architectural contrast with Qwen3-ASR-1.7B, engineering ablations, unplugged iPhone power measurements, and roundtable demo integration results.

### 1. Matched Mac (M6 32 GB) and iPhone 17 Pro Max Comparison

![Cross-device reversal: streaming latency and net energy on iPhone vs M6](../../../assets/LN-0014/fig1-device-reversal-en.svg)

Both backends run the identical streaming protocol (one request per second on audio so far, previous output ids as draft, up to 64 verified tokens per forward) and the same 8 / 20 / 30 s encoder weights. ANE runs with one-encoder-at-a-time and the shared-weight 3-CAP decoder. Accuracy on M6 is evaluated on 300 real-speech clips from `luoke-bench` (original fp32 reference: 93.90%) plus 24 spliced multi-speaker dialogs; iPhone uses a 16-item balanced subset.

| Streaming final metrics (median) | iPhone ANE | iPhone GPU | M6 ANE | M6 GPU |
|---|---:|---:|---:|---:|
| Short utterance p50 / p90 (ms) | **177 / 258** | 253 / 347 | 114 / 230 | **104 / 164** |
| 26 s dialog final p50 (ms) | **619** | 644 | 347 | **226** |
| Short utterance char accuracy (%) | 93.1 | 93.1 | 93.61 | 93.74 |
| Multi-speaker dialog CER / cpCER (%) | — | — | 2.15 / 6.22 | 2.15 / 6.22 |
| Whole-device average power (W) | **7.48** | 8.09 | **23.3** | 37.2 |
| Net energy (idle subtracted) | **2.88 J/s** | 4.18 J/s | **23.4 J/item** | 38.6 J/item |
| Working memory p50 / peak (GB) | 1.67 / 1.70 | **1.19 / 1.40** | **1.60 / 1.77** | 1.81 / 2.80 |
| First load / compile time (s) | 82 | **4** | 1.7 | 1.7 |

Notes:
- Do not compare absolute figures across devices: test counts (16 vs 324 items), memory metrics (iPhone App `phys_footprint` vs M6 system wired delta; M6 process RSS is 0.50 GB ANE vs 2.55 GB GPU), and energy units (per audio second on iPhone vs per item on M6; gross M6 energy including 7.24 W idle is 34.0 vs 47.9 J/item) differ. Compare ANE vs GPU within each device.
- On M6, speaker-count accuracy across the 24 dialogs matches the fp32 reference identically on both backends (23/24, start-time MAE 0.37 s); on iPhone, plain text matches M6 ANE on 16/16 items.

### 2. Per-Stage Breakdown: Why iPhone and M6 Diverge

![Per-stage latency breakdown on 26 s multi-speaker dialogs](../../../assets/LN-0014/fig2-stage-breakdown-en.svg)

Breaking down the final request of a 26 s multi-speaker dialog into **audio encoding, prompt prefill, and draft decoding** (median ms):

| 26 s dialog final stage (p50) | iPhone ANE | iPhone GPU | M6 ANE | M6 GPU |
|---|---:|---:|---:|---:|
| Audio encoder (30 s window, ms) | 260 | **187** | 142 | **80** |
| Prompt prefill (~420 rows, ms) | 144 | **113** | 77 | **41** |
| Draft decode (~135 tokens, width 64, ms) | **204** | 339 | 128 | **96** |
| No-draft single-token decode (ms/token) | — | — | 7.9 | **5.9** |

- **M6 GPU wins every stage of equal work**: On M6, the GPU is 1.8× faster on 30 s encoding, ~2× faster on prefill (10.4k vs 5.4k rows/s), 1.3× faster on single-token decode, and 1.2× faster per 64-wide verification forward (15.2 vs 18.3 ms). An earlier M6 run showed ANE ahead on short utterances (113 vs 146 ms) only because the GPU still padded audio to 30 s (80 ms vs 33 ms on ANE's 8 s window); once the GPU loaded the same distilled short-window weights, it pulled ahead at 104 ms.
- **iPhone ANE wins on decode and short clips**: With far less mobile GPU bandwidth, iPhone GPU decoding on 26 s dialogs slows to 339 ms vs 204 ms on ANE (66% slower), and on short streaming clips ANE leads across encoding (49 vs 66 ms), prefill (44 vs 85 ms), and decode (70 vs 104 ms).

### 3. Architectural Contrast: MOSS (0.9B) vs Qwen3-ASR-1.7B on M6

Both models were benchmarked on the same M6 32 GB class of hardware. Why did Qwen3-ASR-1.7B in [LN-0008](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) run ~1.8× faster on ANE while MOSS favors the GPU?

| Dimension (M6 32 GB) | Qwen3-ASR-1.7B (ANE 1.8× faster) | MOSS-Transcribe-Diarize 0.9B (GPU faster) |
|---|---|---|
| Decoder size & 1-token latency (ANE / GPU, ms) | 1.7B: 13.5 / 13.3 | 0.6B: 7.9 / 5.9 |
| Encoder window & latency (ANE, ms) | Native 8 s chunks (19 with reuse) | Whisper 30 s global (142) |
| Cross-draft audio KV reuse | High (completed 8 s chunks freeze) | Negligible (~10% static text only) |
| Output format & typical forwards | Plain text, ~4 calls/request | `[time][S01]` tags, ~20.8 calls/dialog |
| Decoder quantization | 4-bit GPTQ + `down_proj` INT8 | Per-channel INT8 (3-CAP shared) |

This clarifies a practical rule for Apple Silicon: **larger decoders and locally chunked, reusable encoders let ANE beat even desktop GPUs on latency; small decoders paired with global re-encoded windows lose to desktop GPUs on raw speed, making ANE primarily a power-saving and GPU-offloading play on Mac—while remaining a clear speed, battery, and background-execution win on iPhone.**

### 4. Engineering Ablations: From Initial Port to Default Config

![M6 ANE latency progression and peak memory savings via one-encoder-at-a-time](../../../assets/LN-0014/fig3-memory-optimization-en.svg)

The first working M6 ANE port ran at 241 ms on short clips, 1,270 ms on dialogs, and +3.1 GB wired memory. Five targeted changes closed the gaps:

| Optimization | Before | After | Accuracy & trade-offs |
|---|---:|---:|---|
| 1. Shared weights across 3 KV caps 256/512/1024 (M6) | 3.1 GB | **1.7 GB** | Disk 1.8 → 0.6 GB; short p50 +8 ms (239 → 247 ms), 300/24 identical text |
| 2. 30 s encoder SmoothQuant + partial W8A8 (M6) | 157 ms | **143 ms** | 120/146 linears int8, `fc2`/adaptor fp16; accuracy 93.74% → 93.72% |
| 3. Distilled 8+20 s short windows (M6 short / net J) | 238 ms / 28.3 J | **131 ms / 16.5 J** | Accuracy 93.72% → 93.61% (single 20 s window reaches 93.88%) |
| 4. Streamed dialogs + draft re-alignment (M6 ANE) | 1,260 ms | **346 ms** | Lossless greedy verification; forwards 73.5 → 20.8 |
| 5. One encoder at a time (iPhone / M6 peak memory) | 2.69 / 2.79 GB | **1.70 / 1.77 GB** | Switch reload +60–145 ms (iPhone) / +40–70 ms (M6) |

Key pitfalls uncovered along the way:
- **Re-tokenizing text drafts silently broke every draft**: MOSS emits `]` followed by `[S`, whereas re-tokenizing the string merges them into `][` and `S`, breaking draft verification at token 5 on every call. Passing the previous output **token ids** fixed this immediately.
- **0.01 s timestamp jitter invalidated entire drafts**: Between consecutive streaming passes, a single digit shift (`[12.02]` vs `[12.03]`) caused strict prefix matching to discard the rest of the draft. Allowing single-token substitutions and searching within `[j-6, j+8]` for the last 2/1 output tokens restored alignment with zero loss in greedy equivalence, cutting M6 ANE dialog latency by 73%.
- **Multi-function Core ML packages do not share resident ANE memory**: Packing 4 / 8 / 12 / 20 s windows into one `.mlmodelc` deduplicated disk storage to 599 MB, yet 100 ms footprint tracing showed every active window function still wired its own ~610 MB fp16 copy on the ANE. Explicitly releasing the previous window before loading the next cut iPhone peak memory from 2.69 GB to 1.70 GB (matching a single 12 s window's 1.71 GB peak without giving up 20 ms on short clips).

### 5. Unplugged iPhone 17 Pro Max Power & Memory Verification

To confirm that swapping encoders on demand does not erode battery gains, we ran 6 alternating unplugged Power Profiler windows (2 passes per config in mirrored order, net energy normalized per audio second after subtracting idle):

| iPhone 17 Pro Max (6-run mirrored avg) | ANE one-encoder (default) | ANE all-held | GPU (MLX Swift) |
|---|---:|---:|---:|
| Streaming: net energy per audio second (J/s) | **2.88** | 2.90 | 4.18 |
| Streaming: whole-phone power (W) | **7.48** | 7.62 | 8.09 |
| Offline: net energy per audio second (J/s) | **0.58** | 0.57 | 0.72 |
| Offline: whole-phone power (W) | **7.33** | 7.41 | 8.60 |
| Streaming memory p50 / peak (GB) | **1.67 / 1.70** | 2.67 / 2.69 | 1.19 / 1.40 |

Encoder-swap energy overhead is within 1%–2% (smaller than the ~5% run-to-run variance) while saving ~1 GB of peak memory. Compared with GPU, ANE saves **31%** net energy in streaming mode and **19%** offline.

### 6. iPhone Roundtable Integration: Full 8-Bit ANE (75 s) vs GPU (120 s)

![End-to-end MOSS-Transcribe-Diarize ANE and multi-speaker roundtable pipeline](../../../assets/LN-0014/fig4-architecture-roundtable-en.svg)

Moving MOSS from 26 s clips into our live multi-speaker meeting prototype (`roundtable-demo`) surfaced four real-world failure modes:
1. **Losing returning speakers**: On our 5-language, 8-speaker roundtable clip, MOSS separated all 8 first turns cleanly, but assigned new IDs on 7 of 8 returning turns—splitting 8 people into 15 (45.0% DER).
2. **Japanese/Korean romanization**: When preceded by Latin-script languages such as German, MOSS wrote subsequent Japanese and Korean utterances in Latin letters (27.2% WER on the 8-language clip), even though it transcribed them accurately in isolation.
3. **Latency blow-up on long recordings**: Re-transcribing a 120 s sliding window every second hit worst-case updates of **16.5 s** on iPhone GPU.
4. **Initial ANE capacity and bundle size**: The initial CAP 1024 decoder held only ~1 minute, and 16-bit short windows plus embeddings inflated the ANE bundle to **1,868 MB** (vs 1,323 MB for GPU).

Four combined upgrades brought both **full 8-bit ANE** and **GPU** cleanly into the iPhone roundtable app:
- **Lightweight voiceprint + cross-window identity carry-over**: Converted `WeSpeaker-ResNet34-LM` to a 13 MB Core ML model (0.9999 cosine vs PyTorch; 20–80 ms on CPU) with a **2.2 s** new-speaker threshold and sticky seat numbering. Carrying speaker mappings across 75 s window cuts and refusing to split speakers with <1.5 s solo speech (or empty voiceprints under overlap) lifted 75 s ANE quiz-show first-turn accuracy from **4/8 back to 7/8** (matching 120 s GPU).
- **Script repair + 25 s incremental rewrite**: Re-transcribe finished utterances in isolation when anomalously romanized (cutting 8-language WER from 27.2% to 1.6% / 4.2%); reuse finalized prefix tokens older than 25 s during live updates, running a full check only on window freeze or stop.
- **CAP 2048 extension + full 8-bit ANE compression + startup pre-warm**: Extended the shared decoder to `CAP 1024 + 2048` for a **75 s sliding window**; quantized the 8 / 20 s short-window encoder to per-channel INT8 (628 → **314 MB**, ~2% error) and embeddings to per-row INT8 (311 → **156 MB**, 1.8% avg error), shrinking the ANE bundle from **1,868 MB to 1,399 MB (−25%)**; and pre-compiled all three encoder windows at launch to eliminate mid-session 10–15 s compile stalls.

| iPhone 17 Pro Max roundtable tests | GPU 120 s (spk / DER / WER) | **ANE 8-bit 75 s (spk / DER / WER)** | Update p50 / p90 / max (ANE vs GPU, s) | Peak memory (ANE vs GPU, GB) |
|---|---|---|---|---|
| Roundtable sample (5 langs, 8 spk) | 8/8 / 8.0% / **3.9%** | **8/8 / 7.3%** / 5.2% | 1.05 / **1.73 / 4.67** vs 1.00 / 1.86 / 8.19 | **1.64** vs 2.85 |
| English quiz show (heavy overlap, 8 spk) | 7/8 / 8.9% / **7.8%** | **7/8 / 8.9%** / 8.8% | **0.93 / 1.53 / 3.88** vs 1.12 / 2.12 / 6.29 | **1.64** vs 2.66 |
| 8-language synthetic (8 spk) | 7/8 / **14.2% / 1.6%** | 7/8 / 14.7% / 4.2% | **0.85 / 1.83 / 4.00** vs 1.02 / 3.96 / 8.25 | **1.63** vs 2.64 |
| 4 real Chinese long clips (9–11 spk, Mac) | All right / 15.7% / — | — | — | — |

The trade-off on iPhone is now crisp:
- **8-bit ANE wins on stability, memory, and tail latency**: All three shorter runs stayed at `thermal 0`, peak memory held steady at **1.63–1.64 GB** (**1.0–1.2 GB less** than GPU), and worst-case updates took 48%–62% as long as on GPU (3.88–4.67 s vs 6.29–8.25 s), with lower p90 as well (1.53–1.83 s vs 1.86–3.96 s, close on the roundtable sample).
- **120 s GPU keeps a small WER edge**: Combining a 75 s window with 8-bit compression adds 1.0–2.6 percentage points of WER vs 120 s GPU (5.2% vs 3.9%, 8.8% vs 7.8%, 4.2% vs 1.6%), though both still dramatically outperform the separate-diarizer baseline under heavy overlap (22.2% WER, 17.6% DER on the quiz show).

### 7. 10-Minute Unplugged Soak: Thermal Throttling & Energy per Update

![iPhone 17 Pro Max 10-minute unplugged soak power and update latency](../../../assets/LN-0014/fig5-phone-soak-en.svg)

To test sustained thermals and efficiency on battery, we ran a continuous 10 min 11 s multi-speaker recording on an **unplugged iPhone 17 Pro Max** (fixed brightness, Wi-Fi, single app toggling ANE vs GPU) in the sequence `2 min idle → 10 min ANE → 3 min cooldown → 10 min GPU → 2 min idle`, recording Power Profiler alongside memory and thermal state:

| 10-minute unplugged soak (iPhone 17 Pro Max) | **ANE 8-bit (75 s)** | GPU MLX (120 s) |
|---|---:|---:|
| Average power / battery drain | **6.32 W (33.2 %/h)** | 6.67 W (35.1 %/h) |
| Minute 1 → 10 power (W) | **5.45 → 6.44** | 8.89 → 5.72 |
| Thermal transitions (s) | **497 s to level 1** | 66 s to level 1 / 295 s to level 2 |
| Update p50 (start → end, s) | **1.00 → 1.05** | 0.97 → 2.45 |
| Update p50 / p90 / max (s) | **1.03 / 1.97 / 15.2** | 1.37 / 4.53 / 19.2 |
| Completed updates / updates >5 s | **428 / 5** | 282 / 25 |
| Net energy per update (idle subtracted, J) | **8.2** | 13.8 |
| Peak memory (GB) | **1.65** | 2.69 |

This 10-minute soak highlights a classic mobile trap hidden by average watts alone:
- **Average power looks only 5% apart (6.32 vs 6.67 W) because the GPU thermally throttled after 5 minutes**: GPU power opened at **8.89 W**, hit thermal level 1 at 66 s and serious level 2 at 295 s, then fell to **5.72 W** as the phone throttled—slowing 2-minute median updates ~2.5× (0.97 → **2.45 s**) and completing only 282 updates.
- **ANE stays flat and cuts net energy per update by 41%**: ANE remained at `thermal 0` for over 8 minutes (level 1 at 497 s), held 2-minute median latency at **1.00 → 1.05 → 0.99 → 0.98 → 1.05 s**, completed **428 updates** (+52%), and used **8.2 J** net per update vs 13.8 J on GPU (**−41%** after subtracting ~0.6 W idle).
- **Window-cut stall tail diagnosed and tested on both Mac and iPhone**: While ANE had 5× fewer >5 s stalls than GPU (5 vs 25), its worst stall hit **15.2 s** (394 decoder calls, 1,633 tokens) at a 75 s window cut (GPU also saw stalls up to 19.2 s). Trace analysis surfaced four causes: (1) a tokenizer bug where merged `.[` tokens were missed by code checking only standalone `[`, leaving end timestamps unshifted and speaker IDs unmapped across window cuts; (2) sentence-merge misalignment when two draft turns combined into one; (3) uncompensated last-digit timestamp shifts (`4.12` → `4.11`); and (4) occasional model repetition loops (generating up to 4,110 tokens). Testing both "align + loop guard" and "split rewrite" (capped at 80 calls per cut pass without blocking live output) on the same 10-minute clip (75 s window):

| 10-min clip stall fix (75 s window) | Before | Align + loop guard | Split rewrite |
|---|---:|---:|---:|
| iPhone ANE worst update (s) | 15.2 | 13.9 | **3.9** |
| iPhone ANE update p50 / p90 (s) | 1.03 / 1.97 | 1.01 / 1.97 | 1.07 / 2.04 |
| iPhone ANE updates >5 s | 5 | 3 | **0** |
| iPhone ANE total WER (1,628 words, %) | 12.5 | **11.5** | 16.1 |
| Mac GPU worst update (s) | 69.6 | **5.3** | — |
| Mac GPU updates >2 s / total calls | 41 / 17,210 | **12 / 12,732** | — |

Notes:
- **Align + loop guard** cut Mac worst-case latency from 69.6 s (an extreme repetition loop) to **5.3 s** (p50 0.76 → 0.61 s, p90 1.70 → 1.29 s; an intra-sentence repetition guard further cut a reproducing trace from 40.4 to **3.7 s**, with 8-clip scores unchanged), and improved 10-minute iPhone WER from 12.5% to **11.5%** (with quiz show / 8-language max updates down to 3.0 / 3.2 s). However, because ANE text shifts more at cuts than Mac GPU, one 13.9 s stall remained on the 10-minute iPhone clip.
- **Split rewrite** eliminated all >5 s stalls on iPhone, capping the 10-minute worst update at **3.9 s** (quiz show 2.9 s, 8-language 3.1 s), but letting audio advance during split rewrites raised 10-minute spliced WER to 16.1% (Mac saw 10.6% → 12.7%; skipping the cut rewrite entirely degraded multilingual WER to 18.8%). We are now validating a "freeze-snapshot then split-rewrite" variant to keep both <4 s tail latency and low WER; all of these changes are pure Swift scheduling logic and **do not affect the 2.72 GB pre-converted Hugging Face weights**.

## Method

- **Hardware & OS**: Mac mini (M6 32 GB, macOS 27); iPhone 17 Pro Max (A19 Pro 12 GB, iOS 27, battery power); auxiliary MacBook Pro (M3 Pro 36 GB) for Mac roundtable development and mic verification.
- **Models & quantization**: Base model `OpenMOSS-Team/MOSS-Transcribe-Diarize` (BF16, ~1.7 GB).
  - **ANE benchmark package (~1.77 GB, Sections 1–5) & full 8-bit roundtable package (~1.40 GB, Section 6)**: The benchmark build packs the fp16 short-window encoder (599 MB), W8A8 30 s encoder (299 MB), Core AI INT8 3-CAP shared decoder (573 MB), and fp16 `mmap` embeddings (297 MB). The full 8-bit roundtable build quantizes the short-window encoder (314 MB) and embeddings (156 MB) to INT8, extends the shared decoder to `CAP 1024 + 2048` (599 MB), and adds 16 MB for voiceprint + vocab (**1,399 MB** total).
  - **GPU package (~1.32 GB in iOS roundtable)**: 8-bit short-window and 30 s encoders (~674 MB total) + MLX 8-bit (group 64) decoder with tied embeddings (~633 MB) + 16 MB voiceprint/vocab; Sections 1–5 benchmarks shared the exact Core ML encoder files with ANE for parity.
- **Short-window distillation**: Distilled on M6 for 3,000 steps (AdamW, lr `1e-5`) over 50.6 h of speech (Common Voice Chinese: 29,205 clips / 42.05 h; ASCEND: 9,309 clips / 8.56 h), matching a sigmoid-GELU student across 4 / 8 / 12 / 20 / 30 s windows to the fp32 30 s teacher by relative squared error. Because 30 s error degraded after distillation (0.5% → 6.9%), 30 s stays on the original W8A8 weights.
- **Benchmarks & power**:
  - M6: `luoke-bench-voice-300` (AISHELL 150 + Common Voice 100 + ASCEND 50) scored with `score_text`; 24 seeded 2–3 speaker dialogs (22–28 s spliced from AISHELL) scored for CER, optimal-permutation cpCER, speaker-count accuracy, and start-time MAE.
  - iPhone: 16-item balanced subset (4 per voice set + 4 dialogs, 173 streaming requests), 3 reps median.
  - Power: M6 gated for idle and sampled every 0.5 s via SMC `PSTR` / `PP1b` / `PP0b` (7.24 W idle subtracted); iPhone unplugged via Power Profiler converted from %/h using a 19 Wh battery and normalized per audio second to account for throughput differences within fixed 60 s windows.

## Reproduce

All export and quantization scripts, short-window distillation code, benchmark and phone-power parsers, and the standalone Swift package (`MossKit` + `mossbench`) are open-sourced in [luokelabs/moss-transcribe-diarize-ane](https://github.com/luokelabs/moss-transcribe-diarize-ane); pre-converted full 8-bit ANE (`ane/`, 1.40 GB) and GPU (`gpu/`, 1.32 GB) weights are published on [Hugging Face](https://huggingface.co/luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE), so you can run directly without re-distilling:

```bash
git clone https://github.com/luokelabs/moss-transcribe-diarize-ane && cd moss-transcribe-diarize-ane
hf download luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE --local-dir models/hf
cd swift && xcodebuild -scheme mossbench -destination platform=macOS -configuration Release -derivedDataPath .build/dd build
.build/dd/Build/Products/Release/mossbench ../models/hf/ane meeting.wav out.json 1 75 25 ane
```

1. **Open-source code, pre-converted weights & upstream dependencies**:
   - Export scripts & Swift runtime: [luokelabs/moss-transcribe-diarize-ane](https://github.com/luokelabs/moss-transcribe-diarize-ane) (includes full `docs/results.md` and `docs/engineering_notes.md`)
   - Pre-converted ANE / GPU weights: [luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE](https://huggingface.co/luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE) (44 files, 2.72 GB total)
   - Upstream model weights: [OpenMOSS-Team/MOSS-Transcribe-Diarize](https://huggingface.co/OpenMOSS-Team/MOSS-Transcribe-Diarize)
   - Speaker embedding model: [WeSpeaker ResNet34-LM](https://github.com/wenet-e2e/wespeaker)
   - Voice benchmark: [luokelabs/luoke-bench](https://github.com/luokelabs/luoke-bench)
   - Roundtable app & Core AI bridge references: [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo), [Anemll/anemll-forge](https://github.com/Anemll/anemll-forge)
2. **Encoder export (Core ML)**:
   - Export the 24-layer Whisper-medium encoder + 4× time merge + `VQAdaptor` as one module, replacing every GELU with `x * sigmoid(1.5957691216057308 * (x + 0.044715 * x^3))`.
   - Apply SmoothQuant (α=0.5 folded into LayerNorm and `v_proj`) and W8A8 activation quantization (`calibration_op_group_size=64`) to `q/k/v/o/fc1` on the 30 s encoder while keeping `fc2` and adaptor in fp16.
   - Distill short windows before exporting as a multi-function `.mlmodelc`, and release inactive windows on switch to control resident ANE memory.
3. **Decoder export (Core AI)**:
   - Export the 28-layer Qwen3-0.6B decoder as 4 chunks × 7 layers + 4-part head in per-channel INT8 with 128× static scaling on `down_proj` and max-normalized RMSNorm.
   - Pack `v1`/`v8` entries for CAP 256 / 512 / 1024 plus `p64@1024` into a single 7-entry shared-weight package.
   - Pass previous output token ids as drafts and implement re-aligning verification (single-token substitution + local `[j-6, j+8]` 2/1-token lookup).

## Limitations

1. **Balancing window-cut tail latency and WER is still being finalized**: "Align + loop guard" reduced Mac worst-case latency to 5.3 s and improved 10-minute iPhone WER from 12.5% to 11.5%, yet left one 13.9 s iPhone ANE cut stall; adding "split rewrite" cut iPhone worst-case latency to **3.9 s** with zero >5 s stalls, but raised 10-minute WER to 16.1%. A snapshot-then-split-rewrite variant is under validation before pushing the Swift update (none of these runtime changes affect the published Hugging Face weights).
2. **10-minute unplugged soak caveats**: Each backend ran once, and GPU ran second with mild residual warmth (briefly thermal level 1 at t=0, dropping to 0 at 12 s before climbing); the two shipping builds also use different window lengths (75 s vs 120 s). A reversed-order (GPU-first) re-run is pending.
3. **Small WER / cold-compile trade-offs and untested mobile scenarios**: Combining a 75 s window with 8-bit compression adds 1.0–2.6 percentage points of WER vs 120 s GPU, and first-launch compilation takes ~71–140 s (1–2 s thereafter). ANE background/lock-screen execution, live iPhone microphone capture, 30–60 minute meetings, and speaker audio playback checks have not yet been tested.
4. **iPhone short-clip sample size and power estimation error**: Sections 1 and 5 use a 16-item subset with precomputed audio features excluded from latency; Power Profiler watt conversion from %/h carries ~10%–20% absolute uncertainty (relative comparisons on the same phone remain reliable).
5. **M6 driver overhead, cold rebuild from scratch, and edge cases**: On M6, the Python ANE driver drew 8.65 W on the CPU rail (vs 4.65 W on GPU); porting to Swift should lower total power. While users can now download pre-converted weights directly from Hugging Face, a full cold rebuild from an empty directory (including ~3 h short-window distillation) has not yet been run end-to-end. 4-bit accuracy on the 0.6B decoder is unmeasured; synthetic macOS Japanese and Korean voices in the 8-language clip still merge into one speaker (7/8); and low free disk space (≤12 GB) triggers macOS Core ML / Core AI cache eviction.

## Changelog

- 2026-12-23: First version covering matched M6 (32 GB) and iPhone 17 Pro Max (A19 Pro 12 GB) ANE vs GPU benchmarks for MOSS-Transcribe-Diarize, one-encoder-at-a-time memory optimization, architectural comparison against Qwen3-ASR-1.7B, multi-speaker roundtable integration, 10-minute unplugged iPhone thermal/power soak, window-cut stall diagnosis and Mac fix, plus the public release of [luokelabs/moss-transcribe-diarize-ane](https://github.com/luokelabs/moss-transcribe-diarize-ane) and pre-converted weights [luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE](https://huggingface.co/luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE).
- 2026-12-23: Corrected the iPhone short-utterance speedup (177 vs 253 ms is 30%, not 31% as first written) and replaced "roughly half of GPU" in section 6 and figure 4 with the actual figures. No measurements changed.
