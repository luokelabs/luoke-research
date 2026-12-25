---
id: LN-0019
title: "Qwen3-ASR-0.6B 上 ANE：和 GPU 全面实测对比"
subtitle: "643 MB 模型实测：iPhone 与 M6 流式转写 ANE 更快且省电 32%–42%、内存减半，整条转写 GPU 更快"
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
ogDescription: "在 iPhone 17 Pro Max 与 M6 上实测 643 MB Qwen3-ASR-0.6B 跑 ANE 对比 MLX GPU：流式转写 ANE 更快且省电 32%–42%、内存减半，整条转写 GPU 更快。"
lang: zh
summary: "我们将 Qwen3-ASR-0.6B 压缩为 643 MB 全 Core AI 模型，并在 iPhone 17 Pro Max（A19 Pro）与 Mac mini（M6 32 GB）上，用同一套 Swift 基准将其与原生 MLX Swift GPU（8 位与同混合位宽）做了涵盖编码、分档 Prefill、逐字解码、草稿核对、流式/整条转写、内存与整机功耗的完整对比。结果呈现出清晰的分工：边说边转写的流式场景下，ANE 凭借编码快 2.7–4.8 倍、短提示 Prefill 快 1.4–2.8 倍和草稿核对快 1.5–2.4 倍，在两台设备上均更快（手机 59 对 115/141 ms，M6 38 对 52/53 ms）、省电 32%–42%、内存约减半且 CPU 仅占 1/6；离线整条转写因单入口 ANE 每字须算满 64 行，在 M6 上 GPU 明显更快（75–94 对 136 ms），手机上三者接近。同时附上 643 MB 多语种压缩方法、iPhone 15 Plus 17 分钟实测与公开脚本复现验证。"
---

