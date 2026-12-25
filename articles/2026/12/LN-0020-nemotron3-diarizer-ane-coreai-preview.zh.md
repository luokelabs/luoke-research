---
id: LN-0020
title: "Nemotron 3 说话人模型：ANE 对比 GPU 实测"
subtitle: "M6 与 iPhone 实测：ANE 省电 50%–76%，正常语速快 20%–40%，四场真人会议误差仅差 0.5 点"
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
ogDescription: "在 M6、M3 Pro 与 iPhone 17 Pro Max 上同文件对比 Nemotron 3 说话人模型 ANE 与 GPU：单步省电 50%–76%，正常语速快 20%–40%，AMI 真人会议仅差 0.5 点。"
lang: zh
summary: "我们将流式说话人分离模型 NVIDIA Nemotron 3 Diarization 重建为跨 Mac 与 iPhone 通用的 100 MB Core AI int8 模型，并在 M6 32 GB、M3 Pro 36 GB 与 iPhone 17 Pro Max（A19 Pro 12 GB）上进行了同文件、同代码的 ANE 对比 GPU 系统实测。结果显示，无论桌面端还是手机端，ANE 都是更优选择：每次推理净能耗在 M6 上省电 50%（148 对 294 mJ，GPU 供电轨全程 0 W），在 iPhone 上省电 76%（约 57 对 240 mJ，仅约 GPU 的四分之一）；10 倍速满载时两芯片速度打平，但回到 1 倍正常语速后 GPU 因负载稀疏降频明显变慢，ANE 在 M6 上快 40%（12.4 对 20.6 ms）、在 iPhone 上快 20%（30.1 对 37.7 ms）。同文件判断一致率达 99.8%–99.99%，在 4 场共 92 分钟的 AMI 真人会议上，Core AI int8 ANE 与未压缩原版 fp16 GPU 的加权错误率仅差 0.5 个百分点（31.1% 对 30.6%）。在 iPhone 上独立连续跑 10 分钟稳占约 105 MB 内存（零增长），接入圆桌预览推理后座位灯延迟压至 1.18 秒且零闪烁。代码与模型权重均已公开。"
---

