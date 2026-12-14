---
id: LN-0008
title: "把 Qwen3-ASR-1.7B 放上 Mac 与 iPhone 的神经引擎"
subtitle: "Mac 流式转写快 1.8 倍且省电过半，iPhone 首字 75 ms、锁屏后唯有 ANE 能持续转写"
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
lang: zh
summary: "我们在 Mac（M6 32 GB）与 iPhone 17 Pro Max（A19 Pro 12 GB）上将 Qwen3-ASR-1.7B 全链路迁至 Apple 神经引擎（ANE）：采用 Core ML 音频编码器配 Core AI 主机 KV 解码器、4 位混合精度量化与跨草稿复用后，Mac 端真人语音流式终稿快约 1.8 倍且单次听写省电 56%–63%，内存压至约 2.1 GB 且准确率与 GPU 持平；iPhone 真机上首字 75 ms、单条省电约四成，并且是唯一能在锁屏和后台持续转写的推理后端。"
---

> 这是螺壳实验室的研究性发布：系统评估将端侧语音识别模型 Qwen3-ASR-1.7B 全链路放到 Mac 与 iPhone Apple 神经引擎（ANE）上的速度、功耗、内存与系统边界，当前原型尚未正式合入公开发布版螺壳引擎。Mac 与 iPhone 共用的 Swift Core AI + Core ML 实时推理实现见 [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)，预转换 ANE 权重见 [Hugging Face](https://huggingface.co/luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE)。

## 结论

- **Mac（M6 32 GB）上全面跑赢 GPU，且释放 GPU 算力**：将文字解码器从 Core ML 切换到 **Core AI（主机持有 KV）**，并结合“上一版草稿推测验证”与“跨草稿前缀复用”后，在机器安静的公平对照下，150 条 AISHELL 真人流式听写终稿中位数从 **146 ms 降至 79 ms（快约 1.8 倍）**，单次听写整机耗电从 **29.2 J 降至 10.8 J（省电 63%）**；24 秒长句从 **210 J 降至 93 J（省电 56%）**。300 条真人语音总字准确率 **95.46%**（GPU 为 95.57%，279/300 逐字一致），推理期间 GPU 电源轨接近 **0 W**。
- **内存压至约 2.1 GB，4 位混合精度几乎无损**：通过词嵌入表 `mmap` 按需读取、解码器合并为单一 64 行入口以及 **每 8 行分组 GPTQ 4 位 + `down_proj` 保留 INT8**，总内存从最初约 3.8 GB 压到 **约 2.1 GB**（低于 MLX GPU 8-bit 的 3.0–3.5 GB），300 条字准确率 **95.35%**（仅差 INT8 基准 0.11 个百分点），同时单次调用最多校验 63 个草稿 token，终稿 p90 稳定在 **131 ms**。
- **iPhone 17 Pro Max（A19 Pro 12 GB）真机实测：ANE 是后台/锁屏语音输入的唯一解**：同量化位数下，ANE 对比 MLX Swift GPU 首字快约 2.2 倍（**75 ms 对 ≈165 ms**）、单条总耗时更短（**378 ms 对 ≈530 ms**）、单条净耗电省约四成（**≈3.0 J 对 ≈5.1 J**）、CPU 占用仅 1/8（**0.05 核 对 0.40 核**），且连续跑 3 分钟仅慢约 9%–10%、温度保持正常（MLX 跑 1.5 分钟即降频 28%）。最关键的是**锁屏实测**：开启静默后台音频保活后，ANE 照常以 32–35 ms/步持续转写，而 MLX 在约 15 秒后即被 iOS 强杀（系统禁止后台提交 GPU 任务）。
- **并不是所有小模型都适合 ANE**：同步对照了螺壳输入法打字用的 **Qwen3.5-0.8B**（单次仅算 1–8 个 token 的候选重排与短联想），ANE 固定调用开销吃掉了省电优势，在 M6 上反而比 GPU 慢约 **3 倍**（重排 17 ms 对 6 ms，联想 99 ms 对 30 ms），不建议放上 ANE。

## 数据

完整汇总指标见 [benchmarks.csv](../../../data/LN-0008/benchmarks.csv)。下面按 Mac 端架构逆转、真人流式与能耗、内存压缩与 4 位混合精度，以及 iPhone 17 Pro Max 真机三方对比与锁屏实验四部分展开。

### 1. Mac（M6 32 GB）：从 Core ML 落后到 Core AI 全面反超

在语音输入场景里，我们拆解了 MLX GPU 的单次耗时：音频编码器只占约 10%（47–54 ms），70%–80% 花在文字解码（13.3 ms/token）。因此只把编码器搬上 ANE 收益有限，必须让整条编码 + 解码链路跑在 ANE 上。

第一版解码器采用 Core ML（`MLState` 状态存储）。由于 ANE 不支持按动态下标原地更新 KV，我们改用 one-hot 掩码整块重写后虽把全部算子送上 ANE，但带宽压力导致解码慢至 **21.5 ms/token**（KV 扩到 2048 更暴涨到 **63 ms/token**）。第二版照 [ANEMLL Forge](https://github.com/Anemll/anemll-forge) 架构换用 **Core AI + 主机持有 KV**（ANE 只读历史、仅输出新算的行），解码立刻追平 GPU（**13.5 ms/token**），KV 2048 也仅需 **16.4 ms/token**，且一次验证 8 个草稿 token 只需 **14.3 ms**（GPU 需 16.9 ms）。

| 解码与转写方案（M6，5 段合成音频对照） | 解码 1 词（ms） | 验 8 词（ms） | KV 2048 解码（ms） | 单次转写（ms） | 整机功率（W） | 单次耗电（J） |
|---|---:|---:|---:|---:|---:|---:|
| GPU MLX（现做法，无草稿） | 13.3 | — | — | 492 | 22.6 | 11.1 |
| GPU MLX + 上一版草稿 | 13.3 | 16.9 | — | 218 | 30.4 | 6.6 |
| ANE（Core ML LUT8，无草稿） | 21.5 | — | 63.0 | 706 | 15.0 | 10.6 |
| ANE（Core ML LUT8）+ 草稿 | 21.5 | — | 63.0 | 405 | 14.8 | 6.0 |
| ANE（Core AI INT8，无草稿） | 13.5 | — | 16.4 | 445 | 18.0 | 8.0 |
| **ANE（Core AI INT8）+ 草稿** | **13.5** | **14.3** | **16.4** | **168** | **18.4** | **3.1** |

这里同时验证了一项零硬件门槛的软件收益：**上一版草稿推测验证**。流式听写每秒都会重送当前整段音频，把上一版已输出的草稿作为候选送进解码器一次核对多个 token，单在 GPU 上即可让单次转写从 492 ms 降到 218 ms、耗电少 40%；叠加 Core AI ANE 后，进一步压到 **168 ms / 3.1 J**，且 239 次连续功耗循环与 GPU 逐 token 100% 一致。

### 2. Mac（M6 32 GB）：300 条真人语音端到端、跨草稿复用与整机耗电

接入完整 Core ML 音频编码器（8 秒窗口加有效帧注意力掩码）与 Core AI 解码器后，我们在 300 条真人语音（AISHELL 150 + Common Voice 100 + ASCEND 中英混说 50，平均 5.3 秒）及 40 题热词/上下文/短词/静音功能集上完成端到端评测：

- **字准确率基本持平**：ANE 总字准确率 **95.46%**（AISHELL 98.77%、CV 92.38%、ASCEND 92.33%），GPU 为 **95.57%**（98.86% / 92.64% / 92.20%），仅差 0.11 个百分点；300 条里 **279 条逐字相同**，其余 21 条多为标点或个别同音字。
- **功能项一致**：40 题（64 次请求）里 60 次与 GPU 逐字一致，热词命中 **12/16**（GPU 13/16）、上下文 **8/8**、短词 **7/7**；静音出字与上下文泄漏的 6 条硬项两边完全重合（均可被引擎静音门拦截），属于模型本身行为而非 ANE 引入。
- **跨草稿复用无损提速**：已满 8 秒的窗口复用编码输出，系统提示、上下文与未变音频前缀直接复用 KV 缓存。复核确认复用前后逐字 100% 不变（AISHELL 150/150、20–28 秒长句 20/20），长句编码平均耗时从 41 ms 降至 **19 ms**，终稿 p50 / p90 从 241 / 536 ms 降至 **155 / 365 ms**（早期同批相对对比）。

![Mac M6 真人语音流式延迟与单次听写耗电对比](../../../assets/LN-0008/fig1-mac-latency-energy.svg)

在机器完全安静（空闲 2.0 W）的条件下重测真实流式听写（每 1 秒出一次草稿、最后出终稿，两边均开草稿验证，ANE 另加跨草稿复用）：

| 机器安静时真人流式实测（M6 32 GB） | GPU（MLX + 草稿） | **ANE（Core AI INT8 + 草稿 + 复用）** | ANE vs GPU |
|---|---:|---:|---|
| AISHELL 150 条（平均 5.1 s）终稿 p50 / p90（ms） | 146 / 193 | **79 / 107** | 快 1.85× |
| AISHELL 草稿 p50 / p90（ms） | 162 / 220 | **90 / 133** | 快 1.80× |
| 整机平均功率（W） | 32.0 | **20.6** | −36% |
| 其中 GPU 电轨 / CPU 电轨（W） | 6.3 / 1.2 | **0.2 / 5.8** | GPU 释放 |
| 单次短句听写计算用时（s） | 0.91 | **0.52** | −43% |
| 单次短句听写耗电（总 / 扣空闲，J） | 29.2 / 27.4 | **10.8 / 9.7** | **省电 63%** |
| 约 24 s 长句（20 条）终稿 p50 / p90（ms） | 295 / 479 | **173 / 484** | 中位快 1.71× |
| 单次长句听写耗电（总 / 扣空闲，J） | 210 / 198 | **93 / 85** | **省电 56%** |
| 字准确率（AISHELL / 长句，%） | 98.86 / 98.94 | **98.77 / 98.86** | 持平 |

> 透明更正：首次 300 条端到端评测时后台存在其他 GPU 负载，曾测出 ANE 终稿 118 ms 对 GPU 332 ms（约 2.6 倍）；机器安静复测后确认为 **约 1.8 倍**，上表已全部采用安静环境实测数据。此外，ANE 侧 CPU 电轨的 5.8 W 主要来自 Python 驱动，换成原生 Swift 后有望进一步下降（见下文 iPhone 实测中 App CPU 仅占 0.05 核）。

### 3. 内存压榨（3.8 → 2.1 GB）与 4 位混合精度量化

初版 ANE 总内存约 **3.8 GB**（进程 0.9 GB + 系统 wired 常驻约 2.9 GB），反而略高于 MLX GPU 的 3.0–3.5 GB。逐模块拆分定位后，我们分两步把内存压低 45%：

1. **结构性瘦身（3.8 → 2.7 GB，无损）**：将 151,936 词表的 fp16 嵌入表改为 `mmap` 按需读取（**0.59 GB → ≈0 GB**）；实测发现 Core AI 同一分块的 `v1 + v8 + p64` 多入口并不完全共享常驻内存（单块 518 MB 对单 `p64` 346 MB），合并为**单一 64 行入口**后解码器 4 块从 2.07 GB 降至 **1.42 GB**，同时单次草稿校验上限扩到 63 token，终稿 p50 从 118 ms 降到 **68 ms**。编码器尝试 8 位查表会导致 Common Voice 掉 1.1 个点，k-means 量化耗时超过 3.5 小时未完放弃，故保留 fp16（0.69 GB）。
2. **解码器 4 位 GPTQ 与混合精度（2.7 → 2.1 GB）**：不校准的 4 位查表在 Qwen3 上直接崩溃（48 句留出集首选一致率仅 0.2%）。使用 128 句合成中文做每 8 行分组 GPTQ 后恢复可用，但全 4 位在中英混说（ASCEND）上掉近 3 个点，且草稿频繁被推翻导致 p90 恶化至 239 ms。将承接超大激活值的 `down_proj` 保留 INT8 后，精度与尾延迟全部拉回：

![内存压榨路径与 4-bit 混合精度权衡](../../../assets/LN-0008/fig2-quant-memory.svg)

| 解码器配置（M6，300 条真人语音，fp16 编码器） | 单块文件（MB） | 总常驻内存（GB） | AISHELL（%） | CV（%） | ASCEND（%） | 300 条合计（%） | 终稿 p50 / p90（ms） |
|---|---:|---:|---:|---:|---:|---:|---:|
| INT8 初始（3 入口 + 嵌入常驻） | 336 | 3.8 | 98.77 | 92.38 | 92.33 | 95.46 | — |
| INT8 单入口 + 嵌入 mmap | 336 | 2.7 | 98.77 | 92.45 | 92.20 | 95.46 | 68 / 144 |
| 全 4 位（每 8 行 GPTQ，中文校准） | 168 | 1.9 | 98.22 | 91.87 | 89.39 | 94.52 | 67 / 239 |
| **4 位 + `down_proj` INT8（中文校准，推荐）** | **221** | **2.1** | **98.82** | **92.38** | **91.56** | **95.35** | **70 / 131** |
| 4 位 + `down_proj` INT8（中英混合校准） | 221 | 2.1 | 98.63 | 91.61 | 91.94 | 95.07 | 62 / 120 |

> 注：表中“INT8 单入口 + 嵌入 mmap”一行中，68 / 144 ms 及 AISHELL / ASCEND 来自单入口配 LUT8 编码器的 300 条整轮（整轮合计 95.07%），CV 92.45% 来自换回 fp16 编码器的 100 条复测（99/100 与压前逐字相同）；干净的 INT8 基准为第一行。“中英混合校准”在合成混说留出集上曾把全 4 位一致率从 74.8% 提到 97.3%，但迁移到真人录音并未带来净提升，推测与合成语音和真人混说的声学分布差异有关，因此最终选定中文校准的 **4 位 + `down_proj` INT8**。

### 4. iPhone 17 Pro Max 真机：Swift 移植、三方对比与锁屏决胜

我们将推荐的 **4 位 + `down_proj` INT8** 整套管线改写为原生 Swift（先在 M6 命令行实测确认 21/21 条输出与 Python 逐 token 100% 一致，每步 23.1 ms），打包为最小 iOS 测试 App（约 2.1 GB，个人开发者团队签名、未申请扩展内存权限，系统默认单 App 上限约 3.4 GB）安装到 **iPhone 17 Pro Max（A19 Pro 12 GB，iOS 27.2.1）**。

为保证公平对照，我们同时用 Swift MLX 实现了同量化位数（除 `down_proj` 外 4 位 group 64、`down_proj` 8 位）的 GPU 版本，并在同一台冷机、纯电池、固定 59% 亮度下，使用手机端系统 Power Profiler 完成三方实测（21 条真人均衡子集，无草稿）：

![iPhone 17 Pro Max 三方对比：速度、功耗、温控与锁屏后台](../../../assets/LN-0008/fig3-iphone-comparison.svg)

| 指标（iPhone 17 Pro Max，21 条无草稿，中位数） | **ANE（Core AI）** | GPU（MLX Swift） | GPU（Core AI） |
|---|---:|---:|---:|
| ① 编码器（每 8 秒窗口，ms） | **20** | 30 | 57 |
| ② 预填（Prefill，ms） | **54** | 134 | 435 |
| ③ **首字耗时（TTFT，ms）** | **75** | 165 | 490 |
| ④ 解码速度（tok/s） | 32 | **36** | 3.7 |
| 单条总耗时（无草稿，ms） | **378** | 530 | 3,200 |
| 持续运行后每步解码变化（ms） | 33 → 36（3 分钟） | 27 → 35（1.5 分钟） | 328 → 359（1.5 分钟） |
| App 内存占用（GB） | 1.8 | **1.6** | 2.8 |
| App 自身 CPU 占用（核） | **0.05** | 0.40 | 0.45 |
| 整机连续功耗 / 亮屏空闲基线（W） | 6.7 / 0.8 | 9.0 / 0.5 | 5.8 / 0.6 |
| **每条录音净耗电（扣空闲，J）** | **3.0** | 5.1 | 26.0 |
| 二次启动加载解码器（s） | **0.36** | 0.96 | 15.0 |
| 与 Mac 输出逐 token 一致（条） | **21 / 21** | 9 / 21 | 19 / 21 |
| 21 条字准确率（Mac 上同 365 字，%） | 95.3 | 95.6 | — |
| **锁屏 / 切到后台（静默音频保活）** | **照常转写（21/21 全对）** | **约 15 秒后被系统强杀** | **被系统强杀（推断）** |

实测呈现出四个清晰结论：
1. **ANE 赢在全链路前半段与持续稳态**：编码与预填显著更快，首字耗时比 MLX 快 2.2 倍；MLX 冷机解码虽快 13%（36 对 32 tok/s），但整机功耗高 2.3 W，跑满 1.5 分钟即热降频 28%（27 → 35 ms/步），速度随即跌到与 ANE 持平；而 ANE 冷机连续跑 3 分钟仅慢约 9%–10%，温控全程保持正常（注：若先被 GPU 烤到 `serious` 状态再跑 ANE，ANE 会在 55 秒后降频约 45%）。
2. **锁屏后台测试一锤定音**：iOS 在系统层禁止任何 App 从后台提交 GPU 任务（报错提示无权限从后台提交 GPU 工作）。在开启静默音频保活后锁屏，MLX 首次提交 GPU 计算即被强杀；**ANE 连续锁屏 1.5 分钟仍以 32–35 ms/步照常输出且 21/21 逐字正确**。同时，由于 iOS 第三方键盘扩展内存上限仅几十 MB 且禁用麦克风，模型必须放在主 App 中配合后台音频运行再通过 App Group 回传键盘，因此**手机端语音输入只能选 ANE**。
3. **Core AI 直接切 GPU 不可用**：同一个 4 位查表包在 MPSGraph GPU 上解码跌到 3.7 tok/s（慢约 10 倍），内存反涨 1 GB 到 2.8 GB（仅剩 0.5 GB 余量），推测系 GPU 无法原生算查表权重而被展开为 fp16。
4. **跨端性能比例**：同一份 Swift 代码与同一份模型在 iPhone 17 Pro Max（33.2 ms/步、首次编译 31.4 s）上相比 M6 Mac mini（23.1 ms/步、首次编译 56.7 s）解码慢约 1.4 倍，但首次设备端编译反而更快；二次启动走缓存加载解码器仅需 **0.36 s**。

## 怎么测的

![Qwen3-ASR-1.7B 端到端全 ANE 推理架构](../../../assets/LN-0008/fig4-architecture.svg)

### 关键架构改写与踩坑总结

Qwen3-ASR-1.7B 由 24 层 8 秒窗双向音频编码器（d=1024，每秒输出 13 个音频 token）和 28 层 Qwen3 文字解码器（d=2048，16 Q / 8 KV 头，151,936 共享词表）组成。让整条链路在 ANE 上准确、高速运行，先后跨越了七个底层工程坑：

1. **ANE GELU 精度缺陷（编码器误差 20% → 2.1%）**：二分排查发现编码器前端卷积在 ANE 上误差仅 0.04%，但 ANE 原生 erf/tanh GELU 误差高达 4.4%、叠加 24 层后总误差达 20%。改写为 sigmoid 近似 `x * sigmoid(1.5957691 * (x + 0.044715 * x^3))` 后误差降至 2.1%（与 CPU FP16 同级），8/8 合成对照逐字一致。
2. **Qwen3 超大激活值与 INT8 溢出**：Qwen3 从第 2 层起残差中出现约 10,752 的超大激活值，导致 RMSNorm 平方与 INT8 权重点积在 ANE FP16 管线下溢出为 `inf`。我们在 RMSNorm 前先按 `max|x|` 归一化，并对每层 `down_proj` 施加输入 `/128`、输出 `*128` 静态缩放，彻底消除溢出且零速度损失。
3. **主机持有 KV 取代整块重写**：Core AI 转换采用 `(1, D, 1, T)` 的 1×1 卷积布局，每个入口输入历史 KV `[8, 512, 128]`、仅输出新算的 `T` 行并由主机通过零拷贝 `IOSurface` 写回历史缓冲。这把 KV 2048 的解码延迟从 Core ML 的 63 ms 压到了 16.4 ms。
4. **ANE 单程序体积上限**：14 层打成一块时编译产物达 1.06 GB，运行全部报 `no procedureInfo entry`（接近 1.1 GB 时存在内核崩溃风险）。拆为 **4 块 × 7 层**（单块约 0.53 GB）加独立 4 段输出头后完全稳定。
5. **单一 64 行入口合并**：Core AI 多入口常驻内存不完全共享，统一改为单 `p64` 入口后同时服务预填、解码与最多 63 token 的草稿验证，省下 0.65 GB 内存并减少 ANE 调用次数（单次请求 4.98 → 4.06 次）。
6. **GPTQ 分组 4 位 + 敏感层保护**：离线用评测集外的 128 句合成中文收集每层 Hessian 做每 8 行一组 4 位 GPTQ 查表（Core AI `UNIQUE` 模式原样注入），并保留承接超大激活值的 `down_proj` 为按通道 INT8。
7. **Core AI 编译缓存失效处理**：磁盘余量低于约 15 GB、切换 Python 可执行文件或 iOS 重装 App 后，旧缓存会导致加载报 `nilError`。Swift 端在加载器中捕获异常后自动清理 `coreai-cache` 并重新编译即可自愈。

### 软件版本与测量口径

- **测试硬件与系统**：Mac mini（M6 32 GB，macOS 27.0.1，空闲功率约 2.0 W）；iPhone 17 Pro Max（A19 Pro 12 GB，iOS 27.2.1，电池供电、亮度 59%）。
- **软件栈**：`coreai-torch` 0.4.2、`coremltools` 9.0、`mlx` 0.32.4、`mlx-audio` 0.5.7、[ANEMLL Forge](https://github.com/Anemll/anemll-forge) 提交 `703131e` 的 Swift 桥接层；iPhone 端使用原生 Swift 调用 Core AI / Core ML 与 MLX Swift。
- **评测集与打分**：300 条真人语音与 40 题功能集取自公开的 [luokelabs/luoke-bench](https://github.com/luokelabs/luoke-bench) 语音评测集，使用其 `score_text`（忽略标点、数字写法宽容），汇总准确率按总错字数除以总字数计算（AISHELL 2,196 字 + CV 1,562 字 + ASCEND 782 字）。流式模拟每 1 秒送一次音频块出草稿、末块出终稿；长句集为同说话人 AISHELL 录音按 0.3 秒静音拼接至 20–28 秒（共 20 条）。
- **功耗口径**：Mac 端使用 SMC `PSTR`（整机）与 `PP1b`/`PP0b` 分轨 200 ms 采样，单次听写耗电 = 平均整机功率 × 整组计算总耗时 ÷ 条数（括号内给扣除 2.0 W 空闲后的净值）；iPhone 端因插线充电读数为 0、Wi-Fi 下 `xctrace` 离线且 App 无法读电池电流，统一采用 iOS 开发者菜单自带 **Power Profiler** 离线录制电池放电率（%/小时），按约 19 Wh 电池容量换算成瓦并扣除亮屏空闲基线计算单条净耗电（绝对值估算误差约 10%–20%，三者横向对比可靠）。

## 怎么复现

本次 Qwen3-ASR-1.7B 的 **Swift 运行时实现**（Mac 与 iPhone 共用，包含 Core ML 编码器、Core AI 主机 KV 解码器与草稿验证逻辑）与 **预转换 ANE 权重**（`e17m.mlmodelc` + `cai_q4m` + `embed.f16`，约 2.1 GB）已全部发布，可直接下载运行，无需从零重做 GPTQ：

1. **一键拉取预转换权重与参考实现**：
   - 预转换 ANE 权重：[luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE)（Apache 2.0）
   - Mac / iPhone Swift ANE 实时推理参考实现：[luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)（含 `CoreAIRun.swift`、`QwenASR.swift` 与草稿验证驱动）
   - 原始模型与评测基准：[Qwen/Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B)、[mlx-community/Qwen3-ASR-1.7B-8bit](https://huggingface.co/mlx-community/Qwen3-ASR-1.7B-8bit)

```bash
hf download luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE --local-dir Models/asr
```
   - 真人语音评测脚本与清单：[luokelabs/luoke-bench](https://github.com/luokelabs/luoke-bench)
   - Core AI 构建与 Swift 桥接参考：[Anemll/anemll-forge](https://github.com/Anemll/anemll-forge)（`703131e`）
2. **编码器导出（Core ML）**：将 24 层音频编码器按单 8 秒窗（`mel [1, 128, 800]` + 有效帧掩码 `km [1, 1, 1, 104]` → `emb [1, 104, 2048]`）导出为 FP16 `.mlpackage`，务必将内部 GELU 替换为 `x * sigmoid(1.5957691 * (x + 0.044715 * x^3))`。
3. **解码器导出（Core AI，推荐 `4 位 + down_proj INT8`）**：
   - 用独立于评测集的中文语音文本对（如 128 句合成音频）做 teacher-forced 前向统计各层 Hessian，对除 `down_proj` 外的线性层与 4 段输出头做每 8 行分组 4 位 GPTQ；
   - 按 4 块 × 7 层切分，布局 `(1, 2048, 1, 64)` 单一 `p64` 入口，主机持有 KV `[8, 512, 128]`，对 `down_proj` 加 `128` 静态缩放并保留按通道 INT8；
   - 151,936 × 2048 的 FP16 词嵌入表保存为原始二进制并通过 `mmap` 读取。
4. **iOS 真机与功耗复测**：需配备 A17 Pro 及以上芯片并升级至 iOS 27 的 iPhone，使用 Xcode 27 编译 Swift Core AI / MLX 对照工程；测功耗时拔掉数据线、固定屏幕亮度，在“设置 → 开发者 → 性能追踪（Power Profiler）”本地录制后导出分析。

## 局限

1. **单机覆盖与芯片外推**：Mac 实测仅覆盖一台 M6（32 GB），iPhone 仅覆盖一台 iPhone 17 Pro Max（A19 Pro 12 GB）；M3/M4/M5 及其他 iPhone 机型的 ANE 带宽比例与编译行为可能不同，不能直接线性外推。
2. **Mac 端功耗与 4 位版尚未完全对齐**：Mac 端安静环境的整机功耗（10.8 J / 93 J）是在 **INT8 解码器 + Python 驱动** 上测得的，尚未在推荐的 **4 位 + `down_proj` INT8 + Swift 驱动** 上重测；另外长句 ANE 功耗轮末尾出现约 4 W GPU 后台毛刺，93 J 读数可能略偏高。
3. **手机端未叠加草稿复用与锁屏功耗**：iPhone 21 条三方对比均采用无草稿贪心解码（单条 378 ms），叠加草稿复用后预计可压至 100–150 ms（推算，未在独立评测里测）；锁屏实测验证了 ANE 持续运行与速度不变，但未单独录制锁屏熄屏状态下的整机功率，也未在 10 分钟以上长录音中验证系统后台保活策略。
4. **长提示（KV 2048）尚未合包**：目前 `cai_q4m` 默认常驻的是 KV 512 档（覆盖 300 条评测与日常短听写），KV 2048 仅在单步速度上验证为 16.4 ms，尚未与 512 档合并共享权重并在真人长提示上完整回归。
5. **iPhone 功耗换算误差与小样本口径**：iPhone 功率由系统放电百分比按约 19 Wh 电池容量折算，绝对瓦数可能存在 10%–20% 误差（三方相对对比可靠）；iPhone 端 MLX 与 ANE 的准确率对比仅基于 21 条（365 字），只用于确认实现无数值错误，不代表完整精度基准。

## 变更记录

- 2026-12-14：首发，整合 Mac（M6 32 GB）全链路 Core AI ANE、内存压榨与 4 位混合精度评测，以及 iPhone 17 Pro Max（A19 Pro 12 GB）真机三方对比与锁屏后台实测。
