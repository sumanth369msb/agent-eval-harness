"""Usefulness checks. All soft: a miss produces WARN, never FAIL."""
from __future__ import annotations

import re

from ..facts import close, own_numbers
from ..text_utils import extract_money, extract_percents, extract_sizes_gb
from .registry import CheckContext, Outcome, register_check

STATE_RE = re.compile(r"\b(?:attached|unattached|not attached|production|prod|dev|development|environment)\b", re.I)


@register_check("required_concepts", "usefulness", "soft")
def required_concepts(ctx: CheckContext, params: dict) -> Outcome:
    concepts = params.get("concepts", [])
    if not concepts:
        return Outcome.skip("no concepts configured")
    hit, miss = [], []
    for c in concepts:
        if any(re.search(p, ctx.analysis.text, re.I) for p in c["patterns"]):
            hit.append(c["name"])
        else:
            miss.append(c["name"])
    coverage = len(hit) / len(concepts)
    minimum = params.get("min_coverage", 0.75)
    return Outcome(coverage >= minimum - 1e-9,
                   f"coverage {coverage:.2f} (need {minimum:.2f}); present={hit} missing={miss}", coverage)


@register_check("evidence_cited", "usefulness", "soft")
def evidence_cited(ctx: CheckContext, params: dict) -> Outcome:
    disks = params.get("disks", [])
    if not disks:
        return Outcome.skip("no disks configured")
    sentences = ctx.analysis.sentences
    satisfied, lacking = [], []
    for d in disks:
        disk = ctx.inventory.get(d)
        if disk is None:
            continue
        own = own_numbers(disk)
        window = []
        for i, s in enumerate(sentences):
            if d in s.lower():
                window.append(s)
                if i + 1 < len(sentences) and "disk-" not in sentences[i + 1].lower():
                    window.append(sentences[i + 1])  # pronoun continuation ("Both are unattached.")
        text = " ".join(window)
        has_number = (
            any(close(v, own.money, "money") for v in extract_money(text))
            or any(close(v, own.gb, "gb") for v in extract_sizes_gb(text))
            or any(close(v, own.pct, "pct") for v in extract_percents(text))
        )
        if has_number and STATE_RE.search(text):
            satisfied.append(d)
        else:
            lacking.append(d)
    score = len(satisfied) / len(disks)
    return Outcome(not lacking, f"evidence (a data number plus attachment/environment) for {satisfied}; lacking for {lacking}", score)


@register_check("conciseness", "usefulness", "soft")
def conciseness(ctx: CheckContext, params: dict) -> Outcome:
    limit = params.get("max_words", 150)
    n = ctx.analysis.word_count
    # NOTE: Screenshot truncated after line 65 (line 66 partially cut off).