> 这是螺壳实验室的研究性发布：把轻量的 **Qwen3-ASR-0.6B** 压到 643 MB 并全链路迁至 Apple 神经引擎（Core AI ANE）后，我们在 **iPhone 17 Pro Max（A19 Pro）** 与 **Mac mini（M6 32 GB）** 上系统实测了它与原生 **MLX Swift GPU** 在 Prefill、Decode、内存、CPU 与整机功耗上的完整对照。预构建权重已公开在 [luokelabs/Qwen3-ASR-0.6B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3-ASR-0.6B-CoreAI-ANE)，完整制作与评测脚本已开源在 [luokelabs/qwen3-asr-0.6b-ane](https://github.com/luokelabs/qwen3-asr-0.6b-ane)。

## 结论

- **0.6B 上 ANE vs GPU 的结论按场景分化——流式转写 ANE 全面胜出，离线整条转写 GPU 更快**：在同一套 Swift 评测程序下，面对真实**流式转写**（边说边每秒刷新、带上一版草稿），ANE 在 iPhone 17 Pro Max 上说完到定稿仅 **59 ms**（GPU 8 位 **115 ms**、GPU 混合位数 **141 ms**，快约 2 倍），每条净耗电 **4.7 J**（GPU 为 **8.1 / 6.9 J**，省电 **32%–42%**）；在 Mac mini M6 上定稿 **38 ms**（GPU **52 / 53 ms**），净耗电 **6.9 J**（GPU **11.3 / 10.8 J**，省电 **36%–39%**）。同时 ANE 内存峰值仅约一半（手机 **0.60 对 1.29 / 0.99 GB**，M6 **约 0.70 对 1.50 / 1.19 GB**），CPU 占用仅约 1/6（**0.06–0.08 核** 对 **0.40–0.50 核**），300 条中文准确率与 GPU 8 位持平（**94.63% 对 94.93%**，差距在误差范围内）。但在无草稿的**整条离线转写**上，M6 端 GPU 明显更快（**75–94 ms 对 136 ms**），手机端三者基本打平（**202–234 ms**、耗电 **1.9–2.1 J**）。
- **分阶段微基准解释了反转根因**：ANE 的统治区在**8 秒音频编码**（手机 **10.1 对 37.2–48.0 ms**，能耗省 78%–82%）、**短中提示 Prefill（64–256 行）**（手机 **14.9–55.5 对 40.4–95.4 ms**，正好覆盖日常 40–154 行的语音提示）以及**一次核对 64 字草稿**（手机 **18.4 对 43.1–44.0 ms**）；而单 `p64` 入口 ANE 的短板是**逐字解码**——每吐 1 个字都必须算满 64 行（手机 **14.8 对 6.2–10.2 ms/字**，M6 **9.9 对 3.4–5.2 ms/字**），同时在 **≥384 行的长 Prefill** 上 GPU 反超。流式转写把大量工作转化成编码 + 短 Prefill + 草稿核对，恰好踩在 ANE 最强区间。
- **643 MB 全 Core AI 版可稳定跑在 6 GB 内存老机型上，公开脚本可独立复现**：结合无损 8 位词嵌入（165 MB）、4/6/8 位 Core AI 编码器（136 MB）、646 条多语种校准与 `k_proj` 保留 INT8 的解码器（337 MB），整包从 1,287 MB 减半至 **643 MB**，1,500 条中文 **92.51%**（INT8 92.60%）、7 种外语 **92.19%**（INT8 92.76%，0 死循环），接入实时圆桌放到 **iPhone 15 Plus（A16 6 GB）** 上连播 17 分钟零闪退（说话人 + 0.6B 合计约 800 MB）。与我们此前发布的 1.7B 相比，0.6B 手机内存不到其一半（609 对 1,406 MiB）、流式快约四成，适合内存受限机型、多模型并行与长时听写。

## 数据

完整汇总指标见 [benchmarks.csv](../../../data/LN-0019/benchmarks.csv)。下面首先用两节完整解剖 **0.6B 在 ANE 与 GPU 上的分阶段性能、流式/整条端到端延迟、功耗与资源占用**，随后交代 643 MB 压缩与多语种避坑、iPhone 15 Plus 17 分钟长跑（附与 1.7B 的简明定位），以及公开脚本独立复现验证。

### 1. 分阶段解剖：编码、Prefill、逐字解码与草稿核对（iPhone 17 Pro Max & M6）

为了避免把 GPU 测差（此前 1.7B 实测表明，直接拿 Core AI 查表模型跑 GPU 解码会跌到 3.7 字/秒），本次 GPU 对照全部采用苹果官方 **MLX Swift 0.32.3**，编码器与解码器均跑在 GPU 上，并按 MLX 最佳实践关闭多余补零、使用 fast SDPA、开启 `asyncEval` 流水线解码，同时设 `Memory.cacheLimit = 16 MB`。我们用同一套 Swift 基准程序（macOS CLI 与 iOS App）在 **iPhone 17 Pro Max（A19 Pro 12 GB）** 与 **Mac mini（M6 32 GB）** 上同场对比三个后端：

- **ANE 发布版（Core AI，643 MB）**：已公开的 4/6/8 位混合模型，解码器单 `p64` 入口配 1 行输出头，测试程序启用了主机侧两项无损提速（单字解码走 1 行输出头、草稿核对用单次连续扫描 `amaxRows`，在 M3 Pro 上把草稿核对从 43 ms 压到 22 ms，文字逐字不变）。
- **GPU 8 位（MLX，约 1 GB）**：公开的 `mlx-community/Qwen3-ASR-0.6B-8bit`（fp16 编码器 + 8 位解码器）。
- **GPU 混合位数（MLX，686 MB）**：为公平对比临时转换的同位宽版（普通仿射 g64 量化、未做 GPTQ 校准，不发布；主要看同位宽下 GPU 的速度、内存与功耗上限）。

![0.6B 在 iPhone 17 Pro Max 与 Mac mini M6 上的分阶段耗时：ANE vs GPU](../../../assets/LN-0019/fig1-ane-vs-gpu-stages.svg)

| 分阶段微基准（中位数，ms） | 17 Pro Max：**ANE** | 17 Pro Max：GPU 8 位 | 17 Pro Max：GPU 混合 | M6：**ANE** | M6：GPU 8 位 | M6：GPU 混合 |
|---|---:|---:|---:|---:|---:|---:|
| 编码 8 秒音频 | **10.1** | 37.2 | 48.0 | **6.7** | 18.0 | 22.4 |
| Prefill 64 行 | **14.9** | 41.9 | 40.4 | **10.1** | 17.9 | 17.5 |
| Prefill 128 行 | **28.4** | 56.6 | 54.0 | **19.3** | 24.7 | 23.8 |
| Prefill 256 行 | **55.5** | 95.4 | 93.9 | **37.2** | 40.1 | 39.3 |
| Prefill 384 行 | 82.6 | 75.2 | **72.6** | 55.5 | 30.1 | **28.9** |
| Prefill 447 行 | 97.0 | 88.2 | **86.5** | 64.5 | 36.0 | **35.5** |
| 逐字解码（前文 90，ms/字） | 14.8 | 10.2 | **6.2** | 9.9 | 5.2 | **3.4** |
| 一次核对 64 字草稿 | **18.4** | 44.0 | 43.1 | **13.0** | 19.1 | 18.5 |

这张微基准表把 ANE 和 GPU 的硬件性格照得一清二楚：
1. **ANE 的三大优势区间**：**8 秒音频编码**在手机上快 **3.7–4.8 倍**（10.1 对 37.2–48.0 ms），M6 上快 **2.7–3.3 倍**；**64–128 行短提示 Prefill** 在手机上快 **2.0–2.8 倍**（日常 5–10 秒语音的提示长度集中在 40–154 行，正好落在这里）；**一次性核对 64 字草稿**在手机上仅需 **18.4 ms**（GPU 需 43.1–44.0 ms，快 2.4 倍）。
2. **GPU 的两大优势区间**：首先是**逐字解码**——因为 ANE 为省内存只加载了单个 64 行 `p64` 入口，哪怕只吐 1 个字也要算满 64 行矩阵，导致手机上 ANE 每字 **14.8 ms**，慢于 GPU 8 位（10.2 ms）和 GPU 混合位数（**6.2 ms**，快 2.4 倍）；M6 上差距进一步放大到 **9.9 对 3.4–5.2 ms**（GPU 快 2–3 倍）。其次是 **≥384 行的长 Prefill**，GPU 吞吐优势开始反超（M6 上 447 行 35.5–36.0 ms 对 ANE 64.5 ms）。
3. **一项待查的 GPU 256 行异常**：在 iPhone 和 M6 两台设备上，MLX GPU 跑 **256 行 Prefill 竟然慢于 384 行**（iPhone 95.4 对 75.2 ms，M6 40.1 对 30.1 ms），可稳定复现但尚未深查根因；下文能耗测试里的 Prefill 项正好取 256 行，因此该单项能耗对 GPU 偏不利。

### 2. 端到端对决：流式转写 vs 整条转写，以及能耗、内存与 CPU

将上述微基准放进真实语音负载后，**流式转写（边说边约每秒刷新一次、带上一版草稿）**与**整条离线转写（录完无草稿一次吐字）**立刻走出两条截然不同的曲线：

![iPhone 17 Pro Max 与 Mac mini M6 端到端延迟、单条净耗电与系统资源对比](../../../assets/LN-0019/fig2-ane-vs-gpu-e2e-energy.svg)

| 端到端与系统指标（中位数 / 两轮均值） | 17 Pro Max：**ANE** | 17 Pro Max：GPU 8 位 | 17 Pro Max：GPU 混合 | M6：**ANE** | M6：GPU 8 位 | M6：GPU 混合 |
|---|---:|---:|---:|---:|---:|---:|
| 首字延迟 TTFT（24 条×2，ms） | **41** | 85 | 104 | **27** | 38 | 39 |
| **流式转写，说完到定稿（24 条×2，ms）** | **59** | 115 | 141 | **38** | 52 | 53 |
| 整条转写（24 条×2，ms） | 258 | 234 | **208** | 168 | 114 | **89** |
| **整条转写（300 条中文，ms）** | 213 | 234 | **202** | 136 | 94 | **75** |
| 内存峰值（GB） | **0.60** | 1.29 | 0.99 | **0.70** | 1.50 | 1.19 |
| CPU 占用（300 条，核） | **0.06** | 0.43 | 0.42 | **0.08** | 0.40 | 0.50 |
| 能耗：编码 8 秒音频（J） | **0.08** | 0.36 | 0.44 | **0.12** | 0.46 | 0.57 |
| 能耗：Prefill 256 行（J） | **0.35** | 0.70 | 0.68 | **0.54** | 1.22 | 1.16 |
| 能耗：解码 100 字（J） | 10.5 | 8.9 | **5.3** | 14.5 | 10.0 | **7.9** |
| **能耗：整条转写，平均 6.3 s（J/条）** | 2.0 | 2.1 | **1.9** | 3.2 | 3.0 | **2.8** |
| **能耗：流式转写，平均 6.3 s（J/条）** | **4.7** | 8.1 | 6.9 | **6.9** | 11.3 | 10.8 |
| 满载整机功耗范围（W） | 6.7–8.0 | 6.2–8.9 | 6.8–8.6 | **23–27** | 28–39 | 31–38 |
| 300 条中文准确率（统一简体，%） | 94.63 | **94.93** | 88.08 | 94.63 | **94.93** | 88.08 |

从表里可以提炼出四个落地选型结论：
1. **流式语音输入，两台设备都选 ANE**：流式听写每 1 秒刷新一次，绝大多数计算花在重新编码当前窗、短提示 Prefill 以及一次核对上版草稿，几乎不走逐字解码。因此手机上 ANE 说完到定稿只需 **59 ms**（比 GPU 8 位快近 1 倍、比 GPU 混合快 2.4 倍），每条净耗电 **4.7 J**（比 GPU 省 **32%–42%**）；M6 上定稿 **38 对 52–53 ms**、每条净耗电 **6.9 对 10.8–11.3 J**（省 **36%–39%**）。
2. **整条离线转写，M6 选 GPU，手机看内存与并发**：整条转写没有草稿可核对，必须从头逐字吐出，ANE 每字算 64 行的短板被放大——解码 100 字耗电 **10.5 / 14.5 J**，接近 GPU 混合位数版（**5.3 / 7.9 J**）的两倍。结果是 M6 上 GPU 整条转写快了将近一倍（**75–94 对 136 ms**，耗电略低 2.8–3.0 对 3.2 J）；手机上因为 ANE 编码与首字优势抵消了逐字短板，整条速度（**213 对 202–234 ms**）与耗电（**2.0 对 1.9–2.1 J**）三者基本打平。
3. **内存、CPU 与后台边界，ANE 优势一边倒**：ANE 内存峰值仅为 GPU 8 位的一半左右（手机 **0.60 对 1.29 GB**，M6 **约 0.70 对 1.50 GB**），CPU 占用仅 **0.06–0.08 核**（GPU 需 0.40–0.50 核做调度与内存管理），且全程释放 GPU 给其他模型或界面；在 iOS 上，ANE 还是锁屏和后台唯一不被系统强杀的推理后端（详见 [前文锁屏实测](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone)）。
4. **准确率与「不做校准的代价」**：三个后端在手机与 M6 上 300 条中文均 300/300 逐条一致。ANE（**94.63%**）与 GPU 8 位（**94.93%**）仅差 0.31 个点（95% CI `[−0.09, +0.73]`，不具统计显著性）。反观未做 GPTQ 的临时 GPU 混合版，虽然位宽与 ANE 一模一样，却在第 `c094` 条陷入无限重复，把总分拖垮到 **88.08%**（剔除该条后三者为 94.98% / 95.29% / 94.67%）——这恰好印证了下文精细校准的必要性。

### 3. 如何把 0.6B 压到 643 MB 且不伤多语种：量化避坑与全 Core AI 改造

要把 0.6B 的 ANE 峰值从最初未压缩版的 **1,256 MiB**（1,287 MB 文件）压到 **609 MiB**（643 MB 文件），且在中文和 7 种外语上都不掉队，我们跨过了四道工程关卡：

![643 MB 压缩路径、FLEURS 7 语种恢复与 k_proj 8 位 KL 消融](../../../assets/LN-0019/fig3-compression-multilingual.svg)

| 0.6B 演进版本 | 嵌入 / 编码 / 解码（MB） | 文件合计（MB） | 中文 1,500 条（简体，%） | 300 条（简体，%） | 7 语种 525 条（%） | 外语死循环 | 17 Pro Max 峰值 / ANE（MiB） |
|---|---:|---:|---:|---:|---:|---:|---:|
| INT8 参考（8 位编码器） | 311 / 192 / 598 | 1,106 | 92.60 | 94.91 | 92.76 | 0 | 1,086 / 951 |
| 原版（INT8 + fp16 编码） | 311 / 373 / 598 | 1,287 | — | 94.89 | — | 0 | 1,256 / 1,123 |
| 早期 4+8 位（仅中文校准） | 311 / 192 / 344 | 852 | 92.04 | 94.43 | **87.41** | **3** | 736 / 601 |
| 方案 A（Core ML `x6` + `d6k8`） | 165 / 136 / 337 | 643 | 92.51 | 94.47 | 92.22 | 0 | 675 / 542 |
| 方案 C（最小，大部分 4 位） | 165 / 109 / 315 | 593 | 92.22 | 94.56 | 91.65 | 0 | 625 / 494 |
| **发布版（全 Core AI `x6` + `cai_d6k8n`）** | **165 / 136 / 337** | **643** | **92.51** | **94.63** | **92.19** | **0** | **609 / 479** |

1. **必须先统一繁简再比压缩，且要引入 1,500 条独立验证集**：早期仅用合成中文校准的 4 位版（852 MB）在 300 条原始分上只低 0.18 点（94.34% → 94.16%），但逐条一看，原版有 11 条输出繁体被判错，压缩后降为 4 条，盖住了专名听错——用 ICU `Hant-Hans` 统一转简体后真实退步为 **−0.46 点**（94.89% → 94.43%）。为跳出 300 条 ±0.5 点的抽样噪声，我们增设了零重叠的 **1,500 条 Common Voice** 验证集。
2. **只测中文会漏掉外语崩盘，`k_proj` 留 8 位是决定性解法**：扩展到 **FLEURS 7 种外语 525 条**后，早期中文校准 4 位版暴跌 **5.35 点**（92.76% → **87.41%**），德/意/日语跌至 80.7%–83.1% 并出现 **3 条无限重复**。逐层敏感度分析锁定了最怕 4 位的 **`k_proj`**：将其保留为 INT8 仅多 15 MB，模拟 KL 偏离立刻减半（**0.081 → 0.038**）；同步把 `down_proj` 压到 6 位省回 22 MB（3 位被 Core AI 打包拒绝，仅支持 2/4/6 位），并用 **646 条多语种+词典真实提示**重新校准后，全部 7 种外语恢复到 **92.19%**、零死循环，1,500 条中文拉回至 **92.51%**（相对 INT8 仅 −0.09 点，95% CI −0.29 到 +0.11）：

| FLEURS 7 种外语（525 条，每语种 75 条） | INT8 参考版 | 早期 4 位（仅中文校准） | 方案 A（Core ML 编码） | **发布版（全 Core AI 643 MB）** |
|---|---:|---:|---:|---:|
| 日语 JA（%） | 90.5 | 83.1 | 89.6 | 89.6 |
| 韩语 KO（%） | 93.7 | 91.6 | 93.3 | 93.2 |
| 英语 EN（%） | 94.8 | 93.3 | 94.4 | — |
| 法语 FR（%） | 90.6 | 88.2 | 90.2 | — |
| 德语 DE（%） | 92.1 | 81.1 | 91.4 | — |
| 西班牙语 ES（%） | 94.6 | 93.3 | 94.6 | — |
| 意大利语 IT（%） | 94.7 | 80.7 | 93.8 | — |
| **7 语种总准确率（%）** | **92.76** | **87.41** | **92.22** | **92.19** |
| 外语无限重复（条） | 0 | **3** | 0 | **0** |

3. **无损 8 位词嵌入 + 编码器全迁 Core AI + `amax + 1e-3` 离线编译修复**：
   - `embed.q8` 直接保留源模型的 8 位形式，展开与 fp16 **0 位差异**，体积 311 → **165 MB**（因按需读盘，只省包体不省内存）。
   - 将 4/6/8 位混合编码器从 Core ML 迁至 **Core AI（`x6.aimodel`，136 MB）** 后，iPhone 17 Pro Max 峰值内存再降 **66 MiB**（675 → **609 MiB**），覆盖重装 App 后首开耗时从 **5.4 s 压到 0.2 s**，平时热加载仅 **0.06 s**（代价是全新首次编译从 52 s 增至 60 s）。
   - 将解码器 RMSNorm 缩放底从 `amax().clamp_min(1e-3)` 改为数学等价的 **`amax() + 1e-3`** 后，解决了 `xcrun coreai-build compile --architecture h18p` 离线编译静默漏掉 ANE 程序的问题，全部 6 个文件均生成 ANE 程序。

### 4. 老机型 iPhone 15 Plus 17 分钟实测，以及与 1.7B 的简明定位

将 643 MB 发布版接入实时多语种会议原型放到 **iPhone 15 Plus（A16 6 GB，iOS 27.3.1，App 上限约 3 GB）** 上连播 **17 分 21 秒** 多人多语种录音，表现非常稳健：

![643 MB 全 Core AI 架构与 iPhone 15 Plus 17 分钟内存实测](../../../assets/LN-0019/fig4-iphone15plus-architecture.svg)

| 实时会议状态（iPhone 15 Plus，A16 6 GB） | App 内存（MB） | 神经引擎 nofootprint（MB） | 合计约（MB） | 距 3 GB 上限余量（MB） |
|---|---:|---:|---:|---:|
| 只加载说话人模型（Core ML，97 MB） | 47 | 98 | 145 | 3,024 |
| + 0.6B 语音识别（Core AI，643 MB） | 171 | 577 | **748** | 2,900 |
| 17 分钟播放：前 3 分钟中位数 | 212 | 580 | **792** | 2,806 |
| 17 分钟播放：最后 3 分钟中位数 | 222 | 580 | **802** | 2,846 |
| + 整理模型 `Qwen3.5-0.8B`（Core AI，853 MB） | 2,812 | 577 | 3,389（随后强杀） | 3–259 |

- **说话人 + 0.6B 连跑 17 分钟零闪退、零死循环**：App 内存仅微涨 10 MB（瞬时峰值 378 MB），278 句定稿延迟 **p50 86 ms / p90 284 ms**，首次加载 67 s、热加载 <1 s；但叠加 `Qwen3.5-0.8B` 整理模型在 A16 上触发 `MLIR MPS to ANEC conversion failed` 并回退 GPU（2–2.4 GB），5 次启动全部强杀，需单独解决 A16 编译问题后再开整理。注：A16 上 iOS 不将 ANE 权重计入 App `phys_footprint`，故表中相加内核 `neural nofootprint` 账本，不可直接与 17 Pro Max 横比。
- **与 Qwen3-ASR-1.7B 的简明对照**：同跑 iPhone 17 Pro Max ANE 时，0.6B 发布版体积与内存均不到最新 1.7B（约 1,920 MB / 峰值 1,406 MiB）的一半；此前同场对比（未压缩 0.6B 对 1.7B）中，0.6B 整段与流式均快约四成（247 对 460 ms、76 对 130 ms）、ABBA 每条净省电约四成（2.9 对 4.7 J、6.3 对 10.7 J）且连跑 300 条温控全程 0 档（1.7B 升至 2 档降速 17%）。代价是准确率低约 **0.6–1.4 个百分点**（300 条流式未转简体 93.96% 对 95.37%，7 语种 92.19% 对 93.96%，主要差在专名与混说）。因此在产品选型上：**旗舰机追求最高精度仍默认用 1.7B，而 6 GB 老机型、多模型并行（说话人+转写）与长时低功耗流式听写首选 0.6B**。

### 5. 公开脚本独立复现验证

用公开仓库 `luokelabs/qwen3-asr-0.6b-ane` 的脚本从整理好的录音重跑第 4–6 步解码器校准、量化与导出（M3 Pro 上不含下载约 45 分钟），并与发布版同环境对照：

| 评测集（M3 Pro 36 GB ANE，同一评测环境） | 公开脚本重做解码器 | **发布的 643 MB 模型** |
|---|---:|---:|
| 中文 300 条（统一简体，%） | **94.67** | 94.63 |
| 7 种外语 525 条（%） | **92.02** | 92.19 |
| 中文 1,500 条（统一简体，%） | **92.43** | 92.51 |
| 相对 8 位源模型的模拟 KL 偏离 | **0.0227** | 0.0228 |

编码器重量化 113 个矩阵逐位相同，词嵌入逐字节相同；解码器因发布版第 4 步生成校准文本用 Core ML 8 位编码器而公开脚本改用 Core AI 版，重做权重 4 位 88%、6 位 79% 一致，三组考题准确率偏差在 **0.04–0.17 个百分点**以内且零死循环。

## 怎么测的

- **硬件与系统**：主力 ANE vs GPU 对照运行于 **iPhone 17 Pro Max（A19 Pro 12 GB，iOS 27.3）** 与 **Mac mini（M6 32 GB，macOS 27）**；压缩筛选与复现验证运行于 **MacBook Pro（M3 Pro 36 GB）**；老机型实时圆桌运行于 **iPhone 15 Plus（A16 6 GB，iOS 27.3.1）**。
- **ANE 与 GPU 对照实现**：
  - 统一 Swift 测试程序实现 `Engine` 协议分别驱动 Core AI（ANE 发布版：`x6.aimodel` + `cai_d6k8n` + `embed.q8`）与 **MLX Swift 0.32.3**（`mlx8` 为 `mlx-community/Qwen3-ASR-0.6B-8bit`；`mlxmix` 为同位宽普通仿射 g64 量化无 GPTQ）。MLX 侧关闭多余补零、使用 fast SDPA 与 `asyncEval` 流水线解码，`Memory.cacheLimit = 16 MB`。
  - ANE 侧单字解码走 1 行 head，草稿核对采用单次连续扫描 `amaxRows`（与已发布权重逐条 300/300 文字一致）。
- **流式与整条口径**：流式按约每秒重送当前音频、复用满 8 秒编码窗与前缀 KV，并以上一次输出作草稿核对，最后出定稿；24 条真实录音交错跑 2 轮取中位数，300 条中文来自公开的 [luokelabs/luoke-bench](https://github.com/luokelabs/luoke-bench)（统一经 ICU `Hant-Hans` 转简体后按 `score_text` 计分）。
- **内存与能耗口径**：
  - 内存通过内核 `TASK_VM_INFO` 连续采集 `phys_footprint`、`ledger_tag_neural_footprint`（A16 同步采 `neural nofootprint`）、`ledger_tag_graphics_*` 与 CPU 核数。
  - 能耗按 5 项窗口（编码、Prefill 256 行、解码 64 字、整条 6.3 s、流式 6.3 s）各连续跑 30 s（iPhone）/ 40 s（M6）并夹 12 s / 20 s 空闲窗口，3 个后端正反顺序跑 2 轮共 6 轮，扣除相邻空闲功耗折算每单位净焦耳。iPhone 拔线亮屏经 Mac 端 `xcrun xctrace` Power Profiler 采 1 Hz 放电率按 19 Wh 折算（绝对值误差 ±10%–20%）；M6 经 SMC `PSTR` 200 ms 采样（空闲约 8.4 W，两轮偏差 ≤6%；因实测 `PP0b` 在 ANE 满载时升至 10–12 W 而 CPU 仅占 0.08 核，能耗只采整机 `PSTR`）。M6 跑测前自动确认空闲 90 s，遇外部进程干扰自动作废重跑。

## 怎么复现

643 MB 权重与制作脚本均已公开，可在 Apple 芯片 Mac（macOS 27、Xcode 27 命令行工具、Python 3.13）上试用或从头重做：

1. **下载 643 MB 预构建权重试用**：
   - 模型权重：[luokelabs/Qwen3-ASR-0.6B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3-ASR-0.6B-CoreAI-ANE)
   - 制作、评测与试跑脚本：[luokelabs/qwen3-asr-0.6b-ane](https://github.com/luokelabs/qwen3-asr-0.6b-ane)
   - GPU 对照上游权重与框架：[mlx-community/Qwen3-ASR-0.6B-8bit](https://huggingface.co/mlx-community/Qwen3-ASR-0.6B-8bit)、[ml-explore/mlx-swift](https://github.com/ml-explore/mlx-swift)
   - Swift 实时管线参考：[luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)
   ```bash
   git clone https://github.com/luokelabs/qwen3-asr-0.6b-ane
   cd qwen3-asr-0.6b-ane
   scripts/setup.sh          # Python 环境与测试过的 ANEMLL Forge 提交
   scripts/download.sh       # 下载 645 MB 发布模型
   .venv/bin/python transcribe.py models/Qwen3-ASR-0.6B-CoreAI-ANE recording.m4a --language auto
   ```
2. **从源权重与录音重做并跑三组评测**（预留约 20 GB 磁盘，下载后在 M3 Pro 上约 45 分钟）：
   ```bash
   scripts/setup.sh --bench && scripts/download.sh --src
   data/fetch.sh             # 拉取 Common Voice / ASCEND / FLEURS 录音
   scripts/build.sh          # 生成 models/Qwen3-ASR-0.6B-CoreAI-ANE-build
   .venv/bin/python eval/accuracy.py models/Qwen3-ASR-0.6B-CoreAI-ANE-build bench check foreign
   ```
   - 环境提示：安装完整 `requirements.txt`（含 `torch`）时 `transformers` 用 torch 算 log-mel，300 条得 94.58%（4 条差一两字）；未装 `torch` 走 numpy 得 94.63%。

## 局限

1. **手机功耗热机方差与电池折算误差**：iPhone Power Profiler 按约 19 Wh 电池换算绝对值误差约 10%–20%，且连续录制时手机处于 1–2 级发热，两轮之间最多差约 25%（因此手机整条转写 1.9–2.1 J 视为打平；M6 两轮偏差 ≤6%，可靠得多）。流式能耗仅包含模型连续计算的耗电，不含等待人说话期间屏幕与麦克风的功耗。
2. **GPU 256 行 Prefill 异常对单项能耗偏不利**：iPhone 与 M6 两台设备上 MLX GPU 跑 256 行 Prefill 均慢于 384 行，原因尚未查明；而能耗对比的 Prefill 窗口正好测了 256 行。
3. **Swift 测试程序与公开 Python 脚本的速度差异**：本文 ANE 速度与功耗来自改进过的 Swift 测试程序（1 行 head + 单次扫描 `amaxRows`），该优化尚未合入仓库的 `asr_ane.py`；文字输出在 300 条上确认完全一致。
4. **GPU 未测项与数据边界**：GPU 对照未测 7 种外语准确率、长录音及其他 iPhone 机型；临时 `mlxmix` 未做 GPTQ，仅用于同位宽速度/内存/功耗参照，不能直接用于生产。ANE 侧 1,500 条 Common Voice 与 489 条开发集曾用于筛选方案；`coreai-build` 编出的离线 `.aimodelc` 尚未上真机测冷启动提速；`scripts/setup.sh`、`data/fetch.sh`、`data/fleurs.py` 及从空目录一口气跑完 `scripts/build.sh` 未全量跑过。
5. **生产集成防护**：4 位量化在极端词上仍有重复循环风险（淘汰候选与未校准 `mlxmix` 各出现 1 例；发布版在 >2,200 条与 17 分钟长跑中 0 例），生产 App 应加输出长度/重复截断保护及繁简转换开关。

## 变更记录

- 2026-12-25：首发，聚焦 643 MB Qwen3-ASR-0.6B 在 iPhone 17 Pro Max 与 Mac mini M6 上的 ANE vs MLX GPU 完整实测对比，并涵盖 643 MB 多语种压缩方案、iPhone 15 Plus 17 分钟长跑及公开脚本复现验证。
