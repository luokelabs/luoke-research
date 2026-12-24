---
id: LN-0018
title: "Ryzen AI 上的 GPU 和 NPU 能一起用吗？"
subtitle: "同时跑两份 Qwen4，GPU 留下 94% 的速度，NPU 留下 72%；NPU 多掉的部分跟着整包功耗走"
date: 2026-12-24
updated: 2026-12-25
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Concurrency, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/luokelabs/amd-ai-bench/tree/lab-data
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0018-media
supersedes: []
datasets: []
cover: ../../../assets/LN-0018/cover.svg
lang: zh
summary: "同一台 Ryzen AI Max 390 上，GPU 和 NPU 同时跑同一个 Qwen4 时，GPU 写回复留下 94% 的速度，NPU 留下 72%。内存负载让两边都变慢；NPU 另有一部分损失跟着整包功耗走：约 85 W 以下几乎没有，之后每多 1 W 约掉 0.7%。"
---

APU 里集成了 CPU、集显和 NPU，三者共用内存、供电和散热。本文看 GPU 和 NPU 同时工作时，各自慢多少，损失来自哪里。

我们在 GPU 和 NPU 上同时运行同一个模型，再用强度可调的干扰负载把损失拆开。

## 结论

- **同时运行时两边的降幅不对称。**　GPU 写回复保留 94% 的速度，NPU 保留 72%；两边合计约 51 token/秒，比 GPU 单独的 44.8 高约 14%。
- **内存负载让两边都变慢。**　旁边有 1 到 4 个进程拷贝内存时，GPU 写回复保留 84% 到 93%，NPU 保留 85% 到 93%；8 个进程时 NPU 只保留 62%。
- **NPU 的损失随整包功耗变化，并有拐点。**　GPU 只忙四分之一时间时 NPU 下降 2%，全程忙时下降 26%；整包功耗约 85 W 以下几乎没有损失，之后每多 1 W 约下降 0.7%。
- **NPU 单独运行时也会随机器升温而变慢。**　同一轮的三次空载测量里，读提示词从 378 降到 228 token/秒，其间 CPU 从 75°C 升到 89°C。
- **功耗项乘内存项能对上 NPU 同跑的结果。**　预测保留 72%，实测 72%；GPU 读提示词的两个点没有参与得出功耗曲线，预测 92% 和 75%，实测 90% 和 69%。

## 数据

### 一、GPU 和 NPU 一起跑

| | 单独（token/秒） | 一起跑（token/秒） | 保留 |
|---|---:|---:|---:|
| GPU 读提示词 | 1,188 | 1,076 | 91% |
| GPU 写回复 | 44.8 | 42.0 | 94% |
| NPU 读提示词 | 250 | 183 | 73% |
| NPU 写回复 | 12.9 | 9.2 | 72% |

GPU 侧使用 llama.cpp 的 Vulkan 后端，NPU 侧使用 FastFlowLM，两边连续处理请求，同跑了两次。「保留」是同跑速度除以单独跑的速度，两者相隔几分钟测得。数据见 [interference-pair.csv](../../../data/LN-0018/interference-pair.csv)。

![干扰试验的终端输出：单独、加干扰源、两边一起跑](../../../assets/LN-0018/interference-pair.webp)

