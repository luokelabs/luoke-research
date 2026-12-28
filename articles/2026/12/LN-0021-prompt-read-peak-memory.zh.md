---
id: LN-0021
title: "读一条 2 万 token 的提示词，为什么多占近 2 GB 内存？"
subtitle: "M6 32 GB、螺壳引擎、Qwen4-35B-A3B：两个开关把进程峰值从 5.11 压到 4.28 GB，读提示词慢 8%，答复逐字相同"
date: 2026-12-28
updated: 2026-12-29
type: 测量
category: model-engineering
confidence: 初步
topics: [Memory and caching, Engine performance, Runtime]
models: [Qwen4-35B-A3B-oQ3e-mtp]
hardware: [M6 32 GB]
sources:
  - https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp
  - https://github.com/luokelabs/luoke-engine
  - https://github.com/Keith-CY/mlx-rt
  - https://github.com/Keith-CY/mlx-rt/pull/173
  - https://github.com/Keith-CY/mlx-rt/pull/177
  - https://github.com/ml-explore/mlx
supersedes: []
datasets: []
cover: ../../../assets/LN-0021/cover.svg
lang: zh
summary: "螺壳引擎在 M6 32 GB 上用 Qwen4-35B-A3B 读 2 万 token 的提示词，进程实占从 3.18 GB 涨到 5.11 GB。嵌入表留在文件里、读提示词时收小 MLX 缓存，两个开关一起把峰值压到 4.28 GB；专家映射着用、片长 1,024 时读提示词慢 8%，答复不变。"
---

