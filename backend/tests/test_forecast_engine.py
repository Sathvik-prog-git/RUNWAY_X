from datetime import date

import pytest

from schemas import Intervention, Transaction
import simulation
import risk
import interventions as engine

TODAY = date(2026, 11, 13)


def tx(tid, type_, amount, due, paid=None, party=None, status=None):
    st = status or ("Paid" if paid else ("Overdue" if date.fromisoformat(due) < TODAY else "Pending"))
    return Transaction(
        transactionId=tid, party=party or tid, type=type_, amount=amount,
        invoiceDate="2026-10-01", dueDate=due, paymentDate=paid, status=st,
    )


def events_and_points(txs, opening, days=30):
    ev = simulation.build_events(txs, TODAY)
    return ev, simulation.project(opening, ev, TODAY, days)


def test_paid_transactions_are_excluded():
    txs = [tx("P", "Outgoing", 500, "2026-11-20", paid="2026-11-10")]
    assert simulation.build_events(txs, TODAY) == []


def test_future_unpaid_uses_due_date_and_balance_accumulates():
    txs = [
        tx("IN1", "Incoming", 1000, "2026-11-20"),
        tx("OUT1", "Outgoing", 1500, "2026-11-15"),
    ]
    _, pts = events_and_points(txs, opening=600, days=30)
    by_date = {p.date: p.balance for p in pts}
    assert by_date[date(2026, 11, 14)] == 600          # nothing yet
    assert by_date[date(2026, 11, 15)] == -900         # payable hits
    assert by_date[date(2026, 11, 20)] == 100          # receivable arrives


def test_overdue_receivable_assumed_collected_after_lag_and_overdue_payable_today():
    txs = [
        tx("OLD-IN", "Incoming", 800, "2026-10-01"),   # overdue
        tx("OLD-OUT", "Outgoing", 300, "2026-10-15"),  # overdue
    ]
    ev = {e.transaction_id: e for e in simulation.build_events(txs, TODAY)}
    assert ev["OLD-IN"].date == date(2026, 11, 20)
    assert ev["OLD-OUT"].date == TODAY
    assert ev["OLD-IN"].note and ev["OLD-OUT"].note


def test_summary_reports_earliest_negative_min_and_shortage_amount():
    txs = [tx("OUT1", "Outgoing", 1000, "2026-11-16")]
    _, pts = events_and_points(txs, opening=400, days=30)
    s = simulation.summarize(pts)
    assert s["earliest_negative_date"] == "2026-11-16"
    assert s["min_balance"] == -600 and s["shortage_amount"] == 600
    assert s["shortage_days"] == 30 - 3  # negative from 16 Nov (day 3) to the end of the 30-day horizon


def test_collect_earlier_removes_shortage():
    txs = [tx("IN1", "Incoming", 1000, "2026-12-01"), tx("OUT1", "Outgoing", 1000, "2026-11-20")]
    # 20 days earlier = 11 Nov, clamped to today (13 Nov), which is before the 20 Nov payable
    sim = simulation.simulate(txs, 200, 30, [Intervention(kind="collect_earlier", transactionId="IN1", days=20)], TODAY)
    assert sim["before"]["shortage_days"] > 0
    assert sim["after"]["shortage_days"] == 0 and sim["eliminates_shortage"]


def test_delay_supplier_moves_payable_later():
    txs = [tx("OUT1", "Outgoing", 1000, "2026-11-16")]
    sim = simulation.simulate(txs, 400, 30, [Intervention(kind="delay_supplier", transactionId="OUT1", days=30)], TODAY)
    assert sim["before"]["earliest_negative_date"] == "2026-11-16"
    assert sim["after"]["earliest_negative_date"] is None


def test_partial_payment_splits_receivable():
    txs = [tx("IN1", "Incoming", 1000, "2026-12-01"), tx("OUT1", "Outgoing", 700, "2026-11-20")]
    # 80% (800) pulled 20 days early = clamped to today (13 Nov), ahead of the 20 Nov payable
    iv = Intervention(kind="partial_payment", transactionId="IN1", days=20, percent=80)
    sim = simulation.simulate(txs, 0, 30, [iv], TODAY)
    assert sim["before"]["earliest_negative_date"] == "2026-11-20"
    assert sim["after"]["earliest_negative_date"] is None


def test_wrong_direction_and_unknown_id_are_rejected():
    txs = [tx("IN1", "Incoming", 1000, "2026-12-01")]
    with pytest.raises(ValueError):
        simulation.simulate(txs, 0, 30, [Intervention(kind="delay_supplier", transactionId="IN1", days=5)], TODAY)
    with pytest.raises(ValueError):
        simulation.simulate(txs, 0, 30, [Intervention(kind="collect_earlier", transactionId="NOPE", days=5)], TODAY)


def test_risk_reports_contributors_concentration_and_pressure():
    txs = [
        tx("INV-A", "Incoming", 900, "2026-12-05", party="Big Customer"),
        tx("INV-B", "Incoming", 300, "2026-12-05", party="Big Customer"),
        tx("INV-C", "Incoming", 200, "2026-11-25", party="Small Customer"),
        tx("BILL-1", "Outgoing", 1500, "2026-11-18", party="Steel Supplier"),
    ]
    r = risk.analyze(txs, 500, 30, TODAY)
    assert r["summary"]["earliest_negative_date"] == "2026-11-18"
    assert any(x["transactionId"] == "BILL-1" for x in r["contributingPayments"])
    top = r["customerConcentration"][0]
    assert top["party"] == "Big Customer" and top["concentrated"] is True
    assert any(x["transactionId"] == "BILL-1" for x in r["supplierPressure"])


def test_recommendations_fix_a_fixable_shortage_and_are_ranked():
    txs = [tx("IN1", "Incoming", 1000, "2026-12-05"), tx("OUT1", "Outgoing", 1200, "2026-11-20")]
    r = engine.recommend(txs, 300, 30, TODAY)
    assert r["baseline"]["shortage_days"] > 0
    assert r["recommendations"], "expected at least one improving plan"
    top = r["recommendations"][0]
    assert top["eliminatesShortage"] is True
    assert top["tradeoffs"], "every recommendation must explain trade-offs"


def test_recommendations_empty_when_no_shortage():
    txs = [tx("IN1", "Incoming", 1000, "2026-12-05")]
    r = engine.recommend(txs, 5000, 30, TODAY)
    assert r["recommendations"] == [] and r["message"]