录像：本节与下一节的整轮试验，约 3 倍速，等待已压缩。高清视频：[同跑与干扰负载](https://github.com/luokelabs/luoke-research/releases/download/ln-0018-media/ln-0018-interference-pair.mp4)

### 二、损失的第一部分：内存

![旁边有进程拷贝内存时，GPU 和 NPU 写回复的速度还剩多少](../../../assets/LN-0018/fig1-memory.svg)

| 旁边的干扰负载 | GPU 写回复保留 | NPU 写回复保留 | 干扰源在 GPU 旁的拷贝速度（GB/秒） | 在 NPU 旁（GB/秒） | 干扰源单独（GB/秒） |
|---|---:|---:|---:|---:|---:|
| 1 个进程拷内存 | 93% | 93% | 30.3 | 44.2 | 52.5 |
| 2 个进程拷内存 | 87% | 88% | 43.5 | 63.6 | 67.4 |
| 4 个进程拷内存 | 84% | 85% | 50.0 | 78.7 | 75.3 |
| 8 个进程拷内存 | 86% | 62% | 76.0 | 127.7 | 139.2 |
| 8 个进程只占 CPU | 101% | 93% | | | |

干扰负载是一组持续拷贝 256 MiB 内存块的进程，数量可调，各进程自行统计拷贝速度。两个引擎在内存负载下都变慢：1 到 4 个进程时保留比例相近，8 个进程时 NPU 只保留 62%。从干扰进程一侧看，它在 GPU 引擎旁边慢了 34% 到 45%，在 NPU 引擎旁边最多慢 16%（4 个进程时还略快），说明 GPU 引擎自身对内存的访问压力大，NPU 引擎的小。

只占 CPU、不拷贝内存的 8 个进程对写回复影响较小，对读提示词影响较大：GPU 读提示词保留 93%，NPU 保留 77%。数据见 [interference-bubbles.csv](../../../data/LN-0018/interference-bubbles.csv)。

### 三、损失的第二部分：GPU 有多忙

![GPU 按不同占空比工作时，NPU 写回复的速度还剩多少](../../../assets/LN-0018/fig2-gpu-load.svg)

| GPU 在做什么 | GPU 占用 | 整包功耗（W） | CPU 温度（°C） | NPU 读提示词（token/秒） | NPU 写回复（token/秒） | 写回复保留 |
|---|---:|---:|---:|---:|---:|---:|
| 空载（开头） | 0% | 67.5 | 75.0 | 378 | 13.8 | |
| 写回复，占 25% 时间 | 22% | 81.9 | 77.2 | 371 | 13.6 | 98% |
| 写回复，占 50% 时间 | 44% | 93.2 | 80.0 | 327 | 12.8 | 93% |
| 写回复，占 75% 时间 | 69% | 110.9 | 84.0 | 315 | 11.5 | 83% |
| 写回复，全程 | 93% | 120.8 | 84.2 | 232 | 10.3 | 74% |
| 空载（中间） | 3% | 65.0 | 87.2 | 270 | 13.4 | |
| 读提示词，占 50% 时间 | 46% | 95.7 | 86.6 | 232 | 11.6 | 90% |
| 读提示词，全程 | 95% | 120.3 | 79.4 | 175 | 8.9 | 69% |
| 空载（结尾） | 2% | 61.5 | 89.1 | 228 | 12.4 | |

这一轮让 GPU 引擎按设定的时间比例工作，充当干扰源，观察旁边的 NPU。GPU 全程写回复时 NPU 下降 26%；如果降速只发生在 GPU 忙的时段，GPU 占四分之一时间时 NPU 应下降约 6%，实测 2%；占一半时间应下降约 13%，实测 7%。低负载下损失很小，高负载下损失加快。对着整包功耗看更规整：约 85 W 以下几乎不降，之后每多 1 W 约降 0.7%。

![GPU 按占空比工作那一轮的终端输出](../../../assets/LN-0018/interference-gpu-load.webp)

录像：本节的整轮试验，约 2 倍速，等待已压缩。高清视频：[GPU 按占空比工作](https://github.com/luokelabs/luoke-research/releases/download/ln-0018-media/ln-0018-interference-gpu-load.mp4)

三次空载读数本身在下降：读提示词 378、270、228 token/秒，写回复 13.8、13.4、12.4 token/秒，其间 CPU 从 75°C 升到 89°C，CPU 频率没有变化。第一节里 NPU 单独读提示词的 250 token/秒是在机器已经升温的状态下测得的。「写回复保留」一列，写回复四行以开头那次空载为基准，读提示词两行以中间和结尾两次空载的均值为基准。数据见 [interference-gpu-duty.csv](../../../data/LN-0018/interference-gpu-duty.csv) 与逐秒记录 [gpu-duty-sensors.csv](../../../data/LN-0018/gpu-duty-sensors.csv)。

### 四、用这两部分预测同跑的结果

| 预测对象 | 用到的项 | 预测保留 | 实测保留 |
|---|---|---:|---:|
| GPU 读提示词，旁边是 NPU | 内存 × CPU | 92% | 91% |
| GPU 写回复，旁边是 NPU | 内存 × CPU | 100% | 94% |
| NPU 写回复，旁边是 GPU | 内存 × CPU | 96% | 72% |
| NPU 写回复，旁边是 GPU | 功耗 × 内存 | 72% | 72% |
| NPU 写回复，GPU 读提示词占 50% | 功耗 | 92% | 90% |
| NPU 写回复，GPU 读提示词全程 | 功耗 | 75% | 69% |

只用内存和 CPU 两项时，GPU 一侧的预测接近实测，NPU 一侧相差 24 个百分点；加上第三节的功耗曲线后，NPU 一侧与实测吻合。第四行的功耗项取自 GPU 全程写回复的那个点；最后两行（GPU 读提示词）没有用于得出那条功耗曲线，是对它的检验。数据见 [interference-prediction.csv](../../../data/LN-0018/interference-prediction.csv)。

目前的经验关系是：NPU 的保留比例约等于功耗项乘内存项，读提示词时再乘一个 CPU 占用项；GPU 一侧主要由内存项决定。

## 怎么测的

- **机器和软件**　Ryzen AI Max 390（12 核，Radeon 8050S 集显），128 GB 内存，其中 96 GiB 由固件划给显卡专用。Ubuntu 26.04.1（内核 7.0），llama.cpp b13304 的 ROCm 与 Vulkan 构建，ROCm 运行库 10.0.0；FastFlowLM 1.0.17，NPU 固件 1.1.2.65。
- **模型**　GPU 与 CPU 使用 [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) 的 Qwen4-35B-A3B UD-Q4_K_M；NPU 使用 FastFlowLM 提供的 `qwen4-lowmem:35b-a3b`。
- **干扰试验**　两个 Python 脚本，只用标准库。GPU 侧每条请求约 2,400 个 token 输入、200 个输出，NPU 侧约 600 个输入、96 个输出；GPU 每个点 3 条，NPU 2 到 3 条，取中位数。内存干扰源每个进程反复把一块 256 MiB 的内存拷到另一块，拷贝速度由进程自己按读加写计数。GPU 占空比是让 GPU 引擎写一段回复后停相应的时间，实际占用以驱动报告的为准。各表里「单独」的数值是这次试验里用上述较短的请求测的。
- **次数和顺序**　每种条件跑了 1 轮。试验分两轮，相隔约 10 小时；同一轮内各点连续进行，点与点之间没有等机器降温。
- **录像**　两轮都录了终端，压缩了空闲等待，画面里的本地路径换成了占位名称。

## 怎么复现

需要同配置的机器、llama.cpp b13304 的 Vulkan 构建、FastFlowLM 和上述模型。两个脚本和全部原始数据在 amd-ai-bench 的 [lab-data 分支](https://github.com/luokelabs/amd-ai-bench/tree/lab-data)。

```bash
# 两个引擎都开着
flm serve qwen4-lowmem:35b-a3b
llama-server -m Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf \
  -ngl 999 -c 16384 -np 2 --alias qwen4 --port 18080

python3 interf.py pair-and-bubbles.json      # 单独、干扰负载、一起跑
python3 interf2.py gpu-duty.json             # GPU 按占空比工作
```

## 局限

- 每个点只有 2 到 3 条请求，每种条件 1 轮，只有一台机器。
- NPU 上的模型和 GPU、CPU 上的不是同一份权重。
- 这批数据里 GPU 占用和整包功耗一起上升，「功耗项」也可能其实是「GPU 忙碌程度」。分开它们需要能直接限制功耗的手段，这次没有做。
- 机器在每一轮里持续升温，NPU 的空载速度随之下滑，功耗项里可能混有温度的影响。
- 内存干扰源的拷贝速度是进程自己数的，不是硬件计数；它和进程数不成正比（4 个进程 75 GB/秒，8 个进程 139 GB/秒），只能当相对刻度。
- 只测了 GPU 走 Vulkan 时与 NPU 一起跑；ROCm 与 NPU 一起跑、以 GPU 为被测方的占空比试验没有做。
- GPU 引擎（Vulkan）和 NPU 引擎同时加载时，这台机器在 24 小时内自动重启了 3 次：一次在 GPU 占空比那一轮占 50% 这一步（重跑时同一步正常通过），两次在之后的复测里，其中一次没有任何内存干扰源、GPU 引擎空闲、NPU 引擎刚开始读提示词。内核记录的原因三次相同：硬件报告了不可纠正的错误（data fabric sync flood）。两个引擎各自单独运行时没有出现过。问题出在硬件、固件还是驱动，没有查明。
- 「功耗项乘内存项」对上 NPU 同跑结果的那一行，功耗项取自 GPU 全程写回复的点，和两边同跑是同一种条件，是再次测量，不是独立验证。
- 功耗是芯片自报的整包功耗，没有接插座功率计。

## 变更记录

- 2026-12-24：首发。
- 2026-12-25：「局限」里关于机器重启的一条，由 1 次更新为 3 次，并补上内核记录的原因。
