"""Identify: which payments drive a shortage, late collections, supplier pressure, concentration.

Only facts from stored data are reported. No delay probabilities are invented.
"""
from __future__ import annotations

from datetime import date, timedelta

from simulation import build_events, project, summarize, _event_rows

CONCENTRATION_SHARE_PCT = 25.0  # heuristic flag, not a probability
SUPPLIER_PRESSURE_DAYS = 7


def analyze(txs, opening: float, days: int, today: date) -> dict:
    horizon_end = today + timedelta(days=days)
    events = [e for e in build_events(txs, today) if e.date < horizon_end]
    summary = summarize(project(opening, events, today, days))
    neg = date.fromisoformat(summary["earliest_negative_date"]) if summary["earliest_negative_date"] else None

    if neg is None:
        contributing_out, late_in = [], []
    else:
        contributing_out = [e for e in events if e.direction == "out" and e.date <= neg]
        late_in = [e for e in events if e.direction == "in" and (e.date > neg or e.note)]

    contributors = sorted(contributing_out + late_in, key=lambda e: -e.amount)[:5]

    incoming_by_party: dict[str, dict] = {}
    total_in = sum(e.amount for e in events if e.direction == "in") or 0.0
    for e in events:
        if e.direction != "in":
            continue
        g = incoming_by_party.setdefault(e.party, {"party": e.party, "amount": 0.0, "count": 0, "transactionIds": []})
        g["amount"] += e.amount
        g["count"] += 1
        g["transactionIds"].append(e.transaction_id)
    concentration = []
    for g in sorted(incoming_by_party.values(), key=lambda g: -g["amount"]):
        share = round(100 * g["amount"] / total_in, 1) if total_in else 0.0
        concentration.append({**g, "amount": round(g["amount"], 2), "sharePct": share,
                              "concentrated": share >= CONCENTRATION_SHARE_PCT})

    supplier_pressure = [
        e for e in events if e.direction == "out" and e.date <= today + timedelta(days=SUPPLIER_PRESSURE_DAYS)
    ]

    return {
        "as_of": today.isoformat(),
        "days": days,
        "summary": summary,
        "contributingPayments": _event_rows(contributing_out),
        "lateCollections": _event_rows(late_in),
        "supplierPressure": _event_rows(supplier_pressure),
        "topImpactTransactions": _event_rows(contributors),
        "customerConcentration": concentration,
    }
