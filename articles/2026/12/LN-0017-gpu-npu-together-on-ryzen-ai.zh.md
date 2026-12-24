---
id: LN-0017
title: "Ryzen AI 上 GPU 和 NPU 一起跑，各慢多少？"
subtitle: "同时跑两份 Qwen4，GPU 留下 94% 的速度，NPU 留下 72%；NPU 多掉的部分跟着整包功耗走"
date: 2026-12-24
updated: 2026-12-24
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Concurrency, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/Keith-CY/amd-ai-bench
  - https://github.com/Keith-CY/amd-ai-bench/tree/lab-data
  - https://ezcook.de/amd-ai-bench/interference/
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0017-media
supersedes: []
datasets: []
cover: ../../../assets/LN-0017/cover.svg
lang: zh
summary: "同一台 Ryzen AI Max 390 上，GPU 写回复 44 到 47 token/秒，CPU 23.5，NPU 14.0；GPU 和 NPU 同时跑时 GPU 留下 94% 的速度，NPU 留下 72%。NPU 的损失在整包功耗约 85 W 以下几乎没有，之后每多 1 W 约掉 0.7%。"
---

APU 里集成了 CPU、集显和 NPU，三者共用内存、供电和散热。[上一篇](LN-0016-luoke-bench-bills-on-amd-channels.zh.md)在四条通道上逐一跑同一批账单，每次只开一个引擎。本文看另一种情况：GPU 和 NPU 同时工作时，各自慢多少，损失来自哪里。

我们先用同一套标准速度测试测出四条通道单独跑的表现，并把每条请求切成读提示词和写回复两段记录功耗；再让 GPU 和 NPU 同时跑同一个模型，用强度可调的干扰负载把损失拆开。

## 结论

- **写回复 GPU 最快，读提示词 NPU 次之。**　Vulkan 与 ROCm 写回复分别为 47.4 与 44.5 token/秒，CPU 为 23.5，NPU 为 14.0；NPU 读提示词 409 token/秒，是 CPU 的 2.6 倍。
- **同时运行时两边的降幅不对称。**　GPU 写回复保留 94% 的速度，NPU 保留 72%；两边合计约 51 token/秒，比 GPU 单独的 44.8 高约 14%。
- **NPU 的损失随整包功耗变化，并有拐点。**　GPU 只忙四分之一时间时 NPU 下降 2%，全程忙时下降 26%；整包功耗约 85 W 以下几乎没有损失，之后每多 1 W 约下降 0.7%。
- **NPU 单独运行时也会随机器升温而变慢。**　同一轮的三次空载测量里，读提示词从 378 降到 228 token/秒，其间 CPU 从 75°C 升到 89°C。

## 数据

### 一、四条通道各自多快

![四条通道写回复和读提示词的速度](../../../assets/LN-0017/fig1-channels.svg)

| 通道 | 写回复（token/秒） | 读提示词（token/秒） | 首字，2,048 token 输入（秒） | 首字，8,192 token 输入（秒） |
|---|---:|---:|---:|---:|
| llama.cpp Vulkan | 47.4 | 1,166 | 1.76 | 6.88 |
| llama.cpp ROCm | 44.5 | 1,123 | 1.82 | 7.28 |
| llama.cpp CPU | 23.5 | 155 | 13.20 | 56.09 |
| FastFlowLM NPU | 14.0 | 409 | 5.01 | 20.83 |

写回复与读提示词两列来自输入 2,048、输出 256 个 token 的请求，取 3 次中位数；读提示词的速度是输入 token 数除以首字等待时间。NPU 写回复最慢，读提示词却明显快于 CPU：输入 8,192 个 token 时，CPU 要等 56 秒才出首字，NPU 等 21 秒。三种请求大小的完整结果见 [channels-speed.csv](../../../data/LN-0017/channels-speed.csv)。

![NPU 通道跑标准速度测试的终端面板](../../../assets/LN-0017/speed-npu.webp)

