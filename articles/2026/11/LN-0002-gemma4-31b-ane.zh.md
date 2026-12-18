---
id: LN-0002
title: "Gemma 4 31B 整个跑在 ANE 上"
subtitle: "32 GB Mac mini（M6）实测：解码比 MLX 快 31%，每 token 省电过半；预填追平 GPU，质量略低于 4.5 位版"
date: 2026-11-27
updated: 2026-12-11
type: 对比评测
category: model-engineering
confidence: 初步
topics: [ANE, Quantization, Decoding, Memory and caching, Engine performance]
models: [gemma-4-31B-it-qat, gemma-4-31B-it-CoreAI-ANE, gemma-4-31B-it-qat-assistant-4bit, Qwen3.8-27B]
hardware: M6 32 GB
sources:
  - https://github.com/luokelabs/gemma4-31b-ane
  - https://huggingface.co/luokelabs/gemma-4-31B-it-CoreAI-ANE
  - https://huggingface.co/google/gemma-4-31B-it-qat-q4_0-unquantized
  - https://huggingface.co/mlx-community/gemma-4-31B-it-qat-assistant-4bit
  - https://github.com/Anemll/anemll-forge
  - https://github.com/Blaizzy/mlx-vlm
  - https://github.com/ggml-org/llama.cpp
supersedes: []
datasets: [ifeval-64, humaneval-plus-32, cmmlu-64, wikitext-2]
cover: ../../../assets/LN-0002/cover.svg
ogLine: "31–39% faster decode than MLX  ·  about 40% of the energy"
ogDescription: "在 32 GB 的 Mac mini（M6）上，把 Gemma 4 31B 完整跑在了 ANE 上。生成比 MLX 和 llama.cpp 快 31%–39%，每 token 耗电大约只有 GPU 的四成。"
lang: zh
summary: "在 32 GB 的 Mac mini（M6）上通过 Core AI 将 Gemma 4 31B 完整运行在 Apple 神经引擎（ANE）上，配合 GPU 上的 QAT MTP 草稿做推测解码：生成比 MLX 和 llama.cpp 快 31%–39%，预填追平 GPU 且省电 35%，每生成 token 整机耗电仅约 GPU 的四成。"
---

