---
id: LN-0016
title: "Ryzen AI 上的 Local AI 有戏吗？"
subtitle: "我们测了一台 APU 上的四种通道：读同一批账单成绩几乎一样，不靠显卡的 NPU 和 CPU 表现出另一种潜力"
date: 2026-12-23
updated: 2026-12-23
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Model evaluation, Concurrency, Evaluation method]
models: [Qwen4-35B-A3B-UD-Q4_K_M, qwen4-lowmem-35b-a3b]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://github.com/luokelabs/luoke-bench
  - https://github.com/Keith-CY/amd-ai-bench/tree/v0.3.1
  - https://github.com/ggml-org/llama.cpp
  - https://github.com/ROCm/FastFlowLM
  - https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
  - https://github.com/luokelabs/luoke-research/releases/tag/ln-0016-media
supersedes: []
datasets: [luoke-bench-bills-55, luoke-bench-mail-48]
cover: ../../../assets/LN-0016/cover.svg
lang: zh
summary: "55 张脱敏账单在四条通道上各读对 36 或 37 张，没有一张读错还被采信；32 张四条通道均读对，8 张随通道变化。GPU 约 8 分半完成，CPU 用时 22 分 04 秒，NPU 用时 28 分 31 秒。"
---

螺壳邮件助手有一套账单评测集，包含 55 张脱敏真实账单，要求本地模型抽取金额、日期与明细，再由校验程序核对结果。这套题目此前仅在 Mac 上运行过；本次将其原样迁移至 Ryzen AI Max 390 128 GB 设备，分别经 llama.cpp 的 Vulkan、ROCm、CPU 后端以及 FastFlowLM 的 NPU 通道各运行一遍。

评测脚本未作修改，四条通道读对的账单数分别为 37、36、37、36。逐张比对后，各通道结果在细节上并不完全一致。就这套题而言，回答是有戏：GPU 约 8 分半读完 55 张；不靠显卡的 NPU 和 CPU 读对的张数相同，只是要 22 到 29 分钟。

## 结论

- **四条通道的正确总数相近，未出现危险误判。** 55 张账单中，各通道读对 36 或 37 张，读错的 14 或 15 张均被校验程序拦截；「读错还被采信」与「读不成」在四条通道上均为 0。
- **总数相近不代表逐题一致。** 四条通道均读对的有 32 张，均读错的有 11 张，其余 8 张随通道变化；任意两条通道之间均有 4 到 7 张账单的判定不同。
- **主要差异体现在耗时。** Vulkan 与 ROCm 均约 8 分半完成，CPU 用时 22 分 04 秒，NPU 用时 28 分 31 秒。另以 48 条邮件分拣请求重放测速：GPU 串行约为每分钟 17.5 条，8 并发为每分钟 38 到 39 条。

## 数据

### 一、账单：读对多少，用多久

![四条通道读 55 张账单的判定和用时](../../../assets/LN-0016/fig1-bills.svg)

| 通道 | 读对并采信 | 读对没采信 | 读错被拦下 | 读不成 | 读错还被采信 | 没跑 | 读对合计 | 用时（分:秒） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| llama.cpp Vulkan | 22 | 15 | 14 | 0 | 0 | 4 | 37 | 8:13 |
| llama.cpp ROCm | 18 | 18 | 15 | 0 | 0 | 4 | 36 | 8:28 |
| llama.cpp CPU | 22 | 15 | 14 | 0 | 0 | 4 | 37 | 22:04 |
| FastFlowLM NPU | 22 | 14 | 15 | 0 | 0 | 4 | 36 | 28:31 |

每张账单对应六种判定之一。「读对并采信」指抽取正确且通过程序校验；「读对没采信」指抽取正确，但账单缺少可核对的合计项，程序未予采信；「读错被拦下」指抽取有误并被校验拒绝；「读错还被采信」为唯一危险情形，四条通道均为 0。「没跑」的 4 张账单长度超过 6,000 字，脚本按规则跳过。

Vulkan 与 ROCm 用时相差 15 秒；CPU 用时为 GPU 的 2.6 到 2.7 倍，NPU 为 3.4 到 3.5 倍。NPU 运行的是 FastFlowLM 提供的 `qwen4-lowmem:35b-a3b`，与 GPU、CPU 所用 UD-Q4_K_M 并非同一份权重。

