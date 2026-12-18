---
id: LN-0003
title: "Mistral 嵌入对比 EmbeddingGemma 2"
subtitle: "M2 16 GB 六组中英文图文检索：Mistral 文本检索落后且慢约 3 倍，图片多数落后，中文扫描件 0.771 对 0.317"
date: 2026-12-01
updated: 2026-12-01
type: 对比评测
category: model-testing
confidence: 初步
topics: [Model evaluation]
models: [Mistral-Multimodal-Embed-1B, embeddinggemma-2]
hardware: M2 16 GB
sources:
  - https://huggingface.co/mistralai/Mistral-Multimodal-Embed-1B
  - https://huggingface.co/nativ-community/Mistral-Multimodal-Embed-1B-bf16
  - https://mistral.ai/news/mistral-multimodal-embed
  - https://huggingface.co/google/embeddinggemma-2
  - https://github.com/Blaizzy/mlx-vlm
supersedes: []
datasets: [miracl-zh, t2-zh, miracl-en, xm3600-zh, mvision-zh, vidore-en]
cover: ../../../assets/LN-0003/cover.svg
ogLine: Six retrieval benchmarks on an M2 16 GB Mac mini
ogDescription: 在 M2 16 GB 上用六组中英文文本、照片、截图和 PDF 做了检索对比。中文扫描 PDF 页上，Mistral 是 0.771，EmbeddingGemma 2 是 0.317。
lang: zh
summary: "在 16 GB Mac mini（M2）上用 6 组中英文文本、照片、截图和 PDF 公开检索集，将 Mistral Multimodal Embed 1B 与 EmbeddingGemma 2 做纯向量检索对比：文本检索 Mistral 明显落后且慢约 3 倍、多占约 2 GB 内存；图片检索互有胜负，Mistral 仅在中文扫描 PDF 页上大幅领先（nDCG@10 0.771 对 0.317），整体不足以替代或单独加挂。"
---

