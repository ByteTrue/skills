#!/usr/bin/env python3
"""Unified CLI for the `bywork` lightweight workflow and anti-rot notes system.

Python 3.9+ standard library only. Markdown files under `.bywork/` (or
`~/.bywork/` with `--global`) are the single source of truth; this script handles
deterministic scaffolding, state transitions, Relay Card echoing, overlap
audits, archive SHA-256 sealing, and structural verification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple


# Ensure UTF-8 stdout/stderr on Windows consoles regardless of system codepage.
for _stream_name in ("stdout", "stderr"):
    _stream = getattr(sys, _stream_name, None)
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except OSError:
            pass


WORK_STATUSES = ("clarify", "active", "verify", "paused", "closed")
ACTIVE_WORK_STATUSES = ("clarify", "active", "verify", "paused")
WORK_TIERS = ("single", "multi")
STAGE_STATUSES = ("pending", "active", "done")

NOTE_STATUSES = ("active", "rejected", "open", "archived")
CREATABLE_NOTE_STATUSES = ("active", "open", "rejected")
NOTE_KINDS = ("decision", "boundary", "lesson", "context")

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
NOTE_FILENAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
STAGE_FILENAME_RE = re.compile(r"^(\d{2,})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
H2_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
CHECKBOX_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s*(.+?)\s*$")
MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(((?:[^()\n]|\([^()\n]*\))+)\)")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ALT_PLACEHOLDER_RE = re.compile(
    r"^\s*-\s*None\s*[—-]\s*document real rejected options\b", re.IGNORECASE | re.MULTILINE
)
ROADMAP_SECTION_ALIASES = ("stage roadmap", "stages", "阶段路线图", "阶段列表")
ROADMAP_LEADING_STAGE_RE = re.compile(
    r"^(?:(?:Stage|阶段)\s*`?(\d{2,})`?(?!\d)|`(\d{2,})`(?!\d))",
    re.IGNORECASE,
)
ROADMAP_LINK_STAGE_RE = re.compile(r"\bstages/(\d{2,})-", re.IGNORECASE)
_OBSERVABLE_ANCHOR_PATTERNS = (
    re.compile(r"`[^`\n]+`"),
    MD_LINK_RE,
    re.compile(
        r"\b[\w.-]+\.(?:py|js|ts|tsx|jsx|go|rs|java|c|cpp|h|hpp|rb|php|sh|ps1|bat|cmd|"
        r"md|json|ya?ml|toml|ini|cfg|xml|csv|sql|txt|log|html|css|lock)\b",
        re.IGNORECASE,
    ),
    re.compile(r"(?:^|[\s(\['\"])(?:\.{1,2}/[\w./-]+|[\w.-]+/[\w.-]+/[\w./-]+|[A-Za-z]:\\[^\s]+)"),
    re.compile(r"(?:^|\s)--[a-z][a-z0-9-]*", re.IGNORECASE),
    re.compile(
        r"\b(?:pytest|unittest|vitest|jest|mocha|cargo\s+test|go\s+test|npm\s+test|pnpm\s+test|"
        r"uv\s+run|python3?|node|make|ruff|mypy|eslint|tsc|rustc|javac|gradle|mvn|rspec|curl)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:exit\s*(?:code)?\s*[=:]?\s*\d+|returncode\s*==?\s*\d+|HTTP\s+[1-5]\d\d|"
        r"\d+\s*(?:passed|failed|skipped|errors?|assertions?|cases?))\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:\b\d+(?:\.\d+)?\s*%|\b\d+(?:\.\d+)?\s*(?:ms|s|kb|mb|gb|req/min|req/s|rps|qps|fps|bps|hz)\b|"
        r"(?:>=|<=|==|!=|<|>)\s*\d+)",
        re.IGNORECASE,
    ),
)

_YAML_UNESCAPE_MAP = {'\\"': '"', "\\\\": "\\", "\\n": "\n", "\\t": "\t", "\\r": "\r"}
_YAML_UNESCAPE_RE = re.compile(r'\\(["\\ntr])')

EN_AUDIT_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "been",
        "but",
        "by",
        "can",
        "did",
        "do",
        "does",
        "for",
        "from",
        "how",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "may",
        "must",
        "new",
        "no",
        "not",
        "note",
        "notes",
        "of",
        "old",
        "on",
        "only",
        "onto",
        "or",
        "over",
        "per",
        "so",
        "that",
        "the",
        "these",
        "this",
        "those",
        "to",
        "under",
        "use",
        "used",
        "using",
        "via",
        "vs",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "why",
        "will",
        "with",
        "decision",
        "boundary",
        "lesson",
        "context",
    }
)

ZH_AUDIT_STOPWORDS = frozenset(
    {
        "我们",
        "你们",
        "他们",
        "自己",
        "这个",
        "那个",
        "这些",
        "那些",
        "这里",
        "那里",
        "一个",
        "一种",
        "因为",
        "所以",
        "但是",
        "如果",
        "虽然",
        "而且",
        "或者",
        "以及",
        "通过",
        "使用",
        "采用",
        "避免",
        "禁止",
        "需要",
        "应该",
        "必须",
        "可以",
        "可能",
        "无法",
        "不能",
        "没有",
        "不是",
        "就是",
        "已经",
        "进行",
        "实现",
        "处理",
        "相关",
        "其他",
        "当前",
        "现在",
        "之后",
        "之前",
        "以上",
        "以下",
        "为什么",
        "问题",
        "方案",
        "决策",
        "结论",
        "规则",
        "原因",
        "背景",
        "影响",
        "笔记",
        "记录",
        "关于",
        "针对",
        "对于",
    }
)

FORBIDDEN_ACTIVE_HEADINGS = {
    "proposal",
    "proposal / conclusion",
    "plan",
    "migration plan",
    "acceptance criteria",
    "提案",
    "方案",
    "计划",
    "迁移计划",
    "验收标准",
}

NOTE_REQUIRED_SECTIONS: Dict[Tuple[str, str], List[Tuple[str, Tuple[str, ...]]]] = {
    ("active", "decision"): [
        ("Why", ("why", "problem", "context", "原因", "背景", "问题")),
        ("Conclusion", ("conclusion", "decision", "结论", "决策", "决定")),
        ("Alternatives considered", ("alternatives considered", "alternatives", "备选方案", "考虑过的备选")),
        (
            "Tradeoffs & Revisit",
            ("tradeoffs & revisit", "tradeoffs", "consequences", "revisit", "权衡与重访", "代价与重访", "后果与重访"),
        ),
    ],
    ("open", "decision"): [
        ("Why", ("why", "problem", "context", "原因", "背景", "问题")),
        ("Proposal", ("proposal", "提案", "方案")),
        ("Alternatives considered", ("alternatives considered", "alternatives", "备选方案", "考虑过的备选")),
        (
            "Tradeoffs & Revisit",
            ("tradeoffs & revisit", "tradeoffs", "consequences", "revisit", "权衡与重访", "代价与重访", "后果与重访"),
        ),
    ],
    ("rejected", "decision"): [
        ("Why", ("why", "problem", "context", "原因", "背景", "问题")),
        (
            "Proposal / Conclusion",
            ("proposal / conclusion", "proposal", "conclusion", "decision", "提案", "方案", "结论", "决策", "决定"),
        ),
        ("Alternatives considered", ("alternatives considered", "alternatives", "备选方案", "考虑过的备选")),
        (
            "Tradeoffs & Revisit",
            ("tradeoffs & revisit", "tradeoffs", "consequences", "revisit", "权衡与重访", "代价与重访", "后果与重访"),
        ),
    ],
}

for _status in ("active", "open", "rejected"):
    NOTE_REQUIRED_SECTIONS[(_status, "boundary")] = [
        ("Rule", ("rule", "boundary", "红线", "边界", "规则")),
        ("Why", ("why", "context", "原因", "背景")),
        ("Revisit trigger", ("revisit trigger", "revisit", "重访条件", "触发条件")),
    ]
    NOTE_REQUIRED_SECTIONS[(_status, "lesson")] = [
        ("Pitfall", ("pitfall", "symptom", "陷阱", "踩坑现象", "问题")),
        ("Root cause", ("root cause", "why", "cause", "根因", "原因")),
        ("Guardrail", ("guardrail", "prevention", "fix", "防线", "规避做法", "护栏")),
    ]
    NOTE_REQUIRED_SECTIONS[(_status, "context")] = [
        ("Premise", ("premise", "fact", "context", "前提", "隐性前提", "外部约定")),
        ("Impact", ("impact", "consequences", "影响")),
        ("Source & Validity", ("source & validity", "source", "validity", "来源与有效期", "来源", "有效期")),
    ]

BRIEF_SINGLE_SECTIONS = [
    ("Goal", ("goal", "目标")),
    ("Boundaries", ("boundaries", "non-goals", "边界", "非目标")),
    ("Locked Decisions", ("locked decisions", "decisions", "constraints", "锁定决策", "硬约束")),
    ("Acceptance", ("acceptance", "acceptance criteria", "验收标准", "验收")),
    ("Steps", ("steps", "步骤")),
    ("Checkpoint", ("checkpoint", "检查点")),
]

BRIEF_MULTI_SECTIONS = [
    ("Goal", ("goal", "目标")),
    ("Boundaries", ("boundaries", "non-goals", "边界", "非目标")),
    ("Locked Decisions", ("locked decisions", "decisions", "constraints", "锁定决策", "硬约束")),
    ("Stage Roadmap", ("stage roadmap", "stages", "阶段路线图", "阶段列表")),
    ("Acceptance", ("acceptance", "acceptance criteria", "验收标准", "验收")),
]

STAGE_REQUIRED_SECTIONS = [
    ("Locked Design", ("locked design", "design", "锁定设计", "阶段方案")),
    ("Exit Criteria", ("exit criteria", "acceptance", "退出条件", "阶段验收")),
    ("Steps", ("steps", "步骤")),
    ("Checkpoint", ("checkpoint", "检查点")),
]

NOTE_KEY_ORDER = ["title", "status", "kind", "summary", "tags", "created", "updated", "reason", "archived"]
BRIEF_KEY_ORDER = ["id", "title", "status", "tier", "current_stage", "created", "updated"]
STAGE_KEY_ORDER = ["stage", "name", "status", "updated"]


class ByworkError(Exception):
    """Expected operational or validation error reported cleanly to CLI callers."""


def today_str() -> str:
    return date.today().isoformat()


def is_valid_iso_date(val: Any) -> bool:
    s = str(val).strip()
    if not ISO_DATE_RE.match(s):
        return False
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


def read_text_utf8(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text_utf8(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def sha256_file(path: Path) -> str:
    # Normalize CRLF -> LF so hashes stay deterministic across Git autocrlf settings on Windows.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def validate_slug(slug: str, label: str = "slug") -> str:
    if not slug or len(slug) > 80 or not SLUG_RE.match(slug):
        raise ByworkError(
            f"Invalid {label} '{slug}': use lowercase kebab-case (a-z, 0-9, single hyphens, max 80 chars)."
        )
    return slug


def title_from_slug(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-"))


def get_global_dir() -> Path:
    override = os.environ.get("BYWORK_GLOBAL_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".bywork").resolve()


def _looks_like_bywork_store(path: Path) -> bool:
    notes_dir = path / "notes"
    if notes_dir.is_dir() and any((notes_dir / st).is_dir() for st in NOTE_STATUSES):
        return True
    work_dir = path / "work"
    if work_dir.is_dir():
        if (work_dir / "closed").is_dir():
            return True
        if any((c / "brief.md").is_file() for c in work_dir.iterdir() if c.is_dir()):
            return True
    return False


def resolve_root_arg(raw_root: str) -> Path:
    p = Path(raw_root).expanduser().resolve()
    if (p / ".bywork").is_dir():
        return (p / ".bywork").resolve()
    if p.name == ".bywork" or p == get_global_dir() or _looks_like_bywork_store(p):
        return p
    return p / ".bywork"


def find_local_root(start: Optional[Path] = None) -> Optional[Path]:
    cwd = (start or Path.cwd()).resolve()
    global_dir = get_global_dir()
    for candidate_parent in (cwd, *cwd.parents):
        candidate = (candidate_parent / ".bywork").resolve()
        if candidate == global_dir:
            continue
        if candidate.is_dir():
            return candidate
    return None


def resolve_store_root(args: argparse.Namespace, create_if_missing: bool = False) -> Tuple[Path, str]:
    """Return `(store_root, scope_label)` where scope_label is `root`, `global`, or `local`."""
    if getattr(args, "root", None):
        root = resolve_root_arg(args.root)
        if create_if_missing:
            root.mkdir(parents=True, exist_ok=True)
        return root, "root"
    if getattr(args, "use_global", False):
        root = get_global_dir()
        if create_if_missing:
            root.mkdir(parents=True, exist_ok=True)
        return root, "global"
    found = find_local_root()
    if found is not None:
        return found, "local"
    default_local = (Path.cwd() / ".bywork").resolve()
    if create_if_missing:
        default_local.mkdir(parents=True, exist_ok=True)
    return default_local, "local"


def _unquote_yaml_scalar(raw: str) -> str:
    val = raw.strip()
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        return _YAML_UNESCAPE_RE.sub(lambda m: _YAML_UNESCAPE_MAP[m.group(0)], val[1:-1])
    if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
        return val[1:-1].replace("''", "'")
    return val


def _format_yaml_scalar(val: str) -> str:
    if val == "":
        return '""'
    needs_quotes = (
        val != val.strip()
        or any(ch in val for ch in (": ", "#", "[", "]", "{", "}", '"', "\n", "\r", "\t"))
        or val.startswith(("-", "*", "&", "!", "%", "@", "`", "|", ">", "'"))
        or val.lower() in ("true", "false", "null", "yes", "no", "on", "off")
        or bool(re.fullmatch(r"[-+]?\d+(?:\.\d+)?", val))
    )
    if needs_quotes:
        escaped = (
            val.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
            .replace("\r", "\\r")
            .replace("\t", "\\t")
        )
        return f'"{escaped}"'
    return val


def _parse_block_scalar(fm_lines: List[str], start_idx: int, style: str, chomp: str) -> Tuple[str, int]:
    """Consume indented YAML block scalar (`|` or `>`) lines and return `(text, next_idx)`."""
    raw_block: List[str] = []
    j = start_idx
    while j < len(fm_lines):
        nxt = fm_lines[j]
        if nxt.strip() == "":
            raw_block.append("")
            j += 1
            continue
        if nxt[0] in (" ", "\t"):
            raw_block.append(nxt)
            j += 1
            continue
        break

    if chomp != "+":
        while raw_block and raw_block[-1] == "":
            raw_block.pop()

    indents = [len(ln) - len(ln.lstrip(" \t")) for ln in raw_block if ln.strip()]
    base_indent = min(indents) if indents else 0
    dedented = [ln[base_indent:] if len(ln) >= base_indent else "" for ln in raw_block]

    if style == "|":
        text = "\n".join(dedented)
    else:
        paragraphs: List[str] = []
        buf: List[str] = []
        for ln in dedented:
            if ln == "":
                if buf:
                    paragraphs.append(" ".join(buf))
                    buf = []
                elif not paragraphs or paragraphs[-1] != "":
                    paragraphs.append("")
            else:
                buf.append(ln.strip())
        if buf:
            paragraphs.append(" ".join(buf))
        text = "\n\n".join(p for p in paragraphs if p != "") if paragraphs else ""

    if chomp != "+":
        text = text.rstrip("\n")
    return text, j


def parse_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    """Parse minimal YAML-subset frontmatter and return `(data, body)`."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.startswith("---\n"):
        raise ByworkError("Missing opening YAML frontmatter '---'.")
    end_idx = normalized.find("\n---\n", 4)
    if end_idx == -1:
        if normalized.endswith("\n---"):
            end_idx = len(normalized) - 4
            body = ""
        else:
            raise ByworkError("Missing closing YAML frontmatter '---'.")
    else:
        body = normalized[end_idx + 5 :]
    if body.startswith("\n"):
        body = body[1:]

    fm_lines = normalized[4:end_idx].split("\n") if end_idx > 4 else []
    data: Dict[str, Any] = {}
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if line.startswith((" ", "\t")):
            raise ByworkError(f"Unexpected indentation in frontmatter: {line!r}")
        if ":" not in line:
            raise ByworkError(f"Invalid frontmatter line (missing ':'): {line!r}")
        key, raw_rest = line.split(":", 1)
        key = key.strip()
        if not key:
            raise ByworkError(f"Empty frontmatter key in line: {line!r}")
        rest = raw_rest.strip()

        block_match = re.fullmatch(r"([|>])(?:\d+)?([+-]?)", rest)
        if block_match:
            val, next_i = _parse_block_scalar(fm_lines, i + 1, block_match.group(1), block_match.group(2))
            data[key] = val
            i = next_i
            continue

        if rest == "":
            items: List[str] = []
            j = i + 1
            while j < len(fm_lines):
                nxt = fm_lines[j]
                if not nxt.strip():
                    j += 1
                    continue
                if re.match(r"^\s+-\s*(.*)$", nxt):
                    item_raw = re.sub(r"^\s+-\s*", "", nxt, count=1)
                    items.append(_unquote_yaml_scalar(item_raw))
                    j += 1
                else:
                    break
            if items:
                data[key] = items
                i = j
            else:
                data[key] = [] if key == "tags" else ""
                i += 1
            continue

        if rest.startswith("[") and rest.endswith("]"):
            inner = rest[1:-1].strip()
            if not inner:
                data[key] = []
            else:
                parts = _split_inline_list(inner)
                data[key] = [_unquote_yaml_scalar(p) for p in parts if p.strip()]
            i += 1
            continue

        data[key] = _unquote_yaml_scalar(rest)
        i += 1

    return data, body


