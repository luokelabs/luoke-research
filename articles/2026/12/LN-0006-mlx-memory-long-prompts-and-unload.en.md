---
id: LN-0006
title: "Where the memory goes when a Mac runs a local model on MLX"
subtitle: "Qwen3.5-9B: a 135K-token prompt peaks at 24.4 GB, 15.6 GB with fused attention; an uncleared cache costs 2.1–16.5 GB; unload by dropping the last reference"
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
lang: en
summary: "Our local inference engine is built on MLX. Three places its memory went: reading a 135K-token prompt, the attention score matrix took about 8.9 GB (with the fused kernel for all attention the peak falls from 24.4 to 15.6 GB in the same time); MLX keeps freed buffers in its own cache, and reading a prompt piece by piece without clearing it costs 2.1–16.5 GB more; and unloading a model by clearing the cache before dropping the last reference leaves 4.8 GB of weights in that cache."
---

> A research release from Luoke Labs: our local inference engine is built on MLX (mlx-swift), and this note sets out where three of its memory costs on Apple-silicon Macs come from and how we cut them. The numbers are measurements of the engine; at the end is a short script that uses only public MLX for Python and random data, so you can see two of the effects on your own Mac.

## Conclusions

- **When reading a long prompt, most of the peak can be the attention score matrix.** On chips whose GPU has no neural accelerators (NAX in MLX, from M5 on), this version of MLX runs attention with head dimension 256 and more than 8 queries through its fused kernel only for the first piece of a prefill; every later piece computes the whole score matrix first. Reading 135,671 tokens with Qwen3.5-9B-4bit on an M3 Ultra 256 GB, the process peaked at **24.44 GB**; with all attention sent to the fused kernel it peaked at **15.58 GB**, in **208.50 against 209.73 seconds**.
- **MLX keeps freed buffers in its own cache and does not give them back to the system by itself.** Reading a prompt piece by piece, the cache has to be cleared after each piece: reading 16,211 tokens on an M6 32 GB without clearing raised the process peak by **2.1 GB** (2048-token pieces) to **16.5 GB** (512-token pieces). Capping the cache at 256 MB or 1 GB took about another **1.0 GB** off the peak for a 32,318-token prompt on the M3 Ultra, at the same speed.
- **`clear_cache` only frees blocks that are already back in the cache.** Unloading a model by clearing the cache first and dropping the last reference to the weights afterwards puts the weights into the cache after it was cleared: at the unload reply MLX had 0 in use and **4.80 GB** cached, and the process stayed at about 4.85 GB. Dropping the last reference first and clearing afterwards gave 0 and 0 at the reply, and the process was down to **0.05–0.07 GB** 2 seconds later.

---

## Data

Every number in the tables is in [data/LN-0006/memory.csv](../../../data/LN-0006/memory.csv).

![State of one sequence against context for Qwen3.5-0.8B, Qwen3.5-9B and gemma-4-26B, and memory for the two attention paths when reading 135,671 tokens](../../../assets/LN-0006/fig1-state-and-scores-en.svg)

### How large one token's state is

M3 Ultra 256 GB, the engine's `profile --context N`: memory held by one sequence's state (the attention cache plus the fixed parts of linear-attention and sliding-window layers) after N tokens of context.

| Context (tokens) | Qwen3.5-0.8B (MB) | Qwen3.5-9B (MB) | gemma-4-26B (MB) |
|---|---|---|---|
| 1,024 | 35 | 94 | 236 |
| 8,192 | 123 | 328 | 383 |
| 32,768 | 425 | 1,134 | 886 |
| 65,536 | 828 | 2,207 | 1,557 |
| Per extra token (KB) | 12.3 | 32.8 | 20.5 |

- Only 8 of Qwen3.5-9B's 32 layers are ordinary attention; the other 24 are linear attention with a state of fixed size, so each token takes only 32 KB (8 layers × key and value × 4 KV heads × 256 dimensions × 2 bytes = 32,768 bytes). gemma-4-26B's sliding-window layers hold a further fixed 236 MB or so.
- That is the state itself. Reading a prompt adds two temporary costs that are much larger; see the next two sections.

### Reading 135,671 tokens: the attention score matrix

M3 Ultra 256 GB (no NAX), Qwen3.5-9B-4bit, 2048-token pieces, one run each:

