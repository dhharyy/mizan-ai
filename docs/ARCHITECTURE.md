# Architecture

![Mizan AI architecture](architecture.svg)

## Components

| Component | File | Responsibility |
|---|---|---|
| Web UI | `web/index.html`, `web/app.js`, `web/styles.css` | Chat, dashboard, ledger, report, connections. Renders tool results as cards. Holds no secrets |
| HTTP API | `mizan/server.py` | `/api/chat`, `/api/confirm`, `/api/cancel`, `/api/dashboard`, `/api/transactions`, `/api/health`, `/api/fx/check` |
| Agent loop | `mizan/agent.py` | Gemini function-calling loop (max 6 steps), confirmation pre-check, error rollback, tool trace |
| System prompt | `mizan/prompts.py` | Role, language, rules, taxonomy, today's date |
| Tools | `mizan/tools.py` | 10 tools with input validation; produce UI events |
| **External integration** | `mizan/fx.py` | HTTPS `GET https://open.er-api.com/v6/latest/{BASE}`, no key; 10 s timeout, 1-hour cache, `FxError` on failure |
| Storage | `mizan/storage.py` | Local JSON ledger `data/ledger.json`, atomic writes, IDs |
| Sample data | `mizan/sample_data.py` | Clearly labelled history for the 3 previous months (first run only) |
| Analytics | `mizan/analytics.py` | Totals, categories, monthly report, unusual-spending rules |
| Categories / text | `mizan/categories.py`, `mizan/textnorm.py` | Taxonomy + EN/AR keywords; Arabic digits, amounts, dates |

## Request lifecycle: "I paid 120 USD for an online course today."

1. Browser → `POST /api/chat {session_id, message}`.
2. `MizanAgent.chat` adds the message to the conversation and sends Gemini the system prompt, the
   history and the 10 tool schemas.
3. Gemini sees a foreign currency and returns `convert_currency(amount=120, from_currency="USD", to_currency="SAR")`.
4. `fx.py` calls `https://open.er-api.com/v6/latest/USD` and reads `rates.SAR` and
   `time_last_update_utc`. The result (rate, converted amount, update time, source, attribution)
   goes back to Gemini, and a live exchange-rate card is added for the UI.
5. Gemini calls `record_transaction(amount=<converted SAR>, …)`. The guard accepts the amount
   only because it equals the live conversion result from this turn. The original USD amount and
   rate are added to the description, and the row is written to `data/ledger.json`.
6. Gemini writes the reply. The response holds `{reply, events:[fx_conversion, transaction_saved],
   trace:[gemini, convert_currency, gemini, record_transaction, gemini]}`.

## Data model (`data/ledger.json`)

```json
{
  "transactions": [{"id": "MZ-7K2Q9P", "date": "2026-12-01", "amount": 450.0, "type": "Expense",
                    "category": "Education", "subcategory": "Courses",
                    "description": "Online course (120.00 USD @ 3.7500)", "currency": "SAR",
                    "created_at": "2026-12-01T10:30:00+03:00", "source_text": "…", "category_source": "gemini"}],
  "pending": []
}
```

The first six fields match the original project's Google Sheets columns (Date, Amount, Type,
Category, Subcategory, Description).

## Failure modes

| Failure | Detection | What the user sees |
|---|---|---|
| Exchange-rate API down / no internet / bad currency | `URLError`, HTTP error, `result != success` → `FxError` | Card "Live exchange rate unavailable: nothing was converted"; sidebar shows "Exchange rates · Offline" |
| Ledger file unreadable / not writable | `StorageError` | Red card "nothing was saved" |
| Gemini quota / outage / wrong model | SDK error 429 / 5xx / 404 | "I couldn't reach the Gemini AI service (rate_limited)"; turn rolled back |
| Missing `GEMINI_API_KEY` | `Settings.missing()` | Setup banner; chat explains how to add the key |
