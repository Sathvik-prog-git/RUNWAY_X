"""Deterministic cash-flow forecast + what-if simulation (Stage 2).

Every number is a direct consequence of stored transactions, opening balance, and the explicit
assumptions below. Optional ML payment-delay predictions can be supplied via `predictions`
(mapping transactionId -> {"expected_date": date, "note": str}), otherwise deterministic rules apply.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Iterable

OVERDUE_INCOMING_LAG_DAYS = 7

ASSUMPTIONS = [
    "Opening balance is the cash on hand at the start of today.",
    "Paid transactions are excluded from future cash flows.",
    "Unpaid receivables are expected on their due date.",
    f"Overdue receivables are assumed collected {OVERDUE_INCOMING_LAG_DAYS} days from today.",
    "Unpaid payables are paid on their due date.",
    "Overdue payables are assumed to be paid today (conservative).",
]


@dataclass(frozen=True)
class CashEvent:
    transaction_id: str
    party: str
    direction: str  # "in" or "out"
    amount: float
    date: date
    original_date: date
    note: str = ""


@dataclass(frozen=True)
class DayPoint:
    date: date
    inflow: float
    outflow: float
    balance: float

    def to_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "inflow": self.inflow,
            "outflow": self.outflow,
            "balance": self.balance,
        }


def is_unpaid(t) -> bool:
    return t.paymentDate is None and t.status != "Paid"


def build_events(
    txs: Iterable,
    today: date,
    predictions: dict[str, dict] | None = None,
) -> list[CashEvent]:
    events = []
    for t in txs:
        if not is_unpaid(t):
            continue
        direction = "in" if t.type == "Incoming" else "out"
        due = t.dueDate
        note = ""
        pred = predictions.get(t.transactionId) if (predictions and direction == "in") else None
        if pred and pred.get("expected_date") is not None:
            when = max(today, pred["expected_date"])
            note = pred.get("note", "ML-adjusted expected payment date")
        elif due >= today:
            when = due
        elif direction == "in":
            when = today + timedelta(days=OVERDUE_INCOMING_LAG_DAYS)
            note = f"Overdue: assumed collected in {OVERDUE_INCOMING_LAG_DAYS} days"
        else:
            when = today
            note = "Overdue: assumed paid today"
        events.append(CashEvent(t.transactionId, t.party, direction, float(t.amount), when, due, note))
    return events


def project(opening: float, events: Iterable[CashEvent], today: date, days: int) -> list[DayPoint]:
    inflow = [0.0] * days
    outflow = [0.0] * days
    for e in events:
        offset = (e.date - today).days
        if 0 <= offset < days:
            if e.direction == "in":
                inflow[offset] += e.amount
            else:
                outflow[offset] += e.amount
    balance = opening
    points = []
    for i in range(days):
        balance += inflow[i] - outflow[i]
        points.append(
            DayPoint(today + timedelta(days=i), round(inflow[i], 2), round(outflow[i], 2), round(balance, 2))
        )
    return points


def summarize(points: list[DayPoint]) -> dict:
    low = min(points, key=lambda p: p.balance)
    negative = [p for p in points if p.balance < 0]
    return {
        "min_balance": round(low.balance, 2),
        "min_balance_date": low.date.isoformat(),
        "earliest_negative_date": negative[0].date.isoformat() if negative else None,
        "shortage_days": len(negative),
        "shortage_amount": round(max(0.0, -low.balance), 2),
    }


def apply_interventions(events: list[CashEvent], interventions, today: date) -> list[CashEvent]:
    """Return a new event list with simulated changes. Never touches stored data."""
    out = list(events)
    for iv in interventions:
        idx = next((i for i, e in enumerate(out) if e.transaction_id == iv.transactionId), None)
        if idx is None:
            raise ValueError(f'"{iv.transactionId}" is not an unpaid transaction in this forecast')
        e = out[idx]
        if iv.kind == "delay_supplier":
            if e.direction != "out":
                raise ValueError(f'delay_supplier needs an outgoing payable; "{iv.transactionId}" is incoming')
            out[idx] = replace(e, date=e.date + timedelta(days=iv.days))
        elif iv.kind == "collect_earlier":
            if e.direction != "in":
                raise ValueError(f'collect_earlier needs a receivable; "{iv.transactionId}" is outgoing')
            out[idx] = replace(e, date=max(today, e.date - timedelta(days=iv.days)))
        elif iv.kind == "partial_payment":
            if e.direction != "in":
                raise ValueError(f'partial_payment needs a receivable; "{iv.transactionId}" is outgoing')
            part = round(e.amount * iv.percent / 100, 2)
            out[idx] = replace(e, amount=round(e.amount - part, 2))
            out.append(
                replace(
                    e,
                    amount=part,
                    date=max(today, e.date - timedelta(days=iv.days)),
                    note=f"Partial payment of {iv.percent:g}%",
                )
            )
    return out


def simulate(
    txs,
    opening: float,
    days: int,
    interventions,
    today: date,
    predictions: dict[str, dict] | None = None,
) -> dict:
    base_events = build_events(txs, today, predictions=predictions)
    base_points = project(opening, base_events, today, days)
    sim_points = project(opening, apply_interventions(base_events, interventions, today), today, days)
    before, after = summarize(base_points), summarize(sim_points)
    return {
        "before": before,
        "after": after,
        "eliminates_shortage": before["shortage_days"] > 0 and after["shortage_days"] == 0,
        "shortage_days_change": after["shortage_days"] - before["shortage_days"],
        "min_balance_change": round(after["min_balance"] - before["min_balance"], 2),
        "before_daily": [p.to_dict() for p in base_points],
        "after_daily": [p.to_dict() for p in sim_points],
    }


def forecast(
    txs,
    opening: float,
    days: int,
    today: date,
    predictions: dict[str, dict] | None = None,
) -> dict:
    events = build_events(txs, today, predictions=predictions)
    points = project(opening, events, today, days)
    assumptions = list(ASSUMPTIONS)
    if predictions:
        assumptions.append("Unpaid receivables with sufficient payment history use model-adjusted expected dates.")
    return {
        "as_of": today.isoformat(),
        "opening_balance": round(opening, 2),
        "days": days,
        "assumptions": assumptions,
        "daily": [p.to_dict() for p in points],
        "summary": summarize(points),
        "incoming": _event_rows(e for e in events if e.direction == "in" and e.date < today + timedelta(days=days)),
        "outgoing": _event_rows(e for e in events if e.direction == "out" and e.date < today + timedelta(days=days)),
    }


def _event_rows(events) -> list[dict]:
    return [
        {
            "transactionId": e.transaction_id,
            "party": e.party,
            "amount": e.amount,
            "date": e.date.isoformat(),
            "dueDate": e.original_date.isoformat(),
            "note": e.note,
        }
        for e in sorted(events, key=lambda e: (e.date, -e.amount))
    ]
