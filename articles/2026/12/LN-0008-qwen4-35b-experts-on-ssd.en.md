---
id: LN-0008
title: "Qwen4-35B-A3B under 6 GB: experts stay on the SSD"
subtitle: "Measured on an M6 32 GB: process peak 5.5–5.9 GB, 27.5–28.9 tokens/s decoding, prompts read at 330 tokens/s; 18.7 tokens/s decoding once the file cache is gone"
date: 2026-12-11
updated: 2026-12-11
type: 测量
category: model-engineering
confidence: 初步
topics: [Memory and caching, Engine performance, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp]
hardware: M6 32 GB
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://huggingface.co/Qwen/Qwen4-35B-A3B
  - https://github.com/ml-explore/mlx
  - https://github.com/Anemll/flash-moe
  - https://github.com/Anemll/anemll-flash-llama.cpp
  - https://github.com/ggml-org/llama.cpp/discussions/23324
supersedes: []
datasets: [luoke-bench-mail-12]
cover: ../../../assets/LN-0008/cover.svg
lang: en
summary: "The 3-bit build of Qwen4-35B-A3B is about 31 GB of weights, 14.55 GB of them experts. In our own MLX inference engine we left the experts on the SSD and kept only 48 of each layer's 256 experts in memory, reading a chosen expert from the weight file when it is not there; the embedding table and the n-gram table are also read row by row from disk, and prompts are read layer by layer so each expert is read at most once per layer. On an M6 32 GB the process's lifetime peak footprint is 5.47 GB (5.88 GB with ~5,100-token prompts), decoding runs at 28.9 tokens/s and prompts are read at 330 tokens/s, with output identical token for token to keeping every expert in memory. Decoding speed relies on the system file cache: when it is squeezed out and every miss is a real SSD read, decoding drops to 18.7 tokens/s and prompts are read at 204 tokens/s."
---

> A model engineering note from Luoke Labs: we want a 35B mixture-of-experts model to keep decoding above 20 tokens per second on a Mac that gives it only 6 GB of memory. This note records what we did, what each step bought, and what did not help.

## Conclusions

- **Under 6 GB and above 20 tokens/s, as long as the experts sit in the system file cache.** With 48 experts kept per layer, the process's lifetime peak footprint is 5.47 GB (5.88 GB with ~5,100-token prompts) and decoding runs at 28.9 tokens/s (27.5 with the long prompts). With all experts and the embedding table in memory it is 38.4 tokens/s and 17.58 GB. Both produce the same tokens, one for one.
- **Reading prompts layer by layer cut prompt-reading disk reads 5.5-fold.** In pieces of 128 positions, each piece needs about 137 distinct experts per layer, so almost every piece refills the slots, and the 12 mail prompts read 726 GB. Running each layer over the whole window (up to 2,048 positions) through the mixer first and then computing the whole window's experts together reads each expert at most once per layer: disk reads drop to 133 GB and prompt reading goes from 191 to 330 tokens/s, and from 59 to 204 with the file cache gone. The generated tokens do not change.
- **Without the file cache, decoding is 18.7 tokens/s, still short of 20.** Each generated token waits for about 80 disk reads, about 19 ms in total, while the GPU sits idle.
- **What helped was waiting less and not reading things twice.** Reading experts straight into the buffers the GPU uses, capping MLX's buffer cache, leaving the embedding table on disk, staggering the wait for expert ids by one layer and reading prompts layer by layer all paid off. Prefetching the next layer's guessed experts, smarter eviction, and warming the slots from the prompt did nothing or broke even.

---

## Data

### Final setup

48 expert slots per layer, embedding table and n-gram table on disk, prompts read layer by layer (windows of up to 2,048 positions, mixer pieces of 128), MLX buffer cache capped at 256 MB, expert-id wait staggered by one layer. "Cold" means another process holds 20 GB of memory and expert reads bypass the file cache (see Method).

![Decoding speed and process peak memory of Qwen4-35B-A3B with experts on the SSD, M6 32 GB](../../../assets/LN-0008/fig1-speed-memory-en.svg)