录像：NPU 通道的整轮速度测试，约 1 分钟，约 3.5 倍速。高清视频：[GPU（ROCm 和 Vulkan）](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-gpu.mp4) · [CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-cpu.mp4) · [NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-npu.mp4)

### 二、读提示词和写回复时，机器在做什么

![四条通道在读提示词和写回复两个阶段的整包功耗](../../../assets/LN-0017/fig2-power.svg)

| 通道 | 读提示词（W） | 写回复（W） | 每瓦 token/秒 | 每个输出 token（焦耳） | CPU 最高温度（°C） |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 120.7 | 100.2 | 0.433 | 4.27 | 77 |
| llama.cpp ROCm | 115.9 | 85.4 | 0.446 | 4.13 | 70 |
| llama.cpp CPU | 86.9 | 78.8 | 0.276 | 15.67 | 97 |
| FastFlowLM NPU | 95.3 | 57.8 | 0.189 | 9.20 | 97 |

功耗是芯片自报的整包功耗，不是插座功耗；每瓦 token/秒与每个输出 token 的能耗按完整的单用户测试统计，读提示词的时间也在内。

NPU 写回复时整包功耗 58 W，在四条通道中最低；但它写得慢，每个输出 token 的能耗约为 GPU 的 2.2 倍。NPU 读提示词时整包功耗 95 W，GPU 占用为 0%，CPU 升到 97°C，这一阶段主要由 CPU 承担计算。同在 GPU 上，写回复时 ROCm 的功耗比 Vulkan 低约 15 W。完整数据见 [channels-phases.csv](../../../data/LN-0017/channels-phases.csv) 与 [channels-power.csv](../../../data/LN-0017/channels-power.csv)。

### 三、GPU 和 NPU 一起跑

| | 单独（token/秒） | 一起跑（token/秒） | 保留 |
|---|---:|---:|---:|
| GPU 读提示词 | 1,188 | 1,076 | 91% |
| GPU 写回复 | 44.8 | 42.0 | 94% |
| NPU 读提示词 | 250 | 183 | 73% |
| NPU 写回复 | 12.9 | 9.2 | 72% |

GPU 侧使用 llama.cpp 的 Vulkan 后端，NPU 侧使用 FastFlowLM，两边连续处理请求，同跑了两次。「保留」是同跑速度除以单独跑的速度，两者相隔几分钟测得。数据见 [interference-pair.csv](../../../data/LN-0017/interference-pair.csv)。

![干扰试验的终端输出：单独、加干扰源、两边一起跑](../../../assets/LN-0017/interference-pair.webp)

录像：本节与下一节的整轮试验，约 3 倍速，等待已压缩。高清视频：[同跑与干扰负载](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-interference-pair.mp4)

### 四、损失的第一部分：内存

![旁边有进程拷贝内存时，GPU 和 NPU 写回复的速度还剩多少](../../../assets/LN-0017/fig3-memory.svg)

| 旁边的干扰负载 | GPU 写回复保留 | NPU 写回复保留 | 干扰源在 GPU 旁的拷贝速度（GB/秒） | 在 NPU 旁（GB/秒） | 干扰源单独（GB/秒） |
|---|---:|---:|---:|---:|---:|
| 1 个进程拷内存 | 93% | 93% | 30.3 | 44.2 | 52.5 |
| 2 个进程拷内存 | 87% | 88% | 43.5 | 63.6 | 67.4 |
| 4 个进程拷内存 | 84% | 85% | 50.0 | 78.7 | 75.3 |
| 8 个进程拷内存 | 86% | 62% | 76.0 | 127.7 | 139.2 |
| 8 个进程只占 CPU | 101% | 93% | | | |

