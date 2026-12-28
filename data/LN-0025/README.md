# LN-0025 的数据

全部在 M3 Ultra 256 GB 上用 MLX RT 的示例服务量。`before` 是改动合并前的 `main`，`after` 是这项改动。`together` 是整批同时发，`one after another` 是一条一条发。除另有说明外，中位和范围取自 3 遍。空格是没有这一项（只跑了 1 遍没有范围）。前三个文件和 `data/LN-0023/` 里的同名文件相同。

| 文件 | 内容 |
|---|---|
| `shared-cold-prefix-qwen4.csv` | 第 1、2 节：Qwen4，几条请求共用一段冷前缀，从发第一条到收完最后一条的用时（秒）和模型读的提示词 token 数 |
| `first-token-together.csv` | 第 2 节：Qwen4，8 条共用 8,000 token 同时发时首字的中位和范围（秒） |
| `shared-cold-prefix-beside-others.csv` | 第 3 节：Qwen4，8 条共用冷前缀的请求旁边另有 2 条不共用的请求 |
| `shared-cold-prefix-qwen35.csv` | 第 3 节：Qwen3.5-9B 4 位，精确接续（各 2 遍）和服务默认值（各 1 遍），秒 |

# Data for LN-0025

All measured on an M3 Ultra 256 GB with the example server of MLX RT. `before` is `main` before the change was merged, `after` is the change. `together` means the whole group sent at once, `one after another` one request at a time. Unless noted, medians and ranges are over 3 runs. An empty cell means there is no such value (a single run has no range). The first three files are the same as the files of the same names in `data/LN-0023/`.

| File | Contents |
|---|---|
| `shared-cold-prefix-qwen4.csv` | Sections 1 and 2: Qwen4, requests sharing a cold prefix: wall time from the first request sent to the last answer (s) and prompt tokens the model prefilled |
| `first-token-together.csv` | Section 2: Qwen4, median and range of time to first token (s) for 8 concurrent requests sharing 8,000 tokens |
| `shared-cold-prefix-beside-others.csv` | Section 3: Qwen4, 8 requests sharing a cold prefix alongside 2 requests that share nothing |
| `shared-cold-prefix-qwen35.csv` | Section 3: Qwen3.5-9B quantized to 4 bits, with exact resume (2 runs each) and with the server's defaults (1 run each), s |
