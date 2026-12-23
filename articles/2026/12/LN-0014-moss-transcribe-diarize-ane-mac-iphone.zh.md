---
id: LN-0014
title: "在 Mac 和 iPhone 的 ANE 上跑 MOSS 说话人转写"
subtitle: "端到端 0.9B 说话人转写实测：iPhone 上 ANE 快 30% 且省电 31%，M6 上 GPU 更快但 ANE 省电 39%。"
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
lang: zh
summary: "我们将端到端语音转写与说话人分离模型 MOSS-Transcribe-Diarize（0.9B）全链路迁至 Mac（M6 32 GB）与 iPhone 17 Pro Max（A19 Pro 12 GB）的 Apple 神经引擎（ANE），并与同口径 MLX GPU 做了端到端对比。结果显示结论按设备分化：iPhone 上 ANE 短句快 30%（177 对 253 ms）、流式净省电 31%（2.88 对 4.18 J/秒音频）；M6 上 GPU 全阶段算力更快（长对话 226 对 347 ms），ANE 的价值集中在扣待机省电 39% 与释放 GPU。进一步将 ANE 压至全 8 位（包体 1.40 GB）、扩展至 75 秒滑动窗口并叠加 13 MB 声纹模型后，在 iPhone 拔线 10 分钟连续多人转写中，ANE 全程不降速（1.00 → 1.05 秒）、单次更新净省电 41%（8.2 对 13.8 J）、峰值内存仅 1.65 GB；而 GPU 在第 5 分钟触发严重发热降频，更新拉长约 2.5 倍（0.97 → 2.45 秒）。代码、Swift 运行时与预转换模型权重均已公开。"
---

