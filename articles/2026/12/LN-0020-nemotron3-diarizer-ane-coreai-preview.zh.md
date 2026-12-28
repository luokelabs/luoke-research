---
id: LN-0020
title: "Nemotron 3 说话人：Core AI 全面对比 Core ML"
subtitle: "16 场 AMI 打平（9.56% 对 9.52%）、同网络双框架同速、Mac 冷加载快 3–5 倍；ANE 省电 50%–76%"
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
ogDescription: "全面对比 Nemotron 3 说话人模型 Core AI 与 FluidInference Core ML 及 ANE vs GPU：16 场 AMI 打平，同网络双框架同速，Mac 冷加载快 3–5 倍，ANE 省电 50%–76%。"
lang: zh
summary: "我们对流式说话人分离模型 NVIDIA Nemotron 3 Diarization 的两种端侧转换方案——螺壳重建的 100 MB Core AI int8 版与 FluidInference 开源的 Core ML 版（同尺寸、同 2.88 秒延迟的 fast32-split-w8a8）——在 M6 32 GB、M3 Pro 36 GB 与 iPhone 17 Pro Max（A19 Pro 12 GB）上进行了全面对比，并保留同文件 ANE vs GPU 能耗与速度实测。在完整 16 场 AMI 测试集（强制对齐口径）上，两版 int8 准确率统计学打平（9.56% 对 9.52%，人数均对 13/16，14/16 场相差不超过 0.2 点）。针对 M6 上对方单步快 2.9 ms（8.21 对 11.09 ms）的差距，我们实测证伪了「8 位激活」「框架开销」「双 ANE 数量」三个假设：同一网络导出 Core ML（11.13 ms）与 Core AI（11.09 ms）完全同速、冷加载同为约 19 秒且默认都用双 ANE，差距和优势本质都来自网络图写法。我们的 Core AI 版赢在 Mac 首次加载快 3–5 倍（M3 Pro 约 12 对 41–54 s，M6 18–21 对 93 s）、M6 总内存少 55 MB（102 对 157 MB）及双端单文件；FluidInference Core ML 版赢在单步更快、支持 macOS 14 / iOS 17 及 7 档即用配置。同文件 ANE 相对 GPU 省电 50%–76%、1× 正常语速快 20%–40%，代码与模型权重均已开源。"
---