def _split_inline_list(inner: str) -> List[str]:
    items: List[str] = []
    buf: List[str] = []
    quote: Optional[str] = None
    escaped = False
    for ch in inner:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if ch == "\\" and quote == '"':
            buf.append(ch)
            escaped = True
            continue
        if ch in ('"', "'"):
            if quote is None:
                quote = ch
            elif quote == ch:
                quote = None
            buf.append(ch)
            continue
        if ch == "," and quote is None:
            items.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    if buf:
        items.append("".join(buf).strip())
    return items


def dump_frontmatter(data: Dict[str, Any], body: str, key_order: Optional[List[str]] = None) -> str:
    keys = list(key_order or [])
    for k in data:
        if k not in keys:
            keys.append(k)
    lines = ["---"]
    for k in keys:
        if k not in data:
            continue
        val = data[k]
        if isinstance(val, list):
            formatted_items = ", ".join(_format_yaml_scalar(str(x)) for x in val)
            lines.append(f"{k}: [{formatted_items}]")
        else:
            lines.append(f"{k}: {_format_yaml_scalar(str(val))}")
    lines.append("---")
    clean_body = body.replace("\r\n", "\n").lstrip("\n")
    if clean_body and not clean_body.endswith("\n"):
        clean_body += "\n"
    return "\n".join(lines) + "\n\n" + clean_body


def split_sections(body: str) -> List[Tuple[str, str]]:
    """Return ordered list of `(heading_text, section_content)` for H2 (`## `) sections."""
    normalized = body.replace("\r\n", "\n").replace("\r", "\n")
    matches = list(H2_RE.finditer(_mask_fences_and_comments(normalized)))
    sections: List[Tuple[str, str]] = []
    for idx, m in enumerate(matches):
        heading = m.group(1).strip()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(normalized)
        sections.append((heading, normalized[start:end].strip()))
    return sections


def find_section_content(sections: List[Tuple[str, str]], aliases: Tuple[str, ...]) -> Optional[str]:
    alias_set = {a.lower() for a in aliases}
    for heading, content in sections:
        if heading.lower() in alias_set:
            return content
    return None


def _strip_html_comments(text: Optional[str]) -> str:
    if not text:
        return ""
    return HTML_COMMENT_RE.sub("", text).strip()


def _transform_outside_fences(text: str, line_fn: Callable[[str], str]) -> str:
    """Apply `line_fn` only to lines outside Markdown fenced code blocks (``` / ~~~)."""
    lines = text.splitlines()
    out: List[str] = []
    fence_char: Optional[str] = None
    fence_len = 0

    for line in lines:
        fm = FENCE_RE.match(line)
        if fence_char is None:
            if fm:
                marker = fm.group(1)
                fence_char = marker[0]
                fence_len = len(marker)
                out.append(line)
            else:
                out.append(line_fn(line))
        else:
            if fm:
                marker = fm.group(1)
                trailing = fm.group(2).strip()
                if marker[0] == fence_char and len(marker) >= fence_len and not trailing:
                    fence_char = None
                    fence_len = 0
            out.append(line)

    result = "\n".join(out)
    if text.endswith("\n"):
        result += "\n"
    return result


def _strip_inline_code_line(line: str) -> str:
    out: List[str] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            ticks = j - i
            close_idx = -1
            k = j
            while k < n:
                if line[k] == "`":
                    m = k
                    while m < n and line[m] == "`":
                        m += 1
                    if m - k == ticks:
                        close_idx = m
                        break
                    k = m
                else:
                    k += 1
            if close_idx != -1:
                i = close_idx
                continue
            out.append(line[i:j])
            i = j
        else:
            out.append(line[i])
            i += 1
    return "".join(out)


def _parse_link_destination(raw_inner: str) -> str:
    s = raw_inner.strip()
    if not s:
        return ""
    if s.startswith("<"):
        end = s.find(">")
        if end != -1:
            return s[1:end].strip()
    parts = s.split(None, 1)
    return parts[0] if parts else ""


