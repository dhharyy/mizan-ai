"""Bilingual (English / Arabic) text helpers.

* Arabic-Indic digits (٠-٩, ۰-۹) and separators are normalised to ASCII.
* Numbers such as "8,500", "١٥٠", "1.5k" are extracted so the agent can verify that an
  amount really came from the user (anti-hallucination guard).
* Relative dates ("today", "yesterday", "اليوم", "أمس") are resolved. This extends the
  original project's parse_date_from_text() with Arabic phrases.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta

from dateutil import parser as date_parser

_DIGIT_MAP = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
_DIGIT_MAP.update({ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")})
_DIGIT_MAP[ord("٫")] = "."  # Arabic decimal separator
_DIGIT_MAP[ord("٬")] = ","  # Arabic thousands separator
_DIGIT_MAP[ord("،")] = ","  # Arabic comma

_ARABIC_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")


def normalize_digits(text: str) -> str:
    return text.translate(_DIGIT_MAP)


def normalize_arabic(text: str) -> str:
    """Lower-case, strip Arabic diacritics/tatweel and unify common letter variants."""
    text = unicodedata.normalize("NFKC", normalize_digits(text)).lower()
    text = _ARABIC_DIACRITICS.sub("", text)
    return (
        text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
        .replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    )


def contains_arabic(text: str) -> bool:
    return any("؀" <= ch <= "ۿ" for ch in text)


_NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*([kK]|ألف|الف)?")


def extract_numbers(text: str) -> list[float]:
    """Return every number written in the text (Arabic or Latin digits)."""
    out: list[float] = []
    for whole, frac, mult in _NUMBER.findall(normalize_digits(text)):
        value = float(whole.replace(",", "") + (f".{frac}" if frac else ""))
        if mult:
            value *= 1000
        out.append(value)
    return out


def amount_mentioned(amount: float, texts: list[str]) -> bool:
    """True if `amount` appears as a number in any of the given user messages."""
    for t in texts:
        for n in extract_numbers(t):
            if abs(n - amount) < 0.005:
                return True
    return False


_RELATIVE = [
    # longest phrases first
    (("day before yesterday", "اول امس", "قبل امس"), -2),
    (("yesterday", "امس", "البارحه"), -1),
    (("tomorrow", "بكره", "بكرا", "غدا"), 1),
    (("today", "اليوم", "tonight", "this morning", "الليله"), 0),
]


def parse_relative_date(text: str, today: date) -> date | None:
    """Resolve a date mentioned in free text, or None if no date is mentioned."""
    t = normalize_arabic(text)
    for phrases, offset in _RELATIVE:
        if any(p in t for p in phrases):
            return today + timedelta(days=offset)

    m = re.search(r"(last|past) (\d+) (day|week|month)s?", t)
    if m:
        n, unit = int(m.group(2)), m.group(3)
        days = n * {"day": 1, "week": 7, "month": 30}[unit]
        return today - timedelta(days=days)

    m = re.search(r"\d{4}-\d{1,2}-\d{1,2}", t)
    if m:
        y, mo, d = (int(x) for x in m.group().split("-"))
        try:
            return date(y, mo, d)
        except ValueError:
            return None
    m = re.search(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", t)
    if m:
        try:  # Saudi/UK convention: day first
            return date_parser.parse(m.group(), dayfirst=True).date()
        except (ValueError, OverflowError):
            return None
    return None


def parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(normalize_digits(value.strip())[:10])
    except ValueError:
        return None
