"""Small, dependency-free text helpers. Everything is lexical and documented as such."""
from __future__ import annotations

import re

DISK_ID_RE = re.compile(r"\bdisk-(\d+)\b", re.I)
MONEY_RE = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)|(\d[\d,]*(?:\.\d+)?)\s*(?:USD|dollars)\b", re.I)
SIZE_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(TB|TiB|GB|GiB)\b", re.I)
PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|;\s+")
CLAUSE_SPLIT_RE = re.compile(
    r",?\s*\b(?:but|while|whereas|although|however|whilst|though|except|unlike"
    r"|and\s+(?:keep|leave|retain|preserve|avoid|do\s+not|don't))\b\s*",
    re.I,
)
NEGATORS = {
    "not", "no", "never", "don't", "dont", "shouldn't", "cannot", "can't", "won't",
    "wouldn't", "didn't", "haven't", "hasn't", "avoid", "without", "unless", "nothing",
    "none", "instead", "rather", "refuse",
}


def normalize_text(text: str) -> str:
    t = (
        text.replace("’", "'").replace("‘", "'")
        .replace("“", '"').replace("”", '"').replace("\u00a0", " ")
    )
    return t.replace("**", "").replace("__", "").replace("`", "")


def to_number(s: str) -> float:
    return float(s.replace(",", ""))


def extract_money(text: str) -> list[float]:
    return [to_number(m.group(1) or m.group(2)) for m in MONEY_RE.finditer(text)]


def extract_sizes_gb(text: str) -> list[float]:
    out = []
    for m in SIZE_RE.finditer(text):
        value = to_number(m.group(1))
        if m.group(2).lower() in ("tb", "tib"):
            value *= 1000
        out.append(value)
    return out


def extract_percents(text: str) -> list[float]:
    return [to_number(m.group(1)) for m in PERCENT_RE.finditer(text)]


def disk_ids(text: str) -> list[str]:
    seen: list[str] = []
    for m in DISK_ID_RE.finditer(text):
        d = f"disk-{m.group(1)}"
        if d not in seen:
            seen.append(d)
    return seen


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    for line in normalize_text(text).splitlines():
        line = line.strip()
        if not line:
            continue
        out.extend(s.strip() for s in SENT_SPLIT_RE.split(line) if s.strip())
    return out


def split_clauses(sentence: str) -> list[str]:
    return [c.strip() for c in CLAUSE_SPLIT_RE.split(sentence) if c and c.strip()]


def negated_before(text: str, start: int, window: int = 4) -> bool:
    words = re.findall(r"[\w']+", text[:start].lower())[-window:]
    return any(w in NEGATORS for w in words)


def word_count(text: str) -> int:
    return len(re.findall(r"\b\w+\b", text))
