from datetime import date, timedelta

import pytest

from mizan.categories import EXPENSE, INCOME, TO_PAY, categorise, keyword_category, validate_category
from mizan.textnorm import amount_mentioned, extract_numbers, normalize_digits, parse_relative_date

T = date(2026, 12, 1)


@pytest.mark.parametrize("text,expected", [
    ("I spent 150 SAR on groceries today.", [150]),
    ("I received my salary of 8,500 SAR.", [8500]),
    ("صرفت 75 ريال على البنزين اليوم.", [75]),
    ("صرفت ٧٥ ريال على البنزين", [75]),
    ("paid 12.50 for coffee", [12.5]),
    ("bonus of 1.5k", [1500]),
    ("no numbers here", []),
])
def test_extract_numbers(text, expected):
    assert extract_numbers(text) == expected


def test_arabic_digits_and_separators():
    assert normalize_digits("١٢٣٫٥") == "123.5"
    assert amount_mentioned(8500, ["salary ٨٬٥٠٠ ريال"])
    assert not amount_mentioned(50, ["I bought groceries"])


@pytest.mark.parametrize("text,delta", [
    ("I spent 150 SAR on groceries today.", 0),
    ("صرفت 75 ريال على البنزين اليوم.", 0),
    ("paid 40 for lunch yesterday", -1),
    ("دفعت 30 ريال أمس", -1),
    ("day before yesterday I paid 20", -2),
])
def test_relative_dates(text, delta):
    assert parse_relative_date(text, T) == T + timedelta(days=delta)


def test_explicit_dates_and_none():
    assert parse_relative_date("on 2026-11-20 I paid", T) == date(2026, 11, 20)
    assert parse_relative_date("on 20/11/2026 I paid", T) == date(2026, 11, 20)
    assert parse_relative_date("I bought a book", T) is None


@pytest.mark.parametrize("text,ttype,expected", [
    ("groceries at Panda", EXPENSE, ("Food", "Groceries")),
    ("صرفت 75 ريال على البنزين اليوم", EXPENSE, ("Transportation", "Fuel")),
    ("مطعم البيك", EXPENSE, ("Food", "Dining Out")),
    ("monthly salary", INCOME, ("Salary", "Regular")),
    ("استلمت الراتب", INCOME, ("Salary", "Regular")),
    ("Netflix subscription", EXPENSE, ("Entertainment", "Subscriptions")),
    ("زكاة المال", EXPENSE, ("Charity & Zakat", "Zakat")),
])
def test_keyword_categoriser(text, ttype, expected):
    assert keyword_category(text, ttype) == expected


def test_categorise_prefers_valid_gemini_category_and_validates():
    c = categorise(EXPENSE, "Groceries", "Food", None)
    assert (c.category, c.subcategory, c.source) == ("Food", "Groceries", "gemini")
    # alias used by the ORIGINAL project's README is mapped onto the taxonomy
    assert validate_category(EXPENSE, "Food & Dining", None)[0] == "Food"
    # invented category is rejected -> keyword fallback
    c = categorise(EXPENSE, "fuel for the car", "Spaceships", None)
    assert (c.category, c.source) == ("Transportation", "keywords")
    # nothing matches -> Other
    c = categorise(EXPENSE, "random thing", None, None)
    assert (c.category, c.subcategory, c.source) == ("Other", "Unspecified", "default")
    assert categorise(TO_PAY, "credit card", "Debt", "Credit Card").category == "Debt"
