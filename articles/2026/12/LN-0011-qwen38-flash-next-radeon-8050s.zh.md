---
id: LN-0011
title: "8050S 跑 Qwen3.8-Flash-Next：ROCm 或 Vulkan"
subtitle: "Ryzen AI Max 390、128 GB 内存，llama.cpp 两个后端从 512 测到 256K；ROCm 要换加载方式"
date: 2026-12-19
updated: 2026-12-22
type: 对比评测
category: model-testing
confidence: 初步
topics: [Engine performance, Memory and caching, Runtime]
models: [Qwen3.8-Flash-Next-UD-IQ4_XS]
hardware: Ryzen AI Max 390 128 GB
sources:
  - https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF
  - https://github.com/ggml-org/llama.cpp
supersedes: []
cover: ../../../assets/LN-0011/cover.svg
lang: zh
summary: "这个模型在显卡里占 60 GiB。输入不超过 32K 时 ROCm 读得更快，64K 起 Vulkan 领先，256K 时 ROCm 的首 token 等待多出 10 分半钟。ROCm 用内存映射加载会卡住，改成直接读盘后 12 秒加载完。"
---

Qwen3.8-Flash-Next 的 UD-IQ4_XS 量化有 93.67 GB，放进显卡的部分占 60.1 GiB。我们头两轮测试都让 llama.cpp 先试 ROCm，结果两次都等满 20 分钟也没加载完，自动退回了 Vulkan。

问题出在加载方式。这台机器的 128 GB 内存里有 96 GiB 划给了显卡，系统自己只剩约 30 GiB。把加载方式从内存映射改成直接读盘，ROCm **不到 12 秒**就加载完了。之后我们让两个后端跑了同一套输入。

## 结论

- **输入不超过 32K 时，ROCm 读入快 5% 到 12%。** 生成速度则是 ROCm 慢 3% 到 12%。两者的总耗时相差不到 6%。
- **输入达到 64K 以后，Vulkan 两项都领先。** 256K 输入时，ROCm 每秒读入 167 个 token，Vulkan 是 280 个。ROCm 等 1,569 秒才出第一个 token，Vulkan 等 937 秒。
- **在这台机器上用 ROCm 跑这个模型，加载方式要选直接读盘（`--load-mode dio`）。** 内存映射下 ROCm 加载不起来，Vulkan 两种方式都能加载，测到的速度也一样。

## 数据

下文把处理输入的速度称为**读入速度**（prefill），把开始回答后的输出速度称为**生成速度**（decode），都用 token/s 表示。**首 token 等待**从发出请求算到收到第一段输出，**总耗时**算到整条回复结束。每档测三次，取中位数。

### 一、两个后端，同一套输入

两轮都用直接读盘加载。差值以 Vulkan 为基准，正数表示 ROCm 的数值更大。

![ROCm 和 Vulkan 的读入速度、生成速度随输入长度的变化](../../../assets/LN-0011/fig1-prefill-decode.svg)

| 输入 token | ROCm 读入 | Vulkan 读入 | 读入差 | ROCm 生成 | Vulkan 生成 | 生成差 |
|---|---:|---:|---:|---:|---:|---:|
| 512 | 496 | 444 | +11.7% | 28.16 | 29.08 | -3.1% |
| 2,048 | 523 | 481 | +8.7% | 27.91 | 28.91 | -3.5% |
| 8,192 | 500 | 462 | +8.2% | 26.82 | 28.52 | -6.0% |
| 16,384 | 467 | 433 | +7.6% | 25.73 | 27.68 | -7.0% |
| 32,768 | 414 | 392 | +5.4% | 23.95 | 27.07 | -11.5% |
| 65,536 | 340 | 353 | -3.8% | 20.81 | 25.98 | -19.9% |
| 131,072 | 252 | 316 | -20.0% | 16.47 | 23.50 | -29.9% |
| 262,144 | 167 | 280 | -40.3% | 11.59 | 20.40 | -43.2% |