| Attention | Time (s) | MLX peak (GB) | Highest in use plus cache (GB) | Process peak (GB) |
|---|---|---|---|---|
| MLX's own choice (unfused after the first piece) | 209.73 | 19.85 | 23.97 | 24.44 |
| Fused kernel for all | 208.50 | 10.97 | 15.09 | 15.58 |

- The difference is **8.86 GB**. With 2048 queries a piece, 16 heads and half precision, each extra token of context adds 64 KB of scores, 67.6 KB with the causal mask (16 × 2048 × 2 + 2048 = 67,584 bytes); at 135K tokens that is about 9 GB, which matches the measurement.
- The fused kernel is not slower: 0.6% faster over the whole prompt (one run, within noise). On an M6 32 GB told to pick kernels as an M4 would, to stand in for a chip without NAX, the fused kernel was 0.8% slower on 16,384 tokens and the process peak fell from 8.28 to 7.16 GB.
- For reference, a separate measurement of oMLX reading a prompt of the same length came to about 16.17 GB; with the fused kernel our engine is about level with it.
- On chips with NAX (M5 on), 2048-token pieces already go to the fused kernel, and this cost does not appear.

### Reading a prompt piece by piece: clearing the cache after each piece or not

![Process peak when reading a prompt piece by piece with and without clearing the cache, and process footprint after the two unload orders](../../../assets/LN-0006/fig2-cache-and-unload-en.svg)

M6 32 GB, Qwen3.5-9B-4bit, 16,211 tokens in and 64 out, temperature 0, one process and one run per setting:

| Tokens a piece | Cache cleared after each piece | Process peak (GB) |
|---|---|---|
| 2,048 | yes | 8.41 |
| 2,048 | no | 10.53 |
| 512 | yes | 7.34 |
| 512 | no | 23.88 |

- What builds up in the cache is mostly old cache buffers: with every piece, the key and value buffers of the 8 attention layers grow, the engine joins the old buffer and a newly reserved stretch into a new block, and the old one goes back to MLX's cache. Every later request is larger, so it is never reused and only returns to the system when the cache is cleared. The shorter the pieces and the more of them, the more piles up.
- All four settings gave the same answer word for word. Other work on the machine affected the times of these runs, so only memory is compared.

### Capping the cache

M3 Ultra 256 GB, Qwen3.5-9B-4bit, 32,318 tokens in and 64 out, one run per setting:

| Cache limit (MB) | Prompt reading (tokens/s) | Process peak (GB) |
|---|---|---|
| none | 1,079 | 11.55 |
| 256 | 1,081 | 10.54 |
| 1,024 | 1,081 | 10.61 |
| 4,096 | 1,077 | 11.55 |

- The limit only trims what the cache holds above it; MLX's own peak in use did not change (9.69 GB in every run), and every answer matched the uncapped one word for word. 4,096 MB is more than this request ever cached, so it behaves as no limit.

### Memory not given back after an unload

M3 Ultra 256 GB, Qwen3.5-9B-4bit: load, answer one request, unload, three times; read MLX's memory in use (active), its cache, and the process footprint:

| Unload order | In use at the reply (GB) | Cache at the reply (GB) | Process 2 s and 30 s later (GB) |
|---|---|---|---|
| Clear the cache, then drop the last reference | 0 | 4.80 | 4.85 |
| Drop the last reference, then clear the cache | 0 | 0 | 0.05–0.07 |

- We first saw this on an M4 24 GB: after an idle unload the process stayed at 5.35–5.51 GB, 5.2 GB of it GPU buffers, and gave none back even when system memory pressure reached warning with 0.1 GB free.
- The cause: the unload code took the model out of its table and cleared the cache right away, while a local variable still held the model. Only when the function returned and the variable went away did MLX take back the weight buffers, into its cache, and nothing cleared it after that. Checking memory in use alone does not catch this; the cache and the process footprint have to be checked too.
- The fix: the unloading thread keeps the model it took out, waits until every other thread has let go, then drops the last reference itself, clears the cache, and only then replies; while it waits, requests for other models are not held up.
- The process footprint falls about 2 seconds after MLX's own figures: about 4 GB at the moment of the reply, 0.05–0.07 GB 2 seconds later. To measure the process right after an unload, wait a moment or read MLX's own figures.

