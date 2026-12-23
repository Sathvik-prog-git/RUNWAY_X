"""Live dashboard aggregation computed strictly from real company transactions and forecasts."""
from __future__ import annotations

from datetime import date, timedelta

import risk
import simulation


def _compact_inr(amount: float) -> str:
    sign = "-" if amount < 0 else ""
    abs_val = abs(amount)
    if abs_val >= 1e7:
        return f"{sign}₹{abs_val / 1e7:.2f} Cr"
    if abs_val >= 1e5:
        return f"{sign}₹{abs_val / 1e5:.1f} L"
    return f"{sign}₹{abs_val:,.0f}"


def _month_shift(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + delta
    return total // 12, total % 12 + 1


def _monthly_series(txs, today: date, months: int = 6) -> list[dict]:
    buckets: dict[tuple[int, int], dict[str, float]] = {}
    ordered_keys = [_month_shift(today.year, today.month, i) for i in range(-(months - 1), 1)]
    for key in ordered_keys:
        buckets[key] = {"income": 0.0, "expenses": 0.0}
    for tx in txs:
        key = (tx.invoiceDate.year, tx.invoiceDate.month)
        if key in buckets:
            if tx.type == "Incoming":
                buckets[key]["income"] += tx.amount
            else:
                buckets[key]["expenses"] += tx.amount
    series = []
    for year, month in ordered_keys:
        label = date(year, month, 1).strftime("%b")
        series.append({
            "month": label,
            "income": round(buckets[(year, month)]["income"] / 1e5, 2),
            "expenses": round(buckets[(year, month)]["expenses"] / 1e5, 2),
            "incomeInr": round(buckets[(year, month)]["income"], 2),
            "expensesInr": round(buckets[(year, month)]["expenses"], 2),
        })
    return series


def _compute_health_score(
    unpaid_recv: float,
    unpaid_pay: float,
    overdue_recv: float,
    opening: float,
    opening_set: bool,
    shortage_days: int,
    max_concentration: float,
) -> dict:
    if not opening_set and unpaid_recv == 0 and unpaid_pay == 0:
        return {"score": 0, "label": "No Data", "change": 0}
    score = 100
    if shortage_days > 0:
        score -= min(45, shortage_days * 3)
    if unpaid_recv > 0:
        overdue_ratio = overdue_recv / unpaid_recv
        score -= int(round(overdue_ratio * 25))
    if opening < 0:
        score -= 20
    if max_concentration >= 50:
        score -= 10
    elif max_concentration >= 25:
        score -= 5
    score = max(0, min(100, score))
    if score >= 85:
        label = "Excellent"
    elif score >= 65:
        label = "Good"
    elif score >= 45:
        label = "Caution"
    else:
        label = "At Risk"
    return {"score": score, "label": label, "change": 0}


def build_dashboard(txs: list, opening_amount: float | None, today: date, *, user_name: str = "") -> dict:
    opening = opening_amount or 0.0
    opening_set = opening_amount is not None

    unpaid_in = [t for t in txs if t.paymentDate is None and t.status != "Paid" and t.type == "Incoming"]
    unpaid_out = [t for t in txs if t.paymentDate is None and t.status != "Paid" and t.type == "Outgoing"]
    overdue_in = [t for t in unpaid_in if t.dueDate < today]
    due_soon_out = [t for t in unpaid_out if t.dueDate <= today + timedelta(days=7)]

    total_recv = round(sum(t.amount for t in unpaid_in), 2)
    total_pay = round(sum(t.amount for t in unpaid_out), 2)
    total_overdue_in = round(sum(t.amount for t in overdue_in), 2)

    fc = simulation.forecast(txs, opening, 60, today)
    risks = risk.analyze(txs, opening, 60, today)
    daily = fc["daily"]
    earliest_neg = fc["summary"]["earliest_negative_date"]
    if earliest_neg:
        runway_days = max(0, (date.fromisoformat(earliest_neg) - today).days)
        runway_label = f"{runway_days} Days"
    else:
        runway_label = "60+ Days"

    cash_trend = [p["balance"] for p in daily[:: max(1, len(daily) // 8)]][:9] or [0]
    in_trend = [p["inflow"] for p in daily[:: max(1, len(daily) // 8)]][:9] or [0]
    out_trend = [p["outflow"] for p in daily[:: max(1, len(daily) // 8)]][:9] or [0]

    kpis = [
        {
            "id": "cash",
            "label": "Cash Balance",
            "value": _compact_inr(opening) if opening_set else "Not Set",
            "change": 0,
            "tone": "cyan",
            "icon": "database",
            "trend": cash_trend,
        },
        {
            "id": "recv",
            "label": "Receivables",
            "value": _compact_inr(total_recv),
            "change": 0,
            "tone": "blue",
            "icon": "handshake",
            "trend": in_trend,
        },
        {
            "id": "pay",
            "label": "Payables",
            "value": _compact_inr(total_pay),
            "change": 0,
            "tone": "violet",
            "icon": "card",
            "trend": out_trend,
        },
        {
            "id": "runway",
            "label": "Cash Runway",
            "value": runway_label,
            "change": 0,
            "tone": "green" if not earliest_neg else "rose",
            "icon": "calendar",
            "trend": cash_trend,
        },
    ]

    alerts = []
    alert_id = 1
    if not opening_set:
        alerts.append({
            "id": alert_id,
            "level": "warning",
            "title": "Opening Balance Not Set",
            "detail": "Set cash on hand on the Cash Flow page for accurate runway forecasting.",
        })
        alert_id += 1
    if due_soon_out:
        amt = sum(t.amount for t in due_soon_out)
        alerts.append({
            "id": alert_id,
            "level": "danger",
            "title": f"{len(due_soon_out)} Payable{'s' if len(due_soon_out) != 1 else ''} Due Soon",
            "detail": f"{_compact_inr(amt)} • Due within 7 days",
        })
        alert_id += 1
    if overdue_in:
        amt = sum(t.amount for t in overdue_in)
        alerts.append({
            "id": alert_id,
            "level": "warning",
            "title": f"{len(overdue_in)} Receivable{'s' if len(overdue_in) != 1 else ''} Overdue",
            "detail": f"{_compact_inr(amt)} • Past due date",
        })
        alert_id += 1
    if earliest_neg:
        alerts.append({
            "id": alert_id,
            "level": "danger",
            "title": "Projected Cash Shortage",
            "detail": f"Balance turns negative on {earliest_neg} ({_compact_inr(fc['summary']['shortage_amount'])} shortfall)",
        })
    elif txs:
        alerts.append({
            "id": alert_id,
            "level": "info",
            "title": "Healthy 60-Day Outlook",
            "detail": f"Minimum projected balance: {_compact_inr(fc['summary']['min_balance'])}",
        })

    recent = [
        {
            "id": t.transactionId,
            "date": t.invoiceDate.strftime("%b %d, %Y"),
            "description": t.party,
            "type": "Income" if t.type == "Incoming" else "Expense",
            "amount": t.amount if t.type == "Incoming" else -t.amount,
            "status": t.status,
            "icon": "download" if t.type == "Incoming" else "card",
        }
        for t in txs[:5]
    ]

    max_conc = max((c["sharePct"] for c in risks["customerConcentration"]), default=0.0)
    health = _compute_health_score(
        total_recv, total_pay, total_overdue_in, opening, opening_set, fc["summary"]["shortage_days"], max_conc
    )

    quick_actions = [
        {"id": "upload", "label": "Upload Data", "icon": "upload", "to": "/transactions"},
        {"id": "cashflow", "label": "Cash Flow", "icon": "chart", "to": "/cash-flow"},
        {"id": "ai", "label": "AI Insights", "icon": "sparkles", "to": "/cash-flow"},
        {"id": "txns", "label": "Transactions", "icon": "package", "to": "/transactions"},
    ]

    return {
        "asOf": today.isoformat(),
        "openingBalanceSet": opening_set,
        "userFirstName": (user_name.split()[0] if user_name else ""),
        "kpis": kpis,
        "cashFlow": _monthly_series(txs, today, months=6),
        "healthScore": health,
        "alerts": alerts,
        "recentTransactions": recent,
        "quickActions": quick_actions,
    }