输出固定为 128 个 token，只有 2,048 这一档是 256 个。两个后端的速度都随输入变长而下降，ROCm 降得更快：从 512 到 256K，ROCm 的读入速度降到原来的 34%，Vulkan 降到 63%。

换成等待时间来看：

![ROCm 和 Vulkan 的首 token 等待，以及 ROCm 相对 Vulkan 的总耗时差](../../../assets/LN-0011/fig2-first-token.svg)

| 输入 token | ROCm 首 token（秒） | Vulkan 首 token（秒） | ROCm 总耗时（秒） | Vulkan 总耗时（秒） | 总耗时差 |
|---|---:|---:|---:|---:|---:|
| 512 | 1.03 | 1.15 | 5.54 | 5.52 | +0.4% |
| 2,048 | 3.92 | 4.26 | 13.06 | 13.09 | -0.2% |
| 8,192 | 16.40 | 17.75 | 21.14 | 22.20 | -4.8% |
| 16,384 | 35.12 | 37.80 | 40.07 | 42.39 | -5.5% |
| 32,768 | 79.23 | 83.54 | 84.53 | 88.09 | -4.0% |
| 65,536 | 192.88 | 185.54 | 198.98 | 190.42 | +4.5% |
| 131,072 | 519.40 | 415.33 | 527.12 | 420.70 | +25.3% |
| 262,144 | 1569.05 | 937.36 | 1579.99 | 943.60 | +67.4% |

512 和 2,048 两档，ROCm 读得快、生成得慢，两头相抵，总耗时几乎一样。8K 到 32K 之间 ROCm 早 1 到 4 秒完成。到 128K，Vulkan 早 106 秒；到 256K，早 636 秒。

完整数值见 [backends.csv](../../../data/LN-0011/backends.csv)，逐次请求见 [requests-rocm-dio.csv](../../../data/LN-0011/requests-rocm-dio.csv) 和 [requests-vulkan-dio.csv](../../../data/LN-0011/requests-vulkan-dio.csv)。

### 二、ROCm 为什么一开始加载不起来

头两轮用内存映射加载（`--load-mode mmap`）。ROCm 都在 1,200 秒的启动时限内没有就绪，测试程序退回 Vulkan 跑完。

我们单独启动了一次 ROCm 来观察。头 37 秒读了约 84 GiB，之后每 30 秒只多读约 1 GiB，进程常驻内存停在 29 GB 上下。内核日志里反复出现 `amdgpu: SVM mapping failed, exceeds resident system memory limit`。系统这一侧只有约 30 GiB 内存，装不下映射进来的 60.1 GiB 权重，页面被换出后又要重新读盘。

同样的命令只把加载方式换成直接读盘，就不再出现这条日志。

| 后端 | 加载方式 | 加载结果 |
|---|---|---|
| ROCm | 内存映射 | 两次都超过 1,200 秒，没有就绪 |
| ROCm | 直接读盘 | 11.7 到 11.8 秒 |
| Vulkan | 内存映射 | 33.3 到 35.3 秒 |
| Vulkan | 直接读盘 | 19.6 到 20.9 秒 |

Vulkan 的加载方式不影响后面的速度。两种方式都测过的七档里，读入速度相差不到 0.5%，生成速度相差不到 1%。内存映射那两轮的结果在 [summary.csv](../../../data/LN-0011/summary.csv)。

### 三、内存余量

| 全程指标 | ROCm | Vulkan |
|---|---:|---:|
| 主模型缓冲区（GiB） | 60.09 | 60.09 |
| 显存计数峰值（GiB） | 68.96 | 69.59 |
| 系统可用内存最低值（GiB） | 26.69 | 26.77 |
| 交换空间占用峰值（GiB） | 0.10 | 0.09 |

两个后端的占用几乎一样。显存峰值出现在 256K 这一档，离 96 GiB 的上限还有约 26 GiB。采样数据见 [samples-rocm-dio.csv](../../../data/LN-0011/samples-rocm-dio.csv) 和 [samples-vulkan-dio.csv](../../../data/LN-0011/samples-vulkan-dio.csv)。

## 怎么测的

