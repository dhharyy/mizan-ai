# Mizan AI

**Your intelligent personal finance agent.**

*Mizan* (ميزان) means *balance*. Tell Mizan what you spent or earned in plain English or
Arabic. It records the transaction, categorizes it, converts foreign currencies with **live
exchange rates**, answers questions from your data, writes monthly reports and points out
unusually high spending.

- **AI platform:** Google Gemini, using function calling (`google-genai` SDK)
- **External integration:** live exchange rates from the public ExchangeRate-API endpoint
  `open.er-api.com`. It's a real HTTPS request with no account and no API key
- **Storage:** a local JSON ledger (`data/ledger.json`), pre-filled with clearly labelled sample history
- **Stack:** Python 3.11+ · FastAPI · vanilla HTML/CSS/JS, with no front-end build step
- **Default currency:** SAR · **Languages:** English and Arabic

**Demo video** (silent, 8:30, recorded in Demo Mode): [Releases → v1.0](https://github.com/dhharyy/mizan-ai/releases/tag/v1.0)

> University MIS assignment: a proof of concept, not a commercial product. Built on the
> MIT-licensed open-source project [Spritan/expense_tracker](https://github.com/Spritan/expense_tracker).
> See [NOTICE.md](NOTICE.md) and [the comparison below](#original-project-vs-mizan-ai).

---

## Demo Mode (no API keys)

Mizan runs **without any API key or configuration**. If `GEMINI_API_KEY` is not set, it starts in
**Demo Mode**:

| | Demo Mode | With a Gemini key |
|---|---|---|
| AI decisions and reply wording | **Scripted** (`mizan/demo_llm.py`) | Gemini function calling |
| Agent loop, tools, guardrails, ledger, totals, reports | Real | Real |
| Exchange-rate API | Real HTTPS calls | Real HTTPS calls |

The UI shows a "Demo Mode · scripted AI" badge, the sidebar shows "AI engine · Demo mode", and
every step-by-step trace says "demo AI (scripted)". The demo video was recorded in Demo Mode.

## What the agent can do

| Ask… | Mizan… |
|---|---|
| "I spent 150 SAR on groceries today." | Saves an expense (Food › Groceries, today) and shows a receipt |
| "صرفت 75 ريال على البنزين اليوم." | Saves Transportation › Fuel and answers in Arabic |
| "How much is 250 USD in riyals?" | **Calls the live exchange-rate API** and returns the amount, rate and update time |
| "I paid 120 USD for an online course today." | Converts with the live rate, then records the **SAR** amount, noting the original USD |
| "How much did I spend this month?" | Computes the total from the ledger (code does the maths, not the AI) |
| "Show my expenses by category." | Category breakdown with shares |
| "Generate my monthly report." | Totals, savings rate, comparison with last month, top expenses, unusual items |
| "I bought groceries." | Asks how much. It never guesses an amount |
| "Delete that transaction." | Shows **Confirm / Keep**. Nothing is deleted until you confirm |

If the exchange-rate service can't be reached, Mizan says the live rate is unavailable and
converts nothing. It never makes up a rate.

## Architecture

![Mizan AI architecture](docs/architecture.svg)

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · role, prompt and rules:
[AGENT_INSTRUCTIONS.md](AGENT_INSTRUCTIONS.md).

## Quick start

No configuration needed (Demo Mode). An optional free Gemini key switches the AI engine to Gemini ([SETUP.md](SETUP.md)):

```powershell
uv sync
uv run uvicorn mizan.server:app --port 8000
```

Open <http://localhost:8000>.

## Tests

```powershell
uv run pytest
```

67 offline tests, no API calls, including every Demo Mode video scenario. Results: [TEST_RESULTS.md](TEST_RESULTS.md).

## Project structure

```
mizan/
  agent.py        Gemini function-calling loop, confirmation handling, error rollback
  tools.py        10 tool schemas + implementations with guardrails (incl. convert_currency)
  fx.py           Exchange-rate API client (open.er-api.com, 1-hour cache, honest errors)
  prompts.py      System instructions
  storage.py      Local JSON ledger (atomic writes) + transaction model
  sample_data.py  Clearly labelled sample history for the dashboard
  analytics.py    Summaries, monthly report, unusual-spending rules
  categories.py   Taxonomy + bilingual keyword categorizer
  textnorm.py     Arabic digits, amount extraction, relative dates (EN/AR)
  server.py       FastAPI app + static web UI
web/              index.html, styles.css, app.js (hand-built SVG charts, no framework)
scripts/          check_setup.py
tests/            offline unit tests
docs/             architecture diagram and notes
video/            storyboard, narration, TTS prompt, Playwright recorder, Remotion project
```

## Original project vs Mizan AI

The original **Smart Finance Tracker** (Streamlit, Dec 2024) let a user type a sentence. Gemini
then classified it with two free-text prompts, and a form let the user pick a subcategory before
the row was saved to Google Sheets. A separate Streamlit page showed Plotly analytics.

### Kept from the original

- Natural-language entry with Gemini
- The transaction model: Date, Amount, Type, Category, Subcategory, Description
- Income / Expense / To Receive / To Pay types, base category taxonomy, relative dates
- The "pending received" idea (now `settle_pending`)

### Changed on purpose

- **Storage:** the original used Google Sheets through a Google Cloud service account. For a
  student proof of concept that setup was too heavy, so Mizan stores the same row model in a
  local JSON file.
- **External integration:** live currency conversion through a public exchange-rate API, a
  real external call with zero setup.

### Problems found in the original (verified in its source, commit `aa35d8f`)

| # | Problem | Where | Fix in Mizan |
|---|---|---|---|
| 1 | Uses `gemini-1.5-flash` (retired by Google) via `google-generativeai` (deprecated SDK) | `Home.py` L31 | `google-genai` SDK, model configurable via `.env` |
| 2 | Writes a `TEST` row on startup, then clears it. Clearing leaves an empty row | `Home.py` L159–175 | No test writes. Blank rows are skipped |
| 3 | If Gemini returns a category not in the dictionary, the form raises `KeyError` | `Home.py` L889 | Category validation + keyword fallback + "Other" |
| 4 | Startup failure calls `sys.exit(1)` inside Streamlit, so the user gets no explanation | `Home.py` L48 | App starts anyway and shows a setup banner |
| 5 | Data cached for 5 min and never refreshed after a save | `Home.py` L293 | The dashboard refreshes after every change |
| 6 | New chat messages are silently ignored while a form is open | `Home.py` L1083 | Every message is handled |
| 7 | "Paid pending" not implemented (`NotImplementedError`) | `Home.py` L597 | `settle_pending` handles both directions |
| 8 | Rows have no IDs, so nothing can be updated or deleted | data model | Every transaction has an ID |
| 9 | Currency hard-coded as "Rs." | everywhere | SAR, plus live conversion from other currencies |
| 10 | `typings/` stubs exceed Windows' 260-character path limit, so `git clone` fails to check out on Windows | repo | Folder removed (auto-generated, unused) |

### New in Mizan AI

- **Agent architecture:** one Gemini function-calling loop with 10 tools replaces two free-text
  prompts plus a manual form
- **Live currency conversion** (external API) with the rate and its update time shown to the user
- **Questions over data:** summaries, filtered queries, monthly reports; numbers come from code, not the LLM
- **Unusual-spending detection** against the user's own history
- **Update and delete** (delete requires a confirmation handled in code)
- **Clarification:** asks for missing amounts; an amount must appear in the user's words or
  come from a live conversion
- **Arabic support:** Arabic-Indic digits, Arabic dates, Arabic keyword categories, Arabic replies
- **New UI:** forest-green fintech design, balance-beam chart, receipt and exchange-rate cards,
  tool-call trace, responsive down to mobile
- **Demo Mode** (runs with no keys, clearly labelled)
- **67 offline tests**; setup guide, agent instructions, architecture, demo materials

## Security

- The only secret (`GEMINI_API_KEY`) lives in `.env` (git-ignored). The browser never receives it.
- The log filter masks anything shaped like a Google API key.
- The ledger (`data/`) is git-ignored. Deleting needs human confirmation.

## License

MIT. Original copyright © 2024 Smart Finance Tracker; modifications © 2026 Mizan AI
contributors. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md). Exchange rates: "Rates By
Exchange Rate API" (<https://www.exchangerate-api.com>).
