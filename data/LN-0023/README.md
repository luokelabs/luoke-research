# LN-0023 的数据

全部在 M3 Ultra 256 GB 上用螺壳引擎量。`build` 列：`before`、`after` 是同一份引擎代码，底下的运行时分别是一项改动合并前、合并后的提交（提交号在 `mlx_rt` 列）；`today` 是当前主线的引擎。`together` 是整批同时发，`one after another` 是一条一条发。`cache_flags` 是起引擎时给前缀缓存的开关，`defaults` 是不带开关（512 MB、落盘开着）。除另有说明外，中位和范围取自 3 遍。空格是没有这一项（只跑了 1 遍没有范围）。

| 文件 | 内容 |
|---|---|
| `shared-cold-prefix-qwen4.csv` | 第 1、2、3 节：Qwen4，几条请求共用一段冷前缀，从发第一条到收完最后一条的用时（秒）、模型读的提示词 token 数、接上缓存的请求数；`document_in` 是文档放在用户消息里还是系统消息里 |
| `first-token-together.csv` | 第 1 节：Qwen4，同时发时首字的中位和范围（秒） |
| `shared-cold-prefix-beside-others.csv` | 第 3 节：Qwen4，8 条共用冷前缀的请求旁边另有 2 条不共用的请求 |
| `shared-cold-prefix-qwen35.csv` | 第 3 节：Qwen3.5-9B 4 位，每种情形 2 遍（默认设置的各 1 遍），秒，和模型读的提示词 token 数 |
| `answers-same-as-before.csv` | 第 3 节：每遍里答复和改前同一条请求相同的条数 |
| `multi-turn-reuse.csv` | 第 4 节：48 条多轮请求在四种缓存设置下复用的提示词 token 比例、总用时、首字加总（秒），和缓存关掉、和改前答复不同的条数，引擎停下后磁盘上的文件数和大小 |
| `restore-first-token.csv` | 第 5 节：冷读、同一次运行里再问、重启后从磁盘读回时的首字（秒）；`reads` 是次数 |
| `resume-vs-no-cache.csv` | 「怎么测的」：两组合成请求从缓存接上的 token 数，和缓存关掉时答复不同的条数 |

# Data for LN-0023

All measured on an M3 Ultra 256 GB with Luoke Engine. The `build` column: `before` and `after` are the same engine code with the runtime underneath at the commit before and after a change was merged (the commit is in `mlx_rt`); `today` is the engine's current main branch. `together` means the whole group sent at once, `one after another` one request at a time. `cache_flags` are the prefix-cache flags the engine was started with; `defaults` means none (512 MB, disk tier on). Unless noted, medians and ranges are over 3 runs. An empty cell means there is no such value (a single run has no range).

| File | Contents |
|---|---|
| `shared-cold-prefix-qwen4.csv` | Sections 1, 2 and 3: Qwen4, requests sharing a cold prefix: wall time from the first request sent to the last response (s), prompt tokens the model prefilled, and how many requests resumed from the cache; `document_in` says whether the document is in the user message or the system message |
| `first-token-together.csv` | Section 1: Qwen4, median and range of time to first token (s) for concurrent requests |
| `shared-cold-prefix-beside-others.csv` | Section 3: Qwen4, 8 requests sharing a cold prefix alongside 2 unrelated requests |
| `shared-cold-prefix-qwen35.csv` | Section 3: Qwen3.5-9B 4-bit, 2 runs per case (1 run each with default settings), s, and prompt tokens the model prefilled |
| `answers-same-as-before.csv` | Section 3: per run, how many outputs are identical to the same request's output before the change |
| `multi-turn-reuse.csv` | Section 4: share of prompt tokens reused over 48 multi-turn requests under four cache settings, total time and summed time to first token (s), outputs differing from the cache-off run and from before the change, and files and size on disk after the engine stops |
| `restore-first-token.csv` | Section 5: time to first token (s) cold, again in the same process, and restored from disk after a restart; `reads` is the count |
| `resume-vs-no-cache.csv` | Method: two synthetic request sets: prompt tokens resumed from the cache, and outputs differing from the cache-off run |
