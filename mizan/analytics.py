"""Deterministic financial calculations used by the agent tools and the dashboard.

All numbers the agent reports come from here (computed from the rows read from Google
Sheets), never from the language model's own arithmetic.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

from .categories import EXPENSE, INCOME
from .storage import Transaction


def r2(x: float) -> float:
    return round(x + 0.0, 2)


def month_bounds(month: str) -> tuple[date, date]:
    """'2026-12' -> (2026-12-01, 2026-12-31)."""
    y, m = (int(p) for p in month.split("-")[:2])
    start = date(y, m, 1)
    end = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    return start, end


def previous_month(month: str) -> str:
    y, m = (int(p) for p in month.split("-")[:2])
    return f"{y - (m == 1)}-{(m - 2) % 12 + 1:02d}"


def period_bounds(period: str, today: date, start: str | None = None, end: str | None = None) -> tuple[date, date, str]:
    """Resolve a named period into dates and a human label."""
    p = (period or "this_month").lower()
    if p == "this_month":
        s, e = month_bounds(today.strftime("%Y-%m"))
        return s, today, today.strftime("%B %Y")
    if p == "last_month":
        s, e = month_bounds(previous_month(today.strftime("%Y-%m")))
        return s, e, s.strftime("%B %Y")
    if p == "this_week":
        s = today - timedelta(days=today.weekday() + 1 if today.weekday() != 6 else 0)  # weeks start Sunday (KSA)
        return s, today, "this week"
    if p == "last_7_days":
        return today - timedelta(days=6), today, "the last 7 days"
    if p == "this_year":
        return date(today.year, 1, 1), today, str(today.year)
    if p == "all":
        return date(1970, 1, 1), date(2999, 12, 31), "all time"
    if p == "custom" and start:
        s = date.fromisoformat(start)
        e = date.fromisoformat(end) if end else today
        return s, e, f"{s.isoformat()} to {e.isoformat()}"
    raise ValueError(f"Unknown period '{period}'. Use this_month, last_month, this_week, last_7_days, this_year, all or custom.")


def in_range(txs: Iterable[Transaction], start: date, end: date) -> list[Transaction]:
    out = []
    for t in txs:
        try:
            d = date.fromisoformat(t.date)
        except ValueError:
            continue
        if start <= d <= end:
            out.append(t)
    return out


def summarise(txs: list[Transaction]) -> dict:
    income = sum(t.amount for t in txs if t.type == INCOME)
    expense = sum(t.amount for t in txs if t.type == EXPENSE)
    by_cat: dict[str, float] = defaultdict(float)
    for t in txs:
        if t.type == EXPENSE:
            by_cat[t.category] += t.amount
    cats = sorted(by_cat.items(), key=lambda kv: kv[1], reverse=True)
    return {
        "total_income": r2(income),
        "total_expenses": r2(expense),
        "net": r2(income - expense),
        "savings_rate_pct": r2((income - expense) / income * 100) if income else None,
        "transaction_count": len(txs),
        "expenses_by_category": [
            {"category": c, "amount": r2(a), "share_pct": r2(a / expense * 100) if expense else 0.0} for c, a in cats
        ],
    }


# ---- anomaly detection -------------------------------------------------------------------
LARGE_EXPENSE_FLOOR = 300.0  # SAR - never flag small amounts, however unusual


@dataclass
class Anomaly:
    kind: str  # "transaction" | "category_month"
    severity: str  # "medium" | "high"
    message: str
    transaction_id: str | None = None
    category: str | None = None
    amount: float | None = None
    baseline: float | None = None

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v is not None}


def check_transaction(tx: Transaction, history: list[Transaction], lookback_days: int = 120) -> Anomaly | None:
    """Is this expense unusually high compared with the user's own history?

    Rule (explainable on purpose):
      * same-category history in the previous `lookback_days` with >= 3 expenses:
        flag if amount >= 2.5x the category median (high if >= 4x);
      * otherwise, with >= 5 expenses overall: flag if amount >= 3x the overall median
        expense and >= 1,000 SAR;
      * amounts below LARGE_EXPENSE_FLOOR are never flagged.
    """
    if tx.type != EXPENSE or tx.amount < LARGE_EXPENSE_FLOOR:
        return None
    try:
        d = date.fromisoformat(tx.date)
    except ValueError:
        return None
    window = [h for h in in_range(history, d - timedelta(days=lookback_days), d)
              if h.type == EXPENSE and h.id != tx.id]
    same = [h.amount for h in window if h.category == tx.category]
    if len(same) >= 3:
        med = statistics.median(same)
        if med > 0 and tx.amount >= 2.5 * med:
            ratio = tx.amount / med
            return Anomaly("transaction", "high" if ratio >= 4 else "medium",
                           f"{tx.amount:,.0f} SAR on {tx.category} is {ratio:.1f}x your usual {tx.category} "
                           f"expense (median {med:,.0f} SAR over the last {lookback_days} days).",
                           tx.id, tx.category, r2(tx.amount), r2(med))
        return None
    overall = [h.amount for h in window]
    if len(overall) >= 5:
        med = statistics.median(overall)
        if med > 0 and tx.amount >= 3 * med and tx.amount >= 1000:
            return Anomaly("transaction", "medium",
                           f"{tx.amount:,.0f} SAR is {tx.amount / med:.1f}x your typical expense "
                           f"(median {med:,.0f} SAR) and there is little history for {tx.category}.",
                           tx.id, tx.category, r2(tx.amount), r2(med))
    return None


def category_month_anomalies(txs: list[Transaction], month: str, min_months: int = 2) -> list[Anomaly]:
    """Categories whose spending this month is >= 1.5x their average in previous months."""
    start, end = month_bounds(month)
    current: dict[str, float] = defaultdict(float)
    for t in in_range(txs, start, end):
        if t.type == EXPENSE:
            current[t.category] += t.amount
    history: dict[str, list[float]] = defaultdict(list)
    m = month
    for _ in range(3):
        m = previous_month(m)
        s, e = month_bounds(m)
        totals: dict[str, float] = defaultdict(float)
        month_txs = [t for t in in_range(txs, s, e) if t.type == EXPENSE]
        if not month_txs:
            continue
        for t in month_txs:
            totals[t.category] += t.amount
        for cat in set(current) | set(totals):
            history[cat].append(totals.get(cat, 0.0))
    out = []
    for cat, amount in current.items():
        past = history.get(cat, [])
        if len(past) < min_months or amount < LARGE_EXPENSE_FLOOR:
            continue
        avg = sum(past) / len(past)
        if avg > 0 and amount >= 1.5 * avg:
            ratio = amount / avg
            out.append(Anomaly("category_month", "high" if ratio >= 2.5 else "medium",
                               f"{cat} spending is {amount:,.0f} SAR this month, {ratio:.1f}x your "
                               f"{len(past)}-month average of {avg:,.0f} SAR.",
                               category=cat, amount=r2(amount), baseline=r2(avg)))
    return sorted(out, key=lambda a: (a.amount or 0) / (a.baseline or 1), reverse=True)


def detect_anomalies(txs: list[Transaction], month: str) -> list[dict]:
    start, end = month_bounds(month)
    found: list[Anomaly] = []
    for t in in_range(txs, start, end):
        a = check_transaction(t, txs)
        if a:
            found.append(a)
    found.extend(category_month_anomalies(txs, month))
    return [a.to_dict() for a in found]


def monthly_report(txs: list[Transaction], month: str) -> dict:
    start, end = month_bounds(month)
    cur = in_range(txs, start, end)
    prev_m = previous_month(month)
    ps, pe = month_bounds(prev_m)
    prev = in_range(txs, ps, pe)
    s_cur, s_prev = summarise(cur), summarise(prev)

    def change(a: float, b: float) -> float | None:
        return r2((a - b) / b * 100) if b else None

    expenses = sorted((t for t in cur if t.type == EXPENSE), key=lambda t: t.amount, reverse=True)
    days_with_data = (min(end, max((date.fromisoformat(t.date) for t in cur), default=start)) - start).days + 1
    daily: dict[str, float] = defaultdict(float)
    for t in cur:
        if t.type == EXPENSE:
            daily[t.date] += t.amount
    return {
        "month": month,
        "label": start.strftime("%B %Y"),
        **s_cur,
        "average_daily_spend": r2(s_cur["total_expenses"] / days_with_data) if days_with_data > 0 else 0.0,
        "previous_month": {"month": prev_m, "total_income": s_prev["total_income"],
                           "total_expenses": s_prev["total_expenses"], "net": s_prev["net"]},
        "change_vs_previous_pct": {
            "income": change(s_cur["total_income"], s_prev["total_income"]),
            "expenses": change(s_cur["total_expenses"], s_prev["total_expenses"]),
        },
        "top_expenses": [t.public() for t in expenses[:5]],
        "daily_spending": [{"date": d, "amount": r2(a)} for d, a in sorted(daily.items())],
        "anomalies": detect_anomalies(txs, month),
    }


def dashboard(txs: list[Transaction], today: date, months: int = 6) -> dict:
    """Data for the dashboard: KPIs for this month + a monthly trend."""
    month = today.strftime("%Y-%m")
    trend = []
    m = month
    for _ in range(months):
        s, e = month_bounds(m)
        summ = summarise(in_range(txs, s, e))
        trend.append({"month": m, "label": s.strftime("%b"), "income": summ["total_income"],
                      "expenses": summ["total_expenses"]})
        m = previous_month(m)
    trend.reverse()
    report = monthly_report(txs, month)
    recent = sorted(txs, key=lambda t: (t.date, t.created_at), reverse=True)[:8]
    return {"month": month, "report": report, "trend": trend, "recent": [t.public() for t in recent]}
