"""Agent tools: JSON-schema declarations for Gemini + the Python code that executes them.

Each tool validates its input (guardrails) before touching the ledger, and returns a plain
dict that is sent back to Gemini as the function response. Every result has "ok": true/false.
"""

from __future__ import annotations

import math
import re
import secrets
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable

from . import analytics
from .categories import EXPENSE, INCOME, TO_PAY, TO_RECEIVE, categorise, normalize_type, validate_category
from .fx import ExchangeRateClient, FxError
from .storage import PendingItem, StorageError, Transaction, TransactionStore, new_id
from .textnorm import amount_mentioned, normalize_arabic, parse_iso_date, parse_relative_date

MAX_AMOUNT = 1_000_000.0
_FOREIGN_CURRENCY = re.compile(r"\$|€|£|\busd\b|\beur\b|\bgbp\b|\baed\b|dollar|euro|pound|dirham|دولار|يورو|درهم|جنيه")
_SAR_ALIASES = {"sar", "sr", "riyal", "riyals", "rial", "ريال", "ريالات", "ر.س", "رس", "saudi riyal"}

# --------------------------------------------------------------------------------------------
# Declarations (OpenAPI-style JSON schema understood by Gemini function calling)
# --------------------------------------------------------------------------------------------
TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "name": "convert_currency",
        "description": "Convert an amount between currencies using LIVE exchange rates from an external API (open.er-api.com). Use for any amount in a currency other than SAR, or when the user asks for a conversion.",
        "parameters": {
            "type": "object",
            "properties": {
                "amount": {"type": "number", "description": "Amount exactly as the user stated it."},
                "from_currency": {"type": "string", "description": "ISO 4217 code, e.g. USD, EUR, AED, GBP, SAR."},
                "to_currency": {"type": "string", "description": "ISO 4217 code (default SAR)."},
            },
            "required": ["amount", "from_currency"],
        },
    },
    {
        "name": "record_transaction",
        "description": "Save one income, expense, or pending (to_pay / to_receive) transaction to the user's ledger. Amounts are in SAR; if the user paid in another currency, call convert_currency first and record the converted SAR amount.",
        "parameters": {
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": ["expense", "income", "to_pay", "to_receive"],
                         "description": "expense = money spent, income = money received, to_pay = owed by the user, to_receive = owed to the user"},
                "amount": {"type": "number", "description": "Positive amount exactly as stated by the user."},
                "description": {"type": "string", "description": "Short description, e.g. 'Groceries at Panda' or 'Monthly salary'."},
                "category": {"type": "string", "description": "Category from the taxonomy."},
                "subcategory": {"type": "string", "description": "Subcategory from the taxonomy."},
                "date": {"type": "string", "description": "Transaction date YYYY-MM-DD. Omit if the user did not say (defaults to today)."},
                "due_date": {"type": "string", "description": "YYYY-MM-DD, only for to_pay / to_receive."},
                "currency": {"type": "string", "description": "Currency of the amount being recorded. Must be SAR (convert first if needed)."},
            },
            "required": ["type", "amount", "description"],
        },
    },
    {
        "name": "get_spending_summary",
        "description": "Totals of income, expenses, net and spending by category for a period, computed from the ledger.",
        "parameters": {
            "type": "object",
            "properties": {
                "period": {"type": "string", "enum": ["this_month", "last_month", "this_week", "last_7_days", "this_year", "all", "custom"]},
                "start_date": {"type": "string", "description": "YYYY-MM-DD, only for custom"},
                "end_date": {"type": "string", "description": "YYYY-MM-DD, only for custom"},
            },
            "required": ["period"],
        },
    },
    {
        "name": "query_transactions",
        "description": "List transactions from the ledger, newest first, with optional filters. Returns transaction IDs.",
        "parameters": {
            "type": "object",
            "properties": {
                "start_date": {"type": "string", "description": "YYYY-MM-DD"},
                "end_date": {"type": "string", "description": "YYYY-MM-DD"},
                "type": {"type": "string", "enum": ["expense", "income"]},
                "category": {"type": "string"},
                "search": {"type": "string", "description": "Text to look for in the description."},
                "min_amount": {"type": "number"},
                "max_amount": {"type": "number"},
                "limit": {"type": "integer", "description": "Max rows (default 10, max 50)."},
            },
        },
    },
    {
        "name": "generate_monthly_report",
        "description": "Full monthly financial report: totals, categories, top expenses, comparison with previous month, unusual spending.",
        "parameters": {
            "type": "object",
            "properties": {"month": {"type": "string", "description": "YYYY-MM (default: current month)"}},
        },
    },
    {
        "name": "detect_unusual_spending",
        "description": "Find unusually high expenses or categories in a month compared with the user's own history.",
        "parameters": {
            "type": "object",
            "properties": {"month": {"type": "string", "description": "YYYY-MM (default: current month)"}},
        },
    },
    {
        "name": "update_transaction",
        "description": "Correct fields of an existing transaction in the ledger. Use an ID from query_transactions.",
        "parameters": {
            "type": "object",
            "properties": {
                "transaction_id": {"type": "string"},
                "amount": {"type": "number"},
                "category": {"type": "string"},
                "subcategory": {"type": "string"},
                "description": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
            },
            "required": ["transaction_id"],
        },
    },
    {
        "name": "request_delete_transactions",
        "description": "Ask the user to confirm deleting transactions. Does NOT delete anything by itself.",
        "parameters": {
            "type": "object",
            "properties": {
                "transaction_ids": {"type": "array", "items": {"type": "string"}},
                "reason": {"type": "string"},
            },
            "required": ["transaction_ids"],
        },
    },
    {
        "name": "list_pending",
        "description": "List money the user owes (To Pay) or is owed (To Receive).",
        "parameters": {
            "type": "object",
            "properties": {"include_settled": {"type": "boolean"}},
        },
    },
    {
        "name": "settle_pending",
        "description": "Mark a pending item as received/paid and record the matching income/expense.",
        "parameters": {
            "type": "object",
            "properties": {"pending_id": {"type": "string"}},
            "required": ["pending_id"],
        },
    },
]


