#!/usr/bin/env python3
"""Checks for the two research-archive repositories.

    python tools/check.py --private   # internal records
    python tools/check.py --public    # public articles

The same file is kept in both repositories. pre-commit runs it on every
commit and CI runs it again on every push and pull request.

--private checks front matter (fields, allowed values), ids (unique, never
reused), required sections, published.yml, secrets, and file types and sizes.

--public checks the same kinds of things for articles and adds the publishing
checks: no local paths, no words on the hashed deny list, hardware written as
"<chip> <N> GB", no internal record ids, links only to public places, no item
text from datasets that are not public, and the zh / en versions of every
article agree (metadata, section layout, numbers in tables).

Needs Python 3.9+ and PyYAML.
"""

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

# ---------------------------------------------------------------------------
# Vocabulary shared by both repositories. English labels are for the site.

TYPES = {
    "测量": "Measurement",
    "对比评测": "Comparison",
    "方法": "Method",
    "复现": "Reproduction",
    "结论": "Finding",
    "推测": "Hypothesis",
}
# Article category: an English id, because the site uses it in URLs
# (luoke.ai/blog?c=model-engineering). The site shows the Chinese / English names.
CATEGORIES = {
    "model-engineering": "模型改造",  # porting a model to new hardware or an engine: graph, quantization
    "model-testing": "模型实测",      # measuring existing models and engines: speed, quality, energy
}
CONFIDENCE = {"已证实": "Confirmed", "初步": "Preliminary", "推测": "Speculative"}
STATUS = ("进行中", "完成", "作废")
PUBLISH = ("不公开", "待写", "已写")
TOPICS = {
    "引擎性能": "Engine performance",
    "模型评测": "Model evaluation",
    "神经引擎": "ANE",
    "内存和缓存": "Memory and caching",
    "运行时": "Runtime",
    "并发": "Concurrency",
    "解码": "Decoding",
    "量化": "Quantization",
    "评测方法": "Evaluation method",
    "语音": "Speech",
}
# Articles write topics in English (the values above); internal records keep the Chinese keys.
ARTICLE_TOPICS = tuple(TOPICS.values())
# Length limits in characters, per language. The title stays short; the optional
# subtitle under it carries the setup and the key numbers.
LENGTH_MAX = {
    "title": {"zh": 40, "en": 70},   # zh 40: room for a benchmark name plus model and size, e.g. LN-0004
    "subtitle": {"zh": 70, "en": 160},
    "ogLine": {"zh": 100, "en": 100},
    "ogDescription": {"zh": 120, "en": 220},
}
DATASET_CLASSES = ("public", "internal-eval-only", "real-user")

RECORD_KEYS = (
    "id", "title", "date", "author", "type", "confidence", "status", "topics",
    "models", "machine", "refs", "supersedes", "publish", "published_as",
)
RECORD_LISTS = ("topics", "models", "refs", "supersedes", "published_as")
RECORD_SECTIONS = ("目的", "做了什么", "结果", "想法", "下一步")

ARTICLE_KEYS = (
    "id", "title", "date", "updated", "type", "category", "confidence", "topics",
    "models", "hardware", "sources", "supersedes", "lang", "summary",
)
ARTICLE_OPTIONAL = ("subtitle", "datasets", "cover", "hero", "og", "ogLine", "ogDescription")
# Article images: paths relative to the article, inside assets/LN-NNNN/ of the same article.
#   cover  16:9 card image for lists, no title text on it
#   hero   image at the top of the article (the site falls back to cover)
#   og     1200x630 share image (if omitted, the website generates one from title, ogLine and cover)
IMAGE_FIELDS = ("cover", "hero", "og")
ARTICLE_LISTS = ("topics", "models", "sources", "supersedes", "datasets")
ARTICLE_SECTIONS = {
    "zh": ("结论", "数据", "怎么测的", "怎么复现", "局限", "变更记录"),
    "en": ("Conclusions", "Data", "Method", "Reproduce", "Limitations", "Changelog"),
}
# Fields that may differ between the zh and en versions of an article.
PER_LANGUAGE = ("lang", "title", "subtitle", "summary", "ogDescription")

RECORD_ID = re.compile(r"^R-\d{4}$")
ARTICLE_ID = re.compile(r"^LN-\d{4}$")
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
RECORD_PATH = re.compile(r"^records/(\d{4})/(\d{2})/(R-\d{4})-(" + SLUG + r")\.md$")
ARTICLE_PATH = re.compile(r"^articles/(\d{4})/(\d{2})/(LN-\d{4})-(" + SLUG + r")\.(zh|en)\.md$")
WEEK_FILE_PRIVATE = re.compile(r"^weekly/(\d{4})-W(\d{2})\.md$")
WEEK_FILE_PUBLIC = re.compile(r"^digests/(\d{4})-W(\d{2})\.(zh|en)\.md$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# "<chip> <N> GB", e.g. "M3 Ultra 256 GB", "M2 16 GB", "M4 Pro 48 GB", "Ryzen AI Max 390 128 GB".
HARDWARE = re.compile(r"^(?:M\d{1,2}(?: (?:Pro|Max|Ultra))?|Ryzen AI(?: Max\+?)? \d{3}) \d{1,4} GB$")
HARDWARE_SPECIAL = ("cloud",)

# File types and sizes.
MB = 1024 * 1024
DATA_EXT_PUBLIC = {".csv", ".json", ".png", ".svg", ".md"}
DATA_EXT_PRIVATE = DATA_EXT_PUBLIC | {".txt", ".log"}
OTHER_EXT = {".md", ".yml", ".yaml", ".py", ".txt", ".sha256", ".json", ".csv", ".png", ".svg"}
OTHER_NAMES = {"LICENSE", ".gitignore", ".gitkeep", ".gitattributes"}
SIZE_LIMIT = {".png": 2 * MB, ".svg": 1 * MB, ".md": 1 * MB}
IMAGE_EXT = {".webp", ".jpg", ".jpeg", ".png", ".svg"}
IMAGE_LIMIT = 2 * MB  # per file in assets/
COVER_RATIO = 16 / 9
OG_SIZE = (1200, 630)
SIZE_DEFAULT = 5 * MB
TEXT_EXT = {".md", ".csv", ".json", ".svg", ".yml", ".yaml", ".txt", ".log", ".py", ".sha256", ""}

SECRET_PATTERNS = [
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("OpenAI-style API key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("private key", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----")),
    ("JSON web token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("credential assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|token|passwd|password)\b[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9+/_-]{24,}")),
]

