---
id: LN-0017
title: "Ryzen AI 上的 Local AI 该走哪条通道？"
subtitle: "GPU 写回复 44 到 47 token/秒，NPU 14.0；NPU 功耗最低，但写一个 token 的能耗约为 GPU 的 2 倍"
date: 2026-12-24
updated: 2026-12-25
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/luokelabs/amd-ai-bench
  - https://github.com/luokelabs/amd-ai-bench/tree/lab-data
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0017-media
supersedes: []
datasets: []
cover: ../../../assets/LN-0017/cover.svg
lang: zh
summary: "同一台 Ryzen AI Max 390 上跑同一套速度测试：写回复 Vulkan 47.4、ROCm 44.5、CPU 23.5、NPU 14.0 token/秒；输入 32k 时首字 GPU 约半分钟、NPU 88 秒、CPU 242 秒。NPU 写回复时整包功耗 58 W，为四条通道最低，但写一个 token 的能耗约为 GPU 的 2 倍；模型加载后空等时整包功耗约 3 W，和什么都不跑时一样。"
---

一颗 Ryzen AI 芯片上有四条通道可以跑本地模型：GPU 的 Vulkan 和 ROCm、CPU、NPU。本文用同一套速度测试，对比它们单独运行同一个模型时的速度与功耗，并把每条请求拆成读提示词和写回复两段。

## 结论

- **写回复 GPU 最快，读提示词 NPU 次之。**　Vulkan 与 ROCm 写回复分别为 47.4 与 44.5 token/秒，CPU 为 23.5，NPU 为 14.0；NPU 读提示词 409 token/秒，是 CPU 的 2.6 倍。
- **输入越长，首字等待越久，通道间的差距也越大。**　输入 32,768 个 token 时，GPU 33 到 35 秒出首字，NPU 88 秒，CPU 242 秒。
- **NPU 写回复时整包功耗最低，但每个 token 的能耗不低。**　NPU 写回复时整包功耗 58 W，GPU 为 85 到 100 W；写一个 token 的能耗，NPU 约为 GPU 的 2 倍，CPU 通道约为 1.6 到 1.7 倍。读 1,000 个 token 的能耗，NPU 是 GPU 的 2.3 倍，CPU 通道是 5.4 倍。
- **NPU 读提示词的阶段主要由 CPU 承担计算。**　这一阶段整包功耗 95 W，GPU 占用为 0%，CPU 升到 97°C。
- **一字不差地重发同一段长提示词，NPU 通道要整段重读；接着追问则不用。**　32k 的提示词原样再发一次，GPU 和 CPU 通道不到 0.2 秒出首字，NPU 通道仍要 87 秒。在这段上下文后面追问，NPU 通道 0.86 秒出首字。
- **输出变长不影响速度，多人同时用会。**　输出从 256 增到 1,024 个 token，四条通道写回复的速度都不变；GPU 上 4 路同时请求合计约 61 token/秒，每路 26 token/秒。
- **两个 GPU 后端各有侧重。**　Vulkan 写回复比 ROCm 快约 7%；ROCm 写回复时整包功耗低约 15 W，写一个 token 的能耗低约 9%。
- **模型常驻待命不增加整包功耗。**　四条通道加载后空等时整包功耗都是 3.1 到 3.2 W，与什么都不跑时（3.1 到 3.3 W）一致；GPU 通道除约 22 GiB 专用显存外，还占用约 11 GiB 系统内存。

## 数据

### 一、四条通道各自多快

![四条通道写回复和读提示词的速度](../../../assets/LN-0017/fig1-channels.svg)

| 通道 | 写回复（token/秒） | 读提示词（token/秒） |
|---|---:|---:|
| llama.cpp Vulkan | 47.4 | 1,166 |
| llama.cpp ROCm | 44.5 | 1,123 |
| llama.cpp CPU | 23.5 | 155 |
| FastFlowLM NPU | 14.0 | 409 |

两列来自输入 2,048、输出 256 个 token 的请求（3 次取中位数）；读提示词的速度是输入 token 数除以首字等待时间。NPU 写回复最慢，但读提示词明显快于 CPU。

