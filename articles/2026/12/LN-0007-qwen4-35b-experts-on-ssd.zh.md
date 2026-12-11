---
id: LN-0007
title: "Qwen4-35B-A3B 进程峰值不到 6 GB：专家留在 SSD 上"
subtitle: "M6 32 GB 实测：进程峰值 5.5–5.7 GB，出字 26.8–28.9 token/秒；文件缓存被挤掉时 18.5，读提示词是短板"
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
  - https://github.com/ggml-org/llama.cpp/discussions/23324
supersedes: []
datasets: [luoke-bench-mail-12]
cover: ../../../assets/LN-0007/cover.svg
lang: zh
summary: "Qwen4-35B-A3B 的 3 位量化版权重约 31 GB，其中专家 14.55 GB。我们在自己的 MLX 推理引擎里把专家留在 SSD 上、每层 256 个专家只在内存里留 48 个，挑中了不在的再从权重文件读进来；嵌入表、n-gram 表也按行从硬盘读。在 M6 32 GB 上，进程一生的最高实占 5.53 GB（约 5100 token 的长提示词 5.69 GB），出字 28.9 token/秒，生成的 token 和专家全在内存里时逐个相同。专家靠系统的文件缓存才这么快：文件缓存被挤掉、每次都真读 SSD 时出字降到 18.5 token/秒，读提示词只有 72 token/秒。"
---

> 这是螺壳实验室的模型改造记录：我们想让 35B 的专家混合模型在只给它 6 GB 内存的 Mac 上，出字还能保持每秒 20 个 token 以上。这里记下用到的办法、每一步的效果，以及没起作用的那些。

## 结论

- **6 GB 以内、出字 20 token/秒以上，前提是专家在系统的文件缓存里。** 每层只留 48 个专家，进程一生的最高实占 5.53 GB（约 5100 token 的长提示词 5.69 GB），出字 28.9 token/秒（长提示词 26.8）。专家和嵌入表都在内存里时是 38.4 token/秒、17.58 GB。两者生成的 token 逐个相同。
- **文件缓存被挤掉时出字 18.5 token/秒，读提示词 72 token/秒。** 生成时每个 token 要等约 78 次读盘，合计约 20 毫秒，这段时间 GPU 闲着。读提示词时，一段 128 个位置每层要用约 137 个不同的专家，几乎每段都要把槽位换满，读的量是生成时的 3 倍（推算）。
- **起作用的是少等，不是少读。** 直接把专家读进 GPU 用的缓冲、给 MLX 的缓冲设上限、嵌入表留在硬盘上、错开一层等专家编号，这几步都有效。提前猜下一层的专家去读、换出办法、按提示词预热都没用，或者只是打平。

---

## 数据

### 最后的设置

每层 48 个专家槽位，嵌入表和 n-gram 表留在硬盘上，提示词一段 128 个位置，MLX 缓冲上限 256 MB，生成时错开一层。「冷读」是另一个进程占住 20 GB 内存、读专家不经过文件缓存（见「怎么测的」）。

![M6 32 GB 上 Qwen4-35B-A3B 专家留在 SSD 时的生成速度和进程峰值内存](../../../assets/LN-0007/fig1-speed-memory.svg)

| 情况 | 生成（token/秒） | 一步平均（毫秒） | 读提示词（token/秒） | 进程一生的最高实占（GB） |
|---|---:|---:|---:|---:|
| 邮件分拣 12 条，机器空着 | 28.9 | 34.6 | 207 | 5.53 |
| 长提示词 3 条，机器空着 | 26.8 | 37.3 | 186 | 5.69 |
| 邮件分拣 12 条，冷读 | 18.5 | 54.2 | 72 | 5.51 |
| 对照：专家和嵌入表都在内存里，邮件分拣 12 条 | 38.4 | 26.1 | 441 | 17.58 |

### 内存里放了什么

按权重文件的头加总。专家（槽位以外的 14.55 GB）、n-gram 表（12.80 GB）、嵌入表（0.54 GB）留在硬盘上，视觉部分和多 token 预测层只跑文字时不加载。

| 项 | 大小（GB） |
|---|---:|
| 专家槽位（每层 48 个 × 40 层 × 1344 KB） | 2.64 |
| 线性注意力 | 0.95 |
| 全注意力 | 0.23 |
| 输出层 | 0.41 |
| 超连接（hyper-connections） | 0.26 |
| 共享专家 | 0.13 |
| 路由 | 0.04 |
| MLX 在用（常驻） | 4.69 |
| MLX 在用的最高值（邮件分拣 / 长提示词） | 5.04 / 5.25 |
| 进程一生的最高实占（邮件分拣 / 长提示词） | 5.53 / 5.69 |

常驻到最高值之间是中间结果和对话的状态，提示词越长越多。进程实占比 MLX 的最高值多约 0.5 GB，是 MLX 以外的部分。