# Local paths. Spelled in pieces so this file passes its own check.
LOCAL_PATH = re.compile(
    "(?:" + "/" + "Users/" + "|/" + "home/[a-z]" + "|/private/" + "var/" + "|/" + "Volumes/"
    + r"|(?<![\w.~])~" + "/" + r"|[A-Za-z]:\\" + "Users" + r"\\" + ")"
)
INTERNAL_ID = re.compile(r"(?<![A-Za-z0-9])R-\d{4}(?![0-9])")
URL = re.compile(r"\b(?i:https?|file|smb|afp|ssh|vnc|ftp)://[^\s)<>\]\"'`\u0080-\uffff]+(?<![.,;:!?])")
ORG_REF = re.compile(r"(?i)(?<![\w.-])luokelabs/([A-Za-z0-9_.-]+)")
MD_LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
WORD = re.compile(r"[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*")
PART_SPLIT = re.compile(r"[._-]")
# Columns or keys that hold item text (questions, answers, mail bodies ...).
TEXT_FIELDS = {
    "prompt", "question", "answer", "answers", "response", "completion", "text",
    "body", "subject", "content", "message", "messages", "transcript", "input",
    "output", "reference", "item", "item_text", "email", "sender", "from", "to",
    "reply", "context", "passage", "document",
}
LONG_CELL = 120


class Problem:
    def __init__(self, path, line, message):
        self.path, self.line, self.message = path, line, message

    def __str__(self):
        where = self.path + (":%d" % self.line if self.line else "")
        return "%s: %s" % (where, self.message)

    def __repr__(self):
        return "Problem(%r)" % str(self)


# ---------------------------------------------------------------------------
# YAML without implicit dates, so every date stays the string that was written.

class _Loader(yaml.SafeLoader):
    pass


_Loader.yaml_implicit_resolvers = {
    key: [r for r in resolvers if r[0] != "tag:yaml.org,2002:timestamp"]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def load_yaml(text):
    return yaml.load(text, Loader=_Loader)


def split_front_matter(text):
    """Return (meta, body, body_first_line) or raise ValueError."""
    if not text.startswith("---\n"):
        raise ValueError("file must start with a '---' front-matter block")
    end = text.find("\n---\n", 4)
    if end < 0:
        if text.endswith("\n---"):
            end = len(text) - 4
        else:
            raise ValueError("front matter is not closed with '---'")
    head = text[4:end]
    body = text[end + 5:]
    meta = load_yaml(head)
    if not isinstance(meta, dict):
        raise ValueError("front matter must be a mapping")
    return meta, body, head.count("\n") + 4


def headings(body, first_line):
    """Level-2 headings outside code fences: [(line, text)]."""
    found, fence = [], False
    for i, line in enumerate(body.split("\n")):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if not fence and line.startswith("## "):
            found.append((first_line + i, line[3:].strip()))
    return found


def tables(body):
    """Markdown tables as lists of rows (lists of cell strings), outside fences."""
    result, current, fence = [], None, False
    for line in body.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        stripped = line.strip()
        if not fence and stripped.startswith("|") and stripped.count("|") >= 2:
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
                continue  # separator row
            if current is None:
                current = []
                result.append(current)
            current.append(cells)
        else:
            current = None
    return result


NUMBER = re.compile(r"(?<![A-Za-z0-9.])[-−+]?\d+(?:,\d{3})*(?:\.\d+)?")


def numbers(cells):
    out = []
    for cell in cells:
        for m in NUMBER.finditer(cell):
            out.append(m.group(0).replace(",", "").replace("−", "-").lstrip("+"))
    return out


# ---------------------------------------------------------------------------
# Deny list: salted SHA-256 of normalised words.

def normalise_word(word):
    return PART_SPLIT.sub("", word.lower())


def deny_hash(salt, word):
    return hashlib.sha256((salt + "\n" + normalise_word(word)).encode("utf-8")).hexdigest()


class DenyList:
    """Parsed tools/denylist.sha256.

    Lines:  salt <hex>
            exact <hash>                  the word, alone or inside a compound name
            prefix <hash>                 compound names that start with it (name-*)
            word <hash> <hash>,<hash>...  the word unless next to one of the allowed words
    """

    def __init__(self, salt, exact=(), prefix=(), words=None):
        self.salt = salt
        self.exact = set(exact)
        self.prefix = set(prefix)
        self.words = dict(words or {})

    @classmethod
    def parse(cls, text):
        salt, exact, prefix, words = None, set(), set(), {}
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if parts[0] == "salt" and len(parts) == 2:
                salt = parts[1]
            elif parts[0] == "exact" and len(parts) == 2:
                exact.add(parts[1])
            elif parts[0] == "prefix" and len(parts) == 2:
                prefix.add(parts[1])
            elif parts[0] == "word" and len(parts) in (2, 3):
                words[parts[1]] = set(parts[2].split(",")) if len(parts) == 3 else set()
            else:
                raise ValueError("unrecognised line: %r" % raw)
        if not salt:
            raise ValueError("no salt line")
        return cls(salt, exact, prefix, words)

    def hits(self, text):
        """Yield (line, token) for every match."""
        h = lambda w: deny_hash(self.salt, w)  # noqa: E731
        tokens = list(WORD.finditer(text))
        for n, m in enumerate(tokens):
            token = m.group(0)
            parts = [p for p in PART_SPLIT.split(token.lower()) if p]
            hit = False
            for i in range(len(parts)):
                for j in range(i + 1, len(parts) + 1):
                    if h("".join(parts[i:j])) in self.exact:
                        hit = True
            for k in range(1, len(parts)):
                if h("".join(parts[:k])) in self.prefix:
                    hit = True
            if self.words and not hit:
                before = self._neighbour(text, tokens, n, -1)
                after = self._neighbour(text, tokens, n, +1)
                for i, part in enumerate(parts):
                    allow = self.words.get(h(part))
                    if allow is None:
                        continue
                    left = parts[i - 1] if i > 0 else before
                    right = parts[i + 1] if i + 1 < len(parts) else after
                    if not ((left and h(left) in allow) or (right and h(right) in allow)):
                        hit = True
            if hit:
                yield text.count("\n", 0, m.start()) + 1, token

    @staticmethod
    def _neighbour(text, tokens, n, step):
        k = n + step
        if k < 0 or k >= len(tokens):
            return None
        a, b = (tokens[k], tokens[n]) if step < 0 else (tokens[n], tokens[k])
        if text[a.end():b.start()].strip(" \t") != "":
            return None
        word = tokens[k].group(0).lower()
        parts = [p for p in PART_SPLIT.split(word) if p]
        return parts[-1] if step < 0 else parts[0]


# ---------------------------------------------------------------------------
# Repository walk

def list_files(root):
    """Tracked and untracked (not ignored) files, relative, '/'-separated."""
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "-co", "--exclude-standard"],
            check=True, capture_output=True,
        ).stdout.decode("utf-8")
        inside = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        if Path(inside).resolve() != Path(root).resolve():
            raise OSError("not the top of a git repository")
        names = sorted({p for p in out.split("\0") if p})
        return [p for p in names if (Path(root) / p).is_file()]
    except (OSError, subprocess.CalledProcessError):
        names = []
        for p in Path(root).rglob("*"):
            rel = p.relative_to(root).as_posix()
            if p.is_file() and not rel.startswith(".git/") and "/.git/" not in rel:
                names.append(rel)
        return sorted(names)


