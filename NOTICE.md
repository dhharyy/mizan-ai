# Notice and attribution

Mizan AI is a derivative work of **Smart Finance Tracker**
(<https://github.com/Spritan/expense_tracker>, author: Spritan, with a README contribution by
Proyash Paban Sarma Borah), released under the MIT License.

The original copyright notice and permission notice are preserved in [LICENSE](LICENSE), as the
MIT License requires. This repository keeps the full original commit history: the last upstream
commit is `aa35d8f` (2024-12-08). Everything after it is Mizan AI work.

## What came from the original project

| Original idea / component | Where it lives now |
|---|---|
| Natural-language expense/income entry with Gemini | Kept; rebuilt as a function-calling agent (`mizan/agent.py`, `mizan/tools.py`) |
| Google Sheets storage via a service account | **Replaced** for this proof of concept by a local JSON ledger (`mizan/storage.py`) with the same row model |
| Row model: Date, Amount, Type, Category, Subcategory, Description (and Pending: Due Date, Status) | Kept as the `Transaction` / `PendingItem` fields, plus ID, currency and audit fields |
| Transaction types Income / Expense / To Receive / To Pay | Kept |
| Category taxonomy (Food, Transportation, Housing, …) | Kept and extended (`mizan/categories.py`) |
| Relative-date parsing (today / yesterday / last N days) | Kept and extended with Arabic (`mizan/textnorm.py`) |
| "Received pending" → mark Pending row as Received and add income | Kept as `settle_pending` (now also handles To Pay → Paid) |
| Analytics ideas (monthly summary, category breakdown, income vs expenses) | Re-implemented in `mizan/analytics.py` and the new dashboard |

Third-party fonts (IBM Plex, Readex Pro) are loaded from Google Fonts under the SIL Open Font License.
Exchange rates are provided by ExchangeRate-API's open access endpoint: "Rates By Exchange Rate API" (https://www.exchangerate-api.com).