按账单类别统计的各通道读对张数如下：

| 账单种类 | 张数（跑了的） | Vulkan | ROCm | CPU | NPU |
|---|---:|---:|---:|---:|---:|
| 中国移动话费账单 | 8 | 5 | 3 | 3 | 3 |
| 交通银行信用卡账单 | 7 | 6 | 6 | 6 | 6 |
| 建设银行信用卡账单 | 5 | 3 | 3 | 3 | 3 |
| 浦发银行账单摘要 | 6 | 5 | 6 | 6 | 6 |
| 招商银行信用卡账单 | 6 | 6 | 5 | 5 | 5 |
| 招商银行账单摘要 | 9 | 3 | 4 | 4 | 3 |
| 招商银行交易提醒 | 10 | 9 | 9 | 10 | 10 |

招商银行账单摘要难度较高，9 张中仅读对 3 或 4 张，错误集中在还款日与最低还款额；招商银行交易提醒正确率最高，10 张中读对 9 或 10 张。交通银行信用卡账单共 11 张，表中只计实际运行的 7 张，其余 4 张即超长未跑的账单；`bills-by-kind.csv` 的张数列含这 4 张。完整数据见 [bills.csv](../../../data/LN-0016/bills.csv) 与 [bills-by-kind.csv](../../../data/LN-0016/bills-by-kind.csv)。

<video autoplay muted loop playsinline controls poster="https://raw.githubusercontent.com/luokelabs/luoke-research/main/assets/LN-0016/video-bills.jpg" src="https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-vulkan.mp4" style="max-width:100%"></video>

录像：[Vulkan 读完 55 张账单的整轮](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-vulkan.mp4)，约 1 分钟：等待已压缩，整体再加速约 1.4 倍，每张的实际用时显示在画面里。另外三条通道：[ROCm](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-rocm.mp4) · [CPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-cpu.mp4) · [NPU](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-bills-npu.mp4)。

### 二、逐张对照：8 张随通道变

![每张账单在四条通道上的判定](../../../assets/LN-0016/fig2-per-bill.svg)

观察实际运行的 51 张账单：32 张在四条通道上均读对，11 张均读错，其余 8 张在不同通道间互有对错。下表统计任意两通道间判定不同的账单数（六种判定中任一项不同即计入）：

| | Vulkan | ROCm | CPU | NPU |
|---|---:|---:|---:|---:|
| Vulkan | – | 7 | 7 | 6 |
| ROCm | 7 | – | 6 | 7 |
| CPU | 7 | 6 | – | 4 |
| NPU | 6 | 7 | 4 | – |

各组温度均为 0 且提示词完全一致，切换通道仍导致 4 到 7 张账单的判定发生变化。ROCm 的「读对并采信」比其余三组少 4 张（18 对 22），差值体现在「读对没采信」中。由于每条通道只跑了 1 遍，这一差异源于通道特性还是单次运行波动，这次分不出来。逐张判定与耗时见 [bills-per-bill.csv](../../../data/LN-0016/bills-per-bill.csv)，两两差异见 [bills-agreement.csv](../../../data/LN-0016/bills-agreement.csv)。

### 三、重放 48 条邮件分拣请求

账单评测衡量抽取正确性；为观察引擎在实际应用负载下的吞吐与延迟，我们将邮件助手发送给引擎的请求录制后，原样重放其中 48 条，测试并发度 1（串行）、4 与 8。

![重放 48 条请求：每分钟条数和首字等待](../../../assets/LN-0016/fig3-replay.svg)

| 通道 | 同时几条 | 每分钟条数 | 首字（秒） | 每条用时（秒） | 合计 token/秒 | 输出 token | 和一条接一条时逐字相同的条数 |
|---|---:|---:|---:|---:|---:|---:|---:|
| llama.cpp ROCm | 1 | 17.5 | 0.27 | 2.97 | 40.1 | 6,591 | – |
| llama.cpp ROCm | 4 | 33.7 | 0.97 | 5.73 | 76.6 | 6,547 | 6 |
| llama.cpp ROCm | 8 | 38.4 | 1.89 | 8.93 | 87.6 | 6,562 | 3 |
| llama.cpp Vulkan | 1 | 17.7 | 0.30 | 2.84 | 41.7 | 6,791 | – |
| llama.cpp Vulkan | 4 | 31.7 | 1.01 | 6.23 | 74.6 | 6,779 | 2 |
| llama.cpp Vulkan | 8 | 39.4 | 1.95 | 9.68 | 90.2 | 6,602 | 3 |
| FastFlowLM NPU | 1 | 2.1 | 0.84 | 29.34 | 13.8 | 19,183 | – |

