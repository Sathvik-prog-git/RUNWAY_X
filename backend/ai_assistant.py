"""Data-grounded AI Financial Suggestions & Interactive Chat Copilot for RUNWAY X.

Reads ONLY the authenticated company's live database state (transactions, opening balance,
cash-flow forecast, risks, recommendations, ML predictions, orders, and manufacturing runs).
Never invents numbers or claims external LLM inference when none is configured.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import interventions as interventions_engine
import risk
import simulation

_BACKEND_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _BACKEND_DIR.parent
for _p in (str(_BACKEND_DIR), str(_REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ml import payment_model  # noqa: E402


def _fmt_inr(amount: float) -> str:
    sign = "-" if amount < 0 else ""
    abs_val = abs(amount)
    if abs_val >= 1e7:
        return f"{sign}₹{abs_val / 1e7:.2f} Cr"
    if abs_val >= 1e5:
        return f"{sign}₹{abs_val / 1e5:.1f} L"
    return f"{sign}₹{abs_val:,.0f}"


def _build_context(txs: list, opening_amount: float | None, orders: list[dict], runs: list[dict], today: date) -> dict:
    opening = opening_amount or 0.0
    fc = simulation.forecast(txs, opening, 60, today)
    rk = risk.analyze(txs, opening, 60, today)
    rc = interventions_engine.recommend(txs, opening, 60, today)
    pr = payment_model.predict_receivables(txs, today)

    unpaid_in = [t for t in txs if t.paymentDate is None and t.status != "Paid" and t.type == "Incoming"]
    unpaid_out = [t for t in txs if t.paymentDate is None and t.status != "Paid" and t.type == "Outgoing"]
    overdue_in = [t for t in unpaid_in if t.dueDate < today]
    overdue_out = [t for t in unpaid_out if t.dueDate < today]
    due_soon_out = [t for t in unpaid_out if t.dueDate <= today + timedelta(days=7)]

    sales_orders = [o for o in orders if o["orderType"] == "Sales Order" and o["status"] != "Cancelled"]
    purchase_orders = [o for o in orders if o["orderType"] == "Purchase Order" and o["status"] != "Cancelled"]
    active_runs = [r for r in runs if r["status"] in ("Planned", "In Progress", "Quality Check", "Delayed")]
    delayed_runs = [
        r for r in runs
        if r["status"] == "Delayed" or (r["status"] != "Completed" and r["targetDate"] < today.isoformat())
    ]

    return {
        "today": today,
        "opening": opening,
        "opening_set": opening_amount is not None,
        "txs": txs,
        "fc": fc,
        "rk": rk,
        "rc": rc,
        "pr": pr,
        "unpaid_in": unpaid_in,
        "unpaid_out": unpaid_out,
        "overdue_in": overdue_in,
        "overdue_out": overdue_out,
        "due_soon_out": due_soon_out,
        "orders": orders,
        "sales_orders": sales_orders,
        "purchase_orders": purchase_orders,
        "runs": runs,
        "active_runs": active_runs,
        "delayed_runs": delayed_runs,
    }


def generate_suggestions(
    txs: list,
    opening_amount: float | None,
    orders: list[dict],
    runs: list[dict],
    today: date,
) -> list[dict]:
    """Generate prioritized, actionable suggestions strictly from real company records."""
    ctx = _build_context(txs, opening_amount, orders, runs, today)
    suggestions: list[dict] = []
    sid = 1

    def add(severity: str, category: str, title: str, detail: str, action_label: str, action_to: str):
        nonlocal sid
        suggestions.append({
            "id": sid,
            "severity": severity,  # critical | warning | opportunity | info
            "category": category,
            "title": title,
            "detail": detail,
            "actionLabel": action_label,
            "actionTo": action_to,
        })
        sid += 1

    if not ctx["opening_set"]:
        add(
            "warning",
            "Setup",
            "Set your opening cash balance",
            "Your runway and shortage alerts currently calculate from ₹0. Add today's actual cash on hand for accurate predictions.",
            "Update balance",
            "/settings",
        )

    if not txs:
        add(
            "info",
            "Data",
            "Import your invoices to unlock AI forecasting",
            "Add transactions manually or upload a CSV file so RUNWAY X can detect cash shortages, customer concentration, and delayed-payment patterns.",
            "Go to Transactions",
            "/transactions",
        )

    fc_sum = ctx["fc"]["summary"]
    if fc_sum["earliest_negative_date"]:
        top_rec = (
            ctx["rc"]["recommendations"][0]["title"]
            if ctx["rc"]["recommendations"]
            else "Accelerate receivables or extend supplier terms."
        )
        add(
            "critical",
            "Cash Runway",
            f"Projected shortage on {fc_sum['earliest_negative_date']} ({_fmt_inr(fc_sum['shortage_amount'])})",
            f"Your balance dips below ₹0 for {fc_sum['shortage_days']} day(s) in the next 60 days. Top fix: {top_rec}",
            "Simulate fix",
            "/cash-flow",
        )

    if ctx["overdue_in"]:
        amt = sum(t.amount for t in ctx["overdue_in"])
        parties = ", ".join(dict.fromkeys(t.party for t in ctx["overdue_in"][:3]))
        add(
            "warning",
            "Receivables",
            f"Follow up on {len(ctx['overdue_in'])} overdue customer invoice(s) ({_fmt_inr(amt)})",
            f"Highest priority follow-ups: {parties}. Collecting these earlier immediately boosts liquidity.",
            "View Receivables",
            "/receivables",
        )

    if ctx["due_soon_out"]:
        amt = sum(t.amount for t in ctx["due_soon_out"])
        add(
            "warning",
            "Payables",
            f"{len(ctx['due_soon_out'])} supplier bill(s) due within 7 days ({_fmt_inr(amt)})",
            "Review upcoming supplier commitments and consider negotiating staggered or net-30 extensions where needed.",
            "View Payables",
            "/payables",
        )

    conc = [c for c in ctx["rk"]["customerConcentration"] if c["concentrated"]]
    if conc:
        top = conc[0]
        add(
            "opportunity",
            "Risk",
            f"High customer concentration: {top['party']} ({top['sharePct']}%)",
            f"{_fmt_inr(top['amount'])} of your open inflows depend on one customer. Diversifying invoices lowers single-buyer risk.",
            "Open Analytics",
            "/analytics",
        )

    if ctx["pr"]["modelAvailable"]:
        risky = [p for p in ctx["pr"]["predictions"] if p["lateProbability"] >= 0.5]
        if risky:
            top_p = risky[0]
            add(
                "warning",
                "Payment Delay",
                f"Likely late payment: {top_p['transactionId']} ({top_p['party']})",
                f"Historical pattern indicates a ~{top_p['predictedDelayDays']}-day delay ({int(top_p['lateProbability']*100)}% late rate). Send a reminder before {top_p['dueDate']}.",
                "Check Cash Flow",
                "/cash-flow",
            )
    elif txs:
        needed = ctx["pr"]["minimumRequired"] - ctx["pr"]["sampleSize"]
        add(
            "info",
            "ML Model",
            f"Record {needed} more paid invoice(s) to enable delay predictions",
            "Once at least 3 incoming invoices have payment dates, RUNWAY X estimates expected customer payment delays automatically.",
            "Update Invoices",
            "/receivables",
        )

    if ctx["delayed_runs"]:
        add(
            "critical",
            "Manufacturing",
            f"{len(ctx['delayed_runs'])} manufacturing run(s) are behind schedule",
            f"Review {ctx['delayed_runs'][0]['runId']} ({ctx['delayed_runs'][0]['productName']}) to prevent late order deliveries and delayed invoicing.",
            "Open Manufacturing",
            "/manufacturing",
        )

    if not orders:
        add(
            "info",
            "Orders",
            "Track sales & purchase orders alongside cash flow",
            "Logging confirmed sales and purchase orders helps align upcoming production costs with expected inflows.",
            "Open Orders",
            "/orders",
        )

    if not suggestions:
        add(
            "opportunity",
            "Health",
            "Your 60-day cash position looks stable",
            f"Minimum projected balance is {_fmt_inr(fc_sum['min_balance'])}. Consider running stress-test simulations for slower customer payments.",
            "Stress-test runway",
            "/cash-flow",
        )

    return suggestions


def answer_question(
    message: str,
    txs: list,
    opening_amount: float | None,
    orders: list[dict],
    runs: list[dict],
    today: date,
) -> dict:
    """Answer user financial & operational questions strictly from live company data."""
    q = message.lower()
    ctx = _build_context(txs, opening_amount, orders, runs, today)
    fc_sum = ctx["fc"]["summary"]
    total_in = sum(t.amount for t in ctx["unpaid_in"])
    total_out = sum(t.amount for t in ctx["unpaid_out"])
    overdue_in_amt = sum(t.amount for t in ctx["overdue_in"])
    overdue_out_amt = sum(t.amount for t in ctx["overdue_out"])
    sales_total = sum(o["totalAmount"] for o in ctx["sales_orders"])
    po_total = sum(o["totalAmount"] for o in ctx["purchase_orders"])
    mfg_cost = sum(r["totalCost"] for r in ctx["runs"])

    sources: list[str] = []

    if any(k in q for k in ("runway", "shortage", "cash", "balance", "forecast", "negative")):
        sources = ["Opening Balance", "60-Day Forecast"]
        if not ctx["opening_set"]:
            reply = (
                "Your opening cash balance isn't set yet, so forecasts start from ₹0. "
                f"With {len(ctx['unpaid_in'])} open receivable(s) ({_fmt_inr(total_in)}) and {len(ctx['unpaid_out'])} open payable(s) ({_fmt_inr(total_out)}), "
                f"the minimum projected balance is {_fmt_inr(fc_sum['min_balance'])}. "
                "Set your actual cash balance in **Settings** or **Cash Flow** for an accurate runway."
            )
        elif fc_sum["earliest_negative_date"]:
            top_rec = (
                ctx["rc"]["recommendations"][0]["title"]
                if ctx["rc"]["recommendations"]
                else "Consider collecting receivables earlier or delaying supplier payments."
            )
            reply = (
                f"Opening cash balance: **{_fmt_inr(ctx['opening'])}**.\n"
                f"• Projected shortage starts: **{fc_sum['earliest_negative_date']}**\n"
                f"• Peak shortfall: **{_fmt_inr(fc_sum['shortage_amount'])}** across **{fc_sum['shortage_days']} day(s)**\n"
                f"• Top recommended fix: **{top_rec}**"
            )
            sources.append("Recommendations")
        else:
            reply = (
                f"Good news! Starting from **{_fmt_inr(ctx['opening'])}**, you have **no projected cash shortage in the next 60 days**.\n"
                f"• Minimum projected balance: **{_fmt_inr(fc_sum['min_balance'])}** on **{fc_sum['min_balance_date']}**\n"
                f"• Open receivables: **{_fmt_inr(total_in)}** | Open payables: **{_fmt_inr(total_out)}**"
            )

    elif any(k in q for k in ("overdue", "late", "delay", "predict", "customer", "receiv")):
        sources = ["Receivables", "Delayed-Payment Model"]
        if not ctx["unpaid_in"] and not ctx["overdue_in"]:
            reply = "You currently have **no open or overdue incoming receivables**. Add invoices in **Transactions** to track collections and unlock delay predictions."
        else:
            lines = [
                f"Open receivables: **{_fmt_inr(total_in)}** across **{len(ctx['unpaid_in'])} invoice(s)**.",
                f"Overdue receivables: **{_fmt_inr(overdue_in_amt)}** across **{len(ctx['overdue_in'])} invoice(s)**.",
            ]
            if ctx["overdue_in"]:
                top = sorted(ctx["overdue_in"], key=lambda t: -t.amount)[:3]
                lines.append("Top overdue: " + "; ".join(f"{t.transactionId} ({t.party}: {_fmt_inr(t.amount)})" for t in top) + ".")
            if ctx["pr"]["modelAvailable"] and ctx["pr"]["predictions"]:
                p = ctx["pr"]["predictions"][0]
                lines.append(
                    f"Delay prediction ({ctx['pr']['sampleSize']} paid invoices analyzed): "
                    f"**{p['transactionId']}** ({p['party']}) is estimated around **{p['expectedPaymentDate']}** "
                    f"({p['predictedDelayDays']}d delay, **{int(p['lateProbability']*100)}%** late rate)."
                )
            else:
                lines.append(f"ML delay prediction needs {ctx['pr']['minimumRequired']} paid incoming invoices (currently {ctx['pr']['sampleSize']}).")
            reply = "\n".join(lines)

    elif any(k in q for k in ("payable", "supplier", "bill", "owe", "vendor", "due")):
        sources = ["Payables", "Risk Analysis"]
        if not ctx["unpaid_out"]:
            reply = "You have **no open supplier payables** recorded right now."
        else:
            lines = [
                f"Open payables: **{_fmt_inr(total_out)}** across **{len(ctx['unpaid_out'])} bill(s)**.",
                f"Overdue payables: **{_fmt_inr(overdue_out_amt)}** ({len(ctx['overdue_out'])} bill(s)).",
                f"Due within 7 days: **{_fmt_inr(sum(t.amount for t in ctx['due_soon_out']))}** ({len(ctx['due_soon_out'])} bill(s)).",
            ]
            top = sorted(ctx["unpaid_out"], key=lambda t: -t.amount)[:3]
            lines.append("Largest bills: " + "; ".join(f"{t.transactionId} ({t.party}: {_fmt_inr(t.amount)}, due {t.dueDate})" for t in top) + ".")
            reply = "\n".join(lines)

    elif any(k in q for k in ("order", "sales", "purchase", "po ", "so ")):
        sources = ["Orders"]
        if not ctx["orders"]:
            reply = "No orders have been added yet. Go to **Orders** to log Sales Orders and Purchase Orders."
        else:
            reply = (
                f"Total orders tracked: **{len(ctx['orders'])}**\n"
                f"• Sales Orders: **{len(ctx['sales_orders'])}** totaling **{_fmt_inr(sales_total)}**\n"
                f"• Purchase Orders: **{len(ctx['purchase_orders'])}** totaling **{_fmt_inr(po_total)}**"
            )

    elif any(k in q for k in ("manufactur", "production", "batch", "factory", "run", "machine")):
        sources = ["Manufacturing"]
        if not ctx["runs"]:
            reply = "No manufacturing runs are logged yet. Go to **Manufacturing** to create and track production batches."
        else:
            total_qty = sum(r["batchSize"] for r in ctx["runs"])
            done_qty = sum(r["completedQty"] for r in ctx["runs"])
            pct = round((done_qty / total_qty) * 100, 1) if total_qty else 0.0
            reply = (
                f"Manufacturing summary (**{len(ctx['runs'])} run(s)**):\n"
                f"• Active runs: **{len(ctx['active_runs'])}** | Delayed: **{len(ctx['delayed_runs'])}**\n"
                f"• Units completed: **{done_qty:g} / {total_qty:g} ({pct}%)**\n"
                f"• Total tracked batch cost: **{_fmt_inr(mfg_cost)}**"
            )

    elif any(k in q for k in ("risk", "concentrat", "recommend", "suggest", "fix", "help", "what should", "action", "advice")):
        sources = ["AI Suggestions", "Risk Analysis", "Recommendations"]
        suggs = generate_suggestions(txs, opening_amount, orders, runs, today)[:4]
        lines = ["Here are the top prioritized actions based on your live data:"]
        for i, s in enumerate(suggs, 1):
            lines.append(f"{i}. **[{s['severity'].upper()}] {s['title']}** — {s['detail']}")
        reply = "\n".join(lines)

    else:
        sources = ["Dashboard", "Orders", "Manufacturing"]
        reply = (
            f"Here is your live **RUNWAY X** snapshot (as of {today.isoformat()}):\n"
            f"• Opening cash balance: **{(_fmt_inr(ctx['opening']) if ctx['opening_set'] else 'Not set')}**\n"
            f"• Open receivables: **{_fmt_inr(total_in)}** ({len(ctx['overdue_in'])} overdue) | Open payables: **{_fmt_inr(total_out)}**\n"
            f"• 60-day outlook: **{'Shortage on ' + fc_sum['earliest_negative_date'] if fc_sum['earliest_negative_date'] else 'No shortage projected'}**\n"
            f"• Orders: **{len(ctx['orders'])}** ({_fmt_inr(sales_total)} sales) | Manufacturing runs: **{len(ctx['runs'])}** ({len(ctx['delayed_runs'])} delayed)\n\n"
            "Try asking me: *\"What is my cash runway?\"*, *\"Which invoices are overdue?\"*, *\"What are my upcoming bills?\"*, *\"Summarize orders and manufacturing\"*, or *\"What should I do next?\"*"
        )

    return {
        "reply": reply,
        "mode": "data_copilot",
        "sources": sources,
    }
