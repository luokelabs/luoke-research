# LN-0022 的数据

都是在螺壳引擎上量的。`build` 一列（或列名的前缀）：`before` 是改前，`after` 是改后，两者是同一份引擎代码，只把底层运行时换成这项改动合并之前、之后的提交（`mlx_rt` 一列）；`today` 是今天的引擎（当前主线）。带采样的设置：`temperature` 是温度 0.7；`top-k` 再加 top-k 20；`top-p` 再加 top-p 0.8；`top-k + top-p` 两个都加；`greedy` 是温度 0。采样的速度是各客户端 token/秒的加总，每个客户端出 200 个 token。

| 文件 | 内容 |
|---|---|
| `sampling-cost.csv` | 第 1 节的两张表：改前的构建上，两个模型、五种设置、1、4、8 个客户端的 token/秒（6 次的中位），以及相对同一路数的贪心差多少（百分比） |
| `before-after.csv` | 第 2 节的前两张表（M3 Ultra 256 GB，两个模型，五种设置，1、4、8 个客户端）：改前、改后、今天的引擎各 6 个值的中位、最小、最大；改后相对改前的变化；改前和改后的范围是否重叠；今天的引擎相对改前的变化 |
| `both-filters-vs-greedy.csv` | 第 2 节的第三张表，由 `before-after.csv` 算出：两个过滤都开相对同一构建的贪心差多少（百分比） |
| `speed-runs.csv` | 采样速度的每一次测量：模型、构建、第几次起服务、第几遍、设置、客户端数、token/秒 |
| `answers.csv` | 温度 0 的两种设置下逐字比较答复：每个模型、每种设置 3 条请求里相同的条数（构建之间；同一次服务里的第一遍对第二遍） |
| `prediction-head.csv` | 第 3 节的主表（M3 Ultra 256 GB、M6 32 GB，Qwen4-35B-A3B）：预测头开、关，三个构建；起服务次数、从流里数的每步 token 数、引擎自己计步的每步 token 数（只有今天的引擎有）、步长、token/秒的中位、最小、最大、相对改前的变化、范围是否重叠、开着相对关着的变化、每次起服务的输出 token 数 |
| `prediction-head-starts.csv` | 预测头的每一次起服务：一条一条发（`one at a time`）和四条一起（`four at once`）的原始数 |
| `prediction-head-four-at-once.csv` | 四条请求一起时的 token/秒（M3 Ultra 256 GB，预测头开）：两次起服务和中位 |
| `prediction-head-answers.csv` | 预测头那一节的答复比较：48 条提示词里答复不同的条数（构建之间、各次起服务之间、预测头开和关之间） |

# Data for LN-0022

All measured on Luoke Engine. The `build` column (or the column-name prefix): `before` and `after` are the same engine code with only the underlying runtime pinned to the commit before or after the change (the `mlx_rt` column); `today` is today's engine (the current main branch). Sampled settings: `temperature` is temperature 0.7; `top-k` adds top-k 20; `top-p` adds top-p 0.8; `top-k + top-p` adds both; `greedy` is temperature 0. Sampling speeds are tokens/s summed across clients, 200 tokens per client.

| File | Contents |
|---|---|
| `sampling-cost.csv` | The two tables of section 1: tokens/s on the "before" build for two models, five settings and 1, 4 and 8 clients (median of 6 runs), and the gap to greedy at the same concurrency in percent |
| `before-after.csv` | The first two tables of section 2 (M3 Ultra 256 GB, two models, five settings, 1, 4 and 8 clients): median, minimum and maximum of 6 runs for before, after and today's engine; the change from before to after; whether the before and after ranges overlap; today's engine against before |
| `both-filters-vs-greedy.csv` | The third table of section 2, computed from `before-after.csv`: both filters on against greedy on the same build, in percent |
| `speed-runs.csv` | Every sampling-speed run: model, build, server launch, pass, setting, clients, tokens/s |
| `answers.csv` | Verbatim output comparison for the two temperature-0 settings: identical requests out of 3 per model and setting (between builds; first pass vs. second pass within one server launch) |
| `prediction-head.csv` | The main table of section 3 (M3 Ultra 256 GB and M6 32 GB, Qwen4-35B-A3B): head on and off, three builds; server launches, tokens per step read off the stream, tokens per step from the engine's own step counter (today's engine only), step time, median, minimum and maximum tokens/s, change against before, whether the ranges overlap, head on against head off, output tokens per launch |
| `prediction-head-starts.csv` | Every server launch of the prediction-head runs: the raw numbers for one request at a time and four at once |
| `prediction-head-four-at-once.csv` | Tokens/s with four requests at once (M3 Ultra 256 GB, head on): the two server launches and their median |
| `prediction-head-answers.csv` | Output comparison for the prediction-head section: outputs that differ out of 48 prompts (between builds, between server launches, between head on and off) |