@dataclass
class PendingAction:
    token: str
    action: str  # "delete"
    items: list[dict[str, Any]]


@dataclass
class ToolContext:
    store: TransactionStore
    today: date
    now_iso: str
    currency: str
    recent_user_messages: list[str]
    events: list[dict[str, Any]] = field(default_factory=list)
    pending_actions: dict[str, PendingAction] = field(default_factory=dict)
    fx: ExchangeRateClient | None = None
    conversions: list[dict[str, Any]] = field(default_factory=list)  # successful convert_currency results this turn
    _idempotency: dict[str, dict[str, Any]] = field(default_factory=dict)


def _fail(code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"ok": False, "error": code, "message": message, **extra}


def _num(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _month_arg(ctx: ToolContext, month: str | None) -> str:
    if month and len(month) >= 7 and month[4] == "-":
        return month[:7]
    return ctx.today.strftime("%Y-%m")


# --------------------------------------------------------------------------------------------
# Implementations
# --------------------------------------------------------------------------------------------
def record_transaction(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    t = normalize_type(args.get("type"))
    if not t:
        return _fail("invalid_type", "Type must be expense, income, to_pay or to_receive. Ask the user whether money came in or went out.")
    amount = _num(args.get("amount"))
    if amount is None or amount <= 0:
        return _fail("invalid_amount", "The amount must be a positive number. Ask the user for the amount.")
    if amount > MAX_AMOUNT:
        return _fail("amount_out_of_range", f"Amounts above {MAX_AMOUNT:,.0f} SAR are rejected as likely typos. Ask the user to confirm the amount.")
    converted = next((c for c in ctx.conversions
                      if c["to_currency"] == ctx.currency and abs(c["converted"] - amount) < 0.01), None)
    if not converted and not amount_mentioned(amount, ctx.recent_user_messages):
        return _fail("amount_not_stated", "The user did not state this amount in digits. Ask the user how much it was. Do not guess.")
    currency = (args.get("currency") or ctx.currency).strip()
    latest = ctx.recent_user_messages[-1] if ctx.recent_user_messages else ""
    foreign = _FOREIGN_CURRENCY.search(normalize_arabic(latest))
    if (normalize_arabic(currency) not in _SAR_ALIASES and currency.upper() != ctx.currency) or (
            foreign and not converted and not any(a in normalize_arabic(latest) for a in ("sar", "riyal", "ريال"))):
        return _fail("needs_conversion", f"The ledger is in {ctx.currency}. Call convert_currency first, "
                                         f"then record the converted {ctx.currency} amount.")
    description = (args.get("description") or "").strip()[:200]
    if not description:
        return _fail("missing_description", "Ask the user what the transaction was for.")
    if converted and converted["from_currency"] not in description:
        description = f"{description} ({converted['amount']:,.2f} {converted['from_currency']} @ {converted['rate']:.4f})"[:200]

    tx_date = parse_iso_date(args.get("date")) or parse_relative_date(latest, ctx.today) or ctx.today
    if t in (INCOME, EXPENSE) and tx_date > ctx.today:
        return _fail("future_date", f"{tx_date.isoformat()} is in the future. Record it as to_pay/to_receive or ask for the correct date.")
    if tx_date < ctx.today - timedelta(days=3650):
        return _fail("invalid_date", "That date is more than 10 years ago. Ask the user to confirm the date.")

    # Idempotency: the same call twice in one turn writes only once.
    key = f"{t}|{amount}|{description.lower()}|{tx_date}"
    if key in ctx._idempotency:
        return {**ctx._idempotency[key], "note": "Already recorded in this turn; not written twice."}

    cat = categorise(t, f"{description} {latest}", args.get("category"), args.get("subcategory"))

    if t in (TO_PAY, TO_RECEIVE):
        due = parse_iso_date(args.get("due_date")) or (ctx.today + timedelta(days=7))
        item = PendingItem(id=new_id(), date=tx_date.isoformat(), amount=round(amount, 2), type=t, category=cat.category,
                           description=description, due_date=due.isoformat(), currency=ctx.currency,
                           created_at=ctx.now_iso, source_text=latest[:500])
        try:
            rng = ctx.store.append_pending(item)
        except StorageError as e:
            ctx.events.append({"type": "error", **e.to_dict()})
            return {"ok": False, **e.to_dict(), "saved": False}
        result = {"ok": True, "saved_to": rng, "pending": item.public()}
        ctx.events.append({"type": "pending_saved", "item": item.public(), "saved_to": rng})
        ctx._idempotency[key] = result
        return result

    try:
        history = ctx.store.list_transactions()
    except StorageError as e:
        ctx.events.append({"type": "error", **e.to_dict()})
        return {"ok": False, **e.to_dict(), "saved": False}

    tx = Transaction(id=new_id(), date=tx_date.isoformat(), amount=round(amount, 2), type=t, category=cat.category,
                     subcategory=cat.subcategory, description=description, currency=ctx.currency,
                     created_at=ctx.now_iso, source_text=latest[:500], category_source=cat.source)
    try:
        rng = ctx.store.append_transaction(tx)
    except StorageError as e:
        ctx.events.append({"type": "error", **e.to_dict()})
        return {"ok": False, **e.to_dict(), "saved": False}

    anomaly = analytics.check_transaction(tx, history)
    month = tx_date.strftime("%Y-%m")
    s, e_ = analytics.month_bounds(month)
    month_summary = analytics.summarise(analytics.in_range(history + [tx], s, e_))
    result: dict[str, Any] = {
        "ok": True, "saved_to": rng, "transaction": tx.public(), "category_source": cat.source,
        "month_to_date": {"month": month, "total_income": month_summary["total_income"],
                          "total_expenses": month_summary["total_expenses"], "net": month_summary["net"]},
    }
    if anomaly:
        result["anomaly"] = anomaly.to_dict()
    ctx.events.append({"type": "transaction_saved", "transaction": tx.public(), "saved_to": rng,
                       "anomaly": result.get("anomaly"), "month_to_date": result["month_to_date"]})
    ctx._idempotency[key] = result
    return result


def _read(ctx: ToolContext) -> list[Transaction] | dict[str, Any]:
    try:
        return ctx.store.list_transactions()
    except StorageError as e:
        ctx.events.append({"type": "error", **e.to_dict()})
        return {"ok": False, **e.to_dict()}


def get_spending_summary(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    try:
        start, end, label = analytics.period_bounds(args.get("period", "this_month"), ctx.today,
                                                    args.get("start_date"), args.get("end_date"))
    except ValueError as e:
        return _fail("invalid_period", str(e))
    txs = _read(ctx)
    if isinstance(txs, dict):
        return txs
    summary = analytics.summarise(analytics.in_range(txs, start, end))
    result = {"ok": True, "period": label, "start_date": start.isoformat(),
              "end_date": min(end, ctx.today).isoformat(), "currency": ctx.currency, **summary}
    ctx.events.append({"type": "summary", "data": result})
    return result


def query_transactions(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    txs = _read(ctx)
    if isinstance(txs, dict):
        return txs
    start = parse_iso_date(args.get("start_date")) or date(1970, 1, 1)
    end = parse_iso_date(args.get("end_date")) or date(2999, 12, 31)
    rows = analytics.in_range(txs, start, end)
    if t := normalize_type(args.get("type")):
        rows = [r for r in rows if r.type == t]
    if args.get("category"):
        c = str(args["category"]).lower()
        rows = [r for r in rows if r.category.lower() == c or r.subcategory.lower() == c]
    if args.get("search"):
        q = normalize_arabic(str(args["search"]))
        rows = [r for r in rows if q in normalize_arabic(r.description) or q in normalize_arabic(r.source_text)
                or q in r.category.lower() or q in r.subcategory.lower()]
    if (mn := _num(args.get("min_amount"))) is not None:
        rows = [r for r in rows if r.amount >= mn]
    if (mx := _num(args.get("max_amount"))) is not None:
        rows = [r for r in rows if r.amount <= mx]
    rows.sort(key=lambda r: (r.date, r.created_at), reverse=True)
    limit = max(1, min(int(_num(args.get("limit")) or 10), 50))
    items = [r.public() for r in rows[:limit]]
    ctx.events.append({"type": "transactions", "items": items, "total_matches": len(rows)})
    return {"ok": True, "total_matches": len(rows), "returned": len(items), "transactions": items}


def generate_monthly_report(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    txs = _read(ctx)
    if isinstance(txs, dict):
        return txs
    report = analytics.monthly_report(txs, _month_arg(ctx, args.get("month")))
    ctx.events.append({"type": "report", "data": report})
    slim = {k: v for k, v in report.items() if k != "daily_spending"}
    return {"ok": True, "currency": ctx.currency, **slim}


def detect_unusual_spending(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    txs = _read(ctx)
    if isinstance(txs, dict):
        return txs
    month = _month_arg(ctx, args.get("month"))
    found = analytics.detect_anomalies(txs, month)
    ctx.events.append({"type": "anomalies", "month": month, "items": found})
    return {"ok": True, "month": month, "unusual_items": found, "count": len(found),
            "method": "Expense >= 2.5x category median (120 days) or category month >= 1.5x its recent monthly average."}


def update_transaction(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    tx_id = str(args.get("transaction_id", "")).strip().upper()
    txs = _read(ctx)
    if isinstance(txs, dict):
        return txs
    current = next((t for t in txs if t.id == tx_id), None)
    if not current:
        return _fail("not_found", f"No transaction with ID {tx_id}. Use query_transactions to find the right ID.")
    changes: dict[str, Any] = {}
    if "amount" in args:
        amt = _num(args["amount"])
        if amt is None or amt <= 0 or amt > MAX_AMOUNT:
            return _fail("invalid_amount", "The new amount must be a positive number.")
        if not amount_mentioned(amt, ctx.recent_user_messages):
            return _fail("amount_not_stated", "Ask the user for the corrected amount.")
        changes["amount"] = round(amt, 2)
    if args.get("date"):
        d = parse_iso_date(args["date"])
        if not d or d > ctx.today:
            return _fail("invalid_date", "Date must be YYYY-MM-DD and not in the future.")
        changes["date"] = d.isoformat()
    if args.get("description"):
        changes["description"] = str(args["description"]).strip()[:200]
    if args.get("category") or args.get("subcategory"):
        valid = validate_category(current.type, args.get("category") or current.category, args.get("subcategory"))
        if not valid:
            return _fail("invalid_category", f"'{args.get('category')}' is not a valid {current.type} category.")
        changes["category"], changes["subcategory"] = valid
        changes["category_source"] = "user"
    if not changes:
        return _fail("nothing_to_update", "No valid fields to change were given.")
    before = current.public()
    try:
        updated = ctx.store.update_transaction(tx_id, changes)
    except StorageError as e:
        ctx.events.append({"type": "error", **e.to_dict()})
        return {"ok": False, **e.to_dict(), "saved": False}
    except KeyError:
        return _fail("not_found", f"Transaction {tx_id} no longer exists in the sheet.")
    ctx.events.append({"type": "transaction_updated", "before": before, "after": updated.public()})
    return {"ok": True, "updated": updated.public(), "changed_fields": list(changes)}


def request_delete_transactions(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    ids = [str(i).strip().upper() for i in (args.get("transaction_ids") or []) if str(i).strip()]
    if not ids:
        return _fail("missing_ids", "Find the transaction first with query_transactions.")
    txs = _read(ctx)
    if isinstance(txs, dict):
        return txs
    by_id = {t.id: t for t in txs}
    unknown = [i for i in ids if i not in by_id]
    if unknown:
        return _fail("not_found", f"Unknown transaction IDs: {', '.join(unknown)}.")
    token = secrets.token_urlsafe(8)
    items = [by_id[i].public() for i in ids]
    ctx.pending_actions[token] = PendingAction(token=token, action="delete", items=items)
    ctx.events.append({"type": "confirmation_required", "token": token, "action": "delete", "items": items,
                       "reason": args.get("reason", "")})
    return {"ok": True, "status": "awaiting_user_confirmation", "deleted": False, "items": items,
            "instruction": "Nothing has been deleted. Tell the user to press Confirm (or reply 'yes') to delete, or Cancel."}


def list_pending(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    try:
        items = ctx.store.list_pending()
    except StorageError as e:
        ctx.events.append({"type": "error", **e.to_dict()})
        return {"ok": False, **e.to_dict()}
    if not args.get("include_settled"):
        items = [i for i in items if i.status.lower() == "pending"]
    to_receive = sum(i.amount for i in items if i.type == TO_RECEIVE and i.status.lower() == "pending")
    to_pay = sum(i.amount for i in items if i.type == TO_PAY and i.status.lower() == "pending")
    data = [i.public() for i in items]
    ctx.events.append({"type": "pending_list", "items": data})
    return {"ok": True, "items": data, "total_to_receive": round(to_receive, 2), "total_to_pay": round(to_pay, 2)}


def settle_pending(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    pid = str(args.get("pending_id", "")).strip().upper()
    try:
        item = next((i for i in ctx.store.list_pending() if i.id == pid), None)
        if not item:
            return _fail("not_found", f"No pending item {pid}. Use list_pending.")
        if item.status.lower() != "pending":
            return _fail("already_settled", f"{pid} is already marked {item.status}.")
        incoming = item.type == TO_RECEIVE
        cat = ("Other", "Pending Received") if incoming else (
            categorise(EXPENSE, item.description).category, categorise(EXPENSE, item.description).subcategory)
        tx = Transaction(id=new_id(), date=ctx.today.isoformat(), amount=item.amount,
                         type=INCOME if incoming else EXPENSE, category=cat[0], subcategory=cat[1],
                         description=f"Settled {pid}: {item.description}", currency=item.currency,
                         created_at=ctx.now_iso, source_text=f"settle {pid}", category_source="rule")
        rng = ctx.store.append_transaction(tx)
        ctx.store.set_pending_status(pid, "Received" if incoming else "Paid")
    except StorageError as e:
        ctx.events.append({"type": "error", **e.to_dict()})
        return {"ok": False, **e.to_dict(), "saved": False}
    ctx.events.append({"type": "transaction_saved", "transaction": tx.public(), "saved_to": rng})
    return {"ok": True, "settled": pid, "status": "Received" if incoming else "Paid", "transaction": tx.public()}


def convert_currency(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    amount = _num(args.get("amount"))
    if amount is None or amount <= 0 or amount > MAX_AMOUNT:
        return _fail("invalid_amount", "The amount to convert must be a positive number.")
    src = str(args.get("from_currency") or "").strip().upper()
    dst = str(args.get("to_currency") or ctx.currency).strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", src) or not re.fullmatch(r"[A-Z]{3}", dst):
        return _fail("invalid_currency", "Use 3-letter ISO currency codes such as USD, EUR, SAR.")
    if ctx.fx is None:
        return _fail("exchange_rates_unavailable", "Currency conversion is not configured.")
    try:
        conv = ctx.fx.convert(amount, src, dst).to_dict()
    except FxError as e:
        ctx.events.append({"type": "error", **e.to_dict()})
        return {"ok": False, **e.to_dict()}
    ctx.conversions.append(conv)
    ctx.events.append({"type": "fx_conversion", "data": conv})
    return {"ok": True, **conv,
            "note": "Quote the rate and when it was updated. If the user spent this money, record the converted SAR amount."}


TOOL_FUNCTIONS: dict[str, Callable[[ToolContext, dict[str, Any]], dict[str, Any]]] = {
    "convert_currency": convert_currency,
    "record_transaction": record_transaction,
    "get_spending_summary": get_spending_summary,
    "query_transactions": query_transactions,
    "generate_monthly_report": generate_monthly_report,
    "detect_unusual_spending": detect_unusual_spending,
    "update_transaction": update_transaction,
    "request_delete_transactions": request_delete_transactions,
    "list_pending": list_pending,
    "settle_pending": settle_pending,
}


def run_tool(ctx: ToolContext, name: str, args: dict[str, Any]) -> dict[str, Any]:
    fn = TOOL_FUNCTIONS.get(name)
    if not fn:
        return _fail("unknown_tool", f"There is no tool named {name}.")
    try:
        return fn(ctx, dict(args or {}))
    except Exception as e:  # a tool bug must not crash the chat or be reported as success
        return _fail("tool_error", f"{name} failed: {type(e).__name__}.")
