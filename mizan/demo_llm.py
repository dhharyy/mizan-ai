"""Demo Mode: a scripted stand-in for Gemini, so Mizan runs with NO API keys.

What is SIMULATED here: the language model. Instead of Gemini, simple rules read the user's
message, decide which tool to call (the same tool calls Gemini would make), and write the reply
from templates.

What stays REAL: everything after the decision - the agent loop, the guardrails in tools.py,
the local ledger writes, all totals/reports/anomaly checks, and the HTTPS calls to the public
exchange-rate API. The UI labels every Demo Mode reply as scripted.

It implements the same LLM adapter interface as GeminiLLM (agent.py).
"""

from __future__ import annotations

import re
import time
from typing import Any

from .agent import LLMReply, ToolCall
from .categories import EXPENSE, INCOME, keyword_category
from .textnorm import contains_arabic, extract_numbers, normalize_arabic

_CUR = [  # (pattern on normalised text, ISO code)
    (r"\busd\b|\$|dollars?|دولار", "USD"), (r"\beur\b|€|euros?|يورو", "EUR"), (r"\baed\b|dirhams?|درهم", "AED"),
    (r"\bgbp\b|£|pounds?|جنيه", "GBP"), (r"\bsar\b|riyals?|ريال|ر\.س", "SAR"),
]
_SPEND = r"\b(spent|spend|paid|pay|bought|buy|purchased)\b|صرفت|دفعت|اشتريت"
_INCOME = r"\b(received|got paid|earned|salary|income)\b|استلمت|راتب|دخل"
_AR = {"Food": "الطعام", "Groceries": "البقالة", "Transportation": "المواصلات", "Fuel": "الوقود",
       "Coffee & Snacks": "القهوة", "Dining Out": "المطاعم", "Salary": "الراتب", "Education": "التعليم"}


def _currencies(text: str) -> list[str]:
    t = normalize_arabic(text)
    found = []
    for pat, code in _CUR:
        for m in re.finditer(pat, t):
            found.append((m.start(), code))
    return [c for _, c in sorted(found)]


def _description(text: str) -> str:
    t = text.strip().rstrip(".!?؟")
    if contains_arabic(t):
        m = re.search(r"(?:على|في)\s+(.+?)(?:\s+(?:اليوم|امس|أمس|البارحة))?$", t)
        return m.group(1).strip() if m else t
    m = re.search(r"\b(?:on|for)\s+(?:an?\s+|the\s+|my\s+)?(.+?)(?:\s+(?:today|yesterday|this morning|tonight))?$", t, re.I)
    if not m:
        m = re.search(r"\b(?:bought|purchased)\s+(?:an?\s+|some\s+)?(.+?)(?:\s+(?:today|yesterday))?$", t, re.I)
    d = (m.group(1) if m else t).strip()
    d = re.sub(r"^\d[\d,.]*\s*(?:sar|usd|riyals?)?\s*", "", d, flags=re.I)
    return d[:1].upper() + d[1:]


def _money(x: float, cur: str = "SAR", ar: bool = False) -> str:
    return f"{x:,.2f} {'ريال' if ar and cur == 'SAR' else cur}"


def _ar(name: str) -> str:
    return _AR.get(name, name)