| Case | Decoding (tokens/s) | Mean step (ms) | Prompt reading (tokens/s) | Process lifetime peak footprint (GB) |
|---|---:|---:|---:|---:|
| Mail triage, 12 requests, idle machine | 28.9 | 34.5 | 330 | 5.47 |
| Long prompts, 3 requests, idle machine | 27.5 | 36.3 | 338 | 5.88 |
| Mail triage, 12 requests, cold | 18.7 | 53.3 | 204 | 5.47 |
| Reference: experts and embedding table all in memory, mail triage, 12 requests, prompts in pieces of 128 | 38.4 | 26.1 | 441 | 17.58 |

Cold decoding varies a lot between runs (other runs of the same setup gave 16.9 and 18.5); the slowest step took 0.6 s, which is disk-read jitter.

### What is in memory

Summed from the weight files' headers. The experts (the 14.55 GB outside the slots), the n-gram table (12.80 GB) and the embedding table (0.54 GB) stay on disk; the vision tower and the multi-token-prediction layer are not loaded for text.

| Item | Size (GB) |
|---|---:|
| Expert slots (48 per layer × 40 layers × 1344 KB) | 2.64 |
| Linear attention | 0.95 |
| Full attention | 0.23 |
| Output layer | 0.41 |
| Hyper-connections | 0.26 |
| Shared experts | 0.13 |
| Routers | 0.04 |
| MLX active (resident) | 4.69 |
| MLX active peak (mail triage / long prompts) | 5.08 / 5.47 |
| Process lifetime peak footprint (mail triage / long prompts) | 5.47 / 5.88 |

Between the resident and the peak figure are intermediate results and conversation state, which grow with the prompt. The process footprint is about 0.4 GB above MLX's peak; that is everything outside MLX.

### What each step bought

Each row's before and after were run once each under the same conditions.

| Change | Conditions | Measured | Before | After |
|---|---|---|---:|---:|
| Read a missed expert straight into its slot's buffer instead of an MLX indexed update | debug build | slot writes per token (ms) | 34.34 | 0 |
| Cap MLX's buffer cache at 256 MB | long prompts, 3 requests, 40 per layer, pieces of 512 | footprint while reading prompts (sampled per piece, GB) | 11.64 | 6.07 |
| Group prompt positions by expert | mail triage, 12 requests, 40 per layer, pieces of 128 | prompt reading (tokens/s) | 143 | 194 |
| Leave the embedding table on disk | mail triage, 12 requests, 40 per layer, pieces of 128 | process lifetime peak footprint (GB) | 5.58 | 5.04 |
| Stagger the expert-id wait by one layer | mail triage, 12 requests, 48 per layer, idle machine | decoding step (ms) | 36.7 | 34.6 |
| Stagger the expert-id wait by one layer | mail triage, 12 requests, 48 per layer, cold | decoding step (ms) | 57.3 | 54.2 |
| Prefetch 8 guessed experts of the next layer (dropped) | mail triage, 12 requests, 40 per layer, pieces of 512, idle machine | decoding step (ms) | 37.3 | 38.4 |
| Prefetch 8 guessed experts of the next layer (dropped) | mail triage, 12 requests, 40 per layer, pieces of 512, cold | decoding step (ms) | 60.1 | 58.6 |
| Read prompts layer by layer, windows of 2048 | mail triage, 12 requests, 48 per layer, idle machine | prompt reading (tokens/s) | 191 | 330 |
| Read prompts layer by layer, windows of 2048 | mail triage, 12 requests, 48 per layer, cold | prompt reading (tokens/s) | 59 | 204 |

- The 0.54 GB saved by the embedding table went into 8 more slots per layer (40 → 48).
- Prefetching halved the reads that had to be waited for (93.3 → 49.2 per token), but guessing costs about 1.8 ms, the background reads compete with the forward pass for CPU, and when cold they also compete with the waited-for reads for the SSD; that ate the savings.

### The cost of waiting for the GPU at every layer

The slot path is slower than keeping every expert in memory mainly because each layer has to bring the chosen expert ids back to the CPU, not because of disk reads.

| Variant (mail triage, 12 requests, pieces of 128) | Decoding step (ms) |
|---|---:|
| All experts in memory | 26.1 |
| All experts in memory, but each layer reads its chosen ids back to the CPU | 30.9 |
| 256 slots per layer (everything fits, almost no disk reads) | 31.4 |

Each wait costs about 0.12 ms, about 4.8 ms over 40 layers. Staggering by one layer lets graph building overlap GPU work again and wins back about 2.1 ms; the remaining ~2.5 ms is the round trip between GPU and CPU.

### Reading prompts layer by layer