def _mask_fences_and_comments(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    masked_lines: List[str] = []
    fence_char: Optional[str] = None
    fence_len = 0
    in_comment = False
    for line in normalized.splitlines():
        fm = FENCE_RE.match(line)
        if fence_char is not None:
            masked_lines.append(" " * len(line))
            if fm and fm.group(1)[0] == fence_char and len(fm.group(1)) >= fence_len and not fm.group(2).strip():
                fence_char = None
                fence_len = 0
            continue
        if not in_comment and fm:
            fence_char = fm.group(1)[0]
            fence_len = len(fm.group(1))
            masked_lines.append(" " * len(line))
            continue

        visible_parts: List[str] = []
        cursor = 0
        while cursor < len(line):
            if in_comment:
                comment_end = line.find("-->", cursor)
                if comment_end == -1:
                    visible_parts.append(" " * (len(line) - cursor))
                    break
                visible_parts.append(" " * (comment_end + 3 - cursor))
                cursor = comment_end + 3
                in_comment = False
            else:
                comment_start = line.find("<!--", cursor)
                if comment_start == -1:
                    visible_parts.append(line[cursor:])
                    break
                visible_parts.append(line[cursor:comment_start])
                visible_parts.append("    ")
                cursor = comment_start + 4
                in_comment = True
        masked_lines.append("".join(visible_parts))
    return "\n".join(masked_lines)


def _parse_roadmap_checkbox_line(line: str) -> Optional[Tuple[str, str]]:
    m = CHECKBOX_RE.match(line)
    if not m:
        return None
    mark = m.group(1)
    rest = m.group(2).strip()
    lm = ROADMAP_LEADING_STAGE_RE.match(rest)
    if lm:
        return mark, (lm.group(1) or lm.group(2))
    fm = ROADMAP_LINK_STAGE_RE.search(rest)
    if fm:
        return mark, fm.group(1)
    return None


def _has_observable_anchor(text: Optional[str]) -> bool:
    cleaned = _strip_html_comments(text)
    if not cleaned:
        return False
    return any(pat.search(cleaned) for pat in _OBSERVABLE_ANCHOR_PATTERNS)


def _iter_relative_md_links(body: str) -> List[Tuple[int, str, str]]:
    masked_body = _mask_fences_and_comments(body)

    results: List[Tuple[int, str, str]] = []
    for idx, raw_line in enumerate(masked_body.splitlines(), start=1):
        clean_line = _strip_inline_code_line(raw_line)
        for m in MD_LINK_RE.finditer(clean_line):
            dest = _parse_link_destination(m.group(1))
            if not dest or dest.startswith(("#", "http://", "https://", "mailto:", "file://")):
                continue
            target_part = dest.split("#", 1)[0].split("?", 1)[0].strip()
            if not target_part:
                continue
            results.append((idx, dest, target_part))
    return results


def extract_bullets(section_text: Optional[str], limit: int = 8, max_chars: int = 180) -> Tuple[List[str], int]:
    """Extract logical bullets (joining indented continuations/sub-items) up to `limit`."""
    if not section_text:
        return [], 0
    cleaned = HTML_COMMENT_RE.sub("", section_text)
    bullets: List[str] = []
    current: Optional[str] = None

    def flush() -> None:
        nonlocal current
        if current is not None:
            item = current.strip()
            if item and not (item.startswith("(") and item.endswith(")")):
                if len(item) > max_chars:
                    item = item[: max_chars - 1].rstrip() + "…"
                bullets.append(item)
            current = None

    for raw_line in cleaned.splitlines():
        if not raw_line.strip():
            flush()
            continue
        is_indented = raw_line[0] in (" ", "\t")
        stripped = raw_line.strip()
        if re.match(r"^#{3,6}\s+", stripped) or re.match(r"^[-*_]{3,}$", stripped):
            flush()
            continue
        is_top_bullet = (not is_indented) and (
            stripped.startswith("- ") or stripped.startswith("* ") or bool(re.match(r"^\d+[.)]\s+", stripped))
        )
        if is_top_bullet:
            flush()
            if stripped.startswith(("- ", "* ")):
                current = stripped[2:].strip()
            else:
                current = re.sub(r"^\d+[.)]\s+", "", stripped, count=1).strip()
        elif is_indented and current is not None:
            if stripped.startswith(("- ", "* ")):
                current += "; " + stripped[2:].strip()
            else:
                current += " " + stripped
        else:
            flush()
            current = stripped

    flush()
    total = len(bullets)
    return bullets[:limit], max(0, total - limit)


def count_steps(section_text: Optional[str]) -> Tuple[int, int, Optional[str]]:
    """Return `(done_count, total_count, first_unchecked_text)`."""
    if not section_text:
        return 0, 0, None
    cleaned = HTML_COMMENT_RE.sub("", section_text)
    done = 0
    total = 0
    first_open: Optional[str] = None
    for line in cleaned.splitlines():
        m = CHECKBOX_RE.match(line)
        if not m:
            continue
        total += 1
        mark = m.group(1).lower()
        text = m.group(2).strip()
        if mark == "x":
            done += 1
        elif first_open is None:
            first_open = text
    return done, total, first_open


def render_brief_single(slug: str, title: str, status: str = "clarify") -> str:
    today = today_str()
    fm = {
        "id": slug,
        "title": title,
        "status": status,
        "tier": "single",
        "current_stage": "",
        "created": today,
        "updated": today,
    }
    body = (
        "## Goal\n"
        "<!-- One crisp outcome statement: what changes when this work is done? -->\n\n"
        "## Boundaries\n"
        "<!-- Scope limits, excluded areas, and guardrails. -->\n\n"
        "## Locked Decisions\n"
        "<!-- Settled choices and constraints that must hold across turns and compaction. -->\n\n"
        "## Acceptance\n"
        "<!-- Observable checks that prove the goal is met. -->\n\n"
        "## Steps\n"
        "- [ ] Confirm boundaries, constraints, and acceptance with the user\n\n"
        "## Checkpoint\n"
        "<!-- Record only non-git-derivable deltas (new constraints, open risks, note candidates) with exact pointers (file:line, relative links, commands). -->\n"
    )
    return dump_frontmatter(fm, body, BRIEF_KEY_ORDER)


def render_brief_multi(slug: str, title: str, stage_entries: List[Tuple[str, str]], status: str = "clarify") -> str:
    today = today_str()
    first_num = stage_entries[0][0] if stage_entries else "01"
    fm = {
        "id": slug,
        "title": title,
        "status": status,
        "tier": "multi",
        "current_stage": first_num,
        "created": today,
        "updated": today,
    }
    roadmap_lines = [
        f"- [ ] Stage {num} ({st_slug}): [stages/{num}-{st_slug}.md](stages/{num}-{st_slug}.md)"
        for num, st_slug in stage_entries
    ]
    roadmap_block = "\n".join(roadmap_lines) if roadmap_lines else "<!-- Add stages via work next --add-stage -->"
    body = (
        "## Goal\n"
        "<!-- One crisp outcome statement for the entire multi-stage effort. -->\n\n"
        "## Boundaries\n"
        "<!-- Scope limits, excluded areas, and guardrails. -->\n\n"
        "## Locked Decisions\n"
        "<!-- Global commitments and constraints that apply to EVERY stage. -->\n\n"
        "## Stage Roadmap\n"
        f"{roadmap_block}\n\n"
        "## Acceptance\n"
        "<!-- End-to-end criteria for declaring the overall work complete. -->\n"
    )
    return dump_frontmatter(fm, body, BRIEF_KEY_ORDER)


def render_stage_file(
    num: str,
    stage_slug: str,
    status: str = "pending",
    steps_content: Optional[str] = None,
    checkpoint_content: Optional[str] = None,
) -> str:
    today = today_str()
    fm = {
        "stage": num,
        "name": stage_slug,
        "status": status,
        "updated": today,
    }
    if steps_content is not None and steps_content.strip():
        steps_block = steps_content.strip()
    elif status == "active":
        steps_block = "- [ ] Confirm concrete steps for this stage"
    else:
        steps_block = "<!-- Expand concrete steps when activating this stage. -->"
    cp_block = (
        checkpoint_content.strip()
        if checkpoint_content is not None and checkpoint_content.strip()
        else "<!-- Record only non-git-derivable stage deltas (new constraints, open risks, note candidates) with exact pointers (file:line, relative links, commands) at stage close. -->"
    )
    body = (
        "## Locked Design\n"
        "<!-- Pre-agreed design choices, interfaces, and rejected options for this stage. -->\n\n"
        "## Exit Criteria\n"
        "<!-- Concrete conditions proving this stage is ready to hand off. -->\n\n"
        "## Steps\n"
        f"{steps_block}\n\n"
        "## Checkpoint\n"
        f"{cp_block}\n"
    )
    return dump_frontmatter(fm, body, STAGE_KEY_ORDER)


def render_note_file(
    status: str,
    kind: str,
    title: str,
    summary: str,
    tags: List[str],
    reason: Optional[str] = None,
) -> str:
    today = today_str()
    fm: Dict[str, Any] = {
        "title": title,
        "status": status,
        "kind": kind,
        "summary": summary,
        "tags": tags,
        "created": today,
        "updated": today,
    }
    key_order = ["title", "status", "kind", "summary", "tags", "created", "updated"]
    if reason:
        fm["reason"] = reason
        key_order.append("reason")

    if kind == "decision":
        mid_heading = "Conclusion" if status == "active" else "Proposal"
        mid_comment = (
            "<!-- State the current truth in present tense. -->"
            if status == "active"
            else "<!-- State the proposed or rejected approach clearly. -->"
        )
        body = (
            "## Why\n"
            "<!-- Rationale, goals, or environment context beyond what current code/git history already shows. -->\n\n"
            f"## {mid_heading}\n"
            f"{mid_comment}\n\n"
            "## Alternatives considered\n"
            "<!-- List considered options, their strongest case, and why rejected (or state that no viable alternative existed). -->\n\n"
            "## Tradeoffs & Revisit\n"
            "<!-- Gains, accepted costs, and concrete signal that warrants revisiting. -->\n"
        )
    elif kind == "boundary":
        body = (
            "## Rule\n"
            "<!-- Invariant, ownership boundary, or hard guarantee that must hold. -->\n\n"
            "## Why\n"
            "<!-- Underlying constraint or failure mode this guardrail prevents. -->\n\n"
            "## Revisit trigger\n"
            "<!-- Specific condition under which this boundary may be relaxed or retired. -->\n"
        )
    elif kind == "lesson":
        body = (
            "## Pitfall\n"
            "<!-- Observable symptom or mistake that cost time or caused failures. -->\n\n"
            "## Root cause\n"
            "<!-- Why it happened beneath the surface. -->\n\n"
            "## Guardrail\n"
            "<!-- Concrete action or check to keep operations safe going forward. -->\n"
        )
    else:  # context
        body = (
            "## Premise\n"
            "<!-- External convention, assumption, or time-bound constraint from stakeholders or environment. -->\n\n"
            "## Impact\n"
            "<!-- How this affects choices, workflows, or deliverables. -->\n\n"
            "## Source & Validity\n"
            "<!-- Where this came from and when to re-check if it still holds. -->\n"
        )
    return dump_frontmatter(fm, body, key_order)


def list_stage_files(work_dir: Path) -> List[Path]:
    stages_dir = work_dir / "stages"
    if not stages_dir.is_dir():
        return []
    files = [p for p in stages_dir.iterdir() if p.is_file() and p.suffix == ".md"]

    def sort_key(p: Path) -> Tuple[int, str]:
        m = STAGE_FILENAME_RE.match(p.name)
        return (int(m.group(1)) if m else 999999, p.name)

    return sorted(files, key=sort_key)


def check_relative_links(
    source_file: Path, body: str, root: Path, exempt_outside_dir: Optional[Path] = None
) -> List[str]:
    """Verify relative local Markdown links resolve to existing targets."""
    errors: List[str] = []
    exempt_resolved = exempt_outside_dir.resolve() if exempt_outside_dir is not None else None
    for _, raw_dest, target_part in _iter_relative_md_links(body):
        resolved = (source_file.parent / target_part).resolve()
        if exempt_resolved is not None:
            try:
                resolved.relative_to(exempt_resolved)
            except ValueError:
                continue
        if not resolved.exists():
            hint = ""
            store_candidate = (root / target_part).resolve()
            if store_candidate.exists():
                suggested = os.path.relpath(store_candidate, start=source_file.parent).replace("\\", "/")
                hint = f" (use file-relative path '{suggested}')"
            errors.append(f"{source_file}: Broken relative link '({raw_dest})'{hint}.")
    return errors


def _validate_roadmap_checkboxes(
    brief_path: Path,
    sections: List[Tuple[str, str]],
    stages_info: List[Dict[str, Any]],
    allow_prechecked_active_stage: bool = False,
    allow_legacy_backtick_done: bool = False,
) -> List[str]:
    roadmap_content = find_section_content(sections, ROADMAP_SECTION_ALIASES)
    if roadmap_content is None or not stages_info:
        return []
    stage_status_by_num = {
        st["stage"]: st["status"]
        for st in stages_info
        if st.get("status") in STAGE_STATUSES
    }
    if not stage_status_by_num:
        return []

    errors: List[str] = []
    masked_roadmap = _mask_fences_and_comments(roadmap_content)
    for raw_line in masked_roadmap.splitlines():
        parsed = _parse_roadmap_checkbox_line(raw_line)
        if parsed is None:
            continue
        mark, st_num = parsed
        st_status = stage_status_by_num.get(st_num)
        if st_status is None:
            continue
        expected_mark = "x" if st_status == "done" else " "
        actual_mark = mark.lower()
        if actual_mark != expected_mark:
            if allow_prechecked_active_stage and st_status == "active" and actual_mark == "x":
                continue
            checkbox_match = CHECKBOX_RE.match(raw_line)
            leading_stage = (
                ROADMAP_LEADING_STAGE_RE.match(checkbox_match.group(2).strip())
                if checkbox_match
                else None
            )
            if (
                allow_legacy_backtick_done
                and st_status == "done"
                and actual_mark == " "
                and leading_stage
                and "`" in leading_stage.group(0)
            ):
                continue
            errors.append(
                f"{brief_path}: Stage Roadmap checkbox for Stage {st_num} is '[{mark}]' "
                f"but stage status is '{st_status}' (expected '[{expected_mark}]'; "
                "CLI syncs roadmap checkboxes on 'work next --stage' and 'work next --to closed')."
            )
    return errors


def validate_work_dir(
    work_dir: Path,
    root: Path,
    expect_closed: bool = False,
    effective_status: Optional[str] = None,
    allow_prechecked_active_stage: bool = False,
    allow_legacy_backtick_done: bool = False,
) -> Tuple[List[str], Optional[Dict[str, Any]]]:
    """Validate a single work directory and return `(errors, summary_dict)`."""
    errors: List[str] = []
    if not expect_closed and not SLUG_RE.match(work_dir.name):
        errors.append(f"{work_dir}: Active work directory name must be lowercase kebab-case.")

    brief_path = work_dir / "brief.md"
    if not brief_path.is_file():
        errors.append(f"{brief_path}: Missing brief.md")
        return errors, None

    try:
        fm, body = parse_frontmatter(read_text_utf8(brief_path))
    except ByworkError as exc:
        errors.append(f"{brief_path}: {exc}")
        return errors, None

    for req_key in ("id", "title", "status", "tier", "created", "updated"):
        if req_key not in fm or str(fm[req_key]).strip() == "":
            errors.append(f"{brief_path}: Missing required frontmatter field '{req_key}'.")

    for dkey in ("created", "updated"):
        if dkey in fm and str(fm[dkey]).strip() and not is_valid_iso_date(fm[dkey]):
            errors.append(f"{brief_path}: Invalid '{dkey}' date '{fm[dkey]}' (expected YYYY-MM-DD).")

    work_id = str(fm.get("id", "")).strip()
    if work_id:
        if expect_closed:
            closed_pat = rf"\d{{4}}-\d{{2}}-\d{{2}}-{re.escape(work_id)}(?:-\d+)?"
            if work_dir.name != work_id and not re.fullmatch(closed_pat, work_dir.name):
                errors.append(
                    f"{brief_path}: Frontmatter id '{work_id}' mismatches closed directory '{work_dir.name}'."
                )
        else:
            if work_dir.name != work_id:
                errors.append(f"{brief_path}: Frontmatter id '{work_id}' mismatches directory '{work_dir.name}'.")

    status = str(fm.get("status", "")).strip()
    if status not in WORK_STATUSES:
        errors.append(f"{brief_path}: Invalid status '{status}' (expected one of {WORK_STATUSES}).")
    elif expect_closed and status != "closed":
        errors.append(f"{brief_path}: Work inside work/closed/ must have status 'closed', got '{status}'.")
    elif not expect_closed and status == "closed":
        errors.append(f"{brief_path}: Active work directory has status 'closed'; move via `work next --to closed`.")

    tier = str(fm.get("tier", "")).strip()
    if tier not in WORK_TIERS:
        errors.append(f"{brief_path}: Invalid tier '{tier}' (expected one of {WORK_TIERS}).")

    sections = split_sections(body)
    req_sections = BRIEF_MULTI_SECTIONS if tier == "multi" else BRIEF_SINGLE_SECTIONS
    check_status = effective_status or status
    require_populated = (not expect_closed) and (check_status in ("active", "verify"))
    for canonical, aliases in req_sections:
        content = find_section_content(sections, aliases)
        if content is None:
            errors.append(f"{brief_path}: Missing required section '## {canonical}'.")
        elif require_populated and canonical != "Checkpoint" and not _strip_html_comments(content):
            errors.append(
                f"{brief_path}: Section '## {canonical}' cannot be empty/comment-only while status is '{check_status}'."
            )

    exempt_dir = work_dir if expect_closed else None
    errors.extend(check_relative_links(brief_path, body, root, exempt_outside_dir=exempt_dir))

    stages_info: List[Dict[str, Any]] = []
    stage_files = list_stage_files(work_dir)
    if tier == "multi":
        stages_dir = work_dir / "stages"
        if not stages_dir.is_dir() or not stage_files:
            errors.append(f"{work_dir}: Multi-tier work requires at least one stage file in stages/.")
        else:
            for item in stages_dir.iterdir():
                if item.is_file() and item.suffix == ".md" and not STAGE_FILENAME_RE.match(item.name):
                    errors.append(f"{item}: Stage filename must match NN-<kebab-slug>.md.")
        seen_stage_nums: Set[str] = set()
        active_stages: List[str] = []
        for sf in stage_files:
            m = STAGE_FILENAME_RE.match(sf.name)
            if not m:
                continue
            try:
                sf_fm, sf_body = parse_frontmatter(read_text_utf8(sf))
            except ByworkError as exc:
                errors.append(f"{sf}: {exc}")
                continue
            st_num = str(sf_fm.get("stage", "")).strip()
            if st_num != m.group(1):
                errors.append(f"{sf}: Frontmatter stage '{st_num}' does not match filename prefix '{m.group(1)}'.")
            if st_num in seen_stage_nums:
                errors.append(f"{sf}: Duplicate stage number '{st_num}'.")
            seen_stage_nums.add(st_num)
            st_name = str(sf_fm.get("name", "")).strip()
            if not st_name:
                errors.append(f"{sf}: Missing frontmatter field 'name'.")
            st_updated = str(sf_fm.get("updated", "")).strip()
            if not st_updated:
                errors.append(f"{sf}: Missing frontmatter field 'updated'.")
            elif not is_valid_iso_date(st_updated):
                errors.append(f"{sf}: Invalid 'updated' date '{st_updated}' (expected YYYY-MM-DD).")
            st_status = str(sf_fm.get("status", "")).strip()
            if st_status not in STAGE_STATUSES:
                errors.append(f"{sf}: Invalid stage status '{st_status}' (expected {STAGE_STATUSES}).")
            if st_status == "active":
                active_stages.append(st_num)
            sf_sections = split_sections(sf_body)
            st_require_populated = require_populated and (st_status in ("active", "done"))
            for canonical, aliases in STAGE_REQUIRED_SECTIONS:
                sf_content = find_section_content(sf_sections, aliases)
                if sf_content is None:
                    errors.append(f"{sf}: Missing required section '## {canonical}'.")
                elif st_require_populated and canonical != "Checkpoint" and not _strip_html_comments(sf_content):
                    if canonical == "Steps" and st_status == "active" and check_status != "verify":
                        continue
                    errors.append(
                        f"{sf}: Section '## {canonical}' cannot be empty/comment-only when stage is '{st_status}'."
                    )
            errors.extend(check_relative_links(sf, sf_body, root, exempt_outside_dir=exempt_dir))
            stages_info.append(
                {
                    "path": sf,
                    "stage": st_num,
                    "name": st_name,
                    "status": st_status,
                    "sections": sf_sections,
                }
            )
        if len(active_stages) > 1:
            errors.append(f"{work_dir}: Multiple active stages found ({active_stages}); at most one may be active.")
        cur_stage = str(fm.get("current_stage", "")).strip()
        if not expect_closed and status != "closed":
            if not cur_stage:
                errors.append(f"{brief_path}: Multi-tier work must set 'current_stage'.")
            elif cur_stage not in seen_stage_nums:
                errors.append(f"{brief_path}: current_stage '{cur_stage}' does not match any stage file.")
            if status in ("active", "verify", "paused") and not active_stages:
                errors.append(f"{work_dir}: Multi-tier work in status '{status}' must have an active stage.")
            elif len(active_stages) == 1 and cur_stage and cur_stage != active_stages[0]:
                errors.append(
                    f"{brief_path}: current_stage '{cur_stage}' does not match active stage '{active_stages[0]}'."
                )
        elif expect_closed and active_stages:
            errors.append(f"{work_dir}: Closed work should not retain active stages ({active_stages}).")

        errors.extend(
            _validate_roadmap_checkboxes(
                brief_path,
                sections,
                stages_info,
                allow_prechecked_active_stage=allow_prechecked_active_stage,
                allow_legacy_backtick_done=expect_closed or allow_legacy_backtick_done,
            )
        )

    summary = {
        "dir": work_dir,
        "brief_path": brief_path,
        "fm": fm,
        "sections": sections,
        "stages": stages_info,
    }
    return errors, summary


def load_manifest(notes_dir: Path) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    manifest_path = notes_dir / "archived" / "manifest.json"
    if not manifest_path.exists():
        return None, []
    try:
        payload = json.loads(read_text_utf8(manifest_path))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
        return None, [f"{manifest_path}: Invalid JSON ({exc})."]
    if not isinstance(payload, dict) or not isinstance(payload.get("entries"), dict):
        return None, [f"{manifest_path}: Expected object with 'entries' mapping."]
    return payload, []


def check_git_manifest_append_only(manifest_path: Path, entries: Dict[str, Any]) -> List[str]:
    """If manifest.json is committed in git HEAD, ensure sealed entries are append-only."""
    errors: List[str] = []
    try:
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=str(manifest_path.parent),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=5,
        )
        if top.returncode != 0:
            return []
        repo_root = Path(top.stdout.strip()).resolve()
        rel = manifest_path.resolve().relative_to(repo_root).as_posix()
        show = subprocess.run(
            ["git", "show", f"HEAD:{rel}"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=5,
        )
        if show.returncode != 0 or not show.stdout.strip():
            return []
        old_payload = json.loads(show.stdout)
        old_entries = old_payload.get("entries", {})
        if isinstance(old_entries, dict):
            for key, meta in old_entries.items():
                if key not in entries:
                    errors.append(f"{manifest_path}: Sealed archive entry '{key}' was removed compared to git HEAD.")
                elif isinstance(meta, dict):
                    cur_meta = entries.get(key)
                    if not isinstance(cur_meta, dict) or cur_meta.get("sha256") != meta.get("sha256"):
                        errors.append(f"{manifest_path}: Sealed archive hash for '{key}' changed compared to git HEAD.")
    except (OSError, ValueError, json.JSONDecodeError, subprocess.SubprocessError):
        return []
    return errors


def verify_archive_integrity(notes_dir: Path) -> List[str]:
    errors: List[str] = []
    archived_dir = notes_dir / "archived"
    if not archived_dir.is_dir():
        return []

    manifest_path = archived_dir / "manifest.json"
    manifest, m_errors = load_manifest(notes_dir)
    errors.extend(m_errors)
    entries: Dict[str, Any] = manifest["entries"] if manifest else {}

    for item in archived_dir.iterdir():
        if item.is_file() and item.name != "manifest.json":
            errors.append(f"{item}: Stray file in notes/archived/ (must live under a kind directory).")
        elif item.is_dir() and item.name not in NOTE_KINDS:
            errors.append(f"{item}: Unknown directory in notes/archived/ (allowed kinds: {NOTE_KINDS}).")

    disk_archived: Dict[str, Path] = {}
    for kind in NOTE_KINDS:
        kdir = archived_dir / kind
        if not kdir.is_dir():
            continue
        for item in kdir.iterdir():
            if not item.is_file() or item.suffix != ".md":
                errors.append(f"{item}: Unexpected entry in notes/archived/{kind}/.")
                continue
            if not NOTE_FILENAME_RE.match(item.name):
                errors.append(f"{item}: Archived filename must match YYYY-MM-DD-<kebab-slug>.md.")
            rel_key = f"{kind}/{item.name}"
            disk_archived[rel_key] = item
            try:
                fm, _ = parse_frontmatter(read_text_utf8(item))
                if str(fm.get("status", "")).strip() != "archived":
                    errors.append(f"{item}: Archived note frontmatter status must be 'archived'.")
                if str(fm.get("kind", "")).strip() != kind:
                    errors.append(f"{item}: Archived note frontmatter kind must match '{kind}'.")
                for dkey in ("created", "updated", "archived"):
                    dval = str(fm.get(dkey, "")).strip()
                    if not dval:
                        if dkey == "archived":
                            errors.append(f"{item}: Archived note must include 'archived: YYYY-MM-DD' frontmatter.")
                    elif not is_valid_iso_date(dval):
                        errors.append(f"{item}: Invalid '{dkey}' date '{dval}' (expected YYYY-MM-DD).")
                if "tags" in fm and not isinstance(fm["tags"], list):
                    errors.append(f"{item}: Archived note frontmatter 'tags' must be a list.")
            except ByworkError as exc:
                errors.append(f"{item}: {exc}")

    if disk_archived and not manifest_path.exists():
        errors.append(f"{manifest_path}: Missing manifest.json for archived notes.")
        return errors

    for rel_key, meta in entries.items():
        if rel_key not in disk_archived:
            errors.append(f"{manifest_path}: Sealed archive '{rel_key}' is missing on disk.")
            continue
        expected_hash = meta.get("sha256") if isinstance(meta, dict) else None
        actual_hash = sha256_file(disk_archived[rel_key])
        if expected_hash != actual_hash:
            errors.append(
                f"{disk_archived[rel_key]}: SHA-256 mismatch against manifest.json (archived notes are immutable)."
            )

    for rel_key, fpath in disk_archived.items():
        if rel_key not in entries:
            errors.append(f"{fpath}: Unsealed note in notes/archived/ (missing from manifest.json).")

    if manifest_path.exists():
        errors.extend(check_git_manifest_append_only(manifest_path, entries))

    return errors


def validate_note_file(nfile: Path, expected_status: str, expected_kind: str, root: Path) -> List[str]:
    errors: List[str] = []
    if not NOTE_FILENAME_RE.match(nfile.name):
        errors.append(f"{nfile}: Filename must match YYYY-MM-DD-<kebab-slug>.md.")
    try:
        fm, body = parse_frontmatter(read_text_utf8(nfile))
    except ByworkError as exc:
        return [f"{nfile}: {exc}"]

    for req_key in ("title", "status", "kind", "summary", "created", "updated"):
        if req_key not in fm or str(fm[req_key]).strip() == "":
            errors.append(f"{nfile}: Missing required frontmatter field '{req_key}'.")

    for dkey in ("created", "updated"):
        if dkey in fm and str(fm[dkey]).strip() and not is_valid_iso_date(fm[dkey]):
            errors.append(f"{nfile}: Invalid '{dkey}' date '{fm[dkey]}' (expected YYYY-MM-DD).")

    if "tags" in fm and not isinstance(fm["tags"], list):
        errors.append(f"{nfile}: Frontmatter 'tags' must be a list (e.g. [tag1, tag2]).")

    fm_status = str(fm.get("status", "")).strip()
    fm_kind = str(fm.get("kind", "")).strip()
    if fm_status != expected_status:
        errors.append(f"{nfile}: Frontmatter status '{fm_status}' mismatches directory '{expected_status}'.")
    if fm_kind != expected_kind:
        errors.append(f"{nfile}: Frontmatter kind '{fm_kind}' mismatches directory '{expected_kind}'.")
    if expected_status == "rejected" and not str(fm.get("reason", "")).strip():
        errors.append(f"{nfile}: Rejected note must have a non-empty 'reason' frontmatter field.")

    sections = split_sections(body)
    req_list = NOTE_REQUIRED_SECTIONS.get((expected_status, expected_kind), [])
    for canonical, aliases in req_list:
        content = find_section_content(sections, aliases)
        if content is None:
            errors.append(f"{nfile}: Missing required section '## {canonical}'.")
        elif expected_status == "active" and not _strip_html_comments(content):
            errors.append(f"{nfile}: Active note section '## {canonical}' cannot be empty or comment-only.")

    alt_content = find_section_content(
        sections, ("alternatives considered", "alternatives", "备选方案", "考虑过的备选")
    )
    if alt_content and ALT_PLACEHOLDER_RE.search(alt_content):
        errors.append(f"{nfile}: Replace untouched placeholder in '## Alternatives considered'.")

    if expected_status == "active":
        for heading, _ in sections:
            if heading.lower() in FORBIDDEN_ACTIVE_HEADINGS:
                errors.append(
                    f"{nfile}: Active note contains proposal/plan heading '## {heading}'; convert to Conclusion/Tradeoffs."
                )

    errors.extend(check_relative_links(nfile, body, root))
    return errors


def verify_store(root: Path) -> List[str]:
    """Run full structural and archive integrity checks on a `.bywork` store."""
    errors: List[str] = []
    if not root.is_dir():
        return []

    allowed_root_entries = {"work", "notes", ".gitignore"}
    for item in root.iterdir():
        if item.name not in allowed_root_entries:
            errors.append(f"{item}: Unexpected entry inside .bywork/ root.")

    work_dir = root / "work"
    if work_dir.is_dir():
        for item in work_dir.iterdir():
            if item.is_file():
                errors.append(f"{item}: Stray file in work/ (works must be subdirectories).")
            elif item.name == "closed":
                for c_item in item.iterdir():
                    if not c_item.is_dir():
                        errors.append(f"{c_item}: Stray file in work/closed/.")
                    else:
                        w_errs, _ = validate_work_dir(c_item, root, expect_closed=True)
                        errors.extend(w_errs)
            else:
                w_errs, _ = validate_work_dir(item, root, expect_closed=False)
                errors.extend(w_errs)

    notes_dir = root / "notes"
    if notes_dir.is_dir():
        for item in notes_dir.iterdir():
            if item.is_file():
                errors.append(f"{item}: Stray file in notes/ (must live under status/kind/).")
            elif item.name not in NOTE_STATUSES:
                errors.append(f"{item}: Invalid status directory in notes/ (allowed: {NOTE_STATUSES}).")

        for status in ("active", "open", "rejected"):
            sdir = notes_dir / status
            if not sdir.is_dir():
                continue
            for item in sdir.iterdir():
                if item.is_file():
                    errors.append(f"{item}: Stray file in notes/{status}/ (must live under {status}/<kind>/).")
                elif item.name not in NOTE_KINDS:
                    errors.append(f"{item}: Invalid kind directory in notes/{status}/ (allowed: {NOTE_KINDS}).")
            for kind in NOTE_KINDS:
                kdir = sdir / kind
                if not kdir.is_dir():
                    continue
                for nfile in kdir.iterdir():
                    if not nfile.is_file() or nfile.suffix != ".md":
                        errors.append(f"{nfile}: Unexpected entry in notes/{status}/{kind}/.")
                        continue
                    errors.extend(validate_note_file(nfile, status, kind, root))

        errors.extend(verify_archive_integrity(notes_dir))

    return errors


def _can_render_relay_card(summary: Dict[str, Any]) -> bool:
    fm = summary.get("fm", {})
    work_id = str(fm.get("id", "")).strip()
    tier = str(fm.get("tier", "")).strip()
    status = str(fm.get("status", "")).strip()
    return bool(work_id) and tier in WORK_TIERS and status in ACTIVE_WORK_STATUSES


def _relay_section_height(sec: Dict[str, Any]) -> int:
    return 1 + sec["shown"] + (1 if sec["hidden"] > 0 else 0)


def _allocate_relay_sections(section_states: List[Dict[str, Any]], body_budget: int) -> None:
    while sum(_relay_section_height(st) for st in section_states) > body_budget:
        best_idx: Optional[int] = None
        best_key: Optional[Tuple[int, int, int, int, int]] = None
        for idx, st in enumerate(section_states):
            eligible = st["shown"] >= 2 if st["hidden"] > 0 else st["shown"] >= 3
            if not eligible:
                continue
            h = _relay_section_height(st)
            key = (
                h + 2 * (st["priority"] - 1),
                st["priority"],
                1 if st["hidden"] > 0 else 0,
                h,
                idx,
            )
            if best_key is None or key > best_key:
                best_key = key
                best_idx = idx
        if best_idx is None:
            break
        victim = section_states[best_idx]
        if victim["hidden"] > 0:
            victim["shown"] -= 1
            victim["hidden"] += 1
        else:
            victim["shown"] -= 2
            victim["hidden"] += 2


def _relay_section_specs(
    status: str,
    sections: List[Tuple[str, str]],
    rel_brief: str,
    active_stage: Optional[Dict[str, Any]],
) -> List[Tuple[str, Optional[str], str, int]]:
    boundaries_text = find_section_content(sections, ("boundaries", "non-goals", "边界", "非目标"))
    decisions_text = find_section_content(
        sections, ("locked decisions", "decisions", "constraints", "锁定决策", "硬约束")
    )
    acceptance_text = find_section_content(sections, ("acceptance", "acceptance criteria", "验收标准", "验收"))
    st_sections = active_stage.get("sections", []) if active_stage is not None else []
    st_design_text = (
        find_section_content(st_sections, ("locked design", "design", "锁定设计", "阶段方案"))
        if active_stage is not None
        else None
    )
    st_exit_text = (
        find_section_content(st_sections, ("exit criteria", "acceptance", "退出条件", "阶段验收"))
        if active_stage is not None
        else None
    )

    if status == "verify":
        specs: List[Tuple[str, Optional[str], str, int]] = [
            ("Boundaries", boundaries_text, rel_brief, 2),
            ("Locked Decisions", decisions_text, rel_brief, 2),
            ("Acceptance", acceptance_text, rel_brief, 1),
        ]
        if active_stage is not None:
            specs.append(("Stage Exit Criteria", st_exit_text, "stage file", 1))
            specs.append(("Stage Locked Design", st_design_text, "stage file", 3))
        return specs

    specs = [
        ("Boundaries", boundaries_text, rel_brief, 1),
        ("Locked Decisions", decisions_text, rel_brief, 1),
    ]
    if status == "clarify":
        specs.append(("Acceptance", acceptance_text, rel_brief, 1))
    if active_stage is not None:
        specs.append(("Stage Locked Design", st_design_text, "stage file", 2))
        specs.append(("Stage Exit Criteria", st_exit_text, "stage file", 1))
    return specs


def _find_active_stage(summary: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    fm = summary.get("fm", {})
    tier = str(fm.get("tier") or "single")
    stages = summary.get("stages", [])
    if tier != "multi" or not stages:
        return None
    cur_num = str(fm.get("current_stage", "")).strip()
    for st in stages:
        if st.get("stage") == cur_num or st.get("status") == "active":
            return st
    return stages[0]


def format_relay_card(summary: Dict[str, Any], root: Path) -> str:
    """Format a compact anti-drift Relay Card echoing boundaries, locked decisions, and next step."""
    fm = summary.get("fm", {})
    brief_path: Path = summary["brief_path"]
    sections = summary.get("sections", [])
    work_id = str(fm.get("id") or summary["dir"].name)
    tier = str(fm.get("tier") or "single")
    status = str(fm.get("status") or "unknown")
    stages = summary.get("stages", [])

    try:
        rel_brief = brief_path.relative_to(root.parent).as_posix()
    except ValueError:
        rel_brief = brief_path.as_posix()

    header: List[str] = [
        f"=== WORK: {work_id} [{tier} | {status}] ===",
        f"Brief: {rel_brief}",
    ]

    goal_text = find_section_content(sections, ("goal", "目标"))
    goal_items, goal_more = extract_bullets(goal_text, limit=1, max_chars=140)
    if goal_items:
        goal_line = f"Goal: {goal_items[0]}"
        if goal_more > 0:
            goal_line += f" (+{goal_more} more)"
        header.append(goal_line)

    rel_stage = ""
    active_stage = _find_active_stage(summary)
    if active_stage is not None:
        try:
            rel_stage = active_stage["path"].relative_to(root.parent).as_posix()
        except ValueError:
            rel_stage = active_stage["path"].as_posix()
        header.append(
            f"Stage: {active_stage.get('stage', '??')}/{len(stages):02d} ({active_stage.get('name', '?')}) -> {rel_stage}"
        )

    steps_source = active_stage.get("sections", []) if active_stage else sections
    steps_content = find_section_content(steps_source, ("steps", "步骤"))
    done_cnt, total_cnt, next_step = count_steps(steps_content)
    if total_cnt == 0:
        header.append("Progress: 0/0 steps defined (unexpanded)")
    elif done_cnt == total_cnt:
        header.append(f"Progress: {done_cnt}/{total_cnt} steps done (ALL STEPS DONE)")
    else:
        header.append(f"Progress: {done_cnt}/{total_cnt} steps done | Next: {next_step}")

    section_states: List[Dict[str, Any]] = []
    for label, sec_text, source_hint, prio in _relay_section_specs(status, sections, rel_brief, active_stage):
        items, more = extract_bullets(sec_text, limit=8)
        if not items:
            continue
        section_states.append(
            {
                "label": label,
                "items": items,
                "shown": len(items),
                "hidden": more,
                "source_hint": source_hint,
                "priority": prio,
            }
        )

    footer: List[str] = []
    if status == "clarify":
        footer.append("Focus: Inspect workspace & search notes/ first; lock Stage designs before starting.")
        footer.append(f"Next Command: bywork.py work next {work_id} --to active")
    elif status == "active":
        footer.append(
            "Focus: Follow Boundaries & Locked Decisions; settle user-approved insights with `note new --audit-only` or stage Checkpoint."
        )
        if total_cnt > 0 and done_cnt == total_cnt:
            if active_stage:
                cur_idx = stages.index(active_stage)
                if cur_idx + 1 < len(stages):
                    nxt = stages[cur_idx + 1]
                    footer.append(
                        f"Next Command: Update Checkpoint, then run `bywork.py work next {work_id} --stage {nxt['stage']}`"
                    )
                else:
                    footer.append(
                        f"Next Command: Final stage complete — run `bywork.py work next {work_id} --to verify`"
                    )
            else:
                footer.append(f"Next Command: All steps done — run `bywork.py work next {work_id} --to verify`")
        elif total_cnt == 0 and active_stage:
            footer.append(
                f"Next Command: Expand ## Steps in {rel_stage}, or run `bywork.py work next {work_id} --to paused` to hand off"
            )
        else:
            footer.append("Next Command: Complete remaining steps, batch-tick [x] at milestones, then run `bywork.py status`")
    elif status == "verify":
        footer.append(
            "Focus: Verify Acceptance with real command output (or label '未实测'), settle Checkpoint, and get user approval before closing."
        )
        footer.append(f"Next Command: After user approves, run `bywork.py work next {work_id} --to closed`")
    elif status == "paused":
        if total_cnt == 0 and active_stage:
            footer.append("Focus: Paused at stage boundary; inspect Checkpoint & Locked Decisions, then expand ## Steps on resume.")
        else:
            footer.append("Focus: Paused cleanly; inspect Checkpoint and Locked Decisions before resuming.")
        footer.append(f"Next Command: bywork.py work next {work_id} --to active")

    max_lines = 42
    total_lines = len(header) + sum(_relay_section_height(st) for st in section_states) + len(footer)
    trimmed = total_lines > max_lines
    if trimmed:
        body_budget = max(0, max_lines - len(header) - len(footer) - 1)
        _allocate_relay_sections(section_states, body_budget)

    body_lines: List[str] = []
    for st in section_states:
        body_lines.append(f"{st['label']}:")
        for item in st["items"][: st["shown"]]:
            body_lines.append(f"  - {item}")
        if st["hidden"] > 0:
            body_lines.append(
                f"  - [TRUNCATED] +{st['hidden']} more item(s) — open {st['source_hint']} to read all constraints"
            )

    lines = list(header) + body_lines
    if trimmed:
        keep_body = max(4, max_lines - len(footer) - 1)
        if len(lines) > keep_body:
            lines = lines[:keep_body]
        lines.append("[NOTE] Relay Card trimmed to fit — full details remain in brief/stage file.")
    lines.extend(footer)
    return "\n".join(lines)


def count_notes(notes_dir: Path) -> Dict[str, int]:
    counts = {s: 0 for s in NOTE_STATUSES}
    if not notes_dir.is_dir():
        return counts
    for s in NOTE_STATUSES:
        sdir = notes_dir / s
        if not sdir.is_dir():
            continue
        counts[s] = sum(1 for p in sdir.rglob("*.md") if p.is_file())
    return counts


def count_closed_works(work_dir: Path) -> int:
    closed_dir = work_dir / "closed"
    if not closed_dir.is_dir():
        return 0
    return sum(1 for p in closed_dir.iterdir() if p.is_dir())


def list_active_work_dirs(root: Path) -> List[Path]:
    work_dir = root / "work"
    if not work_dir.is_dir():
        return []
    return sorted(p for p in work_dir.iterdir() if p.is_dir() and p.name != "closed")


def tokenize_for_audit(text: str) -> Set[str]:
    low = text.lower()
    tokens: Set[str] = set()
    for word in re.findall(r"[a-z0-9]{2,}", low):
        if word in EN_AUDIT_STOPWORDS:
            continue
        if word.isdigit() and len(word) <= 4:
            continue
        tokens.add(word)
    for cjk_run in re.findall(r"[\u4e00-\u9fff]+", low):
        if len(cjk_run) == 1:
            if cjk_run not in ZH_AUDIT_STOPWORDS:
                tokens.add(cjk_run)
        else:
            for i in range(len(cjk_run) - 1):
                bg = cjk_run[i : i + 2]
                if bg not in ZH_AUDIT_STOPWORDS:
                    tokens.add(bg)
    return tokens


def scan_note_overlaps(notes_dir: Path, query_text: str) -> List[Dict[str, Any]]:
    q_tokens = tokenize_for_audit(query_text)
    if not q_tokens or not notes_dir.is_dir():
        return []
    hits: List[Dict[str, Any]] = []
    for status in ("active", "open", "rejected"):
        sdir = notes_dir / status
        if not sdir.is_dir():
            continue
        for md_file in sorted(sdir.rglob("*.md")):
            try:
                fm, _ = parse_frontmatter(read_text_utf8(md_file))
            except (ByworkError, OSError, UnicodeDecodeError):
                continue
            tags = fm.get("tags", [])
            tag_str = " ".join(str(t) for t in tags) if isinstance(tags, list) else str(tags)
            m_name = NOTE_FILENAME_RE.match(md_file.name)
            stem_topic = m_name.group(2).replace("-", " ") if m_name else md_file.stem
            cand_text = " ".join(
                [
                    stem_topic,
                    str(fm.get("title", "")),
                    str(fm.get("summary", "")),
                    tag_str,
                ]
            )
            c_tokens = tokenize_for_audit(cand_text)
            shared = sorted(q_tokens & c_tokens)
            if shared:
                hits.append(
                    {
                        "path": md_file,
                        "status": status,
                        "kind": str(fm.get("kind", "")),
                        "title": str(fm.get("title", md_file.stem)),
                        "summary": str(fm.get("summary", "")),
                        "shared": shared,
                    }
                )
    hits.sort(key=lambda h: len(h["shared"]), reverse=True)
    return hits[:8]


def _inbound_search_candidates(root: Path) -> List[Path]:
    candidates: List[Path] = []
    for status in ("active", "open", "rejected"):
        sdir = root / "notes" / status
        if sdir.is_dir():
            candidates.extend(sorted(sdir.rglob("*.md")))
    for wdir in list_active_work_dirs(root):
        candidates.extend(sorted(wdir.rglob("*.md")))
    return candidates


def find_inbound_links(
    root: Path, old_target: Path, match_subtree: bool = False
) -> List[Tuple[Path, int, str]]:
    """Find relative links inside non-archived notes and active works pointing to `old_target` (or inside it)."""
    old_resolved = old_target.resolve()
    hits: List[Tuple[Path, int, str]] = []
    for cand in _inbound_search_candidates(root):
        cand_resolved = cand.resolve()
        if cand_resolved == old_resolved:
            continue
        if match_subtree and old_resolved in cand_resolved.parents:
            continue
        try:
            body = read_text_utf8(cand)
        except (OSError, UnicodeDecodeError):
            continue
        for line_no, raw_dest, target_part in _iter_relative_md_links(body):
            resolved = (cand.parent / target_part).resolve()
            matched = resolved == old_resolved or (
                match_subtree and (resolved == old_resolved or old_resolved in resolved.parents)
            )
            if matched:
                hits.append((cand, line_no, raw_dest))
    return hits


def resolve_note_path(raw_path: str, root: Path) -> Path:
    p = Path(raw_path).expanduser()
    if p.is_file():
        return p.resolve()
    rel_notes = (root / "notes" / raw_path).resolve()
    if rel_notes.is_file():
        return rel_notes
    rel_root = (root / raw_path).resolve()
    if rel_root.is_file():
        return rel_root
    raise ByworkError(f"Note file not found: {raw_path}")


# ---------------------------------------------------------------------------
# Subcommand Handlers
# ---------------------------------------------------------------------------


def cmd_init(args: argparse.Namespace) -> int:
    root, scope = resolve_store_root(args, create_if_missing=True)
    if args.ignore_work:
        gi_path = root / ".gitignore"
        existing = read_text_utf8(gi_path) if gi_path.exists() else ""
        normalized_existing = existing.replace("\r\n", "\n").replace("\r", "\n")
        lines = [ln.strip() for ln in normalized_existing.splitlines() if ln.strip()]
        if not any(ln in ("work/", "/work/") for ln in lines):
            new_text = (normalized_existing.rstrip("\n") + "\nwork/\n").lstrip("\n")
            write_text_utf8(gi_path, new_text)
    print(f"Initialized bywork store ({scope}): {root}")
    if args.print_anchor:
        print("\n# Optional AGENTS.md / CLAUDE.md anchor (3 lines):")
        print("- Before non-trivial work or decisions, run `bywork.py status` and search `.bywork/notes/{active,rejected}/` (or `~/.bywork/notes/`).")
        print("- Load the `bywork` skill for multi-step/cross-session work or recording durable decisions, boundaries, and lessons.")
        print("- Investigate regressions by searching `.bywork/work/closed/` after checking active/rejected notes.")
    return 0


def _format_work_index_line(summary: Dict[str, Any]) -> str:
    fm = summary.get("fm", {})
    work_id = str(fm.get("id") or summary["dir"].name)
    tier = str(fm.get("tier") or "single")
    status = str(fm.get("status") or "unknown")
    title = str(fm.get("title") or work_id)
    stage_note = ""
    if tier == "multi":
        active_stage = _find_active_stage(summary)
        if active_stage is not None:
            cur_num = str(active_stage.get("stage") or fm.get("current_stage") or "??")
            st_name = str(active_stage.get("name") or "?")
            stage_note = f"  (Stage {cur_num}: {st_name})"
    return f"  - {work_id}  [{tier} | {status}]  {title}{stage_note}"


def cmd_status(args: argparse.Namespace) -> int:
    root, scope = resolve_store_root(args, create_if_missing=False)
    global_dir = get_global_dir()
    exists = root.is_dir()
    target_slug = validate_slug(args.work, "work slug") if getattr(args, "work", None) else None
    show_all = bool(getattr(args, "all", False))

    renderable_summaries: List[Dict[str, Any]] = []
    parse_warnings: List[str] = []
    if target_slug:
        if not exists:
            raise ByworkError(f"No {scope} store found at {root}.")
        target_dir = root / "work" / target_slug
        if not target_dir.is_dir():
            raise ByworkError(f"Active work '{target_slug}' not found at {target_dir}.")
        errs, summary = validate_work_dir(target_dir, root, expect_closed=False)
        if errs:
            parse_warnings.extend(errs)
        if summary is not None and _can_render_relay_card(summary):
            renderable_summaries.append(summary)
    elif exists:
        for wdir in list_active_work_dirs(root):
            errs, summary = validate_work_dir(wdir, root, expect_closed=False)
            if errs:
                parse_warnings.extend(errs)
            if summary is not None and _can_render_relay_card(summary):
                renderable_summaries.append(summary)

    index_mode = (not target_slug) and (not show_all) and (len(renderable_summaries) >= 2)
    notes_counts = count_notes(root / "notes") if exists else {s: 0 for s in NOTE_STATUSES}
    closed_cnt = count_closed_works(root / "work") if exists else 0
    global_counts = count_notes(global_dir / "notes") if (scope != "global" and global_dir.is_dir()) else None

    if args.json:
        active_works_payload: List[Dict[str, Any]] = []
        for s in renderable_summaries:
            entry: Dict[str, Any] = {
                "id": s["fm"].get("id"),
                "title": s["fm"].get("title"),
                "status": s["fm"].get("status"),
                "tier": s["fm"].get("tier"),
                "current_stage": s["fm"].get("current_stage"),
                "brief_path": str(s["brief_path"]),
            }
            if not index_mode:
                entry["relay_card"] = format_relay_card(s, root)
            active_works_payload.append(entry)

        payload: Dict[str, Any] = {
            "scope": scope,
            "root": str(root),
            "exists": exists,
            "mode": "index" if index_mode else "detail",
            "active_works": active_works_payload,
            "notes_counts": notes_counts,
            "closed_works_count": closed_cnt,
            "warnings": parse_warnings,
        }
        if target_slug:
            payload["work"] = target_slug
        if global_counts is not None:
            payload["global_root"] = str(global_dir)
            payload["global_notes_counts"] = global_counts
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if not exists:
        print(f"No {scope} store found at {root}. Run `bywork.py init` or `work new` when starting managed work.")
    else:
        if not renderable_summaries:
            if target_slug:
                print(f"[{scope}] Active work '{target_slug}' cannot render a valid Relay Card.")
            else:
                print(f"[{scope}] No valid active works in {root / 'work'}.")
        elif index_mode:
            print(
                f"Multiple active works in {root / 'work'} ({len(renderable_summaries)})"
                " — claim yours with `status --work SLUG` (or pass `--all`):"
            )
            for s in renderable_summaries:
                print(_format_work_index_line(s))
        else:
            for idx, s in enumerate(renderable_summaries):
                if idx:
                    print("")
                print(format_relay_card(s, root))
        print("")
        print(
            f"Store ({scope}): notes active={notes_counts['active']}, rejected={notes_counts['rejected']}, "
            f"open={notes_counts['open']}, archived={notes_counts['archived']} | closed_works={closed_cnt}"
        )
        print(
            f"Search paths: {(root / 'notes' / 'active')} | {(root / 'notes' / 'rejected')} | {(root / 'work' / 'closed')}"
        )

    if global_counts is not None:
        g_active = len(list_active_work_dirs(global_dir))
        print(
            f"Global ({global_dir}): active_works={g_active} | notes active={global_counts['active']}, "
            f"rejected={global_counts['rejected']}, open={global_counts['open']}"
        )

    if parse_warnings:
        print("\n[WARNINGS] Run `bywork.py verify` for details:")
        for w in parse_warnings[:5]:
            print(f"  - {w}")
    return 0


def cmd_work_new(args: argparse.Namespace) -> int:
    slug = validate_slug(args.slug, "work slug")

    stage_slugs: List[str] = []
    if args.stages is not None:
        raw_parts = [s.strip() for s in args.stages.split(",")]
        if not raw_parts or any(not part for part in raw_parts):
            raise ByworkError("--stages must be a non-empty comma-separated list of kebab-case stage slugs.")
        stage_slugs = [validate_slug(part, "stage slug") for part in raw_parts]
        if len(set(stage_slugs)) != len(stage_slugs):
            raise ByworkError(f"Duplicate stage slugs in --stages: {stage_slugs}.")

    root, _ = resolve_store_root(args, create_if_missing=True)
    work_dir = root / "work" / slug
    if work_dir.exists():
        raise ByworkError(f"Work '{slug}' already exists at {work_dir}.")

    title = args.title.strip() if args.title else title_from_slug(slug)
    work_dir.mkdir(parents=True, exist_ok=True)
    created_files: List[Path] = []
    if not stage_slugs:
        brief_path = work_dir / "brief.md"
        write_text_utf8(brief_path, render_brief_single(slug, title))
        created_files.append(brief_path)
    else:
        stage_entries = [(f"{i:02d}", st) for i, st in enumerate(stage_slugs, start=1)]
        brief_path = work_dir / "brief.md"
        write_text_utf8(brief_path, render_brief_multi(slug, title, stage_entries))
        created_files.append(brief_path)
        stages_dir = work_dir / "stages"
        stages_dir.mkdir(parents=True, exist_ok=True)
        for i, (num, st) in enumerate(stage_entries):
            st_status = "active" if i == 0 else "pending"
            st_path = stages_dir / f"{num}-{st}.md"
            write_text_utf8(st_path, render_stage_file(num, st, status=st_status))
            created_files.append(st_path)

    print("Created work:")
    for f in created_files:
        print(f"  - {f}")
    _, summary = validate_work_dir(work_dir, root, expect_closed=False)
    if summary:
        print("")
        print(format_relay_card(summary, root))
    return 0


def _update_roadmap_checkbox(body: str, stage_num: str, checked: bool) -> str:
    target_mark = "x" if checked else " "
    normalized = body.replace("\r\n", "\n").replace("\r", "\n")
    matches = list(H2_RE.finditer(_mask_fences_and_comments(normalized)))
    alias_set = set(ROADMAP_SECTION_ALIASES)
    span_start = 0
    span_end = len(normalized)
    for idx, m in enumerate(matches):
        if m.group(1).strip().lower() in alias_set:
            span_start = m.end()
            span_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(normalized)
            break

    target_region = normalized[span_start:span_end]
    masked_lines = _mask_fences_and_comments(target_region).splitlines()
    orig_lines = target_region.splitlines(keepends=True)
    updated_lines: List[str] = []
    for idx, orig_line in enumerate(orig_lines):
        masked_line = masked_lines[idx] if idx < len(masked_lines) else ""
        parsed = _parse_roadmap_checkbox_line(masked_line)
        if parsed is not None and parsed[1] == stage_num:
            orig_line = re.sub(r"^(\s*-\s*\[)[ xX](\])", rf"\g<1>{target_mark}\g<2>", orig_line, count=1)
        updated_lines.append(orig_line)
    return normalized[:span_start] + "".join(updated_lines) + normalized[span_end:]


def _collect_transition_notes(
    summary: Dict[str, Any],
    target_status: Optional[str] = None,
    prev_status: Optional[str] = None,
    forward_done_stages: Optional[List[Dict[str, Any]]] = None,
) -> List[str]:
    notes: List[str] = []
    fm = summary.get("fm", {})
    slug = str(fm.get("id") or summary["dir"].name)
    tier = str(fm.get("tier") or "single")
    sections = summary.get("sections", [])
    stages = summary.get("stages", [])

    if forward_done_stages:
        for st in forward_done_stages:
            st_sections = st.get("sections", [])
            s_done, s_total, _ = count_steps(find_section_content(st_sections, ("steps", "步骤")))
            if s_total > s_done:
                notes.append(
                    f"[NOTE] Stage {st['stage']} ({st['name']}) marked done with {s_total - s_done} unchecked ## Steps item(s)."
                )
            e_done, e_total, _ = count_steps(
                find_section_content(st_sections, ("exit criteria", "acceptance", "退出条件", "阶段验收"))
            )
            if e_total > e_done:
                notes.append(
                    f"[NOTE] Stage {st['stage']} ({st['name']}) marked done with {e_total - e_done} unchecked ## Exit Criteria item(s)."
                )

    if target_status not in ("verify", "closed"):
        return notes

    acc_text = find_section_content(sections, ("acceptance", "acceptance criteria", "验收标准", "验收"))
    a_done, a_total, _ = count_steps(acc_text)

    if target_status == "verify":
        active_stage = _find_active_stage(summary) if tier == "multi" else None
        steps_source = active_stage.get("sections", []) if active_stage is not None else sections
        s_done, s_total, _ = count_steps(find_section_content(steps_source, ("steps", "步骤")))
        if s_total > s_done:
            scope_lbl = f"Stage {active_stage['stage']}" if active_stage is not None else "brief"
            notes.append(
                f"[NOTE] {scope_lbl} still has {s_total - s_done} unchecked ## Steps item(s) on transition to 'verify'."
            )
        if tier == "multi":
            pending_stages = [st["stage"] for st in stages if st.get("status") == "pending"]
            if pending_stages:
                notes.append(
                    f"[NOTE] Multi-stage work still has pending stage(s) {', '.join(pending_stages)} on transition to 'verify'."
                )
        if a_total > a_done:
            notes.append(
                f"[NOTE] ## Acceptance has {a_total - a_done} unchecked item(s) — verify and mark [x] or label '未实测' before closing."
            )
        if not _has_observable_anchor(acc_text):
            notes.append(
                "[NOTE] ## Acceptance lacks an observable check anchor (command, test, path, metric) — cite real command output or label '未实测'."
            )
    elif target_status == "closed":
        if tier == "multi":
            unchecked_step_stages: List[str] = []
            unchecked_exit_stages: List[str] = []
            pending_stages = [st["stage"] for st in stages if st.get("status") == "pending"]
            for st in stages:
                st_sections = st.get("sections", [])
                s_done, s_total, _ = count_steps(find_section_content(st_sections, ("steps", "步骤")))
                if s_total > s_done:
                    unchecked_step_stages.append(f"{st['stage']} ({s_total - s_done})")
                e_done, e_total, _ = count_steps(
                    find_section_content(st_sections, ("exit criteria", "acceptance", "退出条件", "阶段验收"))
                )
                if e_total > e_done:
                    unchecked_exit_stages.append(f"{st['stage']} ({e_total - e_done})")
            if unchecked_step_stages:
                notes.append(
                    f"[NOTE] Closing work '{slug}' with unchecked ## Steps in stage(s): {', '.join(unchecked_step_stages)}."
                )
            if pending_stages:
                notes.append(
                    f"[NOTE] Closing multi-stage work '{slug}' with pending stage(s): {', '.join(pending_stages)}."
                )
            if unchecked_exit_stages:
                notes.append(
                    f"[NOTE] Closing work '{slug}' with unchecked stage ## Exit Criteria in stage(s): {', '.join(unchecked_exit_stages)}."
                )
        else:
            s_done, s_total, _ = count_steps(find_section_content(sections, ("steps", "步骤")))
            if s_total > s_done:
                notes.append(
                    f"[NOTE] Closing work '{slug}' with {s_total - s_done} unchecked ## Steps item(s)."
                )
        if a_total > a_done:
            notes.append(
                f"[NOTE] Closing work '{slug}' with {a_total - a_done} unchecked ## Acceptance item(s)."
            )
        if not _has_observable_anchor(acc_text):
            notes.append(
                "[NOTE] ## Acceptance lacks an observable check anchor (command, test, path, metric) — ensure real command output or '未实测' is recorded."
            )
        if prev_status and prev_status != "verify":
            notes.append(
                f"[NOTE] Closed work '{slug}' directly from status '{prev_status}' (without passing through 'verify')."
            )

    return notes


def _match_stage_file(stages: List[Dict[str, Any]], token: str) -> Dict[str, Any]:
    tok = token.strip().lower()
    padded = tok.zfill(2) if tok.isdigit() else tok
    for st in stages:
        if (
            st["stage"].lower() == padded
            or st["name"].lower() == tok
            or st["path"].stem.lower() == tok
        ):
            return st
    raise ByworkError(f"Stage '{token}' not found (available: {[st['path'].stem for st in stages]}).")


def _append_to_h2_section(body: str, aliases: Tuple[str, ...], line_to_add: str) -> str:
    normalized = body.replace("\r\n", "\n").replace("\r", "\n")
    matches = list(H2_RE.finditer(_mask_fences_and_comments(normalized)))
    alias_set = {a.lower() for a in aliases}
    for idx, m in enumerate(matches):
        if m.group(1).strip().lower() in alias_set:
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(normalized)
            before = normalized[:end].rstrip()
            after = normalized[end:]
            return before + "\n" + line_to_add + "\n\n" + after.lstrip("\n")
    return normalized.rstrip() + "\n\n" + line_to_add + "\n"


def cmd_work_next(args: argparse.Namespace) -> int:
    slug = validate_slug(args.slug, "work slug")
    if not args.to and not args.stage and not args.add_stage:
        raise ByworkError("Specify at least one action: --to, --stage, or --add-stage.")

    root, _ = resolve_store_root(args, create_if_missing=False)
    work_dir = root / "work" / slug
    if not work_dir.is_dir():
        raise ByworkError(f"Active work '{slug}' not found at {work_dir}.")

    allow_prechecked = bool(args.stage or args.to == "closed")
    errs, summary = validate_work_dir(
        work_dir,
        root,
        expect_closed=False,
        allow_prechecked_active_stage=allow_prechecked,
        allow_legacy_backtick_done=bool(args.stage or args.to == "closed"),
    )
    if errs or summary is None:
        raise ByworkError("Pre-transition validation failed:\n  " + "\n  ".join(errs))

    fm = dict(summary["fm"])
    brief_path: Path = summary["brief_path"]
    today = today_str()
    transition_notes: List[str] = []

    # 1. Handle --add-stage (upgrade single -> multi preserving current work as 01-<current-name>, or append stage)
    if args.add_stage:
        new_st_slug = validate_slug(args.add_stage.strip(), "stage slug")
        _, body = parse_frontmatter(read_text_utf8(brief_path))
        sections = split_sections(body)
        if fm["tier"] == "single":
            first_slug = validate_slug((args.current_name or "initial").strip(), "current stage slug")
            if first_slug == new_st_slug:
                raise ByworkError(
                    f"Initial stage slug '{first_slug}' collides with --add-stage '{new_st_slug}'; pass --current-name."
                )
            old_steps = find_section_content(sections, ("steps", "步骤")) or ""
            old_cp = find_section_content(sections, ("checkpoint", "检查点")) or ""
            stages_dir = work_dir / "stages"
            stages_dir.mkdir(parents=True, exist_ok=True)
            st1_path = stages_dir / f"01-{first_slug}.md"
            st2_path = stages_dir / f"02-{new_st_slug}.md"
            write_text_utf8(
                st1_path,
                render_stage_file("01", first_slug, status="active", steps_content=old_steps, checkpoint_content=old_cp),
            )
            write_text_utf8(st2_path, render_stage_file("02", new_st_slug, status="pending"))

            goal = find_section_content(sections, ("goal", "目标")) or ""
            boundaries = find_section_content(sections, ("boundaries", "non-goals", "边界", "非目标")) or ""
            locked = find_section_content(sections, ("locked decisions", "decisions", "constraints", "锁定决策", "硬约束")) or ""
            acceptance = find_section_content(sections, ("acceptance", "acceptance criteria", "验收标准", "验收")) or ""
            roadmap_block = (
                f"- [ ] Stage 01 ({first_slug}): [stages/01-{first_slug}.md](stages/01-{first_slug}.md)\n"
                f"- [ ] Stage 02 ({new_st_slug}): [stages/02-{new_st_slug}.md](stages/02-{new_st_slug}.md)"
            )
            new_body = (
                f"## Goal\n{goal}\n\n"
                f"## Boundaries\n{boundaries}\n\n"
                f"## Locked Decisions\n{locked}\n\n"
                f"## Stage Roadmap\n{roadmap_block}\n\n"
                f"## Acceptance\n{acceptance}\n"
            )
            fm["tier"] = "multi"
            fm["current_stage"] = "01"
            fm["updated"] = today
            write_text_utf8(brief_path, dump_frontmatter(fm, new_body, BRIEF_KEY_ORDER))
            print(f"Upgraded work '{slug}' to multi-stage: active Stage 01 ({st1_path.name}), added Stage 02 ({st2_path.name})")
        else:
            existing = summary["stages"]
            if any(st["name"] == new_st_slug for st in existing):
                raise ByworkError(f"Stage slug '{new_st_slug}' already exists in work '{slug}'.")
            next_num_int = max((int(st["stage"]) for st in existing), default=0) + 1
            next_num = f"{next_num_int:02d}"
            st_path = work_dir / "stages" / f"{next_num}-{new_st_slug}.md"
            write_text_utf8(st_path, render_stage_file(next_num, new_st_slug, status="pending"))
            roadmap_line = (
                f"- [ ] Stage {next_num} ({new_st_slug}): [stages/{next_num}-{new_st_slug}.md](stages/{next_num}-{new_st_slug}.md)"
            )
            new_body = _append_to_h2_section(body, ("stage roadmap", "stages", "阶段路线图", "阶段列表"), roadmap_line)
            fm["updated"] = today
            write_text_utf8(brief_path, dump_frontmatter(fm, new_body, BRIEF_KEY_ORDER))
            print(f"Added Stage {next_num}: {st_path}")

        _, summary = validate_work_dir(work_dir, root, expect_closed=False)
        if summary is None:
            raise ByworkError("Failed to reload work summary after --add-stage.")
        fm = dict(summary["fm"])

    # 2. Handle --stage switch
    if args.stage:
        if fm["tier"] != "multi":
            raise ByworkError(f"Work '{slug}' is single-tier; use --add-stage to upgrade to multi-stage first.")
        stages = summary["stages"]
        target_st = _match_stage_file(stages, args.stage)
        target_idx = stages.index(target_st)
        forward_done_stages: List[Dict[str, Any]] = []
        for idx, st in enumerate(stages):
            if st["status"] == "active" and st["stage"] != target_st["stage"] and idx < target_idx:
                prior_steps = find_section_content(st["sections"], ("steps", "步骤"))
                if not prior_steps or not _strip_html_comments(prior_steps):
                    raise ByworkError(
                        f"Cannot mark Stage {st['stage']} ({st['name']}) done: section '## Steps' is empty/comment-only."
                    )
                forward_done_stages.append(st)
        if forward_done_stages:
            transition_notes.extend(_collect_transition_notes(summary, forward_done_stages=forward_done_stages))
        _, brief_body = parse_frontmatter(read_text_utf8(brief_path))
        for st in stages:
            if st["status"] == "done":
                brief_body = _update_roadmap_checkbox(brief_body, st["stage"], checked=True)

        for idx, st in enumerate(stages):
            sf_path: Path = st["path"]
            sf_fm, sf_body = parse_frontmatter(read_text_utf8(sf_path))
            if st["stage"] == target_st["stage"]:
                sf_fm["status"] = "active"
                sf_fm["updated"] = today
                write_text_utf8(sf_path, dump_frontmatter(sf_fm, sf_body, STAGE_KEY_ORDER))
                brief_body = _update_roadmap_checkbox(brief_body, st["stage"], checked=False)
            elif st["status"] == "active":
                if idx > target_idx:
                    # Jumping backwards: keep incomplete later stage `pending`, completed one `done`.
                    d_cnt, t_cnt, _ = count_steps(find_section_content(st["sections"], ("steps", "步骤")))
                    new_prior_status = "done" if (t_cnt > 0 and d_cnt == t_cnt) else "pending"
                    sf_fm["status"] = new_prior_status
                    sf_fm["updated"] = today
                    write_text_utf8(sf_path, dump_frontmatter(sf_fm, sf_body, STAGE_KEY_ORDER))
                    brief_body = _update_roadmap_checkbox(brief_body, st["stage"], checked=(new_prior_status == "done"))
                else:
                    sf_fm["status"] = "done"
                    sf_fm["updated"] = today
                    write_text_utf8(sf_path, dump_frontmatter(sf_fm, sf_body, STAGE_KEY_ORDER))
                    brief_body = _update_roadmap_checkbox(brief_body, st["stage"], checked=True)

        fm["current_stage"] = target_st["stage"]
        fm["updated"] = today
        write_text_utf8(brief_path, dump_frontmatter(fm, brief_body, BRIEF_KEY_ORDER))
        print(f"Switched '{slug}' to Stage {target_st['stage']} ({target_st['name']}).")
        _, summary = validate_work_dir(work_dir, root, expect_closed=False)
        if summary is None:
            raise ByworkError("Failed to reload work summary after --stage.")
        fm = dict(summary["fm"])

    # 3. Handle --to state transition
    if args.to:
        target_status = args.to.strip()
        if target_status not in WORK_STATUSES:
            raise ByworkError(f"Invalid target status '{target_status}' (expected one of {WORK_STATUSES}).")
        prev_status = str(fm.get("status", "")).strip()
        if target_status in ("active", "verify"):
            target_errs, _ = validate_work_dir(
                work_dir, root, expect_closed=False, effective_status=target_status
            )
            if target_errs:
                raise ByworkError(
                    f"Cannot transition '{slug}' to '{target_status}':\n  " + "\n  ".join(target_errs)
                )
        if target_status in ("verify", "closed"):
            transition_notes.extend(
                _collect_transition_notes(summary, target_status=target_status, prev_status=prev_status)
            )
        _, brief_body = parse_frontmatter(read_text_utf8(brief_path))

        if target_status == "closed" and fm.get("tier") == "multi":
            for st in summary["stages"]:
                if st["status"] == "active":
                    sf_path = st["path"]
                    sf_fm, sf_body = parse_frontmatter(read_text_utf8(sf_path))
                    sf_fm["status"] = "done"
                    sf_fm["updated"] = today
                    write_text_utf8(sf_path, dump_frontmatter(sf_fm, sf_body, STAGE_KEY_ORDER))
                if st["status"] in ("active", "done"):
                    brief_body = _update_roadmap_checkbox(brief_body, st["stage"], checked=True)

        fm["status"] = target_status
        fm["updated"] = today
        write_text_utf8(brief_path, dump_frontmatter(fm, brief_body, BRIEF_KEY_ORDER))

        if target_status == "closed":
            inbound = find_inbound_links(root, work_dir, match_subtree=True)
            closed_base = root / "work" / "closed"
            closed_base.mkdir(parents=True, exist_ok=True)
            dest_name = f"{today}-{slug}"
            dest = closed_base / dest_name
            suffix = 2
            while dest.exists():
                dest = closed_base / f"{dest_name}-{suffix}"
                suffix += 1
            shutil.move(str(work_dir), str(dest))
            print(f"Closed work '{slug}' -> {dest}")
            for note in transition_notes:
                print(note)
            if inbound:
                print("[LINK AUDIT] Update inbound links in notes/ or active works referencing closed work:")
                for ref_file, line_no, raw_link in inbound:
                    print(f"  - {ref_file}:{line_no} -> ({raw_link})")
            return 0
        print(f"Transitioned work '{slug}' to status '{target_status}'.")

    for note in transition_notes:
        print(note)

    _, updated_summary = validate_work_dir(work_dir, root, expect_closed=False)
    if updated_summary:
        print("")
        print(format_relay_card(updated_summary, root))
    return 0


def cmd_note_new(args: argparse.Namespace) -> int:
    status = args.status.strip()
    kind = args.kind.strip()
    slug = validate_slug(args.slug.strip(), "note slug")

    if status not in CREATABLE_NOTE_STATUSES:
        raise ByworkError(
            f"Cannot create note directly in '{status}' (use {CREATABLE_NOTE_STATUSES}; archive via `note move`)."
        )
    if kind not in NOTE_KINDS:
        raise ByworkError(f"Invalid note kind '{kind}' (expected one of {NOTE_KINDS}).")
    if (not args.audit_only) and status == "rejected" and not (args.reason and args.reason.strip()):
        raise ByworkError("Rejected notes require --reason '<concise rejection reason>'.")

    root, _ = resolve_store_root(args, create_if_missing=not args.audit_only)
    notes_dir = root / "notes"
    title = args.title.strip() if args.title else title_from_slug(slug)
    summary = args.summary.strip() if args.summary else title
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []

    audit_query = " ".join([slug.replace("-", " "), title, summary, " ".join(tags)])
    overlaps = scan_note_overlaps(notes_dir, audit_query)
    if overlaps:
        print("[AUDIT] Potential overlapping active/open/rejected notes (check in-place sync vs link/supersede):")
        for hit in overlaps:
            try:
                rel = hit["path"].relative_to(root).as_posix()
            except ValueError:
                rel = hit["path"].as_posix()
            print(
                f"  - [{hit['status']}/{hit['kind']}] {rel} — {hit['summary']} (matched: {', '.join(hit['shared'][:5])})"
            )
    else:
        print("[AUDIT] No overlapping active/open/rejected notes found.")

    if args.audit_only:
        return 0

    dest_dir = notes_dir / status / kind
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / f"{today_str()}-{slug}.md"
    if dest_path.exists():
        raise ByworkError(f"Note already exists at {dest_path}; update it in place or choose a distinct slug.")

    content = render_note_file(
        status=status,
        kind=kind,
        title=title,
        summary=summary,
        tags=tags,
        reason=args.reason.strip() if args.reason else None,
    )
    write_text_utf8(dest_path, content)
    print(f"Created note: {dest_path}")
    return 0


def _convert_decision_headings(body: str, target_status: str) -> str:
    if target_status == "active":
        pat = re.compile(r"^(##\s+)(?:Proposal(?:\s*/\s*Conclusion)?|提案|方案)\s*$", re.IGNORECASE)
        return _transform_outside_fences(body, lambda ln: pat.sub(r"\g<1>Conclusion", ln))
    if target_status == "open":
        pat = re.compile(
            r"^(##\s+)(?:Conclusion|Decision|Proposal\s*/\s*Conclusion|结论|决策|决定)\s*$", re.IGNORECASE
        )
        return _transform_outside_fences(body, lambda ln: pat.sub(r"\g<1>Proposal", ln))
    return body


def cmd_note_move(args: argparse.Namespace) -> int:
    target_status = args.target_status.strip()
    if target_status not in NOTE_STATUSES:
        raise ByworkError(f"Invalid target status '{target_status}' (expected one of {NOTE_STATUSES}).")
    if args.superseded_by and target_status != "archived":
        raise ByworkError("--superseded-by can only be used when target status is 'archived'.")

    root, _ = resolve_store_root(args, create_if_missing=False)
    notes_dir = root / "notes"
    src_path = resolve_note_path(args.path, root)

    try:
        rel = src_path.relative_to(notes_dir.resolve())
    except ValueError as exc:
        raise ByworkError(f"Note '{src_path}' is not inside {notes_dir}.") from exc

    parts = rel.parts
    if len(parts) != 3 or parts[0] not in NOTE_STATUSES or parts[1] not in NOTE_KINDS:
        raise ByworkError(f"Unexpected note path layout '{rel}'; expected <status>/<kind>/<file>.md.")

    cur_status, kind, filename = parts
    if cur_status == "archived":
        raise ByworkError("Archived notes are permanently frozen and cannot be moved or modified.")
    if cur_status == target_status:
        raise ByworkError(f"Note is already in status '{target_status}'.")
    if target_status == "archived" and cur_status != "active":
        raise ByworkError(
            f"Only 'active' notes can be archived (got '{cur_status}'). Move open -> rejected or delete obsolete notes."
        )

    pre_errs = validate_note_file(src_path, cur_status, kind, root)
    if pre_errs:
        raise ByworkError("Pre-transition note validation failed:\n  " + "\n  ".join(pre_errs))

    fm, body = parse_frontmatter(read_text_utf8(src_path))
    reason = args.reason.strip() if args.reason else str(fm.get("reason", "")).strip()
    if target_status == "rejected" and not reason:
        raise ByworkError("Moving a note to 'rejected' requires --reason '<concise rejection reason>'.")

    superseded_target: Optional[Path] = None
    sup_fm: Optional[Dict[str, Any]] = None
    sup_body: Optional[str] = None
    if args.superseded_by:
        superseded_target = resolve_note_path(args.superseded_by, root)
        if superseded_target.resolve() == src_path.resolve():
            raise ByworkError("--superseded-by cannot point to the note itself.")
        if (notes_dir / "archived").resolve() in superseded_target.resolve().parents:
            raise ByworkError("--superseded-by must point to a non-archived note.")
        sup_fm, sup_body = parse_frontmatter(read_text_utf8(superseded_target))

    if target_status == "archived":
        arch_errs = verify_archive_integrity(notes_dir)
        if arch_errs:
            raise ByworkError("Archive integrity check failed before sealing:\n  " + "\n  ".join(arch_errs))

    inbound = find_inbound_links(root, src_path)

    today = today_str()
    fm["status"] = target_status
    fm["updated"] = today
    if target_status == "rejected":
        fm["reason"] = reason
    elif "reason" in fm:
        del fm["reason"]

    if kind == "decision":
        body = _convert_decision_headings(body, target_status)

    if target_status == "archived":
        fm["archived"] = today

    dest_dir = notes_dir / target_status / kind
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / filename
    if dest_path.exists():
        raise ByworkError(f"Destination already exists: {dest_path}")

    write_text_utf8(dest_path, dump_frontmatter(fm, body, NOTE_KEY_ORDER))
    try:
        if target_status == "archived":
            manifest_path = notes_dir / "archived" / "manifest.json"
            manifest, m_errs = load_manifest(notes_dir)
            if m_errs:
                raise ByworkError("Failed to load archive manifest:\n  " + "\n  ".join(m_errs))
            if manifest is None:
                manifest = {"version": 1, "entries": {}}
            rel_key = f"{kind}/{filename}"
            manifest["entries"][rel_key] = {
                "sha256": sha256_file(dest_path),
                "archived": today,
            }
            write_text_utf8(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

            if superseded_target is not None and sup_fm is not None and sup_body is not None:
                rel_link = os.path.relpath(dest_path, start=superseded_target.parent).replace("\\", "/")
                note_title = str(fm.get("title", dest_path.stem))
                sup_fm["updated"] = today
                addition = f"Supersedes archived note: [{note_title}]({rel_link})\n"
                new_sup_body = sup_body.rstrip() + "\n\n" + addition if sup_body.strip() else addition
                write_text_utf8(superseded_target, dump_frontmatter(sup_fm, new_sup_body, NOTE_KEY_ORDER))
                print(f"Linked archived note in superseding note: {superseded_target}")
    except Exception:
        dest_path.unlink(missing_ok=True)
        raise

    src_path.unlink()

    print(f"Moved note ({cur_status} -> {target_status}): {dest_path}")
    if inbound:
        print("[LINK AUDIT] Update inbound links that pointed to the old path:")
        for ref_file, line_no, raw_link in inbound:
            print(f"  - {ref_file}:{line_no} -> ({raw_link})")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    root, scope = resolve_store_root(args, create_if_missing=False)
    target_slug = validate_slug(args.work, "work slug") if getattr(args, "work", None) else None

    if target_slug:
        if not root.is_dir():
            raise ByworkError(f"No {scope} store found at {root}.")
        target_dir = root / "work" / target_slug
        if not target_dir.is_dir():
            raise ByworkError(f"Active work '{target_slug}' not found at {target_dir}.")
        errors, _ = validate_work_dir(target_dir, root, expect_closed=False)
        if args.json:
            print(
                json.dumps(
                    {
                        "ok": len(errors) == 0,
                        "scope": scope,
                        "work": target_slug,
                        "root": str(root),
                        "errors": errors,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0 if not errors else 1
        if errors:
            print(f"FAILED ({scope} | work/{target_slug}): {len(errors)} issue(s) in {target_dir}:", file=sys.stderr)
            for err in errors:
                print(f"  - {err}", file=sys.stderr)
            return 1
        print(f"OK ({scope} | work/{target_slug}): {target_dir} passed checks.")
        return 0

    if not root.is_dir():
        if args.json:
            print(json.dumps({"ok": True, "scope": scope, "root": str(root), "exists": False, "errors": []}))
        else:
            print(f"OK ({scope}): no store at {root}.")
        return 0

    errors = verify_store(root)
    if args.json:
        print(
            json.dumps(
                {"ok": len(errors) == 0, "scope": scope, "root": str(root), "errors": errors},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not errors else 1

    if errors:
        print(f"FAILED ({scope}): {len(errors)} issue(s) in {root}:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"OK ({scope}): {root} passed all checks.")
    return 0


def _add_store_target_args(p: argparse.ArgumentParser) -> None:
    grp = p.add_mutually_exclusive_group()
    grp.add_argument("--global", dest="use_global", action="store_true", help="Target global ~/.bywork/ store.")
    grp.add_argument("--root", help="Explicit project or store directory.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bywork.py",
        description="Lightweight workflow state machine & anti-rot notes CLI for Markdown stores.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = subparsers.add_parser("init", help="Initialize a .bywork/ (or --global) store on demand.")
    _add_store_target_args(p_init)
    p_init.add_argument(
        "--ignore-work", action="store_true", help="Write .bywork/.gitignore ignoring work/ while keeping notes/ tracked."
    )
    p_init.add_argument("--print-anchor", action="store_true", help="Print a 3-line AGENTS.md/CLAUDE.md anchor snippet.")
    p_init.set_defaults(func=cmd_init)

    # status
    p_status = subparsers.add_parser("status", help="Show compact Relay Cards for active works and store paths.")
    status_scope = p_status.add_mutually_exclusive_group()
    status_scope.add_argument(
        "--work",
        help="Show full Relay Card for a single active work slug without scanning sibling works.",
    )
    status_scope.add_argument(
        "--all",
        action="store_true",
        help="Show full Relay Cards for all active works even when multiple works exist.",
    )
    _add_store_target_args(p_status)
    p_status.add_argument("--json", action="store_true", help="Emit JSON payload instead of human text.")
    p_status.set_defaults(func=cmd_status)

    # work group
    p_work = subparsers.add_parser("work", help="Create and advance single- or multi-stage work items.")
    work_sub = p_work.add_subparsers(dest="work_command", required=True)

    p_wnew = work_sub.add_parser("new", help="Scaffold a new single- or multi-stage work item in clarify status.")
    p_wnew.add_argument("slug", help="Kebab-case identifier for the work item.")
    p_wnew.add_argument("--title", help="Human-readable title (defaults to capitalized slug).")
    p_wnew.add_argument("--stages", help="Comma-separated kebab-case stage slugs for a multi-stage work.")
    _add_store_target_args(p_wnew)
    p_wnew.set_defaults(func=cmd_work_new)

    p_wnext = work_sub.add_parser("next", help="Validate and advance work status, switch stage, or add a stage.")
    p_wnext.add_argument("slug", help="Work slug under work/.")
    p_wnext.add_argument("--to", choices=WORK_STATUSES, help="Transition brief status (closed moves to work/closed/).")
    p_wnext.add_argument("--stage", help="Activate stage by number (02) or slug name; marks prior active stage done.")
    p_wnext.add_argument("--add-stage", help="Append a stage to multi-stage work (or upgrade single -> multi).")
    p_wnext.add_argument(
        "--current-name", help="Stage 01 slug when upgrading single -> multi via --add-stage (default: initial)."
    )
    _add_store_target_args(p_wnext)
    p_wnext.set_defaults(func=cmd_work_next)

    # note group
    p_note = subparsers.add_parser("note", help="Create and transition structured anti-rot notes.")
    note_sub = p_note.add_subparsers(dest="note_command", required=True)

    p_nnew = note_sub.add_parser("new", help="Audit overlaps and scaffold a new note under notes/{status}/{kind}/.")
    p_nnew.add_argument("status", choices=CREATABLE_NOTE_STATUSES, help="Initial note lifecycle status.")
    p_nnew.add_argument("kind", choices=NOTE_KINDS, help="Note category.")
    p_nnew.add_argument("slug", help="Kebab-case topic slug.")
    p_nnew.add_argument("--title", help="Note title (defaults to capitalized slug).")
    p_nnew.add_argument("--summary", help="One-line summary for rapid recall.")
    p_nnew.add_argument("--tags", help="Comma-separated tags.")
    p_nnew.add_argument("--reason", help="Required one-line rejection reason when status is 'rejected'.")
    p_nnew.add_argument(
        "--audit-only", action="store_true", help="Run overlap audit without creating a new note file."
    )
    _add_store_target_args(p_nnew)
    p_nnew.set_defaults(func=cmd_note_new)

    p_nmove = note_sub.add_parser("move", help="Transition note status, seal archives in manifest.json, and check inbound links.")
    p_nmove.add_argument("path", help="Path to the note file (absolute, cwd-relative, or relative to notes/).")
    p_nmove.add_argument("target_status", choices=NOTE_STATUSES, help="Target lifecycle status.")
    p_nmove.add_argument("--reason", help="Rejection reason (required when moving to 'rejected').")
    p_nmove.add_argument("--superseded-by", help="When archiving, append a link to the archived note in this newer note.")
    _add_store_target_args(p_nmove)
    p_nmove.set_defaults(func=cmd_note_move)

    # verify
    p_verify = subparsers.add_parser("verify", help="Verify work/note structure, required sections, links, and archive seals.")
    p_verify.add_argument(
        "--work",
        help="Verify only a single active work directory and its outbound relative links.",
    )
    _add_store_target_args(p_verify)
    p_verify.add_argument("--json", action="store_true", help="Emit JSON payload.")
    p_verify.set_defaults(func=cmd_verify)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ByworkError, OSError, UnicodeDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
