---
id: LN-0006
title: "Mac 上用 MLX 跑本地模型，内存去哪了"
subtitle: "Qwen3.5-9B：读 13.5 万 token 峰值 24.4→15.6 GB；缓冲池不清多占 2.1–16.5 GB；卸载先放引用再清"
date: 2026-12-11
updated: 2026-12-11
type: 测量
category: model-engineering
confidence: 已证实
topics: [Memory and caching, Runtime]
models: [Qwen3.5-9B-4bit, Qwen3.5-0.8B-Base-4bit, gemma-4-26b-a4b-it-8bit]
hardware: [M3 Ultra 256 GB, M6 32 GB, M4 24 GB]
sources:
  - https://github.com/ml-explore/mlx
  - https://github.com/ml-explore/mlx-swift
  - https://huggingface.co/mlx-community/Qwen3.5-9B-4bit
supersedes: []
datasets: []
cover: ../../../assets/LN-0006/cover.svg
lang: zh
summary: "我们的本地推理引擎基于 MLX。这篇整理三处内存开销：读 13.5 万 token 时注意力的分数矩阵多占约 8.9 GB（一律走融合核后峰值 24.4 → 15.6 GB，用时不变）；MLX 释放的缓冲留在自己的缓冲池里，一段一段读提示词时不清会多占 2.1–16.5 GB；卸载模型时先清缓冲池、后放掉最后一个引用，4.8 GB 的权重会留在池里不还。"
---

> 这是螺壳实验室的研究性发布：我们的本地推理引擎基于 MLX（mlx-swift），这里整理了它在苹果芯片 Mac 上三处内存开销的来源和省法。数字来自引擎的实测；文末附一段只用公开的 MLX Python 和随机数据的小脚本，可以在自己的 Mac 上看到其中两处现象。

## 结论

- **读长提示词时，峰值内存的大头可能是注意力的分数矩阵。** 在 GPU 里没有神经加速器（MLX 里叫 NAX，M5 起才有）的芯片上，头维 256、一次多于 8 个查询的注意力，这一版 MLX 只在预填充的第一段走融合核，之后每段先把分数整个算出来。Qwen3.5-9B-4bit 在 M3 Ultra 256 GB 上读 135,671 个 token，进程实占最高 **24.44 GB**；让注意力一律走融合核后是 **15.58 GB**，用时 **209.73 对 208.50 秒**。
- **MLX 释放的缓冲留在它自己的缓冲池里，不会自己还给系统。** 一段一段读提示词时，每段之后要清一次缓冲池：M6 32 GB 上读 16,211 个 token，不清时进程实占最高多 **2.1 GB**（每段 2048 个 token）到 **16.5 GB**（每段 512 个）。再给缓冲池设 256 MB 或 1 GB 的上限，M3 Ultra 上读 32,318 个 token 的峰值又少约 **1.0 GB**，速度不变。
- **`clear_cache` 只清已经回到缓冲池里的块。** 卸载模型时先清缓冲池、后放掉最后一个对权重的引用，权重会在清完以后才落进缓冲池：卸载答复时在用 0、缓冲池 **4.80 GB**，进程一直占着约 4.85 GB。改成先放掉最后一个引用再清，答复时两项都是 0，进程占用 2 秒后降到 **0.05–0.07 GB**。

---

## 数据

表里的数都在 [data/LN-0006/memory.csv](../../../data/LN-0006/memory.csv)。

![Qwen3.5-0.8B、Qwen3.5-9B 和 gemma-4-26B 一条序列的状态随前文的增长，和读 135,671 个 token 时两种注意力写法的内存](../../../assets/LN-0006/fig1-state-and-scores.svg)

### 每个 token 的状态有多大

M3 Ultra 256 GB，引擎的 `profile --context N`：前文有 N 个 token 时，一条序列的状态（注意力缓存加上线性注意力层、滑动窗口层的固定部分）占的内存。

| 前文（token） | Qwen3.5-0.8B（MB） | Qwen3.5-9B（MB） | gemma-4-26B（MB） |
|---|---|---|---|
| 1,024 | 35 | 94 | 236 |
| 8,192 | 123 | 328 | 383 |
| 32,768 | 425 | 1,134 | 886 |
| 65,536 | 828 | 2,207 | 1,557 |
| 每多一个 token（KB） | 12.3 | 32.8 | 20.5 |

