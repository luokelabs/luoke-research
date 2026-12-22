# LN-0013 的数据

两个实现：`swift-bindings` 是此前建立在 MLX 的 Swift 绑定上的实现，`mlx-rt` 是现在建立在 mlx-rt 0.3.1 上的实现。除另有说明外，每个数是 3 次运行的中位数。

| 文件 | 内容 |
|---|---|
| `decode-step.csv` | 出字：每次前向的用时、出的 token 数、CPU 时间和指令数，预测层关与开 |
| `prefill-cpu.csv` | 读 16,384 token 的提示词：速度和每千 token 的 CPU 时间，两种段长 |
| `row-read-wait.csv` | 读提示词时的栈采样（M3 Ultra 256 GB，一次运行）：进程里栈顶是 `pread` 的采样数，发起计算的线程在等按行读表的采样占比 |
| `load-first.csv` | 加载和加载后前三条请求的用时（秒） |
| `peak-by-phase.csv` | 各阶段的进程实占峰值（GB，十进制）；空格是采样间隔内加载已结束，没有取到 |
| `resumed-tokens.csv` | 调工具的 10 条请求里每条从前缀缓存接上的 token 数（一次运行） |
| `last-turn.csv` | 上述对话最后一条请求的整条用时（毫秒，一次运行） |
| `equivalence.csv` | 温度 0 的答复两两比较：逐 token 相同的对数、共同开头占全长的比例（两台机器的范围） |

# Data for LN-0013

Two implementations: `swift-bindings` is the earlier one on the Swift bindings of MLX, `mlx-rt` the current one on mlx-rt 0.3.1. Unless noted, each number is the median of 3 runs.

| File | Contents |
|---|---|
| `decode-step.csv` | Decoding: time, tokens, CPU time and instructions per forward pass, prediction head off and on |
| `prefill-cpu.csv` | Reading a 16,384-token prompt: speed and CPU time per 1,000 tokens at two step sizes |
| `row-read-wait.csv` | Stack samples while reading the prompt (M3 Ultra 256 GB, one run): samples in the process with `pread` on top, and the share of the submitting thread's samples spent waiting on row reads |
| `load-first.csv` | Load time and the first three requests after it (seconds) |
| `peak-by-phase.csv` | Peak process footprint by phase (GB, decimal); an empty cell means the load ended within one sampling interval |
| `resumed-tokens.csv` | Tokens resumed from the prefix cache for each of the 10 requests of the tool-calling conversation (one run) |
| `last-turn.csv` | Total time of the last request of that conversation (ms, one run) |
| `equivalence.csv` | Pairwise comparison of answers at temperature 0: token-identical pairs and the shared prefix as a share of the length (range over both machines) |