![NPU 通道跑速度测试的终端面板](../../../assets/LN-0017/speed-npu.webp)

录像：NPU 通道的整轮速度测试，约 1 分钟，约 3.5 倍速。高清视频：[GPU（ROCm 和 Vulkan）](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-gpu.mp4) · [CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-cpu.mp4) · [NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-speed-npu.mp4)

### 二、输入变长时

![输入从 512 到 32,768 个 token 时四条通道的首字等待](../../../assets/LN-0017/fig4-long-input.svg)

| 首字等待（秒） | 输入 512 | 输入 2,048 | 输入 8,192 | 输入 16,384 | 输入 32,768 |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 0.54 | 1.76 | 6.88 | 14.56 | 32.78 |
| llama.cpp ROCm | 0.54 | 1.82 | 7.28 | 15.64 | 35.19 |
| llama.cpp CPU | 3.23 | 13.20 | 56.09 | 115.77 | 242.01 |
| FastFlowLM NPU | 1.51 | 5.01 | 20.83 | 41.87 | 88.04 |

| 写回复（token/秒） | 输入 512 | 输入 2,048 | 输入 8,192 | 输入 16,384 | 输入 32,768 |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 47.9 | 47.4 | 46.5 | 44.9 | 43.0 |
| llama.cpp ROCm | 44.9 | 44.5 | 42.5 | 40.7 | 37.6 |
| llama.cpp CPU | 24.8 | 23.5 | 23.0 | 22.6 | 22.0 |
| FastFlowLM NPU | 14.5 | 14.0 | 13.9 | 13.9 | 12.8 |

首字等待大致随输入长度成比例增长。输入 32,768 个 token 时，GPU 要 33 到 35 秒出首字，NPU 88 秒，CPU 242 秒。输入越长，写回复也越慢：从 512 到 32,768 个 token，Vulkan 下降 10%，ROCm 下降 16%，CPU 下降约 11%，NPU 约 12%。数据见 [channels-speed.csv](../../../data/LN-0017/channels-speed.csv)、[channels-speed-standard.csv](../../../data/LN-0017/channels-speed-standard.csv) 与 [channels-long-input.csv](../../../data/LN-0017/channels-long-input.csv)。

### 三、输出变长，以及同一段提示词再发一次

| 通道 | 输出 256（token/秒） | 输出 1,024（token/秒） | 32k 输入首次发送的首字（秒） | 同一段再发一次的首字（秒） |
|---|---:|---:|---:|---:|
| llama.cpp Vulkan | 47.3 | 47.4 | 32.78 | 0.06 |
| llama.cpp ROCm | 44.4 | 44.3 | 35.19 | 0.07 |
| llama.cpp CPU | 23.2 | 23.3 | 242.01 | 0.11 |
| FastFlowLM NPU | 14.0 | 14.0 | 88.04 | 87.11 |

输出从 256 加到 1,024 个 token，四条通道写回复的速度都没有变化。

同一段 32k 的提示词原样再次发送时，GPU 与 CPU 三条通道都在 0.2 秒内出首字，引擎复用了上一次读过的内容；NPU 通道仍要 87 秒，与首次发送相近。FastFlowLM 会保存读过的提示词，但只在新提示词比保存的更长时才复用。所以追问和多轮对话不受影响：在 32k 的上下文后面再问一句，NPU 通道 0.86 秒出首字，Vulkan 通道 0.22 秒。受影响的是原样重试同一条请求的用法。数据见 [channels-follow-up.csv](../../../data/LN-0017/channels-follow-up.csv)。

![NPU 通道 32k 输入的终端输出](../../../assets/LN-0017/long-npu.webp)

![CPU 通道 32k 输入的终端输出](../../../assets/LN-0017/long-cpu.webp)

录像：NPU 和 CPU 两条通道各发两段 32k 的提示词，每段发两次，等待已压缩。高清视频：[NPU 的 32k 输入](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-long-input-npu.mp4) · [CPU 的 32k 输入](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-long-input-cpu.mp4) · [NPU 的五次重复测试](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-standard-npu.mp4) · [CPU 的五次重复测试](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-standard-cpu.mp4)

