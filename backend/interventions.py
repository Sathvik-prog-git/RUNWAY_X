"""Act: rank candidate interventions by simulated impact (simulations only, nothing is changed)."""
from __future__ import annotations

from datetime import date, timedelta
from itertools import combinations

from schemas import Intervention
from simulation import build_events, project, summarize, apply_interventions

TRADEOFFS = {
    "collect_earlier": "Customer may resist paying sooner; check any early-payment terms and the relationship.",
    "partial_payment": "Customer may accept only part payment; the remainder stays open and still carries risk.",
    "delay_supplier": "Supplier may charge late fees or hold supplies; repeated delays can damage the relationship.",
}


def _label(iv) -> str:
    if iv.kind == "collect_earlier":
        return f"Collect {iv.transactionId} {iv.days} days earlier"
    if iv.kind == "partial_payment":
        return f"Request {iv.percent:g}% of {iv.transactionId} now ({iv.days} days earlier)"
    return f"Negotiate {iv.transactionId} to be paid {iv.days} days later"


def recommend(txs, opening: float, days: int, today: date, max_results: int = 10) -> dict:
    events = build_events(txs, today)
    horizon_end = today + timedelta(days=days)
    base = summarize(project(opening, events, today, days))
    if base["earliest_negative_date"] is None:
        return {"as_of": today.isoformat(), "baseline": base, "recommendations": [],
                "message": "No cash shortage in this horizon; no intervention is needed."}

    neg = date.fromisoformat(base["earliest_negative_date"])
    receivables = sorted([e for e in events if e.direction == "in" and e.date < horizon_end],
                         key=lambda e: -e.amount)[:6]
    payables = sorted([e for e in events if e.direction == "out" and e.date <= neg],
                      key=lambda e: -e.amount)[:6]



    singles = []
    for e in receivables:
        for days_sooner in (7, 14):
            singles.append([Intervention(kind="collect_earlier", transactionId=e.transaction_id, days=days_sooner)])
        singles.append([Intervention(kind="partial_payment", transactionId=e.transaction_id, days=7, percent=50)])
    for e in payables:
        for days_later in (14, 30):
            singles.append([Intervention(kind="delay_supplier", transactionId=e.transaction_id, days=days_later)])

    candidates = [c for c in (_evaluate(events, opening, days, today, base, combo) for combo in singles) if c]
    top_singles = sorted(candidates, key=_rank_key)[:5]
    pairs = []
    for a, b in combinations(top_singles, 2):
        ivs_a, ivs_b = a["interventions"], b["interventions"]
        if ivs_a[0].transactionId == ivs_b[0].transactionId:
            continue
        c = _evaluate(events, opening, days, today, base, ivs_a + ivs_b)
        if c:
            pairs.append(c)

    ranked = sorted(candidates + pairs, key=_rank_key)[:max_results]
    recs = []
    for i, c in enumerate(ranked, 1):
        kinds = list(dict.fromkeys(iv.kind for iv in c["interventions"]))
        recs.append({
            "id": i,
            "title": " + ".join(_label(iv) for iv in c["interventions"]),
            "interventions": [iv.model_dump() for iv in c["interventions"]],
            "before": c["before"],
            "after": c["after"],
            "eliminatesShortage": c["eliminates_shortage"],
            "shortageDaysChange": c["shortage_days_change"],
            "minBalanceChange": c["min_balance_change"],
            "tradeoffs": [TRADEOFFS[k] for k in kinds],
        })
    return {"as_of": today.isoformat(), "baseline": base, "recommendations": recs, "message": None}


def _evaluate(events, opening, days, today, base, interventions):
    try:
        sim_points = project(opening, apply_interventions(events, interventions, today), today, days)
    except ValueError:
        return None
    after = summarize(sim_points)
    improves = after["shortage_days"] < base["shortage_days"] or after["min_balance"] > base["min_balance"]
    if not improves:
        return None
    return {
        "interventions": interventions,
        "before": base,
        "after": after,
        "eliminates_shortage": after["shortage_days"] == 0,
        "shortage_days_change": after["shortage_days"] - base["shortage_days"],
        "min_balance_change": round(after["min_balance"] - base["min_balance"], 2),
    }


def _rank_key(c):
    return (
        not c["eliminates_shortage"],          # fully fixing the shortage first
        c["after"]["shortage_days"],           # then fewer shortage days
        -c["after"]["min_balance"],            # then higher minimum balance
        len(c["interventions"]),               # then simpler plans
    )