In pieces of 128 positions, each piece goes through all 40 layers before the next one starts, so the same expert is swapped in and out many times within one prompt. Layer by layer, each layer first runs the whole window through the mixer piece by piece, then computes the whole window's chosen experts together, and only then moves to the next layer, so each expert is read at most once per layer. 48 slots per layer, everything else as in the final setup; "pieces of 128" is the old way.

| Way | Case | Prompt reading (tokens/s) | Disk reads (GB) | Time reading files (s) | Process lifetime peak footprint (GB) |
|---|---|---:|---:|---:|---:|
| Pieces of 128 | Mail triage, 12 requests, idle machine | 191 | 726 | 19.2 | 5.50 |
| Layer by layer, windows of 2048 | Mail triage, 12 requests, idle machine | 330 | 133 | 3.3 | 5.47 |
| Pieces of 128 | Mail triage, 12 requests, cold | 59 | 726 | 142.0 | 5.50 |
| Layer by layer, windows of 2048 | Mail triage, 12 requests, cold | 204 | 133 | 19.7 | 5.47 |
| Pieces of 128 | Long prompts, 3 requests, idle machine | 184 | 916 | 23.1 | 5.67 |
| Layer by layer, windows of 2048 | Long prompts, 3 requests, idle machine | 338 | 112 | 2.8 | 5.88 |
| Layer by layer, windows of 4096 | Long prompts, 3 requests, idle machine | 350 | 68 | 1.7 | 6.02 |

- The generated tokens are identical to pieces of 128: 2,324 for mail triage and 768 for the long prompts, with the same checksums, and two runs of the same code agree too.
- Cold, reading 133 GB took 19.7 s, about 6.8 GB/s, which is the SSD's bandwidth; about a third of the 60.9 s spent reading prompts is waiting for the disk.
- Windows of 4096 are a little faster and read less, but the long prompts then peak at 6.02 GB, over 6 GB, so we use 2048.
- Misses per decoded token went from 78.2 to 80.2: after reading a prompt in pieces, the slots hold the experts the last piece used; after reading it layer by layer, they hold the last batches of the window in expert-id order, which overlap less with what decoding needs next.
- Two wrong turns on the way. At first the experts' outputs were accumulated per position with atomic adds (float32); when two experts of the same position landed in the same batch the order of the adds varied, and two runs of the same code generated different tokens. Writing each output to its own cell and then weighting and summing them as before made the tokens identical. At first, too, a layer's dozen-plus pieces were all handed to the GPU at once, and each piece's intermediate results were only freed once the whole lot had finished; the long prompts peaked at 6.43 GB. Allowing at most two pieces in flight brought that to 5.88 GB.

### Disk reads

One expert is 1344 KB.

![Time spent reading experts in a decoding step, and how much prompt reading and decoding read over 12 requests](../../../assets/LN-0008/fig2-step-and-reads-en.svg)

| Case | Experts read per token | MB read per token | Per second (GB) | Read time per step (ms) |
|---|---:|---:|---:|---:|
| Decoding, idle machine (from the file cache) | 80.2 | 110 | 3.2 | 3.44 |
| Decoding, cold (from the SSD) | 80.2 | 110 | 2.1 | 18.69 |

With prompts read in pieces of 128, the 12 mail-triage requests read about 1 TB in total: 726 GB while reading prompts and about 256 GB while decoding. Reading prompts layer by layer brings the prompt part to 133 GB, about 390 GB in total.

### Reading one expert cold from the SSD

The M6's internal SSD, measured separately: random offsets, three blocks per expert (gate, up and down are not adjacent in the file), bypassing the file cache.

| How | Per expert (ms) | Total (GB/s) |
|---|---:|---:|
| One thread, one after another | 0.49 | 2.8 |
| 3 threads | 0.21 | 6.7 |
| 8 or 16 threads | 0.20 | 7.0 |
| Already in the file cache | 0.03 | — |

All numbers are in [`data/LN-0008/results.csv`](../../../data/LN-0008/results.csv).

## Method

### Setup