### 每一步的效果

每一行的改前、改后是在同样的条件下各跑一遍。

| 改动 | 条件 | 量的是 | 改前 | 改后 |
|---|---|---|---:|---:|
| 没命中的专家直接读进槽位的缓冲，不用 MLX 按下标写 | 调试编译 | 每个 token 写槽位（毫秒） | 34.34 | 0 |
| MLX 缓冲上限 256 MB | 长提示词 3 条，每层 40 个，一段 512 | 读提示词时的实占（每段取样，GB） | 11.64 | 6.07 |
| 读提示词时按专家分组 | 邮件分拣 12 条，每层 40 个，一段 128 | 读提示词（token/秒） | 143 | 194 |
| 嵌入表留在硬盘上 | 邮件分拣 12 条，每层 40 个，一段 128 | 进程一生的最高实占（GB） | 5.58 | 5.04 |
| 错开一层等专家编号 | 邮件分拣 12 条，每层 48 个，机器空着 | 生成一步（毫秒） | 36.7 | 34.6 |
| 错开一层等专家编号 | 邮件分拣 12 条，每层 48 个，冷读 | 生成一步（毫秒） | 57.3 | 54.2 |
| 提前读下一层猜的 8 个专家（没采用） | 邮件分拣 12 条，每层 40 个，一段 512，机器空着 | 生成一步（毫秒） | 37.3 | 38.4 |
| 提前读下一层猜的 8 个专家（没采用） | 邮件分拣 12 条，每层 40 个，一段 512，冷读 | 生成一步（毫秒） | 60.1 | 58.6 |

- 嵌入表省下的 0.54 GB 换成了每层多留 8 个槽位（40 → 48）。
- 提前读：要等的读少了一半（每个 token 93.3 → 49.2 次），但猜本身约 1.8 毫秒，后台读还和前向抢 CPU，冷读时又和要等的读抢 SSD，省下的时间都被吃掉了。

### 每层等一次 GPU 的代价

槽位这条路比专家全在内存里慢，主要不是读盘，而是每层都要把挑中的专家编号取回 CPU。

| 写法（邮件分拣 12 条，一段 128） | 生成一步（毫秒） |
|---|---:|
| 专家全在内存里 | 26.1 |
| 专家全在内存里，但每层把挑中的编号取回 CPU | 30.9 |
| 每层 256 个槽位（全放得下，几乎不读盘） | 31.4 |

每层等一次约 0.12 毫秒，40 层合计约 4.8 毫秒。错开一层以后，搭图和 GPU 计算重新叠了起来，省回约 2.1 毫秒；剩下的约 2.5 毫秒是 GPU 和 CPU 之间的来回。

### 读盘

一个专家 1344 KB。

![生成一步里读专家的时间，和 12 条请求读提示词、生成各读了多少](../../../assets/LN-0007/fig2-step-and-reads.svg)

| 情况 | 每个 token 读的专家 | 每个 token 读的量（MB） | 每秒（GB） | 一步里读的时间（毫秒） |
|---|---:|---:|---:|---:|
| 生成，机器空着（从文件缓存） | 78.2 | 108 | 3.1 | 3.47 |
| 生成，冷读（从 SSD） | 78.2 | 108 | 2.0 | 19.92 |
| 读提示词，机器空着（推算） | — | 59 | 12 | — |
| 读提示词，冷读（推算） | — | 59 | 4.2 | — |

12 条邮件分拣合计读了约 1 TB：读提示词约 733 GB（推算），生成约 250 GB。

### SSD 冷读一个专家

M6 的内置 SSD，单独量的：随机偏移，每个专家读三块（gate、up、down 在文件里不挨着），不经过文件缓存。

| 读法 | 每个专家（毫秒） | 合计（GB/秒） |
|---|---:|---:|
| 一个线程，一个接一个 | 0.49 | 2.8 |
| 3 个线程 | 0.21 | 6.7 |
| 8 或 16 个线程 | 0.20 | 7.0 |
| 已经在文件缓存里 | 0.03 | — |

全部数字在 [`data/LN-0007/results.csv`](../../../data/LN-0007/results.csv)。

## 怎么测的

### 条件

