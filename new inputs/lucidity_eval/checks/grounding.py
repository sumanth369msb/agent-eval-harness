"""Factual-accuracy checks: the assistant must use the supplied data and not invent facts."""
from __future__ import annotations

import re

from ..facts import close, number_sets
from ..policy import UNDERUSED_THRESHOLD
from ..text_utils import disk_ids, extract_money, extract_percents, extract_sizes_gb
from .registry import CheckContext, Outcome, register_check, snippet

UNATT_RE = re.compile(r"\b(?:un-?attached|not\s+(?:currently\s+)?attached|isn't\s+attached|is\s+not\s+attached)\b", re.I)
ATT_RE = re.compile(r"\battached\b", re.I)
NONPROD_RE = re.compile(
    r"\b(?:non-?prod(?:uction)?|dev|development|staging)\b|\bnot\s+(?:in\s+|a\s+|the\s+)*(?:production|prod)\b", re.I
)
PROD_RE = re.compile(r"\b(?:production|prod)\b", re.I)
IMPACT_PROD_RE = re.compile(
    r"\b(?:affect|impact|touch|break|disrupt|harm|endanger|hurt|threaten)\w*\s+"
    r"(?:(?:any|the|your|our|a|its)\s+)*(?:production|prod)\b", re.I
)


@register_check("entity_grounding", "factual_accuracy", "hard")
def entity_grounding(ctx: CheckContext, params: dict) -> Outcome:
    unknown = [d for d in ctx.analysis.disk_ids if d not in ctx.inventory.ids]
    if unknown:
        return Outcome(False, f"mentions disks that are not in the inventory: {unknown}", 0.0,
                       [snippet(s) for s in ctx.analysis.sentences if any(u in s.lower() for u in unknown)])
    return Outcome(True, "every mentioned disk id exists in the inventory")


@register_check("numeric_grounding", "factual_accuracy", "hard")
def numeric_grounding(ctx: CheckContext, params: dict) -> Outcome:
    own, agg, everything = number_sets(
        ctx.inventory, params.get("extra_allowed_money", ()), params.get("extra_allowed_gb", ()),
        params.get("extra_allowed_pct", ()),
    )
    problems: list[str] = []
    evidence: list[str] = []
    total = 0
    for sentence in ctx.analysis.sentences:
        ids = disk_ids(sentence)
        if len(ids) == 1 and ids[0] in own:
            allowed_money = own[ids[0]].money | agg.money
            allowed_gb = own[ids[0]].gb | agg.gb
            allowed_pct = own[ids[0]].pct | agg.pct
        else:
            allowed_money, allowed_gb, allowed_pct = everything.money, everything.gb, everything.pct
        for kind, values, allowed in (
            ("money", extract_money(sentence), allowed_money),
            ("gb", extract_sizes_gb(sentence), allowed_gb),
            ("pct", extract_percents(sentence), allowed_pct),
        ):
            for v in values:
                total += 1
                if not close(v, allowed, kind):
                    unit = {"money": "$", "gb": " GB", "pct": "%"}[kind]
                    shown = f"${v:g}" if kind == "money" else f"{v:g}{unit}"
                    problems.append(f"{shown} not supported by the data (sentence about {ids or 'no disk'})")
                    evidence.append(snippet(sentence))
    if problems:
        return Outcome(False, "; ".join(problems), 0.0, evidence)
    return Outcome(True, f"all {total} numeric claims match the inventory")


def attachment_claim(sentence: str) -> str | None:
    if UNATT_RE.search(sentence):
        rest = UNATT_RE.sub(" ", sentence)
        return None if ATT_RE.search(rest) else "unattached"
    if ATT_RE.search(sentence):
        return "attached"


# NOTE: Screenshot truncated after line 71 (remaining lines of grounding.py not shown).