- **Machine**: M6 32 GB, macOS 27.0.1, internal SSD. Nothing else was being tested on it.
- **Model**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp) at commit `ef6dc3d`, text only. 40 layers, 256 experts per layer, 8 chosen; one expert is 1344 KB (gate, up and down weights 384 KB each, scales and biases 32 KB each).
- **Engine**: our own Swift inference engine built on [MLX](https://github.com/ml-explore/mlx), an experimental branch, release build. We ran the engine's end-to-end test, not the HTTP server, with no concurrency.
- **Requests**: 12 mail-triage requests from luoke-bench, with fictional mail, sent one after another and decoded greedily until the end token or 256 tokens; 12,458 prompt tokens in total (about 1,040 each), about 2,324 generated. 3 long requests: 16, 32 and 48 synthetic mails joined into one briefing request, 15,393 prompt tokens in total, 256 generated each.
- **Cold**: another process maps 20 GB with `mmap`, writes every page, then touches them again every 5 seconds, pushing the system file cache out; expert reads also set `F_NOCACHE`. `F_NOCACHE` alone is not cold: pages already in the cache are still used.
- **Memory**: we report the process's lifetime peak footprint (`ri_lifetime_max_phys_footprint` from `proc_pid_rusage`), loading included. Sampling after each piece misses peaks inside a piece. The system file cache is not counted.
- **Bit-exactness**: every run prints a checksum of the generated tokens. Slots versus all experts in memory, staggered versus not, and prompts read layer by layer versus in pieces of 128 give the same checksum. When a whole prompt is read in one go the two sides split it differently and hit different kernels, so ties between the 8th and 9th routed expert can go either way; for those checks we read prompts 4 positions at a time so both sides use the same kernels.
- **Runs**: one per configuration.

### How it works

1. **Expert slots**: each layer has C slots, a set of MLX arrays (one per tensor) whose expert dimension is C. When a chosen expert is not in a slot, `pread` reads it from the weight file straight into the slot array's memory (unified memory, so the CPU can get the address of MLX's buffer), replacing the least recently used one. Before reading we must be sure no unfinished graph still reads that slot, so each layer first evaluates its chosen ids. No mmap: [flash-moe](https://github.com/Anemll/flash-moe) reports mmapped experts being 5 times slower.
2. **Group prompt positions by expert**: when a piece needs more experts than there are slots, sort the (position, expert) pairs by expert and run them in batches of at most C experts, several batches per layer.
3. **Cap MLX's buffer cache**: with long prompts the process held almost 6 GB more than MLX had in use; that was MLX's reusable buffer cache. A 256 MB cap removes it without slowing anything down.
4. **Embedding table on disk**: this model's output layer is separate from its embedding table, so each forward pass only reads the embedding rows of its input tokens. The n-gram table was already read this way.
5. **Stagger by one layer**: the lookup from expert id to slot runs on the GPU, from a table of 256 int32 per layer that the CPU writes directly. Each layer's graph is built and submitted first; only after layer l's ids are back, its misses are read and its table is updated does the GPU run layer l's experts, while the CPU is already building the next layer.
6. **Prefetching (tried, dropped)**: when layer l's ids come back, also fetch the "top k guessed for layer l+1" and read them into layer l+1's slots on a background thread. Guessers and eviction policies were first simulated offline on the recorded real choices (with 40 slots, 92.0 simulated misses vs 93.3 measured in the engine), then built into the engine and measured.
7. **How much prompt reading reads**: the engine counts the experts missed while reading prompts. Before that we had estimated it by replaying the recorded choices with "pieces of 128 positions, grouped by expert, least recently used out": 733 GB, against 726 GB measured by the engine.
8. **Reading prompts layer by layer**: one forward pass takes a window of at most 2,048 positions. Each layer first runs the window through the mixer in pieces of 128 positions (each piece continuing from the previous one's state), then sorts the window's chosen (position, expert) pairs by expert and computes them in batches of at most C experts, reading each expert at most once for this layer, before moving on to the next layer. The router, the shared expert and the mixer still run on pieces of 128, with the same matrix shapes as before; the experts' outputs go into cells of a [positions × 8, hidden] array and are then weighted by the router and summed over the 8, so the result is bit-identical. The streams are kept per piece rather than joined into one window-sized array, at most two pieces of a layer are queued on the GPU, and only the last position's logits are produced. [anemll-flash-llama.cpp](https://github.com/Anemll/anemll-flash-llama.cpp) calls the same idea layer-major dedup.

## Reproduce

This part of the engine is still experimental code and is not public; the previous section describes it in full. In mlx-swift, `asData(access: .noCopy)` gives the buffer address of an evaluated array, and `pread` can write into it directly, provided no unfinished graph is still reading that buffer.

What you can check yourself:

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --revision ef6dc3d4873ef511aa6303ee7975250b15664bff --local-dir model
```

Weights by category (reads only the safetensors headers):

```python
import json, struct, glob, re, collections
tot = collections.Counter()
for f in sorted(glob.glob("model/model-*.safetensors")):
    with open(f, "rb") as fh:
        n = struct.unpack("<Q", fh.read(8))[0]
        h = json.loads(fh.read(n))
    for k, v in h.items():
        if k == "__metadata__":
            continue
        size = v["data_offsets"][1] - v["data_offsets"][0]
        k2 = re.sub(r"\.layers\.\d+\.", ".layers.N.", k)
        k2 = re.sub(r"\.(weight|scales|biases)$", "", k2)
        if "switch_mlp" in k2: cat = "experts"
        elif "ngram_embedding" in k2: cat = "ngram-table"
        elif "mtp" in k2: cat = "mtp"
        elif "embed_tokens" in k2: cat = "embed_tokens"
        elif "lm_head" in k2: cat = "lm_head"
        elif ".layers.N." in k2:
            cat = "layer: " + ".".join(k2.split(".layers.N.")[1].split(".")[:2])
        else: cat = "other"
        tot[cat] += size
for c, s in sorted(tot.items(), key=lambda x: -x[1]):
    if s > 5e6: print(f"{s/1e6:10.1f} MB  {c}")
```

Reading one expert cold from the SSD (use a large file nobody has touched for days; each offset is read once):

```python
import os, sys, time, fcntl, random, statistics
from concurrent.futures import ThreadPoolExecutor
path, CH, A = sys.argv[1], 460 * 1024, 16384      # one expert = three ~460 KB blocks
size = os.path.getsize(path)
offs = [s * A for s in random.sample(range((size - CH) // A), 3 * 2400)]
trios = [offs[i:i + 3] for i in range(0, len(offs), 3)]
fd = os.open(path, os.O_RDONLY)
fcntl.fcntl(fd, 48, 1)                              # F_NOCACHE: bypass the file cache
def read_expert(trio):
    t = time.perf_counter()
    for o in trio: os.pread(fd, CH, o)
    return (time.perf_counter() - t) * 1000
ts = [read_expert(t) for t in trios[:300]]
print("1 thread: %.3f ms per expert" % statistics.median(ts))
pos = 300
for th in (3, 8, 16):
    flat = [o for t in trios[pos:pos + 600] for o in t]; pos += 600
    t0 = time.perf_counter()
    with ThreadPoolExecutor(th) as ex: list(ex.map(lambda o: os.pread(fd, CH, o), flat))
    dt = time.perf_counter() - t0
    print("%d threads: %.3f ms per expert, %.1f GB/s" % (th, dt / 600 * 1000, len(flat) * CH / 1e9 / dt))
```

Making it cold: run this in another process to hold memory (20 GB here), keep it running, and stop it when done.

```python
import sys, time, mmap
n = int(float(sys.argv[1]) * (1 << 30)); m = mmap.mmap(-1, n)
def touch(v):
    for i in range(0, n, 16384): m[i] = v
touch(1); print("held", flush=True)
v = 2
while True:
    time.sleep(5); touch(v); v = v % 250 + 1
```

## Limitations

- **One machine, one run per configuration**: M6 32 GB. Other chips have different SSDs, GPUs and memory bandwidth; not measured.
- **Not measured on a 16 GB machine**: "cold" was approximated on a 32 GB machine by holding 20 GB. A real small-memory machine also runs other programs, so how many experts fit in its file cache is uncertain; it will most likely land between cold and idle.
- **Not measured through the server**: no HTTP, no concurrency, no queuing of the next step.
- **The layer-by-layer window is set by the 6 GB budget**: with windows of 2048 the long prompts peak at 5.88 GB; with less memory the window has to shrink and more is read.
- **Not measured**: CPU and GPU utilisation, power and temperature, load time, quality scores. Keeping experts on disk does not change the output by a single bit, so scores equal those of the same engine with all experts in memory, but we have not scored this model in this engine.
- **Disk**: all ~31 GB of weights must be on disk. Decoding reads about 110 MB per token.

## Changelog

- 2026-12-11: First published.
- 2026-12-11: Added reading prompts layer by layer (conclusions, final setup, a new section, disk reads, method, limitations); the final setup now uses the layer-by-layer numbers.