def deleted_paths(root):
    """Paths deleted somewhere in git history (renames are not deletions)."""
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "log", "--all", "-M", "--diff-filter=D",
             "--name-only", "--format="],
            check=True, capture_output=True, text=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return sorted({line.strip() for line in out.splitlines() if line.strip()})


class Checker:
    def __init__(self, root, mode):
        self.root = Path(root)
        self.mode = mode
        self.problems = []
        self.warnings = []
        self.files = list_files(self.root)
        self.texts = {}

    def add(self, path, line, message):
        self.problems.append(Problem(path, line, message))

    def warn(self, path, line, message):
        self.warnings.append(Problem(path, line, message))

    def text(self, rel):
        if rel not in self.texts:
            try:
                self.texts[rel] = (self.root / rel).read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                self.texts[rel] = None
        return self.texts[rel]

    # -- shared ------------------------------------------------------------

    def check_files(self):
        data_dir = "raw/" if self.mode == "private" else "data/"
        data_ext = DATA_EXT_PRIVATE if self.mode == "private" else DATA_EXT_PUBLIC
        for rel in self.files:
            path = self.root / rel
            name = path.name
            ext = path.suffix.lower() if name not in OTHER_NAMES else ""
            if self.mode == "public" and rel.startswith("assets/"):
                ok = ext in IMAGE_EXT or name == ".gitkeep"
            elif rel.startswith(data_dir):
                ok = ext in data_ext or (self.mode == "public" and rel == "data/datasets.yml") \
                    or name == ".gitkeep"
            else:
                ok = ext in OTHER_EXT or name in OTHER_NAMES or rel == ".pre-commit-config.yaml"
            if not ok:
                self.add(rel, 0, "file type not allowed here")
            size = path.stat().st_size
            limit = SIZE_LIMIT.get(ext, SIZE_DEFAULT)
            if self.mode == "public" and rel.startswith("assets/"):
                limit = IMAGE_LIMIT
            if size > limit:
                self.add(rel, 0, "file is %.1f MB, limit %.1f MB; keep it on the machine "
                                 "that produced it and note where it is" % (size / MB, limit / MB))
            if ext in TEXT_EXT or name in OTHER_NAMES:
                if self.text(rel) is None:
                    self.add(rel, 0, "not valid UTF-8 text")
            if ext == ".json":
                try:
                    json.loads(self.text(rel) or "")
                except ValueError as e:
                    self.add(rel, 0, "invalid JSON: %s" % e)

    def check_secrets(self):
        for rel in self.files:
            text = self.text(rel) if (Path(rel).suffix.lower() in TEXT_EXT) else None
            if not text:
                continue
            for label, pattern in SECRET_PATTERNS:
                for m in pattern.finditer(text):
                    self.add(rel, text.count("\n", 0, m.start()) + 1, "looks like a %s" % label)

    def check_relative_links(self):
        for rel in self.files:
            if not rel.endswith(".md"):
                continue
            text = self.text(rel) or ""
            for m in MD_LINK.finditer(text):
                target = m.group(1)
                if re.match(r"^(?:[a-z][a-z0-9+.-]*:|#)", target, re.I):
                    continue
                target = target.split("#")[0]
                if not target:
                    continue
                if target.startswith("/"):
                    dest = self.root / target.lstrip("/")
                else:
                    dest = (self.root / rel).parent / target
                if not dest.exists():
                    self.add(rel, text.count("\n", 0, m.start()) + 1,
                             "relative link to a file that does not exist: %s" % target)

    def check_list(self, rel, meta, key, line_of, item=None):
        value = meta.get(key)
        if value is None:
            return []
        if not isinstance(value, list):
            self.add(rel, line_of(key), "%s must be a list, e.g. %s: []" % (key, key))
            return []
        for v in value:
            if not isinstance(v, str) or not v.strip():
                self.add(rel, line_of(key), "%s: every item must be a non-empty string" % key)
            elif item and not item.match(v):
                self.add(rel, line_of(key), "%s: %r is not a valid id" % (key, v))
        return value

    def check_topics(self, rel, meta, line_of, known=tuple(TOPICS)):
        for t in self.check_list(rel, meta, "topics", line_of):
            if isinstance(t, str) and t not in known:
                self.add(rel, line_of("topics"), "unknown topic %r; known: %s (add new ones to "
                         "TOPICS in tools/check.py in both repositories)" % (t, " / ".join(known)))

    def check_date(self, rel, meta, key, line_of):
        value = meta.get(key)
        if not isinstance(value, str) or not DATE.match(value):
            self.add(rel, line_of(key), "%s must be YYYY-MM-DD" % key)
            return None
        try:
            return dt.date.fromisoformat(value)
        except ValueError:
            self.add(rel, line_of(key), "%s is not a real date" % key)
            return None

    def check_week_name(self, rel, year, week):
        try:
            dt.date.fromisocalendar(int(year), int(week), 1)
        except ValueError:
            self.add(rel, 0, "not a valid ISO week")

    def check_reuse(self, pattern, current):
        """current: id -> path. Ids of deleted files must not come back under another path."""
        for old in deleted_paths(self.root):
            m = pattern.match(old)
            if not m:
                continue
            ident = m.group(3)
            now = current.get(ident)
            if now and now != old and old not in self.files:
                self.add(now, 0, "%s was used by %s, which was deleted; ids are never reused, "
                                 "take a new one with tools/next_id.py" % (ident, old))

    def read_meta(self, rel):
        text = self.text(rel)
        if text is None:
            return None, None, None, None
        try:
            meta, body, first = split_front_matter(text)
        except (ValueError, yaml.YAMLError) as e:
            self.add(rel, 1, "front matter: %s" % e)
            return None, None, None, None
        head_lines = text.split("\n")

        def line_of(key):
            for i, line in enumerate(head_lines[:first], start=1):
                if line.startswith(key + ":"):
                    return i
            return 1
        return meta, body, first, line_of

    def check_keys(self, rel, meta, line_of, required, optional=()):
        for key in required:
            if key not in meta:
                self.add(rel, 1, "missing front-matter field %r" % key)
        for key in meta:
            if key not in required and key not in optional:
                self.add(rel, line_of(key), "unknown front-matter field %r" % key)

    def check_sections(self, rel, body, first, wanted):
        got = headings(body, first)
        names = [h for _, h in got]
        if tuple(names) != tuple(wanted):
            self.add(rel, got[0][0] if got else first,
                     "sections must be exactly: %s (found: %s)"
                     % (" / ".join(wanted), " / ".join(names) or "none"))

    def check_article_sections(self, rel, body, first, wanted):
        """Either the standard sections, or the article's own headings with the changelog last."""
        got = headings(body, first)
        names = [h for _, h in got]
        if tuple(names) == tuple(wanted) or (len(names) > 1 and names[-1] == wanted[-1] and not set(names[:-1]) & set(wanted)):
            return
        self.add(rel, got[0][0] if got else first,
                 "sections must be exactly: %s; or all your own headings, ending with %s (found: %s)"
                 % (" / ".join(wanted), wanted[-1], " / ".join(names) or "none"))

    # -- private -------------------------------------------------------------

    def run_private(self):
        records = {}  # id -> (rel, meta)
        for rel in self.files:
            if not rel.startswith("records/") or rel.endswith("/.gitkeep"):
                continue
            m = RECORD_PATH.match(rel)
            if not m:
                self.add(rel, 0, "records go in records/YYYY/MM/R-NNNN-slug.md (slug: a-z, 0-9, -)")
                continue
            year, month, ident, _ = m.groups()
            meta, body, first, line_of = self.read_meta(rel)
            if meta is None:
                continue
            self.check_keys(rel, meta, line_of, RECORD_KEYS)
            if meta.get("id") != ident:
                self.add(rel, line_of("id"), "id %r does not match the file name (%s)" % (meta.get("id"), ident))
            if ident in records:
                self.add(rel, line_of("id"), "id %s is also used by %s" % (ident, records[ident][0]))
            records.setdefault(ident, (rel, meta))
            date = self.check_date(rel, meta, "date", line_of)
            if date and (date.year, date.month) != (int(year), int(month)):
                self.add(rel, line_of("date"), "date %s does not match the folder %s/%s" % (date, year, month))
            for key in ("title", "author", "machine"):
                if key in meta and (not isinstance(meta[key], str) or not meta[key].strip()):
                    self.add(rel, line_of(key), "%s must be a non-empty string" % key)
            for key, allowed in (("type", TYPES), ("confidence", CONFIDENCE),
                                 ("status", STATUS), ("publish", PUBLISH)):
                if key in meta and meta[key] not in allowed:
                    self.add(rel, line_of(key), "%s must be one of %s" % (key, " / ".join(allowed)))
            self.check_topics(rel, meta, line_of)
            for key in ("models", "refs"):
                self.check_list(rel, meta, key, line_of)
            self.check_list(rel, meta, "supersedes", line_of, RECORD_ID)
            published = self.check_list(rel, meta, "published_as", line_of, ARTICLE_ID)
            if meta.get("publish") == "已写" and not published:
                self.add(rel, line_of("publish"), "publish is 已写 but published_as is empty")
            if published and meta.get("publish") != "已写":
                self.add(rel, line_of("publish"), "published_as is filled in, so publish must be 已写")
            self.check_sections(rel, body, first, RECORD_SECTIONS)

        for ident, (rel, meta) in records.items():
            for old in meta.get("supersedes") or []:
                if isinstance(old, str) and old not in records:
                    self.add(rel, 0, "supersedes %s, which does not exist" % old)

        self.check_reuse(RECORD_PATH, {i: r for i, (r, _) in records.items()})

        for rel in self.files:
            if rel.startswith("raw/") and rel != "raw/.gitkeep":
                parts = rel.split("/")
                if len(parts) < 3 or not RECORD_ID.match(parts[1]):
                    self.add(rel, 0, "raw files go in raw/R-NNNN/")
                elif parts[1] not in records:
                    self.add(rel, 0, "raw/%s has no record %s" % (parts[1], parts[1]))
            elif rel.startswith("weekly/") and not rel.endswith("/.gitkeep"):
                m = WEEK_FILE_PRIVATE.match(rel)
                if not m:
                    self.add(rel, 0, "weekly notes are weekly/YYYY-Www.md")
                else:
                    self.check_week_name(rel, *m.groups())

        self.check_published(records)

    def check_published(self, records):
        rel = "published.yml"
        if rel not in self.files:
            self.add(rel, 0, "missing published.yml")
            return
        try:
            table = load_yaml(self.text(rel) or "") or {}
        except yaml.YAMLError as e:
            self.add(rel, 0, "invalid YAML: %s" % e)
            return
        if not isinstance(table, dict):
            self.add(rel, 0, "must be a mapping of LN-NNNN to entries")
            return
        listed = {}
        for ln, entry in table.items():
            if not isinstance(ln, str) or not ARTICLE_ID.match(ln):
                self.add(rel, 0, "key %r is not an LN-NNNN id" % (ln,))
                continue
            if not isinstance(entry, dict):
                self.add(rel, 0, "%s: entry must be a mapping" % ln)
                continue
            for key in ("title", "date", "records", "langs"):
                if key not in entry:
                    self.add(rel, 0, "%s: missing %r" % (ln, key))
            for key in entry:
                if key not in ("title", "date", "records", "langs", "note"):
                    self.add(rel, 0, "%s: unknown field %r" % (ln, key))
            if "date" in entry and (not isinstance(entry["date"], str) or not DATE.match(entry["date"])):
                self.add(rel, 0, "%s: date must be YYYY-MM-DD" % ln)
            if sorted(entry.get("langs") or []) != ["en", "zh"]:
                self.add(rel, 0, "%s: langs must be [zh, en]" % ln)
            recs = entry.get("records")
            if not isinstance(recs, list) or not recs:
                self.add(rel, 0, "%s: records must be a non-empty list" % ln)
                continue
            for r in recs:
                if r not in records:
                    self.add(rel, 0, "%s: record %s does not exist" % (ln, r))
                    continue
                listed.setdefault(r, set()).add(ln)
                rmeta = records[r][1]
                if ln not in (rmeta.get("published_as") or []):
                    self.add(records[r][0], 0, "published.yml lists this record under %s; "
                                               "add %s to published_as" % (ln, ln))
        for r, (rrel, meta) in records.items():
            for ln in meta.get("published_as") or []:
                if ln not in listed.get(r, set()):
                    self.add(rrel, 0, "published_as has %s but published.yml does not list %s under it"
                             % (ln, r))

    # -- public --------------------------------------------------------------

    def run_public(self):
        deny = self.load_deny()
        public_repos = self.load_public_repos()
        datasets = self.load_datasets()
        articles = {}  # id -> {lang: (rel, meta, body, first, line_of, slug)}

        for rel in self.files:
            if not rel.startswith("articles/") or rel.endswith("/.gitkeep"):
                continue
            m = ARTICLE_PATH.match(rel)
            if not m:
                self.add(rel, 0, "articles go in articles/YYYY/MM/LN-NNNN-slug.zh.md and .en.md")
                continue
            year, month, ident, slug, lang = m.groups()
            meta, body, first, line_of = self.read_meta(rel)
            if meta is None:
                continue
            self.check_keys(rel, meta, line_of, ARTICLE_KEYS, ARTICLE_OPTIONAL)
            if meta.get("id") != ident:
                self.add(rel, line_of("id"), "id %r does not match the file name (%s)" % (meta.get("id"), ident))
            if meta.get("lang") != lang:
                self.add(rel, line_of("lang"), "lang must be %r for a .%s.md file" % (lang, lang))
            date = self.check_date(rel, meta, "date", line_of)
            updated = self.check_date(rel, meta, "updated", line_of)
            if date and (date.year, date.month) != (int(year), int(month)):
                self.add(rel, line_of("date"), "date %s does not match the folder %s/%s" % (date, year, month))
            if date and updated and updated < date:
                self.add(rel, line_of("updated"), "updated is before date")
            for key in ("title", "subtitle", "summary", "ogLine", "ogDescription"):
                if key in meta and (not isinstance(meta[key], str) or not meta[key].strip()):
                    self.add(rel, line_of(key), "%s must be a non-empty string" % key)
            for key, limits in LENGTH_MAX.items():
                value = meta.get(key)
                if isinstance(value, str) and lang in limits and len(value.strip()) > limits[lang]:
                    self.add(rel, line_of(key), "%s is %d characters; keep it to %d for .%s.md"
                             % (key, len(value.strip()), limits[lang], lang))
            for key, allowed in (("type", TYPES), ("category", CATEGORIES), ("confidence", CONFIDENCE)):
                if key in meta and meta[key] not in allowed:
                    self.add(rel, line_of(key), "%s must be one of %s" % (key, " / ".join(allowed)))
            self.check_topics(rel, meta, line_of, ARTICLE_TOPICS)
            self.check_list(rel, meta, "models", line_of)
            self.check_list(rel, meta, "supersedes", line_of, ARTICLE_ID)
            for src in self.check_list(rel, meta, "sources", line_of):
                if isinstance(src, str) and not re.match(r"^https://", src):
                    self.add(rel, line_of("sources"), "sources must be https:// links: %r" % src)
            for d in self.check_list(rel, meta, "datasets", line_of):
                if datasets is not None and d not in datasets:
                    self.add(rel, line_of("datasets"), "dataset %r is not in data/datasets.yml" % d)
            self.check_hardware(rel, meta, line_of)
            self.check_images(rel, ident, meta, body, first, line_of)
            self.check_article_sections(rel, body, first, ARTICLE_SECTIONS[lang])
            slot = articles.setdefault(ident, {})
            if lang in slot:
                self.add(rel, 0, "%s already has a .%s.md version: %s" % (ident, lang, slot[lang][0]))
            slot[lang] = (rel, meta, body, slug)

        for ident, versions in sorted(articles.items()):
            self.check_pair(ident, versions)
            for (_, meta, _, _) in versions.values():
                for old in meta.get("supersedes") or []:
                    if isinstance(old, str) and old not in articles:
                        self.add(versions[sorted(versions)[0]][0], 0,
                                 "supersedes %s, which does not exist" % old)

        for old in deleted_paths(self.root):
            m = ARTICLE_PATH.match(old)
            if m and m.group(3) in articles:
                paths = [v[0] for v in articles[m.group(3)].values()]
                if old not in paths and old not in self.files:
                    self.add(paths[0], 0, "%s was used by %s, which was deleted; ids are never "
                                          "reused" % (m.group(3), old))

        for rel in self.files:
            if rel.startswith("digests/") and not rel.endswith("/.gitkeep"):
                m = WEEK_FILE_PUBLIC.match(rel)
                if not m:
                    self.add(rel, 0, "digests are digests/YYYY-Www.zh.md and .en.md")
                    continue
                self.check_week_name(rel, m.group(1), m.group(2))
                other = rel[:-6] + (".en.md" if m.group(3) == "zh" else ".zh.md")
                if other not in self.files:
                    self.add(rel, 0, "missing the other language: %s" % other)

        self.check_data(articles, datasets)
        self.check_assets(articles)
        self.check_leaks(deny, public_repos)

    def check_hardware(self, rel, meta, line_of):
        hw = meta.get("hardware")
        if hw is None:
            return
        items = hw if isinstance(hw, list) else [hw]
        if not items:
            self.add(rel, line_of("hardware"), "hardware must not be empty")
        for item in items:
            if not isinstance(item, str) or not (HARDWARE.match(item) or item in HARDWARE_SPECIAL):
                self.add(rel, line_of("hardware"),
                         "hardware must be '<chip> <N> GB' such as 'M3 Ultra 256 GB' "
                         "(or 'cloud'), got %r" % (item,))

    def asset_problem(self, article_rel, ident, target):
        """Why target (relative to the article) is not a valid image of this article, or None."""
        dest = ((self.root / article_rel).parent / target).resolve()
        try:
            inside = dest.relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return "is outside the repository"
        if not inside.startswith("assets/%s/" % ident):
            return "must be inside assets/%s/" % ident
        if Path(inside).suffix.lower() not in IMAGE_EXT:
            return "must be one of %s" % ", ".join(sorted(IMAGE_EXT))
        if not dest.is_file():
            return "does not exist"
        return None

    def check_images(self, rel, ident, meta, body, first, line_of):
        for key in IMAGE_FIELDS:
            value = meta.get(key)
            if value is None:
                continue
            if not isinstance(value, str) or not value.strip() or re.match(r"^[a-z][a-z0-9+.-]*:|^/", value, re.I):
                self.add(rel, line_of(key), "%s must be a path relative to the article, e.g. "
                                            "../../../assets/%s/cover.webp" % (key, ident))
                continue
            why = self.asset_problem(rel, ident, value)
            if why:
                self.add(rel, line_of(key), "%s %s %s" % (key, value, why))
                continue
            size = image_size((self.root / rel).parent / value)
            if size is None:
                continue
            w, h = size
            if key == "cover" and (h == 0 or abs(w / h - COVER_RATIO) > COVER_RATIO * 0.02):
                self.warn(rel, line_of(key), "cover %s is %dx%d, not about 16:9" % (value, w, h))
            if key == "og" and (w, h) != OG_SIZE:
                self.warn(rel, line_of(key), "og %s is %dx%d, expected %dx%d" % ((value, w, h) + OG_SIZE))
        lines = body.split("\n")
        for i, line in enumerate(lines):
            for m in MD_LINK.finditer(line):
                target = m.group(1)
                if not m.group(0).startswith("!") or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
                    continue
                dest = ((self.root / rel).parent / target).resolve()
                try:
                    inside = dest.relative_to(self.root.resolve()).as_posix()
                except ValueError:
                    inside = ""
                if not (inside.startswith("assets/%s/" % ident) or inside.startswith("data/%s/" % ident)):
                    self.add(rel, first + i, "image %s must be in assets/%s/ (or a chart in data/%s/)"
                             % (target, ident, ident))

    def check_assets(self, articles):
        for rel in self.files:
            if not rel.startswith("assets/") or rel.endswith("/.gitkeep"):
                continue
            parts = rel.split("/")
            if len(parts) < 3 or not ARTICLE_ID.match(parts[1]):
                self.add(rel, 0, "article images go in assets/LN-NNNN/")
                continue
            if parts[1] not in articles:
                self.add(rel, 0, "assets/%s has no article %s" % (parts[1], parts[1]))
            if rel.lower().endswith(".svg"):
                text = self.text(rel) or ""
                if re.search(r"(?i)<script|\son[a-z]+\s*=|javascript:", text):
                    self.add(rel, 0, "SVG must not contain scripts or event handlers")

    def check_pair(self, ident, versions):
        if set(versions) != {"zh", "en"}:
            have = sorted(versions)
            missing = sorted({"zh", "en"} - set(versions))
            self.add(versions[have[0]][0], 0, "%s has no .%s.md version; both languages are "
                     "committed together" % (ident, "/.".join(missing)))
            return
        zrel, zmeta, zbody, zslug = versions["zh"]
        erel, emeta, ebody, eslug = versions["en"]
        if zslug != eslug:
            self.add(erel, 0, "slug differs from the zh version (%s vs %s)" % (eslug, zslug))
        for key in sorted(set(zmeta) | set(emeta)):
            if key in PER_LANGUAGE:
                continue
            if key in IMAGE_FIELDS:
                z, e = zmeta.get(key), emeta.get(key)
                if (z is None) != (e is None):
                    self.add(erel, 0, "%s is set in only one language; set it in both (they may "
                                      "share the image)" % key)
                elif isinstance(z, str) and isinstance(e, str) and e != z and e != english_variant(z):
                    self.add(erel, 0, "%s must be the zh image (%s) or its -en variant (%s), got %s"
                             % (key, z, english_variant(z), e))
                continue
            if zmeta.get(key) != emeta.get(key):
                self.add(erel, 0, "%s differs between zh and en: %r vs %r"
                         % (key, zmeta.get(key), emeta.get(key)))
        zt, et = tables(zbody), tables(ebody)
        if len(zt) != len(et):
            self.add(erel, 0, "zh has %d tables, en has %d" % (len(zt), len(et)))
            return
        for n, (a, b) in enumerate(zip(zt, et), start=1):
            if len(a) != len(b) or [len(r) for r in a] != [len(r) for r in b]:
                self.add(erel, 0, "table %d has a different shape in zh and en" % n)
                continue
            na = numbers([c for row in a for c in row])
            nb = numbers([c for row in b for c in row])
            if na != nb:
                first = next((i for i, (x, y) in enumerate(zip(na, nb)) if x != y), min(len(na), len(nb)))
                self.add(erel, 0, "numbers in table %d differ between zh and en (first difference "
                         "at number %d: zh %s, en %s)" % (n, first + 1,
                                                          na[first] if first < len(na) else "none",
                                                          nb[first] if first < len(nb) else "none"))

    def load_deny(self):
        rel = "tools/denylist.sha256"
        if rel not in self.files:
            self.add(rel, 0, "missing; generate it from the private deny list")
            return None
        try:
            return DenyList.parse(self.text(rel) or "")
        except ValueError as e:
            self.add(rel, 0, str(e))
            return None

    def load_public_repos(self):
        rel = "tools/public-repos.txt"
        if rel not in self.files:
            self.add(rel, 0, "missing: list of organisation repositories that are public")
            return set()
        names = set()
        for line in (self.text(rel) or "").splitlines():
            line = line.split("#")[0].strip()
            if line:
                names.add(line.lower())
        return names

    def load_datasets(self):
        rel = "data/datasets.yml"
        if rel not in self.files:
            self.add(rel, 0, "missing dataset registry")
            return None
        try:
            doc = load_yaml(self.text(rel) or "") or {}
        except yaml.YAMLError as e:
            self.add(rel, 0, "invalid YAML: %s" % e)
            return None
        registry = doc.get("datasets") if isinstance(doc, dict) else None
        if registry is None:
            registry = {}
        if not isinstance(registry, dict):
            self.add(rel, 0, "datasets must be a mapping of id to entry")
            return None
        for key, entry in registry.items():
            if not isinstance(entry, dict):
                self.add(rel, 0, "%s: entry must be a mapping" % key)
                continue
            for field in ("name", "source", "licence", "class"):
                if not entry.get(field):
                    self.add(rel, 0, "%s: missing %r" % (key, field))
            if entry.get("class") and entry["class"] not in DATASET_CLASSES:
                self.add(rel, 0, "%s: class must be one of %s" % (key, " / ".join(DATASET_CLASSES)))
        return registry

    def check_data(self, articles, datasets):
        for rel in self.files:
            if not rel.startswith("data/") or rel in ("data/datasets.yml",) or rel.endswith("/.gitkeep"):
                continue
            parts = rel.split("/")
            if len(parts) < 3 or not ARTICLE_ID.match(parts[1]):
                self.add(rel, 0, "data files go in data/LN-NNNN/")
                continue
            ident = parts[1]
            if ident not in articles:
                self.add(rel, 0, "data/%s has no article %s" % (ident, ident))
                continue
            ext = Path(rel).suffix.lower()
            if ext == ".svg":
                text = self.text(rel) or ""
                if re.search(r"(?i)<script|\son[a-z]+\s*=|javascript:", text):
                    self.add(rel, 0, "SVG must not contain scripts or event handlers")
            if ext not in (".csv", ".json"):
                continue
            used = set()
            for (_, meta, _, _) in articles[ident].values():
                used.update(meta.get("datasets") or [])
            classes = {(datasets or {}).get(d, {}).get("class") for d in used}
            if used and classes <= {"public"}:
                continue
            for line, what in self.item_text(rel, ext):
                why = ("the article uses datasets that are not public (%s)" % ", ".join(sorted(used))
                       if used else "the article lists no datasets, so all must be treated as non-public")
                self.add(rel, line, "%s looks like item text; %s, so only scores may be published"
                         % (what, why))

    def item_text(self, rel, ext):
        text = self.text(rel) or ""
        found = []
        if ext == ".csv":
            rows = list(csv.reader(io.StringIO(text)))
            if rows:
                for col in rows[0]:
                    if col.strip().lower() in TEXT_FIELDS:
                        found.append((1, "column %r" % col))
                for n, row in enumerate(rows[1:], start=2):
                    for cell in row:
                        if len(cell) > LONG_CELL or "\n" in cell:
                            found.append((n, "a long text cell"))
                            break
        else:
            try:
                doc = json.loads(text)
            except ValueError:
                return found

            def walk(node):
                if isinstance(node, dict):
                    for k, v in node.items():
                        if isinstance(k, str) and k.lower() in TEXT_FIELDS and isinstance(v, (str, list)):
                            found.append((0, "key %r" % k))
                        walk(v)
                elif isinstance(node, list):
                    for v in node:
                        walk(v)
                elif isinstance(node, str) and (len(node) > LONG_CELL or "\n" in node):
                    found.append((0, "a long string value"))
            walk(doc)
        return found[:5]

    def check_leaks(self, deny, public_repos):
        for rel in self.files:
            if Path(rel).suffix.lower() not in TEXT_EXT and Path(rel).name not in OTHER_NAMES:
                continue
            if rel == "tools/denylist.sha256":
                continue
            text = self.text(rel)
            if not text:
                continue
            ln = lambda pos: text.count("\n", 0, pos) + 1  # noqa: E731
            for m in LOCAL_PATH.finditer(text):
                self.add(rel, ln(m.start()), "local path %r; write paths relative to the repository" % m.group(0))
            for m in INTERNAL_ID.finditer(text):
                self.add(rel, ln(m.start()), "internal record id %s must not appear in public" % m.group(0))
            for m in URL.finditer(text):
                self.check_url(rel, ln(m.start()), m.group(0))
            for m in ORG_REF.finditer(text):
                repo = m.group(1).lower()
                if repo.endswith(".git"):
                    repo = repo[:-4]
                repo = repo.rstrip(".")
                if repo and repo not in public_repos:
                    self.add(rel, ln(m.start()), "link to a repository that is not public: %s"
                             % m.group(0))
            if deny is not None:
                for line, token in deny.hits(text):
                    self.add(rel, line, "%r is on the private deny list (machine, host, user or "
                                        "session name)" % token)

    def check_url(self, rel, line, url):
        scheme, _, rest = url.partition("://")
        if scheme.lower() not in ("http", "https"):
            self.add(rel, line, "only http(s) links may be published: %s" % url)
            return
        host = rest.split("/")[0].split("@")[-1].split(":")[0].lower()
        private = (
            host in ("localhost", "0.0.0.0")
            or host.endswith((".local", ".lan", ".internal", ".ts.net", ".home.arpa", ".corp"))
            or re.match(r"^(?:127|10)\.", host)
            or re.match(r"^192\.168\.", host)
            or re.match(r"^172\.(?:1[6-9]|2\d|3[01])\.", host)
            or re.match(r"^100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.", host)
            or re.match(r"^\[?(?:::1|f[cd][0-9a-f]{2}:)", host)
        )
        if private:
            self.add(rel, line, "link to a private or local address: %s" % url)

    def run(self):
        self.check_files()
        self.check_secrets()
        self.check_relative_links()
        if self.mode == "private":
            self.run_private()
        else:
            self.run_public()
        return self.problems


