# LN-0021 的数据

螺壳引擎（luoke-engine）在 M6 32 GB 上的测量。模型是 `mlx-community/Qwen4-35B-A3B-oQ3e-mtp`，预测头开着，专家留在文件里映射着用（`--qwen4-experts-gb 4`）；每次新起一个引擎，读一条 19,990 token 的冷提示词，出 256 个 token。`build` 列是引擎的版本和它底下运行时的版本，所有行是同一个可执行文件。`options` 列：`neither` 是默认，`prompt_mlx_cache` 是 `--prompt-mlx-cache-mb 64`，`embedding_in_files` 是 `--qwen4-embedding-in-files`，`both` 是两个都开。峰值是进程实占的生命期最大值，GB 是十进制的。带 `_min`、`_max` 的列是各次里的最小和最大，同名的列是中位数。`decode_peak_gb` 是出字期间进程实占的最高值；`distinct_answers` 是这一组各次里不同答复的个数。

| 文件 | 内容 |
|---|---|
| `combinations.csv` | 两个开关的四种组合，片长 1,024：内存的数是 6 次的中位数；速度取机器上没有别的测试的后 3 次（`speed_runs`），`shared_` 开头的列是机器上轮流跑着另一项测试的前 3 次 |
| `peak-parts.csv` | 四种组合的峰值拆成三部分：加载后静止、读完提示词后留着的（出字期间最高减静止）、读提示词时临时多出的（峰值减出字期间最高） |
| `chunk-size.csv` | 片长 512、1,024、2,048，都不开和都开，各 3 次（机器上轮流跑着另一项测试；1,024 的两行是 `combinations.csv` 的前 3 次） |
| `disk-tier-off.csv` | 关掉前缀缓存落盘（`--prefix-disk-mb 0`）时的四种组合，各 3 次 |
| `second-prompt.csv` | 第二条提示词，每组 1 次；`answer_sha256` 是答复文字的 SHA-256 的前 12 位 |
| `runs.csv` | 每一次测量一行（54 次）：`set` 是属于哪一组，`machine_shared` 是当时机器上有没有轮流跑着另一项测试，内存的列是字节，`serve_flags` 是每次都带的 `--qwen4-experts-dir`、`--qwen4-experts-gb 4` 之外的启动参数 |

# Data for LN-0021

Measurements of Luoke Engine (`luoke-engine`) on an M6 32 GB. The model is `mlx-community/Qwen4-35B-A3B-oQ3e-mtp` with the MTP head on and the experts memory-mapped from disk (`--qwen4-experts-gb 4`); every run starts a fresh engine, prefills one cold 19,990-token prompt and generates 256 tokens. The `build` column gives the engine version and the version of the runtime under it; every row comes from the same binary. In the `options` column, `neither` is the default, `prompt_mlx_cache` is `--prompt-mlx-cache-mb 64`, `embedding_in_files` is `--qwen4-embedding-in-files`, and `both` is the two together. The peak is the lifetime maximum of the process footprint, in decimal GB. Columns ending in `_min` and `_max` are the lowest and highest run and the column of the same name is the median. `decode_peak_gb` is the highest process footprint while decoding; `distinct_answers` is the number of different responses among the runs of a configuration.

| File | Contents |
|---|---|
| `combinations.csv` | The four combinations of the two switches at chunk size 1,024: memory columns are the median of 6 runs; speed is from the last 3 runs (`speed_runs`), when nothing else was running on the machine, and the `shared_` columns are the first 3 runs, when the machine was taking turns with another benchmark |
| `peak-parts.csv` | The peak of the four combinations split into three parts: idle after loading, kept after prefill (highest while decoding minus idle) and transient during prefill (peak minus highest while decoding) |
| `chunk-size.csv` | Chunk sizes 512, 1,024 and 2,048 with neither and both switches, 3 runs each (machine taking turns with another benchmark; the two 1,024 rows are the first 3 runs of `combinations.csv`) |
| `disk-tier-off.csv` | The four combinations with the prefix cache disk tier off (`--prefix-disk-mb 0`), 3 runs each |
| `second-prompt.csv` | The second prompt, one run per configuration; `answer_sha256` is the first 12 hex digits of the SHA-256 of the response text |
| `runs.csv` | One row per run (54 runs): `set` is the group it belongs to, `machine_shared` says whether the machine was taking turns with another benchmark, memory columns are in bytes, and `serve_flags` lists the flags beyond `--qwen4-experts-dir` and `--qwen4-experts-gb 4`, which every run has |
