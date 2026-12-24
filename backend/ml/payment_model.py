"""Delayed-payment predictor for unpaid receivables.

Uses empirical per-customer / global median delays directly from paid invoices in the
company's own history. When a company has fewer than MIN_HISTORY_FOR_PREDICTION paid
receivables, it reports `modelAvailable: False` and falls back to deterministic due dates
instead of inventing probabilities.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable

from ml.baselines import fit_baseline_stats, observed_delays
from ml.calibration import confidence_band

MIN_HISTORY_FOR_PREDICTION = 3
OVERDUE_FALLBACK_LAG_DAYS = 7


def predict_receivables(txs: Iterable, today: date) -> dict:
    """Predict expected payment dates and late-payment likelihood for unpaid receivables."""
    tx_list = list(txs)
    records = observed_delays(tx_list)
    stats = fit_baseline_stats(records)
    unpaid_in = [t for t in tx_list if t.type == "Incoming" and t.paymentDate is None and t.status != "Paid"]

    if stats["sampleSize"] < MIN_HISTORY_FOR_PREDICTION:
        return {
            "asOf": today.isoformat(),
            "modelType": "insufficient_data_fallback",
            "modelAvailable": False,
            "sampleSize": stats["sampleSize"],
            "minimumRequired": MIN_HISTORY_FOR_PREDICTION,
            "message": (
                f"Need at least {MIN_HISTORY_FOR_PREDICTION} paid incoming invoices to estimate payment delays "
                f"(found {stats['sampleSize']}). Using deterministic due-date assumptions."
            ),
            "predictions": [],
            "eventOverrides": {},
        }

    predictions = []
    event_overrides: dict[str, dict] = {}
    for t in unpaid_in:
        party_stat = stats["byParty"].get(t.party)
        if party_stat and party_stat["count"] >= 2:
            predicted_delay = int(round(party_stat["medianDelay"]))
            late_prob = party_stat["lateRate"]
            source = f"customer_history ({party_stat['count']} paid invoices)"
            confidence = confidence_band(party_stat["count"])
        else:
            predicted_delay = int(round(stats["globalMedianDelay"]))
            late_prob = stats["globalLateRate"]
            source = f"company_baseline ({stats['sampleSize']} paid invoices)"
            confidence = confidence_band(min(stats["sampleSize"], 5))

        raw_expected = t.dueDate + timedelta(days=max(0, predicted_delay))
        expected_date = max(today + timedelta(days=1 if t.dueDate < today else 0), raw_expected)
        if t.dueDate < today and predicted_delay <= 0:
            expected_date = today + timedelta(days=OVERDUE_FALLBACK_LAG_DAYS)

        note = f"Predicted {max(0, predicted_delay)}d delay ({source}, confidence: {confidence})"
        predictions.append({
            "transactionId": t.transactionId,
            "party": t.party,
            "amount": round(float(t.amount), 2),
            "dueDate": t.dueDate.isoformat(),
            "predictedDelayDays": max(0, predicted_delay),
            "expectedPaymentDate": expected_date.isoformat(),
            "lateProbability": late_prob,
            "confidence": confidence,
            "basis": source,
        })
        event_overrides[t.transactionId] = {
            "expected_date": expected_date,
            "note": note,
        }

    predictions.sort(key=lambda p: (-(p["lateProbability"] or 0), p["expectedPaymentDate"]))
    return {
        "asOf": today.isoformat(),
        "modelType": "empirical_median_baseline",
        "modelAvailable": True,
        "sampleSize": stats["sampleSize"],
        "globalMedianDelayDays": stats["globalMedianDelay"],
        "globalLateRate": stats["globalLateRate"],
        "minimumRequired": MIN_HISTORY_FOR_PREDICTION,
        "message": None,
        "predictions": predictions,
        "eventOverrides": event_overrides,
    }