全部请求均顺利完成，无失败记录。两个 GPU 后端表现接近：从并发 1 升至并发 8，每分钟处理条数约为原来的 2.2 倍，首字中位耗时从约 0.3 秒升至约 1.9 秒。GPU 上 48 条请求的输入合计 50,910 个 token，串行重放时有 42,023 个命中前缀缓存而无需重算。

并发运行会改变具体输出：并发 4 或 8 得到的 48 条回复中，与串行结果逐字相同的仅有 2 到 6 条。这与上一节现象一致，即细粒度输出存在分歧，而汇总指标未必显现。

NPU 的每分钟 2.1 条不能与 GPU 直接对比：处理同一批 48 条请求时，NPU 输出了 19,183 个 token，为 GPU 的 2.8 到 2.9 倍，导致单条中位耗时达 29.34 秒。多出的输出内容是什么，这次没有核实，重放记录仅保存了结果哈希。NPU 运行期间 GPU 占用率为 0%。完整数值见 [replay.csv](../../../data/LN-0016/replay.csv)。

<video autoplay muted loop playsinline controls poster="https://raw.githubusercontent.com/luokelabs/luoke-research/main/assets/LN-0016/video-replay.jpg" src="https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-replay-gpu.mp4" style="max-width:100%"></video>

录像：[ROCm 和 Vulkan 重放时的终端面板](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-replay-gpu.mp4)，约 15 倍速，1 分钟。NPU 那一轮另有一段：[约 28 倍速，1 分钟](https://github.com/luokelabs/luoke-research/releases/download/ln-0016-media/ln-0016-replay-npu.mp4)。

### 四、展望：NPU 的潜力在哪

这一节是我们的判断，不是测量结果。

- **已经有数据的**　NPU 读对 36 张，和 ROCm 一样多，同样没有一张读错还被采信；NPU 重放期间 GPU 占用率为 0%。读账单、分拣邮件这类不赶时间的后台任务，按这次的成绩可以交给 NPU，显卡和划给它的 96 GiB 内存留给需要即时响应的任务。
- **速度还差多少**　读完 55 张，NPU 用 28 分 31 秒，Vulkan 用 8 分 13 秒。重放里 NPU 的合计输出速度是 13.8 token/秒，GPU 串行是 40.1 到 41.7，约为三分之一。NPU 的输出比 GPU 长 2.8 到 2.9 倍，如果多出的部分可以去掉，每条请求会更快，但这一点没有核实，解码速度的差距也不会因此消失。
- **还缺的证据**　NPU 和 GPU 同时各跑一个任务时互相拖慢多少，没有测。功耗没有用插座功率计测量，「NPU 更省电」这次既不能支持也不能否定。两边用的不是同一份权重。NPU 上的并发没有测。

这四项是我们接下来要补的。在补齐之前，NPU 的潜力指的是「成绩够用、不占显卡」，不是「更快」或「更省电」。

## 怎么测的

- **机器和软件**　Ryzen AI Max 390（12 核，Radeon 8050S 集显），128 GB 统一内存，固件为显卡划出 96 GiB。Ubuntu 26.04.1（内核 7.0），llama.cpp b13304 的 ROCm 与 Vulkan 构建，ROCm 运行库 10.0.0；FastFlowLM 1.0.17，NPU 固件 1.1.2.65。
- **模型**　GPU 与 CPU 使用 [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) 的 Qwen4-35B-A3B UD-Q4_K_M；NPU 使用 FastFlowLM 提供的 `qwen4-lowmem:35b-a3b`。
- **账单**　[luoke-bench](https://github.com/luokelabs/luoke-bench) 中的 `mail/bills`：55 张脱敏真实账单，每张均附有逐项核对的参考答案。评测脚本 `run_bills.py` 保持不变，`--base-url` 指向本地推理服务。采样温度为 0，请求附带严格 JSON Schema 并关闭思考；单张上限 4,000 个输出 token，超过 6,000 字的账单不运行。llama.cpp 启动参数为 `-ngl 999 -c 20480 -np 1`。
- **重放**　取邮件助手运行分拣评测时发往引擎的请求（邮件内容为虚构）前 48 条，通过 [amd-ai-bench](https://github.com/Keith-CY/amd-ai-bench/tree/v0.3.1) 0.3.1 的 `--replay` 原样重发，单条提示词约 1,060 个 token。首字耗时与单条耗时取 48 条中位数；每分钟条数与合计 token/秒按整轮总耗时计算。结果仅保留体积、耗时与回复哈希。
- **CPU 那一组的来历**　该组最初是 ROCm 后端的首次尝试：手动启动 ROCm 版引擎时未传入运行库路径，引擎未检测到 GPU 且未报错，整模型回落至 CPU 执行。因耗时约为 Vulkan 的 2.7 倍而被察觉。该次结果按实际运行情况标记为 CPU 保留，随后补齐运行库重跑 ROCm，日志显示设备为 ROCm0。
- **次数和顺序**　账单评测每条通道各跑了 1 遍，同一时刻仅启动一个引擎。GPU 重放各跑了 2 遍，表中为第 2 遍数据；两遍之间并发 1 的每分钟条数相同，并发 4 与并发 8 的差异在 6% 以内。NPU 重放跑了 1 遍，仅测试并发 1。
- **录像**　每一组都录了终端。每段剪到约 1 分钟：账单的四段把间隔等待压缩到最多 1.5 秒，再整体加速约 1.4 倍，颜色是按判定加在录下来的输出上的；重放的两段分别约以 15 倍速和 28 倍速播放，画面里的本地路径换成了占位名称。

## 怎么复现

需准备同配置机器（Ryzen AI Max 390 128 GB）、llama.cpp b13304 的 ROCm 与 Vulkan 构建、ROCm 运行库及上述模型权重。账单数据与评测脚本位于 luoke-bench；重放所用请求文件未公开，可替换为自行录制的请求文件。

```bash
HOST=127.0.0.1

# GPU：ROCm 版要带上运行库，先确认引擎看得见显卡
export LD_LIBRARY_PATH=<llama.cpp 目录>:<ROCm 运行库>/lib
llama-server --list-devices          # 应该列出 ROCm0
llama-server -m Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf \
  -ngl 999 -c 20480 -np 1 --host 127.0.0.1 --port 18080

# 账单：luoke-bench 的脚本，应用代码取 luoke-mail 的 bench-real-mail 分支
LUOKE_MAIL=<luoke-mail> python3 mail/bills/run_bills.py \
  --base-url "http://$HOST:18080/v1" --model qwen4-35b-a3b-q4 --label <名字>

# NPU：换成 FastFlowLM
flm serve qwen4-lowmem:35b-a3b       # 监听 52625
LUOKE_MAIL=<luoke-mail> python3 mail/bills/run_bills.py \
  --base-url "http://$HOST:52625/v1" --model qwen4-lowmem:35b-a3b --label <名字>

# 重放：amd-ai-bench 0.3.1，请求文件一行一条 chat completions 请求体
cargo install amd-ai-bench
aab run --models qwen4-35b-a3b-q4 --backends rocm,vulkan --no-concurrency \
  --replay requests.jsonl --replay-limit 48 --replay-concurrency 1,4,8
aab run --endpoint "http://$HOST:52625/v1" --endpoint-channel npu \
  --endpoint-model qwen4-lowmem:35b-a3b --no-concurrency \
  --replay requests.jsonl --replay-limit 48 --replay-concurrency 1

```

## 局限

- 每条通道的账单只跑了 1 遍。8 张随通道变的账单、ROCm 少 4 张「读对并采信」，都没有重跑来区分是通道的差别还是波动。
- NPU 上的模型和 GPU、CPU 上的不是同一份权重，NPU 这一行不能当成「同一个模型换通道」。
- NPU 重放的输出是 GPU 的 2.8 到 2.9 倍，原因没有核实，它的每分钟条数不能和 GPU 比。
- 只有一台机器、一个模型、一套账单题（55 张，其中 4 张超长没跑）。
- 重放的请求文件没有公开，这一节别人不能逐字复现。
- CPU 那一组不是按计划测的，引擎是 ROCm 版构建在看不到显卡时的行为，线程数等设置是默认值。

## 变更记录

- 2026-12-23：首发。
