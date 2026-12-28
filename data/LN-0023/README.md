# LN-0023 的数据

全部在 M3 Ultra 256 GB 上用 MLX RT 的示例服务量。`before` 是一项改动合并前的 `main`，`after` 是这项改动。除另有说明外，中位和范围取自 3 遍。空格是没有这一项（只跑了 1 遍没有范围，或这一组没有量）。

| 文件 | 内容 |
|---|---|
| `multi-turn-reuse.csv` | 第 1 节：48 条多轮请求在 0.5 GiB 和 8 GiB 前缀缓存下复用的提示词 token 比例、总用时、首字加总（秒） |
| `partway-snapshots-on-disk.csv` | 第 1 节：中途的快照写盘和不写盘时，只从文件恢复的请求的首字（秒，范围） |
| `snapshot-compression.csv` | 第 1 节：各 8 个快照离线压缩后占原来大小的比例；`range_covers_both_models` 为 `yes` 的行是两个模型合起来的范围 |
| `half-precision-snapshots.csv` | 第 1 节：快照存成 float32 和 bf16 时的大小、512 MB 里留着的个数、复用，以及接续过的请求里答案变了的条数 |
| `shared-cold-prefix-qwen4.csv` | 第 2 节：Qwen4，几条请求共用一段冷前缀，从发第一条到收完最后一条的用时（秒）和模型读的提示词 token 数 |
| `shared-cold-prefix-beside-others.csv` | 第 2 节：Qwen4，8 条共用冷前缀的请求旁边另有 2 条不共用的请求 |
| `shared-cold-prefix-qwen35.csv` | 第 2 节：Qwen3.5-9B 4 位，精确接续（各 2 遍）和服务默认值（各 1 遍），秒 |
| `exact-resume-block-names.csv` | 第 3 节：两组题上和不开缓存不同的答案数、每条请求读的遍数、从磁盘恢复的块、接续的 token、用时 |
| `disk-tier-bench.csv` | 第 4 节：经磁盘层写和读文件的速度，以及直接读的速度（GiB/秒） |
| `restore-first-token.csv` | 第 4 节：前缀从文件恢复时的首字（秒）；`reads` 是计入的次数 |

# Data for LN-0023

All measured on an M3 Ultra 256 GB with the example server of MLX RT. `before` is `main` before a change was merged, `after` is the change. Unless noted, medians and ranges are over 3 runs. An empty cell means there is no such value (a single run has no range, or the group was not measured).

| File | Contents |
|---|---|
| `multi-turn-reuse.csv` | Section 1: share of prompt tokens reused over 48 multi-turn requests with a 0.5 GiB and an 8 GiB prefix cache, total time and summed time to first token (s) |
| `partway-snapshots-on-disk.csv` | Section 1: time to first token (s, range) of requests restored from files alone, with mid-prompt snapshots written to disk and not written |
| `snapshot-compression.csv` | Section 1: size after offline compression as a share of the original, 8 snapshots per model; rows with `range_covers_both_models` = `yes` give one range for both models |
| `half-precision-snapshots.csv` | Section 1: snapshots stored as float32 and as bf16: size, how many 512 MB holds, reuse, and resumed requests whose output changed |
| `shared-cold-prefix-qwen4.csv` | Section 2: Qwen4, requests sharing a cold prefix: wall time from the first request to the last response (s) and prompt tokens the model prefilled |
| `shared-cold-prefix-beside-others.csv` | Section 2: Qwen4, 8 requests sharing a cold prefix alongside 2 unrelated requests |
| `shared-cold-prefix-qwen35.csv` | Section 2: Qwen3.5-9B 4-bit, with exact resume (2 runs each) and with the server's defaults (1 run each), s |
| `exact-resume-block-names.csv` | Section 3: on two workloads, outputs that differ from the no-cache run, prefill passes per request, blocks restored from disk, tokens resumed, and times |
| `disk-tier-bench.csv` | Section 4: write and read rates through the disk tier and direct read rate (GiB/s) |
| `restore-first-token.csv` | Section 4: time to first token (s) when a prefix is restored from files; `reads` is the number of reads counted |
