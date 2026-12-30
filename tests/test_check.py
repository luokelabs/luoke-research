"""Tests for tools/check.py (the same file is kept in both repositories).

Run: python -m unittest discover -s tests -v

Fixtures are built in temporary directories. Strings that the public check
would reject (local paths, record ids, tokens) are assembled from pieces so
that this file itself passes the check.
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import check  # noqa: E402

HAS_GIT = shutil.which("git") is not None
ORG = "luoke" + "labs"


def rid(n):
    return "R" + "-%04d" % n


RECORD = """---
id: {id}
title: 一条测量
date: 2026-12-03
author: 记录人
type: 测量
confidence: 初步
status: 完成
topics: [引擎性能, 并发]
models: [Qwen3.5-9B-4bit]
machine: 机器甲（M3 Ultra 256 GB）
refs: [some-repo#1]
supersedes: {supersedes}
publish: {publish}
published_as: {published_as}
---
## 目的
看长提示词会不会卡住别的请求。

## 做了什么
跑了脚本。

## 结果
| 场景 | 改前 | 改后 |
|---|---|---|
| 最长停顿 | 2324 ms | 502 ms |

## 想法
按层分开算有用。

## 下一步
换一台机器再量。
"""

ARTICLE_ZH = """---
id: LN-0001
title: 长提示词不再卡住正在出字的请求
date: 2026-12-07
updated: 2026-12-07
type: 测量
category: model-testing
confidence: 已证实
topics: [Engine performance, Concurrency]
models: [Qwen3.5-9B-4bit]
hardware: M3 Ultra 256 GB
sources: [https://example.com/paper]
supersedes: []
lang: zh
summary: 最长停顿从 2.3 秒降到 0.5 秒。
datasets: [{dataset}]
---
## 结论
- 最长停顿从 2.3 秒降到 0.5 秒。

## 数据
| 场景 | 改前 | 改后 |
|---|---|---|
| 最长停顿 | 2324 ms | {after} ms |
| 短请求首字 | 6,273 ms | 583 ms |

## 怎么测的
{method}

## 怎么复现
见 [数据](../../../data/LN-0001/result.csv)。

## 局限
每格只跑 2 轮。

## 变更记录
- 2026-12-07：首发。
"""

ARTICLE_EN = """---
id: LN-0001
title: Long prompts no longer stall decoding
date: 2026-12-07
updated: 2026-12-07
type: 测量
category: model-testing
confidence: {confidence}
topics: [Engine performance, Concurrency]
models: [Qwen3.5-9B-4bit]
hardware: M3 Ultra 256 GB
sources: [https://example.com/paper]
supersedes: []
lang: en
summary: The longest stall fell from 2.3 s to 0.5 s.
datasets: [{dataset}]
---
## Conclusions
- The longest stall fell from 2.3 s to 0.5 s.

## Data
| Case | Before | After |
|---|---|---|
| Longest stall | 2324 ms | 502 ms |
| Short request, first token | 6273 ms | 583 ms |

## Method
Two rounds per cell.

## Reproduce
See [the data](../../../data/LN-0001/result.csv).

## Limitations
Two rounds per cell.

## Changelog
- 2026-12-07: first version.
"""

SALT = "0123456789abcdef"


def write(root, rel, text):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")


def messages(problems):
    return "\n".join(str(p) for p in problems)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def assertClean(self, mode):
        problems = check.check(self.root, mode)
        self.assertEqual(problems, [], messages(problems))

    def assertProblem(self, mode, fragment):
        problems = check.check(self.root, mode)
        self.assertTrue(any(fragment in str(p) for p in problems),
                        "expected %r in:\n%s" % (fragment, messages(problems)))

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c",
                        "user.email=t@example.com"] + list(args),
                       check=True, capture_output=True)


class PrivateTests(Base):
    def record(self, n=1, slug="concurrent-ttft", publish="待写", published_as="[]",
               supersedes="[]", body=None, folder="2026/12"):
        text = body or RECORD.format(id=rid(n), publish=publish, published_as=published_as,
                                     supersedes=supersedes)
        write(self.root, "records/%s/%s-%s.md" % (folder, rid(n), slug), text)

    def setUp(self):
        super().setUp()
        write(self.root, "published.yml", "{}\n")
        write(self.root, "README.md", "# notes\n")
        self.record(1)

    def test_good_repository_passes(self):
        write(self.root, "raw/%s/result.csv" % rid(1), "a,b\n1,2\n")
        write(self.root, "weekly/2026-W49.md", "# 第 49 周\n")
        self.assertClean("private")

    def test_missing_field(self):
        text = RECORD.format(id=rid(2), publish="待写", published_as="[]", supersedes="[]")
        self.record(2, body=text.replace("machine: 机器甲（M3 Ultra 256 GB）\n", ""))
        self.assertProblem("private", "missing front-matter field 'machine'")

    def test_unknown_field(self):
        text = RECORD.format(id=rid(2), publish="待写", published_as="[]", supersedes="[]")
        self.record(2, body=text.replace("author:", "owner: x\nauthor:"))
        self.assertProblem("private", "unknown front-matter field 'owner'")

    def test_bad_values(self):
        text = RECORD.format(id=rid(2), publish="以后再说", published_as="[]", supersedes="[]")
        self.record(2, body=text.replace("type: 测量", "type: 随便").replace("初步", "大概"))
        self.assertProblem("private", "type must be one of")
        self.assertProblem("private", "confidence must be one of")
        self.assertProblem("private", "publish must be one of")

    def test_unknown_topic(self):
        text = RECORD.format(id=rid(2), publish="待写", published_as="[]", supersedes="[]")
        self.record(2, body=text.replace("[引擎性能, 并发]", "[天气]"))
        self.assertProblem("private", "unknown topic '天气'")

    def test_date_must_match_folder(self):
        self.record(2, folder="2026/11")
        self.assertProblem("private", "does not match the folder")

    def test_duplicate_id(self):
        self.record(1, slug="another-name")
        self.assertProblem("private", "is also used by")

    def test_id_must_match_file_name(self):
        text = RECORD.format(id=rid(3), publish="待写", published_as="[]", supersedes="[]")
        self.record(2, body=text)
        self.assertProblem("private", "does not match the file name")

    def test_bad_path(self):
        write(self.root, "records/2026/12/notes.md", "x")
        self.assertProblem("private", "records go in records/YYYY/MM/")

    def test_sections_required_in_order(self):
        text = RECORD.format(id=rid(2), publish="待写", published_as="[]", supersedes="[]")
        self.record(2, body=text.replace("## 想法\n按层分开算有用。\n\n", ""))
        self.assertProblem("private", "sections must be exactly")

    def test_published_needs_ln(self):
        self.record(2, publish="已写")
        self.assertProblem("private", "publish is 已写 but published_as is empty")

    def test_published_table_agrees(self):
        self.record(2, publish="已写", published_as="[LN-0001]")
        self.assertProblem("private", "published.yml does not list")
        write(self.root, "published.yml",
              "LN-0001:\n  title: t\n  date: 2026-12-07\n  records: [%s]\n  langs: [zh, en]\n" % rid(2))
        self.assertClean("private")
        write(self.root, "published.yml",
              "LN-0001:\n  title: t\n  date: 2026-12-07\n  records: [%s, %s]\n  langs: [zh, en]\n"
              % (rid(2), rid(1)))
        self.assertProblem("private", "add LN-0001 to published_as")

    def test_supersedes_must_exist(self):
        self.record(2, supersedes="[%s]" % rid(9))
        self.assertProblem("private", "which does not exist")

    def test_secrets(self):
        token = "gh" + "p_" + "A1b2C3d4" * 5
        key = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
        write(self.root, "raw/%s/log.txt" % rid(1), "token here %s\n%s\n" % (token, key))
        self.assertProblem("private", "looks like a GitHub token")
        self.assertProblem("private", "looks like a private key")

    def test_api_key_assignment(self):
        write(self.root, "raw/%s/env.txt" % rid(1), "API_KEY = " + "q" * 30 + "\n")
        self.assertProblem("private", "credential assignment")

    def test_file_types_and_sizes(self):
        write(self.root, "raw/%s/model.bin" % rid(1), b"\0\1")
        write(self.root, "raw/%s/big.csv" % rid(1), b"x" * (5 * 1024 * 1024 + 1))
        write(self.root, "raw/%s/chart.png" % rid(1), b"\x89PNG" + b"\0" * (2 * 1024 * 1024))
        self.assertProblem("private", "file type not allowed here")
        self.assertProblem("private", "limit 5.0 MB")
        self.assertProblem("private", "limit 2.0 MB")

    def test_invalid_json(self):
        write(self.root, "raw/%s/r.json" % rid(1), "{nope")
        self.assertProblem("private", "invalid JSON")

    def test_raw_without_record(self):
        write(self.root, "raw/%s/a.csv" % rid(7), "a\n")
        self.assertProblem("private", "has no record")

    def test_weekly_name(self):
        write(self.root, "weekly/2026-12-05.md", "x")
        write(self.root, "weekly/2026-W54.md", "x")
        self.assertProblem("private", "weekly notes are weekly/YYYY-Www.md")
        self.assertProblem("private", "not a valid ISO week")

    def test_relative_link_must_exist(self):
        write(self.root, "README.md", "see [x](records/none.md)\n")
        self.assertProblem("private", "relative link to a file that does not exist")

    @unittest.skipUnless(HAS_GIT, "git not installed")
    def test_deleted_id_is_never_reused(self):
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "one")
        self.git("rm", "-q", "records/2026/12/%s-concurrent-ttft.md" % rid(1))
        self.git("commit", "-q", "-m", "drop")
        self.assertClean("private")
        self.record(1, slug="something-else")
        self.assertProblem("private", "ids are never reused")

    @unittest.skipUnless(HAS_GIT, "git not installed")
    def test_renamed_record_is_not_a_reuse(self):
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "one")
        self.git("mv", "records/2026/12/%s-concurrent-ttft.md" % rid(1),
                 "records/2026/12/%s-better-name.md" % rid(1))
        self.git("commit", "-q", "-m", "rename")
        self.assertClean("private")


class PublicBase(Base):
    def setUp(self):
        super().setUp()
        lines = ["salt " + SALT,
                 "exact " + check.deny_hash(SALT, "zorbhost"),
                 "prefix " + check.deny_hash(SALT, "qx"),
                 "word %s %s" % (check.deny_hash(SALT, "widget"), check.deny_hash(SALT, "acme"))]
        write(self.root, "tools/denylist.sha256", "\n".join(lines) + "\n")
        write(self.root, "tools/public-repos.txt", "luoke-research\nopen-thing\n")
        write(self.root, "README.md", "# notes\n")
        self.datasets("public")
        self.article()
        write(self.root, "data/LN-0001/result.csv", "case,before_ms,after_ms\nstall,2324,502\n")

    def datasets(self, cls):
        write(self.root, "data/datasets.yml",
              "datasets:\n  mail-synthetic:\n    name: 合成邮件\n    source: https://example.com/set\n"
              "    licence: CC BY 4.0\n    class: %s\n" % cls)

    def article(self, zh=None, en=None, after="502", confidence="已证实", method="每格 2 轮。",
                dataset="mail-synthetic"):
        base = "articles/2026/12/LN-0001-long-prompts"
        write(self.root, base + ".zh.md",
              zh or ARTICLE_ZH.format(after=after, method=method, dataset=dataset))
        if en is not False:
            write(self.root, base + ".en.md", en or ARTICLE_EN.format(confidence=confidence,
                                                                       dataset=dataset))



class PublicTests(PublicBase):
    def test_good_repository_passes(self):
        write(self.root, "digests/2026-W50.zh.md", "# 周报\n")
        write(self.root, "digests/2026-W50.en.md", "# Weekly\n")
        self.assertClean("public")

    def test_missing_language(self):
        (self.root / "articles/2026/12/LN-0001-long-prompts.en.md").unlink()
        self.assertProblem("public", "has no .en.md version")

    def test_metadata_must_agree(self):
        self.article(confidence="初步")
        self.assertProblem("public", "confidence differs between zh and en")

    def test_category_values(self):
        zh = ARTICLE_ZH.format(after="502", method="x", dataset="mail-synthetic").replace(
            "category: model-testing", "category: 模型实测")
        en = ARTICLE_EN.format(confidence="已证实", dataset="mail-synthetic").replace(
            "category: model-testing", "category: 模型实测")
        self.article(zh=zh, en=en)
        self.assertProblem("public", "category must be one of model-engineering / model-testing")

    def test_category_required(self):
        zh = ARTICLE_ZH.format(after="502", method="x", dataset="mail-synthetic").replace(
            "category: model-testing\n", "")
        en = ARTICLE_EN.format(confidence="已证实", dataset="mail-synthetic").replace(
            "category: model-testing\n", "")
        self.article(zh=zh, en=en)
        self.assertProblem("public", "missing front-matter field 'category'")

    def test_article_topics_are_english(self):
        zh = ARTICLE_ZH.format(after="502", method="x", dataset="mail-synthetic").replace(
            "[Engine performance, Concurrency]", "[引擎性能, 并发]")
        en = ARTICLE_EN.format(confidence="已证实", dataset="mail-synthetic").replace(
            "[Engine performance, Concurrency]", "[引擎性能, 并发]")
        self.article(zh=zh, en=en)
        self.assertProblem("public", "unknown topic '引擎性能'")

    def subtitled(self, zh_sub, en_sub):
        zh = ARTICLE_ZH.format(after="502", method="x", dataset="mail-synthetic").replace(
            "lang: zh\n", "lang: zh\nsubtitle: %s\n" % zh_sub)
        en = ARTICLE_EN.format(confidence="已证实", dataset="mail-synthetic").replace(
            "lang: en\n", "lang: en\nsubtitle: %s\n" % en_sub)
        self.article(zh=zh, en=en)

    def test_subtitle_passes(self):
        self.subtitled("M3 Ultra 上两轮实测", "Two rounds on an M3 Ultra")
        self.assertClean("public")

    def test_subtitle_too_long(self):
        self.subtitled("长" * 71, "x" * 161)
        self.assertProblem("public", "subtitle is 71 characters; keep it to 70")
        self.assertProblem("public", "subtitle is 161 characters; keep it to 160")

    def test_title_too_long(self):
        zh = ARTICLE_ZH.format(after="502", method="x", dataset="mail-synthetic").replace(
            "title: 长提示词不再卡住正在出字的请求", "title: " + "长" * 41)
        self.article(zh=zh)
        self.assertProblem("public", "title is 41 characters; keep it to 40 for .zh.md")

    def test_table_numbers_must_agree(self):
        self.article(after="520")
        self.assertProblem("public", "numbers in table 1 differ")

    def test_sections(self):
        en = ARTICLE_EN.format(confidence="已证实", dataset="mail-synthetic").replace(
            "## Method", "## How")
        self.article(en=en)
        self.assertProblem("public", "sections must be exactly")

    def own_headings(self, *names):
        en = ARTICLE_EN.format(confidence="已证实", dataset="mail-synthetic")
        for old, new in zip(("Conclusions", "Data", "Method", "Reproduce", "Limitations"), names):
            en = en.replace("## %s\n" % old, "## %s\n" % new)
        return en

    def test_own_headings_are_allowed(self):
        self.article(en=self.own_headings("What we saw", "Three engines", "Why", "Try it", "What we did not test"))
        self.assertClean("public")

    def test_own_headings_end_with_the_changelog(self):
        en = self.own_headings("What we saw", "Three engines", "Why", "Try it", "What we did not test")
        self.article(en=en.replace("## Changelog", "## History"))
        self.assertProblem("public", "ending with Changelog")

    def test_lang_must_match_file(self):
        en = ARTICLE_EN.format(confidence="已证实", dataset="mail-synthetic").replace(
            "lang: en", "lang: zh")
        self.article(en=en)
        self.assertProblem("public", "lang must be 'en'")

    def test_local_paths(self):
        home = "/" + "Users" + "/someone/run.log"
        tilde = "~" + "/bench/run.sh"
        self.article(method="日志在 %s，脚本 %s。" % (home, tilde))
        self.assertProblem("public", "local path '/" + "Users/'")
        self.assertProblem("public", "local path '~" + "/'")

    def test_internal_record_id(self):
        self.article(method="依据 %s。" % rid(12))
        self.assertProblem("public", "internal record id")

    def test_deny_list_exact_and_compound(self):
        self.article(method="在 Zorbhost.local 和 build-zorbhost-2 上跑的。")
        problems = messages(check.check(self.root, "public"))
        self.assertIn("'Zorbhost.local' is on the private deny list", problems)
        self.assertIn("'build-zorbhost-2' is on the private deny list", problems)

    def test_deny_list_prefix(self):
        self.article(method="qx-runner 会话量的。")
        self.assertProblem("public", "'qx-runner' is on the private deny list")
        self.article(method="单独的 qx 不算。")
        self.assertClean("public")

    def test_deny_list_context_word(self):
        self.article(method="用 Acme Widget 跑的。")
        self.assertClean("public")
        self.article(method="在 widget 上跑的。")
        self.assertProblem("public", "'widget' is on the private deny list")

    def test_hardware_format(self):
        zh = ARTICLE_ZH.format(after="502", method="x", dataset="mail-synthetic").replace(
            "hardware: M3 Ultra 256 GB", "hardware: M3 Ultra (256GB)")
        en = ARTICLE_EN.format(confidence="已证实", dataset="mail-synthetic").replace(
            "hardware: M3 Ultra 256 GB", "hardware: M3 Ultra (256GB)")
        self.article(zh=zh, en=en)
        self.assertProblem("public", "hardware must be '<chip> <N> GB'")

    def test_hardware_list(self):
        for name in ("zh", "en"):
            path = self.root / ("articles/2026/12/LN-0001-long-prompts.%s.md" % name)
            text = path.read_text(encoding="utf-8").replace(
                "hardware: M3 Ultra 256 GB", "hardware: [M3 Ultra 256 GB, M2 16 GB]")
            path.write_text(text, encoding="utf-8")
        self.assertClean("public")

    def test_hardware_other_chips(self):
        for name in ("zh", "en"):
            path = self.root / ("articles/2026/12/LN-0001-long-prompts.%s.md" % name)
            text = path.read_text(encoding="utf-8").replace(
                "hardware: M3 Ultra 256 GB", "hardware: [Ryzen AI Max 390 128 GB, M2 16 GB]")
            path.write_text(text, encoding="utf-8")
        self.assertClean("public")

    def test_private_repository_links(self):
        gh = "https://github.com/" + ORG
        self.article(method="见 %s/secret-repo/pull/3 和 %s/other-secret#4；公开的 %s/open-thing 可以。"
                            % (gh, ORG, gh))
        problems = messages(check.check(self.root, "public"))
        self.assertIn("not public: %s/secret-repo" % ORG, problems)
        self.assertIn("not public: %s/other-secret" % ORG, problems)
        self.assertNotIn("open-thing", problems)

    def test_local_addresses(self):
        web = "http" + "://"
        self.article(method="面板 %slocalhost:8790/x 和 %sbox.ts.net/y、file%s/tmp/a。" % (web, web, ":" + "//"))
        self.assertProblem("public", "private or local address: %slocalhost:8790/x" % web)
        self.assertProblem("public", "private or local address: %sbox.ts.net/y" % web)
        self.assertProblem("public", "only http(s) links")

    def test_internal_dataset_item_text(self):
        self.datasets("internal-eval-only")
        write(self.root, "data/LN-0001/items.csv", "id,prompt,score\n1,hello,1\n")
        self.assertProblem("public", "column 'prompt' looks like item text")
        self.datasets("public")
        self.assertClean("public")

    def test_real_user_dataset_long_text_in_json(self):
        self.datasets("real-user")
        write(self.root, "data/LN-0001/items.json", '[{"id": 1, "note": "' + "x" * 200 + '"}]')
        self.assertProblem("public", "a long string value looks like item text")

    def test_unregistered_dataset(self):
        self.article(dataset="mystery")
        self.assertProblem("public", "dataset 'mystery' is not in data/datasets.yml")

    def test_bad_dataset_class(self):
        self.datasets("whatever")
        self.assertProblem("public", "class must be one of")

    def test_data_without_article(self):
        write(self.root, "data/LN-0009/a.csv", "a\n1\n")
        self.assertProblem("public", "has no article LN-0009")

    def test_svg_script(self):
        write(self.root, "data/LN-0001/chart.svg", '<svg onload="x()"></svg>')
        self.assertProblem("public", "SVG must not contain scripts")

    def test_missing_deny_list_fails_closed(self):
        (self.root / "tools/denylist.sha256").unlink()
        self.assertProblem("public", "tools/denylist.sha256: missing")

    def test_digest_needs_both_languages(self):
        write(self.root, "digests/2026-W50.zh.md", "# 周报\n")
        self.assertProblem("public", "missing the other language")

    def test_supersedes_must_exist(self):
        for name in ("zh", "en"):
            path = self.root / ("articles/2026/12/LN-0001-long-prompts.%s.md" % name)
            path.write_text(path.read_text(encoding="utf-8").replace(
                "supersedes: []", "supersedes: [LN-0042]"), encoding="utf-8")
        self.assertProblem("public", "supersedes LN-0042, which does not exist")


def png(w, h):
    return (b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + w.to_bytes(4, "big")
            + h.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00" + b"\x00" * 4)


def webp(w, h, kind="VP8X"):
    head = b"RIFF" + b"\x00" * 4 + b"WEBP"
    if kind == "VP8X":
        return head + b"VP8X" + (10).to_bytes(4, "little") + b"\x00" * 4 + \
            (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
    if kind == "VP8L":
        return head + b"VP8L" + b"\x00" * 4 + b"\x2f" + ((w - 1) | (h - 1) << 14).to_bytes(4, "little")
    return head + b"VP8 " + b"\x00" * 4 + b"\x00" * 3 + b"\x9d\x01\x2a" + \
        w.to_bytes(2, "little") + h.to_bytes(2, "little")


def jpeg(w, h):
    return (b"\xff\xd8" + b"\xff\xe0" + (16).to_bytes(2, "big") + b"JFIF\x00" + b"\x00" * 9
            + b"\xff\xc0" + (17).to_bytes(2, "big") + b"\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big")
            + b"\x03" + b"\x00" * 9 + b"\xff\xd9")


ASSETS = "../../../assets/LN-0001/"


class ImageTests(PublicBase):
    def setUp(self):
        super().setUp()
        write(self.root, "assets/LN-0001/cover.webp", webp(1600, 900))
        write(self.root, "assets/LN-0001/og.png", png(1200, 630))
        write(self.root, "assets/LN-0001/fig.jpg", jpeg(800, 600))

    def front(self, zh_extra, en_extra=None):
        for lang, extra in (("zh", zh_extra), ("en", zh_extra if en_extra is None else en_extra)):
            path = self.root / ("articles/2026/12/LN-0001-long-prompts.%s.md" % lang)
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace("lang: %s\n" % lang, extra + "lang: %s\n" % lang), encoding="utf-8")

    def body(self, line):
        for lang, heading in (("zh", "## 数据\n"), ("en", "## Data\n")):
            path = self.root / ("articles/2026/12/LN-0001-long-prompts.%s.md" % lang)
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace(heading, heading + line + "\n\n"), encoding="utf-8")

    def test_cover_hero_og_pass(self):
        self.front("cover: %scover.webp\nhero: %sfig.jpg\nog: %sog.png\n" % (ASSETS, ASSETS, ASSETS))
        problems, warnings = check.check_with_warnings(self.root, "public")
        self.assertEqual(problems, [], messages(problems))
        self.assertEqual(warnings, [], messages(warnings))

    def test_english_variant(self):
        write(self.root, "assets/LN-0001/cover-en.webp", webp(1920, 1080))
        self.front("cover: %scover.webp\n" % ASSETS, "cover: %scover-en.webp\n" % ASSETS)
        self.assertClean("public")

    def test_other_english_name(self):
        write(self.root, "assets/LN-0001/card.webp", webp(1920, 1080))
        self.front("cover: %scover.webp\n" % ASSETS, "cover: %scard.webp\n" % ASSETS)
        self.assertProblem("public", "must be the zh image")

    def test_field_in_one_language_only(self):
        self.front("og: %sog.png\n" % ASSETS, "")
        self.assertProblem("public", "og is set in only one language")

    def test_missing_image(self):
        self.front("cover: %snone.webp\n" % ASSETS)
        self.assertProblem("public", "cover ../../../assets/LN-0001/none.webp does not exist")

    def test_image_of_another_article(self):
        write(self.root, "assets/LN-0002/cover.webp", webp(1600, 900))
        self.front("cover: ../../../assets/LN-0002/cover.webp\n")
        self.assertProblem("public", "must be inside assets/LN-0001/")
        self.assertProblem("public", "assets/LN-0002 has no article")

    def test_image_outside_assets(self):
        write(self.root, "data/LN-0001/chart.png", png(1600, 900))
        self.front("cover: ../../../data/LN-0001/chart.png\n")
        self.assertProblem("public", "must be inside assets/LN-0001/")

    def test_absolute_or_url_value(self):
        self.front("cover: https://example.com/c.webp\n")
        self.assertProblem("public", "cover must be a path relative to the article")

    def test_types_in_assets_and_elsewhere(self):
        write(self.root, "assets/LN-0001/anim.gif", b"GIF89a")
        write(self.root, "assets/LN-0001/notes.md", "x")
        write(self.root, "data/LN-0001/photo.webp", webp(10, 10))
        write(self.root, "articles/2026/12/photo.jpg", jpeg(10, 10))
        problems = messages(check.check(self.root, "public"))
        for rel in ("assets/LN-0001/anim.gif", "assets/LN-0001/notes.md", "data/LN-0001/photo.webp",
                    "articles/2026/12/photo.jpg"):
            self.assertIn(rel + ": file type not allowed here", problems)

    def test_image_size_cap(self):
        write(self.root, "assets/LN-0001/big.jpg", jpeg(10, 10) + b"\x00" * (2 * 1024 * 1024))
        write(self.root, "assets/LN-0001/big.svg", "<svg>" + " " * (1024 * 1024 + 10) + "</svg>")
        problems = messages(check.check(self.root, "public"))
        self.assertIn("assets/LN-0001/big.jpg: file is 2.0 MB, limit 2.0 MB", problems)
        self.assertNotIn("big.svg", problems)

    def test_svg_script_in_assets(self):
        write(self.root, "assets/LN-0001/x.svg", "<svg><script>x()</script></svg>")
        self.assertProblem("public", "SVG must not contain scripts")

    def test_body_images(self):
        self.body("![图](%sfig.jpg)" % ASSETS)
        self.assertClean("public")

    def test_body_image_missing(self):
        self.body("![图](%snope.png)" % ASSETS)
        self.assertProblem("public", "relative link to a file that does not exist")

    def test_body_image_elsewhere(self):
        write(self.root, "articles/2026/12/fig.png", png(10, 10))
        self.body("![图](fig.png)")
        self.assertProblem("public", "image fig.png must be in assets/LN-0001/")

    def test_dimension_warnings_do_not_fail(self):
        write(self.root, "assets/LN-0001/square.png", png(1000, 1000))
        write(self.root, "assets/LN-0001/og-small.webp", webp(1200, 600, "VP8L"))
        self.front("cover: %ssquare.png\nog: %sog-small.webp\n" % (ASSETS, ASSETS))
        problems, warnings = check.check_with_warnings(self.root, "public")
        self.assertEqual(problems, [], messages(problems))
        text = messages(warnings)
        self.assertIn("cover ../../../assets/LN-0001/square.png is 1000x1000, not about 16:9", text)
        self.assertIn("og ../../../assets/LN-0001/og-small.webp is 1200x600, expected 1200x630", text)

    def test_private_research_repo_is_not_public(self):
        write(self.root, "tools/public-repos.txt", "luoke-research\n")
        gh = "https://github.com/" + ORG
        self.article(method="见 %s/luoke-research 和 %s/luoke-research" % (gh, gh) + "-private/pull/1。")
        problems = messages(check.check(self.root, "public"))
        self.assertIn("not public: %s/luoke-research" % ORG + "-private", problems)
        self.assertEqual(problems.count("not public"), 1, problems)


class HelperTests(unittest.TestCase):
    def test_tables_and_numbers(self):
        body = "| a | b |\n|---|---|\n| 1,234 ms | −0.5 |\n\ntext\n\n| c |\n|---|\n| M3 9B 2 |\n"
        found = check.tables(body)
        self.assertEqual(len(found), 2)
        self.assertEqual(check.numbers(found[0][1]), ["1234", "-0.5"])
        self.assertEqual(check.numbers(found[1][1]), ["9", "2"])

    def test_front_matter_lines(self):
        meta, body, first = check.split_front_matter("---\na: 1\nb: 2\n---\n## X\n")
        self.assertEqual(meta, {"a": 1, "b": 2})
        self.assertEqual(first, 5)
        self.assertEqual(check.headings(body, first), [(5, "X")])

    def test_image_size(self):
        self.assertEqual(check.image_size(self._tmp(png(1200, 630))), (1200, 630))
        self.assertEqual(check.image_size(self._tmp(jpeg(1920, 1080))), (1920, 1080))
        self.assertEqual(check.image_size(self._tmp(webp(1600, 900))), (1600, 900))
        self.assertEqual(check.image_size(self._tmp(webp(1200, 630, "VP8L"))), (1200, 630))
        self.assertEqual(check.image_size(self._tmp(webp(640, 360, "VP8"))), (640, 360))
        self.assertIsNone(check.image_size(self._tmp(b"<svg/>")))

    def _tmp(self, data):
        handle = tempfile.NamedTemporaryFile(delete=False)
        handle.write(data)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return handle.name

    def test_english_variant_name(self):
        self.assertEqual(check.english_variant("../a/cover.webp"), "../a/cover-en.webp")
        self.assertEqual(check.english_variant("og.png"), "og-en.png")

    def test_dates_stay_strings(self):
        meta, _, _ = check.split_front_matter("---\ndate: 2026-12-03\n---\n")
        self.assertEqual(meta["date"], "2026-12-03")

    def test_this_file_and_check_py_pass_the_public_text_checks(self):
        deny = check.DenyList(SALT, {check.deny_hash(SALT, "zorbhost")})
        here = Path(__file__).resolve()
        for path in (here, here.parent.parent / "tools" / "check.py"):
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(check.LOCAL_PATH.search(text), path)
            self.assertIsNone(check.INTERNAL_ID.search(text), path)
            for _, pattern in check.SECRET_PATTERNS:
                self.assertIsNone(pattern.search(text), (path, pattern.pattern))
        self.assertEqual(list(deny.hits("built on zorbhost-3 today")), [(1, "zorbhost-3")])


if __name__ == "__main__":
    unittest.main()
