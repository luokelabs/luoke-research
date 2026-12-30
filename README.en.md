# luoke-research: notes on running LLMs locally

[中文](README.md)

We run large language models locally on Apple silicon Macs: we measure engine speed and memory, compare models, engines and settings question by question on the same test sets, and write down how we measure and evaluate. This repository is the reader-facing version: each article says what was measured, what we concluded, the data and its limits, and how you can rerun it yourself.

We also publish results for third-party models, including comparisons between cloud models and local ones.

## Every article

- A Chinese and an English version share one id (from `LN-0001`) and are published together.
- The body usually has six sections: **Conclusions** (at most three) · **Data** (one or two tables or charts) · **Method** · **Reproduce** · **Limitations** · **Changelog**.
- Titles are short (at most 40 characters in Chinese, 70 in English); the hardware, baseline and key numbers go in the subtitle under it (at most 70 in Chinese, 160 in English).
- The header gives type, category, confidence, topics, models and hardware. Hardware is written as chip and memory only, e.g. "M3 Ultra 256 GB" or "Ryzen AI Max 390 128 GB".

The metadata values are kept identical in both versions, so they are written in Chinese (except `category` and `topics`, below). Their meaning:

| Type | Meaning |
|---|---|
| 测量 Measurement | One experiment: what was measured, on what hardware, the numbers |
| 对比评测 Comparison | Several models, engines or settings compared item by item on the same set |
| 方法 Method | A method, tool or scoring rule for measuring or evaluating |
| 复现 Reproduction | Steps you can follow to rerun something: versions, commands, data sources |
| 结论 Finding | A quotable statement with the evidence behind it |
| 推测 Hypothesis | A grounded but unverified guess, with how to check it |

| Category (`category`) | Meaning |
|---|---|
| `model-engineering` 模型改造 Model Engineering | Getting a model to run on new hardware or a new engine: porting to the ANE, rewriting the graph, changing quantization |
| `model-testing` 模型实测 Model Testing | Measuring existing models and engines: speed, quality, energy |

`category` is an English id because the site uses it in URLs (e.g. `luoke.ai/blog?c=model-engineering`); the site shows the Chinese and English names.

| Confidence | Meaning |
|---|---|
| 已证实 Confirmed | Backed by data and reproducible |
| 初步 Preliminary | Few runs, or measured on one machine only |
| 推测 Speculative | Not verified yet |

Topics are written in English: Engine performance · Model evaluation · ANE · Memory and caching · Runtime · Concurrency · Decoding · Quantization · Evaluation method · Speech.

**When a conclusion is overturned, the old article stays**: a new article points back to it with `supersedes`; small corrections go into the original's changelog.

## Layout

```
articles/YYYY/MM/LN-NNNN-slug.zh.md   Chinese version
articles/YYYY/MM/LN-NNNN-slug.en.md   English version
data/LN-NNNN/                         data (CSV, JSON) and charts (PNG, SVG), shared by both languages
assets/LN-NNNN/                       illustrations, cover and share images (WebP, JPEG, PNG, SVG)
data/datasets.yml                     test sets used: source, licence, whether items may be published
digests/YYYY-Www.zh.md / .en.md       weekly digest: new, updated and superseded articles
templates/                            article templates
tools/check.py                        checks run before every commit and in CI
```

## Schedule

New articles and the weekly digest come out on Mondays; major findings may be published at any time. A website will follow.

## Data and test sets

Every test set we use is registered in `data/datasets.yml` with its source and licence. For sets licensed for internal evaluation only, and for data from real users, we publish scores only, never the items or the answers.

## Licence

All rights reserved. Reading on GitHub needs no permission; any use, copying or redistribution needs written authorisation from luokelabs. See [LICENSE](LICENSE).

Found a mistake or want to discuss something? Please open an issue.