def check(root, mode):
    """Run every check for mode ('private' or 'public'); return a list of Problems."""
    return Checker(root, mode).run()


def check_with_warnings(root, mode):
    """Like check(), but return (problems, warnings). Warnings do not fail the check."""
    checker = Checker(root, mode)
    return checker.run(), checker.warnings


def english_variant(path):
    """assets/LN-0001/cover.webp -> assets/LN-0001/cover-en.webp"""
    p = Path(path)
    return p.with_name(p.stem + "-en" + p.suffix).as_posix()


def image_size(path):
    """(width, height) from a PNG, JPEG or WebP header, or None."""
    try:
        with open(path, "rb") as f:
            head = f.read(64 * 1024)
    except OSError:
        return None
    if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
        return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        kind = head[12:16]
        if kind == b"VP8X" and len(head) >= 30:
            return (int.from_bytes(head[24:27], "little") + 1, int.from_bytes(head[27:30], "little") + 1)
        if kind == b"VP8L" and len(head) >= 25 and head[20] == 0x2F:
            bits = int.from_bytes(head[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if kind == b"VP8 " and len(head) >= 30 and head[23:26] == b"\x9d\x01\x2a":
            return (int.from_bytes(head[26:28], "little") & 0x3FFF,
                    int.from_bytes(head[28:30], "little") & 0x3FFF)
        return None
    if head[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(head):
            if head[i] != 0xFF:
                return None
            marker = head[i + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            length = int.from_bytes(head[i + 2:i + 4], "big")
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return int.from_bytes(head[i + 7:i + 9], "big"), int.from_bytes(head[i + 5:i + 7], "big")
            i += 2 + length
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--private", action="store_const", const="private", dest="mode",
                       help="internal records")
    group.add_argument("--public", action="store_const", const="public", dest="mode",
                       help="public articles")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                        help="repository root (default: the repository this file is in)")
    parser.add_argument("files", nargs="*", help="ignored; the whole repository is always checked")
    args = parser.parse_args(argv)
    problems, warnings = check_with_warnings(args.root, args.mode)
    for w in warnings:
        print("warning: %s" % w)
    for p in problems:
        print(p)
    if problems:
        print("\n%d problem(s). See CONTRIBUTING.md." % len(problems), file=sys.stderr)
        return 1
    print("check.py --%s: ok" % args.mode)
    return 0


if __name__ == "__main__":
    sys.exit(main())
