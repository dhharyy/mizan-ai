from datetime import date

from mizan import analytics
from tests.conftest import TODAY, history_store, tx


def test_summary_totals_and_categories():
    txs = [tx("2026-12-01", 150), tx("2026-12-01", 75, category="Transportation", sub="Fuel"),
           tx("2026-12-01", 8500, type_="Income", category="Salary", sub="Regular")]
    s = analytics.summarise(txs)
    assert s["total_income"] == 8500 and s["total_expenses"] == 225 and s["net"] == 8275
    assert s["expenses_by_category"][0] == {"category": "Food", "amount": 150, "share_pct": 66.67}
    assert s["savings_rate_pct"] == 97.35


def test_period_bounds():
    assert analytics.period_bounds("this_month", TODAY)[:2] == (date(2026, 12, 1), TODAY)
    assert analytics.period_bounds("last_month", TODAY)[:2] == (date(2026, 11, 1), date(2026, 11, 30))
    assert analytics.month_bounds("2026-02") == (date(2026, 2, 1), date(2026, 2, 28))
    assert analytics.previous_month("2026-01") == "2025-12"


def test_unusual_transaction_is_flagged_against_own_history():
    hist = history_store().transactions
    big = tx("2026-12-01", 600, desc="Big grocery run")
    a = analytics.check_transaction(big, hist)
    assert a and a.kind == "transaction" and a.category == "Food"
    assert a.baseline and 140 <= a.baseline <= 170
    assert analytics.check_transaction(tx("2026-12-01", 165), hist) is None  # normal amount
    assert analytics.check_transaction(tx("2026-12-01", 250, category="Gift", sub="Other"), hist) is None  # below floor


def test_no_flag_without_enough_history():
    assert analytics.check_transaction(tx("2026-12-01", 900), [tx("2026-11-20", 100)]) is None


def test_category_month_anomaly_and_report():
    s = history_store()
    s.transactions += [tx("2026-12-01", 700, category="Transportation", sub="Car Maintenance", desc="Tyres")]
    report = analytics.monthly_report(s.transactions, "2026-12")
    kinds = {(a["kind"], a.get("category")) for a in report["anomalies"]}
    assert ("category_month", "Transportation") in kinds
    assert report["previous_month"]["month"] == "2026-11"
    assert report["total_expenses"] == sum(t.amount for t in s.transactions if t.date.startswith("2026-12"))


def test_dashboard_shape():
    d = analytics.dashboard(history_store().transactions, TODAY)
    assert len(d["trend"]) == 6 and d["trend"][-1]["month"] == "2026-12"
    assert d["report"]["month"] == "2026-12"
