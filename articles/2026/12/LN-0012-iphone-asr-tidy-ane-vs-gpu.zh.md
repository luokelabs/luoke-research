---
id: LN-0012
title: "在 iPhone 的 ANE 上完成语音转写和整理"
subtitle: "用 Apple 神经引擎整理一条录音只需 59 至 103 毫秒，耗电比 GPU 少 63%。接上语音转写后，说完 0.28 秒出终稿。"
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
lang: zh
summary: "我们在前文曾指出 Qwen3.5-0.8B 在 Mac 上做极短输入法联想时不适合放上 ANE；但放到 iPhone 17 Pro Max（A19 Pro 12 GB）上做语音口语整理（去口头禅、去改口、去重复、数字转阿拉伯数字）时，结论完全反转。借助 Core AI 树形入口（t2/t8/p64）、转写草稿单步验证、386 token DeltaNet 前缀缓存与分段 argmax，0.8B 在 iPhone ANE 上只需 59–103 ms，比同 4 位 MLX Swift GPU（126–175 ms）快 1.7–2.5 倍、净省电 63%（0.48 J 对 1.31 J）。把它接进实时流式语音链路后，还彻底消除了「只放 ASR 上 ANE、0.8B 留 GPU」的半 ANE 功耗陷阱：整机功率从 8.39 W 降至 5.62 W（低 33%），单条净耗电省 38%（40.0 J 对 64.8 J），播完出终稿减半至 0.28 秒。"
---