干扰负载是一组持续拷贝 256 MiB 内存块的进程，数量可调，各进程自行统计拷贝速度。两个引擎在内存负载下都变慢：1 到 4 个进程时保留比例相近，8 个进程时 NPU 只保留 62%。从干扰进程一侧看，它在 GPU 引擎旁边慢了 34% 到 45%，在 NPU 引擎旁边最多慢 16%，说明 GPU 引擎自身对内存的访问压力大，NPU 引擎的小。

只占 CPU、不拷贝内存的 8 个进程对写回复影响较小，对读提示词影响较大：GPU 读提示词保留 93%，NPU 保留 76%。数据见 [interference-bubbles.csv](../../../data/LN-0017/interference-bubbles.csv)。

### 五、损失的第二部分：GPU 有多忙

![GPU 按不同占空比工作时，NPU 写回复的速度还剩多少](../../../assets/LN-0017/fig4-gpu-load.svg)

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

![GPU 按占空比工作那一轮的终端输出](../../../assets/LN-0017/interference-gpu-load.webp)

录像：本节的整轮试验，约 2 倍速，等待已压缩。高清视频：[GPU 按占空比工作](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-interference-gpu-load.mp4)

三次空载读数本身在下降：读提示词 378、270、228 token/秒，写回复 13.8、13.4、12.4 token/秒，其间 CPU 从 75°C 升到 89°C，CPU 频率没有变化。第三节里 NPU 单独读提示词的 250 token/秒是在机器已经升温的状态下测得的。「写回复保留」一列，写回复四行以开头那次空载为基准，读提示词两行以中间和结尾两次空载的均值为基准。数据见 [interference-gpu-duty.csv](../../../data/LN-0017/interference-gpu-duty.csv) 与逐秒记录 [gpu-duty-sensors.csv](../../../data/LN-0017/gpu-duty-sensors.csv)。

### 六、用这两部分预测同跑的结果

| 预测对象 | 用到的项 | 预测保留 | 实测保留 |
|---|---|---:|---:|
| GPU 读提示词，旁边是 NPU | 内存 × CPU | 92% | 91% |
| GPU 写回复，旁边是 NPU | 内存 × CPU | 100% | 94% |
| NPU 写回复，旁边是 GPU | 内存 × CPU | 96% | 72% |
| NPU 写回复，旁边是 GPU | 功耗 × 内存 | 72% | 72% |
| NPU 写回复，GPU 读提示词占 50% | 功耗 | 92% | 90% |
| NPU 写回复，GPU 读提示词全程 | 功耗 | 75% | 69% |

只用内存和 CPU 两项时，GPU 一侧的预测接近实测，NPU 一侧相差 24 个百分点；加上第五节的功耗曲线后，NPU 一侧与实测吻合。第四行的功耗项取自 GPU 全程写回复的那个点，与两边同跑是同一种条件的再次测量，属于复现；最后两行（GPU 读提示词）没有用于得出那条功耗曲线。数据见 [interference-prediction.csv](../../../data/LN-0017/interference-prediction.csv)。

目前的经验关系是：NPU 的保留比例约等于功耗项乘内存项，读提示词时再乘一个 CPU 占用项；GPU 一侧主要由内存项决定。

## 怎么测的

