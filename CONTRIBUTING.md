# 参与和格式

[English summary below](#english)

本仓库的文章由 luokelabs 撰写和审核，目前不接受外部投稿。发现错误、数字对不上、想讨论，请开 issue。

下面是写文章的格式和提交前的检查。

## 第一次

```
git clone https://github.com/luokelabs/luoke-research
cd luoke-research
pip install pre-commit
pre-commit install          # 之后每次 git commit 先跑 tools/check.py --public
pre-commit run --all-files  # 想先整体查一遍时
```

不装 pre-commit 也可以：`pip install PyYAML==6.0.2 && python tools/check.py --public`。每次推送和每个 PR 上 CI 再跑一遍，没过的 PR 不合并。

## 一篇文章

- 中文版 `articles/YYYY/MM/LN-NNNN-slug.zh.md`、英文版 `articles/YYYY/MM/LN-NNNN-slug.en.md`，同一个编号、同一个短名，一起提交。从 `templates/` 复制。
- `YYYY/MM` 是发布日期 `date` 的年月。编号不重复，删掉的也不再用。
- 两版的 front matter 除 `lang`、`title`、`subtitle`、`summary`、`ogDescription` 以外完全一样（类型、可信度这些取值用中文写，含义见 README.en.md；主题 `topics` 用英文，例如 `ANE`、`Quantization`）。
- 标题要短：中文版 40 字以内，英文版 70 个字符以内。`subtitle` 可选，是标题下面那行更长的说明（硬件、和谁比、关键的数）：中文版 70 字以内，英文版 160 个字符以内。超了 check 报错。
- `category` 必填，只能是 `model-engineering`（模型改造：把模型改到新的硬件或引擎上跑）或 `model-testing`（模型实测：拿现成的模型和引擎测速度、质量、耗电）。这个字段填英文 id，因为官网网址里直接用它。
- 正文默认六段，二级标题就这六个、顺序不变。也可以全部自拟二级标题，但数据、测法、复现和局限都要写到，最后一段仍是「变更记录」（英文 `## Changelog`），不要和这六个混用：
  - 中文：`## 结论`、`## 数据`、`## 怎么测的`、`## 怎么复现`、`## 局限`、`## 变更记录`
  - 英文：`## Conclusions`、`## Data`、`## Method`、`## Reproduce`、`## Limitations`、`## Changelog`
- 两版的表一样多、形状一样，表里的数字逐个相同（千分位的逗号不算）。
- 数据和图表放 `data/LN-NNNN/`（CSV、JSON、PNG、SVG、MD），两种语言共用。单个文件 5 MB 以内，PNG 2 MB，SVG 1 MB。
- 配图、封面放 `assets/LN-NNNN/`：只收 WebP、JPEG、PNG、SVG，每张 2 MB 以内；WebP、JPEG 只能放在这里。正文里用相对路径引用（从文章出发是 `../../../assets/LN-NNNN/文件名`），不能引别的文章的图。中英两版可以共用一张图；英文版另用一张时，文件名在扩展名前加 `-en`（`cover.webp` → `cover-en.webp`）。
- 图片字段（都可选，写相对文章的路径，文件要在这篇的 `assets/LN-NNNN/` 里）：
  - `cover`：列表卡片的封面，16:9，图上不带标题字；
  - `hero`：文章页最上面的头图，可以带标题；不填时网站用 `cover`；
  - `og`：自己提供的分享图，1200×630；不填时，官网会用标题、`ogLine` 和封面自动生成一张 1200×630 的 PNG（中英页共用）。
  - `ogLine`：可选，分享图上标题下面那一行关键数字，用英文写，两版必须相同。100 个字符以内。
  - `ogDescription`：可选，给 X / 搜索用的短描述，只出现在页面的 meta 里，不改正文。两版可以不同。中文 120 字以内，英文 220 个字符以内。
  - 图片字段两版要么都写、要么都不写；英文版的值和中文版一样，或者是它的 `-en` 版本。
  - PNG、JPEG、WebP 的尺寸会读出来：`cover` 不是约 16:9、`og` 不是 1200×630 时只提醒，不拦。
- 用到的题集写进 `datasets:`，并在 `data/datasets.yml` 登记来源、许可和类别。
- 结论被推翻时不删旧文章：新写一篇，`supersedes` 指回旧的。小的更正改原文，在「变更记录」里写一行，并改 `updated`。

## 检查查什么（`tools/check.py --public`）

- 路径、字段齐全、取值在范围里、日期和目录一致、编号不重复也不复用、六段齐全（或自拟标题、以「变更记录」结尾）。
- 图片字段和正文里的图指向这篇自己 `assets/LN-NNNN/`（图表也可以在 `data/LN-NNNN/`）里存在的文件。
- 中英文两版都在，元数据一致，表的数字一致。
- 硬件只能写「芯片 内存」，如 `M3 Ultra 256 GB`、`M2 16 GB`、`Ryzen AI Max 390 128 GB`（只用云端接口时写 `cloud`）。
- 不能有本机路径；不能有内部编号；不能有机器名、主机名、用户名、内部会话名（按 `tools/denylist.sha256` 里加盐的哈希比对，看不出是哪些词）。
- 链接只能是公开的 http(s) 地址：不指向本机或内网地址，GitHub 上的 luokelabs 仓库只能链接 `tools/public-repos.txt` 里列的公开仓库。
- `data/` 里：题集不是 `public` 的（或文章没列题集），CSV、JSON 里不能有题目、答复、正文这类字段和长段文字；SVG 里不能有脚本。
- 像密钥的字符串；文件类型和大小；相对链接指向存在的文件。

## English

Articles here are written and reviewed by luokelabs; outside contributions are not accepted for now. Please open an issue for mistakes or questions.

Format: every article has `articles/YYYY/MM/LN-NNNN-slug.zh.md` and `.en.md`, committed together, with identical front matter except `lang`, `title`, `subtitle`, `summary` and `ogDescription` (`category` is required: `model-engineering` or `model-testing`; `topics` are English, e.g. `ANE`; titles are at most 40 characters in Chinese and 70 in English; the optional `subtitle` carries the details, at most 70 and 160), and six sections (Conclusions, Data, Method, Reproduce, Limitations, Changelog), or all headings of your own ending with Changelog. Tables must contain the same numbers in both versions. Data and charts live in `data/LN-NNNN/`; images live in `assets/LN-NNNN/` (WebP, JPEG, PNG, SVG, 2 MB each), referenced by relative path, with optional `cover` (16:9), `hero` and `og` (1200x630) front-matter fields; if `og` is omitted the website generates a 1200×630 PNG from the title, `ogLine` and cover; optional `ogLine` (English, same in both versions, at most 100 characters) is the key-figures line on that card; optional `ogDescription` (at most 120 characters in Chinese, 220 in English) is a short social/SEO description and may differ by language; an English-only image gets an `-en` suffix. Run `pip install pre-commit && pre-commit install` once; every commit then runs `python tools/check.py --public`, and CI runs it again.
