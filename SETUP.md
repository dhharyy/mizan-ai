# Setting up Mizan AI

**Quickest:** no setup at all. Run `uv sync` and `uv run uvicorn mizan.server:app --port 8000`.
Without a key, Mizan starts in **Demo Mode**: the AI's decisions are scripted, while tools, the
ledger and the exchange-rate API are real.

**Optional, to use Gemini as the AI engine:** add one free Gemini API key as described below. The external integration, live exchange
rates from [open.er-api.com](https://www.exchangerate-api.com/docs/free), needs no account and
no key. Transactions are stored locally in `data/ledger.json`.

## 1. Install

```powershell
pip install uv
uv sync
Copy-Item .env.example .env
```

## 2. Gemini API key

1. Open <https://aistudio.google.com/apikey> and sign in with a Google account.
2. Click **Create API key** and copy it.
3. Open `.env` and paste the key after `GEMINI_API_KEY=`. Never share it, commit it or show it on screen.

## 3. Check and run

```powershell
uv run python scripts/check_setup.py
uv run uvicorn mizan.server:app --port 8000
```

Open <http://localhost:8000>.

The checker never prints secrets. It confirms the Gemini key works, makes one real call to the
exchange-rate API, and checks the ledger.

On first start, the ledger is filled with **clearly labelled sample history** for the 3 months
before the current one. Those rows show a **Sample** badge, and the dashboard shows a
"Includes labelled sample data" pill. Everything in the current month comes from what you tell
the agent. To start over, stop the app and delete `data/ledger.json`.

## Tests

```powershell
uv run pytest
```

The offline tests (no API calls) check the agent's rules, storage, analytics and the exchange-rate
client's error handling.

## Troubleshooting

| Message | Fix |
|---|---|
| "Gemini isn't configured yet" | Add `GEMINI_API_KEY` to `.env` and restart the server |
| `model_not_found` | Set `GEMINI_MODEL` in `.env` to a model listed by `check_setup.py` |
| `rate_limited` | Free Gemini quota is per minute. Wait 30–60 s |
| "Live exchange rate unavailable" | No internet connection, or open.er-api.com is down. Nothing is converted or saved |
