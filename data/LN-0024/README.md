# LN-0024 的数据

模型 Qwen4-35B-A3B-oQ3e-mtp，运行时 MLX RT。`change` 一栏的 `before`、`after` 是两个位置的步换卷积核、预测头按概率猜第二个这次改动的前后。`further_from` 是预测头接着猜第二个 token 的概率门槛（0 是不看概率），空着是不适用。

| 文件 | 内容 |
|---|---|
| `step-by-positions.csv` | M3 Ultra 256 GB，示例程序：一步里 1–4 个位置时的步长（毫秒），改前改后、带和不带预测头；1,024 token 的提示词后 240 步的中位，各两遍 |
| `step-experts-in-files.csv` | 同上，专家留在文件里、带预测头，1–3 个位置 |
| `served-48.csv` | M3 Ultra 256 GB，服务，48 条聊天提示词、温度 0：每步 token 数、步长、每次起服务的 token/秒，以及至少猜中 1、2、3 个的步占全部步的比例（没有量的空着） |
| `benchmark-100.csv` | M3 Ultra 256 GB，100 条请求的聊天基准：一条一条发和四条一起发的 token/秒 |
| `chance-vs-held.csv` | M3 Ultra 256 GB：预测头给第一个猜测的概率分档后猜中的比例（50 条聊天提示词的 1,921 步） |
| `answers.csv` | M3 Ultra 256 GB：温度 0 的 48 条答案两两比较，文本不同的条数 |
| `m6-served.csv` | M6 32 GB，服务，12 条和 24 条聊天提示词两组：各设置 3 个服务的 token/秒中位、最小、最大 |
| `m6-per-step.csv` | M6 32 GB：各设置每步 token 数、步长（毫秒）、猜测里猜中的比例的范围 |

# Data for LN-0024

Model Qwen4-35B-A3B-oQ3e-mtp on MLX RT. In the `change` column, `before` and `after` refer to the change that moved the two-position decoding step to the prefill convolution kernel and gated the MTP head's second draft token on confidence. `further_from` is the confidence threshold for drafting a second token (0 means no threshold); empty where it does not apply.

| File | Contents |
|---|---|
| `step-by-positions.csv` | M3 Ultra 256 GB, example program: step time (ms) with 1–4 positions in a step, before and after, with and without the MTP head; median of 240 steps after a 1,024-token prompt, two runs each |
| `step-experts-in-files.csv` | The same with the experts on disk and the MTP head on, 1–3 positions |
| `served-48.csv` | M3 Ultra 256 GB, served, 48 chat prompts at temperature 0: tokens per step, step time, tokens/s of each server start, and the share of steps in which at least 1, 2 and 3 draft tokens were accepted (empty where not measured) |
| `benchmark-100.csv` | M3 Ultra 256 GB, chat benchmark of 100 requests: tokens/s with one request at a time and with four concurrent requests |
| `chance-vs-held.csv` | M3 Ultra 256 GB: share of first draft tokens accepted, by the confidence the head assigned them (1,921 steps of 50 chat prompts) |
| `answers.csv` | M3 Ultra 256 GB: pairwise comparison of the 48 answers at temperature 0, number whose text differs |
| `m6-served.csv` | M6 32 GB, served, sets of 12 and 24 chat prompts: median, min and max tokens/s over 3 server starts per setting |
| `m6-per-step.csv` | M6 32 GB: ranges of tokens per step, step time (ms) and share of draft tokens accepted, per setting |
