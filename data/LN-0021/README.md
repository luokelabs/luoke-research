# LN-0021 的数据

模型是 `mlx-community/Qwen4-35B-A3B-oQ3e-mtp`，预测头开着；除另有说明外专家留在文件里、上限 4 GiB，提示词 20,000 token。峰值是进程实占的生命期最大值，GB 是十进制的。带 `_min`、`_max` 的列是 3 遍里的最小和最大，同名的列是中位数；空格是没有这个数。

| 文件 | 内容 |
|---|---|
| `request-cache.csv` | 一条请求的缓存随提示词长度的大小（探针，M3 Ultra 256 GB） |
| `probe-m3ultra-piece.csv` | 探针，M3 Ultra 256 GB：四种片长下嵌入表在内存和在文件的峰值、读提示词速度（不限缓存，各 3 遍） |
| `probe-m3ultra-cache-limit.csv` | 探针，M3 Ultra 256 GB：MLX 缓存上限各档的峰值、读提示词速度、出字步长；`runs` 是遍数 |
| `probe-m6-grid.csv` | 探针，M6 32 GB：片长 × 缓存上限 × 嵌入表位置共 18 格的峰值、读提示词速度、出字步长 |
| `serve-m3ultra-combos.csv` | 示例服务，M3 Ultra 256 GB：两个选项的四种组合（片长 1,024） |
| `serve-m6.csv` | 示例服务，M6 32 GB：都不开和都开（片长按时间定） |
| `serve-prompt-mlx-cache.csv` | 示例服务，M3 Ultra 256 GB：`--prompt-mlx-cache` 取不同的值，专家在内存；另有 Qwen3.5-9B 读 8,000 token 的两行 |
| `serve-embedding-in-files.csv` | 示例服务，M3 Ultra 256 GB：嵌入表在内存和在文件，专家在内存和在文件 |
| `formula-vs-probe.csv` | 峰值的式子对探针的实测（片长 1,024） |
| `predicted-vs-measured.csv` | 库的预测和带服务余量的预测对服务的实测，22 格（M3 Ultra 256 GB，每格一遍） |
| `fit-memory.csv` | 服务按内存上限选的片长，和不给上限时的对照（M3 Ultra 256 GB） |

# Data for LN-0021

The model is `mlx-community/Qwen4-35B-A3B-oQ3e-mtp` with the MTP head on; unless noted, the experts are memory-mapped from disk under a 4 GiB limit and the prompt is 20,000 tokens. The peak is the lifetime maximum of the process footprint, in decimal GB. Columns ending in `_min` and `_max` are the lowest and highest of 3 runs and the column of the same name is the median; an empty cell means there is no such number.

| File | Contents |
|---|---|
| `request-cache.csv` | Size of one request's cache by prompt length (probe, M3 Ultra 256 GB) |
| `probe-m3ultra-piece.csv` | Probe, M3 Ultra 256 GB: peak and prefill speed with the embedding table in memory and on disk at four chunk sizes (cache uncapped, 3 runs each) |
| `probe-m3ultra-cache-limit.csv` | Probe, M3 Ultra 256 GB: peak, prefill speed and decoding step time under each MLX cache limit; `runs` is the number of runs |
| `probe-m6-grid.csv` | Probe, M6 32 GB: peak, prompt speed and decoding step in the 18 cells of piece length × cache limit × table placement |
| `serve-m3ultra-combos.csv` | Example server, M3 Ultra 256 GB: the four combinations of the two options (chunk size 1,024) |
| `serve-m6.csv` | Example server, M6 32 GB: neither option and both (time-based chunk sizing) |
| `serve-prompt-mlx-cache.csv` | Example server, M3 Ultra 256 GB: values of `--prompt-mlx-cache` with experts in memory; two more rows for Qwen3.5-9B prefilling 8,000 tokens |
| `serve-embedding-in-files.csv` | Example server, M3 Ultra 256 GB: embedding table in memory and on disk, experts in memory and on disk |
| `formula-vs-probe.csv` | The formula for the peak against the probe's measurements (chunk size 1,024) |
| `predicted-vs-measured.csv` | The library's prediction, and the prediction with the server's margin, against the server's measured peak in 22 configurations (M3 Ultra 256 GB, one run each) |
| `fit-memory.csv` | The chunk size the server picked from a memory limit, next to runs with no limit (M3 Ultra 256 GB) |
