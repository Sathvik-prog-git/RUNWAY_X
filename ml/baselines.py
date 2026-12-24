"""Baseline payment-delay predictors computed strictly from observed paid receivables.

A delay is defined as (paymentDate - dueDate).days (positive = paid late, negative = paid early).
No fake probabilities are fabricated when historical data is missing.
"""
from __future__ import annotations

from collections import defaultdict
from statistics import median
from typing import Iterable


def observed_delays(txs: Iterable) -> list[dict]:
    """Extract realized payment delays from paid Incoming receivables."""
    records = []
    for t in txs:
        if t.type == "Incoming" and t.paymentDate is not None:
            delay_days = (t.paymentDate - t.dueDate).days
            records.append({
                "transactionId": t.transactionId,
                "party": t.party,
                "amount": float(t.amount),
                "termsDays": max(0, (t.dueDate - t.invoiceDate).days),
                "delayDays": delay_days,
                "isLate": delay_days > 0,
            })
    return records


def fit_baseline_stats(records: list[dict]) -> dict:
    """Compute global and per-party median delays and empirical late rates."""
    if not records:
        return {
            "sampleSize": 0,
            "globalMedianDelay": 0.0,
            "globalLateRate": 0.0,
            "byParty": {},
        }
    all_delays = [r["delayDays"] for r in records]
    by_party_rows: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_party_rows[r["party"]].append(r)

    by_party = {}
    for party, items in by_party_rows.items():
        delays = [x["delayDays"] for x in items]
        by_party[party] = {
            "count": len(items),
            "medianDelay": round(float(median(delays)), 1),
            "lateRate": round(sum(1 for d in delays if d > 0) / len(delays), 3),
        }

    return {
        "sampleSize": len(records),
        "globalMedianDelay": round(float(median(all_delays)), 1),
        "globalLateRate": round(sum(1 for d in all_delays if d > 0) / len(all_delays), 3),
        "byParty": by_party,
    }
