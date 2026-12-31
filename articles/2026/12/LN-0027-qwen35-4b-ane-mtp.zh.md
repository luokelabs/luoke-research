---
id: LN-0027
title: "Qwen3.5-4B 上 ANE：MTP 树形草稿双端提速 1.85 倍"
subtitle: "前 16 层 INT8 追平质量；M6 73.4、手机 34.0 tok/s，比 GPU 快 22% 且省电近半"
date: 2026-12-30
updated: 2026-12-31
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Quantization, Decoding, Memory and caching, Engine performance]
models: [Qwen3.5-4B, Qwen3.5-4B-CoreAI-ANE, Qwen3.5-4B-4bit]
hardware: [M6 32 GB, M3 Pro 36 GB]
sources:
  - https://github.com/luokelabs/qwen3.5-4b-ane
  - https://huggingface.co/luokelabs/Qwen3.5-4B-CoreAI-ANE
  - https://github.com/luokelabs/qwen3.5-0.8b-ane
  - https://github.com/luokelabs/qwen3.5-9b-ane
  - https://huggingface.co/Qwen/Qwen3.5-4B
  - https://github.com/Anemll/anemll-forge
  - https://github.com/ml-explore/mlx-lm
  - https://github.com/ml-explore/mlx-swift
  - https://developer.apple.com/documentation/coreai
supersedes: []
datasets: [wikitext-2, luoke-voice-tidy-4, qwen35-4b-chat-12, zhwiki-16k]
cover: ../../../assets/LN-0027/cover.svg
ogLine: "M6 73.4 vs 60.4 tok/s (243 vs 452 mJ) · iPhone 34.0 tok/s (216 mJ, -49%) · 90.7% chat agree"
ogDescription: "将 Qwen3.5-4B 适配到 Mac 与 iPhone 的 Apple ANE：前 16 层 INT8 追平 MLX 4 位质量，MTP 树形草稿双端提速 1.85 倍、每 token 净耗电降 41%–49%。"
lang: zh
summary: "我们将 Qwen3.5-4B（24 层 Gated DeltaNet + 8 层门控全注意力，关闭思考模式）通过 Core AI 完整移植到 Apple 神经引擎（ANE），并利用模型自带的 1 层 MTP 预测头构建独立的 289 MB INT8 树形草稿程序（内置最常用 65,536 词输出头），在 Mac mini（M6 32 GB）与 iPhone 17 Pro Max（A19 Pro 12 GB）上与原生 MLX 4 位 GPU 做了系统对比。质量方面，系统探测表明所有按输入方向分组缩放的 4 位格式都会在 ANE 回退 CPU；通过在 GPTQ 校准中混入 bf16 聊天样本并将前 16 层保留 INT8，ANE C 版将聊天逐 token 一致率从 80.9% 提至 90.7%，维基 KL（0.060 / 0.058）全面优于 MLX 4 位（90.3%，0.079 / 0.074）。性能与功耗方面，无草稿时 M6 上 GPU 解码更快（51.6 对 39.9 tok/s），但开启 MTP 树形草稿后局势完全反转：ANE 凭借固定调用开销（验证 12 行仅比 1 行多 15%）与主机延迟状态提交（猜错零回滚），在 M6 上用 2-1-1 树形冲到 73.4 tok/s（提速 1.84 倍，净耗电 243 mJ/tok 降 41%），反超 GPU 最优档（60.4 tok/s，452 mJ/tok）22% 且省电 46%；在 iPhone 17 Pro Max 上用更宽的 3-2-1 树形冲到 34.0 tok/s（提速 1.87 倍，拔线净耗电从 420 降至 216 mJ/tok 省 49%），App 峰值仅 3.1–3.4 GB，稳定跑在 6 GB 手机内存上限内。"
---