> 这是螺壳实验室的研究性发布：系统评估将端到端语音转写与说话人分离模型 [OpenMOSS-Team/MOSS-Transcribe-Diarize](https://huggingface.co/OpenMOSS-Team/MOSS-Transcribe-Diarize)（0.9B，Apache-2.0）搬上 Mac 与 iPhone Apple 神经引擎（ANE）的速度、能耗、发热与内存边界，以及在多人会议原型中的工程落地经验。导出脚本、评测工具与独立 Swift 运行时已开源在 [luokelabs/moss-transcribe-diarize-ane](https://github.com/luokelabs/moss-transcribe-diarize-ane)，预转换好的 ANE / GPU 模型权重已发布至 [Hugging Face](https://huggingface.co/luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE)；此前关于纯转写模型 Qwen3-ASR-1.7B 上 ANE 的实测见 [在 Mac 和 iPhone 的 ANE 上运行 Qwen3-ASR-1.7B](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone)。

## 结论

- **同一套模型，iPhone 选 ANE，M6 桌面端看场景**：在两边拉平相同优化（8 / 20 / 30 s 短窗口编码、流式草稿错位重对齐、单次最多核对 64 个草稿 token）后，**iPhone 17 Pro Max** 上 ANE 短句终稿比 GPU 快 **30%**（**177 对 253 ms**）、对话稳态更优（619 对 644 ms；p90 为 1,121 对 1,853 ms）、流式每秒音频净省电 **31%**（**2.88 对 4.18 J**）；而在 **M6 32 GB** 上，GPU 无论编码、预填还是解码都更快（短句 **104 对 114 ms**，26 s 对话 **226 对 347 ms**），ANE 真正的优势是**扣待机净省电 39%**（**23.4 对 38.6 J/条**）、整机功率低 37%（23.3 对 37.2 W），且全程释放 GPU 算力。
- **为什么同样上 ANE，Qwen3-ASR-1.7B 在 M6 能快 1.8 倍，MOSS 却跑不赢 GPU**：核心由模型结构决定。Qwen3-ASR-1.7B 采用原生 **8 s 分块编码器**（已满窗口的编码特征与音频 KV 可跨草稿直接复用）配 **1.7B 大解码器**（单步 ANE 打平 GPU）；而 MOSS 采用 **Whisper-medium 30 s 全局双向编码器**（每多说 1 s 前序帧全变，超过 90% 的提示行无法复用，ANE 30 s 编码需 142 ms）配 **0.6B 小解码器**（M6 GPU 单字仅 5.9 ms，ANE 固定调度与 KV 读写开销将其留在 7.9 ms）。
- **全 8 位 ANE 手机圆桌：内存少超 1 GB，连续 10 分钟不热降频，单次更新省电 41%**：Core ML 多函数包虽在磁盘去重，但在 ANE 内存中每激活一个 fp16 短窗口仍各自驻留 ~610 MB 副本；改为「单编码器按需常驻」后，ANE 基准峰值内存从 **2.69 / 2.79 GB 降至 1.70 / 1.77 GB**。进一步将短窗口编码器与词嵌入表全部压至 8 位（整包从 **1.87 GB 降至 1.40 GB**，接近 GPU 的 1.32 GB）、解码器扩至 **CAP 2048（75 s 滑动窗口）**并叠加 13 MB `WeSpeaker-ResNet34-LM` 声纹后，ANE 版在手机多人圆桌实测中认人追平 GPU 120 s 版（圆桌 8/8、抢答 7/8、8 语种 7/8），峰值内存稳定在 **1.63–1.65 GB**（比 GPU 版少超 1 GB）。在**拔线 10 分钟连续转写**中，GPU 仅 5 分钟便触发严重发热（2 级）被迫降频，更新耗时从 0.97 s 跌至 **2.45 s**；ANE 全程稳在 **1.00 → 1.05 s**，多完成 52% 更新（**428 对 282 次**），单次更新净耗电低 **41%**（**8.2 对 13.8 J**）。

## 数据

完整汇总指标见 [benchmarks.csv](../../../data/LN-0014/benchmarks.csv)。下面依次展开跨设备公平对照、分阶段拆解、与 Qwen3-ASR-1.7B 的架构差异、关键工程优化消融、iPhone 耗电与内存细节，以及多人圆桌集成实测。

### 1. Mac（M6 32 GB）与 iPhone 17 Pro Max 最终公平对照

![跨设备反转：iPhone 17 Pro Max 与 Mac M6 流式延迟与净耗电对比](../../../assets/LN-0014/fig1-device-reversal.svg)

两端均使用同一套流式协议（每秒刷新一次、上一次输出作草稿、单次最多核对 64 个 token）、同一套 8 / 20 / 30 s 编码器权重；ANE 侧启用「单编码器常驻」与三档 KV 共享权重包。准确率在 M6 上基于 `luoke-bench` 300 条真人短句（原版 fp32 基准 93.90%）及 24 段拼接多人对话评测，在 iPhone 上基于 16 条均衡子集评测。

| 流式终稿指标（中位数） | iPhone ANE | iPhone GPU | M6 ANE | M6 GPU |
|---|---:|---:|---:|---:|
| 短句终稿延迟 p50 / p90（ms） | **177 / 258** | 253 / 347 | 114 / 230 | **104 / 164** |
| 26 s 对话终稿延迟 p50（ms） | **619** | 644 | 347 | **226** |
| 短句字准确率（%） | 93.1 | 93.1 | 93.61 | 93.74 |
| 多人对话 CER / cpCER（%） | — | — | 2.15 / 6.22 | 2.15 / 6.22 |
| 整机平均功率（W） | **7.48** | 8.09 | **23.3** | 37.2 |
| 扣待机净耗电 | **2.88 J/s** | 4.18 J/s | **23.4 J/条** | 38.6 J/条 |
| 运行内存 p50 / 峰值（GB） | 1.67 / 1.70 | **1.19 / 1.40** | **1.60 / 1.77** | 1.81 / 2.80 |
| 首次加载编译耗时（s） | 82 | **4** | 1.7 | 1.7 |

注：
- iPhone 与 M6 不可直接跨设备比绝对值：测试集条数（16 条对 324 条）、内存口径（iPhone 为 App `phys_footprint`，M6 为整机 wired 增量；M6 进程自身 RSS 为 ANE 0.50 GB 对 GPU 2.55 GB）与耗电单位（iPhone 按每秒音频净耗电，M6 按每条净耗电；含待机 7.24 W 时 M6 为 ANE 34.0 对 GPU 47.9 J/条）均不同，仅适合同设备内横比 ANE 与 GPU。
- M6 上 24 段多人对话的说话人数判对率在原版 fp32、GPU 与 ANE 上完全一致（均为 23/24，起始时间平均误差 0.37 s）；iPhone 上 16 条输出文字与 M6 ANE 逐条一致（16/16）。

### 2. 分阶段耗时拆解：为什么手机和 M6 结论相反

![26 秒多人对话终稿分阶段耗时拆解](../../../assets/LN-0014/fig2-stage-breakdown.svg)

将 26 s 多人对话的最后一次请求拆成**音频编码、提示预填（Prefill）与草稿解码（Decode）**三个阶段（单位 ms，中位数）：

| 26 s 对话终稿阶段（p50） | iPhone ANE | iPhone GPU | M6 ANE | M6 GPU |
|---|---:|---:|---:|---:|
| 音频编码（30 s 窗口，ms） | 260 | **187** | 142 | **80** |
| 提示预填（约 420 行，ms） | 144 | **113** | 77 | **41** |
| 草稿解码（约 135 token，64 宽，ms） | **204** | 339 | 128 | **96** |
| 无草稿逐字解码（ms/token） | — | — | 7.9 | **5.9** |

- **M6 上 GPU 三步全快**：同等工作量下，M6 GPU 的 30 s 编码快 1.8 倍，预填快约 2 倍（10.4k 对 5.4k 行/秒），无草稿逐字解码快 1.3 倍，64 宽草稿单次验证快 1.2 倍（15.2 对 18.3 ms）。早期我们曾测出 M6 短句 ANE 领先（113 对 146 ms），当时是因为 GPU 尚未接入蒸馏短窗口编码器（仍按 30 s 补齐，耗时 80 ms，而 ANE 8 s 窗口仅 33 ms）；给 GPU 接上同一套短窗口后，GPU 短句立刻反超至 104 ms。
- **iPhone 上 ANE 靠解码与短句反超**：移动端 GPU 算力与带宽显著弱于桌面端 M6，26 s 对话解码环节 GPU（339 ms）比 ANE（204 ms）慢了 66%；短句流式中，ANE 在编码（49 对 66 ms）、预填（44 对 85 ms）与解码（70 对 104 ms）三步全面领先。

### 3. 架构复盘：MOSS（0.9B）对比 Qwen3-ASR-1.7B（M6 同机）

同样跑在 M6 32 GB 的 ANE 上，为何此前 [LN-0008](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) 中 Qwen3-ASR-1.7B 能比 GPU 快约 1.8 倍，而 MOSS 却由 GPU 领先？对照两者底层结构一目了然：

| 对比维度（M6 32 GB） | Qwen3-ASR-1.7B（ANE 快 1.8×） | MOSS-Transcribe-Diarize 0.9B（GPU 更快） |
|---|---|---|
| 解码器规模与 1-token 延迟（ANE / GPU，ms） | 1.7B：13.5 / 13.3 | 0.6B：7.9 / 5.9 |
| 音频编码器窗口与耗时（ANE，ms） | 原生 8 s 分块（复用后 19） | Whisper 30 s 全局（142） |
| 跨草稿音频 KV 复用 | 支持（已满 8 s 块冻结复用） | 几乎不可用（仅复用约 10% 固定文本） |
| 典型单次输出与格式 | 纯文字短句，验证调用约 4 次 | 带 `[时间][S01]` 标签，对话约 20.8 次 |
| 解码器量化位数 | 4 位 GPTQ + `down_proj` INT8 | INT8 逐通道（3 档共享权重） |

这个对照印证了一个清晰的端侧选型规律：**解码器越大、编码越可局部冻结复用，ANE 越容易在绝对速度上反超 GPU；小解码器 + 全局重算编码器在桌面端往往拼不过大 GPU，ANE 的核心价值回归到省电与卸载 GPU。**

### 4. 从初版移植到默认配置：五项关键工程优化消融

![M6 ANE 延迟压降路径与双端单编码器峰值内存优化](../../../assets/LN-0014/fig3-memory-optimization.svg)

刚把 MOSS 原样搬上 M6 ANE 时，短句需 241 ms、对话需 1,270 ms、加载后多占 +3.1 GB 固定内存。逐项拆解瓶颈后，五项优化分别带来如下实测变化：

| 工程优化项 | 优化前 | 优化后 | 精度与工程代价 |
|---|---:|---:|---|
| 1. 解码器 3 档（256/512/1024）共用一份权重（M6） | 3.1 GB | **1.7 GB** | 磁盘 1.8 → 0.6 GB；短句 p50 +8 ms（239 → 247 ms），300/24 文字一致 |
| 2. 30 s 编码器 SmoothQuant + 部分 W8A8（M6） | 157 ms | **143 ms** | 120/146 线性层量化、`fc2`/adaptor 留 fp16；准确率 93.74% → 93.72% |
| 3. 蒸馏短窗口编码器 8+20 s（M6 短句终稿 / 净耗电） | 238 ms / 28.3 J | **131 ms / 16.5 J** | 准确率 93.72% → 93.61%（仅单档 20 s 可达 93.88%） |
| 4. 对话流式化 + 草稿错位重对齐（M6 ANE 对话） | 1,260 ms | **346 ms** | 无损贪心验证；单次前向次数 73.5 → 20.8 |
| 5. 单编码器按需常驻（iPhone / M6 峰值内存） | 2.69 / 2.79 GB | **1.70 / 1.77 GB** | 窗口切换加载 +60–145 ms（iPhone）/ +40–70 ms（M6） |

几个关键踩坑点：
- **文本重编码悄悄破坏草稿**：MOSS 原始输出会拆成 `]` 与 `[S` 两个 token，把上次文本重新 tokenize 会合并成 `][` 与 `S`，导致文本草稿每次都在第 5 个 token 断裂。直接传递**上一次输出的 token id** 立刻修复。
- **时间戳微漂移导致整段草稿作废**：流式重转写时，只要某处时间戳变动 0.01 s（如 `[12.02]` 变成 `[12.03]`），严格前缀匹配就会丢弃后面整段草稿。改为允许单 token 替换并在指针附近 `[j-6, j+8]` 查找末 2/1 token 重对齐后，验证结果与贪心逐字生成完全等价，对话终稿延迟直接降幅达 73%。
- **多函数 Core ML 包在内存里并不共享权重**：将 4 / 8 / 12 / 20 s 打包成单个多函数 `.mlmodelc` 后，磁盘只占 599 MB（权重去重），但逐 100 ms 追踪发现 ANE 每激活一个窗口函数都会各自驻留一整份 ~610 MB fp16 权重。改为同一时间只持有一个编码器、切换时显式释放旧对象，直接把 iPhone 峰值从 2.69 GB 压回 1.70 GB（12 s 单档虽同样压至 1.71 GB，但短句慢 20 ms，因此最终默认选 8+20+30 s 按需切换）。

### 5. iPhone 17 Pro Max 耗电与内存复测（拔线 Power Profiler）

为验证「单编码器按需切换」会不会因重复加载拖垮续航，我们在拔线冷机状态下用 iOS Power Profiler 对三种配置做了 6 组正反序交叉录制（每配置 2 遍取均值，按每秒音频扣静置基线折算净耗电）：

| iPhone 17 Pro Max（6 组交叉均值） | ANE 单编码器（新默认） | ANE 全部常驻 | GPU（MLX Swift） |
|---|---:|---:|---:|
| 流式：每秒音频净耗电（J/s） | **2.88** | 2.90 | 4.18 |
| 流式：整机平均功率（W） | **7.48** | 7.62 | 8.09 |
| 离线：每秒音频净耗电（J/s） | **0.58** | 0.57 | 0.72 |
| 离线：整机平均功率（W） | **7.33** | 7.41 | 8.60 |
| 流式运行内存 p50 / 峰值（GB） | **1.67 / 1.70** | 2.67 / 2.69 | 1.19 / 1.40 |

结果非常明确：单编码器切换带来的耗电变化不到 1%–2%（小于同配置两遍测试 5% 的正常波动），却白省了近 1 GB 峰值内存；相比 GPU，ANE 流式省电 **31%**、离线省电 **19%**。

### 6. 落地手机多人圆桌：全 8 位 ANE（75 s 窗口）对比 GPU（120 s 窗口）

![MOSS-Transcribe-Diarize 端侧 ANE 推理与多人圆桌融合架构](../../../assets/LN-0014/fig4-architecture-roundtable.svg)

将 MOSS 接入多人会议原型（`roundtable-demo`）时，实测暴露了四个在 26 s 短对话集上看不出来的问题：
1. **长录音认不回老说话人**：在 5 语种 8 人圆桌样例上，前 8 人首次开口全部分对，但老说话人再次开口时 8 次有 7 次被分配成新编号，导致 8 人被拆成 15 人（DER 高达 45.0%）。
2. **多语种上下文带偏日韩文**：当前文出现德语等拉丁语系时，MOSS 会把随后的日语、韩语写成拉丁拼音（8 语种录音 WER 达 27.2%）；单句单独听则能正常输出日韩文字。
3. **长录音越聊越慢**：每 1 s 重听最近 120 s 并全量重写，手机 GPU 版最慢单次更新达 **16.5 s**。
4. **ANE 原版容量与包体偏大**：早期 ANE 解码器上限 CAP 1024 仅容约 1 分钟音频，且短窗口编码器与词嵌入表均为 16 位，整包达 **1,868 MB**（GPU 为 1,323 MB）。

我们用四项组合改造把 **ANE 全 8 位版**与 **GPU 版**双双接进了 iPhone 圆桌 App：
- **叠加轻量声纹 + 跨窗口映射保持**：将 `WeSpeaker-ResNet34-LM` 转为 13 MB Core ML 模型（余弦相似度 0.9999，CPU 20–80 ms），设 **2.2 s** 判新门槛并锁定座位号；修复了 75 s 切窗口时重置说话人映射，以及单独发言不满 1.5 s（或重叠导致声纹为空）被误拆成新人的两处漏洞，把 ANE 75 s 窗口在英文抢答上的首次认人从 **4/8 拉回 7/8**（与 GPU 120 s 版持平）。
- **日韩单句纠偏 + 25 s 增量重写**：对疑似异常拉丁化句子单句重听纠偏（8 语种 WER 从 27.2% 降至 1.6% / 4.2%）；平时只重写最近 25 s，仅在分段定稿或结束时完整核对。
- **ANE 扩展 CAP 2048 + 全链路 8 位压缩 + 启动预热**：解码器扩展至 `CAP 1024 + 2048` 共享权重包支持 **75 s 滑动窗口**；8 / 20 s 短窗口编码器压至逐通道 INT8（628 → **314 MB**，误差约 2%），词嵌入表压至逐行 INT8（311 → **156 MB**，平均误差 1.8%），ANE 总包体从 **1,868 MB 压至 1,399 MB（−25%）**；并在启动时预编译全部三个编码窗口，消除了中途 10–15 s 的首次编译卡顿。

| 手机圆桌实测（iPhone 17 Pro Max） | GPU 120 s（认人 / DER / WER） | **ANE 8 位 75 s（认人 / DER / WER）** | 更新耗时 p50 / p90 / 最慢（ANE vs GPU，s） | 峰值内存（ANE vs GPU，GB） |
|---|---|---|---|---|
| 圆桌样例（5 语种，8 人） | 8/8 / 8.0% / **3.9%** | **8/8 / 7.3%** / 5.2% | 1.05 / **1.73 / 4.67** vs 1.00 / 1.86 / 8.19 | **1.64** vs 2.85 |
| 英文抢答（重度抢话，8 人） | 7/8 / 8.9% / **7.8%** | **7/8 / 8.9%** / 8.8% | **0.93 / 1.53 / 3.88** vs 1.12 / 2.12 / 6.29 | **1.64** vs 2.66 |
| 8 语种合成（8 人） | 7/8 / **14.2% / 1.6%** | 7/8 / 14.7% / 4.2% | **0.85 / 1.83 / 4.00** vs 1.02 / 3.96 / 8.25 | **1.63** vs 2.64 |
| 4 段真人中文长录音（9–11 人，Mac） | 全对 / 15.7% / — | — | — | — |

结果呈现非常清晰的工程取舍：
- **ANE 8 位版在手机圆桌上更稳、更省内存**：三段短圆桌测试全程 `thermal 0` 不发热，峰值内存稳定在 **1.63–1.64 GB**（比 GPU 版省 **1.0–1.2 GB**），最慢更新为 GPU 版的 48%–62%（3.88–4.67 s 对 6.29–8.25 s），p90 也更低（1.53–1.83 s 对 1.86–3.96 s，圆桌样例上两边接近）。
- **GPU 120 s 版在错词率上略占优**：受 75 s 窗口与 8 位量化叠加影响，ANE 8 位版错词率比 GPU 120 s 版略高 1.0–2.6 个百分点（圆桌 5.2% 对 3.9%、抢答 8.8% 对 7.8%、8 语种 4.2% 对 1.6%），但重度抢话下两边仍远胜独立分离原方案（英文抢答原方案 WER 22.2%、DER 17.6%）。

### 7. 拔线 10 分钟连续转写：发热降频与单次更新能效

![iPhone 17 Pro Max 拔线 10 分钟连续转写功率与更新耗时对比](../../../assets/LN-0014/fig5-phone-soak.svg)

为检验手机在真实长会议场景下的温升与稳态功耗，我们在 **iPhone 17 Pro Max 拔线电池供电**、固定亮度、Wi-Fi 无线连接状态下，用同一 App 连续播放 10 分 11 秒多人录音，按「2 分钟静置 → 10 分钟 ANE → 3 分钟降温 → 10 分钟 GPU → 2 分钟静置」顺序录制全程 Power Profiler 与内存/温控日志：

| 10 分钟拔线连续转写（iPhone 17 Pro Max） | **ANE 8 位（75 s）** | GPU MLX（120 s） |
|---|---:|---:|
| 平均功率 / 掉电速率 | **6.32 W（33.2 %/h）** | 6.67 W（35.1 %/h） |
| 第 1 → 第 10 分钟功率（W） | **5.45 → 6.44** | 8.89 → 5.72 |
| 发热状态拐点（s） | **497 s 升至 1 级** | 66 s 升至 1 级 / 295 s 升至 2 级 |
| 更新耗时 p50（开头 → 结尾，s） | **1.00 → 1.05** | 0.97 → 2.45 |
| 更新耗时 p50 / p90 / 最慢（s） | **1.03 / 1.97 / 15.2** | 1.37 / 4.53 / 19.2 |
| 完成更新次数 / 超过 5 s 次数 | **428 / 5** | 282 / 25 |
| 单次更新净耗电（扣待机，J） | **8.2** | 13.8 |
| 峰值内存（GB） | **1.65** | 2.69 |

这组 10 分钟长跑揭示了一个容易被单看平均功率掩盖的现象：
- **平均功率只差 5%（6.32 对 6.67 W），是因为 GPU 在第 5 分钟严重过热降频了**：GPU 开跑第 1 分钟功率飙到 **8.89 W**，仅 66 s 即升至 1 级发热、295 s 进入 2 级（严重发热），随后功率被迫一路压回 **5.72 W**，每 2 分钟中位更新耗时从 0.97 s 拉长至 **2.45 s**（慢了约 2.5 倍），全程只完成 282 次更新。
- **ANE 全程稳态不掉速，单次更新净省电 41%**：ANE 前 8 分钟保持 `thermal 0`（497 s 才轻微升温至 1 级），每 2 分钟中位耗时稳定在 **1.00 → 1.05 → 0.99 → 0.98 → 1.05 s**，10 分钟完成 **428 次更新**（比 GPU 多 52%），扣除约 0.6 W 静置基线后，单次更新净耗电仅 **8.2 J**（GPU 为 13.8 J，ANE 省 **41%**）。
- **暴露出切窗卡顿长尾并完成多轮定位修复**：尽管 ANE 超过 5 s 的更新远少于 GPU（5 次对 25 次），但最慢一次仍出现 **15.2 s** 卡顿（394 次解码调用、1,633 token），定位发生在 75 s 切窗口瞬间草稿失配（GPU 切窗同样出现最高 19.2 s 卡顿）。进一步排查日志找到四处根因：① 词表把 `.[` 合并为单 token，旧代码只认独立 `[`，导致切窗时结束时间与说话人编号漏换算；② 两条短草稿并成一句后未按已写词跳转续对齐；③ 时间戳末位微漂移（如 `4.12` → `4.11`）未沿用偏移预测；④ 模型偶发陷入重复生成（极端写出 4,110 token）。在 Mac 与 iPhone 上对同一段 10 分钟录音（75 s 窗）分别验证「草稿对齐 + 防重复」与「切窗分次重写（每次上限 80 次调用且不阻塞正常出字）」：

| 10 分钟录音切窗卡顿修复（75 s 窗） | 修复前 | 仅草稿对齐+防重复 | 分次重写（不阻塞出字） |
|---|---:|---:|---:|
| iPhone ANE 最慢更新（s） | 15.2 | 13.9 | **3.9** |
| iPhone ANE 更新 p50 / p90（s） | 1.03 / 1.97 | 1.01 / 1.97 | 1.07 / 2.04 |
| iPhone ANE 超过 5 s 次数 | 5 | 3 | **0** |
| iPhone ANE 总错词率（1,628 词，%） | 12.5 | **11.5** | 16.1 |
| Mac GPU 最慢更新（s） | 69.6 | **5.3** | — |
| Mac GPU 超过 2 s 次数 / 总调用 | 41 / 17,210 | **12 / 12,732** | — |

注：
- 「仅草稿对齐 + 防重复」在 Mac 上已将最慢更新从 69.6 s（极端重复循环）压至 **5.3 s**（p50 0.76 → 0.61 s，p90 1.70 → 1.29 s，补加句内重复拦截后触发样例 40.4 → **3.7 s**，8 段录音分数完全不变），在 iPhone 上也将 10 分钟总错词率从 12.5% 降至 **11.5%**、综艺/多语言最慢分别降至 3.0 s / 3.2 s，但 10 分钟录音中 ANE 切窗新旧文本差异更大，仍留有一次 13.9 s 卡顿。
- 「分次重写」成功将 iPhone 10 分钟最慢更新压至 **3.9 s**、**超过 5 s 卡顿归零**（综艺 2.9 s、多语言 3.1 s），但因分次重写期间音频继续推进导致 10 分钟拼接总错词率升至 16.1%（Mac 同逻辑 10.6% → 12.7%；若直接跳过整窗重写则多语言 WER 会飙升至 18.8%）。我们正验证「先定格整段快照、再分次重写」以兼顾低尾延迟与不掉准确率；以上全部为 Swift 推理调度改动，**不影响已上传 Hugging Face 的 2.72 GB 模型权重**。

## 怎么测的

- **硬件与系统**：Mac mini（M6 32 GB，macOS 27）；iPhone 17 Pro Max（A19 Pro 12 GB，iOS 27，电池供电）；辅助开发与圆桌 Mac 端验证机为 MacBook Pro（M3 Pro 36 GB）。
- **模型与量化**：源模型 `OpenMOSS-Team/MOSS-Transcribe-Diarize`（BF16，约 1.7 GB）。
  - **ANE 基准版（约 1.77 GB，第 1–5 节）与圆桌全 8 位版（约 1.40 GB，第 6 节）**：基准版含 Core ML fp16 短窗口编码器（599 MB）、W8A8 30 s 编码器（299 MB）、Core AI INT8 三档共享解码器（573 MB）与 fp16 `mmap` 词表（297 MB）；圆桌全 8 位版进一步将短窗口编码器（314 MB）与词嵌入表（156 MB）压至 INT8，解码器扩为 `CAP 1024 + 2048` 共享包（599 MB），加 16 MB 声纹与词典共 **1,399 MB**。
  - **GPU 版（圆桌打包约 1.32 GB，iOS）**：8 位短窗口与 30 s 编码器（共约 674 MB）+ MLX 8-bit（group 64）解码器（含共享词表约 633 MB）+ 16 MB 声纹与词典；第 1–5 节基准测速沿用与 ANE 同套 Core ML 编码器文件以确保公平。
- **短窗口蒸馏**：在 M6 上使用 Common Voice 中文（29,205 条 / 42.05 h）与 ASCEND（9,309 条 / 8.56 h）共 50.6 小时音频，以原版 fp32 30 s 编码器为教师、sigmoid-GELU 编码器为学生，按 4 / 8 / 12 / 20 / 30 s 多窗口相对平方误差蒸馏 3,000 步（AdamW，lr `1e-5`）。因 30 s 窗口蒸馏后误差反而上升（0.5% → 6.9%），最终 30 s 保留原版 W8A8，仅短窗口采用蒸馏权重。
- **评测集与打分**：
  - M6：`luoke-bench-voice-300`（AISHELL 150 + Common Voice 100 + ASCEND 50）按 `score_text` 算字准确率；24 段 2–3 人合成对话（每段 22–28 s，固定种子由 AISHELL 拼接）评 CER、最佳说话人置换 cpCER、说话人数判对率与起始时间 MAE。
  - iPhone：从上述语料抽取 16 条均衡子集（3 个 bench 各 4 条 + 4 段对话，共 173 次流式请求），每轮跑 3 遍取中位数。
  - 功耗口径：M6 经空闲门禁确认无其他重负载后，使用 SMC `PSTR` / `PP1b` / `PP0b` 每 0.5 s 采样，扣除待机功率（7.24 W）算每条净耗电；iPhone 拔线用 Power Profiler 按 19 Wh 电池容量换算并扣除静置基线，按每条实测耗时折算为同等 16 条音频的每秒净耗电。

## 怎么复现

完整的导出与量化脚本、短窗口蒸馏代码、评测与耗电解析脚本，以及独立可编译的 Swift 运行时（`MossKit` + `mossbench`）均已公开在 [luokelabs/moss-transcribe-diarize-ane](https://github.com/luokelabs/moss-transcribe-diarize-ane)；预转换好的全 8 位 ANE 版（`ane/`，1.40 GB）与 GPU 版（`gpu/`，1.32 GB）权重已上传至 [Hugging Face](https://huggingface.co/luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE)，可直接下载运行而无需从头蒸馏：

```bash
git clone https://github.com/luokelabs/moss-transcribe-diarize-ane && cd moss-transcribe-diarize-ane
hf download luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE --local-dir models/hf
cd swift && xcodebuild -scheme mossbench -destination platform=macOS -configuration Release -derivedDataPath .build/dd build
.build/dd/Build/Products/Release/mossbench ../models/hf/ane meeting.wav out.json 1 75 25 ane
```

1. **开源代码仓库、预转换权重与上游依赖**：
   - 完整导出脚本与 Swift 运行时：[luokelabs/moss-transcribe-diarize-ane](https://github.com/luokelabs/moss-transcribe-diarize-ane)（含完整数据 `docs/results.md` 与工程笔记 `docs/engineering_notes.md`）
   - 预转换 ANE / GPU 模型权重：[luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE](https://huggingface.co/luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE)（44 个文件，共 2.72 GB）
   - 原始模型权重：[OpenMOSS-Team/MOSS-Transcribe-Diarize](https://huggingface.co/OpenMOSS-Team/MOSS-Transcribe-Diarize)
   - 声纹模型：[WeSpeaker ResNet34-LM](https://github.com/wenet-e2e/wespeaker)
   - 语音评测集：[luokelabs/luoke-bench](https://github.com/luokelabs/luoke-bench)
   - 多人圆桌演示应用与 Core AI 桥接参考：[luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)、[Anemll/anemll-forge](https://github.com/Anemll/anemll-forge)
2. **编码器导出要点（Core ML）**：
   - 将 Whisper-medium 24 层编码器 + 4× 时间合并 + `VQAdaptor` 导出为单模块，所有 GELU 替换为 `x * sigmoid(1.5957691216057308 * (x + 0.044715 * x^3))`；
   - 30 s 编码器做 SmoothQuant（α=0.5 折叠至 LayerNorm 与 `v_proj`），对 `q/k/v/o/fc1` 施加 W8A8 量化（`calibration_op_group_size=64`），`fc2` 与 adaptor 保持 fp16；
   - 短窗口需先按多窗口长度蒸馏再导出为多函数 `.mlmodelc`，运行时建议仅常驻当前窗口以控内存。
3. **解码器导出要点（Core AI）**：
   - 导出 28 层 Qwen3-0.6B 为 4 块 × 7 层 + 4 段输出头，INT8 逐通道量化，`down_proj` 施加 128 静态缩放，RMSNorm 先按 `max|x|` 归一化；
   - 将 CAP 256 / 512 / 1024 的 `v1`/`v8` 入口与 `p64@1024` 合并进单一 7 入口共享权重包；
   - 流式草稿直接传上一次输出 token id，并在 `Draft` 校验层实现错位重对齐（允许单 token 替换或邻域 `[j-6, j+8]` 查找末 2/1 token）。

## 局限

1. **切窗口卡顿与错词率的兼得方案仍在收尾**：针对 10 分钟拔线测试暴露的 5–15 s 切窗卡顿，「草稿对齐 + 防重复」已将 Mac 最慢更新压至 5.3 s、iPhone 10 分钟总 WER 从 12.5% 降至 11.5%（但 iPhone ANE 仍留一次 13.9 s 卡顿）；进一步加入「分次重写」虽将 iPhone 最慢更新压至 **3.9 s** 且 >5 s 卡顿归零，却使 10 分钟总 WER 升至 16.1%。目前正验证「先定格快照再分次重写」方案并准备推送 Swift 修复（均不涉及已发布的 Hugging Face 模型权重）。
2. **10 分钟拔线测试的口径限制**：每边仅测 1 轮，且 GPU 排在 ANE 之后开跑时手机尚有轻微余温（`t=0` 短暂 1 级，12 s 后回落至 0 级再升温）；两边窗口长度不同（75 s 对 120 s），对比的是两个可交付配置而非纯芯片同窗算力；反序（GPU 先跑）复测待补。
3. **ANE 8 位圆桌版的 WER、首次编译与尚未覆盖的手机场景**：受限于 75 s 滑动窗口与 8 位压缩，ANE 版在三段圆桌录音上的错词率比 GPU 120 s 版高 1.0–2.6 个百分点，首次装机编译需约 71–140 s（二次打开 1–2 s）；另外，ANE 切后台/锁屏保活、手机真人麦克风、30–60 分钟超长会议与外放声音检查均尚未实测。
4. **手机短句基准样本量与耗电估算误差**：第 1、5 节的 iPhone 延迟与耗电基于 16 条均衡子集（非全量 324 条），音频特征预计算未计入延迟；Power Profiler 经电池放电百分比折算为瓦数存在约 10%–20% 绝对值误差（同机横向对比比例可靠）。
5. **M6 驱动开销、开源仓库从零冷构建与边缘情况**：M6 实测中 ANE 侧 CPU 供电轨占 8.65 W（GPU 侧 4.65 W），迁移至 Swift 后整机功耗有望进一步下降；用户现可直接从 Hugging Face 下载预转换权重快速运行，但若从空目录从零复现整套转换流程（含约 3 小时短窗口蒸馏），尚未做过端到端冷跑验证；0.6B 解码器 4 位量化边界未测；8 语种合成录音中日韩声线过于接近仍合并为 1 人（7/8）；低磁盘余量（≤12 GB）下 macOS 会静默清理 Core ML / Core AI 缓存。

## 变更记录

- 2026-12-23：首发，整合 M6（32 GB）与 iPhone 17 Pro Max（A19 Pro 12 GB）上 MOSS-Transcribe-Diarize 的 ANE / GPU 同口径对比、单编码器内存优化、与 Qwen3-ASR-1.7B 的架构复盘、多人圆桌集成实测、iPhone 拔线 10 分钟连续转写发热与能耗对比、切窗卡顿根因排查与 Mac 端修复，并同步开源代码仓库 [luokelabs/moss-transcribe-diarize-ane](https://github.com/luokelabs/moss-transcribe-diarize-ane) 与预转换权重 [luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE](https://huggingface.co/luokelabs/MOSS-Transcribe-Diarize-CoreAI-ANE)。
- 2026-12-23：更正 iPhone 短句提速的百分比（177 对 253 ms 是快 30%，此前误写为 31%）；第 6 节和图 4 里「约为 GPU 一半」改为实际比例和数值。实测数据不变。