- **机器和软件**　AMD Ryzen AI Max 390，Radeon 8050S，128 GB 统一内存，固件为显卡划出 96 GiB。Ubuntu 26.04.1（内核 7.0），llama.cpp b13304 的 ROCm 版和 Vulkan 版，ROCm 运行库 10.0.0。
- **模型**　[Unsloth](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF) 的 UD-IQ4_XS，四个分片共 93.67 GB，版本 `f5d175de`。日志显示 49 层全部在 GPU 上，主模型缓冲区 61,534 MiB。逐层嵌入张量按需从磁盘读取（`--lazy-mode on`）。
- **服务参数**　单槽、FP16 KV 缓存，`-t 8 -b 2048 -ub 512 -fa on`，关闭多 token 预测、前缀复用和上下文移位。完整参数记录在两份 `run-*-dio.json` 里。
- **输入**　合成提示词，按 token 数裁到 512、2,048、8,192、16,384、32,768、65,536、131,072 和 262,144。两个后端用的提示词逐字节相同，哈希记录在运行记录里。温度为 0，种子为 8050。
- **窗口**　前四档共用 18,432 的窗口，后四档各开一个比输入多 2,048 的窗口，每换一次窗口重启一次服务。256K 这一档的输入加输出超过了模型原生的 262,144，启用 YaRN，缩放系数 1.0078。
- **次数和顺序**　每档 3 次，每个后端 24 次请求，全部完成，没有截断。ROCm 先跑，结束后确认显存释放，再跑 Vulkan。计时不含服务启动。次日调换顺序，用同样的设置又跑了一轮作核对。
- **内存采样**　约每秒一次，读系统可用内存、交换空间和显卡驱动的显存计数。

## 怎么复现

需要一台同配置的机器、llama.cpp b13304 的两个构建和上面那份权重。把 `-dev` 换成 `Vulkan0` 就是另一个后端，把 `-c` 换成对应档位的窗口。

```bash
llama-server -m Qwen3.8-Flash-Next-UD-IQ4_XS-00001-of-00004.gguf \
  -dev ROCm0 -ngl 999 -np 1 -c 18432 -t 8 -b 2048 -ub 512 -fa on \
  -ctk f16 -ctv f16 --load-mode dio --lazy-mode on --fit off \
  --no-context-shift --jinja --no-mmproj --spec-type none \
  --cache-ram 0 --no-cache-prompt --host 127.0.0.1 --port 18080
```

服务就绪后，向 `/v1/chat/completions` 发流式请求，温度 0、种子 8050，输出长度固定为 128。读入和生成速度取自服务返回的 `timings`，首 token 等待和总耗时由客户端计时。要看内存映射下的现象，把 `--load-mode dio` 换成 `--load-mode mmap`，同时用 `journalctl -k -f` 看内核日志。

## 局限

- 只有一台机器、一个模型、一个引擎版本，每档只测三次，没有估计置信区间。
- 正文的数来自先 ROCm 后 Vulkan 的一轮。之后我们调换顺序重跑了一轮，各档读入和生成速度与正文相比，ROCm 相差不到 0.7%，Vulkan 不到 2.1%，64K 起 Vulkan 领先的幅度没有变化。这一轮的逐次请求见 [requests-rocm-dio-swap.csv](../../../data/LN-0011/requests-rocm-dio-swap.csv) 和 [requests-vulkan-dio-swap.csv](../../../data/LN-0011/requests-vulkan-dio-swap.csv)。
- 查过 ROCm 在长输入下为什么慢得更多：慢在注意力读历史这一段，换注意力内核的种类和分组方式都没有更快的，机制没有查出来。
- 没有评估回答质量。
- 内存映射下的加载失败只做了观察：两次超时，加上一次约 3 分钟的手动观察。我们没有读驱动和引擎的代码去确认原因，系统内存更大的机器上未必出现。

## 变更记录

- 2026-12-19：首发。
- 2026-12-21：调换两个后端的顺序重跑一轮，结果一致。「局限」里相应改写，补上这一轮的数据文件。
- 2026-12-22：「局限」里补上对 ROCm 长输入变慢的排查结果。
