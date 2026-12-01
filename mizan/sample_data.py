"""Generate clearly labelled SAMPLE history for the dashboard (previous months only).

Every generated row has source_text == SAMPLE_TAG, which the UI shows as a "Sample" badge.
The current month is never generated: this month's numbers come only from the agent.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from .analytics import month_bounds, previous_month
from .storage import SAMPLE_TAG, Transaction, new_id


def build_sample_history(today: date, months: int = 3, seed: int = 2026) -> list[Transaction]:
    rng = random.Random(seed)
    rows: list[Transaction] = []

    def add(d: date, amount: float, t: str, cat: str, sub: str, desc: str) -> None:
        rows.append(Transaction(id=new_id(), date=d.isoformat(), amount=round(amount, 2), type=t, category=cat,
                                subcategory=sub, description=desc, currency="SAR", created_at=f"{d.isoformat()}T12:00:00",
                                source_text=SAMPLE_TAG, category_source="sample"))

    m = today.strftime("%Y-%m")
    for _ in range(months):
        m = previous_month(m)
        start, _end = month_bounds(m)
        add(start + timedelta(days=26), 8500, "Income", "Salary", "Regular", "Monthly salary")
        add(start + timedelta(days=1), 2800, "Expense", "Housing", "Rent", "Apartment rent")
        add(start + timedelta(days=9), rng.choice([310, 345, 290]), "Expense", "Housing", "Electricity & Water", "Electricity bill (SEC)")
        add(start + timedelta(days=11), 230, "Expense", "Housing", "Internet & Phone", "STC fiber + mobile")
        add(start + timedelta(days=14), 56, "Expense", "Entertainment", "Subscriptions", "Netflix + Shahid")
        for wk in range(4):
            d = start + timedelta(days=3 + wk * 7)
            add(d, rng.choice([135, 148, 162, 171, 155]), "Expense", "Food", "Groceries",
                rng.choice(["Panda groceries", "Tamimi Markets", "Othaim weekly shop"]))
            add(d + timedelta(days=2), rng.choice([60, 70, 75, 80]), "Expense", "Transportation", "Fuel", "Fuel - Aldrees")
            add(d + timedelta(days=4), rng.choice([38, 45, 62, 85]), "Expense", "Food", "Dining Out",
                rng.choice(["Albaik", "Shawarma dinner", "Lunch with colleagues"]))
            add(d + timedelta(days=5), rng.choice([18, 22, 24]), "Expense", "Food", "Coffee & Snacks", "Coffee")
        add(start + timedelta(days=19), rng.choice([90, 120, 145]), "Expense", "Healthcare", "Pharmacy", "Nahdi pharmacy")
        add(start + timedelta(days=21), rng.choice([180, 240, 320]), "Expense", "Shopping", "Clothes", "Clothes")
        add(start + timedelta(days=23), rng.choice([45, 60, 95]), "Expense", "Transportation", "Ride-hailing", "Careem rides")
    first_of_month = today.replace(day=1)
    return sorted((r for r in rows if date.fromisoformat(r.date) < first_of_month), key=lambda r: r.date)
