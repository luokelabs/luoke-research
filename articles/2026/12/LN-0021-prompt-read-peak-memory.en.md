---
id: LN-0021
title: "Why does a 20,000-token prompt cost nearly 2 GB of extra memory?"
subtitle: "Luoke Engine with Qwen4-35B-A3B on an M6 32 GB: two switches cut the peak footprint from 5.11 to 4.28 GB, with prefill 8% slower and identical responses."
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
lang: en
summary: "On an M6 32 GB, Luoke Engine running Qwen4-35B-A3B goes from an idle process footprint of 3.18 GB to a peak of 5.11 GB while it prefills one prompt of about 20,000 tokens. Two switches, keeping the input embedding table in the weight files and capping MLX's buffer cache during prefill, bring the peak down to 4.28 GB. With experts memory-mapped and a chunk size of 1,024, prefill is 8% slower and the responses to two prompts are identical."
---

> A model engineering note from Luoke Labs, following [Where the memory goes when a Mac runs a local model on MLX](LN-0006-mlx-memory-long-prompts-and-unload.en.md) and [Qwen4-35B-A3B under 6 GB: experts stay on the SSD](LN-0007-qwen4-35b-experts-on-ssd.en.md). With the experts kept on disk, [Luoke Engine](https://github.com/luokelabs/luoke-engine) (`luoke-engine`) idles at 3.18 GB after loading the model, and its memory is highest during the prefill of a long prompt. This note answers three questions: what makes up that peak, how much each of two switches saves and what it costs in speed, and how chunk size trades peak memory against prefill speed. The two switches are implemented in the underlying runtime, MLX RT ([#173](https://github.com/Keith-CY/mlx-rt/pull/173), [#177](https://github.com/Keith-CY/mlx-rt/pull/177)).

## Conclusions

- **Prefilling one 19,990-token prompt raises the process footprint (`phys_footprint`) from 3.18 to 5.11 GB, and 0.86 GB of the extra 1.93 GB is held only while the prompt is being prefilled.** This is on an M6 32 GB with experts memory-mapped and a chunk size of 1,024. The other 1.07 GB stays after prefill: the request's state and the prefix cache. Mapped pages of the expert files do not count toward the process footprint.
- **With both switches on, the peak drops from 5.11 to 4.28 GB, prefill is 8% slower, and the responses are identical.** Keeping the embedding table in the weight files saves 0.54 GB, capping MLX's buffer cache at 64 MB during prefill saves 0.29 GB, and the two savings add up. Prefill goes from 1058 to 969 tokens/s; decoding runs at 49.3 versus 47.9 tokens/s with overlapping ranges. All four combinations give the same response on each of two prompts.
- **A chunk size of 2,048 with both switches peaks at 4.63 GB, 0.48 GB below the default configuration (1,024, neither switch), and prefills 18% faster.** Measured in the same session, that is 1096 versus 930 tokens/s. For the lowest peak, a chunk size of 512 with both switches gives 3.98 GB at 736 tokens/s.

## Data

Terms: "neither" is Luoke Engine's default. "Cache cap" is `--prompt-mlx-cache-mb 64`: during prefill steps MLX keeps at most 64 MB of freed buffers for reuse, and decode-only steps are not affected. "Table in files" is `--qwen4-embedding-in-files`: the input embedding table (token id to first hidden state) is not loaded into memory, and each step reads only the rows it needs from the weight files. The peak is the lifetime maximum of the process footprint, in decimal GB. Brackets give the minimum and maximum across runs.

### 1. Where the peak comes from, and what each switch saves

![Peak process footprint of the four combinations on an M6 32 GB for a 19,990-token prompt, split into idle after loading, kept after prefill and transient during prefill](../../../assets/LN-0021/fig1-combinations-en.svg)

Each run starts a fresh engine and sends the prompt as the first thing the process computes, generating 256 tokens. Three points in time split the peak into three parts: the footprint after loading and before any request (idle); the highest footprint while decoding minus idle, which is what stays after prefill; and the peak minus the highest footprint while decoding, which is transient during prefill. Chunk size 1,024, 6 runs per configuration.

| Switches | Idle GB | Kept after prefill GB | Transient during prefill GB | Peak GB |
|---|---:|---:|---:|---:|
| neither | 3.18 | 1.07 | 0.86 | 5.11 [5.11..5.11] |
| cache cap only | 3.17 | 1.08 | 0.57 | 4.82 [4.72..4.83] |
| table in files only | 2.64 | 1.07 | 0.86 | 4.57 [4.57..4.57] |
| both | 2.63 | 1.08 | 0.57 | 4.28 [4.23..4.30] |

- With neither switch, prefill adds 1.93 GB to the process: 1.07 GB stays after prefill and 0.86 GB is released when it ends.
- Keeping the table in files reduces the idle part by 0.54 GB. The weights the engine reports go from 3,071,495,096 to 2,531,150,776 bytes, and the 540,344,320-byte difference is exactly that table. The peak falls by the same 0.54 GB (5.11 → 4.57).
- The cache cap reduces the transient part, from 0.86 to 0.57 GB, and the peak by 0.29 GB (5.11 → 4.82). While a chunk is prefilled, the buffers each layer frees normally stay in MLX's cache for reuse and count toward the peak along with the buffers in use; with a 64 MB cap they are returned as soon as they are freed.
- The two are independent: together they save 0.83 GB (5.11 → 4.28), the sum of the individual savings.
- In the two configurations without the cache cap, the peak varies by less than 0.01 GB over 6 runs; with the cap the ranges are wider (4.72–4.83 and 4.23–4.30 GB).

Speed is taken from the last 3 of the 6 runs, when nothing else was running on the machine:

| Switches | Prefill tokens/s | Decoding tokens/s |
|---|---:|---:|
| neither | 1058 [1050..1065] | 49.3 [48.1..49.5] |
| cache cap only | 958 [946..967] | 48.4 [45.1..48.8] |
| table in files only | 1048 [1044..1050] | 48.5 [48.4..48.6] |
| both | 969 [943..975] | 47.9 [46.3..48.9] |

- The cache cap slows prefill by 9% (1058 → 958) and both switches together by 8% (969); the table in files alone costs 1% (1048).
- Decoding is between 47.9 and 49.3 tokens/s in all four configurations, with overlapping ranges.
- During the first 3 runs the machine was taking turns with another benchmark, and prefill ran at 930 / 857 / 932 / 858 tokens/s, 11–12% below the last 3 runs. The relation between the four is the same: the two configurations with the cache cap are 8% slower, and the table in files costs nothing.

### 2. Chunk size: peak memory against prefill speed

![Peak process footprint and prefill speed with neither and both switches at chunk sizes 512, 1,024 and 2,048](../../../assets/LN-0021/fig2-chunk-size-en.svg)

Luoke Engine prefills a long prompt in chunks of 1,024 tokens (`--prefill-step-size`). Here the same prompt is prefilled with chunk sizes of 512 and 2,048, with neither and both switches, 3 runs each. This set was measured while the machine was taking turns with another benchmark; the two 1,024 rows are the first 3 runs of the previous section, from the same session, so the rows of the table are comparable with each other. In that session the default configuration prefills at 930 tokens/s, 12% below the 1058 measured on the idle machine.

| Switches | Chunk size | Peak GB | Transient during prefill GB | Prefill tokens/s | Decoding tokens/s |
|---|---:|---:|---:|---:|---:|
| neither | 512 | 4.64 [4.64..4.64] | 0.39 | 766 [729..768] | 47.8 [47.5..47.9] |
| neither | 1,024 | 5.11 [5.11..5.11] | 0.86 | 930 [928..932] | 47.9 [47.7..47.9] |
| neither | 2,048 | 5.63 [5.63..5.63] | 1.38 | 1160 [1150..1179] | 47.6 [47.4..47.6] |
| both | 512 | 3.98 [3.98..4.03] | 0.27 | 736 [735..741] | 47.7 [47.4..47.7] |
| both | 1,024 | 4.25 [4.23..4.28] | 0.54 | 858 [858..863] | 47.6 [47.4..47.8] |
| both | 2,048 | 4.63 [4.58..4.65] | 0.92 | 1096 [1093..1101] | 47.6 [47.5..48.1] |

- Chunk size changes only the transient part: 0.39 / 0.86 / 1.38 GB with neither switch, while the highest footprint during decoding is 4.25 GB at all three sizes. A larger chunk computes more per step, so it needs more transient memory and prefills faster.
- With neither switch, going from 512 to 2,048 raises the peak by 0.99 GB and makes prefill 1.51 times as fast. Relative to the default of 1,024, a chunk size of 512 saves 0.47 GB and is 18% slower; 2,048 costs 0.52 GB and is 25% faster.
- With both switches on, large chunks cost less: from 512 to 2,048 the peak rises by only 0.65 GB. A chunk size of 2,048 with both switches gives 4.63 GB at 1096 tokens/s, a 0.48 GB lower peak and 18% faster prefill than the default configuration (1,024, neither: 5.11 GB at 930 tokens/s). Its peak matches a chunk size of 512 with neither switch (4.64 GB at 766 tokens/s), with prefill 1.43 times as fast.
- The two switches cost 4%, 8% and 6% of prefill speed at the three chunk sizes (736 versus 766, 858 versus 930, 1096 versus 1160).
- Decoding does not depend on chunk size: all six configurations are between 47.6 and 47.9 tokens/s.
- On this prompt the responses are identical across the three chunk sizes, with and without the switches.

### 3. Prefix cache disk tier on and off

![Peak process footprint and highest footprint while decoding for the four combinations with the prefix cache disk tier on and off](../../../assets/LN-0021/fig3-disk-tier-en.svg)

By default Luoke Engine also stores prefix cache state on disk (the disk tier); the two sections above use the default. With `--prefix-disk-mb 0` the disk tier is off. The four combinations, 3 runs each, chunk size 1,024, nothing else running on the machine:

| Switches | Peak GB | Highest while decoding GB | Prefill tokens/s | Decoding tokens/s |
|---|---:|---:|---:|---:|
| neither | 5.31 [5.31..5.31] | 4.51 | 1065 [974..1066] | 49.3 [48.8..49.6] |
| cache cap only | 5.03 [5.03..5.12] | 4.52 | 985 [914..986] | 49.5 [48.9..49.6] |
| table in files only | 4.77 [4.77..4.77] | 3.98 | 1064 [1064..1066] | 49.1 [49.1..49.2] |
| both | 4.49 [4.49..4.49] | 3.98 | 984 [975..986] | 49.2 [49.2..49.3] |

- With the disk tier off, every combination peaks 0.20–0.21 GB higher than the default (5.31 versus 5.11, 5.03 versus 4.82, 4.77 versus 4.57, 4.49 versus 4.28).
- The difference is in the part kept after prefill: the highest footprint while decoding is 4.51–4.52 and 3.98 GB, against 4.25 and 3.71 GB by default, 0.26–0.27 GB higher.
- The switches save as much as they do by default: 0.54 GB for the table in files, 0.28 GB for the cache cap, 0.82 GB together.
- Prefill and decoding speeds are within 3% of the last 3 default runs.

### 4. A second prompt

A second prompt of the same length with different content, one run per configuration, with nothing else running on the machine:

| Switches | Chunk size | Peak GB | Prefill tokens/s | Decoding tokens/s |
|---|---:|---:|---:|---:|
| neither | 1,024 | 5.11 | 1059 | 49.0 |
| cache cap only | 1,024 | 4.83 | 971 | 49.6 |
| table in files only | 1,024 | 4.57 | 1058 | 49.3 |
| both | 1,024 | 4.29 | 974 | 49.2 |
| neither | 512 | 4.64 | 842 | 49.2 |
| neither | 2,048 | 5.63 | 1220 | 49.1 |

- The peaks are within 0.02 GB of the first prompt's: 5.11 / 4.83 / 4.57 / 4.29 versus 5.11 / 4.82 / 4.57 / 4.28.
- These 6 runs give identical responses. So do the 48 runs on the first prompt (four combinations, three chunk sizes, disk tier on and off).
- The three rows with neither switch give chunk-size numbers on an idle machine: 842 / 1059 / 1220 tokens/s. In section 2, with another benchmark on the machine, the first prompt ran at 766 / 930 / 1160.

## Method

- **Model**: [`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ3e-mtp), with the multi-token prediction (MTP) head on. The experts are kept on disk and memory-mapped, with at most 4 GB of them retained (`--qwen4-experts-dir`, `--qwen4-experts-gb 4`).
- **Machine**: M6 32 GB.
- **Engine**: Luoke Engine, current main. Every number comes from the same binary; configurations differ only in the flags it is started with. The engine's underlying runtime is [MLX RT](https://github.com/Keith-CY/mlx-rt) 0.3.5, built on [MLX](https://github.com/ml-explore/mlx). The two switches map to two changes in MLX RT: a separate MLX cache limit during prefill steps ([#173](https://github.com/Keith-CY/mlx-rt/pull/173)) and an input embedding table read row by row from the weight files ([#177](https://github.com/Keith-CY/mlx-rt/pull/177)). Both switches are off by default.
- **Prompts**: 364 short synthetic emails followed by a request to list the subject and time of each one, 19,990 tokens after the chat template. The second prompt changes the round number in every email and is also 19,990 tokens. Thinking is off.
- **One run**: start a new engine process (listening on the loopback address only), load the model, wait 1 second and record the idle footprint, then send the prompt to `/v1/chat/completions` as the first thing the process computes, streaming, at temperature 0, for 256 tokens. The prompt is not in the prefix cache, so all 19,990 tokens are prefilled.
- **Peak**: the lifetime maximum of the process footprint (`phys_footprint`, `ri_lifetime_max_phys_footprint`), read after the response and before the engine is stopped, in decimal GB. "Highest while decoding" samples the process footprint from outside every 20 ms and takes the maximum between the first and the last token.
- **Speed**: prefill speed is the number of prompt tokens divided by the time from sending the request to the first token; decoding speed is the 255 tokens after the first divided by the time they take.
- **Runs and order**: 6 runs for each of the four combinations, in two sessions of 3, with the order of the four rotated between rounds. Memory numbers are the median of 6 runs; speed is from the last 3, when nothing else was running on the machine. The chunk-size and disk-tier-off configurations report the median of 3 runs, and the second prompt has one run per configuration.
- **Response comparison**: the SHA-256 of all the streamed text.

## Reproduce

The data is in [`data/LN-0021/`](../../../data/LN-0021/); the `README.md` there describes each file.

Build the engine, download the model, and give the engine a directory that holds its API key:

```bash
git clone https://github.com/luokelabs/luoke-engine
cd luoke-engine
tools/rt_build.sh    # builds rt/target/release/luoke-engine

pip install huggingface_hub
hf download mlx-community/Qwen4-35B-A3B-oQ3e-mtp --local-dir models/Qwen4-35B-A3B-oQ3e-mtp

mkdir -p base experts
printf '{"auth": {"api_key": "%s"}}' "$(openssl rand -hex 16)" > base/settings.json
chmod 600 base/settings.json
```

Start the engine; this is the configuration with both switches. The expert files are written to `--qwen4-experts-dir` the first time the model is loaded this way, so discard that run: stop the engine and start it again.

```bash
rt/target/release/luoke-engine serve --base-path "$PWD/base" --model-dir "$PWD/models" \
  --host 127.0.0.1 --port 8080 --memory-guard-gb 0 \
  --qwen4-experts-dir "$PWD/experts" --qwen4-experts-gb 4 \
  --qwen4-embedding-in-files --prompt-mlx-cache-mb 64
```

Dropping one or both switches on the last line gives the other three combinations. For another chunk size add `--prefill-step-size 512` or `2048`; to turn the disk tier off add `--prefix-disk-mb 0`.

In another terminal, in the same directory, save the script below as `measure.py` and run `python3 measure.py $(pgrep -n luoke-engine)`. It loads the model, sends the prompt, and prints the idle footprint, the prefill speed and the peak:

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

Stop the engine and start a new one for every measurement. For the second prompt, change `第 0 轮` in the script to `第 1 轮`.

## Limitations

- One machine (M6 32 GB), one model and one prompt length (19,990 tokens); how the three parts change with longer or shorter prompts was not measured.
- Both prompts are synthetic and share a structure; responses were compared only on these two, at 256 tokens and temperature 0.
- `--prompt-mlx-cache-mb` was measured at a single value, 64.
- The chunk-size set has 3 runs per configuration, measured while the machine was taking turns with another benchmark; the second prompt has one run per configuration.
- Every number is for a single request; the peak with several requests in prefill at once was not measured.
- The expert files had already been read before every counted run; prefill speed on the first read from disk after a reboot was not measured.

## Changelog

- 2026-12-28: first published.
- 2026-12-28: the subtitle's "answers unchanged" now carries its condition, a fixed chunk size; the saving from the table in files reads 0.53–0.58 GB (0.54 GB of the footprint after loading) instead of "0.54 GB in every cell"; the conclusions state that the peak is the process footprint, without the mapped pages of the expert files.
- 2026-12-28: shortened the summary and conclusions; English text rewritten with standard terminology.
- 2026-12-29: re-measured on Luoke Engine and updated every number; dropped the experiments the engine has no switch for.
