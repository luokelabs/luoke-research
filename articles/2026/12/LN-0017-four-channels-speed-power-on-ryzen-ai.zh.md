---
id: LN-0017
title: "Ryzen AI 上四条通道各自多快、多耗电？"
subtitle: "GPU 写回复 44 到 47 token/秒，NPU 14.0；NPU 功耗最低，每个 token 的能耗却是 GPU 的 2.2 倍"
date: 2026-12-24
updated: 2026-12-24
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/Keith-CY/amd-ai-bench
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0017-media
supersedes: []
datasets: []
cover: ../../../assets/LN-0017/cover.svg
lang: zh
summary: "同一台 Ryzen AI Max 390 上跑同一套速度测试：写回复 Vulkan 47.4、ROCm 44.5、CPU 23.5、NPU 14.0 token/秒；读提示词 NPU 是 CPU 的 2.6 倍。NPU 写回复时整包功耗 58 W，四条通道里最低，但每个输出 token 的能耗是 GPU 的 2.2 倍，CPU 通道是 3.7 倍。"
---

[上一篇](LN-0016-luoke-bench-bills-on-amd-channels.zh.md)在四条通道上跑同一批账单，比的是读得对不对。本文用同一套标准速度测试，比四条通道各自单独跑时的速度和功耗，并把每条请求切成读提示词和写回复两段来看。GPU 和 NPU 同时跑的情况见[下一篇](LN-0018-gpu-npu-together-on-ryzen-ai.zh.md)。

## 结论

- **写回复 GPU 最快，读提示词 NPU 次之。**　Vulkan 与 ROCm 写回复分别为 47.4 与 44.5 token/秒，CPU 为 23.5，NPU 为 14.0；NPU 读提示词 409 token/秒，是 CPU 的 2.6 倍。
- **输入越长，首字等得越久，通道之间的差距也越大。**　输入 8,192 个 token 时，GPU 约 7 秒出首字，NPU 21 秒，CPU 56 秒。
- **NPU 写回复时功耗最低，按每个 token 算却不省电。**　NPU 写回复时整包功耗 58 W，GPU 为 85 到 100 W；每个输出 token 的能耗，NPU 是 GPU 的 2.2 倍，CPU 通道是 3.7 倍。
- **NPU 读提示词的阶段主要是 CPU 在工作。**　这一阶段整包功耗 95 W，GPU 占用为 0%，CPU 升到 97°C。
- **两个 GPU 后端各有所长。**　Vulkan 写回复比 ROCm 快约 7%；ROCm 写回复时功耗低约 15 W，每瓦速度略高。

## 数据

### 一、四条通道各自多快

![四条通道写回复和读提示词的速度](../../../assets/LN-0017/fig1-channels.svg)

| 通道 | 写回复（token/秒） | 读提示词（token/秒） |
|---|---:|---:|
| llama.cpp Vulkan | 47.4 | 1,166 |
| llama.cpp ROCm | 44.5 | 1,123 |
| llama.cpp CPU | 23.5 | 155 |
| FastFlowLM NPU | 14.0 | 409 |

两列来自输入 2,048、输出 256 个 token 的请求，取 3 次中位数；读提示词的速度是输入 token 数除以首字等待时间。NPU 写回复最慢，读提示词却明显快于 CPU。

![NPU 通道跑标准速度测试的终端面板](../../../assets/LN-0017/speed-npu.webp)

录像：NPU 通道的整轮速度测试，约 1 分钟，约 3.5 倍速。高清视频：[GPU（ROCm 和 Vulkan）](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-gpu.mp4) · [CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-cpu.mp4) · [NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-npu.mp4)

### 二、输入变长时

| 通道 | 首字，输入 512（秒） | 首字，输入 2,048（秒） | 首字，输入 8,192（秒） | 读提示词，输入 512（token/秒） | 读提示词，输入 2,048（token/秒） | 读提示词，输入 8,192（token/秒） | 写回复，输入 512（token/秒） | 写回复，输入 8,192（token/秒） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 0.54 | 1.76 | 6.88 | 948 | 1,166 | 1,190 | 47.9 | 46.5 |
| llama.cpp ROCm | 0.54 | 1.82 | 7.28 | 955 | 1,123 | 1,125 | 44.9 | 42.5 |
| llama.cpp CPU | 3.23 | 13.20 | 56.09 | 158 | 155 | 146 | 24.8 | 23.0 |
| FastFlowLM NPU | 1.51 | 5.01 | 20.83 | 339 | 409 | 393 | 14.5 | 13.9 |

首字等待基本随输入长度成比例增长：每条通道读提示词的速度在 2,048 和 8,192 两档相差不到 6%。输入 512 个 token 时 GPU 和 NPU 读提示词的速度偏低，CPU 没有这个现象。输入从 512 加到 8,192 个 token，写回复的速度下降 3% 到 7%。完整数据见 [channels-speed.csv](../../../data/LN-0017/channels-speed.csv)。

### 三、读提示词和写回复时，机器在做什么

![四条通道在读提示词和写回复两个阶段的整包功耗](../../../assets/LN-0017/fig2-power.svg)

