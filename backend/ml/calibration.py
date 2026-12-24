"""Calibration and error metrics for delayed-payment predictions."""
from __future__ import annotations

from math import sqrt


def evaluate_predictions(actual_delays: list[float], predicted_delays: list[float]) -> dict:
    """Return MAE and RMSE over observed vs predicted payment delays."""
    n = min(len(actual_delays), len(predicted_delays))
    if n == 0:
        return {"sampleSize": 0, "maeDays": None, "rmseDays": None}
    errors = [actual_delays[i] - predicted_delays[i] for i in range(n)]
    mae = sum(abs(e) for e in errors) / n
    rmse = sqrt(sum(e * e for e in errors) / n)
    return {
        "sampleSize": n,
        "maeDays": round(mae, 2),
        "rmseDays": round(rmse, 2),
    }


def brier_score(outcomes: list[int], probabilities: list[float]) -> float | None:
    """Compute Brier score for late-payment probability calibration (lower is better)."""
    n = min(len(outcomes), len(probabilities))
    if n == 0:
        return None
    return round(sum((probabilities[i] - outcomes[i]) ** 2 for i in range(n)) / n, 4)


def confidence_band(sample_count: int) -> str:
    """Honest confidence label based strictly on observed paid-invoice count."""
    if sample_count >= 10:
        return "high"
    if sample_count >= 3:
        return "medium"
    if sample_count >= 1:
        return "low"
    return "none"