> 这是螺壳实验室的研究性发布：在上一篇 [把 Qwen3-ASR-1.7B 放上 Mac 与 iPhone 的神经引擎](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) 中，我们曾记录过一个反例——在 Mac（M6）上用 **Qwen3.5-0.8B** 做 1–8 token 的输入法打字联想时，ANE 反而比 GPU 慢约 3 倍。本文专门回到 **Qwen3.5-0.8B**，聚焦端侧语音输入里的**「口语实时整理」**任务（去口头禅、去改口、去重复、口语数字转阿拉伯数字），实测把它做成 Core AI 树形运行时并搬上 **iPhone 17 Pro Max（A19 Pro 12 GB）神经引擎**后的真实速度、功耗与端到端收益。0.8B 量化导出与测速脚本见 [luokelabs/qwen3.5-0.8b-ane](https://github.com/luokelabs/qwen3.5-0.8b-ane)，预构建 Core AI ANE 权重见 [luokelabs/Qwen3.5-0.8B-Base-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3.5-0.8B-Base-CoreAI-ANE)，Swift 端 Core AI 实时语音推理参考实现见 [luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)。

## 结论

- **同样是 Qwen3.5-0.8B，在 iPhone 上做口语整理完全反转——ANE 快约 2 倍、省电 63%**：通过 **Core AI 树形入口（`t2/t8/p64`）+ 转写后缀草稿 + 386 token 前缀缓存**，同 4 位量化下 0.8B 在 iPhone 17 Pro Max ANE 上单条整理仅需 **59–103 ms**（几乎与 Mac mini M6 的 56–94 ms 持平），而 MLX Swift GPU 却从 M6 的 66–96 ms 掉到 **126–175 ms**（慢近一倍）。拔线 60 秒循环持续功耗实测中，ANE 每分钟完成 **852 条**整理（GPU 为 356 条，吞吐高 2.4 倍），单条净耗电仅 **0.48 J**（GPU 为 1.31 J，**省电 63%**），且 4/4 输出与逐字贪心生成一字不差。
- **DeltaNet 架构的天然优势 + 树形单步落地**：`Qwen3.5-0.8B` 含 18 层 Gated DeltaNet 与 6 层全注意力。由于 DeltaNet 循环状态在草稿猜错后无法像 KV Cache 那样回退截断，MLX GPU 每验证一次草稿不得不拆成「提交已知 + 拍快照验草稿再恢复」**两次前向**；而 ANE 树形入口把 `[K 个已知 + D 个草稿]`（$K+D \le 8$）打包进**单次前向**，仅通过掩码提交前 $K$ 行。全部树形入口（`t2/t8/t12/t24/t32/p64`）均在 iPhone A19 Pro 上通过数值对拍（对拍 `t8` argmax 100% 一致，logits 最大绝对差 ≤ 0.0474），缓存热加载仅 **77.2 ms**，单条转写段预填压到 **19 ms**（GPU 为 38–43 ms）。
- **把 0.8B 也搬上 ANE，才能破除实时语音的「半 ANE 功耗陷阱」**：在真实边播边出（24 条、151.5 s 音频、每约 0.3 s 刷新一次）的端到端测试中，如果只把 ASR-1.7B 放上 ANE、把 0.8B 整理留在 GPU 上，每 0.3 秒唤醒一次 GPU 会让整机功率仍高达 **7.08 W**、每条净耗电 **52.4 J**，几乎与同轮全 GPU（7.22 W、54.4 J）打平。只有把 0.8B 整理也迁上 ANE 形成双模型全 ANE，GPU 才真正闲下来：整机功率降至 **5.62 W**（比全 GPU 的 8.39 W 低 **33%**），每条净耗电省 **38%**（**40.0 J 对 64.8 J**），每刷新一次耗电近乎减半（**2.21 J 对 4.21 J**），播完到出终稿从 **0.55 秒缩到 0.28 秒**，CPU 仅占 **0.09 核**（GPU 为 0.35 核），两端 24/24 全对。

## 数据

完整汇总指标见 [benchmarks.csv](../../../data/LN-0012/benchmarks.csv)。下面先从主角 **Qwen3.5-0.8B 口语整理的延迟消融、架构机制与持续能耗**讲起，再展示把它接入 **ASR-1.7B 实时流式链路**后如何破除半 ANE 陷阱，最后给出上游 ASR 对照与内存拆解。

### 1. 主角实测：Qwen3.5-0.8B 口语整理的四档消融与跨端反转

语音输入说完一句话，原始转写往往带着口头禅（`Um, like, you know`）、中途改口（`Tuesday? No. Wait. Wednesday afternoon.`）、结巴重复（`I I I ... the the the ...`）和英文口语数字（`twenty-five dollars ... March third`）。我们的整理任务用一个约 407 token 的 few-shot prompt 驱动 **Qwen3.5-0.8B-Base**（4 位量化），把原始转写直接续写成干净的书面句（4 条目标输出分别为改口修正、去口头禅、去重复与 `$25` / `March 3` 数字格式化）。

为了把「算法收益」和「硬件差异」拆清楚，我们在 iPhone 17 Pro Max（A19 Pro 12 GB）上给 ANE 与 MLX Swift GPU 喂入完全相同的 4 条 ANE 转写原文，分别测了「逐字基线」「只用草稿」「只用前缀缓存」「草稿 + 前缀缓存」四档（每条跑 9 遍取中位数）：

![Qwen3.5-0.8B 四档优化消融与 Mac M6 对 iPhone 跨端反转](../../../assets/LN-0012/fig1-isolated-latency.svg)

| Qwen3.5-0.8B 整理优化档位（4 条英文，每条 9 遍中位数） | ANE（Core AI 树形） | GPU（MLX Swift） | ANE 优势 |
|---|---:|---:|---|
| 基线：逐字生成，无前缀缓存（ms） | **214–269** | 292–322 | 快 16–27% |
| 只用转写后缀草稿（ms） | **171–217** | 281–316 | 快 31–40% |
| 只用 386-token 前缀缓存（ms） | **101–156** | 121–191 | 快 17–19% |
| **草稿 + 前缀缓存（ms）** | **59–103** | 126–175 | **快 1.7–2.5×** |
| 缓存后仅算转写段预填（ms） | **19** | 38–43 | 快 2.0–2.2× |
| 对照：Mac mini（M6 32 GB）草稿 + 缓存（ms） | 56–94 | 66–96 | 两边接近 |

这组消融实验清晰回答了两个问题：
1. **为什么 0.8B 在手机上突然拉开 2 倍差距？** 对比最后两行就能一眼看穿：Mac mini（M6 32 GB）上，ANE（56–94 ms）和桌面 GPU（66–96 ms）几乎打平；但切到 **iPhone 17 Pro Max（A19 Pro 12 GB）**，ANE 仍稳稳跑在 **59–103 ms**（近乎零缩水），而手机 GPU 却直接慢了将近一倍（**126–175 ms**）。移动端 GPU 的带宽与调度开销缩水远比 ANE 明显。
2. **为什么「只用草稿」在 ANE 上省了 43–96 ms，在 GPU 上几乎没变（292–322 → 281–316 ms）？** 这正是 **Qwen3.5-0.8B 混合 DeltaNet 架构**带来的核心分水岭：
   - 整理任务的输出大部分直接抄自原始转写。草稿策略非常朴素：拿已生成末尾 3→2→1 个 token 去原始转写里倒序找最近一次匹配，把后面的 token 提出来猜，从而把解码步数从 10–16 步压到 5–10 步，且**数学上与逐字贪心 100% 等价**（4/4 输出逐字一致）。
   - 但 Qwen3.5-0.8B 的 24 层里有 **18 层是 Gated DeltaNet 线性注意力**（仅 6 层是全注意力）。DeltaNet 的循环状态是一张不断原地递推的矩阵，**猜错后无法像 KV Cache 那样简单把尾部几行裁掉**。
   - 因此在 **MLX GPU** 上，草稿验证每步被迫拆成**两次模型调用**：先提交已知的 $K$ 个 token → 保存一份完整的 DeltaNet 循环状态与卷积状态快照 → 再跑一次前向验证草稿 → 猜错后把快照拷回去。没有前缀缓存时，两次调用的开销几乎吃掉了减步收益。
   - 而在 **Core AI 树形入口（`lut4_c3p`）** 上，我们把 `[K 个已知提交 token + D 个草稿探索 token]`（$K+D \le 8$）直接排进单次 `t8` 调用里，通过树形掩码只让前 $K$ 行写入提交状态，探索行只出 logits 不污染状态——**一次 ANE 调用同时完成提交与验证**。再叠加 386 token 固定示例的前缀缓存（恢复时只需拷贝 DeltaNet 的 `rec`/`conv` 状态，KV 历史行无需拷贝），单条转写段的预填从 132 ms 降到 **19 ms**，整句整理压进 **59–103 ms**。

### 2. 0.8B 树形运行时在 iPhone 上的三道工程关卡

把 0.8B 的 Core AI 树形构建真正搬上 iPhone，不是把文件拷进安装包就能跑通，我们逐一踩实了三道关卡：

![Qwen3.5-0.8B Core AI 树形入口与 DeltaNet 前缀缓存架构](../../../assets/LN-0012/fig4-architecture.svg)

1. **全树形入口在 A19 Pro 上的加载与数值对拍**：0.8B 按 3 块×8 层切分（避开 Core AI 上 12 层以上块跑不起来的限制），同时避开在 ANE 上编译出错的 `T=1` 与 `T=16`，提供 `t2/t8/t12/t24/t32` 树形入口与 `p64` 预填入口。我们在 iPhone 17 Pro Max 上逐个加载全部入口并对拍基准 `t8`：多分支树（`t2` 2/2、`t12` 12/12、`t24` 24/24、`t32` 32/32）、22 步连续提交链（22/22）以及 `p64` 预填（2/2）的 **argmax 100% 一致**，logits 最大绝对差仅 **0.0474**。首次编译全部入口需 88.1 秒（一次性落盘），正式运行时只需加载 `t2/t8/p64`，缓存热加载仅 **77.2 ms**；若遇到 Core AI 缓存失效报 `nilError`，清理 `coreai-cache` 自动重编即可恢复。
2. **24.8 万词表输出头的分段 `argmax`**：Qwen3.5-0.8B 的词表高达 248,320 行，在手机 CPU 上每步全扫一次 logits 会白白吃掉可观延迟。我们把输出头按 8 段切分，由 ANE 同步输出每段最大值 `pm`，Swift 端先从 8 个 `pm` 里定位最大段，**只扫 1/8 词表**，把后处理压到可忽略。
3. **4 位 LUT 量化下的全角标点边界漂移**：真机端到端联调时，我们发现一个很容易漏掉的实战坑——流式转写偶尔会在英文句里吐出全角中文标点（如 `help me， move on， Saturday。` 和 `before lunch。`）。面对这类异常标点，GPU MLX 4 位版还能自己修正，但 ANE 的 4 位查表量化在问号/句号概率接近的边界上更保守：第 3 条句末输出了句号，第 2 条保留了开头的 `Um,`。我们在整理前加了一条极轻量规则——**原文不含中文时先把全角标点归一化为半角**，并把 prompt 里一条口语问句示例的原文句末改为句号（保持整理结果为问号），两端立即稳定恢复 **24/24 全对**，耗时零增加。

### 3. 单项 60 秒持续整机功耗：0.8B 整理每条只耗 0.48 J

iOS 27 上 App 内读不到电池电流（采样数恒为 0），系统按进程记账的 `task_energy` 又基本漏算 ANE 芯片本体功耗（单测 0.8B 整理只报 32.6 mJ 对 GPU 134.5 mJ，不可直接横向比较）。我们改在拔线、解锁常亮状态下，从 Mac 端用 `xcrun xctrace` 录制系统级 **Power Profiler**（`SystemPowerLevel`，每秒 `%/h` 按约 19 Wh 换算瓦特），让各负载连续循环 60 秒，并扣除稳态空闲基线（剔除加载后瞬态偏高的 `idle0`，取后续空闲均值：ANE 轮 0.54 W，GPU 轮 0.81 W）。

![iPhone 17 Pro Max 单项 60 秒循环整机净耗电与吞吐对比](../../../assets/LN-0012/fig2-isolated-energy.svg)

| 持续 60 秒循环负载（iPhone 17 Pro Max 拔线实测） | ANE 净功率（整机） | ANE 60 秒条数 / 单条净耗电 | GPU 净功率（整机） | GPU 60 秒条数 / 单条净耗电 | ANE 省电 |
|---|---:|---|---:|---|---:|
| **0.8B 整理（草稿 + 前缀缓存）** | 6.87 W（7.41 W） | **852 条 / 0.48 J** | 7.67 W（8.48 W） | 356 条 / 1.31 J | **63%** |
| 上游对照：整段转写（ASR-1.7B） | 8.65 W（9.19 W） | 100 条 / **5.33 J** | 10.75 W（11.56 W） | 80 条 / 8.13 J | **34%** |
| 上游对照：流式转写（ASR-1.7B 全请求） | 8.30 W（8.84 W） | 40 条 / **12.77 J** | 7.83 W（8.64 W） | 24 条 / 19.77 J | **35%** |

看 0.8B 这一行就能明白 ANE 省电的物理机制：满载跑起来时，ANE 整机功率（7.41 W）只比 GPU（8.48 W）低约 13%，但**同样 60 秒内 ANE 跑完 852 条、GPU 只跑完 356 条（吞吐 2.39 倍）**——干得快得多、更早结束计算，叠加更低功率，最终把单条整理的净耗电压低了 **63%**（仅 0.48 J）。

### 4. 把 0.8B 接进实时语音流：破除「半 ANE 功耗陷阱」

只看单项时很容易产生一个直觉：「0.8B 单条整理才耗 0.48 J（GPU 也才 1.31 J），相比流式转写的 12.8 J 只是零头，把 ASR 放上 ANE、0.8B 留在 GPU 上不就行了吗？」

为了验证这个直觉，我们在圆桌演示 App 里新增了「转写整理」实时示例页（边播边出，每约 0.3 秒刷新一次原始转写与整理结果，并做了单向增长防闪烁处理），用自动化跑分模式按实时语速静音喂入 6 轮 × 4 条 = 24 条共 151.5 秒语音，同样用 `xctrace` 录整机功耗。**实测结果直接推翻了「半 ANE 就够了」的直觉**：

![把 0.8B 迁上 ANE 前后的实时流式端到端对比](../../../assets/LN-0012/fig3-e2e-pipeline.svg)

| 端到端实时流式配置（24 条，151.5 s 音频，均 24/24 全对） | 0.8B 整理均 / p90 (ms) | ASR 转写均 / p90 (ms) | 刷新次数 | 播完终稿延迟 (s) | 整机功率 (W) | 每条净耗电 (J) | 每刷新净耗电 (J) | 内存 平时 / 峰 (GB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **全 ANE：ASR ANE + 0.8B ANE** | **64 / 88** | **201 / 348** | **434** | **0.28** | **5.62** | **40.0** | **2.21** | 2.4 / 2.6 |
| 半 ANE：ASR ANE + 0.8B GPU（MLX） | 106 / 141 | 209 / 342 | 415 | 0.47 | 7.08 | 52.4 | 3.03 | 2.5 / 3.2 |
| 全 GPU（同半 ANE 轮）：MLX + MLX | 115 / 177 | 333 / 508 | 346 | 0.60 | 7.22 | 54.4 | 3.77 | 2.0 / 2.6 |
| **全 GPU（同全 ANE 终轮）：MLX + MLX** | 112 / 162 | 305 / 459 | 369 | 0.55 | 8.39 | 64.8 | 4.21 | **2.0 / 2.5** |
| 反面对照：CoreAI-GPU 转写 + 0.8B GPU | 125 / 197 | 2411 / 4095 | 104 | 2.69 | 8.40 | 99.2 | 22.90 | 3.1 / 4.0 |

对比前四行，**把 0.8B 迁上 ANE 的系统级杠杆效应非常惊人**：
1. **半 ANE 为什么省不下电？** 在实时边播边出场景里，每约 0.3 秒就跑一轮「转写 → 整理」。当 ASR 跑在 ANE、0.8B 留在 MLX GPU 上时，GPU 每秒钟要被频繁唤醒三次，根本睡不下去，导致整机功率高达 **7.08 W**、每条净耗电 **52.4 J**，与同轮全 GPU（7.22 W、54.4 J）几乎没有实质省电差距。
2. **补齐 0.8B 到 ANE 后，整机才真正降温降耗**：把 0.8B 切到 Core AI 树形 ANE 后，实时流式全程零 GPU 推理调用——整理单次均耗时从 106–112 ms 压到 **64 ms**（p90 88 ms），整机功率直接从 **8.39 W 跌到 5.62 W（低 33%）**，每条净耗电从 **64.8 J 降到 40.0 J（省 38%）**，每刷新一次耗电近乎减半（**2.21 J 对 4.21 J**，且多刷新了 18%），播完语音到最终定稿只需 **0.28 秒**（201 ms 末次转写 + 77 ms 末次整理，比全 GPU 的 0.55 秒快一倍），CPU 占用仅 **0.09 核**（全 GPU 为 0.35 核）。
3. **顺带记一笔评测排坑（表中末行）**：早期我们曾用 Core AI 的 GPU 标志把专为 ANE 导出的 ASR 图（LUT4 + 固定 `p64`）强跑 GPU，结果单次转写高达 **2,411 ms**、完全跟不上实时（301.5 秒才跑完 151.5 秒音频），造成「ANE 快 11 倍」的假象；换成同 4 位原生 MLX Swift 解码器后 GPU 恢复到 305–333 ms，才得到上面公平的对比结论。

### 5. 上游 ASR-1.7B 单项参考与双模型内存拆解

为保持整条链路口径完整，下表附上同 4 位口径下上游 **ASR-1.7B** 的单项延迟（4 条语音每条 5 遍中位数）及双模型内存占用（`phys_footprint`）：

| 上游 ASR-1.7B 单项延迟（5 遍中位数）与串联合计 | ANE（e17m + cai_q4m） | GPU（e17m + MLX） | ANE 优势 |
|---|---:|---:|---|
| 整段一次性转写（ms） | **520–761** | 569–823 | 快 8–14% |
| 流式末次请求，草稿 + 复用（ms） | **90–324**（均 205） | 230–386（均 298） | 均快 31% |
| 流式整句全部请求累计（s） | **0.94–2.07** | 1.58–3.33 | 快约 38% |
| 串联：流式末次转写 + 0.8B 缓存草稿整理（ms） | **174–383** | 378–512 | 快 1.3–2.7× |

| 内存占用场景（App `phys_footprint`，GB） | ANE | GPU（MLX Swift） |
|---|---:|---:|
| 单项：仅 Qwen3.5-0.8B 整理 | **0.52** | 3.20（未设缓存上限） |
| 单项：仅 ASR-1.7B（编码器 + 解码器） | 1.82 | 1.55–1.61（峰 1.77） |
| 单项：双模型同时加载（MLX 缓存上限 256 MB） | **1.90**（空闲约 0.20） | 2.00–2.20 |
| 端到端实时流式 App（平时 / 峰值） | 2.40 / 2.57 | **1.95 / 2.54** |

0.8B 单独跑在 ANE 上仅占 **0.52 GB**；而 GPU 侧如果不显式限制 MLX 缓存池，单跑 0.8B 就会膨胀到 **3.20 GB**，加上 64–256 MB 上限后立刻回落。全 ANE 实时 App 平时占 2.40 GB（峰 2.57 GB），比全 GPU 略高约 0.4 GB（主要来自 ASR 端常驻的约 600 MB FP16 词嵌入表），但在 `increased-memory-limit`（约 6.14 GB 上限）下仍有 **3.74 GB** 余量。

## 怎么测的

- **硬件与系统**：主力真机为一台 **iPhone 17 Pro Max（A19 Pro 12 GB，iOS 27.3.0）**；跨端桌面基线引用同 4 位口径的 **Mac mini（M6 32 GB）** 实测数据。
- **核心模型 Qwen3.5-0.8B-Base（同 4 位口径）**：
  - **ANE**：Core AI 3 块×8 层树形入口构建（`lut4_c3p`，每层混合 18 层 Gated DeltaNet + 6 层全注意力，4 位查表量化，避开 `T=1`/`T=16`，支持 `t2/t8/t12/t24/t32` 与 `p64` 预填；实跑仅加载 `t2/t8/p64`，输出头 8 分段配合 `pm` 快速 argmax）。
  - **GPU**：手写 Swift `mlx-swift 0.32.3` 实现（4 位每 64 一组，带 18 层 Gated DeltaNet Metal kernel 与显式状态快照/恢复，端到端 App 设 64 MB 缓存上限、单项功耗轮设 256 MB 上限）。
  - **整理算法**：407 token few-shot prompt（前 386 token 做前缀缓存；ANE 仅快照 `rec`/`conv`，GPU 快照 DeltaNet 数组与 KV offset）；草稿在原始转写中按 3→2→1 最长后缀匹配提取后续 token。单项测试两端输入完全相同（Mac ANE 转写原文），每条跑 9 遍取中位数。
- **上游模型 Qwen3-ASR-1.7B（同 4 位 + `down_proj` 8 位）**：Core ML FP16 8 秒窗编码器（ANE 侧设 `.cpuAndNeuralEngine`，GPU 侧设 `.cpuAndGPU`）配 Core AI 4×7 层主机 KV 解码器（`cai_q4m`）或同位宽 MLX Swift 解码器（`mlx_q4m`，`vmax = 64`）。单项流式每增加 1 秒请求一次（共 28 次请求，每条 5 遍中位数）；端到端实时流式按 1× 播放速率每约 0.3 秒触发一次「转写 → 整理」（静音运行，6 轮 × 4 条 = 24 条共 151.5 秒音频）。
- **整机功耗口径**：手机拔线、解锁常亮，从 Mac 端执行 `xcrun xctrace record --instrument "Power Profiler"` 采集 1 Hz `SystemPowerLevel`（`%/h`），乘 19 Wh ÷ 100 折算为瓦特，用 `toc` `start-date` 对齐手机墙钟并跳过窗口前 3 秒爬坡；单条净耗电 =（工作窗口功率 − 稳态空闲功率）× 窗口秒数 ÷ 完成条数。

## 怎么复现

1. **环境要求**：A17 Pro 及以上芯片、升级至 iOS 27 的 iPhone，搭配 Xcode 27（含 Metal Toolchain）与 `mlx-swift 0.32.3`。
2. **代码与权重**：
   - 0.8B 量化、Core AI 树形导出与测速脚本：[luokelabs/qwen3.5-0.8b-ane](https://github.com/luokelabs/qwen3.5-0.8b-ane)（含 `quant/gptq.sh`、`export/tree_build.py`、`check.py` 与 `tidy.py`）
   - 预构建 ANE 权重：[luokelabs/Qwen3.5-0.8B-Base-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3.5-0.8B-Base-CoreAI-ANE)（含 `lut4_c3p` 树形入口与 FP16 词嵌入，可直接 `hf download`）、[luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE](https://huggingface.co/luokelabs/Qwen3-ASR-1.7B-CoreAI-ANE)
   - Swift Core AI 实时语音驱动参考：[luokelabs/roundtable-demo](https://github.com/luokelabs/roundtable-demo)
   - 上游原始权重：[Qwen/Qwen3.5-0.8B-Base](https://huggingface.co/Qwen/Qwen3.5-0.8B-Base)、[Qwen/Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B)
   - Core AI 图构建与 Swift 桥接参考：[Anemll/anemll-forge](https://github.com/Anemll/anemll-forge)
3. **导出并验证 Qwen3.5-0.8B 树形 ANE 与 MLX 对照**：
   - 将 `Qwen3.5-0.8B-Base` 按 3 块×8 层导出为 4 位 Core AI 树形构建（跳过 `T=1`/`T=16`，生产运行仅加载 `t2/t8/p64`，输出头按 8 段切分输出 `pm`）；先在真机上跑全入口对拍 `t8` 确认 argmax 一致。
   - GPU 对照侧导出 4 位 g64 MLX 模型，实现 Gated DeltaNet 状态快照/恢复与缓存上限（64–256 MB）。
   - 上游 ASR-1.7B 按 [前文配方](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) 导出 Core ML 编码器与 Core AI / MLX 同位宽解码器。
4. **拔线录整机功耗**：
   - 插线装机并冷启动预热一次（完成首次约 88 秒的 ANE 编译缓存落盘，避免混入功耗窗口）；
   - 拔线、保持解锁与常亮，在 Mac 端执行：
     ```bash
     xcrun xctrace record --instrument "Power Profiler" --device <UDID> --all-processes --time-limit 900s --output power.trace
     ```
   - 同步用 `xcrun devicectl device process launch --console` 启动测试（结束时主动退出进程以防阻塞），打印每段 ISO 墙钟时间戳，导出 `SystemPowerLevel` 表按稳态空闲计算净焦耳。

## 局限

1. **样本量与语种有限**：本次实测仅覆盖 4 条 4.1–9.4 秒的英文口语短句（每轮 25.25 秒，端到端 6 轮 24 条），聚焦改口、口头禅、重复与口语数字四类整理模式与硬件能效边界，**不代表大样本中文、中英混说或超过 15 秒长段落的整理准确率**。
2. **单机覆盖与未冷机控温**：全部手机数据来自一台 iPhone 17 Pro Max（A19 Pro 12 GB），未做严格冷机静置或锁定屏幕亮度；虽然终轮全 ANE 与全 GPU 紧邻录制且稳态空闲几乎相同（0.49 W 对 0.51 W），但不同 iPhone 芯片（A17 Pro / A18 Pro）的 ANE 与 GPU 速度比可能不同。
3. **整机功率折算误差约 10%–20%**：Power Profiler 导出的是电池放电率（`%/h`），按约 19 Wh 电池容量换算瓦特，绝对瓦数和焦耳数有约 10%–20% 估算误差，同次录制内的横向比例（省电 33%–63%）可靠；每组功耗均仅录制 1 遍。
4. **单项与端到端的局部口径差异**：单项 0.8B 延迟轮使用原始 few-shot prompt（且 GPU 延迟轮未设缓存上限，加 256 MB 上限后只测了内存与功耗、未重测延迟）；端到端终轮加入了无中文时的全角标点归一化与 1 条问句示例微调，且端到端流式 ASR 未做跨请求前缀复用（同轮内的全 ANE 与全 GPU 严格一致）。
5. **锁屏后台与长时稳态未单独复测**：[前文](https://luoke.ai/zh/blog/qwen3-asr-ane-mac-iphone) 已验证 iOS 锁屏后仅 ANE 能持续运行（GPU 约 15 秒被强杀），本次未单独测量「ASR + 0.8B 全 ANE」在锁屏熄屏下的功耗与 10 分钟以上长时热稳态。

## 变更记录

- 2026-12-23：更正「怎么测的」里 ASR-1.7B 编码器在 ANE 侧的 Core ML 设置：实际是 `.cpuAndNeuralEngine`，此前误写为 `.all`。实测数据不变。
- 2026-12-22：调整文章结构，将叙事重心与图表聚焦于 `Qwen3.5-0.8B` 口语整理上 iPhone ANE 的树形入口机制、消融提速、63% 节能及破除实时流式「半 ANE 功耗陷阱」。
- 2026-12-21：首发，发布 iPhone 17 Pro Max（A19 Pro 12 GB）上「Qwen3-ASR-1.7B 转写 + Qwen3.5-0.8B 整理」同 4 位全链路 ANE 对 MLX GPU 实测对比。