> 这是螺壳实验室的研究性发布：以同一上游流式说话人分离模型 [NVIDIA Nemotron 3 Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization) 为对象，将我们从 [FluidInference Core ML fp16 权重](https://huggingface.co/FluidInference/nemotron-3-diarization-coreml) 重建的 **100 MB Core AI int8 版** 与 **FluidInference Core ML 版**（特别是同体积、同 2.88 秒延迟、同跑 ANE 的 `fast32-split-w8a8`）进行全面对比，同时呈现同文件 **ANE vs GPU** 能耗与速度实测及圆桌实战数据。完整代码与导出脚本已合并至 [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)，跨端 Core AI int8 模型已发布在 [Hugging Face](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE)。

## 结论

- **Core AI vs FluidInference Core ML 准确率统计学打平，各有明确胜负手**：在完整 **16 场 AMI 英文会议测试集**（采用与 FluidInference 一致的 [NTT 强制对齐标注](https://github.com/nttcslab-sp/diar-forced-alignment)、无容差、计入重叠）上，我们的 Core AI int8 总错误率 **9.56%**，FluidInference Core ML int8 为 **9.52%**（原版 fp16 ANE **9.46%**），人数全对均为 **13 / 16 场**；逐场差值均值 `+0.24` 个百分点（95% 区间 `−0.26` 到 `+0.93`，跨过 0），16 场中有 **14 场相差不超过 0.2 点**。我们的 Core AI 版赢在 **Mac 首次冷编译快 3–5 倍**（M3 Pro 约 12 秒对 41–54 秒；M6 18–21 秒对 93 秒）、**M6 总内存少 55 MB**（102 对 157 MB）且 Mac/iPhone 共用一份 100 MB 文件；对方 Core ML 版赢在 **单步更快**（M6 `8.2` 对 `11.1 ms`；iPhone `17–20` 对 `22–26 ms`，每 2.56 秒算一次体感无差）、**兼容 macOS 14 / iOS 17**、提供 7 档延迟配置及 FluidAudio 几行接入。
- **实测证伪三大假设：Core ML 与 Core AI 对同一网络完全同速，差距来自图写法而非框架或 ANE 数量**：为什么对方在 M6 上单步快约 2.9 ms？我们把同一 PyTorch 网络原样导出成 Core ML（逐帧一致率 **99.97%**）并在 M6 空闲状态用内核驱动日志核查 ANE 数量，结果显示：**我们的网络跑 Core ML（11.13 ms，冷加载 19 s）与跑 Core AI（11.09 ms，冷加载 18–21 s）完全同速，且两者默认都自动调用 M6 的 2 个 ANE**（强制单 ANE 为 13.09 ms，双 ANE 仅快 18%）。另做 8 位激活消融后发现，折中版 A8 只快 **0.58 ms（5%）**，却让 M6 ANE 内存暴涨 **+63 MB（97 → 160 MB）**、冷编译慢 **+13 s**，因此放弃。剩余约 2.3 ms 速度差与 3–5 倍冷编译优势，本质都是**网络图写法的权衡**。
- **无论哪种框架，说话人模型都应固定跑 ANE：省电 50%–76%，1× 正常语速反而比 GPU 快 20%–40%**：同一份 Core AI int8 文件与同一套 Swift 代码切芯片实测，**M6 32 GB** 上 ANE 每次推理净能耗 **148 mJ**（GPU **294 mJ**，省电 **50%**，GPU 供电轨 `PP1b` 全程 **0.00 W**）；**iPhone 17 Pro Max** 上仅 **约 57 mJ**（GPU **约 240 mJ**，省电 **76%**）。10× 满载时两芯片速度打平，但回到 **1× 正常语速**（每秒 1.93 次）后 GPU 因稀疏负载降频，ANE 反而快 **40%**（M6 12.4 对 20.6 ms）与 **20%**（iPhone 30.1 对 37.7 ms）。手机独立连续运行 10 分钟稳占约 **105 MB** 内存（零增长），接入 0.64 秒状态拷贝预览与防闪灯规则后座位灯压至 **1.18 秒**且零闪烁。

## 数据

完整聚合指标见 [benchmarks.csv](../../../data/LN-0020/benchmarks.csv)。下面按四部分展开：**Core AI vs FluidInference Core ML 全面对比与选型**、**16 场 AMI 质量与 M6 速度归因深挖**、**同文件 ANE vs GPU 能耗与速度**，以及**内存边界与圆桌实战**。

### 1. 全面对比：螺壳 Core AI 版 vs FluidInference Core ML 版

我们的 Core AI 版直接由 FluidInference 的 fp16 `fast32` 权重重建，因此流式窗口与延迟设置完全相同（每 2.56 秒正式算一次，固有延迟 2.88 秒）。最对等的比较对象是 **FluidInference 的 int8 版 `fast32-split-w8a8`**：同样 100 MB、同样 2.88 秒延迟、同样 100% 运行在 ANE 上。

#### 能力、系统与生态对比

| 对比维度 | FluidInference（Core ML） | 螺壳（Core AI） |
|---|---|---|
| 最低系统要求 | **macOS 14 / iOS 17** | macOS 27 / iOS 27 |
| 可选模型档位 | **7 个**：fp16 五档（1.04–30.4 s）、int8 两档（2.88 / 10.56 s） | 1 个：int8（2.88 s，Mac 与 iPhone 同一文件） |
| 体积与量化方式 | fp16 199 MB；int8 100 MB（权重与激活均 8 位） | 100 MB（权重 8 位、激活 fp16） |
| ANE 算子覆盖 | int8 100% ANE；fp16 约 99%（`offline` 不上 ANE） | 100% ANE |
| 工程接入方式 | FluidAudio 直接调用 | 自接（圆桌已合入；特征与说话人记忆仍用 FluidAudio） |
| 预览与低延迟支持 | 可直接选用 1.04 s 档位，亦支持 0.64 s 预览 | 2.88 s 模型叠加 0.64 s 状态拷贝预览（1.18 s 亮灯） |
| 开源许可 | OpenMDW 1.1 | OpenMDW 1.1 |

#### 跨三设备速度、冷加载与内存实测（均为 int8、ANE）

| 实测指标（int8、ANE） | 设备 | FluidInference（Core ML） | 螺壳（Core AI） |
|---|---|---:|---:|
| 单次推理中位数（有并发/负载） | M3 Pro 36 GB | **14.0–14.7 ms** | 14.8–15.1 ms |
| 单次推理中位数（空闲 3 轮 / 负载） | M6 32 GB | **8.21 ms** / **8.7–9.1 ms** | 11.09 ms / 11.7–12.3 ms |
| 单次推理中位数（并发 1.7B 识别） | iPhone 17 Pro Max | **17–20 ms** | 22–26 ms |
| **首次冷编译加载耗时** | M3 Pro 36 GB | 41–54 s | **10–14 s（约 12 s）** |
| **首次冷编译加载耗时** | M6 32 GB | 93 s（有后台任务） | **18–21 s** |
| **缓存再次加载耗时** | M3 Pro / M6 | 0.09–0.14 s / 0.07 s | **0.02–0.04 s / 0.02 s** |
| **模型占 ANE 内存** | M3 Pro / M6 | 98 MB / 134 MB | **95 MB / 97 MB** |
| **加载后 App 额外内存（再加载）** | M3 Pro / M6 | 23–27 MB / 23 MB | **5 MB / 5 MB** |

注：FluidInference 官方未公布内存、能耗与首次冷编译时间（其在 M5 Pro 上公布的单次推理为 9.7 ms）。我们暂未直接横向对比两版模型的单独能耗，也不含对方模型在 iPhone 上的独立内存与首次加载耗时；iPhone 圆桌整机功耗实测双方分别为 `6.0–6.5 W`（Core ML）与 `5.7–6.6 W`（Core AI），差距被同期运行的语音识别淹没，看不出差别。

#### 什么时候该选哪一版？

| 业务场景与需求 | 推荐方案 |
|---|---|
| 已全面采用 Core AI（系统 27+），在意首次加载等待、统一单文件与更低内存 | **螺壳 Core AI int8**（圆桌现状，无须换回） |
| 需要支持 macOS 14–26 或 iOS 17–26 | **FluidInference Core ML int8（`fast32-split-w8a8`）** |
| 不想自行对接底层运行时，希望几行代码直接落地 | **FluidInference + FluidAudio SDK** |
| 会后离线整理，要求更高人数判对率 | **FluidInference `c128-split-w8a8`（10.56 s，公布人数 100%）或 `fast128`** |
| 追求约 1 秒端到端响应 | **FluidInference `low` / `fast` 档，或 2.88 s 模型叠加 0.64 s 预览推理** |

### 2. 完整 16 场 AMI 准确率与 M6 速度归因深挖

![完整 16 场 AMI 强制对齐准确率对比与 M6 速度差距三项归因实测](../../../assets/LN-0020/fig2-coreml-vs-coreai-ami16.svg)

#### 完整 16 场 AMI 会议（强制对齐口径，M3 Pro ANE）

此前的初版报告曾用官方词级时间戳测过 4 场 AMI（把句间停顿也计入说话，绝对 DER 落在 27%–36%，无法与外部横比）。本次升级为 **AMI 测试集全部 16 场真人会议**（`EN2002a–d`、`ES2004a–d`、`IS1009a–d`、`TS3003a–d`，Mix-Headset，每场 3–4 位英文说话人），并严格对齐 FluidInference 所用的 **[NTT 强制对齐标注](https://github.com/nttcslab-sp/diar-forced-alignment)**、原始 10 ms 决策（`p > 0.5`）、无容差、计入重叠（DER 越低越好；单槽连续活跃 ≥ 0.2 s 计 1 人）：

| 模型（M3 Pro ANE，16 场 AMI） | 加权总 DER | 漏判 | 误判 | 认错人 | 逐场平均 | 人数全对 | 对方公布参考 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 原版 Core ML fp16（`fast32`，ANE） | 9.46% | 4.74 | 3.75 | 0.96 | 9.67% | **15 / 16** | 9.53% / 93.8% |
| FluidInference Core ML int8（`fast32-split-w8a8`） | **9.52%** | 5.13 | 3.48 | 0.90 | 9.60% | 13 / 16 | 9.76% / 75.0% |
| **螺壳 Core AI int8（发布版）** | **9.56%** | 5.02 | 3.53 | 1.02 | 9.84% | **13 / 16** | — |
| 螺壳 Core AI A8 `mix`（实验，未发布） | 9.52% | — | — | — | 9.79% | 15 / 16 | — |

关键统计与边界发现：
- **两版 int8 没有可靠差别**：逐场平均我们的 Core AI int8 比对方 Core ML int8 高 **+0.24 个百分点**，配对自助法 95% 置信区间为 **`−0.26` 到 `+0.93`**（跨过 0）；去掉 `IS1009a` 后更是反低 `−0.06` 点。**16 场中有 14 场两者相差不超过 0.2 个百分点**。与原版 fp16 ANE 相比，我们逐场平均仅高 `+0.16` 点（95% 区间 `+0.03` 到 `+0.36`），属于极小的量化损耗。我们复现的对方数字（fp16 9.46%–9.49% 对公布 9.53%；int8 9.52% 对公布 9.76%）口径完全对齐。
- **各有一场失常，以及必须警惕的「少话者」个案**：`IS1009a` 上我们为 **19.55%**、对方为 **14.87%**（原版 fp16 ANE 18.11%、GPU 16.65%）；而 `ES2004c` 上我们为 **5.95%**、对方反升至 **7.66%**（原版 5.97%）。在 `IS1009a` 中，说话最少的一位全场仅说 **64 秒**，我们的 int8 只认对 **6%**，对方 int8 为 **62%**，原版 fp16 也只有 **25%**（GPU **43%**）。风险真实存在，但 16 场中仅这一场暴露。
- **人数判断对阈值敏感**：两版 int8 在 ≥ 0.2 s 规则下均为 **13 / 16**（原版 fp16 GPU 亦为 13 / 16），所有错例均为**多算 1 人**（多出槽位通常只有 1–2 秒），从未少算。将规则改为 0.01 s 或 0.5 s 时，我们变为 12/16 或 14/16，对方保持 13/16，因此一两场的波动不应过度解读。

在 3 段多语种合成录音（最多 8 人或 8 种语言，M3 Pro ANE）上，我们的 int8 略高 0.3–1.0 个百分点（样本过少不足以排名）：

| 合成语音录音（M3 Pro ANE，DER 越低越好） | FluidInference Core ML int8 | 螺壳 Core AI int8 |
|---|---:|---:|
| 5 语种 8 人圆桌（141 s） | 7.1% | 8.0% |
| 英文抢答节目（158 s） | 17.7% | 18.7% |
| 8 语种合成（83 s） | 35.3% | 35.6% |

#### 归因深挖：为什么 FluidInference Core ML 在 M6 上快约 2.9 ms？

M6 空闲下，对方 Core ML int8 跑 **8.21 ms**，我们的 Core AI int8 跑 **11.09 ms**。我们曾先后猜想过三个原因：① 对方激活也是 8 位（W8A8）而我们激活是 fp16；② Core ML 编译器比 Core AI 更成熟；③ 我们的 Core AI 只用到了 M6 两个 ANE 中的一个。逐一实测（M6 32 GB 空闲、3 轮轮流运行、轮间波动 `<0.02 ms`，同步抓取内核 ANE 驱动日志 `Using Bonded NID`）后，**三个猜想全部被证伪**：

| M6 32 GB 空闲归因对照（3 轮中位数） | 单步耗时（ms） | 首次冷加载（s） | ANE 内存（MB） | 实际 ANE 数 |
|---|---:|---:|---:|---:|
| FluidInference Core ML W8A8 | **8.21** | 93（此前有负载） | 134 | 2 |
| **螺壳同一网络 → 导出为 Core ML（W8A16）** | **11.13** | **19** | — | **2** |
| **螺壳同一网络 → Core AI 默认（W8A16）** | **11.09** | **18–21** | **97** | **2** |
| 螺壳 Core AI，绑定模式 `0 / 2` | 11.09 / 11.09 | — | 97 | 2 |
| 螺壳 Core AI，绑定模式 `1`（强制单 ANE） | 13.09 | — | — | 1 |
| 螺壳 Core AI + 8 位激活 `in`（仅输入） | 10.89 | 34 | 160 | 2 |
| 螺壳 Core AI + 8 位激活 `mix`（跳过末输出） | 10.51 | 34 | 160 | 2 |
| 螺壳 Core AI + 8 位激活 `io`（输入输出全压） | 10.46 | 31 | 160 | 2 |

这组对照给出了非常扎实的工程结论：
1. **8 位激活几乎没有收益，直接放弃**：我们用 3 段合成录音校准了三版静态 8 位激活模型（不碰 AMI）。`io` 全压版因末层存在约 1,000 的大数撑开刻度导致准确率显著劣化（4 场 AMI 从 13.64% 掉到 15.55%）；跳过注意力/前馈末输出与输出头的折中版 `mix` 在 16 场 AMI 上打平（9.52%，逐场均值差 `−0.05` 点），但在 M3 Pro 上反而更慢（14.8–14.9 对 13.9–14.4 ms），在 M6 上也只快了 **0.58 ms（5%）**，代价却是 ANE 内存暴增 **+63 MB（97 → 160 MB）**、冷编译慢 **+13 s（21 → 34 s）**——性价比极差，不采纳。
2. **同一网络下，Core ML 与 Core AI 速度、冷编译与双 ANE 调度完全一致**：将我们的同一 PyTorch 网络原样导出为 Core ML（与 Core AI 逐帧决策一致率 **99.97%**）后，M6 上耗时 **11.13 ms**、首次加载 **19 s**，与 Core AI 的 **11.09 ms**、**18–21 s** 几乎分毫不差；内核日志同时证明两者默认都会自动绑定 M6 的 **2 个 ANE**（强制单 ANE 跑 **13.09 ms**，说明双 ANE 在此轻量模型上仅提速 **18%**，并非翻倍）。
3. **差距与优势同源于「网络图写法」**：2.9 ms 差距中，8 位激活只占约 0.6 ms，其余约 2.3 ms 完全来自网络图写法（我们在重建时采用 ANE 原生 `(1, C, 1, T)` + 1×1 卷积 + 3 维注意力 + 防溢出 LayerNorm，换来 3–5 倍更快的 Mac 冷编译与低 55 MB 内存；若直接把对方的 `(B, T, C)` 写法搬进 Core AI，M3 Pro 上反而掉到 64 ms）。

### 3. 同文件 ANE vs GPU：M6 与 iPhone 17 Pro Max 能耗、供电轨与 1× / 10× 速度

![M6 32 GB 与 iPhone 17 Pro Max 上 ANE vs GPU 单步能耗与 1x/10x 推理延迟对比](../../../assets/LN-0020/fig1-ane-vs-gpu-energy-speed.svg)

确定了 Core AI 与 Core ML 的取舍之后，再看同一份 `nemotron3_fast32_int8.aimodel`（100 MB）与同一套 Swift 代码（含 mel 特征与 0.64 s 预览推理）仅切换计算单元为 ANE 或 GPU 的硬实力对比。能耗在 10 倍实时语速（每秒 19.5 次）下多轮交替扣空闲测得（M6 4 轮 × 40 s，轮间差 <5%，SMC `PSTR`；iPhone 拔线 2 轮 × 90 s、`thermal 1`，Power Profiler 按 19 Wh 换算）；1 倍正常语速（每秒 1.93 次）各跑 1 遍 60 s：

| 同文件 ANE vs GPU 实测 | M6 ANE | M6 GPU | iPhone 17 Pro Max ANE | iPhone 17 Pro Max GPU |
|---|---:|---:|---:|---:|
| 每次推理净能耗（10× 实测） | **148 mJ** | 294 mJ | **57 mJ** | 240 mJ |
| 10× 整机额外功率（扣空闲） | **2.88 W** | 5.73 W | **1.13 W** | 4.70 W |
| 1× 正常语速额外功率（扣空闲） | — | — | **0.00 W** | 0.25 W |
| 10× 单次耗时 p50 / p90（ms） | **12.2 / 12.4** | 12.6 / 13.6 | 27.9 / 31.4 | **27.2 / 30.9** |
| **1× 正常语速单次耗时 p50 / p90（ms）** | **12.4 / 12.7** | 20.6 / 20.9 | **30.1 / 34.2** | 37.7 / 38.1 |
| 1× 正常语速最慢单次（ms） | **13.7** | 25.1 | **45.0** | 53.7 |
| 同文件判断一致率（10×） | 99.83% | — | 99.91% | — |

- **能耗差距悬殊，且 GPU 供电轨完全零占用**：M6 上 ANE 每次仅耗 **148 mJ**（GPU 294 mJ，省电 **50%**），且 GPU 供电轨 `PP1b` 全程保持 **0.00 W**（跑 GPU 时 `PP1b` +1.39 W）；iPhone 上 ANE 每次仅耗 **约 57 mJ**（GPU 约 240 mJ，省电 **76%**），回到 1× 正常语速时额外功率小到测不出来（GPU +0.25 W）。
- **正常语速下 ANE 反而更快 20%–40%**：10× 满载时 GPU 保持高频与 ANE 打平；但回到 1× 真实说话节奏（约每 0.5 秒才算 1 次）后，GPU 因负载稀疏降频明显变慢（M6 12.6 → **20.6 ms**，iPhone 27.2 → **37.7 ms**），而 ANE 几乎不变（M6 **12.4 ms** 快 40%，iPhone **30.1 ms** 快 20%；M6 1× 逐帧一致率达 **99.992%**）。

在 M3 Pro 36 GB 上对 FluidInference Core ML `fast32-split-w8a8` 切换计算单元（168 块实测）也验证了完全相同的规律：

| M3 Pro 36 GB 计算单元对照（Core ML W8A8） | 单次推理中位数（ms） | 内核 ANE 内存账本（MB） | 计算计划 ANE 算子数 |
|---|---:|---:|---|
| ANE（`.cpuAndNeuralEngine`） | **14.7** | 98 | 1,649 / 1,649 |
| GPU（`.cpuAndGPU`） | 25.7 | 0 | — |
| CPU（`.cpuOnly`） | 102.0 | 0 | — |

### 4. 内存边界与圆桌实战：iPhone 10 分钟独立内存、0.64 秒预览与 1.7B 识别并发

![Core ML 与 Core AI 跨设备冷编译与内存对比及 iPhone 17 Pro Max 10 分钟独立内存曲线](../../../assets/LN-0020/fig3-memory-and-compile.svg)

为精确测量 Core AI 说话人模型在手机上的真实内存边界，我们在 iPhone 17 Pro Max 上运行仅加载说话人模型 + 预览的独立测试应用，以 4 倍速循环处理 **10 分钟**音频（234 次正式 + 937 次预览）：

| iPhone 17 Pro Max 独立运行内存（`phys_footprint`） | 首次冷加载（8.5 s） | 再次缓存加载（0.1 s） | ANE 计入内存 |
|---|---:|---:|---:|
| 加载前（空应用） | 8.7 MB | 8.7 MB | 0.0 MB |
| 加载完成后 | 119.3 MB | 110.5 MB | 95.2 MB |
| 连续处理 10 分钟录音（10 s → 600 s） | **114.6 → 114.7 MB** | **113.1 → 114.0 MB** | **97.7 MB** |
| 全程峰值 | **141.1 MB** | **115.3 MB** | 97.7 MB |
| 释放模型后 | 16.4 MB | 15.6 MB | 0.0 MB |

扣除 8.7 MB 空应用基线，说话人模型独立运行净占约 **105 MB**（其中 **97.7 MB** 为 ANE 权重，100% 计入应用内存），**141.1 MB 峰值仅出现在 8.5 秒首次编译瞬间**，稳态 10 分钟零增长、全程 `thermal 0`，释放后 ANE 归零。

![圆桌实时预览推理、防闪灯效果与并发 1.7B 语音识别抢占实测](../../../assets/LN-0020/fig4-roundtable-preview-and-contention.svg)

在 M3 Pro 上拆解单步发现：CPU 侧 mel（0.87 ms）、投影拼输入（0.09 ms）、读回（0.02 ms）与状态更新（0.14 ms）合计仅 **1.12 ms**，ANE 前向占 93%（14.70 ms），每 2.56 秒仅占 ANE 的 **0.6%**（同期 1.7B 语音识别占 25%–30%）。利用空闲 ANE 每 **0.64 秒**用状态副本多算一次预览（扣留最新 4 帧、算完即丢、正式输出逐位不变），再加三条界面防闪灯规则（至少亮 0.3 s、停说保持 0.8 s、换人立刻让位），在 M3 Pro、M6 与 iPhone 上均将座位灯从约 3 秒压至 **1.18 秒**（141 s 录音亮灯次数 `33 → 16`，短闪与中途短灭全部归零；合入 v2 Core AI 语音编码器后 iPhone 全圆桌峰值内存从 **2.01 GB 降至 1.63 GB**，说话人模型占比不到 7%）。

与同在 ANE 上运行的 1.7B 语音识别（约每 0.45 秒一次）并发实测（表内为语音识别单次更新中位耗时，ms）：

| 说话人模型调用频率 | M3 Pro 第 1 轮（ms） | M3 Pro 第 2 轮（ms） | M6（ms） |
|---|---:|---:|---:|
| 关闭说话人模型（基线） | 135 | 108 | 74–79 |
| 每 2.56 秒一次（正式默认） | 139 | 112 | 76–78 |
| 每 0.64 秒一次（开启预览） | 117 | 114 | 76–78 |
| 每 0.32 秒一次（高频预览） | 127 | 134 | 76–78 |
| 连续满跑不留空隙 | **2,225** | **1,577** | **585–611** |

正常语速甚至每 0.32 秒高频预览均不会拖慢语音识别，仅离线连续满跑不留空隙才会拖慢识别十余倍，因此补跑积压音频必须限速留空。

## 怎么测的

- **硬件与系统**：Mac mini（M6 32 GB，macOS 27.0.1）；iPhone 17 Pro Max（A19 Pro 12 GB，iOS 27）；MacBook Pro（M3 Pro 36 GB，macOS 27.0.1）。
- **模型与配置**：源模型 `nvidia/Nemotron-3-Diarization`；Core ML 对照为 FluidInference `fast32`（fp16）与 `fast32-split-w8a8`（int8 W8A8，100 MB）；Core AI int8（`nemotron3_fast32_int8.aimodel`，100 MB，入口 `t340`）由 `tools/export_diarizer.py` 从同一 fp16 权重重建导出，采用 `(1, C, 1, T)` + 1×1 卷积 + 3 维注意力 + 防溢出 LayerNorm、fp16 IOSurface 输入输出、权重逐通道 int8。流式参数双方一致：`chunkLen=32`、`chunkRightContext=4`、`fifoLen=40`、`spkcacheLen=264`（2.88 s 固有延迟）。
- **16 场 AMI 与归因实验口径**：
  - `ami-test-16` 覆盖爱丁堡大学 AMI 测试集全部 16 场 Mix-Headset 会议（`EN2002a–d`、`ES2004a–d`、`IS1009a–d`、`TS3003a–d`），采用 NTT 强制对齐 RTTM（`nttcslab-sp/diar-forced-alignment`），10 ms 原始决策（`p > 0.5`）、无容差、重叠计入；按说话时长加权算总 DER，以 20,000 次配对自助法估计逐场差值 95% 区间；单槽连续活跃 ≥ 0.2 s 计 1 人。
  - 8 位激活消融用 3 段合成录音静态校准刻度（未触碰 AMI）；同网络跨框架对照将同一 PyTorch 网络导出为 Core ML（逐帧一致率 99.97%），在 M6 空闲状态交替跑 3 轮，通过 `log stream` 过滤内核 `ANE` 驱动 `Using Bonded NID` 统计实际调用的 ANE 个数。
- **ANE vs GPU 与内存口径**：
  - 同文件、同代码（`diarcmp` / 独立 iOS 应用，含 mel 与预览），仅切换 `gpu: false / true`。M6 10× 能耗跑 4 轮 × 40 s（SMC `PSTR`/`PP1b`/`PP0b`/`PP2b` 扣空闲）；iPhone 拔线冷却至 `thermal 1` 后跑 2 轮 × 90 s（Power Profiler 按 19 Wh 换算扣 0.92 W 静置均值）；1× 正常语速各跑 1 遍 60 s。
  - 内存读取 `phys_footprint` 及内核 ANE 账本 `ledger_tag_neural_footprint` / `ledger_tag_neural_nofootprint`。

## 怎么复现

完整代码与导出脚本已开源在 [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)，预转换模型已公开发布在 [luokelabs/Nemotron-3-Diarization-CoreAI-ANE](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE)（OpenMDW 1.1 许可）。

1. **下载预转换 Core AI 模型并运行命令行基准**（需要 macOS 27 / iOS 27）：

```bash
git clone https://github.com/luokelabs/roundtable-demo && cd roundtable-demo
hf download luokelabs/Nemotron-3-Diarization-CoreAI-ANE --local-dir Models/diarizer
cd Kit && swift build -c release --product rtbench
.build/release/rtbench ../Models/diarizer <audio.wav> out.json
```

2. **从 FluidInference fp16 Core ML 权重自行重新导出**（需要 `torch`、`coreai-torch`、`coreai-opt`）：

```bash
python3 tools/export_diarizer.py Nemotron3Diarizer_fast32.mlmodelc Models/diarizer/nemotron3_fast32_int8.aimodel
```

3. **关键源码与对照参考**：
   - Core AI 模型加载（`gpu: false / true` 可切 ANE/GPU）：`Kit/Sources/RoundtableKit/DiarizerModel.swift`、`CoreAIRun.swift`
   - 0.64 秒状态拷贝预览与三条防闪灯规则：`Kit/Sources/RoundtableKit/StreamingDiarizer.swift`、`SeatLights.swift`
   - 对照模型与强制对齐参考：[FluidInference/nemotron-3-diarization-coreml](https://huggingface.co/FluidInference/nemotron-3-diarization-coreml)、[nttcslab-sp/diar-forced-alignment](https://github.com/nttcslab-sp/diar-forced-alignment)

## 局限

1. **测试语言、人数与极端少话说话人边界**：完整 16 场 AMI 均为 3–4 人英文会议，尚未系统评测中文会议及 5 人以上真实会议。在 `IS1009a` 中，仅说 64 秒的少话者被我们的 int8 召回 6%（对方 int8 62%、原版 fp16 ANE 25%、GPU 43%）；虽然 16 场中仅这一场出现明显劣化，但对极少发言者敏感的场景仍应保持警惕，或考虑更高延迟档位（如 FluidInference `c128-split-w8a8`）。
2. **尚未覆盖的直接横比项**：尚未单独直测 FluidInference Core ML int8 与螺壳 Core AI int8 的单模型能耗对比（仅在 iPhone 圆桌整机功耗下测得相近区间，主要由语音识别主导），也未测 FluidInference 版在 iPhone 上的首次冷加载与独立内存，以及 2.3 ms 速度差具体来自网络图写法的哪几个算子。
3. **手机能耗换算与单轮 1× 误差边界**：iPhone Power Profiler 按 19 Wh 电池容量换算瓦数，绝对值存在约 10%–20% 误差（同机 ANE vs GPU 相对比例可靠），10× 跑 2 轮（ANE 额外功率 0.98 / 1.27 W）、1× 正常语速各跑 1 轮；三模型（说话人 + 识别 + 0.8B 整理）长时间真人麦克风热稳态尚未补测。
4. **已知运行时细节**：M3 Pro 上 Core AI 非高优先级调用曾短暂降速至约 94 ms（随后自愈，M6 未复现），应用已固定高优先级；`coreai-build` AOT 提前编译未通，当前依赖首次在线编译；磁盘余量极低时 macOS 可能静默清理或损坏编译缓存。

## 变更记录

- 2026-12-28：基于与 [FluidInference Core ML](https://huggingface.co/FluidInference/nemotron-3-diarization-coreml) 的深度全面对比重构全文与数据：① 将 4 场词级标注 AMI 升级为**完整 16 场 AMI 强制对齐测试**（`ami-test-16`，我们的 Core AI int8 `9.56%` 对对方 Core ML int8 `9.52%`，人数均对 `13/16`）；② 新增 M6 **8 位激活消融**（`11.09 → 10.51 ms` 但内存 `+63 MB`、编译 `+13 s`，放弃）与**同网络导出 Core ML / 内核双 ANE 日志实测**（`11.13` 对 `11.09 ms`、冷加载同为 ~19 s、默认均用 2 个 ANE，证伪框架与 ANE 数量假设）；③ 新增完整能力对比与选型表，并保留全部同文件 ANE vs GPU 实测与圆桌实战数据。
- 2026-12-25：首发，聚焦 M6 32 GB、M3 Pro 36 GB 与 iPhone 17 Pro Max（A19 Pro 12 GB）上 Nemotron 3 说话人分离模型的 ANE vs GPU 同文件能耗与 1×/10× 速度对比、AMI 4 场 2×2 质量对比、手机 10 分钟独立内存实测及圆桌 1.2 秒防闪灯预览落地，并公开代码与模型权重。