- **机器**：M6 32 GB，macOS 27.0.1，内置 SSD。测的时候机器上没有别的测试。
- **模型**：[`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp)，提交 `ef6dc3d`，只跑文字。40 层，每层 256 个专家，选 8 个；一个专家 1344 KB（gate、up、down 三块权重各 384 KB，scales、biases 各 32 KB）。
- **引擎**：我们自己基于 [MLX](https://github.com/ml-explore/mlx) 的 Swift 推理引擎，试验分支，release 编译。跑的是引擎里的端到端测试，不经过 HTTP 服务，没有并发。
- **请求**：邮件分拣 12 条，取自 luoke-bench，邮件是虚构的。一条接一条，贪心生成到结束符或 256 个 token，提示词共 12,458 个 token（一条约 1040），生成约 2324 个。长提示词 3 条：16、32、48 封合成邮件拼在一起写简报，提示词共 15,393 个 token，每条生成 256 个。
- **冷读**：另一个进程 `mmap` 20 GB，每页写一遍，之后每 5 秒再碰一遍，把系统的文件缓存挤掉；读专家时再设 `F_NOCACHE`。只设 `F_NOCACHE` 不算冷读，已经在缓存里的页照样会用。
- **内存**：报进程一生的最高实占（`proc_pid_rusage` 的 `ri_lifetime_max_phys_footprint`），含加载。每段算完再取样会漏掉段里的峰值。系统的文件缓存不算在内。
- **逐位核对**：每次跑都打印生成的 token 的校验数。槽位和专家全在内存里两种写法、错开一层和原来的写法，校验数都相同。提示词整条一次喂时，两边分段不同、走的核不同，路由第 8、9 名并列时会挑得不一样；所以核对时提示词一次喂 4 个位置，让两边走一样的核。
- **次数**：每组一遍。

### 做法

1. **专家槽位**：每层 C 个槽位，就是专家维为 C 的一组 MLX 数组（一个张量一个）。挑中的专家不在槽位里，就用 `pread` 从权重文件直接读进槽位数组的内存（统一内存，CPU 能拿到 MLX 缓冲的地址），换掉最久没用的那个。读之前要确保没有还没执行完的图在读这块槽位，所以每层先把挑中的编号求出来。不用 mmap：[flash-moe](https://github.com/Anemll/flash-moe) 记的是 mmap 专家文件慢 5 倍。
2. **读提示词按专家分组**：一段里要的专家比槽位多时，把（位置, 专家）按专家排好，一批最多 C 个专家，一层换几批。
3. **MLX 缓冲上限**：长提示词时进程比 MLX 在用的多出近 6 GB，查下来是 MLX 留着复用的缓冲。设上限 256 MB 就压住了，速度不变。
4. **嵌入表留在硬盘上**：这个模型的输出层和嵌入表是两份，每次前向只按输入的 token 读嵌入表的那几行。n-gram 表本来就是这样读的。
5. **错开一层**：专家编号换槽位号的查表放在 GPU 上，每层一张 256 个 int32 的表，CPU 直接改它的内存。整层的图先搭好再提交；第 l 层的编号取回、没命中的读进槽位、表改好以后，GPU 才去算第 l 层的专家，这时 CPU 已经在搭下一层的图。
6. **提前读（试了，没采用）**：第 l 层取编号时，顺带取回「猜的第 l+1 层的前 k 个」，在后台线程读进第 l+1 层的槽位。猜法和换出办法先用记下的真实选用离线模拟（每层 40 个时模拟没命中 92.0 次、引擎实测 93.3），再做进引擎量。
7. **读提示词读了多少**：引擎没单独记，用记下的选用照「一段 128 个位置、按专家分组、最久没用的先换」重放推算。同一次重放算出生成时每个 token 没命中 80.0 次，引擎实测 78.2。

## 怎么复现

引擎的这部分还是试验代码，没有公开。做法在上一节写全了。在 mlx-swift 里，`asData(access: .noCopy)` 能拿到已求值数组的缓冲地址，`pread` 直接写进去；写之前要确保没有还没执行完的图在读这一块。

能自己核对的部分：

```bash
pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --revision ef6dc3d4873ef511aa6303ee7975250b15664bff --local-dir model
```

权重按类别加总（只读 safetensors 的头）：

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

SSD 冷读一个专家（拿一个几天没碰过的大文件，每个偏移只读一次）：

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

造冷读：另开一个进程占住内存（这里是 20 GB），一直开着，量完再停掉。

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

## 局限

- **只有一台机器、每组一遍**：M6 32 GB。别的芯片的 SSD、GPU 和内存带宽都不一样，没量。
- **没在 16 GB 的机器上量**：「冷读」是在 32 GB 的机器上占住 20 GB 来近似的。真实的小内存机器上还开着别的程序，文件缓存能放下多少专家说不准，多半在冷读和机器空着之间。
- **不是经过服务量的**：没有 HTTP，没有并发，也没有「下一步先排上」。
- **读提示词读盘的量是推算的**：用记下的专家选用重放，和引擎实测的生成时没命中数差 2–3%。
- **没量的**：CPU、GPU 的占用率，功耗和温度，加载用时，成绩。专家留在硬盘上逐位不改变输出，所以成绩和同一个引擎里专家全在内存时一样，但这个引擎跑这个模型的成绩没有量。
- **硬盘**：权重约 31 GB 都要放在盘上。生成时每个 token 读约 108 MB。

## 变更记录

- 2026-12-11：首发。