> 螺壳（Luoke）是一款运行在 Mac 本地的应用集合，螺壳搜索需要把本机的文档、截图、照片和录音放进同一个向量空间里。Mistral 发布开源的 [Mistral Multimodal Embed 1B](https://huggingface.co/mistralai/Mistral-Multimodal-Embed-1B)（Apache-2.0，1.24B）后，社区很关注它能否替代或补强端侧嵌入模型。但官方模型卡只公布了图片与视频检索成绩，没有文本检索分数。我们在 16 GB 的 Apple 芯片 Mac 上，把它和螺壳当前使用的 [EmbeddingGemma 2](https://huggingface.co/google/embeddinggemma-2) 放在同一批 6 组中英文题集上做了端到端纯向量实测。

## 结论

- **文本检索不能替代，且更慢、更占内存**：在中文维基（`miracl-zh`）、中文长网页（`t2-zh`）和英文维基（`miracl-en`）三组文本检索上，Mistral Multimodal Embed 1B 的 `nDCG@10` 分别为 **0.500 / 0.478 / 0.607**，明显低于 EmbeddingGemma 2 的 **0.854 / 0.766 / 0.832**；同时文本吞吐慢约 **3 倍**（中文短段 4.83 对 16.33 条/秒），且因文图双塔必须整包加载，纯文本场景进程峰值内存达 **4.04–5.20 GiB**（EmbeddingGemma 2 仅加载文本部分为 **2.41–3.81 GiB**）。
- **图片与文档页有输有赢，中文扫描 PDF 出现剧烈反转**：在照片（`xm3600-zh`，0.862 对 0.897）、中文网页截图（`mvision-zh` PNG 子集，0.543 对 0.754）和英文 PDF 页（`vidore-en`，0.402 对 0.502）上，EmbeddingGemma 2 仍保持领先；但到了中文扫描 PDF 页（`mvision-zh` PDF 子集），Mistral 反超至 **0.771**（Top-1 达 **0.624**），而 EmbeddingGemma 2 骤降至 **0.317**（Top-1 仅 **0.071**），且 Mistral 处理文档页更快（2.33–2.95 对 1.39 张/秒）、内存峰值更低（3.72–4.20 对 4.80–6.58 GiB）。
- **工程决策：不替换，也不为图片单独加挂第二套模型**：Mistral 不支持音频、不能像统一嵌入模型那样把文图音压进同一向量空间；若只为图片另挂一套，每次搜索都要用它的文本塔重算查询向量、多存一套 1024 维索引、多常驻 2.3 GB 权重并改造跨空间排序融合，而扫描件在本地搜索里本就有 OCR 文字链路兜底。更值得跟进的发现是 EmbeddingGemma 2 在中文扫描页上的弱项——下一步先尝试提高扫描页的视觉 token 上限（当前为 280），比引入第二个模型便宜得多。

## 数据

完整原始指标与子集细分见 [benchmarks.csv](../../../data/LN-0003/benchmarks.csv)。下面先对比两个模型的架构边界，再给出 6 组检索质量与 M2 16 GB 上的速度、内存实测。

### 架构与规格对比

| 维度 | EmbeddingGemma 2 | Mistral Multimodal Embed 1B |
|---|---|---|
| 参数规模 | 740M（文本 270M + 视觉 170M + 音频 300M，可按需只载文本） | 1.24B（文本 783M + 视觉 409M + 视频 50M，全量加载） |
| 磁盘体积（bf16） | 1.4 GB（MLX 打包约 1.5 GB） | 2.3 GB（官方 bf16 2.48 GB；8-bit 1.75 GB） |
| 支持模态 | 文本、图片、视频、音频（支持单条混合输入） | 文本、图片、视频（双塔，单次只能输入一种，无音频） |
| 向量维度 | 768（支持 MRL 截短至 512 / 256 / 128） | 1024（固定维度，不可截短） |
| 输入上限 | 8,192 token 共用 | 文本无固定上限（本测截断 2,048）；图片默认长边 448 px |

从架构上看，两者的目标并不相同：Mistral Multimodal Embed 1B 是典型的 CLIP 类图文对比双塔，文本塔是围着图片与视频描述训练出来的；EmbeddingGemma 2 则是面向统一向量空间的多模态嵌入模型，同时覆盖文本检索、图片与音频。

### 纯向量检索质量（6 组公开集，无 BM25 / 无 OCR）

![EmbeddingGemma 2 与 Mistral Multimodal Embed 1B 纯向量检索 nDCG@10 对比](../../../assets/LN-0003/fig1-retrieval-ndcg.svg)

| 题集 | 语料规模 / 题数 | 模型 | Top-1 | Top-10 | nDCG@10 | Recall@10 |
|---|---|---|---:|---:|---:|---:|
| `miracl-zh`（中文维基） | 2,500 段 / 135 题 | EmbeddingGemma 2 | 0.778 | 1.000 | 0.854 | 0.976 |
| `miracl-zh`（中文维基） | 2,500 段 / 135 题 | Mistral 1B | 0.400 | 0.815 | 0.500 | 0.634 |
| `t2-zh`（中文长网页） | 5,000 段 / 270 题 | EmbeddingGemma 2 | 0.833 | 0.930 | 0.766 | 0.832 |
| `t2-zh`（中文长网页） | 5,000 段 / 270 题 | Mistral 1B | 0.552 | 0.781 | 0.478 | 0.543 |
| `miracl-en`（英文维基） | 2,000 段 / 90 题 | EmbeddingGemma 2 | 0.711 | 1.000 | 0.832 | 0.966 |
| `miracl-en`（英文维基） | 2,000 段 / 90 题 | Mistral 1B | 0.456 | 0.900 | 0.607 | 0.783 |
| `xm3600-zh`（中文找照片） | 1,500 张 / 270 题 | EmbeddingGemma 2 | 0.822 | 0.963 | 0.897 | 0.963 |
| `xm3600-zh`（中文找照片） | 1,500 张 / 270 题 | Mistral 1B | 0.774 | 0.952 | 0.862 | 0.952 |
| `mvision-zh` 全部 | 2,000 页 / 170 题 | EmbeddingGemma 2 | 0.318 | 0.818 | 0.493 | 0.747 |
| `mvision-zh` 全部 | 2,000 页 / 170 题 | Mistral 1B | 0.494 | 0.894 | 0.671 | 0.848 |
| └ `mvision-zh` 网页截图子集 | 56 题 | EmbeddingGemma 2 | 0.571 | 0.982 | 0.754 | 0.955 |
| └ `mvision-zh` 网页截图子集 | 56 题 | Mistral 1B | 0.357 | 0.786 | 0.543 | 0.762 |
| └ `mvision-zh` 扫描 PDF 子集 | 85 题 | EmbeddingGemma 2 | 0.071 | 0.671 | 0.317 | 0.659 |
| └ `mvision-zh` 扫描 PDF 子集 | 85 题 | Mistral 1B | 0.624 | 0.929 | 0.771 | 0.912 |
| └ `mvision-zh` 混合子集（PDF + 截图） | 29 题 | EmbeddingGemma 2 | 0.552 | 0.931 | 0.505 | 0.605 |
| └ `mvision-zh` 混合子集（PDF + 截图） | 29 题 | Mistral 1B | 0.379 | 1.000 | 0.623 | 0.826 |
| `vidore-en`（英文 PDF 抽样） | 2,500 页 / 135 题 | EmbeddingGemma 2 | 0.519 | 0.889 | 0.502 | 0.536 |
| `vidore-en`（英文 PDF 抽样） | 2,500 页 / 135 题 | Mistral 1B | 0.400 | 0.785 | 0.402 | 0.456 |

有三个细节值得拆开看：

1. **纯文本上的代差是结构性的**：在三组文本题集里，无论简单题还是 BM25 漏掉的难例，Mistral 的 `nDCG@10` 都落后 0.22–0.35。以 `miracl-zh` 中 BM25 未命中前 10 的 67 道语义难题为例，EmbeddingGemma 2 拿到 `nDCG@10` 0.826（Top-10 命中率 1.000），Mistral 为 0.427（Top-10 命中率 0.716）。这印证了官方模型卡的定位：它的文本塔为图文对齐服务，不适合承担文档段落检索。
2. **`mvision-zh` 拆开看才能看懂全貌**：只看 `mvision-zh` 汇总分，Mistral（0.671）似乎大幅领先 EmbeddingGemma 2（0.493）。但拆开子集后会出现截然相反的两面：在 56 道网页截图题上，EmbeddingGemma 2 领先 0.21（0.754 对 0.543）；在 85 道无文字层扫描 PDF 题上，EmbeddingGemma 2 的 Top-1 跌到 0.071（`nDCG@10` 0.317），而 Mistral 保持 0.624（`nDCG@10` 0.771）。两个子集原本来自同一份 `nvidia/miracl-vision` 中文维基页面集，差异在于前者以 PNG 缩放至长边 ≤1536 px，后者合并为无文字层 PDF 后再以 1400 px 宽渲染，两者在 EmbeddingGemma 2 下都受限于 `max_soft_tokens=280`。这为后续优化指明了低成本方向——先做视觉 token 预算与渲染消融，而不是急着加第二个模型。
3. **英文 PDF 三个领域一致**：在 `vidore-en` 的金融（0.514 对 0.388）、人力（0.533 对 0.439）和工业（0.460 对 0.380）三个子领域上，EmbeddingGemma 2 均领先 0.08–0.13。

### 速度与内存占用（M2 16 GB）

![EmbeddingGemma 2 与 Mistral Multimodal Embed 1B 在 M2 16 GB 上的吞吐与进程峰值内存对比](../../../assets/LN-0003/fig2-speed-memory.svg)

| 指标 | EmbeddingGemma 2 | Mistral Multimodal Embed 1B |
|---|---:|---:|
| 查询文本吞吐（条/秒） | 237–247（纯文）/ 62–126（全模型） | 26–108 |
| `miracl-zh` 中文短段（条/秒） | 16.33 | 4.83 |
| `miracl-en` 英文短段（条/秒） | 32.93 | 11.50 |
| `xm3600-zh` 照片（张/秒） | 3.34 | 3.49 |
| `mvision-zh` 截图与扫描页（张/秒） | 1.39 | 2.33 |
| `vidore-en` 英文 PDF 页（张/秒） | 1.39 | 2.95 |
| 纯文本组进程峰值内存（GiB） | 2.41–3.81 | 4.04–5.20 |
| 图片与文档组进程峰值内存（GiB） | 4.80（照片）/ 6.52–6.58（文档页） | 3.72–4.20 |

速度与内存的权衡恰好和任务分工镜像对应：
- **纯文本（16 GB 档 Mac 最核心的日常场景）**：EmbeddingGemma 2 可以卸载视觉与音频模块，只加载 270M 文本塔，短段吞吐快 **2.9–3.4 倍**，进程峰值内存压在 **2.41–3.81 GiB**；Mistral 的文本塔本身 783M 且始终与视觉塔一起加载，内存升至 **4.04–5.20 GiB**。
- **图片与文档页**：Mistral 固定把图片长边缩到 448 px 过独立视觉塔，反过来在截图与 PDF 页上比 EmbeddingGemma 2 快 **1.7–2.1 倍**，峰值内存也稳定在 **3.72–4.20 GiB**（EmbeddingGemma 2 在 280 视觉 token + 8 张一批下峰值到 **6.52–6.58 GiB**）。

## 怎么测的

- **硬件与软件**：Apple M2 16 GB Mac mini，macOS 26.4.1；Python 独立虚拟环境，`mlx 0.32.5`、`mlx-vlm` 开发分支 `c745aa7065`（已合入 `mistral_contrastive` 实现）、`transformers 5.24.1`，不装 PyTorch，全部使用 pip wheel。MLX 缓冲上限统一设为 512 MiB（`mx.set_cache_limit(512 * 2**20)`）。
- **模型版本与加载安全检查**：
  - `EmbeddingGemma 2`：`google/embeddinggemma-2`（revision `914f7f8`）。按螺壳搜索口径：查询加前缀 `task: search result | query: `，文档加前缀 `title: none | text: `；文本截断 2,048 token、batch 16；图片走 chat template、batch 8（照片 `max_soft_tokens=140`，截图与 PDF 页 `280`）。纯文本集只加载文本部分，图片集加载完整模型。
  - `Mistral Multimodal Embed 1B`：官方仓库 `mistralai/Mistral-Multimodal-Embed-1B`（`4d0e936`）带有 4 个 `.py` 文件并在配置里使用 `auto_map`，需要 `trust_remote_code=True` 才能加载。出于本地模型目录不执行远端代码的原则，实测采用社区 MLX bf16 转换版 `nativ-community/Mistral-Multimodal-Embed-1B-bf16`（`625384b`，注明转自 `4d0e936`），目录内无 `.py` 与 `auto_map`，以 `trust_remote_code=False` 加载；文本不加提示词、截断 2,048 token、batch 16；图片使用模型自带预处理器（保持宽高比，长边缩至 448 px）、batch 8。
- **转换版与官方对齐核对**：取 Mistral 官方示例笔记本里的 27 张示例图，对比 MLX bf16 版与官方 PyTorch 笔记本打印的参考结果：27 张图的零样本 Top-1 分类 **27/27 全部一致**，最大概率差 **1.6 个百分点**；以图搜图的前 4 个余弦相似度相差不超过 **0.001**（MLX：0.562 / 0.561 / 0.561 / 0.557，官方参考：0.563 / 0.562 / 0.561 / 0.557）。
- **图片预处理与抽样**：两模型拿到完全相同的输入图片——照片长边 ≤1024 px（JPEG quality 90），截图长边 ≤1536 px（PNG），PDF 页用 `pypdfium2` 渲染成 1400 px 宽（PNG）。`vidore-en` 原始共 8,773 页，在 16 GB 机器上保留全部 600 页已标注页后，按固定种子 `20261109` 随机补齐至 2,500 页。
- **评分与计时**：仅算有答案的题，纯 L2 归一化余弦相似度全库排序，计算 Top-1、Top-10、`nDCG@10`（增益 $2^g - 1$）与 `Recall@10`。每个（模型，题集）组合都在独立进程中运行，预热 1 批不计入耗时，模型加载时间单独记录（2–5 秒），进程峰值内存取自 `/usr/bin/time -l` 的 `peak memory footprint`。

## 怎么复现

在 Apple Silicon Mac（16 GB 及以上内存、Python 3.11+）上，创建独立环境并安装 MLX 依赖（需包含 `mistral_contrastive` 的 `mlx-vlm` 提交）：

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install mlx==0.32.5 transformers==5.24.1 numpy pillow pypdfium2 huggingface_hub
pip install "git+https://github.com/Blaizzy/mlx-vlm.git@c745aa7065"
```

下载权重（均为 Apache-2.0 或公开可下，且均以 `trust_remote_code=False` 加载）：

```bash
huggingface-cli download google/embeddinggemma-2 --revision 914f7f8
huggingface-cli download nativ-community/Mistral-Multimodal-Embed-1B-bf16 --revision 625384b
```

两模型最小嵌入调用示例（统一设 512 MiB MLX 缓存上限）：

```python
import mlx.core as mx
import numpy as np
from mlx_vlm import load

mx.set_cache_limit(512 * 2**20)

# Mistral Multimodal Embed 1B (MLX bf16, trust_remote_code=False)
m_model, m_proc = load("nativ-community/Mistral-Multimodal-Embed-1B-bf16", trust_remote_code=False)
enc = m_proc.tokenizer(["query text"], padding=True, truncation=True, max_length=2048, return_tensors="np")
q_vec = m_model.get_text_features(mx.array(enc["input_ids"]), mx.array(enc["attention_mask"]))
mx.eval(q_vec)

# EmbeddingGemma 2 (with retrieval prompts)
g_model, g_proc = load("google/embeddinggemma-2")
g_enc = g_proc.tokenizer(
    ["task: search result | query: query text"],
    padding=True, truncation=True, max_length=2048, return_tensors="np",
)
g_vec = g_model(**{k: mx.array(v) for k, v in g_enc.items()}).text_embeds
mx.eval(g_vec)
```

数据来源均登记在 [datasets.yml](../../../data/datasets.yml)（`miracl-zh`、`t2-zh`、`miracl-en`、`xm3600-zh`、`mvision-zh`、`vidore-en`）。用各题集自带的 `qrels` 与上述固定预处理参数（照片 ≤1024 px JPEG、截图 ≤1536 px PNG、PDF 渲染 1400 px 宽 PNG、`vidore-en` 保留全部标注页 + 种子 `20261109` 补齐至 2,500 页）计算 L2 归一化余弦相似度排序，并用 `/usr/bin/time -l` 包装单进程运行，即可复现表中的质量、速度与内存结果。

## 局限

- **仅对比纯向量检索**：本文只评估余弦相似度单路排序，不代表带关键词检索（BM25）和 OCR 文本提取后的混合检索最终效果。尤其是中文扫描 PDF，实际产品中走 OCR + 文本检索可以大幅补强。
- **`vidore-en` 经过分层抽样**：从 8,773 页抽到 2,500 页（保留全部 600 页已标注页，其余按种子 `20261109` 补齐）。干扰页减少会让两模型的绝对分数偏高，但对比基准一致。
- **`t2-zh` 速度不可直接横比**：`t2-zh` 存在长达 4 万字的长尾段落，Mistral 侧开启了按长度排序后分批（减少 padding 计算，不改变向量数值），EmbeddingGemma 2 未排序；因此速度对比以做法完全一致的 `miracl-zh`、`miracl-en` 及三组图片为准。
- **MLX 环境与转换版说明**：Mistral 数据来自社区 MLX bf16 转换版而非官方 PyTorch 代码，已通过官方示例 27 张图核对一致；EmbeddingGemma 2 跑图片时，因 `mlx-vlm` 开发版与 `transformers 5.24.1` 存在 `_merge_kwargs` 参数签名差异，评测脚本内加了一行兼容补丁（截图与 PDF 页耗时 0.72 秒/张，与此前 16 GB 实测 0.77 秒/张一致）。
- **单机后台负载与样本口径**：全部实验在单台 M2 16 GB 机器上各跑一遍，期间系统已有 2–4.7 GB swap 在用，吞吐可能略低于完全空闲机器，但两模型受同等影响；只统计有答案题，未考察无答案题的拒答阈值。

## 变更记录

- 2026-12-01：首发。