| 通道 | 读提示词（W） | 写回复（W） | 每瓦 token/秒 | 每个输出 token（焦耳） | CPU 最高温度（°C） |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 120.7 | 100.2 | 0.433 | 4.27 | 77 |
| llama.cpp ROCm | 115.9 | 85.4 | 0.446 | 4.13 | 70 |
| llama.cpp CPU | 86.9 | 78.8 | 0.276 | 15.67 | 97 |
| FastFlowLM NPU | 95.3 | 57.8 | 0.189 | 9.20 | 97 |

功耗是芯片自报的整包功耗，不是插座功耗；每瓦 token/秒与每个输出 token 的能耗按完整的单用户测试统计，读提示词的时间也在内。

NPU 写回复时整包功耗 58 W，在四条通道中最低；但它写得慢，每个输出 token 的能耗约为 GPU 的 2.2 倍。NPU 读提示词时整包功耗 95 W，GPU 占用为 0%，CPU 升到 97°C，这一阶段主要由 CPU 承担计算。同在 GPU 上，写回复时 ROCm 的功耗比 Vulkan 低约 15 W。数据见 [channels-power.csv](../../../data/LN-0017/channels-power.csv)。

### 四、时间、显存和读盘

| 通道 | 阶段 | 累计用时（秒） | GPU 占用 | 整包功耗（W） | 专用显存峰值（GiB） | 从磁盘读入的缺页（次） |
|---|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 加载 | 13.0 | 14% | 24.1 | 21.93 | 254 |
| llama.cpp Vulkan | 读提示词 | 27.5 | 98% | 120.7 | 21.96 | 1 |
| llama.cpp Vulkan | 写回复 | 32.3 | 95% | 100.2 | 21.96 | 0 |
| llama.cpp ROCm | 加载 | 13.0 | 11% | 21.3 | 22.18 | 639 |
| llama.cpp ROCm | 读提示词 | 28.9 | 99% | 115.9 | 22.28 | 108 |
| llama.cpp ROCm | 写回复 | 34.7 | 99% | 85.4 | 22.28 | 1 |
| llama.cpp CPU | 读提示词 | 218.0 | 0% | 86.9 | 0.18 | 69,273 |
| llama.cpp CPU | 写回复 | 65.2 | 0% | 78.8 | 0.18 | 52,148 |
| FastFlowLM NPU | 读提示词 | 82.4 | 0% | 95.3 | 0.18 | 6,849 |
| FastFlowLM NPU | 写回复 | 108.4 | 0% | 57.8 | 0.18 | 11,103 |

「累计用时」是整轮测试里这一阶段加起来的时间。GPU 两个后端加载模型用 13 秒，专用显存占到约 22 GiB，之后几乎不再读盘。CPU 和 NPU 两条通道不占专用显存，测试期间一直有从磁盘读入的缺页：CPU 通道约 12 万次，NPU 通道约 1.8 万次。CPU 通道读提示词累计 218 秒，是 GPU 的近 8 倍；NPU 通道的时间主要花在写回复上。CPU 和 NPU 两条通道的引擎是手动启动的，没有记录加载阶段。数据见 [channels-phases.csv](../../../data/LN-0017/channels-phases.csv)。

## 怎么测的

- **机器和软件**　Ryzen AI Max 390（12 核，Radeon 8050S 集显），128 GB 内存，其中 96 GiB 由固件划给显卡专用。Ubuntu 26.04.1（内核 7.0），llama.cpp b13304 的 ROCm 与 Vulkan 构建，ROCm 运行库 10.0.0；FastFlowLM 1.0.17，NPU 固件 1.1.2.65。
- **模型**　GPU 与 CPU 使用 [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) 的 Qwen4-35B-A3B UD-Q4_K_M；NPU 使用 FastFlowLM 提供的 `qwen4-lowmem:35b-a3b`。
- **速度测试**　[amd-ai-bench](https://github.com/Keith-CY/amd-ai-bench) 的标准速度测试：三种请求（输入 512、2,048、8,192 个 token）各 3 次，一次一条，采样温度 0，关闭思考。工具每秒读 4 次芯片的计数器，按每条请求的首字时刻把时间切成读提示词和写回复两段。GPU 两个后端由工具自己启动引擎；CPU 和 NPU 是先手动启动引擎再让工具去测。
- **CPU 这一组**　引擎是 llama.cpp 的 ROCm 构建在不加载 ROCm 运行库时的行为，全部层留在 CPU 上，日志里没有显卡设备。线程数等设置是默认值。
- **次数和顺序**　每条通道跑了 1 轮。GPU 两个后端在同一轮里先后测，CPU 和 NPU 在第二天分别测。
- **录像**　每一轮都录了终端，三段各加速到约 1 分钟，画面里的本地路径换成了占位名称。

## 怎么复现

需要同配置的机器、llama.cpp b13304 的 ROCm 与 Vulkan 构建、FastFlowLM 和上述模型。

```bash
HOST=127.0.0.1

# GPU 两个后端由工具启动引擎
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
```

## 局限

- 每种请求只有 3 次，每条通道 1 轮，只有一台机器。
- NPU 上的模型和 GPU、CPU 上的不是同一份权重。
- CPU 通道的线程数等设置是默认值，没有调过。
- CPU 和 NPU 两条通道在测试中升到 96 到 97°C，速度可能受温度影响；这次没有把温度的影响单独测出来。
- CPU 和 NPU 两条通道没有记录加载阶段。
- 只测了一次一条请求，没有测并发。
- 功耗是芯片自报的整包功耗，没有接插座功率计。

## 变更记录

- 2026-12-24：首发。