> 这是螺壳实验室的研究性发布：系统评估将流式说话人分离模型 [NVIDIA Nemotron 3 Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization)（基于 [FluidInference Core ML 权重](https://huggingface.co/FluidInference/nemotron-3-diarization-coreml)）迁移至 Core AI 后，在 Mac 与 iPhone 上 **ANE 对比 GPU** 的能耗、正常语速与满载速度、AMI 真人会议质量及内存表现。完整 Swift 集成与导出脚本已合并至 [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)，跨端通用的 Core AI int8 模型已发布在 [Hugging Face](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE)。

## 结论

- **能耗全面领先：M6 省电 50%，iPhone 省电 76%（仅约 GPU 的四分之一），且彻底释放 GPU**：同一份 100 MB Core AI int8 模型、同一段 Swift 代码（含 mel 特征与预览），仅切换 ANE 与 GPU，10 倍速喂录音测扣空闲净能耗：**M6 32 GB** 上 ANE 每次推理仅耗 **148 mJ**（GPU **294 mJ**），整机额外功耗 **2.88 W**（GPU 5.73 W）且 GPU 供电轨 `PP1b` 全程保持 **0.00 W**；**iPhone 17 Pro Max** 上 ANE 每次仅耗 **约 57 mJ**（GPU **约 240 mJ**），回到 1 倍正常语速时 ANE 额外功耗小到仪器测不出来（GPU 仍多耗 0.25 W）。
- **正常语速下 ANE 反而更快 20%–40%，打破「桌面端 GPU 更快」的惯例**：10 倍速连续满载（每秒 19.5 次）时，GPU 保持高频与 ANE 几乎打平（M6 12.2 对 12.6 ms；iPhone 27.9 对 27.2 ms）。但切换到真实会议的 **1 倍正常语速**（每秒 1.93 次）后，GPU 因负载稀疏降频明显变慢，ANE 几乎不受影响：**M6 上 ANE 快 40%（12.4 对 20.6 ms）**，**iPhone 上 ANE 快 20%（30.1 对 37.7 ms）**；在 M3 Pro 36 GB（Core ML W8A8）上 ANE 同样比 GPU 快 **43%**（14.7 对 25.7 ms）。
- **质量与工程落地经得起核验：AMI 4 场真人会议仅差 0.5 个百分点，手机独跑稳占 105 MB，座位灯 1.2 秒零闪烁**：同文件在 ANE 与 GPU 上运行，说话人判断一致率达 **99.83%–99.99%**；在 4 场共 92 分钟的 AMI 真人会议上，Core AI int8 ANE 的加权错误率为 **31.1%**，仅比未压缩原版 fp16 GPU（**30.6%**）高 0.5 个百分点（但话少的说话人更容易被合并，后文详述）。在 iPhone 17 Pro Max 单独连续运行 10 分钟净占内存仅 **105 MB**（其中 ANE 97.7 MB，零增长）；利用 ANE 仅 0.6% 的基础占用插入 0.64 秒预览推理并配防闪灯规则，Mac 与 iPhone 座位灯均从约 3 秒压至 **1.18 秒**且零闪烁。

## 数据

完整聚合指标见 [benchmarks.csv](../../../data/LN-0020/benchmarks.csv)。下面围绕 **ANE vs GPU** 依次展开：能耗与 1×/10× 速度对照、AMI 真人会议与合成录音质量对比、内存与冷编译对比，以及圆桌并发与预览实战数据。

### 1. 核心对照：M6 与 iPhone 17 Pro Max 上的 ANE vs GPU（能耗、供电轨与 1× / 10× 速度）

![M6 32 GB 与 iPhone 17 Pro Max 上 ANE vs GPU 单步能耗与 1x/10x 推理延迟对比](../../../assets/LN-0020/fig1-ane-vs-gpu-energy-speed.svg)

两边运行完全相同的 `nemotron3_fast32_int8.aimodel`（100 MB）与同一套 Swift 程序（含音频转 mel 与 0.64 s 预览推理），仅切换计算单元为 ANE 或 GPU。能耗在 10 倍实时语速（每秒 19.5 次推理）下交替跑多轮并扣除空闲功率测得（M6 4 轮 × 40 s、轮间差异小于 5%，SMC `PSTR`；iPhone 拔线 2 轮 × 90 s、`thermal 1`，Power Profiler 按 19 Wh 电池换算）；1 倍正常语速（每秒 1.93 次）各跑 1 遍 60 s：

| 同文件 ANE vs GPU 实测 | M6 ANE | M6 GPU | iPhone 17 Pro Max ANE | iPhone 17 Pro Max GPU |
|---|---:|---:|---:|---:|
| 每次推理净能耗（10× 实测） | **148 mJ** | 294 mJ | **57 mJ** | 240 mJ |
| 10× 整机额外功率（扣空闲） | **2.88 W** | 5.73 W | **1.13 W** | 4.70 W |
| 1× 正常语速额外功率（扣空闲） | — | — | **0.00 W** | 0.25 W |
| 10× 单次耗时 p50 / p90（ms） | **12.2 / 12.4** | 12.6 / 13.6 | 27.9 / 31.4 | **27.2 / 30.9** |
| **1× 正常语速单次耗时 p50 / p90（ms）** | **12.4 / 12.7** | 20.6 / 20.9 | **30.1 / 34.2** | 37.7 / 38.1 |
| 1× 正常语速最慢单次（ms） | **13.7** | 25.1 | **45.0** | 53.7 |
| 同文件判断一致率（10×） | 99.83% | — | 99.91% | — |

这组对照揭示了两个非常清晰的硬件规律：
- **GPU 在稀疏实时负载下会明显掉速，ANE 始终稳态**：连续 10× 轰炸时 GPU 保持高频，与 ANE 几乎打平；但一回到真实说话的 1× 语速（约每 0.5 秒才算 1 次），GPU 每次唤醒都在低频运行，中位延迟在 M6 上从 12.6 ms 涨到 **20.6 ms**（慢了 66%），在 iPhone 上从 27.2 ms 涨到 **37.7 ms**；而 ANE 在 M6 上稳如直线（12.2 → **12.4 ms**），在 iPhone 上仅微增到 **30.1 ms**。此外在 M6 1× 对比中，ANE 与 GPU 的 47,104 个逐帧判断一致率高达 **99.992%**。
- **M6 供电轨直接证实 GPU 彻底零占用**：在 M6 10× 实测中，跑 ANE 时整机多耗 **2.88 W**，其中 GPU 供电轨 `PP1b` 为 **0.00 W**（CPU 轨 `PP0b` +1.33 W，含 mel 特征与状态调度）；跑 GPU 时整机多耗 **5.73 W**（GPU 轨 +1.39 W，CPU 轨 +0.24 W）。把说话人模型放在 ANE 上，不仅省一半到四分之三的电，还把整颗 GPU 完整留给了大语言模型或图形渲染。

在 M3 Pro 36 GB 上对 Core ML `fast32-split-w8a8` 切换计算单元也验证了相同趋势（168 块实测）：

| M3 Pro 36 GB 计算单元对照 | 单次推理中位数（ms） | 内核 ANE 内存账本（MB） | 计算计划 ANE 算子数 |
|---|---:|---:|---|
| ANE（`.cpuAndNeuralEngine`） | **14.7** | 98 | 1,649 / 1,649 |
| GPU（`.cpuAndGPU`） | 25.7 | 0 | — |
| CPU（`.cpuOnly`） | 102.0 | 0 | — |

### 2. 质量对比：4 场 AMI 真人会议（92 分钟）与 3 段合成录音

![AMI 4 场真人会议 2x2 质量对比与同文件 ANE/GPU 一致率](../../../assets/LN-0020/fig2-quality-ami-and-agreement.svg)

同文件在 ANE 与 GPU 上运行一致率超过 99.8%，但要验证「从 fp16 转 Core AI 并量化到 int8」有没有损失，必须和**未压缩的原版 Core ML fp16 模型**对比。我们在 M3 Pro 上下载了爱丁堡大学 AMI 会议测试集的 4 场真人会议录音（`ES2004a`、`IS1009a`、`TS3003a`、`EN2002a`，Mix-Headset，每场 4 人、共 92 分钟，含自然重叠与抢话），做了一套完整的 **2×2 因子对照**（原版 fp16 vs Core AI int8 × GPU vs ANE，不留容差、重叠计入，DER 越低越好）：

| AMI 真人会议（4 人/场，DER 越低越好） | 原版 fp16 GPU | 原版 fp16 ANE | Core AI int8 GPU | Core AI int8 ANE |
|---|---:|---:|---:|---:|
| ES2004a（说话 923 s） | 27.0% | 27.0% | 27.1% | 27.5% |
| IS1009a（说话 696 s） | 26.1% | 27.2% | 26.9% | **28.1%** |
| TS3003a（说话 1,026 s） | 35.5% | 35.5% | 35.8% | 35.6% |
| EN2002a（说话 2,530 s） | 31.1% | 31.0% | 31.3% | 31.4% |
| **按说话时长加权（5,175 s）** | **30.6%** | **30.7%** | **30.9%** | **31.1%** |
| IS1009a 少话者槽位活跃时长（标注约 70 s） | 31 s | 20 s | 24 s | **6 s** |

三个关键观察：
- **整体差距只有 0.5 个百分点**：从原版 fp16 GPU（30.6%）到 Core AI int8 ANE（31.1%），拆解开来「换 ANE」带来 +0.1 点（30.6% → 30.7%），「压 int8」带来 +0.3 点（30.6% → 30.9%），两者叠加为 +0.5 点，整体相当稳健。
- **话少的人更容易被合并（必须提前知道的边界）**：`IS1009a` 差 2.0 个百分点，逐帧核查发现其中说话最少的两人（标注各约 70 秒）本就常被原版混淆，切到 ANE 与压成 8 位后进一步加剧——主要对应其中一位的槽位活跃时长从原版 GPU 的 **31 秒**一路降到原版 ANE **20 秒**、int8 GPU **24 秒**、int8 ANE **6 秒**。这和 FluidInference 报告的 8 位版本在 AMI 上数人正确率下降指向同一风险。
- **绝对值偏高源于词级标注口径，仅做横向对比**：四场会议的漏判帧中位音量仅比静音高 1–7 dB（真实说话比静音高 16–33 dB），说明官方词级时间戳把句间停顿也计入了说话时长。四组模型受此影响完全一致，适合彼此横比，但**不能拿这组绝对数字与外部 AMI 榜单直接比较**。

在 3 段多语种合成录音上（M3 Pro），Core AI int8 ANE 与未压缩原版 fp16 GPU 的对比同样非常接近（游戏节目那 1.2 点差距来自 8 位量化——未压缩的 Core AI fp16 在该段同样是 17.6%）：

| 合成语音录音（M3 Pro） | 逐帧判断一致率 | 原版 fp16 GPU（DER） | Core AI int8 ANE（DER） |
|---|---:|---:|---:|
| 5 语种 8 人圆桌（141 s） | 99.9% | 7.8% | 8.0% |
| 英文抢答节目（158 s） | 99.7% | 17.6% | 18.8% |
| 8 语种合成（83 s） | 98.6% | 37.7% | 35.6% |

### 3. 内存、编译与跨框架对照（Core AI ANE vs Core ML ANE & 手机 10 分钟独立内存）

![Core ML W8A8 与 Core AI int8 跨三设备冷编译耗时与 iPhone 17 Pro Max 10 分钟独立内存曲线](../../../assets/LN-0020/fig3-memory-and-compile.svg)

原有圆桌需要在 Mac（193 MB fp16 `fast32`）与 iPhone（97 MB Core ML W8A8）分别维护两套模型，且 Mac 首次冷编译高达 **41–54 秒**（M6 在后台并发下达 **93 秒**）。我们按 ANE 原生 **`(1, C, 1, T)` 布局、1×1 卷积、3 维注意力与防溢出 LayerNorm** 重建这 31 层 Transformer（直接按 `(B, T, C)` 导出会掉到 90% 一致率或掉出 ANE 慢至 64 ms），并逐通道 int8 量化导出为双端通用的 **100 MB** Core AI 模型：

| Core ML W8A8 vs Core AI int8（ANE） | M3 Pro Core ML | M3 Pro Core AI | M6 Core ML | M6 Core AI | iPhone Core ML | iPhone Core AI |
|---|---:|---:|---:|---:|---:|---:|
| 单次推理中位数（ms） | 14.0–14.7 | 14.8–15.1 | **8.7–9.1** | 11.7–12.3 | **16.7–19.9** | 21.9–26.2 |
| 首次冷编译耗时（s） | 41–54 | **10–14** | 93 | **20** | — | **8.4–9.0** |
| 缓存再次加载（s） | 0.09–0.14 | **0.02–0.04** | 0.07 | **0.02** | — | **0.1** |
| 模型占 ANE 内存（MB） | 98 | **95** | 134 | **97** | — | **97.7** |
| 加载后 App 额外内存（MB） | 23–27 | **5** | 23 | **5** | — | 7 |

注：Core AI int8 在 M6 与 iPhone 上单步比 Core ML W8A8 略慢 3–6 ms（推测因 Core ML W8A8 激活值也是 8 位，而 Core AI 版激活保留 fp16），但在每 2.56 秒才跑一次的节奏下无感，换来的是双端共用一份文件、更低内存与 3–4 倍更快的 Mac 首次编译。

为精确测量说话人模型在手机上的真实内存边界，我们制作了仅加载 Core AI 说话人模型 + 预览推理的独立 iOS 测试应用，在 iPhone 17 Pro Max 上以 4 倍速连续循环处理 **10 分钟**录音（234 次正式 + 937 次预览），记录 `phys_footprint` 与 ANE 账本：

| iPhone 17 Pro Max 独立运行内存（`phys_footprint`） | 首次冷加载（8.5 s） | 再次缓存加载（0.1 s） | ANE 计入内存 |
|---|---:|---:|---:|
| 加载前（空应用） | 8.7 MB | 8.7 MB | 0.0 MB |
| 加载完成后 | 119.3 MB | 110.5 MB | 95.2 MB |
| 连续处理 10 分钟录音（10 s → 600 s） | **114.6 → 114.7 MB** | **113.1 → 114.0 MB** | **97.7 MB** |
| 全程峰值 | **141.1 MB** | **115.3 MB** | 97.7 MB |
| 释放模型后 | 16.4 MB | 15.6 MB | 0.0 MB |

扣除 8.7 MB 空应用基线，说话人模型独立运行净占约 **105 MB**（其中 **97.7 MB** 为 ANE 权重，全部计入应用内存），**141.1 MB 峰值仅出现在 8.5 秒冷编译瞬间**，随后稳定在 114–115 MB 连续 10 分钟零增长、全程 `thermal 0`，释放后 ANE 归零、回落至约 16 MB。

### 4. 圆桌实战：0.6% ANE 占比、与 1.7B 识别并发及 1.2 秒防闪灯预览

![圆桌实时预览推理、防闪灯效果与并发 1.7B 语音识别抢占实测](../../../assets/LN-0020/fig4-roundtable-preview-and-contention.svg)

在 M3 Pro 上对单次推理拆解五步发现：CPU 侧 mel（0.87 ms）、投影与拼输入（0.09 ms）、读回（0.02 ms）与状态更新（0.14 ms）合计仅 **1.12 ms**，ANE 前向占 93%（14.70 ms），每 2.56 秒音频仅占 ANE 的 **0.6%**（同期 1.7B 语音识别占 25%–30%）；改 fp16 输入或 IOSurface 零拷贝仅差 0.1 ms（14.38 / 14.35 / 14.25 ms）。

真正制约交互体验的是算法攒满 32 + 4 帧带来的 **2.88 秒**窗口等待。我们利用空闲 ANE，在两次正式推理之间每 **0.64 秒**用状态副本多算一次预览（扣留最新 4 帧、算完即丢、不写回状态），正式结果与原版**逐位相同**；再叠加界面层三条防闪灯规则（至少亮 0.3 秒、停说保持 0.8 秒、别人开口立刻让位），在 M3 Pro、M6 与 iPhone 17 Pro Max 上均将座位灯从约 3 秒压至 **1.18 秒**（141 s 录音亮灯次数从 33 降至 16，短闪与中途短灭全部归零；iPhone 拔线整机功耗仅增约 0.18 W，在测试波动内；合入新版 Core AI v2 语音编码器后，全应用峰值内存从 **2.01 GB 降至 1.63 GB**，说话人模型占比不到 7%）。

同时测试说话人模型与同在 ANE 上运行的 1.7B 语音识别（约每 0.45 秒一次）并发时的互相影响（表内为语音识别单次更新耗时中位数，ms）：

| 说话人模型调用频率 | M3 Pro 第 1 轮（ms） | M3 Pro 第 2 轮（ms） | M6（ms） |
|---|---:|---:|---:|
| 关闭说话人模型（基线） | 135 | 108 | 74–79 |
| 每 2.56 秒一次（正式默认） | 139 | 112 | 76–78 |
| 每 0.64 秒一次（开启预览） | 117 | 114 | 76–78 |
| 每 0.32 秒一次（高频预览） | 127 | 134 | 76–78 |
| 连续满跑不留空隙 | **2,225** | **1,577** | **585–611** |

结果很明确：正常语速甚至每 0.32 秒高频预览都不会拖慢语音识别，无需错峰调度；但离线补跑积压音频时若连续满跑不留空，会把并发识别拖慢十几倍，必须限速留空。

## 怎么测的

- **硬件与系统**：Mac mini（M6 32 GB，macOS 27.0.1）；iPhone 17 Pro Max（A19 Pro 12 GB，iOS 27）；MacBook Pro（M3 Pro 36 GB，macOS 27.0.1）。
- **模型与配置**：源模型 `nvidia/Nemotron-3-Diarization`，fp16 基线来自 FluidInference `Nemotron3Diarizer_fast32.mlmodelc`（流式参数 `chunkLen=32`、`chunkRightContext=4`、`fifoLen=40`、`spkcacheLen=264`，固定 340 帧 × 80 ms）。Core AI int8 模型由 `tools/export_diarizer.py` 从同一 fp16 权重重建导出，入口 `t340`，全 fp16 IOSurface 输入输出、权重逐通道 int8。
- **ANE vs GPU 对比口径**：
  - 同文件、同代码（`diarcmp` / 独立 iOS 应用，含 mel 与预览），仅切换 `gpu: false / true`。
  - M6 10× 能耗跑 4 轮 × 40 s（交替顺序），由 SMC `PSTR`/`PP1b`/`PP0b`/`PP2b` 采样扣空闲算单步 mJ；M6 1× 速度跑 1 遍 60 s。
  - iPhone 拔线先冷却至 `thermal 1`，10× 能耗跑 2 轮 × 90 s（交替顺序）+ 1× 跑 1 遍 60 s，Xcode Power Profiler 按 19 Wh 电池换算并扣 3 段静置均值（0.92 W）。
- **质量与内存口径**：
  - `ami-test-4` 取爱丁堡大学 AMI 测试集 4 场 Mix-Headset 会议（`ES2004a`、`IS1009a`、`TS3003a`、`EN2002a`，共 92 分钟），由官方词级时间戳生成参考标注，无容差且计入重叠，按说话时长加权算 DER。
  - 内存读取进程 `phys_footprint` 及内核 ANE 账本 `ledger_tag_neural_footprint` / `ledger_tag_neural_nofootprint`。

## 怎么复现

完整代码与导出脚本已开源在 [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)，预转换模型已公开发布在 [luokelabs/Nemotron-3-Diarization-CoreAI-ANE](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE)（OpenMDW 1.1 许可）。

1. **下载预转换模型并运行命令行基准**（需要 macOS 27 / iOS 27）：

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

3. **关键源码入口**：
   - Core AI 模型加载（`gpu: false / true` 可切换 ANE/GPU）：`Kit/Sources/RoundtableKit/DiarizerModel.swift`、`CoreAIRun.swift`
   - 0.64 秒状态拷贝预览推理：`Kit/Sources/RoundtableKit/StreamingDiarizer.swift`
   - 三条防闪灯规则：`Kit/Sources/RoundtableKit/SeatLights.swift`
   - 导出脚本：`tools/export_diarizer.py`

## 局限

1. **AMI 仅测了 4 场，尚不足以统计人数判对率，且暴露出少话者风险**：4 场会议（92 分钟）足以看出 Core AI int8 ANE 与原版 fp16 GPU 的整体 DER 很接近（+0.5 点），但样本太少无法给出可靠的「数人正确率」百分比；同时 `IS1009a` 显示话少者（约 70 s）在 ANE + int8 下更容易被合并（槽位活跃时长从 31 s 降至 6 s），需要完整 16 场 AMI 测试及 fp16 / 混合精度对照验证。此外，词级标注把停顿计入说话导致绝对 DER 偏高，仅适合本组内部横比。
2. **手机功耗换算与单轮 1× 测试的误差边界**：iPhone Power Profiler 按 19 Wh 电池容量换算瓦数，绝对值存在约 10%–20% 误差（同机 ANE vs GPU 的相对比例可靠），且 10× 仅跑 2 轮（ANE 额外功耗两轮分别为 0.98 / 1.27 W）、1× 正常语速在 M6 与 iPhone 上各只跑了 1 轮。
3. **未与 NVIDIA 官方 PyTorch 原版直接比对，也未做真人麦克风实录**：质量基线为 FluidInference 的未压缩 fp16 Core ML 版；合入新版 v2 语音编码器后的手机拔线功耗、叠加 0.8B 整理模型三模型长跑热稳态均尚未补测。
4. **已知运行时细节**：M3 Pro 上 Core AI 非高优先级调用曾短暂降速至约 94 ms（随后自愈，M6 未复现），应用已固定高优先级；`coreai-build` 提前编译（AOT）在多款目标芯片上报错未通（可能与归一化中 `amax().clamp_min()` 写法有关），当前依赖首次在设备上在线编译；本机磁盘余量极低时 macOS 会静默清理或损坏编译缓存导致加载失败。

## 变更记录

- 2026-12-25：首发，聚焦 M6 32 GB、M3 Pro 36 GB 与 iPhone 17 Pro Max（A19 Pro 12 GB）上 Nemotron 3 说话人分离模型的 **ANE vs GPU** 同文件能耗与 1×/10× 速度对比、AMI 4 场真人会议 2×2 质量对比、手机 10 分钟独立内存实测及圆桌 1.2 秒防闪灯预览落地，并同步公开 [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo) 代码与 [luokelabs/Nemotron-3-Diarization-CoreAI-ANE](https://huggingface.co/luokelabs/Nemotron-3-Diarization-CoreAI-ANE) 模型权重。