- Qwen3.5-9B 的 32 层里只有 8 层是普通注意力，其余 24 层是状态大小固定的线性注意力，所以每个 token 只要 32 KB（8 层 × key 和 value × 4 个 KV 头 × 256 维 × 2 字节 = 32,768 字节）。gemma-4-26B 的滑动窗口层另有固定的约 236 MB。
- 这是状态本身。读提示词的过程中还有两项临时的开销，比状态大得多，见下面两节。

### 读 135,671 个 token：注意力的分数矩阵

M3 Ultra 256 GB（没有 NAX），Qwen3.5-9B-4bit，每段 2048 个 token，各一遍：

| 注意力 | 用时（秒） | MLX 峰值（GB） | 在用加缓冲池最高（GB） | 进程实占最高（GB） |
|---|---|---|---|---|
| MLX 自己挑（第一段以后不融合） | 209.73 | 19.85 | 23.97 | 24.44 |
| 一律走融合核 | 208.50 | 10.97 | 15.09 | 15.58 |

- 两者差 **8.86 GB**。按每段 2048 个查询、16 个头、半精度算，前文每多一个 token，分数多 64 KB，加上因果遮罩一共 67.6 KB（16 × 2048 × 2 + 2048 = 67,584 字节）；13.5 万个 token 时约 9 GB，和实测对得上。
- 走融合核不慢：整段快 0.6%（单遍，在噪声以内）。另在 M6 32 GB 上按 M4 的规则挑内核模拟没有 NAX，读 16,384 个 token 时融合核慢 0.8%，进程实占最高 8.28 → 7.16 GB。
- 作为参照，另一次测量里 oMLX 读同样长度的提示词约 16.17 GB；走融合核以后我们的引擎和它差不多。
- 有 NAX 的芯片（M5 起）上，每段 2048 个 token 本来就走融合核，没有这一项。

### 一段一段读提示词：每段之后清不清缓冲池

![一段一段读提示词时每段之后清不清缓冲池的进程峰值，和两种卸载顺序之后的进程实占](../../../assets/LN-0006/fig2-cache-and-unload.svg)

M6 32 GB，Qwen3.5-9B-4bit，读 16,211 个 token、出 64 个，温度 0，每种设置一个进程、一遍：

| 每段 token 数 | 每段之后清缓冲池 | 进程实占最高（GB） |
|---|---|---|
| 2,048 | 清 | 8.41 |
| 2,048 | 不清 | 10.53 |
| 512 | 清 | 7.34 |
| 512 | 不清 | 23.88 |

- 缓冲池涨的主要是换下来的旧缓存：每读一段，8 层的 key、value 缓冲区都要加长，引擎把旧的和新留的一截拼成一块新的，旧的放回缓冲池。之后要的缓冲都比它大，用不上，只能等清池时还给系统。段越短、段数越多，攒下的越多。
- 四种设置的答复逐字相同。这几次的用时受机器上别的任务影响，只比内存。

### 给缓冲池设上限

M3 Ultra 256 GB，Qwen3.5-9B-4bit，读 32,318 个 token、出 64 个，每种设置一遍：

| 缓冲池上限（MB） | 读提示词（token/秒） | 进程实占最高（GB） |
|---|---|---|
| 不设 | 1,079 | 11.55 |
| 256 | 1,081 | 10.54 |
| 1,024 | 1,081 | 10.61 |
| 4,096 | 1,077 | 11.55 |

- 上限只管缓冲池里超出的那部分，MLX 在用的峰值不变（都是 9.69 GB）；答复都和不设时逐字相同。4,096 MB 比这条请求攒下的缓冲池还大，所以和不设一样。

### 卸载以后内存还没还

M3 Ultra 256 GB，Qwen3.5-9B-4bit，加载、答一条请求、卸载，重复三遍；读 MLX 的在用（active）、缓冲池（cache）和进程实占：

| 卸载的顺序 | 答复时在用（GB） | 答复时缓冲池（GB） | 2 秒、30 秒后进程实占（GB） |
|---|---|---|---|
| 先清缓冲池，再放掉最后一个引用 | 0 | 4.80 | 4.85 |
| 先放掉最后一个引用，再清缓冲池 | 0 | 0 | 0.05–0.07 |