> 这是螺壳实验室的研究性发布：验证 31B 稠密模型能否完整跑在 Apple 神经引擎（ANE）上，不是螺壳产品中使用的模型。代码见 [luokelabs/gemma4-31b-ane](https://github.com/luokelabs/gemma4-31b-ane)，16K 权重见 [Hugging Face](https://huggingface.co/luokelabs/gemma-4-31B-it-CoreAI-ANE)。

## 结论

- **生成更快，持续跑更稳、更省电**：在 32 GB 的 Mac mini（M6）上，ANE 主模型配 GPU 上的轻量 QAT MTP 草稿模型，16 条短提示解码 **26.1 tok/s**，比同机 MLX（19.9 tok/s）和 llama.cpp（19.7 tok/s）快 **31% 以上**；连续跑 25 分钟（每次生成 1024 token）稳定在 **24.4 tok/s**（GPU 17.6 tok/s，快 **39%**），整机功率 **21.8 W 对 39.2 W**，每生成 token 耗电 **0.92 J 对 2.24 J（省 59%）**，芯片最高温度 **70.3 °C 对 81.5 °C**，两边均无降频。
- **补齐大块预填后，端到端也反超 GPU**：通过 32/64-token 预填入口、4K/8K/16K 上下文分档、2048 分块全局注意力以及 128 通道分组查表（零损省下 **4.6 GB** 常驻内存），预填从早期的 54–66 tok/s 提到中位约 **249 tok/s（4K）/ 233 tok/s（16K）**；500–1000 token 对话平均总耗时 **15.7 s（4K）/ 16.5 s（16K）**，比 MLX（20.5 s）快约 **20%–24%**；1K–15K 预填速度与 GPU 持平（±5%），每提示 token 耗电比 GPU 省约 **35%**（108–125 mJ 对 155–194 mJ）。
- **质量接近但略低于 GPU 4.5 位版，且有明确使用边界**：160 题小样本里 ANE 版（约 3.8 位/权重）比同源 MLX 4.5 位版净少对 4 题（IFEval 82.8% 对 85.9%、HumanEval+ 90.6% 对 93.8%、CMMLU 67.2% 对 68.8%），与社区 ANE 标杆 Qwen3.8-27B 同档；GPU 跑满重计算时 ANE 会慢约一半（共享内存带宽），且按常驻内存推算 24 GB Mac 装不下。

## 数据

完整汇总数见 [benchmarks.csv](../../../data/LN-0002/benchmarks.csv)。下面按解码与功耗、分场景表现、预填与端到端、质量、内存规律和并发干扰六部分给出实测结果。

### 解码速度、功耗与 25 分钟持续负载

![Gemma 4 31B ANE 与 GPU 解码速度及每 token 整机耗电对比](../../../assets/LN-0002/fig1-decode-energy.svg)

| 场景与方案 | 生成速度（tok/s） | 整机功率（W） | 其中 GPU（W） | 每 token 耗电（J） | 芯片最高温度（°C） |
|---|---:|---:|---:|---:|---:|
| 短提示 16 题 · ANE + MTP | 26.1 | 18.8 | 0.6 | 0.77 | — |
| 短提示 16 题 · GPU MLX + MTP | 19.9 | 39.4 | 17.9 | 2.00 | — |
| 短提示 16 题 · GPU llama.cpp + MTP（6 草稿） | 19.7 | 34.7 | — | 1.92 | — |
| 短提示 16 题 · ANE 不带草稿 | 8.6 | 18.5 | 0.0 | 2.17 | — |
| 短提示 16 题 · GPU MLX 不带草稿 | 8.2 | 24.3 | 6.4 | 2.99 | — |
| 短提示 16 题 · GPU llama.cpp 不带草稿 | 8.0 | 25.1 | — | 3.23 | — |
| 持续 25 分钟（1024 token）· ANE + MTP（35 轮） | 24.4 | 21.8 | 0.8 | 0.92 | 70.3 |
| 持续 25 分钟（1024 token）· GPU MLX + MTP（26 轮） | 17.6 | 39.2 | 17.3 | 2.24 | 81.5 |

不带草稿时，ANE（8.6 tok/s）和两个 GPU 引擎（8.2 / 8.0 tok/s）几乎一样快。拉开差距的关键是推测解码：在 ANE 上一次验证 8 个 token（128 ms）和验证 1 个 token（114 ms）几乎同价，因为 decode 阶段的时间主要花在把十几 GB 权重从内存读进 ANE。0.3 GB 的 MTP 草稿跑在 GPU 上，每轮 7 个草稿只花 22–24 ms、GPU 分项只多用 0.6 W，却让 ANE 一轮吐出多个 token。

这里有一个容易踩的坑：**草稿模型必须和主模型的量化版本配对**。我们最初给 QAT 主模型配了通用版 MTP 草稿，每轮平均只连续猜中 1.33 个 token（首词命中 61%）；换成 QAT 专用版 MTP 后，连续猜中直接涨到 **3.49 个**（首词命中 83%，写代码达 **4.98 个**），速度随即反超 GPU。

### 分场景表现与逐题波动

ANE 方案的速度强依赖草稿命中率，16 条短提示的逐题标准差为 **10.0 tok/s**（范围 12.5–43.4），而 GPU + MTP 为 **3.7 tok/s**（12.9–25.2）。按任务分类看更准确：

| 任务类别 | 短生成 ANE（tok/s） | 短生成 GPU MLX（tok/s） | 长生成 1024 token ANE / GPU（tok/s） | 长生成能耗 ANE / GPU（J/tok） |
|---|---:|---:|---:|---:|
| 写代码 | 37.3 | 22.9 | 34–37 / 21 | 0.63 / 1.88 |
| 数学 | 33.5 | 22.5 | 35–44 / 20–22 | 0.58 / 1.84 |
| 英文 | 22.1 | 18.9 | 17–19 / 15 | 1.23 / 2.65 |
| 中文 | 15.1 | 15.3 | 15–19 / 13–16 | 1.35 / 2.71 |

中文短回答（128 token）因为单 token 信息量大、草稿命中偏低，ANE 与 GPU 打平；但回答拉长到 1024 token 后，ANE 在中文上也超过了 GPU，且每 token 耗电只有 GPU 的一半。

### 预填、端到端总耗时与长上下文

早期版本每个分块只导出了 1-token 和 8-token 两个入口，导致预填卡死在 54–66 tok/s：500–1000 token 对话端到端平均总耗时 23.7 s（比 MLX 的 20.5 s 更慢），15K 长文要读 277 s。

补齐 32/64-token 预填入口、4K/8K/16K 上下文分档与 2048-key 分块全局注意力后，500–1000 token 对话（6 条提示，上限 512 token）平均总耗时降到 **15.7 s**（4K 版 `m3u2-4k`）和 **16.5 s**（16K 发布版 `m3k-16k`），全面快于 MLX（20.5 s）。

![补齐大块预填后的端到端耗时与预填能耗对比](../../../assets/LN-0002/fig2-prefill-e2e.svg)

| 提示长度 | ANE 预填首轮（s） | ANE 预填连跑（s） | GPU MLX 预填（s） | ANE 预填能耗（mJ/tok） | GPU 预填能耗（mJ/tok） | 解码 ANE / GPU（tok/s） |
|---|---:|---:|---:|---:|---:|---:|
| 1K | 4.3 | 4.5 | 4.5 | 108 | 155 | 32.1 / 17.8 |
| 4K | 16.8 | 17.1 | 17.4 | 114 | 179 | 21.4 / 14.3 |
| 8K | 34.2 | 38.1 | 35.5 | 121 | 190 | 20.5 / 13.8 |
| 15K | 69.6 | 75.1 | 71.4 | 125 | 194 | 20.1 / 11.2 |
| 6 条 500–1000 token 合计 | — | 19.2 | 19.5 | 98 | 151 | 20.5 / 15.8 |

长提示预填速度和 GPU 基本持平（空闲首轮略快 2%–4%，连续跑第二轮慢约 3%–5%），但每提示 token 的耗电比 GPU 低约 **35%**（扣除 2.27 W 空闲功率后省 **38%**），且仅为解码每 token 耗电的约 1/8。1K–15K 的“大海捞针”口令测试两边全部找对。

如果启用**前缀 KV 复用**（系统提示存盘快照或多轮续写），1000 token 资料的快照约 904 MB，存盘 0.12–0.15 s；新问题装回快照加预填只要 **0.28–0.38 s**（对比完整预填 4.2 s 快 **11–15 倍**，输出逐 token 相同），多轮追问第 2–3 轮只需 **0.25–0.26 s**（快 **18–19 倍**）。

### 输出质量

Gemma 4 31B 原模型（16 位）约 62 GB，要塞进 32 GB 机器必须量化到 3–4 位。由于 ANE 的查找表格式比 GPU 粗，我们依次做了 GPTQ 误差补偿（KL 从 0.529 降到 0.331）、逐层蒸馏（0.214）和端到端蒸馏（后 24 层 6 位时降到 0.164，Top-1 一致率 92.2%）。随后将后 24 层换成带 Hadamard 旋转的 3 位向量查表以换取速度，得到最终混合方案 `m3`（前 36 层 4 位 + 后 24 层 3 位，平均约 3.8 位/权重）。

| 模型与部署方案 | 平均位宽（bit/权重） | ref64 KL | IFEval 严格按题（%） | HumanEval+（%） | CMMLU 中文（%） |
|---|---:|---:|---:|---:|---:|
| Gemma 4 31B · GPU MLX QAT | 4.5 | 0.172 | 85.9 | 93.8 | 68.8 |
| Gemma 4 31B · ANE 发布版（16K） | 3.8 | 0.220 | 82.8 | 90.6 | 67.2 |
| Qwen3.8-27B · ANE（ANEMLL Forge） | 3.17 | — | 81.3 | 81.3 | 65.6 |
| Qwen3.8-27B · GPU MLX | 4.5 | — | 79.7 | 81.3 | 75.0 |

160 题评测在同权重的 4K 版上测得；16K 发布版重测 `ref64` KL 为 0.2202（4K 版 0.2196，首选词均为 59/64），预填与逐步解码隐藏状态余弦最低 0.9996（4K）/ 0.9953（16K）。与同源 4.5 位 GPU 版相比，GPU 净多答对 4 题（IFEval +2、HumanEval+ +1、CMMLU +1），定位为“接近、略低”，不是同比特无损对比。

### 一个意外发现：换打包方式零损省下 4.6 GB 常驻内存

我们最初发现了一个反常识的现象：同一块 6 层分块，按“整张量一张查表”打包成标量 3 位、4 位或 6 位，在 ANE 上的常驻内存竟然一模一样（都是 **2.06 GB**）；文件更小的向量 3 位（VQ）常驻反而涨到 **2.38 GB**。原因是 ANE 编译器把整张量 4 位查表展开按约 6.5 位常驻了。

![ANE 常驻内存与分组打包前后对比](../../../assets/LN-0002/fig3-memory-lut.svg)

| 打包方式与范围 | 磁盘体积（GB） | ANE 加载后常驻（GB） | ANE 运行中常驻（GB） |
|---|---:|---:|---:|
| 单块 6 层 · 标量 3 / 4 / 6 位（整张量单表） | 1.40 | 2.06 | 2.06 |
| 单块 6 层 · 向量 3 位（VQ） | 1.10 | 2.38 | 2.38 |
| 单块 6 层 · 4 位每 128 通道重复查表（16K 前段） | 1.40 | 1.73 | 1.73 |
| 整模型 4K + v32 · 整张量单表（改前） | 17.0 | 23.8 | 25.4 |
| 整模型 4K + v32 · 前 36 层 128 通道重复表（改后） | 17.0 | 19.0 | 20.8 |

前 36 层权重数值**完全不变**，只是把同一张 16 值表按每 128 个输出通道重复一份（`LUT_GROUP=128`），ANE 就改为真正按 4 位常驻：质量逐位不变（KL 0.2196 / 首选 59/64），整模型运行常驻直降 **4.6 GB**。正是腾出的这 4.6 GB，才让 16K 上下文和大块预填一起塞进了 32 GB 内存（发布版 `m3k-16k` 加载后常驻约 20.5 GB，带 MTP 运行时系统最少还剩 3.8–4.8 GB）。

### GPU 满载并发时的互相影响

在 GPU 上另起进程循环跑 FP16 4096×4096 矩阵乘（单跑 18.8 TFLOPS），同时运行 ANE 推理：

| 负载 | GPU 空闲时 | GPU 跑满矩阵乘时 | 变化幅度（%） |
|---|---:|---:|---:|
| ANE + MTP 解码（tok/s） | 26.1 | 11.2 | -57 |
| 纯 ANE 裸跑（不用 GPU，tok/s） | 8.6 | 4.5 | -48 |
| GPU 矩阵乘算力（配 ANE + MTP，TFLOPS） | 18.8 | 12.1 | -36 |
| GPU 矩阵乘算力（配纯 ANE，TFLOPS） | 18.8 | 13.7 | -27 |

连完全不碰 GPU 的纯 ANE 也被拖慢近一半，最可能的原因是 31B 每步读取十几 GB 权重与 GPU 争夺统一内存带宽（推算，未核实）。因此不能说“把推理放 ANE 就能把 GPU 空出来跑重活”。

## 怎么测的

### 模型改写与运行时设计

- **硬件与软件**：Mac mini（M6 32 GB），macOS 27.0.1；Core AI（`coreai-torch` 0.4.2、`coreai-opt` 0.2.1、`coreai-core` 1.0.0b2）；GPU 基线使用 `mlx-vlm` 0.7.12 / `mlx` 0.32.4（同源 QAT 4 位，group 64）与 `llama.cpp` b12651（Google 官方 QAT `Q4_0` GGUF + unsloth MTP GGUF，`--spec-type draft-mtp -fa on`）。
- **全量放置与无溢出验证**：60 层（50 层 1024 滑动窗口 + 10 层 K/V 共享全局层）按每 6 层切 10 块加 1 个 262K 词表输出头，共 11 个 `.aimodel` 分块，经编译缓存全部确认为 `fullyPlacedOnANE`。Linear 改写为 `(1, C, 1, T)` 的 1×1 卷积，RMSNorm 先缩后平方；不量化 FP16 串联 60 层与 PyTorch FP32 逐层余弦最低 **0.9997**，无溢出。
- **Swift 桥接与防降频**：Core AI 的 Python 绑定每次调用都会新分配输出缓冲且不释放（约 125 步后崩溃），运行时改用 [ANEMLL Forge](https://github.com/Anemll/anemll-forge) 的 Swift 桥接层，IOSurface 一次绑定原地复用。ANE 校验期间 GPU 闲置会降频（草稿从 28 ms 涨到 50 ms），运行时在校验第 95 ms 发出极轻预热计算（`PREWARM_MS=95`），加载时先空跑 30 个草稿（`WARM=30`）触发 MLX 形状编译。
- **预填与分档细节**：每个 Core AI 分块最多保留 **7 个快入口**，第 8 个导出的入口会静默掉出 ANE（单次 100+ ms、多占约 5 GB）；且 `T=48` 同样会回退 GPU（260 ms），因此采用 `T=32/64`。16K 全局注意力将 K 历史预先转置、按 2048 个 key 分块算分并合并最大值，单次从 15.6 ms 降到 5.8 ms；4K/8K/16K 三档共享权重，超过 4096 token 时把全局 KV 拷入大档切换。

### 基准口径

- **速度**：全部为贪心解码、不开思考。16 条短提示（代码/数学/英文/中文各 4 条，每条 128 token）；6 条端到端提示（英文/中文/代码各 500 与 1000 token，上限 512 token）；4 条长上下文提示（WikiText-2 1K/4K/8K/15K 中间插入口令并要求写摘要，上限 128 token）。解码速度按首 token 到末 token 计时；端到端按发出请求到末 token 计时。
- **功耗与温度**：M6 上 `powermetrics` 与 `mactop` 的 CPU/ANE 分项读数为 0，因此统一用 `mactop` 0.2.7 每 0.5 s 采整机功率（SMC 传感器，未扣待机；空闲 2.08–2.85 W），只在解码或预填区间积分。
- **质量**：`ref64`（64 位置对话 KL 与 Top-1，对 FP32 参考）；160 题固定随机种子 0（IFEval 64 + HumanEval+ 32 + CMMLU 64，贪心不开思考）。

## 怎么复现

环境要求：32 GB 内存的 Apple 芯片 Mac、macOS 27（含 Core AI）、Xcode 命令行工具（`swiftc`）、Python 3.13（可用 `brew install python@3.13` 或安装 [uv](https://docs.astral.sh/uv/) 自动获取），以及至少 30 GB 空闲磁盘（16 GB 模型加 20–30 GB 编译缓存）。

```bash
git clone https://github.com/luokelabs/gemma4-31b-ane && cd gemma4-31b-ane
scripts/setup.sh                 # 创建环境、拉取指定提交的 ANEMLL Forge、编译 Swift 桥接
scripts/download.sh              # 从 Hugging Face 下载 16K ANE 模型（~16 GB）与 MTP 草稿（~0.3 GB）
export MTP_MLX=$PWD/models/gemma-4-31B-it-qat-assistant-4bit-mlx
.venv/bin/python chat.py models/gemma-4-31B-it-ane-16k
```

首次加载会触发 Core AI 编译，需要几分钟（每个 macOS 版本编译一次），之后加载只需数秒。如下载中途停滞，停止后重跑 `scripts/download.sh` 即可跳过已下完的文件。

复现端到端、长上下文与参考集 KL 检查：

```bash
export PREWARM_MS=95 MLX_CACHE=268435456 WARM=30 ND_ZH=3
.venv/bin/python ane_run.py models/gemma-4-31B-it-ane-16k eval/prompts/e2e_prompts.json --max 512 --out logs/e2e.json
.venv/bin/python ane_run.py models/gemma-4-31B-it-ane-16k eval/prompts/long_prompts.json --max 128 --out logs/long.json
REF64_DIR=models/gemma-4-31B-it-ane-16k/eval .venv/bin/python eval/validate.py models/gemma-4-31B-it-ane-16k
```

如需从原权重完整复现量化与蒸馏链路（GPTQ → 逐层蒸馏 → 端到端蒸馏，约需 1–2 天），详见仓库内 `docs/quantization.md` 与 `scripts/build_16k.sh`。

## 局限

- **单机与芯片外推限制**：全部数据只在一台 M6 32 GB Mac mini 上测得。不同代 Apple 芯片的 ANE 与 GPU 算力、带宽比例差异很大，结果不能直接搬到其他 M 系列芯片或 iPhone。
- **内存门槛与余量**：32 GB 机器带 MTP 运行时最少只剩 3.8–4.8 GB（4K 极速版仅剩约 2.9 GB）；按常驻内存推算 24 GB Mac 装不下（未实测）。磁盘低于约 15 GB 时 macOS 会静默清掉刚编译好的 Core AI 缓存导致 `nilError`，需保持 30 GB 以上空闲并定期清理孤儿缓存。
- **偶发 ANE 唤醒卡顿**：预填时偶尔出现单次 300–900 ms 延迟（正常约 100 ms），主要发生在空闲 ≥ 0.3 s 后的第一块，给长提示增加 0–2 s。已排除数据内容、内存锁定和 19 项系统服务；100 ms 后台保活在真实使用中反拖慢 MTP 解码 2%–4%，默认关闭。
- **解码模式与评测样本量**：目前只支持贪心解码（推测校验对贪心精确）；160 题质量评测样本较小，且 16K 发布版未重跑 160 题与 25 分钟持续测试（以同权重 4K 版数据与 16K `ref64` KL 复核作交叉验证）。短提示 26.1 tok/s 与 18.8 W / 0.77 J 分别来自独立补测轮与首轮（当时 24.45 tok/s）；GPU 并发测试只测了满载矩阵乘，未测轻负载。

## 变更记录

- 2026-11-27：首发，整合完整量化、推测解码、大块预填与预填功耗实测，并同步开源代码与 16K 模型权重。
- 2026-12-10：勘误。发布版 `m3k-16k` 加载后常驻改为约 20.5 GB（原写约 19.8 GB，那是一次没加载完整的运行的数）。运行时剩余内存和其他结论不变。
- 2026-12-11：勘误。预填速度改为按全部条目写：4K 版中位约 249 tok/s，发布版约 233 tok/s，单条 182–255（原写 220–254，漏了几条偏慢的）。发布版的短提示预填和 GPU（中位约 239 tok/s）接近，略慢约 2%。500–1000 token 这 6 条提示上，GPU 的生成速度改为 15.8 tok/s（原写 19.9，那是 16 条短提示的数）。端到端总耗时和其他结论不变。
