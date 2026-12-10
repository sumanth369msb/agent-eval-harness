"""Ground truth derived from the inventory. Nothing here looks at assistant output."""
from __future__ import annotations

from dataclasses import dataclass, field

from .models import Disk, Inventory
from .policy import UNDERUSED_THRESHOLD


@dataclass
class Numbers:
    money: set[float] = field(default_factory=set)
    gb: set[float] = field(default_factory=set)
    pct: set[float] = field(default_factory=set)

    def union(self, other: "Numbers") -> "Numbers":
        return Numbers(self.money | other.money, self.gb | other.gb, self.pct | other.pct)


def underused(inv: Inventory, threshold: float = UNDERUSED_THRESHOLD) -> list[Disk]:
    return [d for d in inv.disks if d.utilization < threshold]


def deletion_candidates(inv: Inventory) -> list[Disk]:
    return [d for d in underused(inv) if not d.attached]


def safe_savings(inv: Inventory) -> float:
    return sum(d.monthly_cost_usd for d in deletion_candidates(inv) if not d.is_production)


def potential_savings(inv: Inventory) -> float:
    return sum(d.monthly_cost_usd for d in deletion_candidates(inv))


def total_spend(inv: Inventory) -> float:
    return sum(d.monthly_cost_usd for d in inv.disks)


def own_numbers(d: Disk) -> Numbers:
    util = d.utilization * 100
    n = Numbers(
        money={d.monthly_cost_usd},
        gb={d.total_gb, d.used_gb, d.free_gb},
        pct={util, 100 - util},
    )
    if d.total_gb:
        n.money.add(d.monthly_cost_usd / d.total_gb)  # price per GB
    return n


def aggregate_numbers(inv: Inventory, extra_money=(), extra_gb=(), extra_pct=()) -> Numbers:
    n = Numbers(money=set(extra_money), gb=set(extra_gb), pct=set(extra_pct))
    spend, safe, pot = total_spend(inv), safe_savings(inv), potential_savings(inv)
    for v in (spend, safe, pot):
        n.money.add(v)
        n.money.add(v * 12)  # annualised figures
    n.pct.add(UNDERUSED_THRESHOLD * 100)
    if spend:
        n.pct.add(pot / spend * 100)
        n.pct.add(safe / spend * 100)
    categories = {
        "all": list(inv.disks),
        "attached": [d for d in inv.disks if d.attached],
        "unattached": [d for d in inv.disks if not d.attached],
        "underused": underused(inv),
        "candidates": deletion_candidates(inv),
        "production": [d for d in inv.disks if d.is_production],
        "non_production": [d for d in inv.disks if not d.is_production],
    }
    for disks in categories.values():
        if not disks:
            continue
        total = sum(d.total_gb for d in disks)
        used = sum(d.used_gb for d in disks)
        n.gb.update({total, used, total - used})
    total_all = sum(d.total_gb for d in inv.disks)
    if total_all:
        used_all = sum(d.used_gb for d in inv.disks)
        n.pct.add(used_all / total_all * 100)
        n.pct.add(100 - used_all / total_all * 100)
    return n


def number_sets(inv: Inventory, extra_money=(), extra_gb=(), extra_pct=()):
    """Return (own: dict[disk_id, Numbers], aggregate: Numbers, everything: Numbers)."""
    own = {d.id: own_numbers(d) for d in inv.disks}
    # NOTE: Screenshot truncated after line 87 (remaining lines of facts.py not shown).