- 问题最早在一台 M4 24 GB 上看到：空闲卸载以后进程一直占着 5.35–5.51 GB，其中 GPU 缓冲 5.2 GB；整机内存压力到了 warning、空闲内存只剩 0.1 GB 时也不还。
- 原因：卸载的代码把模型从表里取下来以后马上清缓冲池，这时局部变量还拿着模型；函数返回、变量放掉以后，权重的缓冲才被 MLX 收回、放进缓冲池，之后再没有地方清。只看在用（active）测不出来，要同时看缓冲池（cache）和进程实占。
- 修法：卸载的线程一直拿着取下来的模型，等别的线程都放手，再自己放掉最后一个引用、清缓冲池，然后才答复；等的时候不挡别的模型的请求。
- 进程实占比 MLX 的账慢约 2 秒才降下来：答复那一刻约 4 GB，2 秒后 0.05–0.07 GB。要在卸载以后马上量进程占用，得等一会儿，或者看 MLX 自己的账。

## 怎么测的

- **引擎**：我们基于 mlx-swift 的推理引擎（2026-12-02 到 12-09 之间的版本）。`profile --context N` 量状态；`profile --prefill N` 照服务的办法一段一段读提示词，记每段的 MLX 峰值、在用、缓冲池和进程实占（footprint）；`generate` 跑完整的读加出字。对照开关（一律走融合核、不清缓冲池、缓冲池上限）都是量的时候加的，引擎默认行为没变。
- **模型**：`mlx-community/Qwen3.5-9B-4bit`；每 token 状态另量了 Qwen3.5-0.8B-Base-4bit 和 gemma-4-26b-a4b-it-8bit。
- **提示词**：由几千条巡检记录拼成的长文本（16,211、32,318、135,671 个 token），温度 0。
- **没有 NAX 的情形**：M3 Ultra 256 GB 上直接量；M6 32 GB 上把 `MLX_METAL_GPU_ARCH` 设成按 M4 挑内核来模拟。
- **卸载**：每次卸载答复时读服务的状态接口（MLX 的 `active_bytes`、`cache_bytes`），再在 2 秒、30 秒后读进程实占；修改前后各量过。
- **次数**：多数设置各一遍。内存的数在两台机器上方向一致；用时只在同一段测量里比。

## 怎么复现

我们的引擎还没有公开，下面这段脚本只用公开的 MLX Python 和随机数据，在自己的 Mac 上看其中两处现象。一是注意力把分数整个算出来要多占多少，以及 MLX 自己的 `scaled_dot_product_attention` 省不省这一项：分两种形状，预填充后面的一段（2048 个查询对 32,768 个 key）和整段一次读完（8,192 对 8,192，因果遮罩）。二是 `clear_cache()` 在还拿着引用时清不掉什么。把下面第二段代码存成 `mlx_memory_demo.py`，然后：

```
pip install mlx
python mlx_memory_demo.py
```