> 这是螺壳实验室的模型工程笔记，接着[《Mac 上用 MLX 跑本地模型，内存去哪了》](LN-0006-mlx-memory-long-prompts-and-unload.zh.md)和[《Qwen4-35B-A3B 进程峰值不到 6 GB：专家留在 SSD 上》](LN-0007-qwen4-35b-experts-on-ssd.zh.md)往下写。专家留在文件里以后，[螺壳引擎](https://github.com/luokelabs/luoke-engine)（Luoke Engine）加载完模型静止时只占 3.18 GB，内存最高的时刻是读长提示词（预填充，prefill）的那一会儿。这篇回答三件事：那个峰值里有哪几部分，两个开关各省多少、各付多少速度，片长（分片长度，chunk size）怎么在峰值和速度之间取舍。两个开关的实现在底层运行时 MLX RT 里（[#173](https://github.com/Keith-CY/mlx-rt/pull/173)、[#177](https://github.com/Keith-CY/mlx-rt/pull/177)）。

## 结论

- **读一条 19,990 token 的提示词，进程实占（`phys_footprint`）从 3.18 GB 涨到 5.11 GB，多出的 1.93 GB 里有 0.86 GB 只在读的那一会儿占着。** M6 32 GB、专家映射着用、片长 1,024；其余 1.07 GB 读完以后还留着，是这条请求的状态和前缀缓存（prefix cache）。映射着的专家文件页不计在进程实占里。
- **两个开关一起开，峰值从 5.11 降到 4.28 GB，读提示词慢 8%，答复逐字相同。** 嵌入表留在文件里少 0.54 GB，读提示词时把 MLX 缓存收到 64 MB 少 0.29 GB，两项的效果相加。读提示词从 1058 降到 969 token/秒；出字（解码，decode）49.3 对 47.9 token/秒，范围重叠。两条提示词上四种组合的答复都相同。
- **片长 2,048 加两个开关，峰值 4.63 GB，比默认设置（片长 1,024、都不开）低 0.48 GB，读提示词还快 18%。** 同一时段测的 1096 对 930 token/秒。只求峰值低，片长 512 加两个开关是 3.98 GB，读提示词 736 token/秒。

## 数据

名词：「都不开」是螺壳引擎的默认；「收缓存」是 `--prompt-mlx-cache-mb 64`，读提示词的那几步里 MLX 留着准备复用的缓冲区最多 64 MB，只出字的步不受影响；「嵌入表留文件」是 `--qwen4-embedding-in-files`，输入嵌入表（token 号到第一层向量的那张表）不读进内存，每一步只从权重文件里读用到的几行。峰值是进程实占的生命期最大值，GB 是十进制的；方括号里是各次的最小和最大。

### 1. 峰值从哪来，两个开关各省多少

![M6 32 GB 上四种组合读 19,990 token 提示词的进程峰值，分成加载后静止、读完后留着的、读时临时多出的三部分](../../../assets/LN-0021/fig1-combinations.svg)

每次新起一个引擎，把这条提示词作为进程算的第一件事发过去，出 256 个 token。峰值按三个时刻拆成三部分：加载完还没收到请求时的实占（静止）；出字期间的最高实占减去静止，是读完提示词以后还留着的；峰值减去出字期间的最高实占，是读提示词时临时多出来的。片长 1,024，每组 6 次。

| 选项 | 静止 GB | 读完后留着的 GB | 读时临时多出的 GB | 峰值 GB |
|---|---:|---:|---:|---:|
| 都不开 | 3.18 | 1.07 | 0.86 | 5.11 [5.11..5.11] |
| 只收缓存 | 3.17 | 1.08 | 0.57 | 4.82 [4.72..4.83] |
| 只嵌入表留文件 | 2.64 | 1.07 | 0.86 | 4.57 [4.57..4.57] |
| 都开 | 2.63 | 1.08 | 0.57 | 4.28 [4.23..4.30] |

- 都不开时，读提示词让进程多占 1.93 GB：1.07 GB 读完后留着，0.86 GB 读完就放。
- 嵌入表留文件动的是静止那一部分：少 0.54 GB，引擎报告的权重从 3,071,495,096 降到 2,531,150,776 字节，差的 540,344,320 字节正是那张表。峰值跟着少 0.54 GB（5.11 → 4.57）。
- 收缓存动的是临时那一部分：0.86 → 0.57 GB，峰值少 0.29 GB（5.11 → 4.82）。读一片提示词时，一层一层放掉的缓冲区原本留在 MLX 的缓存里等着复用，和正在用的一起算进峰值；收到 64 MB 以后这些缓冲区随放随还。
- 两项互不相干，一起开少 0.83 GB（5.11 → 4.28），等于各自省的相加。
- 不开收缓存的两组，6 次的峰值相差不到 0.01 GB；开了的两组范围宽一些（4.72–4.83 和 4.23–4.30 GB）。

速度取 6 次里机器上没有别的测试的后 3 次：

| 选项 | 读提示词 token/秒 | 出字 token/秒 |
|---|---:|---:|
| 都不开 | 1058 [1050..1065] | 49.3 [48.1..49.5] |
| 只收缓存 | 958 [946..967] | 48.4 [45.1..48.8] |
| 只嵌入表留文件 | 1048 [1044..1050] | 48.5 [48.4..48.6] |
| 都开 | 969 [943..975] | 47.9 [46.3..48.9] |

- 收缓存让读提示词慢 9%（1058 → 958），两个都开慢 8%（969）；只把嵌入表留文件慢 1%（1048）。
- 出字四组在 47.9–49.3 token/秒之间，各组的范围重叠。
- 前 3 次测的时候机器上轮流跑着另一项测试，读提示词是 930 / 857 / 932 / 858 token/秒，比后 3 次低 11–12%，四组之间的关系一样：收缓存的两组慢 8%，嵌入表留文件不慢。

### 2. 片长：峰值和读提示词速度的取舍

![片长 512、1,024、2,048 时都不开和都开的进程峰值和读提示词速度](../../../assets/LN-0021/fig2-chunk-size.svg)

螺壳引擎把长提示词分成片来读，一片 1,024 个 token（`--prefill-step-size`）。同一条提示词，片长换成 512 和 2,048，都不开和都开各 3 次。这一组是在机器上轮流跑着另一项测试的时段测的；1,024 那两行取的是上一节同一时段的前 3 次，所以表内各行可以互相比。这个时段里默认设置读提示词是 930 token/秒，比机器空闲时的 1058 低 12%。

| 选项 | 片长 | 峰值 GB | 读时临时多出的 GB | 读提示词 token/秒 | 出字 token/秒 |
|---|---:|---:|---:|---:|---:|
| 都不开 | 512 | 4.64 [4.64..4.64] | 0.39 | 766 [729..768] | 47.8 [47.5..47.9] |
| 都不开 | 1,024 | 5.11 [5.11..5.11] | 0.86 | 930 [928..932] | 47.9 [47.7..47.9] |
| 都不开 | 2,048 | 5.63 [5.63..5.63] | 1.38 | 1160 [1150..1179] | 47.6 [47.4..47.6] |
| 都开 | 512 | 3.98 [3.98..4.03] | 0.27 | 736 [735..741] | 47.7 [47.4..47.7] |
| 都开 | 1,024 | 4.25 [4.23..4.28] | 0.54 | 858 [858..863] | 47.6 [47.4..47.8] |
| 都开 | 2,048 | 4.63 [4.58..4.65] | 0.92 | 1096 [1093..1101] | 47.6 [47.5..48.1] |

- 片长只动临时那一部分：都不开时 0.39 / 0.86 / 1.38 GB，出字期间的最高实占三种片长都是 4.25 GB。片越长，一步里要算的越多，临时占的越多，读得也越快。
- 都不开：从 512 到 2,048，峰值多 0.99 GB，读提示词是 1.51 倍。相对默认的 1,024，换成 512 少 0.47 GB、慢 18%，换成 2,048 多 0.52 GB、快 25%。
- 两个开关都开以后，长片的代价变小：从 512 到 2,048 峰值只多 0.65 GB。片长 2,048 加两个开关是 4.63 GB、1096 token/秒，比默认设置（1,024、都不开：5.11 GB、930 token/秒）峰值低 0.48 GB、读提示词快 18%；和片长 512 都不开（4.64 GB、766 token/秒）峰值相当，读提示词是它的 1.43 倍。
- 两个开关花的速度在三种片长下是 4%、8%、6%（736 对 766，858 对 930，1096 对 1160）。
- 出字不随片长变，六组都在 47.6–47.9 token/秒。
- 这条提示词上，三种片长、开和不开的答复逐字相同。

### 3. 前缀缓存落盘开着和关掉

![前缀缓存落盘开着和关掉时四种组合的进程峰值和出字期间的最高实占](../../../assets/LN-0021/fig3-disk-tier.svg)

螺壳引擎默认把前缀缓存里的状态也存到磁盘上（落盘，disk tier），前面两节都是默认。带 `--prefix-disk-mb 0` 关掉落盘，四种组合各 3 次，片长 1,024，机器上没有别的测试：

| 选项 | 峰值 GB | 出字期间最高 GB | 读提示词 token/秒 | 出字 token/秒 |
|---|---:|---:|---:|---:|
| 都不开 | 5.31 [5.31..5.31] | 4.51 | 1065 [974..1066] | 49.3 [48.8..49.6] |
| 只收缓存 | 5.03 [5.03..5.12] | 4.52 | 985 [914..986] | 49.5 [48.9..49.6] |
| 只嵌入表留文件 | 4.77 [4.77..4.77] | 3.98 | 1064 [1064..1066] | 49.1 [49.1..49.2] |
| 都开 | 4.49 [4.49..4.49] | 3.98 | 984 [975..986] | 49.2 [49.2..49.3] |

- 关掉落盘，四种组合的峰值都比默认高 0.20–0.21 GB（5.31 对 5.11，5.03 对 4.82，4.77 对 4.57，4.49 对 4.28）。
- 多出来的在读完后留着的那一部分：出字期间的最高实占是 4.51–4.52 和 3.98 GB，默认是 4.25 和 3.71 GB，高 0.26–0.27 GB。
- 两个开关省的量和默认时一样：嵌入表留文件 0.54 GB，收缓存 0.28 GB，一起 0.82 GB。
- 读提示词和出字的速度与默认时后 3 次的相差在 3% 以内。

### 4. 换一条提示词

同样长度、内容不同的第二条提示词，机器上没有别的测试时每组跑 1 次：

| 选项 | 片长 | 峰值 GB | 读提示词 token/秒 | 出字 token/秒 |
|---|---:|---:|---:|---:|
| 都不开 | 1,024 | 5.11 | 1059 | 49.0 |
| 只收缓存 | 1,024 | 4.83 | 971 | 49.6 |
| 只嵌入表留文件 | 1,024 | 4.57 | 1058 | 49.3 |
| 都开 | 1,024 | 4.29 | 974 | 49.2 |
| 都不开 | 512 | 4.64 | 842 | 49.2 |
| 都不开 | 2,048 | 5.63 | 1220 | 49.1 |

- 峰值和第一条提示词相差在 0.02 GB 以内：5.11 / 4.83 / 4.57 / 4.29 对 5.11 / 4.82 / 4.57 / 4.28。
- 这 6 次的答复逐字相同。第一条提示词的 48 次（四种组合、三种片长、落盘开和关）答复也逐字相同。
- 这三行都不开的片长数据是机器空闲时的：842 / 1059 / 1220 token/秒，第 2 节里机器上有别的测试时，第一条提示词是 766 / 930 / 1160。

## 怎么测的

- **模型**：[`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp)，预测头（多 token 预测，MTP）开着。专家留在文件里映射着用，留用的上限 4 GB（`--qwen4-experts-dir`、`--qwen4-experts-gb 4`）。
- **机器**：M6 32 GB。
- **引擎**：螺壳引擎的当前主线，所有的数出自同一个可执行文件，各组只差启动参数。引擎底层的运行时是 [MLX RT](https://github.com/Keith-CY/mlx-rt) 0.3.5，建立在 [MLX](https://github.com/ml-explore/mlx) 上；本文的两个开关对应 MLX RT 里的两项改动：读提示词的步里给 MLX 的缓存另设上限（[#173](https://github.com/Keith-CY/mlx-rt/pull/173)），输入嵌入表按行从权重文件里读（[#177](https://github.com/Keith-CY/mlx-rt/pull/177)）。两个开关默认都关。
- **提示词**：合成的 364 封短邮件加一句「把每一封的主题和时间逐条列出来」，套上对话模板后是 19,990 个 token；第二条把每封邮件里的轮次号换掉，同样是 19,990 个 token。思考关掉。
- **一次测量**：新起一个引擎进程（只监听回环地址），加载模型，等 1 秒记下静止时的实占，然后把这条提示词作为进程算的第一件事发到 `/v1/chat/completions`，流式，温度 0，出 256 个 token。前缀缓存里没有这条提示词，19,990 个 token 全部现读。
- **峰值**：进程实占（`phys_footprint`）的生命期最大值（`ri_lifetime_max_phys_footprint`），答完以后、停引擎之前读，单位是十进制的 GB。「出字期间最高」是从外面每 20 毫秒看一次进程实占，取第一个 token 到最后一个 token 之间的最大值。
- **速度**：读提示词是提示词的 token 数除以发出请求到收到第一个 token 的时间；出字是第一个 token 之后的 255 个 token 除以它们用的时间。
- **次数和顺序**：四种组合各 6 次，分两轮各 3 次，每一遍里四组的先后轮换；内存的数取 6 次的中位数，速度取机器上没有别的测试的后 3 次。片长和关掉落盘的各组 3 次取中位数，第二条提示词每组 1 次。
- **答复的对比**：比流式收到的全部文字的 SHA-256。

## 怎么复现

数据在 [`data/LN-0021/`](../../../data/LN-0021/)，各文件的说明见同目录的 `README.md`。

编引擎、下模型、给引擎一个放着密钥的目录：

```bash
git clone https://github.com/luokelabs/luoke-engine
cd luoke-engine
tools/rt_build.sh    # 产物是 rt/target/release/luoke-engine

pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir models/Qwen4-35B-A3B-oQ3e-mtp

mkdir -p base experts
printf '{"auth": {"api_key": "%s"}}' "$(openssl rand -hex 16)" > base/settings.json
chmod 600 base/settings.json
```

起引擎，下面是「都开」的一组。专家的文件在第一次这样加载模型时写进 `--qwen4-experts-dir`，这一次不算数，停掉再起一次：

```bash
rt/target/release/luoke-engine serve --base-path "$PWD/base" --model-dir "$PWD/models" \
  --host 127.0.0.1 --port 8080 --memory-guard-gb 0 \
  --qwen4-experts-dir "$PWD/experts" --qwen4-experts-gb 4 \
  --qwen4-embedding-in-files --prompt-mlx-cache-mb 64
```

去掉最后一行的一个或两个开关，是四种组合里的另外三种。换片长加 `--prefill-step-size 512` 或 `2048`，关掉落盘加 `--prefix-disk-mb 0`。

另开一个终端，在同一个目录下把下面的脚本存成 `measure.py`，用 `python3 measure.py $(pgrep -n luoke-engine)` 运行。它加载模型、发那条提示词，打出静止时的实占、读提示词的速度和峰值：

```python
import ctypes, http.client, json, struct, sys, time

PID, PORT, MODEL = int(sys.argv[1]), 8080, "Qwen4-35B-A3B-oQ3e-mtp"
KEY = json.load(open("base/settings.json"))["auth"]["api_key"]
HEAD = {"Content-Type": "application/json", "Authorization": "Bearer " + KEY}

def footprint_gb(index):  # rusage_info_v4: 7 = phys_footprint, 28 = ri_lifetime_max_phys_footprint
    buf = ctypes.create_string_buffer(296)
    ctypes.CDLL("/usr/lib/libproc.dylib").proc_pid_rusage(PID, 4, buf)
    return struct.unpack_from("Q", buf, 16 + 8 * index)[0] / 1e9

def post(path, body):
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=1800)
    conn.request("POST", path, json.dumps(body).encode(), HEAD)
    return conn.getresponse()

post(f"/v1/models/{MODEL}/load", {}).read()
time.sleep(1)
print("idle GB", round(footprint_gb(7), 2))

mails = "".join(f"第 0 轮第 {i} 封：发件人 user{i}@example.com，主题「合成邮件 {i}」，"
                f"正文说会议改到下午 {i % 5 + 1} 点，请带上第 {i} 号材料。\n" for i in range(1, 365))
body = {"model": MODEL, "stream": True, "stream_options": {"include_usage": True},
        "max_tokens": 256, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "user", "content": "先看这些邮件：\n" + mails + "把每一封的主题和时间逐条列出来。"}]}