### 四、GPU 上多人同时用

| 同时请求的路数 | ROCm 合计（token/秒） | ROCm 每路（token/秒） | Vulkan 合计（token/秒） | Vulkan 每路（token/秒） |
|---|---:|---:|---:|---:|
| 1 | 33.8 | 44.5 | 35.9 | 47.5 |
| 2 | 47.7 | 36.2 | 48.6 | 36.8 |
| 4 | 61.3 | 26.0 | 61.2 | 25.7 |
| 8 | 65.8 | 11.1 | 67.2 | 11.0 |
| 16 | 73.7 | 5.8 | 66.1 | 5.0 |
| 32 | 82.7 | 3.1 | 74.9 | 2.9 |

每路请求输入 2,048、输出 256 个 token，每档持续 180 秒，没有失败的请求。超过 4 路后合计速度增长放缓：4 路约 61 token/秒，32 路 75 到 83 token/秒；每路的速度从单路时的 44 到 48 token/秒降到 32 路时的约 3 token/秒。数据见 [gpu-concurrency.csv](../../../data/LN-0017/gpu-concurrency.csv)。

### 五、读提示词和写回复时，机器在做什么

![四条通道在读提示词和写回复两个阶段的整包功耗](../../../assets/LN-0017/fig2-power.svg)

| 通道 | 读提示词（W） | 写回复（W） | 读 1,000 个 token（焦耳） | 写 1 个 token（焦耳） | CPU 最高温度（°C） |
|---|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 120.7 | 100.2 | 104 | 2.11 | 77 |
| llama.cpp ROCm | 115.9 | 85.4 | 103 | 1.92 | 70 |
| llama.cpp CPU | 86.9 | 78.8 | 561 | 3.35 | 97 |
| FastFlowLM NPU | 95.3 | 57.8 | 233 | 4.13 | 97 |

功耗是芯片自报的整包功耗。后两列是该阶段的功耗除以该阶段的速度。

NPU 写回复时整包功耗 58 W，在四条通道中最低；但它写得慢，写一个 token 的能耗约为 GPU 的 2 倍，CPU 通道约为 GPU 的 1.6 到 1.7 倍。读提示词的差距更大：读 1,000 个 token，GPU 约 103 到 104 焦耳，NPU 233 焦耳，CPU 561 焦耳。NPU 读提示词时整包功耗 95 W，GPU 占用为 0%，CPU 升到 97°C，这一阶段主要由 CPU 承担计算。同在 GPU 上，写回复时 ROCm 的功耗比 Vulkan 低约 15 W。数据见 [channels-energy.csv](../../../data/LN-0017/channels-energy.csv) 与 [channels-power.csv](../../../data/LN-0017/channels-power.csv)。

### 六、时间、显存和读盘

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

「累计用时」是整轮测试中该阶段的时间总和。两个 GPU 后端加载模型用 13 秒，专用显存峰值约 22 GiB，此后几乎不再读盘。CPU 和 NPU 两条通道不占专用显存，测试期间持续发生从磁盘读入的缺页：CPU 通道约 12 万次，NPU 通道约 1.8 万次。CPU 通道读提示词累计 218 秒，是 GPU 的近 8 倍；NPU 通道的时间主要集中在写回复阶段。数据见 [channels-phases.csv](../../../data/LN-0017/channels-phases.csv)。

### 七、加载后空等

![四条通道加载后空等时的功耗和占用的内存](../../../assets/LN-0017/fig3-standby.svg)

| 状态 | 整包功耗（W） | 专用显存（GiB） | 系统可用内存（GiB） | 引擎进程占用（GiB） | 启动到就绪（秒） |
|---|---:|---:|---:|---:|---:|
| 什么都不跑（开头） | 3.3 | 0.18 | 28.08 |  |  |
| llama.cpp Vulkan 加载后空等 | 3.1 | 21.89 | 16.68 | 11.10 | 9.5 |
| llama.cpp ROCm 加载后空等 | 3.1 | 22.21 | 16.47 | 11.85 | 10.5 |
| llama.cpp CPU 加载后空等 | 3.2 | 0.18 | 22.44 | 27.58 | 11.2 |
| FastFlowLM NPU 加载后空等 | 3.1 | 0.18 | 23.42 | 5.93 | 9.5 |
| 什么都不跑（结尾） | 3.1 | 0.18 | 28.14 |  |  |