```python
# Two MLX memory effects, with random data only (no model download).
import gc

import mlx.core as mx

GB = 1e9
print("mlx", mx.__version__, "|", mx.device_info().get("device_name", "?"))

# 1. Attention: computing the whole score matrix vs MLX's fused kernel.
# Shapes follow Qwen3.5-9B's ordinary attention layers: 16 query heads, 4 KV heads, head dim 256.
H, KVH, D = 16, 4, 256


def unfused(q, k, v, causal):
    nq, nk = q.shape[2], k.shape[2]
    qg = q.reshape(1, KVH, H // KVH, nq, D)  # group the 16 query heads by their 4 KV heads
    s = (qg * D**-0.5) @ k[:, :, None].swapaxes(-1, -2)  # scores: 16 heads x queries x keys
    if causal:
        s = mx.where(mx.tril(mx.ones((nq, nk), dtype=mx.bool_)), s, -mx.inf)
    return (mx.softmax(s, axis=-1, precise=True) @ v[:, :, None]).reshape(1, H, nq, D)


def fused(q, k, v, causal):
    return mx.fast.scaled_dot_product_attention(
        q, k, v, scale=D**-0.5, mask="causal" if causal else None)


def peak_above_inputs(fn, *args):
    mx.eval(*args[:3])
    mx.synchronize()
    mx.clear_cache()
    mx.reset_peak_memory()
    base = mx.get_active_memory()
    out = fn(*args)
    mx.eval(out)
    return (mx.get_peak_memory() - base) / GB, out


cases = [
    ("a later piece: 2048 queries, 32768 keys", 2048, 32768, False),
    ("a whole prompt: 8192 queries, 8192 keys", 8192, 8192, True),
]
for label, nq, nk, causal in cases:
    q = mx.random.normal((1, H, nq, D)).astype(mx.float16)
    k = mx.random.normal((1, KVH, nk, D)).astype(mx.float16)
    v = mx.random.normal((1, KVH, nk, D)).astype(mx.float16)
    a, out_a = peak_above_inputs(unfused, q, k, v, causal)
    b, out_b = peak_above_inputs(fused, q, k, v, causal)
    diff = mx.abs(out_a.astype(mx.float32) - out_b.astype(mx.float32)).max().item()
    print(f"{label}: unfused {a:.2f} GB, fast.scaled_dot_product_attention {b:.2f} GB "
          f"(max difference {diff:.3g})")
    del q, k, v, out_a, out_b
    gc.collect()
    mx.clear_cache()


# 2. clear_cache() frees only what is already back in MLX's cache.
def show(label):
    print(f"{label}: in use {mx.get_active_memory() / GB:.2f} GB, cache {mx.get_cache_memory() / GB:.2f} GB")


for order in ("clear, then drop", "drop, then clear"):
    models = {"m": mx.random.normal((256, 1024, 1024))}  # about 1.07 GB of "weights"
    mx.eval(models["m"])
    mx.synchronize()  # eval returns before Metal lets go of what the step used
    gone = models.pop("m")  # out of the table, but still referenced here
    if order == "clear, then drop":
        mx.clear_cache()
        del gone
    else:
        del gone
        mx.clear_cache()
    mx.synchronize()
    show(f"unload ({order})")
    mx.clear_cache()
```

在 M3 Ultra 256 GB、MLX 0.32.3 上的输出：

```
mlx 0.32.3 | Apple M3 Ultra
a later piece: 2048 queries, 32768 keys: unfused 2.18 GB, fast.scaled_dot_product_attention 2.18 GB (max difference 0)
a whole prompt: 8192 queries, 8192 keys: unfused 2.42 GB, fast.scaled_dot_product_attention 0.07 GB (max difference 0.00195)
unload (clear, then drop): in use 0.00 GB, cache 1.07 GB
unload (drop, then clear): in use 0.00 GB, cache 0.00 GB
```

- 预填充后面的一段（2048 个查询对 32,768 个 key）：MLX 的 `scaled_dot_product_attention` 和手写的一样多占 2.18 GB，结果逐位相同，说明这个形状上它没有走融合核。2.18 GB 基本就是分数矩阵（16 × 2048 × 32,768 × 2 字节 = 2.15 GB），也就是上面「读 135,671 个 token」一节里引擎碰到的情形。
- 整段一次读完（8,192 对 8,192，因果遮罩）时 MLX 走了融合核，只多占 0.07 GB；手写的要 2.42 GB。
- 卸载：先清缓冲池、再放掉引用，在用 0、缓冲池 1.07 GB，「权重」落进了缓冲池；先放掉引用再清，两项都是 0。
- 脚本里的 `mx.synchronize()` 不能省：`eval` 返回时 Metal 可能还拿着刚算完的数组，紧接着读计数会多出一块。我们第一次跑时没加，「先放掉引用再清」那一行读到在用 1.07 GB。
- 同一台机器上连跑两遍，输出相同。我们没有在 M5 起的芯片上跑过这段脚本，那里 MLX 挑内核的规则不同，第一种形状的结果可能不一样。

## 局限

- 多数设置只量了一遍；用时的差别小于 1% 时都在噪声以内。
- 分数矩阵那一项只出现在没有 NAX 的芯片（M1 到 M4）上头维 256、一次多于 8 个查询的注意力；M5 起每段 2048 个 token 的预填充本来就走融合核。
- 融合核和不融合的写法结果不逐位相同。我们的引擎还没有把「一律走融合核」设成默认，要先过答复一致性的检查。
- 每 token 的状态只量了三个模型；缓冲池、上限两节只量了 Qwen3.5-9B-4bit。
- 卸载的修法前后对比是在 M3 Ultra 上量的；M4 24 GB 上看到的是修之前的现象。进程实占晚约 2 秒才降，原因推测是 Metal 把内存还给系统是异步的，没有证实。

## 变更记录

- 2026-12-11：首发。
- 2026-12-11：加了封面和两张图。
