"""Transaction taxonomy and the bilingual auto-categoriser.

The taxonomy extends the original project's config/constants.py (Food, Transportation,
Housing, Entertainment, Shopping, Healthcare, Gift, Other / Salary, Investment, Other)
with categories that matter for a Saudi user: Education, Charity & Zakat, Travel, Freelance.

Categorisation is hybrid:
1. Gemini proposes a category; it is accepted only if it exists in this taxonomy.
2. Otherwise a deterministic English/Arabic keyword classifier decides.
3. Otherwise the transaction goes to "Other".
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .textnorm import normalize_arabic

# Sheet values for the transaction type column (unchanged from the original project).
INCOME, EXPENSE, TO_RECEIVE, TO_PAY = "Income", "Expense", "To Receive", "To Pay"
TRANSACTION_TYPES = [INCOME, EXPENSE, TO_RECEIVE, TO_PAY]

TYPE_ALIASES = {
    "income": INCOME, "expense": EXPENSE, "to_receive": TO_RECEIVE, "to receive": TO_RECEIVE,
    "to_pay": TO_PAY, "to pay": TO_PAY,
}

CATEGORIES: dict[str, dict[str, list[str]]] = {
    EXPENSE: {
        "Food": ["Groceries", "Dining Out", "Coffee & Snacks"],
        "Transportation": ["Fuel", "Ride-hailing", "Public Transit", "Car Maintenance", "Parking"],
        "Housing": ["Rent", "Electricity & Water", "Internet & Phone", "Maintenance"],
        "Entertainment": ["Movies", "Games", "Events", "Subscriptions"],
        "Shopping": ["Clothes", "Electronics", "Home Items"],
        "Healthcare": ["Medical", "Pharmacy", "Insurance"],
        "Education": ["Tuition", "Books", "Courses"],
        "Charity & Zakat": ["Zakat", "Sadaqah", "Donation"],
        "Travel": ["Flights", "Hotels", "Other"],
        "Gift": ["Birthday", "Wedding", "Holiday", "Other"],
        "Other": ["Miscellaneous", "Unspecified"],
    },
    INCOME: {
        "Salary": ["Regular", "Bonus", "Overtime"],
        "Investment": ["Dividends", "Interest", "Capital Gains"],
        "Freelance": ["Projects", "Consulting"],
        "Other": ["Gifts", "Refunds", "Pending Received", "Miscellaneous"],
    },
    TO_RECEIVE: {"Pending Income": ["Salary", "Investment", "Loan Repayment", "Other"]},
    TO_PAY: {
        "Bills": ["Utilities", "Rent", "Other"],
        "Debt": ["Credit Card", "Loan", "Other"],
    },
}

# Common synonyms Gemini (or users) may use for a category.
_CATEGORY_ALIASES = {
    "food & dining": "Food", "dining": "Food", "groceries": "Food", "restaurants": "Food",
    "transport": "Transportation", "fuel": "Transportation", "car": "Transportation",
    "bills": "Housing", "bills & utilities": "Housing", "utilities": "Housing", "rent": "Housing",
    "health": "Healthcare", "health & wellness": "Healthcare", "medical": "Healthcare",
    "charity": "Charity & Zakat", "zakat": "Charity & Zakat", "donation": "Charity & Zakat",
    "gifts": "Gift", "subscriptions": "Entertainment", "other expenses": "Other",
    "other income": "Other", "investments": "Investment", "business": "Freelance",
}


@dataclass(frozen=True)
class Categorisation:
    category: str
    subcategory: str
    source: str  # "gemini" | "keywords" | "default"


# (pattern list, type, category, subcategory). Order matters: more specific first.
_RULES: list[tuple[list[str], str, str, str]] = [
    (["salary", "payroll", "راتب", "الراتب", "معاش"], INCOME, "Salary", "Regular"),
    (["bonus", "مكافاه", "بونص"], INCOME, "Salary", "Bonus"),
    (["overtime", "اضافي"], INCOME, "Salary", "Overtime"),
    (["dividend", "ارباح", "توزيعات"], INCOME, "Investment", "Dividends"),
    (["interest", "فوائد"], INCOME, "Investment", "Interest"),
    (["freelance", "client", "project", "consulting", "عميل", "مشروع", "استشاره", "عمل حر"], INCOME, "Freelance", "Projects"),
    (["refund", "استرداد", "استرجاع"], INCOME, "Other", "Refunds"),
    (["groceries", "grocery", "supermarket", "hypermarket", "panda", "tamimi", "othaim", "danube", "lulu",
      "بقاله", "سوبرماركت", "مقاضي", "خضار", "تموينات", "هايبر"], EXPENSE, "Food", "Groceries"),
    (["coffee", "cafe", "starbucks", "قهوه", "كوفي", "كافيه", "مقهى"], EXPENSE, "Food", "Coffee & Snacks"),
    (["restaurant", "dinner", "lunch", "breakfast", "pizza", "burger", "shawarma", "albaik", "takeaway",
      "مطعم", "عشاء", "غداء", "فطور", "شاورما", "البيك", "برجر"], EXPENSE, "Food", "Dining Out"),
    (["fuel", "petrol", "gasoline", "gas station", "بنزين", "وقود", "محطه"], EXPENSE, "Transportation", "Fuel"),
    (["uber", "careem", "taxi", "jeeny", "bolt", "اوبر", "كريم", "تاكسي", "جيني"], EXPENSE, "Transportation", "Ride-hailing"),
    (["metro", "bus", "train", "مترو", "باص", "قطار", "حافله"], EXPENSE, "Transportation", "Public Transit"),
    (["parking", "مواقف"], EXPENSE, "Transportation", "Parking"),
    (["car service", "oil change", "tyre", "tire", "mechanic", "صيانه السياره", "تغيير زيت", "كفرات", "ورشه"],
     EXPENSE, "Transportation", "Car Maintenance"),
    (["rent", "ايجار", "اجار"], EXPENSE, "Housing", "Rent"),
    (["electricity", "water bill", "كهرباء", "فاتوره الماء", "فاتوره المياه"], EXPENSE, "Housing", "Electricity & Water"),
    (["internet", "phone bill", "mobile bill", "stc", "mobily", "zain", "انترنت", "فاتوره الجوال", "باقه"],
     EXPENSE, "Housing", "Internet & Phone"),
    (["netflix", "spotify", "shahid", "osn", "subscription", "اشتراك", "شاهد"], EXPENSE, "Entertainment", "Subscriptions"),
    (["cinema", "movie", "سينما", "فيلم"], EXPENSE, "Entertainment", "Movies"),
    (["game", "playstation", "xbox", "steam", "لعبه", "العاب"], EXPENSE, "Entertainment", "Games"),
    (["concert", "event", "boulevard", "حفله", "فعاليه", "بوليفارد"], EXPENSE, "Entertainment", "Events"),
    (["pharmacy", "medicine", "nahdi", "dawaa", "صيدليه", "دواء", "النهدي"], EXPENSE, "Healthcare", "Pharmacy"),
    (["doctor", "hospital", "clinic", "dentist", "دكتور", "مستشفى", "عياده", "اسنان"], EXPENSE, "Healthcare", "Medical"),
    (["insurance", "تامين"], EXPENSE, "Healthcare", "Insurance"),
    (["tuition", "university fee", "school fee", "رسوم", "جامعه", "مدرسه"], EXPENSE, "Education", "Tuition"),
    (["book", "jarir", "كتاب", "كتب", "جرير"], EXPENSE, "Education", "Books"),
    (["course", "udemy", "coursera", "دوره", "كورس"], EXPENSE, "Education", "Courses"),
    (["zakat", "زكاه"], EXPENSE, "Charity & Zakat", "Zakat"),
    (["sadaqah", "charity", "donat", "صدقه", "تبرع"], EXPENSE, "Charity & Zakat", "Sadaqah"),
    (["flight", "airline", "saudia", "flynas", "flyadeal", "طيران", "رحله", "تذكره"], EXPENSE, "Travel", "Flights"),
    (["hotel", "airbnb", "booking.com", "فندق", "شاليه"], EXPENSE, "Travel", "Hotels"),
    (["clothes", "shirt", "shoes", "abaya", "thobe", "ملابس", "احذيه", "عبايه", "ثوب", "شماغ"], EXPENSE, "Shopping", "Clothes"),
    (["laptop", "iphone", "headphones", "electronics", "extra", "لابتوب", "جوال جديد", "سماعه", "الكترونيات"],
     EXPENSE, "Shopping", "Electronics"),
    (["furniture", "ikea", "home items", "اثاث", "ايكيا", "ادوات منزليه"], EXPENSE, "Shopping", "Home Items"),
    (["credit card", "بطاقه ائتمان", "البطاقه"], TO_PAY, "Debt", "Credit Card"),
    (["loan", "installment", "قرض", "قسط", "سلفه", "دين"], TO_PAY, "Debt", "Loan"),
    (["rent", "ايجار", "اجار"], TO_PAY, "Bills", "Rent"),
    (["electricity", "water", "internet", "phone bill", "كهرباء", "ماء", "انترنت", "فاتوره"], TO_PAY, "Bills", "Utilities"),
    (["salary", "راتب"], TO_RECEIVE, "Pending Income", "Salary"),
    (["lent", "loan", "owes me", "سلفته", "دين", "قرض"], TO_RECEIVE, "Pending Income", "Loan Repayment"),
    (["gift", "present", "هديه", "هدايا"], EXPENSE, "Gift", "Other"),
    (["wedding", "زواج", "عرس"], EXPENSE, "Gift", "Wedding"),
]

_COMPILED = [
    ([re.compile(r"\b" + re.escape(k) + r"\b") if k.isascii() else re.compile(re.escape(k)) for k in keys], t, c, s)
    for keys, t, c, s in _RULES
]


def normalize_type(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip()
    if v in TRANSACTION_TYPES:
        return v
    return TYPE_ALIASES.get(v.lower())


def keyword_category(text: str, trans_type: str) -> tuple[str, str] | None:
    t = normalize_arabic(text)
    for patterns, rule_type, cat, sub in _COMPILED:
        if rule_type == trans_type and any(p.search(t) for p in patterns):
            return cat, sub
    return None


def validate_category(trans_type: str, category: str | None, subcategory: str | None) -> tuple[str, str] | None:
    """Map a proposed (category, subcategory) onto the taxonomy, or None if it doesn't fit."""
    if not category or trans_type not in CATEGORIES:
        return None
    cats = CATEGORIES[trans_type]
    lookup = {c.lower(): c for c in cats}
    key = category.strip().lower()
    cat = lookup.get(key) or lookup.get(_CATEGORY_ALIASES.get(key, "").lower())
    if not cat:
        return None
    subs = cats[cat]
    sub_lookup = {s.lower(): s for s in subs}
    sub = sub_lookup.get((subcategory or "").strip().lower())
    if not sub:
        # A category alias such as "Groceries" also tells us the subcategory.
        sub = sub_lookup.get(key)
    if not sub:
        sub = subs[-1] if cat == "Other" else subs[0]
    return cat, sub


def categorise(trans_type: str, text: str, proposed_category: str | None = None,
               proposed_subcategory: str | None = None) -> Categorisation:
    valid = validate_category(trans_type, proposed_category, proposed_subcategory)
    if valid:
        cat, sub = valid
        known_subs = {x.lower() for x in CATEGORIES[trans_type][cat]}
        if (proposed_subcategory or "").strip().lower() not in known_subs:
            # Gemini chose a valid category but no valid subcategory: let keywords refine it.
            kw = keyword_category(text, trans_type)
            if kw and kw[0] == cat:
                sub = kw[1]
        return Categorisation(cat, sub, "gemini")
    kw = keyword_category(text, trans_type)
    if kw:
        return Categorisation(kw[0], kw[1], "keywords")
    cats = CATEGORIES[trans_type]
    default_cat = "Other" if "Other" in cats else next(iter(cats))
    return Categorisation(default_cat, cats[default_cat][-1], "default")


def taxonomy_for_prompt() -> str:
    lines = []
    for t, cats in CATEGORIES.items():
        lines.append(f"- {t}: " + "; ".join(f"{c} ({', '.join(s)})" for c, s in cats.items()))
    return "\n".join(lines)