每种状态取 60 秒的平均值。模型加载后没有请求时，四条通道的整包功耗都是 3.1 到 3.2 W，与什么都不跑时的 3.1 到 3.3 W 相同：模型常驻待命不增加整包功耗。

内存占用各不相同。两个 GPU 后端除约 22 GiB 专用显存外，还让系统可用内存减少 11.4 到 11.6 GiB。CPU 通道的进程占用 27.6 GiB，但系统可用内存只减少 5.6 GiB：权重通过文件映射加载，大部分仍计入可用内存。NPU 通道让可用内存减少 4.7 GiB。四条通道从启动到答完第一条短请求用 9.5 到 11.2 秒，此时模型文件已经在系统的页缓存里。数据见 [channels-standby.csv](../../../data/LN-0017/channels-standby.csv)。

![待机功耗那一轮的终端输出](../../../assets/LN-0017/standby.webp)

录像：这一轮的终端输出，约 3 倍速，等待已压缩。高清视频：[待机功耗](https://github.com/luokelabs/luoke-research/releases/download/ln-0017-media/ln-0017-standby.mp4)


## 怎么测的

- **机器和软件**　Ryzen AI Max 390（12 核，Radeon 8050S 集显），128 GB 内存，其中 96 GiB 由固件划给显卡专用。Ubuntu 26.04.1（内核 7.0），llama.cpp b13304 的 ROCm 与 Vulkan 构建，ROCm 运行库 10.0.0；FastFlowLM 1.0.17，NPU 固件 1.1.2.65。
- **模型**　GPU 与 CPU 使用 [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) 的 Qwen4-35B-A3B UD-Q4_K_M；NPU 使用 FastFlowLM 提供的 `qwen4-lowmem:35b-a3b`。
- **速度测试**　[amd-ai-bench](https://github.com/luokelabs/amd-ai-bench) 的速度测试，一次一条请求，采样温度 0，关闭思考。quick 档是三种请求（输入 512、2,048、8,192 个 token）各 3 次；standard 档是四种请求（512 进 128 出、2,048 进 256 出、2,048 进 1,024 出、16,384 进 128 出）各 5 次。工具每秒读 4 次芯片的计数器，按每条请求的首字时刻把时间切成读提示词和写回复两段。GPU 两个后端由工具自己启动引擎；CPU 和 NPU 是先手动启动引擎再让工具去测。
- **32k 输入和并发**　GPU 两个后端用工具的长输入测试（每档首次发送和再发一次各 2 次）和并发测试（1 到 32 路，每档 180 秒）。CPU 和 NPU 的 32k 输入用一个脚本测：两段不同的提示词各发两次，实际输入约 32,300 个 token，输出上限 128 个；两个引擎都是默认设置。追问是 12 月 25 日用工具新加的长输入测试补测的（Vulkan 和 NPU 两条通道）：每段提示词先发一次，原样再发一次，再带着回复追问一句，每档 2 段。
- **CPU 这一组**　引擎是 llama.cpp 的 ROCm 构建在不加载 ROCm 运行库时的行为，全部层留在 CPU 上，日志里没有显卡设备。线程数等设置是默认值。
- **待机功耗**　依次启动四个引擎，各答一条短请求确认加载完成，等 45 秒后取 60 秒的整包功耗、显存和内存读数，每秒读一次；开头和结尾各取一次什么都不跑时的读数。
- **次数和顺序**　每条通道每一档跑了 1 轮。GPU 的 standard 档、长输入和并发来自 12 月 21 日的一轮（工具 0.2.0）；GPU 的 quick 档在 12 月 23 日；CPU 和 NPU 的 quick 档、standard 档、32k 输入以及四条通道的待机功耗在 12 月 24 日。两轮里重合的三档，GPU 的结果相差不到 1%。
- **录像**　12 月 23 日和 24 日的每一轮都录了终端；速度测试的录像各加速到约 1 分钟，画面里的本地路径换成了占位名称。

## 怎么复现

需要同配置的机器、llama.cpp b13304 的 ROCm 与 Vulkan 构建、FastFlowLM 和上述模型。待机功耗和 32k 输入的脚本与结果在 amd-ai-bench 的 [lab-data 分支](https://github.com/luokelabs/amd-ai-bench/tree/lab-data)。

```bash
HOST=127.0.0.1

# GPU 两个后端由工具启动引擎
cargo install --git https://github.com/luokelabs/amd-ai-bench
aab run --models qwen4-35b-a3b-q4 --backends rocm,vulkan --no-concurrency
aab run --models qwen4-35b-a3b-q4 --backends rocm,vulkan --preset standard

# NPU 和 CPU：先启动引擎，再让工具去测
flm serve qwen4-lowmem:35b-a3b       # 监听 52625
aab run --endpoint "http://$HOST:52625/v1" --endpoint-channel npu \
  --endpoint-model qwen4-lowmem:35b-a3b --no-concurrency
llama-server -m Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf \
  -ngl 0 -c 16384 -np 1 --alias qwen4-35b-a3b-q4 --port 18080
aab run --endpoint "http://$HOST:18080/v1" --endpoint-channel cpu \
  --endpoint-model qwen4-35b-a3b-q4 --no-concurrency

# CPU 和 NPU 的 standard 档与 32k 输入：对上面两个地址分别执行（CPU 引擎的 -c 改成 34000）
aab run --preset standard --endpoint "http://$HOST:52625/v1" --endpoint-channel npu \
  --endpoint-model qwen4-lowmem:35b-a3b --no-concurrency
python3 long_input.py "http://$HOST:52625/v1" qwen4-lowmem:35b-a3b NPU 32768 long-npu.json

# 待机功耗：脚本自己依次启动四个引擎（先改脚本开头的路径）
python3 standby.py standby.json
```

## 局限

- 每种请求 3 到 5 次，32k 输入每条通道 2 次，每一档 1 轮，只有一台机器。
- NPU 上的模型和 GPU、CPU 上的不是同一份权重。
- CPU 通道的线程数等设置是默认值，没有调过。
- CPU 和 NPU 两条通道在测试中升到 96 到 97°C，速度可能受温度影响；这次没有把温度的影响单独测出来。
- CPU 和 NPU 两条通道没有记录加载阶段。
- 并发只测了 GPU 两个后端，CPU 和 NPU 没有测。
- GPU 的 standard 档、长输入和并发数据比其余数据早三天，用的是工具的 0.2.0 版，那一轮没有功耗和分阶段记录。
- 追问只测了 Vulkan 和 NPU 两条通道，每档 2 段提示词，上一轮回复是 128 个 token。
- NPU 通道 32k 输入的两条回复分别写了 77 和 60 个 token 就结束了，写回复速度是按这么多 token 算的。
- 「读 1,000 个 token」和「写一个 token」的能耗是该阶段的平均功耗除以该阶段的速度，只来自 quick 档那一轮。
- 待机功耗每种状态只取了 60 秒、1 次；读数是芯片自报的整包功耗，不含主板、内存、硬盘和电源的损耗，插座上的待机功耗会更高。
- 功耗是芯片自报的整包功耗，没有接插座功率计。

## 变更记录

- 2026-12-24：首发。
- 2026-12-25：更正。原文写「追问、多轮对话在 NPU 通道上每一轮都要整段重读」，这是从原样重发的结果推出来的，没有测过追问。补测后，追问在 NPU 通道上 0.32 秒出首字，只有一字不差地重发才会整段重读。已改正结论和第三节，并补充数据表。
- 2026-12-25：NPU 通道追问的首字时间由 0.32 秒改为 0.86 秒。前一次测量里带回去的上一轮回复是空的；这次带着 128 个 token 的回复重测。