## Method

- **Engine**: our inference engine built on mlx-swift (versions from 2026-12-02 to 12-09). `profile --context N` measures the state; `profile --prefill N` reads a prompt piece by piece the way the server does and records each piece's MLX peak, memory in use, cache and process footprint; `generate` runs a whole read and answer. The switches compared (fused kernel for all attention, not clearing the cache, a cache limit) were added for measuring; the engine's default behaviour did not change.
- **Models**: `mlx-community/Qwen3.5-9B-4bit`; the per-token state was also measured for Qwen3.5-0.8B-Base-4bit and gemma-4-26b-a4b-it-8bit.
- **Prompts**: long texts made of a few thousand inspection log entries (16,211, 32,318 and 135,671 tokens), temperature 0.
- **Without NAX**: measured directly on the M3 Ultra 256 GB; simulated on the M6 32 GB by setting `MLX_METAL_GPU_ARCH` so MLX picks kernels as on an M4.
- **Unload**: at each unload reply we read the server's status (MLX's `active_bytes` and `cache_bytes`), then the process footprint 2 and 30 seconds later; measured before and after the change.
- **Runs**: most settings were run once. The memory figures point the same way on both machines; times are compared only within one session.

## Reproduce

Our engine is not public yet. The script below uses only public MLX for Python and random data to show two of the effects on your own Mac. First, how much memory computing the whole score matrix takes, and whether MLX's own `scaled_dot_product_attention` avoids it, for two shapes: a later piece of a prefill (2048 queries against 32,768 keys) and a whole prompt read at once (8,192 against 8,192, causal). Second, what `clear_cache()` cannot free while a reference is still held. Save the second code block below as `mlx_memory_demo.py`, then:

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

Output on an M3 Ultra 256 GB with MLX 0.32.3:

```
mlx 0.32.3 | Apple M3 Ultra
a later piece: 2048 queries, 32768 keys: unfused 2.18 GB, fast.scaled_dot_product_attention 2.18 GB (max difference 0)
a whole prompt: 8192 queries, 8192 keys: unfused 2.42 GB, fast.scaled_dot_product_attention 0.07 GB (max difference 0.00195)
unload (clear, then drop): in use 0.00 GB, cache 1.07 GB
unload (drop, then clear): in use 0.00 GB, cache 0.00 GB
```

- A later piece of a prefill (2048 queries against 32,768 keys): MLX's `scaled_dot_product_attention` takes the same 2.18 GB as the hand-written version and gives bit-identical results, so for this shape it does not use the fused kernel. The 2.18 GB is essentially the score matrix (16 × 2048 × 32,768 × 2 bytes = 2.15 GB), which is the case the engine ran into in "Reading 135,671 tokens" above.
- A whole prompt at once (8,192 against 8,192, causal): MLX uses the fused kernel and needs only 0.07 GB more; the hand-written version needs 2.42 GB.
- Unload: clearing the cache before dropping the reference leaves 0 in use and 1.07 GB cached, the "weights" having landed in the cache; dropping the reference before clearing leaves 0 and 0.
- The `mx.synchronize()` calls matter: when `eval` returns, Metal may still hold the arrays the step just computed, and reading the counters straight away shows an extra block. In our first run, without them, the "drop, then clear" line read 1.07 GB in use.
- Two runs on the same machine gave the same output. We have not run the script on M5 or later chips, where MLX picks kernels by different rules, so the first shape may come out differently there.

## Limitations

- Most settings were measured once; time differences under 1% are within noise.
- The score-matrix cost appears only on chips without NAX (M1 to M4), for attention with head dimension 256 and more than 8 queries; from M5 on, 2048-token prefill pieces already go to the fused kernel.
- The fused and unfused paths do not give bit-identical results. Our engine has not made "fused kernel for all" its default; it has to pass our answer-consistency checks first.
- The per-token state was measured for three models only; the cache and cache-limit sections cover Qwen3.5-9B-4bit only.
- The before-and-after comparison of the unload fix was measured on the M3 Ultra; on the M4 24 GB we saw the problem before the fix. That the process footprint falls about 2 seconds late is presumably because Metal returns memory to the system asynchronously; we have not confirmed it.

## Changelog

- 2026-12-11: First published.
- 2026-12-11: Added a cover and two figures.