- **机器和软件**　Ryzen AI Max 390（12 核，Radeon 8050S 集显），128 GB 内存，其中 96 GiB 由固件划给显卡专用。Ubuntu 26.04.1（内核 7.0），llama.cpp b13304 的 ROCm 与 Vulkan 构建，ROCm 运行库 10.0.0；FastFlowLM 1.0.17，NPU 固件 1.1.2.65。
- **模型**　GPU 与 CPU 使用 [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) 的 Qwen4-35B-A3B UD-Q4_K_M；NPU 使用 FastFlowLM 提供的 `qwen4-lowmem:35b-a3b`。
- **速度测试**　[amd-ai-bench](https://github.com/Keith-CY/amd-ai-bench) 的标准速度测试：三种请求（输入 512、2,048、8,192 个 token）各 3 次，一次一条，采样温度 0，关闭思考。工具每秒读 4 次芯片的计数器，按每条请求的首字时刻把时间切成读提示词和写回复两段。GPU 两个后端由工具自己启动引擎；CPU 和 NPU 是先手动启动引擎再让工具去测。
- **CPU 这一组**　引擎是 llama.cpp 的 ROCm 构建在不加载 ROCm 运行库时的行为，全部层留在 CPU 上，日志里没有显卡设备。线程数等设置是默认值。
- **干扰试验**　两个 Python 脚本，只用标准库。GPU 侧每条请求约 2,400 个 token 输入、200 个输出，NPU 侧约 600 个输入、96 个输出；GPU 每个点 3 条，NPU 2 到 3 条，取中位数。内存干扰源每个进程反复把一块 256 MiB 的内存拷到另一块，拷贝速度由进程自己按读加写计数。GPU 占空比是让 GPU 引擎写一段回复后停相应的时间，实际占用以驱动报告的为准。
- **次数和顺序**　每种条件跑了 1 轮。干扰试验分两轮，相隔约 10 小时；同一轮内各点连续进行，点与点之间没有等机器降温。
- **录像**　每一轮都录了终端。速度测试的三段加速到约 1 分钟，干扰试验的两段压缩了空闲等待，画面里的本地路径换成了占位名称。

## 怎么复现

需要同配置的机器、llama.cpp b13304 的 ROCm 与 Vulkan 构建、FastFlowLM 和上述模型。两个干扰脚本和全部原始数据在 amd-ai-bench 的 [lab-data 分支](https://github.com/Keith-CY/amd-ai-bench/tree/lab-data)。

```bash
HOST=127.0.0.1

# 速度测试：GPU 两个后端由工具启动引擎
cargo install --git https://github.com/Keith-CY/amd-ai-bench
aab run --models qwen4-35b-a3b-q4 --backends rocm,vulkan --no-concurrency

# NPU 和 CPU：先启动引擎，再让工具去测
flm serve qwen4-lowmem:35b-a3b       # 监听 52625
aab run --endpoint "http://$HOST:52625/v1" --endpoint-channel npu \
  --endpoint-model qwen4-lowmem:35b-a3b --no-concurrency
llama-server -m Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf \
  -ngl 0 -c 16384 -np 1 --alias qwen4-35b-a3b-q4 --port 18080
aab run --endpoint "http://$HOST:18080/v1" --endpoint-channel cpu \
  --endpoint-model qwen4-35b-a3b-q4 --no-concurrency

# 干扰试验：两个引擎都开着（GPU 引擎加 -ngl 999 -np 2 --alias qwen4）
python3 interf.py pair-and-bubbles.json      # 单独、干扰源、一起跑
python3 interf2.py gpu-duty.json             # GPU 按占空比工作
```

## 局限

- 每个点只有 2 到 3 条请求，每种条件 1 轮，只有一台机器。
- NPU 上的模型和 GPU、CPU 上的不是同一份权重。
- 这批数据里 GPU 占用和整包功耗一起上升，「功耗项」也可能其实是「GPU 忙碌程度」。分开它们需要能直接限制功耗的手段，这次没有做。
- 机器在每一轮里持续升温，NPU 的空载速度随之下滑，功耗项里可能混有温度的影响。
- 内存干扰源的拷贝速度是进程自己数的，不是硬件计数；它和进程数不成正比（4 个进程 75 GB/秒，8 个进程 139 GB/秒），只能当相对刻度。
- 只测了 GPU 走 Vulkan 时与 NPU 一起跑；ROCm 与 NPU 一起跑、以 GPU 为被测方的占空比试验没有做。
- GPU 占空比那一轮第一次运行到占 50% 这一步时机器重启了一次，没有留下日志；重跑时同一步正常通过，原因不明。
- 功耗是芯片自报的整包功耗，没有接插座功率计。

## 变更记录

- 2026-12-24：首发。