> 这是螺壳实验室（Luoke Labs）的研究发布：继 Qwen3.5-0.8B 与 Qwen3.5-9B 之后，我们补齐了 4B 档位的 Apple 神经引擎（Core AI ANE）适配——这是我们目前**完整跑在手机 ANE 上、且聊天质量追平 MLX 4 位 GPU** 的最大模型。完整构建与评测脚本见 [luokelabs/qwen3.5-4b-ane](https://github.com/luokelabs/qwen3.5-4b-ane)，预构建 Core AI 权重与 MTP 程序发布在 [luokelabs/Qwen3.5-4B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3.5-4B-CoreAI-ANE)。

## 结论

- **原生 MTP 树形草稿在 ANE 上引发架构级反转——双端提速约 1.85 倍、每 token 净耗电降 41%–49%**：无草稿时，Mac mini（M6 32 GB）上 MLX 4 位 GPU 解码比 ANE C 版快 29%（**51.6 对 39.9 tok/s**）。把 Qwen3.5-4B 自带的 MTP 层单独编译为 **289 MB INT8 ANE 程序**（内置最常用 **65,536 词**输出头）并配树形验证后，M6 上 ANE 解码以 `2-1-1` 树形跃升至 **73.4 tok/s**（**1.84×**），每 token 净耗电从 **414 降至 243 mJ**（**−41%**）；而在 GPU 上由于 DeltaNet 循环状态无法按树分支裁剪、猜错须恢复重算，MTP 最多仅快 **17%**（**60.4 tok/s**）且净耗电反升至 **452 mJ**。最终 **M6 上 ANE + MTP 比 GPU 最优档快 22%、每 token 少用 46% 的电**。在 **iPhone 17 Pro Max（A19 Pro）** 上，更宽的 `3-2-1` 树形把解码从 **18.2 推至 34.0 tok/s**（**1.87×**，1,700 token 长提示下 **35.1 tok/s**），拔线每 token 净耗电从 **420 减半至 216 mJ（−49%）**。
- **ANE 硬件拒绝按输入分块缩放的 4 位格式，质量靠「聊天混合校准 + 前 16 层 INT8」反超 GPU 4 位**：M6 单矩阵探测证实，常见 `int4` g32/g64/g128 与 LUT 输入分块缩放全部回退 CPU（慢约 5 倍），ANE 只接受按输出行缩放的格式。仅用维基语料做 LUT4 GPTQ（A 版）虽维基持平，聊天逐 token 一致率却跌至 **80.9%**；校准集混入 bf16 自生成聊天样本并将 **L0–15 改为 INT8** 后（发布版 C），聊天一致率升至 **90.7%**（手机 **90.71%**，12/12 与 M6 逐字相同），中英文维基 KL 压到 **0.060 / 0.058**，两项均优于 MLX 4 位（**90.3%**，**0.079 / 0.074**），且与同权重 GPU 模拟结果一致，确认 ANE 本身几乎不引入额外误差。
- **手机端无草稿即全面领先，且主机状态快照让前缀缓存直降 29 倍**：即便不开草稿，iPhone 17 Pro Max 上 ANE C 版也全面胜过原生 MLX Swift 4 位 GPU——预填快 **2.6–3.0 倍**（**695 / 691 对 231 / 266 tok/s**）、解码快 **43%–59%**（**19.2 对 13.4 / 12.1 tok/s**）、App 内存峰值低 **1.55 GB**（**3.29 对 4.84 GB**，加 MTP 仅 **3.12–3.36 GB**，稳居 6 GB 上限内）、每 token 净省电 **24%–28%** 且零降频。此外，由于 KV 与 DeltaNet 循环状态均由主机托管，缓存 1,800 token 固定前缀后首字延迟从 **1.46 s 降至 50 ms**（Mac）与 **2.9 s 降至 0.1 s**（iPhone），双端均快 **29 倍**。

## 数据

完整汇总指标见 [benchmarks.csv](../../../data/LN-0027/benchmarks.csv)。下面先呈现核心突破——**Mac 与 iPhone 上 ANE vs GPU 的 MTP 树形草稿速度与能耗对决**，随后展开 **量化质量消融与 4 位格式硬件边界**、**树形入口与延迟提交架构拆解**，以及 **iPhone 实机全项对照与前缀缓存 / 原文草稿评测**。

### 1. 核心结果：MTP 树形草稿让 ANE 在 Mac 与 iPhone 双端起飞

Qwen3.5-4B 原生附带 1 层 MTP 预测头（`fc` 5120→2560 加 1 层门控全注意力，`mlx_lm` 默认加载时会直接丢弃）。我们将其做成独立的 Core AI INT8 程序，在每步主模型调用前由 MTP 先逐层长出一棵小型候选树，再把整棵树一次性送入主模型（`t8` / `t12` 入口）并行验证，由主机提交最长命中路径。

为了把 MTP 本身的开销压到最低，我们迭代了三版实现：先跑 CPU 原型（43.5 tok/s，MTP 层 18.8 ms + 完整输出头 10.6 ms），再迁到 ANE（121 MB，但每次草稿仍需单独调用 248,320 词完整输出头，耗时 8.8–11.6 ms，速度 62.6 tok/s），最终把**最常用的 65,536 词输出层**（按 ANE 单张量 65,536 通道上限拆成两段 32,768 通道，覆盖聊天约 94% 的 token）直接并入 MTP 程序（**289 MB**），每层草稿仅需单次 ANE 调用，彻底消除独立输出头往返。

![Qwen3.5-4B 在 Mac mini M6 与 iPhone 17 Pro Max 上的 MTP 树形草稿解码速度与每 token 净耗电](../../../assets/LN-0027/fig1-mtp-decode-energy.svg)

#### Mac mini（M6 32 GB）：12 条聊天 × 128 token

| 配置（M6 32 GB，12 条聊天） | 解码速度（tok/s） | 相对无草稿 | 每次主调用出 token | 每 token 能耗：整机 / 扣空载（mJ） | 与无草稿一致 |
|---|---:|---:|---:|---:|---:|
| ANE C，不开草稿 | 39.9 | 1.00× | 1.00 | 630 / 414 | 12 / 12 |
| ANE C + MTP 在 CPU（3 层单链） | 43.5 | 1.09× | 2.44 | — | — |
| ANE C + MTP 在 ANE，完整 248k 头（3 层单链） | 62.6 | 1.57× | 2.53 | — | 10 / 12 |
| ANE C + MTP 在 ANE，完整 248k 头（3-2-1 树） | 61.2 | 1.53× | 2.93 | — | 8 / 12 |
| ANE C + MTP 64K 头（3 层单链） | 68.6 | 1.72× | 2.40 | 385 / 256 | 9 / 12 |
| **ANE C + MTP 64K 头（2-1-1 树，Mac 最优）** | **73.4** | **1.84×** | **2.62** | **362 / 243** | 9 / 12 |
| ANE C + MTP 64K 头（3-2-1 树） | 71.8 | 1.80× | 2.79 | — | 9 / 12 |
| GPU MLX 4 位，不开草稿 | 51.6 | 1.00× | 1.00 | 560 / 395 | 12 / 12 |
| GPU + MTP，1 层单链 | 56.6 | 1.10× | 1.30 | 572 / 421 | 9 / 12 |
| GPU + MTP，2 层单链（GPU 最优） | 60.4 | 1.17× | 1.54 | 593 / 452 | 7 / 12 |
| GPU + MTP，3 层单链 | 51.4 | 1.00× | 1.45 | 619 / 453 | 7 / 12 |

#### Mac mini（M6 32 GB）：长提示（4 段约 1,700 token WikiText + 摘要，128 token）

| 配置（M6 长提示，约 1,700 token） | 解码速度（tok/s） | 每次主调用出 token | 每 token 扣空载净能耗（mJ，含预填） |
|---|---:|---:|---:|
| ANE C，不开草稿 | 40.0 | 1.00 | 642 |
| ANE C + MTP 64K 头（2-1-1 树） | 71.0 | 2.55 | 536 |
| **ANE C + MTP 64K 头（3-2-1 树）** | **71.4** | **2.76** | **510** |
| GPU MLX 4 位，不开草稿 | 50.2 | 1.00 | 658 |
| GPU + MTP，1 层单链（GPU 最优） | 57.7 | 1.39 | 679 |

#### iPhone 17 Pro Max（A19 Pro）：12 条聊天、长提示与拔线净耗电

| 配置（iPhone 17 Pro Max，12 条聊天） | 解码速度（tok/s） | 每次主调用出 token | 主模型 / 草稿耗时（ms/步） | 拔线每 token 净耗电（mJ） | 与无草稿一致 |
|---|---:|---:|---:|---:|---:|
| ANE C，不开草稿 | 18.2 | 1.00 | 49.3 / 0.0 | 420 | 12 / 12 |
| ANE C + MTP 64K 头（3 层单链） | 31.8 | 2.40 | 51.2 / 15.1 | — | 10 / 12 |
| ANE C + MTP 64K 头（2-1-1 树） | 32.9 | 2.61 | 52.5 / 16.7 | — | 10 / 12 |
| **ANE C + MTP 64K 头（3-2-1 树，手机最优）** | **34.0** | **2.83** | **55.6 / 17.0** | **216** | 10 / 12 |

这三张表共同指向四个关键工程规律：
1. **一鱼两吃的速度与功耗红利**：在 ANE 上，开启 MTP 后整机功率几乎不变（iPhone 7.7 W 对 7.8 W），但单次主模型调用平均产出 **2.62–2.83 个 token**，主调用次数直接减少约 **60%**。因此解码快 **1.84–1.87 倍**的同时，每 token 净耗电同步暴降 **41%（Mac：414 → 243 mJ）**与 **49%（iPhone：420 → 216 mJ，单条聊天 40 → 20 J）**。长提示（约 1,700 token）下提速同样坚挺：Mac **71.4 tok/s（1.78×）**、iPhone **35.1 tok/s（1.86×）**。
2. **Mac 选 `2-1-1`，手机选 `3-2-1`**：M6 主模型每步仅 **26 ms**，更宽的树会让主模型调用从 26.1 ms 涨到 28.3 ms 且增加 MTP 步长，因此轻量 `2-1-1`（第 1 层 2 个分支，各往下续 2 层）最快（**73.4 tok/s**）；而在 iPhone 上主模型单步本身就要 **49–56 ms**，多验证几行几乎不增边际耗时，更宽的 `3-2-1` 树（每步 2.83 token）成为最优（**34.0 tok/s**）。
3. **内存代价极小**：M6 加上 289 MB MTP 程序后整机内存增量仅从 **3.88 升至 4.09 GB（+0.21 GB）**；iPhone 聊天 App 峰值从 **3.11 升至 3.12 GB（+0.01 GB）**，长提示峰值 **3.36 GB**，距离 6 GB 上限仍有充足余量。
4. **输出一致性可信**：12 条聊天中 **9–10 条**与不开草稿逐字一致；分叉的 2–3 条经逐条核对均发生在前两名候选几乎打平处（ANE 上 logit 差 **0.016–0.031**，即 fp16 的 1–2 个最小刻度；GPU 上 bf16 差 **0–0.125**，同样有 3–5 条分叉），属于不同批大小下的浮点舍入差异，而非草稿算法错误。另外，向 MTP 喂入归一化后还是原始隐藏状态，接受率几乎无差（2.44 对 2.50 token/步）。

### 2. 质量与量化消融：为什么必须走「聊天混合校准 + 前 16 层 INT8」

要把 4B 模型压到 4 位且在 ANE 上追平 MLX 4 位（每 64 个权重一组仿射缩放），我们经历了完整的诊断与三档迭代（A / B / C）：

![Qwen3.5-4B 量化消融：从 RTN 到 ANE A/B/C 与 MLX 4 位的质量、速度及能耗权衡](../../../assets/LN-0027/fig2-quality-quantization-ablation.svg)

| 构建版本（相对 bf16 原版） | WikiText-2 KL | 中文维基 KL | 英文 top-1（%） | 中文 top-1（%） | 聊天逐 token 一致率（%） |
|---|---:|---:|---:|---:|---:|
| bf16 自身对照（噪声上限） | 0.000 | 0.000 | 100.0 | 100.0 | 99.3 |
| GPU MLX 4 位（默认 g64） | 0.079 | 0.074 | 86.1 | 84.2 | 90.3 |
| ANE RTN（直接取整，短集） | 0.153 | — | — | — | 86.5 |
| ANE A（全 4 位，仅维基校准） | 0.080 | 0.085 | 87.4 | 84.9 | 80.9 |
| ANE B（+ 聊天校准，L0–7 INT8） | 0.075 | 0.070 | 87.5 | 85.7 | 86.4 |
| **ANE C（发布版，+ L0–15 INT8）** | **0.060** | **0.058** | **89.0** | **87.2** | **90.7** |

| M6 无草稿基准（1,900 token 提示，128 token 解码） | 预填（tok/s） | 解码（tok/s） | 整机 / 扣空载能耗（J/tok） | 整机峰值内存增量（GB） | 磁盘（GB） |
|---|---:|---:|---:|---:|---:|
| GPU MLX 4 位 | **2,165** | 50.1 | 0.70 / 0.54 | 3.83 | 2.2 |
| ANE A（全 4 位） | 1,431 | **52.2** | **0.52 / 0.34** | **3.30** | **2.0** |
| ANE B（L0–7 INT8） | 1,395 | 46.0 | 0.57 / 0.39 | 3.48 | 2.4 |
| **ANE C（发布版，L0–15 INT8）** | 1,313 | 39.8 | 0.64 / 0.43 | 3.62 | 2.8 |

这组消融揭示了四条对所有 ANE 4B+ 模型都通用的工程经验：
1. **修掉 4B 专属头顺序 bug 后，ANE 数值本身几乎零误差**：Qwen3.5-4B 全注意力有 16 个 Q 头、4 个 KV 头，查询分组数（`16/4 = 4`）恰好等于 KV 头数（`4`）。导出代码里一次 reshape 把这两根等长轴互换，导致初始 KL 高达 **0.96**；改为 head-major 后，RTN 版 ANE KL 立刻回落至 **0.153**，与同权重 GPU fake-quant（**0.154**）一致；B 版 ANE 与 GPU 模拟在维基 KL 和聊天一致率上完全相等（**0.075 / 0.070 / 86.4%**）。
2. **仅用维基校准会严重伤害聊天分布**：A 版虽把维基 KL 压到与 MLX 4 位相当（0.080 / 0.085），但聊天一致率反而从 RTN 的 86.5% 掉到 **80.9%**（GPU 模拟同为 81.7%）。校准集中混入 32 条 bf16 自己生成的聊天样本后，分布漂移立刻消除。
3. **硬件边界：更细的 4 位分组缩放无法留在 ANE**：我们在 M6 上做了单矩阵实测——无论是 `int4` 按输入方向每 32 / 64 / 128 个权重一组缩放，还是查找表叠加输入分块缩放，Core AI 编译后全部回退 CPU（速度慢约 5 倍）。只有按输出行缩放的格式能留在 ANE（每 8 行一张 LUT 虽留在 ANE 但慢约 35% 且收益极微）。
4. **前 16 层 INT8 精准追平，再由 MTP 赢回速度**：将 **L0–15 升为每通道 INT8**（注意力 `k`/`v` 全程 INT8）后，C 版把聊天一致率推至 **90.7%**、中英文维基 KL 压低至 **0.060 / 0.058**，全面超越 MLX 4 位。虽然权重从 2.0 增至 2.8 GB 使无草稿解码降到 39.8 tok/s，但下一节的 MTP 树形草稿直接把它拉回并反超到 **73.4 tok/s**。

### 3. 架构解剖：为什么同样用 MTP，ANE 反超而 GPU 收益有限？

![ANE 树形入口、主机延迟提交与 64K 词头 MTP 架构，及单次调用行数扩展曲线](../../../assets/LN-0027/fig3-ane-tree-mtp-architecture.svg)

| M6 空闲下单次 ANE 主模型调用行数 | 1 行 | 2 行 | 4 行 | 8 行 | 12 行 |
|---|---:|---:|---:|---:|---:|
| 单次调用耗时（ms） | 24.3 | 24.0 | 25.5 | 25.5 | 28.0 |

架构对比一目了然：
- **ANE 侧（免费并行验证 + 零回滚成本）**：主模型每步的主要开销是把 2.8 GB 权重读过一遍，因此 M6 上验证 **1 行需 24.3 ms，验证 12 行仅需 28.0 ms（仅增 15%）**，Python 调度只占 ~0.1 ms。借助祖先矩阵替代因果下三角掩码、以及每个 Gated DeltaNet 层返回逐行增量 `kh / vn / cum` 交由主机用 C 函数 `fold.c`（iOS 为 Swift）按最终接受路径折叠写入，**调用本身不修改状态——猜错分支零回滚成本，猜对路径无需重算**。
- **GPU 侧（DeltaNet 状态不可裁剪导致高回滚税）**：在 MLX GPU 上，DeltaNet 循环状态无法像标准 KV 缓存那样直接切片丢弃错误分支，也难以零成本做树形并行验证；一旦链式草稿猜错，必须恢复状态快照并重新前向喂入已接受的 token。因此在 M6 上 GPU + MTP 最多只能做 2 层单链（+17%），到 3 层单链速度反而跌回无草稿水平（51.4 tok/s），每 token 净耗电还从 395 升至 452–453 mJ。

### 4. iPhone 17 Pro Max 全项实测，以及前缀缓存与原文草稿边界

![iPhone 17 Pro Max ANE vs MLX Swift GPU 全项对照与 1,800 token 前缀缓存 / 转写整理加速](../../../assets/LN-0027/fig4-iphone-and-prefix-cache.svg)

#### iPhone 17 Pro Max 无草稿全项对照（ANE C 版 vs MLX Swift 4 位 GPU）

| 指标（iPhone 17 Pro Max，A19 Pro） | **ANE C 版** | GPU MLX Swift 4 位 |
|---|---:|---:|
| 聊天逐 token 一致率（1,109 token，%） | **90.71** | 90.35 |
| 预填速度：512 / 1,900 token（tok/s） | **695 / 691** | 231 / 266 |
| 无草稿解码：512 / 1,900 token 后（tok/s） | **19.2 / 19.2** | 13.4 / 12.1 |
| App 内存：加载后 / 峰值（GB） | **3.28 / 3.29** | 2.83 / 4.84 |
| 拔线每 token 净耗电：第 1 / 2 轮（mJ） | **467 / 418** | 614 / 583 |
| 缓存加载耗时（s，ANE 首次片上编译约 90 s） | 5.8 | **0.3** |

- **手机无草稿已全面压制 GPU**：与 Mac 上 GPU 解码更快的格局相反，手机端 GPU 带宽和算力远弱于桌面端，ANE C 版在预填（**2.6–3.0×**）、无草稿解码（**+43%–59%**）、内存峰值（低 **1.55 GB**，GPU 预填冲至 4.84 GB）与每 token 净耗电（省 **24%–28%**，GPU 第二轮已轻微发热而 ANE 两轮零降频）全部领先；叠加前文 MTP `3-2-1` 树形后，手机解码更进一步达到 **34.0–35.1 tok/s**、净耗电 **216 mJ/tok**。
- **手机单步瓶颈定位**：iPhone 无草稿解码（19.2 tok/s）约为 M6（39.8 tok/s）的一半。分步计时显示每步 **ANE 占 47 ms**，Swift 主机状态折叠仅占 **5.4 ms**——2.8 GB 权重 47 ms 读完折合约 **60 GB/s**（M6 25 ms 折合约 110 GB/s），瓶颈是手机内存带宽而非主机胶水代码。这同时解释了为什么靠 MTP 减少主调用次数是手机端最有效的提速杠杆。

#### 前缀缓存与原文查找草稿（Prompt-Lookup）

| 场景（Mac mini M6 与 iPhone 17 Pro Max） | **ANE C 版** | GPU MLX 4 位 |
|---|---:|---:|
| 前缀缓存：1,800 token 前缀 + 64 新 token TTFT（M6，ms） | 1,463 → **50.4** | 1,178 → **47.9** |
| 前缀缓存：1,800 token 前缀 + 64 新 token TTFT（iPhone，ms） | 2,900 → **100** | — |
| 语音转写整理 4 句端到端：无优化 → 前缀缓存 + 原文草稿（M6，ms） | 585–733 → **137–284** | 457–523 → 182–258 |
| 开放聊天 12 条 + 原文查找草稿（M6，tok/s） | 39.9 → **41.4** | 50.4 → 38.7 |

- **前缀缓存立竿见影**：因状态由主机持有，固定系统提示或多轮前文只需拷贝循环状态与 KV 切片，1,800 token 前缀下首字延迟双端均直降 **29 倍**（Mac **1.46 s → 50 ms**，iPhone **2.9 s → 0.1 s**）。
- **原文查找草稿 vs MTP 的清晰边界**：在语音转写整理这类高度复述输入的任务里，前缀缓存 + 原文查找草稿就能把 ANE 延迟压低 **2.5–5.3 倍**（137–284 ms，4 句中有 3 句快过 GPU）；但在开放聊天中，从提示词里找片段平均每次仅命中 **1.1 token**，ANE 仅微涨 **+4%**（代码 +26%、SQL +16%、JSON +18%），GPU 反而暴跌 **−23%**，且把原文查找换成树形也无额外收益（总耗时 26.8 s 对 26.8 s）。真正解锁通用聊天提速的，是模型自带的 **MTP 树形草稿**。

## 怎么测的

- **测试设备与系统**：桌面端为 **Mac mini（M6 32 GB，macOS 27.0.1）**，移动端为 **iPhone 17 Pro Max（A19 Pro 12 GB，iOS 27.2 / 27.3）**；GPTQ 逐层量化与本地校验运行于 **MacBook Pro（M3 Pro 36 GB）**（注：M3 Pro 编译器拒绝宽分组卷积，无法将该 4B 模型放上 ANE）。
- **模型与对照实现**：
  - 基准参考为官方 bf16 `Qwen/Qwen3.5-4B`（贪心解码，关闭思考模式）。
  - ANE 发布版（C 版）基于 `anemll-forge` 树形导出加 head-major 补丁，拆为 6 个主模型程序块（`L00-03`、`04-07`、`08-11`、`12-15`、`16-23`、`24-31`）+ `lm_head`（2.8 GB），入口为 `t2`、`t8`、`t12`、`p64`（`t32` 因 M6 编译错误已移除），KV 历史 2,048 行；所有程序经 Core AI 缓存核验为 `fullyPlacedOnANE` / `noGPUActivity`。MTP 为独立 INT8 程序（289 MB，含 65,536 词输出头）。
  - GPU 对照在 Mac 上采用 `mlx_lm` 默认 4 位（g64），GPU MTP 基线采用 MLX 4 位主模型 + bf16 原生 MTP 链式验证；iPhone 上采用原生 **MLX Swift** 4 位实现，打包进同一套 Swift 基准 App 同机测试。
- **质量与速度口径**：
  - 维基 KL 与 top-1 在 16×1,024 英文 WikiText-2 与 16×1,024 中文维基上逐 token 对比 bf16；聊天一致率在 12 条涵盖中英文、代码、SQL、数学、JSON 的提示词上沿 bf16 贪心回答（共 1,109 token）做 teacher-forced 逐 token 比对。
  - Mac 速度与能耗均在机器完全空闲（≥40% 可用内存、无其他重负载任务）下测量；无草稿 1,900 token 提示跑 3 轮，长提示为 4 段约 1,700 token WikiText 摘要。
- **内存与能耗口径**：
  - Mac 内存因 ANE 权重记入系统锁定内存（进程自身 RSS 仅 0.18 GB），统一报告整机内存峰值增量；iPhone 报告 App `phys_footprint` 峰值（开启 `increased-memory-limit` 后单 App 上限约 6 GB）。
  - Mac 能耗通过 SMC 整机功率采样并扣除空载 **8.2 W** 折算每 token 净毫焦；iPhone 拔线无线连接，用 Xcode Instruments Power Profiler 交替跑 2 轮（每轮 45 s 空闲 + 90 s 聊天循环 + 45 s 空闲）并扣除约 1 W 空载折算净毫焦。

## 怎么复现

完整代码、补丁与脚本位于 [luokelabs/qwen3.5-4b-ane](https://github.com/luokelabs/qwen3.5-4b-ane)，预构建模型位于 [luokelabs/Qwen3.5-4B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3.5-4B-CoreAI-ANE)。在装有 macOS 27、Xcode 27 命令行工具与 Python 3.13（空闲磁盘 ≥15 GB）的 Apple 芯片 Mac（如 M6）上可直接复现：

```bash
git clone https://github.com/luokelabs/qwen3.5-4b-ane && cd qwen3.5-4b-ane
scripts/setup.sh                 # 安装依赖、拉取指定版本 ANEMLL Forge 并打 head-major 补丁、编译 Swift 桥
scripts/download.sh              # 下载预构建 ANE 权重与 MTP 程序（约 4.3 GB）到 ./models
.venv/bin/python check.py models/Qwen3.5-4B-CoreAI-ANE/tree_i8x16   # 验证各入口数值一致

# 命令行直接体验 MTP 树形草稿 vs 无草稿
.venv/bin/python chat.py "用三句话介绍一下苹果的神经网络引擎"
.venv/bin/python chat.py "用三句话介绍一下苹果的神经网络引擎" --draft none

# 复现 M6 短聊天 / 长提示 MTP 基准（GPU 对比需先跑 scripts/setup.sh --gpu 与 scripts/download.sh --gpu --src）
MTP=ane MTP_BUILD=models/Qwen3.5-4B-CoreAI-ANE/mtp_h64k MODES=plain,chain3,tree2-1-1,tree3-2-1 \
  .venv/bin/python mtp/draft.py models/Qwen3.5-4B-CoreAI-ANE/tree_i8x16 logs/mtp_ane.json
PSET=long MTP=ane MTP_BUILD=models/Qwen3.5-4B-CoreAI-ANE/mtp_h64k MODES=plain,tree2-1-1,tree3-2-1 \
  .venv/bin/python mtp/draft.py models/Qwen3.5-4B-CoreAI-ANE/tree_i8x16 logs/mtp_ane_long.json
.venv-mlx/bin/python mtp/gpu_mtp.py models/Qwen3.5-4B-4bit logs/mtp_gpu.json
```

注：首次加载会为本机 ANE 芯片编译程序（数分钟，每个 macOS 版本仅需一次）；若磁盘空间不足导致系统清理缓存而报错 `nilError`，释放空间后运行 `fix_cache.py` 即可。iOS 工程位于仓库 `ios/` 目录，从零重新量化与构建的完整流程列在 `scripts/build.sh`。

## 局限

- **设备与样本规模有限**：实测仅覆盖 1 台 Mac mini（M6 32 GB，macOS 27.0.1）与 1 台 iPhone 17 Pro Max（A19 Pro，iOS 27.2 / 27.3）；M3 Pro 无法将该模型编译至 ANE，其他 M4 / M5 或旧款 iPhone 芯片尚未验证（换芯请先跑 `check.py`）。聊天评测集为 12 条提示，尚未补跑 CMMLU / MMLU / IFEval / HumanEval+ 等公开综合能力题集，因此本文可信度标为「初步」。
- **仅测贪心解码与 2,048 上下文**：当前树形草稿验证面向贪心解码（关闭思考模式），未验证随机采样（temperature / top-p）下的接收率与分布保持；主模型 KV 历史固定为 2,048 行（提示加回答），单次调用超过 8 行深度链会损失 fp16 精度（运行时已自动分段）。
- **草稿词表与构建验证边界**：MTP 内置输出头覆盖最常用 65,536 词（约 94% 聊天 token），生僻词不会被草稿猜中（但主模型完整 248,320 词表照常兜底输出）；GPU 侧未单独测量开启 MTP 时的内存峰值，也未在 iPhone 上做 MLX GPU 的 MTP 对照；仓库内 `scripts/build.sh` 记录了构建全步骤，尚未在空目录中从头到尾重跑验收。

## 变更记录

- 2026-12-30：首发。
- 2026-12-31：更正 iPhone 不开草稿时相比 GPU 的省电比例，由 25%–30% 改为 24%–28%（按两轮实测 467 对 614、418 对 583 mJ/token 计算），图 4 同步更正。实测数据不变。
