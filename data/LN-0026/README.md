# LN-0026 的数据

| 文件 | 内容 |
|---|---|
| `runs.csv` | 每一次启动一行（28 行）：引擎、配置、题（`chat` 对话 / `agent` 带工具的多轮对话）、并发数、请求数、成功和失败的条数、输入和输出 token、总用时、合计出字、单条出字、首字时间的中位数和 p99、进程实占峰值、加载后实占、加载到答出第一个 token 的秒数、内存压力到过的最高级别（1 最低） |

速度的列是 SiliconBench `scripts/benchmark.py`（提交 `58cc538`）写出的；实占和加载的列是另外采的。机器是 M6 32 GB。

# Data for LN-0026

| File | Contents |
|---|---|
| `runs.csv` | One row per server start (28 rows): engine, configuration, prompt set (`chat` / `agent`, multi-turn with tool calls), clients, requests, successes and failures, input and output tokens, wall time, aggregate output throughput, per-request decode speed, TTFT median and p99, peak process footprint, footprint after load, seconds from start to first token, highest memory pressure level reached (1 is the lowest) |

Speed columns are written by SiliconBench `scripts/benchmark.py` (commit `58cc538`); footprint and load columns are sampled separately. Hardware is an M6 32 GB.