start, first, usage = time.perf_counter(), None, None
for line in post("/v1/chat/completions", body):
    if not line.startswith(b"data: {"):
        continue
    event = json.loads(line[6:])
    usage = event.get("usage") or usage
    if first is None and any((c.get("delta") or {}).get("content") for c in event.get("choices", [])):
        first = time.perf_counter() - start
print("prompt tokens", usage["prompt_tokens"], "prefill tokens/s", round(usage["prompt_tokens"] / first))
print("peak GB", round(footprint_gb(28), 2))
```

每量一次都停掉引擎、新起一个。第二条提示词是把脚本里的「第 0 轮」换成「第 1 轮」。

## 局限

- 只有一台机器（M6 32 GB）、一个模型、一个提示词长度（19,990 token）；提示词更长或更短时三部分各占多少没有量。
- 两条提示词都是合成的，结构相同；答复的对比只在这两条上，每次 256 个 token、温度 0。
- `--prompt-mlx-cache-mb` 只量了 64 一个值。
- 片长一节每组 3 次，是在机器上轮流跑着另一项测试时测的；第二条提示词每组 1 次。
- 所有的数都是单条请求；几条请求同时读提示词时的峰值没有量。
- 计数的各次之前专家文件都已经被读过；开机后第一次从盘上读专家时的速度没有量。

## 变更记录

- 2026-12-28：首次发布。
- 2026-12-28：副标题的「答案不变」补上条件「片长固定时」；嵌入表留文件省的量由「每一格都少 0.54 GB」改为 0.53–0.58 GB（加载后的实占少 0.54 GB）；结论里写明峰值是进程实占，不含映射着的专家文件页。
- 2026-12-28：压缩摘要和结论；术语首次出现时括注通用说法；图上的「格」「遍」改成「组配置」「次」。
- 2026-12-29：改在螺壳引擎上重新测量，数字全部更新；去掉引擎里没有的几项实验。
