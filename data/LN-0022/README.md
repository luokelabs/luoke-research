# LN-0022 的数据

`before` 是改动前的构建，`after` 是改动后的构建（分数只排一次、一步里各行一条链）。带采样的设置：`temperature` 是温度 0.7；`top-k` 再加 top-k 20；`top-p` 再加 top-p 0.8；`top-k + top-p` 两个都加。速度是各客户端 token/秒的加总，每个客户端出 200 个 token。

| 文件 | 内容 |
|---|---|
| `sampling-cost-qwen4.csv` | 采样的代价（M3 Ultra 256 GB，Qwen4-35B-A3B）：贪心、只有温度、两个过滤都开，1、4、8 个客户端的 token/秒；3 遍的中位 |
| `sampling-cost-qwen35.csv` | 采样的代价（M3 Ultra 256 GB，Qwen3.5-9B-4bit）：五种设置在 1、4、8 行时每步的毫秒数；量过两轮的格子给出低值和高值，其余两列相同 |
| `sampling-chain-ms.csv` | 采样这一段单独计时：`[行数, 248,320]` 的 bfloat16 分数，top-k 20 加 top-p 0.8，每步毫秒，200 次的中位；`window` 是没有采用的窗口做法 |
| `before-after.csv` | 改前改后经服务量的速度（M3 Ultra 256 GB，两个模型，五种设置，1、4、8 个客户端）：每格 6 个值的中位、最小、最大，以及变化的百分比 |
| `both-filters-vs-greedy.csv` | 由 `before-after.csv` 算出：两个过滤都开相对同一构建的贪心差多少（百分比） |
| `m6.csv` | M6 32 GB，Qwen4-35B-A3B，1 和 4 个客户端：贪心、两个过滤都开（改前）、两个过滤都开（原型开关）；每格 6 个值的中位、最小、最大 |
| `answers.csv` | 带种子的流式文本比较：每个模型 27 条请求里相同的条数（改前对改后；同一个服务上重复） |

# Data for LN-0022

`before` is the build before the change and `after` the build with it (logits sorted once, sampling batched across the rows of a step). Sampled settings: `temperature` is temperature 0.7; `top-k` adds top-k 20; `top-p` adds top-p 0.8; `top-k + top-p` adds both. Speeds are tokens/s summed across clients, 200 tokens per client.

| File | Contents |
|---|---|
| `sampling-cost-qwen4.csv` | Cost of sampling (M3 Ultra 256 GB, Qwen4-35B-A3B): tokens/s for greedy, temperature only and both filters at 1, 4 and 8 clients; median of 3 runs |
| `sampling-cost-qwen35.csv` | Cost of sampling (M3 Ultra 256 GB, Qwen3.5-9B-4bit): milliseconds per step for five settings at 1, 4 and 8 rows; configurations measured twice give the low and the high value, the others repeat one value |
| `sampling-chain-ms.csv` | Sampling timed in isolation: bfloat16 logits of shape `[rows, 248,320]`, top-k 20 + top-p 0.8, milliseconds per step, median of 200 runs; `window` is the windowed variant that was not adopted |
| `before-after.csv` | Served speed before and after (M3 Ultra 256 GB, two models, five settings, 1, 4 and 8 clients): median, minimum and maximum of 6 runs per configuration, and the change in percent |
| `both-filters-vs-greedy.csv` | Computed from `before-after.csv`: both filters on against greedy on the same build, in percent |
| `m6.csv` | M6 32 GB, Qwen4-35B-A3B, 1 and 4 clients: greedy, both filters (before), both filters (prototype switch); median, minimum and maximum of 6 runs per configuration |
| `answers.csv` | Seeded streamed outputs compared: identical requests out of 27 per model (before vs. after; repeated on one server) |