class DemoLLM:
    """Rule-based, clearly labelled replacement for the LLM (Demo Mode)."""

    model = "Demo Mode (scripted AI)"
    engine = "demo-ai"

    def __init__(self, think_seconds: float = 0.35):
        self.think_seconds = think_seconds

    # ---- adapter interface ------------------------------------------------------------
    def new_history(self) -> list[Any]:
        return []

    def add_user(self, history: list[Any], text: str) -> None:
        # The agent may prefix system notes in [...]; the demo only reads the user's words.
        clean = re.sub(r"^\[System notes[^\]]*\]\n", "", text)
        history.append({"role": "user", "text": clean})

    def add_tool_results(self, history: list[Any], results: list[tuple[ToolCall, dict[str, Any]]]) -> None:
        history.append({"role": "tool", "results": [(c.name, r) for c, r in results]})

    def generate(self, history: list[Any], system: str) -> LLMReply:
        time.sleep(self.think_seconds)
        m = re.search(r"Today is (\d{4}-\d{2}-\d{2})", system)
        self._today = m.group(1) if m else None
        last = history[-1]
        if last["role"] == "user":
            plan = self._plan(history, last["text"])
            history.append({"role": "model", "plan": plan})
            if plan.get("calls"):
                return LLMReply("", [ToolCall(n, a) for n, a in plan["calls"]])
            return LLMReply(plan["reply"], [])
        plan = next(h["plan"] for h in reversed(history) if h["role"] == "model")
        results = last["results"]
        follow = self._follow_up(plan, results)
        history.append({"role": "model", "plan": {**plan, "calls": follow}})
        if follow:
            return LLMReply("", [ToolCall(n, a) for n, a in follow])
        return LLMReply(self._reply(plan, history), [])

    # ---- decide -----------------------------------------------------------------------------
    def _plan(self, history: list[Any], text: str) -> dict[str, Any]:
        t = normalize_arabic(text)
        ar = contains_arabic(text)
        nums = extract_numbers(text)
        curs = _currencies(text)
        foreign = [c for c in curs if c != "SAR"]
        base = {"text": text, "ar": ar}

        # Answer to an earlier clarification question ("18")
        prev = next((h["plan"] for h in reversed(history[:-1]) if h["role"] == "model"), None)
        if prev and prev.get("intent") == "ask_amount" and nums and len(t.split()) <= 3:
            return {**base, "intent": "record", "desc": prev["desc"], "type": prev["type"],
                    "calls": [("record_transaction", {"type": prev["type"], "amount": nums[0], "description": prev["desc"],
                                                      **prev.get("cat", {})})]}

        if re.search(r"\b(delete|remove)\b|احذف|امسح", t):
            args: dict[str, Any] = {"limit": 5}
            if nums:
                args.update(min_amount=nums[0], max_amount=nums[0])
            if "today" in t or "اليوم" in t:
                args.update(start_date=self._today, end_date=self._today)
            kw = keyword_category(text, EXPENSE)
            if kw:
                args["category"] = kw[0]
            return {**base, "intent": "delete", "calls": [("query_transactions", args)]}
        if re.search(r"\breport\b|تقرير", t):
            return {**base, "intent": "report", "calls": [("generate_monthly_report", {})]}
        if re.search(r"unusual|anomal|غير عادي|غريب", t):
            return {**base, "intent": "unusual", "calls": [("detect_unusual_spending", {})]}
        if re.search(r"categor|فئ", t):
            return {**base, "intent": "by_category", "calls": [("get_spending_summary", {"period": "this_month"})]}
        if re.search(r"how much did i (spend|earn)|spend this month|spent this month|كم صرفت", t):
            return {**base, "intent": "summary", "calls": [("get_spending_summary", {"period": "this_month"})]}

        is_question = bool(re.search(r"how much is|convert|in (riyals?|sar|euros?|dollars?|usd|eur)\b|كم يساوي|حول", t)) or "?" in text
        if foreign and nums and not re.search(_SPEND, t) and is_question:
            src = curs[0]
            dst = curs[1] if len(curs) > 1 and curs[1] != src else ("SAR" if src != "SAR" else foreign[0])
            return {**base, "intent": "convert", "calls": [("convert_currency", {"amount": nums[0], "from_currency": src, "to_currency": dst})]}
        if foreign and nums and re.search(_SPEND, t):
            desc = _description(text)
            kw = keyword_category(text, EXPENSE)
            cat = {"category": kw[0], "subcategory": kw[1]} if kw else {}
            return {**base, "intent": "convert_record", "desc": desc, "cat": cat,
                    "calls": [("convert_currency", {"amount": nums[0], "from_currency": foreign[0], "to_currency": "SAR"})]}

        for kind, pattern in ((INCOME, _INCOME), (EXPENSE, _SPEND)):
            if re.search(pattern, t):
                desc = "Monthly salary" if kind == INCOME and re.search(r"salary|راتب", t) else _description(text)
                kw = keyword_category(text, kind)
                cat = {"category": kw[0], "subcategory": kw[1]} if kw else {}
                ttype = "income" if kind == INCOME else "expense"
                if not nums:
                    q = (f"كم دفعت على {desc}؟" if ar else f"How much did you spend on {desc.lower()}?") if ttype == "expense" else \
                        ("كم المبلغ الذي استلمته؟" if ar else "How much did you receive?")
                    return {**base, "intent": "ask_amount", "desc": desc, "type": ttype, "cat": cat, "reply": q}
                return {**base, "intent": "record", "desc": desc, "type": ttype,
                        "calls": [("record_transaction", {"type": ttype, "amount": nums[0], "description": desc, **cat})]}

        return {**base, "intent": "help", "reply": (
            "اكتب مثلاً: «صرفت 75 ريال على البنزين اليوم» أو «كم صرفت هذا الشهر؟»" if ar else
            "Try: “I spent 150 SAR on groceries today”, “How much is 250 USD in riyals?” or “Generate my monthly report.”")}

    def _follow_up(self, plan: dict[str, Any], results: list[tuple[str, dict[str, Any]]]) -> list[tuple[str, dict]]:
        name, res = results[-1]
        if plan["intent"] == "convert_record" and name == "convert_currency" and res.get("ok"):
            return [("record_transaction", {"type": "expense", "amount": res["converted"], "description": plan["desc"], **plan["cat"]})]
        if plan["intent"] == "delete" and name == "query_transactions" and res.get("ok") and res["total_matches"] == 1:
            return [("request_delete_transactions", {"transaction_ids": [res["transactions"][0]["id"]], "reason": "user request"})]
        return []

    # ---- write the reply --------------------------------------------------------------------
    def _reply(self, plan: dict[str, Any], history: list[Any]) -> str:
        ar = plan["ar"]
        # all tool results of this turn
        res: dict[str, dict[str, Any]] = {}
        for h in reversed(history):
            if h["role"] == "user":
                break
            if h["role"] == "tool":
                for n, r in h["results"]:
                    res.setdefault(n, r)
        failed = next((r for r in res.values() if not r.get("ok")), None)
        if failed:
            if failed.get("error") == "exchange_rates_unavailable":
                return "I couldn't get a live exchange rate right now, so nothing was converted or saved."
            return f"I couldn't complete that: {failed.get('message', failed.get('error'))}"

        intent = plan["intent"]
        if intent in ("record", "convert_record"):
            r = res["record_transaction"]
            tx = r["transaction"]
            if ar:
                line = f"تم تسجيل **{_money(tx['amount'], ar=True)}** ({tx['description']}) ضمن {_ar(tx['category'])} › {_ar(tx['subcategory'])}."
            elif tx["type"] == "Income":
                line = f"Recorded **{_money(tx['amount'])}** of income under {tx['category']} › {tx['subcategory']}."
            else:
                line = f"Saved **{_money(tx['amount'])}** for {plan['desc'].lower()} under {tx['category']} › {tx['subcategory']}."
            if intent == "convert_record":
                c = res["convert_currency"]
                line = (f"Converted {_money(c['amount'], c['from_currency'])} at the live rate of {c['rate']:.4f} → "
                        f"**{_money(c['converted'])}**, and saved it under {tx['category']} › {tx['subcategory']}.")
            if r.get("anomaly"):
                line += ("\n\nتنبيه: هذا المبلغ أعلى بكثير من المعتاد لهذه الفئة." if ar else f"\n\n**Heads-up:** {r['anomaly']['message']}")
            mtd = r["month_to_date"]
            line += (f"\n\nمصروفات هذا الشهر حتى الآن: {_money(mtd['total_expenses'], ar=True)}." if ar else
                     f"\n\nSpent so far this month: {_money(mtd['total_expenses'])}.")
            return line
        if intent == "convert":
            c = res["convert_currency"]
            return (f"**{_money(c['amount'], c['from_currency'])} = {_money(c['converted'], c['to_currency'])}**, "
                    f"using the live rate 1 {c['from_currency']} = {c['rate']:.4f} {c['to_currency']} "
                    f"(updated {c['rates_updated'].replace(' +0000', ' UTC')}).")
        if intent in ("summary", "by_category"):
            s = res["get_spending_summary"]
            if intent == "summary":
                top = ", ".join(f"{c['category']} {c['amount']:,.2f}" for c in s["expenses_by_category"][:3])
                return (f"So far in {s['period']} you spent **{_money(s['total_expenses'])}** and received "
                        f"**{_money(s['total_income'])}**. Biggest categories: {top}.")
            rows = "\n".join(f"- **{c['category']}**: {_money(c['amount'])} ({c['share_pct']:.0f}%)" for c in s["expenses_by_category"])
            return f"Your expenses by category for {s['period']}:\n{rows}"
        if intent == "report":
            r = res["generate_monthly_report"]
            n = len(r.get("anomalies", []))
            rate = f"{r['savings_rate_pct']:.0f}%" if r.get("savings_rate_pct") is not None else "n/a"
            return (f"Here's your report for **{r['label']}**: income {_money(r['total_income'])}, spending "
                    f"{_money(r['total_expenses'])}, savings rate {rate}. "
                    + (f"I found **{n} unusual item{'s' if n != 1 else ''}**." if n else "Nothing unusual so far.")
                    + " Open the full report for details.")
        if intent == "unusual":
            items = res["detect_unusual_spending"]["unusual_items"]
            return "Nothing unusual this month." if not items else "Unusual spending:\n" + "\n".join(f"- {a['message']}" for a in items)
        if intent == "delete":
            q = res.get("query_transactions", {})
            if "request_delete_transactions" in res:
                t = res["request_delete_transactions"]["items"][0]
                return (f"I found **{t['id']}**: {t['description']}, {_money(t['amount'])} on {t['date']}. "
                        "Nothing is deleted yet. Press **Confirm** to delete it, or **Keep**.")
            if not q.get("total_matches"):
                return "I couldn't find a matching transaction, so nothing was deleted."
            return "Several transactions match. Which one should I delete? " + ", ".join(t["id"] for t in q["transactions"])
        return "Done."
